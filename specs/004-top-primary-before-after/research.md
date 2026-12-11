# Research: Before/After Clone Genealogy of the Top 10 Primary Projects

**Feature**: `004-top-primary-before-after` | **Date**: 2026-12-10

Each item records a decision, the reason for it, and the alternatives considered. Facts about
OmniCCG were checked in `/home/denis/phd/OmniCCG/OmniCCG-CLI` at commit `7342c36`.

## R1. Place in the pipeline and input skills

- **Decision**: Scripts `10_` to `19_` of the main sequence (`scripts/`), code in a new package
  `src/dupskills/before_after/`. Script `8_` is the curation of feature 005, and `9_` the qualitative coding sheets, which also read its kept list.
  Script 10 reads 005's list of kept skills (`data/processed/curation/kept_skills.csv`) (005 FR-009). Projects whose skill was excluded as
  `near_duplicate` join through the group's representative (005 FR-012).
- **Rationale**: Constitution XI requires each script to read only lower-numbered outputs. 005
  requires 004 to read its curated list instead of all 62 primary skills.
- **Alternatives**: Reading the RQ1 labels directly (FR-001 as written on 2026-11-24). Rejected
  because it would ignore 005. As a consequence, 004 cannot run before 005 is implemented.

## R2. Reuse of the 002 code

- **Decision**: Move `repos.py` (clone, default branch, adoption) and `genealogy/` (adapter
  contract, stub, OmniCCG parser) from `src/dupskills/experiments/primary_quarterly/` to
  `src/dupskills/`. The old module paths keep one-line re-exports, so 002's scripts and tests
  still run unchanged. 004 adds the MeClonDe and `every_days` options to the adapter.
- **Rationale**: Adoption detection and lineage parsing are already tested. Constitution XIII
  forbids duplicating them.
- **Alternatives**: Importing from `experiments/`. Rejected because the main pipeline would
  depend on an experiment package. Copying the modules was rejected for the same reason as above.

## R3. Version sampling (FR-011, FR-012)

> **Revised 2026-12-10 and 2026-12-11**: the 30-day sampling below is replaced by analyzing
> every commit (spec FR-012). The bounds `S` and `U` are still computed as below. Stage 12b
> lists every commit of `repo.iter_commits(HEAD, since, until)` (default-branch history, merges
> included) in `window_commits.csv` and in one `commits/<owner>__<name>.txt` per project, and
> OmniCCG receives that list with `--commits` (OmniCCG spec 017), so the pipeline and OmniCCG
> analyze the same commits. The baseline is the last commit before the adoption commit. There
> are no `no_commits` points and nothing is carried forward, so the verification and the
> "explicit list" alternative below no longer apply.

- **Decision**: Use one OmniCCG run per project and threshold, with `--since S`,
  `--until U` and `--every-days 30`:
  - `n = floor(D / 30)`, where D is the skill age in days (cut-off − adoption);
  - `S = date(adoption) − 30·n` and `U = date(adoption) + 30·n − 1 day`, in UTC.

  OmniCCG counts its windows from `since`. The boundary between the n before-intervals and the
  n after-intervals therefore falls exactly on the adoption day. In each 30-day window it
  analyzes the last commit. The last before-window version is the baseline. The incomplete
  remainder (`D − 30·n`) is dropped from both windows (FR-012).
- **Boundary detail**: OmniCCG works with UTC dates. Commits made on the adoption day before
  the adoption commit fall in the first after-interval, so they are never part of the baseline.
  The pipeline records how many such commits each project has (usually 0) and reports them.
- **Verification**: The pipeline also computes the expected versions itself, as 002 did
  (`quarters.py`), and compares them with OmniCCG's `timeline` output.
  - A window with no commits is marked `no_commits`.
  - Its metrics are carried forward from the previous version and flagged.
  - Carried-forward points never count toward the time-series minimum (FR-030).
- **Alternatives**:
  - Two runs (before and after). Rejected because genealogies spanning adoption would be cut
    in two.
  - Passing an explicit list of commits. Rejected because OmniCCG has no such option.

## R4. Detector settings (FR-013, FR-013a, FR-014)

> **Revised 2026-12-11** (spec, *Clarifications*, session 2026-12-11): the comparator is
> `ollama-cosine` with `qwen3-embedding:8b-q4_K_M`, served by a local Ollama, and the threshold is
> an explicit 0.90 with no sensitivity runs. Unit, normalization, `min_lines` and `review` are
> unchanged. This is one run per project. The adapter also records the threshold MeClonDe used,
> its source (`explicit`) and the embedding model digest, and fails if the threshold differs
> from the config. Embeddings are computed on the local machine, so no code leaves it. Reason:
> in a pilot, the calibrated 0.7441 put 83–94% of the methods in clone classes; 0.90 put 40–60%.
> 0.90 is not calibrated, and MeClonDe's thresholds were not validated for Rust or TypeScript.
> The original decision follows.

- **Decision**: Use OmniCCG's `meclonde` section with these settings:
  - `unit: methods`, `normalization: raw`, `min_lines: 5`, `review: none`;
  - `comparator: char-ngram-dice` (present in `meclonde/measures.py`);
  - `threshold` set to 0.598 (main run), 0.4676 and 0.75 (sensitivity runs).

  This means three runs per project, each with its own output folder. The adapter writes the
  config, runs OmniCCG, and records the OmniCCG commit, the MeClonDe version, and a hash of the
  settings.
- **Rationale**: This is the setting chosen in the 2026-11-24 clarifications. The comparator
  runs offline, so no source code leaves the machine.
- **Language codes**: OmniCCG's MeClonDe accepts `c, cs, java, py, js, rs, ts`. A project whose
  main language is outside this list is excluded as `unsupported_language`. This is a technical
  exclusion, not a language criterion (FR-006).

## R5. Unit of analysis: lineage

- **Decision**: In OmniCCG, a lineage is the history of one clone class; lineages that come
  from the same origin share a `genealogy` id. Every measure in FR-023 to FR-029 uses the
  lineage as its unit, and "genealogy" in the spec means a lineage. The `genealogy` id is kept
  so that splits can be grouped.
- **Rationale**: OmniCCG assigns change patterns and death labels per lineage.

## R6. Class changes (FR-023)

- **Decision**: OmniCCG's `GetPattern` labels each version of a lineage `Same`, `Consistent` or
  `Inconsistent` against its previous version. A class change is a version with `Consistent` or
  `Inconsistent`. It belongs to the window of its own version, so the change from the baseline
  to the first after-version counts as an after change.
- **Note**: OmniCCG already gives a per-lineage category (`classify_lineage_change_category`),
  but it is not used. FR-023 counts changes, not lineages.

## R7. Endings (FR-024)

- **Decision**: OmniCCG's death labels (`taxonomy.py`, from "Revisiting Code Clone
  Genealogies") are mapped to the spec's ending classes:

  | OmniCCG `death` | Ending class |
  |---|---|
  | `Complete-Removal`, `Partial-Removal` | `fragments_removed` |
  | `Death-Complete-Modification`, `Death-Partial-Modification` | `diverged` |
  | `Complete-Removal-Modification`, `Partial-Removal-Modification` | `fragments_removed` |
  | `Unclassified` | `ended_unknown` |
  | `None` (alive at the window end) | `censored` |

  The original label is always stored next to the mapped class.
- **Rationale**: Removal-Modification deaths involve deleting at least one copy, which is the
  refactoring signal the measure looks for. Because the original label is kept, a sensitivity
  table can treat these deaths as `diverged`.
- **Window rule**: A lineage that dies in the after window is `censored` in the before window
  and gets its ending in the after window. `subtraction` and `addition` are counted from each
  version's `evolution` attribute (FR-024, FR-025).

## R8. Lifetime and censoring (FR-027)

- **Decision**:
  - **Cohort**: the survival cohort of a window is the lineages *born* in it, meaning their
    first version is after the window's first analyzed version and at or before its last one.
    Lineages already present at the first before-version have an unknown birth (left
    truncation). They are excluded from the survival curves and their count is reported.
  - **Lifetime**: days from the birth version to the death version, or to the window's end
    version if the lineage is still alive (censored). For the before window, the end version is
    the baseline.
  - **Example**: a lineage born before adoption and alive at adoption is in the before cohort,
    censored at the baseline, and not in the after cohort (US5 scenario 5).
  - **Statistics**: lifelines `KaplanMeierFitter` (median, or "not reached") and `logrank_test`.
    The log-rank result is descriptive, one per project.
- **Alternatives**: Counting left-truncated lineages from the window start. Rejected because it
  would shorten before-window lifetimes artificially.

## R9. Late propagation (FR-026)

- **Decision**: A lineage has late propagation in a window when it has an `Inconsistent`
  version followed by a `Consistent` version later in the same window. The first such pair of
  versions is recorded. Counting is per lineage, with each lineage counted at most once per
  window. (Until 2026-12-10 this was reported as a lower bound, because 30-day sampling could
  merge a divergence and its fix into one observed change. Every commit is now analyzed, so the
  caveat was removed from spec FR-026 on 2026-12-11.)
- **Alternatives**: Barbour et al.'s token-level re-synchronization. Rejected because it needs
  every commit, not sampled versions.

## R10. Agent commits (FR-028, FR-029)

- **Decision**:
  - **Commit set**: with GitPython, every non-merge commit reachable from the default branch
    whose committer time is in [S, U]. Merges are left out, which also removes merge commits
    that only repeat trailers.
  - **`co_author_trailer` rule**: a `Co-authored-by:` line (case-insensitive) whose name or
    e-mail matches the agent list in the config. Defaults:
    - names: Claude, Copilot, Cursor, Codex, Devin, Gemini, Aider, Windsurf, Amazon Q;
    - e-mail domains: `anthropic.com`, and the `noreply` addresses of the agent services listed
      in the config.
  - **`skill_mention` rule**: the frontmatter `name` of one of the project's primary skills, or
    its folder name, appears in the message as a whole word (case-insensitive).
  - **Files**: the files a commit changed, taken from the diff with its first parent.
  - **Touched**: a class change between versions v(i−1) and v(i) is `agent_touched` when some
    agent commit with committer time in (v(i−1), v(i)] changed a file that holds one of the
    lineage's fragments, at v(i) or at v(i−1).
- **Rationale**: Trailers are the only standard, machine-readable sign of an agent. Matching the
  skill name also catches commits whose message mentions the skill.
- **Alternatives**: Author names or bot accounts. Rejected because agents usually commit under
  the developer's own name.

## R11. Precision sample (FR-013b, FR-031)

> **Revised 2026-12-11, design pending**: there are no sensitivity runs, so the 0.4676 run and
> the bands below do not exist. The sample is drawn from the pairs of the 0.90 run. Its strata and
> size are still to be decided with the researcher (handover, next step 3). It MUST cover pairs
> that share a signature, such as an abstract method and its implementation (spec, session
> 2026-12-11). The original decision follows.

- **Decision**:
  - **Source**: for each analyzed version, OmniCCG writes the MeClonDe pairs to
    `meclonde-pairs-<sha>.json`. The sample is drawn from the pairs of the 0.4676 run, which
    include the pairs of the stricter thresholds.
  - **Sample**: distinct pairs are stratified by score band, [0.4676, 0.598), [0.598, 0.75) and
    [0.75, 1]. Ten pairs per band and project are drawn with seed 2026.
  - **Labels**: the human labels go in `data/manual/clone_precision/<coder>.csv`, kept apart
    from the detections (Constitution VI).
  - **Estimate**: precision at each threshold is the band precisions weighted by the share of
    pairs in each band at or above that threshold, with a Wilson 95% confidence interval.
- **Rationale**: One sample gives a precision estimate for all three thresholds.
- **Alternatives**: Three separate samples, one per threshold. Rejected because it triples the
  manual work.

## R12. Statistics and libraries

- **Paired test (FR-018)**: SciPy `wilcoxon`, with the matched-pairs rank-biserial effect size.
  It runs only with at least 5 comparable projects (as in 002's `adoption_compare.py`).
- **Interrupted time series (FR-030)**: statsmodels OLS with
  `y ~ time + after + time_since_adoption`. The coefficients of `after` (level change) and
  `time_since_adoption` (slope change) are reported with 95% CIs. It runs only with at least 4
  analyzed versions per window.
- **New dependencies**: `lifelines` and `statsmodels` (Constitution XII). matplotlib is already
  a dependency, for the figures.

## R13. Activity rule and commit counts (FR-007)

- **Decision**: Count the same non-merge commits as R10, by committer time, in
  [adoption − D, adoption) and [adoption, cut-off], leaving out the adoption commit.
- **Note**: The feasibility snapshot (4 eligible projects) was computed outside the pipeline.
  The pipeline recomputes it and reports any difference.

## R14. Pinning and provenance (FR-002, FR-022)

- **Decision**: Script 10 copies the curated list and the RQ1 label file it used to
  `data/interim/before_after/pinned/`, with their SHA-256. Every later script reads only the
  pinned copies. Every output has the usual `.meta.json` sidecar. Each project is one unit of
  work, with `failures.csv` and `--rebuild` as in 002.

## R15. Adoption commit and copied skill files (found during implementation, 2026-12-10)

- **Decision**: The introduction of a skill path follows renames but stops at a copy.
  `git log --follow` treats a new file that is a near-copy of an existing one (status `C`) as
  the continuation of that file, so a skill copied from another skill would get the other
  file's introduction date. `dupskills.repos.path_history` cuts the history at the copy and
  counts it as the addition of the path. 004 uses it (`follow_copies=False`); 002 keeps git's
  behaviour so that its outputs are reproducible.
- **Rationale**: Projects often hold the same skill in several folders (for example
  `.claude/skills` and `.github/skills`). Adoption is still the earliest of those additions.
