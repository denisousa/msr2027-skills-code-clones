# Implementation Plan: Curation of the 62 Primary Duplication Skills

**Branch**: `005-primary-skill-curation` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-primary-skill-curation/spec.md`

## Summary

The new script `8_curate_primary_skills.py` curates the 62 primary skills in four steps:

1. Read the 62 skills, and apply the researcher's six manual exclusions from a hand-edited CSV.
2. Compute each skill's body length and link count.
3. Compute the word-set Jaccard similarity for all 1,891 pairs, group the skills at or above
   0.50 as connected components, and keep the member with the most stars.
4. Write one decision per skill, plus `kept_skills.csv`.

On the current data, 04 and 19 are excluded as near-duplicates of 01, and 54 skills are kept.

The existing coding-sheets script is renumbered to `9_build_coding_sheets.py`. It now reads the
kept list instead of its hard-coded copy of the same decisions. Feature 004 starts at script 10
and reads the same list.

## Technical Context

**Language/Version**: Python ≥ 3.12

**Primary Dependencies**:

- pandas (tables);
- SciPy, whose `csgraph.connected_components` builds the groups;
- the standard library's `re` (body and word extraction).

No new dependencies.

**Storage**:

- Input: `data/interim/all_62_primary/` and `data/processed/primary_ranking.csv`.
- Researcher decisions: `config/curation/manual_exclusions.csv`, versioned in git.
- Outputs: `data/processed/curation/` (CSV and JSON, each with a sidecar).

**Testing**: pytest unit tests on synthetic skills, an integration test on a small fixture
folder, the contract test for the data dictionaries, and ruff.

**Target Platform**: Linux (WSL2) workstation.

**Project Type**: Research data pipeline (numbered scripts and the `dupskills` package).

**Performance Goals**: Seconds: 62 skills and 1,891 pairs.

**Constraints**: Deterministic outputs (SC-003). Manual decisions are never inferred.

**Scale/Scope**: 62 skills, 6 manual rows, 2 groups.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Reproducibility | Pass | One script; threshold in the config; inputs hashed in the sidecars |
| II. Traceability | Pass | Every row keeps `item_id`, `n`, repository, path, link, and the commit SHA or SHA status |
| III. Incremental Execution | Pass | A single seconds-long unit that is rewritten every run; script 9 keeps its never-overwrite rule for hand-edited sheets |
| IV. Research Data | Pass | CSV and JSON with Frictionless schemas; all 62 skills kept in the decision table; every exclusion has its reason and source |
| V. Temporal Correctness | N/A | No temporal data |
| VI. Separated Validation and Coding | Pass | Manual decisions are in their own hand-edited file and are never written by a script; similarity decisions are marked `source = similarity` |
| VII. Modularity | Pass | Curation is its own stage; script 9 and 004 consume its outputs |
| VIII. Documentation | Pass | `docs/reproduce.md`, `docs/metodologia.md` and the data dictionaries updated in the same change |
| IX–X | Pass | English, Python |
| XI. Numbered Independent Scripts | Pass after renumbering | Curation = 8 (reads 7); coding sheets = 9 (reads 8); 004 = 10+. `all_62_primary/` predates the numbered scripts, which is recorded as a known gap (research R2) |
| XII. Library-First | Pass | SciPy connected components |
| XIII. Clean and Concise Code | Pass | Removes the duplicated `EXCLUSIONS` constant from `coding_sheets.py` |

**Post-design re-check**: Pass.

- **Effect on 004**: the curation script number changes from 9 to 8. Its plan, research,
  contracts, quickstart and tasks are updated to match.
- **Spec corrections**: SC-005 and the body lengths of 01 and 04 (research R4).

## Project Structure

### Documentation (this feature)

```text
specs/005-primary-skill-curation/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/cli.md
├── checklists/requirements.md
└── tasks.md              # /speckit-tasks
```

### Source Code (repository root)

```text
config/
├── config.example.yaml           # + curation section
└── curation/manual_exclusions.csv
scripts/
├── 8_curate_primary_skills.py    # new
└── 9_build_coding_sheets.py      # renamed from 8_build_coding_sheets.py
src/dupskills/
├── config.py                     # + Curation settings
├── curation.py                   # body, metrics, Jaccard, groups, decisions, outputs
├── coding_sheets.py              # reads kept_skills.csv / curation_reasons.csv; EXCLUSIONS removed
└── dictionaries.py               # + curation schemas
docs/data-dictionary/             # curation_* schemas
tests/
├── unit/test_curation.py
├── unit/test_coding_sheets.py    # updated for the new inputs
└── integration/test_curation.py
```

**Structure Decision**: One new module and script in the main pipeline. The coding-sheets stage
is renumbered and simplified instead of keeping a parallel copy of the decisions.

## Complexity Tracking

No constitution violations.
