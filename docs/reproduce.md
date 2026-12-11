# Reproducing the pipeline

All stages are numbered scripts in `scripts/`, run from the repository root with
`uv run python scripts/<n>_<name>.py [--config config/config.yaml] [--rebuild] [--only owner/name]`.
Common options, exit codes (`0` ok, `2` some units failed, `1` fatal), resume behavior, and
`failures.csv` logs are described in `specs/001-duplication-skills-genealogy/contracts/cli.md`.

## Prerequisites

- Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/); `uv sync` installs every dependency.
- `config/config.yaml` copied from `config/config.example.yaml` and adjusted.
- `GITHUB_TOKEN` in the environment or in an untracked `.env` (cloning and OmniCCG's author lookup).
- The GitSkills database at `paths.database` (read-only).

## Feature 001 — stages 1–4 (RQ1)

| Script | Output | Runtime |
|---|---|---|
| `1_extract_population.py` | `data/interim/population.csv` | ~1 min |
| `2_apply_skill_heuristic.py` | `data/interim/skill_candidates.jsonl` | minutes |
| `3_build_skill_validation.py` | `data/interim/validation/skills/` | seconds |
| `4_consolidate_skill_validation.py` | `data/processed/skill_decisions.csv` | seconds |

## Feature 003 — agent labeling of the remaining candidates (stages 5–7)

Specification: `specs/003-agent-label-candidates/`. Prerequisites: stages 1–4; the Claude Code
CLI (`claude`) logged in; the `agent_labeling` config section (model must equal
`validation.agent_model`; budget `budget_usd`).

| Script | Output | Runtime |
|---|---|---|
| `5_estimate_agent_error.py` | `data/processed/agent_error.json`, `agent_error_items.csv` | seconds |
| `6_label_remaining_candidates.py [--dry-run] [--limit N] [--workers N] [--batch-size N] [--new-version]` | `data/interim/agent_labels/` (`run_manifest.json`, `raw/`, `responses/`, `attempts.csv`, `ledger.csv`, `labels.csv`) | ~4–5 h for 31,122 items with 8 workers |
| `7_build_rq1_labels.py [--bootstrap N] [--seed S]` | `data/processed/rq1_labels.csv`, `rq1_counts.csv`, `primary_ranking.csv` | ~1 min |

Script 6:

- Calls `claude -p` once per item, exactly as the validation's agent reviewer (same model,
  prompt `config/prompts/skill_labeling_v1.md`, no tools, fresh session); it first checks that
  the prompts of the 380 validated items are identical to the validation's.
- Is resumable: an item with a valid response is never sent again; failed or invalid items are
  retried up to `max_attempts`. Ctrl-C finishes the calls in flight and records
  `stop_reason = interrupted`; rerun to continue.
- Stops before a batch that would exceed `budget_usd` (`stop_reason = budget`, exit code 2).
  `--dry-run` prints the projected total cost without calling the agent; `--limit N` labels at
  most N items (smoke run).
- Costs are the list prices reported by the CLI (`total_cost_usd`). When the CLI runs on a
  Claude subscription, the run stops with `stop_reason = usage_limit` (exit code 2) as soon as
  the subscription's usage limit refuses a call; refused calls are not counted as attempts.
  Rerun after the limit resets to continue.

## Curation of the primary skills (stage 8)

Prerequisites:

- `data/interim/all_62_primary/` (`_index.csv` and one file per skill). This folder was
  assembled on 2025-11-25, before the numbered scripts covered it; it is the numbering (`n`)
  every researcher uses.
- `data/processed/primary_ranking.csv` listing all 62 primary skills (re-run stage 7 if it
  still lists 38). The stage stops and lists the missing skills otherwise.
- `config/curation/manual_exclusions.csv`: the researcher's manual exclusions (`item_id, n,
  reason, comment`; reasons `too_short`, `empty_sections`, `non_english`). It is the only
  hand-edited input and is versioned in git.

| Script | Output | Runtime |
|---|---|---|
| `8_curate_primary_skills.py` | `data/processed/curation/` (`curation_decisions.csv`, `curation_reasons.csv`, `similarity_pairs.csv`, `near_duplicate_groups.csv`, `kept_skills.csv`, `curation_summary.json`) | seconds |

- Computes the word-set Jaccard index (`\w+`, lower-cased, on the body without frontmatter) of
  every pair of skills, and groups skills at or above `curation.near_duplicate_threshold`
  (0.50) among those without a manual exclusion; each group keeps the member with the most
  stars (then the smallest `item_id`).
- Expected on the current data: groups {01, 04, 19} (01 kept) and the manual-only group
  {09, 34, 48}; 8 skills excluded (04, 09, 19, 29, 34, 47, 48, 53) and 54 kept; closest
  values to the threshold 0.399 (03↔05) and 0.639 (01↔04).
- Deterministic: rerunning with the same inputs gives identical outputs.

## Qualitative coding sheets (stage 9)

Prerequisite: the outputs of stage 8 (`kept_skills.csv`, `curation_reasons.csv`,
`curation_decisions.csv`).

| Script | Output | Runtime |
|---|---|---|
| `9_build_coding_sheets.py [--seed S] [--rebuild]` | `data/interim/coding/` (`coding_assignments.csv`, `coding_exclusions.csv`, `coding_<coder>.csv`, `consensus_<a>_<b>.csv`, `codebook.csv`) | seconds |

- Codes only the skills kept by stage 8; `coding_exclusions.csv` lists every excluded skill,
  one row per reason.
- Orders the 54 kept skills at random (seed 2027), into rounds of 10 and then 6 skills, and
  assigns each skill to a rotating pair of coders (18 skills per pair, 36 per coder).
- Each coder fills `coding_<coder>.csv` independently (excerpt and code per skill and
  dimension). Then each pair fills `consensus_<a>_<b>.csv`, choosing the best of the two
  extractions (`best`: a coder's name, or `nova`) and recording `origin` (`acordo` or
  `discussao`).
- The coder sheets, consensus sheets and the codebook are edited by hand: an existing file is kept unless
  `--rebuild` is given.

## Feature 004 — selection of the before/after projects (stages 10–12b)

Prerequisites: stage 8's `data/processed/curation/` (kept list and decisions), stage 7's
`data/processed/rq1_labels.csv`, the GitSkills database, and network access to GitHub (a
`GITHUB_TOKEN` in `.env` avoids rate limits). Settings are in the `before_after` section of the
config: the fixed cut-off (2026-11-24T00:00:00Z), 30-day intervals, at least 10 commits per
window, and the top 10 by stars.

| Script | Output | Runtime |
|---|---|---|
| `10_list_primary_projects.py` | `data/interim/before_after/candidates.csv` (status `listed`), `pinned/` (inputs with SHA-256) | seconds |
| `11_clone_projects.py` | clones in `paths.repos_dir` (shared with 002), `clone_log.csv`, `failures.csv` | minutes; resumable |
| `12_select_projects.py` | `adoption.csv`, `candidates.csv` (rules, status, rank), `selection_summary.json` | minutes |
| `12b_list_window_commits.py` | `window_commits.csv`, `window_commit_messages.jsonl` (full messages), `commits/<owner>__<name>.txt` (OmniCCG `--commits` lists) | seconds |

- Stage 10 lists the projects holding a `SKILL.md` copy of a kept skill; copies of a skill
  excluded only as a near-duplicate join through its representative.
- Stage 11 exits with code 2 when some project cannot be cloned; rerunning retries only those.
- Stage 12 finds the adoption (earliest primary-skill commit before the cut-off), the windows
  and commit counts, then applies the rules in order: reachable, not a fork, has source, language
  supported by MeClonDe, adoption known, lifetime, at least one full interval, activity, and
  commits in every before-interval (FR-007a, `require_active_before_intervals`). The
  summary reports the counts per reason and the shortfall below 10; no rule is relaxed.
- Stage 10 applies the main-language corrections of `config/before_after/language_overrides.csv`.
- Stage 12b lists every commit OmniCCG analyzes in the selected projects' windows (merges
  included); OmniCCG reads the lists with `--commits` (OmniCCG spec 017). It also writes the
  full message of each of these commits (subject, body and trailers) to
  `window_commit_messages.jsonl`. This file is not committed; rerun stage 12b to rebuild it from
  the clones.
- The outputs of stages 10–12b are committed (see `data/README.md`), so the experiment continues
  without the GitSkills database: clone the selected projects with
  `11_clone_projects.py --rebuild --only <owner/name>` and go on from stage 14.

## Separate experiments

- Quarterly clone genealogies of primary-skill repositories (feature 002, stages 16–22):
  `experiments/primary_quarterly/README.md`. Its scripts live in
  `experiments/primary_quarterly/scripts/` and need the `primary_quarterly` config section:

```yaml
primary_quarterly:
  start: "2025-01-01T00:00:00Z"
  end: "2026-09-30T23:59:59Z"
  period: quarterly
  min_comparable_for_test: 5
```
