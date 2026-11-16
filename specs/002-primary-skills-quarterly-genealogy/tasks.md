# Tasks: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

**Input**: Design documents from `/specs/002-primary-skills-quarterly-genealogy/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md,
contracts/genealogy-adapter-period.md, quickstart.md

**Tests**: Included. The constitution (I, III, V) and quickstart.md require offline,
deterministic tests with fixture git repositories and the stub extractor, as in feature 001.

**Organization**: Tasks are grouped by user story (spec.md) so each can be implemented and tested
independently. Paths are relative to the repository root. `pq/` = `data/interim/primary_quarterly/`.

**Conventions for every script task**: use `dupskills.cli.run_stage(name, main, add_arguments)`;
write outputs with `dupskills.io.write_csv` / `write_jsonl` / `write_json` (atomic); write a
`.meta.json` with `dupskills.io.write_provenance`; skip finished units with `dupskills.io.is_done`
unless `ctx.args.rebuild`; log unit failures with `dupskills.io.log_failure(stage_dir, unit,
reason)` and increment `ctx.counts["failed"|"processed"|"skipped"]`; honor `ctx.args.only`;
timestamps via `dupskills.timeutil.to_iso` (ISO 8601 with offset) and `to_utc`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story the task belongs to (US1–US5)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Configuration and dependencies for the new stages

- [X] T001 Add `matplotlib>=3.9` to `dependencies` in `pyproject.toml` and run `uv lock` to update `uv.lock`
- [X] T002 [P] Add the `primary_quarterly` section to `config/config.example.yaml` exactly as in `contracts/cli.md` (`start: "2025-01-01T00:00:00Z"`, `end: "2026-09-30T23:59:59Z"` with comment "last complete quarter; never derived from the run date", `period: quarterly`, `min_comparable_for_test: 5`); mirror it in the git-ignored `config/config.yaml`
- [X] T003 Add `class PrimaryQuarterly(BaseModel)` (`start: AwareDatetime`, `end: AwareDatetime`, `period: Literal["quarterly"]`, `min_comparable_for_test: int = Field(ge=2)`, validator `start < end`) and the field `primary_quarterly: PrimaryQuarterly` on `Settings` in `src/dupskills/config.py`; extend `tests/unit/test_config.py` to load the new section and to reject `start >= end`
- [X] T004 [P] Create the empty output layout note: add `primary_quarterly/` under "interim" and "processed" in `data/README.md` (one line each, describing scripts 16–22)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared modules used by several stories: quarter arithmetic, git helpers, fixture
repository, genealogy adapter base types and stub.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 [P] Write unit tests in `tests/unit/test_quarters.py` for quarter helpers: `quarter_label(datetime)` returns `"2025-Q1"` style labels from the UTC date (e.g., `2025-03-31T22:00:00-03:00` → `2025-Q2` because it is `2025-04-01T01:00Z`); `quarter_bounds("2025-Q3")` → (`2025-07-01T00:00:00+00:00`, `2025-09-30T23:59:59+00:00`); `quarters_between(start, end)` with the config boundaries returns exactly the 7 labels `2025-Q1` … `2026-Q3`
- [X] T006 Implement `src/dupskills/quarters.py` with `quarter_label`, `quarter_bounds`, `quarters_between` (UTC, labels identical to OmniCCG's `periods.period_label(..., "quarterly")`, i.e. `f"{year}-Q{(month-1)//3+1}"`) so T005 passes
- [X] T007 [P] Add `build_quarterly_repo(path) -> Repo` to `tests/fixtures/git_repos.py`: Python repository on `main`, all dates BRT (UTC-3): first commit 2025-05-10 (so 2025-Q1 has no version); two near-identical functions in `src/a.py` and `src/b.py` (a clone pair) from the start; commits in 2025-Q2 and 2025-Q3; `.claude/skills/dedup/SKILL.md` (use `SKILL_TEXT`) added 2025-08-15 (adoption, mid 2025-Q3); a later 2025-Q3 commit removing the duplicate in `src/b.py`; no commits in 2025-Q4; commits in 2026-Q1, 2026-Q2, 2026-Q3; a side branch `feature/x` with a commit dated 2026-03-30 merged into `main` on 2026-04-03 (exercises `entered_later`); one commit dated 2026-03-31T22:30:00-03:00 (UTC 2026-04-01, must fall in 2026-Q2); one commit after 2026-09-30 (must be ignored). Document the timeline in the docstring like `build_history_repo`
- [X] T008 [P] Write unit tests in `tests/unit/test_git_helpers.py` for `src/dupskills/repos.py` helpers on `build_history_repo` and `build_quarterly_repo`: `repo_slug("owner/name") == "owner__name"`; `default_branch(repo)`; `anchor_commit(repo, end)` returns the last commit of the default branch with committer date ≤ `end`
- [X] T009 Implement in `src/dupskills/repos.py`: `repo_slug(full_name) -> str` (`/` → `__`), `default_branch(repo) -> str` (from `origin/HEAD` when present, else the active branch), `anchor_commit(repo, end: datetime) -> Commit` (`git rev-list -1 --before=<end ISO> <default_branch>`), `commit_times(commit) -> dict` (`committed_at`, `authored_at` via `timeutil.from_git_timestamp`) so T008 passes
- [X] T010 Implement `src/dupskills/genealogy/base.py` per 001 `contracts/genealogy-adapter.md` and `contracts/genealogy-adapter-period.md`: frozen dataclass `GenealogyRequest(repo_path, repo_full_name, language, versions: tuple[str, ...], detector: DetectorConfig, work_dir, selection: Literal["merge","period"], since: date | None, until: date | None, period: Literal["quarterly"] | None, stub_counts: tuple[int, ...] | None = None)` (`stub_counts` is used only by the stub); frozen dataclass `DetectorConfig(name, version, granularity, omniccg_version)`; `GenealogyObservation` TypedDict with the 001 data-model fields (`version_sha` instead of `merge_sha`) plus `quarter`, `selection`, `birth_type`, `death_type`; `class GenealogyError(Exception)` with `repo`, `sha`, `reason`; `Protocol GenealogyExtractor` (`name`, `extract(request) -> list[GenealogyObservation]`); `get_extractor(name: str)` factory (`stub` | `omniccg`); export them from `src/dupskills/genealogy/__init__.py`
- [X] T011 Add the Frictionless schema `genealogies_quarterly` (fields of data-model "Genealogy Observation": 001 fields with `version_sha`, plus `quarter`, `selection`, `birth_type`, `death_type`) to `DATASETS` in `src/dupskills/dictionaries.py` and regenerate `docs/data-dictionary/`
- [X] T012 Implement `src/dupskills/genealogy/stub.py`: `StubExtractor` (`name = "stub"`) returning deterministic observations for exactly `request.versions` in order, following 001's Figure 1 pattern sequence (origin, addition, inconsistent split, consistent+addition, subtraction+death) truncated or cycled to the number of versions; when `request.stub_counts` is set, emit exactly `stub_counts[i]` clone classes (2 fragments each) at version `i` instead; `quarter` = `quarter_label(committed_at)`; `committed_at` read from Git; `committed_at_source = "git"`; `extractor = "stub"`; fragments point to real files of the version when present
- [X] T013 [P] Contract test `tests/contract/test_genealogy_adapter.py` parametrized over available extractors (`stub` always; `omniccg` only when `shutil.which(settings.genealogy.omniccg_bin)` and `--period` is in its `--help`, else `pytest.skip`) on `build_quarterly_repo`: schema validity against `docs/data-dictionary/genealogies_quarterly.schema.json`, one origin per genealogy, observed `version_sha` ⊆ `request.versions`, `quarter` labels correct, identical output across two runs

**Checkpoint**: Foundation ready — user stories can start

---

## Phase 3: User Story 1 - Select the repositories that hold a primary duplication skill (Priority: P1) 🎯 MVP

**Goal**: `pq/repositories.csv` listing every repository with a primary `SKILL.md` copy, with eligibility and reason, plus the funnel.

**Independent Test**: With a fixture decisions file and population file containing primary, secondary and not-relevant skills, exactly the repositories with primary copies are listed with correct eligibility (spec US1).

### Tests for User Story 1

- [X] T014 [P] [US1] Unit tests in `tests/unit/test_primary_selection.py` for `select_primary_repositories(decisions, population, repos_meta, languages, supported_codes)`: only rows with `final_decision == "primary"` and `filename == "SKILL.md"` count; a repo with two primary copies appears once with both `skill_ids` `;`-joined; a secondary-only repo is absent; `language` "TypeScript" → `eligibility = "excluded"`, `exclusion_reason = "unsupported_language"`; empty language → `"unknown_language"`; `is_fork = 1` → `"fork"`; Python non-fork → `"eligible"`, `language_code = "py"`; funnel counts per reason and language
- [X] T015 [P] [US1] Integration test in `tests/integration/test_primary_quarterly.py::test_select` using `tests/fixtures/gitskills_db.py` plus fixture `data/processed/skill_decisions.csv` and `data/interim/population.csv` written in a tmp data dir: run `16_select_primary_repositories` via `tests/stages.run_script`; assert exit code 0, outputs and `.meta.json` exist, and re-running yields byte-identical CSVs

### Implementation for User Story 1

- [X] T016 [US1] Implement `src/dupskills/primary_selection.py`: `select_primary_repositories(...) -> tuple[pd.DataFrame, pd.DataFrame]` producing the columns of data-model "Primary Skill Repository" (`repo_full_name, repo_slug, url, skill_ids, content_shas, n_primary_copies, language, stars, is_fork, language_code, eligibility, exclusion_reason, sha_status`; `sha_status = "gitskills_no_sha"`) with `eligibility` ∈ {`eligible`, `excluded`} and `exclusion_reason` ∈ {`unsupported_language`, `unknown_language`, `fork`, ``}; and the funnel (`step, reason, n_repositories, language`); rows sorted by `repo_full_name`
- [X] T017 [US1] Implement `scripts/16_select_primary_repositories.py` (supported codes from `dupskills.genealogy.supported_language_codes(settings.genealogy.omniccg_bin)`, added to `src/dupskills/genealogy/omniccg.py` and exported: parse the `--language` choices of `omniccg --help`, fall back to `{"java","py","cs","rb"}` with a warning when the binary is missing) (+ `main(ctx)` in `primary_selection.py`): read `data/processed/skill_decisions.csv`, `data/interim/population.csv`, and repository metadata with `dupskills.gitskills.connect_ro` + `repos_by_name`; map languages with `settings.repositories.languages`; ignore `min_stars` and `min_merges_per_window`; write `pq/repositories.csv` and `pq/repository_funnel.csv` with provenance; raise `StageError` if the decisions file is missing
- [X] T018 [P] [US1] Add Frictionless schemas `primary_repositories` (reusing `SHA_FIELDS` for `sha_status`) and `primary_repository_funnel` to `DATASETS` in `src/dupskills/dictionaries.py` (every column of data-model.md, enums listed in the description) and regenerate `docs/data-dictionary/` with `uv run python -m dupskills.dictionaries`

**Checkpoint**: US1 runnable on real data: expect 14 repositories, 4 eligible (Python)

---

## Phase 4: User Story 2 - Determine when the primary skill was adopted (Priority: P1)

**Goal**: Clones of eligible repositories and `pq/adoptions.csv` with the earliest primary-skill introduction per repository.

**Independent Test**: On `build_history_repo` (skill added, renamed, deleted) and `build_quarterly_repo`, the adoption SHA, timestamps with offset and quarter are correct (spec US2).

### Tests for User Story 2

- [X] T019 [P] [US2] Unit tests in `tests/unit/test_adoption.py` for `skill_introductions(repo, paths, end)`: on `build_history_repo` the renamed path `.claude/skills/dedup-code/SKILL.md` resolves (via `--follow`) to the 2026-02-01 commit, `removed_sha` is the 2026-05-01 commit, `readded = False`; on `build_quarterly_repo` adoption is 2025-08-15 with `intro_quarter = "2025-Q3"` and `intro_committed_at` ending in `-03:00`; a path absent from history → `status = "not_in_history"`; `repository_adoption(intros)` picks the earliest and sets `status` ∈ {`recovered`, `adoption_unknown`, `before_window`, `after_window`}
- [X] T020 [P] [US2] Unit tests in `tests/unit/test_clone_repos.py` for `clone_or_update(url, dest, timeout)` using a local bare clone of `build_history_repo` as the remote: first call → `clone_status = "cloned"`, second → `"updated"`; unreachable URL → `"failed"` with `failure_reason`; the working tree of an existing clone is never reset

### Implementation for User Story 2

- [X] T021 [US2] Implement `clone_or_update(url, dest, timeout_s) -> dict` in `src/dupskills/repos.py` (GitPython `Repo.clone_from` / `remote().fetch()`, `GITHUB_TOKEN` from the environment only via an HTTP extra header, never written to disk or logs) returning `clone_status` (`cloned`|`updated`|`failed`), `failure_reason`, `default_branch`, `head_sha`, `fetched_at`
- [X] T022 [US2] Implement `scripts/17_clone_primary_repositories.py`: for `eligibility == "eligible"` rows of `pq/repositories.csv`, clone to `settings.paths.repos_dir / repo_slug`, compute `anchor_sha`, `anchor_committed_at` with `anchor_commit(repo, settings.primary_quarterly.end)`; write `pq/clones.csv` (columns of data-model "Clone record"); a failed clone is logged with `log_failure` and listed with `clone_status = "failed"`; `--workers` option (default 1) using `concurrent.futures.ThreadPoolExecutor`
- [X] T023 [US2] Implement `skill_introductions(repo, paths, end)` and `repository_adoption(intros, start, end)` in `src/dupskills/repos.py`: introduction = oldest commit of `git log --follow --diff-filter=A --format=%H <anchor> -- <path>`; deletion = newest `--diff-filter=D` after it; `readded` when an `A` follows a `D`; fields `intro_sha, intro_authored_at, intro_committed_at, intro_quarter, removed_sha, removed_at, readded, status` (`recovered`|`not_in_history`|`after_window`); repository adoption = earliest `intro_committed_at` (FR-006), status `before_window` when < `primary_quarterly.start`, `after_window` when > `end`, `adoption_unknown` when no introduction recovered
- [X] T024 [US2] Implement `scripts/18_detect_primary_adoption.py`: for cloned repositories, take the skill paths from `skill_ids` in `pq/repositories.csv` (part after `:`), write `pq/skill_introductions.csv` and `pq/adoptions.csv` (columns of data-model "Repository Adoption", including `adoption_committed_at_utc` via `timeutil.add_utc_twins`); repositories with `adoption_unknown` are kept with `reason`
- [X] T025 [P] [US2] Add Frictionless schemas `primary_clones`, `primary_skill_introductions`, `primary_adoptions` to `src/dupskills/dictionaries.py` and regenerate `docs/data-dictionary/`

**Checkpoint**: Clones and adoption timestamps exist for the eligible repositories

---

## Phase 5: User Story 3 - Build quarterly clone genealogies (Priority: P1)

**Goal**: `pq/quarterly_versions.csv` (7 rows per repository), OmniCCG genealogies with `--period quarterly`, and per-quarter clone metrics.

**Independent Test**: With the stub extractor on `build_quarterly_repo`, the selected versions equal OmniCCG's rule, quarters carry the right status, and metrics per quarter are as expected (spec US3).

### Tests for User Story 3

- [X] T026 [P] [US3] Unit tests in `tests/unit/test_quarters.py` (extend) for `select_quarterly_versions(repo, start, end)` on `build_quarterly_repo`: 2025-Q1 `status = "no_version"`; 2025-Q4 `status = "no_commits"` with `carried_from_quarter = "2025-Q3"`; each `analyzed` `version_sha` equals the last item per label of `repo.iter_commits(<default branch>, reverse=True, since="2025-01-01 00:00:00 +0000", until="2026-09-30 23:59:59 +0000")`; the 2026-03-31T22:30-03:00 commit lands in 2026-Q2; the commit after 2026-09-30 is never selected; `entered_later = True` for the 2026-Q1 version if it is the `feature/x` commit; `seq` is 0..n-1 over analyzed rows; exactly 7 rows
- [X] T027 [P] [US3] Unit tests in `tests/unit/test_omniccg_parser.py` with hand-written fixtures in `tests/fixtures/omniccg/` (`githistory.txt` with lines `2025-Q2 <sha7> <date> <author> <summary>`, a small `ccg_data.xml` with two lineages incl. `birth`/`death` attributes and a `death_hash`, and `ccg_metrics.xml` with `clone_density/point`): `parse_githistory` returns `(quarter, sha7)` pairs; `parse_ccg_data` yields observations with `version_sha`, `change_pattern`/`evolution_pattern` lower-cased per 001 mapping, `fragments` `{file, start_line, end_line, function}`, `birth_type`, `death_type`; `parse_clone_density` returns `{sha: float}`
- [X] T028 [P] [US3] Unit tests in `tests/unit/test_clone_metrics.py` for `version_metrics(observations_of_version, total_loc)`: overlapping fragments in one file are counted once in `cloned_loc` (union of `[start_line, end_line]`); `clone_ratio = cloned_loc / total_loc` and empty when `total_loc == 0`; `genealogies_born`/`genealogies_dead` vs previous version; and for `total_loc(repo, sha, "py")`: counts physical lines of `*.py` blobs whose lowercase basename does not contain `"test"` (OmniCCG's filter in `git_ops.PrepareSourceCode`)
- [X] T029 [P] [US3] Integration test `tests/integration/test_primary_quarterly.py::test_quarterly_pipeline_stub`: with `build_quarterly_repo` placed at `<repos_dir>/<slug>` and fixture `pq/repositories.csv`/`clones.csv`/`adoptions.csv`, run scripts 19, 20 (`--extractor stub`, with env `DUPSKILLS_GENEALOGY__STUB_COUNTS=2,2,1,1,1` read by script 20 into `stub_counts`; add `stub_counts: str | None = None` to the `Genealogy` config model), 21; assert 7 rows per repository in `quarterly_versions.csv` and `quarterly_metrics.csv`, `omniccg_match = true` for every row of `genealogy_runs.csv`, `quarterly_versions.csv` unchanged by script 20 (same hash before/after), `carried_forward = true` on the `no_commits` row, and resume: re-running 20 logs `skipped=1`

### Implementation for User Story 3

- [X] T030 [US3] Implement `select_quarterly_versions(repo, branch, start, end, adoption_utc) -> pd.DataFrame` in `src/dupskills/quarters.py` replicating OmniCCG (research Q6): eligible = `repo.iter_commits(branch, reverse=True, since=f"{start:%Y-%m-%d} 00:00:00 +0000", until=f"{end:%Y-%m-%d} 23:59:59 +0000")`; label each with `quarter_label(committed_datetime)`; keep the last per label (same as `periods.last_per_period`); build one row per label of `quarters_between(start, end)` with columns of data-model "Quarterly Version" (`repo_full_name, quarter, quarter_start_utc, quarter_end_utc, version_sha, committed_at, authored_at, status, carried_from_quarter, entered_later, seq, period, adoption_committed_at_utc, n_commits_in_quarter`); `status` ∈ {`analyzed`, `no_commits`, `no_version`}; `entered_later` = not `repo.is_ancestor(sha, first_parent_commit_at(quarter_end))`; `period` = `before` if `committed_at` (or `quarter_end_utc` for `no_commits`) < `adoption_utc` else `after`, `unknown` when adoption is unknown
- [X] T031 [US3] Implement `scripts/19_select_quarterly_versions.py`: for `clone_status != "failed"` rows of `pq/clones.csv`, join adoption from `pq/adoptions.csv`, call `select_quarterly_versions` with `settings.primary_quarterly.start/end`; write `pq/quarterly_versions.csv` (one file, sorted by `repo_full_name, quarter`)
- [X] T032 [US3] Implement `src/dupskills/genealogy/omniccg.py`: `OmniCCGExtractor` (`name = "omniccg"`) per `contracts/genealogy-adapter-period.md`: check `--period` in `omniccg --help` else raise `GenealogyError("installed OmniCCG lacks --period")`; write `<work_dir>/config.json` with `{"user_settings": {"local_path", "since", "until", "period", "language", "clone_detector": "nicad", "output_path", "work_dir"}}` (check the exact key layout against `/home/denis/phd/OmniCCG/OmniCCG-CLI/config.json` and `src/omniccg/config.py`); run `[omniccg_bin, "--config", path]` with `subprocess.run(timeout=settings.genealogy.timeout_s)`; exit 1 → `GenealogyError`; exit 0 without `ccg_data.xml` → return `[]` and let the caller record `no_clones`; parse with `parse_githistory`, `parse_ccg_data`, `parse_clone_density` (same module); raise `GenealogyError` when the githistory SHAs (prefix match) differ from `request.versions`; cross-check `version@date` against Git committer date; expand versions OmniCCG merged as unchanged (`change_pattern = "same"`, `committed_at_source = "git"`); record `omniccg_version` = `git -C <omniccg repo> rev-parse HEAD` when available
- [X] T033 [US3] Implement `scripts/20_extract_quarterly_genealogies.py` with `--extractor stub|omniccg` (default `settings.genealogy.extractor`): per repository with ≥ 1 `analyzed` row, build `GenealogyRequest(selection="period", since=start.date(), until=end.date(), period="quarterly", versions=<analyzed SHAs in seq order>, work_dir=pq/omniccg/<slug>/)`; write `pq/genealogies/<slug>.jsonl` (skip if done) and one row per analyzed version to `pq/genealogy_runs.csv` (`repo_full_name, quarter, version_sha, omniccg_match, run_status` ∈ {`ok`,`failed`,`no_clones`}, `reason, extractor, omniccg_version`); on `GenealogyError` log the failure with `log_failure` and write `run_status = failed` with the reason. Never modify `pq/quarterly_versions.csv` (Constitution II)
- [X] T034 [US3] Implement `src/dupskills/clone_metrics.py`: `total_loc(repo, sha, language_code) -> int` via `git ls-tree -r --name-only` + `git cat-file -p` with OmniCCG's file filter; `version_metrics(...)` returning `n_clone_classes, n_fragments, cloned_loc, total_loc, clone_ratio, genealogies_born, genealogies_dead`; `quarterly_metrics(versions_df, observations, density, repo) -> pd.DataFrame` with one row per quarter, copying metrics of `carried_from_quarter` with `carried_forward = True` for `no_commits`, empty metrics for `no_version`/`failed`, `status` = `failed` / `no_clones` taken from `run_status` in `pq/genealogy_runs.csv`
- [X] T035 [US3] Implement `scripts/21_compute_quarterly_metrics.py`: read `pq/quarterly_versions.csv`, `pq/genealogy_runs.csv`, `pq/genealogies/*.jsonl`, clones; write `pq/quarterly_metrics.csv` with the columns of data-model "Quarterly Clone Metrics" (`repo_full_name, quarter, version_sha, n_clone_classes, n_fragments, cloned_loc, total_loc, clone_ratio, clone_density, genealogies_born, genealogies_dead, status, carried_forward`)
- [X] T036 [P] [US3] Add Frictionless schemas `quarterly_versions`, `genealogy_runs`, `quarterly_metrics` to `src/dupskills/dictionaries.py` and regenerate `docs/data-dictionary/`

**Checkpoint**: Genealogies and per-quarter clone metrics exist (stub or OmniCCG)

---

## Phase 6: User Story 4 - Compare clone counts before and after adoption (Priority: P2)

**Goal**: `adoption_comparison.csv` and `adoption_summary.json` answering whether clones decreased after adoption.

**Independent Test**: Synthetic quarterly metrics with a known adoption yield the expected period summaries, directions, and test status (spec US4).

### Tests for User Story 4

- [X] T037 [P] [US4] Unit tests in `tests/unit/test_adoption_compare.py`: `compare_repository(metrics_df)` with 2 `before` and 5 `after` rows returns per metric (`n_clone_classes`, `n_fragments`, `cloned_loc`, `clone_ratio`) `n_before, n_after, mean/median/first/last` per period, `delta_median`, `delta_adjacent` (first after − last before), `direction` ∈ {`decreased`,`increased`,`unchanged`} (equal medians → `unchanged`); all rows `after` → `comparable = False`, `flag = "no_before_period"`; `period = "unknown"` → `flag = "adoption_unknown"`; carried-forward rows are included in the medians; `summarize(comparison, min_n=5)` with 4 comparable repos → `test_status = "not_run_insufficient_n"`, with 6 synthetic repos → `wilcoxon` run (`scipy.stats.wilcoxon`, two-sided) with `effect_size_rank_biserial` in [-1, 1]; `interpretation == "descriptive association"`

### Implementation for User Story 4

- [X] T038 [US4] Implement `src/dupskills/adoption_compare.py`: `compare_repository`, `compare_all(metrics, versions, adoptions, repositories) -> pd.DataFrame` (columns of data-model "Adoption Comparison", one row per repository × metric, with `language` and `adoption_committed_at_utc`), and `summarize(comparison, min_n) -> dict` per language and metric (`n_repositories, n_comparable`, counts per direction, `test`, `test_status` ∈ {`run`, `not_run_insufficient_n`}, `statistic`, `p_value`, `effect_size_rank_biserial` = matched-pairs rank-biserial from signed ranks, `min_comparable_for_test`, boundaries `start`, `end`, `quarters`, `interpretation = "descriptive association"`)
- [X] T039 [US4] Implement `scripts/22_compare_adoption.py` (comparison part): read `pq/quarterly_metrics.csv`, `pq/quarterly_versions.csv`, `pq/adoptions.csv`, `pq/repositories.csv`; write `data/processed/primary_quarterly/adoption_comparison.csv` and `adoption_summary.json` (`sort_keys=True`) with provenance; option `--no-figures`
- [X] T040 [P] [US4] Add Frictionless schema `adoption_comparison` to `src/dupskills/dictionaries.py`, document the keys of `adoption_summary.json` in `docs/data-dictionary/adoption_summary.md`, and regenerate

**Checkpoint**: The before/after answer is available per repository and per language

---

## Phase 7: User Story 5 - Produce the final dataset and figures (Priority: P3)

**Goal**: `quarterly_clone_dataset.csv` (one row per repository × quarter) and one chart per repository.

**Independent Test**: Every column is in the data dictionary; every row traces to a repository and commit SHA (or a quarter status explaining its absence); one figure per eligible repository (spec US5).

### Tests for User Story 5

- [X] T041 [P] [US5] Extend `tests/integration/test_primary_quarterly.py` with `test_final_outputs_stub`: after scripts 19–22 on the fixture, `quarterly_clone_dataset.csv` has 7 rows per repository, validates with `dupskills.schemas.validate_dataset` against its schema, every `analyzed` row has `version_sha` and every `no_commits` row has `carried_from_quarter` (SC-003), `adoption_comparison.csv` has `direction = "decreased"` for `n_clone_classes` of the fixture repository, figures `<slug>.pdf` and `<slug>.png` exist, and a `--rebuild` run produces byte-identical CSV/JSON/PNG files

### Implementation for User Story 5

- [X] T042 [US5] Implement `build_final_dataset(versions, metrics, repositories, adoptions) -> pd.DataFrame` in `src/dupskills/adoption_compare.py`: join on `repo_full_name, quarter`; add `language`, `stars`, `adoption_sha`, `adoption_committed_at_utc`, `period`; sorted by `repo_full_name, quarter`
- [X] T043 [US5] Implement `src/dupskills/figures.py`: `plot_repository(df_repo, adoption_utc, out_dir, slug)` with matplotlib `Agg` backend, two stacked panels (`n_clone_classes`, `clone_ratio`) over the 7 quarter labels, `no_commits` points drawn hollow, `no_version` omitted, a vertical dashed line at the adoption position (interpolated between quarter ends), fixed figure size and style; save PDF with `metadata={"CreationDate": None}` and PNG with `metadata={"Software": None}` for byte-stable output
- [X] T044 [US5] Extend `scripts/22_compare_adoption.py`: write `data/processed/primary_quarterly/quarterly_clone_dataset.csv`; write `data/processed/primary_quarterly/repository_funnel.csv` (data-model "Final Funnel") combining `pq/repository_funnel.csv`, `clone_status = failed` from `pq/clones.csv` (reason `clone_failed`), `status = adoption_unknown` from `pq/adoptions.csv`, and `comparable`/`flag` from `adoption_comparison.csv` (FR-004); and, unless `--no-figures`, `data/processed/primary_quarterly/figures/<slug>.{pdf,png}` for each eligible repository with ≥ 1 analyzed quarter
- [X] T045 [P] [US5] Add Frictionless schemas `quarterly_clone_dataset` and `final_repository_funnel` to `src/dupskills/dictionaries.py` and regenerate `docs/data-dictionary/`

**Checkpoint**: All paper artifacts for this feature are produced

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T046 [P] Document scripts 16–22 in `docs/reproduce.md` (create if absent): prerequisites (001 stages 1–4, OmniCCG commit `910ea80`+ installed from `/home/denis/phd/OmniCCG/OmniCCG-CLI` with `install.sh`), config section, commands, inputs/outputs, approximate runtime (Constitution VIII)
- [X] T047 [P] Extend `tests/contract/test_data_dictionaries.py` so every dataset written by scripts 16–22 has a schema in `docs/data-dictionary/` (SC-004)
- [X] T048 Run `uv run ruff check . && uv run ruff format --check .` and `uv run pytest`; fix failures
- [X] T049 Run scripts 16–19 on the real data (`data/raw/agent_skills_release.db`) and check against quickstart.md scenarios 2–3 (14 repositories, 4 eligible; 7 rows per cloned repository)
- [X] T050 Run scripts 20–22 with `--extractor omniccg` on the 4 eligible repositories; verify `omniccg_match = true` on all rows of `pq/genealogy_runs.csv`, inspect `adoption_summary.json` and the figures (quickstart scenario 4), and record any repository failures with their reasons

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none
- **Foundational (Phase 2)**: after Setup; blocks all stories
- **US1 (Phase 3)**: after Foundational
- **US2 (Phase 4)**: after US1 (needs `pq/repositories.csv`)
- **US3 (Phase 5)**: after US2 (needs clones and adoption for the `period` column)
- **US4 (Phase 6)**: after US3 (needs `quarterly_metrics.csv`)
- **US5 (Phase 7)**: after US4 (extends script 22)
- **Polish (Phase 8)**: after the desired stories

The stories form a pipeline (each script reads the previous one's output, Constitution XI), but
each story's tests use fixture inputs and run independently of the earlier scripts.

### Within Each Story

- Tests first; they must fail before implementation
- Library module before its script
- Schema tasks [P] can run alongside the script once columns are fixed

### Parallel Opportunities

- Setup: T002, T004 in parallel (T003 after T002)
- Foundational: T005, T007, T008 in parallel; then T006, T009, T010 → T011, T012 → T013
- US1: T014, T015 in parallel; T018 alongside T017
- US2: T019, T020 in parallel; T025 alongside T022–T024
- US3: T026, T027, T028, T029 in parallel; T032 and T034 in parallel after T030; T036 alongside
- US4: T040 alongside T038–T039
- US5: T045 alongside T042–T044; T046, T047 in parallel in Polish

### Parallel Example: User Story 3

```text
Task: "T026 Unit tests for select_quarterly_versions in tests/unit/test_quarters.py"
Task: "T027 Unit tests for the OmniCCG parsers in tests/unit/test_omniccg_parser.py"
Task: "T028 Unit tests for clone metrics in tests/unit/test_clone_metrics.py"
Task: "T029 Integration test with the stub in tests/integration/test_primary_quarterly.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 + Phase 2
2. Phase 3 (US1): run script 16 on real data and confirm 14 repositories / 4 eligible
3. Stop and validate before cloning

### Incremental Delivery

1. US1 → repository list
2. US2 → clones + adoption dates (first look at whether adoption falls inside 2025–2026)
3. US3 with the stub → full pipeline shape; then switch to `--extractor omniccg`
4. US4 → the before/after answer
5. US5 → dataset and figures for the paper

---

## Notes

- [P] = different files, no dependencies on incomplete tasks
- OmniCCG is referenced only in `src/dupskills/genealogy/omniccg.py` (001 FR-018)
- Commit after each task or logical group
