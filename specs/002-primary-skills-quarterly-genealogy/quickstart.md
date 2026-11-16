# Quickstart: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

## Prerequisites

- Feature 001 stages 1–4 done: `data/processed/skill_decisions.csv` and
  `data/interim/population.csv` exist.
- `uv sync` (adds `matplotlib`); `config/config.yaml` with the `primary_quarterly` section
  ([contracts/cli.md](contracts/cli.md)).
- For real genealogies: OmniCCG from `/home/denis/phd/OmniCCG/OmniCCG-CLI` (commit `910ea80` or
  later; `omniccg --help` lists `--period`), installed with its `install.sh` (NiCad + TXL).
- `GITHUB_TOKEN` in `.env` (optional; avoids clone rate limits).

## Validation scenarios

### 1. Tests with the stub (no network, no OmniCCG)

```sh
uv run pytest tests/unit/test_quarters.py tests/unit/test_adoption_compare.py \
  tests/contract/test_genealogy_adapter.py tests/integration/test_primary_quarterly.py
```

Expected: a fixture repository created in 2025-Q2 with a primary skill added mid 2025-Q3 yields
7 quarterly rows: 2025-Q1 `no_version`, 2025-Q2 `before`, 2025-Q3 to 2026-Q3 `after` (one of them
`no_commits`, carried forward); the stub genealogy gives known per-quarter clone counts, and the comparison reports
`decreased` for the fixture.

### 2. Selection on real data

```sh
uv run python scripts/16_select_primary_repositories.py
```

Expected (2026-11-16 data): 14 repositories; 4 `eligible` (Python); funnel lists
`unsupported_language` 8 and `unknown_language` 2.

### 3. Clone, adoption, quarterly versions

```sh
uv run python scripts/17_clone_primary_repositories.py
uv run python scripts/18_detect_primary_adoption.py
uv run python scripts/19_select_quarterly_versions.py
```

Expected: `quarterly_versions.csv` has 7 rows per cloned eligible repository; each `analyzed`
row's `version_sha` is the last commit of its quarter by committer date (UTC), the same commit
`omniccg --since 2025-01-01 --until 2026-09-30 --period quarterly` lists in `githistory.txt`;
adoption rows show SHA and timestamp with offset.

### 4. Genealogies, metrics, comparison

```sh
uv run python scripts/20_extract_quarterly_genealogies.py --extractor omniccg
uv run python scripts/21_compute_quarterly_metrics.py
uv run python scripts/22_compare_adoption.py
```

Expected: every row of `data/interim/primary_quarterly/genealogy_runs.csv` has
`omniccg_match = true`; `data/processed/primary_quarterly/` holds `quarterly_clone_dataset.csv`,
`adoption_comparison.csv`, `repository_funnel.csv`, `adoption_summary.json` (`test_status = not_run_insufficient_n` with 4
repositories), and one figure per eligible repository with the adoption marked.

### 5. Reproducibility and resume

Re-run scripts 16–22: all skip finished units; with `--rebuild`, outputs are byte-identical
except run timestamps in `.meta.json` (SC-005). Interrupt script 20 mid-run and re-run: finished
repositories are skipped (SC-006).

Runtime: dominated by script 20 (one OmniCCG run of ≤ 7 versions per repository; minutes per
repository).
