# Contract: Genealogy Adapter, MeClonDe and Explicit Commit Lists

This extends the adapter of 001 (`genealogy-adapter.md`) and 002
(`genealogy-adapter-period.md`). After research R2 the adapter lives in `src/dupskills/genealogy/`.

## Request

> **Revised 2026-12-11**: the `since`/`until`/`every_days` sampling is replaced by an explicit
> list of commits (spec FR-012, amended 2026-12-10; OmniCCG spec 017).

`GenealogyRequest` is used with these fields:

| Field | Type | Meaning |
|---|---|---|
| `selection` | `"commits"` | OmniCCG analyzes exactly `versions`, in that order |
| `versions` | tuple of SHAs | every window commit of the project, oldest first, from stage 12b (`commits/<owner>__<name>.txt`) |
| `detector` | `DetectorConfig` | `name="meclonde"`, `unit`, `normalization`, `comparator`, `threshold`, `min_lines`, `review`, `ollama_model`, `threshold_source` |

- **Detector values**: `comparator="ollama-cosine"`, `ollama_model="qwen3-embedding:8b-q4_K_M"`,
  `threshold=0.90` and `threshold_source="explicit"` (spec FR-013, FR-013a).
- **Calibrated thresholds**: with `threshold_source="calibrated"` the threshold is left out of
  OmniCCG's config, so MeClonDe uses its own calibrated value. 004 does not use this.
- **Hash**: `DetectorConfig.config_hash()` covers every field that is set, including
  `threshold`.

## OmniCCG invocation (omniccg extractor)

- **Config**: written to the output folder, with `user_settings`
  `{commits, language, clone_detector: "meclonde", merge_commit: false}` (no `since`, `until`,
  `every_days`, `period` or `fixed_leaps`) and a `meclonde` section holding the detector fields.
- **Version check**: the installed OmniCCG must list `--commits` in its help. After the run, the
  commits in `githistory.txt` must equal `versions`, or the run fails.
- **Repository**: the existing clone, passed as `local_path`.
- **Runs**: one OmniCCG run per (project, threshold), with timeout `timeout_s`. With one
  threshold (0.90) this is one run per project.
- **Provenance**: the OmniCCG commit is stored. From `meclonde-settings.json` the adapter reads
  the MeClonDe version and vendored commit, the threshold used and its source, and the
  embedding model name and digest.
- **Threshold check**: if the threshold MeClonDe used differs from the request's, or its source
  differs from `threshold_source`, the run fails.

## Output

The adapter returns observation dicts with the 002 fields. It adds:

- **`death_label`**: the raw `death` attribute of the lineage, `"None"` while alive.
- **`threshold`**: the detector threshold of the run.
- **`selection`**: the OmniCCG period label. It is empty with `--commits`, which writes no
  label; `window` and `point_index` come from stage 12b instead.

The adapter also returns the list of analyzed commits taken from OmniCCG's `timeline` output,
and the paths of the `meclonde-pairs-<sha>.json` files.

## Rules

- **Patterns**: `change_pattern` ∈ {none, same, consistent, inconsistent}, lower-cased from
  OmniCCG; `evolution_pattern` ∈ {none, same, addition, subtraction}.
- **Stub extractor**: it gives the same fields from a fixture, so tests run without OmniCCG.
- **Errors**: any OmniCCG failure raises `ExtractionError(repo, sha, reason)`. The script
  records it, and other projects continue.
