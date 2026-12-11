# Exploratory analyses: before/after adoption in symmetric windows (feature 004)

These are exploratory analyses outside the main pipeline (scripts 10–19). They are not yet in
spec 004. Each one compares the same number of commits before and after the adoption commit:
k = min(commits before, commits after) per project, so the before window is points −k…−1 and the
after window is points 0…k−1. The message analyses (`message_terms.py`, `message_agent.py`) skip the
adoption commit, which only adds the skill: their after window is points 1…k, so both sides have
k commits, and the adoption commit is reported apart. In the 4 projects the before window is the shorter one, so k is
its full length (Cosmian/kms 253, vscode-sfdx-hardis 129, IHeartFiction 182).
`scylladb/coodie` was removed on 2026-12-11 (spec FR-007a): its before window was the first 3
days of a rewrite. The results in `results/` are for the 3 remaining projects.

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
| `pattern_tests.py` | `pattern_tests.csv` | same cut as `genealogy_born_in_window.py`; Fisher's exact test per project (Holm-corrected) and Cochran-Mantel-Haenszel pooled test (with Breslow-Day) of consistent vs inconsistent changes and addition vs subtraction, before vs after, at event and lineage level |
| `pack_inputs.py` | `*.jsonl.xz` next to the inputs | compresses the inputs for git (run after stage 12b or 14 changes) |
| `pack_stage14.py` | `data/processed/before_after/stage14_omniccg_0.90.tar.xz` (+ `.meta.json`) | replication package of stage 14: per project the provenance, configs, logs, MeClonDe pair files per commit and OmniCCG XML; not needed by the scripts here |
| `message_terms.py` | `message_terms_summary.csv`, `message_terms_hits.csv` | the skill duplication terms (`config/heuristics/skill_terms_v1.yaml`) applied to full commit messages; the adoption commit (point 0) is counted apart |
| `message_human.py` | `message_human_summary.csv`, `message_human_agreement.csv` | final message result: the researcher's labels of the 23 matched commits (`data/manual/commit_review/revisao_humano.csv`) per project and window, and their agreement with Claude's |
| `make_commit_review.py` | `data/manual/commit_review/` | the blind review sheet (without Claude's verdict) and one text file per full message |
| `message_agent.py` | `message_agent_labels.csv`, `message_agent_summary.csv`, `message_agent/` (prompts, raw CLI output, `run.json`) | the commits matched by `message_terms.py` (full windows, 23 commits) checked by Claude as true or false matches, same method as the skill labeling: one fresh tool-less `claude -p` session per commit, model `claude-opus-5-5`, prompt `config/prompts/commit_labeling_v1.md`; also the action (removes, introduces, other) and whether duplication is the main purpose. Needs the Claude Code CLI logged in; `--summary` rebuilds the tables from the stored output |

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
- **Final message result: the researcher's labels** (`message_human.py`, 2026-12-11). The
  researcher labeled all 23 keyword-matched commits (a census of the matches, not a sample),
  so Claude's labels (`message_agent.py`) are kept only as a note on agreement: 21 of 23 on
  "about duplication" (kappa 0.75), 7 of 23 on "main purpose" (kappa 0.05). In the symmetric
  windows (k commits on each side, adoption commits apart): 2 of 3 matches true before, 12 of 13
  after; duplication is a main purpose in 1 before and 12 after. Pooled over the 3 projects, true
  commits go from 2 of 564 to 12 of 564 (Fisher p = 0.012; per project not significant).
- Labeling rules (confirmed by the researcher): a commit is about duplication when the message
  says it removes, refactors, copies or detects duplicated source code; duplicate CI steps,
  runtime commands, UI or docs entries do not count. A squashed pull request is a set of several
  commits: one item dedicated to duplicated code (e.g. "refactor(pipeline): reuse the merge date
  sort helper instead of duplicating it") makes duplication a main purpose. Eight labels of the
  review sheet were changed to follow these rules (column `correction`).
- Commits without a keyword match (1,563) were not read: duplication work described in other
  words is missed (a limit of the keyword search, not of the review).
