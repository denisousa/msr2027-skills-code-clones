# `processed/curation/curation_summary.json`

Summary of one curation run (stage 8, feature 005).

| Key | Type | Meaning |
|---|---|---|
| `near_duplicate_threshold` | number | Word-set Jaccard at or above which two skills are near-duplicates |
| `total`, `kept`, `excluded` | integer | Skills in the curation and its decisions; `kept + excluded = total` |
| `reason_counts` | list | One entry per (`reason`, `source`) with the number of `skills` |
| `closest_below` | object or null | Highest Jaccard below the threshold among skills without a manual exclusion: `jaccard`, `n_a`, `n_b` |
| `closest_above` | object or null | Lowest Jaccard at or above the threshold among the same skills |
| `groups` | list | Rows of `near_duplicate_groups.csv` |

The generation time, inputs (with SHA-256) and parameters are in the `.meta.json` sidecar.
