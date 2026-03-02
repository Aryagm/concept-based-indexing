Build a concept index for this codebase. This creates two-way navigation links between source code and domain concepts.

## Steps

### 1. Understand the project
- Read the README (or equivalent top-level docs)
- List the top-level directory structure (`ls`, then explore `src/` or equivalent)
- Identify the tech stack (languages, frameworks)

### 2. Identify domain concepts
Identify 10-20 major domain concepts (bounded contexts). Each concept is a cohesive area of functionality — e.g., "parts", "stock", "orders", "users", "plugins", "reporting".

For each concept, determine:
- A short kebab-case name (e.g., `parts`, `stock-tracking`, `bom-validation`)
- A one-line description
- Related concepts

### 3. Map files to concepts
For each concept, find the key files:
- Models / data layer
- API endpoints / views
- Serializers / schemas
- Frontend components (if applicable)
- Documentation files (if they exist)

Assign a `role` to each file: `model`, `api`, `serializer`, `view`, `component`, `test`, `config`, `docs`, `util`, etc.

### 4. Write `.concept-index.json`
Write the index file to the repo root with this exact schema:

```json
{
  "version": 2,
  "strategy": "top_down",
  "generated_at": "<ISO 8601 timestamp>",
  "concepts": {
    "concept-name": {
      "description": "What this concept covers",
      "files": [
        {"path": "relative/path/to/file.py", "role": "model"},
        {"path": "relative/path/to/api.py", "role": "api"}
      ],
      "docs": ["docs/relevant-doc.md"],
      "related": ["other-concept"]
    }
  },
  "file_index": {
    "relative/path/to/file.py": ["concept-name"],
    "relative/path/to/api.py": ["concept-name", "other-concept"]
  }
}
```

The `file_index` is a reverse lookup: for every file mentioned in any concept, list all concepts it belongs to. Every file path in `concepts[*].files[*].path` MUST appear in `file_index`, and vice versa.

**Important:** Every file path must actually exist. Verify before including.

### 5. Add concept tags to source files
For each file in the index, add a concept tag header block at the top of the file (after any shebang or encoding declarations, but before other code).

**Python files** (`.py`):
```python
# @concept: concept-name
# @docs: docs/relevant-doc.md
# @related: related-concept-1, related-concept-2
```

**TypeScript/JavaScript files** (`.ts`, `.tsx`, `.js`, `.jsx`):
```typescript
// @concept: concept-name
// @docs: docs/relevant-doc.md
// @related: related-concept-1, related-concept-2
```

**HTML template files** (`.html`):
```html
{# @concept: concept-name #}
```

Rules:
- Place the header block as the very first lines (or after shebang/encoding lines)
- If the file already has `@concept` tags, update them rather than duplicating
- Only include `@docs` if there are actual doc files for this concept
- Only include `@related` if there are related concepts
- For key class/function definitions that belong to a *different* concept than the file's primary concept, add an inline tag: `# @concept: other-concept` or `// @concept: other-concept`

### 6. Update CLAUDE.md
If a `CLAUDE.md` file exists in the repo root, append the snippet below. If it doesn't exist, create it. Do NOT duplicate the snippet if it's already there.

```markdown
# Concept Index

This repo has a `.concept-index.json` mapping domain concepts to key files and docs.
Source files have `@concept` and `@docs` tags in their headers.
Read the index first when navigating unfamiliar areas.
After making structural changes (new files, moved code), run /index-update.
```

### 7. Set up the Stop hook
Create `.claude/hooks/concept-index-stop.sh` with this content (make it executable):

```bash
#!/usr/bin/env bash
set -e
INPUT=$(cat)
CWD=$(echo "$INPUT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('cwd',''))" 2>/dev/null) || exit 0
cd "$CWD" 2>/dev/null || exit 0
[ ! -f .concept-index.json ] && exit 0
git diff --quiet HEAD 2>/dev/null && exit 0
nohup claude -p "$(cat .claude/commands/index-update.md)" \
  --model claude-sonnet-4-6 \
  --allowedTools 'Read,Write,Edit,Glob,Grep,Bash' \
  --max-turns 15 \
  > /dev/null 2>&1 &
exit 0
```

Then read `.claude/settings.json` (create if needed) and merge in the hook configuration:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash .claude/hooks/concept-index-stop.sh"
          }
        ]
      }
    ]
  }
}
```

If `.claude/settings.json` already exists with other settings, merge the hooks key without overwriting existing settings.

### 8. Copy slash commands
Ensure `.claude/commands/index-init.md` and `.claude/commands/index-update.md` exist so users can run `/index-init` and `/index-update` in future sessions. If they don't exist, create them by copying the content from the dist package (or note that users should copy them manually).

## Summary
When done, report:
- Number of concepts identified
- Number of files indexed and tagged
- Any files that couldn't be tagged (e.g., binary files, generated files)
