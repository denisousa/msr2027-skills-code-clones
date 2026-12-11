# Feature Specification: Before/After Clone Genealogy of the Top 10 Projects Using Primary Duplication Skills

**Feature Branch**: `004-top-primary-before-after`

**Created**: 2026-11-24

**Amended**: 2026-12-10 (clone evolution measures, User Stories 5 and 6; the study proceeds with
the 4 eligible projects)

**Status**: Draft

**Input**: User description: "Agora tenho vários arquivos primary. Me ajude a refazer a spec. A ideia agora é olhar os top 10 melhores projetos que usam essa spec [skill]. A linguagem não importa. Além disso, o projeto precisa ter no mínimo o mesmo tempo de vida que a spec [skill] tem hoje, para que eu possa comparar o antes e depois."

**Relationship to other features**: Replaces the design of
`002-primary-skills-quarterly-genealogy`, whose specification, code, and results (run of
2026-11-16) are kept unchanged. Uses the labels of `003-agent-label-candidates` and the
population, cloning, adoption, and genealogy capabilities of 001/002.

## Clarifications

### Session 2026-11-24

- Interpretation adopted: "tempo de vida" is measured per project. With skill age = cut-off −
  adoption, the project's history before adoption must be at least as long as the skill age.
- Q: If the duplication skill has existed for 100 days, must the repository have at least 100 days
  of earlier history? → A: Yes, this is the FR-005 rule (confirmed by the user).
- Q: Which clone detector is used? → A: MeClonDe with a textual similarity comparator, through
  OmniCCG (replaces the earlier choices of embedding models and Clonara). The user delegated the
  comparator choice: `char-ngram-dice`, the best textual comparator in the MeClonDe paper (mean
  MCC on raw code, common subset: 0.501; token Jaccard 0.401, Levenshtein 0.346, TF-IDF 0.318,
  NiCad-style LCS 0.182, line LCS 0.178). Unlike TF-IDF, the score of an unchanged pair does not
  depend on the rest of the code, so it stays stable across versions.
- Q: What if fewer than 10 projects are eligible? → A: Use only the eligible ones; labeling is not
  extended and the lifetime rule is not relaxed.
- Q: Are projects without development after adoption kept? → A: No. `davidban77/gns3fy` (0 commits
  after adoption) and `MelbourneDeveloper/dart_node` (1) are removed. The rule that expresses this
  (at least 10 commits per window, FR-007) was proposed after inspecting the data.

### Session 2026-12-11

- Q: Should `scylladb/coodie` stay? → A (researcher): No. Its repository has 3 commits in July
  2022, none until 2026-02-21, when a rewrite of the package started ("write a full plan to
  rebuild the package"), and the skill was adopted 3 days later (2026-02-24). It passed the
  lifetime rule only through the 2022 commits; its 63 before-commits fall in 4 days (0 to 44
  clone classes), so its before window is the start of a rewrite, not a history without the skill.
  It is removed by a general rule, FR-007a: every 30-day interval of the before window MUST hold
  at least one commit. Before-intervals with commits: `Cosmian/kms` 5/5,
  `hardisgroupcom/vscode-sfdx-hardis` 6/6, `SheepReaper/IHeartFiction` 6/6, `scylladb/coodie`
  1/9. The rule was proposed after inspecting the data and MUST be reported as such. The study
  proceeds with 3 projects (1,586 versions); the shortfall is 7. FR-007a was applied to the
  2026-12-10 snapshot without recloning the other 64 candidates: rules stop at the first failure
  and FR-007a comes last, so only the 4 projects that passed every earlier rule are affected.

- Q: Which detector? → A (researcher): MeClonDe with the `qwen3-embedding:8b-q4_K_M` embeddings
  (`ollama-cosine`, served by a local Ollama), methods, raw code, at least 5 lines, no review. This
  replaces `char-ngram-dice`.
- Q: Which threshold? → A (researcher): a high, explicit threshold, 0.90, for precision ("more
  assertive, fewer errors"). Evidence from a pilot on the HEAD of `scylladb/coodie` (590 methods)
  and `SheepReaper/IHeartFiction` (829): the calibrated 0.7441 put 94% and 83% of the methods in
  clone classes (largest classes 483 and 235); 0.90 put 60% and 40% (largest 12 and 46). Pairs at
  0.74-0.86 were methods on the same topic or with the same signature rather than duplicated
  code. 0.90 is not a calibrated value and MeClonDe's thresholds were not validated for Rust or
  TypeScript. No sensitivity runs. Pairs that share a signature (e.g., an abstract method and its
  implementation) still score above 0.90; the precision sample (FR-013b) MUST measure this.
- Q: How are the window commits analyzed? → A: OmniCCG `--commits` with the list of stage 12b
  (`user_settings.commits`); stage 14 writes `versions.csv` and `observations.jsonl`.
- Q: Is late propagation still a lower bound (FR-026)? → A (researcher): No. The caveat came from
  the 30-day sampling; every commit is now analyzed, so it is removed.

### Session 2026-12-10

- Q: Can the genealogy show whether the skills led to better clone management, beyond clone
  counts? → A: Yes. A second research question is added: "Does the adoption of a primary skill
  change how clones evolve?" It is answered by User Stories 5 and 6 (FR-023 to FR-034).
- Measures adopted, before × after, per project: share of consistent changes; how genealogies
  end (fragments removed, diverged, or censored by the window end) and the frequency of
  `subtraction`; genealogies created per version and the frequency of `addition`; late
  propagation; genealogy lifetime with survival analysis; agent-commit attribution; interrupted
  time series as a complementary analysis.
- Q: Is a control group (difference-in-differences with projects without the skill) part of this
  feature? → A: No. It is left for the journal version and MUST be reported as a threat to
  validity.
- Results remain descriptive per project, worded without causal claims, and the detector's
  estimated precision (FR-013b) MUST be shown next to every consistency measure.
- Q: Only 4 projects passed the selection rules of 2026-11-24 (script 12, 2026-12-10: 68 listed,
  63 cloned; excluded for `insufficient_before_history` 35, `unsupported_language` 16,
  `no_source` 7, `unreachable` 5, activity 1). Should the rules be relaxed to reach 10? → A: No
  (decided by the user). The study proceeds with these 4 projects (FR-009), in rank order:
  `Cosmian/kms` (Rust, 330 stars), `hardisgroupcom/vscode-sfdx-hardis` (TypeScript, 62),
  `SheepReaper/IHeartFiction` (JavaScript, 5) and `scylladb/coodie` (Python, 0). The shortfall of 6
  and the small number of projects MUST be reported as a threat to validity; results are read
  per project, only directions are counted across projects, and the paired test of FR-018 is not
  run (it needs at least 5 comparable projects).
- Q: Which commits does OmniCCG analyze in the 4 projects? → A: All of them (decided by the user,
  replacing the 30-day sampling of FR-012). Every commit in the project's window bounds
  (`since_date` to `until_date` of `adoption.csv`) is a version, and OmniCCG builds the genealogy
  from these commits in one run per project and threshold. The window bounds and the lifetime
  rule stay as they are. Counts as OmniCCG selects them (default-branch history, merges included;
  before = committed before the adoption commit):

  | Project | Window bounds (UTC) | Commits before | Commits after | Total |
  |---|---|---|---|---|
  | `Cosmian/kms` | 2026-01-17 to 2026-11-12 | 253 | 440 | 693 |
  | `hardisgroupcom/vscode-sfdx-hardis` | 2025-11-19 to 2026-11-13 | 129 | 230 | 359 |
  | `SheepReaper/IHeartFiction` | 2025-11-16 to 2026-11-10 | 182 | 352 | 534 |
  | `scylladb/coodie` (removed 2026-12-11, FR-007a) | 2025-05-30 to 2026-11-20 | 63 | 378 | 441 |

  2,027 versions in total per threshold (1,586 without `scylladb/coodie`). Stage 12b saves them in
  `interim/before_after/window_commits.csv` and as one OmniCCG `--commits` list per project
  (`interim/before_after/commits/`); OmniCCG runs with these lists. `scylladb/coodie` has no
  commits between 2025-05-30 and 2026-01-24, so its before window holds only the 63 commits of
  its last month.
- Q: Which code of a project is analyzed? → A: Only its main language, and only methods (decided
  by the user). `SheepReaper/IHeartFiction` is labeled JavaScript in GitSkills, but its code is
  C# (508 `.cs` and 59 `.razor` against 10 `.js` tracked files; ASP.NET Core with Blazor), so its
  language is corrected to C# (`cs`). The correction is recorded in
  `config/before_after/language_overrides.csv` with its evidence, and candidates carry
  `language_source = manual` (FR-013). `.razor` files are not split into methods by MeClonDe,
  which MUST be reported as a limitation.

## User Scenarios & Testing *(mandatory)*

The users are the researchers conducting the study and, later, replicators.

### User Story 1 - Select the top 10 comparable projects (Priority: P1)

A researcher obtains the projects holding a primary skill, the outcome of each eligibility rule,
and the ranked list of up to 10 selected projects.

**Why this priority**: It defines the study subjects.

**Independent Test**: With projects of known adoption dates, history lengths, and stars, verify
that the lifetime rule, the ranking, and the recorded exclusion reasons are as expected.

**Acceptance Scenarios**:

1. **Given** a project whose first commit is 300 days before adoption and a skill age of 160 days,
   **When** selection runs, **Then** it passes the lifetime rule.
2. **Given** a project with 50 days before adoption and a skill age of 227 days, **When**
   selection runs, **Then** it is excluded with reason `insufficient_before_history` and both
   durations are recorded.
3. **Given** more than 10 eligible projects, **When** they are ranked, **Then** the first 10 are
   selected and the others are kept with status `eligible_not_selected` and their rank.
4. **Given** two eligible projects in different languages, **When** they are ranked, **Then**
   language affects neither eligibility nor rank.

---

### User Story 2 - Build genealogies over equal windows (Priority: P1)

For each selected project, the researcher obtains clone genealogies over a window before adoption
and a window after adoption of the same duration.

**Why this priority**: It provides the evidence for the comparison.

**Independent Test**: With a small project and the stub genealogy tool, verify the window
boundaries, the analyzed versions, and the traceability of every observation.

**Acceptance Scenarios**:

1. **Given** adoption 160 days before the cut-off, **When** windows are computed, **Then** they
   are the 160 days before and the 160 days from adoption to the cut-off.
2. **Given** a sampling point with no commit since the previous point, **When** versions are
   selected, **Then** the point is marked `no_commits` and its metrics are carried forward and
   flagged.
3. **Given** a failure in one project, **When** extraction continues, **Then** the other projects'
   results are unaffected and the failure reason is recorded.

---

### User Story 3 - Compare before and after (Priority: P2)

The researcher learns, per project and overall, whether clones decreased after adoption, in
absolute terms and normalized by code size.

**Why this priority**: It answers the research question.

**Independent Test**: With synthetic metrics of known direction, verify summaries, directions,
and the decision to run the paired test.

**Acceptance Scenarios**:

1. **Given** metrics for both windows, **When** the comparison runs, **Then** per-window summaries
   and the direction of each metric are reported with the boundaries.
2. **Given** at least 5 comparable projects, **When** the summary runs, **Then** a paired
   non-parametric test and effect size are reported; otherwise only descriptive results and the
   reason.
3. **Given** any result, **When** it is published, **Then** it is worded as a descriptive
   association and states how many projects rest on agent-only labels, with the agent's error.

---

### User Story 4 - Produce datasets and figures (Priority: P3)

The researcher obtains documented datasets and one clone time series per selected project with
adoption marked.

**Why this priority**: Needed for the paper once the analysis is done.

**Independent Test**: Verify that every column is documented, every row is traceable, and every
selected project has a figure.

**Acceptance Scenarios**:

1. **Given** the results, **When** the final stage runs, **Then** datasets, data dictionaries, and
   figures are produced for all selected projects.

---

### User Story 5 - Compare how clones evolve before and after (Priority: P2)

The researcher learns, per project, whether clones are managed differently after adoption: whether
changes reach all copies, whether clone classes are removed or keep growing, whether divergent
copies are later re-synchronized, and how long genealogies live.

**Why this priority**: Clone counts show whether there is less duplication, not whether it is
better managed. This story answers the second research question.

**Independent Test**: With synthetic genealogies of known change patterns, endings, and lifetimes
in both windows, verify every measure, the censoring, and the rule that skips the time-series
analysis when a window has too few points.

**Acceptance Scenarios**:

1. **Given** a window with 6 consistent and 2 inconsistent class changes, **When** the measures
   are computed, **Then** the share of consistent changes is 0.75 and both counts are reported
   next to it, with the detector's estimated precision.
2. **Given** a window with no class change, **When** the measures are computed, **Then** the
   share is reported as undefined with reason `no_class_changes`, not as 0.
3. **Given** a genealogy whose fragments disappear from the code before the window ends, **When**
   endings are classified, **Then** it is `fragments_removed`; if its fragments still exist but no
   longer form a clone, it is `diverged`; if it is alive at the window end, it is `censored`.
4. **Given** a genealogy with an inconsistent change followed by a later consistent change in the
   same window, **When** late propagation is detected, **Then** the genealogy is counted once as
   late propagation, with the two versions recorded.
5. **Given** a genealogy born before adoption and still alive at adoption, **When** lifetimes are
   computed, **Then** it counts in the before window, censored at adoption, and is not counted as
   born in the after window.
6. **Given** a window with fewer sampled versions than the minimum for the time-series analysis,
   **When** it runs, **Then** that project gets no time-series result and the reason is recorded.

---

### User Story 6 - Attribute changes to agent commits (Priority: P3)

In the after window, the researcher compares genealogies changed by commits made with an AI agent,
or that mention the skill, with genealogies changed only by other commits.

**Why this priority**: The presence of the skill file does not show that the skill was used;
agent commits are the closest observable sign of use.

**Independent Test**: With a small history whose commits carry known trailers and messages, verify
which commits are marked, by which rule, and which class changes count as agent-touched.

**Acceptance Scenarios**:

1. **Given** a commit with a `Co-Authored-By` trailer naming an AI agent from the configured list,
   **When** commits are marked, **Then** it is an agent commit with rule `co_author_trailer`.
2. **Given** a commit whose message contains the name of the project's primary skill, **When**
   commits are marked, **Then** it is marked with rule `skill_mention`, whether or not it also has
   a trailer.
3. **Given** a class change between two sampled versions, **When** at least one marked commit in
   that interval modified a file holding one of its fragments, **Then** the change is
   `agent_touched`; otherwise `not_agent_touched`.
4. **Given** a project with no marked commit in the after window, **When** the comparison runs,
   **Then** it reports that attribution is not possible for that project instead of a comparison.

### Edge Cases

- Fewer than 10 projects are eligible.
- The project is deleted, private, renamed, or cannot be cloned.
- The creation date on the hosting service differs from the first commit (imported history).
- The project holds several primary skills, or several copies of one, adopted on different dates.
- The skill is moved, removed, or re-added after adoption.
- The project is a catalog or mirror of skills with little or no source code.
- The project has no commits after adoption.
- Sampled versions contain no source files of the analyzed language.
- The primary label is agent-only and later found wrong by a human.
- A genealogy spans adoption (born before, still alive after).
- A window has no class change, so the share of consistent changes is undefined.
- Squash merges or rewritten history remove the trailers of agent commits.
- The adoption commit itself is an agent commit.
- Agent commits already exist in the before window (agent use predates the skill).

## Requirements *(mandatory)*

### Functional Requirements

**Selection**

- **FR-001**: The pipeline MUST list every project holding a copy, named exactly `SKILL.md`, of a
  content whose final label in the RQ1 labels is `primary`, recording the label origin
  (`validated`, `agent_only`, `manual`).
- **FR-002**: The pipeline MUST pin the set of labels used by each run, so later labeling does not
  silently change the selected projects.
- **FR-003**: Adoption MUST be the earliest commit introducing a primary skill file into the
  default branch history, with SHA and timezone-aware timestamps. Later moves or removals MUST be
  recorded without changing it. Projects with unknown adoption MUST be excluded with the reason.
- **FR-004**: The cut-off MUST be a fixed, named parameter, 2026-11-24T00:00:00Z, reported with
  every result and never derived from the run date.
- **FR-005**: A project is comparable only if (adoption − first commit) ≥ (cut-off − adoption),
  using committer timestamps in UTC. The hosting service's creation date MUST NOT be used.
- **FR-006**: A project MUST also be reachable, not be a fork, and contain source code to analyze.
  Language MUST NOT be an eligibility or ranking criterion.
- **FR-007**: A project MUST have at least 10 default-branch commits (named parameter) in each
  window of FR-011, not counting the adoption commit. Others are excluded with reason
  `insufficient_activity_before` or `insufficient_activity_after` (both when both fail), and their
  counts are kept. The post-hoc choice of this minimum MUST be reported as a threat to validity.
- **FR-007a**: Every 30-day interval of the before window (the n intervals of FR-011 ending the
  day before adoption) MUST hold at least one default-branch non-merge commit. Others are
  excluded with reason `inactive_before_intervals`, and the number of active intervals is kept
  (added 2026-12-11; post-hoc, MUST be reported as a threat to validity).
- **FR-008**: Eligible projects MUST be ranked by stars (GitSkills snapshot, descending), with
  ties broken by commits in the analyzed windows and then by name; the first 10 are selected.
- **FR-009**: With fewer than 10 eligible projects, the pipeline MUST report the shortfall and MUST
  NOT relax any rule automatically. All eligible projects are then
  analyzed; labeling MUST NOT be extended for this purpose.
- **FR-010**: Every project MUST keep its rule outcomes, status, and reason; counts per reason MUST
  be reported.

**Genealogy**

- **FR-011**: The before window MUST be [adoption − D, adoption) and the after window [adoption,
  cut-off], with D = cut-off − adoption.
- **FR-012**: Every commit of the default-branch history in the window bounds MUST be analyzed as
  a version, without sampling (amended 2026-12-10). The bounds come from FR-011 with the
  incomplete final 30-day interval ignored symmetrically in both windows, as in research R3. The
  last commit before the adoption commit is the baseline. The commits analyzed per project MUST
  be listed and reported.
- **FR-013**: Each project MUST be analyzed in its main programming language, whichever it is,
  and only in that language. The main language is GitSkills' unless the researcher corrects it
  from the project's code; each correction MUST be recorded with its evidence and reported.
  Clone detection MUST use MeClonDe through OmniCCG with the `ollama-cosine` comparator and the
  `qwen3-embedding:8b-q4_K_M` model (amended 2026-12-11; was `char-ngram-dice`), methods, raw
  code, at least 5 lines, and no review step, with the same settings for all projects. OmniCCG MUST first accept Rust and TypeScript, which MeClonDe itself
  can split into methods; this is a prerequisite handled in the OmniCCG repository, without editing
  its vendored MeClonDe copy. TypeScript arrow functions are not extracted by MeClonDe, and this
  MUST be reported as a limitation.
- **FR-013a**: The threshold MUST be 0.90, explicit (amended 2026-12-11; was 0.598 with
  sensitivity runs at 0.4676 and 0.75). There are no sensitivity runs. The threshold MUST NOT be
  changed after seeing before/after results.
- **FR-013b**: Before the main analysis, a human MUST label a fixed-seed sample of detected clone
  pairs per project, kept separate from the detections, and the estimated precision MUST be
  reported. The share of methods in clone classes and the largest class size MUST be reported too.
- **FR-014**: The same detector and settings MUST be used for all versions of a project; tool,
  version, and settings MUST be recorded.
- **FR-015**: Each observation MUST record project, window, sampling point, commit SHA and
  timestamp, genealogy and clone identifiers, change pattern, and files.
- **FR-016**: Each version MUST report clone classes, cloned fragments, cloned lines, total lines,
  clone ratio, and genealogies created and removed.

**Comparison and outputs**

- **FR-017**: Per project, window summaries (mean, median, first, last) and direction MUST be
  reported for clone classes, fragments, cloned lines, and clone ratio. Carried-forward points
  MUST be distinguishable from analyzed ones.
- **FR-018**: Cross-project results MUST count directions and run a paired non-parametric test
  with effect size only with at least 5 comparable projects.
- **FR-019**: Results MUST be shown per project and language; raw clone counts MUST NOT be pooled
  across detectors. Wording MUST NOT be causal.
- **FR-020**: Results MUST be shown for all projects and for validated-label projects only, with
  the agent's estimated error next to any agent-only result.
- **FR-021**: Datasets MUST be CSV or JSON/JSON Lines, with a data dictionary, and each selected
  project MUST have a time-series figure with adoption marked.
- **FR-022**: Every stage MUST record provenance, resume after interruption, and isolate failures
  per project. Feature 002 outputs MUST NOT be overwritten.

**Clone evolution (User Stories 5 and 6)**

- **FR-023**: A class change is a genealogy whose change pattern between two consecutive sampled
  versions is `consistent` or `inconsistent` (FR-015). Each class change belongs to the window of
  its later version. Per project and window, the share of consistent changes MUST be
  consistent / (consistent + inconsistent), reported with both counts; with no class change it
  MUST be undefined with reason `no_class_changes`.
- **FR-024**: Every genealogy MUST be classified at the end of each window it exists in as
  `fragments_removed` (its fragments no longer exist in the code), `diverged` (they exist but no
  longer form a clone at the threshold), or `censored` (alive at the window end). When the cause
  cannot be determined, the class MUST be `ended_unknown`. Counts per class and the frequency of
  the `subtraction` evolution pattern MUST be reported per window.
- **FR-025**: Per window, the pipeline MUST report genealogies created per analyzed version and the
  frequency of the `addition` evolution pattern in classes that already existed.
- **FR-026**: Late propagation MUST be a genealogy with an inconsistent change followed by a
  consistent change at a later version of the same window. Per window, the number and share of
  genealogies with late propagation MUST be reported, with both versions recorded (amended
  2026-12-11: every commit is analyzed, so it is no longer reported as a lower bound).
- **FR-027**: Genealogy lifetime MUST be measured in days from the first to the last version in
  which the genealogy exists, within each window. Genealogies alive at the window end (for the
  before window, at adoption) MUST be censored, not treated as ended. Per project and window, the
  pipeline MUST report a Kaplan-Meier survival curve, the median lifetime (or "not reached"), and
  a log-rank comparison of the two windows as a descriptive result.
- **FR-028**: Every commit in both windows MUST be marked as an agent commit when it has a
  `Co-Authored-By` trailer naming an AI agent from a configured list (named parameter) or when its
  message contains the name of a primary skill held by the project. The rule that matched
  (`co_author_trailer`, `skill_mention`, or both) MUST be recorded, and agent commits MUST be
  counted in both windows.
- **FR-029**: A class change MUST be `agent_touched` when at least one agent commit between its two
  sampled versions modified a file holding one of the genealogy's fragments, and
  `not_agent_touched` otherwise. In the after window, the share of consistent changes and the
  endings MUST be reported separately for both groups. Projects without agent commits in the after
  window MUST be reported as not attributable.
- **FR-030**: As a complementary analysis, a segmented regression (interrupted time series) MUST
  estimate the change in level and slope at adoption for the clone ratio and the share of methods
  in clone classes, per project. It MUST run only when each window has at least 4 analyzed
  versions (named parameter); otherwise the reason MUST be recorded. Carried-forward points MUST
  NOT count toward this minimum.
- **FR-031**: The detector's estimated precision (FR-013b) MUST be shown next to every consistency
  and late-propagation result, and every measure of FR-023 to FR-030 MUST be repeated at the
  thresholds of FR-013a, reporting whether each direction holds.
- **FR-032**: The measures of FR-023 to FR-030 MUST follow FR-017 to FR-021: per project, separate
  for validated and agent-only labels, descriptive, and worded without causal claims. The
  cross-project paired test of FR-018 applies to them under the same minimum.
- **FR-033**: The absence of a control group (projects without the skill) MUST be reported as a
  threat to validity; a difference-in-differences design is out of scope for this feature.
- **FR-034**: Each selected project MUST have a figure of its survival curves for both windows and
  a figure of the share of consistent changes over time, with adoption marked.

### Key Entities

- **Candidate Project**: project, primary skills, label origin, language, stars, rule outcomes,
  rank, status, reason.
- **Adoption**: project, skill, commit SHA, timestamps, skill age, history before adoption.
- **Analyzed Version**: project, window, sampling point, commit, status.
- **Genealogy Observation**: version, genealogy, clone, pattern, files.
- **Comparison**: project, boundaries, summaries, directions, label origin.
- **Class Change**: genealogy, window, from and to versions, pattern, agent-touched flag.
- **Genealogy Lifetime**: genealogy, window, start and end versions, days, ending class,
  censored flag, late-propagation versions.
- **Agent Commit**: project, commit SHA, timestamp, window, matched rule, files changed.
- **Evolution Comparison**: project, window, threshold, shares, counts, endings, median lifetime,
  log-rank result, time-series result or skip reason, detector precision.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of projects with a primary skill appear with a status and reason.
- **SC-002**: 100% of selected projects satisfy the lifetime rule and have windows of equal length.
- **SC-003**: Ten projects are selected, or the shortfall is reported with counts per rule.
- **SC-004**: 100% of final rows trace to a project and commit, or to a status explaining absence.
- **SC-005**: 100% of final dataset columns are documented.
- **SC-006**: Re-running with the same inputs gives identical results except run timestamps.
- **SC-007**: For every comparable project, the report states whether clones decreased, in
  absolute and normalized terms.
- **SC-008**: For every comparable project, the report states, for each window, the share of
  consistent changes (or why it is undefined), the counts per ending class, the late-propagation
  count, and the median genealogy lifetime, each next to the detector's precision.
- **SC-009**: 100% of genealogies alive at a window end are counted as censored, and none is
  counted as ended.
- **SC-010**: 100% of commits in both windows carry an agent mark (with rule) or a non-agent mark,
  and every project states whether its after window is attributable.
- **SC-011**: For every project, the time-series analysis is either reported or skipped with a
  recorded reason.

## Assumptions

- "Essa spec" in the request means the primary duplication skill.
- "Melhores" means most stars; stars measure popularity, not quality.
- Any skill age is accepted as long as the before history is at least as long.
- Feasibility snapshot (2026-11-24, exploratory, not a pipeline output): 38 primary contents (13
  validated, 25 agent-only) in 51 projects; adoption recovered for 47, and 6 pass FR-005 (3 of the
  51 could not be reached and 1 timed out). The pipeline must recompute these figures.
  With FR-007, 4 remain: `Cosmian/kms` (Rust), `hardisgroupcom/vscode-sfdx-hardis` (TypeScript),
  `SheepReaper/IHeartFiction` (C#), and `scylladb/coodie` (Python). Two have validated labels (the
  first two), two agent-only. With 4 projects the paired test of FR-018 does not run.
  FR-007a (2026-12-11) removes `scylladb/coodie`, leaving 3.
- 29,812 of the 31,502 contents are still unlabeled, so the number of primary projects is a lower
  bound.
- The comparator runs offline; no source code is sent to external services.
- Exploratory run on the current `scylladb/coodie` (590 methods): 0.4676 puts 515 methods in clone
  classes (largest 115), 0.598 puts 429 (largest 60), and 0.75 puts 332 (largest 13). Classes are
  connected components, so a low threshold chains weakly similar methods into large classes.
- Textual comparators were far weaker than embeddings on the paper's functional benchmarks
  (0.501 vs 0.949 MCC), so functionally similar but differently written code is mostly missed.
- "Better clone management" is read through the classic genealogy view (Kim et al., 2005):
  changes reaching all copies, classes being removed, and divergent copies being re-synchronized.
- Default list of AI-agent trailers: Claude, Copilot, Cursor, Codex, Devin, Gemini, Aider,
  Windsurf, Amazon Q, matched case-insensitively. The list is a parameter and is reported.
- Agent commits are a lower bound on agent use: many agents leave no trailer, and squash merges
  remove trailers. A skill mention does not prove that the skill was executed.
- With only 3 projects (4 before FR-007a), the evolution measures are read per project; counts
  are always shown next to shares. Every commit is a version, so the windows of a project can
  hold very different numbers of versions (e.g. 129 before and 230 after in
  `hardisgroupcom/vscode-sfdx-hardis`).
- The interrupted time series is complementary and never the main evidence.
