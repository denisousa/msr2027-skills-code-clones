# `agent_error.json`

Written by `scripts/5_estimate_agent_error.py` to `data/processed/`. Agent label vs. final
validated label on the 380 validated items (feature 003, FR-011).

| Key | Type | Meaning |
|---|---|---|
| `model` | string | Agent model id (`validation.agent_model`) |
| `template_sha256` | string | SHA-256 of the prompt template |
| `labels` | array | Label order of matrices: `not_relevant`, `secondary`, `primary` |
| `overall`, `strong`, `weak` | object | One block per scope (all items, or one heuristic stratum) |

Each block:

| Key | Type | Meaning |
|---|---|---|
| `n` | integer | Items |
| `confusion` | array | 3×3 counts; rows = final label, columns = agent label |
| `accuracy` | number | Share of matching labels |
| `kappa`, `kappa_linear` | number | Cohen's kappa, unweighted and linear-weighted |
| `per_class` | object | Per label: `precision`, `precision_ci95` [low, high], `recall`, `recall_ci95`, `n_agent` (agent predicted), `n_final` (reference) |

Intervals are Wilson 95%; `null` when the denominator is 0.
