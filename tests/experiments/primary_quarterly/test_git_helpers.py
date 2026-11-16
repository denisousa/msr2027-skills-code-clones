from datetime import UTC, datetime

from dupskills.experiments.primary_quarterly.repos import (
    anchor_commit,
    commit_times,
    default_branch,
    repo_slug,
)


def test_repo_slug():
    assert repo_slug("owner/name") == "owner__name"


def test_default_branch(history_repo, quarterly_repo):
    assert default_branch(history_repo) == "main"
    assert default_branch(quarterly_repo) == "main"


def test_anchor_is_last_commit_before_end(quarterly_repo):
    end = datetime(2026, 9, 30, 23, 59, 59, tzinfo=UTC)
    anchor = anchor_commit(quarterly_repo, "main", end)
    assert anchor.summary == "change a"
    times = commit_times(anchor)
    assert times["committed_at"] == "2026-08-10T12:00:00-03:00"
    assert times["authored_at"].endswith("-03:00")


def test_anchor_none_before_history(history_repo):
    assert anchor_commit(history_repo, "main", datetime(2020, 1, 1, tzinfo=UTC)) is None
