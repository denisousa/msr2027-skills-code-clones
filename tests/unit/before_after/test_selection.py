"""Selection rules, ranking and summary (004 US1, FR-001 to FR-010)."""

import hashlib

import pandas as pd
import pytest

from dupskills.before_after.selection import (
    CANDIDATE_COLUMNS,
    apply_rules,
    list_candidates,
    pin_inputs,
    rank_and_select,
    selection_summary,
)

LANGUAGES = {"Python": "py", "Java": "java", "TypeScript": "ts"}


def _candidates(rows):
    base = {"language": "Python", "language_code": "py", "stars": 10, "is_fork": False}
    return pd.DataFrame([base | r for r in rows])


def _facts(rows):
    base = {
        "reachable": True,
        "has_source": True,
        "adoption_sha": "a" * 40,
        "history_before_days": 300.0,
        "skill_age_days": 160.0,
        "intervals_n": 5,
        "commits_before": 20,
        "commits_after": 20,
        "active_intervals_before": 5,
    }
    return pd.DataFrame([base | r for r in rows])


def _rules(cands, facts, min_commits=10):
    return apply_rules(_candidates(cands), _facts(facts), min_commits).set_index("repo_full_name")


def test_lifetime_rule_passes_with_enough_history():
    out = _rules([{"repo_full_name": "a/x"}], [{"repo_full_name": "a/x"}])
    assert out.loc["a/x", "rule_lifetime"] is True
    assert out.loc["a/x", "status"] == "eligible" and out.loc["a/x", "reason"] == ""


def test_lifetime_rule_fails_and_stops_later_rules():
    out = _rules(
        [{"repo_full_name": "a/x"}],
        [{"repo_full_name": "a/x", "history_before_days": 50.0, "skill_age_days": 227.0}],
    )
    row = out.loc["a/x"]
    assert row["rule_lifetime"] is False and row["reason"] == "insufficient_before_history"
    assert row["status"] == "excluded"
    assert row["rule_activity_before"] == "" and row["rule_activity_after"] == ""


def test_activity_rules_report_both_windows():
    out = _rules(
        [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y"}],
        [
            {"repo_full_name": "a/x", "commits_after": 9},
            {"repo_full_name": "b/y", "commits_before": 3, "commits_after": 0},
        ],
    )
    assert out.loc["a/x", "reason"] == "insufficient_activity_after"
    assert out.loc["a/x", "rule_activity_before"] is True
    assert out.loc["b/y", "reason"] == "insufficient_activity_before;insufficient_activity_after"


@pytest.mark.parametrize(
    ("cand", "fact", "reason"),
    [
        ({"is_fork": True}, {}, "fork"),
        ({}, {"reachable": False}, "unreachable"),
        ({}, {"has_source": False}, "no_source"),
        ({"language": "Go", "language_code": ""}, {}, "unsupported_language"),
        ({}, {"adoption_sha": ""}, "adoption_unknown"),
        ({}, {"intervals_n": 0, "skill_age_days": 20.0}, "no_full_interval"),
        ({}, {"active_intervals_before": 1}, "inactive_before_intervals"),
    ],
)
def test_exclusions(cand, fact, reason):
    out = _rules([{"repo_full_name": "a/x"} | cand], [{"repo_full_name": "a/x"} | fact])
    assert out.loc["a/x", "reason"] == reason and out.loc["a/x", "status"] == "excluded"


def test_active_intervals_rule_can_be_switched_off():
    facts = _facts([{"repo_full_name": "a/x", "active_intervals_before": 1}])
    out = apply_rules(_candidates([{"repo_full_name": "a/x"}]), facts, 10, active_intervals=False)
    row = out.set_index("repo_full_name").loc["a/x"]
    assert row["rule_active_intervals_before"] is True and row["status"] == "eligible"


def test_unreachable_leaves_every_later_rule_empty():
    out = _rules([{"repo_full_name": "a/x"}], [{"repo_full_name": "a/x", "reachable": False}])
    later = [c for c in out.columns if c.startswith("rule_") and c != "rule_reachable"]
    assert set(out.loc["a/x", later]) == {""}


def _ranked(cands, facts, top_n):
    ruled = apply_rules(_candidates(cands), _facts(facts), 10)
    return rank_and_select(ruled, _facts(facts), top_n).set_index("repo_full_name")


def test_ranking_by_stars_then_commits_then_name():
    names = [f"o/p{i:02d}" for i in range(12)]
    cands = [{"repo_full_name": n, "stars": 100 - i} for i, n in enumerate(names)]
    cands[3]["stars"] = cands[2]["stars"]  # tie on stars: more window commits first
    facts = [{"repo_full_name": n} for n in names]
    facts[3]["commits_after"] = 50
    cands[5]["stars"] = cands[4]["stars"]  # tie on stars and commits: name decides
    out = _ranked(cands, facts, top_n=10)
    assert out.loc["o/p03", "rank"] == 3 and out.loc["o/p02", "rank"] == 4
    assert out.loc["o/p04", "rank"] == 5 and out.loc["o/p05", "rank"] == 6
    assert (out["status"] == "selected").sum() == 10
    assert list(out.loc[["o/p10", "o/p11"], "status"]) == ["eligible_not_selected"] * 2
    assert list(out.loc[["o/p10", "o/p11"], "rank"]) == [11, 12]


def test_excluded_projects_have_no_rank():
    out = _ranked(
        [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y", "is_fork": True}],
        [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y"}],
        top_n=10,
    )
    assert out.loc["a/x", "rank"] == 1 and out.loc["a/x", "status"] == "selected"
    assert pd.isna(out.loc["b/y", "rank"]) and out.loc["b/y", "status"] == "excluded"


def test_language_changes_neither_eligibility_nor_rank():
    facts = [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y"}]
    java = _ranked(
        [{"repo_full_name": "a/x", "stars": 5}, {"repo_full_name": "b/y", "stars": 9}], facts, 10
    )
    mixed = _ranked(
        [
            {"repo_full_name": "a/x", "stars": 5, "language": "TypeScript", "language_code": "ts"},
            {"repo_full_name": "b/y", "stars": 9, "language": "Java", "language_code": "java"},
        ],
        facts,
        10,
    )
    assert java[["status", "rank"]].equals(mixed[["status", "rank"]])


def test_summary_reports_shortfall_without_relaxing_rules():
    cands = [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y", "is_fork": True}]
    facts = [{"repo_full_name": "a/x"}, {"repo_full_name": "b/y"}]
    ranked = rank_and_select(apply_rules(_candidates(cands), _facts(facts), 10), _facts(facts), 10)
    summary = selection_summary(ranked, top_n=10, cutoff="2026-11-24T00:00:00+00:00")
    assert summary["listed"] == 2 and summary["eligible"] == 1 and summary["selected"] == 1
    assert summary["shortfall"] == 9
    assert summary["by_reason"] == {"fork": 1}
    assert summary["cutoff"] == "2026-11-24T00:00:00+00:00"


# --------------------------------------------------------------------------- listing


def _inputs():
    kept = pd.DataFrame({"item_id": ["skill-a", "skill-b"]})
    decisions = pd.DataFrame(
        {
            "item_id": ["skill-a", "skill-b", "skill-c", "skill-d"],
            "decision": ["kept", "kept", "excluded", "excluded"],
            "reasons": ["", "", "near_duplicate", "too_short"],
            "representative_item_id": ["", "", "skill-a", ""],
        }
    )
    labels = pd.DataFrame(
        {
            "content_sha": ["sa", "sb", "sc", "sd", "sx"],
            "item_id": ["skill-a", "skill-b", "skill-c", "skill-d", "skill-x"],
            "final_label": ["primary"] * 4 + ["secondary"],
            "origin": ["agent_only", "validated", "manual", "validated", "validated"],
        }
    )
    copies = pd.DataFrame(
        {
            "repo_full_name": ["o/one", "o/one", "o/two", "o/three", "o/four"],
            "path": [
                ".claude/skills/a/SKILL.md",
                "x/b/SKILL.md",
                "s/c/SKILL.md",
                "d/SKILL.md",
                "x",
            ],
            "file_sha": ["sa", "sb", "sc", "sd", "sx"],
        }
    )
    meta = pd.DataFrame(
        {
            "full_name": ["o/one", "o/two", "o/three"],
            "stars": [7, 3, 1],
            "is_fork": [0, 1, 0],
            "language": ["Python", "Rust", ""],
        }
    )
    return kept, decisions, labels, copies, meta


def test_list_candidates_maps_near_duplicates_and_drops_manual_exclusions():
    out = list_candidates(
        *_inputs(), {"Python": "py", "Rust": "rs"}, "https://github.com/{full_name}"
    ).set_index("repo_full_name")
    assert list(out.index) == ["o/one", "o/two"]  # o/three holds only a manual exclusion
    assert out.loc["o/one", "skill_item_ids"] == "skill-a;skill-b"
    assert out.loc["o/one", "skill_paths"] == ".claude/skills/a/SKILL.md;x/b/SKILL.md"
    assert out.loc["o/one", "label_origin"] == "validated"  # strongest of agent_only, validated
    assert out.loc["o/two", "representative_item_ids"] == "skill-a"
    assert out.loc["o/two", "label_origin"] == "manual"
    assert out.loc["o/two", "language_code"] == "rs" and out.loc["o/two", "is_fork"]
    assert out.loc["o/one", "url"] == "https://github.com/o/one"
    assert set(out["status"]) == {"listed"}
    assert list(out.reset_index().columns) == CANDIDATE_COLUMNS


def test_list_candidates_applies_language_overrides():
    out = list_candidates(
        *_inputs(), {"Python": "py", "Rust": "rs", "C#": "cs"}, "{full_name}", {"o/two": "C#"}
    ).set_index("repo_full_name")
    assert (out.loc["o/two", "language"], out.loc["o/two", "language_code"]) == ("C#", "cs")
    assert out.loc["o/two", "language_source"] == "manual"
    assert (out.loc["o/one", "language"], out.loc["o/one", "language_source"]) == (
        "Python",
        "gitskills",
    )


def test_list_candidates_rejects_overrides_of_unknown_projects():
    with pytest.raises(ValueError, match="o/none"):
        list_candidates(*_inputs(), LANGUAGES, "{full_name}", {"o/none": "Java"})


def test_list_candidates_requires_primary_labels():
    kept, decisions, labels, copies, meta = _inputs()
    labels.loc[labels["item_id"] == "skill-b", "final_label"] = "secondary"
    with pytest.raises(ValueError, match="skill-b"):
        list_candidates(kept, decisions, labels, copies, meta, LANGUAGES, "{full_name}")


def test_pin_inputs_copies_and_hashes(tmp_path):
    src = tmp_path / "kept_skills.csv"
    src.write_text("item_id\nskill-a\n")
    pinned = pin_inputs([src], tmp_path / "pinned")
    assert (tmp_path / "pinned" / "kept_skills.csv").read_text() == "item_id\nskill-a\n"
    assert pinned["kept_skills.csv"]["sha256"] == hashlib.sha256(src.read_bytes()).hexdigest()
    assert pinned["kept_skills.csv"]["source"] == str(src)


def test_load_language_overrides(tmp_path):
    from dupskills.before_after.stages import load_language_overrides
    from dupskills.cli import StageError

    assert load_language_overrides(tmp_path / "absent.csv", LANGUAGES) == {}
    path = tmp_path / "overrides.csv"
    header = "repo_full_name,language,gitskills_language,evidence\n"
    path.write_text(header + "o/x,Java,JavaScript,500 .java files\n")
    assert load_language_overrides(path, LANGUAGES) == {"o/x": "Java"}
    path.write_text(header + "o/x,Go,JavaScript,go files\n")
    with pytest.raises(StageError, match="Go"):
        load_language_overrides(path, LANGUAGES)
    path.write_text(header + "o/x,Java,JavaScript,\n")
    with pytest.raises(StageError, match="evidence"):
        load_language_overrides(path, LANGUAGES)
