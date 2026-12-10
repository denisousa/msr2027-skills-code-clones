---
description: "Task list for 005 primary skill curation"
---

# Tasks: Curation of the 62 Primary Duplication Skills

**Input**: Design documents from `/specs/005-primary-skill-curation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: Included. The quickstart defines unit, integration and contract tests; write each
test first and confirm it fails.

**Format**: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Add the `curation` section to config/config.example.yaml: `near_duplicate_threshold: 0.50` and `manual_exclusions: config/curation/manual_exclusions.csv`
- [X] T002 [P] Create config/curation/manual_exclusions.csv with header `item_id,n,reason,comment` and the six spec decisions. Take the `item_id` of each `n` from data/interim/all_62_primary/_index.csv and the comments from the `EXCLUSIONS` dict in src/dupskills/coding_sheets.py:
  - 09, 34, 48: `too_short`, "body only links to another SKILL.md";
  - 29: `empty_sections`, "little content and headings without content";
  - 47: `non_english`, "written in Japanese";
  - 53: `non_english`, "written in Spanish".

---

## Phase 2: Foundational

- [X] T003 Add a `Curation` pydantic model to src/dupskills/config.py, registered as `curation` in `Settings`, with `near_duplicate_threshold: float` (0 < x ≤ 1) and `manual_exclusions: Path`. Add a valid case and an out-of-range case to tests/unit/test_config.py.
- [X] T004 [P] Write tests/unit/test_curation.py, section "body and metrics":
  - `body()` removes a leading `---`-delimited YAML block and strips surrounding whitespace;
  - with no frontmatter, or a malformed one (no closing `---`), the whole stripped text is the body;
  - `body_chars` counts Unicode characters;
  - `links` counts inline `[text](target)` links, image links included, and ignores bare URLs.
- [X] T005 Implement in src/dupskills/curation.py:
  - `body(text)`, using the regex `\A---\r?\n.*?\r?\n---\r?\n?` with DOTALL, then `.strip()`;
  - `link_count(body)`;
  - `load_skills(index_path)`: reads `_index.csv` (`n, file, item_id, repo, path, origin, stars, link`) and each skill file as UTF-8, adding `body`, `body_chars` and `links`;
  - `join_commit_fields(skills, ranking_path)`: adds `commit_sha` and `sha_status` from data/processed/primary_ranking.csv by `item_id`, and raises `StageError` listing every missing `item_id`.

**Checkpoint**: skills load with their bodies and metrics.

---

## Phase 3: User Story 1 - Apply the researcher's manual exclusions (P1) 🎯 MVP

**Goal**: apply the hand-edited decisions and record body length and links as evidence.

**Independent Test**: with a decision file listing known skills and reasons, exactly those
skills are excluded with those reasons, unlisted skills get none, and invalid rows stop the
stage (US1 scenarios 1–4).

- [X] T006 [P] [US1] Add to tests/unit/test_curation.py, section "manual exclusions":
  - three `too_short` rows exclude those skills, with `source = manual` and the comment;
  - a skill with two rows gets both reasons;
  - an unlisted skill has no manual reason;
  - each of these raises `StageError` naming the row: a reason outside {`too_short`, `empty_sections`, `non_english`}, an unknown `item_id`, or an `n` that does not match its `item_id`.
- [X] T007 [US1] Implement `load_manual_exclusions(path, skills)` in src/dupskills/curation.py. It validates the columns `item_id, n, reason, comment` and the rules of data-model.md "Manual Exclusion", and returns long-form reason rows with `source = "manual"`.

---

## Phase 4: User Story 2 - Collapse near-duplicate skills into one representative (P1)

**Goal**: pairwise Jaccard, connected-component groups among skills without a manual
exclusion, and one representative per group.

**Independent Test**: with synthetic skills of known similarity and stars, check the groups,
the representative and the tie-breaks (US2 scenarios 1–5).

- [X] T008 [P] [US2] Add to tests/unit/test_curation.py, section "similarity and groups":
  - `words()` is `set(re.findall(r"\w+", body.lower()))`, and Japanese text yields tokens;
  - Jaccard of identical bodies is 1.0, and of disjoint bodies 0.0;
  - every unordered pair appears once (n·(n−1)/2 rows);
  - A↔B ≥ 0.50 and B↔C ≥ 0.50 with A↔C < 0.50 give one group;
  - the representative has the most stars, with ties going to the smaller `item_id`;
  - non-representatives get `near_duplicate` with `representative_item_id`;
  - manually excluded skills stay out of grouping, but their pairs are recorded;
  - a manually excluded skill with an edge to a group member also gets `near_duplicate` pointing to that group's representative;
  - a group made only of manually excluded skills is recorded with an empty representative and `note = manual_only`.
- [X] T009 [US2] Implement in src/dupskills/curation.py:
  - `words(body)`;
  - `similarity_pairs(skills, threshold)`: the columns `item_id_a, n_a, item_id_b, n_b, jaccard, at_or_above_threshold`, with a < b by `n`;
  - `near_duplicate_groups(skills, pairs, manual_ids)`: `scipy.sparse.csgraph.connected_components` on the non-manual skills; then the manual-only components; then `group_id` `g01`, `g02`, … in order of the smallest `n`; with the representative rule `max_stars_then_min_item_id`;
  - `similarity_reasons(groups, pairs, manual_ids)`: rows with `reason = near_duplicate`, `source = similarity` and `representative_item_id`.

  Follow research R5–R6.

---

## Phase 5: User Story 3 - Publish the curated list and the report (P2)

**Goal**: the decision table for all 62 skills, the long-form reasons, the pairs, the groups,
the kept list read by scripts 9 and 10, and the summary. The coding-sheets stage is renumbered
to 9 and reads the kept list.

**Independent Test**: every skill appears once, every excluded skill has a reason, every column
is documented, the counts add up, and script 9 reproduces the current assignments
(US3 scenarios 1–2).

- [X] T010 [P] [US3] Add to tests/unit/test_curation.py, section "decisions":
  - `decide()` gives one row per skill, with `decision = excluded` ⇔ `reasons` not empty;
  - `reasons` and `reason_sources` are aligned and `;`-joined, sorted by reason;
  - `max_similarity` and `max_similarity_item_id` are filled in;
  - every `near_duplicate` row's representative is `kept`;
  - `kept_skills()` is sorted by `n`;
  - `summary()` holds counts per (reason, source), `excluded + kept = total`, and the closest pair below and above the threshold among the non-manual skills.
- [X] T011 [US3] Implement in src/dupskills/curation.py:
  - `decide(skills, reason_rows, groups, pairs)`: the "Curation Decision" columns of data-model.md;
  - `kept_skills(decisions, skills)`: the columns `n, item_id, skill, repo, path, link, file, origin, stars`;
  - `summary(decisions, reason_rows, pairs, groups, threshold)`;
  - `run(ctx)`: writes `data/processed/curation/{curation_decisions.csv, curation_reasons.csv, similarity_pairs.csv, near_duplicate_groups.csv, kept_skills.csv, curation_summary.json}` with `write_csv` and `write_provenance` from src/dupskills/io.py, and records the threshold and the input hashes.
- [X] T012 [US3] Create scripts/8_curate_primary_skills.py calling `run_stage("8_curate_primary_skills", run, add_arguments)`, following scripts/8_build_coding_sheets.py, exiting with code 1 on any `StageError`, the `run_stage` convention (contracts/cli.md)
- [X] T013 [US3] Rename scripts/8_build_coding_sheets.py to scripts/9_build_coding_sheets.py with `git mv` and change its stage name to `9_build_coding_sheets`
- [X] T014 [US3] Update src/dupskills/coding_sheets.py:
  - remove the `EXCLUSIONS` constant and `split()`;
  - read `data/processed/curation/kept_skills.csv` as the kept skills, in `n` order;
  - build `coding_exclusions.csv` from `curation_reasons.csv`, with the columns `item_id, n, skill, reason, comment`, one row per reason, and the comment of a `near_duplicate` row set to "copy of <representative n> (Jaccard x.xxx); <representative n> has the most stars";
  - update the module docstring.
- [X] T015 [US3] Update tests/unit/test_coding_sheets.py to build kept and reason frames like the curation outputs instead of calling `split()`, keeping the round, balance and reproducibility assertions (round sizes [10, 6, 6, 6, 6, 6, 6, 6, 2] for 54 skills)
- [X] T016 [US3] Add schemas `curation_decisions`, `curation_reasons`, `similarity_pairs`, `near_duplicate_groups`, `kept_skills` and `manual_exclusions` to `DATASETS` in src/dupskills/dictionaries.py, with the fields and enums of data-model.md. Add docs/data-dictionary/curation_summary.md, regenerate the schemas with `write_all()`, and extend tests/contract/test_data_dictionaries.py to require them.
- [X] T017 [US3] Write tests/integration/test_us_curation.py on a fixture folder of 6 synthetic skills with `_index.csv`, a ranking CSV and a manual file:
  - script 8 then script 9 run end to end;
  - every output exists and matches its schema;
  - a second run of script 8 gives identical CSVs (SC-003);
  - `coding_assignments.csv` lists only kept skills.

---

## Phase 6: Polish & Real Run

- [X] T018 [P] Update docs/reproduce.md: a new "Curation (stage 8)" section with its prerequisites (script 7 re-run, `config/curation/manual_exclusions.csv`), outputs and expected counts; the coding-sheets section renamed to stage 9 and reading `kept_skills.csv`; and the note that `all_62_primary/` predates the numbered scripts (research R2)
- [X] T019 [P] Update Section 3 of docs/metodologia.md with the threshold of 0.50, the gap (0.399 / 0.639), the representative rule, and the result (8 excluded, 54 kept)
- [X] T020 Run `uv run ruff check .` and `uv run pytest`, and fix any failure
- [X] T021 Re-run scripts/7_build_rq1_labels.py and confirm data/processed/primary_ranking.csv has 62 rows
- [X] T022 Copy data/interim/coding/coding_assignments.csv to the scratchpad, run scripts/8_curate_primary_skills.py and then scripts/9_build_coding_sheets.py with `--rebuild`, and confirm that the new `coding_assignments.csv` is identical to the copy. The coder sheets are still empty, so `--rebuild` loses no work; confirm they are empty before running.
- [X] T023 Check the real outputs against quickstart.md: SC-001; SC-002 (excluded 04, 09, 19, 29, 34, 47, 48, 53, with 54 kept); SC-005 (0.399 and 0.639)

---

## Dependencies & Execution Order

- **Setup (T001–T002)** → **Foundational (T003–T005)** → **US1 (T006–T007)** →
  **US2 (T008–T009)**, which needs the manual ids from US1 → **US3 (T010–T017)** → **Polish**.
- **Real run**: T021 must come before T022 and T023.
- **Coding sheets**: T014 and T015 depend on T011, which defines the kept and reason outputs.
- **Feature 004**: it depends on T011's `kept_skills.csv` and `curation_decisions.csv`.

## Parallel Opportunities

- T002 next to T001.
- T004 next to T003.
- The test-writing tasks T006, T008 and T010 are all in tests/unit/test_curation.py, so they are
  `[P]` only against code tasks in other files: write them in sequence, but alongside T005.
- T018 and T019.

```text
# Example
Task: T004 tests/unit/test_curation.py (body and metrics)
Task: T003 src/dupskills/config.py
```

## Implementation Strategy

1. **MVP**: Setup, Foundational and US1. The manual exclusions work with evidence.
2. **Add US2**: the near-duplicate groups. The decisions are then complete.
3. **Add US3**: the outputs, script 8, and the renumbered script 9. 004 can then start.
4. **Polish**: the real run, which needs script 7 re-run, and the check that the coding
   assignments are unchanged.
