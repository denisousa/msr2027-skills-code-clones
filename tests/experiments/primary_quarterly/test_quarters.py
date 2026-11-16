from datetime import UTC, datetime, timedelta, timezone

from dupskills.experiments.primary_quarterly.quarters import (
    omniccg_date_filters,
    quarter_bounds,
    quarter_label,
    quarters_between,
    select_quarterly_versions,
)

BRT = timezone(timedelta(hours=-3))
START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 9, 30, 23, 59, 59, tzinfo=UTC)


def test_quarter_label_uses_utc_date():
    assert quarter_label(datetime(2025, 2, 10, 12, tzinfo=BRT)) == "2025-Q1"
    # 22:00 BRT on March 31 is 01:00 UTC on April 1.
    assert quarter_label(datetime(2025, 3, 31, 22, tzinfo=BRT)) == "2025-Q2"
    assert quarter_label(datetime(2026, 12, 31, 23, 59, tzinfo=UTC)) == "2026-Q4"


def test_quarter_bounds():
    start, end = quarter_bounds("2025-Q3")
    assert start.isoformat() == "2025-07-01T00:00:00+00:00"
    assert end.isoformat() == "2025-09-30T23:59:59+00:00"
    start, end = quarter_bounds("2026-Q1")
    assert (start.month, end.month, end.day) == (1, 3, 31)


def test_quarters_between_config_bounds():
    assert quarters_between(START, END) == [
        "2025-Q1",
        "2025-Q2",
        "2025-Q3",
        "2025-Q4",
        "2026-Q1",
        "2026-Q2",
        "2026-Q3",
    ]


# --------------------------------------------------------------- quarterly selection (US3)

ADOPTION = datetime(2025, 8, 15, 15, tzinfo=UTC)


def _versions(repo):
    return select_quarterly_versions(repo, "HEAD", START, END, ADOPTION, "fixture/q").set_index(
        "quarter"
    )


def test_seven_rows_and_statuses(quarterly_repo):
    v = _versions(quarterly_repo)
    assert list(v.index) == quarters_between(START, END)
    assert v.loc["2025-Q1", "status"] == "no_version"
    assert v.loc["2025-Q4", "status"] == "no_commits"
    assert v.loc["2025-Q4", "carried_from_quarter"] == "2025-Q3"
    analyzed = v[v["status"] == "analyzed"]
    assert list(analyzed.index) == ["2025-Q2", "2025-Q3", "2026-Q1", "2026-Q2", "2026-Q3"]
    assert list(analyzed["seq"]) == [0, 1, 2, 3, 4]


def test_matches_omniccg_rule(quarterly_repo):
    """Last commit per UTC quarter of iter_commits(HEAD, reverse=True, since, until)."""
    eligible = list(
        quarterly_repo.iter_commits("HEAD", reverse=True, **omniccg_date_filters(START, END))
    )
    expected = {}
    for c in eligible:
        expected[quarter_label(c.committed_datetime)] = c.hexsha
    v = _versions(quarterly_repo)
    analyzed = v[v["status"] == "analyzed"]["version_sha"].to_dict()
    assert analyzed == expected
    summaries = {q: quarterly_repo.commit(s).summary for q, s in analyzed.items()}
    assert summaries == {
        "2025-Q2": "add c",
        "2025-Q3": "Remove duplicated code in b",
        "2026-Q1": "add x",
        "2026-Q2": "change c",
        "2026-Q3": "change a",
    }
    assert all(quarterly_repo.commit(s).summary != "after end" for s in analyzed.values())


def test_utc_boundary_and_entered_later(quarterly_repo):
    v = _versions(quarterly_repo)
    late = next(c for c in quarterly_repo.iter_commits("HEAD") if c.summary == "late night")
    assert quarter_label(late.committed_datetime) == "2026-Q2"
    assert v.loc["2026-Q1", "entered_later"]  # feature/x commit merged in 2026-Q2
    assert not v.loc["2025-Q3", "entered_later"]
    assert v.loc["2026-Q2", "n_commits_in_quarter"] == 3  # late night, merge, change c


def test_period_labels(quarterly_repo):
    v = _versions(quarterly_repo)
    assert v.loc["2025-Q2", "period"] == "before"
    assert set(v.loc["2025-Q3":, "period"]) == {"after"}
    assert set(v["adoption_committed_at_utc"]) == {"2025-08-15T15:00:00+00:00"}
    unknown = select_quarterly_versions(quarterly_repo, "HEAD", START, END, None, "fixture/q")
    assert set(unknown["period"]) == {"unknown"}
