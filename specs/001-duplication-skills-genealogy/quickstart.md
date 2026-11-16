# Quickstart: Validating the Pipeline

Run guide proving each stage works. Script contracts: [contracts/cli.md](contracts/cli.md);
schemas: [data-model.md](data-model.md).

## Prerequisites

- Linux/WSL, Python ≥ 3.12, `uv`, `git`.
- GitSkills database at `data/raw/agent_skills_release.db` (Linux filesystem, ~44 GB).
- OmniCCG CLI installed from `/home/denis/phd/OmniCCG/OmniCCG-CLI` (`./install.sh`, compiles
  NiCad and installs TXL) — stage 10 with `--extractor omniccg` only; check with `omniccg --help`.
- `GITHUB_TOKEN` in `.env` (already present, git-ignored) for clones and API calls.
- Disk: ~45 GB for the database plus space for clones (estimate after stage 5).

## Setup

```bash
uv sync
cp config/config.example.yaml config/config.yaml   # adjust paths, seeds, thresholds
uv run pytest                                       # all fixtures offline, stub extractor
```

## Scenario 1 — RQ1 candidates (US1)

```bash
uv run python scripts/1_extract_population.py
uv run python scripts/2_apply_skill_heuristic.py
```

Expected: `data/interim/population_exclusions.csv` counts reconcile with the population total
(exploratory reference: 1,877,981 representatives → 1,610,957 in population); every candidate row
has ≥ 1 matched term. Re-running produces byte-identical outputs (SC-001).

## Scenario 2 — Validation round trip (US2)

```bash
uv run python scripts/3_build_skill_validation.py --seed 2026
# the human fills human.csv and the agent fills agent.csv, independently
uv run python scripts/4_consolidate_skill_validation.py   # final decisions, disagreements.csv, kappa
```

Expected: same seed → same sample; no item left pending; disagreements resolved by the human's
label (`origin = human_decision`); `agreement.json` present.
Test shortcut: `uv run pytest tests/integration/test_validation.py`.

## Scenario 3 — Repositories and adoption (US3)

```bash
uv run python scripts/5_select_repositories.py
uv run python scripts/6_clone_repositories.py --workers 4
uv run python scripts/7_detect_adoption.py
uv run python scripts/8_mine_commits.py
uv run python scripts/9_finalize_rq2_repositories.py
```

Expected: every repository appears once with a status; funnel counts per language; kill stage 6
mid-run and restart → finished repositories are skipped (SC-005); an unreachable repository is in
`failures.csv` and others complete (SC-006).

## Scenario 4 — Genealogies with the stub, then OmniCCG (US4)

```bash
uv run python scripts/10_extract_genealogies.py --extractor stub
uv run python scripts/10_extract_genealogies.py --extractor omniccg --rebuild
```

Expected: stub output reproduces the Figure 1 genealogy for the fixture repository; switching
to OmniCCG changes no other stage (SC-009); every row has SHA, date, time, timezone.

## Scenario 5 — Commits and links (US5, US6)

```bash
uv run python scripts/11_flag_commits.py
# commit validation: human.csv and agent.csv, as in Scenario 2
uv run python scripts/12_consolidate_commit_validation.py
uv run python scripts/13_link_commits_genealogies.py
```

Expected: all links labeled `temporal co-occurrence (not causal)`; validated commits without
events kept with `event = none`.

## Scenario 6 — Before/after and final datasets (US7)

```bash
uv run python scripts/14_compare_periods.py --window-days 90
uv run python scripts/15_build_final_datasets.py
uv run pytest tests/contract/test_data_dictionaries.py
```

Expected: every observation labeled `before`, `after`, or `outside_window`; incomplete windows
flagged, not dropped; every column of `data/processed/rq*_*` documented (SC-004); every RQ2 row
has a repository and commit SHA (SC-003).
