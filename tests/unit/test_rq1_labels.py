import pandas as pd
import pytest

from dupskills.rq1_labels import (
    corrected_counts,
    counts,
    final_labels,
    popularity,
    primary_ranking,
)

META = pd.DataFrame(
    {
        "item_id": ["skill-a", "skill-b", "skill-c", "skill-d"],
        "content_sha": ["a" * 40, "b" * 40, "c" * 40, "d" * 40],
        "skill_id": ["o/x:s/SKILL.md", "o/y:s/SKILL.md", "o/z:s/SKILL.md", "o/w:s/SKILL.md"],
        "stratum": ["strong", "weak", "strong", "weak"],
    }
)
CONDITIONS = {"model": "m", "prompt_template": "t.md", "template_sha256": "h"}


def _labels():
    decisions = pd.DataFrame({"item_id": ["skill-a"], "final_decision": ["primary"]})
    agent_sheet = pd.DataFrame(
        {"item_id": ["skill-a"], "decision": ["secondary"], "comment": ["validated comment"]}
    )
    agent_labels = pd.DataFrame(
        {
            "item_id": ["skill-b", "skill-c", "skill-d"],
            "status": ["ok", "ok", "failed"],
            "agent_label": ["primary", "not_relevant", ""],
            "comment": ["b", "c", ""],
            "last_reason": ["", "", "exit 1: boom"],
        }
    )
    return final_labels(META, {"skill-a"}, decisions, agent_sheet, agent_labels, CONDITIONS)


def test_final_labels_origins():
    df = _labels().set_index("item_id")
    assert len(df) == 4
    assert (df.loc["skill-a", "origin"], df.loc["skill-a", "final_label"]) == (
        "validated",
        "primary",
    )
    assert df.loc["skill-a", "agent_label"] == "secondary"
    assert (df.loc["skill-b", "origin"], df.loc["skill-b", "final_label"]) == (
        "agent_only",
        "primary",
    )
    assert df.loc["skill-d", "origin"] == "unlabeled" and df.loc["skill-d", "final_label"] == ""
    assert df.loc["skill-d", "unlabeled_reason"] == "exit 1: boom"
    assert set(df["sha_status"]) == {"gitskills_no_sha"} and set(df["commit_sha"]) == {""}
    assert set(df["prompt_template"]) == {"t.md"}


def _copies():
    population = pd.DataFrame(
        [
            ("o/x", "a" * 40, "SKILL.md"),
            ("o/fork", "a" * 40, "SKILL.md"),
            ("o/x2", "a" * 40, "SKILL.md"),
            ("o/x", "a" * 40, "skill.md"),  # not a SKILL.md copy
            ("o/y", "b" * 40, "SKILL.md"),
            ("o/nometa", "c" * 40, "SKILL.md"),
        ],
        columns=["repo_full_name", "content_sha", "filename"],
    )
    repos = pd.DataFrame(
        [("o/x", 10, 0), ("o/fork", 500, 1), ("o/x2", 10, 0), ("o/y", 7, 0)],
        columns=["full_name", "stars", "is_fork"],
    )
    return population, repos


def test_popularity():
    per_content, copies = popularity(*_copies())
    a = per_content.set_index("content_sha").loc["a" * 40]
    assert (a["n_copies"], a["n_repos"], a["n_fork_repos"], a["total_stars"]) == (3, 3, 1, 520)
    assert (a["max_stars"], a["top_repo"], bool(a["top_repo_is_fork"])) == (500, "o/fork", True)
    assert (a["max_stars_nonfork"], a["top_repo_nonfork"]) == (10, "o/x")  # tie -> name
    c = per_content.set_index("content_sha").loc["c" * 40]
    assert bool(c["stars_missing"]) and c["max_stars_nonfork"] == 0
    assert len(copies) == 5


def test_primary_ranking_order():
    df = _labels().merge(popularity(*_copies())[0], on="content_sha", how="left")
    ranking = primary_ranking(df)
    assert list(ranking["item_id"]) == ["skill-a", "skill-b"]  # 10 stars beats 7
    assert list(ranking["rank"]) == [1, 2]
    assert ranking["skill_url"].iloc[0].startswith("https://github.com/o/x/blob/HEAD/")
    assert ranking["top_repo_url"].iloc[0] == "https://github.com/o/x"


def _error_items():
    rows = [("strong", "primary", "primary")] * 4 + [("strong", "secondary", "primary")]
    rows += [("strong", "secondary", "secondary")] * 5
    rows += [("weak", "not_relevant", "not_relevant")] * 3 + [
        ("weak", "secondary", "secondary")
    ] * 3
    rows += [("weak", "primary", "primary")]
    return pd.DataFrame(rows, columns=["stratum", "final_label", "agent_label"])


def test_corrected_counts():
    df = pd.DataFrame(
        {
            "stratum": ["strong"] * 10 + ["weak"] * 2,
            "origin": ["agent_only"] * 12,
            "final_label": ["primary"] * 5 + ["secondary"] * 5 + ["not_relevant", "primary"],
        }
    )
    est = corrected_counts(df, _error_items(), n_boot=200, seed=1)
    strong = est[("primary", "strong")]
    # P(primary | agent primary, strong) = 4/5, P(primary | agent secondary, strong) = 0
    assert strong["point"] == pytest.approx(5 * 0.8)
    assert strong["low"] <= strong["point"] <= strong["high"]
    assert est[("secondary", "strong")]["point"] == pytest.approx(5 * 0.2 + 5)
    total = est[("primary", "all")]["point"]
    assert total == pytest.approx(4 + 1)
    assert corrected_counts(df, _error_items(), n_boot=200, seed=1) == est


def test_counts_attach_agent_error():
    df = _labels().merge(popularity(*_copies())[0], on="content_sha", how="left")
    _, copies = popularity(*_copies())
    error = {
        "overall": {
            "per_class": {
                lbl: {"precision": 0.9, "precision_ci95": [0.8, 1.0], "recall": 0.7}
                for lbl in ("primary", "secondary", "not_relevant")
            }
        },
    }
    error["strong"] = error["weak"] = error["overall"]
    out = counts(df, copies, error, corrected={})
    row = out[
        (out.label == "primary") & (out.origin == "agent_only") & (out.stratum == "all")
    ].iloc[0]
    assert row["n_contents"] == 1 and row["agent_precision"] == 0.9 and row["agent_recall"] == 0.7
    validated = out[(out.label == "primary") & (out.origin == "validated") & (out.stratum == "all")]
    assert pd.isna(validated["agent_precision"].iloc[0])
    allrow = out[(out.label == "primary") & (out.origin == "all") & (out.stratum == "all")].iloc[0]
    assert allrow["n_contents"] == 2 and allrow["n_repos"] == 4


def _manual(**overrides):
    row = {"item_id": "skill-d", "label": "not_relevant", "comment": "refused; dry-run only"}
    return pd.DataFrame([row | overrides])


def _labels_with(manual):
    decisions = pd.DataFrame({"item_id": ["skill-a"], "final_decision": ["primary"]})
    agent_sheet = pd.DataFrame(
        {"item_id": ["skill-a"], "decision": ["secondary"], "comment": ["v"]}
    )
    agent_labels = pd.DataFrame(
        {
            "item_id": ["skill-b", "skill-c", "skill-d"],
            "status": ["ok", "ok", "failed"],
            "agent_label": ["primary", "not_relevant", ""],
            "comment": ["b", "c", ""],
            "last_reason": ["", "", "exit 1: boom"],
        }
    )
    return final_labels(META, {"skill-a"}, decisions, agent_sheet, agent_labels, CONDITIONS, manual)


def test_manual_label_fills_failed_item():
    df = _labels_with(_manual()).set_index("item_id")
    row = df.loc["skill-d"]
    assert (row["origin"], row["final_label"], row["agent_label"]) == (
        "manual",
        "not_relevant",
        "",
    )
    assert row["comment"] == "refused; dry-run only"
    assert row["unlabeled_reason"] == ""
    assert df.loc["skill-b", "origin"] == "agent_only"


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"item_id": "skill-a"}, "already validated"),
        ({"item_id": "skill-b"}, "already labeled by the agent"),
        ({"item_id": "skill-zzz"}, "not a candidate"),
        ({"label": "maybe"}, "invalid label"),
        ({"comment": " "}, "comment is required"),
    ],
)
def test_manual_label_rejects_overlap_and_bad_rows(overrides, message):
    from dupskills.cli import StageError

    with pytest.raises(StageError, match=message):
        _labels_with(_manual(**overrides))


def test_manual_counts_as_known_in_corrected_counts():
    df = _labels_with(_manual())
    df["n_copies"] = 1
    errors = pd.DataFrame(
        {
            "stratum": ["strong", "weak"],
            "agent_label": ["primary", "primary"],
            "final_label": ["primary", "primary"],
        }
    )
    out = corrected_counts(df, errors, n_boot=0, seed=1)
    assert out[("not_relevant", "weak")]["point"] == 1
