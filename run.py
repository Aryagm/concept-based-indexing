"""CLI entry point for the navigation efficiency experiment."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from config import (
    BenchmarkConfig,
    Condition,
    DEFAULT_CONDITIONS,
    DEFAULT_MAX_PARALLEL,
    DEFAULT_MODEL,
    DEFAULT_REPS,
    QUESTIONS,
)
from experiment import run_experiment, print_matrix
from analyze import generate_report
from display import print_final_summary, is_rich_available


def _parse_conditions(raw: str) -> list[Condition]:
    """Parse comma-separated condition names into Condition enum values."""
    names = [n.strip() for n in raw.split(",")]
    result = []
    for name in names:
        try:
            result.append(Condition(name))
        except ValueError:
            valid = ", ".join(c.value for c in Condition)
            print(f"Unknown condition: {name!r}. Valid: {valid}", file=sys.stderr)
            sys.exit(1)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Navigation Efficiency Experiment — concept index evaluation"
    )
    parser.add_argument(
        "--config", type=str, default=None,
        help="Path to YAML benchmark config (e.g., benchmarks/inventree.yaml)",
    )
    parser.add_argument(
        "--conditions", type=str, default=None,
        help=f"Comma-separated conditions to run (default: {','.join(c.value for c in DEFAULT_CONDITIONS)})",
    )
    parser.add_argument(
        "--build-indexes", action="store_true",
        help="Only build indexes (no navigation runs)",
    )
    parser.add_argument(
        "--analyze", action="store_true",
        help="Only analyze existing results (no runs)",
    )
    parser.add_argument(
        "--run-dir", type=str, default=None,
        help="Path to a specific run directory (for --analyze; defaults to results/latest)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Show run matrix without executing",
    )
    parser.add_argument(
        "--reps", type=int, default=DEFAULT_REPS,
        help=f"Number of repetitions per cell (default: {DEFAULT_REPS})",
    )
    parser.add_argument(
        "--max-parallel", type=int, default=DEFAULT_MAX_PARALLEL,
        help=f"Max concurrent sessions (default: {DEFAULT_MAX_PARALLEL})",
    )
    parser.add_argument(
        "--model", type=str, default=DEFAULT_MODEL,
        help=f"Model to use for agent sessions (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--skip-navigation", action="store_true",
        help="Skip navigation tasks (only run code tasks)",
    )
    parser.add_argument(
        "--skip-code-tasks", action="store_true",
        help="Skip code tasks (only run navigation)",
    )
    parser.add_argument(
        "--no-dashboard", action="store_true",
        help="Disable Rich live dashboard (use plain text output)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    # Load benchmark config if provided
    benchmark_config = None
    questions = QUESTIONS
    if args.config:
        benchmark_config = BenchmarkConfig.from_yaml(args.config)
        questions = benchmark_config.questions

    # Parse conditions
    conditions = DEFAULT_CONDITIONS
    if args.conditions:
        conditions = _parse_conditions(args.conditions)

    if args.dry_run:
        print_matrix(questions, args.reps, conditions)
        if benchmark_config and benchmark_config.code_tasks:
            n_code = len(benchmark_config.code_tasks) * len(conditions) * args.reps
            print(f"\nCode tasks: {len(benchmark_config.code_tasks)} tasks x {len(conditions)} conditions x {args.reps} reps = {n_code} runs")
        return

    if args.analyze:
        report = generate_report(questions=questions, run_dir=args.run_dir)
        print(report)
        return

    use_dashboard = not args.no_dashboard

    nav_results, code_results, run_dir = asyncio.run(run_experiment(
        conditions=conditions,
        reps=args.reps,
        max_parallel=args.max_parallel,
        model=args.model,
        build_indexes_only=args.build_indexes,
        benchmark_config=benchmark_config,
        skip_navigation=args.skip_navigation,
        skip_code_tasks=args.skip_code_tasks,
        use_dashboard=use_dashboard,
    ))

    if not args.build_indexes:
        report = generate_report(questions=questions, run_dir=run_dir)
        print("\n" + report)

    # Print final summary — Rich tables if available, plain text fallback
    if use_dashboard and is_rich_available():
        print_final_summary(nav_results, code_results, run_dir)
    else:
        nav_cost = sum(r.total_cost_usd for r in nav_results)
        nav_errors = sum(1 for r in nav_results if r.is_error)
        code_cost = sum(r.total_cost_usd for r in code_results)
        code_errors = sum(1 for r in code_results if r.is_error)
        total_cost = nav_cost + code_cost

        print(f"\nDone: {len(nav_results)} nav runs ({nav_errors} errors), "
              f"{len(code_results)} code runs ({code_errors} errors), "
              f"${total_cost:.4f} total cost")
        print(f"Run directory: {run_dir}")


if __name__ == "__main__":
    main()
