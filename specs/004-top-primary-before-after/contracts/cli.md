# Contract: Scripts 10–19

All scripts share the same calling conventions:

- **Config**: they take `--config config/config.yaml` and read the `before_after` section.
- **Options**: they accept `--rebuild` (redo finished units) and `--only owner/name` (repeatable).
- **Errors**: a failure in one project goes to `<stage>/failures.csv` and the script continues.
- **Exit codes** (`dupskills.cli.run_stage`): 0 when every unit succeeds; 1 on bad config or
  missing inputs (fatal, nothing written); 2 when the stage completes but some units failed
  (they are in `failures.csv`).
- **Inputs**: each script reads only the listed inputs (Constitution XI).

| Script | Reads | Writes |
|---|---|---|
| `10_list_primary_projects.py` | 005 kept-skill list (`8_`, `data/processed/curation/kept_skills.csv` and `curation_decisions.csv`), RQ1 labels, GitSkills DB (read-only) | `interim/before_after/pinned/*`, `candidates.csv` (status `listed`) |
| `11_clone_projects.py` | `candidates.csv` | `<paths.repos_dir>/<owner>__<name>/` (shared with 002), `interim/before_after/clone_log.csv` |
| `12_select_projects.py` | `candidates.csv`, `clone_log.csv`, clones | `adoption.csv`, `candidates.csv` (rules, status, rank), `selection_summary.json` |
| `12b_list_window_commits.py` | `candidates.csv` (selected), `adoption.csv`, clones | `window_commits.csv`; `window_commit_messages.jsonl` (full messages); `commits/<owner>__<name>.txt`, one OmniCCG `--commits` list per project |
| `13_mark_agent_commits.py` | `adoption.csv`, clones, pinned skills | `commits.csv` |
| `14_extract_genealogies.py` | `candidates.csv` (selected), `adoption.csv`, `window_commits.csv`, clones | per project and threshold: OmniCCG output under `interim/before_after/omniccg/<repo>/<threshold>/`; `processed/before_after/versions.csv`, `observations.jsonl` |
| `15_build_precision_sample.py` | OmniCCG pair files (threshold 0.90; design pending, research R11) | `interim/before_after/precision_sample.csv` |
| `16_compute_version_metrics.py` | `versions.csv`, `observations.jsonl`, clones, `precision_sample.csv`, `manual/clone_precision/*.csv` | `version_metrics.csv`, `precision.csv` |
| `17_compute_evolution.py` | `observations.jsonl`, `versions.csv`, `commits.csv` | `class_changes.csv`, `lifetimes.csv` |
| `18_compare_windows.py` | outputs of 12, 16, 17; agent error (`5_`) | `comparison.csv`, `evolution_comparison.csv`, `its.csv`, `summary.json` |
| `19_build_figures.py` | outputs of 16, 17, 18 | `figures/*.png` |

## Script-specific options

- **Script 14**: `--extractor {omniccg,stub}` (default from config) and `--threshold X`
  (repeatable; default: the main threshold and the sensitivity thresholds, today only 0.90).
  Its log is `interim/before_after/omniccg/run.log`.
- **Script 16**: runs without manual labels. `precision.csv` then has `labeled = 0`, and
  script 18 marks precision as missing instead of failing.

## Config section

```yaml
before_after:
  cutoff: "2026-11-24T00:00:00Z"      # FR-004, never from the run date
  interval_days: 30                   # FR-012
  top_n: 10                           # FR-008
  min_commits_per_window: 10          # FR-007
  require_active_before_intervals: true  # FR-007a; false = the 2026-12-10 selection
  main_threshold: 0.90                # FR-013a, amended 2026-12-11
  sensitivity_thresholds: []          # no sensitivity runs
  detector:
    unit: methods
    normalization: raw
    comparator: ollama-cosine
    ollama_model: qwen3-embedding:8b-q4_K_M
    threshold_source: explicit        # 0.90 is not a calibrated value
    min_lines: 5
    review: none
  precision_sample:
    seed: 2026
    per_band: 10
  agent_trailers:
    names: [Claude, Copilot, Cursor, Codex, Devin, Gemini, Aider, Windsurf, Amazon Q]
    email_domains: [anthropic.com]
  its_min_versions_per_window: 4      # FR-030
  min_comparable_for_test: 5          # FR-018
  omniccg_bin: omniccg
  timeout_s: 21600
  languages: {C: c, "C#": cs, Java: java, Python: py, JavaScript: js, TypeScript: ts, Rust: rs}
  clone_url_template: "https://github.com/{full_name}"   # tests point it at local remotes
```
