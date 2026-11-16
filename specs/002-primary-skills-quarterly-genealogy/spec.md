# Feature Specification: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

**Feature Branch**: `002-primary-skills-quarterly-genealogy`

**Created**: 2026-11-16

**Status**: Implemented as a separate experiment (`experiments/primary_quarterly/`), 2026-11-16

**Input**: User description: "Utilizando os projetos que possuem skill de duplicação de código do tipo primary, quero capturar todos esse repositórios e contruir uma genealogia de clones de código deles utilizando o OmniCCG. A ideia é montar as genealogias com com saltos trimestrais do ano de 2025 e 2026. Em seguida, faça uma análise para verificar se o número de clones diminuiu após a adeção da dataa de criação de skill primary."

**Relationship to feature 001**: This feature reuses the outputs of
`001-duplication-skills-genealogy` (final skill decisions, population and copies, repository
cloning, skill-adoption detection, and the isolated genealogy adapter). It adds a different
sampling design: one analyzed version per calendar quarter instead of merge commits inside
symmetric windows. It does not change feature 001's datasets.

## Clarifications

### Session 2026-11-16

- Q: Which repositories are in scope, given that only 4 of the 14 repositories with primary skills
  use a language supported by the clone detector (all Python) and none has ≥ 100 stars? → A: Only
  repositories with a supported language (currently the 4 Python ones), with no star or
  merge-commit filter; no extension to other languages and no secondary skills.
- Q: Which quarters are analyzed, given 2026-Q4 is still in progress? → A: The 7 complete
  quarters 2025-Q1 to 2026-Q3 (`analysis_end` = 2026-09-30T23:59:59Z).
- Q: How are the quarterly versions selected? → A: With the updated OmniCCG
  (`/home/denis/phd/OmniCCG`), `--since 2025-01-01 --until 2026-09-30 --period quarterly`: the
  last commit of each quarter, quarters without commits skipped; OmniCCG's selection is followed
  as is.

## User Scenarios & Testing *(mandatory)*

The users are the researchers conducting the study and, later, replicators of the replication
package.

### User Story 1 - Select the repositories that hold a primary duplication skill (Priority: P1)

A researcher obtains the list of every repository that contains at least one copy of a skill whose
final validated label is **primary** (code duplication is the skill's main purpose), together with
the skill(s), the repository's main language, and whether the repository is eligible for genealogy
extraction.

**Why this priority**: It defines the study subjects; nothing else can run without it.

**Independent Test**: With a small decisions file and population file containing known primary,
secondary, and not-relevant skills, verify that exactly the repositories holding primary copies
are listed, each with its eligibility status and reason.

**Acceptance Scenarios**:

1. **Given** the final skill decisions and the skill population, **When** the selection runs,
   **Then** every repository holding a copy (named exactly `SKILL.md`) of a primary skill appears
   once, listing all its primary skill identifiers.
2. **Given** a repository whose main language is not supported by the clone detector, **When**
   the selection runs, **Then** it is kept in the list with status "excluded" and the reason
   "unsupported language", and counts per reason are reported.
3. **Given** a repository that holds only secondary or not-relevant skills, **When** the
   selection runs, **Then** it does not appear in the list.

---

### User Story 2 - Determine when the primary skill was adopted (Priority: P1)

For each selected repository, the researcher obtains the adoption timestamp: the commit that first
introduced a primary skill file into the repository's default branch.

**Why this priority**: The before/after comparison depends on it.

**Independent Test**: With a repository with a known skill history (added, moved, deleted and
re-added), verify the adoption commit, timestamp with timezone, and the quarter it falls in.

**Acceptance Scenarios**:

1. **Given** a selected repository, **When** adoption is computed, **Then** the adoption commit
   SHA, date, time, timezone, and adoption quarter are recorded.
2. **Given** a repository with more than one primary skill, **When** adoption is computed,
   **Then** the earliest introduction is the repository's adoption, and each skill's own
   introduction is also recorded.
3. **Given** a repository whose adoption cannot be recovered, **When** adoption is computed,
   **Then** the repository is kept with status "adoption unknown" and the reason.

---

### User Story 3 - Build quarterly clone genealogies (Priority: P1)

For each eligible repository, the researcher runs clone genealogy extraction over one version per
quarter of 2025 and 2026 and obtains, for every analyzed version, the clones present and how each
genealogy evolved from the previous quarter.

**Why this priority**: The genealogies are the evidence for the analysis.

**Independent Test**: With the stub genealogy tool returning a known genealogy for a small
repository, verify that the expected quarterly versions are selected and that the observations
carry repository, quarter, and commit traceability.

**Acceptance Scenarios**:

1. **Given** an eligible repository, **When** version selection runs, **Then** for each quarter
   2025-Q1 to 2026-Q3 the analyzed version is the last commit made within that quarter (committer
   date, UTC) among the commits of the default branch history, as selected by OmniCCG's quarterly
   period, and the quarter, commit SHA, and commit timestamp are recorded.
2. **Given** a quarter before the repository's first commit, **When** version selection runs,
   **Then** the quarter is recorded as "no version" with its reason and is not analyzed.
3. **Given** a quarter without commits after the repository already existed, **When** the
   genealogy is built, **Then** the quarter is kept and marked "no commits"; its code equals the
   previous analyzed version, whose clone counts are carried forward and flagged as such, without
   counting it as clone evolution.
4. **Given** the selected quarterly versions, **When** genealogy extraction runs, **Then** each
   observation records repository, quarter, commit SHA, commit timestamp, genealogy identifier,
   clone identifier, change/evolution pattern, and files involved.
5. **Given** extraction is interrupted, **When** it is restarted, **Then** finished repositories
   are skipped and the interrupted one is resumed or redone.

---

### User Story 4 - Compare clone counts before and after adoption (Priority: P2)

The researcher obtains, for each repository, the clone-count time series by quarter, labeled
before or after adoption, and a summary indicating whether the number of clones decreased after
the primary skill was adopted, both per repository and across repositories.

**Why this priority**: It directly answers the question of the feature.

**Independent Test**: With synthetic quarterly clone counts and a known adoption timestamp, verify
the period labels, the per-period summaries, the direction of change, and the cross-repository
summary.

**Acceptance Scenarios**:

1. **Given** quarterly clone counts and an adoption timestamp, **When** the comparison runs,
   **Then** each quarterly version is labeled "before" (commit before adoption) or "after"
   (commit at or after adoption), and the adoption boundary is stored with the result.
2. **Given** a repository with at least one quarter before and one after adoption, **When** the
   comparison runs, **Then** it reports per period the clone counts (mean, median, first and last
   value) and the direction of change ("decreased", "increased", "unchanged"), both in absolute
   terms and normalized by code size.
3. **Given** a repository whose adoption precedes 2025 or whose versions all fall on one side of
   adoption, **When** the comparison runs, **Then** it is kept, flagged "no before period" or
   "no after period", and excluded from the before/after summary.
4. **Given** all repositories, **When** the summary runs, **Then** it reports how many
   repositories decreased, increased, or did not change, and, when at least 5 repositories are
   comparable, a paired non-parametric test with its effect size; otherwise only descriptive
   results are reported and the reason is stated.
5. **Given** the results, **When** they are published, **Then** they are worded as descriptive
   associations, never as causal effects of the skill.

---

### User Story 5 - Produce the final dataset and figures (Priority: P3)

The researcher obtains a final dataset (one row per repository and quarter) and a per-repository
chart of clone counts by quarter with the adoption quarter marked.

**Why this priority**: Needed for the paper, but only after the analysis is done.

**Independent Test**: Verify that every column of the final dataset is described in the data
dictionary and that every row traces back to a repository and commit SHA.

**Acceptance Scenarios**:

1. **Given** the comparison results, **When** the final stage runs, **Then** a dataset with one
   row per repository and quarter is produced with a data dictionary for every column.
2. **Given** the dataset, **When** figures are generated, **Then** each eligible repository has a
   time series of clone counts by quarter with the adoption quarter marked.

---

### Edge Cases

- The same primary skill content is copied into several repositories; each repository is
  analyzed separately.
- A repository holds several primary skills adopted at different dates.
- The primary skill was adopted before 2025-01-01 (no before period in the window) or after the
  last analyzed quarter (no after period).
- The skill was removed after adoption, or removed and re-added; the removal is recorded and the
  repository is kept, with adoption still the first introduction.
- The repository was created during the window, so early quarters have no version.
- The repository has no commits for several quarters (OmniCCG skips them; metrics carried
  forward).
- The last commit of a quarter comes from a branch merged later (it is reachable from the default
  branch but entered it after the quarter); OmniCCG's selection is kept as is and the case is
  flagged.
- The repository was deleted, made private, renamed, or had its history rewritten.
- The repository's main language is not supported by the clone detector, or is missing.
- The genealogy tool fails on a specific version; the failure is recorded per version and the
  repository's remaining quarters are kept.
- Code size grows or shrinks sharply between quarters, so raw clone counts are misleading
  without normalization.
- The adoption commit lies inside the same quarter as a sampled version but after it.

## Requirements *(mandatory)*

### Functional Requirements

**Repository selection**

- **FR-001**: The pipeline MUST select the repositories holding at least one copy, named exactly
  `SKILL.md`, of a skill content whose final decision is **primary**, using feature 001's final
  decisions and population datasets without modifying them.
- **FR-002**: For each selected repository, the pipeline MUST record: repository (`owner/name`),
  URL, primary skill identifier(s) (repository + path), content hash(es), main language, stars,
  fork flag, and eligibility status with reason.
- **FR-003**: Eligibility for genealogy extraction MUST follow this rule: the repository's main
  language is supported by the clone detector, the repository is reachable, and it is not a fork.
  No star threshold and no minimum merge-commit count apply (unlike feature 001). Repositories
  with only secondary skills are out of scope, and the clone detector is not extended to other
  languages.
- **FR-004**: Excluded repositories MUST be kept in the repository list with the reason; counts per
  reason MUST be reported.

**Adoption**

- **FR-005**: The pipeline MUST determine from Git history, for each primary skill in each
  repository, the commit that first introduced the skill file into the default branch, recording
  SHA, committer and author timestamps (ISO 8601 with offset), and the quarter.
- **FR-006**: The repository's adoption timestamp MUST be the earliest primary-skill
  introduction; a later removal or re-addition MUST be recorded but MUST NOT change it.
- **FR-007**: When adoption cannot be recovered, the repository MUST be kept with status
  "adoption unknown" and excluded from the before/after comparison only.

**Quarterly versions and genealogy**

- **FR-008**: The analysis period MUST span the quarters from 2025-Q1 onward, with explicit,
  named boundaries stored in configuration and reported with the results: `analysis_start` =
  2025-01-01T00:00:00Z and `analysis_end` = 2026-09-30T23:59:59Z, i.e., the 7 complete quarters
  2025-Q1 to 2026-Q3. The cut-off MUST NOT be derived from the run date; commits after it are
  ignored.
- **FR-009**: For each eligible repository and quarter, the analyzed version MUST be the one
  OmniCCG selects with its quarterly period: the last commit made within the quarter (committer
  date, UTC) among the commits reachable from the default branch, in OmniCCG's order. The pipeline
  MUST compute the same selection independently and verify that the versions OmniCCG reports
  match it. The selected SHA, timestamp, and quarter MUST be recorded.
- **FR-010**: Quarters before the repository's first commit MUST be recorded as "no version";
  quarters without commits afterwards MUST be recorded as "no commits", with the previous analyzed
  version's metrics carried forward and flagged.
- **FR-011**: Genealogy extraction MUST use OmniCCG's quarterly period selection (since
  `analysis_start`, until `analysis_end`) through feature 001's isolated genealogy adapter, in a
  single run per repository, analyzing only source files of the repository's main language.
- **FR-012**: Each genealogy observation MUST record repository, quarter, commit SHA, commit
  timestamp, genealogy identifier, clone identifier, change and evolution pattern, and files
  involved.
- **FR-013**: For each repository and quarterly version, the pipeline MUST compute at least:
  number of clone classes (genealogies alive), number of cloned fragments, cloned lines of code,
  total lines of code of the analyzed language, and the clone ratio (cloned lines / total lines),
  plus genealogies created and genealogies that disappeared since the previous version.

**Before/after analysis**

- **FR-014**: Each quarterly version MUST be labeled "before" when its commit timestamp is earlier
  than the adoption timestamp, and "after" otherwise; for quarters without commits the quarter
  end is used instead of the commit timestamp. The adoption boundary MUST be stored with every
  result.
- **FR-015**: For each repository with at least one version in each period, the pipeline MUST
  report per-period summaries (mean, median, first and last value) of the number of clone
  classes, number of cloned fragments, cloned lines of code, and clone ratio, and the direction
  of change (decreased / increased / unchanged) of each. The other FR-013 metrics are reported
  per quarter in the final dataset.
- **FR-016**: The pipeline MUST report how many repositories decreased, increased, or did not
  change, and, when at least 5 repositories are comparable, a paired non-parametric test (e.g.,
  Wilcoxon signed-rank) with an effect size; with fewer, only descriptive results are reported
  and the reason is stated.
- **FR-017**: Repositories without a before or an after period MUST be kept and flagged with the
  reason, and listed in the results.
- **FR-018**: Results MUST be reported per language and MUST be phrased as descriptive
  associations, not causal effects.

**Outputs and execution**

- **FR-019**: The pipeline MUST produce a final dataset with one row per repository and quarter,
  plus a per-repository summary dataset, each with a data dictionary for every column.
- **FR-020**: The pipeline MUST produce, for each eligible repository, a chart of clone counts by
  quarter with the adoption quarter marked.
- **FR-021**: Every stage MUST record provenance (stage, version, parameters, inputs, run time),
  resume after interruption, and isolate failures per repository and per version.
- **FR-022**: Intermediate and final datasets MUST be stored as CSV or JSON/JSON Lines (no xlsx).

### Key Entities

- **Primary Skill Repository**: a repository holding at least one primary skill copy; attributes:
  repository, URL, primary skills, language, stars, fork flag, eligibility status and reason.
- **Skill Adoption**: when a primary skill entered a repository; attributes: repository, skill
  identifier, introduction commit SHA, timestamps with timezone, quarter, removal (if any).
- **Quarterly Version**: the commit analyzed for a repository in a quarter; attributes:
  repository, quarter, commit SHA, commit timestamp, status (analyzed / no version / no commits /
  failed), period label (before / after).
- **Genealogy Observation**: a clone's state in a quarterly version; attributes: repository,
  quarter, commit SHA, genealogy identifier, clone identifier, patterns, files.
- **Quarterly Clone Metrics**: per repository and quarter: clone classes, fragments, cloned lines,
  total lines, clone ratio, genealogies created and removed.
- **Adoption Comparison**: per repository: adoption boundary, per-period summaries, direction of
  change, comparability flag and reason.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of repositories holding a primary skill copy appear in the repository list,
  either eligible or excluded with a reason.
- **SC-002**: 100% of eligible repositories have an adoption result (timestamp or "adoption
  unknown" with reason) and a status for every quarter in the analysis period.
- **SC-003**: 100% of rows in the final datasets trace to a repository and either a commit SHA
  or a quarter status explaining its absence (`no_version`; `no_commits` with the quarter whose
  version holds the code).
- **SC-004**: 100% of columns in the final datasets are described in a data dictionary.
- **SC-005**: Re-running any stage with the same inputs and parameters yields identical outputs
  (except run timestamps).
- **SC-006**: A failure in one repository or version leaves all other results intact, and an
  interruption loses at most the work on the current repository.
- **SC-007**: The final report answers, for every comparable repository, whether the number of
  clones decreased after adoption, in absolute terms and normalized by code size.

## Assumptions

- Feature 001's validated decisions are final: 13 distinct primary skill contents, 19 copies in
  14 repositories (count on 2026-11-16). Main languages: TypeScript 5, Python 4, none 2, Rust 1,
  Go 1, JavaScript 1.
- The clone detector is OmniCCG with its NiCad integration, which supports Java, Python, C#, and
  Ruby; OmniCCG skips files whose name contains "test", so the analysis covers production code.
- The "creation date of the primary skill" is interpreted as the date of the commit that
  introduced the skill file into the repository (adoption), not the GitSkills collection date.
- Quarters are calendar quarters in UTC; versions are chosen by committer date, which is when a
  commit entered the branch; author dates are also preserved.
- "Number of clones" is reported through several metrics (clone classes, fragments, cloned lines,
  clone ratio) because a raw count alone is biased by code growth.
- The default branch at clone time is used; history rewrites after collection are recorded, not
  corrected.
- The study is exploratory; with few repositories the results are descriptive case evidence.
  With the current scope (4 Python repositories), the paired test of FR-016 is not expected to
  run; the analysis is reported as per-repository case evidence.
