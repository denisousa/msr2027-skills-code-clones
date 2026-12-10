# Quickstart: Agent Labeling of the Remaining Skill Candidates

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

## 4. Labeling in slices (resumable)

```sh
uv run python scripts/6_label_remaining_candidates.py --limit 311   # 1% of the scope per run
```

Repeat until the cap; check `done_total` in `al/ledger.csv` first and trim `--limit` so the cap is
not passed. Part 1 stopped at 10% (3,112 agent labels, US$ 176.14). Without `--limit`, the run
labels the whole scope (~4–5 hours with 8 workers, cumulative cost ≤ US$ 1,800). Rerunning sends
only pending/failed items.

## 5. Final dataset and ranking

```sh
uv run python scripts/7_build_rq1_labels.py
```

Expected: `rq1_labels.csv` with 31,502 rows (after Part 1: 380 `validated`, 3,112 `agent_only`,
1 `manual`, 28,009 `unlabeled`); counts per label × origin × stratum with corrected counts and 95%
intervals, for the labeled items only; `primary_ranking.csv` ordered by stars (62 `primary` after
Part 1), the input of the later analyses.
