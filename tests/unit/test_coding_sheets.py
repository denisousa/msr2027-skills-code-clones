import pandas as pd

from dupskills.coding_sheets import (
    CODERS,
    DIMENSIONS,
    EXCLUSION_COLUMNS,
    PAIRS,
    assignments,
    codebook,
    coder_sheet,
    consensus_sheet,
    exclusions,
    round_of,
    skill_name,
)


def _kept(n: int = 54) -> pd.DataFrame:
    """Shaped like processed/curation/kept_skills.csv."""
    return pd.DataFrame(
        {
            "n": range(1, n + 1),
            "item_id": [f"skill-{i:012x}" for i in range(1, n + 1)],
            "skill": "my-skill",
            "repo": "o/r",
            "path": "SKILL.md",
            "link": "https://github.com/o/r",
            "file": [f"{i:02d}_my-skill_skill-{i:012x}.md" for i in range(1, n + 1)],
            "origin": "agent_only",
            "stars": 1,
        }
    )


def test_skill_name():
    assert skill_name("18_componentize_skill-09a1c2b8c228.md") == "componentize"
    assert skill_name("37_audit_reuse_skill-8146dd99ea9e.md") == "audit_reuse"


def test_rounds_are_10_then_6():
    assert [round_of(i) for i in (0, 9, 10, 15, 16)] == [1, 1, 2, 2, 3]


def test_exclusions_one_row_per_reason_in_n_order():
    reasons = pd.DataFrame(
        {
            "item_id": ["skill-b", "skill-a", "skill-b"],
            "n": [9, 4, 9],
            "reason": ["too_short", "near_duplicate", "non_english"],
            "source": ["manual", "similarity", "manual"],
            "comment": ["wrapper", "copy of 01", "Spanish"],
            "representative_item_id": ["", "skill-z", ""],
        }
    )
    decisions = pd.DataFrame({"item_id": ["skill-a", "skill-b"], "skill": ["dup", "short"]})
    out = exclusions(reasons, decisions)
    assert list(out.columns) == EXCLUSION_COLUMNS
    assert list(out["n"]) == [4, 9, 9]
    assert list(out["reason"]) == ["near_duplicate", "non_english", "too_short"]
    assert list(out["skill"]) == ["dup", "short", "short"]


def test_assignments_balanced_and_reproducible():
    kept = _kept()
    a = assignments(kept, seed=1)
    assert a.equals(assignments(kept, seed=1))
    assert not a["item_id"].equals(assignments(kept, seed=2)["item_id"])
    assert a["round"].value_counts().sort_index().tolist() == [10, 6, 6, 6, 6, 6, 6, 6, 2]
    assert (a["coder_a"] != a["coder_b"]).all()
    per_coder = {c: ((a["coder_a"] == c) | (a["coder_b"] == c)).sum() for c in CODERS}
    assert per_coder == {c: 36 for c in CODERS}


def test_coder_sheet_has_one_row_per_skill_and_dimension():
    kept = _kept()
    sheet = coder_sheet(assignments(kept, seed=1), "italo")
    assert len(sheet) == 36 * len(DIMENSIONS)
    assert (sheet["coder"] == "italo").all()
    assert (sheet[["excerpt", "code"]] == "").all().all()
    assert "memo" not in sheet.columns


def test_consensus_sheet_covers_each_pair_once():
    kept = _kept()
    assigned = assignments(kept, seed=1)
    sheets = [consensus_sheet(assigned, pair) for pair in PAIRS]
    assert [len(s) for s in sheets] == [18 * len(DIMENSIONS)] * 3
    units = pd.concat(sheets)[["item_id", "dimension"]]
    assert not units.duplicated().any()
    assert len(units) == len(kept) * len(DIMENSIONS)
    assert (pd.concat(sheets)[["best", "excerpt", "code", "origin"]] == "").all().all()


def test_codebook_closed_codes():
    cb = codebook()
    assert set(cb["dimension"]) == {d for d, _ in DIMENSIONS}
    for dimension in ("RQ2-tipo-declarado", "RQ2-tipo-alcancavel"):
        codes = set(cb.loc[cb["dimension"] == dimension, "code"])
        assert codes == {"ausente", "tipo1", "tipo2", "tipo3", "tipo4", "nao_especificado"}
    assert not cb.duplicated(["dimension", "code"]).any()
