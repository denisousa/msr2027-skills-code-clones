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

Every dataset has a `.meta.json` provenance sidecar. Nothing in this folder is edited by hand,
except reviewer sheets under `interim/validation/`. The folder is git-ignored; see
`docs/reproduce.md` to regenerate it.
