# Data Model: Curation of the 62 Primary Duplication Skills

**Feature**: `005-primary-skill-curation` | **Date**: 2026-12-10

All outputs are CSV or JSON in `data/processed/curation/`. Each has a `.meta.json` provenance
sidecar and a Frictionless schema in `docs/data-dictionary/`. Lists inside a cell are joined
with `;`.

## Inputs

### Primary Skill — `data/interim/all_62_primary/_index.csv` and `<file>`

Columns used: `n`, `file`, `item_id`, `repo`, `path`, `origin`, `stars`, `link`. `commit_sha`
and `sha_status` are joined by `item_id` from `data/processed/primary_ranking.csv` (script 7).

### Manual Exclusion — `config/curation/manual_exclusions.csv` (hand-edited)

| Field | Type | Rule |
|---|---|---|
| `item_id` | string | must exist in `_index.csv` |
| `n` | integer | must match `item_id` |
| `reason` | enum | `too_short`, `empty_sections`, `non_english` |
| `comment` | string | researcher's evidence |

A skill may have several rows, one per reason.

## Outputs

### Curation Decision — `curation_decisions.csv` (one row per skill, 62 rows)

| Field | Type | Notes |
|---|---|---|
| `n`, `item_id`, `skill`, `repo`, `path`, `link`, `origin` | | traceability, copied from the index |
| `commit_sha`, `sha_status` | string | inherited from script 7 |
| `stars` | integer | stars of the top repository |
| `body_chars` | integer | research R4 |
| `links` | integer | research R4 |
| `decision` | enum | `kept`, `excluded` |
| `reasons` | string | `;`-joined reasons, sorted |
| `reason_sources` | string | `;`-joined, aligned with `reasons`: `manual` or `similarity` |
| `comment` | string | researcher's comments, `;`-joined |
| `group_id` | string | empty when the skill has no pair at or above the threshold |
| `representative_item_id` | string | for `near_duplicate` |
| `max_similarity`, `max_similarity_item_id` | float, string | most similar other skill |

**Invariants**:

- `decision = excluded` ⇔ `reasons` is not empty.
- Every `near_duplicate` row has a `representative_item_id` whose own row is `kept`.

### Curation Reason — `curation_reasons.csv` (long form)

One row per (skill, reason): `item_id`, `n`, `reason`, `source`, `comment`,
`representative_item_id`.

### Similarity Pair — `similarity_pairs.csv`

One row per unordered pair (1,891 rows): `item_id_a`, `n_a`, `item_id_b`, `n_b`, `jaccard`,
`at_or_above_threshold` (boolean).

### Near-Duplicate Group — `near_duplicate_groups.csv`

One row per group of two or more skills:

| Field | Type | Notes |
|---|---|---|
| `group_id` | string | `g01`, `g02`, … in order of the smallest `n` |
| `members`, `members_n` | string | `;`-joined |
| `representative_item_id` | string | empty for a manual-only group |
| `rule` | string | `max_stars_then_min_item_id` |
| `note` | string | `manual_only` or empty |

### Kept Skills — `kept_skills.csv` (read by scripts 9 and 10)

The `curation_decisions.csv` rows with `decision = kept`, columns `n`, `item_id`, `skill`,
`repo`, `path`, `link`, `file`, `origin` and `stars`. They are in `n` order, so script 9's seeded
shuffle is reproduced.

### Curation Run — `curation_summary.json`

- `near_duplicate_threshold`;
- counts per (reason, source), `excluded`, `kept`, `total`;
- the closest similarity values on each side of the threshold (`closest_below`, `closest_above`,
  each with its pair: SC-005);
- the group list;
- the input SHA-256 values. The generation time is in the sidecar.
