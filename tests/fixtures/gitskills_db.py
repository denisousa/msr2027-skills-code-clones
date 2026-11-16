"""Build a tiny SQLite database with GitSkills' exact schema for offline tests."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE artifact_siblings (
    repo_full_name TEXT NOT NULL, artifact_path TEXT NOT NULL, entry_name TEXT NOT NULL,
    entry_type TEXT, entry_size INTEGER, entry_sha TEXT, content TEXT,
    content_fetched INTEGER DEFAULT 0, skipped_reason TEXT,
    PRIMARY KEY (repo_full_name, artifact_path, entry_name));
CREATE TABLE "artifacts" (
    repo_full_name TEXT NOT NULL, path TEXT NOT NULL, filename TEXT, location_class TEXT,
    file_sha TEXT, discovered_at TEXT, content TEXT, content_fetched INTEGER DEFAULT 0,
    frontmatter_valid INTEGER, name TEXT, description TEXT, body_chars INTEGER,
    history_fetched INTEGER DEFAULT 0, composition_fetched INTEGER DEFAULT 0,
    dedup_primary INTEGER, first_commit_at TEXT, last_commit_at TEXT, commit_count INTEGER,
    sibling_count INTEGER, sibling_bytes INTEGER, has_scripts INTEGER, has_references INTEGER,
    content_sha_ok INTEGER, composition_truncated INTEGER, first_commit_author TEXT,
    first_commit_author_type TEXT, first_commit_message TEXT, last_commit_author TEXT,
    last_commit_author_type TEXT, last_commit_message TEXT,
    PRIMARY KEY (repo_full_name, path));
CREATE TABLE mining_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT, artifact_type TEXT NOT NULL, query TEXT NOT NULL,
    started_at TEXT NOT NULL, finished_at TEXT, discovered INTEGER DEFAULT 0, note TEXT);
CREATE TABLE repos (
    full_name TEXT PRIMARY KEY, owner TEXT, stars INTEGER, forks INTEGER, is_fork INTEGER,
    language TEXT, license TEXT, description TEXT, created_at TEXT, pushed_at TEXT,
    metadata_fetched INTEGER DEFAULT 0);
CREATE INDEX idx_artifacts_repo ON artifacts(repo_full_name);
CREATE INDEX idx_artifacts_sha ON artifacts(file_sha);
CREATE INDEX idx_repos_meta ON repos(metadata_fetched);
"""

# (repo, path, filename, sha, frontmatter_valid, dedup_primary, name, description, body)
ARTIFACTS = [
    (
        "acme/api",
        ".claude/skills/dedup/SKILL.md",
        "SKILL.md",
        "sha_strong",
        1,
        1,
        "dedup-code",
        "Find and remove code duplication",
        "Detect duplicated code and code clones, then extract shared helpers.",
    ),
    ("beta/web", ".claude/skills/dedup/SKILL.md", "SKILL.md", "sha_strong", 1, 0, None, None, None),
    ("gamma/cli", "skills/dedup/skill.md", "skill.md", "sha_strong", 1, 0, None, None, None),
    (
        "acme/api",
        ".claude/skills/style/SKILL.md",
        "SKILL.md",
        "sha_desc",
        1,
        1,
        "style",
        "Keep code clean and avoid duplicate code",
        "Use clear names.",
    ),
    (
        "delta/lib",
        ".claude/skills/py/SKILL.md",
        "SKILL.md",
        "sha_dry",
        1,
        1,
        "python-style",
        "Python conventions",
        "Keep it DRY and readable.",
    ),
    (
        "eps/data",
        ".claude/skills/csv/SKILL.md",
        "SKILL.md",
        "sha_data",
        1,
        1,
        "csv-cleaner",
        "Clean CSV files",
        "Remove duplicate rows before loading.",
    ),
    (
        "zeta/app",
        ".claude/skills/none/SKILL.md",
        "SKILL.md",
        "sha_none",
        1,
        1,
        "deploy",
        "Deploy the app",
        "Run the deploy script. Use a dry run first.",
    ),
    (
        "eta/old",
        "docs/skill.md",
        "skill.md",
        "sha_lower",
        1,
        1,
        "old",
        "Legacy",
        "Avoid code duplication.",
    ),
    ("theta/x", ".gemini/SKILL.md", "SKILL.md", "sha_invalid", 0, 1, None, None, "../SKILL.md"),
    (
        "iota/y",
        ".claude/skills/empty/SKILL.md",
        "SKILL.md",
        "sha_empty",
        1,
        1,
        "empty",
        "No body",
        None,
    ),
]

REPOS = [
    ("acme/api", "acme", 500, 10, 0, "Java"),
    ("beta/web", "beta", 150, 3, 0, "Python"),
    ("gamma/cli", "gamma", 90, 1, 0, "C#"),
    ("delta/lib", "delta", 120, 2, 1, "Ruby"),
    ("eps/data", "eps", 300, 4, 0, "C"),
    ("zeta/app", "zeta", 1000, 9, 0, "PHP"),
    ("eta/old", "eta", 10, 0, 0, "TypeScript"),
    ("theta/x", "theta", 5, 0, 0, None),
    ("iota/y", "iota", 200, 1, 0, "Python"),
]


def build_gitskills_db(path: Path) -> Path:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO artifacts (repo_full_name, path, filename, location_class, file_sha, "
        "content, content_fetched, frontmatter_valid, dedup_primary, name, description) "
        "VALUES (?, ?, ?, 'standard', ?, ?, ?, ?, ?, ?, ?)",
        [
            (r, p, f, sha, body, int(body is not None), fm, primary, name, desc)
            for r, p, f, sha, fm, primary, name, desc, body in ARTIFACTS
        ],
    )
    conn.executemany(
        "INSERT INTO repos (full_name, owner, stars, forks, is_fork, language, metadata_fetched) "
        "VALUES (?, ?, ?, ?, ?, ?, 1)",
        REPOS,
    )
    conn.commit()
    conn.close()
    return path
