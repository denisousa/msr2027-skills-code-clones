# Contract: Genealogy Adapter — Period Selection

Extends 001 `contracts/genealogy-adapter.md`. Everything there still holds; this file lists
only the changes. Requires OmniCCG with `--since`/`--period` (commit `910ea80` or later of
`/home/denis/phd/OmniCCG`).

## `GenealogyRequest` changes

| Field | Type | Meaning |
|---|---|---|
| selection | `merge` \| `period` | New. `merge` = 001 behavior; `period` = OmniCCG calendar periods |
| since, until | date (`YYYY-MM-DD`, UTC) | New, for `period`: `2025-01-01`, `2026-09-30` |
| period | `quarterly` | New, for `period` |
| versions | list[str] | Expected SHAs, oldest first, computed by the pipeline's replica of OmniCCG's selection (research Q6); used only for verification |

`GenealogyObservation` renames `merge_sha` → `version_sha` (the reader accepts both) and adds
`quarter`, `selection`, `birth_type`, `death_type`.

## OmniCCG extractor, `selection = period`

- Writes the OmniCCG JSON config: `local_path`, `since`, `until`, `period`, `language`,
  `clone_detector: nicad`, `output_path`, `work_dir`; no `merge_commit`, `fixed_leaps`,
  `from_a_specific_commit`, or `days_prior`.
- Before running, checks that `omniccg --help` lists `--period`; otherwise raises
  `GenealogyError("installed OmniCCG lacks --period")`.
- After running, reads `githistory.txt` (lines `<quarter> <sha7> ...`) and `version@hash` in
  `ccg_data.xml`; raises `GenealogyError` if they differ from `request.versions`, and maps each
  version to its quarter label.
- Records the OmniCCG git SHA and version in every observation's provenance.
- Exit code and `no_clones` handling as in 001.
- The OmniCCG config also carries `git_repository` (the GitHub URL): OmniCCG requires it and
  `GITHUB_TOKEN` even with `local_path`, because it looks up every commit author on GitHub.
  `local_path` is a top-level key, not part of `user_settings`.
- After `extract`, the extractor exposes `density: dict[sha, float]` (clone density per version
  from `ccg_metrics.xml`, forward-filled where OmniCCG dropped repeated values); the stub's is
  empty. Script 20 stores it in `genealogy_runs.csv`.

## Acceptance

001's contract tests parametrized with `selection = period` on a fixture repository with commits
spread over 7 quarters, including a quarter with no commits and a commit merged from a side
branch; checks: versions equal the replica, one version per quarter with commits, quarter labels
correct, deterministic output.
