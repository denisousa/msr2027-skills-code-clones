# Implementation Plan: Duplication-Related Agent Skills and Clone Genealogy

**Branch**: `001-duplication-skills-genealogy` | **Date**: 2026-10-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-duplication-skills-genealogy/spec.md`

## Summary

A numbered, resumable Python pipeline (scripts `1_` … `15_`) that answers RQ1 and RQ2. RQ1:
scan the GitSkills SQLite database (read-only) with a versioned regex heuristic over
`SKILL.md` files with valid front matter, sample candidates reproducibly, and consolidate a
two-reviewer (human author + AI agent), three-level validation (primary/secondary/not
relevant; the human's label is final on disagreement). RQ2: select
repositories holding validated skills (C, C#, Java, Python, PHP, Ruby; non-fork; ≥ 100 stars),
clone them, recover adoption commits, mine commits up to the fixed cut-off 2026-10-29T23:59:59Z,
analyze merge commits as versions (replicating OmniCCG's selection), extract clone genealogies
through an isolated adapter that runs the OmniCCG CLI with NiCad (function granularity),
read each analyzed version's commit time (`version@date`) and Change/Evolution patterns directly
from OmniCCG's genealogy output (`ccg_data.xml`) as the source of truth (research R10),
validate duplication-related commits, link them to genealogy events by committer-date interval
with an ancestry flag (labeled non-causal), and compare 90-day
before/after windows with paired non-parametric tests. Details: [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥ 3.12

**Primary Dependencies**: pandas, PyYAML, pydantic-settings, GitPython, PyDriller, scikit-learn
(kappa), SciPy (Wilcoxon), frictionless (data dictionaries), python-dotenv; external tools: git,
OmniCCG CLI (`/home/denis/phd/OmniCCG/OmniCCG-CLI`, bundles NiCad 6; needs TXL). OmniCCG supports
Java, Python, C#, Ruby; C and PHP await an OmniCCG extension by the authors.

**Storage**: Files only. Input: GitSkills SQLite (read-only). Outputs: CSV / JSON Lines with
`.meta.json` provenance under `data/raw`, `data/interim`, `data/processed`.

**Testing**: pytest (unit, integration with fixture DB and fixture Git repositories, contract
tests for adapter and data dictionaries); ruff.

**Target Platform**: Linux / WSL2 workstation.

**Project Type**: CLI research pipeline (numbered scripts + shared package).

**Performance Goals**: Full database scan (stages 1–2) in under 30 minutes on the Linux
filesystem; clone/mine/genealogy stages bounded by repository count (≤ 360 before validation)
and parallelizable per repository.

**Constraints**: Read-only 44 GB database streamed in batches; per-repository failure isolation;
checkpoint/resume at unit granularity; no hard-coded paths or credentials; deterministic outputs.

**Scale/Scope**: 3.8M database rows; 1.61M population; ~31.5k candidates (exploratory v0);
~380 validated skills (sample); ≤ 360 repositories before merge-commit filtering.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How the plan complies | Status |
|---|---|---|
| I. Reproducibility | Every stage is a script; seeds and parameters in config; `.meta.json` provenance; no manual data edits (reviewer sheets are inputs, never rewritten) | ✅ |
| II. Traceability | `skill_id`, repo, commit SHA and timestamps on every RQ2 row; SHAs recovered from clones; intermediate outputs kept in `data/interim` | ✅ |
| III. Incremental Execution | Unit outputs written atomically; skip-if-done; `failures.csv` per stage | ✅ |
| IV. Research Data | CSV/JSONL; Frictionless schemas for every dataset; exclusions are status columns, never deletions | ✅ |
| V. Temporal Correctness | ISO 8601 with offset + UTC twins; `analysis_start`/`analysis_end` and 90-day windows are explicit parameters stored with outputs | ✅ |
| VI. Separated Manual Validation | Heuristic outputs separate from reviewer files; one file per reviewer (`human.csv`, `agent.csv`); human label final on disagreement; kappa (human vs. agent) | ✅ (constitution 2.1.0) |
| VII. Modularity | Collection (1–2), classification/validation (3–4, 11–12), mining (5–9), genealogy (10), linking/analysis (13–15) are separate scripts communicating via files | ✅ |
| VIII. Documentation | `quickstart.md` → `docs/reproduce.md`; per-stage reproduction steps; data dictionaries | ✅ |
| IX. English-Only Code | All code, comments, logs in English | ✅ |
| X. Python Only | Python only; no shell beyond invoking scripts | ✅ |
| XI. Numbered Independent Scripts | `1_` … `15_`; shared code in `dupskills` package; config/env for paths and secrets | ✅ |
| XII. Library-First | pandas, PyDriller, GitPython, scikit-learn, SciPy, frictionless, pydantic-settings; hand-written code limited to heuristic patterns and Cochran sample size (one-line formula, documented) | ✅ |
| XIII. Clean and Concise Code | Small modules per concern; typed public functions; ruff | ✅ |
| Data Constraints | DB opened `mode=ro`; streamed; outputs never next to the DB; clones excluded from VCS | ✅ |

Post-design re-check (after Phase 1): ✅ no violations. One additional non-Python component
(NiCad, OmniCCG) is an external tool invoked by Python, not project code — consistent with X.

## Project Structure

### Documentation (this feature)

```text
specs/001-duplication-skills-genealogy/
├── plan.md              # This file
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1: cli.md, genealogy-adapter.md, validation-files.md
├── checklists/
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
pyproject.toml                 # dependencies, ruff, pytest config
uv.lock
.env                           # GITHUB_TOKEN (git-ignored, already present)
.env.example                   # GITHUB_TOKEN placeholder for replicators
config/
├── config.example.yaml        # paths, analysis window, thresholds, seeds, detector
└── heuristics/
    ├── skill_terms_v1.yaml
    └── commit_terms_v1.yaml
scripts/
├── 1_extract_population.py
├── 2_apply_skill_heuristic.py
├── 3_build_skill_validation.py
├── 4_consolidate_skill_validation.py
├── 5_select_repositories.py
├── 6_clone_repositories.py
├── 7_detect_adoption.py
├── 8_mine_commits.py
├── 9_finalize_rq2_repositories.py
├── 10_extract_genealogies.py
├── 11_flag_commits.py
├── 12_consolidate_commit_validation.py
├── 13_link_commits_genealogies.py
├── 14_compare_periods.py
└── 15_build_final_datasets.py
src/dupskills/
├── config.py                  # pydantic-settings model
├── io.py                      # atomic writes, provenance sidecars, unit checkpoints, failures log
├── gitskills.py               # read-only DB access
├── heuristics.py              # term loading, matching, snippets
├── validation.py              # sampling, sheets, consolidation, kappa
├── repos.py                   # clone/update, anchor, adoption (GitPython)
├── mining.py                  # commits, analyzed versions, intervals (PyDriller)
├── periods.py                 # windows, metrics, statistical tests
└── genealogy/
    ├── base.py                # protocol, request/observation types, errors
    ├── stub.py
    └── omniccg.py
docs/
├── reproduce.md
├── validation-guide.md        # labeling guide with examples for reviewers
└── data-dictionary/*.schema.json
tests/
├── fixtures/                  # tiny GitSkills-shaped DB, tiny Git repos
├── unit/
├── integration/
└── contract/
data/                          # git-ignored except README.md
├── raw/                       # agent_skills_release.db, repos/
├── interim/
└── processed/
```

**Structure Decision**: Single project. Numbered scripts are thin entry points (parse options,
call `dupskills`, write outputs); all logic is in the `dupskills` package so it is testable and
shared. `data/` keeps the raw/interim/processed separation required by the spec (FR-028).

## Complexity Tracking

No constitution violations to justify.
