# Contract: Scripts 5–7 (CLI)

Common options, atomic outputs, `.meta.json` sidecars, resume, `failures.csv`, exit codes
(`0` ok, `2` some units failed, stopped by budget, or interrupted by SIGINT, `1` fatal) follow 001 `contracts/cli.md`.

| Script | Reads | Writes | Options |
|---|---|---|---|
| `5_estimate_agent_error.py` | `interim/validation/skills/{items,agent}.csv`, `processed/skill_decisions.csv` | `processed/agent_error.json`, `processed/agent_error_items.csv` | — |
| `6_label_remaining_candidates.py` | `interim/skill_candidates.jsonl`, `interim/validation/skills/{items.csv,agent.csv,content/}` (+ `agent_prompts/` when present), prompt template | `interim/agent_labels/*` | `--dry-run`, `--limit N`, `--workers N`, `--batch-size N`, `--new-version` |
| `7_build_rq1_labels.py` | candidates, `items.csv`, `skill_decisions.csv`, `validation/skills/agent.csv`, `interim/agent_labels/labels.csv`, `interim/population.csv`, DB `repos`, `processed/agent_error_items.csv`, `processed/agent_error.json` | `processed/rq1_labels.csv`, `processed/rq1_counts.csv`, `processed/primary_ranking.csv` | `--bootstrap N` (default 2000), `--seed` |

## Configuration (`agent_labeling` section)

```yaml
agent_labeling:
  model: claude-opus-5-5                       # must equal validation.agent_model
  prompt_template: config/prompts/skill_labeling_v1.md
  labeling_version: v1
  workers: 8
  batch_size: 500
  max_attempts: 3
  budget_usd: 1800
  prior_cost_per_item_usd: 0.0563              # validation mean, used before the first batch
  claude_bin: claude
```

## Script 6 guarantees

- Before labeling: checks prompt parity on the 380 validated items (R1) and the run manifest
  (model, template hash); aborts on mismatch. Logs the 10 longest in-scope items (R11).
- `--dry-run`: prints scope size, items done/pending, and projected total cost; calls no agent.
- `--limit N`: labels at most N pending items (pilot or smoke run) under the same rules.
- Stops before a batch that would exceed `budget_usd`; writes the ledger row with
  `stop_reason = budget` and exits `2`.
- Never re-sends an item with a valid response; never edits feature 001's files.
- On SIGINT finishes in-flight items, writes the ledger with `stop_reason = interrupted`.
