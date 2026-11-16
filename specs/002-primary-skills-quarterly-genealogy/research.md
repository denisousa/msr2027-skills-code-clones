# Research: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

Decisions taken for this feature. Decisions inherited unchanged from feature 001 are referenced
as `001/Rn` (see `specs/001-duplication-skills-genealogy/research.md`).

## Q1. Reuse of feature 001

- **Decision**: Reuse 001's finished stages (scripts 1–4: population, candidates, validation,
  `data/processed/skill_decisions.csv`) and its shared modules (`config`, `io`, `timeutil`,
  `cli`, `schemas`, `gitskills`). The modules that 001 planned but has not built yet
  (repository cloning, adoption detection, genealogy adapter) are built here as **shared
  modules** (`dupskills.repos`, `dupskills.genealogy`) following 001's contracts, so 001's later
  scripts (5–15) can import them unchanged.
- **Rationale**: Avoids two implementations of cloning/adoption/OmniCCG; 001's adapter contract
  already isolates the extractor (001/R10).
- **Alternatives**: A separate package for 002 (duplicates code); waiting for 001's US3/US4
  (blocks this feature on unrelated stages: commit mining, merge windows).

## Q2. Script numbering

- **Decision**: The feature's scripts are numbered `16_` to `22_`, after 001's reserved range
  (`5_`–`15_`). They read only `data/processed/skill_decisions.csv`, `data/interim/population.csv`
  (scripts 1–4), the GitSkills database, and their own lower-numbered outputs.
- **Rationale**: Constitution XI: scripts are prefixed by execution order and read only inputs
  from lower-numbered scripts. Numbers 5–15 are already assigned in 001's tasks.
- **Alternatives**: A sub-folder with its own `1_..` sequence (breaks the single global order);
  reusing 5–15 (conflicts with 001's planned scripts).

## Q3. Repository selection and eligibility

- **Decision**: Primary repositories = repositories of every population row with
  `filename == "SKILL.md"` whose `content_sha` has `final_decision == "primary"`. Metadata
  (`language`, `stars`, `is_fork`) comes from the GitSkills `repos` table (read-only, 001/R2).
  Eligible = language in `repositories.languages` and supported by the installed OmniCCG
  (`omniccg --help` choices: `java`, `py`, `cs`, `rb`), not a fork, clone succeeded. No star or
  merge-count filter (spec clarification 2026-11-16).
- **Current result** (2026-11-16): 14 repositories; eligible candidates: 4 (Python):
  `Matheusrlr/payment-orchestrator`, `marcius-llmus/skills`, `samlaggz/hermes-agent-sam`,
  `wesuuu/runbook`. Excluded: TypeScript 5, Go 1, Rust 1, JavaScript 1, no language 2
  (`unsupported_language`).
- **Risk**: Skill-collection repositories (e.g., `marcius-llmus/skills`) may contain little
  Python production code; they are kept and reported with `total_loc` so readers can judge.

## Q4. Cloning and anchoring

- **Decision**: As 001/R6: clone into `data/raw/repos/<owner>__<name>` (shared with 001), fetch if
  present, never modify the working tree used by other stages. Anchor = last commit on the default
  branch with committer date ≤ `primary_quarterly.end` (2026-09-30T23:59:59Z). Clone failures are
  recorded per repository (`clone_failed`, reason).
- **Anchor vs OmniCCG end point**: the anchor is recorded for traceability and bounds adoption
  detection; OmniCCG itself starts from the clone's HEAD and is bounded by `until` (2026-09-30,
  UTC), so both stop at the same history. Commits after `end` are never analyzed.

## Q5. Adoption detection

- **Decision**: As 001/R7: `git log --diff-filter=A --follow --format=... -- <path>` on the default
  branch (first-parent history from the anchor) gives the commit that introduced each primary
  skill path; when the path was renamed, `--follow` reaches the original addition. A deletion
  (`--diff-filter=D`) after adoption is recorded as `removed_sha`/`removed_at`. Repository adoption
  = earliest introduction across its primary skills (FR-006). Timestamps: committer and author, ISO
  8601 with offset (001/R12); the boundary uses the committer date.
- **Edge**: Adoption after `primary_quarterly.end` or path absent from history → `adoption_unknown`
  or `adopted_after_window`, kept and flagged.

## Q6. Quarterly version selection

- **Decision**: Follow OmniCCG's own quarterly selection as is (OmniCCG commit `910ea80`,
  `git_ops.eligible_commits` + `filter_commits` + `periods.last_per_period`):
  `repo.iter_commits(HEAD, reverse=True, since="2025-01-01 00:00:00 +0000",
  until="2026-09-30 23:59:59 +0000")` — all commits reachable from the default branch, oldest
  first — each labeled with the calendar quarter of its committer date in UTC (`2025-Q1`…), keeping
  the last commit of each label. Quarters without commits are skipped by OmniCCG.
- **Pipeline replica**: `dupskills.quarters.select_quarterly_versions` runs the same GitPython call
  on the clone and produces the expected list; script 20 fails the repository if OmniCCG's
  `githistory.txt` / `version@hash` list differs (as 001/R8 does for merges).
- **Status per quarter** (7 rows per repository): `analyzed`; `no_version` (quarter ends before the
  repository's first commit); `no_commits` (repository existed, no commit in the quarter: the code
  equals the previous analyzed version, so its metrics are carried forward with
  `carried_forward = true`).
- **Flag**: `entered_later` when the selected commit is not an ancestor of the default branch's
  first-parent commit at the quarter end (it came from a branch merged after the quarter). Kept,
  not corrected, to stay identical to OmniCCG.
- **Rationale**: Same policy as 001 (follow OmniCCG's selection unchanged); the tool already
  implements date-based periods, so no OmniCCG change or synthetic repository is needed.
- **Alternatives**: First-parent snapshot at each quarter end (more faithful to "state of the
  branch at quarter end", but differs from OmniCCG and would need an OmniCCG change); snapshot
  replay repository (rejected: loses real gaps).

## Q7. OmniCCG invocation

- **Decision**: One OmniCCG run per repository with config `local_path` = clone (OmniCCG copies
  it), `since: "2025-01-01"`, `until: "2026-09-30"` (dates are UTC; `until` includes the whole
  day), `period: "quarterly"`, `language`, `clone_detector: "nicad"`, `output_path`, `work_dir`.
  No `merge_commit`, `fixed_leaps`, or `from_a_specific_commit`. The OmniCCG git SHA
  (`git -C /home/denis/phd/OmniCCG rev-parse HEAD`) and `omniccg --version` are stored in
  provenance; the adapter checks `--period` exists in `omniccg --help` and fails with a clear
  message otherwise.
- **Note**: With `--since`, births in the first analyzed version are `Unknown` (code before it was
  never observed); clones present in 2025-Q1 are therefore pre-existing, not born. Gaps
  (`birth_gap`, `death_gap`) count the real commits between quarterly versions.

## Q8. Genealogy adapter

- **Decision**: 001's `GenealogyExtractor` contract with `GenealogyRequest.selection` ∈ {`merge`,
  `period`} and, for `period`, `since`, `until`, `period = "quarterly"`. The adapter does not
  choose versions; it passes the options and checks OmniCCG's versions against
  `request.versions` (the pipeline's replica). Rows use `version_sha` (001's `merge_sha` kept as an
  alias) plus `quarter`. Stub and OmniCCG implementations as in 001/R10.

## Q9. Clone-count metrics per version

- **Decision**: From the genealogy observations of each analyzed version:
  - `n_clone_classes`: clone classes present (alive lineages) in the version.
  - `n_fragments`: clone fragments (sources) in those classes.
  - `cloned_loc`: lines covered by at least one fragment (union of line ranges per file).
  - `total_loc`: physical lines of the language's files at the SHA, applying OmniCCG's file
    filter (extension `.py`, name without `test`), read with `git ls-tree`/`git cat-file`.
  - `clone_ratio = cloned_loc / total_loc`; `clone_density` from `ccg_metrics.xml` kept for
    cross-checking.
  - `genealogies_born`, `genealogies_dead` since the previous analyzed version.
- **Rationale**: FR-013; raw counts are biased by code growth, so the ratio is the primary
  normalized measure.

## Q10. Before/after comparison and statistics

- **Decision**: Label each quarterly version `before` if its committer timestamp < adoption
  committer timestamp, else `after` (FR-014). Per repository and period: mean, median, first,
  last of each metric; `delta_median = median_after − median_before`; direction `decreased` /
  `increased` / `unchanged` (exact equality) for `n_clone_classes`, `n_fragments`, and
  `clone_ratio`. Also `delta_adjacent` = first after − last before (the change around adoption).
  Cross-repository: counts per direction; if ≥ 5 comparable repositories, Wilcoxon signed-rank
  (`scipy.stats.wilcoxon`, two-sided, on median before vs after) with matched-pairs rank-biserial
  effect size; otherwise `test_status = not_run_insufficient_n` with n. Results per language.
- **Expected**: With 4 Python repositories the test is not run; results are case evidence.
- **Alternatives**: Interrupted time series / segmented regression (needs more points and
  repositories); mean instead of median (sensitive to outliers with ≤ 7 points).

## Q11. Figures

- **Decision**: `matplotlib` (new dependency) line chart per repository: x = quarter, y =
  `n_clone_classes` and `clone_ratio` (two panels), vertical line at the adoption timestamp;
  saved as PDF and PNG under `data/processed/primary_quarterly/figures/`. Fixed style and no
  timestamps in the files' metadata, so re-runs are byte-stable.

## Q12. Configuration

- **Decision**: New config section `primary_quarterly` (`start: 2025-01-01T00:00:00Z`, `end:
  2026-09-30T23:59:59Z`, `period: quarterly`, `min_comparable_for_test: 5`). 001's `analysis` section is not changed.
