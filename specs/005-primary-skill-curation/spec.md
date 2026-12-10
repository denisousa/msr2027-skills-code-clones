# Feature Specification: Curation of the 62 Primary Duplication Skills

**Feature Branch**: `005-primary-skill-curation`

**Created**: 2026-11-26

**Status**: Draft

**Input**: User description: "A primeira parte da metodologia já consistiu em alcançar 10% de
execução do dataset. Nesse momento vamos fazer a segunda spec. Eu já analisei manualmente todas
as 62 skills primaries que obtivemos e preciso remover algumas delas. Automatizado: precisamos
descobrir quais são parecidos e estabelecer uma estratégia para escolher o mais interessante.
Manuais: 09, 34, 48 muito sucinto (veja quantos caracteres tem e faça um limiar) e links; 29 tem
pouco conteúdo e campos vazios; 47, 53 está em outro idioma."

**Relationship to other features**: Runs after `003-agent-label-candidates` (agent labeling of
10% of the candidates, which produced the 62 primary skills in `data/interim/all_62_primary/`)
and before `004-top-primary-before-after`, which MUST take its skills from the curated list
produced here instead of from all 62.

## Clarifications

### Session 2026-11-26

- Numbering in this spec (01–62) is the `n` column of `data/interim/all_62_primary/_index.csv`.
- Q: Are the short-skill, empty-section, and language exclusions automated? → A: No. They are
  the researcher's manual decisions and stay manual. Only near-duplicate detection is automated.
- Manual exclusions: 09, 34, 48 (`too_short`: compatibility wrappers whose body only points to
  another `SKILL.md` through a link); 29 (`empty_sections`: little content and headings without
  content); 47 (Japanese) and 53 (Spanish) (`non_english`).
- Body length is recorded for every skill as descriptive evidence for the manual decisions, not
  as a rule. Body = file text without the YAML frontmatter. Measured: 48 = 264, 09 = 268,
  34 = 270, 29 = 295, 61 = 318, 47 = 581, 56 = 1,308 characters; every other skill is longer.
- Q: Which simple method finds very similar contents? → A: the share of distinct words two
  skills have in common (Jaccard index of their word sets: words in both ÷ words in either).
  It is easy to explain and to recompute by hand.
- Measured on the current data: 01↔19 = 1.000, 09↔34 = 09↔48 = 34↔48 = 0.913,
  01↔04 = 04↔19 = 0.639; then a gap down to 03↔05 = 0.399, 27↔39 = 0.371 (the `code-dedup`
  family of Nimblesite/MelbourneDeveloper); every other pair is lower.
- Threshold adopted: similarity ≥ 0.50 (`near_duplicate`), inside the gap between 0.399 and
  0.639. The `code-dedup` family (03, 05, 27, 39) stays as four distinct skills.
- Q: Which simple method picks the most interesting member of a group? → A: the one most
  adopted by the community, measured by the stars of its top repository. Body length is not
  used: 04 is the longest copy (24,329 vs 16,912 characters) only because a catalog wrapped the
  original text in boilerplate.
- Q: Do projects holding an excluded near-duplicate stay in `004`? → A: Yes, through the kept
  representative. Only the copy is removed from the skill catalog, not the project.
- Cross-check: a character 3-gram Dice comparison yields the same groups (gap between 0.659
  and 0.865), so the groups do not depend on the chosen measure.

### Session 2026-12-10

- Q: Where does the curation run in the pipeline? → A: As script 8. The qualitative coding
  sheets script becomes 9 and reads the kept list instead of its own copy of the exclusions;
  004 starts at script 10.
- Body length is measured on the body stripped of surrounding whitespace; 01 and 04 are 16,912
  and 24,329 characters (earlier figures counted the surrounding newlines).

## User Scenarios & Testing *(mandatory)*

The users are the researchers conducting the study and, later, replicators.

### User Story 1 - Apply the researcher's manual exclusions (Priority: P1)

A researcher records, for each skill they decided to exclude, the reason and a comment, and the
curation applies those decisions and reports each excluded skill with its body length and number
of links as supporting evidence.

**Why this priority**: These exclusions come from the researcher's reading of all 62 skills and
define which skills are fit for the study.

**Independent Test**: With a manual decision file listing known skills and reasons, verify that
exactly those skills are excluded with those reasons and that unlisted skills are not excluded.

**Acceptance Scenarios**:

1. **Given** the manual decision file lists 09, 34, and 48 as `too_short`, **When** curation runs,
   **Then** they are excluded with that reason and their body length and link count are recorded.
2. **Given** 29 is listed as `empty_sections` and 47 and 53 as `non_english`, **When** curation
   runs, **Then** they are excluded with those reasons and the researcher's comment.
3. **Given** a skill not listed in the manual decision file, **When** curation runs, **Then** no
   manual reason is assigned to it.
4. **Given** a manual decision with a reason outside the allowed set or an unknown item id,
   **When** curation runs, **Then** it stops and reports the invalid entry.

---

### User Story 2 - Collapse near-duplicate skills into one representative (Priority: P1)

A researcher obtains the groups of near-duplicate skills among those not manually excluded and,
for each group, the single representative kept and why it was chosen.

**Why this priority**: Near-duplicates (copies of the same upstream skill in several
repositories) would count the same content more than once and bias any analysis of skill
contents.

**Independent Test**: With synthetic skills of known pairwise similarity and stars, verify the
groups, the chosen representative, and the tie-breaks.

**Acceptance Scenarios**:

1. **Given** two skills with similarity 1.000, **When** grouping runs, **Then** they are in the
   same group.
2. **Given** skills A↔B ≥ 0.50 and B↔C ≥ 0.50 but A↔C < 0.50, **When** grouping runs, **Then**
   A, B, and C are in one group (groups are connected components).
3. **Given** a group, **When** the representative is chosen, **Then** it is the member whose top
   repository has the most stars; ties are broken by the smaller `item_id`.
4. **Given** the real data, **When** curation runs, **Then** {01, 04, 19} form one group, 01 is
   kept, and 04 and 19 are excluded with reason `near_duplicate` pointing to 01.
5. **Given** skills already excluded manually (e.g., 09, 34, 48), **When** grouping runs, **Then**
   they do not take part in grouping, but their pairwise similarities are still recorded.

---

### User Story 3 - Publish the curated list and the curation report (Priority: P2)

A researcher obtains a documented table of all 62 skills with decision, reasons, and metrics, a
list of the kept skills for `004`, and per-reason counts for the methodology.

**Why this priority**: `004` and the paper depend on it; it adds no new decisions.

**Independent Test**: Verify that every skill appears once, every excluded skill has at least
one reason, every column is documented, and the counts add up.

**Acceptance Scenarios**:

1. **Given** the curation results, **When** outputs are written, **Then** the table has 62 rows,
   and each excluded skill lists all reasons that apply to it.
2. **Given** the kept list, **When** `004` selects projects, **Then** it uses only kept skills.

### Edge Cases

- A skill has no YAML frontmatter, or its frontmatter is malformed: the whole text is the body.
- A skill is excluded manually and is also a near-duplicate of a kept skill: both reasons are
  recorded.
- Every member of a near-duplicate group is excluded manually: the group has no representative
  and this is recorded.
- The kept representative and an excluded duplicate come from different repositories: the
  excluded one is still traceable to its own repository and path.
- The similarity threshold changes: the parameter is recorded with the outputs, so earlier runs
  remain interpretable.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The curation MUST read the 62 primary skills and their metadata (item id,
  repository, path, label origin, stars of the top repository, link) from
  `data/interim/all_62_primary/`.
- **FR-002**: The body of a skill MUST be its text without the leading YAML frontmatter; all
  metrics and similarities MUST be computed on the body.
- **FR-003**: Manual exclusions MUST come from a researcher decision file, edited by hand, with
  one row per excluded skill: item id, reason (`too_short`, `empty_sections`, `non_english`), and
  comment. A skill MAY have several rows, one per reason.
- **FR-004**: For every skill, the curation MUST record the body length in characters and the
  number of Markdown links in the body. These are descriptive; they MUST NOT exclude any skill.
- **FR-005**: Pairwise similarity MUST be computed for every pair of the 62 skills as the
  Jaccard index of their sets of distinct lower-cased words in the body (words in both ÷ words in
  either). All pairs at or above `near_duplicate_threshold` (default 0.50) MUST be stored with
  their score.
- **FR-006**: Among the skills with no manual exclusion, skills MUST be grouped as the connected
  components of the graph whose edges are pairs at or above `near_duplicate_threshold`.
- **FR-007**: Each group of two or more skills MUST keep one representative: the most stars in
  the top repository, then the smallest `item_id`. The other members MUST
  receive `near_duplicate` and the representative's `item_id`.
- **FR-008**: Every skill MUST be recorded with decision `kept` or `excluded`, all reasons with
  their source (`manual` or `similarity`), the researcher's comment, its metrics (body
  characters, links, group id, maximum similarity to any other skill and to which skill), and its
  traceability fields (repository, path, item id, link, commit SHA or SHA-less flag as inherited).
- **FR-009**: The curation MUST write a list of kept skills that `004` reads in place of the full
  set of primary skills.
- **FR-010**: The curation MUST report counts per reason and source, skills excluded, and skills
  kept, and record its parameters, inputs, and generation time with the outputs.
- **FR-011**: All outputs MUST be CSV or JSON with a data dictionary; no spreadsheet formats.
- **FR-012**: Projects whose primary skill is excluded as `near_duplicate` MUST remain
  candidates in `004`, linked to the group's representative (e.g., the projects holding 04 and
  19 are candidates through 01). Projects whose skill is excluded manually are not candidates.

### Key Entities

- **Primary Skill**: one of the 62 skills labeled `primary`; item id, repository, path, label
  origin, stars of the top repository, link, body.
- **Manual Exclusion**: item id, reason, comment, entered by the researcher.
- **Similarity Pair**: two skills and their similarity score, kept when at or above the
  threshold.
- **Near-Duplicate Group**: connected set of skills above the threshold, its members, and its
  representative.
- **Curation Decision**: per skill, `kept` or `excluded`, all reasons with source, group and
  representative, body length, and links.
- **Curation Run**: parameter `near_duplicate_threshold`, inputs, counts, and timestamp.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the 62 skills appear exactly once with a decision; 100% of the excluded
  skills have at least one reason.
- **SC-002**: On the current data, the excluded skills are 09, 29, 34, 47, 48, 53 (manual) and
  04, 19 (near-duplicate); 54 skills are kept.
- **SC-003**: Re-running the curation with the same inputs and parameters produces identical
  decisions and metrics.
- **SC-004**: A replicator can explain every exclusion from the table alone, without opening the
  skill files.
- **SC-005**: The report shows the similarity values closest to the threshold on both sides
  (0.399 below, 0.639 above).

## Assumptions

- The star count of the top repository (`stars` in `_index.csv`) stands for the "most
  interesting" member of a near-duplicate group: the version the community adopted most.
- Manual exclusions are applied before grouping, so a manually excluded skill is never chosen as
  a representative.
- Word-set Jaccard is chosen for simplicity; no embedding model is used here.
- The researcher decision file is the only hand-edited file (Constitution VI); everything else
  is produced by the curation.
- The 62 skills are a lower bound (only 10% of candidates were labeled); this curation does not
  extend labeling.
