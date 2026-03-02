"""Build concept indexes using multiple strategies.

Strategies:
- top_down / bottom_up: Legacy v1 experiments (agent writes .concept-index.json)
- concept_index: v2 approach — agent builds JSON index AND tags source files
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
    UserMessage,
)
from claude_agent_sdk.types import TextBlock, ToolResultBlock, ToolUseBlock

from config import (
    Condition,
    EventCallback,
    IndexBuildResult,
    MessageEvent,
    SessionTranscript,
    ToolEvent,
)

# --- v1 schema (legacy) ---

INDEX_SCHEMA_V1 = """\
{
  "version": 1,
  "strategy": "top_down|bottom_up",
  "generated_at": "2026-02-27T...",
  "concepts": {
    "concept-name": {
      "description": "What this concept covers",
      "files": [
        {"path": "src/backend/InvenTree/part/models.py", "role": "model"},
        {"path": "src/backend/InvenTree/part/api.py", "role": "api"}
      ],
      "related": ["other-concept"]
    }
  }
}"""

TOP_DOWN_PROMPT = f"""\
You are building a concept index for this codebase. Use a TOP-DOWN approach:

1. Start by understanding the overall project structure — read the README,
   settings, and top-level directory layout
2. Identify the major domain concepts / bounded contexts (aim for 10-20)
3. For each concept, drill down to find the key files (models, APIs,
   serializers, views, utils)
4. Write the index as .concept-index.json in the repo root

Output format:
{INDEX_SCHEMA_V1}

Write the JSON file now. Make sure every file path you include actually exists.
"""

BOTTOM_UP_PROMPT = f"""\
You are building a concept index for this codebase. Use a BOTTOM-UP approach:

1. Find all Python source files and TypeScript source files in the project
2. Read through them to extract classes, functions, and their relationships
   (inheritance, imports, naming patterns)
3. Group related files into clusters based on what you find
4. Name each cluster as a domain concept and describe it
5. Write the index as .concept-index.json in the repo root

Output format:
{INDEX_SCHEMA_V1}

Write the JSON file now. Make sure every file path you include actually exists.
"""

# --- v2 schema (concept_index) ---

INDEX_SCHEMA_V2 = """\
{
  "version": 2,
  "strategy": "top_down",
  "generated_at": "<ISO 8601 timestamp>",
  "concepts": {
    "concept-name": {
      "description": "What this concept covers",
      "files": [
        {"path": "relative/path/to/file.py", "role": "model"}
      ],
      "docs": ["docs/relevant-doc.md"],
      "related": ["other-concept"]
    }
  },
  "file_index": {
    "relative/path/to/file.py": ["concept-name"]
  }
}"""

CONCEPT_INDEX_PROMPT = f"""\
You are building a concept index for this codebase. Your current working directory
is the repo root. ALL file paths must be relative to this root.

## Steps

1. **Explore the project structure from the root.** Run `ls` to see top-level
   directories. Read the root README (README.md or similar). This is a large project —
   focus on the main source code directories (src/, backend/, frontend/, lib/, app/, etc.),
   NOT just the docs/ folder.

2. **Identify 10-20 major domain concepts** (bounded contexts). Each concept
   should map to actual source code files — models, APIs, serializers, views,
   components, etc.

3. **For each concept, find key source files.** Drill into the source directories.
   Use Glob and Grep to find relevant files. Prioritize .py, .ts, .tsx, .js, .jsx files.

4. **Write `.concept-index.json` in the repo root** (NOT in a subdirectory) with this schema:

{INDEX_SCHEMA_V2}

The `file_index` is a reverse lookup — every file in any concept's files array
must appear here, mapping to all its concepts.

5. **Add `@concept` / `@docs` / `@related` tags** to each indexed source file's header.
   Use `#` for Python, `//` for TypeScript/JavaScript/Go/Rust/Java/C++.
   Format:
   ```
   # @concept: concept-name
   # @docs: docs/relevant-doc.md
   # @related: related-concept-1, related-concept-2
   ```
   Place at the top of the file (after shebang/encoding if present).

6. For key class/function definitions that cross concept boundaries,
   add inline tags: `# @concept: other-concept` at the end of the def/class line.

CRITICAL:
- Write `.concept-index.json` to the REPO ROOT (current working directory), not a subdirectory.
- Every file path must actually exist and be relative to the repo root.
- Focus on SOURCE CODE files, not just documentation.
"""


def _extract_file_path(tool_name: str, tool_input: dict, repo_path: str) -> str | None:
    """Extract file path from tool call, normalize to repo-relative."""
    raw: str | None = None
    if tool_name == "Read":
        raw = tool_input.get("file_path")
    elif tool_name in ("Grep", "Glob"):
        raw = tool_input.get("path")
    elif tool_name == "Write":
        raw = tool_input.get("file_path")
    elif tool_name == "Edit":
        raw = tool_input.get("file_path")
    if raw is None:
        return None
    prefix = repo_path.rstrip("/") + "/"
    if raw.startswith(prefix):
        return raw[len(prefix):]
    return raw


def _summarize_tool_input(tool_name: str, tool_input: dict) -> str:
    """One-line summary of a tool call for live display."""
    if tool_name == "Read":
        return tool_input.get("file_path", "?")
    elif tool_name == "Grep":
        return f'"{tool_input.get("pattern", "?")}" in {tool_input.get("path", ".")}'
    elif tool_name == "Glob":
        return f'{tool_input.get("pattern", "?")} in {tool_input.get("path", ".")}'
    elif tool_name == "Bash":
        cmd = tool_input.get("command", "?")
        return cmd[:80] + ("..." if len(cmd) > 80 else "")
    elif tool_name in ("Write", "Edit"):
        return tool_input.get("file_path", "?")
    return str(tool_input)[:80]


def _emit(on_event: EventCallback, event: dict) -> None:
    if on_event:
        try:
            on_event(event)
        except Exception:
            pass


async def build_index(
    strategy: Condition,
    repo_path: Path,
    model: str = "claude-sonnet-4-6",
    max_turns: int = 50,
    on_event: EventCallback = None,
) -> IndexBuildResult:
    """Run an agent session to build a concept index.

    Supports strategies: TOP_DOWN, BOTTOM_UP (legacy v1), CONCEPT_INDEX (v2 with tags).
    """

    if strategy == Condition.TOP_DOWN:
        prompt = TOP_DOWN_PROMPT
        allowed_tools = ["Read", "Glob", "Grep", "Bash", "Write"]
    elif strategy == Condition.BOTTOM_UP:
        prompt = BOTTOM_UP_PROMPT
        allowed_tools = ["Read", "Glob", "Grep", "Bash", "Write"]
    elif strategy == Condition.CONCEPT_INDEX:
        prompt = CONCEPT_INDEX_PROMPT
        allowed_tools = ["Read", "Glob", "Grep", "Bash", "Write", "Edit"]
    else:
        raise ValueError(f"Cannot build index for condition: {strategy}")

    options = ClaudeAgentOptions(
        model=model,
        max_turns=max_turns,
        cwd=str(repo_path),
        permission_mode="bypassPermissions",
        allowed_tools=allowed_tools,
    )

    transcript = SessionTranscript()
    start_time = time.monotonic()
    repo_str = str(repo_path)

    input_tokens = 0
    output_tokens = 0
    total_cost = 0.0
    usage_dict: dict = {}

    _emit(on_event, {
        "type": "session_start",
        "strategy": strategy.value,
        "model": model,
    })

    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(prompt)

            async for msg in client.receive_response():
                elapsed = time.monotonic() - start_time

                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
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
                                content={"name": block.name, "input": block.input},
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

    except Exception as exc:
        _emit(on_event, {
            "type": "error",
            "elapsed": time.monotonic() - start_time,
            "error": f"{type(exc).__name__}: {exc}",
        })
        raise

    wall_clock = time.monotonic() - start_time

    # Read the generated index to count concepts/files
    index_path = repo_path / ".concept-index.json"
    concepts_created = 0
    files_indexed = 0
    if index_path.exists():
        try:
            idx = json.loads(index_path.read_text())
            concepts = idx.get("concepts", {})
            concepts_created = len(concepts)
            # v2 has file_index, v1 counts files in concepts
            if "file_index" in idx:
                files_indexed = len(idx["file_index"])
            else:
                files_indexed = sum(
                    len(c.get("files", [])) for c in concepts.values()
                )
        except (json.JSONDecodeError, AttributeError):
            pass

    _emit(on_event, {
        "type": "session_end",
        "elapsed": wall_clock,
        "tool_calls": len(transcript.tool_events),
        "turns": transcript.total_turns,
        "concepts": concepts_created,
        "files_indexed": files_indexed,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost": total_cost,
    })

    return IndexBuildResult(
        strategy=strategy.value,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_cost_usd=total_cost,
        wall_clock_secs=wall_clock,
        concepts_created=concepts_created,
        files_indexed=files_indexed,
        transcript=transcript,
    )
