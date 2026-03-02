# Benchmark Configs

Each YAML file defines a benchmark for evaluating concept-index on a specific repository.

## Format

```yaml
repo:
  url: https://github.com/org/repo.git
  ref: main  # optional: pin to commit SHA or tag for reproducibility

questions:
  - id: unique_question_id
    text: "Natural language question about finding code in the repo"
    target_files:
      - path/to/expected/file.py
      - path/to/other/file.py
```

## Adding a new benchmark

1. Create `benchmarks/<repo-name>.yaml`
2. Set `repo.url` to the Git clone URL
3. Optionally pin `repo.ref` to a specific commit for reproducibility
4. Define 5-10 questions covering different areas of the codebase
5. Each question should have clear `target_files` — the exact files an agent should find
6. Run: `python run.py --config benchmarks/<repo-name>.yaml --reps 1` to validate

## Running

```bash
# Quick validation (1 rep)
python run.py --config benchmarks/inventree.yaml --reps 1

# Full benchmark (2 reps)
python run.py --config benchmarks/inventree.yaml --reps 2

# Analyze results
python run.py --analyze
```
