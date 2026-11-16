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
}


def write_all() -> None:
    for name, (description, fields) in DATASETS.items():
        write_table_schema(name, fields, description)


if __name__ == "__main__":
    write_all()
