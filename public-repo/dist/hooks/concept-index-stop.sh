#!/usr/bin/env bash
# Auto-update concept index after sessions that modify files.
# Runs in the background so it doesn't block the user.
set -e

INPUT=$(cat)
CWD=$(echo "$INPUT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('cwd',''))" 2>/dev/null) || exit 0

cd "$CWD" 2>/dev/null || exit 0
[ ! -f .concept-index.json ] && exit 0

# Only update if files were modified
git diff --quiet HEAD 2>/dev/null && exit 0

# Run LLM-based update in background via claude CLI
nohup claude -p "$(cat .claude/commands/index-update.md)" \
  --model claude-sonnet-4-6 \
  --allowedTools 'Read,Write,Edit,Glob,Grep,Bash' \
  --max-turns 15 \
  > /dev/null 2>&1 &

exit 0
