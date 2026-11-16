# Feature Specification: Duplication-Related Agent Skills and Clone Genealogy

**Feature Branch**: `001-duplication-skills-genealogy`

**Created**: 2026-10-29

**Status**: Draft

**Input**: User description: "Build a reproducible Python research pipeline to conduct an exploratory empirical study about agent skills related to code duplication. RQ1: Are there software-development skills in the GitSkills dataset that explicitly address code duplication or the removal/reduction of duplicated code? RQ2: What is the impact of adopting code-duplication-related skills on the genealogy of code clones in the repositories associated with those skills?" (full workflow of 15 steps provided by the user; summarized in the requirements below)

## Clarifications

### Session 2026-10-29

- Q: What counts as a skill that "explicitly addresses code duplication"? → A: Three-level label:
  primary (duplication is the skill's main purpose), secondary (explicit duplication instruction
  among other topics, e.g., a DRY item in general guidelines), not relevant.
- Q: Which languages / clone detector for genealogy extraction? → A (revised after the candidate
  count showed only 3 eligible Java repositories): the languages supported by NiCad — C (`.c`),
  C# (`.cs`), Java (`.java`), Python (`.py`), PHP (`.php`), and Ruby (`.rb`) — all using NiCad
  as the single clone detector.
- Q: How are before/after windows defined? → A: Symmetric windows of a fixed number of days before
  and after adoption (default 90, configurable).
- Q: Can genealogies be built up to the present instead of the dataset snapshot (July 2026)? →
  A: Yes, from cloned repositories, but up to a fixed cut-off `analysis_end` =
  2026-10-29T23:59:59Z (not "today"); later commits are ignored, and each repository's anchor
  commit (HEAD at clone time and last commit ≤ cut-off) is recorded.
- Q: Which commits should OmniCCG analyze in each repository to build the genealogy? → A: Only
  merge commits on the default branch within the window (OmniCCG "Merge Commits" mode).
  Revised after reading the OmniCCG source: follow OmniCCG's selection as is (all merges reachable
  from the default branch, OmniCCG's order); commit-to-interval assignment is by committer date.
- Q: How are C and PHP handled, given OmniCCG supports only Java, Python, C#, and Ruby? → A: The
  authors will extend OmniCCG to C and PHP; until then those repositories stay pending.
- Q: What criterion defines a repository's language for genealogy eligibility? → A: The
  repository's primary language as reported by GitHub (`repos.language` in GitSkills).
- Q: Which repositories should be excluded from RQ2 even when they hold a validated skill and have
  a supported language? → A: Exclude forks, repositories with fewer than 2 merge commits in each
  window (before and after), and repositories with fewer than 100 stars (revised from 1,000).
- Q: Should commits flagged by the heuristic as duplication-related also be manually validated?
  → A: Yes, all flagged commits, using the same workflow as RQ1 (two independent reviewers: a
  human author and an AI agent; the human's label is final on disagreement).
- Q: Who validates the candidates? (revised 2026-10-29, replacing the three-reviewer design) →
  A: Two reviewers: a **human** author and an **agent** (an AI coding agent, Claude, identified
  by its model id). Both label independently; on disagreement the human's label is final. No
  third reviewer.
- Q: Which GitSkills records should the RQ1 heuristic scan? → A: Only files named exactly
  `SKILL.md` with valid front matter (`frontmatter_valid = 1`).

## User Scenarios & Testing *(mandatory)*

The primary users are the researchers conducting the study (and, later, replicators of the
replication package). Each story corresponds to a stage of the research workflow and produces a
persisted dataset that the next story consumes.

### User Story 1 - Identify candidate duplication-related skills (Priority: P1)

A researcher runs a keyword/pattern heuristic over the GitSkills dataset and obtains every skill
whose text matches duplication-related concepts (code duplication, duplicated/duplicate code, code
clones, removing/reducing duplication, refactoring duplicated or repeated code, DRY). Each
candidate keeps its identifier, content, repository, matched terms, and the reason it was selected.

**Why this priority**: It is the entry point of the study and the basis for RQ1; nothing else can
run without the candidate set.

**Independent Test**: Run the stage on the dataset and verify that the candidate dataset exists,
that every row lists at least one matched term, and that a fixed set of known positive and negative
example skills is classified as expected.

**Acceptance Scenarios**:

1. **Given** the GitSkills dataset, **When** the heuristic stage runs, **Then** a candidate
   dataset is produced containing skill identifier, repository, skill content, matched terms,
   matched fields, and selection reason for every match.
2. **Given** a skill that only mentions "duplicate rows" in a data-cleaning context, **When** the
   heuristic matches it, **Then** it is kept as a candidate (not silently discarded) and its
   selection reason shows which term matched, so manual validation can reject it.
3. **Given** the same dataset and heuristic version, **When** the stage is re-run, **Then** the
   candidate dataset is identical.

---

### User Story 2 - Manually validate candidates with a human and an agent reviewer (Priority: P1)

A researcher generates a validation dataset (the full candidate set or a reproducible sample),
two reviewers — a human author and an AI agent — label each item independently, and the
pipeline consolidates the final decision per item; on disagreement the human's label is final.

**Why this priority**: RQ1 is answered by validated skills, and RQ2 depends on the validated set.

**Independent Test**: Provide reviewer files with known agreements and disagreements and verify
the consolidated output, the human-decision rule for disagreements, and the agreement statistic.

**Acceptance Scenarios**:

1. **Given** a candidate set larger than the configured validation threshold, **When** the
   validation dataset is generated, **Then** a random sample of the configured size is drawn with
   a recorded seed, and re-running with the same seed yields the same sample.
2. **Given** human and agent decisions, **When** they agree, **Then** the final decision
   equals their decision and is marked "agreement".
3. **Given** the human and the agent disagree, **When** consolidation runs, **Then** the final
   decision is the human's label, marked "human decision", and the item is listed in a
   disagreements report with both labels and comments.
4. **Given** the two reviewer files, **When** consolidation runs, **Then** each reviewer's
   decisions remain unchanged in their own files and inter-rater agreement is reported.

---

### User Story 3 - Prepare repositories and determine skill adoption (Priority: P2)

A researcher obtains the repositories that contain validated duplication-related skills, clones or
updates them locally, and determines when each relevant skill was introduced in each repository.

**Why this priority**: Required for every RQ2 analysis, but only after RQ1 validation.

**Independent Test**: Run the stage for a small list of repositories with known skill histories
and verify the adoption commit, timestamp with timezone, and recovery status per repository.

**Acceptance Scenarios**:

1. **Given** the validated skills, **When** the repository stage runs, **Then** a repository
   list is produced with repository URL, related skill identifiers, and inclusion reason.
2. **Given** a repository already cloned, **When** the stage re-runs, **Then** it is updated
   rather than cloned again, and the commit at which analysis is anchored is recorded.
3. **Given** a skill file whose introduction is in Git history, **When** adoption is computed,
   **Then** the adoption commit SHA, date, time, and timezone are recorded.
4. **Given** a repository that cannot be cloned (deleted, private, renamed), **When** the stage
   runs, **Then** the failure and its reason are recorded and other repositories are unaffected.

---

### User Story 4 - Extract clone genealogies through an isolated OmniCCG adapter (Priority: P2)

A researcher runs clone genealogy extraction on each selected repository over the 2025–2026
history and obtains genealogy observations with full commit traceability.

**Why this priority**: Genealogies are the main evidence for RQ2.

**Independent Test**: Replace the genealogy tool with a stub that returns a known genealogy and
verify that the pipeline produces the expected observations; later, swap in the real tool without
changing other stages.

**Acceptance Scenarios**:

1. **Given** a cloned repository, **When** genealogy extraction runs, **Then** each observation
   records repository, genealogy identifier, clone identifier, commit SHA, commit date, time,
   timezone, change pattern, evolution pattern, and the files involved.
2. **Given** the stub extractor is configured, **When** the pipeline is built, **Then** all
   other stages remain runnable, and the genealogy stage is isolated behind a single adapter.
3. **Given** extraction is interrupted mid-repository, **When** it is restarted, **Then** finished
   repositories are skipped and the interrupted one is resumed or redone.

---

### User Story 5 - Mine and classify duplication-related commits (Priority: P3)

A researcher mines commit messages from the selected repositories over 2025–2026 and flags commits
whose messages indicate duplication-related activity (removing duplication, deduplicating code,
extracting shared code, removing clones).

**Why this priority**: Provides supporting evidence for interpreting genealogy changes.

**Independent Test**: Run on a repository with known commit messages and verify which commits are
flagged and which terms matched.

**Acceptance Scenarios**:

1. **Given** the selected repositories, **When** commit mining runs, **Then** every commit in the
   window is recorded with SHA, author timestamp with timezone, message, and changed files.
2. **Given** the commit messages, **When** classification runs, **Then** each flagged commit lists
   its matched terms, and the heuristic result is stored separately from any manual validation.

---

### User Story 6 - Link duplication commits to genealogy changes (Priority: P3)

A researcher links duplication-related commits to genealogy events (clone disappearance or
modification) that occur in the same analyzed interval, recording these as evidence of possible
intentional clone removal or refactoring.

**Why this priority**: Adds interpretive evidence for RQ2 without claiming causality.

**Independent Test**: With a synthetic genealogy and commit list, verify that only commits falling
inside the interval of a genealogy event are linked and that the link type is labeled as
temporal co-occurrence.

**Acceptance Scenarios**:

1. **Given** a clone that disappears or changes between two analyzed commits, **When** a
   duplication-related commit lies inside that interval, **Then** a link is recorded with both
   commit identifiers, the interval bounds, and the label "temporal co-occurrence (not causal)".
2. **Given** a duplication-related commit with no genealogy event in its interval, **When**
   linking runs, **Then** it is still kept in the output as unlinked.

---

### User Story 7 - Compare genealogies before and after adoption and produce final datasets (Priority: P2)

A researcher obtains datasets that describe clone genealogy metrics for each repository in the
period before and after skill adoption, plus final RQ1 and RQ2 datasets with documented columns.

**Why this priority**: Directly answers RQ2 and produces the paper's artifacts.

**Independent Test**: With synthetic genealogy observations and a known adoption timestamp,
verify that each observation is assigned to the correct period and that period metrics are
computed as expected.

**Acceptance Scenarios**:

1. **Given** genealogy observations and an adoption timestamp, **When** the comparison stage runs,
   **Then** every observation is labeled "before" or "after" using the explicit boundary, and the
   boundary is stored with the result.
2. **Given** a repository whose adoption cannot be recovered or has no history before adoption
   within the window, **When** comparison runs, **Then** it is kept and flagged with the reason,
   not dropped.
3. **Given** all stages completed, **When** final datasets are generated, **Then** an RQ1 dataset
   and an RQ2 dataset exist, each with a data dictionary describing every column.

---

### Edge Cases

- A skill matches the heuristic only in its name or description, not in its body.
- A matched term appears in a non-code sense (data deduplication, duplicate detection of records,
  duplicate network requests).
- The same validated skill content exists as byte-identical copies in many repositories.
- The skill file was moved, renamed, or deleted after adoption; or deleted and re-added.
- The skill was introduced before 2025, or after the end of the analysis window.
- The skill found in the July 2026 snapshot was removed or changed between the snapshot and
  `analysis_end`; the removal/change commit is recorded, and the repository is kept.
- A repository has no commits in 2025–2026, or very few commits before/after adoption.
- A repository has fewer than two merge commits in a period (e.g., it is developed by direct
  pushes), so no genealogy interval exists there; it is excluded from RQ2 analyses (FR-017a) but
  kept in the study repository list with reason "insufficient merge commits" and the per-period
  count.
- A repository was deleted, made private, renamed, or had its history rewritten since collection.
- A repository is too large to clone or to analyze in reasonable time.
- The repository's main language is not supported by the clone detector.
- The genealogy tool fails on a specific commit or repository.
- Commit timestamps differ between author and committer, or carry unusual timezones.
- A commit message matches duplication terms but refers to data or tests rather than code
  duplication.

## Requirements *(mandatory)*

### Functional Requirements

**Dataset loading and heuristic (RQ1)**

- **FR-001**: The pipeline MUST read the GitSkills dataset without modifying it.
- **FR-002**: The pipeline MUST apply a versioned, documented heuristic (terms, patterns, and
  matched fields) covering: code duplication, duplicated code, duplicate code, code clones,
  removing duplication, reducing duplication, refactoring duplicated/repeated code, and DRY
  (Don't Repeat Yourself) recommendations.
- **FR-003**: The study population is the set of distinct skill contents whose representative
  file is named exactly `SKILL.md` (case-sensitive) and has valid front matter. Records outside
  this population (other case variants, invalid front matter) MUST be counted per exclusion reason
  and reported, not scanned. The heuristic MUST be applied to the skill name, description, and
  body of each content in the population, and record which field(s) matched. Copies inherit the
  result only when they are also named exactly `SKILL.md`.
- **FR-004**: For each candidate, the pipeline MUST preserve: skill identifier (repository +
  path), content hash, skill content, repository, matched terms, matched fields, and a
  human-readable selection reason.
- **FR-005**: The pipeline MUST report counts at each step (skills scanned, candidates, copies)
  and MUST NOT silently discard any matched skill.

**Manual validation (RQ1)**

- **FR-006**: The pipeline MUST generate a validation dataset containing the information a
  reviewer needs (identifier, repository link, name, description, content, matched terms).
- **FR-007**: When the candidate count exceeds a configurable threshold, the pipeline MUST draw a
  reproducible random sample, stratified by heuristic match strength (strong/weak) with
  proportional allocation (recorded seed and sample size); otherwise the full population is
  validated. The sampling parameters MUST be stored with the validation dataset.
- **FR-008**: Validation MUST be performed by two reviewers: a **human** author and an
  **agent** (an AI coding agent). Each reviewer's decisions MUST be stored independently, one file per
  reviewer (the file identifies the reviewer), with decision and optional comment; the agent's
  model id MUST be recorded with the consolidated results. Neither reviewer may see the other's decisions before finishing their own sheet.
- **FR-009**: The pipeline MUST identify disagreements between the human and the agent, report
  them with both labels and comments, and consolidate a final decision with its origin
  (agreement, or human decision — on disagreement the human's label is final).
- **FR-010**: The pipeline MUST report inter-rater agreement between the human and the agent.
- **FR-011**: Reviewers MUST label each item with one of three levels: **primary** (code
  duplication — detecting, avoiding, removing, or refactoring duplicated code — is the skill's
  main purpose), **secondary** (the skill contains an explicit instruction about code duplication,
  e.g., a DRY recommendation, among other topics), or **not relevant** (no explicit instruction
  about code duplication, or the term refers to non-code duplication such as data records). An
  explicit instruction to reuse existing code instead of writing new or similar code counts as
  avoiding code duplication (clarified 2026-10-29).
  Primary and secondary skills are both positive for RQ2 and MUST remain distinguishable in all
  downstream datasets.

**Repositories and adoption (RQ2)**

- **FR-012**: The pipeline MUST derive the list of repositories that contain a validated positive
  skill, including repositories holding byte-identical copies of that skill, and record for each
  whether it holds the representative or a copy.
- **FR-013**: The pipeline MUST clone repositories that are not present locally and update those
  that are. For each repository it MUST record the HEAD commit SHA and fetch timestamp at clone or
  update time, and the anchor commit: the last commit on the default branch dated at or before
  `analysis_end`. All analyses of that repository MUST use the anchor commit as their end point.
- **FR-014**: The pipeline MUST determine, from Git history, the commit that introduced each
  relevant skill file in each repository (adoption commit), recording SHA, date, time, and
  timezone; when the file was renamed, the original introduction MUST be followed.
- **FR-015**: When adoption cannot be recovered, the pipeline MUST record the repository with a
  status and reason instead of dropping it.
- **FR-016**: Repository analyses MUST be limited to commits dated from `analysis_start` =
  2025-01-01T00:00:00Z (inclusive) to a fixed cut-off `analysis_end` = 2026-10-29T23:59:59Z
  (inclusive). Both bounds are explicit configuration values recorded with every output; the
  cut-off MUST NOT be derived from the current date at run time. Commits after `analysis_end`
  MUST be ignored even if the local clone contains them.
- **FR-017**: Genealogy extraction MUST be limited to repositories whose primary language
  reported by GitHub (the `language` attribute of the repository in GitSkills) is in a
  configurable list of supported languages: the languages supported by NiCad — C (`.c`), C#
  (`.cs`), Java (`.java`), Python (`.py`), PHP (`.php`), and Ruby (`.rb`). NiCad is the single
  clone detector for all languages, run with the language setting matching the repository's
  primary language and analyzing only files with that language's extension, through OmniCCG's
  built-in NiCad integration. OmniCCG currently supports Java, Python, C#, and Ruby; C and PHP
  depend on an OmniCCG extension by the authors, and until it exists those repositories MUST be
  kept with status `pending_language_support`. The language list
  and detector configuration MUST be configuration of the genealogy adapter, so languages can be
  added or changed without changing other stages. Each genealogy observation MUST record the
  detector, its configuration, and the analyzed language. Repositories
  with other languages MUST be kept in the study repository list with status "excluded:
  unsupported language" and their primary language recorded; repositories with no primary
  language recorded are excluded with reason "unknown language".
- **FR-017a**: Repositories with a supported language MUST additionally be excluded from RQ2
  analyses when they are forks (`is_fork`), have fewer than 100 stars (`stars` in GitSkills), or
  have fewer than 2 merge commits inside either the before or the after window. Thresholds MUST be
  configurable and recorded. Excluded repositories MUST remain in the study repository list with
  every exclusion reason that applies, and the number of repositories remaining after each filter
  MUST be reported per language.
- **FR-017b**: Because clone characteristics differ across languages, RQ2 results MUST be reported
  per language as well as overall; comparisons are made within each repository (before vs.
  after), and differences in absolute clone metrics across languages MUST NOT be interpreted as
  effects of skill adoption.

**Clone genealogy (RQ2)**

- **FR-018**: Clone genealogy extraction MUST be performed through a single isolated adapter so
  that the genealogy tool can be swapped (stub ↔ OmniCCG) through configuration without changes
  to other stages.
- **FR-019**: Each genealogy observation MUST preserve: repository, genealogy identifier, clone
  identifier, commit SHA, commit date, commit time, timezone, change pattern, evolution pattern
  (or state, e.g., alive/dead), and relevant files with line ranges when available.
- **FR-020**: Genealogy extraction MUST analyze only merge commits inside the before and after
  windows of each repository (FR-025), themselves inside the analysis window,
  selected as OmniCCG's "Merge Commits" mode does: every merge commit reachable from the anchor
  commit of the default branch (including merges inside merged branches), ordered as OmniCCG
  orders them (oldest first). The pipeline MUST compute the same list as OmniCCG and verify that
  the versions OmniCCG reports match it. The number of analyzed versions per repository and per
  period (before/after) MUST be recorded. Extraction settings (starting commit, commit selection mode, detector
  and its configuration) MUST be recorded with the results.

**Commit mining and linking (RQ2)**

- **FR-021**: The pipeline MUST mine all commits of the selected repositories within the analysis
  window, recording SHA, author and committer timestamps with timezone, message, and changed files.
- **FR-022**: The pipeline MUST flag commits whose messages indicate duplication-related activity
  using a versioned heuristic, recording matched terms; heuristic flags MUST be stored separately
  from manual decisions. Commit mining covers all commits (not only merges), and each commit MUST
  record the analyzed merge commit whose interval contains it.
- **FR-022a**: Every flagged commit MUST be manually validated with the same workflow as skills
  (FR-008 to FR-010): two independent reviewers (human and agent), the human's label as final on
  disagreement, a consolidated final decision with its origin, and inter-rater agreement. Commit decisions are binary
  (duplication-related / not duplication-related) with an optional comment. The heuristic's
  precision MUST be reported from these decisions.
- **FR-023**: The pipeline MUST link each validated duplication-related commit (final decision
  positive) to genealogy events (clone disappearance,
  modification, or lineage split) whose interval contains that commit. An interval is the time
  range (committer date of the previous analyzed merge, committer date of the current analyzed
  merge]; a commit belongs to the interval containing its committer date. Each link MUST record
  the interval bounds, the number of commits in the interval, and whether the commit is an
  ancestor of the interval's closing merge (i.e., was actually integrated by it), and be labeled
  as temporal co-occurrence, never as causal.
- **FR-024**: Validated commits without a linked genealogy event, and flagged commits rejected by
  validation, MUST remain in the output with their status.

**Before/after comparison and outputs (RQ2)**

- **FR-025**: The pipeline MUST assign every genealogy observation to a "before" or "after"
  period relative to the adoption commit's committer timestamp of the relevant skill in that
  repository, using
  symmetric windows of a fixed number of days on each side (default 90 days, configurable):
  "before" is [adoption − N days, adoption) and "after" is [adoption, adoption + N days].
  Merge commits outside both windows are listed in the analyzed-versions dataset with period
  "outside_window" but are not passed to genealogy extraction. Window bounds MUST
  also respect the analysis window (FR-016). A repository whose history does not cover the full
  window on either side MUST be flagged "incomplete window" with the covered days per side, not
  dropped. If a repository adopts several relevant skills, the earliest adoption is the boundary,
  and the other adoptions are recorded.
- **FR-026**: For each repository and period, the pipeline MUST compute genealogy metrics at least
  including: number of genealogies, clone density, counts of each change pattern and each
  evolution pattern, number of clone deaths, and number of duplication-related commits.
- **FR-027**: The pipeline MUST produce a final RQ1 dataset (candidates, validation decisions,
  final labels) and a final RQ2 dataset (per-repository before/after metrics, genealogy-commit
  links), each with a data dictionary describing every column.
- **FR-028**: Raw, intermediate, and processed data MUST be stored in separate locations; raw
  data MUST never be modified by later stages.
- **FR-029**: Every stage MUST support resuming after interruption and MUST isolate failures per
  repository.
- **FR-030**: Every stage MUST record provenance (stage, version, parameters, inputs, run time)
  alongside its outputs, and the reproduction steps for each stage MUST be documented.

### Key Entities

- **Skill**: A `SKILL.md` file occurrence in a repository; identified by repository and path; has
  a content hash, name, description, and content. Copies share the content hash.
- **Candidate Skill**: A distinct skill content matched by the heuristic; has matched terms,
  matched fields, selection reason, and heuristic version.
- **Validation Item**: A candidate selected for review (full set or sample); has sampling
  metadata.
- **Reviewer Decision**: One reviewer's (human or agent) label for one validation item; has
  decision and comment; the reviewer is identified by the file.
- **Final Decision**: Consolidated label per validation item (primary / secondary / not relevant);
  has origin (agreement/human decision).
- **Study Repository**: A repository holding a validated skill (representative or copy); has URL,
  language, clone status, anchor commit, and exclusion status/reason.
- **Adoption Event**: The commit introducing a relevant skill in a study repository; has SHA,
  timestamp with timezone, and recovery status.
- **Genealogy Observation**: The state of one clone of one genealogy at one analyzed commit; has
  patterns, files, commit SHA, and timestamp with timezone.
- **Commit Record**: A mined commit with message, timestamps, changed files, and duplication flag
  with matched terms; flagged commits have reviewer decisions and a final decision (same structure
  as skill validation).
- **Commit–Genealogy Link**: A temporal co-occurrence between a flagged commit and a genealogy
  event; has interval bounds and link label.
- **Period Metrics**: Genealogy metrics per repository and period (before/after) with the
  boundary used.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Re-running any stage with the same inputs and parameters produces identical outputs
  (100% of rows and values), except for run timestamps.
- **SC-002**: 100% of skills matched by the heuristic appear in the candidate dataset or in an
  exclusion log with a reason; the per-step counts reconcile exactly.
- **SC-003**: 100% of rows in the final RQ2 datasets can be traced to a repository and commit SHA.
- **SC-004**: 100% of columns in the final datasets are described in a data dictionary.
- **SC-005**: An interruption at any point loses at most the work on the unit (skill batch or
  repository) in progress; restarting completes the stage without redoing finished units.
- **SC-006**: A failure in one repository leaves the results of all other repositories intact,
  and the failure is listed with its reason.
- **SC-007**: For both skills and commits, every item has both a human and an agent decision
  before final datasets are produced; every disagreement is listed and resolved by the human's
  label, and inter-rater agreement (human vs. agent) is reported.
- **SC-008**: A replicator following the documentation can reproduce each stage without help from
  the authors.
- **SC-009**: Swapping the genealogy tool stub for the real tool requires changes only in the
  adapter.

## Assumptions

- The GitSkills SQLite release (July 2026 snapshot) is the sole source of skills and repositories;
  it is read-only.
- The heuristic runs on distinct skill contents (deduplication representatives), since copies are
  byte-identical; results are propagated to copies via the content hash (see FR-003).
- Only the `SKILL.md` file (name, description, body) is searched; bundled files (scripts,
  references) are out of scope for the heuristic.
- Matching is case-insensitive and in English; non-English skills are out of scope for the
  heuristic but are counted.
- Default validation threshold and sample size follow a statistically representative sample
  (95% confidence, ±5% margin) over the candidate population; both are configurable.
- Reviewer decisions use the three-level label of FR-011 with an optional comment; agreement is
  computed on the three levels.
- The agent reviewer is an AI coding agent (Claude) working in this repository; its labels are
  recorded with the model id so the validation can be audited and re-run. Because the agent also
  helped build the heuristic, the human keeps final authority and the human–agent agreement is
  reported as a threat to validity.
- The agent reviewer is an AI coding agent (Claude) working in this repository; its labels are
  recorded with the model id so the validation can be audited and re-run. Because the agent also
  helped build the heuristic, the human keeps final authority and the human–agent agreement is
  reported as a threat to validity.
- The agent reviewer is an AI coding agent (Claude) working in this repository; its labels are
  recorded with the model id so the validation can be audited and re-run. Because the agent also
  helped build the heuristic, the human keeps final authority and the human–agent agreement is
  reported as a threat to validity.
- Adoption is the first commit that adds the skill file at its path (following renames); if the
  skill's content became duplication-related only in a later commit, that later date is also
  recorded when recoverable.
- Temporal analyses (anchor, intervals, before/after periods) use the committer date, which is
  when a commit entered the branch and what OmniCCG and `git --before` use; the author date is
  preserved for every commit.
- The GitSkills dataset does not store commit SHAs; SHAs are recovered from the cloned
  repositories.
- Public repositories only; repositories unavailable at mining time are recorded and excluded.
- OmniCCG will be provided later; until then a stub honoring the adapter contract is used.
- Only source files of the repository's primary language are analyzed; code in other languages
  of a multi-language repository is out of scope. OmniCCG also skips files whose name contains
  "test", so genealogies cover production code.
- Exploratory count (2026-10-29, before validation and merge filters): with ≥ 100 stars and no
  forks, candidate repositories number 360: Python 297, C# 27, Java 12, PHP 9, Ruby 9, C 6.
- The study is exploratory: RQ2 results are descriptive comparisons; no causal claims are made.
