"""Adoption, window bounds and commit counts (004 FR-003, FR-007, FR-011, FR-012; R3, R13)."""

from datetime import UTC, date, datetime, timedelta

import pytest
from git import Repo

from dupskills.before_after.windows import (
    adoption_row,
    commit_list_text,
    count_window_commits,
    detect_adoption,
    first_commit_at,
    has_source_files,
    same_day_pre_adoption,
    window_bounds,
    window_commits,
)
from tests.fixtures.git_repos import AUTHOR, BRT, SKILL_TEXT, _commit

HISTORY_SKILL = ".claude/skills/dedup-code/SKILL.md"
QUARTERLY_SKILL = ".claude/skills/dedup/SKILL.md"


def test_window_bounds_symmetric_intervals():
    adoption = datetime(2026, 2, 1, 15, tzinfo=UTC)
    bounds = window_bounds(adoption, datetime(2026, 11, 24, tzinfo=UTC), 30)
    assert bounds.skill_age_days == pytest.approx(295.375)
    assert bounds.intervals_n == 9  # floor(295.375 / 30)
    assert bounds.since_date == date(2026, 2, 1) - timedelta(days=270)
    assert bounds.until_date == date(2026, 2, 1) + timedelta(days=269)
    assert bounds.before_start == adoption - timedelta(days=295.375)
    # Equal lengths: n intervals on each side of the adoption day.
    assert (date(2026, 2, 1) - bounds.since_date) == (
        bounds.until_date + timedelta(days=1) - date(2026, 2, 1)
    )


def test_window_bounds_use_the_utc_adoption_day():
    late = datetime(2026, 2, 1, 23, 30, tzinfo=BRT)  # 2026-02-02 02:30 UTC
    bounds = window_bounds(late, datetime(2026, 3, 10, tzinfo=UTC), 30)
    assert bounds.intervals_n == 1
    assert bounds.since_date == date(2026, 1, 3)
    assert bounds.until_date == date(2026, 3, 3)


def test_window_bounds_without_a_full_interval():
    adoption = datetime(2026, 11, 1, tzinfo=UTC)
    assert window_bounds(adoption, datetime(2026, 11, 24, tzinfo=UTC), 30).intervals_n == 0


def test_adoption_is_earliest_introduction_and_later_events_are_kept(history_repo):
    found = detect_adoption(
        history_repo, "HEAD", [("skill-x", HISTORY_SKILL)], datetime(2026, 11, 24, tzinfo=UTC)
    )
    adoption = history_repo.commit(found["adoption_sha"])
    assert adoption.summary == "add dedup skill"
    assert found["skill_item_id"] == "skill-x" and found["skill_path"] == HISTORY_SKILL
    events = found["later_events"].split(";")
    assert [e.split(":")[0] for e in events] == ["renamed", "removed"]
    assert events[0].endswith("2026-03-01") and events[1].endswith("2026-05-01")


def test_adoption_after_the_cutoff_is_unknown(history_repo):
    found = detect_adoption(
        history_repo, "HEAD", [("skill-x", HISTORY_SKILL)], datetime(2025, 11, 10, tzinfo=UTC)
    )
    assert found["adoption_sha"] == ""


def test_earliest_of_several_primary_skills(tmp_path):
    repo = Repo.init(tmp_path / "two", initial_branch="main")
    d = lambda m, day: datetime(2026, m, day, 12, tzinfo=UTC)  # noqa: E731
    _commit(repo, "init", d(1, 1), {"src/a.py": "x = 1\n"})
    _commit(repo, "skill b", d(2, 1), {".claude/skills/b/SKILL.md": SKILL_TEXT})
    _commit(repo, "skill a", d(3, 1), {".claude/skills/a/SKILL.md": SKILL_TEXT + "a\n"})
    found = detect_adoption(
        repo,
        "HEAD",
        [("skill-a", ".claude/skills/a/SKILL.md"), ("skill-b", ".claude/skills/b/SKILL.md")],
        datetime(2026, 11, 24, tzinfo=UTC),
    )
    assert found["skill_item_id"] == "skill-b"
    assert found["later_events"] == "added:skill-a:" + repo.head.commit.hexsha[:7] + ":2026-03-01"


def test_commit_counts_exclude_merges_and_the_adoption_commit(history_repo):
    cutoff = datetime(2026, 3, 20, tzinfo=UTC)
    found = detect_adoption(history_repo, "HEAD", [("skill-x", HISTORY_SKILL)], cutoff)
    adoption_at = datetime.fromisoformat(found["adoption_at"])
    bounds = window_bounds(adoption_at, cutoff, 30)
    # Before [adoption - 47 days, adoption): init, add helper (feature/a), not the merge.
    # After [adoption, cutoff]: parser fix, docs, rename, dedup rows; not the two merges.
    assert count_window_commits(history_repo, "HEAD", bounds, found["adoption_sha"]) == (2, 4)


def test_first_commit_and_source_files(quarterly_repo):
    assert first_commit_at(quarterly_repo, "HEAD") == datetime(2025, 5, 10, 15, tzinfo=UTC)
    assert has_source_files(quarterly_repo, "HEAD", "py")
    assert not has_source_files(quarterly_repo, "HEAD", "java")
    assert not has_source_files(quarterly_repo, "HEAD", "")


def test_same_day_commits_before_adoption(tmp_path):
    repo = Repo.init(tmp_path / "sameday", initial_branch="main")
    _commit(repo, "init", datetime(2026, 1, 1, tzinfo=UTC), {"a.py": "x = 1\n"})
    _commit(repo, "morning", datetime(2026, 2, 1, 9, tzinfo=UTC), {"a.py": "x = 2\n"})
    _commit(repo, "skill", datetime(2026, 2, 1, 15, tzinfo=UTC), {"s/SKILL.md": SKILL_TEXT})
    _commit(repo, "evening", datetime(2026, 2, 1, 20, tzinfo=UTC), {"a.py": "x = 3\n"})
    adoption = repo.head.commit.parents[0]
    assert same_day_pre_adoption(repo, "HEAD", adoption.committed_datetime, adoption.hexsha) == 1
    assert AUTHOR.name == "Dev"


def test_adoption_row_fields(quarterly_repo):
    cutoff = datetime(2025, 11, 10, tzinfo=UTC)
    row = adoption_row(
        quarterly_repo, "HEAD", "fixture/quarterly", [("skill-p", QUARTERLY_SKILL)], cutoff, 30
    )
    assert row["repo_full_name"] == "fixture/quarterly"
    assert row["adoption_at"] == "2025-08-15T15:00:00+00:00"
    assert row["first_commit_at"] == "2025-05-10T15:00:00+00:00"
    assert row["cutoff_at"] == "2025-11-10T00:00:00+00:00"
    assert row["skill_age_days"] == pytest.approx(86.375)
    assert row["history_before_days"] == pytest.approx(97.0)
    assert row["intervals_n"] == 2
    assert (row["since_date"], row["until_date"]) == ("2025-06-16", "2025-10-13")
    assert (row["commits_before"], row["commits_after"]) == (2, 1)
    assert row["same_day_pre_adoption_commits"] == 0
    # Intervals [06-16, 07-16) and [07-16, 08-15): only the first has commits (06-20, 07-15).
    assert row["active_intervals_before"] == 1


def test_adoption_row_without_adoption(quarterly_repo):
    row = adoption_row(
        quarterly_repo, "HEAD", "fixture/q", [("s", "nope/SKILL.md")], datetime.now(UTC), 30
    )
    assert row["adoption_sha"] == "" and row["intervals_n"] == ""
    assert row["first_commit_at"] == "2025-05-10T15:00:00+00:00"


def _adoption_sha(repo):
    found = detect_adoption(
        repo, "HEAD", [("skill-x", HISTORY_SKILL)], datetime(2026, 11, 24, tzinfo=UTC)
    )
    return found["adoption_sha"]


def test_window_commits_take_every_commit_of_the_range(history_repo):
    sha = _adoption_sha(history_repo)
    rows = window_commits(history_repo, "HEAD", "f/h", date(2026, 1, 1), date(2026, 3, 5), sha)
    summaries = [r["summary"] for r in rows]
    # Merges included; 03-10 "dedup rows in csv" is after the range.
    assert summaries == [
        "init",
        "add helper",
        "Merge feature/a",
        "add dedup skill",
        "Remove duplicated code in parser",
        "docs",
        "Merge main into feature/b",
        "Merge feature/b",
        "rename skill",
    ]
    assert [r["point_index"] for r in rows] == list(range(-3, 6))
    assert [r["window"] for r in rows] == ["before"] * 3 + ["after"] * 6
    assert [r["is_baseline"] for r in rows].index(True) == 2
    assert rows[3]["is_adoption"] and rows[3]["sha"] == sha
    assert rows[2]["is_merge"] and not rows[0]["is_merge"]
    assert rows[0]["committed_at"] == "2026-01-05T15:00:00+00:00"
    # The full message starts with the summary and keeps the body; the author is recorded.
    assert all(r["message"].startswith(r["summary"]) for r in rows)
    assert all(r["author_name"] for r in rows)


def test_window_commits_need_the_adoption_in_the_range(history_repo):
    sha = _adoption_sha(history_repo)
    with pytest.raises(ValueError, match="not in"):
        window_commits(history_repo, "HEAD", "f/h", date(2026, 3, 1), date(2026, 3, 5), sha)


def test_commit_list_text_is_an_omniccg_commits_file(history_repo):
    sha = _adoption_sha(history_repo)
    rows = window_commits(history_repo, "HEAD", "f/h", date(2026, 1, 1), date(2026, 2, 5), sha)
    text = commit_list_text(rows, {"project": "f/h"})
    lines = text.splitlines()
    assert lines[0] == "# project: f/h"
    # OmniCCG reads the first word of every line that does not start with `#`.
    assert [line.split()[0] for line in lines[1:]] == [r["sha"] for r in rows]
    assert lines[-1] == f"{sha} after 0"
