# Contract: Scripts 16–22 (CLI)

Common options, behavior guarantees (atomic outputs, `.meta.json`, resume, `failures.csv`, exit
codes `0`/`1`/`2`, end-of-run log line) are those of 001 `contracts/cli.md`. Paths below are
relative to `data/`; `pq/` = `interim/primary_quarterly/`.

| Script | Reads | Writes | Stage-specific options |
|---|---|---|---|
| `16_select_primary_repositories.py` | `processed/skill_decisions.csv`, `interim/population.csv`, DB `repos` | `pq/repositories.csv`, `pq/repository_funnel.csv` | — |
| `17_clone_primary_repositories.py` | `pq/repositories.csv` | `raw/repos/<slug>/`, `pq/clones.csv` | `--workers` |
| `18_detect_primary_adoption.py` | `pq/repositories.csv`, `pq/clones.csv` | `pq/skill_introductions.csv`, `pq/adoptions.csv` | — |
| `19_select_quarterly_versions.py` | `pq/clones.csv`, `pq/adoptions.csv` | `pq/quarterly_versions.csv` | — |
| `20_extract_quarterly_genealogies.py` | `pq/repositories.csv`, `pq/quarterly_versions.csv`, clones | `pq/genealogies/<slug>.jsonl`, `pq/genealogy_runs.csv`, `pq/omniccg/<slug>/` | `--extractor stub\|omniccg` |
| `21_compute_quarterly_metrics.py` | genealogies, `pq/quarterly_versions.csv`, clones | `pq/quarterly_metrics.csv` | — |
| `22_compare_adoption.py` | `pq/quarterly_metrics.csv`, `pq/quarterly_versions.csv`, `pq/adoptions.csv`, `pq/repositories.csv` | `processed/primary_quarterly/*` (see data model) | `--no-figures` |

## Configuration (`primary_quarterly` section)

```yaml
primary_quarterly:
  start: "2025-01-01T00:00:00Z"
  end: "2026-09-30T23:59:59Z"     # last complete quarter; never derived from the run date
  period: quarterly                # OmniCCG --period
  min_comparable_for_test: 5
```

Languages, `repos_dir`, `genealogy.extractor`, `genealogy.omniccg_bin`, and timeouts come from the
existing sections. `repositories.min_stars` and `min_merges_per_window` are ignored by 16–22.

## Guarantees specific to this feature

- 16 lists every repository with a primary copy, eligible or not (SC-001).
- 19 emits exactly 7 rows per cloned eligible repository (one per quarter).
- 20 runs OmniCCG once per repository with `--since`/`--until`/`--period quarterly` and fails the
  repository if OmniCCG's selected versions differ from `quarterly_versions.csv` (`analyzed` rows);
  outcomes are recorded in `genealogy_runs.csv`; `quarterly_versions.csv` is never modified.
- 22 writes the final funnel (`repository_funnel.csv`) with clone and adoption exclusions.
- 22 never phrases results causally; `adoption_summary.json` carries `interpretation`.
