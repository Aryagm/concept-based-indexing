# Concept-Based Indexing: Giving AI Coding Agents a Map of Your Codebase

AI coding agents waste 30-70% of their tool-call budget navigating unfamiliar codebases -- grepping, globbing, reading wrong files, backtracking. This repo contains:

1. **`concept-index`** -- a tool that pre-generates a structured semantic map of a codebase and embeds navigational `@concept` tags directly in source file headers
2. **An experiment framework** that measures whether it actually helps, using controlled A/B runs on [InvenTree](https://github.com/inventree/InvenTree) (300K-line Django/React app)
3. **A research article** documenting the full development journey and results

## Key Results

On code generation tasks, the concept index **halved exploration effort** (49% fewer tool calls, p=0.008) but code quality was statistically unchanged (p=0.698). Navigation and architectural reasoning appear to be independent bottlenecks.

| Metric | Bare | Concept Index | Change |
|--------|------|---------------|--------|
| Mean tool calls | 55.8 | 28.7 | **-49%** |
| Mean wall clock | 190s | 131s | -31% |
| Mean cost | $0.77 | $0.65 | -17% |
| Mean judge score | 0.58 | 0.51 | -13% (n.s.) |

## Repo Structure

```
concept_index/          # The tool: builds indexes, tags files, auto-updates
  builder.py            #   LLM agent that reads a codebase and creates .concept-index.json
  tagger.py             #   Adds @concept/@docs/@related headers to source files
  updater.py            #   Incremental update after code changes
  installer.py          #   Installs slash commands + hooks into Claude Code projects
  cli.py                #   CLI entry point (concept-index init/update/install/tags/strip)

dist/                   # Distributable slash commands + hooks for Claude Code
benchmarks/             # Benchmark definitions (navigation questions + code tasks)

experiment.py           # Experiment runner: orchestrates parallel A/B runs
agent_runner.py         # Drives Claude agents via the Agent SDK
config.py               # Experiment configuration, conditions, questions
run.py                  # CLI entry point for experiments
analyze.py              # Statistical analysis (paired t-tests, Cohen's d, etc.)
display.py              # Rich terminal output for experiment progress
llm_judge.py            # LLM-as-judge scoring for code task outputs
rejudge.py              # Re-score existing runs without re-running agents
build_article.py        # Generates the article markdown with charts
build_pdf.py            # Converts article.md to PDF

results/                # Experiment results (all runs tracked)
  _legacy_2026-02-27/   #   Early experiment: 4 conditions, navigation-only (see below)
  2026-02-27T*/         #   Iteration runs during development
  latest -> ...         #   Symlink to most recent run

article.md              # The research write-up
article_charts/         # Generated figures for the article
```

## Development Journey

This project went through three iterations, and the legacy results tell that story:

### Iteration 1: JSON index only (legacy, 4 conditions)

Tested four approaches to navigation: `bare`, `bottom_up`, `top_down`, and `concept_index` (JSON file only). The JSON-only concept index **performed worse than bare** on navigation (+19% tool calls). The `top_down` strategy was the clear winner (-57% tool calls). Results in `results/_legacy_2026-02-27/`.

### Iteration 2: Top-down index + source file tags

Combined the winning top-down strategy with in-file `@concept`/`@related` annotations. This became the production `concept_index` condition. Navigation improvement jumped to -72% tool calls.

### Iteration 3: Code generation tasks (current)

Added real coding tasks (bug fixes, feature additions) alongside navigation questions. The concept index halves exploration effort but doesn't improve code quality -- navigation and reasoning are separate bottlenecks. Results in `results/latest/`.

## The Concept Index Tool

### What it does

1. An LLM agent reads your codebase and creates `.concept-index.json` -- a map of 10-20 domain concepts to their key files
2. Adds `@concept`, `@docs`, and `@related` comment headers to indexed source files
3. A stop hook auto-updates the index after sessions that modify files

### Install

```bash
# Quick install (Claude Code slash commands + hook)
bash dist/install.sh

# Or as a Python package
pip install -e .
concept-index init          # Build index from scratch
concept-index update        # Update after changes
concept-index install .     # Install slash commands + hook
```

### Tag format

```python
# @concept: parts
# @docs: docs/parts.md
# @related: stock-tracking, bom-validation
```

See `public-repo/README.md` for full documentation.

## Running Experiments

```bash
# Install dependencies
pip install -e .

# Clone the test subject
git clone https://github.com/inventree/InvenTree.git data/inventree

# Run the experiment (bare vs concept_index, 1 rep)
python run.py --conditions bare,concept_index --reps 1

# Re-analyze existing results
python analyze.py results/latest

# Rebuild the article
python build_article.py && python build_pdf.py
```

Requires `ANTHROPIC_API_KEY` in environment or `.env`.

## License

MIT
