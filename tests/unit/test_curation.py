import pandas as pd
import pytest

from dupskills.cli import StageError
from dupskills.curation import (
    body,
    decide,
    join_commit_fields,
    kept_skills,
    link_count,
    load_manual_exclusions,
    load_skills,
    near_duplicate_groups,
    similarity_pairs,
    similarity_reasons,
    summary,
    words,
)


def _skills(bodies: dict[int, str], stars: dict[int, int] | None = None) -> pd.DataFrame:
    stars = stars or {}
    rows = [
        {
            "n": n,
            "file": f"{n:02d}_s{n}_skill-{n:012x}.md",
            "skill": f"s{n}",
            "item_id": f"skill-{n:012x}",
            "repo": f"o/r{n}",
            "path": "SKILL.md",
            "origin": "agent_only",
            "stars": stars.get(n, 10),
            "link": f"https://github.com/o/r{n}",
            "body": text,
            "body_chars": len(text),
            "links": 0,
        }
        for n, text in bodies.items()
    ]
    return pd.DataFrame(rows)


def _manual(skills: pd.DataFrame, rows: list[tuple[int, str]]) -> pd.DataFrame:
    ids = skills.set_index("n")["item_id"]
    columns = ["item_id", "n", "reason", "source", "comment", "representative_item_id"]
    return pd.DataFrame(
        columns=columns,
        data=[
            {
                "item_id": ids[n],
                "n": n,
                "reason": reason,
                "source": "manual",
                "comment": "c",
                "representative_item_id": "",
            }
            for n, reason in rows
        ],
    )


# --- body and metrics --------------------------------------------------------------------


def test_body_strips_frontmatter_and_whitespace():
    assert body("---\nname: x\ndescription: y\n---\n\n# Title\n\ntext\n") == "# Title\n\ntext"


def test_body_without_or_with_malformed_frontmatter_is_whole_text():
    assert body("  # Title\n") == "# Title"
    assert body("---\nname: x\n# no closing\n") == "---\nname: x\n# no closing"


def test_body_chars_count_unicode_characters():
    assert len(body("---\na: b\n---\nプロジェクト")) == 6


def test_link_count():
    text = "See [a](x.md), ![img](p.png) and https://example.com, [b] alone."
    assert link_count(text) == 2


def test_load_skills_reads_files(tmp_path):
    (tmp_path / "01_a_skill-000000000001.md").write_text("---\nname: a\n---\n\nHello [x](y)\n")
    pd.DataFrame(
        [
            {
                "n": 1,
                "file": "01_a_skill-000000000001.md",
                "item_id": "skill-000000000001",
                "repo": "o/r",
                "path": "SKILL.md",
                "origin": "validated",
                "ranking_position": 1,
                "stars": 5,
                "link": "https://x",
                "your_decision": "",
                "your_comment": "",
            }
        ]
    ).to_csv(tmp_path / "_index.csv", index=False)
    skills = load_skills(tmp_path / "_index.csv")
    row = skills.iloc[0]
    assert (row["body"], row["body_chars"], row["links"], row["skill"]) == (
        "Hello [x](y)",
        12,
        1,
        "a",
    )


def test_join_commit_fields_requires_every_skill(tmp_path):
    skills = _skills({1: "a", 2: "b"})
    ranking = tmp_path / "primary_ranking.csv"
    pd.DataFrame(
        {"item_id": [skills.item_id[0]], "commit_sha": [""], "sha_status": ["gitskills_no_sha"]}
    ).to_csv(ranking, index=False)
    with pytest.raises(StageError, match=skills.item_id[1]):
        join_commit_fields(skills, ranking)
    pd.DataFrame(
        {
            "item_id": list(skills.item_id),
            "commit_sha": ["", ""],
            "sha_status": ["gitskills_no_sha"] * 2,
        }
    ).to_csv(ranking, index=False)
    joined = join_commit_fields(skills, ranking)
    assert list(joined["sha_status"]) == ["gitskills_no_sha"] * 2


# --- manual exclusions -------------------------------------------------------------------


def _write_manual(tmp_path, rows):
    path = tmp_path / "manual.csv"
    pd.DataFrame(rows, columns=["item_id", "n", "reason", "comment"]).to_csv(path, index=False)
    return path


def test_manual_exclusions_apply_only_listed_skills(tmp_path):
    skills = _skills({n: f"text {n}" for n in range(1, 6)})
    ids = skills.set_index("n")["item_id"]
    path = _write_manual(
        tmp_path,
        [
            (ids[1], 1, "too_short", "wrapper"),
            (ids[2], 2, "too_short", "wrapper"),
            (ids[2], 2, "non_english", "Spanish"),
        ],
    )
    reasons = load_manual_exclusions(path, skills)
    assert set(reasons["n"]) == {1, 2}
    assert sorted(reasons.loc[reasons["n"] == 2, "reason"]) == ["non_english", "too_short"]
    assert (reasons["source"] == "manual").all()
    assert set(reasons["comment"]) == {"wrapper", "Spanish"}


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (("skill-000000000001", 1, "boring", "x"), "reason"),
        (("skill-ffffffffffff", 1, "too_short", "x"), "unknown item_id"),
        (("skill-000000000001", 2, "too_short", "x"), "does not match"),
    ],
)
def test_manual_exclusions_reject_invalid_rows(tmp_path, row, message):
    skills = _skills({1: "a", 2: "b"})
    with pytest.raises(StageError, match=message):
        load_manual_exclusions(_write_manual(tmp_path, [row]), skills)


# --- similarity and groups ---------------------------------------------------------------


def test_words_are_lowercase_word_characters():
    assert words("Find DUPLICATE code, find_dupes! プロジェクト") == {
        "find",
        "duplicate",
        "code",
        "find_dupes",
        "プロジェクト",
    }


def test_similarity_pairs_cover_every_pair_once():
    skills = _skills({1: "a b c", 2: "a b c", 3: "x y z"})
    pairs = similarity_pairs(skills, 0.5)
    assert len(pairs) == 3
    score = {(r.n_a, r.n_b): r.jaccard for r in pairs.itertuples()}
    assert score[(1, 2)] == 1.0 and score[(1, 3)] == 0.0
    assert list(pairs["at_or_above_threshold"]) == [True, False, False]


def test_groups_are_connected_components():
    # 1~2 = 0.5, 2~3 = 0.5, 1~3 = 0.0: one group through 2.
    skills = _skills({1: "a b c d", 2: "a b c d e f g h", 3: "e f g h", 4: "q r s"})
    pairs = similarity_pairs(skills, 0.5)
    groups = near_duplicate_groups(skills, pairs, set())
    assert len(groups) == 1
    assert groups.iloc[0]["members_n"] == "1;2;3"


def test_representative_most_stars_then_smallest_item_id():
    skills = _skills({1: "a b", 2: "a b", 3: "a b"}, stars={1: 5, 2: 9, 3: 9})
    groups = near_duplicate_groups(skills, similarity_pairs(skills, 0.5), set())
    assert groups.iloc[0]["representative_item_id"] == skills.item_id[1]
    assert groups.iloc[0]["rule"] == "max_stars_then_min_item_id"


def test_manual_skills_attach_to_groups_without_choosing_representative():
    skills = _skills({1: "a b", 2: "a b", 3: "a b", 4: "x y", 5: "x y"}, stars={1: 99})
    pairs = similarity_pairs(skills, 0.5)
    manual_ids = set(skills.item_id[[2, 3, 4]])  # n = 3, 4, 5
    groups = near_duplicate_groups(skills, pairs, manual_ids)
    assert list(groups["members_n"]) == ["1;2;3", "4;5"]
    assert list(groups["note"]) == ["", "manual_only"]
    assert groups.iloc[1]["representative_item_id"] == ""
    reasons = similarity_reasons(skills, groups, pairs, manual_ids)
    # 2 is a copy of 1; 3 is manual but also a copy of 1; 4 and 5 have no representative.
    assert sorted(reasons["n"]) == [2, 3]
    assert set(reasons["representative_item_id"]) == {skills.item_id[0]}
    assert (reasons["reason"] == "near_duplicate").all()
    assert (reasons["source"] == "similarity").all()
    assert reasons.iloc[0]["comment"] == "copy of 01 (Jaccard 1.000); 01 has the most stars"


# --- decisions, kept list, summary -------------------------------------------------------


def _curate(bodies, stars=None, manual_rows=(), threshold=0.5):
    skills = _skills(bodies, stars)
    manual = _manual(skills, list(manual_rows))
    manual_ids = set(manual["item_id"]) if len(manual) else set()
    pairs = similarity_pairs(skills, threshold)
    groups = near_duplicate_groups(skills, pairs, manual_ids)
    reasons = pd.concat(
        [manual, similarity_reasons(skills, groups, pairs, manual_ids)], ignore_index=True
    )
    decisions = decide(skills, reasons, groups, pairs)
    return skills, reasons, pairs, groups, decisions


def test_decisions_one_row_per_skill_with_aligned_reasons():
    skills, reasons, pairs, groups, decisions = _curate(
        {1: "a b", 2: "a b", 3: "q r s", 4: "x y z"},
        stars={1: 9},
        manual_rows=[(2, "too_short"), (4, "non_english")],
    )
    assert list(decisions["n"]) == [1, 2, 3, 4]
    d = decisions.set_index("n")
    assert list(d["decision"]) == ["kept", "excluded", "kept", "excluded"]
    assert d.loc[2, "reasons"] == "near_duplicate;too_short"
    assert d.loc[2, "reason_sources"] == "similarity;manual"
    assert d.loc[2, "representative_item_id"] == skills.item_id[0]
    assert d.loc[1, "group_id"] == d.loc[2, "group_id"] == "g01"
    assert d.loc[3, "group_id"] == ""
    assert d.loc[1, "max_similarity"] == 1.0
    assert d.loc[1, "max_similarity_item_id"] == skills.item_id[1]
    assert ((d["decision"] == "excluded") == (d["reasons"] != "")).all()


def test_kept_list_sorted_by_n():
    skills, _, _, _, decisions = _curate({3: "a", 1: "b", 2: "c"})
    kept = kept_skills(decisions, skills)
    assert list(kept["n"]) == [1, 2, 3]
    assert list(kept.columns) == [
        "n", "item_id", "skill", "repo", "path", "link", "file", "origin", "stars",
    ]  # fmt: skip


def test_summary_counts_and_closest_values():
    skills, reasons, pairs, groups, decisions = _curate(
        # 1~2 = 1.0 (above); 3~4 = 1/3 (closest below); 5 manual.
        {1: "a b", 2: "a b", 3: "p q", 4: "q r", 5: "z"},
        manual_rows=[(5, "non_english")],
    )
    s = summary(decisions, reasons, pairs, groups, 0.5)
    assert (s["total"], s["kept"], s["excluded"]) == (5, 3, 2)
    counts = {(c["reason"], c["source"]): c["skills"] for c in s["reason_counts"]}
    assert counts == {("near_duplicate", "similarity"): 1, ("non_english", "manual"): 1}
    assert s["closest_above"]["jaccard"] == 1.0
    assert round(s["closest_below"]["jaccard"], 3) == 0.333
    assert s["near_duplicate_threshold"] == 0.5
