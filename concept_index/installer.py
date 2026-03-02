"""Install concept-index files into a target repo.

Sets up CLAUDE.md snippet, slash commands, and Stop hook.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

DIST_DIR = Path(__file__).parent.parent / "dist"

CLAUDE_MD_SNIPPET = """\

# Concept Index

This repo has a `.concept-index.json` mapping domain concepts to key files and docs.
Source files have `@concept` and `@docs` tags in their headers.
Read the index first when navigating unfamiliar areas.
After making structural changes (new files, moved code), run /index-update.
"""

HOOK_CONFIG = {
    "type": "command",
    "command": "bash .claude/hooks/concept-index-stop.sh",
}


def install(target_dir: str | Path) -> dict[str, list[str]]:
    """Install concept-index into a target repo directory.

    Copies slash commands, hook script, updates CLAUDE.md, configures hooks.
    Returns dict of created/modified files.
    """
    target = Path(target_dir)
    created: list[str] = []
    modified: list[str] = []

    # Create directories
    commands_dir = target / ".claude" / "commands"
    hooks_dir = target / ".claude" / "hooks"
    commands_dir.mkdir(parents=True, exist_ok=True)
    hooks_dir.mkdir(parents=True, exist_ok=True)

    # Copy slash commands
    for name in ("index-init.md", "index-update.md"):
        src = DIST_DIR / "commands" / name
        dst = commands_dir / name
        if src.exists():
            shutil.copy2(src, dst)
            created.append(str(dst.relative_to(target)))

    # Copy hook script
    hook_src = DIST_DIR / "hooks" / "concept-index-stop.sh"
    hook_dst = hooks_dir / "concept-index-stop.sh"
    if hook_src.exists():
        shutil.copy2(hook_src, hook_dst)
        hook_dst.chmod(0o755)
        created.append(str(hook_dst.relative_to(target)))

    # Update CLAUDE.md
    claude_md = target / "CLAUDE.md"
    if claude_md.exists():
        content = claude_md.read_text()
        if "Concept Index" not in content:
            claude_md.write_text(content.rstrip() + "\n" + CLAUDE_MD_SNIPPET)
            modified.append("CLAUDE.md")
    else:
        claude_md.write_text(CLAUDE_MD_SNIPPET.lstrip())
        created.append("CLAUDE.md")

    # Configure Stop hook in settings.json
    settings_path = target / ".claude" / "settings.json"
    settings: dict = {}
    if settings_path.exists():
        try:
            settings = json.loads(settings_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass

    if "hooks" not in settings:
        settings["hooks"] = {}
    if "Stop" not in settings["hooks"]:
        settings["hooks"]["Stop"] = []

    # Check if hook already exists
    existing_commands = []
    for group in settings["hooks"]["Stop"]:
        for h in group.get("hooks", []):
            existing_commands.append(h.get("command", ""))

    if HOOK_CONFIG["command"] not in existing_commands:
        settings["hooks"]["Stop"].append({"hooks": [HOOK_CONFIG]})
        settings_path.write_text(json.dumps(settings, indent=2) + "\n")
        if ".claude/settings.json" in [str(Path(f)) for f in created]:
            pass  # already tracked
        else:
            modified.append(".claude/settings.json")

    return {"created": created, "modified": modified}
