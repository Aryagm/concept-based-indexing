"""CLI entry point for the concept-index tool.

Usage:
    concept-index init [--model MODEL] [--max-turns N]
    concept-index update [--model MODEL] [--max-turns N]
    concept-index install [TARGET_DIR]
    concept-index strip [FILE...]
    concept-index tags [FILE...]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path


def _print_event(event: dict) -> None:
    """Print agent events as they happen."""
    etype = event.get("type", "")
    elapsed = event.get("elapsed", 0)

    if etype == "session_start":
        print(f"Starting build with model {event.get('model')}...")
    elif etype == "update_start":
        print(f"Starting update with model {event.get('model')}...")
    elif etype == "tool_call":
        print(f"  [{elapsed:5.1f}s] {event.get('tool', '?')}: {event.get('input_summary', '')}")
    elif etype == "text":
        text = event.get("text", "")
        if text:
            print(f"  [{elapsed:5.1f}s] {text[:100]}")
    elif etype == "session_end":
        print(f"\nDone in {elapsed:.1f}s — {event.get('concepts', 0)} concepts, "
              f"{event.get('files_indexed', 0)} files indexed "
              f"(${event.get('cost', 0):.4f})")
    elif etype == "update_end":
        print(f"\nDone in {elapsed:.1f}s — "
              f"+{event.get('files_added', 0)}/-{event.get('files_removed', 0)} files, "
              f"+{event.get('concepts_added', 0)}/-{event.get('concepts_removed', 0)} concepts "
              f"(${event.get('total_cost_usd', 0):.4f})")
    elif etype == "error":
        print(f"  ERROR: {event.get('error', '?')}", file=sys.stderr)


def cmd_init(args: argparse.Namespace) -> None:
    """Build concept index from scratch."""
    from concept_index.builder import build_index

    repo_path = Path(args.repo).resolve()
    result = asyncio.run(build_index(
        repo_path=repo_path,
        model=args.model,
        max_turns=args.max_turns,
        on_event=_print_event,
    ))
    print(json.dumps(result, indent=2))


def cmd_update(args: argparse.Namespace) -> None:
    """Update existing concept index."""
    from concept_index.updater import update_index

    repo_path = Path(args.repo).resolve()
    result = asyncio.run(update_index(
        repo_path=repo_path,
        model=args.model,
        max_turns=args.max_turns,
        on_event=_print_event,
    ))
    print(json.dumps(result, indent=2))


def cmd_install(args: argparse.Namespace) -> None:
    """Install concept-index files into a repo."""
    from concept_index.installer import install

    target = Path(args.target).resolve()
    result = install(target)
    if result["created"]:
        print("Created:")
        for f in result["created"]:
            print(f"  {f}")
    if result["modified"]:
        print("Modified:")
        for f in result["modified"]:
            print(f"  {f}")
    print("\nRun /index-init in Claude Code to build your concept index.")


def cmd_tags(args: argparse.Namespace) -> None:
    """Show concept tags for files."""
    from concept_index.tagger import read_tags

    for file_path in args.files:
        tags = read_tags(file_path)
        print(f"{file_path}:")
        if tags.concept:
            print(f"  concept: {tags.concept}")
        if tags.docs:
            print(f"  docs: {', '.join(tags.docs)}")
        if tags.related:
            print(f"  related: {', '.join(tags.related)}")
        if tags.inline_concepts:
            for line_num, concept in sorted(tags.inline_concepts.items()):
                print(f"  line {line_num + 1}: @concept: {concept}")
        if not tags.concept and not tags.inline_concepts:
            print("  (no tags)")


def cmd_strip(args: argparse.Namespace) -> None:
    """Remove all concept tags from files."""
    from concept_index.tagger import strip_tags

    for file_path in args.files:
        if strip_tags(file_path):
            print(f"  Stripped tags from {file_path}")
        else:
            print(f"  No tags in {file_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="concept-index",
        description="Build and maintain concept indexes for codebases",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Build concept index from scratch")
    p_init.add_argument("--repo", default=".", help="Repository path (default: .)")
    p_init.add_argument("--model", default="claude-sonnet-4-6", help="Model to use")
    p_init.add_argument("--max-turns", type=int, default=50, help="Max agent turns")
    p_init.set_defaults(func=cmd_init)

    # update
    p_update = sub.add_parser("update", help="Update existing concept index")
    p_update.add_argument("--repo", default=".", help="Repository path (default: .)")
    p_update.add_argument("--model", default="claude-sonnet-4-6", help="Model to use")
    p_update.add_argument("--max-turns", type=int, default=15, help="Max agent turns")
    p_update.set_defaults(func=cmd_update)

    # install
    p_install = sub.add_parser("install", help="Install concept-index into a repo")
    p_install.add_argument("target", nargs="?", default=".", help="Target repo (default: .)")
    p_install.set_defaults(func=cmd_install)

    # tags
    p_tags = sub.add_parser("tags", help="Show concept tags for files")
    p_tags.add_argument("files", nargs="+", help="Files to inspect")
    p_tags.set_defaults(func=cmd_tags)

    # strip
    p_strip = sub.add_parser("strip", help="Remove concept tags from files")
    p_strip.add_argument("files", nargs="+", help="Files to strip tags from")
    p_strip.set_defaults(func=cmd_strip)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
