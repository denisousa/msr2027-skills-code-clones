---
description: "Task list for 004 before/after clone genealogy"
---

# Tasks: Before/After Clone Genealogy of the Top 10 Projects Using Primary Duplication Skills

**Input**: Design documents from `/specs/004-top-primary-before-after/`

**Prerequisites**: plan.md, spec.md (amended 2026-12-10), research.md, data-model.md,
contracts/cli.md, contracts/genealogy-adapter-meclonde.md, quickstart.md

**External prerequisite**: Script `8_` (feature 005 curation) must exist and have produced the
kept-skill list before T020 can run on real data. Its tests use a fixture list.

**Tests**: Included. The plan and quickstart define unit, contract and integration tests; write
each test before its implementation and confirm it fails.

**Format**: `[ID] [P?] [Story] Description`. `[P]` marks tasks that touch different files and do
not depend on unfinished tasks.

## Phase 1: Setup

- [X] T001 Add `lifelines` and `statsmodels` to `dependencies` in pyproject.toml and refresh uv.lock with `uv lock`
- [X] T002 [P] Add the `before_after` section to config/config.example.yaml exactly as in specs/004-top-primary-before-after/contracts/cli.md (cutoff "2026-11-24T00:00:00Z", interval_days 30, top_n 10, min_commits_per_window 10, main_threshold 0.598, sensitivity_thresholds [0.4676, 0.75], detector {unit: methods, normalization: raw, comparator: char-ngram-dice, min_lines: 5, review: none}, precision_sample {seed: 2026, per_band: 10}, agent_trailers {names, email_domains}, its_min_versions_per_window 4, min_comparable_for_test 5, omniccg_bin, timeout_s 21600)
- [X] T003 [P] Create the empty package src/dupskills/before_after/__init__.py and the test folder tests/unit/before_after/__init__.py

---

## Phase 2: Foundational (blocks all stories)

- [X] T004 Add `BeforeAfterSettings`, with nested `DetectorSettings`, `PrecisionSampleSettings` and `AgentTrailerSettings` pydantic models, to src/dupskills/config.py, and register it as `before_after` in `Settings`. Validation:
  - `cutoff` is timezone-aware;
  - `interval_days > 0`, `top_n > 0`, `min_commits_per_window >= 0`;
  - each threshold is in (0, 1];
  - `main_threshold` is not in `sensitivity_thresholds`.
- [X] T005 Extend tests/unit/test_config.py with cases for the new section: valid config loads; naive `cutoff` is rejected; a duplicated threshold is rejected (depends on T004)
- [X] T006 Move src/dupskills/experiments/primary_quarterly/repos.py to src/dupskills/repos.py, leaving `from dupskills.repos import *` plus the explicit names in the old module, so 002 imports keep working (research R2)
- [X] T007 Move src/dupskills/experiments/primary_quarterly/genealogy/{base,stub,omniccg}.py to src/dupskills/genealogy/, leaving re-export modules at the old paths. `base.py` must no longer import `quarters.quarter_label` at module level: pass the period label in as a value (research R2)
- [X] T008 Run `uv run pytest tests/experiments/primary_quarterly` and confirm that all 002 tests still pass after T006–T007, unchanged
- [X] T009 [P] Write the contract test tests/contract/test_genealogy_adapter.py for the extended request in contracts/genealogy-adapter-meclonde.md:
  - `GenealogyRequest` accepts `since`, `until`, `every_days`;
  - `DetectorConfig(name="meclonde", unit, normalization, comparator, threshold, min_lines, review).config_hash()` changes when only `threshold` changes;
  - the stub returns observations with the `death_label`, `threshold` and `selection` fields;
  - `change_pattern` is in {none, same, consistent, inconsistent} and `evolution_pattern` in {none, same, addition, subtraction}.
- [X] T010 Extend `GenealogyRequest` and `DetectorConfig` in src/dupskills/genealogy/base.py with the fields of T009, and add `death_label`, `threshold` and `selection` to `OBSERVATION_FIELDS`
- [X] T011 Extend the stub in src/dupskills/genealogy/stub.py so its fixture rows carry `death_label` (one of OmniCCG's `DEATH_LABELS` or "None"), `threshold` and `selection`, and add such a fixture under tests/fixtures/
- [X] T012 Extend src/dupskills/genealogy/omniccg.py:
  - write the config with `user_settings {since, until, every_days, language, clone_detector: "meclonde", merge_commit: false}` and a `meclonde` section from `DetectorConfig`;
  - run the configured binary with `timeout_s`;
  - parse each lineage's `death` attribute into `death_label`;
  - return the analyzed commits from the `timeline` output and the paths of `meclonde-pairs-<sha>.json`;
  - record the OmniCCG git commit and the MeClonDe version in the provenance;
  - raise `ExtractionError` on failure.
- [X] T013 [P] Add unit tests for the new parsing in tests/unit/before_after/test_omniccg_meclonde.py, using a small hand-written lineage XML and timeline fixture in tests/fixtures/omniccg_meclonde/

**Checkpoint**: the adapter supports MeClonDe and N-day sampling, and the 002 tests are green.

---

## Phase 3: User Story 1 - Select the top 10 comparable projects (P1) 🎯 MVP

**Goal**: list every project holding a curated primary skill, apply the rules, and rank and
select up to 10.

**Independent Test**: with fixture projects of known adoption dates, history lengths, commit
counts and stars, verify the rule outcomes, the reasons, the ranking and the statuses
(US1 scenarios 1–4).

### Tests

- [X] T014 [P] [US1] Write tests/unit/before_after/test_selection.py for the rules:
  - lifetime: 300 days before and age 160 → pass; 50 days before and age 227 → `insufficient_before_history`, with both durations recorded;
  - activity: 9 commits after → `insufficient_activity_after`; both windows failing → both reasons;
  - fork, unreachable and `unsupported_language` exclusions;
  - ranking by stars, then by commits in the windows, then by name; top 10 `selected`, the rest `eligible_not_selected` with a rank;
  - language never changes eligibility or rank;
  - a shortfall is reported without relaxing any rule.
- [X] T015 [P] [US1] Write tests/unit/before_after/test_adoption_rules.py:
  - adoption is the earliest primary skill commit on the default branch, and later moves or removals go to `later_events`;
  - `skill_age_days`, `history_before_days` and `intervals_n = floor(skill_age_days / 30)`;
  - `since_date = date(adoption) − 30·n` and `until_date = date(adoption) + 30·n − 1 day`, in UTC;
  - `same_day_pre_adoption_commits` is counted;
  - commit counts exclude merges and the adoption commit.

  Use the fixture repositories of tests/fixtures/git_repos.py.

### Implementation

- [X] T016 [US1] Implement in src/dupskills/before_after/selection.py:
  - `list_candidates(kept_skills, rq1_labels, db)`: one row per project holding a copy named exactly `SKILL.md` of a kept skill, with near-duplicates mapped to their representative (005 FR-012) and `label_origin` taken as the strongest of its skills (`validated` > `manual` > `agent_only`);
  - `pin_inputs(paths, dest)`: copy the inputs to `interim/before_after/pinned/` and record their SHA-256 (FR-002, research R14).
- [X] T017 [US1] Implement in src/dupskills/before_after/selection.py:
  - `apply_rules(candidates, adoptions, settings)`: fill the `rule_*` columns in the order reachable, not_fork, has_source, language_supported, adoption_known, lifetime, activity_before, activity_after; a rule that cannot be evaluated is left empty; `reason` is the first failing rule;
  - `rank_and_select(...)`: stars desc, then window commits desc, then name asc; the first `top_n` are `selected`;
  - `selection_summary(...)`: counts per reason and the shortfall (FR-009, FR-010).
- [X] T018 [US1] Implement in src/dupskills/before_after/windows.py:
  - `window_bounds(adoption_at, cutoff, interval_days)`: returns D, n, `since_date`, `until_date`, and the before and after boundaries;
  - `count_window_commits(repo, branch, bounds, adoption_sha)`: non-merge commits by committer time, excluding the adoption commit (research R13);
  - `same_day_pre_adoption(repo, branch, adoption)`.

  Reuse `dupskills.repos.skill_introductions` and `repository_adoption`.
- [X] T019 [US1] Add Frictionless schemas `before_after_candidates` and `before_after_adoption`, with the fields of data-model.md "Candidate Project" and "Adoption", to the `DATASETS` registry in src/dupskills/dictionaries.py. Regenerate docs/data-dictionary/ with `write_all()`.
- [X] T020 [US1] Create scripts/10_list_primary_projects.py. It reads the 005 kept list, the RQ1 labels and the GitSkills DB (read-only), pins its inputs, and writes `interim/before_after/candidates.csv` with status `listed` and a `.meta.json` sidecar. It uses the common options of contracts/cli.md and exits with code 1 when the 005 output is missing.
- [X] T021 [US1] Create scripts/11_clone_projects.py. It clones or updates every listed project into `raw/repos/<owner>__<name>/` with `dupskills.repos.clone_or_update` and writes `interim/before_after/clone_log.csv`. It is resumable, writes `failures.csv`, and supports `--rebuild` and `--only`.
- [X] T022 [US1] Create scripts/12_select_projects.py. It detects adoption, computes the window bounds and commit counts, applies the rules, and ranks. It writes `adoption.csv`, the updated `candidates.csv` and `selection_summary.json`, each with a sidecar.
- [X] T023 [US1] Add US1 steps to tests/integration/test_before_after.py: scripts 10–12 run on fixture repositories, a fixture 005 kept list and a fixture DB, and the test checks SC-001, SC-002 and SC-003.
- [X] T023a [US1] Read the researcher's main-language corrections from `config/before_after/language_overrides.csv` (`repo_full_name, language, gitskills_language, evidence`) in stage 10 (`load_language_overrides` in src/dupskills/before_after/stages.py), apply them in `list_candidates` with the column `language_source` (`gitskills` | `manual`), record the file in the provenance, and add the schema `before_after_language_overrides` (spec FR-013, 2026-12-10: `SheepReaper/IHeartFiction` JavaScript → C#)

**Checkpoint**: the selected projects and their exclusion reasons are available and tested.

---

## Phase 4: User Story 2 - Build genealogies over equal windows (P1)

**Goal**: one genealogy per selected project and threshold, over symmetric 30-day intervals
around adoption.

> **Revised 2026-12-10**: every commit in the window bounds is analyzed (spec FR-012, research
> R3); there is no 30-day sampling. T024–T026 follow this: the expected versions are all commits
> of `iter_commits(HEAD, since, until)`, `point_index` counts commits (−k…−1 before adoption,
> 0…m−1 after), there are no `no_commits` points, and the request has no `every_days`. The 4
> selected projects give 2,027 versions per threshold.
>
> Done ahead of T025 (2026-12-10): stage 12b (scripts/12b_list_window_commits.py,
> `window_commits` and `commit_list_text` in src/dupskills/before_after/windows.py) writes every
> commit to `interim/before_after/window_commits.csv` and one OmniCCG `--commits` list per
> project to `interim/before_after/commits/`. OmniCCG accepts an explicit list since its spec 017,
> so T026 runs it with `--commits <list>` instead of `--since/--until`. These files and the
> selection outputs are versioned (forced past `.gitignore`) so the experiment can continue on
> another machine without the GitSkills DB.

**Independent Test**: with a small fixture project and the stub extractor, verify the window
boundaries, the expected versions, `no_commits` points carried forward and flagged, and failure
isolation (US2 scenarios 1–3).

### Tests

- [ ] T024 [P] [US2] Write tests/unit/before_after/test_windows.py:
  - adoption 160 days before the cut-off gives n = 5 and 150-day windows on each side;
  - expected versions are the last commit in each 30-day interval, with `point_index` −n…−1 before and 0…n−1 after;
  - the baseline is point −1;
  - an interval without commits is `no_commits`, with `carried_from_sha` set to the previous version;
  - the replica matches a given OmniCCG timeline, and any mismatch is reported.

### Implementation

- [ ] T025 [US2] Implement in src/dupskills/before_after/windows.py:
  - `expected_versions(repo, branch, bounds, interval_days)`: rows with the "Analyzed Version" fields of data-model.md; `status` ∈ {analyzed, no_commits, failed}; `window` ∈ {before, after};
  - `check_against_timeline(expected, timeline)`.
- [ ] T026 [US2] Create scripts/14_extract_genealogies.py. For each selected project and each threshold in [main, *sensitivity] (or the `--threshold` options), it builds `GenealogyRequest(since, until, every_days, DetectorConfig(meclonde, ...))` and calls the extractor chosen by `--extractor`. It writes:
  - the OmniCCG output under `interim/before_after/omniccg/<repo>/<threshold>/`;
  - `processed/before_after/versions.csv` and `observations.jsonl`, with `window` and `threshold` added to each observation.

  Each (project, threshold) is one unit of work, with `failures.csv`, `--rebuild` and `--only`.
- [ ] T027 [US2] Add schemas `before_after_versions` and `before_after_observations` to src/dupskills/dictionaries.py and regenerate docs/data-dictionary/
- [ ] T028 [US2] Extend tests/integration/test_before_after.py: script 14 with the stub on two fixture projects, one forced to fail; check SC-004 and that the other project's outputs are complete

**Checkpoint**: genealogies exist for every selected project and threshold.

---

## Phase 5: User Story 3 - Compare before and after (P2)

**Goal**: per-version clone metrics, measured precision, and per-project window summaries and
directions, with the paired test only when there are enough projects.

**Independent Test**: with synthetic metrics of known direction, verify the summaries, the
directions, the paired-test decision, the validated-only subset and the agent-error note
(US3 scenarios 1–3).

### Tests

- [ ] T029 [P] [US3] Write tests/unit/before_after/test_metrics.py:
  - clone classes, fragments, cloned lines (union of fragment line ranges per file) and total lines of the language files at a SHA, including the `rs`, `ts` and `js` extensions;
  - clone ratio, `methods_in_classes_share`, `largest_class`, lineages created and removed;
  - carried-forward points are flagged.
- [ ] T030 [P] [US3] Write tests/unit/before_after/test_precision.py:
  - the stratified sample has 10 pairs per band per project, with seed 2026, the bands [0.4676, 0.598), [0.598, 0.75) and [0.75, 1], and distinct pairs;
  - precision at each threshold is the band precisions weighted by each band's share of pairs at or above it;
  - Wilson 95% CI;
  - with no labels, `labeled = 0` and the precision is empty.
- [ ] T031 [P] [US3] Write tests/unit/before_after/test_compare.py for the FR-017 part:
  - mean, median, first and last per window;
  - `direction` ∈ {decreased, increased, unchanged};
  - carried-forward points excluded from the summaries and counted apart;
  - Wilcoxon and rank-biserial with 5 projects, `skip_reason` with 4;
  - an `all` and a `validated` subset;
  - the agent error attached to agent-only rows;
  - whether each direction holds across the three thresholds.

### Implementation

- [ ] T032 [US3] Implement src/dupskills/before_after/metrics.py: `version_metrics(observations, total_lines, methods_total)` and `total_lines(repo, sha, language_code)`. Adapt the 002 logic in experiments/primary_quarterly/clone_metrics.py, extending the extension map to MeClonDe's languages.
- [ ] T033 [US3] Implement src/dupskills/before_after/precision.py:
  - `draw_sample(pair_files, seed, per_band)` gives the "Precision Sample" fields of data-model.md, with both code excerpts read from the clone at `version_sha`;
  - `estimate(sample, labels, thresholds)` reads every `manual/clone_precision/*.csv` file and uses `is_clone` ∈ {yes, no}; when coders disagree on a pair, the pair is left out and counted.
- [ ] T034 [US3] Create scripts/15_build_precision_sample.py, which reads the OmniCCG pair files of the 0.4676 run and writes `interim/before_after/precision_sample.csv`
- [ ] T035 [US3] Create scripts/16_compute_version_metrics.py, which writes `processed/before_after/version_metrics.csv` and `precision.csv` and runs without manual labels
- [ ] T036 [US3] Implement the FR-017/FR-018 part of src/dupskills/before_after/compare.py: `window_summaries`, `directions`, `paired_test` (SciPy `wilcoxon` and the matched-pairs rank-biserial), and `threshold_robustness`
- [ ] T037 [US3] Create scripts/18_compare_windows.py with the US3 outputs: `comparison.csv` and `summary.json`, including the agent error read from the output of script 5 (FR-020) and wording fields that make no causal claim
- [ ] T038 [US3] Add schemas `before_after_version_metrics`, `before_after_precision_sample`, `clone_precision_labels`, `before_after_precision` and `before_after_comparison`, and the documentation for `summary.json`, to src/dupskills/dictionaries.py and docs/data-dictionary/
- [ ] T039 [US3] Extend tests/integration/test_before_after.py with scripts 15, 16 and 18 on stub data plus a fixture label file, checking SC-007

---

## Phase 6: User Story 5 - Compare how clones evolve (P2)

**Goal**: share of consistent changes, endings, `addition` and `subtraction`, late
propagation, survival and the interrupted time series per project, window and threshold.

**Independent Test**: with synthetic genealogies of known patterns, endings and lifetimes,
verify each measure, the censoring and the time-series skip rule (US5 scenarios 1–6).

### Tests

- [ ] T040 [P] [US5] Write tests/unit/before_after/test_evolution.py:
  - 6 consistent and 2 inconsistent changes give a share of 0.75, with both counts;
  - no class change gives an empty share with `no_class_changes`;
  - the baseline→first-after change belongs to `after`;
  - the death labels map as in research R7 (Complete-Removal → fragments_removed, Death-Partial-Modification → diverged, Partial-Removal-Modification → fragments_removed, Unclassified → ended_unknown, alive → censored), keeping `death_label`;
  - a lineage dying after adoption is `censored` in `before`;
  - `subtraction`, and `addition` in classes that already existed, are counted;
  - inconsistent followed by consistent in the same window is one late propagation with both SHAs, and across windows it is none;
  - a lineage born before adoption and alive at adoption is in the before cohort, censored at the baseline, and not in the after cohort;
  - lineages present at the first before-version are left-truncated and counted.
- [ ] T041 [P] [US5] Extend tests/unit/before_after/test_compare.py for the US5 part:
  - Kaplan-Meier median, or `median_reached = false`;
  - log-rank p from lifelines on a known example;
  - ITS on synthetic series with a known level and slope change recovers them within tolerance;
  - ITS is skipped with a reason below 4 analyzed versions per window, with carried-forward points not counted;
  - precision is attached to every consistency and late-propagation row.

### Implementation

- [ ] T042 [US5] Implement src/dupskills/before_after/evolution.py:
  - `class_changes(observations, versions)`: the "Class Change" fields of data-model.md, with `pattern` ∈ {consistent, inconsistent} and `evolution` ∈ {same, addition, subtraction}, and `agent_touched` left empty;
  - `lifetimes(observations, versions)`: the "Genealogy Lifetime" fields, with `ending` ∈ {fragments_removed, diverged, ended_unknown, censored} and the event defined as `ending != censored`;
  - `late_propagation(observations)`.

  Follow research R5–R9.
- [ ] T043 [US5] Implement the FR-023–FR-027, FR-030 and FR-031 part of src/dupskills/before_after/compare.py:
  - `evolution_comparison(class_changes, lifetimes, versions, precision)` gives the "Evolution Comparison" fields;
  - `survival(lifetimes)` uses lifelines `KaplanMeierFitter` and `logrank_test`;
  - `interrupted_time_series(version_metrics, min_versions)` uses statsmodels OLS `y ~ time + after + time_since_adoption` for `clone_ratio` and `methods_in_classes_share`.
- [ ] T044 [US5] Create scripts/17_compute_evolution.py, which writes `processed/before_after/class_changes.csv` and `lifetimes.csv` (the agent fields are filled in by T050)
- [ ] T045 [US5] Extend scripts/18_compare_windows.py to also write `evolution_comparison.csv` and `its.csv`, both for the `all` and `validated` label subsets and at every threshold (FR-031, FR-032)
- [ ] T046 [US5] Add schemas `before_after_class_changes`, `before_after_lifetimes`, `before_after_evolution_comparison` and `before_after_its` to src/dupskills/dictionaries.py and docs/data-dictionary/
- [ ] T047 [US5] Extend tests/integration/test_before_after.py with scripts 17 and 18 on a stub fixture designed for US5 scenarios 1–6, checking SC-008, SC-009 and SC-011

---

## Phase 7: User Story 6 - Attribute changes to agent commits (P3)

**Goal**: mark agent commits in both windows and, in the after window, compare agent-touched
class changes with the others.

**Independent Test**: with a fixture history whose commits carry known trailers and messages,
verify the marks, the rules, `agent_touched` and `not_attributable` (US6 scenarios 1–4).

### Tests

- [ ] T048 [P] [US6] Write tests/unit/before_after/test_agent_commits.py:
  - `Co-authored-by: Claude <noreply@anthropic.com>` gives `co_author_trailer`;
  - a lowercase `co-authored-by: GitHub Copilot` matches;
  - a human co-author does not match;
  - the skill frontmatter name or folder name as a whole word in the message gives `skill_mention`;
  - a trailer plus a mention gives `both`;
  - a substring inside another word does not match;
  - merge commits are excluded;
  - `files` comes from the first-parent diff;
  - `message` is the full commit message, body and trailers included, and survives a CSV round trip with its newlines (added 2026-12-11);
  - a class change is `agent_touched` when an agent commit in (v(i−1), v(i)] changed a fragment's file at v(i) or v(i−1);
  - a project with no agent commit in `after` is `not_attributable`.

### Implementation

- [ ] T049 [US6] Implement src/dupskills/before_after/agent_commits.py:
  - `mark_commits(repo, branch, since, until, adoption_at, skill_names, trailers)` gives the "Agent Commit" fields of data-model.md, with `rule` ∈ {co_author_trailer, skill_mention, both, none} and `window` ∈ {before, after};
  - `touched(class_changes, commits, observations)` fills `agent_touched` and `agent_commit_shas`.
- [ ] T050 [US6] Create scripts/13_mark_agent_commits.py, which writes `interim/before_after/commits.csv`, with the full commit `message` in each row (2026-12-11). Make scripts/17_compute_evolution.py read `commits.csv` and fill `agent_touched` through `touched()`.
- [ ] T051 [US6] Extend `evolution_comparison` in src/dupskills/before_after/compare.py and scripts/18_compare_windows.py:
  - `consistent_share_agent`, `consistent_share_not_agent` and endings per group, in the after window;
  - `attribution = not_attributable` when there is no agent commit;
  - agent commit counts per window in `summary.json`.
- [ ] T052 [US6] Add the schema `before_after_commits` (including `message`) to src/dupskills/dictionaries.py and docs/data-dictionary/
- [ ] T053 [US6] Extend tests/integration/test_before_after.py with script 13 and the agent fields of 17 and 18, checking SC-010

---

## Phase 8: User Story 4 - Produce datasets and figures (P3)

**Goal**: documented datasets and per-project figures.

**Independent Test**: every column is documented, every row is traceable, and every selected
project has its figures.

- [ ] T054 [P] [US4] Write tests/unit/before_after/test_figures.py: with small frames, each function writes a non-empty PNG and marks adoption
- [ ] T055 [US4] Implement src/dupskills/before_after/figures.py:
  - `series_figure`: clone ratio per version, adoption marked, carried-forward points drawn differently (FR-021);
  - `survival_figure`: both windows' Kaplan-Meier curves (FR-034);
  - `consistency_figure`: share of consistent changes per version, with adoption marked (FR-034).

  Use matplotlib with the Agg backend.
- [ ] T056 [US4] Create scripts/19_build_figures.py, which writes `processed/before_after/figures/<repo>_{series,survival,consistency}.png` per selected project and threshold
- [ ] T057 [US4] Extend tests/contract/test_data_dictionaries.py so that every `before_after_*` dataset and `clone_precision_labels` has a schema, and the integration outputs match it (SC-005)
- [ ] T058 [US4] Extend tests/integration/test_before_after.py to run 10–19 end to end, check that the figures exist, and check that a re-run gives identical outputs apart from run timestamps (SC-006)

---

## Phase 9: Polish & Cross-Cutting

- [ ] T059 [P] Document scripts 10–19, the human precision-labeling step and the dependency on script 8 in docs/reproduce.md
- [ ] T060 [P] Update docs/metodologia.md with the second research question (clone evolution), its measures and the threats to validity: no control group, agent commits as a lower bound, and the adoption-day rounding
- [ ] T061 Align FR-001 in specs/004-top-primary-before-after/spec.md with 005 FR-009 (read the curated kept list), recorded as a clarification dated on the day of the change
- [ ] T062 Run `uv run ruff check .` and `uv run pytest`, and fix any failure
- [ ] T063 Run quickstart.md "Full run" on the real data (after 005 and the human labeling), and record the run date and the selection counts in the Assumptions of spec.md

---

## Dependencies & Execution Order

- **Setup (T001–T003)** → **Foundational (T004–T013)** → user stories.
- **US1 (T014–T023)** comes first: every later script needs the selected projects.
- **US2 (T024–T028)** depends on US1.
- **US3 (T029–T039)** depends on US2.
- **US5 (T040–T047)** depends on US2, and on US3 for precision and `version_metrics` (ITS).
- **US6 (T048–T053)** depends on US1 for script 13, and on US5 for `class_changes`.
- **US4 (T054–T058)** depends on US3 and US5. T058 also needs US6.
- **Polish** comes last. T063 also needs the 005 implementation and the manual precision labels.
- Within each story, tests come first, then modules, then scripts, then schemas, then the
  integration step.

## Parallel Opportunities

- **Setup**: T002 and T003.
- **Foundational**: T009 and T013 next to T010–T012.
- **US1**: T014 and T015.
- **US3**: T029, T030 and T031; also T032 and T033 (different modules).
- **US5 and US6**: once US2 is done, T040, T041 and T048 can all be written in parallel.
- **US6 early start**: T049 (agent_commits.py) can start right after US1, because it only needs
  the git history.
- **Polish**: T059 and T060.

```text
# Example: after US2
Task: T029 tests/unit/before_after/test_metrics.py
Task: T030 tests/unit/before_after/test_precision.py
Task: T040 tests/unit/before_after/test_evolution.py
Task: T048 tests/unit/before_after/test_agent_commits.py
```

## Implementation Strategy

1. **MVP = Setup + Foundational + US1.** It yields the real list of comparable projects and the
   reasons for each exclusion, which confirms feasibility (how many of the ~50 projects survive)
   before any OmniCCG run.
2. **Add US2 and US3.** This answers the original question: are there fewer clones after?
   Start the human precision labeling as soon as script 15 has run.
3. **Add US5.** This answers the second question: are clones managed differently after?
4. **Add US6, then US4, then Polish.**

Commit after each checkpoint.
