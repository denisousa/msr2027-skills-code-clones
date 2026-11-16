import json

import pandas as pd

from dupskills.dictionaries import DATASETS  # noqa: F401  (schemas must exist for the dataset)
from dupskills.schemas import DICTIONARY_DIR, validate_dataset
from tests.stages import ROOT, run_script


def fill(sheet_path, decisions, comment):
    sheet = pd.read_csv(sheet_path, keep_default_na=False)
    sheet["decision"], sheet["comment"] = decisions, comment
    sheet.to_csv(sheet_path, index=False)


def test_validation_round_trip(gitskills_db, tmp_path):
    data = tmp_path / "data"
    for name in ("1_extract_population", "2_apply_skill_heuristic"):
        assert run_script(name, gitskills_db, data).returncode == 0
    build = run_script(
        "3_build_skill_validation",
        gitskills_db,
        data,
        "--max-population",
        "2",
        "--sample-size",
        "3",
        "--seed",
        "11",
    )
    assert build.returncode == 0, build.stderr
    out = data / "interim" / "validation" / "skills"
    items = pd.read_csv(out / "items.csv")
    assert len(items) == 3 and items["sampled"].all() and set(items["sample_seed"]) == {11}
    assert all((out / "content" / f"{i}.md").exists() for i in items["item_id"])
    sheet = pd.read_csv(out / "human.csv")
    assert all(
        p.endswith(f"content/{i}.md")
        for p, i in zip(sheet["content_path"], sheet["item_id"], strict=True)
    )

    # Same seed, same sample; reviewer sheets are untouched on re-run.
    fill(out / "human.csv", ["primary", "secondary", "not_relevant"], "human")
    rerun = run_script(
        "3_build_skill_validation",
        gitskills_db,
        data,
        "--max-population",
        "2",
        "--sample-size",
        "3",
        "--seed",
        "11",
    )
    assert rerun.returncode == 0, rerun.stderr
    assert set(pd.read_csv(out / "human.csv")["comment"]) == {"human"}

    consolidate = lambda: run_script("4_consolidate_skill_validation", gitskills_db, data)  # noqa: E731
    pending = consolidate()
    assert pending.returncode == 1 and "waiting for reviewers: agent 3" in pending.stderr

    fill(out / "agent.csv", ["primary", "not_relevant", "not_relevant"], "agent")
    done = consolidate()
    assert done.returncode == 0, done.stderr
    assert not (out / "reviewer_3.csv").exists()
    disagreements = pd.read_csv(out / "disagreements.csv")
    assert list(disagreements["item_id"]) == [items["item_id"][1]]
    decisions = pd.read_csv(data / "processed" / "skill_decisions.csv", keep_default_na=False)
    assert list(decisions["origin"]) == ["agreement", "human_decision", "agreement"]
    assert list(decisions["final_decision"]) == ["primary", "secondary", "not_relevant"]
    agreement = json.loads((data / "processed" / "skill_agreement.json").read_text())
    assert agreement["n_items"] == 3 and agreement["n_agreements"] == 2
    assert agreement["agent_model"] == "claude-opus-5-5"
    schema = ROOT / DICTIONARY_DIR / "skill_decisions.schema.json"
    assert validate_dataset(data / "processed" / "skill_decisions.csv", schema) == []
