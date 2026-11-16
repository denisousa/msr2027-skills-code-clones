"""Calendar quarters (UTC) and the replica of OmniCCG's quarterly version selection (research Q6).

OmniCCG (`git_ops.eligible_commits` + `filter_commits` + `periods.last_per_period`) takes every
commit reachable from the default branch within `--since`/`--until` (oldest first, GitPython's
`iter_commits(..., reverse=True)` order), labels each with the quarter of its committer date in
UTC, and keeps the last commit of each label. This module reproduces that selection so the
pipeline can verify OmniCCG's output and record quarters without commits.
"""

from datetime import UTC, datetime, timedelta

import pandas as pd
from git import Commit, Repo

from dupskills.timeutil import to_iso, to_utc

VERSION_COLUMNS = [
    "repo_full_name",
    "quarter",
    "quarter_start_utc",
    "quarter_end_utc",
    "version_sha",
    "committed_at",
    "authored_at",
    "status",
    "carried_from_quarter",
    "entered_later",
    "seq",
    "period",
    "adoption_committed_at_utc",
    "n_commits_in_quarter",
]


def quarter_label(when: datetime) -> str:
    """`2025-Q2` style label of the UTC date of `when` (same as OmniCCG's `period_label`)."""
    day = to_utc(when).date()
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def quarter_bounds(label: str) -> tuple[datetime, datetime]:
    """First and last second (UTC) of a quarter label."""
    year, q = int(label[:4]), int(label[-1])
    start = datetime(year, 3 * (q - 1) + 1, 1, tzinfo=UTC)
    next_start = datetime(year + (q == 4), 1 if q == 4 else 3 * q + 1, 1, tzinfo=UTC)
    return start, next_start - timedelta(seconds=1)


def quarters_between(start: datetime, end: datetime) -> list[str]:
    """Labels of every quarter touched by [start, end], in order."""
    labels, cursor = [], quarter_bounds(quarter_label(start))[0]
    while cursor <= end:
        labels.append(quarter_label(cursor))
        cursor = quarter_bounds(labels[-1])[1] + timedelta(seconds=1)
    return labels


def omniccg_date_filters(start: datetime, end: datetime) -> dict[str, str]:
    """`since`/`until` exactly as OmniCCG passes them to `iter_commits` for YYYY-MM-DD dates."""
    return {
        "since": f"{to_utc(start):%Y-%m-%d} 00:00:00 +0000",
        "until": f"{to_utc(end):%Y-%m-%d} 23:59:59 +0000",
    }


def eligible_commits(repo: Repo, branch: str, start: datetime, end: datetime) -> list[Commit]:
    return list(repo.iter_commits(branch, reverse=True, **omniccg_date_filters(start, end)))


def last_per_quarter(commits: list[Commit]) -> dict[str, Commit]:
    """Last commit of each quarter label, keyed in order of appearance of that last commit."""
    last: dict[str, tuple[int, Commit]] = {}
    for index, commit in enumerate(commits):
        last[quarter_label(commit.committed_datetime)] = (index, commit)
    return {label: c for label, (_, c) in sorted(last.items(), key=lambda kv: kv[1][0])}


def first_parent_at(repo: Repo, branch: str, when: datetime) -> str | None:
    """Last commit of the branch's first-parent line committed at or before `when`."""
    out = repo.git.rev_list("-1", "--first-parent", f"--before={to_iso(to_utc(when))}", branch)
    return out.strip() or None


def period_of(when_utc: datetime | None, adoption_utc: datetime | None) -> str:
    if adoption_utc is None or when_utc is None:
        return "unknown"
    return "before" if when_utc < adoption_utc else "after"


def select_quarterly_versions(
    repo: Repo,
    branch: str,
    start: datetime,
    end: datetime,
    adoption_utc: datetime | None,
    repo_full_name: str,
) -> pd.DataFrame:
    """One row per quarter in [start, end] (data-model "Quarterly Version")."""
    eligible = eligible_commits(repo, branch, start, end)
    selected = last_per_quarter(eligible)
    counts = pd.Series([quarter_label(c.committed_datetime) for c in eligible]).value_counts()
    seq_of = {label: i for i, label in enumerate(selected)}
    roots = list(repo.iter_commits(branch, max_parents=0))
    first_commit_utc = min((to_utc(c.committed_datetime) for c in roots), default=None)

    rows, carried = [], None
    for label in quarters_between(start, end):
        q_start, q_end = quarter_bounds(label)
        row = {
            "repo_full_name": repo_full_name,
            "quarter": label,
            "quarter_start_utc": to_iso(q_start),
            "quarter_end_utc": to_iso(q_end),
            "version_sha": "",
            "committed_at": "",
            "authored_at": "",
            "carried_from_quarter": "",
            "entered_later": False,
            "seq": None,
            "adoption_committed_at_utc": to_iso(adoption_utc) if adoption_utc else "",
            "n_commits_in_quarter": int(counts.get(label, 0)),
        }
        commit = selected.get(label)
        if commit is not None:
            committed = commit.committed_datetime
            tip = first_parent_at(repo, branch, q_end)
            row |= {
                "version_sha": commit.hexsha,
                "committed_at": to_iso(committed),
                "authored_at": to_iso(commit.authored_datetime),
                "status": "analyzed",
                "entered_later": tip is None or not repo.is_ancestor(commit.hexsha, tip),
                "seq": seq_of[label],
                "period": period_of(to_utc(committed), adoption_utc),
            }
            carried = label
        elif carried is not None or (first_commit_utc is not None and first_commit_utc <= q_end):
            row |= {
                "status": "no_commits",
                "carried_from_quarter": carried or "",
                "period": period_of(q_end, adoption_utc),
            }
        else:
            row |= {"status": "no_version", "period": period_of(q_end, adoption_utc)}
        rows.append(row)

    df = pd.DataFrame(rows, columns=VERSION_COLUMNS)
    df["seq"] = df["seq"].astype("Int64")
    return df
