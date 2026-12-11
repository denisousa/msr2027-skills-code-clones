# Implementation Plan: Before/After Clone Genealogy of the Top 10 Projects Using Primary Duplication Skills

**Branch**: `004-top-primary-before-after` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-top-primary-before-after/spec.md` (amended
2026-12-10 and 2026-12-11)

## Summary

The pipeline works in three parts.

1. **Selection.** List the projects holding a curated primary skill (005's kept list), clone
   them, and find the adoption commit. Keep only the projects whose history before adoption is
   at least as long as the skill's age and that have at least 10 commits in each window. Rank
   them by stars and keep up to 10. The feasibility snapshot left 4.
2. **Genealogy.** For each selected project, OmniCCG builds one genealogy from every commit in
   the windows around adoption (FR-012, amended 2026-12-10: 2,027 commits in the 4 projects),
   passed as an explicit list with `--commits`. Clones are detected with MeClonDe
   (`ollama-cosine` with `qwen3-embedding:8b-q4_K_M`, methods, raw code) at the explicit
   threshold 0.90 (FR-013a, amended 2026-12-11). OmniCCG runs once per project; there are no
   sensitivity runs.
3. **Analysis.** From the genealogies, compute two groups of measures:
   - **Clone amount**: classes, fragments, cloned lines and clone ratio (FR-016 and FR-017).
   - **Clone evolution**: share of consistent changes, how lineages end, `addition` and
     `subtraction`, late propagation, Kaplan-Meier lifetimes, and agent-touched against other
     changes (FR-023 to FR-030).

   The windows are compared per project, descriptively. Precision comes from a human-labeled
   sample of pairs and is shown next to every consistency result.

**Technical approach**:

- **Scripts**: `10_` to `19_` in the main sequence. Script `8_` is the 005
  curation, whose kept list 004 reads; `9_` is the qualitative coding sheets.
- **Reused code**: the tested `repos.py` and `genealogy/` modules move from the 002 experiment
  package into `src/dupskills/`, and the old paths keep re-exports. The OmniCCG adapter gains
  MeClonDe settings and the `--commits` mode (OmniCCG spec 017), which analyzes exactly the
  commits listed by stage 12b (research R3).
- **Statistics**: lifelines (survival), statsmodels (interrupted time series) and SciPy (paired
  test).

## Technical Context

**Language/Version**: Python ≥ 3.12 (Constitution X)

**Primary Dependencies**:

- Existing: pandas, GitPython, PyDriller, SciPy, pydantic-settings, frictionless, matplotlib.
- New: **lifelines** (Kaplan-Meier, log-rank) and **statsmodels** (segmented regression).
- External: OmniCCG CLI with MeClonDe and `--commits` (`git@github.com:denisousa/OmniCCG.git`,
  `main`, spec 017 or later), git, and a local Ollama serving `qwen3-embedding:8b-q4_K_M`.

**Storage**:

- Files: CSV, JSON Lines and JSON, each with a `.meta.json` sidecar, under
  `data/interim/before_after/` and `data/processed/before_after/`.
- Manual precision labels: `data/manual/clone_precision/`.
- GitSkills SQLite, opened read-only.
- No xlsx files.

**Testing**: pytest (unit, contract and integration tests) with the fixture git repositories and
the stub extractor; ruff.

**Target Platform**: Linux (WSL2) workstation.

**Project Type**: Research data pipeline (numbered CLI scripts and the `dupskills` package).

**Performance Goals**:

- One OmniCCG run per selected project (4), each with every commit of its windows: 2,027
  versions in all.
- MeClonDe embeds methods with a local Ollama model, so no code leaves the machine. The real run
  of 2026-12-11 took 1 h 33 min for the 4 projects (Cosmian/kms alone 70 min). Resume is per
  project.

**Constraints**:

- Fixed cut-off (2026-11-24T00:00:00Z) and deterministic outputs (SC-006).
- No source code is sent to external services.
- OmniCCG is used only through the adapter, and 002's outputs are never overwritten (FR-022).

**Scale/Scope**:

- The 62 primary skills, minus those 005 excludes, held by about 50 projects; up to 10 are
  analyzed (4 in the feasibility snapshot).
- Pairs to label by hand per project: to be set when the precision sample is redefined for the
  0.90 run (research R11).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | How |
|---|---|---|
| I. Reproducibility | Pass | Scripts only; fixed cut-off and thresholds in the config; the OmniCCG commit, MeClonDe version and settings hash are recorded; labels pinned (R14) |
| II. Traceability | Pass | Every row carries the project and commit SHA; observations carry lineage, version and fragment files; class changes carry both SHAs and the agent commit SHAs |
| III. Incremental Execution | Pass | Each (project, threshold) is one unit; finished units are skipped; `failures.csv`; `--rebuild` |
| IV. Research Data | Pass | CSV, JSON Lines and JSON; one Frictionless schema per new dataset; every exclusion keeps its rule and reason; left-truncated lineages are counted, not dropped |
| V. Temporal Correctness | Pass | ISO 8601 with offset; cut-off, `since`, `until` and adoption stored with the results; the adoption-day rounding is reported (R3) |
| VI. Separated Validation and Coding | Pass | Precision labels are written by hand in a separate file per coder; detections are never edited; agent-only labels keep the agent's error next to them (FR-020) |
| VII. Modularity | Pass | Selection, cloning, adoption, commit marking, genealogy, metrics, evolution, comparison and figures are separate scripts that communicate through files |
| VIII. Documentation | Pass | quickstart.md, `docs/reproduce.md`, `docs/metodologia.md` and the data dictionaries are updated in the same change |
| IX. English-Only Code | Pass | |
| X. Python Only | Pass | OmniCCG is called as a subprocess |
| XI. Numbered Independent Scripts | Pass | `10_` to `19_` read only the DB and the outputs of lower-numbered scripts (`5_` for the agent error, `8_` for curation) |
| XII. Library-First | Pass | lifelines, statsmodels and SciPy instead of hand-written statistics; OmniCCG's own patterns and death taxonomy |
| XIII. Clean and Concise Code | Pass | 002's modules are reused instead of copied (R2) |

**Post-design re-check**: Pass.

- **Dependency**: script 10 needs 005's output (script 8), so 005 must be implemented first.
- **Spec gap**: FR-001 of 004 still says the RQ1 labels. The plan follows 005 FR-009 instead,
  and FR-001 should be aligned with it in a later amendment of the spec.

## Project Structure

### Documentation (this feature)

```text
specs/004-top-primary-before-after/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── genealogy-adapter-meclonde.md
├── checklists/requirements.md
└── tasks.md              # /speckit-tasks
```

### Source Code (repository root)

```text
config/config.example.yaml        # + before_after section
scripts/
├── 10_list_primary_projects.py
├── 11_clone_projects.py
├── 12_select_projects.py
├── 13_mark_agent_commits.py
├── 14_extract_genealogies.py
├── 15_build_precision_sample.py
├── 16_compute_version_metrics.py
├── 17_compute_evolution.py
├── 18_compare_windows.py
└── 19_build_figures.py
src/dupskills/
├── config.py                     # + BeforeAfterSettings
├── repos.py                      # moved from experiments/primary_quarterly (re-export left there)
├── genealogy/                    # moved; + MeClonDe settings, every_days, death_label, pair files
│   ├── base.py
│   ├── stub.py
│   └── omniccg.py
└── before_after/
    ├── selection.py              # candidates, rules, ranking, pinning (FR-001–010)
    ├── windows.py                # since/until/n, expected versions, no_commits replica (FR-011–012)
    ├── agent_commits.py          # trailer and skill-mention marks, files (FR-028)
    ├── metrics.py                # per-version metrics, total lines (FR-016)
    ├── precision.py              # stratified sample, band-weighted precision, Wilson CI (FR-013b)
    ├── evolution.py              # class changes, endings, late propagation, lifetimes (FR-023–027, 029)
    ├── compare.py                # summaries, directions, Wilcoxon, log-rank, ITS (FR-017–018, 027, 030–032)
    └── figures.py                # series, survival, consistency (FR-021, 034)
docs/data-dictionary/             # schemas for the new datasets
tests/
├── unit/before_after/{test_selection,test_windows,test_agent_commits,test_metrics,test_precision,test_evolution,test_compare}.py
├── contract/test_genealogy_adapter.py   # + MeClonDe/every_days cases
└── integration/test_before_after.py
```

**Structure Decision**: Single project, extending the `dupskills` package and the main `scripts/`
sequence. 004 is the study's current design, not an experiment, so it does not go under
`experiments/`. Only the modules that 002 and 004 share are moved.

## Complexity Tracking

No constitution violations.
