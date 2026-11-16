# Quickstart: Agent Labeling of All Remaining Skill Candidates

## Prerequisites

- Feature 001 stages 1–4 done (`skill_candidates.jsonl`, `validation/skills/`,
  `skill_decisions.csv`).
- Claude Code CLI (`claude`) logged in; `config/config.yaml` with the `agent_labeling` section
  ([contracts/cli.md](contracts/cli.md)).

## 1. Offline tests (no agent calls)

```sh
uv run pytest tests/unit/test_agent_error.py tests/unit/test_agent_labeling.py \
  tests/unit/test_rq1_labels.py tests/integration/test_us_rq1_phase2.py
```

Expected: agent error matches a hand-computed confusion matrix; a stubbed `claude` binary labels
fixture items, a second run sends nothing, an invalid response is retried, the budget stop
triggers; the final dataset has one row per candidate with correct origins and ranking.

## 2. Agent error on the validated sample

```sh
uv run python scripts/5_estimate_agent_error.py
```

Expected (2026-11-16 data): 380 items; agent `primary` precision 12/12, recall 12/13; kappa
reported overall and per stratum.

## 3. Dry run and smoke run

```sh
uv run python scripts/6_label_remaining_candidates.py --dry-run
uv run python scripts/6_label_remaining_candidates.py --limit 20
```

Expected: dry run reports 31,122 in scope and ~US$ 1,750 projected; prompt parity passes for all
380 validated items; the smoke run labels 20 items with cost recorded per item in `labels.csv`
and one ledger row.

## 4. Full run (resumable)

```sh
uv run python scripts/6_label_remaining_candidates.py
```

Expected: ~4–5 hours with 8 workers; `ledger.csv` shows cumulative cost ≤ US$ 1,800; rerunning
sends only pending/failed items.

## 5. Final dataset and ranking

```sh
uv run python scripts/7_build_rq1_labels.py
```

Expected: `rq1_labels.csv` with 31,502 rows (380 `validated`); counts per label × origin ×
stratum with corrected counts and 95% intervals; `primary_ranking.csv` ordered by stars, the
input of feature 004.
