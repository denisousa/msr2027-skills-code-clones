"""Feature 004 end-to-end on fixture data: scripts 10-12 (US1; SC-001, SC-002, SC-003)."""

import hashlib
import json
import sqlite3
from datetime import date, datetime, timedelta

import pandas as pd
import pytest
from git import Repo

from dupskills.dictionaries import DATASETS
from dupskills.schemas import DICTIONARY_DIR, validate_dataset
from tests.fixtures.git_repos import build_history_repo, build_quarterly_repo, build_squash_repo
from tests.stages import ROOT, run_script

BA = ("interim", "before_after")
QSKILL = ".claude/skills/dedup/SKILL.md"
# (project, content sha, path, stars, is_fork, language, source repository or None)
PROJECTS = [
    ("fixture/q1", "sha_p1", QSKILL, 50, 0, "Python", "quarterly"),
    ("fixture/q2", "sha_p2", QSKILL, 10, 0, "Python", "quarterly"),
    ("fixture/fork", "sha_p1", QSKILL, 90, 1, "Python", "quarterly"),
    ("fixture/go", "sha_p1", "skills/dedup/SKILL.md", 80, 0, "Go", "squash"),
    ("fixture/gone", "sha_p1", QSKILL, 70, 0, "Python", None),
    ("fixture/hist", "sha_p1", ".claude/skills/dedup-code/SKILL.md", 60, 0, "Python", "history"),
    ("fixture/short", "sha_p3", QSKILL, 99, 0, "Python", "quarterly"),
]
ENV = {
    "DUPSKILLS_BEFORE_AFTER__CUTOFF": "2025-11-10T00:00:00Z",
    "DUPSKILLS_BEFORE_AFTER__MIN_COMMITS_PER_WINDOW": "1",
    "DUPSKILLS_BEFORE_AFTER__TOP_N": "1",
    # The quarterly fixture has an empty before-interval; FR-007a is tested on its own below.
    "DUPSKILLS_BEFORE_AFTER__REQUIRE_ACTIVE_BEFORE_INTERVALS": "false",
    # The study's corrections name real projects, absent from the fixtures.
    "DUPSKILLS_BEFORE_AFTER__LANGUAGE_OVERRIDES": "config/before_after/absent.csv",
}
BUILDERS = {
    "quarterly": build_quarterly_repo,
    "history": build_history_repo,
    "squash": build_squash_repo,
}


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _seed(tmp_path, db):
    with sqlite3.connect(db) as conn:
        for name, sha, path, stars, fork, language, _ in PROJECTS:
            conn.execute(
                "INSERT INTO artifacts (repo_full_name, path, filename, file_sha) VALUES (?,?,?,?)",
                (name, path, "SKILL.md", sha),
            )
            conn.execute(
                "INSERT INTO repos (full_name, owner, stars, forks, is_fork, language) "
                "VALUES (?,?,?,?,?,?)",
                (name, name.split("/")[0], stars, 0, fork, language),
            )
    remotes = tmp_path / "remotes"
    sources = {k: build(tmp_path / "src" / k) for k, build in BUILDERS.items()}
    for name, *_, source in PROJECTS:
        if source:
            slug = name.replace("/", "__")
            Repo.clone_from(sources[source].working_tree_dir, remotes / f"{slug}.git", bare=True)

    data = tmp_path / "data"
    curation = data / "processed" / "curation"
    curation.mkdir(parents=True)
    pd.DataFrame({"item_id": ["skill-p1"]}).to_csv(curation / "kept_skills.csv", index=False)
    pd.DataFrame(
        {
            "item_id": ["skill-p1", "skill-p2", "skill-p3"],
            "decision": ["kept", "excluded", "excluded"],
            "reasons": ["", "near_duplicate", "too_short"],
            "representative_item_id": ["", "skill-p1", ""],
        }
    ).to_csv(curation / "curation_decisions.csv", index=False)
    pd.DataFrame(
        {
            "content_sha": ["sha_p1", "sha_p2", "sha_p3"],
            "item_id": ["skill-p1", "skill-p2", "skill-p3"],
            "final_label": ["primary"] * 3,
            "origin": ["validated", "agent_only", "validated"],
        }
    ).to_csv(data / "processed" / "rq1_labels.csv", index=False)
    env = ENV | {
        "DUPSKILLS_PATHS__REPOS_DIR": str(tmp_path / "repos"),
        "DUPSKILLS_BEFORE_AFTER__CLONE_URL_TEMPLATE": str(remotes) + "/{slug}.git",
    }
    return data, env


def _run(name, db, data, env):
    return run_script(name, db, data, **env)


@pytest.fixture
def selected(gitskills_db, tmp_path):
    data, env = _seed(tmp_path, gitskills_db)
    for name, code in (
        ("10_list_primary_projects", 0),
        ("11_clone_projects", 2),  # fixture/gone cannot be cloned: partial run
        ("12_select_projects", 0),
    ):
        result = _run(name, gitskills_db, data, env)
        assert result.returncode == code, f"{name}: {result.stderr}"
    return gitskills_db, data, env


def test_us1_selection(selected):
    _, data, _ = selected
    out = data.joinpath(*BA)
    cands = pd.read_csv(out / "candidates.csv", keep_default_na=False).set_index("repo_full_name")

    # SC-001: every project holding a curated primary skill has a status and a reason.
    assert sorted(cands.index) == sorted(p[0] for p in PROJECTS if p[0] != "fixture/short")
    assert cands.loc["fixture/q2", "representative_item_ids"] == "skill-p1"
    reasons = cands["reason"].to_dict()
    assert reasons == {
        "fixture/fork": "fork",
        "fixture/go": "unsupported_language",
        "fixture/gone": "unreachable",
        "fixture/hist": "adoption_unknown",
        "fixture/q1": "",
        "fixture/q2": "",
    }
    assert cands.loc["fixture/q1", ["status", "rank"]].tolist() == ["selected", "1"]
    assert cands.loc["fixture/q2", ["status", "rank"]].tolist() == ["eligible_not_selected", "2"]
    assert set(cands.loc[cands["reason"] != "", "status"]) == {"excluded"}

    # SC-002: selected projects satisfy the lifetime rule and have equal windows.
    adoption = pd.read_csv(out / "adoption.csv", keep_default_na=False).set_index("repo_full_name")
    for name in cands.index[cands["status"] == "selected"]:
        row = adoption.loc[name]
        assert float(row["history_before_days"]) >= float(row["skill_age_days"])
        day = datetime.fromisoformat(row["adoption_at"]).date()
        since, until = date.fromisoformat(row["since_date"]), date.fromisoformat(row["until_date"])
        assert day - since == until + timedelta(days=1) - day == timedelta(days=30 * 2)
    assert adoption.loc["fixture/q1", "adoption_at"] == "2025-08-15T15:00:00+00:00"
    assert adoption.loc["fixture/hist", "adoption_sha"] == ""
    assert "fixture/gone" not in adoption.index

    # SC-003: the requested number is selected or the shortfall is reported per reason.
    summary = json.loads((out / "selection_summary.json").read_text())
    assert summary["selected"] == 1 and summary["shortfall"] == 0
    assert summary["by_reason"] == {
        "adoption_unknown": 1,
        "fork": 1,
        "unreachable": 1,
        "unsupported_language": 1,
    }
    assert summary["cutoff"] == "2025-11-10T00:00:00+00:00"

    pinned = json.loads((out / "pinned" / "pinned_inputs.json").read_text())
    assert set(pinned) == {"kept_skills.csv", "curation_decisions.csv", "rq1_labels.csv"}
    failures = pd.read_csv(out / "failures.csv")
    assert list(failures["unit"]) == ["fixture/gone"]

    for dataset, name in (
        ("before_after_candidates", "candidates.csv"),
        ("before_after_adoption", "adoption.csv"),
        ("before_after_clone_log", "clone_log.csv"),
    ):
        assert dataset in DATASETS
        schema = ROOT / DICTIONARY_DIR / f"{dataset}.schema.json"
        assert validate_dataset(out / name, schema) == [], name
        assert (out / f"{name}.meta.json").exists()


def test_us1_active_before_intervals_rule(selected):
    # FR-007a: the quarterly fixture's before window [06-16, 08-15) has commits only in its
    # first 30-day interval, so q1 and q2 are excluded and nothing is selected.
    db, data, env = selected
    env = env | {"DUPSKILLS_BEFORE_AFTER__REQUIRE_ACTIVE_BEFORE_INTERVALS": "true"}
    assert _run("12_select_projects", db, data, env).returncode == 0
    out = data.joinpath(*BA)
    cands = pd.read_csv(out / "candidates.csv", keep_default_na=False).set_index("repo_full_name")
    for name in ("fixture/q1", "fixture/q2"):
        assert cands.loc[name, "reason"] == "inactive_before_intervals"
        assert cands.loc[name, "status"] == "excluded"
    adoption = pd.read_csv(out / "adoption.csv", keep_default_na=False).set_index("repo_full_name")
    q1 = adoption.loc["fixture/q1"]
    assert (q1["active_intervals_before"], q1["intervals_n"]) == ("1", "2")
    summary = json.loads((out / "selection_summary.json").read_text())
    assert summary["selected"] == 0 and summary["by_reason"]["inactive_before_intervals"] == 2


def test_us1_rerun_is_identical_and_resumes(selected):
    db, data, env = selected
    out = data.joinpath(*BA)
    names = ("candidates.csv", "adoption.csv", "selection_summary.json")
    before = {n: _digest(out / n) for n in names}
    assert _run("11_clone_projects", db, data, env).returncode == 2  # only the failure is retried
    log = pd.read_csv(out / "clone_log.csv", keep_default_na=False)
    assert set(log["clone_status"]) == {"cloned", "failed"}
    assert _run("12_select_projects", db, data, env).returncode == 0
    assert before == {n: _digest(out / n) for n in names}


def test_missing_curation_is_fatal(gitskills_db, tmp_path):
    result = run_script("10_list_primary_projects", gitskills_db, tmp_path / "data")
    assert result.returncode == 1
    assert "8_curate_primary_skills" in result.stderr


# ------------------------------------------------------------------ stage 14 (US2, T028)

FAKE_OMNICCG = ROOT / "tests" / "fixtures" / "omniccg_meclonde" / "fake_omniccg.py"


def test_us2_genealogies_with_stub(selected):
    db, data, env = selected
    assert _run("12b_list_window_commits", db, data, env).returncode == 0
    result = run_script("14_extract_genealogies", db, data, "--extractor", "stub", **env)
    assert result.returncode == 0, result.stderr
    commits = pd.read_csv(data.joinpath(*BA, "window_commits.csv"), keep_default_na=False)
    assert "message" not in commits.columns
    messages_path = data.joinpath(*BA, "window_commit_messages.jsonl")
    messages = [json.loads(line) for line in messages_path.open()]
    assert [m["sha"] for m in messages] == list(commits["sha"])
    summaries = commits["summary"]
    assert all(m["message"].startswith(s) for m, s in zip(messages, summaries, strict=True))
    assert data.joinpath(*BA, "window_commit_messages.jsonl.meta.json").exists()
    processed = data / "processed" / "before_after"
    versions = pd.read_csv(processed / "versions.csv", keep_default_na=False)
    # Every window commit is one analyzed version of the (single) threshold, in history order.
    assert list(versions["version_sha"]) == list(commits["sha"])
    assert set(versions["status"]) == {"analyzed"}
    assert set(versions["threshold"]) == {0.90}
    observations = [json.loads(line) for line in (processed / "observations.jsonl").open()]
    assert observations and {o["window"] for o in observations} <= {"before", "after"}
    by_sha = commits.set_index("sha")
    for o in observations:
        assert o["point_index"] == by_sha.at[o["version_sha"], "point_index"]
        assert o["threshold"] == 0.90 and o["selection"] == "commits"
    assert (processed / "versions.csv.meta.json").exists()

    # A finished run is skipped; the joined outputs do not change.
    before = _digest(processed / "versions.csv")
    again = run_script("14_extract_genealogies", db, data, "--extractor", "stub", **env)
    assert again.returncode == 0 and "skipped=1" in again.stderr
    assert _digest(processed / "versions.csv") == before


def test_us2_failed_run_is_recorded(selected):
    db, data, env = selected
    assert _run("12b_list_window_commits", db, data, env).returncode == 0
    env = env | {
        "DUPSKILLS_BEFORE_AFTER__OMNICCG_BIN": str(FAKE_OMNICCG),
        "FAKE_OMNICCG_FAIL": "1",
    }
    result = run_script("14_extract_genealogies", db, data, "--extractor", "omniccg", **env)
    assert result.returncode == 2, result.stderr
    versions = pd.read_csv(data / "processed" / "before_after" / "versions.csv")
    assert set(versions["status"]) == {"failed"}
    failures = pd.read_csv(data.joinpath(*BA, "failures.csv"))
    assert any("exit 3" in r for r in failures["reason"])
