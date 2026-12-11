# Exploratory analyses: before/after adoption in symmetric windows (feature 004)

These are exploratory analyses outside the main pipeline (scripts 10–19). They are not yet in
spec 004. Each one compares the same number of commits before and after the adoption commit:
k = min(commits before, commits after) per project, so the before window is points −k…−1 and the
after window is points 0…k−1. In the 4 projects the before window is the shorter one, so k is
its full length (Cosmian/kms 253, vscode-sfdx-hardis 129, IHeartFiction 182, coodie 63).

Inputs (stage 14 and 12b outputs, threshold 0.90): `data/processed/before_after/versions.csv`,
`observations.jsonl` and `data/interim/before_after/window_commit_messages.jsonl`.

The two JSON Lines files are git-ignored, but their xz copies are committed
(`observations.jsonl.xz`, 2.0 MB for 408 MB; `window_commit_messages.jsonl.xz`, 0.4 MB). When
an original is missing, the scripts read the `.xz` copy. A fresh clone therefore runs all the
analyses below without cloning the projects or rerunning stage 14. `pack_inputs.py` rebuilds the
copies from the originals (about 2 minutes). Each `.xz.meta.json` holds the SHA-256 of the
original, and the script checks the round trip.

| Script | Output in `results/` | What it measures |
|---|---|---|
| `genealogy_all_lineages.py` | `genealogy_all_lineages.csv` | genealogy events of every lineage present in each window |
| `genealogy_born_in_window.py` | `genealogy_born_in_window.csv` | only lineages born in each window, and only their events in that same window; lineages present at the first analyzed commit (unknown birth) are left out |
| `pack_inputs.py` | `*.jsonl.xz` next to the inputs | compresses the inputs for git (run after stage 12b or 14 changes) |
| `message_terms.py` | `message_terms_summary.csv`, `message_terms_hits.csv` | the skill duplication terms (`config/heuristics/skill_terms_v1.yaml`) applied to full commit messages; the adoption commit (point 0) is counted apart |

Run from this folder, with the project environment:

```sh
uv run python genealogy_all_lineages.py
uv run python genealogy_born_in_window.py
uv run python message_terms.py
```

## Notes and limits (2026-12-11)

- `consistent_share` = consistent ÷ (consistent + inconsistent) class changes.
- The before window starts at the first analyzed commit, so the change into that commit is not
  seen; the after window includes the change from the baseline to the adoption commit.
- Counts are small (often under 10 changes per window); the detector's precision at 0.90 is not
  yet measured (FR-013b); there is no control group. Read the results as descriptive.
- The message heuristic was built for `SKILL.md` files, not commit messages. Many commits in
  Cosmian/kms and vscode-sfdx-hardis are squashed PRs whose body lists dozens of items, so one
  matching item counts as a whole commit. Planned fixes: count message items instead of
  commits, and check whether the genealogy shows an effect (death, subtraction, consistent
  change) at the matching commits.
- A manual reading of the 18 non-adoption hits (in the conversation, not a formal coding) judged
  2 before and 12 after to be about code duplication; the others were duplicate UI commands,
  duplicate runtime calls, or duplicate CI steps.
