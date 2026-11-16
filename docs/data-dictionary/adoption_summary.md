# `adoption_summary.json`

Written by `scripts/22_compare_adoption.py` to `data/processed/primary_quarterly/`.

| Key | Type | Meaning |
|---|---|---|
| `start`, `end` | string | Analysis boundaries (`primary_quarterly.start/end`), ISO 8601 with offset |
| `quarters` | array | Quarter labels analyzed (`2025-Q1` … `2026-Q3`) |
| `min_comparable_for_test` | integer | Minimum comparable repositories for the paired test |
| `interpretation` | string | Always `descriptive association` (no causal claims, FR-018) |
| `results` | array | One entry per language (plus `all` when several) and metric |

Each `results` entry:

| Key | Type | Meaning |
|---|---|---|
| `language` | string | GitHub language, or `all` |
| `metric` | string | `n_clone_classes`, `n_fragments`, `cloned_loc`, or `clone_ratio` |
| `n_repositories` | integer | Repositories with a comparison row |
| `n_comparable` | integer | Repositories with values before and after adoption |
| `decreased`, `increased`, `unchanged` | integer | Comparable repositories per direction of the median |
| `test` | string | `wilcoxon` (two-sided signed-rank on median before vs. after) |
| `test_status` | string | `run`, `not_run_insufficient_n`, or `not_run_no_differences` |
| `statistic`, `p_value` | number/null | Wilcoxon result when run |
| `effect_size_rank_biserial` | number/null | Matched-pairs rank-biserial of `after − before` (negative: decrease) |
| `min_comparable_for_test` | integer | Copy of the threshold |
