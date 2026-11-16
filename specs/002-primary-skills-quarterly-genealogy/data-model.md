# Data Model: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

All timestamps are ISO 8601 with offset, with `_utc` twins where used for comparisons
(Constitution V). Every dataset has a `.meta.json` provenance sidecar and a Frictionless schema
in `docs/data-dictionary/` (Constitution IV). Paths are relative to `data/`.

## Stage map

| Script | Output | Entity |
|---|---|---|
| `16_select_primary_repositories.py` | `interim/primary_quarterly/repositories.csv`, `repository_funnel.csv` | Primary Skill Repository |
| `17_clone_primary_repositories.py` | `raw/repos/<slug>/`, `interim/primary_quarterly/clones.csv` | (clone fields of the repository) |
| `18_detect_primary_adoption.py` | `interim/primary_quarterly/skill_introductions.csv`, `adoptions.csv` | Skill Introduction, Repository Adoption |
| `19_select_quarterly_versions.py` | `interim/primary_quarterly/quarterly_versions.csv` | Quarterly Version |
| `20_extract_quarterly_genealogies.py` | `interim/primary_quarterly/genealogies/<slug>.jsonl`, `genealogy_runs.csv`, `omniccg/<slug>/` | Genealogy Observation, Genealogy Run |
| `21_compute_quarterly_metrics.py` | `interim/primary_quarterly/quarterly_metrics.csv` | Quarterly Clone Metrics |
| `22_compare_adoption.py` | `processed/primary_quarterly/{quarterly_clone_dataset.csv, adoption_comparison.csv, adoption_summary.json, repository_funnel.csv, figures/}` | Adoption Comparison, Summary, Final Funnel |

No script modifies the output of another script (Constitution II).
Per-stage failures go to `interim/primary_quarterly/<stage>/failures.csv` (001 CLI contract).

## Primary Skill Repository (`repositories.csv`)

| Field | Type | Notes |
|---|---|---|
| repo_full_name, repo_slug, url | string | key `repo_full_name`; slug `owner__name` |
| skill_ids | list[string] | `repo:path` of each primary copy (`;`-joined) |
| content_shas | list[string] | primary content hashes |
| n_primary_copies | int | |
| language, stars, is_fork | from GitSkills `repos` | `language` may be empty |
| language_code | string | `py`, `java`, `cs`, `rb` or empty |
| eligibility | enum | `eligible`, `excluded` |
| exclusion_reason | enum | `unsupported_language`, `unknown_language`, `fork`, or empty (only reasons known to script 16; later exclusions are in the final funnel) |
| sha_status | string | `gitskills_no_sha`; the introduction SHA is recovered in `skill_introductions.csv` (Constitution II) |

Validation: one row per repository holding ≥ 1 `SKILL.md` copy of a primary content (FR-001);
no repository with only secondary/not-relevant skills (US1-3).

`repository_funnel.csv`: `step`, `reason`, `n_repositories`, `language` — counts per exclusion
reason (FR-004).

## Clone record (`clones.csv`)

`repo_full_name`, `clone_status` (`cloned`, `updated`, `failed`), `failure_reason`, `default_branch`,
`head_sha`, `fetched_at`, `anchor_sha`, `anchor_committed_at` (last commit of the default branch ≤
`primary_quarterly.end`).

## Skill Introduction (`skill_introductions.csv`)

| Field | Type | Notes |
|---|---|---|
| repo_full_name, skill_id, path | string | |
| intro_sha | string | first commit adding the file (following renames) |
| intro_authored_at, intro_committed_at | timestamp | |
| intro_quarter | string | e.g. `2025-Q3`, from committer date in UTC |
| removed_sha, removed_at | string, timestamp | deletion before anchor, if any |
| readded | bool | file deleted and added again |
| status | enum | `recovered`, `not_in_history`, `after_window` |

## Repository Adoption (`adoptions.csv`)

`repo_full_name`, `adoption_sha`, `adoption_committed_at`, `adoption_committed_at_utc`,
`adoption_quarter`, `adoption_skill_id` (earliest introduction, FR-006), `n_primary_skills`,
`status` (`recovered`, `adoption_unknown`, `before_window`, `after_window`), `reason`.

## Quarterly Version (`quarterly_versions.csv`)

| Field | Type | Notes |
|---|---|---|
| repo_full_name, quarter | string | key; quarters `2025-Q1` … `2026-Q3` (OmniCCG labels) |
| quarter_start_utc, quarter_end_utc | timestamp | e.g. `2025-01-01T00:00:00+00:00`, `2025-03-31T23:59:59+00:00` |
| version_sha | string | last commit of the quarter by committer date (UTC), OmniCCG selection (research Q6); empty unless `analyzed` |
| committed_at, authored_at | timestamp | of `version_sha` |
| status | enum | `analyzed`, `no_commits` (no commit in the quarter), `no_version` (before the first commit) |
| carried_from_quarter | string | for `no_commits`: quarter whose version holds the code |
| entered_later | bool | `version_sha` not an ancestor of the default branch's first-parent commit at quarter end |
| seq | int | position among analyzed versions (OmniCCG order) |
| period | enum | `before`, `after`, `unknown` (adoption unknown) |
| adoption_committed_at_utc | timestamp | boundary copied onto every row (FR-014) |
| n_commits_in_quarter | int | commits of the quarter in OmniCCG's eligible range |

State per quarter: `no_version` | `no_commits` | `analyzed`. Extraction outcomes are recorded by
script 20 in `genealogy_runs.csv`. For `no_commits`, `period` is derived from the quarter end.

## Genealogy Run (`genealogy_runs.csv`)

One row per repository × analyzed version, written by script 20:
`repo_full_name`, `quarter`, `version_sha`, `omniccg_match` (bool: the version is in OmniCCG's
`githistory.txt`), `run_status` (`ok`, `failed`, `no_clones`), `reason`, `extractor`,
`omniccg_version`, `clone_density` (OmniCCG `ccg_metrics.xml`, %; empty for the stub).

## Quarterly Clone Metrics (`quarterly_metrics.csv`)

| Field | Type | Notes |
|---|---|---|
| repo_full_name, quarter, version_sha | string | key `repo_full_name, quarter` |
| n_clone_classes | int | clone classes present |
| n_fragments | int | fragments in those classes |
| cloned_loc | int | union of fragment line ranges |
| total_loc | int | physical lines of analyzed files (`.py`, name without `test`) |
| clone_ratio | float | `cloned_loc / total_loc`; empty if `total_loc = 0` |
| clone_density | float | from OmniCCG `ccg_metrics.xml`, % |
| genealogies_born, genealogies_dead | int | since previous analyzed version |
| status | enum | `analyzed`, `no_commits`, `no_version`, `failed`, `no_clones` (`failed`/`no_clones` from `genealogy_runs.csv`) |
| carried_forward | bool | metrics copied from the previous analyzed version (`no_commits`) |

Rows exist for all 7 quarters of every eligible repository (SC-002).

## Adoption Comparison (`adoption_comparison.csv`)

One row per repository × metric (`n_clone_classes`, `n_fragments`, `cloned_loc`, `clone_ratio`):
`repo_full_name`, `language`, `metric`, `adoption_committed_at_utc`, `n_before`, `n_after`,
`mean_before`, `median_before`, `first_before`, `last_before`, same four for `after`,
`delta_median`, `delta_adjacent` (first after − last before), `direction` (`decreased`,
`increased`, `unchanged`), `comparable` (bool), `flag` (`no_before_period`, `no_after_period`,
`adoption_unknown`, empty).

## Summary (`adoption_summary.json`)

Per language and metric: `n_repositories`, `n_comparable`, counts per direction, `test`
(`wilcoxon`), `test_status` (`run`, `not_run_insufficient_n`), `statistic`, `p_value`,
`effect_size_rank_biserial`, `min_comparable_for_test`, and the boundaries
(`start`, `end`, quarter list). Wording field `interpretation = "descriptive association"`.

## Final dataset (`quarterly_clone_dataset.csv`)

Join of Quarterly Version × Quarterly Clone Metrics × Repository (language, stars) × Adoption:
one row per repository and quarter (FR-019), with `period` and the boundary on every row. Every
row has a `version_sha` or a status explaining its absence (`no_version`; `no_commits` with
`carried_from_quarter`) (SC-003).

## Final Funnel (`processed/primary_quarterly/repository_funnel.csv`)

`step` ∈ {`primary_repositories`, `eligible`, `cloned`, `adoption_recovered`, `comparable`},
`reason` (`unsupported_language`, `unknown_language`, `fork`, `clone_failed`, `adoption_unknown`,
`no_before_period`, `no_after_period`, empty), `language`, `n_repositories` (FR-004). Built by
script 22 from `repository_funnel.csv`, `clones.csv`, `adoptions.csv`, and
`adoption_comparison.csv`.
