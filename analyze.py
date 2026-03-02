"""Statistical analysis and report generation."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import scipy.stats as stats

from config import (
    CodeTask,
    CodeTaskMetrics,
    CodeTaskResult,
    Condition,
    Question,
    RunMetrics,
    RunResult,
    SessionTranscript,
    QUESTIONS,
    DEFAULT_CONDITIONS,
)

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"


def _resolve_run_dir(run_dir: Path | str | None = None) -> Path:
    """Resolve a run directory. Defaults to results/latest/."""
    if run_dir:
        return Path(run_dir)
    latest = RESULTS_DIR / "latest"
    if latest.is_symlink() or latest.exists():
        return latest.resolve()
    raise FileNotFoundError(
        "No run directory specified and results/latest does not exist. "
        "Run an experiment first or pass --run-dir."
    )


def load_run_results(run_dir: Path | str | None = None) -> list[dict]:
    """Load all run result JSON files from a run directory."""
    rd = _resolve_run_dir(run_dir)
    runs_dir = rd / "runs"
    results = []
    for p in sorted(runs_dir.glob("*.json")):
        results.append(json.loads(p.read_text()))
    return results


def load_code_task_results(run_dir: Path | str | None = None) -> list[dict]:
    """Load all code task result JSON files from a run directory."""
    rd = _resolve_run_dir(run_dir)
    code_runs_dir = rd / "code_runs"
    if not code_runs_dir.exists():
        return []
    results = []
    for p in sorted(code_runs_dir.glob("*.json")):
        results.append(json.loads(p.read_text()))
    return results


def compute_code_metrics(run: dict) -> CodeTaskMetrics:
    """Compute derived metrics from a code task result dict."""
    meta = run["metadata"]
    tool_events = run["transcript"]["tool_events"]
    judge = run.get("llm_judge", {})
    breakdown = judge.get("breakdown", {})
    cost = run.get("cost", {})
    verification = run.get("verification", {})

    return CodeTaskMetrics(
        task_id=meta["task_id"],
        task_type=meta["task_type"],
        condition=meta["condition"],
        rep=meta["rep"],
        verification_passed=verification.get("passed", False),
        llm_judge_score=judge.get("score", 0.0),
        correctness_score=breakdown.get("correctness", 0.0),
        completeness_score=breakdown.get("completeness", 0.0),
        code_quality_score=breakdown.get("code_quality", 0.0),
        total_tool_calls=len(tool_events),
        total_write_calls=sum(1 for t in tool_events if t["tool_name"] == "Write"),
        total_edit_calls=sum(1 for t in tool_events if t["tool_name"] == "Edit"),
        total_read_calls=sum(1 for t in tool_events if t["tool_name"] == "Read"),
        files_changed=len(run.get("files_changed", [])),
        input_tokens=cost.get("input_tokens", 0),
        output_tokens=cost.get("output_tokens", 0),
        total_cost_usd=cost.get("total_cost_usd", 0.0),
        wall_clock_secs=cost.get("wall_clock_secs", 0.0),
        total_turns=run["transcript"].get("total_turns", 0),
    )


def compute_metrics(run: dict, questions: list[Question] | None = None) -> RunMetrics:
    """Compute derived metrics from a run result dict."""
    questions = questions or QUESTIONS
    q_id = run["metadata"]["question_id"]
    condition = run["metadata"]["condition"]
    rep = run["metadata"]["rep"]

    # Find the question definition
    q_def = next((q for q in questions if q.id == q_id), None)
    target_files = set(q_def.target_files) if q_def else set()

    tool_events = run["transcript"]["tool_events"]
    answer_files = run.get("answer_files", [])

    # Count tool calls by type
    total_tool_calls = len(tool_events)
    total_read = sum(1 for t in tool_events if t["tool_name"] == "Read")
    total_grep = sum(1 for t in tool_events if t["tool_name"] == "Grep")
    total_glob = sum(1 for t in tool_events if t["tool_name"] == "Glob")

    # Files read (Read tool calls with file paths)
    files_read = [
        t["file_path"] for t in tool_events
        if t["tool_name"] == "Read" and t.get("file_path")
    ]

    # Tool calls to first target: count tool calls until we see a Read of any target file
    tool_calls_to_first_target = None
    for i, t in enumerate(tool_events):
        fp = t.get("file_path")
        if fp and _path_matches_any(fp, target_files):
            tool_calls_to_first_target = i + 1  # 1-based count
            break

    # Target precision: reads of target files / total reads
    target_reads = sum(
        1 for f in files_read if _path_matches_any(f, target_files)
    )
    target_precision = target_reads / total_read if total_read > 0 else 0.0

    # Wasted reads: reads that didn't hit any target
    wasted_reads = total_read - target_reads

    # Success: all targets found in answer_files
    answer_set = set(answer_files)
    found = sum(1 for t in target_files if _path_matches_any_in_set(t, answer_set))
    success = found == len(target_files) if target_files else False
    partial_success = found / len(target_files) if target_files else 0.0

    cost = run.get("cost", {})

    return RunMetrics(
        question_id=q_id,
        condition=condition,
        rep=rep,
        tool_calls_to_first_target=tool_calls_to_first_target,
        total_tool_calls=total_tool_calls,
        total_read_calls=total_read,
        total_grep_calls=total_grep,
        total_glob_calls=total_glob,
        target_precision=target_precision,
        success=success,
        partial_success=partial_success,
        files_read=files_read,
        wasted_reads=wasted_reads,
        input_tokens=cost.get("input_tokens", 0),
        output_tokens=cost.get("output_tokens", 0),
        total_cost_usd=cost.get("total_cost_usd", 0.0),
        wall_clock_secs=cost.get("wall_clock_secs", 0.0),
        total_turns=run["transcript"].get("total_turns", 0),
    )


def _path_matches_any(path: str, targets: set[str]) -> bool:
    """Check if path matches any target (handles suffix matching)."""
    for t in targets:
        if path == t or path.endswith("/" + t) or t.endswith("/" + path):
            return True
        # Handle case where path is absolute and target is relative
        if path.endswith(t) or t.endswith(path):
            return True
    return False


def _path_matches_any_in_set(target: str, answer_set: set[str]) -> bool:
    """Check if a target file appears in the answer set."""
    for a in answer_set:
        if a == target or a.endswith("/" + target) or target.endswith("/" + a):
            return True
        if a.endswith(target) or target.endswith(a):
            return True
    return False


def _mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def _std(vals: list[float]) -> float:
    if len(vals) < 2:
        return 0.0
    m = _mean(vals)
    return math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))


def _cohens_d(group1: list[float], group2: list[float]) -> float:
    """Compute Cohen's d effect size."""
    n1, n2 = len(group1), len(group2)
    if n1 < 2 or n2 < 2:
        return float("nan")
    m1, m2 = _mean(group1), _mean(group2)
    s1, s2 = _std(group1), _std(group2)
    pooled = math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / (n1 + n2 - 2))
    if pooled == 0:
        return float("nan")
    return (m1 - m2) / pooled


def pairwise_comparison(
    metrics: list[RunMetrics],
    metric_name: str,
    cond_a: str,
    cond_b: str,
) -> dict:
    """Compare two conditions on a specific metric."""
    vals_a = [
        getattr(m, metric_name)
        for m in metrics
        if m.condition == cond_a and getattr(m, metric_name) is not None
    ]
    vals_b = [
        getattr(m, metric_name)
        for m in metrics
        if m.condition == cond_b and getattr(m, metric_name) is not None
    ]

    # Convert bools to floats for statistics
    vals_a = [float(v) for v in vals_a]
    vals_b = [float(v) for v in vals_b]

    if len(vals_a) < 2 or len(vals_b) < 2:
        return {
            "cond_a": cond_a, "cond_b": cond_b, "metric": metric_name,
            "mean_a": _mean(vals_a), "mean_b": _mean(vals_b),
            "n_a": len(vals_a), "n_b": len(vals_b),
            "p_value": float("nan"), "cohens_d": float("nan"),
            "pct_change": float("nan"),
            "ci_low": float("nan"), "ci_high": float("nan"),
        }

    t_stat, p_value = stats.ttest_ind(vals_a, vals_b, equal_var=False)
    d = _cohens_d(vals_a, vals_b)

    mean_a = _mean(vals_a)
    mean_b = _mean(vals_b)
    pct_change = ((mean_b - mean_a) / mean_a * 100) if mean_a != 0 else float("nan")

    # 95% CI for difference in means
    se = math.sqrt(_std(vals_a) ** 2 / len(vals_a) + _std(vals_b) ** 2 / len(vals_b))
    diff = mean_b - mean_a
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se

    return {
        "cond_a": cond_a, "cond_b": cond_b, "metric": metric_name,
        "mean_a": mean_a, "mean_b": mean_b,
        "n_a": len(vals_a), "n_b": len(vals_b),
        "t_stat": t_stat, "p_value": p_value,
        "cohens_d": d, "pct_change": pct_change,
        "ci_low": ci_low, "ci_high": ci_high,
    }


def generate_report(
    metrics: list[RunMetrics] | None = None,
    questions: list[Question] | None = None,
    run_dir: Path | str | None = None,
    code_metrics: list[CodeTaskMetrics] | None = None,
) -> str:
    """Generate a markdown analysis report."""
    questions = questions or QUESTIONS
    run_dir = _resolve_run_dir(run_dir) if run_dir else None
    if metrics is None:
        runs = load_run_results(run_dir)
        metrics = [compute_metrics(r, questions) for r in runs]

    # Load code task metrics if not provided
    if code_metrics is None and run_dir:
        code_runs = load_code_task_results(run_dir)
        if code_runs:
            code_metrics = [compute_code_metrics(r) for r in code_runs]

    has_nav = bool(metrics)
    has_code = bool(code_metrics)

    if not has_nav and not has_code:
        return "# Experiment Report\n\nNo results to analyze.\n"

    all_conditions = set()
    if has_nav:
        all_conditions.update(m.condition for m in metrics)
    if has_code:
        all_conditions.update(m.condition for m in code_metrics)
    conditions = sorted(all_conditions)

    questions = sorted(set(m.question_id for m in metrics)) if has_nav else []

    lines: list[str] = []
    lines.append("# Navigation & Code Task Experiment Report\n")
    lines.append(f"**Date**: {__import__('datetime').datetime.now().isoformat()}\n")
    lines.append(f"**Conditions**: {', '.join(conditions)}\n")
    if has_nav:
        lines.append(f"**Navigation questions**: {len(questions)}\n")
        lines.append(f"**Navigation runs**: {len(metrics)}\n")
    if has_code:
        code_task_ids = sorted(set(m.task_id for m in code_metrics))
        lines.append(f"**Code tasks**: {len(code_task_ids)}\n")
        lines.append(f"**Code task runs**: {len(code_metrics)}\n")

    section_num = 0

    if not has_nav:
        # Skip navigation sections entirely
        pass

    if has_nav:
        # --- Section 1: Summary Table ---
        section_num += 1
        lines.append(f"\n## {section_num}. Navigation Summary by Condition\n")
        lines.append("| Condition | Mean Tool Calls to 1st Target | Mean Total Tool Calls | Success Rate | Mean Cost ($) | Mean Wall Clock (s) |")
        lines.append("|-----------|-------------------------------|----------------------|--------------|---------------|---------------------|")

        for c in conditions:
            cm = [m for m in metrics if m.condition == c]
            if not cm:
                continue
            tc_first = [m.tool_calls_to_first_target for m in cm if m.tool_calls_to_first_target is not None]
            tc_total = [m.total_tool_calls for m in cm]
            success = [1.0 if m.success else 0.0 for m in cm]
            cost = [m.total_cost_usd for m in cm]
            wall = [m.wall_clock_secs for m in cm]

            lines.append(
                f"| {c:<9} "
                f"| {_mean(tc_first):>29.1f} "
                f"| {_mean(tc_total):>20.1f} "
                f"| {_mean(success)*100:>11.0f}% "
                f"| {_mean(cost):>13.4f} "
                f"| {_mean(wall):>19.1f} |"
            )

        # --- Pairwise Comparisons ---
        section_num += 1
        lines.append(f"\n## {section_num}. Navigation Pairwise Comparisons\n")
        key_metrics = [
            "tool_calls_to_first_target",
            "total_tool_calls",
            "total_read_calls",
            "wasted_reads",
            "target_precision",
            "success",
            "total_cost_usd",
            "wall_clock_secs",
        ]

        pairs = _build_condition_pairs(conditions)

        for metric_name in key_metrics:
            lines.append(f"\n### {metric_name}\n")
            lines.append("| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |")
            lines.append("|------------|--------|--------|-----|---------|-----------|--------|")

            for ca, cb in pairs:
                if ca not in conditions or cb not in conditions:
                    continue
                comp = pairwise_comparison(metrics, metric_name, ca, cb)
                p_str = f"{comp['p_value']:.4f}" if not math.isnan(comp['p_value']) else "N/A"
                d_str = f"{comp['cohens_d']:.2f}" if not math.isnan(comp['cohens_d']) else "N/A"
                pct_str = f"{comp['pct_change']:+.1f}%" if not math.isnan(comp['pct_change']) else "N/A"
                ci_str = (
                    f"[{comp['ci_low']:.2f}, {comp['ci_high']:.2f}]"
                    if not math.isnan(comp['ci_low'])
                    else "N/A"
                )
                lines.append(
                    f"| {ca} vs {cb} "
                    f"| {comp['mean_a']:.2f} "
                    f"| {comp['mean_b']:.2f} "
                    f"| {pct_str} "
                    f"| {p_str} "
                    f"| {d_str} "
                    f"| {ci_str} |"
                )

        # --- Per-Question Breakdown ---
        section_num += 1
        lines.append(f"\n## {section_num}. Per-Question Breakdown\n")
        lines.append("| Question | Condition | Tool Calls to 1st | Total Calls | Success | Read Precision |")
        lines.append("|----------|-----------|-------------------|-------------|---------|----------------|")

        for q_id in questions:
            for c in conditions:
                qm = [m for m in metrics if m.question_id == q_id and m.condition == c]
                tc_first = [m.tool_calls_to_first_target for m in qm if m.tool_calls_to_first_target is not None]
                tc_total = [m.total_tool_calls for m in qm]
                succ = [1.0 if m.success else 0.0 for m in qm]
                prec = [m.target_precision for m in qm]

                first_str = f"{_mean(tc_first):.1f}" if tc_first else "—"
                lines.append(
                    f"| {q_id:<15} "
                    f"| {c:<9} "
                    f"| {first_str:>17} "
                    f"| {_mean(tc_total):>11.1f} "
                    f"| {_mean(succ)*100:>6.0f}% "
                    f"| {_mean(prec):>14.2f} |"
                )

        # --- Condition Comparison Summary ---
        section_num += 1
        lines.append(f"\n## {section_num}. Condition Comparison Summary\n")

        bare_m = [m for m in metrics if m.condition == "bare"]
        ci_m = [m for m in metrics if m.condition == "concept_index"]
        if bare_m and ci_m:
            lines.append("### Bare vs Concept Index\n")
            lines.append(f"- **Bare** mean tool calls to first target: "
                          f"{_mean([m.tool_calls_to_first_target for m in bare_m if m.tool_calls_to_first_target is not None]):.1f}")
            lines.append(f"- **Concept Index** mean tool calls to first target: "
                          f"{_mean([m.tool_calls_to_first_target for m in ci_m if m.tool_calls_to_first_target is not None]):.1f}")
            lines.append(f"- **Bare** success rate: "
                          f"{_mean([1.0 if m.success else 0.0 for m in bare_m])*100:.0f}%")
            lines.append(f"- **Concept Index** success rate: "
                          f"{_mean([1.0 if m.success else 0.0 for m in ci_m])*100:.0f}%")
            lines.append("")

        td_m = [m for m in metrics if m.condition == "top_down"]
        bu_m = [m for m in metrics if m.condition == "bottom_up"]
        if td_m and bu_m:
            lines.append("### Top-Down vs Bottom-Up (legacy)\n")
            lines.append(f"- **Top-Down** mean tool calls to first target: "
                          f"{_mean([m.tool_calls_to_first_target for m in td_m if m.tool_calls_to_first_target is not None]):.1f}")
            lines.append(f"- **Bottom-Up** mean tool calls to first target: "
                          f"{_mean([m.tool_calls_to_first_target for m in bu_m if m.tool_calls_to_first_target is not None]):.1f}")
            lines.append(f"- **Top-Down** success rate: "
                          f"{_mean([1.0 if m.success else 0.0 for m in td_m])*100:.0f}%")
            lines.append(f"- **Bottom-Up** success rate: "
                          f"{_mean([1.0 if m.success else 0.0 for m in bu_m])*100:.0f}%")

        # --- Complete Nav Per-Run Data ---
        section_num += 1
        lines.append(f"\n## {section_num}. Complete Navigation Per-Run Data\n")
        lines.append("| Question | Condition | Rep | Tool→1st | Total | Reads | Wasted | Prec | Success | Cost ($) | Time (s) |")
        lines.append("|----------|-----------|-----|----------|-------|-------|--------|------|---------|----------|----------|")

        for m in sorted(metrics, key=lambda x: (x.question_id, x.condition, x.rep)):
            first_str = str(m.tool_calls_to_first_target) if m.tool_calls_to_first_target is not None else "—"
            lines.append(
                f"| {m.question_id:<15} "
                f"| {m.condition:<9} "
                f"| {m.rep} "
                f"| {first_str:>8} "
                f"| {m.total_tool_calls:>5} "
                f"| {m.total_read_calls:>5} "
                f"| {m.wasted_reads:>6} "
                f"| {m.target_precision:>.2f} "
                f"| {'Y' if m.success else 'N':>7} "
                f"| {m.total_cost_usd:>8.4f} "
                f"| {m.wall_clock_secs:>8.1f} |"
            )

    # --- Index Build Costs (always show if present) ---
    section_num += 1
    lines.append(f"\n## {section_num}. Index Build Costs\n")
    rd = _resolve_run_dir(run_dir) if run_dir else None
    for strategy in ["concept_index", "top_down", "bottom_up"]:
        meta_path = None
        if rd:
            candidate = rd / "indexes" / f"{strategy}_build_meta.json"
            if candidate.exists():
                meta_path = candidate
        if not meta_path:
            candidate = RESULTS_DIR / "indexes" / f"{strategy}_build_meta.json"
            if candidate.exists():
                meta_path = candidate
        if meta_path and meta_path.exists():
            idx_meta = json.loads(meta_path.read_text())
            lines.append(f"### {strategy}")
            lines.append(f"- Concepts: {idx_meta.get('concepts_created', '?')}")
            lines.append(f"- Files indexed: {idx_meta.get('files_indexed', '?')}")
            lines.append(f"- Cost: ${idx_meta.get('total_cost_usd', 0):.4f}")
            lines.append(f"- Wall clock: {idx_meta.get('wall_clock_secs', 0):.1f}s")
            lines.append(f"- Tool calls: {len(idx_meta.get('transcript', {}).get('tool_events', []))}")
            lines.append("")

    # --- Code Task Sections ---
    if has_code:
        # Code Task Summary by Condition
        section_num += 1
        lines.append(f"\n## {section_num}. Code Task Summary by Condition\n")
        lines.append("| Condition | Verify Pass Rate | Mean Judge Score | Mean Correctness | Mean Completeness | Mean Quality | Mean Cost ($) | Mean Time (s) |")
        lines.append("|-----------|-----------------|-----------------|-----------------|------------------|-------------|---------------|---------------|")

        for c in conditions:
            cm = [m for m in code_metrics if m.condition == c]
            if not cm:
                continue
            v_pass = [1.0 if m.verification_passed else 0.0 for m in cm]
            scores = [m.llm_judge_score for m in cm]
            correct = [m.correctness_score for m in cm]
            complete = [m.completeness_score for m in cm]
            quality = [m.code_quality_score for m in cm]
            cost = [m.total_cost_usd for m in cm]
            wall = [m.wall_clock_secs for m in cm]

            lines.append(
                f"| {c:<9} "
                f"| {_mean(v_pass)*100:>15.0f}% "
                f"| {_mean(scores):>15.3f} "
                f"| {_mean(correct):>15.3f} "
                f"| {_mean(complete):>16.3f} "
                f"| {_mean(quality):>11.3f} "
                f"| {_mean(cost):>13.4f} "
                f"| {_mean(wall):>13.1f} |"
            )

        # Code Task Pairwise Comparisons
        section_num += 1
        lines.append(f"\n## {section_num}. Code Task Pairwise Comparisons\n")
        code_key_metrics = [
            "llm_judge_score",
            "verification_passed",
            "correctness_score",
            "total_tool_calls",
            "total_cost_usd",
            "wall_clock_secs",
        ]

        code_conditions = sorted(set(m.condition for m in code_metrics))
        code_pairs = _build_condition_pairs(code_conditions)

        for metric_name in code_key_metrics:
            lines.append(f"\n### {metric_name}\n")
            lines.append("| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |")
            lines.append("|------------|--------|--------|-----|---------|-----------|--------|")

            for ca, cb in code_pairs:
                comp = _code_pairwise(code_metrics, metric_name, ca, cb)
                p_str = f"{comp['p_value']:.4f}" if not math.isnan(comp['p_value']) else "N/A"
                d_str = f"{comp['cohens_d']:.2f}" if not math.isnan(comp['cohens_d']) else "N/A"
                pct_str = f"{comp['pct_change']:+.1f}%" if not math.isnan(comp['pct_change']) else "N/A"
                ci_str = (
                    f"[{comp['ci_low']:.2f}, {comp['ci_high']:.2f}]"
                    if not math.isnan(comp['ci_low'])
                    else "N/A"
                )
                lines.append(
                    f"| {ca} vs {cb} "
                    f"| {comp['mean_a']:.2f} "
                    f"| {comp['mean_b']:.2f} "
                    f"| {pct_str} "
                    f"| {p_str} "
                    f"| {d_str} "
                    f"| {ci_str} |"
                )

        # Per-Code-Task Breakdown
        section_num += 1
        lines.append(f"\n## {section_num}. Per-Code-Task Breakdown\n")
        lines.append("| Task | Type | Condition | Verify | Judge | Correct | Complete | Quality | Writes | Edits | Cost ($) | Time (s) |")
        lines.append("|------|------|-----------|--------|-------|---------|----------|---------|--------|-------|----------|----------|")

        code_task_ids = sorted(set(m.task_id for m in code_metrics))
        for tid in code_task_ids:
            for c in code_conditions:
                tm = [m for m in code_metrics if m.task_id == tid and m.condition == c]
                if not tm:
                    continue
                v_pass = [1.0 if m.verification_passed else 0.0 for m in tm]
                scores = [m.llm_judge_score for m in tm]
                correct = [m.correctness_score for m in tm]
                complete = [m.completeness_score for m in tm]
                quality = [m.code_quality_score for m in tm]
                writes = [m.total_write_calls for m in tm]
                edits = [m.total_edit_calls for m in tm]
                cost = [m.total_cost_usd for m in tm]
                wall = [m.wall_clock_secs for m in tm]

                lines.append(
                    f"| {tid:<20} "
                    f"| {tm[0].task_type:<8} "
                    f"| {c:<9} "
                    f"| {_mean(v_pass)*100:>5.0f}% "
                    f"| {_mean(scores):>5.3f} "
                    f"| {_mean(correct):>7.3f} "
                    f"| {_mean(complete):>8.3f} "
                    f"| {_mean(quality):>7.3f} "
                    f"| {_mean(writes):>6.1f} "
                    f"| {_mean(edits):>5.1f} "
                    f"| {_mean(cost):>8.4f} "
                    f"| {_mean(wall):>8.1f} |"
                )

        # Complete Code Task Per-Run Data
        section_num += 1
        lines.append(f"\n## {section_num}. Complete Code Task Per-Run Data\n")
        lines.append("| Task | Condition | Rep | Verify | Judge | Correct | Complete | Quality | Files | Writes | Edits | Cost ($) | Time (s) |")
        lines.append("|------|-----------|-----|--------|-------|---------|----------|---------|-------|--------|-------|----------|----------|")

        for m in sorted(code_metrics, key=lambda x: (x.task_id, x.condition, x.rep)):
            lines.append(
                f"| {m.task_id:<20} "
                f"| {m.condition:<9} "
                f"| {m.rep} "
                f"| {'PASS' if m.verification_passed else 'FAIL':>6} "
                f"| {m.llm_judge_score:>5.3f} "
                f"| {m.correctness_score:>7.3f} "
                f"| {m.completeness_score:>8.3f} "
                f"| {m.code_quality_score:>7.3f} "
                f"| {m.files_changed:>5} "
                f"| {m.total_write_calls:>6} "
                f"| {m.total_edit_calls:>5} "
                f"| {m.total_cost_usd:>8.4f} "
                f"| {m.wall_clock_secs:>8.1f} |"
            )

    report = "\n".join(lines) + "\n"

    # Write report into the run directory if available, else to results/
    if run_dir:
        report_path = _resolve_run_dir(run_dir) / "report.md"
    else:
        try:
            report_path = _resolve_run_dir(None) / "report.md"
        except FileNotFoundError:
            report_path = RESULTS_DIR / "report.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report)

    return report


def _build_condition_pairs(conditions: list[str]) -> list[tuple[str, str]]:
    """Generate condition pairs for pairwise comparisons."""
    pairs = []
    if "bare" in conditions and "concept_index" in conditions:
        pairs.append(("bare", "concept_index"))
    if "bare" in conditions and "top_down" in conditions:
        pairs.append(("bare", "top_down"))
    if "bare" in conditions and "bottom_up" in conditions:
        pairs.append(("bare", "bottom_up"))
    if "top_down" in conditions and "bottom_up" in conditions:
        pairs.append(("top_down", "bottom_up"))
    if "top_down" in conditions and "concept_index" in conditions:
        pairs.append(("top_down", "concept_index"))
    if "bottom_up" in conditions and "concept_index" in conditions:
        pairs.append(("bottom_up", "concept_index"))
    if not pairs:
        for i, ca in enumerate(conditions):
            for cb in conditions[i+1:]:
                pairs.append((ca, cb))
    return pairs


def _code_pairwise(
    code_metrics: list[CodeTaskMetrics],
    metric_name: str,
    cond_a: str,
    cond_b: str,
) -> dict:
    """Compare two conditions on a code task metric (mirrors pairwise_comparison)."""
    vals_a = [float(getattr(m, metric_name)) for m in code_metrics if m.condition == cond_a]
    vals_b = [float(getattr(m, metric_name)) for m in code_metrics if m.condition == cond_b]

    if len(vals_a) < 2 or len(vals_b) < 2:
        return {
            "cond_a": cond_a, "cond_b": cond_b, "metric": metric_name,
            "mean_a": _mean(vals_a), "mean_b": _mean(vals_b),
            "n_a": len(vals_a), "n_b": len(vals_b),
            "p_value": float("nan"), "cohens_d": float("nan"),
            "pct_change": float("nan"),
            "ci_low": float("nan"), "ci_high": float("nan"),
        }

    t_stat, p_value = stats.ttest_ind(vals_a, vals_b, equal_var=False)
    d = _cohens_d(vals_a, vals_b)

    mean_a = _mean(vals_a)
    mean_b = _mean(vals_b)
    pct_change = ((mean_b - mean_a) / mean_a * 100) if mean_a != 0 else float("nan")

    se = math.sqrt(_std(vals_a) ** 2 / len(vals_a) + _std(vals_b) ** 2 / len(vals_b))
    diff = mean_b - mean_a
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se

    return {
        "cond_a": cond_a, "cond_b": cond_b, "metric": metric_name,
        "mean_a": mean_a, "mean_b": mean_b,
        "n_a": len(vals_a), "n_b": len(vals_b),
        "t_stat": t_stat, "p_value": p_value,
        "cohens_d": d, "pct_change": pct_change,
        "ci_low": ci_low, "ci_high": ci_high,
    }
