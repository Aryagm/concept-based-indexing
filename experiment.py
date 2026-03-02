"""Orchestration: build indexes, run the experiment matrix, collect results."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

from config import (
    BenchmarkConfig,
    CodeTask,
    CodeTaskResult,
    Condition,
    EventCallback,
    ExperimentMeta,
    Question,
    RunResult,
    QUESTIONS,
    DEFAULT_CONDITIONS,
    DEFAULT_MODEL,
    DEFAULT_MAX_TURNS,
    DEFAULT_REPS,
    DEFAULT_MAX_PARALLEL,
)
from agent_runner import run_session, run_code_session, _capture_diff, _run_verification
from index_builder import build_index
from llm_judge import judge_solution
from display import (
    DashboardState,
    ExperimentDashboard,
    Phase,
    is_rich_available,
    make_dashboard_callback,
)

log = logging.getLogger(__name__)

REPO_URL = "https://github.com/inventree/InvenTree.git"
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPO_DIR = DATA_DIR / "inventree"
RESULTS_DIR = BASE_DIR / "results"

# Lock for serializing print output from parallel sessions
_print_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Live display
# ---------------------------------------------------------------------------

def _make_live_printer(label: str) -> EventCallback:
    """Return an on_event callback that prints live progress for a session.

    ``label`` is a short prefix like ``CONCEPT_INDEX`` or ``q1/bare/r0``.
    """
    def _print(event: dict) -> None:
        etype = event.get("type", "")
        elapsed = event.get("elapsed", 0.0)
        ts = f"{elapsed:6.1f}s"

        with _print_lock:
            if etype == "session_start":
                model = event.get("model", "")
                extra = event.get("strategy", "")
                if not extra:
                    extra = f'{event.get("question_id", "")} {event.get("condition", "")} rep{event.get("rep", "")}'
                print(f"  [{label}] START  model={model}  {extra}", flush=True)

            elif etype == "tool_call":
                tool = event.get("tool", "?")
                summary = event.get("input_summary", "")
                idx = event.get("tool_index", "")
                print(f"  [{label}] {ts}  #{idx:<3} {tool:<5}  {summary}", flush=True)

            elif etype == "text":
                text = event.get("text", "").replace("\n", " ").strip()
                if text:
                    print(f"  [{label}] {ts}  text   {text[:120]}", flush=True)

            elif etype == "error":
                err = event.get("error", "")
                print(f"  [{label}] {ts}  ERROR  {err[:120]}", flush=True)

            elif etype == "session_end":
                parts = [
                    f'{event.get("tool_calls", 0)} calls',
                    f'{event.get("turns", 0)} turns',
                ]
                if "concepts" in event:
                    parts.append(f'{event["concepts"]} concepts')
                    parts.append(f'{event.get("files_indexed", 0)} files')
                if event.get("answer_files"):
                    parts.append(f'answers={event["answer_files"]}')
                cost = event.get("cost", 0)
                parts.append(f"${cost:.4f}")
                parts.append(f'{event.get("elapsed", 0):.1f}s')
                tok_in = event.get("input_tokens", 0)
                tok_out = event.get("output_tokens", 0)
                parts.append(f"{tok_in}+{tok_out} tok")
                if event.get("is_error"):
                    parts.append("ERROR")
                summary = "  ".join(parts)
                print(f"  [{label}] DONE   {summary}", flush=True)

    return _print


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ensure_repo(repo_url: str | None = None, repo_dir: Path | None = None, ref: str | None = None) -> Path:
    """Clone repo if not present. Optionally check out a specific ref."""
    url = repo_url or REPO_URL
    rdir = repo_dir or REPO_DIR

    if (rdir / ".git").exists():
        log.info("Repo already cloned at %s", rdir)
    else:
        log.info("Cloning %s to %s ...", url, rdir)
        rdir.mkdir(parents=True, exist_ok=True)
        clone_args = ["git", "clone"]
        if not ref:
            clone_args += ["--depth", "1"]
        clone_args += [url, str(rdir)]
        subprocess.run(clone_args, check=True)
        log.info("Clone complete.")

    if ref:
        subprocess.run(
            ["git", "fetch", "origin", ref],
            cwd=rdir, check=True, capture_output=True,
        )
        subprocess.run(
            ["git", "checkout", ref],
            cwd=rdir, check=True, capture_output=True,
        )
        log.info("Checked out ref: %s", ref)

    return rdir


def reset_repo(repo_dir: Path | None = None) -> None:
    """Reset the repo to a pristine state — remove all untracked files and undo any modifications."""
    rdir = repo_dir or REPO_DIR
    log.info("Resetting repo to pristine state ...")
    subprocess.run(
        ["git", "checkout", "."],
        cwd=rdir, check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "clean", "-fd"],
        cwd=rdir, check=True, capture_output=True,
    )
    log.info("Repo reset complete.")


def validate_questions(questions: list[Question], repo_dir: Path | None = None) -> None:
    """Fail fast if any target file doesn't exist in the repo."""
    rdir = repo_dir or REPO_DIR
    missing = []
    for q in questions:
        for f in q.target_files:
            if not (rdir / f).exists():
                missing.append(f"{q.id}: {f}")
    if missing:
        raise FileNotFoundError(
            "Target files not found in repo:\n  " + "\n  ".join(missing)
        )
    log.info("All %d question target files verified.", sum(len(q.target_files) for q in questions))


def _create_run_dir(
    meta: ExperimentMeta,
    benchmark_name: str,
    conditions: list[Condition],
) -> tuple[Path, Path, Path, Path]:
    """Create a timestamped run directory and write config.json.

    Returns (run_dir, runs_dir, code_runs_dir, index_dir).
    """
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%S")
    cond_str = "-".join(c.value.replace("_", "-") for c in conditions)
    dir_name = f"{ts}_{benchmark_name}_{cond_str}"

    run_dir = RESULTS_DIR / dir_name
    runs_dir = run_dir / "runs"
    code_runs_dir = run_dir / "code_runs"
    index_dir = run_dir / "indexes"

    runs_dir.mkdir(parents=True, exist_ok=True)
    code_runs_dir.mkdir(parents=True, exist_ok=True)
    index_dir.mkdir(parents=True, exist_ok=True)

    # Write config.json
    config_path = run_dir / "config.json"
    config_path.write_text(json.dumps(meta.to_dict(), indent=2))
    log.info("Created run directory: %s", run_dir)

    return run_dir, runs_dir, code_runs_dir, index_dir


def _update_latest_symlink(run_dir: Path) -> None:
    """Create or update results/latest symlink to the given run directory."""
    latest = RESULTS_DIR / "latest"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(run_dir.name)
    log.info("Updated symlink: latest -> %s", run_dir.name)


def _migrate_legacy() -> None:
    """One-time migration: move old flat results into _legacy_YYYY-MM-DD/."""
    old_runs = RESULTS_DIR / "runs"
    old_indexes = RESULTS_DIR / "indexes"
    old_report = RESULTS_DIR / "report.md"

    if not (old_runs.exists() or old_indexes.exists() or old_report.exists()):
        return

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    legacy_dir = RESULTS_DIR / f"_legacy_{today}"
    legacy_dir.mkdir(parents=True, exist_ok=True)

    if old_runs.exists():
        shutil.move(str(old_runs), str(legacy_dir / "runs"))
        log.info("Migrated results/runs/ -> %s/runs/", legacy_dir.name)
    if old_indexes.exists():
        shutil.move(str(old_indexes), str(legacy_dir / "indexes"))
        log.info("Migrated results/indexes/ -> %s/indexes/", legacy_dir.name)
    if old_report.exists():
        shutil.move(str(old_report), str(legacy_dir / "report.md"))
        log.info("Migrated results/report.md -> %s/report.md", legacy_dir.name)


def save_run_result(result: RunResult, runs_dir: Path) -> Path:
    """Save a RunResult as JSON."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{result.question_id}_{result.condition}_rep{result.rep}.json"
    path = runs_dir / fname
    path.write_text(json.dumps(result.to_dict(), indent=2))
    return path


def save_index_build_result(result, strategy_name: str, index_dir: Path) -> Path:
    """Save index build metadata."""
    index_dir.mkdir(parents=True, exist_ok=True)
    path = index_dir / f"{strategy_name}_build_meta.json"
    path.write_text(json.dumps(result.to_dict(), indent=2))
    return path


def print_matrix(
    questions: list[Question],
    reps: int,
    conditions: list[Condition] | None = None,
) -> None:
    """Print the run matrix without executing."""
    conditions = conditions or DEFAULT_CONDITIONS
    total = len(questions) * len(conditions) * reps
    print(f"\nExperiment Matrix: {len(questions)} questions x {len(conditions)} conditions x {reps} reps = {total} runs\n")
    print(f"{'Question':<25} {'Condition':<15} {'Rep':<5} {'Targets'}")
    print("-" * 80)
    for q in questions:
        for c in conditions:
            for r in range(reps):
                targets = ", ".join(q.target_files)
                print(f"{q.id:<25} {c.value:<15} {r:<5} {targets}")
    print(f"\nTotal runs: {total}")


# ---------------------------------------------------------------------------
# Run matrix
# ---------------------------------------------------------------------------

async def _run_condition(
    condition: Condition,
    questions: list[Question],
    reps: int,
    model: str,
    max_turns: int,
    max_parallel: int,
    repo_dir: Path | None = None,
    runs_dir: Path | None = None,
    callback_factory=None,
) -> list[RunResult]:
    """Run all question x rep cells for a single condition."""
    rdir = repo_dir or REPO_DIR
    sem = asyncio.Semaphore(max_parallel)

    async def _run_one(q: Question, rep: int) -> RunResult:
        async with sem:
            label = f"{q.id}/{condition.value}/r{rep}"
            if callback_factory:
                on_event = callback_factory(label, "nav")
            else:
                on_event = _make_live_printer(label)
            result = await run_session(
                question=q,
                condition=condition,
                rep=rep,
                repo_path=rdir,
                model=model,
                max_turns=max_turns,
                on_event=on_event,
            )
            if runs_dir:
                save_run_result(result, runs_dir)
            return result

    tasks = [_run_one(q, rep) for q in questions for rep in range(reps)]
    results = await asyncio.gather(*tasks)
    return list(results)


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

async def run_experiment(
    questions: list[Question] | None = None,
    conditions: list[Condition] | None = None,
    reps: int = DEFAULT_REPS,
    max_parallel: int = DEFAULT_MAX_PARALLEL,
    model: str = DEFAULT_MODEL,
    max_turns: int = DEFAULT_MAX_TURNS,
    build_indexes_only: bool = False,
    benchmark_config: BenchmarkConfig | None = None,
    skip_navigation: bool = False,
    skip_code_tasks: bool = False,
    use_dashboard: bool = True,
) -> tuple[list[RunResult], list[CodeTaskResult], Path]:
    """Run the full experiment: setup, build indexes, run matrix, code tasks.

    If benchmark_config is provided, uses its repo URL, ref, and questions.
    Returns (nav_results, code_results, run_dir).
    """

    # Determine repo settings from benchmark config or defaults
    repo_url = REPO_URL
    repo_ref = None
    repo_dir = REPO_DIR
    benchmark_name = "inventree"
    benchmark_path = ""
    code_tasks: list[CodeTask] = []

    if benchmark_config:
        repo_url = benchmark_config.repo_url
        repo_ref = benchmark_config.repo_ref
        questions = benchmark_config.questions
        code_tasks = benchmark_config.code_tasks
        # Derive repo dir name from URL
        repo_name = repo_url.rstrip("/").split("/")[-1].replace(".git", "").lower()
        repo_dir = DATA_DIR / repo_name
        benchmark_name = repo_name
        if benchmark_config.source_path:
            benchmark_path = str(benchmark_config.source_path)

    questions = questions or QUESTIONS
    conditions = conditions or DEFAULT_CONDITIONS

    # --- Phase 0: Migrate legacy results ---
    _migrate_legacy()

    # --- Phase 1: Setup ---
    log.info("=== Phase 1: Setup ===")
    ensure_repo(repo_url, repo_dir, repo_ref)
    validate_questions(questions, repo_dir)

    # Create timestamped run directory
    now = datetime.now(timezone.utc)
    meta = ExperimentMeta(
        started_at=now.isoformat(),
        benchmark=benchmark_path,
        repo_url=repo_url,
        repo_ref=repo_ref,
        conditions=[c.value for c in conditions],
        model=model,
        reps=reps,
        max_parallel=max_parallel,
        questions=[q.id for q in questions],
        code_tasks=[ct.id for ct in code_tasks],
    )
    run_dir, runs_dir, code_runs_dir, index_dir = _create_run_dir(meta, benchmark_name, conditions)

    # --- File logging: persist all events to experiment.log ---
    file_handler = logging.FileHandler(run_dir / "experiment.log")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    logging.getLogger().addHandler(file_handler)

    index_file = repo_dir / ".concept-index.json"

    # --- Dashboard setup ---
    strategies_to_build = set()
    for c in conditions:
        if c in (Condition.TOP_DOWN, Condition.BOTTOM_UP, Condition.CONCEPT_INDEX):
            strategies_to_build.add(c)

    total_nav = len(questions) * len(conditions) * reps if not skip_navigation else 0
    total_code = len(code_tasks) * len(conditions) * reps if (code_tasks and not skip_code_tasks) else 0
    total_index = len(strategies_to_build)

    dashboard_active = use_dashboard and is_rich_available()
    state: DashboardState | None = None
    dashboard: ExperimentDashboard | None = None

    if dashboard_active:
        state = DashboardState(
            model=model,
            conditions=conditions,
            total_nav=total_nav,
            total_code=total_code,
            total_index=total_index,
        )
        dashboard = ExperimentDashboard(state)

    def _callback(label: str, session_type: str = "nav") -> EventCallback:
        if dashboard_active and state and dashboard:
            return make_dashboard_callback(state, dashboard, label, session_type)
        return _make_live_printer(label)

    def _log_phase(msg: str) -> None:
        """Print phase header — via dashboard or plain print."""
        if dashboard_active and dashboard:
            dashboard.log(msg)
        else:
            print(msg, flush=True)
        log.info(msg.strip())

    # --- Run phases inside dashboard context ---
    async def _run_phases() -> tuple[list[RunResult], list[CodeTaskResult]]:
        # --- Phase 2: Build indexes for conditions that need them ---
        if state:
            state.set_phase(Phase.INDEX_BUILD)

        for strategy in strategies_to_build:
            strategy_name = strategy.value
            _log_phase(f"\n--- Building {strategy_name.upper()} index ---")
            reset_repo(repo_dir)
            on_event = _callback(strategy_name.upper(), "index")
            result = await build_index(strategy, repo_dir, model=model, on_event=on_event)
            save_index_build_result(result, strategy_name, index_dir)

            if index_file.exists():
                # Save a copy of the index
                shutil.copy2(index_file, index_dir / f"{strategy_name}_index.json")
                log.info(
                    "%s index: %d concepts, %d files, $%.4f, %.1fs",
                    strategy_name.upper(), result.concepts_created, result.files_indexed,
                    result.total_cost_usd, result.wall_clock_secs,
                )
                # For concept_index condition, also save tagged files state
                if strategy == Condition.CONCEPT_INDEX:
                    diff_proc = subprocess.run(
                        ["git", "diff", "--stat"],
                        cwd=repo_dir, capture_output=True, text=True,
                    )
                    if diff_proc.returncode == 0 and diff_proc.stdout.strip():
                        (index_dir / "concept_index_tagged_diff.txt").write_text(diff_proc.stdout)
            else:
                log.warning("%s index was not written to disk!", strategy_name.upper())

        if build_indexes_only:
            return [], []

        # --- Phase 3: Navigation matrix ---
        all_results: list[RunResult] = []

        if not skip_navigation:
            if state:
                state.set_phase(Phase.NAVIGATION)

            for condition in conditions:
                _log_phase(f"\n{'='*60}")
                _log_phase(f"  Condition: {condition.value.upper()}  ({len(questions)} questions x {reps} reps)")
                _log_phase(f"{'='*60}")

                # Reset repo to pristine state, then set up the right environment
                reset_repo(repo_dir)
                _setup_condition(condition, index_dir, index_file, repo_dir)

                cond_results = await _run_condition(
                    condition, questions, reps, model, max_turns, max_parallel, repo_dir,
                    runs_dir=runs_dir,
                    callback_factory=_callback,
                )
                all_results.extend(cond_results)

                # Condition summary
                n_ok = sum(1 for r in cond_results if not r.is_error)
                n_err = sum(1 for r in cond_results if r.is_error)
                cost = sum(r.total_cost_usd for r in cond_results)
                _log_phase(f"  >> {condition.value}: {n_ok} OK, {n_err} errors, ${cost:.4f} total")
        else:
            log.info("Skipping navigation runs (--skip-navigation)")

        # --- Phase 4: Code tasks (sequential per condition) ---
        all_code_results: list[CodeTaskResult] = []

        if code_tasks and not skip_code_tasks:
            if state:
                state.set_phase(Phase.CODE_TASKS)

            log.info("=== Phase 4: Code Tasks (%d tasks x %d conditions x %d reps) ===",
                     len(code_tasks), len(conditions), reps)

            for condition in conditions:
                _log_phase(f"\n{'='*60}")
                _log_phase(f"  Code Tasks — Condition: {condition.value.upper()}")
                _log_phase(f"{'='*60}")

                for task in code_tasks:
                    for rep in range(reps):
                        label = f"code/{task.id}/{condition.value}/r{rep}"
                        on_event = _callback(label, "code")

                        # Reset repo, set up condition, then commit baseline
                        # so _capture_diff only sees the agent's changes
                        reset_repo(repo_dir)
                        _setup_condition(condition, index_dir, index_file, repo_dir)

                        # Apply setup patch if present
                        if task.setup_patch:
                            _apply_patch(task.setup_patch, repo_dir)

                        # Commit condition setup + patch as baseline
                        subprocess.run(
                            ["git", "add", "-A"],
                            cwd=repo_dir, capture_output=True,
                        )
                        subprocess.run(
                            ["git", "commit", "-m", "baseline: condition setup", "--allow-empty"],
                            cwd=repo_dir, capture_output=True,
                        )

                        # Run agent
                        run_result = await run_code_session(
                            task=task,
                            condition=condition,
                            rep=rep,
                            repo_path=repo_dir,
                            model=model,
                            max_turns=max_turns,
                            on_event=on_event,
                        )

                        # Capture diff
                        diff_text, files_changed = _capture_diff(repo_dir)

                        # Run verification
                        v_passed, v_output, v_exit = _run_verification(
                            task.verification.command,
                            repo_dir,
                            task.verification.timeout_secs,
                        )

                        # Update dashboard with verification status
                        v_status = "PASS" if v_passed else "FAIL"
                        if state:
                            state.update_code_result(label, v_status, 0.0)
                            if dashboard:
                                dashboard.refresh()

                        # LLM judge scoring
                        try:
                            judge_result = await judge_solution(
                                task, diff_text, v_passed, v_output,
                            )
                            judge_score = judge_result.score
                            judge_breakdown = judge_result.breakdown
                            judge_reasoning = judge_result.reasoning
                            judge_cost = judge_result.cost_usd
                        except Exception as exc:
                            log.warning("LLM judge failed for %s: %s", task.id, exc)
                            judge_score = 0.0
                            judge_breakdown = {"correctness": 0.0, "completeness": 0.0, "code_quality": 0.0}
                            judge_reasoning = f"Judge error: {exc}"
                            judge_cost = 0.0

                        # Update dashboard with judge score
                        if state:
                            state.update_code_result(label, v_status, judge_score)
                            if dashboard:
                                dashboard.refresh()

                        code_result = CodeTaskResult(
                            task_id=task.id,
                            task_type=task.type,
                            condition=condition.value,
                            rep=rep,
                            model=model,
                            transcript=run_result.transcript,
                            agent_diff=diff_text,
                            files_changed=files_changed,
                            verification_passed=v_passed,
                            verification_output=v_output[:5000],
                            verification_exit_code=v_exit,
                            llm_judge_score=judge_score,
                            llm_judge_breakdown=judge_breakdown,
                            llm_judge_reasoning=judge_reasoning,
                            wall_clock_secs=run_result.wall_clock_secs,
                            input_tokens=run_result.input_tokens,
                            output_tokens=run_result.output_tokens,
                            total_cost_usd=run_result.total_cost_usd + judge_cost,
                            usage=run_result.usage,
                            is_error=run_result.is_error,
                            error_msg=run_result.error_msg,
                        )
                        all_code_results.append(code_result)
                        _save_code_task_result(code_result, code_runs_dir)

                        _log_phase(
                            f"  >> {task.id} {condition.value} r{rep}: "
                            f"verify={v_status}  judge={judge_score:.2f}  "
                            f"${run_result.total_cost_usd:.4f}  "
                            f"{run_result.wall_clock_secs:.1f}s"
                        )
        elif skip_code_tasks:
            log.info("Skipping code tasks (--skip-code-tasks)")

        return all_results, all_code_results

    # --- Execute with or without dashboard context ---
    try:
        if dashboard_active and dashboard:
            with dashboard:
                all_results, all_code_results = await _run_phases()
        else:
            all_results, all_code_results = await _run_phases()

        if state:
            state.set_phase(Phase.COMPLETE)
    finally:
        # Clean up file handler
        logging.getLogger().removeHandler(file_handler)
        file_handler.close()

    # Cleanup
    if index_file.exists():
        index_file.unlink()

    if build_indexes_only:
        _update_latest_symlink(run_dir)
        log.info("Index build complete. Skipping navigation runs.")
        return [], [], run_dir

    _update_latest_symlink(run_dir)
    total_runs = len(all_results) + len(all_code_results)
    log.info("=== All %d runs complete (%d nav + %d code) ===",
             total_runs, len(all_results), len(all_code_results))
    return all_results, all_code_results, run_dir


def _setup_condition(
    condition: Condition,
    index_dir: Path,
    index_file: Path,
    repo_dir: Path,
) -> None:
    """Set up the repo environment for a given condition."""
    if condition == Condition.BARE:
        pass  # pristine — no index file, no tags

    elif condition == Condition.TOP_DOWN:
        src = index_dir / "top_down_index.json"
        if src.exists():
            shutil.copy2(src, index_file)
        else:
            log.error("No top_down index found — running as bare")

    elif condition == Condition.BOTTOM_UP:
        src = index_dir / "bottom_up_index.json"
        if src.exists():
            shutil.copy2(src, index_file)
        else:
            log.error("No bottom_up index found — running as bare")

    elif condition == Condition.CONCEPT_INDEX:
        src = index_dir / "concept_index_index.json"
        if src.exists():
            shutil.copy2(src, index_file)
            _apply_tags_from_index(index_file, repo_dir)
        else:
            log.error("No concept_index index found — running as bare")


def _apply_patch(patch_content: str, repo_dir: Path) -> None:
    """Apply a patch/diff to the repo. Falls back to writing if git apply fails."""
    try:
        proc = subprocess.run(
            ["git", "apply", "--allow-empty", "-"],
            input=patch_content,
            cwd=repo_dir,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            log.info("Applied setup patch via git apply")
        else:
            log.warning("git apply failed: %s", proc.stderr[:200])
    except Exception as exc:
        log.warning("Failed to apply patch: %s", exc)


def _save_code_task_result(result: CodeTaskResult, code_runs_dir: Path) -> Path:
    """Save a CodeTaskResult as JSON."""
    code_runs_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{result.task_id}_{result.condition}_rep{result.rep}.json"
    path = code_runs_dir / fname
    path.write_text(json.dumps(result.to_dict(), indent=2))
    return path


def _apply_tags_from_index(index_path: Path, repo_dir: Path) -> None:
    """Apply @concept tags to source files based on the concept index.

    Reads the index and uses concept_index.tagger to write headers.
    """
    from concept_index.tagger import write_file_header

    try:
        idx = json.loads(index_path.read_text())
    except (json.JSONDecodeError, OSError):
        log.warning("Could not read index for tagging: %s", index_path)
        return

    concepts = idx.get("concepts", {})
    file_index = idx.get("file_index", {})
    tagged = 0

    for file_path_str, concept_names in file_index.items():
        full_path = repo_dir / file_path_str
        if not full_path.exists():
            continue
        if not concept_names:
            continue

        primary_concept = concept_names[0]
        concept_data = concepts.get(primary_concept, {})
        docs = concept_data.get("docs", [])
        related = concept_data.get("related", [])

        if write_file_header(full_path, primary_concept, docs=docs, related=related):
            tagged += 1

    log.info("Tagged %d files with @concept headers.", tagged)
