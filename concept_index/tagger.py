"""Tag parsing/writing utilities for @concept, @docs, @related tags.

Handles reading and writing concept tags across languages,
detecting comment syntax from file extensions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# Map file extensions to comment prefix
COMMENT_SYNTAX: dict[str, str] = {
    ".py": "#",
    ".pyi": "#",
    ".rb": "#",
    ".sh": "#",
    ".bash": "#",
    ".zsh": "#",
    ".yaml": "#",
    ".yml": "#",
    ".toml": "#",
    ".r": "#",
    ".pl": "#",
    ".pm": "#",
    ".ts": "//",
    ".tsx": "//",
    ".js": "//",
    ".jsx": "//",
    ".java": "//",
    ".kt": "//",
    ".kts": "//",
    ".scala": "//",
    ".go": "//",
    ".rs": "//",
    ".c": "//",
    ".cpp": "//",
    ".cc": "//",
    ".h": "//",
    ".hpp": "//",
    ".cs": "//",
    ".swift": "//",
    ".dart": "//",
    ".m": "//",
    ".mm": "//",
    ".php": "//",
    ".css": "/*",
    ".scss": "//",
    ".less": "//",
    ".sql": "--",
    ".lua": "--",
    ".hs": "--",
    ".elm": "--",
    ".ex": "#",
    ".exs": "#",
    ".erl": "%",
    ".clj": ";;",
    ".cljs": ";;",
    ".html": "{#",
    ".jinja": "{#",
    ".jinja2": "{#",
}

# Closing syntax for block-style comments
COMMENT_CLOSE: dict[str, str] = {
    "/*": " */",
    "{#": " #}",
}

# Regex for matching tag lines
TAG_PATTERN = re.compile(
    r"^(?:#|//|--|%%|;;|/\*|\{#)\s*@(concept|docs|related):\s*(.+?)(?:\s*(?:\*/|#\}))?$"
)

# Inline tag pattern (at end of line)
INLINE_TAG_PATTERN = re.compile(
    r"\s+(?:#|//)\s*@concept:\s*(.+?)\s*$"
)


@dataclass
class FileTags:
    """Parsed concept tags from a file."""
    concept: str | None = None
    docs: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)
    inline_concepts: dict[int, str] = field(default_factory=dict)  # line_number -> concept
    header_start: int | None = None  # first line of header block (0-based)
    header_end: int | None = None    # last line of header block (0-based, inclusive)


def get_comment_prefix(file_path: str | Path) -> str | None:
    """Get the comment prefix for a file based on its extension."""
    ext = Path(file_path).suffix.lower()
    return COMMENT_SYNTAX.get(ext)


def _format_tag_line(prefix: str, tag: str, value: str) -> str:
    """Format a single tag line with appropriate comment syntax."""
    close = COMMENT_CLOSE.get(prefix, "")
    return f"{prefix} @{tag}: {value}{close}"


def read_tags(file_path: str | Path) -> FileTags:
    """Parse existing @concept, @docs, @related tags from a file.

    Reads the file header (first 20 lines) for header tags,
    and scans the entire file for inline @concept tags.
    """
    path = Path(file_path)
    if not path.exists():
        return FileTags()

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return FileTags()

    tags = FileTags()

    # Parse header tags (first 20 lines or until non-comment/non-blank)
    in_header = True
    for i, line in enumerate(lines[:20]):
        stripped = line.strip()
        if not stripped:
            continue

        match = TAG_PATTERN.match(stripped)
        if match:
            tag_name, tag_value = match.group(1), match.group(2).strip()
            if tags.header_start is None:
                tags.header_start = i
            tags.header_end = i

            if tag_name == "concept":
                tags.concept = tag_value
            elif tag_name == "docs":
                tags.docs = [d.strip() for d in tag_value.split(",")]
            elif tag_name == "related":
                tags.related = [r.strip() for r in tag_value.split(",")]
        elif in_header and not _is_comment_or_special(stripped):
            in_header = False

    # Scan for inline concept tags
    for i, line in enumerate(lines):
        inline_match = INLINE_TAG_PATTERN.search(line)
        if inline_match and i != tags.header_start:
            # Don't count header tags as inline
            if tags.header_start is not None and tags.header_start <= i <= (tags.header_end or 0):
                continue
            tags.inline_concepts[i] = inline_match.group(1).strip()

    return tags


def _is_comment_or_special(line: str) -> bool:
    """Check if a line is a comment, shebang, encoding declaration, or docstring."""
    return (
        line.startswith("#")
        or line.startswith("//")
        or line.startswith("--")
        or line.startswith("/*")
        or line.startswith("{#")
        or line.startswith(";;")
        or line.startswith("%")
        or line.startswith('"""')
        or line.startswith("'''")
        or line.startswith("'use strict'")
        or line.startswith('"use strict"')
    )


def write_file_header(
    file_path: str | Path,
    concept: str,
    docs: list[str] | None = None,
    related: list[str] | None = None,
) -> bool:
    """Add or update the @concept/@docs/@related header block in a file.

    Returns True if the file was modified, False if skipped.
    """
    path = Path(file_path)
    prefix = get_comment_prefix(path)
    if prefix is None:
        return False

    try:
        content = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False

    lines = content.splitlines(keepends=True)

    # Build new header lines
    header_lines = [_format_tag_line(prefix, "concept", concept)]
    if docs:
        header_lines.append(_format_tag_line(prefix, "docs", ", ".join(docs)))
    if related:
        header_lines.append(_format_tag_line(prefix, "related", ", ".join(related)))

    # Check for existing tags
    existing = read_tags(path)
    if existing.header_start is not None:
        # Replace existing header block
        # Preserve line endings from original
        ending = "\n"
        new_header = [line + ending for line in header_lines]

        before = lines[:existing.header_start]
        after = lines[existing.header_end + 1:]
        lines = before + new_header + after
    else:
        # Insert at top, after shebang/encoding lines
        insert_at = 0
        if lines:
            # Skip shebang
            if lines[0].startswith("#!"):
                insert_at = 1
            # Skip encoding declaration
            if insert_at < len(lines) and "coding" in lines[insert_at][:40]:
                insert_at += 1

        ending = "\n"
        new_header = [line + ending for line in header_lines]
        # Add blank line after header if next line isn't blank
        if insert_at < len(lines) and lines[insert_at].strip():
            new_header.append(ending)

        lines = lines[:insert_at] + new_header + lines[insert_at:]

    path.write_text("".join(lines), encoding="utf-8")
    return True


def write_inline_tag(
    file_path: str | Path,
    line_number: int,
    concept: str,
) -> bool:
    """Add an inline @concept tag at the end of a specific line.

    line_number is 1-based. Returns True if modified.
    """
    path = Path(file_path)
    prefix = get_comment_prefix(path)
    if prefix is None:
        return False

    try:
        content = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False

    lines = content.splitlines(keepends=True)
    idx = line_number - 1

    if idx < 0 or idx >= len(lines):
        return False

    line = lines[idx].rstrip("\n\r")

    # Don't add if already tagged
    if INLINE_TAG_PATTERN.search(line):
        return False

    # Add tag with appropriate spacing
    tag = f"  {prefix} @concept: {concept}"
    lines[idx] = line + tag + "\n"

    path.write_text("".join(lines), encoding="utf-8")
    return True


def strip_tags(file_path: str | Path) -> bool:
    """Remove all concept tags from a file. Returns True if modified."""
    path = Path(file_path)
    if not path.exists():
        return False

    try:
        content = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False

    lines = content.splitlines(keepends=True)
    modified = False
    new_lines = []

    for line in lines:
        stripped = line.strip()
        # Remove full tag lines (header tags)
        if TAG_PATTERN.match(stripped):
            modified = True
            continue

        # Remove inline tags
        inline_match = INLINE_TAG_PATTERN.search(line.rstrip("\n\r"))
        if inline_match:
            clean = line[:inline_match.start()] + "\n"
            new_lines.append(clean)
            modified = True
        else:
            new_lines.append(line)

    if modified:
        # Clean up leading blank lines that were left after removing header
        while new_lines and not new_lines[0].strip():
            new_lines.pop(0)
        path.write_text("".join(new_lines), encoding="utf-8")

    return modified
