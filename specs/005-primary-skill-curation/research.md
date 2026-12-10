# Research: Curation of the 62 Primary Duplication Skills

**Feature**: `005-primary-skill-curation` | **Date**: 2026-12-10

## R1. Place in the pipeline: script 8, coding sheets move to 9

- **Decision**: The curation is `scripts/8_curate_primary_skills.py`. The qualitative coding
  sheets script is renumbered from `8_build_coding_sheets.py` to `9_build_coding_sheets.py`,
  and its hard-coded `EXCLUSIONS` dict is replaced by a read of the curation's kept list. Feature
  004 starts at script 10. (Decided by the user on 2026-12-10.)
- **Rationale**: Both the coding sheets and 004 need the curated list. Constitution XI allows a
  script to read only lower-numbered outputs. Before this change, `coding_sheets.py` held a copy
  of the same eight decisions in code, so the two lists could diverge. The coding sheets were
  generated on 2026-12-10 and are still empty, so renumbering costs nothing.
- **Equivalence check**: The kept skills are the same 54, and the script still orders them by
  `n` with seed 2027. Script 9 must therefore reproduce `coding_assignments.csv` byte for byte,
  except for the provenance sidecars, and a test asserts this.
- **Alternatives**: Keeping the curation as script 9. Rejected because the rules would live in
  two places.

## R2. Inputs

- **Decision**:
  - **Skills**: the 62 skills and their metadata come from `data/interim/all_62_primary/`
    (`_index.csv` plus one Markdown file per skill), as FR-001 requires.
  - **Commit SHA**: the commit SHA and SHA status (FR-008) are joined by `item_id` from
    `data/processed/primary_ranking.csv`, the output of script 7. The stage stops, listing the
    missing ids, when any of the 62 is absent. Script 7 must be re-run first, since its outputs
    still show 38 skills.
- **Rationale**: `_index.csv` is the numbering (`n`) every researcher uses, and script 8 (now 9)
  already reads it. It has no commit fields, and script 7 is the numbered producer of those.
- **Known gap**: `all_62_primary/` was assembled outside the numbered scripts, on 2025-11-25. This
  is recorded in the provenance and in `docs/reproduce.md`. Turning it into a script output is
  out of scope.

## R3. Manual decision file

- **Decision**: `config/curation/manual_exclusions.csv`, with the columns `item_id, n, reason,
  comment`. It is edited by hand and versioned in git, like `config/heuristics/`. The validation
  rules:
  - `reason` must be one of `too_short`, `empty_sections`, `non_english`;
  - `item_id` must exist in `_index.csv`, and `n` must match it;
  - one skill may have several rows, one per reason.

  Any violation stops the stage and names the row (US1 scenario 4). The initial content is the
  six decisions of the spec, with the comments currently written in `coding_sheets.py`.
- **Rationale**: Constitution VI requires hand decisions to live in their own file. Unlike
  `data/`, `config/` is under version control, so changes to the decisions stay visible.

## R4. Body and metrics

- **Decision**:
  - **Body**: the file text, with a leading YAML frontmatter removed when it is delimited by
    `---` lines (`\A---\n.*?\n---\n`, dot matches newline), then stripped of surrounding
    whitespace. A malformed or missing frontmatter means the whole stripped text is the body.
  - **Length**: `len(body)`, counted in Unicode characters.
  - **Links**: the number of inline Markdown links `[text](target)`, image links included, in
    the body.
- **Check on the current data**: The stripped lengths are 48 = 264, 09 = 268, 34 = 270,
  29 = 295, 61 = 318, 47 = 581 and 56 = 1,308. These are exactly the spec's figures. For 01 and
  04 the spec quotes 16,914 and 24,331, which are the unstripped values; stripped they are 16,912
  and 24,329. The spec's figures for 01 and 04 are corrected.

## R5. Similarity

- **Decision**: Jaccard index of `set(re.findall(r"\w+", body.lower()))` for every pair (1,891
  pairs). All pairs are stored with their score in a separate table, so a replicator can see the
  whole distribution. Pairs at or above the threshold are flagged.
- **Check**: This tokenization reproduces every value in the spec: 01↔19 = 1.000;
  09↔34 = 09↔48 = 34↔48 = 0.913; 01↔04 = 04↔19 = 0.639; 03↔05 = 0.399; 27↔39 = 0.371.
- **Alternatives**: `[a-z0-9]+` gives 27↔39 = 0.382, and whitespace split gives 0.698 and
  0.347. Both disagree with the recorded values. The `\w` class also keeps the Japanese words of
  47 as tokens.

## R6. Groups and representatives

- **Decision**:
  - **Groups**: connected components of the graph whose edges are pairs at or above the
    threshold, among the skills without a manual exclusion (FR-006). They are computed with
    `scipy.sparse.csgraph.connected_components`.
  - **Representative**: in groups of two or more, the member with the most `stars`, then the
    smallest `item_id` (FR-007). The others get `near_duplicate` and the representative's id.
  - **Manually excluded skills**: a manually excluded skill with an edge to a member of a group
    also gets `near_duplicate`, pointing to that group's representative, so that both of its
    reasons are recorded. Manually excluded skills that are only similar to each other (on the
    current data, 09, 34 and 48) form a group recorded with `representative_item_id` empty and
    `note = manual_only`.
- **Rationale**: This follows FR-006 literally and covers the edge cases in the spec. SciPy is
  already a dependency (Constitution XII).
- **Expected result**: The groups are {01, 04, 19}, with 01 kept (4,876 stars), and the
  manual-only group {09, 34, 48}. The excluded skills are 04, 09, 19, 29, 34, 47, 48 and 53,
  leaving 54 kept (SC-002).

## R7. Link to 004 (FR-012)

- **Decision**: `curation_decisions.csv` carries `representative_item_id` for every
  `near_duplicate`. 004's script 10 maps a project holding an excluded near-duplicate to that
  representative. Projects whose only primary skills are excluded manually are not candidates.
