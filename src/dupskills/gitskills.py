"""Read-only access to the GitSkills SQLite database (Data Constraints)."""

import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path

import pandas as pd


def connect_ro(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(f"GitSkills database not found: {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def max_rowid(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COALESCE(MAX(rowid), 0) FROM artifacts").fetchone()[0]


def rowid_ranges(last: int, batch_size: int) -> Iterator[tuple[int, int]]:
    """Fixed, deterministic rowid ranges [start, end] used as resumable scan units."""
    for start in range(1, last + 1, batch_size):
        yield start, min(start + batch_size - 1, last)


def read_range(conn: sqlite3.Connection, columns: str, start: int, end: int) -> pd.DataFrame:
    return pd.read_sql(
        f"SELECT rowid AS artifact_rowid, {columns} FROM artifacts "
        "WHERE rowid BETWEEN ? AND ? ORDER BY rowid",
        conn,
        params=(start, end),
    )


def count_named_occurrences(
    conn: sqlite3.Connection, shas: Iterable[str], filename: str = "SKILL.md"
) -> dict[str, int]:
    """Occurrences per content hash restricted to an exact basename (uses idx_artifacts_sha)."""
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS wanted_sha (file_sha TEXT PRIMARY KEY)")
    conn.execute("DELETE FROM temp.wanted_sha")
    conn.executemany("INSERT OR IGNORE INTO temp.wanted_sha VALUES (?)", ((s,) for s in shas))
    rows = conn.execute(
        "SELECT a.file_sha, COUNT(*) FROM temp.wanted_sha w "
        "JOIN artifacts a ON a.file_sha = w.file_sha AND a.filename = ? GROUP BY a.file_sha",
        (filename,),
    )
    return dict(rows.fetchall())


def repos_by_name(conn: sqlite3.Connection, names: Iterable[str]) -> pd.DataFrame:
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS wanted_repo (full_name TEXT PRIMARY KEY)")
    conn.execute("DELETE FROM temp.wanted_repo")
    conn.executemany("INSERT OR IGNORE INTO temp.wanted_repo VALUES (?)", ((n,) for n in names))
    return pd.read_sql(
        "SELECT r.* FROM temp.wanted_repo w JOIN repos r ON r.full_name = w.full_name", conn
    )


def copies_by_sha(
    conn: sqlite3.Connection, shas: Iterable[str], filename: str = "SKILL.md"
) -> pd.DataFrame:
    """Files with one of the content hashes and exactly this basename (uses idx_artifacts_sha)."""
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS wanted_copy (file_sha TEXT PRIMARY KEY)")
    conn.execute("DELETE FROM temp.wanted_copy")
    conn.executemany("INSERT OR IGNORE INTO temp.wanted_copy VALUES (?)", ((s,) for s in shas))
    return pd.read_sql(
        "SELECT a.repo_full_name, a.path, a.file_sha FROM temp.wanted_copy w "
        "JOIN artifacts a ON a.file_sha = w.file_sha AND a.filename = ? "
        "ORDER BY a.repo_full_name, a.path",
        conn,
        params=(filename,),
    )
