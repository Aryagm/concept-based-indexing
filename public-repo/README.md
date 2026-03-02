# Concept Index

Build and maintain domain-aware concept indexes for codebases. Helps AI agents (and humans) navigate large repos by mapping source files to high-level domain concepts.

## What it does

1. **Builds a concept index** — an LLM agent reads your codebase and creates `.concept-index.json`, mapping 10-20 domain concepts to their key files
2. **Tags source files** — adds `@concept`, `@docs`, and `@related` comment headers to indexed files
3. **Auto-updates** — a Stop hook re-indexes after sessions that modify files

## Install

### Quick install (Claude Code slash commands + hook)

```bash
# From your repo root:
bash /path/to/concept-index/dist/install.sh
```

This copies slash commands and the auto-update hook into `.claude/`.

### Python package install

```bash
pip install -e /path/to/concept-index
```

Then use the CLI:

```bash
concept-index init          # Build index from scratch
concept-index update        # Update after changes
concept-index install .     # Install slash commands + hook
concept-index tags file.py  # Show tags for a file
concept-index strip file.py # Remove tags from a file
```

## Usage flow

### 1. Build the index

Run `/index-init` in Claude Code (or `concept-index init` from the CLI). The agent will:

- Read your README and directory structure
- Identify 10-20 domain concepts
- Map key files to concepts with roles (model, api, serializer, view, etc.)
- Write `.concept-index.json`
- Add `@concept` tags to source file headers

### 2. Navigate with the index

When exploring the codebase, read `.concept-index.json` first. It tells you which files belong to which domain concepts. Source files have header tags:

```python
# @concept: parts
# @docs: docs/parts.md
# @related: stock-tracking, bom-validation
```

### 3. Auto-update

The Stop hook runs after every Claude Code session. If files were modified, it triggers a background update to keep the index in sync.

## Index format

`.concept-index.json` (v2):

```json
{
  "version": 2,
  "strategy": "top_down",
  "generated_at": "2026-02-27T...",
  "concepts": {
    "parts": {
      "description": "Part model and catalog management",
      "files": [
        {"path": "src/backend/part/models.py", "role": "model"},
        {"path": "src/backend/part/api.py", "role": "api"}
      ],
      "docs": ["docs/parts.md"],
      "related": ["stock-tracking", "bom-validation"]
    }
  },
  "file_index": {
    "src/backend/part/models.py": ["parts"],
    "src/backend/part/api.py": ["parts"]
  }
}
```

## Tag format

Header tags (at top of file):

| Language | Syntax |
|----------|--------|
| Python, Ruby, Shell, YAML | `# @concept: name` |
| TypeScript, JavaScript, Go, Rust, Java, C++ | `// @concept: name` |
| HTML, Jinja | `{# @concept: name #}` |
| SQL, Lua, Haskell | `-- @concept: name` |
| CSS | `/* @concept: name */` |

Optional additional tags:
- `@docs: path/to/doc.md` — related documentation
- `@related: concept-a, concept-b` — related concepts

Inline tags for cross-concept definitions:
```python
class StockItem(Model):  # @concept: stock-tracking
```

## License

MIT
