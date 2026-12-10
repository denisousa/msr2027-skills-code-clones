# Contract: Genealogy Adapter, MeClonDe and N-Day Sampling

This extends the adapter of 001 (`genealogy-adapter.md`) and 002
(`genealogy-adapter-period.md`). After research R2 the adapter lives in `src/dupskills/genealogy/`.

## Request

`GenealogyRequest` gains these fields:

| Field | Type | Meaning |
|---|---|---|
| `since` | date | first day of the first before-interval (research R3) |
| `until` | date | last day of the last after-interval |
| `every_days` | int or none | none: every commit is analyzed (spec FR-012, amended 2026-12-10) |
| `detector` | `DetectorConfig` | `name="meclonde"`, `unit`, `normalization`, `comparator`, `threshold`, `min_lines`, `review` |

`DetectorConfig.config_hash()` covers every field, including `threshold`.

## OmniCCG invocation (omniccg extractor)

- **Config**: written to the output folder, with `user_settings`
  `{since, until, language, clone_detector: "meclonde", merge_commit: false}`, with no
  `every_days`, `period` or `fixed_leaps`, so every commit in the range is analyzed
  and a `meclonde` section holding the detector fields.
- **Repository**: the existing clone, passed as `local_path`.
- **Runs**: one OmniCCG run per (project, threshold), with timeout `timeout_s`.
- **Provenance**: the OmniCCG commit and the MeClonDe version are read and stored.

## Output

The adapter returns observation dicts with the 002 fields. It adds:

- **`death_label`**: the raw `death` attribute of the lineage, `"None"` while alive.
- **`threshold`**: the detector threshold of the run.
- **`selection`**: the OmniCCG window label (`start..end`).

The adapter also returns the list of analyzed commits taken from OmniCCG's `timeline` output,
and the paths of the `meclonde-pairs-<sha>.json` files.

## Rules

- **Patterns**: `change_pattern` ∈ {none, same, consistent, inconsistent}, lower-cased from
  OmniCCG; `evolution_pattern` ∈ {none, same, addition, subtraction}.
- **Stub extractor**: it gives the same fields from a fixture, so tests run without OmniCCG.
- **Errors**: any OmniCCG failure raises `ExtractionError(repo, sha, reason)`. The script
  records it, and other projects continue.
