<!--
Sync Impact Report (2.2.0)
- Version change: 2.1.0 → 2.2.0 (MINOR: materially expanded guidance in one principle)
- Modified principles: VI. Separated Manual Validation → VI. Separated Validation and Coding
  - The human + AI agent two-reviewer workflow is scoped to labeling validation (skills:
    primary/secondary/not_relevant; commits: duplication-related or not).
  - Added: qualitative coding by two independent human coders with a versioned codebook,
    inter-coder agreement before consensus, consensus stored separately with its origin.
  - Added: agent-only labels stored separately, marked `agent_only`, with the agent's error
    estimated on a human-validated sample.
  - Hand-edited files are limited to reviewer and coder sheets (consistent with Principle I).
- Added sections: none
- Removed sections: none
- Templates requiring updates: none (templates read the constitution at run time)
  ⚠ specs/001-duplication-skills-genealogy keeps its human + agent validation (still compliant).
- Follow-up TODOs: none
-->

# MSR2027 Skills Code Clones Constitution

This project is an empirical software engineering research pipeline that studies code clones in
agent skills (GitSkills dataset), including repository mining and clone genealogy extraction
(OmniCCG).

## Core Principles

### I. Reproducibility

- Every analysis MUST be reproducible by running the project scripts; no result may depend on
  manual steps outside the pipeline.
- Data MUST NOT be modified manually. Corrections are made by scripts and versioned with the code.
- Every generated dataset MUST record its provenance: the producing script, its parameters, its
  input files, and the generation timestamp.

Rationale: results reported in the paper must be regenerable by reviewers and replicators.

### II. Traceability

- Every record about a skill MUST carry the repository URL (or `owner/name`), the skill identifier
  (repository + path), the commit SHA, and the commit date and time.
- Records inherited from GitSkills that lack a commit SHA MUST be enriched during mining or
  explicitly flagged as SHA-less.
- Intermediate outputs MUST be preserved whenever storage allows; they are not overwritten by
  later stages.
- Every reported result MUST be traceable back to its source repository and commit.

Rationale: clone and genealogy findings are only verifiable when linked to exact code versions.

### III. Incremental Execution

- Long-running processes (mining, cloning, clone detection, genealogy extraction) MUST checkpoint
  progress and resume from the last checkpoint after interruption.
- Work MUST be isolated per repository: a failure in one repository is logged with its cause and
  MUST NOT invalidate or discard results already produced for other repositories.
- Re-running a completed stage MUST skip finished units unless a rebuild is explicitly requested.

Rationale: mining thousands of repositories will hit network errors, rate limits, and crashes.

### IV. Research Data

- Intermediate and final datasets SHOULD be stored as CSV or JSON (JSON Lines for large record
  streams). Other formats (e.g., Parquet, SQLite) require a stated reason.
- Every dataset MUST have a data dictionary documenting each column: name, type, unit or format,
  and meaning.
- Observations MUST NOT be silently discarded. Every exclusion is recorded with a reason (an
  exclusion log or a status/reason column), and filtering counts are reported per stage.

Rationale: open, documented formats make the replication package usable without this codebase.

### V. Temporal Correctness

- Commit timestamps MUST include date, time, and timezone, stored in ISO 8601 with offset;
  comparisons are made in UTC.
- Any before/after analysis MUST define explicit temporal boundaries (cut-off timestamps), stated
  as named parameters and reported with the results.

Rationale: timezone-naive dates silently shift events across boundaries and corrupt orderings.

### VI. Separated Validation and Coding

- Heuristic (automatic) classifications MUST be stored separately from manually validated
  classifications; neither overwrites the other.
- Each reviewer's or coder's decisions MUST be stored independently (one file per person or agent;
  the file identifies who produced it). The agent's model id MUST be recorded with the results.
  Reviewer and coder sheets are the only files edited by hand (Principle I).
- **Labeling validation** (skills: `primary`, `secondary`, `not_relevant`; commits:
  duplication-related or not) MUST use two independent reviewers: a human author and an AI agent.
  On disagreement the human's label is final; the final label records whether it came from
  agreement or from the human's decision. Inter-rater agreement (e.g., Cohen's kappa) MUST be
  reported together with the list of disagreements.
- **Qualitative coding** (assigning themes or dimensions to skill contents) MUST be done by two
  independent human coders, each coding separately in their own file against a versioned
  codebook. Every code MUST cite the skill identifier and the excerpt that supports it. Inter-coder
  agreement MUST be measured before consensus, per code (presence/absence) or with Krippendorff's
  alpha when a unit may receive several codes, and reported with the codebook version. The
  consensus label MUST be stored separately from both coders' files and record whether it came
  from agreement or from discussion. Codebook changes MUST create a new codebook version; units
  coded with an earlier version keep that version recorded.
- **Agent-only labels** (produced by an AI agent without human review, e.g., classifying the
  remaining candidates at scale) MUST be stored separately from validated labels and marked
  `agent_only`. The agent's error MUST be estimated on a human-validated sample labeled with the
  same model and prompt version, and reported with every result that uses agent-only labels.

Rationale: separating labels makes heuristic and agent accuracy measurable, and keeping each
coder's work apart makes the validation and the qualitative analysis auditable.

### VII. Modularity

The pipeline MUST keep these stages in separate scripts or modules, communicating only through
persisted files: data collection, classification, repository mining, clone genealogy extraction,
and statistical analysis.

Rationale: stages can be rerun, replaced, or validated independently.

### VIII. Documentation

- The repository MUST document how to reproduce each stage: prerequisites, configuration, the
  command to run, expected inputs and outputs, and approximate runtime.
- Documentation is updated in the same change that alters a stage's behavior.

Rationale: an undocumented stage is not reproducible in practice.

### IX. English-Only Code

All source code, identifiers, comments, docstrings, log messages, and commit messages MUST be
written in English. Documentation for the research team MAY use other languages.

Rationale: the code accompanies an English-language MSR paper and replication package.

### X. Python Only

Analysis code MUST be written in Python. Shell scripts are limited to thin wrappers that invoke
Python scripts. Dependencies MUST be declared in a single project-level dependency file.

Rationale: one language keeps the pipeline reproducible and easy to review.

### XI. Numbered Independent Scripts

- Executable scripts MUST be created step by step and prefixed with their execution order: `1_`,
  `2_`, `3_`, ... (e.g., `1_extract_skills.py`, `2_mine_repositories.py`).
- Each script MUST read only inputs produced by the source database or by lower-numbered scripts
  and SHOULD be executable independently, given its inputs exist.
- Local paths and credentials MUST NOT be hard-coded; they come from CLI arguments, a config file,
  or environment variables (secrets only from environment variables or an untracked `.env`).
- Shared helpers live in an unnumbered module imported by the scripts.

Rationale: the file listing documents the pipeline order, and the code runs on any machine.

### XII. Library-First

When a well-maintained library solves a task (e.g., pandas, sqlite3, PyYAML, GitPython,
scikit-learn, SciPy), it MUST be used instead of hand-written code. Custom implementations require
a short comment justifying why no library fits.

Rationale: libraries reduce bugs and code volume and are familiar to reviewers.

### XIII. Clean and Concise Code

Code MUST follow clean-code practices: small single-purpose functions, descriptive names, no dead
or duplicated code, no magic numbers (use named constants), and type hints on public functions.
Code MUST be succinct: prefer idiomatic Python and vectorized library calls over verbose loops;
comments explain *why*, not *what*.

Rationale: concise, readable code is easier to verify, which matters for research validity.

## Data Constraints

- The GitSkills SQLite database (`agent_skills_release.db`, ~44 GB) is a read-only input. Scripts
  MUST open it in read-only mode and MUST NOT modify it.
- Input and output locations MUST be configurable, never hard-coded (Principle XI).
- Outputs MUST be written to project directories, not next to the input database.
- Queries on large tables MUST be streamed or chunked rather than loaded fully into memory.
- Mined repositories and caches are reproducible artifacts and are excluded from version control.

## Development Workflow

- Results reported in the paper MUST be reproducible by running the scripts in numeric order.
- Each stage MUST log its start, end, processed/skipped/failed counts, and failures with reasons.
- Code formatting and linting SHOULD use standard tools (e.g., ruff) with default settings.

## Governance

This constitution supersedes other project practices. Amendments are made through
`/speckit-constitution`, recorded with a new version and amendment date.

Versioning follows semantic versioning: MAJOR for removed or redefined principles, MINOR for new
principles or sections, PATCH for clarifications. Every spec, plan, and code review MUST check
compliance with the principles above; any deviation MUST be justified in the plan.

**Version**: 2.2.0 | **Ratified**: 2026-10-29 | **Last Amended**: 2026-11-16
