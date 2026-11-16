# Reproducing the pipeline

All stages are numbered scripts in `scripts/`, run from the repository root with
`uv run python scripts/<n>_<name>.py [--config config/config.yaml] [--rebuild] [--only owner/name]`.
Common options, exit codes (`0` ok, `2` some units failed, `1` fatal), resume behavior, and
`failures.csv` logs are described in `specs/001-duplication-skills-genealogy/contracts/cli.md`.

## Prerequisites

- Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/); `uv sync` installs every dependency.
- `config/config.yaml` copied from `config/config.example.yaml` and adjusted.
- `GITHUB_TOKEN` in the environment or in an untracked `.env` (cloning and OmniCCG's author lookup).
- The GitSkills database at `paths.database` (read-only).

## Feature 001 — stages 1–4 (RQ1)

| Script | Output | Runtime |
|---|---|---|
| `1_extract_population.py` | `data/interim/population.csv` | ~1 min |
| `2_apply_skill_heuristic.py` | `data/interim/skill_candidates.jsonl` | minutes |
| `3_build_skill_validation.py` | `data/interim/validation/skills/` | seconds |
| `4_consolidate_skill_validation.py` | `data/processed/skill_decisions.csv` | seconds |

## Separate experiments

- Quarterly clone genealogies of primary-skill repositories (feature 002, stages 16–22):
  `experiments/primary_quarterly/README.md`. Its scripts live in
  `experiments/primary_quarterly/scripts/` and need the `primary_quarterly` config section:

```yaml
primary_quarterly:
  start: "2025-01-01T00:00:00Z"
  end: "2026-09-30T23:59:59Z"
  period: quarterly
  min_comparable_for_test: 5
```
