"""Build a concept index using the Claude Agent SDK.

Adapted from the experiment's index_builder.py — uses top-down strategy only,
and now also tags source files with @concept headers.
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
from claude_agent_sdk.types import TextBlock, ToolUseBlock

INDEX_SCHEMA = """\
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

BUILD_PROMPT = f"""\
You are building a concept index for this codebase. Follow these steps:

1. Read the README and top-level directory structure to understand the project.
2. Identify 10-20 major domain concepts (bounded contexts).
3. For each concept, find key files (models, APIs, serializers, views, components).
4. Find related documentation files.
5. Write `.concept-index.json` with this schema:

{INDEX_SCHEMA}

The `file_index` is a reverse lookup — every file in any concept's files array
must appear here, mapping to all its concepts.

6. Add `@concept` / `@docs` / `@related` tags to each indexed file's header.
   Use `#` for Python, `//` for TypeScript/JavaScript/Go/Rust/Java/C++.
   Format:
   ```
   # @concept: concept-name
   # @docs: docs/relevant-doc.md
   # @related: related-concept-1, related-concept-2
   ```
   Place at the top of the file (after shebang/encoding if present).

7. For key class/function definitions that cross concept boundaries,
   add inline tags: `# @concept: other-concept` at the end of the def/class line.

IMPORTANT: Every file path you include must actually exist. Verify before including.
Write all files now.
"""


async def build_index(
    repo_path: Path,
    model: str = "claude-sonnet-4-6",
    max_turns: int = 50,
    on_event=None,
) -> dict:
    """Run an agent session to build a concept index with tags.

    Returns dict with stats: concepts_created, files_indexed, cost, etc.
    """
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

    _emit({"type": "session_start", "model": model})

    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(BUILD_PROMPT)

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
                            _emit({
                                "type": "tool_call",
                                "elapsed": time.monotonic() - start_time,
                                "tool": block.name,
                                "tool_index": tool_calls,
                            })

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

    # Read results
    index_path = repo_path / ".concept-index.json"
    concepts_created = 0
    files_indexed = 0
    if index_path.exists():
        try:
            idx = json.loads(index_path.read_text())
            concepts = idx.get("concepts", {})
            concepts_created = len(concepts)
            files_indexed = len(idx.get("file_index", {}))
        except (json.JSONDecodeError, AttributeError):
            pass

    _emit({
        "type": "session_end",
        "elapsed": wall_clock,
        "concepts": concepts_created,
        "files_indexed": files_indexed,
        "cost": total_cost,
    })

    return {
        "concepts_created": concepts_created,
        "files_indexed": files_indexed,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_cost_usd": total_cost,
        "wall_clock_secs": wall_clock,
    }
