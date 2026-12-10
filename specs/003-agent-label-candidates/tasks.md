# Tasks: Agent Labeling of the Remaining Skill Candidates

**Input**: Design documents from `/specs/003-agent-label-candidates/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: Included. The project follows test-first development with offline fixtures (stub
`claude` executable, GitSkills fixture DB), as in features 001–002; no test calls the real agent.

**Organization**: Grouped by user story (spec.md). Story order follows dependencies: US3 (agent
error, script 5) is independent; US1 (labeling) and US2 (cost) share script 6; US4 (final
dataset, script 7) needs the others. Paths are relative to the repository root; `al/` =
`data/interim/agent_labels/`.

**Conventions for every script task**: use `dupskills.cli.run_stage(name, main, add_arguments)`;
write with `dupskills.io.write_csv` / `write_json` (atomic) and `write_provenance`; timestamps via
`dupskills.io.now_iso` / `dupskills.timeutil.to_iso`; log failures with
`dupskills.io.log_failure`; increment `ctx.counts`; never write under
`data/interim/validation/` or to `data/processed/skill_decisions.csv` (FR-002).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Add the `agent_labeling` section to `config/config.example.yaml` exactly as in `contracts/cli.md` (`model: claude-opus-5-5`, `prompt_template: config/prompts/skill_labeling_v1.md`, `labeling_version: v1`, `workers: 8`, `batch_size: 500`, `max_attempts: 3`, `budget_usd: 1800`, `prior_cost_per_item_usd: 0.0563`, `claude_bin: claude`) and mirror it in the git-ignored `config/config.yaml`
- [X] T002 Add `class AgentLabeling(BaseModel)` (`model: str`, `prompt_template: Path`, `labeling_version: str`, `workers: int = Field(ge=1)`, `batch_size: int = Field(ge=1)`, `max_attempts: int = Field(ge=1)`, `budget_usd: float = Field(gt=0)`, `prior_cost_per_item_usd: float = Field(gt=0)`, `claude_bin: str`) and the field `agent_labeling: AgentLabeling` on `Settings` in `src/dupskills/config.py`, with a model validator on `Settings` that raises when `agent_labeling.model != validation.agent_model`; extend `tests/unit/test_config.py` (loads the section; mismatched model raises `ValidationError`)
- [X] T003 [P] Create the stub CLI `tests/fixtures/fake_claude.py` (executable, `#!/usr/bin/env python3`): reads the prompt from stdin, reads behavior from env `FAKE_CLAUDE_MODE` (`ok` default, `invalid`, `fail`, `ratelimit_once`), `FAKE_CLAUDE_COST` (default `0.05`), and optional `FAKE_CLAUDE_SLEEP` (seconds to wait before answering); prints a JSON object shaped like the real CLI output (`type: "result"`, `is_error`, `result` = `{"decision": "<label>", "comment": "stub"}` where label is `primary` if the prompt contains `STUB_PRIMARY`, `not_relevant` if it contains `STUB_NOT_RELEVANT`, else `secondary`; `total_cost_usd`; `duration_ms`; `usage` with `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`); exits 1 with a message on `fail`; for `ratelimit_once` fails with "rate limit" the first time per prompt hash (state file in `$FAKE_CLAUDE_STATE`) and succeeds after
- [X] T004 [P] Add a test fixture `fake_claude_bin` in `tests/fixtures/conftest_agent.py` (registered in `tests/conftest.py` `pytest_plugins`) returning the absolute path of `tests/fixtures/fake_claude.py` made executable (`chmod 0o755`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared agent-call and prompt-rendering code reused by feature 001's reviewer and this
feature (research R1).

- [X] T005 Write tests in `tests/unit/test_agent_review.py` (extend) for: `render_prompt(template_text, matched_terms, matched_text, content)` returning the filled template; `strip_provenance(text)` removing the leading `<!-- ... -->\n\n` header only; `run_agent(prompt, model, workdir, claude_bin)` with `fake_claude_bin` returning `AgentRun(returncode, stdout, stderr)` and passing exactly the arguments `-p --model <model> --tools "" --strict-mcp-config --no-session-persistence --output-format json`; `parse_run(stdout)` returning `{result_text, cost_usd, input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens, duration_ms}`; existing tests still pass
- [X] T006 Refactor `src/dupskills/agent_review.py`: extract `strip_provenance`, `render_prompt`, `run_agent` (the `subprocess.run` of `label_one`, now taking `claude_bin`), `parse_run`, and a frozen dataclass `AgentRun`; make `render_prompts` and `label_one` use them with unchanged behavior and file layout (feature 001 outputs must stay byte-identical: re-render the 380 validation prompts into a temp dir in the test and compare to `render_prompts` output of the old code path)
- [X] T007 [P] Add Frictionless schemas `agent_error_items`, `agent_labels`, `agent_attempts`, `agent_ledger`, `rq1_labels`, `rq1_counts`, `primary_ranking` to `DATASETS` in `src/dupskills/dictionaries.py` with every column and enum of `data-model.md` (including `sha_status`/`commit_sha` via `SHA_FIELDS` on `rq1_labels` and `primary_ranking`, `unlabeled_reason`, `top_repo`, `top_repo_is_fork`, `n_fork_repos`, the agent-error columns of `rq1_counts`, and `template_sha256`/`prompt_sha256` on `agent_labels`), document the keys of `agent_error.json` and `run_manifest.json` in `docs/data-dictionary/agent_error.md` and `docs/data-dictionary/run_manifest.md`, and regenerate with `uv run python -m dupskills.dictionaries`

**Checkpoint**: Shared agent code ready; feature 001 tests unchanged and green

---

## Phase 3: User Story 3 - Estimate the agent's error (Priority: P1) 🎯 MVP

**Goal**: `data/processed/agent_error.json` and `agent_error_items.csv` from the 380 validated items.

**Independent Test**: With hand-made `items.csv`, `agent.csv`, and `skill_decisions.csv`, the confusion matrix, precision/recall with Wilson intervals, accuracy, and kappas match hand-computed values, overall and per stratum.

- [X] T008 [P] [US3] Unit tests in `tests/unit/test_agent_error.py`: `wilson(k, n)` gives (0.758…, 1.0) for 12/12 and (0, 0) bounds handled for n = 0 (returns `None`s); `error_estimate(df)` on a 10-item frame returns confusion with rows = final, columns = agent in order `not_relevant, secondary, primary`, per-class precision/recall, accuracy, `kappa` (unweighted) and `kappa_linear` equal to `sklearn.metrics.cohen_kappa_score`; per-stratum blocks `strong` and `weak` plus `overall`
- [X] T009 [US3] Implement `src/dupskills/agent_error.py`: `LABELS = ("not_relevant", "secondary", "primary")`, `wilson(k, n, z=1.96)`, `error_estimate(df) -> dict` (keys of data-model "Agent Error Estimate"), and `run(ctx)` joining `interim/validation/skills/items.csv` (`item_id`, `stratum`), `agent.csv` (`decision` → `agent_label`), and `processed/skill_decisions.csv` (`final_decision` → `final_label`); writes `processed/agent_error_items.csv` (`item_id, stratum, agent_label, final_label, match`) and `processed/agent_error.json` with `model` = `settings.validation.agent_model` and `template_sha256` of `settings.agent_labeling.prompt_template`; raises `StageError` if any of the 380 items lacks an agent or final label
- [X] T010 [US3] Create `scripts/5_estimate_agent_error.py` calling `run_stage("5_estimate_agent_error", agent_error.run)`

**Checkpoint**: On real data, agent `primary` precision 12/12 and recall 12/13 (quickstart §2)

---

## Phase 4: User Story 1 - Label every remaining candidate with the agent (Priority: P1)

**Goal**: A valid agent label and comment for each of the 31,122 in-scope candidates, under the same conditions as the validation, resumable.

**Independent Test**: With fixture candidates and `fake_claude_bin`, one valid label per item, nothing re-sent on a second run, invalid responses retried, prompt parity and manifest guard enforced.

### Tests for User Story 1

- [X] T011 [P] [US1] Unit tests in `tests/unit/test_agent_labeling.py`: `scope(candidates, items)` excludes exactly the validated `item_id`s and raises on 12-char id collision; `build_prompt(record, terms, template_text)` equals `render_prompt(...)` with `reviewer_view(record, terms)` values and the raw `record["content"]`; `check_prompt_parity(...)` passes when the prompt built from `skill_candidates.jsonl` equals the reference `render_prompt(template, agent.csv terms/text, strip_provenance(content/<id>.md))` built from script 3's outputs, also compares with `agent_prompts/<id>.md` when those files exist, and raises `StageError` naming the first differing item otherwise; `load_or_create_manifest(path, settings, scope_size)` creates `run_manifest.json` (`labeling_version, model, prompt_template, template_sha256, cli_version, created_at, scope_size, budget_usd`) and raises when the model or `template_sha256` differs on a later call
- [X] T012 [P] [US1] Unit tests (same file) for `label_item(item, ...)` with `fake_claude_bin`: `ok` writes `al/responses/<id>.json` and `al/raw/<id>.json` and returns status `ok`; `invalid` (stub returns an unknown label) returns `invalid` with reason and writes no response; `fail` returns `failed`; `ratelimit_once` succeeds after one backoff wait (patch the sleep); `pending(scope, al_dir, attempts, max_attempts)` skips items with a valid response and items with `max_attempts` failed attempts
- [X] T013 [P] [US1] Integration test `tests/integration/test_us_rq1_phase2.py::test_label_resume`: build fixture data with `tests/fixtures/gitskills_db.py` and scripts 1–4 (fill reviewer sheets as in `tests/integration/test_us2_validation.py`), set `DUPSKILLS_AGENT_LABELING__CLAUDE_BIN` to the stub; run `6_label_remaining_candidates` → exit 0, `al/labels.csv` has one row per in-scope item, all `status = ok`; run again → log `skipped=<n>` and no new lines in `al/attempts.csv`

- [X] T014 [P] [US1] Integration test `tests/integration/test_us_rq1_phase2.py::test_interrupt_and_resume`: start script 6 as a subprocess with the stub slowed by env `FAKE_CLAUDE_SLEEP=0.5`, send SIGINT after the first batch starts, assert exit code 2, a ledger row with `stop_reason = interrupted`, no partial response files (every `al/responses/*.json` parses), and that a second run labels only the remaining items (SC-005)

### Implementation for User Story 1

- [X] T015 [US1] Implement in `src/dupskills/agent_labeling.py`: `scope`, `build_prompt`, `check_prompt_parity` (all 380 validated items; reference prompt rendered from script 3's `validation/skills/content/<id>.md` with `strip_provenance` and the terms/text of `agent.csv`, plus `agent_prompts/<id>.md` when present — research R1), `load_or_create_manifest` (CLI version from `[claude_bin, "--version"]`), and `pending`
- [X] T016 [US1] Implement `label_item(item, prompt, settings, al_dir, workdir, attempt)` in `src/dupskills/agent_labeling.py`: calls `run_agent`; on rate-limit text in stderr/stdout retries with exponential backoff (5 waits max, 2 s base) inside the attempt; stores raw stdout atomically in `al/raw/<item_id>.json`; parses with `parse_run` and `read_response`; writes `al/responses/<item_id>.json` only when valid; returns an attempt record (`item_id, attempt, status` ∈ {`ok`,`invalid`,`failed`}, `reason, cost_usd, input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens, duration_ms, finished_at`)
- [X] T017 [US1] Implement `run(ctx)` in `src/dupskills/agent_labeling.py` (labeling loop without budget logic, added in US2): read `interim/skill_candidates.jsonl`, `validation/skills/items.csv`, the template, `load_terms(settings.scan.skill_heuristic)`; check parity and manifest; compute pending items (sorted by `item_id` for determinism, `--limit` applied); process in batches of `batch_size` with `ThreadPoolExecutor(workers)` from a `tempfile.TemporaryDirectory()` working dir; append each attempt to `al/attempts.csv` (header on first write, one writer thread under a lock); at the end rebuild `al/labels.csv` (data-model "Agent Label": one row per in-scope item with `status` ∈ {`ok`,`invalid`,`failed`,`pending`}, label/comment from the response file, token and cost sums from `attempts.csv`, `model` and `template_sha256` from the manifest, `prompt_sha256` of each item's rendered prompt); at start log the 10 longest in-scope items (research R11); handle SIGINT by finishing in-flight items and appending a ledger row with `stop_reason = interrupted`
- [X] T018 [US1] Create `scripts/6_label_remaining_candidates.py` with options `--dry-run`, `--limit N`, `--workers N`, `--batch-size N`, `--new-version` (moves the existing `al/` aside to `al/archive/<labeling_version>-<timestamp>/` and requires a different `labeling_version` in config)

**Checkpoint**: Smoke run with the stub labels every fixture item and resumes

---

## Phase 5: User Story 2 - Track tokens and cost (Priority: P1)

**Goal**: Per-item cost and tokens, ledger per batch, dry-run projection, budget stop.

**Independent Test**: With the stub at a known cost, the ledger totals equal the per-item sum, the projection is reported, and the run stops before exceeding a small budget.

- [X] T019 [P] [US2] Unit tests in `tests/unit/test_agent_labeling.py` (extend): `project(done_costs, prior, n_pending)` uses the prior when nothing is done and the running mean afterwards; `would_exceed(cumulative, mean, batch_size, budget)`; `ledger_row(...)` has the columns of data-model "Run Ledger"; `dry_run_estimate(pending_lengths, validation_runs)` returns `{scope, done, pending, projected_total_usd}` using a least-squares fit of cost on characters over the validation raw files (falls back to the prior mean when fewer than 10 runs)
- [X] T020 [P] [US2] Integration test `tests/integration/test_us_rq1_phase2.py::test_budget_stop`: stub cost `0.5`, `budget_usd` override `1.2` via env, `batch_size` 2 → the run labels 2 items, writes a ledger row with `stop_reason = budget`, exits 2; `cumulative_cost_usd` equals the sum of `cost_usd` in `attempts.csv`; `--dry-run` sends no call (stub state file untouched) and prints the projected total
- [X] T021 [US2] Implement `project`, `would_exceed`, `ledger_row`, `dry_run_estimate` in `src/dupskills/agent_labeling.py` and wire them into `run(ctx)`: before each batch, stop with `stop_reason = budget` if `would_exceed`; after each batch append the ledger row to `al/ledger.csv` (`run_id, batch, started_at, finished_at, items_sent, ok, invalid, failed, batch_cost_usd, cumulative_cost_usd, done_total, pending_total, mean_cost_per_item, projected_total_usd, budget_usd, stop_reason`) and log it; cumulative cost includes earlier runs (from `attempts.csv`); `--dry-run` prints scope/done/pending/projection and exits 0 without calls; exit code 2 when stopped by budget or when items remain `failed`/`invalid`

**Checkpoint**: Ready for the paid smoke run (`--limit 20`) and the labeling runs

---

## Phase 6: User Story 4 - Produce the final RQ1 dataset (Priority: P2)

**Goal**: `rq1_labels.csv` (31,502 rows), `rq1_counts.csv` with corrected counts, `primary_ranking.csv` by stars.

**Independent Test**: Fixture validated + agent-only labels produce one row per candidate with correct origins, popularity, counts, corrected counts with intervals, and a deterministic primary ranking.

- [X] T022 [P] [US4] Unit tests in `tests/unit/test_rq1_labels.py`: `final_labels(candidates, items, decisions, agent_sheet, agent_labels)` gives origin `validated` (final label from `skill_decisions.csv`, agent label from `agent.csv`), `agent_only` (`status = ok`), `unlabeled` (other statuses, `final_label` empty, `unlabeled_reason` = `last_reason`) and exactly one row per candidate, each with `commit_sha` empty, `sha_status = "gitskills_no_sha"`, and `model`, `prompt_template`, `template_sha256` (FR-012); `popularity(population, repos)` computes `n_copies, n_repos, n_fork_repos, total_stars, max_stars, top_repo, top_repo_is_fork, max_stars_nonfork, top_repo_nonfork, stars_missing` from `SKILL.md` copies only (ties on `max_stars_nonfork` → repository name ascending); `primary_ranking(df)` orders by `max_stars_nonfork` desc, `n_repos` desc, `content_sha` asc and numbers `rank` from 1; `counts(...)` attaches the agent's precision/recall for each label and stratum on `agent_only` and `all` rows; `corrected_counts(agent_counts_by_stratum, error_items, n_boot, seed)` returns point estimates equal to Σ_a n_a·P(c|a) per stratum and 95% bootstrap intervals that contain them, identical for the same seed
- [X] T023 [US4] Implement `src/dupskills/rq1_labels.py`: `final_labels`, `popularity` (reads `interim/population.csv` columns `repo_full_name, content_sha, filename` and GitSkills `repos` via `gitskills.connect_ro` + `repos_by_name`), `counts(df, agent_error)` per `label × origin × stratum` (`strong`, `weak`, `all`) with `n_contents`, `n_skill_copies`, `n_repos`, and on `agent_only`/`all` rows `agent_precision`, `agent_precision_ci95_low`, `agent_precision_ci95_high`, `agent_recall` read from `processed/agent_error.json` (SC-006), `corrected_counts` (research R8; NumPy `default_rng(seed)`, `n_boot` resamples of `agent_error_items.csv` within stratum), `primary_ranking` (columns `rank, content_sha, item_id, skill_id, origin, max_stars_nonfork, top_repo_nonfork, top_repo_url, n_repos, n_fork_repos, total_stars, skill_url, commit_sha, sha_status`), and `run(ctx)` writing `processed/rq1_labels.csv`, `processed/rq1_counts.csv`, `processed/primary_ranking.csv` with provenance (params: seed, n_boot, model, prompt_sha256)
- [X] T024 [US4] Create `scripts/7_build_rq1_labels.py` with `--bootstrap N` (default 2000) and `--seed` (default `settings.validation.seed`)
- [X] T025 [P] [US4] Integration test `tests/integration/test_us_rq1_phase2.py::test_final_dataset`: after scripts 5–7 on fixture data with the stub, `rq1_labels.csv` has one row per candidate and the validated items have origin `validated`; `primary_ranking.csv` lists every final `primary` once; all new datasets validate against their schemas with `dupskills.schemas.validate_dataset`; rerunning script 7 yields byte-identical CSVs

**Checkpoint**: Final RQ1 dataset and primary ranking available for feature 004

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T026 [P] Document scripts 5–7 in `docs/reproduce.md` (prerequisites incl. Claude CLI login, `agent_labeling` config, commands from quickstart.md, outputs, runtime ~4–5 h, budget behavior) and add one dated line to the header of `specs/001-duplication-skills-genealogy/tasks.md` (documentation only, no other change to feature 001): "2026-11-16: RQ2 scripts planned as 5–15 will be renumbered from 8 (feature 003 uses 5–7)"
- [X] T027 [P] Extend `tests/contract/test_data_dictionaries.py` with the new dataset names (schemas exist and are up to date)
- [X] T028 Run `uv run ruff check . && uv run ruff format --check .` and `uv run pytest`; fix failures
- [X] T029 Run on real data: `scripts/5_estimate_agent_error.py`; `scripts/6_label_remaining_candidates.py --dry-run` (expect 31,122 in scope, ~US$ 1,750, parity OK for 380 items); `--limit 20` paid smoke run; inspect `al/labels.csv` and `al/ledger.csv`
- [X] T030 Part 1: run `scripts/6_label_remaining_candidates.py --limit 311` (1% slices) up to 10% of the scope (FR-001a): 3,112 `ok`, 1 `failed` (refused by the model's safeguards; labeled in `interim/manual_labels.csv`), 28,009 `pending`; US$ 176.14
- [ ] T031 Rerun `scripts/7_build_rq1_labels.py` on the Part 1 labels (the current `processed/rq1_*.csv` and `primary_ranking.csv` predate the last slices: 38 `primary` instead of 62); report counts per label × origin × stratum, corrected counts (labeled items only), total cost, and the top of `primary_ranking.csv`
- [ ] T032 (Later parts, optional) Continue script 6 beyond 10% only on explicit decision, with the same manifest; then rerun script 7

---

## Dependencies & Execution Order

- **Setup (Phase 1)** → **Foundational (Phase 2)** → stories.
- **US3 (Phase 3)**: needs only Phase 2 (and feature 001 outputs); independent of US1/US2.
- **US1 (Phase 4)**: needs Phase 2.
- **US2 (Phase 5)**: extends script 6 → after US1.
- **US4 (Phase 6)**: needs US3 outputs (`agent_error_items.csv`) and US1 labels.
- **Polish (Phase 7)**: T029–T030 are paid runs on real data; run only after T028 is green.

### Parallel Opportunities

- Setup: T003, T004 in parallel (after T001–T002 for config).
- Foundational: T007 alongside T005–T006.
- US3 can be built in parallel with US1 (different files: `agent_error.py` vs `agent_labeling.py`).
- Tests marked [P] in each story can be written together (T011–T014; T020–T021; T023, T026).
- Polish: T026, T027 in parallel.

### Parallel Example: User Story 1

```text
Task: "T011 Unit tests for scope, prompt, parity, manifest in tests/unit/test_agent_labeling.py"
Task: "T013 Integration test test_label_resume in tests/integration/test_us_rq1_phase2.py"
```

---

## Implementation Strategy

### MVP

1. Phases 1–2, then US3 (script 5): the agent error on real data is immediately reportable.
2. US1 + US2: smoke run with `--limit 20` (≈ US$ 1) to confirm parity, cost recording, and output.

### Incremental Delivery

1. Script 5 → error estimate.
2. Script 6 → paid run in 1% slices; Part 1 capped at 10% (budget US$ 1,800 for the whole scope).
3. Script 7 → final dataset, counts, primary ranking → input of feature 004.

## Notes

- No test calls the real `claude` CLI; paid calls happen only in T029–T030 (and T032).
- Feature 001's files are read-only for this feature (FR-002).
