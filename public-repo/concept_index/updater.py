"""LLM-powered index updater.

Reads the current index + git diff, then uses an agent session to update
the index and tags for changed files.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
)
from claude_agent_sdk.types import TextBlock, ToolUseBlock

UPDATE_PROMPT_TEMPLATE = """\
Update the concept index for this repo. The current `.concept-index.json` exists.

## Changed files since last update:
{changed_files}

## Instructions:
1. Read the current `.concept-index.json`
2. For new files: read them, assign to concepts, add @concept header tags
3. For deleted files: remove from index and file_index
4. For modified files: check if concept assignments still make sense, update if needed
5. Check if any new files suggest a new concept that doesn't exist yet
6. Write the updated `.concept-index.json` with a new generated_at timestamp
7. Ensure file_index is consistent with concepts

Tag format (file header):
  Python: # @concept: name
  TS/JS:  // @concept: name

Every file path must exist. Verify before including.
"""


def _get_changed_files(repo_path: Path) -> str:
    """Get a summary of changed files using git."""
    import subprocess

    result_parts = []

    try:
        # Modified files
        proc = subprocess.run(
            ["git", "diff", "--name-status", "HEAD"],
            cwd=repo_path, capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            result_parts.append("### Staged/unstaged changes:\n" + proc.stdout.strip())

        # Untracked files
        proc = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=repo_path, capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            result_parts.append("### Untracked files:\n" + proc.stdout.strip())

    except (subprocess.TimeoutExpired, FileNotFoundError):
        result_parts.append("(Could not determine changes — git not available or timed out)")

    return "\n\n".join(result_parts) if result_parts else "(No changes detected)"


async def update_index(
    repo_path: Path,
    model: str = "claude-sonnet-4-6",
    max_turns: int = 15,
    on_event=None,
) -> dict:
    """Run an agent session to update the concept index.

    Returns dict with stats about what changed.
    """
    index_path = repo_path / ".concept-index.json"
    if not index_path.exists():
        raise FileNotFoundError(
            f"No .concept-index.json found in {repo_path}. Run build first."
        )

    changed_files = _get_changed_files(repo_path)
    prompt = UPDATE_PROMPT_TEMPLATE.format(changed_files=changed_files)

    options = ClaudeAgentOptions(
        model=model,
        max_turns=max_turns,
        cwd=str(repo_path),
        permission_mode="bypassPermissions",
        allowed_tools=["Read", "Glob", "Grep", "Bash", "Write", "Edit"],
    )

    start_time = time.monotonic()
    input_tokens = 0
    output_tokens = 0
    total_cost = 0.0
    tool_calls = 0

    def _emit(event):
        if on_event:
            try:
                on_event(event)
            except Exception:
                pass

    # Snapshot pre-update state
    try:
        pre_index = json.loads(index_path.read_text())
        pre_file_count = len(pre_index.get("file_index", {}))
        pre_concept_count = len(pre_index.get("concepts", {}))
    except (json.JSONDecodeError, AttributeError):
        pre_file_count = 0
        pre_concept_count = 0

    _emit({"type": "update_start", "model": model, "changed_files": changed_files})

    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(prompt)

            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            _emit({
                                "type": "text",
                                "elapsed": time.monotonic() - start_time,
                                "text": block.text[:200],
                            })
                        elif isinstance(block, ToolUseBlock):
                            tool_calls += 1

                elif isinstance(msg, ResultMessage):
                    total_cost = msg.total_cost_usd or 0.0
                    usage = msg.usage or {}
                    input_tokens = usage.get("input_tokens", 0)
                    output_tokens = usage.get("output_tokens", 0)

    except Exception as exc:
        _emit({
            "type": "error",
            "elapsed": time.monotonic() - start_time,
            "error": str(exc),
        })
        raise

    wall_clock = time.monotonic() - start_time

    # Compare post-update state
    post_file_count = 0
    post_concept_count = 0
    if index_path.exists():
        try:
            post_index = json.loads(index_path.read_text())
            post_file_count = len(post_index.get("file_index", {}))
            post_concept_count = len(post_index.get("concepts", {}))
        except (json.JSONDecodeError, AttributeError):
            pass

    result = {
        "files_added": max(0, post_file_count - pre_file_count),
        "files_removed": max(0, pre_file_count - post_file_count),
        "concepts_added": max(0, post_concept_count - pre_concept_count),
        "concepts_removed": max(0, pre_concept_count - post_concept_count),
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_cost_usd": total_cost,
        "wall_clock_secs": wall_clock,
    }

    _emit({"type": "update_end", **result})
    return result
