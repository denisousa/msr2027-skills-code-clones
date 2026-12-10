# `run_manifest.json`

Written once by `scripts/6_label_remaining_candidates.py` to `data/interim/agent_labels/`;
a later run with a different model or template hash stops (feature 003, FR-004).

| Key | Type | Meaning |
|---|---|---|
| `labeling_version` | string | Labeling run generation (the `agent_labels/` directory), e.g. `v1` |
| `model` | string | Agent model id |
| `prompt_template` | string | Template path; its file name is the prompt version |
| `template_sha256` | string | SHA-256 of the template |
| `cli_version` | string | Output of `claude --version` |
| `created_at` | string | ISO 8601 with offset |
| `scope_size` | integer | In-scope items when the run was created |
| `budget_usd` | number | Approved budget |
