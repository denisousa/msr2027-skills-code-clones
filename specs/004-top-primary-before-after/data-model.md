# Data Model: Before/After Clone Genealogy of the Top 10 Primary Projects

**Feature**: `004-top-primary-before-after` | **Date**: 2026-12-10

All datasets are CSV or JSON Lines with a `.meta.json` provenance sidecar and a Frictionless
schema in `docs/data-dictionary/`. Timestamps are ISO 8601 with offset (UTC). Paths are relative
to `paths.data_dir`.

- **Inputs**: `interim/before_after/`.
- **Results**: `processed/before_after/`.
- **Manual labels**: `manual/clone_precision/`.

## Entities

### Candidate Project — `interim/before_after/candidates.csv` (script 10, completed by 12)

| Field | Type | Notes |
|---|---|---|
| `repo_full_name` | string | `owner/name`, key |
| `repo_slug`, `url` | string | clone folder (`owner__name`) and clone URL (`before_after.clone_url_template`) |
| `skill_item_ids` | string | `;`-joined item ids of the curated primary skills it holds |
| `skill_paths` | string | `;`-joined paths of those `SKILL.md` copies, same order (adoption is searched there) |
| `representative_item_ids` | string | 005 representative for near-duplicates |
| `label_origin` | enum | `validated`, `agent_only`, `manual` (strongest among its skills) |
| `language` | string | main language: GitSkills, or the researcher's correction |
| `language_source` | string | `gitskills`, or `manual` when set by `config/before_after/language_overrides.csv` (FR-013) |
| `language_code` | string | OmniCCG code, empty if unsupported |
| `stars` | integer | GitSkills snapshot |
| `is_fork` | boolean | |
| `rule_reachable`, `rule_not_fork`, `rule_has_source`, `rule_language_supported`, `rule_adoption_known`, `rule_lifetime`, `rule_full_interval`, `rule_activity_before`, `rule_activity_after`, `rule_active_intervals_before` | boolean or empty | empty = not evaluated (an earlier rule failed); the two activity rules are always evaluated together |
| `status` | enum | `selected`, `eligible_not_selected`, `excluded` |
| `reason` | string | first failing rule: `unreachable`, `fork`, `no_source`, `unsupported_language`, `adoption_unknown`, `insufficient_before_history`, `no_full_interval` (skill younger than one interval, n = 0), `insufficient_activity_before`, `insufficient_activity_after` (both `;`-joined when both fail), `inactive_before_intervals` (FR-007a, 2026-12-11) |
| `rank` | integer | eligible only |

**Status flow**: `listed` → (clone) → `excluded` or (adoption, rules) → `eligible` → rank →
`selected` or `eligible_not_selected`.

**Rule details**: `rule_has_source` holds when the default branch has a file with an extension
of the project's MeClonDe language; for an unsupported language, GitHub's main language stands
for it and `rule_language_supported` gives the reason.

### Clone Log — `interim/before_after/clone_log.csv` (script 11)

`repo_full_name`, `clone_status` (`cloned`, `updated`, `failed`), `failure_reason`,
`default_branch`, `head_sha`, `fetched_at`.

### Adoption — `interim/before_after/adoption.csv` (script 12)

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `skill_item_id`, `skill_path` | string | |
| `adoption_sha`, `adoption_at` | string | earliest primary skill commit (FR-003) |
| `first_commit_at` | string | committer time of the first commit |
| `cutoff_at` | string | 2026-11-24T00:00:00Z |
| `skill_age_days`, `history_before_days` | float | |
| `intervals_n` | integer | `floor(skill_age_days / 30)` |
| `since_date`, `until_date` | date | OmniCCG boundaries (research R3) |
| `commits_before`, `commits_after` | integer | FR-007 counts |
| `same_day_pre_adoption_commits` | integer | research R3 boundary detail |
| `active_intervals_before` | integer | before-intervals with a non-merge commit (FR-007a); in the 2026-12-10 snapshot, filled only for the projects cloned when the rule was added |
| `later_events` | string | `;`-joined `kind:item_id:sha7:date`, kind ∈ {`added` (another primary skill), `renamed`, `removed`}, up to the cut-off |
| `skill_item_id`, `skill_path` | string | the skill whose commit is the adoption |

### Window Commit Message — `interim/before_after/window_commit_messages.jsonl` (script 12b)

One row per window commit, in the order of `window_commits.csv` (added 2026-12-11). Schema:
`before_after_window_commit_messages.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `sha` | string | |
| `window`, `point_index` | enum, integer | as in `window_commits.csv` |
| `author_name` | string | as recorded by git |
| `message` | string | full message: subject, body and trailers |

### Agent Commit — `interim/before_after/commits.csv` (script 13)

One row per non-merge commit in [since, until]:

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `sha`, `committed_at`, `author_name` | string | |
| `window` | enum | `before`, `after` |
| `is_agent` | boolean | |
| `rule` | enum | `co_author_trailer`, `skill_mention`, `both`, `none` |
| `agent_names` | string | matched names from the configured list |
| `files` | string | `;`-joined paths changed against the first parent |
| `message` | string | full commit message, trailers included (added 2026-12-11); newlines kept inside the quoted CSV field |

### Analyzed Version — `processed/before_after/versions.csv` (script 14)

One row per (project, threshold, window commit). Every commit of the windows is a version
(spec FR-012, amended 2026-12-10), so there are no intervals, no `no_commits` points and nothing
is carried forward. Schema: `before_after_versions.schema.json`.

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `threshold` | string, float | |
| `history_index` | integer | position in OmniCCG's order, oldest first, from 0 |
| `window` | enum | `before` (ahead of the adoption commit), `after` |
| `point_index` | integer | commits from adoption: −k…−1 before (baseline −1), 0 = adoption, 0…m−1 after |
| `version_sha`, `committed_at` | string | full hash; committer time in UTC (ISO 8601) |
| `is_merge` | boolean | more than one parent |
| `is_adoption` | boolean | the adoption commit (point 0) |
| `is_baseline` | boolean | last commit before adoption (point −1) |
| `status` | enum | `analyzed`, `failed` (the whole run of the project failed) |
| `clone_classes` | integer | live clone classes at the version; empty when failed |
| `clone_density` | float | OmniCCG clone density (%); empty when failed or unknown |

### Genealogy Observation — `processed/before_after/observations.jsonl` (script 14)

One row per (lineage, version), following the 002 adapter contract plus `window`,
`point_index`, `threshold` and `death_label`. Schema: `before_after_observations.schema.json`. The 002 fields are `genealogy_id`, `lineage_id`, `clone_class_id`,
`version_sha`, `change_pattern`, `evolution_pattern`, `state`, `fragments` (file, start and end
lines), `birth_type` and `death_type`. See `contracts/genealogy-adapter-meclonde.md`.

### Version Metrics — `processed/before_after/version_metrics.csv` (script 16)

FR-016 per version and threshold: `clone_classes`, `cloned_fragments`, `cloned_lines`,
`total_lines`, `clone_ratio`, `methods_total`, `methods_in_classes`, `methods_in_classes_share`,
`largest_class`, `lineages_created`, `lineages_removed`. (`carried_forward` is dropped: every
commit is analyzed, so no point is carried forward.)

### Class Change — `processed/before_after/class_changes.csv` (script 17)

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `threshold`, `genealogy_id`, `lineage_id` | | |
| `from_sha`, `to_sha`, `window` | | window of `to_sha` (research R6) |
| `pattern` | enum | `consistent`, `inconsistent` |
| `evolution` | enum | `same`, `addition`, `subtraction` |
| `agent_touched` | boolean | research R10; empty in the before window if not computed |
| `agent_commit_shas` | string | |

### Genealogy Lifetime — `processed/before_after/lifetimes.csv` (script 17)

One row per (lineage, window, threshold):

| Field | Type | Notes |
|---|---|---|
| `repo_full_name`, `threshold`, `genealogy_id`, `lineage_id`, `window` | | |
| `born_in_window` | boolean | false = left-truncated, kept out of the survival curves |
| `start_sha`, `end_sha` | string | |
| `days` | float | |
| `ending` | enum | `fragments_removed`, `diverged`, `ended_unknown`, `censored` |
| `death_label` | string | original OmniCCG label (research R7) |
| `event` | boolean | `ending != censored` |
| `late_propagation` | boolean | |
| `lp_inconsistent_sha`, `lp_consistent_sha` | string | |

### Precision Sample and Labels — scripts 15 and 16

- `interim/before_after/precision_sample.csv`: `pair_id`, `repo_full_name`, `version_sha`,
  `score`, `band`, the left and right fragments (file, lines), and both code excerpts.
- `manual/clone_precision/<coder>.csv`: `pair_id`, `is_clone` (`yes`/`no`), `comment`, `coder`.
  Written by hand, never by a script.
- `processed/before_after/precision.csv`: `repo_full_name`, `threshold`, `labeled`, `precision`,
  `ci_low`, `ci_high`.

### Evolution Comparison — `processed/before_after/evolution_comparison.csv` (script 18)

One row per (project, threshold, window, label subset):

| Field | Type | Notes |
|---|---|---|
| `consistent_n`, `inconsistent_n`, `consistent_share` | | share empty with `share_reason = no_class_changes` |
| `consistent_share_agent`, `consistent_share_not_agent` | | after window only; `attribution = not_attributable` when there are no agent commits |
| `endings_*` | integer | one column per ending class |
| `subtraction_n`, `addition_existing_n` | integer | |
| `created_per_version` | float | |
| `late_propagation_n`, `late_propagation_share` | | |
| `born_n`, `left_truncated_n`, `median_lifetime_days` | | median empty with `median_reached = false` |
| `logrank_p` | float | one value per project and threshold |
| `precision`, `precision_ci_low`, `precision_ci_high` | | FR-031 |
| `label_subset` | enum | `all`, `validated` |

### Comparison — `processed/before_after/comparison.csv` and `summary.json` (script 18)

- Per project and threshold, as in 002: window summaries (mean, median, first, last) and the
  `direction` of each FR-017 metric.
- `its.csv`: `level_change`, `slope_change` and their CIs, or `skip_reason`.
- `summary.json`: direction counts, paired test results (or `skip_reason`), the agent error
  attached to agent-only results (FR-020), and whether each direction holds across thresholds
  (FR-013a, FR-031).

### Figures — `processed/before_after/figures/` (script 19)

Per selected project and threshold:

- `<repo>_series.png`: clone ratio series with adoption marked.
- `<repo>_survival.png`: survival curves of both windows.
- `<repo>_consistency.png`: share of consistent changes per version, with adoption marked.
