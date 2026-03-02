"""Run agent sessions via claude-agent-sdk with full event capture."""

from __future__ import annotations

import re
import time
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    SystemMessage,
    UserMessage,
)
from claude_agent_sdk.types import TextBlock, ToolResultBlock, ToolUseBlock

from config import (
    CodeTask,
    CodeTaskResult,
    Condition,
    EventCallback,
    MessageEvent,
    Question,
    RunResult,
    SessionTranscript,
    ToolEvent,
)


def _build_prompt(question: Question, condition: Condition) -> str:
    base = (
        f"Answer this question about the codebase in the current directory:\n\n"
        f"{question.text}\n\n"
        f"Search the codebase to find the answer."
    )

    if condition == Condition.CONCEPT_INDEX:
        base += (
            f"\n\nThere is a `.concept-index.json` file in the repo root — read it first "
            f"to understand the domain concepts and find relevant files quickly.\n"
            f"Source files may have `@concept` tags in their headers indicating which "
            f"domain concept they belong to. Follow `@related` references to find "
            f"connected files."
        )
    elif condition in (Condition.TOP_DOWN, Condition.BOTTOM_UP):
        base += (
            f"\n\nIf there is a .concept-index.json file in the repo root, "
            f"you may read it to help navigate."
        )

    base += (
        f"\n\nWhen done, end your response with:\n"
        f"ANSWER_FILES:\n"
        f"- path/to/file1.py\n"
        f"- path/to/file2.py"
    )
    return base


def _extract_file_path(tool_name: str, tool_input: dict, repo_path: str) -> str | None:
    """Extract a file path from a tool call, normalizing to repo-relative."""
    raw: str | None = None

    if tool_name == "Read":
        raw = tool_input.get("file_path")
    elif tool_name == "Grep":
        raw = tool_input.get("path")
    elif tool_name == "Glob":
        raw = tool_input.get("path")
    elif tool_name == "Bash":
        cmd = tool_input.get("command", "")
        m = re.search(r'(?:cat|head|tail|less|wc)\s+["\']?([^\s"\'|;]+)', cmd)
        if m:
            raw = m.group(1)

    if raw is None:
        return None

    repo_prefix = repo_path.rstrip("/") + "/"
    if raw.startswith(repo_prefix):
        return raw[len(repo_prefix):]
    elif raw.startswith("/"):
        return raw
    return raw


def _parse_answer_files(text: str) -> list[str]:
    """Parse ANSWER_FILES block from agent output."""
    pattern = r"ANSWER_FILES:\s*\n((?:\s*-\s*.+\n?)+)"
    matches = list(re.finditer(pattern, text))
    if not matches:
        return []

    block = matches[-1].group(1)
    files = []
    for line in block.strip().split("\n"):
        line = line.strip()
        if line.startswith("- "):
            path = line[2:].strip().strip("`").strip("'").strip('"')
            files.append(path)
    return files


def _emit(on_event: EventCallback, event: dict) -> None:
    """Safely call the event callback if provided."""
    if on_event:
        try:
            on_event(event)
        except Exception:
            pass  # Never let display errors crash the experiment


async def run_session(
    question: Question,
    condition: Condition,
    rep: int,
    repo_path: Path,
    model: str = "claude-sonnet-4-20250514",
    max_turns: int = 25,
    on_event: EventCallback = None,
) -> RunResult:
    """Run a single agent navigation session with full event capture."""

    options = ClaudeAgentOptions(
        model=model,
        max_turns=max_turns,
        cwd=str(repo_path),
        permission_mode="bypassPermissions",
        allowed_tools=["Read", "Glob", "Grep", "Bash"],
    )

    transcript = SessionTranscript()
    accumulated_text: list[str] = []
    start_time = time.monotonic()
    repo_str = str(repo_path)

    input_tokens = 0
    output_tokens = 0
    total_cost = 0.0
    usage_dict: dict = {}
    is_error = False
    error_msg = ""

    _emit(on_event, {
        "type": "session_start",
        "question_id": question.id,
        "condition": condition.value,
        "rep": rep,
        "model": model,
    })

    try:
        async with ClaudeSDKClient(options=options) as client:
            prompt = _build_prompt(question, condition)
            await client.query(prompt)

            async for msg in client.receive_response():
                elapsed = time.monotonic() - start_time

                if isinstance(msg, AssistantMessage):
                    if msg.error:
                        is_error = True
                        error_msg = str(msg.error)
                        _emit(on_event, {
                            "type": "error",
                            "elapsed": elapsed,
                            "error": error_msg,
                        })

                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            accumulated_text.append(block.text)
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="text",
                                content=block.text,
                            ))
                            _emit(on_event, {
                                "type": "text",
                                "elapsed": elapsed,
                                "text": block.text[:200],
                            })

                        elif isinstance(block, ToolUseBlock):
                            file_path = _extract_file_path(block.name, block.input, repo_str)
                            transcript.tool_events.append(ToolEvent(
                                index=len(transcript.tool_events),
                                timestamp=elapsed,
                                tool_name=block.name,
                                tool_input=block.input,
                                file_path=file_path,
                            ))
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="tool_use",
                                content={
                                    "name": block.name,
                                    "input": block.input,
                                    "id": block.id,
                                },
                            ))
                            _emit(on_event, {
                                "type": "tool_call",
                                "elapsed": elapsed,
                                "tool": block.name,
                                "file_path": file_path,
                                "input_summary": _summarize_tool_input(block.name, block.input),
                                "tool_index": len(transcript.tool_events) - 1,
                            })

                        elif isinstance(block, ToolResultBlock):
                            content_preview = block.content
                            if isinstance(content_preview, str) and len(content_preview) > 500:
                                content_preview = content_preview[:500] + "...[truncated]"
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="tool_result",
                                content={
                                    "tool_use_id": block.tool_use_id,
                                    "content": content_preview,
                                    "is_error": block.is_error,
                                },
                            ))

                elif isinstance(msg, UserMessage):
                    content = msg.content
                    if isinstance(content, list):
                        for block in content:
                            if isinstance(block, ToolResultBlock):
                                content_preview = block.content
                                if isinstance(content_preview, str) and len(content_preview) > 500:
                                    content_preview = content_preview[:500] + "...[truncated]"
                                transcript.messages.append(MessageEvent(
                                    index=len(transcript.messages),
                                    timestamp=elapsed,
                                    role="user",
                                    content_type="tool_result",
                                    content={
                                        "tool_use_id": block.tool_use_id,
                                        "content": content_preview,
                                        "is_error": block.is_error,
                                    },
                                ))
                    elif isinstance(content, str):
                        transcript.messages.append(MessageEvent(
                            index=len(transcript.messages),
                            timestamp=elapsed,
                            role="user",
                            content_type="text",
                            content=content,
                        ))

                elif isinstance(msg, ResultMessage):
                    transcript.total_turns = msg.num_turns
                    total_cost = msg.total_cost_usd or 0.0
                    usage_dict = msg.usage or {}
                    input_tokens = usage_dict.get("input_tokens", 0)
                    output_tokens = usage_dict.get("output_tokens", 0)
                    if msg.is_error:
                        is_error = True
                        error_msg = msg.result or "Unknown error"

                elif isinstance(msg, SystemMessage):
                    transcript.messages.append(MessageEvent(
                        index=len(transcript.messages),
                        timestamp=elapsed,
                        role="system",
                        content_type="text",
                        content={"subtype": msg.subtype, "data": msg.data},
                    ))

    except Exception as exc:
        is_error = True
        error_msg = f"{type(exc).__name__}: {exc}"
        _emit(on_event, {"type": "error", "elapsed": time.monotonic() - start_time, "error": error_msg})

    wall_clock = time.monotonic() - start_time
    answer_files = _parse_answer_files("\n".join(accumulated_text))

    _emit(on_event, {
        "type": "session_end",
        "elapsed": wall_clock,
        "tool_calls": len(transcript.tool_events),
        "turns": transcript.total_turns,
        "answer_files": answer_files,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost": total_cost,
        "is_error": is_error,
    })

    return RunResult(
        question_id=question.id,
        condition=condition.value,
        rep=rep,
        model=model,
        transcript=transcript,
        answer_files=answer_files,
        wall_clock_secs=wall_clock,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_cost_usd=total_cost,
        usage=usage_dict,
        is_error=is_error,
        error_msg=error_msg,
    )


def _summarize_tool_input(tool_name: str, tool_input: dict) -> str:
    """One-line summary of a tool call for live display."""
    if tool_name == "Read":
        return tool_input.get("file_path", "?")
    elif tool_name == "Grep":
        pattern = tool_input.get("pattern", "?")
        path = tool_input.get("path", ".")
        return f'"{pattern}" in {path}'
    elif tool_name == "Glob":
        pattern = tool_input.get("pattern", "?")
        path = tool_input.get("path", ".")
        return f"{pattern} in {path}"
    elif tool_name == "Bash":
        cmd = tool_input.get("command", "?")
        return cmd[:80] + ("..." if len(cmd) > 80 else "")
    elif tool_name in ("Write", "Edit"):
        return tool_input.get("file_path", "?")
    return str(tool_input)[:80]


# ---------------------------------------------------------------------------
# Code task support
# ---------------------------------------------------------------------------

def _build_code_prompt(task: CodeTask, condition: Condition) -> str:
    """Build the prompt for a code-writing task."""
    base = (
        f"You are working on the codebase in the current directory.\n\n"
        f"**Task**: {task.text}\n\n"
        f"Read the relevant files, understand the code, then make the necessary changes.\n"
        f"You have access to Read, Glob, Grep, Bash, Write, and Edit tools."
    )

    if condition == Condition.CONCEPT_INDEX:
        base += (
            f"\n\nThere is a `.concept-index.json` file in the repo root — read it first "
            f"to understand the domain concepts and find relevant files quickly.\n"
            f"Source files may have `@concept` tags in their headers indicating which "
            f"domain concept they belong to. Follow `@related` references to find "
            f"connected files."
        )
    elif condition in (Condition.TOP_DOWN, Condition.BOTTOM_UP):
        base += (
            f"\n\nIf there is a .concept-index.json file in the repo root, "
            f"you may read it to help navigate."
        )

    base += (
        f"\n\nWhen you have completed all changes, end your response with:\n"
        f"TASK_COMPLETE"
    )
    return base


import subprocess as _subprocess


def _capture_diff(repo_path: Path) -> tuple[str, list[str]]:
    """Capture git diff and list of changed/new files after agent finishes."""
    # Staged + unstaged changes
    diff_proc = _subprocess.run(
        ["git", "diff", "HEAD"],
        cwd=repo_path, capture_output=True, text=True,
    )
    diff_text = diff_proc.stdout if diff_proc.returncode == 0 else ""

    # Untracked files
    untracked_proc = _subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=repo_path, capture_output=True, text=True,
    )
    untracked = [
        f.strip() for f in untracked_proc.stdout.strip().split("\n")
        if f.strip()
    ] if untracked_proc.returncode == 0 else []

    # Changed files (tracked)
    changed_proc = _subprocess.run(
        ["git", "diff", "--name-only", "HEAD"],
        cwd=repo_path, capture_output=True, text=True,
    )
    changed = [
        f.strip() for f in changed_proc.stdout.strip().split("\n")
        if f.strip()
    ] if changed_proc.returncode == 0 else []

    files_changed = sorted(set(changed + untracked))

    # Append untracked file contents to diff
    for f in untracked:
        fp = repo_path / f
        if fp.exists() and fp.is_file():
            try:
                content = fp.read_text()
                diff_text += f"\n--- /dev/null\n+++ b/{f}\n"
                for line in content.split("\n"):
                    diff_text += f"+{line}\n"
            except (OSError, UnicodeDecodeError):
                pass

    return diff_text, files_changed


def _run_verification(
    command: str,
    repo_path: Path,
    timeout: int = 120,
) -> tuple[bool, str, int]:
    """Run a verification command and return (passed, output, exit_code).

    Runs from the project root (so ``benchmarks/verification/*.py`` resolves)
    and passes ``REPO_DIR`` as an env variable so scripts can locate the repo.
    """
    import os

    project_root = Path(__file__).resolve().parent
    env = {**os.environ, "REPO_DIR": str(repo_path)}
    try:
        proc = _subprocess.run(
            command,
            shell=True,
            cwd=project_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = proc.stdout + proc.stderr
        return proc.returncode == 0, output, proc.returncode
    except _subprocess.TimeoutExpired:
        return False, f"Verification timed out after {timeout}s", -1
    except Exception as exc:
        return False, f"Verification error: {exc}", -1


async def run_code_session(
    task: CodeTask,
    condition: Condition,
    rep: int,
    repo_path: Path,
    model: str = "claude-sonnet-4-20250514",
    max_turns: int = 25,
    on_event: EventCallback = None,
) -> RunResult:
    """Run a single code-writing agent session with full event capture.

    Returns a RunResult (same structure as navigation) — the caller handles
    diff capture, verification, and LLM judging separately.
    """

    options = ClaudeAgentOptions(
        model=model,
        max_turns=max_turns,
        cwd=str(repo_path),
        permission_mode="bypassPermissions",
        allowed_tools=["Read", "Glob", "Grep", "Bash", "Write", "Edit"],
    )

    transcript = SessionTranscript()
    accumulated_text: list[str] = []
    start_time = time.monotonic()
    repo_str = str(repo_path)

    input_tokens = 0
    output_tokens = 0
    total_cost = 0.0
    usage_dict: dict = {}
    is_error = False
    error_msg = ""

    _emit(on_event, {
        "type": "session_start",
        "question_id": task.id,
        "condition": condition.value,
        "rep": rep,
        "model": model,
    })

    try:
        async with ClaudeSDKClient(options=options) as client:
            prompt = _build_code_prompt(task, condition)
            await client.query(prompt)

            async for msg in client.receive_response():
                elapsed = time.monotonic() - start_time

                if isinstance(msg, AssistantMessage):
                    if msg.error:
                        is_error = True
                        error_msg = str(msg.error)
                        _emit(on_event, {
                            "type": "error",
                            "elapsed": elapsed,
                            "error": error_msg,
                        })

                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            accumulated_text.append(block.text)
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="text",
                                content=block.text,
                            ))
                            _emit(on_event, {
                                "type": "text",
                                "elapsed": elapsed,
                                "text": block.text[:200],
                            })

                        elif isinstance(block, ToolUseBlock):
                            file_path = _extract_file_path(block.name, block.input, repo_str)
                            transcript.tool_events.append(ToolEvent(
                                index=len(transcript.tool_events),
                                timestamp=elapsed,
                                tool_name=block.name,
                                tool_input=block.input,
                                file_path=file_path,
                            ))
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="tool_use",
                                content={
                                    "name": block.name,
                                    "input": block.input,
                                    "id": block.id,
                                },
                            ))
                            _emit(on_event, {
                                "type": "tool_call",
                                "elapsed": elapsed,
                                "tool": block.name,
                                "file_path": file_path,
                                "input_summary": _summarize_tool_input(block.name, block.input),
                                "tool_index": len(transcript.tool_events) - 1,
                            })

                        elif isinstance(block, ToolResultBlock):
                            content_preview = block.content
                            if isinstance(content_preview, str) and len(content_preview) > 500:
                                content_preview = content_preview[:500] + "...[truncated]"
                            transcript.messages.append(MessageEvent(
                                index=len(transcript.messages),
                                timestamp=elapsed,
                                role="assistant",
                                content_type="tool_result",
                                content={
                                    "tool_use_id": block.tool_use_id,
                                    "content": content_preview,
                                    "is_error": block.is_error,
                                },
                            ))

                elif isinstance(msg, UserMessage):
                    content = msg.content
                    if isinstance(content, list):
                        for block in content:
                            if isinstance(block, ToolResultBlock):
                                content_preview = block.content
                                if isinstance(content_preview, str) and len(content_preview) > 500:
                                    content_preview = content_preview[:500] + "...[truncated]"
                                transcript.messages.append(MessageEvent(
                                    index=len(transcript.messages),
                                    timestamp=elapsed,
                                    role="user",
                                    content_type="tool_result",
                                    content={
                                        "tool_use_id": block.tool_use_id,
                                        "content": content_preview,
                                        "is_error": block.is_error,
                                    },
                                ))
                    elif isinstance(content, str):
                        transcript.messages.append(MessageEvent(
                            index=len(transcript.messages),
                            timestamp=elapsed,
                            role="user",
                            content_type="text",
                            content=content,
                        ))

                elif isinstance(msg, ResultMessage):
                    transcript.total_turns = msg.num_turns
                    total_cost = msg.total_cost_usd or 0.0
                    usage_dict = msg.usage or {}
                    input_tokens = usage_dict.get("input_tokens", 0)
                    output_tokens = usage_dict.get("output_tokens", 0)
                    if msg.is_error:
                        is_error = True
                        error_msg = msg.result or "Unknown error"

                elif isinstance(msg, SystemMessage):
                    transcript.messages.append(MessageEvent(
                        index=len(transcript.messages),
                        timestamp=elapsed,
                        role="system",
                        content_type="text",
                        content={"subtype": msg.subtype, "data": msg.data},
                    ))

    except Exception as exc:
        is_error = True
        error_msg = f"{type(exc).__name__}: {exc}"
        _emit(on_event, {"type": "error", "elapsed": time.monotonic() - start_time, "error": error_msg})

    wall_clock = time.monotonic() - start_time

    _emit(on_event, {
        "type": "session_end",
        "elapsed": wall_clock,
        "tool_calls": len(transcript.tool_events),
        "turns": transcript.total_turns,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost": total_cost,
        "is_error": is_error,
    })

    # Return as RunResult for compatibility — caller builds CodeTaskResult
    return RunResult(
        question_id=task.id,
        condition=condition.value,
        rep=rep,
        model=model,
        transcript=transcript,
        answer_files=[],  # not applicable for code tasks
        wall_clock_secs=wall_clock,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_cost_usd=total_cost,
        usage=usage_dict,
        is_error=is_error,
        error_msg=error_msg,
    )
