# Data Model: Agent Labeling of the Remaining Skill Candidates

Paths relative to `data/`; `al/` = `interim/agent_labels/`. Every dataset has a `.meta.json`
provenance sidecar and a schema in `docs/data-dictionary/`. Timestamps ISO 8601 with offset.

## Stage map

| Script | Outputs | Entities |
|---|---|---|
| `5_estimate_agent_error.py` | `processed/agent_error.json`, `processed/agent_error_items.csv` | Agent Error Estimate |
| `6_label_remaining_candidates.py` | `al/run_manifest.json`, `al/raw/`, `al/responses/`, `al/attempts.csv`, `al/ledger.csv`, `al/labels.csv` | Labeling Item, Agent Label, Run Ledger |
| `7_build_rq1_labels.py` | `processed/rq1_labels.csv`, `processed/rq1_counts.csv`, `processed/primary_ranking.csv` | Final Candidate Label, Counts, Primary Ranking |

## Agent Error Estimate (`agent_error.json`, `agent_error_items.csv`)

`agent_error_items.csv`: `item_id`, `stratum`, `agent_label`, `final_label`, `match`.
`agent_error.json`, for `overall`, `strong`, `weak`: `n`, `labels` (order `not_relevant`,
`secondary`, `primary`), `confusion` (rows final, columns agent), per class `precision`,
`recall` with `ci95` (Wilson), `accuracy`, `kappa`, `kappa_linear`; plus `model`, `template_sha256`.

## Run Manifest (`al/run_manifest.json`)

`labeling_version` (`v1`: the labeling run generation, i.e. the `al/` directory), `model`,
`prompt_template` (file name identifies the prompt version, e.g. `skill_labeling_v1`),
`template_sha256`, `cli_version`,
`created_at`, `scope_size`, `budget_usd`. Immutable after creation (FR-004).

## Agent Label (`al/labels.csv`, one row per in-scope item)

| Field | Type | Notes |
|---|---|---|
| item_id | string | `skill-<content_sha[:12]>` |
| content_sha | string | key to candidates |
| stratum | string | `strong` / `weak` |
| status | enum | `ok`, `invalid`, `failed`, `pending` |
| agent_label | enum | `primary`, `secondary`, `not_relevant`; empty unless `ok` |
| comment | string | agent's justification |
| attempts | int | attempts so far |
| last_reason | string | reason of the last failure/invalid response |
| model | string | from the manifest |
| template_sha256 | string | SHA-256 of the prompt template (manifest) |
| prompt_sha256 | string | SHA-256 of this item's rendered prompt |
| input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens | int | summed over attempts |
| cost_usd | float | summed over attempts |
| duration_ms | int | last attempt |
| labeled_at | timestamp | when the valid response was stored |

## Attempt (`al/attempts.csv`, append-only)

`item_id`, `attempt`, `status` (`ok`, `invalid`, `failed`, `usage_limit`: refused by the
subscription quota, not counted toward `max_attempts`), `reason`, `cost_usd`, tokens,
`duration_ms`, `prompt_sha256`, `finished_at`.

## Run Ledger (`al/ledger.csv`, append-only, one row per batch)

`run_id`, `batch`, `started_at`, `finished_at`, `items_sent`, `ok`, `invalid`, `failed`,
`batch_cost_usd`, `cumulative_cost_usd`, `done_total`, `pending_total`, `mean_cost_per_item`,
`projected_total_usd`, `budget_usd`, `stop_reason` (`completed`, `budget`, `interrupted`, `usage_limit`, empty).

## Final Candidate Label (`processed/rq1_labels.csv`, 31,502 rows)

| Field | Type | Notes |
|---|---|---|
| content_sha, item_id, skill_id | string | representative skill id from candidates |
| stratum | string | `strong` / `weak` |
| final_label | enum | `primary`, `secondary`, `not_relevant`; empty for `unlabeled` |
| origin | enum | `validated` (380), `agent_only`, `manual` (`interim/manual_labels.csv`), `unlabeled` (pending or failed) |
| agent_label | enum | agent's label (validation `agent.csv` or this run) |
| comment | string | agent comment (`agent_only`) or final comment (`validated`) |
| unlabeled_reason | string | for `unlabeled`: `last_reason` from `al/labels.csv` (e.g. `invalid: unknown decision`), else empty |
| model, prompt_template, template_sha256 | string | labeling conditions; `prompt_template` is the template file name (e.g. `skill_labeling_v1.md`), the prompt version |
| n_copies, n_repos, total_stars, max_stars, max_stars_nonfork, top_repo_nonfork, stars_missing | | popularity (R9) |
| top_repo, top_repo_is_fork | string, bool | repository with `max_stars` (forks included) and whether it is a fork |
| n_fork_repos | int | repositories holding a copy that are forks (FR-015) |
| commit_sha, sha_status | string | empty / `gitskills_no_sha` (Constitution II; GitSkills stores no SHAs) |

Validation: exactly one row per candidate; `origin = validated` ⇔ item in `items.csv`;
`unlabeled_reason` non-empty ⇔ `origin = unlabeled`.

## Counts (`processed/rq1_counts.csv`)

`label`, `origin`, `stratum` (`strong`, `weak`, `all`), `n_contents`, `n_skill_copies`,
`n_repos`, `corrected_n_contents`, `ci95_low`, `ci95_high` (corrected columns only for
`origin = all`), and the agent's error for that label and stratum from `agent_error.json`:
`agent_precision`, `agent_precision_ci95_low`, `agent_precision_ci95_high`, `agent_recall`
(filled on `agent_only` and `all` rows; SC-006).

## Primary Ranking (`processed/primary_ranking.csv`)

`rank`, `content_sha`, `item_id`, `skill_id`, `origin`, `max_stars_nonfork`, `top_repo_nonfork`,
`top_repo_url`, `n_repos`, `n_fork_repos`, `total_stars`, `skill_url` (GitHub link of the
representative), `commit_sha` (empty), `sha_status` (`gitskills_no_sha`).
Order: `max_stars_nonfork` desc, `n_repos` desc, `content_sha` asc (FR-016).
