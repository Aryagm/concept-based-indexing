#!/usr/bin/env bash
# Install concept-index into the current repo.
# Usage: bash install.sh [source_dir]
#   source_dir: directory containing commands/ and hooks/ (default: same dir as this script)
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SOURCE_DIR="${1:-$SCRIPT_DIR}"

echo "Installing concept-index into $(pwd)..."

# Create directories
mkdir -p .claude/commands .claude/hooks

# Copy slash commands
cp "$SOURCE_DIR/commands/index-init.md" .claude/commands/index-init.md
cp "$SOURCE_DIR/commands/index-update.md" .claude/commands/index-update.md
echo "  Copied slash commands to .claude/commands/"

# Copy hook script
cp "$SOURCE_DIR/hooks/concept-index-stop.sh" .claude/hooks/concept-index-stop.sh
chmod +x .claude/hooks/concept-index-stop.sh
echo "  Copied stop hook to .claude/hooks/"

# Merge hook config into .claude/settings.json
SETTINGS_FILE=".claude/settings.json"
HOOK_CONFIG='{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"bash .claude/hooks/concept-index-stop.sh"}]}]}}'

if [ -f "$SETTINGS_FILE" ]; then
  # Check if python3 is available for JSON merging
  if command -v python3 &>/dev/null; then
    python3 -c "
import json, sys

with open('$SETTINGS_FILE') as f:
    settings = json.load(f)

hook_entry = {'hooks': [{'type': 'command', 'command': 'bash .claude/hooks/concept-index-stop.sh'}]}

if 'hooks' not in settings:
    settings['hooks'] = {}
if 'Stop' not in settings['hooks']:
    settings['hooks']['Stop'] = []

# Check if hook already exists
existing_commands = []
for group in settings['hooks']['Stop']:
    for h in group.get('hooks', []):
        existing_commands.append(h.get('command', ''))

if 'bash .claude/hooks/concept-index-stop.sh' not in existing_commands:
    settings['hooks']['Stop'].append(hook_entry)

with open('$SETTINGS_FILE', 'w') as f:
    json.dump(settings, f, indent=2)
    f.write('\n')
"
    echo "  Merged hook config into $SETTINGS_FILE"
  else
    echo "  WARNING: python3 not found. Please manually add Stop hook to $SETTINGS_FILE"
  fi
else
  echo "$HOOK_CONFIG" | python3 -m json.tool > "$SETTINGS_FILE" 2>/dev/null || echo "$HOOK_CONFIG" > "$SETTINGS_FILE"
  echo "  Created $SETTINGS_FILE with hook config"
fi

echo ""
echo "Done! Run /index-init in Claude Code to build your concept index."
