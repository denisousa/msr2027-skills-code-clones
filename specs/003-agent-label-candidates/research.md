# Research: Agent Labeling of the Remaining Skill Candidates

Decisions for feature 003. References to feature 001 decisions are written `001/Rn`.

## R1. Same labeling conditions as the validation

- **Decision**: Reuse the agent reviewer of feature 001 unchanged: one headless call per item,
  `claude -p --model claude-opus-5-5 --tools "" --strict-mcp-config --no-session-persistence
  --output-format json`, prompt on stdin, run from an empty temporary directory so no project
  context loads; prompt template `config/prompts/skill_labeling_v1.md` filled with the matched
  terms, the matched text, and the skill content (no provenance). The call is factored out of
  `dupskills.agent_review.label_one` into one shared function so both features use the same
  code path.
- **Prompt parity check**: for the 380 validated items, the prompt built by this feature from
  `skill_candidates.jsonl` MUST be byte-identical to the prompt rendered the validation way from
  script 3's output: `render_prompt(template, matched_terms, matched_text,
  strip_provenance(content/<id>.md))`, with terms and text from `agent.csv`. Only outputs of
  scripts 1–4 are read (Constitution XI). When `validation/skills/agent_prompts/<id>.md` (the
  prompts actually sent, written by the `agent_review render` helper) exist, they are compared
  too, as an extra check. A test and a pre-run check enforce parity.
- **Newlines**: the validation wrote each content to `content/<id>.md` and read it back in
  text mode, which turns CRLF/CR into LF; the agent therefore saw LF newlines. The prompt builder
  applies the same normalization (`universal_newlines`), found by the parity check on the first
  real dry run (2026-11-16).
- **Versions**: the *prompt version* is the template file (`skill_labeling_v1.md`) and its
  SHA-256 (`template_sha256`); the *labeling version* (`labeling_version: v1`) names one labeling
  run generation (the `al/` directory). Each item also stores the SHA-256 of its own rendered
  prompt (`prompt_sha256`).
- **Run manifest**: `model`, template path and SHA-256 (`template_sha256`), Claude Code CLI version (`claude
  --version`, currently 2.1.326), and the start date are written once to `run_manifest.json`; a
  later run with a different model or template hash stops (FR-004) unless `--new-version` starts
  a new labeling directory.
- **Rationale**: The 380-item error estimate applies only if conditions are identical
  (constitution VI: same model and prompt version).
- **Alternatives**: Messages API with batching (cheaper, but different system prompt and
  harness than the validation, so the error estimate would not transfer); a cheaper model
  (rejected by the user: same model as the validation).

## R2. Scope and item identity

- **Decision**: Scope = every record of `skill_candidates.jsonl` whose `item_id`
  (`skill-<content_sha[:12]>`, as in 001) is not in `validation/skills/items.csv`. Expected:
  31,502 − 380 = 31,122. Item ids are checked for collisions (as script 3 does).
- **Order and cap**: pending items are processed in `item_id` order; `--limit N` labels at most N
  items per run, so a cap takes the first items in that order. Since `item_id` is a prefix of the
  content hash, the order does not follow content, stars, or stratum. Part 1 (2026-11-23) stopped
  at 10% of the scope (FR-001a).

## R3. Storage, batching, resume

- **Decision**: One raw JSON per item and attempt is kept: `agent_labels/raw/<item_id>.json`
  (latest attempt) plus `agent_labels/attempts.csv` (append-only: item, attempt, status, reason,
  cost, timestamp). An item is done when `responses/<item_id>.json` exists and parses as a valid
  decision (`agent_review.read_response`). Batches of `batch_size` items (default 500) run with
  `workers` parallel sessions (default 8); after each batch the ledger row is appended.
  `labels.csv` is rebuilt from the response and raw files at the end of every run.
- **Rationale**: Per-item files make resume trivial and isolate failures (constitution III);
  31k small files are manageable (the validation's raw files are ~3 KB each, ~100 MB total).
- **Alternatives**: One JSONL appended by worker threads (harder to make atomic and resumable).

## R4. Retries and invalid responses

- **Decision**: Failed (non-zero exit, CLI error, rate limit) and invalid (unparseable, unknown
  label, empty comment) items are retried in later runs up to `max_attempts` (default 3); after
  that they stay `unlabeled` with the last reason. A failed call does not count as done; its cost,
  when reported, still counts toward the budget.

## R5. Cost tracking and budget

- **Decision**: From each raw result: `total_cost_usd`, `usage.input_tokens`,
  `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `duration_ms`.
  Before each batch, projected spend = cumulative cost + `batch_size` × mean cost per item so far
  (prior: US$ 0.0563, the validation's mean); if it exceeds `budget_usd` (1,800), the run stops
  with `stop_reason = budget`. `--dry-run` reports the scope size and the projected total using
  the prior and the content length distribution (cost regressed on characters over the 380
  validation runs).
- **Note**: Costs are list prices reported by the CLI (`costBasis: list`); billed amounts may
  differ under a subscription.

## R6. Throughput

- **Estimate**: median 2.6 s per call; 31,122 items × ~4 s / 8 workers ≈ 4–5 hours, longer under
  rate limiting. Rate-limit errors are retried with exponential backoff inside the attempt
  (max 5 waits) before counting as a failure.

## R7. Agent error estimate

- **Decision**: On the 380 validated items, compare the agent's label (`agent.csv`) with the
  final label (`skill_decisions.csv`): 3×3 confusion matrix, per-class precision and recall with
  Wilson 95% intervals, accuracy, Cohen's kappa unweighted and linear-weighted (scikit-learn),
  overall and per stratum (strong/weak).
- **Rationale**: FR-011; the final label equals the human label on disagreements (001 rule), so
  this is the agent's error against the reference label.

## R8. Counts corrected for misclassification

- **Decision**: Per stratum s, estimate `P(true = c | agent = a, s)` from the validated sample
  (stratified by strength, so the conditional rates are unbiased within each stratum); corrected
  count of class c = Σ_a n_{a,s} · P(c | a, s), summed over strata. 95% intervals by a seeded
  bootstrap (2,000 resamples of the validated items within each stratum). Raw agent-only counts
  are always reported next to the corrected ones.
- **Limitation**: Few `primary` items in the sample (13) make `P(c | agent = primary)` imprecise
  (12/12 confirmed; Wilson 95% lower bound ≈ 0.76).
- **Alternatives**: Rogan–Gladen style correction with sensitivity/specificity (needs the true
  prevalence structure; the predictive-value form uses the stratified sample directly).

## R9. Popularity and primary ranking

- **Decision**: For each content hash, copies are the rows of `population.csv` with that
  `content_sha` and `filename == "SKILL.md"`; their repositories are joined with GitSkills
  `repos` (`stars`, `is_fork`, read-only). Per content: `n_repos`, `total_stars`, `max_stars`,
  `max_stars_nonfork`, `top_repo_nonfork` (ties → repository name). Ranking of final `primary`
  skills by `max_stars_nonfork` desc, then `n_repos` desc, then `content_sha` asc; missing stars
  count as 0 and are flagged.

## R10. Script numbering

- **Decision**: New main-pipeline scripts `5_estimate_agent_error.py`,
  `6_label_remaining_candidates.py`, `7_build_rq1_labels.py`, following stages 1–4 in execution
  order (constitution XI). Feature 001's RQ2 scripts (planned as 5–15, not implemented, RQ2
  currently paused) will be renumbered after 7 when they are planned again; the 002 experiment
  keeps its own numbers in `experiments/`.
- **Alternatives**: Numbers after 15 (breaks "files list the pipeline order" while 5–15 do not
  exist).

## R11. Long skills and prompt injection

- **Context size**: the largest candidate has 343,245 characters (≈ 90k tokens); with the
  template it fits the model's 1M-token context, so no truncation is applied. Script 6 logs the
  10 longest items in scope at start; an item failing with a context-length error is recorded as
  `failed` with that reason (never truncated silently).
- **Prompt injection**: the skill text is data (the template says so), the session has no tools,
  and a response is accepted only if it is a JSON object with one allowed label and a comment
  (FR-005); anything else is `invalid` and retried, then left `unlabeled` with its reason.
