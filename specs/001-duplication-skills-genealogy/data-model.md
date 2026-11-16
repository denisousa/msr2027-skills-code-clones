# Data Model: Duplication-Related Agent Skills and Clone Genealogy

Entities from [spec.md](spec.md) mapped to the datasets the pipeline produces. Column-level
documentation is generated as Frictionless Table Schemas in `docs/data-dictionary/` (R12).

**Conventions**

- Timestamps: ISO 8601 with offset (e.g., `2026-03-14T10:22:05-03:00`); a `_utc` twin column
  is added where comparisons are made.
- `skill_id` = `<repo_full_name>:<path>`; `content_sha` = GitSkills `file_sha`.
- `repo_slug` = `<owner>__<name>` (filesystem-safe).
- Every dataset has a `.meta.json` sidecar (provenance) and is never edited by hand.
- Status columns use fixed vocabularies listed per entity; nothing is dropped, only labeled.

## Stage map

| # | Script | Output (location) | Entity |
|---|---|---|---|
| 1 | `1_extract_population.py` | `interim/population.csv`, `interim/population_exclusions.csv` | Skill |
| 2 | `2_apply_skill_heuristic.py` | `interim/skill_candidates.jsonl` | Candidate Skill |
| 3 | `3_build_skill_validation.py` | `interim/validation/skills/items.csv`, `human.csv`, `agent.csv` | Validation Item |
| 4 | `4_consolidate_skill_validation.py` | `disagreements.csv`, `processed/skill_decisions.csv`, `agreement.json` | Reviewer / Final Decision |
| 5 | `5_select_repositories.py` | `interim/study_repositories.csv` | Study Repository |
| 6 | `6_clone_repositories.py` | `raw/repos/<repo_slug>/`, `interim/clones.csv` | Study Repository (clone fields) |
| 7 | `7_detect_adoption.py` | `interim/adoptions.csv` | Adoption Event |
| 8 | `8_mine_commits.py` | `interim/commits/<repo_slug>.jsonl`, `interim/analyzed_versions.csv` | Commit Record, Analyzed Version |
| 9 | `9_finalize_rq2_repositories.py` | `interim/rq2_repositories.csv` | Study Repository (windows, eligibility) |
| 10 | `10_extract_genealogies.py` | `interim/genealogies/<repo_slug>.csv` | Genealogy Observation |
| 11 | `11_flag_commits.py` | `interim/flagged_commits.jsonl`, commit validation sheets | Commit Record (flags) |
| 12 | `12_consolidate_commit_validation.py` | `processed/commit_decisions.csv`, `agreement.json` | Reviewer / Final Decision |
| 13 | `13_link_commits_genealogies.py` | `processed/commit_genealogy_links.csv` | Commit–Genealogy Link |
| 14 | `14_compare_periods.py` | `processed/period_metrics.csv` | Period Metrics |
| 15 | `15_build_final_datasets.py` | `processed/rq1_*.csv`, `processed/rq2_*.csv`, `processed/rq2_tests.csv` | Final datasets |

Paths are relative to the configured `data_dir` (`data/`).

## Skill (population)

| Field | Type | Notes |
|---|---|---|
| skill_id | string | repo + path |
| repo_full_name | string | |
| path | string | |
| content_sha | string | |
| filename | string | exact basename |
| location_class | string | from GitSkills |
| is_representative | bool | `dedup_primary` |
| in_population | bool | FR-003 |
| exclusion_reason | enum | `not_exact_skill_md`, `invalid_frontmatter`, `no_content`, empty |
| commit_sha | string | empty (GitSkills has no SHAs) |
| sha_status | enum | `gitskills_no_sha`; `enriched_from_git` once adoption is recovered (Constitution II) |

Population = representatives with `filename = 'SKILL.md'` and `frontmatter_valid = 1`.

## Candidate Skill

| Field | Type | Notes |
|---|---|---|
| content_sha | string | key |
| skill_id | string | representative occurrence |
| name, description, content | string | from GitSkills |
| matched_terms | list[string] | term ids |
| matched_fields | list[enum] | `name`, `description`, `content` |
| match_snippets | list[string] | ±80 chars around each match, for reviewers |
| strength | enum | `strong` if any strong term matched, else `weak` |
| noncode_flags | list[string] | e.g., `data_dedup_context` |
| selection_reason | string | human-readable, generated from the above |
| heuristic_version | string | e.g., `skill_terms_v1` |
| n_copies | int | occurrences named `SKILL.md` sharing `content_sha` |

## Validation Item, Reviewer Decision, Final Decision

Shared structure for skills and commits (`kind` = `skill` | `commit`).

**Validation Item** (`items.csv`): `item_id`, `kind`, `ref` (content_sha or repo+commit SHA),
`stratum`, `sampled` (bool), `sample_seed`, `sample_size`, `population_size`.

**Reviewer Decision** (`human.csv` and `agent.csv`, one file per reviewer, never overwritten by
scripts once a decision is filled): `item_id`, `link`, `content_path`, `matched_terms`, `matched_text`, `decision`, `comment`. The file
name identifies the reviewer; the agent's model id is `validation.agent_model` in the config and
is recorded in `agreement.json` and the provenance sidecar.

- Skill decisions: `primary` | `secondary` | `not_relevant`.
- Commit decisions: `duplication_related` | `not_duplication_related`.

**Final Decision**: `item_id`, `kind`, `ref`, `decision_human`, `decision_agent`,
`final_decision` (= `decision_human`), `origin` (`agreement` | `human_decision`).

State transitions: `pending` (either sheet incomplete) → (`agreement` | `human_decision`). Final
datasets are blocked while any item is pending (SC-007). Disagreements are also written to
`disagreements.csv` with both labels and comments.

## Study Repository

| Field | Type | Notes |
|---|---|---|
| repo_full_name, repo_slug, url | string | |
| skill_ids, content_shas | list[string] | validated positive skills in this repo |
| best_label | enum | `primary` if any primary skill, else `secondary` |
| holds_representative | bool | vs. copies only |
| language, stars, is_fork | from GitSkills `repos` | |
| clone_status | enum | `cloned`, `updated`, `failed` |
| clone_failure_reason | string | |
| head_sha, fetched_at | string | at clone/update time |
| anchor_sha, anchor_committed_at | string | last commit ≤ `analysis_end` |
| exclusion_reasons | list[enum] | `unsupported_language`, `unknown_language`, `pending_language_support` (C, PHP until OmniCCG supports them), `fork`, `low_stars`, `too_large`, `clone_timeout`, `clone_failed`, `no_adoption`, `insufficient_merge_commits`, `no_clones`, `incomplete_window` (flag only) |
| rq2_eligible | bool | no blocking exclusion reason |

## Adoption Event

| Field | Type | Notes |
|---|---|---|
| repo_full_name, skill_id | string | |
| adoption_sha | string | first commit adding the file (following renames) |
| adoption_authored_at, adoption_committed_at | timestamp | with offset |
| relevant_content_sha_commit, relevant_content_at | string, timestamp | first version matching the heuristic, if later than adoption |
| present_at_anchor | bool | |
| removal_sha, removal_at | string, timestamp | if deleted before anchor |
| recovery_status | enum | `recovered`, `not_in_history`, `outside_window` |
| is_boundary | bool | earliest relevant adoption in the repo (FR-025) |

## Analyzed Version

`repo_full_name`, `seq` (0..n, OmniCCG order), `merge_sha`, `committed_at`, `authored_at`,
`prev_merge_sha`, `interval_start_at`, `n_commits_in_interval`, `period` (`before` | `after` |
`outside_window`). Selection replicates OmniCCG's merge mode (all reachable merges; research R8).
`outside_window` versions are listed but never sent to the extractor (FR-020).

## Commit Record

| Field | Type | Notes |
|---|---|---|
| repo_full_name, sha | string | key |
| authored_at, committed_at | timestamp | with offset; `_utc` twins |
| author_tz_offset | string | e.g., `-03:00` |
| message | string | full message |
| is_merge | bool | |
| files_changed | list[string] | paths |
| analyzed_merge_sha | string | interval containing the commit's committer date (R8) |
| is_ancestor_of_interval_end | bool | the interval's closing merge actually integrates it |
| dup_flag | bool | commit heuristic |
| dup_matched_terms | list[string] | |
| heuristic_version | string | |

## Genealogy Observation

| Field | Type | Notes |
|---|---|---|
| repo_full_name | string | |
| genealogy_id | string | stable within repo |
| lineage_id | string | after splits |
| clone_class_id | string | clone group at this version |
| merge_sha, committed_at | string, timestamp | analyzed version |
| committed_date, committed_time, timezone | string | as required by the spec, derived from `committed_at` |
| committed_at_source | enum | `omniccg` (`version@date` in `ccg_data.xml`), or `git` for versions OmniCCG merged as unchanged and for the stub |
| commit_author | string | `version@author` from OmniCCG |
| change_pattern | enum | `same`, `consistent`, `inconsistent`, `none` (origin) |
| evolution_pattern | enum | `same`, `addition`, `subtraction`, `none` (origin) |
| state | enum | `born`, `alive`, `dead` |
| fragments | list[object] | `{file, start_line, end_line, function}` |
| n_fragments | int | |
| language, detector, detector_config_hash | string | |
| extractor | enum | `stub`, `omniccg` |

## Commit–Genealogy Link

`repo_full_name`, `commit_sha`, `commit_decision` (final), `genealogy_id`, `lineage_id`,
`event` (`death`, `consistent_change`, `inconsistent_change`, `subtraction`, `split`),
`interval_start_sha`, `interval_end_sha`, `n_commits_in_interval`, `is_ancestor_of_interval_end`,
`commit_touches_clone_file` (bool), `link_label` = `temporal co-occurrence (not causal)`.
Unlinked validated commits appear with empty genealogy fields and `event = none`.

## Period Metrics

Per `repo_full_name` × `period` (`before`, `after`):
`boundary_at`, `window_days`, `window_start`, `window_end`, `covered_days`, `incomplete_window`,
`n_analyzed_versions`, `n_genealogies`, `n_clone_classes_mean`, `clone_density_mean`,
`n_same_change`, `n_consistent`, `n_inconsistent`, `n_same_evolution`, `n_addition`,
`n_subtraction`, `n_clone_deaths`, `n_dup_commits_validated`, `n_linked_events`, `language`,
`best_label`.

## Final datasets

- **RQ1**: `rq1_population_funnel.csv` (counts per step and exclusion reason),
  `rq1_candidates.csv` (without full content; content in the JSONL), `rq1_skill_decisions.csv`,
  `rq1_term_frequencies.csv`, `rq1_agreement.json`.
- **RQ2**: `rq2_repository_funnel.csv` (per filter and language), `rq2_period_metrics.csv`,
  `rq2_commit_genealogy_links.csv`, `rq2_tests.csv` (Wilcoxon results and effect sizes, overall
  and per language).
