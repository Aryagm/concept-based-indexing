"""Re-judge code task results after stripping @concept tag noise from diffs.

Usage:
    python rejudge.py --run-dir results/2026-02-27T181339_inventree_bare-concept-index
    python rejudge.py --run-dir results/latest
    python rejudge.py --run-dir results/latest --dry-run   # show cleaned diffs without re-judging
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import sys
from pathlib import Path

from config import BenchmarkConfig, CodeTask
from llm_judge import judge_solution

log = logging.getLogger(__name__)


def _is_tag_only_line(line: str) -> bool:
    """Check if a changed line is a @concept/@docs/@related tag or blank."""
    stripped = line.strip()
    if stripped == '':
        return True
    if re.match(r'^[#/]+\s*@(concept|docs|related)', stripped):
        return True
    if re.match(r'^(//|#)\s*$', stripped):
        return True  # bare comment markers
    return False


def strip_concept_tag_hunks(diff_text: str) -> str:
    """Remove diff hunks that only add/remove @concept/@docs/@related tag lines.

    Keeps hunks that contain any non-tag changes.
    Also strips the .concept-index.json new file entirely.
    """
    if not diff_text:
        return diff_text

    # Split into per-file sections. Handle both `diff --git` headers and
    # `--- /dev/null` new-file sections appended by _capture_diff.
    file_diffs = re.split(r'(?=^diff --git |^--- /dev/null\n)', diff_text, flags=re.MULTILINE)
    cleaned_parts = []

    for file_diff in file_diffs:
        if not file_diff.strip():
            continue

        # Skip .concept-index.json entirely (in any format)
        if '.concept-index.json' in file_diff[:300]:
            continue

        # Split into hunks within this file diff
        hunk_splits = re.split(r'(?=^@@)', file_diff, flags=re.MULTILINE)
        if not hunk_splits:
            continue

        file_header = hunk_splits[0]
        kept_hunks = []

        for hunk in hunk_splits[1:]:
            # Extract the changed lines (+ and - lines, not context)
            changed_lines = []
            for line in hunk.split('\n'):
                if line.startswith('+') and not line.startswith('+++'):
                    changed_lines.append(line[1:])
                elif line.startswith('-') and not line.startswith('---'):
                    changed_lines.append(line[1:])

            # Check if ALL changed lines are @concept tags or blank
            if changed_lines and all(_is_tag_only_line(cl) for cl in changed_lines):
                continue  # skip this hunk

            kept_hunks.append(hunk)

        # For new-file sections (--- /dev/null), if there are no @@ hunks,
        # check if the whole content is tag-only
        if not hunk_splits[1:] and file_header.startswith('--- /dev/null'):
            added_lines = [
                l[1:] for l in file_header.split('\n')
                if l.startswith('+') and not l.startswith('+++')
            ]
            if all(_is_tag_only_line(cl) for cl in added_lines):
                continue

        if kept_hunks:
            cleaned_parts.append(file_header + ''.join(kept_hunks))

    return ''.join(cleaned_parts)


def compute_agent_files(diff_text: str) -> list[str]:
    """Extract file paths from a cleaned diff."""
    files = set()
    for line in diff_text.split('\n'):
        m = re.match(r'^diff --git a/(.*) b/(.*)$', line)
        if m:
            files.add(m.group(2))
        # Also catch new files from --- /dev/null format
        m = re.match(r'^\+\+\+ b/(.+)$', line)
        if m:
            files.add(m.group(1))
    return sorted(files)


async def rejudge_run(
    run_dir: Path,
    benchmark_config: BenchmarkConfig,
    dry_run: bool = False,
) -> None:
    """Re-judge all concept_index code task results in a run directory."""
    code_runs_dir = run_dir / "code_runs"
    if not code_runs_dir.exists():
        print("No code_runs directory found", file=sys.stderr)
        return

    # Build task lookup
    tasks_by_id = {t.id: t for t in benchmark_config.code_tasks}

    results_files = sorted(code_runs_dir.glob("*.json"))
    rejudged = 0

    for result_file in results_files:
        data = json.loads(result_file.read_text())
        task_id = data["metadata"]["task_id"]
        condition = data["metadata"]["condition"]
        rep = data["metadata"]["rep"]

        original_diff = data.get("agent_diff", "")
        original_files = data.get("files_changed", [])
        original_score = data["llm_judge"]["score"]
        original_breakdown = data["llm_judge"]["breakdown"]

        cleaned_diff = strip_concept_tag_hunks(original_diff)
        cleaned_files = compute_agent_files(cleaned_diff)

        diff_changed = (len(cleaned_diff) != len(original_diff))
        files_changed = (len(cleaned_files) != len(original_files))

        label = f"{task_id}/{condition}/r{rep}"

        if not diff_changed and not files_changed:
            print(f"  [{label}] no change needed (diff already clean)")
            continue

        print(f"  [{label}] diff: {len(original_diff)} -> {len(cleaned_diff)} chars, "
              f"files: {len(original_files)} -> {len(cleaned_files)}")

        if dry_run:
            if cleaned_diff:
                print(f"    Cleaned diff preview ({len(cleaned_diff)} chars):")
                for line in cleaned_diff.split('\n')[:20]:
                    print(f"      {line}")
                if cleaned_diff.count('\n') > 20:
                    print(f"      ... ({cleaned_diff.count(chr(10))} total lines)")
            continue

        # Re-judge with cleaned diff
        task = tasks_by_id.get(task_id)
        if not task:
            print(f"    WARNING: task {task_id} not found in benchmark config, skipping")
            continue

        v_passed = data["verification"]["passed"]
        v_output = data["verification"]["output"]

        try:
            result = await judge_solution(task, cleaned_diff, v_passed, v_output)
            new_score = result.score
            new_breakdown = result.breakdown
            new_reasoning = result.reasoning
            new_cost = result.cost_usd
        except Exception as exc:
            print(f"    ERROR: judge failed: {exc}")
            continue

        # Update the saved result
        data["agent_diff"] = cleaned_diff
        data["files_changed"] = cleaned_files
        data["llm_judge"] = {
            "score": new_score,
            "breakdown": new_breakdown,
            "reasoning": new_reasoning,
        }
        # Keep original data for reference
        data["original_judge"] = {
            "score": original_score,
            "breakdown": original_breakdown,
            "reasoning": data.get("llm_judge", {}).get("reasoning", ""),
        }
        data["original_files_changed"] = original_files

        result_file.write_text(json.dumps(data, indent=2))
        rejudged += 1

        delta = new_score - original_score
        sign = "+" if delta >= 0 else ""
        print(f"    score: {original_score:.3f} -> {new_score:.3f} ({sign}{delta:.3f})")
        print(f"    breakdown: {original_breakdown} -> {new_breakdown}")

    print(f"\nRe-judged {rejudged} results")


def main():
    parser = argparse.ArgumentParser(description="Re-judge code task results with cleaned diffs")
    parser.add_argument("--run-dir", type=str, required=True, help="Path to run directory")
    parser.add_argument("--config", type=str, default="benchmarks/inventree.yaml",
                        help="Benchmark config YAML")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would change without actually re-judging")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s")

    run_dir = Path(args.run_dir)
    if not run_dir.exists():
        # Try as relative to results/
        run_dir = Path("results") / args.run_dir
    if not run_dir.exists():
        print(f"Run directory not found: {args.run_dir}", file=sys.stderr)
        sys.exit(1)

    benchmark_config = BenchmarkConfig.from_yaml(args.config)
    print(f"Re-judging: {run_dir}")
    print(f"Config: {args.config} ({len(benchmark_config.code_tasks)} code tasks)")

    asyncio.run(rejudge_run(run_dir, benchmark_config, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
