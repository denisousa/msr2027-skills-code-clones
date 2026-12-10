# Quickstart: Curation of the 62 Primary Skills (005)

## Prerequisites

- The project environment (`uv sync`).
- The `curation` section in `config/config.yaml` (see `contracts/cli.md`).
- `config/curation/manual_exclusions.csv` with the six manual decisions.
- Script 7 re-run, so that `data/processed/primary_ranking.csv` lists all 62 primary skills.

## Validate with tests

```bash
uv run pytest tests/unit/test_curation.py tests/unit/test_coding_sheets.py \
              tests/integration/test_us_curation.py tests/contract/test_data_dictionaries.py
```

Expected: all pass, covering US1 scenarios 1–4, US2 scenarios 1–5, US3 scenarios 1–2, and the
edge cases (no frontmatter, a skill with two reasons, a manual-only group).

## Run on the real data

```bash
uv run python scripts/7_build_rq1_labels.py          # only if primary_ranking.csv still has 38 rows
uv run python scripts/8_curate_primary_skills.py
uv run python scripts/9_build_coding_sheets.py       # coder sheets are not overwritten without --rebuild
```

## Expected results (SC-001 to SC-005)

| Check | Where | Expected |
|---|---|---|
| SC-001 | `curation_decisions.csv` | 62 rows; every `excluded` row has `reasons` |
| SC-002 | `curation_decisions.csv` | excluded: 09, 29, 34, 47, 48, 53 (manual) and 04, 19 (`near_duplicate` → 01); 54 kept |
| SC-003 | run twice | identical outputs except the sidecar timestamps |
| SC-004 | `curation_reasons.csv` | each exclusion has a reason, a source and a comment or representative |
| SC-005 | `curation_summary.json` | `closest_below` = 0.399 (03↔05) and `closest_above` = 0.639 (01↔04 or 04↔19) among the non-manual skills |
| R1 | `data/interim/coding/coding_assignments.csv` | unchanged by the renumbered script 9 |
