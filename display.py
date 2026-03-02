"""Rich Live dashboard for experiment runner.

Keeps all Rich rendering logic separate from experiment orchestration.
Falls back gracefully when Rich is unavailable or terminal is non-interactive.
"""

from __future__ import annotations

import enum
import logging
import threading
import time
from dataclasses import dataclass, field

from config import CodeTaskResult, Condition, EventCallback, RunResult

log = logging.getLogger(__name__)


def is_rich_available() -> bool:
    """Check if Rich is installed and terminal is interactive."""
    try:
        import rich  # noqa: F401
        from rich.console import Console
        console = Console()
        return console.is_terminal
    except ImportError:
        return False


# ---------------------------------------------------------------------------
# Phase tracking
# ---------------------------------------------------------------------------

class Phase(enum.Enum):
    SETUP = "Setup"
    INDEX_BUILD = "Index Build"
    NAVIGATION = "Navigation"
    CODE_TASKS = "Code Tasks"
    COMPLETE = "Complete"


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

@dataclass
class SessionState:
    """Per-session mutable state."""
    label: str
    session_type: str  # "nav", "code", "index"
    started_at: float  # monotonic time
    tool_calls: int = 0
    last_tool: str = ""
    last_summary: str = ""
    status: str = "RUN"  # RUN, DONE, ERROR
    cost: float = 0.0
    verify_status: str | None = None  # PASS/FAIL for code tasks
    judge_score: float | None = None
    ended_at: float | None = None


class DashboardState:
    """Thread-safe container for all mutable dashboard state."""

    def __init__(
        self,
        model: str,
        conditions: list[Condition],
        total_nav: int,
        total_code: int,
        total_index: int,
    ):
        self._lock = threading.Lock()
        self.model = model
        self.conditions = conditions
        self.total_nav = total_nav
        self.total_code = total_code
        self.total_index = total_index

        self.phase = Phase.SETUP
        self.completed_nav = 0
        self.completed_code = 0
        self.completed_index = 0
        self.errors = 0
        self.total_cost = 0.0
        self.start_time = time.monotonic()
        self.sessions: dict[str, SessionState] = {}

    @property
    def total_sessions(self) -> int:
        return self.total_nav + self.total_code + self.total_index

    @property
    def completed_sessions(self) -> int:
        return self.completed_nav + self.completed_code + self.completed_index

    def set_phase(self, phase: Phase) -> None:
        with self._lock:
            self.phase = phase

    def start_session(self, label: str, session_type: str) -> None:
        with self._lock:
            self.sessions[label] = SessionState(
                label=label,
                session_type=session_type,
                started_at=time.monotonic(),
            )

    def update_tool_call(self, label: str, tool: str, summary: str) -> None:
        with self._lock:
            s = self.sessions.get(label)
            if s:
                s.tool_calls += 1
                s.last_tool = tool
                s.last_summary = summary

    def mark_error(self, label: str) -> None:
        with self._lock:
            s = self.sessions.get(label)
            if s:
                s.status = "ERROR"
            self.errors += 1

    def end_session(self, label: str, cost: float, session_type: str) -> None:
        with self._lock:
            s = self.sessions.get(label)
            if s:
                s.status = "DONE"
                s.cost = cost
                s.ended_at = time.monotonic()
            self.total_cost += cost
            if session_type == "nav":
                self.completed_nav += 1
            elif session_type == "code":
                self.completed_code += 1
            elif session_type == "index":
                self.completed_index += 1

    def update_code_result(
        self, label: str, verify_status: str, judge_score: float
    ) -> None:
        with self._lock:
            s = self.sessions.get(label)
            if s:
                s.verify_status = verify_status
                s.judge_score = judge_score

    def remove_session(self, label: str) -> None:
        with self._lock:
            self.sessions.pop(label, None)

    def snapshot(self) -> dict:
        """Return a consistent snapshot of state for rendering."""
        with self._lock:
            return {
                "phase": self.phase,
                "model": self.model,
                "total_sessions": self.total_sessions,
                "completed": self.completed_sessions,
                "completed_nav": self.completed_nav,
                "completed_code": self.completed_code,
                "completed_index": self.completed_index,
                "errors": self.errors,
                "total_cost": self.total_cost,
                "elapsed": time.monotonic() - self.start_time,
                "total_nav": self.total_nav,
                "total_code": self.total_code,
                "total_index": self.total_index,
                "sessions": {
                    k: SessionState(
                        label=v.label,
                        session_type=v.session_type,
                        started_at=v.started_at,
                        tool_calls=v.tool_calls,
                        last_tool=v.last_tool,
                        last_summary=v.last_summary,
                        status=v.status,
                        cost=v.cost,
                        verify_status=v.verify_status,
                        judge_score=v.judge_score,
                        ended_at=v.ended_at,
                    )
                    for k, v in self.sessions.items()
                },
            }


# ---------------------------------------------------------------------------
# Dashboard renderer
# ---------------------------------------------------------------------------

class ExperimentDashboard:
    """Context manager wrapping Rich Live for real-time experiment display."""

    def __init__(self, state: DashboardState):
        self.state = state
        self._live = None

    def __enter__(self):
        from rich.live import Live
        from rich.console import Console

        self._console = Console()
        self._live = Live(
            self._build_display(),
            console=self._console,
            refresh_per_second=4,
            transient=True,
        )
        self._live.__enter__()
        return self

    def __exit__(self, *args):
        if self._live:
            self._live.__exit__(*args)

    def refresh(self) -> None:
        if self._live:
            self._live.update(self._build_display())

    def log(self, msg: str) -> None:
        """Print a message above the live display (scroll log)."""
        if self._live:
            self._live.console.print(msg)

    def _build_display(self):
        from rich.console import Group
        from rich.panel import Panel
        from rich.progress_bar import ProgressBar
        from rich.table import Table
        from rich.text import Text

        snap = self.state.snapshot()

        # --- Header panel ---
        phase = snap["phase"]
        total = snap["total_sessions"]
        completed = snap["completed"]
        cost = snap["total_cost"]
        elapsed = snap["elapsed"]
        model = snap["model"]

        mins = int(elapsed) // 60
        secs = int(elapsed) % 60
        time_str = f"{mins}m {secs:02d}s"

        # Build progress description based on current phase
        if phase == Phase.INDEX_BUILD:
            progress_desc = f"Index Build: {snap['completed_index']}/{snap['total_index']}"
        elif phase == Phase.NAVIGATION:
            progress_desc = f"Navigation: {snap['completed_nav']}/{snap['total_nav']}"
        elif phase == Phase.CODE_TASKS:
            progress_desc = f"Code Tasks: {snap['completed_code']}/{snap['total_code']}"
        else:
            progress_desc = phase.value

        header_lines = Text()
        header_lines.append(f"  Model: {model}   {progress_desc}\n", style="bold")
        header_lines.append(f"  {completed}/{total} done   ${cost:.2f}   {time_str}")
        if snap["errors"]:
            header_lines.append(f"   ({snap['errors']} errors)", style="red")
        header_lines.append("\n")

        # Progress bar
        from rich.columns import Columns
        from rich.padding import Padding

        bar = ProgressBar(total=max(total, 1), completed=completed, width=50)
        bar_suffix = Text(f"  {completed}/{total}")
        bar_row = Columns([Text("  "), bar, bar_suffix], expand=False, padding=(0, 0))

        header = Panel(
            Group(header_lines, bar_row),
            title="Concept Tagging Benchmark",
            border_style="blue",
        )

        # --- Sessions table ---
        now = time.monotonic()
        sessions = snap["sessions"]

        table = Table(
            title="Active Sessions",
            show_header=True,
            header_style="bold",
            border_style="dim",
            expand=True,
            padding=(0, 1),
        )
        table.add_column("Session", style="cyan", min_width=24)
        table.add_column("Status", width=7, justify="center")
        table.add_column("Tools", width=5, justify="right")
        table.add_column("Last Action", min_width=30, max_width=50, no_wrap=True)
        table.add_column("Time", width=6, justify="right")
        table.add_column("Cost", width=7, justify="right")

        # Add verify/judge columns when in code tasks phase
        if phase == Phase.CODE_TASKS:
            table.add_column("Verify", width=6, justify="center")
            table.add_column("Judge", width=6, justify="right")

        # Sort: running first, then by start time
        sorted_sessions = sorted(
            sessions.values(),
            key=lambda s: (s.status != "RUN", s.started_at),
        )

        # Only show sessions that are still running or finished recently (3s)
        for s in sorted_sessions:
            if s.status == "RUN":
                session_elapsed = now - s.started_at
                status = Text("● RUN", style="green")
            elif s.status == "ERROR":
                session_elapsed = (s.ended_at or now) - s.started_at
                status = Text("✗ ERR", style="red")
            else:  # DONE
                if s.ended_at and (now - s.ended_at) > 3.0:
                    continue  # Fade out completed sessions after 3s
                session_elapsed = (s.ended_at or now) - s.started_at
                status = Text("✓ DONE", style="dim green")

            time_display = f"{session_elapsed:.0f}s"
            cost_display = f"${s.cost:.3f}" if s.cost > 0 else ""

            last_action = ""
            if s.last_tool:
                summary = s.last_summary
                if len(summary) > 45:
                    summary = summary[:42] + "..."
                last_action = f"{s.last_tool} {summary}"

            row = [s.label, status, str(s.tool_calls), last_action, time_display, cost_display]

            if phase == Phase.CODE_TASKS:
                verify = ""
                judge = ""
                if s.verify_status:
                    verify = Text(s.verify_status, style="green" if s.verify_status == "PASS" else "red")
                if s.judge_score is not None:
                    judge = f"{s.judge_score:.2f}"
                row.extend([verify, judge])

            table.add_row(*row)

        if not sorted_sessions or all(
            s.status != "RUN" and s.ended_at and (now - s.ended_at) > 3.0
            for s in sorted_sessions
        ):
            table.add_row("(waiting...)", "", "", "", "", "", **(
                {} if phase != Phase.CODE_TASKS else {}
            ))

        return Group(header, table)


# ---------------------------------------------------------------------------
# Callback factory
# ---------------------------------------------------------------------------

def make_dashboard_callback(
    state: DashboardState,
    dashboard: ExperimentDashboard,
    label: str,
    session_type: str = "nav",
) -> EventCallback:
    """Return an EventCallback that drives both dashboard state and file logging."""

    def _on_event(event: dict) -> None:
        etype = event.get("type", "")

        if etype == "session_start":
            state.start_session(label, session_type)
            log.info("[%s] START  %s", label, event.get("model", ""))

        elif etype == "tool_call":
            tool = event.get("tool", "?")
            summary = event.get("input_summary", "")
            state.update_tool_call(label, tool, summary)
            log.info("[%s] tool_call  #%s %s %s", label, event.get("tool_index", ""), tool, summary)

        elif etype == "text":
            text = event.get("text", "").replace("\n", " ").strip()
            if text:
                log.info("[%s] text  %s", label, text[:120])

        elif etype == "error":
            err = event.get("error", "")
            state.mark_error(label)
            log.warning("[%s] ERROR  %s", label, err[:200])

        elif etype == "session_end":
            cost = event.get("cost", 0)
            state.end_session(label, cost, session_type)

            parts = [
                f'{event.get("tool_calls", 0)} calls',
                f'${cost:.4f}',
                f'{event.get("elapsed", 0):.1f}s',
            ]
            if event.get("is_error"):
                parts.append("ERROR")
            summary = "  ".join(parts)

            dashboard.log(f"  [{label}] DONE  {summary}")
            log.info("[%s] DONE  %s", label, summary)

            # Schedule removal of session from table after 3s
            # (the display loop handles fading via ended_at timestamp)

        # Don't call dashboard.refresh() here — Rich Live auto-refreshes
        # at refresh_per_second rate. Manual refresh on every event causes
        # frame stacking in terminals that don't support cursor movement.

    return _on_event


# ---------------------------------------------------------------------------
# Final summary (Rich tables)
# ---------------------------------------------------------------------------

def print_final_summary(
    nav_results: list[RunResult],
    code_results: list[CodeTaskResult],
    run_dir,
) -> None:
    """Print a Rich-formatted final summary after experiment completes."""
    try:
        from rich.console import Console
        from rich.table import Table
        from rich.panel import Panel
        from rich.text import Text
    except ImportError:
        return  # Silently skip if Rich not available

    console = Console()
    console.print()

    # Navigation summary
    if nav_results:
        nav_table = Table(title="Navigation Results", show_header=True, header_style="bold")
        nav_table.add_column("Condition", style="cyan")
        nav_table.add_column("Runs", justify="right")
        nav_table.add_column("Errors", justify="right")
        nav_table.add_column("Avg Tools", justify="right")
        nav_table.add_column("Avg Time", justify="right")
        nav_table.add_column("Total Cost", justify="right")

        # Group by condition
        by_cond: dict[str, list[RunResult]] = {}
        for r in nav_results:
            by_cond.setdefault(r.condition, []).append(r)

        for cond, results in sorted(by_cond.items()):
            n = len(results)
            n_err = sum(1 for r in results if r.is_error)
            avg_tools = sum(len(r.transcript.tool_events) for r in results) / n
            avg_time = sum(r.wall_clock_secs for r in results) / n
            cost = sum(r.total_cost_usd for r in results)
            err_style = "red" if n_err > 0 else ""
            nav_table.add_row(
                cond,
                str(n),
                Text(str(n_err), style=err_style),
                f"{avg_tools:.1f}",
                f"{avg_time:.1f}s",
                f"${cost:.4f}",
            )

        console.print(nav_table)

    # Code task summary
    if code_results:
        console.print()
        code_table = Table(title="Code Task Results", show_header=True, header_style="bold")
        code_table.add_column("Task", style="cyan")
        code_table.add_column("Condition")
        code_table.add_column("Rep", justify="right")
        code_table.add_column("Verify", justify="center")
        code_table.add_column("Judge", justify="right")
        code_table.add_column("Tools", justify="right")
        code_table.add_column("Time", justify="right")
        code_table.add_column("Cost", justify="right")

        for r in code_results:
            v_text = Text("PASS", style="green") if r.verification_passed else Text("FAIL", style="red")
            code_table.add_row(
                r.task_id,
                r.condition,
                str(r.rep),
                v_text,
                f"{r.llm_judge_score:.2f}",
                str(len(r.transcript.tool_events)),
                f"{r.wall_clock_secs:.1f}s",
                f"${r.total_cost_usd:.4f}",
            )

        console.print(code_table)

    # Totals
    nav_cost = sum(r.total_cost_usd for r in nav_results)
    code_cost = sum(r.total_cost_usd for r in code_results)
    total_cost = nav_cost + code_cost
    nav_errors = sum(1 for r in nav_results if r.is_error)
    code_errors = sum(1 for r in code_results if r.is_error)

    console.print()
    console.print(Panel(
        f"[bold]{len(nav_results)}[/bold] nav runs ({nav_errors} errors)  ·  "
        f"[bold]{len(code_results)}[/bold] code runs ({code_errors} errors)  ·  "
        f"[bold green]${total_cost:.4f}[/bold green] total cost\n"
        f"Run directory: {run_dir}",
        title="Summary",
        border_style="green",
    ))
