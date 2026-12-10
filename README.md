# Duplication Skills and Code Clones

Research pipeline for an MSR 2027 study on AI-agent skills (`SKILL.md` files) that deal with
code duplication, and on how adopting them relates to the evolution of code clones.

- **RQ1**: Are there software-development skills in the GitSkills dataset that explicitly
  address code duplication or its removal or reduction?
- **RQ2**: What is the impact of adopting these skills on the genealogy of code clones in the
  repositories that use them?
- **Feature 004** adds: does the adoption of a primary skill change how clones evolve? It
  compares clone genealogies before and after adoption in the projects that use a curated
  primary skill.

## Data and tools

- [GitSkills](GitSkills/paper.md) ([PDF](GitSkills.pdf)): dataset of agent skills mined from
  GitHub (SQLite, ~44 GB, read-only input).
- [OmniCCG](https://github.com/denisousa/OmniCCG) ([paper](OmniCCG/paper.md),
  [PDF](OmniCCG.pdf)): clone genealogy extractor, used with the MeClonDe detector.

## Repository layout

| Path | Contents |
|---|---|
| `src/dupskills/` | Python package with the pipeline logic |
| `scripts/` | Numbered stages, run in order (`1_…` to `12b_…`) |
| `experiments/primary_quarterly/` | Separate experiment: quarterly genealogies (feature 002) |
| `specs/` | Feature specifications, plans and tasks (001–005) |
| `config/` | `config.example.yaml` and hand-edited inputs (curation, language corrections) |
| `docs/` | Reproduction guide, data dictionary, methodology, handover |
| `data/` | `raw/`, `interim/`, `processed/`; git-ignored except the 004 selection outputs |
| `tests/` | Unit, contract and integration tests |

## Features

| Spec | Topic | Stages |
|---|---|---|
| [001](specs/001-duplication-skills-genealogy/) | Duplication skills and clone genealogy (RQ1, RQ2) | 1–4 |
| [002](specs/002-primary-skills-quarterly-genealogy/) | Quarterly genealogy of primary-skill repositories | experiment |
| [003](specs/003-agent-label-candidates/) | Agent labeling of the remaining candidates | 5–7 |
| [005](specs/005-primary-skill-curation/) | Curation of the primary skills and coding sheets | 8–9 |
| [004](specs/004-top-primary-before-after/) | Before/after clone genealogy of the selected projects | 10–19 |

## Getting started

Requirements: Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
cp config/config.example.yaml config/config.yaml   # then adjust paths
uv run pytest -q
```

Each stage runs from the repository root:

```sh
uv run python scripts/<n>_<name>.py [--config config/config.yaml] [--rebuild] [--only owner/name]
```

Prerequisites, outputs and runtimes of every stage are in
[docs/reproduce.md](docs/reproduce.md); the datasets are described in
[docs/data-dictionary/](docs/data-dictionary/).

## Current status

Feature 004 has its four projects selected and the 2,027 commits to analyze listed as OmniCCG
`--commits` files. The next step is building the genealogies (stage 14). See
[docs/handover.md](docs/handover.md) for the decisions made so far, how to set up another
machine, and what comes next.
