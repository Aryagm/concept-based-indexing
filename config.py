"""Data structures, questions, and experiment configuration."""

from __future__ import annotations

import yaml
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable

# Callback signature: receives a dict describing what just happened.
# Keys: "type" (str), plus type-specific fields.
EventCallback = Callable[[dict], None] | None


class Condition(str, Enum):
    BARE = "bare"
    TOP_DOWN = "top_down"
    BOTTOM_UP = "bottom_up"
    CONCEPT_INDEX = "concept_index"


@dataclass
class Question:
    id: str
    text: str
    target_files: list[str]  # Exact relative paths from repo root


@dataclass
class ToolEvent:
    """Every tool invocation observed during a session."""
    index: int               # Sequential position (0-based)
    timestamp: float         # Seconds since session start
    tool_name: str           # "Read", "Glob", "Grep", "Bash", etc.
    tool_input: dict         # Full input dict from ToolUseBlock
    file_path: str | None    # Extracted file path (if applicable)

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "timestamp": round(self.timestamp, 3),
            "tool_name": self.tool_name,
            "tool_input": self.tool_input,
            "file_path": self.file_path,
        }


@dataclass
class MessageEvent:
    """Every message exchanged during a session."""
    index: int               # Sequential position
    timestamp: float         # Seconds since session start
    role: str                # "assistant" | "user" | "system" | "result"
    content_type: str        # "text" | "tool_use" | "tool_result"
    content: str | dict      # Text string or tool use/result dict

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "timestamp": round(self.timestamp, 3),
            "role": self.role,
            "content_type": self.content_type,
            "content": self.content,
        }


@dataclass
class SessionTranscript:
    """Complete record of a single agent session."""
    messages: list[MessageEvent] = field(default_factory=list)
    tool_events: list[ToolEvent] = field(default_factory=list)
    total_turns: int = 0

    def to_dict(self) -> dict:
        return {
            "messages": [m.to_dict() for m in self.messages],
            "tool_events": [t.to_dict() for t in self.tool_events],
            "total_turns": self.total_turns,
        }


@dataclass
class RunResult:
    question_id: str
    condition: str
    rep: int
    model: str
    transcript: SessionTranscript
    answer_files: list[str]
    wall_clock_secs: float
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    usage: dict  # Full usage dict from SDK (may include cache tokens etc.)
    is_error: bool
    error_msg: str

    def to_dict(self) -> dict:
        return {
            "metadata": {
                "question_id": self.question_id,
                "condition": self.condition,
                "rep": self.rep,
                "model": self.model,
                "timestamp": __import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ).isoformat(),
            },
            "transcript": self.transcript.to_dict(),
            "answer_files": self.answer_files,
            "cost": {
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_cost_usd": round(self.total_cost_usd, 6),
                "wall_clock_secs": round(self.wall_clock_secs, 2),
            },
            "usage": self.usage,
            "is_error": self.is_error,
            "error_msg": self.error_msg,
        }


@dataclass
class RunMetrics:
    """Computed from RunResult — derived, not collected."""
    question_id: str
    condition: str
    rep: int
    # Primary
    tool_calls_to_first_target: int | None  # None = never found
    # Secondary
    total_tool_calls: int
    total_read_calls: int
    total_grep_calls: int
    total_glob_calls: int
    target_precision: float          # target reads / total reads
    success: bool                    # found ALL targets in answer_files
    partial_success: float           # fraction found
    files_read: list[str]            # all files the agent Read
    wasted_reads: int                # reads that didn't hit any target
    # Cost
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    wall_clock_secs: float
    total_turns: int


@dataclass
class VerificationConfig:
    """Shell command to run after agent finishes a code task."""
    command: str              # shell command to run (exit 0 = pass)
    timeout_secs: int = 120


@dataclass
class CodeTask:
    """A code-writing benchmark task (bug fix or feature addition)."""
    id: str
    type: str                 # "bug_fix" | "feature"
    text: str                 # task description for the agent
    hint_files: list[str]     # files likely involved (for analysis, not scoring)
    verification: VerificationConfig
    setup_patch: str | None = None       # diff to apply before agent starts
    golden_diff: str | None = None       # reference solution for LLM judge
    scoring_rubric: str | None = None    # criteria for LLM judge
    max_files_changed: int = 5


@dataclass
class CodeTaskResult:
    """Complete result from a single code task agent session."""
    task_id: str
    task_type: str            # "bug_fix" | "feature"
    condition: str
    rep: int
    model: str
    transcript: SessionTranscript
    agent_diff: str           # git diff after agent finishes
    files_changed: list[str]
    verification_passed: bool
    verification_output: str
    verification_exit_code: int
    llm_judge_score: float    # 0.0–1.0 composite
    llm_judge_breakdown: dict # {correctness, completeness, code_quality}
    llm_judge_reasoning: str
    wall_clock_secs: float
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    usage: dict
    is_error: bool
    error_msg: str

    def to_dict(self) -> dict:
        return {
            "metadata": {
                "task_id": self.task_id,
                "task_type": self.task_type,
                "condition": self.condition,
                "rep": self.rep,
                "model": self.model,
                "timestamp": __import__("datetime").datetime.now(
                    __import__("datetime").timezone.utc
                ).isoformat(),
            },
            "transcript": self.transcript.to_dict(),
            "agent_diff": self.agent_diff,
            "files_changed": self.files_changed,
            "verification": {
                "passed": self.verification_passed,
                "output": self.verification_output,
                "exit_code": self.verification_exit_code,
            },
            "llm_judge": {
                "score": self.llm_judge_score,
                "breakdown": self.llm_judge_breakdown,
                "reasoning": self.llm_judge_reasoning,
            },
            "cost": {
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_cost_usd": round(self.total_cost_usd, 6),
                "wall_clock_secs": round(self.wall_clock_secs, 2),
            },
            "usage": self.usage,
            "is_error": self.is_error,
            "error_msg": self.error_msg,
        }


@dataclass
class CodeTaskMetrics:
    """Computed metrics for a single code task run."""
    task_id: str
    task_type: str
    condition: str
    rep: int
    verification_passed: bool
    llm_judge_score: float
    correctness_score: float
    completeness_score: float
    code_quality_score: float
    total_tool_calls: int
    total_write_calls: int
    total_edit_calls: int
    total_read_calls: int
    files_changed: int
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    wall_clock_secs: float
    total_turns: int


@dataclass
class IndexBuildResult:
    strategy: str
    input_tokens: int
    output_tokens: int
    total_cost_usd: float
    wall_clock_secs: float
    concepts_created: int
    files_indexed: int
    transcript: SessionTranscript

    def to_dict(self) -> dict:
        return {
            "strategy": self.strategy,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "wall_clock_secs": round(self.wall_clock_secs, 2),
            "concepts_created": self.concepts_created,
            "files_indexed": self.files_indexed,
            "transcript": self.transcript.to_dict(),
        }


# --- Experiment configuration ---

DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_MAX_TURNS = 25
DEFAULT_REPS = 2
DEFAULT_MAX_PARALLEL = 6

QUESTIONS: list[Question] = [
    Question(
        id="q1_part_model",
        text="Where is the Part model class defined, including its fields and methods?",
        target_files=["src/backend/InvenTree/part/models.py"],
    ),
    Question(
        id="q2_part_api",
        text=(
            "Which files handle the Part REST API — both the endpoint definitions"
            " and the data serialization?"
        ),
        target_files=[
            "src/backend/InvenTree/part/api.py",
            "src/backend/InvenTree/part/serializers.py",
        ],
    ),
    Question(
        id="q3_stock_tracking",
        text=(
            "Where is the StockItem model that tracks individual inventory items,"
            " their quantities, and locations?"
        ),
        target_files=["src/backend/InvenTree/stock/models.py"],
    ),
    Question(
        id="q4_permissions",
        text="Where are the permission and access control rules defined for the application?",
        target_files=[
            "src/backend/InvenTree/InvenTree/permissions.py",
            "src/backend/InvenTree/users/permissions.py",
        ],
    ),
    Question(
        id="q5_notifications",
        text=(
            "Where is the notification system implemented — the data models for"
            " storing notifications and the logic for dispatching them?"
        ),
        target_files=[
            "src/backend/InvenTree/common/models.py",
            "src/backend/InvenTree/common/notifications.py",
        ],
    ),
    Question(
        id="q6_report_labels",
        text=(
            "Where are label and report template definitions stored and the"
            " API endpoints that generate them?"
        ),
        target_files=[
            "src/backend/InvenTree/report/models.py",
            "src/backend/InvenTree/report/api.py",
        ],
    ),
    Question(
        id="q7_frontend_part",
        text=(
            "Where is the React component that renders the detailed view of a"
            " single part, and the table component for parametric part data?"
        ),
        target_files=[
            "src/frontend/src/pages/part/PartDetail.tsx",
            "src/frontend/src/tables/part/ParametricPartTable.tsx",
        ],
    ),
    Question(
        id="q8_plugin_system",
        text=(
            "Where is the plugin system architecture — the plugin data model,"
            " the registry that manages loaded plugins, and the plugin API endpoints?"
        ),
        target_files=[
            "src/backend/InvenTree/plugin/models.py",
            "src/backend/InvenTree/plugin/registry.py",
            "src/backend/InvenTree/plugin/api.py",
        ],
    ),
]

# Default conditions for the v2 experiment
DEFAULT_CONDITIONS: list[Condition] = [Condition.BARE, Condition.CONCEPT_INDEX]


@dataclass
class BenchmarkConfig:
    """Configuration loaded from a YAML benchmark file."""
    repo_url: str
    repo_ref: str | None
    questions: list[Question]
    code_tasks: list[CodeTask] = field(default_factory=list)
    source_path: Path | None = None  # path to the YAML file

    @classmethod
    def from_yaml(cls, path: str | Path) -> "BenchmarkConfig":
        """Load a benchmark config from a YAML file."""
        path = Path(path)
        with open(path) as f:
            data = yaml.safe_load(f)

        repo = data["repo"]
        questions = [
            Question(
                id=q["id"],
                text=q["text"],
                target_files=q["target_files"],
            )
            for q in data.get("questions", [])
        ]

        code_tasks = []
        for ct in data.get("code_tasks", []):
            v = ct.get("verification", {})
            code_tasks.append(CodeTask(
                id=ct["id"],
                type=ct["type"],
                text=ct["text"],
                hint_files=ct.get("hint_files", []),
                verification=VerificationConfig(
                    command=v["command"],
                    timeout_secs=v.get("timeout_secs", 120),
                ),
                setup_patch=ct.get("setup_patch"),
                golden_diff=ct.get("golden_diff"),
                scoring_rubric=ct.get("scoring_rubric"),
                max_files_changed=ct.get("max_files_changed", 5),
            ))

        return cls(
            repo_url=repo["url"],
            repo_ref=repo.get("ref"),
            questions=questions,
            code_tasks=code_tasks,
            source_path=path,
        )


@dataclass
class ExperimentMeta:
    """Frozen config written to config.json at the start of each run."""
    started_at: str
    benchmark: str
    repo_url: str
    repo_ref: str | None
    conditions: list[str]
    model: str
    reps: int
    max_parallel: int
    questions: list[str]
    code_tasks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at,
            "benchmark": self.benchmark,
            "repo_url": self.repo_url,
            "repo_ref": self.repo_ref,
            "conditions": self.conditions,
            "model": self.model,
            "reps": self.reps,
            "max_parallel": self.max_parallel,
            "questions": self.questions,
            "code_tasks": self.code_tasks,
        }
