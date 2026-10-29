# Contract: Manual Validation Files

Applies to skills (`interim/validation/skills/`) and commits (`interim/validation/commits/`).

## Files

| File | Written by | Edited by |
|---|---|---|
| `items.csv` | script 3 / 11 | nobody |
| `reviewer_1.csv`, `reviewer_2.csv` | script 3 / 11 (blank decisions) | reviewers 1 and 2 |
| `reviewer_3.csv` | script 4 / 12 (disagreements only) | reviewer 3 |
| `guide.md` | authors | authors (labeling guide with examples) |

Scripts never overwrite a reviewer file that already contains decisions; they only create it if
absent.

## Reviewer sheet columns

| Column | Filled by | Notes |
|---|---|---|
| item_id | script | |
| link | script | GitHub URL of the skill file / commit |
| context | script | Skills: name, description, match snippets. Commits: message, files changed |
| reviewer_id | reviewer | Initials or code |
| decision | reviewer | Skills: `primary`, `secondary`, `not_relevant`. Commits: `duplication_related`, `not_duplication_related` |
| comment | reviewer | Optional |
| decided_at | reviewer | ISO 8601 date |

Full skill content is provided alongside in `interim/validation/skills/content/<item_id>.md`.

## Consolidation rules

1. Reject a run (exit 1) if a sheet has unknown decision values or duplicate `item_id`s.
2. R1 = R2 → `final_decision` = that value, `origin = agreement`.
3. R1 ≠ R2 → item written to `reviewer_3.csv`; when R3 decides, `origin = tie_break`.
   For skills, R3 may choose any of the three labels.
4. Agreement (Cohen's kappa; linear-weighted for skills) is computed on R1 vs. R2 for all items
   with both decisions and written to `agreement.json` with counts and a confusion matrix.
