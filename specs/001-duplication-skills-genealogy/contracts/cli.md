# Contract: Pipeline Scripts (CLI)

All scripts live in `scripts/`, run as `uv run python scripts/<n>_<name>.py [options]`, and
share these conventions.

## Common options

| Option | Default | Meaning |
|---|---|---|
| `--config PATH` | `config/config.yaml` | YAML config (see `config/config.example.yaml`) |
| `--rebuild` | off | Recompute units already done |
| `--only REPO` | all | Restrict per-repository stages to one or more repositories (repeatable) |
| `--log-level` | `INFO` | Logging verbosity |

Any config field can be overridden by an environment variable `DUPSKILLS_<SECTION>__<FIELD>`.
Secrets (`GITHUB_TOKEN`) come only from the environment or an untracked `.env`.

## Behavior guarantees

- Inputs: only the database and outputs of lower-numbered scripts (Constitution XI).
- Outputs: written atomically; each with a `.meta.json` provenance sidecar.
- Resumable: units with existing outputs are skipped unless `--rebuild`.
- Failures: one unit's failure is appended to `<stage>/failures.csv`; the script continues and
  exits with code `0` if at least one unit succeeded, `2` if some units failed, `1` on fatal
  configuration/input errors.
- End-of-run log line: `processed=<n> skipped=<n> failed=<n> elapsed=<s>`.

## Scripts

| Script | Reads | Writes | Stage-specific options |
|---|---|---|---|
| `1_extract_population.py` | DB | `interim/population*.csv` | `--batch-size` |
| `2_apply_skill_heuristic.py` | DB, population | `interim/skill_candidates.jsonl` | `--heuristic PATH` |
| `3_build_skill_validation.py` | candidates | `interim/validation/skills/{items,human,agent}.csv` | `--seed`, `--max-population`, `--sample-size` |
| `4_consolidate_skill_validation.py` | `human.csv`, `agent.csv` | `disagreements.csv`, `processed/skill_decisions.csv`, `agreement.json` | — |
| `5_select_repositories.py` | decisions, DB | `interim/study_repositories.csv` | — |
| `6_clone_repositories.py` | study repos | `raw/repos/`, `interim/clones.csv` | `--workers` |
| `7_detect_adoption.py` | clones | `interim/adoptions.csv` | — |
| `8_mine_commits.py` | clones | `interim/commits/*.jsonl`, `interim/analyzed_versions.csv` | `--workers` |
| `9_finalize_rq2_repositories.py` | adoptions, versions | `interim/rq2_repositories.csv` | — |
| `10_extract_genealogies.py` | rq2 repos, versions | `interim/genealogies/*.csv` | `--extractor {stub,omniccg}` |
| `11_flag_commits.py` | commits | `interim/flagged_commits.jsonl`, `interim/validation/commits/*.csv` | `--heuristic PATH` |
| `12_consolidate_commit_validation.py` | `human.csv`, `agent.csv` | `processed/commit_decisions.csv`, `agreement.json` | — |
| `13_link_commits_genealogies.py` | decisions, genealogies, commits | `processed/commit_genealogy_links.csv` | — |
| `14_compare_periods.py` | genealogies, adoptions, links | `processed/period_metrics.csv` | `--window-days` |
| `15_build_final_datasets.py` | all processed | `processed/rq1_*`, `processed/rq2_*` | — |

Reviewer-dependent scripts (4, 12) are idempotent: run after the human and the agent fill their
sheets to produce final decisions (the human's label is final on disagreement) and
`disagreements.csv`. They refuse to emit final datasets while any item is pending.
