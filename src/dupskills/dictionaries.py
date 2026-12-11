"""Column documentation for every dataset; `python -m dupskills.dictionaries` writes the
Frictionless Table Schemas to docs/data-dictionary/ (SC-004)."""

from dupskills.schemas import Field, write_table_schema

SHA_FIELDS: list[Field] = [
    ("commit_sha", "string", "Commit SHA of the skill; empty because GitSkills stores no SHAs"),
    ("sha_status", "string", "`gitskills_no_sha` (Constitution II) or `enriched_from_git`"),
]

DATASETS: dict[str, tuple[str, list[Field]]] = {
    "population": (
        "Every GitSkills artifact row with its RQ1 population status (interim/population.csv).",
        [
            ("artifact_rowid", "integer", "SQLite rowid of the row in GitSkills `artifacts`"),
            ("skill_id", "string", "`<repo_full_name>:<path>`"),
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("path", "string", "Path of the file inside the repository"),
            ("content_sha", "string", "GitSkills `file_sha`; identical for byte-identical copies"),
            ("filename", "string", "Exact basename as found on GitHub"),
            ("location_class", "string", "GitSkills location class"),
            ("is_representative", "boolean", "GitSkills `dedup_primary`: enriched representative"),
            (
                "in_population",
                "boolean",
                "Representative named exactly `SKILL.md` with valid "
                "front matter and content (FR-003)",
            ),
            (
                "exclusion_reason",
                "string",
                "`not_exact_skill_md`, `invalid_frontmatter`, "
                "`no_content`, or empty (in population or non-representative copy)",
            ),
            *SHA_FIELDS,
        ],
    ),
    "population_exclusions": (
        "Population funnel counts (interim/population_exclusions.csv).",
        [
            ("step", "string", "`rows`, `representatives`, an exclusion reason, or `population`"),
            ("count", "integer", "Number of rows at that step"),
        ],
    ),
    "skill_candidates": (
        "Distinct skill contents matched by the skill heuristic (interim/skill_candidates.jsonl).",
        [
            ("content_sha", "string", "Content hash; one record per distinct content"),
            ("skill_id", "string", "Representative occurrence `<repo_full_name>:<path>`"),
            ("name", "string", "Front-matter name"),
            ("description", "string", "Front-matter description"),
            ("content", "string", "Full SKILL.md text"),
            ("matched_terms", "array", "Term ids from the heuristic YAML, in YAML order"),
            ("matched_fields", "array", "Fields with a match: `name`, `description`, `content`"),
            ("match_snippets", "array", "Up to ±80 characters around the first match of each term"),
            ("strength", "string", "`strong` if any strong term matched, else `weak`"),
            ("noncode_flags", "array", "Annotations for likely non-code senses (never filters)"),
            ("selection_reason", "string", "Human-readable reason for selection"),
            ("heuristic_version", "string", "Version of the heuristic YAML"),
            *SHA_FIELDS,
            ("n_copies", "integer", "Occurrences named exactly `SKILL.md` sharing this content"),
        ],
    ),
    "validation_items": (
        "Items selected for manual validation (interim/validation/<kind>/items.csv).",
        [
            (
                "item_id",
                "string",
                "Stable id: `skill-<content_sha[:12]>` or `commit-<repo_slug>-<sha[:12]>`",
            ),
            ("kind", "string", "`skill` or `commit`"),
            ("ref", "string", "Content hash (skills) or `<repo>@<sha>` (commits)"),
            ("stratum", "string", "Sampling stratum (heuristic strength)"),
            ("sampled", "boolean", "True when a sample was drawn instead of the full population"),
            ("sample_seed", "integer", "Random seed used for sampling"),
            ("sample_size", "integer", "Number of items in the validation set"),
            ("population_size", "integer", "Number of candidates before sampling"),
            ("link", "string", "GitHub URL of the item"),
        ],
    ),
    "reviewer_sheet": (
        "One reviewer's decisions (interim/validation/<kind>/{human,agent}.csv); hand-edited.",
        [
            ("item_id", "string", "Validation item id"),
            ("link", "string", "GitHub URL of the item"),
            ("content_path", "string", "File with the full skill text (`content/<item_id>.md`)"),
            ("matched_terms", "string", "Heuristic term ids that matched, `; `-separated"),
            ("matched_text", "string", "Exact text each term matched, `; `-separated"),
            (
                "decision",
                "string",
                "Skills: `primary`, `secondary`, `not_relevant`; commits: "
                "`duplication_related`, `not_duplication_related`; empty while pending",
            ),
            ("comment", "string", "Optional free text"),
        ],
    ),
    "skill_decisions": (
        "Consolidated skill validation decisions (processed/skill_decisions.csv).",
        [
            ("item_id", "string", "Validation item id"),
            ("kind", "string", "`skill`"),
            ("ref", "string", "Content hash"),
            ("decision_human", "string", "Human reviewer decision"),
            ("decision_agent", "string", "Agent (AI) reviewer decision"),
            ("final_decision", "string", "`primary`, `secondary`, or `not_relevant`"),
            (
                "origin",
                "string",
                "`agreement` or `human_decision` (disagreement; the human label is final)",
            ),
        ],
    ),
    "genealogies_quarterly": (
        "Clone genealogy observations per quarterly version "
        "(interim/primary_quarterly/genealogies/<slug>.jsonl; one row per clone class x version).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("genealogy_id", "string", "Genealogy id, stable within the repository"),
            ("lineage_id", "string", "Lineage id inside the genealogy (after splits)"),
            ("clone_class_id", "string", "Clone class at this version; empty for `dead` rows"),
            ("version_sha", "string", "Analyzed version (alias of 001's `merge_sha`)"),
            ("quarter", "string", "OmniCCG period label of the version, e.g. `2025-Q3` (UTC)"),
            ("committed_at", "string", "Committer timestamp, ISO 8601 with offset"),
            ("committed_date", "string", "Date part of `committed_at`"),
            ("committed_time", "string", "Time part of `committed_at`"),
            ("timezone", "string", "UTC offset of `committed_at`"),
            (
                "committed_at_source",
                "string",
                "`omniccg` (`version@date`) or `git` (expanded unchanged versions, stub)",
            ),
            ("commit_author", "string", "Author of the version's commit"),
            ("change_pattern", "string", "`none` (origin), `same`, `consistent`, `inconsistent`"),
            ("evolution_pattern", "string", "`none` (origin), `same`, `addition`, `subtraction`"),
            ("state", "string", "`born`, `alive`, or `dead` (lineage absent from this version)"),
            ("fragments", "array", "Clone fragments `{file, start_line, end_line, function}`"),
            ("n_fragments", "integer", "Number of fragments"),
            (
                "birth_type",
                "string",
                "OmniCCG birth label on a lineage's first version, else empty",
            ),
            ("death_type", "string", "OmniCCG death label on `dead` rows, else empty"),
            ("selection", "string", "`period` (002 quarterly) or `merge` (001)"),
            ("language", "string", "OmniCCG language code, e.g. `py`"),
            ("detector", "string", "Clone detector, `nicad`"),
            ("detector_config_hash", "string", "Hash of the detector/OmniCCG configuration"),
            ("extractor", "string", "`stub` or `omniccg`"),
        ],
    ),
    "primary_repositories": (
        "Repositories holding a SKILL.md copy of a primary duplication skill "
        "(interim/primary_quarterly/repositories.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("repo_slug", "string", "`owner__name`, used for paths"),
            ("url", "string", "GitHub URL"),
            ("skill_ids", "string", "`<repo>:<path>` of each primary copy, `;`-separated"),
            ("content_shas", "string", "Primary content hashes, `;`-separated"),
            ("n_primary_copies", "integer", "Number of primary `SKILL.md` copies"),
            ("language", "string", "GitHub primary language (GitSkills `repos.language`)"),
            ("stars", "integer", "GitSkills `repos.stars`"),
            ("is_fork", "boolean", "GitSkills `repos.is_fork`"),
            (
                "language_code",
                "string",
                "OmniCCG language code (`py`, `java`, `cs`, `rb`) or empty",
            ),
            ("eligibility", "string", "`eligible` or `excluded`"),
            (
                "exclusion_reason",
                "string",
                "`unknown_language`, `unsupported_language`, `fork`, or empty; later exclusions "
                "are in the final funnel",
            ),
            (
                "sha_status",
                "string",
                "`gitskills_no_sha`: the introduction SHA is recovered in "
                "skill_introductions.csv (Constitution II)",
            ),
        ],
    ),
    "primary_repository_funnel": (
        "Counts of script 16 (interim/primary_quarterly/repository_funnel.csv).",
        [
            ("step", "string", "`primary_repositories`, `eligible`, or `excluded`"),
            ("reason", "string", "Exclusion reason for `excluded`, else empty"),
            ("language", "string", "GitHub language, empty for totals or unknown language"),
            ("n_repositories", "integer", "Number of repositories"),
        ],
    ),
    "primary_clones": (
        "Clone/update result per eligible repository (interim/primary_quarterly/clones.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("clone_status", "string", "`cloned`, `updated`, or `failed`"),
            ("failure_reason", "string", "Git error for `failed`, else empty"),
            ("default_branch", "string", "Branch `origin/HEAD` points to"),
            ("head_sha", "string", "HEAD of the clone (the reference of every later stage)"),
            ("fetched_at", "string", "When the clone/fetch ran, ISO 8601 with offset"),
            ("anchor_sha", "string", "Last first-parent commit <= primary_quarterly.end"),
            (
                "anchor_committed_at",
                "string",
                "Committer timestamp of the anchor, ISO 8601 with offset",
            ),
        ],
    ),
    "primary_skill_introductions": (
        "Introduction of each primary skill path "
        "(interim/primary_quarterly/skill_introductions.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("skill_id", "string", "`<repo>:<path>`"),
            ("path", "string", "Skill path at GitSkills collection time"),
            ("intro_sha", "string", "First commit adding the file (following renames)"),
            ("intro_authored_at", "string", "Author timestamp, ISO 8601 with offset"),
            ("intro_committed_at", "string", "Committer timestamp, ISO 8601 with offset"),
            ("intro_quarter", "string", "Quarter of the committer date in UTC, e.g. `2025-Q3`"),
            ("removed_sha", "string", "Deletion commit after the introduction, if any"),
            ("removed_at", "string", "Committer timestamp of the deletion, ISO 8601 with offset"),
            ("readded", "boolean", "The file was added more than once"),
            ("status", "string", "`recovered`, `not_in_history`, or `after_window`"),
        ],
    ),
    "primary_adoptions": (
        "Adoption (earliest primary-skill introduction) per repository "
        "(interim/primary_quarterly/adoptions.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("adoption_sha", "string", "Commit of the earliest primary-skill introduction"),
            ("adoption_committed_at", "string", "Committer timestamp, ISO 8601 with offset"),
            (
                "adoption_committed_at_utc",
                "string",
                "Same instant in UTC: the before/after boundary",
            ),
            ("adoption_quarter", "string", "Quarter of the adoption, e.g. `2025-Q3`"),
            ("adoption_skill_id", "string", "Skill whose introduction is the adoption"),
            ("n_primary_skills", "integer", "Primary skills in the repository"),
            (
                "status",
                "string",
                "`recovered`, `adoption_unknown`, `before_window`, or `after_window`",
            ),
            ("reason", "string", "Why the adoption is unknown, else empty"),
        ],
    ),
    "quarterly_versions": (
        "One row per repository and quarter; replica of OmniCCG's quarterly selection "
        "(interim/primary_quarterly/quarterly_versions.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("quarter", "string", "`2025-Q1` ... `2026-Q3` (UTC, OmniCCG labels)"),
            ("quarter_start_utc", "string", "First second of the quarter, ISO 8601 with offset"),
            ("quarter_end_utc", "string", "Last second of the quarter, ISO 8601 with offset"),
            ("version_sha", "string", "Last commit of the quarter by committer date; else empty"),
            (
                "committed_at",
                "string",
                "Committer timestamp of `version_sha`, ISO 8601 with offset",
            ),
            ("authored_at", "string", "Author timestamp of `version_sha`, ISO 8601 with offset"),
            (
                "status",
                "string",
                "`analyzed`, `no_commits` (no commit in the quarter), or `no_version` "
                "(before the first commit)",
            ),
            (
                "carried_from_quarter",
                "string",
                "For `no_commits`: quarter whose version holds the code",
            ),
            (
                "entered_later",
                "boolean",
                "`version_sha` is not an ancestor of the first-parent commit at the quarter end",
            ),
            ("seq", "integer", "Position among analyzed versions (OmniCCG order)"),
            ("period", "string", "`before`, `after`, or `unknown` (adoption unknown)"),
            ("adoption_committed_at_utc", "string", "Adoption boundary, ISO 8601 with offset"),
            (
                "n_commits_in_quarter",
                "integer",
                "Commits of the quarter in OmniCCG's eligible range",
            ),
        ],
    ),
    "genealogy_runs": (
        "Outcome of the genealogy extraction per analyzed version "
        "(interim/primary_quarterly/genealogy_runs.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("quarter", "string", "Quarter of the version"),
            ("version_sha", "string", "Analyzed version"),
            ("omniccg_match", "boolean", "OmniCCG selected exactly the replica's versions"),
            ("run_status", "string", "`ok`, `failed`, or `no_clones`"),
            ("reason", "string", "Failure reason, else empty"),
            ("extractor", "string", "`stub` or `omniccg`"),
            ("omniccg_version", "string", "Git SHA of the OmniCCG source, when known"),
            (
                "clone_density",
                "number",
                "OmniCCG clone density (%) of the version; empty for the stub",
            ),
        ],
    ),
    "quarterly_metrics": (
        "Clone metrics per repository and quarter "
        "(interim/primary_quarterly/quarterly_metrics.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("quarter", "string", "Quarter"),
            ("version_sha", "string", "Analyzed version; empty for `no_commits`/`no_version`"),
            ("n_clone_classes", "integer", "Clone classes present"),
            ("n_fragments", "integer", "Clone fragments in those classes"),
            ("cloned_loc", "integer", "Lines covered by at least one fragment"),
            (
                "total_loc",
                "integer",
                "Lines of analyzed files (language extension, no `test` in name)",
            ),
            ("clone_ratio", "number", "`cloned_loc / total_loc`; empty when `total_loc` is 0"),
            ("clone_density", "number", "OmniCCG clone density (%)"),
            ("genealogies_born", "integer", "Genealogies whose first version is this one"),
            ("genealogies_dead", "integer", "Lineages that disappeared at this version"),
            (
                "status",
                "string",
                "`analyzed`, `no_commits`, `no_version`, `failed`, or `no_clones`",
            ),
            (
                "carried_forward",
                "boolean",
                "Metrics copied from `carried_from_quarter` (`no_commits`)",
            ),
        ],
    ),
    "adoption_comparison": (
        "Before/after adoption summaries per repository and metric "
        "(processed/primary_quarterly/adoption_comparison.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("language", "string", "GitHub language"),
            (
                "metric",
                "string",
                "`n_clone_classes`, `n_fragments`, `cloned_loc`, or `clone_ratio`",
            ),
            ("adoption_committed_at_utc", "string", "Before/after boundary, ISO 8601 with offset"),
            (
                "n_before",
                "integer",
                "Quarters with a value before adoption (incl. carried forward)",
            ),
            ("n_after", "integer", "Quarters with a value at or after adoption"),
            ("mean_before", "number", "Mean before adoption"),
            ("median_before", "number", "Median before adoption"),
            ("first_before", "number", "First value before adoption"),
            ("last_before", "number", "Last value before adoption"),
            ("mean_after", "number", "Mean after adoption"),
            ("median_after", "number", "Median after adoption"),
            ("first_after", "number", "First value after adoption"),
            ("last_after", "number", "Last value after adoption"),
            ("delta_median", "number", "`median_after - median_before`"),
            ("delta_adjacent", "number", "`first_after - last_before` (change around adoption)"),
            (
                "direction",
                "string",
                "`decreased`, `increased`, `unchanged`; empty if not comparable",
            ),
            ("comparable", "boolean", "At least one value in each period"),
            (
                "flag",
                "string",
                "`no_before_period`, `no_after_period`, `adoption_unknown`, or empty",
            ),
        ],
    ),
    "quarterly_clone_dataset": (
        "Final dataset: one row per repository and quarter "
        "(processed/primary_quarterly/quarterly_clone_dataset.csv).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("language", "string", "GitHub language"),
            ("stars", "integer", "GitSkills `repos.stars`"),
            ("quarter", "string", "Quarter, e.g. `2025-Q3`"),
            ("quarter_end_utc", "string", "Last second of the quarter, ISO 8601 with offset"),
            ("version_sha", "string", "Analyzed version; empty when `status` explains its absence"),
            ("committed_at", "string", "Committer timestamp of the version"),
            (
                "status",
                "string",
                "`analyzed`, `no_commits`, `no_version`, `failed`, or `no_clones`",
            ),
            (
                "carried_from_quarter",
                "string",
                "For `no_commits`: quarter whose version holds the code",
            ),
            ("carried_forward", "boolean", "Metrics copied from `carried_from_quarter`"),
            ("entered_later", "boolean", "Version came from a branch merged after the quarter"),
            ("n_commits_in_quarter", "integer", "Commits of the quarter"),
            ("period", "string", "`before`, `after`, or `unknown`"),
            ("adoption_sha", "string", "Adoption commit"),
            ("adoption_committed_at_utc", "string", "Adoption boundary"),
            ("n_clone_classes", "integer", "Clone classes present"),
            ("n_fragments", "integer", "Clone fragments"),
            ("cloned_loc", "integer", "Lines covered by at least one fragment"),
            ("total_loc", "integer", "Lines of analyzed files"),
            ("clone_ratio", "number", "`cloned_loc / total_loc`"),
            ("clone_density", "number", "OmniCCG clone density (%)"),
            ("genealogies_born", "integer", "Genealogies born at this version"),
            ("genealogies_dead", "integer", "Lineages that disappeared at this version"),
        ],
    ),
    "final_repository_funnel": (
        "Repository counts from selection to comparison "
        "(processed/primary_quarterly/repository_funnel.csv).",
        [
            (
                "step",
                "string",
                "`primary_repositories`, `eligible`, `excluded`, `cloned`, "
                "`adoption_recovered`, or `comparable`",
            ),
            (
                "reason",
                "string",
                "For `excluded`: `unsupported_language`, `unknown_language`, `fork`, "
                "`clone_failed`, `adoption_unknown`, `no_before_period`, `no_after_period`",
            ),
            ("language", "string", "GitHub language"),
            ("n_repositories", "integer", "Number of repositories"),
        ],
    ),
    "agent_error_items": (
        "Agent vs. final label on the 380 validated items (processed/agent_error_items.csv).",
        [
            ("item_id", "string", "Validation item id"),
            ("stratum", "string", "Heuristic stratum: `strong` or `weak`"),
            ("agent_label", "string", "Agent decision (`primary`, `secondary`, or `not_relevant`)"),
            (
                "final_label",
                "string",
                "Final validated label (`primary`, `secondary`, or `not_relevant`)",
            ),
            ("match", "boolean", "`agent_label == final_label`"),
        ],
    ),
    "agent_labels": (
        "Agent-only labels of the in-scope candidates (interim/agent_labels/labels.csv).",
        [
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("content_sha", "string", "Content hash"),
            ("stratum", "string", "`strong` or `weak`"),
            ("status", "string", "`ok`, `invalid`, `failed`, or `pending`"),
            (
                "agent_label",
                "string",
                "`primary`, `secondary`, or `not_relevant`; empty unless `ok`",
            ),
            ("comment", "string", "Agent's justification"),
            ("attempts", "integer", "Attempts so far"),
            ("last_reason", "string", "Reason of the last failed/invalid attempt"),
            ("model", "string", "Model id (run manifest)"),
            ("template_sha256", "string", "SHA-256 of the prompt template"),
            ("prompt_sha256", "string", "SHA-256 of this item's rendered prompt"),
            ("input_tokens", "integer", "Input tokens (non-cached), summed over attempts"),
            ("output_tokens", "integer", "Output tokens, summed over attempts"),
            (
                "cache_creation_tokens",
                "integer",
                "Cache-creation input tokens, summed over attempts",
            ),
            ("cache_read_tokens", "integer", "Cache-read input tokens, summed over attempts"),
            ("cost_usd", "number", "Cost in USD at list price, summed over attempts"),
            ("duration_ms", "integer", "Duration of the last attempt"),
            ("labeled_at", "string", "When the valid response was stored, ISO 8601 with offset"),
        ],
    ),
    "agent_attempts": (
        "Append-only log of agent calls (interim/agent_labels/attempts.csv).",
        [
            ("item_id", "string", "Item id"),
            ("attempt", "integer", "Attempt number, from 1"),
            (
                "status",
                "string",
                "`ok`, `invalid`, `failed`, or `usage_limit` "
                "(refused by the subscription quota; not counted as an attempt)",
            ),
            ("reason", "string", "Failure or invalid-response reason"),
            ("cost_usd", "number", "Cost of this call in USD (list price)"),
            ("input_tokens", "integer", "Input tokens"),
            ("output_tokens", "integer", "Output tokens"),
            ("cache_creation_tokens", "integer", "Cache-creation input tokens"),
            ("cache_read_tokens", "integer", "Cache-read input tokens"),
            ("duration_ms", "integer", "Call duration"),
            ("prompt_sha256", "string", "SHA-256 of the rendered prompt sent"),
            ("finished_at", "string", "ISO 8601 with offset"),
        ],
    ),
    "agent_ledger": (
        "Per-batch progress and cost of the labeling runs (interim/agent_labels/ledger.csv).",
        [
            ("run_id", "string", "Run identifier (start timestamp)"),
            ("batch", "integer", "Batch number within the run"),
            ("started_at", "string", "ISO 8601 with offset"),
            ("finished_at", "string", "ISO 8601 with offset"),
            ("items_sent", "integer", "Items sent in the batch"),
            ("ok", "integer", "Valid labels"),
            ("invalid", "integer", "Invalid responses"),
            ("failed", "integer", "Failed calls"),
            ("batch_cost_usd", "number", "Cost of the batch"),
            ("cumulative_cost_usd", "number", "Cost of all runs so far"),
            ("done_total", "integer", "Items with a valid label"),
            ("pending_total", "integer", "Items still to label"),
            ("mean_cost_per_item", "number", "Mean cost per call so far"),
            ("projected_total_usd", "number", "Cumulative + pending x mean"),
            ("budget_usd", "number", "Approved budget"),
            (
                "stop_reason",
                "string",
                "`completed`, `budget`, `interrupted`, `usage_limit`, or empty",
            ),
        ],
    ),
    "manual_labels": (
        "Human labels of candidates the agent could not label (interim/manual_labels.csv); "
        "hand-edited, origin `manual` in rq1_labels.",
        [
            (
                "item_id",
                "string",
                "`skill-<content_sha[:12]>`; not validated, no valid agent label",
            ),
            ("label", "string", "`primary`, `secondary`, or `not_relevant`"),
            ("comment", "string", "Justification, including why the agent could not label it"),
            ("labeled_by", "string", "Who labeled it"),
            ("labeled_at", "string", "Date, ISO 8601"),
        ],
    ),
    "rq1_labels": (
        "Final RQ1 labels of all 31,502 candidates (processed/rq1_labels.csv).",
        [
            ("content_sha", "string", "Content hash"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("skill_id", "string", "Representative occurrence `<repo>:<path>`"),
            ("stratum", "string", "`strong` or `weak`"),
            ("final_label", "string", "`primary`, `secondary`, `not_relevant`; empty if unlabeled"),
            (
                "origin",
                "string",
                "`validated` (human + agent), `agent_only`, `manual` (human only), or `unlabeled`",
            ),
            ("agent_label", "string", "Agent's label (validation or feature 003 run)"),
            (
                "comment",
                "string",
                "Agent comment (`agent_only`, `validated`) or human comment (`manual`)",
            ),
            ("unlabeled_reason", "string", "For `unlabeled`: last failure reason"),
            ("model", "string", "Agent model id"),
            ("prompt_template", "string", "Prompt template file (prompt version)"),
            ("template_sha256", "string", "SHA-256 of the prompt template"),
            ("n_copies", "integer", "`SKILL.md` copies with this content"),
            ("n_repos", "integer", "Repositories holding a copy"),
            ("n_fork_repos", "integer", "Of those, forks"),
            ("total_stars", "integer", "Sum of stars of those repositories"),
            ("max_stars", "integer", "Stars of the most popular repository (forks included)"),
            ("top_repo", "string", "Repository with `max_stars`"),
            ("top_repo_is_fork", "boolean", "Whether `top_repo` is a fork"),
            ("max_stars_nonfork", "integer", "Stars of the most popular non-fork repository"),
            ("top_repo_nonfork", "string", "Repository with `max_stars_nonfork`"),
            (
                "stars_missing",
                "boolean",
                "Some repository lacked GitSkills metadata (counted as 0)",
            ),
            *SHA_FIELDS,
        ],
    ),
    "rq1_counts": (
        "Counts per label x origin x stratum with corrected estimates (processed/rq1_counts.csv).",
        [
            ("label", "string", "`primary`, `secondary`, or `not_relevant`"),
            ("origin", "string", "`validated`, `agent_only`, `manual`, or `all`"),
            ("stratum", "string", "`strong`, `weak`, or `all`"),
            ("n_contents", "integer", "Distinct contents"),
            ("n_skill_copies", "integer", "`SKILL.md` copies"),
            ("n_repos", "integer", "Distinct repositories"),
            (
                "corrected_n_contents",
                "number",
                "Count corrected for agent misclassification (origin `all`)",
            ),
            ("ci95_low", "number", "Bootstrap 95% lower bound of the corrected count"),
            ("ci95_high", "number", "Bootstrap 95% upper bound of the corrected count"),
            (
                "agent_precision",
                "number",
                "Agent precision for this label and stratum (validated sample)",
            ),
            ("agent_precision_ci95_low", "number", "Wilson 95% lower bound"),
            ("agent_precision_ci95_high", "number", "Wilson 95% upper bound"),
            ("agent_recall", "number", "Agent recall for this label and stratum"),
        ],
    ),
    "primary_ranking": (
        "Primary skills ranked by repository stars (processed/primary_ranking.csv).",
        [
            ("rank", "integer", "1 = most popular"),
            ("content_sha", "string", "Content hash"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("skill_id", "string", "Representative occurrence `<repo>:<path>`"),
            ("origin", "string", "`validated`, `agent_only`, or `manual`"),
            ("max_stars_nonfork", "integer", "Stars of the most popular non-fork repository"),
            ("top_repo_nonfork", "string", "That repository"),
            ("top_repo_url", "string", "Its GitHub URL"),
            ("n_repos", "integer", "Repositories holding a copy"),
            ("n_fork_repos", "integer", "Of those, forks"),
            ("total_stars", "integer", "Sum of stars"),
            ("skill_url", "string", "GitHub URL of the representative skill file"),
            ("content_path", "string", "Full skill text (`processed/primary/<item_id>.md`)"),
            *SHA_FIELDS,
        ],
    ),
    "coding_assignments": (
        "Round and coder pair of every curated primary skill (interim/coding/"
        "coding_assignments.csv).",
        [
            ("round", "integer", "Coding round: 10 skills in round 1, then 6 per round"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("skill", "string", "Skill name taken from the file name"),
            ("repo", "string", "GitHub `owner/name` of the top repository"),
            ("path", "string", "Path of the SKILL.md inside the repository"),
            ("link", "string", "GitHub URL of the skill file"),
            ("file", "string", "File of the skill in `all_62_primary/`"),
            ("origin", "string", "`validated` (human + agent) or `agent_only`"),
            ("coder_a", "string", "First coder of the pair"),
            ("coder_b", "string", "Second coder of the pair"),
        ],
    ),
    "coding_exclusions": (
        "Primary skills excluded before coding (interim/coding/coding_exclusions.csv).",
        [
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("skill", "string", "Skill name taken from the file name"),
            (
                "reason",
                "string",
                "`near_duplicate`, `too_short`, `empty_sections`, or `non_english`",
            ),
            ("comment", "string", "Evidence for the exclusion"),
        ],
    ),
    "coder_sheet": (
        "One coder's qualitative coding (interim/coding/coding_<coder>.csv); hand-edited, "
        "one row per excerpt and code.",
        [
            ("round", "integer", "Coding round of the skill"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("skill", "string", "Skill name"),
            ("link", "string", "GitHub URL of the skill file"),
            (
                "dimension",
                "string",
                "`RQ1-objetivo`, `RQ2-deteccao`, `RQ2-tipo-declarado`, "
                "`RQ2-tipo-alcancavel`, or `RQ3-gerencia`",
            ),
            ("excerpt", "string", "Literal excerpt of the skill that supports the code"),
            (
                "code",
                "string",
                "Code from `codebook.csv`; `ausente` if the skill lacks the dimension",
            ),
            ("codebook_version", "string", "Codebook version used to code the row"),
            ("coder", "string", "`denis`, `italo`, or `thiago`"),
        ],
    ),
    "consensus_sheet": (
        "Consensus of a coder pair (interim/coding/consensus_<a>_<b>.csv); hand-edited after "
        "both coders finish, one row per skill and dimension.",
        [
            ("round", "integer", "Coding round of the skill"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("skill", "string", "Skill name"),
            ("link", "string", "GitHub URL of the skill file"),
            (
                "dimension",
                "string",
                "`RQ1-objetivo`, `RQ2-deteccao`, `RQ2-tipo-declarado`, "
                "`RQ2-tipo-alcancavel`, or `RQ3-gerencia`",
            ),
            ("coder_a", "string", "First coder of the pair"),
            ("coder_b", "string", "Second coder of the pair"),
            (
                "best",
                "string",
                "Coder whose extraction was chosen, or `nova` for one written together",
            ),
            ("excerpt", "string", "Chosen literal excerpt of the skill"),
            ("code", "string", "Chosen code from `codebook.csv`"),
            ("origin", "string", "`acordo` (coders agreed) or `discussao` (settled by discussion)"),
            ("codebook_version", "string", "Codebook version used to code the row"),
        ],
    ),
    "codebook": (
        "Versioned codebook of the qualitative coding (interim/coding/codebook.csv); hand-edited.",
        [
            ("codebook_version", "string", "Version in which the code was added or changed"),
            ("dimension", "string", "Dimension (RQ) the code belongs to"),
            ("code", "string", "Code identifier"),
            ("definition", "string", "What the code means"),
            ("include_when", "string", "When to apply the code"),
            ("exclude_when", "string", "When not to apply the code"),
            ("example_item_id", "string", "Skill holding an example excerpt"),
            ("example_excerpt", "string", "Example excerpt"),
            ("added_round", "integer", "Round in which the code appeared; 0 = protocol"),
            ("added_by", "string", "Coder who proposed the code, or `protocolo`"),
            ("source", "string", "Literature source of a closed code, or `protocolo`"),
        ],
    ),
    "before_after_window_commits": (
        "Every commit OmniCCG analyzes in the windows of each selected project "
        "(interim/before_after/window_commits.csv, stage 12b); the same commits are in "
        "`commits/<owner>__<name>.txt`, the OmniCCG `--commits` lists.",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("history_index", "integer", "Position in OmniCCG's order, oldest first, from 0"),
            ("window", "string", "`before` (ahead of the adoption commit) or `after`"),
            (
                "point_index",
                "integer",
                "Commits from adoption: -k..-1 before (baseline -1), 0 = adoption",
            ),
            ("sha", "string", "Full commit hash"),
            ("committed_at", "string", "Committer time, UTC (ISO 8601)"),
            ("authored_at", "string", "Author time, UTC (ISO 8601)"),
            ("is_merge", "boolean", "More than one parent"),
            ("is_adoption", "boolean", "The adoption commit (point 0)"),
            ("is_baseline", "boolean", "Last commit before adoption (point -1)"),
            ("summary", "string", "First line of the commit message"),
        ],
    ),
    "before_after_window_commit_messages": (
        "Full message of every window commit of each selected project "
        "(interim/before_after/window_commit_messages.jsonl, stage 12b); same commits and "
        "order as window_commits.csv.",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("sha", "string", "Full commit hash"),
            ("window", "string", "`before` (ahead of the adoption commit) or `after`"),
            (
                "point_index",
                "integer",
                "Commits from adoption: -k..-1 before (baseline -1), 0 = adoption",
            ),
            ("author_name", "string", "Commit author's name as recorded by git"),
            ("message", "string", "Full commit message: subject, body and trailers"),
        ],
    ),
    "before_after_language_overrides": (
        "Researcher's corrections of a project's main language (config/before_after/"
        "language_overrides.csv, read by stage 10); hand-edited, one row per project.",
        [
            ("repo_full_name", "string", "GitHub `owner/name`; must be a candidate project"),
            ("language", "string", "Main language found in the code; a key of `languages`"),
            ("gitskills_language", "string", "Language GitSkills gave, kept for the record"),
            ("evidence", "string", "How the main language was established"),
        ],
    ),
    "manual_exclusions": (
        "Researcher's manual exclusions of primary skills (config/curation/"
        "manual_exclusions.csv); hand-edited, one row per skill and reason.",
        [
            ("item_id", "string", "`skill-<content_sha[:12]>`; must exist in `_index.csv`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`; must match"),
            ("reason", "string", "`too_short`, `empty_sections`, or `non_english`"),
            ("comment", "string", "Researcher's evidence for the exclusion"),
        ],
    ),
    "curation_decisions": (
        "Curation decision of every primary skill (processed/curation/curation_decisions.csv).",
        [
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("skill", "string", "Skill name taken from the file name"),
            ("repo", "string", "GitHub `owner/name` of the top repository"),
            ("path", "string", "Path of the SKILL.md inside the repository"),
            ("link", "string", "GitHub URL of the skill file"),
            ("origin", "string", "`validated`, `agent_only`, or `manual`"),
            *SHA_FIELDS,
            ("stars", "integer", "Stars of the top repository"),
            ("body_chars", "integer", "Characters of the body (no frontmatter, stripped)"),
            ("links", "integer", "Inline Markdown links `[text](target)` in the body"),
            ("decision", "string", "`kept` or `excluded`"),
            ("reasons", "string", "`;`-joined reasons, sorted; empty when kept"),
            ("reason_sources", "string", "`;`-joined `manual`/`similarity`, aligned with reasons"),
            ("comment", "string", "`;`-joined comments of the reasons"),
            ("group_id", "string", "Near-duplicate group (`g01`, ...); empty if none"),
            (
                "representative_item_id",
                "string",
                "Kept representative of a `near_duplicate`; empty otherwise",
            ),
            ("max_similarity", "number", "Highest word-set Jaccard to any other skill"),
            ("max_similarity_item_id", "string", "Skill with that similarity"),
        ],
    ),
    "curation_reasons": (
        "Every exclusion reason of the curation, one row per skill and reason "
        "(processed/curation/curation_reasons.csv).",
        [
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            (
                "reason",
                "string",
                "`too_short`, `empty_sections`, `non_english`, or `near_duplicate`",
            ),
            ("source", "string", "`manual` (researcher) or `similarity` (computed)"),
            ("comment", "string", "Researcher evidence, or similarity to the representative"),
            ("representative_item_id", "string", "Kept representative for `near_duplicate`"),
        ],
    ),
    "similarity_pairs": (
        "Word-set Jaccard index of every pair of primary skills "
        "(processed/curation/similarity_pairs.csv).",
        [
            ("item_id_a", "string", "First skill (smaller `n`)"),
            ("n_a", "integer", "Its number"),
            ("item_id_b", "string", "Second skill"),
            ("n_b", "integer", "Its number"),
            ("jaccard", "number", "Shared distinct lower-cased words / words in either (0-1)"),
            ("at_or_above_threshold", "boolean", "`jaccard >= near_duplicate_threshold`"),
        ],
    ),
    "near_duplicate_groups": (
        "Groups of near-duplicate primary skills (processed/curation/near_duplicate_groups.csv).",
        [
            ("group_id", "string", "`g01`, `g02`, ... in order of the smallest member `n`"),
            ("members", "string", "`;`-joined item ids, in `n` order"),
            ("members_n", "string", "`;`-joined numbers"),
            (
                "representative_item_id",
                "string",
                "Kept member; empty for a `manual_only` group",
            ),
            ("rule", "string", "`max_stars_then_min_item_id`"),
            ("note", "string", "`manual_only` when every member was excluded manually"),
        ],
    ),
    "kept_skills": (
        "Primary skills kept by the curation, read by stages 9 and 10 "
        "(processed/curation/kept_skills.csv).",
        [
            ("n", "integer", "Number of the skill in `all_62_primary/_index.csv`"),
            ("item_id", "string", "`skill-<content_sha[:12]>`"),
            ("skill", "string", "Skill name taken from the file name"),
            ("repo", "string", "GitHub `owner/name` of the top repository"),
            ("path", "string", "Path of the SKILL.md inside the repository"),
            ("link", "string", "GitHub URL of the skill file"),
            ("file", "string", "File of the skill in `all_62_primary/`"),
            ("origin", "string", "`validated`, `agent_only`, or `manual`"),
            ("stars", "integer", "Stars of the top repository"),
        ],
    ),
    "before_after_candidates": (
        "Projects holding a curated primary skill, with every eligibility rule, status and rank "
        "(interim/before_after/candidates.csv; written by stage 10, completed by stage 12).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`, key"),
            ("repo_slug", "string", "`owner__name`, folder of the clone"),
            ("url", "string", "Clone URL"),
            ("skill_item_ids", "string", "`;`-joined item ids of the primary skills it holds"),
            ("skill_paths", "string", "`;`-joined paths of those SKILL.md copies, same order"),
            (
                "representative_item_ids",
                "string",
                "`;`-joined kept skills they count as (005 near-duplicate representative)",
            ),
            (
                "label_origin",
                "string",
                "Strongest origin of its labels: validated > manual > agent_only",
            ),
            ("language", "string", "Main language: GitSkills, or the researcher's correction"),
            (
                "language_source",
                "string",
                "`gitskills`, or `manual` when set by config/before_after/language_overrides.csv",
            ),
            ("language_code", "string", "MeClonDe language code; empty if unsupported"),
            ("stars", "integer", "Stars in the GitSkills snapshot"),
            ("is_fork", "boolean", "Fork in the GitSkills snapshot"),
            ("rule_reachable", "boolean", "Clone or fetch succeeded; empty when not evaluated"),
            ("rule_not_fork", "boolean", "Not a fork; empty when not evaluated"),
            (
                "rule_has_source",
                "boolean",
                "Default branch holds files of its language; empty when not evaluated",
            ),
            (
                "rule_language_supported",
                "boolean",
                "Main language is analyzed by MeClonDe; empty when not evaluated",
            ),
            (
                "rule_adoption_known",
                "boolean",
                "A primary skill commit exists before the cut-off; empty when not evaluated",
            ),
            (
                "rule_lifetime",
                "boolean",
                "History before adoption >= skill age (FR-005); empty when not evaluated",
            ),
            (
                "rule_full_interval",
                "boolean",
                "At least one full 30-day interval per window; empty when not evaluated",
            ),
            (
                "rule_activity_before",
                "boolean",
                "Commits before >= minimum (FR-007); empty when not evaluated",
            ),
            (
                "rule_activity_after",
                "boolean",
                "Commits after >= minimum (FR-007); empty when not evaluated",
            ),
            (
                "rule_active_intervals_before",
                "boolean",
                "Commits in every 30-day before-interval (FR-007a); empty when not evaluated",
            ),
            (
                "status",
                "string",
                "`listed` (stage 10), then `selected`, `eligible_not_selected` or `excluded`",
            ),
            ("reason", "string", "First failing rule (both activity reasons, `;`-joined)"),
            ("rank", "integer", "Rank among eligible projects; empty otherwise"),
        ],
    ),
    "before_after_clone_log": (
        "Outcome of cloning each listed project (interim/before_after/clone_log.csv, stage 11).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("clone_status", "string", "`cloned`, `updated` or `failed`"),
            ("failure_reason", "string", "Git error when failed"),
            ("default_branch", "string", "Branch `origin/HEAD` points to"),
            ("head_sha", "string", "HEAD of the clone, the reference of later stages"),
            ("fetched_at", "string", "When the clone was made or updated (ISO 8601)"),
        ],
    ),
    "before_after_adoption": (
        "Adoption, windows and commit counts per cloned project "
        "(interim/before_after/adoption.csv, stage 12).",
        [
            ("repo_full_name", "string", "GitHub `owner/name`"),
            ("skill_item_id", "string", "Primary skill whose commit is the adoption"),
            ("skill_path", "string", "Its path in the repository"),
            ("adoption_sha", "string", "Earliest primary-skill commit before the cut-off (FR-003)"),
            ("adoption_at", "string", "Its committer time, UTC (ISO 8601)"),
            ("first_commit_at", "string", "Earliest committer time in the history, UTC"),
            ("cutoff_at", "string", "Cut-off (FR-004)"),
            ("skill_age_days", "number", "D = cut-off - adoption, in days"),
            ("history_before_days", "number", "adoption - first commit, in days"),
            ("intervals_n", "integer", "floor(D / 30): sampled intervals per window"),
            ("since_date", "date", "First day of the first before-interval (OmniCCG --since)"),
            ("until_date", "date", "Last day of the last after-interval (OmniCCG --until)"),
            ("commits_before", "integer", "Non-merge commits in [adoption - D, adoption)"),
            (
                "commits_after",
                "integer",
                "Non-merge commits in [adoption, cut-off], adoption excluded",
            ),
            (
                "same_day_pre_adoption_commits",
                "integer",
                "Commits on the UTC adoption day before adoption (research R3)",
            ),
            (
                "later_events",
                "string",
                "`;`-joined `kind:item_id:sha7:date` (added, renamed, removed) up to the cut-off",
            ),
            (
                "active_intervals_before",
                "integer",
                "Before-intervals with a non-merge commit (FR-007a); must equal `intervals_n`",
            ),
        ],
    ),
}


# Stage 14 (feature 004): the 002 observation fields, with the MeClonDe ones of 004.
_BA_OBSERVATION_FIELDS = [
    (name, kind, text)
    for name, kind, text in DATASETS["genealogies_quarterly"][1]
    if name not in ("quarter", "selection", "detector")
]
DATASETS["before_after_observations"] = (
    "Clone genealogy observations of every window commit, one row per clone class x version "
    "and threshold (processed/before_after/observations.jsonl, stage 14).",
    [
        *_BA_OBSERVATION_FIELDS,
        ("quarter", "string", "Empty (feature 004 has no periods)"),
        ("selection", "string", "`commits`: OmniCCG analyzed the explicit list of versions"),
        ("detector", "string", "Clone detector, `meclonde`"),
        ("death_label", "string", "The lineage's OmniCCG death label; `None` while alive"),
        ("threshold", "number", "MeClonDe acceptance threshold of the run"),
        ("window", "string", "`before` or `after` the adoption commit"),
        ("point_index", "integer", "Commits from adoption: -k..-1 before, 0 = adoption"),
    ],
)
DATASETS["before_after_versions"] = (
    "Every window commit of each project and threshold, with the outcome of its OmniCCG run "
    "(processed/before_after/versions.csv, stage 14).",
    [
        ("repo_full_name", "string", "GitHub `owner/name`"),
        ("threshold", "number", "MeClonDe acceptance threshold of the run"),
        ("history_index", "integer", "Position in OmniCCG's order, oldest first, from 0"),
        ("window", "string", "`before` (ahead of the adoption commit) or `after`"),
        (
            "point_index",
            "integer",
            "Commits from adoption: -k..-1 before (baseline -1), 0 = adoption",
        ),
        ("version_sha", "string", "Full commit hash"),
        ("committed_at", "string", "Committer time, UTC (ISO 8601)"),
        ("is_merge", "boolean", "More than one parent"),
        ("is_adoption", "boolean", "The adoption commit (point 0)"),
        ("is_baseline", "boolean", "Last commit before adoption (point -1)"),
        ("status", "string", "`analyzed` or `failed` (the whole run of the project failed)"),
        ("clone_classes", "integer", "Live clone classes at the version; empty when failed"),
        ("clone_density", "number", "OmniCCG clone density (%); empty when failed or unknown"),
    ],
)


def write_all() -> None:
    for name, (description, fields) in DATASETS.items():
        write_table_schema(name, fields, description)


if __name__ == "__main__":
    write_all()
