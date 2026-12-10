# Contract: Script 8 (curation) and Script 9 (coding sheets, renumbered)

## `scripts/8_curate_primary_skills.py`

```text
uv run python scripts/8_curate_primary_skills.py [--config config/config.yaml]
```

- **Reads**:
  - `data/interim/all_62_primary/_index.csv` and the skill files;
  - `config/curation/manual_exclusions.csv`;
  - `data/processed/primary_ranking.csv`, the output of script 7.
- **Writes**: `data/processed/curation/{curation_decisions.csv, curation_reasons.csv,
  similarity_pairs.csv, near_duplicate_groups.csv, kept_skills.csv, curation_summary.json}`,
  each with a `.meta.json` sidecar.
- **Behaviour**: deterministic, takes seconds, and always rewrites its outputs, because it has
  no hand-edited outputs.
- **Exit codes** (the pipeline's `run_stage` convention):
  - **0**: success.
  - **1**: missing input; an invalid manual row (unknown `item_id`, mismatched `n`, or a reason
    outside the allowed set), reported with its line number; or an `item_id` missing from
    `primary_ranking.csv`.

Config section:

```yaml
curation:
  near_duplicate_threshold: 0.50
  manual_exclusions: config/curation/manual_exclusions.csv
```

## `scripts/9_build_coding_sheets.py` (was `8_build_coding_sheets.py`)

- **Options**: unchanged (`--seed S`, `--rebuild`).
- **Change**: it reads `data/processed/curation/kept_skills.csv` and `curation_reasons.csv`
  instead of filtering `_index.csv` with the `EXCLUSIONS` constant, which is removed.
  `coding_exclusions.csv` is built from `curation_reasons.csv`, keeping its columns `item_id, n,
  skill, reason, comment`, with one row per reason.
- **Stage name**: the provenance stage name becomes `9_build_coding_sheets`.
- **Invariant**: on the current data, `coding_assignments.csv` is identical to the one generated
  on 2026-12-10 by the old script 8.
