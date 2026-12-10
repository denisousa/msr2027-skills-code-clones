"""Stage 8 (curation) then stage 9 (coding sheets) on a fixture of six skills (feature 005)."""

import json

import pandas as pd
import pytest

from dupskills.schemas import DICTIONARY_DIR, validate_dataset
from tests.stages import ROOT, run_script

SKILLS = {
    # n: (body, stars)
    1: ("Find duplicate code and extract shared helpers across modules.", 50),
    2: ("Find duplicate code and extract shared helpers across modules.", 10),
    3: ("Detect copy paste blocks with a hash of normalized lines.", 30),
    4: ("See [the main skill](../other/SKILL.md).", 5),
    5: ("Refactor repeated validation logic into one function.", 20),
    6: ("Busca código duplicado y lo refactoriza.", 1),
}
OUTPUTS = {
    "curation_decisions.csv": "curation_decisions",
    "curation_reasons.csv": "curation_reasons",
    "similarity_pairs.csv": "similarity_pairs",
    "near_duplicate_groups.csv": "near_duplicate_groups",
    "kept_skills.csv": "kept_skills",
}


@pytest.fixture
def fixture_data(tmp_path):
    data = tmp_path / "data"
    folder = data / "interim" / "all_62_primary"
    folder.mkdir(parents=True)
    rows = []
    for n, (text, stars) in SKILLS.items():
        item_id = f"skill-{n:012x}"
        file = f"{n:02d}_skill{n}_{item_id}.md"
        (folder / file).write_text(f"---\nname: skill{n}\n---\n\n{text}\n", encoding="utf-8")
        rows.append(
            {
                "n": n,
                "file": file,
                "item_id": item_id,
                "repo": f"o/r{n}",
                "path": "SKILL.md",
                "origin": "agent_only",
                "ranking_position": n,
                "stars": stars,
                "link": f"https://github.com/o/r{n}",
                "your_decision": "",
                "your_comment": "",
            }  # fmt: skip
        )
    index = pd.DataFrame(rows)
    index.to_csv(folder / "_index.csv", index=False)
    (data / "processed").mkdir()
    index[["item_id"]].assign(commit_sha="", sha_status="gitskills_no_sha").to_csv(
        data / "processed" / "primary_ranking.csv", index=False
    )
    manual = tmp_path / "manual_exclusions.csv"
    pd.DataFrame(
        [
            ("skill-000000000004", 4, "too_short", "only a link"),
            ("skill-000000000006", 6, "non_english", "Spanish"),
        ],
        columns=["item_id", "n", "reason", "comment"],
    ).to_csv(manual, index=False)
    return data, manual


def _run(name, data, manual, *args):
    result = run_script(
        name,
        data / "unused.db",
        data,
        *args,
        DUPSKILLS_CURATION__MANUAL_EXCLUSIONS=str(manual),
    )
    assert result.returncode == 0, result.stderr
    return result


def test_curation_then_coding_sheets(fixture_data):
    data, manual = fixture_data
    _run("8_curate_primary_skills", data, manual)
    out = data / "processed" / "curation"

    for file, dataset in OUTPUTS.items():
        schema = ROOT / DICTIONARY_DIR / f"{dataset}.schema.json"
        assert validate_dataset(out / file, schema) == [], file
        assert (out / f"{file}.meta.json").exists()

    decisions = pd.read_csv(out / "curation_decisions.csv", keep_default_na=False)
    assert len(decisions) == len(SKILLS)
    d = decisions.set_index("n")
    assert sorted(d.index[d["decision"] == "excluded"]) == [2, 4, 6]
    assert d.loc[2, "reasons"] == "near_duplicate"
    assert d.loc[2, "representative_item_id"] == "skill-000000000001"
    assert ((d["decision"] == "excluded") == (d["reasons"] != "")).all()
    summary = json.loads((out / "curation_summary.json").read_text())
    assert (summary["kept"], summary["excluded"], summary["total"]) == (3, 3, 6)

    first = {f: (out / f).read_bytes() for f in OUTPUTS}
    _run("8_curate_primary_skills", data, manual)
    assert {f: (out / f).read_bytes() for f in OUTPUTS} == first  # SC-003

    _run("9_build_coding_sheets", data, manual)
    coding = data / "interim" / "coding"
    assigned = pd.read_csv(coding / "coding_assignments.csv")
    assert sorted(assigned["n"]) == [1, 3, 5]
    excluded = pd.read_csv(coding / "coding_exclusions.csv")
    assert list(excluded["n"]) == [2, 4, 6]


def test_invalid_manual_row_stops_the_stage(fixture_data):
    data, manual = fixture_data
    manual.write_text("item_id,n,reason,comment\nskill-000000000004,4,boring,x\n")
    result = run_script(
        "8_curate_primary_skills",
        data / "unused.db",
        data,
        DUPSKILLS_CURATION__MANUAL_EXCLUSIONS=str(manual),
    )
    assert result.returncode != 0
    assert "boring" in result.stderr
