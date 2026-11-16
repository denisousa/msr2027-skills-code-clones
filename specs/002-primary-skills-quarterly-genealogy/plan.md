# Implementation Plan: Quarterly Clone Genealogy of Repositories with Primary Duplication Skills

**Branch**: `002-primary-skills-quarterly-genealogy` | **Date**: 2026-11-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-primary-skills-quarterly-genealogy/spec.md`

## Summary

Select every repository holding a copy of a **primary** duplication skill (14 today; 4 eligible,
all Python), clone them, find when the first primary skill was added, take one snapshot per
quarter (2025-Q1 to 2026-Q3, the last commit of each quarter), and build one OmniCCG genealogy
per repository over those quarterly versions. From the genealogies, compute clone
counts per quarter (classes, fragments, cloned LOC, clone ratio), label each quarter
before/after adoption, and report per repository whether clones decreased after adoption,
descriptively (paired test only if ≥ 5 comparable repositories).

Technical approach: extend 001's pipeline with scripts `16_`–`22_`, building the shared modules
001 planned but has not implemented (cloning, adoption, genealogy adapter) per 001's contracts.
Quarterly versions are selected by OmniCCG itself (`--since 2025-01-01 --until 2026-09-30
--period quarterly`, OmniCCG commit `910ea80`); the pipeline replicates the selection to verify
it and to record quarters without commits (research Q6–Q7).

## Technical Context

**Language/Version**: Python ≥ 3.12 (Constitution X; existing `pyproject.toml`)

**Primary Dependencies**: pandas, GitPython, PyDriller, scipy, pydantic-settings, frictionless
(existing); **matplotlib** (new, figures). External tools: OmniCCG CLI with NiCad
(`/home/denis/phd/OmniCCG/OmniCCG-CLI`, commit `910ea80`+ with `--period`), git.

**Storage**: Files — CSV / JSON Lines / JSON with `.meta.json` sidecars under `data/`; GitSkills
SQLite read-only; clones under `data/raw/repos/`. No xlsx.

**Testing**: pytest (unit, contract, integration) with fixture git repositories
(`tests/fixtures/git_repos.py`) and the stub extractor; ruff.

**Target Platform**: Linux (WSL2) workstation.

**Project Type**: Research data pipeline (numbered CLI scripts + `dupskills` package).

**Performance Goals**: Full run for the 4 eligible repositories in < 1 hour, dominated by NiCad.

**Constraints**: Deterministic outputs (SC-005); fixed boundaries `start` = 2025-01-01T00:00:00Z,
`end` = 2026-09-30T23:59:59Z, never from the run date; resumable per repository; OmniCCG used
only through the adapter.

**Scale/Scope**: 14 repositories listed, 4 analyzed, up to 7 quarterly versions each (≤ 28 OmniCCG
versions in total).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Reproducibility | Pass | All steps are scripts; config-driven boundaries; provenance sidecars; OmniCCG/NiCad versions recorded |
| II. Traceability | Pass | Every row carries repository, skill id or version SHA, and timestamps; final dataset rows trace to `version_sha` |
| III. Incremental Execution | Pass | Per-repository units, skip finished, `failures.csv`, `--rebuild` |
| IV. Research Data | Pass | CSV/JSONL/JSON; Frictionless schemas for all new datasets; funnel with exclusion reasons; no silent drops (`no_version`, `adoption_unknown` kept) |
| V. Temporal Correctness | Pass | ISO 8601 with offset, UTC comparisons; `start`, `end`, quarter ends, adoption boundary stored with results |
| VI. Separated Manual Validation | N/A | No new manual labels; uses 001's final decisions read-only |
| VII. Modularity | Pass | Selection, mining (clone/adoption/versions), genealogy, metrics, analysis in separate scripts communicating by files |
| VIII. Documentation | Pass | quickstart.md + update of `docs/reproduce.md` and data dictionaries in the same change |
| IX. English-Only Code | Pass | |
| X. Python Only | Pass | Python; OmniCCG called as subprocess (as in 001) |
| XI. Numbered Independent Scripts | Pass | `16_`–`22_`, reading only DB and lower-numbered outputs (research Q2) |

**Post-design re-check**: Pass. OmniCCG is used unchanged through the adapter; its git SHA and
version are recorded in provenance, and its version selection is verified against the
pipeline's replica.

> **2026-11-16**: moved out of the main pipeline. Scripts are in `experiments/primary_quarterly/scripts/`,
> modules in `src/dupskills/experiments/primary_quarterly/` (including `genealogy/` and `repos.py`),
> tests in `tests/experiments/primary_quarterly/`. Paths below are the original layout.

## Project Structure

### Documentation (this feature)

```text
specs/002-primary-skills-quarterly-genealogy/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── genealogy-adapter-period.md
├── checklists/requirements.md
└── tasks.md              # /speckit-tasks
```

### Source Code (repository root)

```text
config/
└── config.example.yaml           # + primary_quarterly section
scripts/
├── 16_select_primary_repositories.py
├── 17_clone_primary_repositories.py
├── 18_detect_primary_adoption.py
├── 19_select_quarterly_versions.py
├── 20_extract_quarterly_genealogies.py
├── 21_compute_quarterly_metrics.py
└── 22_compare_adoption.py
src/dupskills/
├── config.py                     # + PrimaryQuarterlySettings
├── primary_selection.py          # primary repositories, eligibility, funnel
├── repos.py                      # clone/update, anchor, adoption (shared with 001)
├── quarters.py                   # quarter labels, replica of OmniCCG's quarterly selection, before/after
├── clone_metrics.py              # per-version metrics, total_loc with OmniCCG file filter
├── adoption_compare.py           # per-period summaries, direction, Wilcoxon, effect size
├── figures.py                    # matplotlib charts
└── genealogy/
    ├── base.py                   # GenealogyRequest/Observation/Extractor (001 contract + selection)
    ├── stub.py
    └── omniccg.py                # config writing (since/until/period), run, XML + githistory parsing
docs/data-dictionary/             # schemas for the new datasets
tests/
├── unit/{test_primary_selection,test_quarters,test_git_helpers,test_clone_repos,test_adoption,test_clone_metrics,test_adoption_compare,test_omniccg_parser}.py
├── contract/test_genealogy_adapter.py
└── integration/test_primary_quarterly.py
```

**Structure Decision**: Single project, extending the existing `dupskills` package and
`scripts/` sequence. Modules `repos.py` and `genealogy/` are written to 001's contracts so 001's
scripts 5–15 reuse them.

## Complexity Tracking

No constitution violations.
