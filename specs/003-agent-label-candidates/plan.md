# Implementation Plan: Agent Labeling of the Remaining Skill Candidates

**Branch**: `003-agent-label-candidates` | **Date**: 2026-11-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-agent-label-candidates/spec.md`

## Summary

Label the 31,122 heuristic candidates outside the 380-item validated sample with the agent
reviewer of feature 001 in identical conditions (same model, prompt `skill_labeling_v1`, fresh
tool-less `claude -p` session per item), tracking tokens and cost per item under a US$ 1,800
budget, optionally up to a cap (FR-001a). Estimate the agent's error on the validated sample, then
build the final RQ1 dataset (31,502 candidates with label and origin `validated`, `agent_only`,
`manual`, or `unlabeled`), counts per stratum with misclassification-corrected estimates, and a
ranking of `primary` skills by repository stars for the later analyses. Part 1 (2026-11-23)
labeled 10% of the scope in `item_id` order. Three new main-pipeline scripts (5–7) reuse feature 001's agent reviewer code.

## Technical Context

**Language/Version**: Python ≥ 3.12 (existing `pyproject.toml`)

**Primary Dependencies**: pandas, scikit-learn (kappa, confusion matrix), SciPy, pydantic-settings,
frictionless (existing); Claude Code CLI 2.1.326 (`claude -p`) as external tool.

**Storage**: Files under `data/` (CSV, JSON, one raw JSON per item); GitSkills SQLite read-only.

**Testing**: pytest with a stub `claude` executable (fixture script returning canned JSON with
usage/cost) and the GitSkills fixture DB; ruff.

**Target Platform**: Linux (WSL2) workstation with network access for the agent calls.

**Project Type**: Research data pipeline (numbered CLI scripts + `dupskills` package).

**Performance Goals**: Whole scope in ~4–5 h with 8 parallel sessions (median 2.6 s per call); Part 1
ran in 1% slices (`--limit 311`).

**Constraints**: Same labeling conditions as the validation (prompt parity, manifest guard);
budget US$ 1,800 enforced per batch; resumable with per-item isolation; never edit 001 outputs.

**Scale/Scope**: up to 31,122 agent calls (Part 1: 3,113); 405 M characters of skill text in scope;
outputs for 31,502 contents.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.* (constitution v2.2.0)

| Principle | Status | How |
|---|---|---|
| I. Reproducibility | Pass | Scripts only; manifest pins model, prompt hash, CLI version; agent outputs are non-deterministic, so raw outputs are preserved and the final dataset is rebuilt from them deterministically |
| II. Traceability | Pass | Every row carries content hash and representative skill id; SHA-less status inherited from 001 (`sha_status`); raw output per item |
| III. Incremental Execution | Pass | Per-item files, batches, resume, retries, per-item failure isolation |
| IV. Research Data | Pass | CSV/JSON; schemas for every dataset; `unlabeled` rows kept with reason |
| V. Temporal Correctness | Pass | Labeling timestamps with offset; no before/after analysis |
| VI. Separated Validation and Coding | Pass | Agent-only labels stored apart and marked `agent_only`; error estimated on the human-validated sample with the same model and prompt (script 5) and attached to every count |
| VII. Modularity | Pass | Error estimate, labeling, and dataset building are separate scripts communicating by files |
| VIII. Documentation | Pass | quickstart + `docs/reproduce.md` update in the same change |
| IX–XIII | Pass | English code, Python, numbered scripts 5–7 (research R10), libraries (scikit-learn, SciPy), small modules |

**Post-design re-check**: Pass. Note: script numbers 5–7 shift feature 001's unimplemented RQ2
scripts (planned 5–15) to 8+ when they are re-planned (research R10).

## Project Structure

### Documentation (this feature)

```text
specs/003-agent-label-candidates/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/cli.md
├── checklists/requirements.md
└── tasks.md            # /speckit-tasks
```

### Source Code (repository root)

```text
config/config.example.yaml        # + agent_labeling section
scripts/
├── 5_estimate_agent_error.py
├── 6_label_remaining_candidates.py
└── 7_build_rq1_labels.py
src/dupskills/
├── agent_review.py               # refactor: shared run_agent(prompt, model, workdir) + render_prompt
├── agent_error.py                # confusion, precision/recall (Wilson), kappa, per stratum
├── agent_labeling.py             # scope, manifest, batches, budget, ledger, labels.csv
├── rq1_labels.py                 # final dataset, popularity, corrected counts, primary ranking
├── config.py                     # + AgentLabeling settings
└── dictionaries.py               # + schemas of the new datasets
tests/
├── fixtures/fake_claude.py       # stub CLI: canned JSON result with usage and cost
├── unit/{test_agent_error,test_agent_labeling,test_rq1_labels}.py
└── integration/test_us_rq1_phase2.py
```

**Structure Decision**: Single project; three numbered scripts and three library modules in the
existing package, reusing `agent_review` (prompt rendering, response parsing, CLI call).

## Complexity Tracking

No constitution violations.
