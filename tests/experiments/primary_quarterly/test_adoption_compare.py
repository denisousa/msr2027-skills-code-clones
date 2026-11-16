import pandas as pd
import pytest

from dupskills.experiments.primary_quarterly.adoption_compare import (
    COMPARED_METRICS,
    compare_repository,
    summarize,
)

QUARTERS = ["2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"]


def _repo(classes, periods, name="o/r", language="Python"):
    n = len(classes)
    return pd.DataFrame(
        {
            "repo_full_name": name,
            "language": language,
            "quarter": QUARTERS[:n],
            "period": periods,
            "adoption_committed_at_utc": "2025-05-01T00:00:00+00:00",
            "n_clone_classes": classes,
            "n_fragments": [None if c is None else 2 * c for c in classes],
            "cloned_loc": [None if c is None else 10 * c for c in classes],
            "clone_ratio": [None if c is None else c / 100 for c in classes],
        }
    )


def test_period_summaries_and_direction():
    df = _repo([4, 2, 1, 1, 1, 3, 1], ["before", "before"] + ["after"] * 5)
    out = compare_repository(df).set_index("metric")
    assert list(out.index) == COMPARED_METRICS
    row = out.loc["n_clone_classes"]
    assert (row["n_before"], row["n_after"]) == (2, 5)
    assert (row["mean_before"], row["median_before"]) == (3.0, 3.0)
    assert (row["first_before"], row["last_before"]) == (4, 2)
    assert (row["median_after"], row["first_after"], row["last_after"]) == (1.0, 1, 1)
    assert row["delta_median"] == -2.0 and row["delta_adjacent"] == -1
    assert row["direction"] == "decreased" and row["comparable"] and row["flag"] == ""


def test_unchanged_and_increased():
    same = compare_repository(_repo([2, 2, 2], ["before", "after", "after"])).set_index("metric")
    assert same.loc["n_clone_classes", "direction"] == "unchanged"
    up = compare_repository(_repo([1, 3, 3], ["before", "after", "after"])).set_index("metric")
    assert up.loc["clone_ratio", "direction"] == "increased"


def test_missing_values_are_ignored():
    df = _repo([None, 2, 1], ["before", "before", "after"])
    row = compare_repository(df).set_index("metric").loc["n_clone_classes"]
    assert row["n_before"] == 1 and row["first_before"] == 2


@pytest.mark.parametrize(
    ("periods", "flag"),
    [
        (["after"] * 3, "no_before_period"),
        (["before"] * 3, "no_after_period"),
        (["unknown"] * 3, "adoption_unknown"),
    ],
)
def test_not_comparable(periods, flag):
    row = compare_repository(_repo([1, 2, 3], periods)).set_index("metric").loc["n_clone_classes"]
    assert not row["comparable"] and row["flag"] == flag and row["direction"] == ""


def _comparison(n_repos):
    frames = [
        compare_repository(
            _repo([3 + i, 3 + i, 1, 1], ["before", "before", "after", "after"], name=f"o/r{i}")
        )
        for i in range(n_repos)
    ]
    return pd.concat(frames, ignore_index=True)


def test_summary_descriptive_below_threshold():
    summary = summarize(_comparison(4), min_n=5, start="s", end="e", quarters=QUARTERS)
    assert summary["interpretation"] == "descriptive association"
    entry = next(
        r
        for r in summary["results"]
        if r["metric"] == "n_clone_classes" and r["language"] == "Python"
    )
    assert entry["n_comparable"] == 4 and entry["decreased"] == 4
    assert entry["test_status"] == "not_run_insufficient_n" and entry["p_value"] is None


def test_summary_runs_wilcoxon():
    summary = summarize(_comparison(6), min_n=5, start="s", end="e", quarters=QUARTERS)
    entry = next(
        r
        for r in summary["results"]
        if r["metric"] == "n_clone_classes" and r["language"] == "Python"
    )
    assert entry["test"] == "wilcoxon" and entry["test_status"] == "run"
    assert 0 < entry["p_value"] <= 1
    assert entry["effect_size_rank_biserial"] == -1.0  # every repository decreased
