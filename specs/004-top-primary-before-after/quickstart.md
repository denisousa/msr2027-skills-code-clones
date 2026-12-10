# Quickstart: Before/After Clone Genealogy (004)

## Prerequisites

- Python ≥ 3.12 environment with the project installed (`uv sync`). `lifelines` and
  `statsmodels` are added by this feature.
- `config/config.yaml` containing the `before_after` section (see `contracts/cli.md`).
- Scripts 1–9 already run. Script 8, the curation of feature 005, produces the kept-skill list.
- OmniCCG CLI with MeClonDe on the `PATH` (`/home/denis/phd/OmniCCG/OmniCCG-CLI`, commit
  `3079f1c` or later, which adds Rust, TypeScript and JavaScript).
- A GitHub token in `.env`, used for cloning only.

## Validate without OmniCCG (stub)

```bash
uv run pytest tests/unit/before_after tests/contract/test_genealogy_adapter.py \
              tests/integration/test_before_after.py
```

Expected: all pass. The integration test runs scripts 10–19 on fixture repositories with the stub
extractor and checks the following:

- the lifetime and activity rules and their exclusion reasons (US1);
- symmetric windows, a `no_commits` point that is carried forward and flagged, and failure
  isolation (US2);
- a share of 0.75 for 6 consistent and 2 inconsistent changes, and `no_class_changes` for an
  empty window (US5);
- `fragments_removed`, `diverged` and `censored` endings, and a lineage spanning adoption that
  is censored at the baseline (US5);
- the `co_author_trailer` and `skill_mention` marks, `agent_touched`, and `not_attributable`
  (US6);
- the time series skipped below 4 analyzed versions per window (FR-030).

## Full run

```bash
for s in 10_list_primary_projects 11_clone_projects 12_select_projects \
         13_mark_agent_commits 14_extract_genealogies 15_build_precision_sample; do
  uv run python scripts/$s.py --config config/config.yaml
done
# Human step: label data/interim/before_after/precision_sample.csv into
#             data/manual/clone_precision/<coder>.csv (pair_id, is_clone, comment, coder)
for s in 16_compute_version_metrics 17_compute_evolution 18_compare_windows 19_build_figures; do
  uv run python scripts/$s.py --config config/config.yaml
done
```

## Checks after a run

| Check | Where | Expected |
|---|---|---|
| SC-001 | `candidates.csv` | every listed project has a `status`; every `excluded` one has a `reason` |
| SC-002 | `adoption.csv` | `history_before_days ≥ skill_age_days` for all selected projects; equal before and after interval counts |
| SC-003 | `selection_summary.json` | 10 selected, or the shortfall with counts per reason |
| SC-004 | `versions.csv`, `observations.jsonl` | every row has a `version_sha` or a `status` |
| SC-005 | `docs/data-dictionary/` | one schema per new dataset; the contract test passes |
| SC-006 | re-run with the same inputs | identical outputs except run timestamps |
| SC-007, SC-008 | `comparison.csv`, `evolution_comparison.csv` | one row per project, threshold and window, with precision filled in |
| SC-009 | `lifetimes.csv` | `ending = censored` ⇔ `event = false` |
| SC-010 | `commits.csv`, `summary.json` | every commit has `rule`; every project states whether it is attributable |
| SC-011 | `its.csv` | a result or a `skip_reason` for every project |
