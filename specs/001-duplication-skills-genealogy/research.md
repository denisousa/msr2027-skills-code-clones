# Research: Duplication-Related Agent Skills and Clone Genealogy

Phase 0 decisions for [plan.md](plan.md). Each entry: Decision, Rationale, Alternatives considered.

## R1. Runtime and dependency management

- **Decision**: Python ≥ 3.12, dependencies declared in a single `pyproject.toml`, environment
  managed with `uv` (lock file committed).
- **Rationale**: Constitution X (Python only, single dependency file). `uv` gives a reproducible
  lock file and is already installed on the machine.
- **Alternatives**: pip + requirements.txt (no lock by default); conda (heavier, not needed).

## R2. Reading the GitSkills database

- **Decision**: Standard-library `sqlite3`, opened with `mode=ro` URI, iterated in `rowid` order
  with `fetchmany` batches; database at `data/raw/agent_skills_release.db` (Linux filesystem).
- **Rationale**: Read-only and streaming (Data Constraints). An exploratory full scan took 58 min
  on the Windows mount and is expected to take a few minutes on the Linux filesystem.
  `rowid` order makes the scan deterministic and resumable by batch.
- **Alternatives**: SQLAlchemy (no benefit for read-only queries); pandas `read_sql` on the
  whole table (does not fit in memory).

## R3. Skill and commit heuristics

- **Decision**: Versioned YAML term files (`config/heuristics/skill_terms_v1.yaml`,
  `commit_terms_v1.yaml`) compiled to `re` patterns; each term has an id, pattern, flags, and a
  `strength` (strong/weak). Output keeps every matched term and field. Exclusion patterns for
  non-code senses (e.g., "duplicate rows/records/entries") are recorded as *flags*, not filters,
  so nothing is discarded silently.
- **Rationale**: Library-first (`re`, PyYAML); transparent and citable heuristic; versioning
  satisfies provenance. The exploratory run (v0) found 31,502 candidates; 9,718 matched only the
  `DRY` acronym, so `strength` lets sampling stratify strong vs. weak matches.
- **Alternatives**: ML/LLM classifier (less transparent, harder to replicate); keyword list
  without versioning (violates provenance).

## R4. Validation sampling

- **Decision**: If candidates exceed `validation.max_population` (default 400), draw a stratified
  random sample (strata: matched-term strength) with `pandas.DataFrame.sample(random_state=seed)`;
  default size = Cochran sample size with finite-population correction for 95 % confidence and
  ±5 % margin (≈ 380 for 31.5k candidates), allocated proportionally to strata.
- **Rationale**: Reproducible (fixed seed, recorded), statistically representative, and keeps
  reviewer workload feasible.
- **Alternatives**: Validate all 31.5k (infeasible); simple random sample (would under-represent
  rare strong matches such as `code_clone`).

## R5. Inter-rater agreement

- **Decision**: Cohen's kappa via `sklearn.metrics.cohen_kappa_score` (unweighted for binary
  commit labels; linear-weighted for the ordinal skill label primary/secondary/not relevant).
- **Rationale**: Standard in MSR validation; library-first.
- **Alternatives**: Krippendorff's alpha (useful for >2 raters; here agreement is between the
  human and the agent only).
- **Reviewers** (revised 2026-10-29): two raters — a human author and an AI agent (Claude,
  recorded by model id). The original design with a third human tie-breaker was dropped; on
  disagreement the human's label is final. Kappa therefore measures human–agent agreement and is
  reported, with the disagreement list, as evidence of the agent's reliability.

## R6. Cloning, updating, and anchoring repositories

- **Decision**: `GitPython` (`Repo.clone_from`, `remote().fetch`) with full history; clones under
  `data/raw/repos/<owner>__<name>/`. Anchor commit = last commit on the default branch with
  committer date ≤ `analysis_end` (`git rev-list -1 --before=<analysis_end> <default-branch>`).
- **Rationale**: Library-first; full history needed for adoption and genealogy; anchoring by
  committer date matches what `--before` filters on, and the anchor is stored with each output.
- **Alternatives**: Shallow clones (break `--follow` and merge history); GitHub API only (rate
  limits, no checkout for clone detection).

## R7. Adoption detection

- **Decision**: `git log --follow --diff-filter=A --format=%H%x00%aI%x00%cI -- <path>` at the
  anchor commit (via GitPython's `repo.git.log`); the earliest result is the adoption commit.
  Also record: whether the file still exists at the anchor; the deletion commit if any
  (`--diff-filter=D`); and the first commit in which the file content matches the skill
  heuristic (`git log -p --follow`, checked with the same patterns) when it differs.
- **Rationale**: `--follow` handles renames (FR-014); `%aI` gives ISO 8601 with timezone
  offset (Constitution V).
- **Alternatives**: GitSkills `first_commit_at` (no SHA, no timezone guarantee, only for
  sampled representatives).

## R8. Commit mining and analyzed versions

- **Decision**: `PyDriller` (`Repository(path, since, to, only_in_branch=default)`) to mine all
  commits in the window with author/committer dates (timezone-aware), message, merge flag, and
  modified files. Analyzed versions replicate OmniCCG's `select_commits` exactly (read from
  `omniccg/git_ops.py`): `repo.iter_commits(<end>, reverse=True)` from the anchor, sliced from the
  first selected merge, keeping commits with more than one parent — i.e., all merges reachable from
  the default branch, not only first-parent merges. Each commit is assigned to the interval
  (committer date of Mᵢ₋₁, committer date of Mᵢ] with `pandas.merge_asof(direction="forward")`, and
  the flag `is_ancestor_of_interval_end` (`git merge-base --is-ancestor`) records whether Mᵢ
  actually integrates it.
- **Rationale**: User decision to follow OmniCCG's selection unchanged. Replicating the same
  library call guarantees that the pipeline's versions equal OmniCCG's (checked per run). The
  ancestry flag keeps the precision lost by date-based intervals visible in the links.
- **Alternatives**: First-parent merges with topological intervals (more precise; rejected because
  it requires changing OmniCCG); mining only merges (loses the commit messages needed for FR-021).
- **Risk**: Repositories using squash merges have few or no merge commits and will be excluded by
  the ≥ 2 merges/window filter (FR-017a). The exclusion count is reported per language.

## R9. Clone detection for C, C#, Java, Python, PHP, Ruby

- **Decision**: OmniCCG's built-in NiCad integration (`nicad6 functions <lang>`, settings from van
  Bladel et al.) with `--language` matching the repository's primary language. OmniCCG
  (`/home/denis/phd/OmniCCG/OmniCCG-CLI`) supports `java`, `py`, `cs`, `rb` natively, with
  tree-sitter method names and per-language code cleaning. C (`c`) and PHP (`php`) require an
  OmniCCG extension by the authors (cleaning + tree-sitter grammars); the pipeline keeps them in
  the language list and marks their repositories `pending_language_support` until OmniCCG accepts
  the language (detected from `omniccg --help` choices).
- **Rationale**: One detector for all languages; function granularity matches OmniCCG's
  method-name + path tracking; no custom detection service needed.
- **Alternatives**: OmniCCG custom detection API for C/PHP (rejected: without tree-sitter grammars
  OmniCCG falls back to path + line overlap, weaker tracking); jscpd / PMD CPD (no function names).
- **Prerequisite**: OmniCCG installed (`./install.sh` compiles NiCad and installs TXL); NiCad and
  OmniCCG versions recorded in provenance.
- **Note**: OmniCCG skips files whose name contains "test"; genealogies cover production code.

## R10. OmniCCG adapter

- **Decision**: A `GenealogyExtractor` protocol in `dupskills.genealogy.base` with two
  implementations: `StubExtractor` (deterministic synthetic genealogies for tests) and
  `OmniCCGExtractor` (runs the `omniccg` console application as a subprocess). The extractor
  receives the ordered list of analyzed merge SHAs computed by the pipeline (R8) and writes an
  OmniCCG JSON config: `local_path` = the pipeline's clone (OmniCCG copies it into its work dir, so
  the clone is never modified), `from_a_specific_commit` = first SHA, `until` = last SHA,
  `merge_commit` = true, `language`, `clone_detector` = `nicad`, `output_path`, `work_dir`. It then
  parses `ccg_data.xml` (lineages → versions → classes → sources with `function_name` and hash)
  into `GenealogyObservation` rows and `ccg_metrics.xml` (clone density per version), and fails the
  repository if OmniCCG's version hashes differ from the requested list. Selection is by
  configuration (`genealogy.extractor: stub | omniccg`).
- **Rationale**: FR-018 and SC-009 — swapping the stub for OmniCCG touches only the adapter.
  OmniCCG supports `local_path`, `--from-commit`, `--until <hash>`, and `--merge-commit`, which
  together reproduce the study window exactly; one run per repository covers both the before and
  after windows, so lineages continue across the adoption boundary.
- **Alternatives**: Importing OmniCCG as a library (its API is the CLI; a subprocess keeps it
  isolated and versioned); calling OmniCCG from each script (couples stages to OmniCCG).
- **Note**: OmniCCG exits `0` without files when no clones are found; the adapter records the
  repository as `no_clones`, not as a failure.
- **Source of commit time and patterns**: The genealogy produced by OmniCCG is the primary source
  for each analyzed version's commit time and patterns. Every `<version>` element in
  `ccg_data.xml` carries `hash`, `date` (the commit's committer datetime in ISO 8601 with offset,
  from GitPython's `committed_datetime.isoformat()` in `omniccg/core.py`), `author`, `change`
  (Change pattern), and `evolution` (Evolution pattern). Whenever a later stage needs to know when
  a genealogy commit was made, or which Change/Evolution pattern occurred, it reads these values
  from the genealogy output (`data/interim/genealogies/`) instead of recomputing them. Git is used
  only to cross-check (`date` must equal the committer date of `hash`; mismatches fail the
  repository) and for commits that are not analyzed versions (commit mining, adoption).

## R11. Before/after comparison and statistics

- **Decision**: Per repository and period (before/after, 90-day symmetric windows), compute the
  FR-026 metrics; observations are assigned by the committer date of the analyzed merge commit.
  RQ2 analysis uses paired, non-parametric tests on repositories with complete windows:
  Wilcoxon signed-rank (`scipy.stats.wilcoxon`) with matched-pairs rank-biserial effect size,
  reported overall and per language, plus descriptive statistics for all repositories.
- **Rationale**: Small, skewed samples per language; paired design matches before/after within
  repository; exploratory study — tests are descriptive aids, not causal claims.
- **Alternatives**: Interrupted time series / difference-in-differences (needs a control group
  of non-adopting repositories — out of scope for this feature).

## R12. Data formats, provenance, data dictionaries

- **Decision**: CSV for tabular datasets; JSON Lines for records with long text (skill content,
  commit messages); each output `X` has a sidecar `X.meta.json` (script, package version,
  heuristic version, parameters, input file SHA-256, start/end timestamps, row counts). Column
  documentation as Frictionless Table Schemas (`docs/data-dictionary/<dataset>.schema.json`)
  validated in tests with the `frictionless` library.
- **Rationale**: Constitution I, IV; machine-checkable dictionaries satisfy SC-004.
- **Alternatives**: Parquet (not preferred by the constitution); prose-only dictionaries (not
  verifiable).

## R13. Checkpointing and failure isolation

- **Decision**: Unit-of-work outputs written atomically (temp file + `os.replace`): one file per
  repository under `data/interim/<stage>/`, and per-batch files for the database scan. A unit is
  done when its output exists; failures are appended to `data/interim/<stage>/failures.csv`
  with reason and traceback summary; `--rebuild` forces recomputation. Stage-level datasets are
  produced by concatenating unit files.
- **Rationale**: Constitution III; no extra framework needed.
- **Alternatives**: Workflow engines (Snakemake, Luigi, DVC pipelines) — more infrastructure than
  this linear pipeline needs; can be added later without changing scripts.

## R14. Configuration and secrets

- **Decision**: One YAML config (`config/config.yaml`, from `config/config.example.yaml`)
  loaded into a `pydantic-settings` model; any field overridable by environment variables
  (`DUPSKILLS_...`); `GITHUB_TOKEN` only from the environment / untracked `.env` (`python-dotenv`,
  loaded by pydantic-settings). The project `.env` already holds the token (copied from
  OmniCCG-CLI's `.env`, verified: 5,000 requests/hour) and is git-ignored. The token is used for
  authenticated HTTPS clones (via `GIT_CONFIG_*` environment variables setting an
  `http.extraheader`, no helper script, never embedded in remote URLs
  or logs) and for GitHub API calls (repository existence, default branch, renames).
- **Rationale**: Constitution XI (no hard-coded paths or credentials); validated config.
- **Alternatives**: argparse-only (long command lines, hard to record); hard-coded constants.

## R15. Testing and quality

- **Decision**: `pytest` with fixtures building a tiny SQLite database in GitSkills' schema and
  tiny Git repositories (via GitPython) with known histories; `StubExtractor` for genealogy;
  `ruff` for lint/format.
- **Rationale**: Each user story has an independent test (spec); fixtures make tests fast and
  offline.
- **Alternatives**: Testing against real repositories (slow, non-deterministic).
