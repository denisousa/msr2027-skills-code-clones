import pandas as pd
import pytest

from dupskills.cli import StageError
from dupskills.validation import (
    agreement,
    build_sheets,
    consolidate,
    draw_sample,
    read_sheet,
    sample_size,
)


def test_cochran_sample_size_with_fpc():
    assert sample_size(31_502, 0.95, 0.05) == 380
    assert sample_size(50, 0.95, 0.05) == 45
    assert sample_size(10, 0.95, 0.05) <= 10


def candidates(n_strong=30, n_weak=70):
    return pd.DataFrame(
        {
            "item_id": [f"skill-{i:04d}" for i in range(n_strong + n_weak)],
            "stratum": ["strong"] * n_strong + ["weak"] * n_weak,
        }
    )


def test_stratified_sample_is_proportional_and_reproducible():
    df = candidates()
    first = draw_sample(df, "stratum", 20, seed=7)
    assert first["stratum"].value_counts().to_dict() == {"weak": 14, "strong": 6}
    assert first.equals(draw_sample(df.sample(frac=1, random_state=1), "stratum", 20, seed=7))
    assert not first.equals(draw_sample(df, "stratum", 20, seed=8))


def make_items(out, kind="skill", ids=("a", "b", "c", "d")):
    items = pd.DataFrame({"item_id": list(ids), "link": "http://x"})
    build_sheets(items, kind, out)


def fill(out, reviewer, decisions):
    sheet = pd.read_csv(out / f"{reviewer}.csv", keep_default_na=False)
    sheet["decision"] = decisions
    sheet.to_csv(out / f"{reviewer}.csv", index=False)


def test_consolidation_flow(tmp_path):
    make_items(tmp_path)
    result = consolidate(tmp_path, "skill")
    assert result.status == "waiting" and result.pending == {"human": 4, "agent": 4}

    fill(tmp_path, "human", ["primary", "secondary", "not_relevant", "primary"])
    result = consolidate(tmp_path, "skill")
    assert result.status == "waiting" and result.pending == {"human": 0, "agent": 4}

    fill(tmp_path, "agent", ["primary", "not_relevant", "not_relevant", "secondary"])
    result = consolidate(tmp_path, "skill")
    assert result.status == "done"
    assert not (tmp_path / "reviewer_3.csv").exists()
    final = result.final.set_index("item_id")
    assert final.loc["a", "origin"] == "agreement" and final.loc["a", "final_decision"] == "primary"
    assert final.loc["b", "origin"] == "human_decision"
    assert final.loc["b", "final_decision"] == "secondary"
    assert final.loc["d", "final_decision"] == "primary"
    assert list(result.disagreements["item_id"]) == ["b", "d"]
    assert result.agreement["n_items"] == 4 and result.agreement["reviewers"] == ["human", "agent"]


def test_existing_reviewer_sheets_are_never_overwritten(tmp_path):
    make_items(tmp_path)
    fill(tmp_path, "human", ["primary"] * 4)
    make_items(tmp_path)
    assert set(pd.read_csv(tmp_path / "human.csv")["decision"]) == {"primary"}


def test_changed_items_with_existing_sheets_raise(tmp_path):
    make_items(tmp_path)
    with pytest.raises(StageError):
        make_items(tmp_path, ids=("a", "b", "z"))


def test_invalid_sheets_raise(tmp_path):
    make_items(tmp_path)
    fill(tmp_path, "human", ["primary", "maybe", "", ""])
    with pytest.raises(StageError, match="unknown decision"):
        read_sheet(tmp_path / "human.csv", "skill")
    sheet = pd.read_csv(tmp_path / "agent.csv", keep_default_na=False)
    pd.concat([sheet, sheet.head(1)]).to_csv(tmp_path / "agent.csv", index=False)
    with pytest.raises(StageError, match="duplicate"):
        read_sheet(tmp_path / "agent.csv", "skill")


def test_agreement_weighted_for_skills_unweighted_for_commits():
    human = pd.Series(["primary", "secondary", "not_relevant", "primary"])
    agent = pd.Series(["primary", "not_relevant", "not_relevant", "secondary"])
    skill = agreement(human, agent, "skill")
    assert skill["weights"] == "linear" and 0 < skill["kappa"] < 1
    commit = agreement(
        pd.Series(["duplication_related", "not_duplication_related"] * 2),
        pd.Series(["duplication_related"] * 4),
        "commit",
    )
    assert commit["weights"] is None
    assert commit["confusion_matrix"]["labels"] == [
        "not_duplication_related",
        "duplication_related",
    ]
