# Contract: Manual Validation Files

Applies to skills (`interim/validation/skills/`) and commits (`interim/validation/commits/`).

## Files

| File | Written by | Edited by |
|---|---|---|
| `items.csv` | script 3 / 11 | nobody |
| `human.csv` | script 3 / 11 (blank decisions) | the human reviewer (an author) |
| `agent.csv` | script 3 / 11 (blank decisions) | the agent reviewer (AI agent, Claude) |
| `disagreements.csv` | script 4 / 12 (both labels and comments) | nobody |
| `guide.md` | authors | authors (labeling guide with examples) |

Scripts never overwrite a reviewer file that already contains decisions; they only create it if
absent.

## Reviewer sheet columns

| Column | Filled by | Notes |
|---|---|---|
| item_id | script | |
| link | script | GitHub URL of the skill file / commit |
| content_path | script | Local file with the full skill text (`content/<item_id>.md`) |
| matched_terms | script | Heuristic term ids that matched, `; `-separated |
| matched_text | script | Exact text each term matched, `; `-separated |
| decision | reviewer | Skills: `primary`, `secondary`, `not_relevant`. Commits: `duplication_related`, `not_duplication_related` |
| comment | reviewer | Optional for the human; the agent always writes a one-line rationale |

Full skill content is provided alongside in `interim/validation/skills/content/<item_id>.md`.

The file name identifies the reviewer, so the sheets carry no reviewer or date columns. The
agent's model id is set in `validation.agent_model` (config) and written to `agreement.json`
and the `.meta.json` provenance of the final decisions.

## Consolidation rules

1. Reject a run (exit 1) if a sheet has unknown decision values or duplicate `item_id`s.
2. Exit 1 while either sheet has a blank decision (the message lists pending counts per reviewer).
3. Human = agent → `final_decision` = that value, `origin = agreement`.
4. Human ≠ agent → `final_decision` = the human's label, `origin = human_decision`; the item is
   listed in `disagreements.csv`. There is no third reviewer.
5. Agreement (Cohen's kappa; linear-weighted for skills) is computed on human vs. agent for all
   items and written to `agreement.json` with counts and a confusion matrix
   (`rows_human_cols_agent`).

## Independence

The two sheets are filled independently: the agent labels `agent.csv` without reading
`human.csv`, and the human does not open `agent.csv` before finishing `human.csv`.
