import json

import pandas as pd

from dupskills.io import read_jsonl
from tests.stages import run_script


def run_us1(db, data, **env):
    for name in ("1_extract_population", "2_apply_skill_heuristic"):
        result = run_script(name, db, data, **env)
        assert result.returncode == 0, result.stderr
    return result


def candidates(data):
    return {r["skill_id"]: r for r in read_jsonl(data / "interim" / "skill_candidates.jsonl")}


def test_population_and_candidates(gitskills_db, tmp_path):
    data = tmp_path / "data"
    run_us1(gitskills_db, data)

    pop = pd.read_csv(data / "interim" / "population.csv", keep_default_na=False)
    reasons = dict(zip(pop["skill_id"], pop["exclusion_reason"], strict=True))
    assert reasons["eta/old:docs/skill.md"] == "not_exact_skill_md"
    assert reasons["theta/x:.gemini/SKILL.md"] == "invalid_frontmatter"
    assert reasons["iota/y:.claude/skills/empty/SKILL.md"] == "no_content"
    assert set(pop["sha_status"]) == {"gitskills_no_sha"}

    funnel = pd.read_csv(data / "interim" / "population_exclusions.csv").set_index("step")["count"]
    assert funnel["rows"] == len(pop)
    assert funnel["population"] == pop["in_population"].sum() == 5

    found = candidates(data)
    assert set(found) == {
        "acme/api:.claude/skills/dedup/SKILL.md",
        "acme/api:.claude/skills/style/SKILL.md",
        "delta/lib:.claude/skills/py/SKILL.md",
        "eps/data:.claude/skills/csv/SKILL.md",
    }
    assert all(r["matched_terms"] for r in found.values())
    strong = found["acme/api:.claude/skills/dedup/SKILL.md"]
    assert strong["strength"] == "strong" and strong["n_copies"] == 2  # skill.md copy excluded
    assert found["acme/api:.claude/skills/style/SKILL.md"]["matched_fields"] == ["description"]
    data_dedup = found["eps/data:.claude/skills/csv/SKILL.md"]
    assert data_dedup["noncode_flags"] == ["data_dedup_context"]
    assert found["delta/lib:.claude/skills/py/SKILL.md"]["matched_terms"] == ["dry_acronym"]
    assert (data / "interim" / "skill_candidates.jsonl.meta.json").exists()


def test_rerun_is_identical_and_resumes(gitskills_db, tmp_path):
    data = tmp_path / "data"
    run_us1(gitskills_db, data, DUPSKILLS_SCAN__BATCH_SIZE="3")
    first = (data / "interim" / "skill_candidates.jsonl").read_bytes()

    # Simulate an interruption: one stage-2 batch lost.
    batches = sorted((data / "interim" / "skill_candidates" / "batches").rglob("*.counts.json"))
    batches[1].unlink()
    result = run_script(
        "2_apply_skill_heuristic", gitskills_db, data, DUPSKILLS_SCAN__BATCH_SIZE="3"
    )
    assert result.returncode == 0, result.stderr
    assert f"processed=1 skipped={len(batches) - 1}" in result.stderr
    assert (data / "interim" / "skill_candidates.jsonl").read_bytes() == first

    meta = json.loads((data / "interim" / "skill_candidates.jsonl.meta.json").read_text())
    assert meta["counts"]["candidates"] == 4
