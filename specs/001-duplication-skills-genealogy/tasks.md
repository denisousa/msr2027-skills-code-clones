---

description: "Task list for the duplication-related agent skills and clone genealogy pipeline"
---

# Tasks: Duplication-Related Agent Skills and Clone Genealogy

> 2026-11-16: RQ2 scripts planned as 5–15 will be renumbered from 8 (feature 003 uses 5–7).

**Input**: Design documents from `/specs/001-duplication-skills-genealogy/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. The spec defines an *Independent Test* for every user story and success
criteria on reproducibility (SC-001), resumability (SC-005), and data dictionaries (SC-004); the
plan adopts pytest with offline fixtures. Tests are written before the code they cover.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested
independently. Phases follow spec priority (P1 → P2 → P3); US7 (P2) precedes US5/US6 (P3) and
fills commit-related columns once US5/US6 exist.

**Conventions for every task** (from the constitution and plan):

- Code, comments, and logs in English; type hints on public functions; ruff-clean.
- Scripts in `scripts/` are thin: parse options with `dupskills.cli.run_stage`, call the
  package, write outputs. All logic lives in `src/dupskills/`.
- Use libraries named in [research.md](research.md); no hand-written replacements.
- Outputs are written with `dupskills.io.write_atomic` plus a `.meta.json` sidecar; never edit
  inputs; never drop rows — label them with a status/reason.
- Timestamps: ISO 8601 with offset plus `_utc` twin columns (data-model conventions).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (US1–US7)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create the directory layout from plan.md: `config/heuristics/`, `scripts/`, `src/dupskills/genealogy/`, `docs/data-dictionary/`, `tests/{fixtures,unit,integration,contract}/`, `data/{raw,interim,processed}/` (keep existing `data/raw/agent_skills_release.db`), `data/README.md` describing the raw/interim/processed separation, and `tests/conftest.py` declaring `pytest_plugins = ["tests.fixtures.conftest_db", "tests.fixtures.conftest_git"]`
- [X] T002 Create `pyproject.toml` (project `dupskills`, `requires-python = ">=3.12"`, src layout) with dependencies pandas, PyYAML, pydantic-settings, python-dotenv, GitPython, PyDriller, scikit-learn, scipy, frictionless, requests, and dev dependencies pytest, ruff; configure `[tool.ruff]` (line-length 100) and `[tool.pytest.ini_options]` (`testpaths = ["tests"]`); run `uv sync` to create `uv.lock`
- [X] T003 [P] Create `.env.example` with `GITHUB_TOKEN=` placeholder (the real `.env` already exists and is git-ignored); confirm `.gitignore` lists `.env`, `data/raw/`, `data/interim/`, `data/processed/`, `.venv/`, `__pycache__/`
- [X] T004 [P] Create `config/config.example.yaml` with sections: `paths` (`data_dir: data`, `database: data/raw/agent_skills_release.db`, `repos_dir: data/raw/repos`), `analysis` (`start: 2025-01-01T00:00:00Z`, `end: 2026-10-29T23:59:59Z`, `window_days: 90`), `repositories` (`languages: [c, cs, java, py, php, rb]` mapped from GitHub names `C, C#, Java, Python, PHP, Ruby`; `min_stars: 100`; `exclude_forks: true`; `min_merges_per_window: 2`; `max_size_mb: 2000`; `clone_timeout_s: 1800`), `validation` (`seed: 2026`, `max_population: 400`, `confidence: 0.95`, `margin: 0.05`), `genealogy` (`extractor: stub`, `omniccg_bin: omniccg`, `detector: nicad`, `timeout_s: 21600`), `scan` (`batch_size: 5000`); copy it to `config/config.yaml` (git-ignored)
- [X] T005 [P] Create `src/dupskills/__init__.py` exposing `__version__ = "0.1.0"` and empty `src/dupskills/genealogy/__init__.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared infrastructure used by every stage

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 [P] Write unit tests in `tests/unit/test_io.py` for atomic writes (no partial file after a simulated crash), `.meta.json` sidecar content (script, package version, parameters, input SHA-256, start/end timestamps, row counts), unit checkpoint detection (`is_done`), and failure logging appending to `failures.csv`
- [X] T007 [P] Write unit tests in `tests/unit/test_config.py` for loading `config/config.example.yaml`, overriding a field with `DUPSKILLS_ANALYSIS__WINDOW_DAYS=30`, reading `GITHUB_TOKEN` from a temporary `.env`, and rejecting `analysis.end` without timezone
- [X] T008 Implement `src/dupskills/config.py`: pydantic-settings `Settings` model mirroring `config/config.example.yaml`, YAML source + env prefix `DUPSKILLS_` with `__` nesting, `.env` loading via python-dotenv, `github_token: SecretStr | None`, timezone-aware `analysis.start/end` validation, and `load_settings(path) -> Settings`
- [X] T009 Implement `src/dupskills/io.py`: `write_atomic(path, writer)` (temp file + `os.replace`), `write_csv`, `write_jsonl`, `read_jsonl`, `write_provenance(output, script, params, inputs, started_at, counts)` producing `<output>.meta.json` with input SHA-256 (hashlib, chunked; for the 44 GB DB record size + mtime instead of hashing), `is_done(path)`, `log_failure(stage_dir, unit, reason)` appending to `failures.csv`, and `stage_dir(settings, layer, stage)` for `raw|interim|processed`
- [X] T010 Implement `src/dupskills/timeutil.py`: `to_iso(dt)` (ISO 8601 with offset), `to_utc(dt)`, `from_git_timestamp(epoch, offset_seconds)`, and `add_utc_twins(df, columns)` for pandas DataFrames
- [X] T011 Implement `src/dupskills/cli.py`: `run_stage(name, main)` wrapper using `argparse` with common options from contracts/cli.md (`--config`, `--rebuild`, `--only` repeatable, `--log-level`), logging setup, and the end-of-run line `processed=<n> skipped=<n> failed=<n> elapsed=<s>`; exit codes `0` (all ok), `2` (some units failed), `1` (fatal configuration/input error)
- [X] T012 [P] Create the fixture builder `tests/fixtures/gitskills_db.py`: builds a small SQLite DB with GitSkills' exact schema (tables `artifacts`, `repos`, `artifact_siblings`, `mining_runs`) containing representatives and copies covering: strong match in body, match only in description, `DRY`-only match, data-dedup false positive ("remove duplicate rows"), `skill.md` lowercase variant, `frontmatter_valid = 0`, and repos in Java/Python/C#/Ruby/C/PHP/TypeScript with forks and star counts around 100; expose its pytest fixtures in `tests/fixtures/conftest_db.py` (registered via `pytest_plugins` in `tests/conftest.py`)
- [X] T013 [P] Create the fixture builder `tests/fixtures/git_repos.py`: uses GitPython to build local repositories with controlled author/committer dates and timezones, a `SKILL.md` added, renamed, and later deleted, feature branches merged with merge commits (including a merge inside a feature branch), commit messages such as "Remove duplicated code in parser" and "dedup rows in csv", and a squash-only repository; expose its pytest fixtures in `tests/fixtures/conftest_git.py` (registered via `pytest_plugins` in `tests/conftest.py`)
- [X] T014 Implement `src/dupskills/gitskills.py`: `connect_ro(path)` using `sqlite3.connect(f"file:{path}?mode=ro", uri=True)`, `iter_artifacts(conn, columns, batch_size, start_rowid)` streaming in `rowid` order with `fetchmany`, `occurrences_by_sha(conn, shas)` using the `file_sha` index and a temp table, and `repos_by_name(conn, names)`
- [X] T015 Implement `src/dupskills/schemas.py` + `docs/data-dictionary/` helper: `write_table_schema(dataset_name, fields)` producing Frictionless Table Schema JSON at `docs/data-dictionary/<dataset>.schema.json`, and `validate_dataset(path, schema_path)` using `frictionless.validate`

**Checkpoint**: Foundation ready — user story implementation can begin

---

## Phase 3: User Story 1 - Identify candidate duplication-related skills (Priority: P1) 🎯 MVP

**Goal**: Population definition and heuristic candidates for RQ1 (FR-001 – FR-005)

**Independent Test**: Run stages 1–2 on the fixture DB; every candidate lists ≥ 1 matched term, known positives/negatives classify as expected, exclusion counts reconcile, and a re-run is byte-identical (except provenance timestamps).

### Tests for User Story 1

- [X] T016 [P] [US1] Unit tests in `tests/unit/test_heuristics.py`: each term in `config/heuristics/skill_terms_v1.yaml` matches its positive examples and not its negatives; `DRY` matches only uppercase whole word; matches recorded per field (`name`, `description`, `content`); snippets are ±80 characters; `strength` is `strong` if any strong term matched else `weak`; `noncode_flags` contains `data_dedup_context` for "remove duplicate rows/records/entries"
- [X] T017 [P] [US1] Integration test in `tests/integration/test_us1_candidates.py`: run `scripts/1_extract_population.py` and `scripts/2_apply_skill_heuristic.py` on the fixture DB; assert population excludes `not_exact_skill_md` and `invalid_frontmatter`, the data-dedup skill is kept as a candidate with its flag, `n_copies` counts only copies named exactly `SKILL.md`, and two consecutive runs produce identical outputs; interrupt stage 2 after one batch and assert resume skips finished batches

### Implementation for User Story 1

- [X] T018 [P] [US1] Create `config/heuristics/skill_terms_v1.yaml` with term ids, regex patterns, flags, and strength: strong — `code_duplication`, `duplicated_code`, `duplicate_code`, `code_clone`, `clone_detection`, `repeated_code`, `dont_repeat_yourself`; weak — `remove_duplication`, `reduce_duplication`, `eliminate_duplication`, `refactor_dup_or_repeated`, `dry_acronym` (patterns as in the exploratory script: e.g., `remov\w*\s+(?:\w+\s+){0,2}duplicat\w*`, `\bDRY\b` case-sensitive); plus `noncode_flags` patterns (`duplicate (rows|records|entries|data|requests|items)`)
- [X] T019 [US1] Implement `src/dupskills/heuristics.py`: `load_terms(path) -> TermSet` (with `version` from the file name), `match_text(termset, fields: dict[str, str]) -> Match` returning matched terms, matched fields, snippets, strength, noncode flags, and `selection_reason(match) -> str` (e.g., "matched code_duplication, dry_acronym in content")
- [X] T020 [US1] Implement `scripts/1_extract_population.py` (+ `src/dupskills/population.py`): stream artifacts, write `data/interim/population.csv` with columns `skill_id, repo_full_name, path, content_sha, filename, location_class, is_representative, in_population, exclusion_reason, commit_sha, sha_status` where `exclusion_reason` ∈ {`not_exact_skill_md`, `invalid_frontmatter`, `no_content`, empty}, `commit_sha` is empty and `sha_status` = `gitskills_no_sha` (Constitution II: GitSkills has no commit SHAs; RQ2 records are enriched in T036); population = representatives with `filename = 'SKILL.md'` and `frontmatter_valid = 1`; write `data/interim/population_exclusions.csv` (counts per reason) and provenance; checkpoint per batch under `data/interim/population/batches/`
- [X] T021 [US1] Implement `scripts/2_apply_skill_heuristic.py` (+ `src/dupskills/candidates.py`): read population content shas, stream their content from the DB in `rowid` batches, apply `heuristics.match_text` to name, description, content, compute `n_copies` with `gitskills.occurrences_by_sha` (filename exactly `SKILL.md`), and write `data/interim/skill_candidates.jsonl` with fields `content_sha, skill_id, name, description, content, matched_terms, matched_fields, match_snippets, strength, noncode_flags, selection_reason, heuristic_version, n_copies, commit_sha, sha_status` (`commit_sha` empty, `sha_status` = `gitskills_no_sha`); per-batch checkpoints; counts (scanned, candidates, per term) in provenance (FR-005)
- [X] T022 [P] [US1] Write Frictionless schemas for `population`, `population_exclusions`, `skill_candidates` in `docs/data-dictionary/` and a contract test `tests/contract/test_data_dictionaries.py` validating every produced dataset against its schema (extended by later stories)

**Checkpoint**: RQ1 candidates reproducible from the database

---

## Phase 4: User Story 2 - Manually validate candidates with a human and an agent reviewer (Priority: P1)

**Goal**: Reproducible validation sample, reviewer sheets, consolidation, and agreement (FR-006 – FR-011)

**Independent Test**: With reviewer files containing known agreements/disagreements, consolidation resolves disagreements with the human's label and lists them in `disagreements.csv`, produces final decisions with origin, refuses to finalize with pending items, and reports kappa; the same seed reproduces the sample.

### Tests for User Story 2

- [X] T023 [P] [US2] Unit tests in `tests/unit/test_validation.py`: Cochran size with finite-population correction (31,502 → ≈ 380 at 95 %/±5 %); stratified proportional allocation by `strength`; same seed → same sample; full population when size ≤ `max_population`; consolidation rules from contracts/validation-files.md (agreement, human decision, pending); unknown decision values or duplicate `item_id`s raise; linear-weighted kappa for skills and unweighted for commits via `sklearn.metrics.cohen_kappa_score`
- [X] T024 [P] [US2] Integration test in `tests/integration/test_us2_validation.py`: run `scripts/3_build_skill_validation.py`, fill reviewer sheets programmatically, run `scripts/4_consolidate_skill_validation.py` twice (before and after the agent sheet is filled) and assert `disagreements.csv` content, `origin` values, `agreement.json`, and that existing reviewer files are never overwritten

### Implementation for User Story 2

- [X] T025 [US2] Implement `src/dupskills/validation.py` (shared by skills and commits): `sample_size(n, confidence, margin)` (Cochran + FPC; documented one-line formula), `draw_sample(df, strata_col, size, seed)` using `DataFrame.groupby(...).sample(random_state=seed)` with proportional allocation, `build_sheets(items, kind, out_dir)` creating `items.csv`, `human.csv`, `agent.csv` only if absent, with columns `item_id, link, context, decision, comment` (the file name identifies the reviewer), `consolidate(out_dir, kind) -> (final_df, pending)` and `agreement(human, agent, kind) -> dict` (kappa, counts, confusion matrix); allowed decisions — skills: `primary`, `secondary`, `not_relevant`; commits: `duplication_related`, `not_duplication_related`
- [X] T026 [US2] Implement `scripts/3_build_skill_validation.py`: read `data/interim/skill_candidates.jsonl`, sample when count > `validation.max_population`, write sheets to `data/interim/validation/skills/` with `matched_terms`, `matched_text` (exact matched words) (no `context` column; the reviewer reads the full text via `content_path`) and `link` = `https://github.com/<repo>/blob/HEAD/<path>`, write full content to `data/interim/validation/skills/content/<item_id>.md`, and record `sampled, sample_seed, sample_size, population_size, stratum` in `items.csv`
- [X] T027 [US2] Implement `scripts/4_consolidate_skill_validation.py`: when `human.csv` and `agent.csv` are complete, write `data/interim/validation/skills/disagreements.csv` (both labels and comments) and `data/processed/skill_decisions.csv` with `item_id, kind, ref, decision_human, decision_agent, final_decision, origin` (`origin` ∈ {`agreement`, `human_decision`}; final = human label) and `data/processed/skill_agreement.json`; exit 1 with a clear message while any item is pending
- [X] T028 [P] [US2] Write `docs/validation-guide.md`: definitions of `primary`, `secondary`, `not_relevant` from FR-011 with at least two examples each (including data-dedup and `DRY run` negatives), the reviewer workflow, and the file format from contracts/validation-files.md
- [X] T029 [P] [US2] Add Frictionless schemas for `validation_items`, `reviewer_sheet`, `skill_decisions` in `docs/data-dictionary/` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: RQ1 answerable (candidates + validated labels)

---

## Phase 5: User Story 3 - Prepare repositories and determine skill adoption (Priority: P2)

**Goal**: Study repositories, clones, anchor commits, adoption events, mined commits, analyzed versions, and RQ2 eligibility (FR-012 – FR-017a, FR-021)

**Independent Test**: On fixture repositories, the pipeline records anchor commits ≤ `analysis_end`, adoption SHA/timestamps following renames, deletion commits, analyzed versions equal to OmniCCG's merge selection, and exclusion reasons; an unreachable repository is logged while others complete; a restart skips finished repositories.

### Tests for User Story 3

- [ ] T030 [P] [US3] Unit tests in `tests/unit/test_repos.py`: `repo_slug`; anchor = last commit with committer date ≤ `analysis_end` (commits after the cut-off ignored); adoption via `git log --follow --diff-filter=A` returns the original add before a rename; deletion detected; `relevant_content_sha_commit` set when the duplication text appears in a later commit; timestamps carry offsets
- [ ] T031 [P] [US3] Unit tests in `tests/unit/test_mining.py`: analyzed versions replicate OmniCCG's `select_commits` (`repo.iter_commits(end, reverse=True)`, slice from first selected merge, keep commits with > 1 parent — including merges inside feature branches); interval assignment by committer date with `pandas.merge_asof(direction="forward")`; `is_ancestor_of_interval_end` correct; squash-only repo yields 0 merges
- [ ] T032 [P] [US3] Integration test in `tests/integration/test_us3_repositories.py`: run scripts 5–9 against fixture DB + local fixture repositories (URLs overridden to `file://` paths); assert exclusion reasons (`unsupported_language`, `unknown_language`, `pending_language_support`, `fork`, `low_stars`, `clone_failed`, `insufficient_merge_commits`), per-language funnel counts, failure isolation for a missing repository, and resume after interruption

### Implementation for User Story 3

- [ ] T033 [US3] Implement `scripts/5_select_repositories.py` (+ `src/dupskills/selection.py`): join final positive decisions (`primary`/`secondary`) to all occurrences named exactly `SKILL.md` via `content_sha`, aggregate per repository (`skill_ids`, `content_shas`, `best_label` = `primary` if any primary else `secondary`, `holds_representative`), join `repos` (`language`, `stars`, `is_fork`), map GitHub language to NiCad code, and write `data/interim/study_repositories.csv` with `exclusion_reasons` (list) and per-language funnel `data/interim/repository_funnel.csv`; languages not supported by the installed OmniCCG (`omniccg --help` choices, cached) get `pending_language_support`
- [ ] T034 [US3] Implement `src/dupskills/repos.py`: `repo_metadata(full_name, token)` calling `GET https://api.github.com/repos/{owner}/{repo}` with `requests` and returning `api_status` ∈ {`ok`, `renamed`, `private`, `not_found`}, `current_full_name`, `default_branch`, `size_kb` (renamed repositories are cloned from the new name; `private`/`not_found` get `clone_status = failed` with that reason); `clone_or_update(url, dest, token, timeout_s)` with GitPython (full history; token passed only through environment variables `GIT_CONFIG_COUNT=1`, `GIT_CONFIG_KEY_0=http.https://github.com/.extraheader`, `GIT_CONFIG_VALUE_0=AUTHORIZATION: basic <base64(x-access-token:<token>)>`, never in the remote URL or logs), returning `clone_status` ∈ {`cloned`, `updated`, `failed`}, `head_sha`, `fetched_at`; `default_branch(repo)`; `anchor_commit(repo, analysis_end)` via `git rev-list -1 --before=<end> <default-branch>`
- [ ] T035 [US3] Implement `scripts/6_clone_repositories.py`: for repositories without blocking exclusions, clone/update into `data/raw/repos/<repo_slug>/` with `--workers` (concurrent.futures thread pool), one result file per repository under `data/interim/clones/`, failures in `data/interim/clones/failures.csv`, concatenated to `data/interim/clones.csv` (`repo_full_name, repo_slug, api_status, current_full_name, size_kb, clone_status, clone_failure_reason, head_sha, fetched_at, anchor_sha, anchor_committed_at`); skip repositories whose `size_kb` exceeds `repositories.max_size_mb` with exclusion reason `too_large`, and abort clones exceeding `repositories.clone_timeout_s` with reason `clone_timeout`
- [ ] T036 [US3] Implement adoption functions in `src/dupskills/repos.py` and `scripts/7_detect_adoption.py`: per (repository, skill path) at the anchor commit run `git log --follow --diff-filter=A --format=%H%x00%aI%x00%cI`, deletion via `--diff-filter=D`, `present_at_anchor`, first version matching the skill heuristic (`relevant_content_sha_commit`, `relevant_content_at`), `recovery_status` ∈ {`recovered`, `not_in_history`, `outside_window`}, and `is_boundary` = earliest relevant adoption in the repository (by committer timestamp); write `data/interim/adoptions.csv` with `commit_sha` = `adoption_sha` and `sha_status = enriched_from_git`, so every RQ2 skill record carries a SHA
- [ ] T037 [US3] Implement `src/dupskills/mining.py`: `mine_commits(repo_path, branch, since, to)` with PyDriller returning `sha, authored_at, committed_at, author_tz_offset, message, is_merge, files_changed`; `analyzed_versions(repo, anchor_sha, first_sha)` replicating OmniCCG's `select_commits` (research R8); `assign_intervals(commits_df, versions_df)` via `merge_asof` on committer date plus `is_ancestor_of_interval_end` via `repo.is_ancestor`
- [ ] T038 [US3] Implement `scripts/8_mine_commits.py`: per repository write `data/interim/commits/<repo_slug>.jsonl` (all commits in `[analysis.start, analysis.end]`, with `_utc` twins and `analyzed_merge_sha`) and append versions to `data/interim/analyzed_versions.csv` (`repo_full_name, seq, merge_sha, committed_at, authored_at, prev_merge_sha, interval_start_at, n_commits_in_interval`); per-repository checkpoints and failures
- [ ] T039 [US3] Implement `scripts/9_finalize_rq2_repositories.py` (+ `src/dupskills/periods.py` window helpers): boundary = committer timestamp of the earliest relevant adoption (all temporal comparisons use committer dates); windows `before = [boundary − window_days, boundary)` and `after = [boundary, boundary + window_days]` clipped to the analysis window; label versions `before|after|outside_window`; add `insufficient_merge_commits` when either window has < `min_merges_per_window` merges, `no_adoption` when adoption not recovered, and flag `incomplete_window` with `covered_days` per side (flag only); write `data/interim/rq2_repositories.csv` with `rq2_eligible` and update the funnel per language
- [ ] T040 [P] [US3] Add Frictionless schemas for `study_repositories`, `repository_funnel`, `clones`, `adoptions`, `commits`, `analyzed_versions`, `rq2_repositories` in `docs/data-dictionary/` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: RQ2 repository set, adoptions, commits, and versions available

---

## Phase 6: User Story 4 - Extract clone genealogies through an isolated OmniCCG adapter (Priority: P2)

**Goal**: Genealogy observations with full commit traceability via a swappable adapter (FR-018 – FR-020)

**Independent Test**: The stub reproduces OmniCCG's Figure 1 genealogy on a fixture repository; the contract test passes for the stub and (when installed) OmniCCG; switching `--extractor` changes no other stage.

### Tests for User Story 4

- [ ] T041 [P] [US4] Contract test in `tests/contract/test_genealogy_adapter.py` parametrized over available extractors: schema validity, exactly one origin per genealogy, observed versions ⊆ `request.versions`, deterministic output across two runs, `extractor`/`detector`/`detector_config_hash` present (OmniCCG case skipped when `omniccg` is not on `PATH`)
- [ ] T042 [P] [US4] Unit tests in `tests/unit/test_omniccg_parser.py` using a hand-written `tests/fixtures/omniccg/ccg_data.xml` (versions with `hash`, `date`, `author`, `change`, `evolution` attributes, as written by `omniccg/domain/CloneVersion.py`) and `ccg_metrics.xml`: `committed_at` taken from `version@date` with its offset preserved, `GenealogyError` when `version@date` differs from the Git committer date, mapping table from contracts/genealogy-adapter.md (`None→none`, `Same→same`, `Consistent→consistent`, `Inconsistent→inconsistent`, `Addition→addition`, `Subtraction→subtraction`), expansion of merged unchanged versions, `state = dead` after a lineage's last version, clone density per version, and `GenealogyError` when version hashes differ from the request

### Implementation for User Story 4

- [ ] T043 [US4] Implement `src/dupskills/genealogy/base.py`: `GenealogyRequest` (frozen dataclass: `repo_path, repo_full_name, language, versions, detector, work_dir`), `DetectorConfig` (`name="nicad"`, `version`, `granularity="functions"`, `omniccg_version`, `config_hash()`), `GenealogyObservation` fields from data-model.md (`change_pattern` ∈ {`same`, `consistent`, `inconsistent`, `none`}, `evolution_pattern` ∈ {`same`, `addition`, `subtraction`, `none`}, `state` ∈ {`born`, `alive`, `dead`}, `fragments` = list of `{file, start_line, end_line, function}`), `GenealogyExtractor` Protocol, `GenealogyError(repo, sha, reason)`, and `get_extractor(name)`
- [ ] T044 [US4] Implement `src/dupskills/genealogy/stub.py`: `StubExtractor` emitting the Figure 1 genealogy (origin A,B; addition C,D; inconsistent split; consistent+addition E; subtraction+death of C) over the first five requested versions, with a synthetic `clone_density` per version (2.0, 3.5, 3.0, 4.0, 2.5), deterministic
- [ ] T045 [US4] Implement `src/dupskills/genealogy/omniccg.py`: `OmniCCGExtractor` writing the JSON config (`git_repository` placeholder, `local_path`, `user_settings.from_a_specific_commit` = first version, `user_settings.until` = last version, `user_settings.merge_commit = true`, `user_settings.language`, `user_settings.clone_detector = "nicad"`, `output_path`, `work_dir`), running `omniccg --config` via `subprocess.run` with timeout, mapping exit code `1` to `GenealogyError`, exit `0` without files to status `no_clones`, parsing `ccg_data.xml`/`ccg_metrics.xml` with `xml.etree.ElementTree` — taking each version's commit time from `version@date` (committer datetime, ISO 8601 with offset), author from `version@author`, and Change/Evolution patterns from `version@change`/`version@evolution`, cross-checking `version@date` against Git's committer date for `version@hash` (`GenealogyError` on mismatch) and setting `committed_at_source = omniccg` (`git` only for expanded unchanged versions), verifying version hashes equal `request.versions`, deriving `clone_class_id` = first 12 hex chars of SHA-256 over the sorted `file:start_line-end_line` fragments of the class at that version, and `lineage_id` = `<genealogy_id>.<lineage position in ccg_data.xml>`
- [ ] T046 [US4] Implement `scripts/10_extract_genealogies.py`: for `rq2_eligible` repositories build `GenealogyRequest` from `analyzed_versions.csv` using only versions labeled `before`/`after` (`outside_window` versions are never sent to the extractor, FR-020), run the configured extractor (`--extractor {stub,omniccg}` overrides config), derive `committed_date`, `committed_time`, `timezone` from the observation's `committed_at` (read from the OmniCCG genealogy; from Git only for the stub), write `data/interim/genealogies/<repo_slug>.csv`, record `no_clones`/failures per repository, and record OmniCCG and NiCad versions in provenance
- [ ] T047 [P] [US4] Add the Frictionless schema `genealogies` in `docs/data-dictionary/` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: Genealogies available; OmniCCG swappable via configuration only

---

## Phase 7: User Story 7 - Compare genealogies before and after adoption and produce final datasets (Priority: P2)

**Goal**: Period metrics, statistical comparison, and final RQ1/RQ2 datasets (FR-025 – FR-030)

**Independent Test**: With synthetic observations and a known boundary, every observation gets the correct period, metrics match hand-computed values, incomplete windows are flagged not dropped, and final datasets validate against their dictionaries.

### Tests for User Story 7

- [ ] T048 [P] [US7] Unit tests in `tests/unit/test_periods.py`: period assignment at the exact boundary (`before = [b − N, b)`, `after = [b, b + N]`), clipping to the analysis window, `incomplete_window` and `covered_days`, metric computation for a synthetic genealogy (counts of each pattern, clone deaths, mean clone density), and Wilcoxon + rank-biserial on a known paired sample
- [ ] T049 [P] [US7] Integration test in `tests/integration/test_us7_final.py`: run scripts 14–15 on outputs produced from fixtures with the stub extractor; assert every RQ2 row has `repo_full_name` and a commit SHA (SC-003), commit columns are `NA` with `commit_data_available = false` when US5/US6 outputs are absent, and all processed datasets validate (SC-004)

### Implementation for User Story 7

- [ ] T050 [US7] Implement metric and test functions in `src/dupskills/periods.py`: `period_metrics(observations, versions, boundary, window_days)` producing per repository × period the columns `boundary_at, window_days, window_start, window_end, covered_days, incomplete_window, n_analyzed_versions, n_genealogies, n_clone_classes_mean, clone_density_mean, n_same_change, n_consistent, n_inconsistent, n_same_evolution, n_addition, n_subtraction, n_clone_deaths, n_dup_commits_validated, n_linked_events, language, best_label`; `paired_tests(metrics, by)` with `scipy.stats.wilcoxon` and matched-pairs rank-biserial effect size, overall and per language
- [ ] T051 [US7] Implement `scripts/14_compare_periods.py`: read genealogies, `analyzed_versions.csv`, `rq2_repositories.csv`, and optionally `processed/commit_decisions.csv` and `processed/commit_genealogy_links.csv`; write `data/processed/period_metrics.csv` (`--window-days` overrides config) with `commit_data_available`
- [ ] T052 [US7] Implement `scripts/15_build_final_datasets.py`: RQ1 — `rq1_population_funnel.csv`, `rq1_candidates.csv` (no full content), `rq1_skill_decisions.csv`, `rq1_term_frequencies.csv`, `rq1_agreement.json`; RQ2 — `rq2_repository_funnel.csv` (per filter and language), `rq2_period_metrics.csv`, `rq2_commit_genealogy_links.csv` (if available), `rq2_tests.csv`; `rq1_*` datasets keep `commit_sha`/`sha_status`; refuse to run while skill decisions are pending (SC-007)
- [ ] T053 [P] [US7] Add Frictionless schemas for `period_metrics` and every `rq1_*`/`rq2_*` dataset in `docs/data-dictionary/` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: RQ1 and RQ2 (genealogy part) answerable end-to-end with the stub or OmniCCG

---

## Phase 8: User Story 5 - Mine and classify duplication-related commits (Priority: P3)

**Goal**: Flag duplication-related commits and validate all of them with the human and agent reviewers (FR-022, FR-022a)

**Independent Test**: On fixture commits, "Remove duplicated code in parser" is flagged and "dedup rows in csv" is flagged with a non-code flag; commit sheets round-trip through consolidation; heuristic precision is reported.

### Tests for User Story 5

- [ ] T054 [P] [US5] Unit tests in `tests/unit/test_commit_heuristic.py` for `config/heuristics/commit_terms_v1.yaml` positives/negatives (e.g., "extract common helper to avoid duplication", "remove copy-pasted code", "DRY up handlers" vs. "fix duplicate key error", "dedup rows")
- [ ] T055 [P] [US5] Integration test in `tests/integration/test_us5_commits.py`: run scripts 11–12 on fixture commits with programmatic reviewer sheets; assert all flagged commits are in the sheets, heuristic flags are stored separately from decisions, and precision is reported in `commit_agreement.json`

### Implementation for User Story 5

- [ ] T056 [P] [US5] Create `config/heuristics/commit_terms_v1.yaml` (terms: duplication removal/reduction, deduplicate code, extract shared/common code to avoid duplication, remove copy-paste/copy-pasted code, clone removal, DRY; non-code flags: duplicate key/rows/records/entries/requests/PR)
- [ ] T057 [US5] Implement `scripts/11_flag_commits.py`: apply `heuristics.match_text` to commit messages from `data/interim/commits/*.jsonl` for `rq2_eligible` repositories; write `data/interim/flagged_commits.jsonl` (`repo_full_name, sha, dup_flag, dup_matched_terms, noncode_flags, heuristic_version`) and commit validation sheets in `data/interim/validation/commits/` via `validation.build_sheets(kind="commit")` with `link` = commit URL and `context` = message + files changed (all flagged commits, no sampling)
- [ ] T058 [US5] Implement `scripts/12_consolidate_commit_validation.py`: reuse `validation.consolidate(kind="commit")`; write `data/processed/commit_decisions.csv` and `data/processed/commit_agreement.json` including heuristic precision (`duplication_related` / flagged)
- [ ] T059 [P] [US5] Add Frictionless schemas for `flagged_commits` and `commit_decisions` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: Validated duplication-related commits available

---

## Phase 9: User Story 6 - Link duplication commits to genealogy changes (Priority: P3)

**Goal**: Temporal co-occurrence links between validated commits and genealogy events (FR-023, FR-024)

**Independent Test**: With a synthetic genealogy and commits, only commits inside an event's interval are linked; every link is labeled `temporal co-occurrence (not causal)`; validated commits without events remain with `event = none`.

### Tests for User Story 6

- [ ] T060 [P] [US6] Unit tests in `tests/unit/test_links.py`: event detection from observations (`death`, `consistent_change`, `inconsistent_change`, `subtraction`, `split`), interval matching by `analyzed_merge_sha`, `commit_touches_clone_file`, `is_ancestor_of_interval_end` propagation, fixed `link_label`, unlinked and rejected commits retained with status

### Implementation for User Story 6

- [ ] T061 [US6] Implement `src/dupskills/links.py` and `scripts/13_link_commits_genealogies.py`: derive events per (genealogy, lineage, version) from the `change_pattern`, `evolution_pattern`, `state`, and `committed_at` stored in the genealogy observations (taken from OmniCCG's genealogy, not recomputed), join validated commits on `analyzed_merge_sha`, write `data/processed/commit_genealogy_links.csv` with `repo_full_name, commit_sha, commit_decision, genealogy_id, lineage_id, event, interval_start_sha, interval_end_sha, n_commits_in_interval, is_ancestor_of_interval_end, commit_touches_clone_file, link_label` where `link_label` = `temporal co-occurrence (not causal)`; include every flagged commit — rejected ones with `commit_decision = not_duplication_related` and validated ones without an event — both with `event = none` and empty genealogy fields (FR-024); then re-run `scripts/14_compare_periods.py` so `n_dup_commits_validated` and `n_linked_events` are filled
- [ ] T062 [P] [US6] Add the Frictionless schema `commit_genealogy_links` and extend `tests/contract/test_data_dictionaries.py`

**Checkpoint**: All user stories functional

---

## Phase 10: Polish & Cross-Cutting Concerns

- [ ] T063 [P] Write `docs/reproduce.md` from quickstart.md: prerequisites (Python ≥ 3.12, uv, git, OmniCCG via `/home/denis/phd/OmniCCG/OmniCCG-CLI/install.sh`, `.env` with `GITHUB_TOKEN`), configuration, the command for each stage 1–15, expected inputs/outputs, approximate runtime, and the reviewer steps
- [ ] T064 [P] Write `README.md` at the repository root: study goal, RQs, pipeline overview table (scripts 1–15), data layout, links to `docs/`
- [ ] T065 Run `uv run ruff check . && uv run ruff format --check .` and fix findings across `src/` and `scripts/`
- [ ] T066 Run the full test suite `uv run pytest` and the quickstart scenarios 1–6 with the stub extractor on fixtures; record results
- [ ] T067 Run stages 1–2 on the real database (`data/raw/agent_skills_release.db`) and compare candidate counts with the exploratory run (1,610,957 population; 31,502 candidates with v0 terms); document differences caused by v1 term changes in `docs/reproduce.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)** → **Foundational (Phase 2)** → user stories.
- **US1** → **US2** (validation needs candidates) → **US3** (repositories need validated skills) → **US4** (genealogies need versions and eligibility) → **US7** (periods need genealogies).
- **US5** depends on US3 (mined commits). **US6** depends on US4 and US5. After US6, re-run stage 14 (T061) to fill commit columns.
- **Polish** after the desired stories.

### Within Each Story

- Tests first (they must fail), then shared modules, then scripts, then schemas.
- Tasks touching the same file run sequentially (e.g., T034 and T036 both edit `src/dupskills/repos.py`).

### Parallel Opportunities

- Setup: T003, T004, T005.
- Foundational: T006, T007, T012, T013 in parallel (fixtures live in separate files); then T008–T011, T014, T015.
- US3 tests T030–T032 in parallel; US4 T041, T042 in parallel (T044 after T043); US5 can start as soon as US3 is done, in parallel with US4/US7.
- Schema tasks (T022, T029, T040, T047, T053, T059, T062) are independent of code once datasets are defined.

## Parallel Example: User Story 3

```bash
Task: "Unit tests for repos in tests/unit/test_repos.py"            # T030
Task: "Unit tests for mining in tests/unit/test_mining.py"          # T031
Task: "Integration test in tests/integration/test_us3_repositories.py"  # T032
```

## Parallel Example: User Story 4

```bash
Task: "Contract test in tests/contract/test_genealogy_adapter.py"   # T041
Task: "OmniCCG parser tests in tests/unit/test_omniccg_parser.py"   # T042
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phases 1–2, then Phase 3 (US1).
2. **Stop and validate**: candidates from the real database reproduce the exploratory numbers (T067 can run here).

### Incremental Delivery

1. US1 + US2 → RQ1 answerable (reviewers can start labeling while US3 is built).
2. US3 + US4 (stub) → pipeline runs end-to-end on fixtures; switch to OmniCCG once installed.
3. US7 → RQ2 before/after results.
4. US5 + US6 → commit evidence; re-run stage 14.

### External Dependencies to Schedule

- Human and agent reviewers (US2 and US5) — the longest calendar item; start right after US2. The agent labels `agent.csv` without reading `human.csv`, and vice versa.
- OmniCCG installed (`install.sh`) before running stage 10 with `--extractor omniccg`.
- OmniCCG extension for C and PHP (authors) — repositories stay `pending_language_support` until then.

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks.
- Commit after each task or logical group.
- Never edit files in `data/` by hand; reviewer sheets (`human.csv`, edited by the human; `agent.csv`, filled by the agent) are the only hand-edited inputs.
