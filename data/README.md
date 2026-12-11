# Data

The pipeline keeps three layers apart (FR-028):

- `raw/`: inputs never modified by the pipeline: the GitSkills database
  (`agent_skills_release.db`) and cloned repositories (`repos/`).
- `interim/`: outputs of intermediate stages, including per-unit checkpoints and reviewer sheets (`human.csv`, `agent.csv`).
  `interim/primary_quarterly/` holds the outputs of the separate experiment
  `experiments/primary_quarterly/` (scripts 16–21: repositories with
  primary skills, clones, adoption, quarterly versions, genealogies, per-quarter metrics).
- `processed/`: final datasets used to answer RQ1 and RQ2.
  `processed/primary_quarterly/` holds that experiment's comparison, final dataset, funnel, and figures.

Exception: the selection outputs of feature 004 (`interim/before_after/candidates.csv`,
`clone_log.csv`, `adoption.csv`, `selection_summary.json`, `window_commits.csv`, the
`commits/*.txt` OmniCCG lists, and their sidecars) are committed with `git add -f`, so the
experiment can continue on another machine without the GitSkills database. So is the stage 14
summary `processed/before_after/versions.csv` (with its sidecar). `observations.jsonl` (408 MB)
and `interim/before_after/window_commit_messages.jsonl` are committed only as xz copies
(`*.jsonl.xz`, 2.0 MB and 0.4 MB, with a `.xz.meta.json` holding the original's SHA-256; built
by `experiments/before_after_exploratory/pack_inputs.py`; `xz -dk <file>` restores them). The raw
OmniCCG output is not committed. The exploratory analyses of
`experiments/before_after_exploratory/` keep their small result tables in that folder.

Every dataset has a `.meta.json` provenance sidecar. Nothing in this folder is edited by hand,
except reviewer sheets under `interim/validation/`. The folder is git-ignored; see
`docs/reproduce.md` to regenerate it.
