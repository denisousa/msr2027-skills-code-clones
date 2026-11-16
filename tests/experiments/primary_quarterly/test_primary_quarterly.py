"""Feature 002 end-to-end on fixture data (scripts 16-22, stub extractor)."""

import hashlib

import pandas as pd

from tests.stages import run_script

PQ = ("interim", "primary_quarterly")


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_select(gitskills_db, tmp_path):
    data = tmp_path / "data"
    assert run_script("1_extract_population", gitskills_db, data).returncode == 0
    processed = data / "processed"
    processed.mkdir(parents=True)
    pd.DataFrame(
        {
            "item_id": ["skill-a", "skill-b"],
            "kind": ["skill", "skill"],
            "ref": ["sha_strong", "sha_desc"],
            "decision_human": ["primary", "secondary"],
            "decision_agent": ["primary", "secondary"],
            "final_decision": ["primary", "secondary"],
            "origin": ["agreement", "agreement"],
        }
    ).to_csv(processed / "skill_decisions.csv", index=False)

    result = run_script("16_select_primary_repositories", gitskills_db, data)
    assert result.returncode == 0, result.stderr
    out = data.joinpath(*PQ)
    repos = pd.read_csv(out / "repositories.csv", keep_default_na=False)
    # sha_strong: acme/api (Java) and beta/web (Python) are SKILL.md copies; gamma/cli is skill.md.
    assert list(repos["repo_full_name"]) == ["acme/api", "beta/web"]
    assert set(repos["eligibility"]) == {"eligible"}
    assert (out / "repositories.csv.meta.json").exists()
    assert (out / "repository_funnel.csv.meta.json").exists()

    before = {n: _digest(out / n) for n in ("repositories.csv", "repository_funnel.csv")}
    assert run_script("16_select_primary_repositories", gitskills_db, data).returncode == 0
    assert before == {n: _digest(out / n) for n in before}


# --------------------------------------------------------------------------- scripts 17-21

REPO = "fixture/quarterly"
STAGES = [
    ("17_clone_primary_repositories",),
    ("18_detect_primary_adoption",),
    ("19_select_quarterly_versions",),
    ("20_extract_quarterly_genealogies", "--extractor", "stub"),
    ("21_compute_quarterly_metrics",),
]


def _seed_pipeline(tmp_path, db):
    """Repository list of stage 16 pointing at a local bare copy of the quarterly fixture."""
    from git import Repo

    from tests.fixtures.git_repos import build_quarterly_repo

    source = build_quarterly_repo(tmp_path / "source")
    remote = tmp_path / "remote.git"
    Repo.clone_from(source.working_tree_dir, remote, bare=True)
    data = tmp_path / "data"
    out = data.joinpath(*PQ)
    out.mkdir(parents=True)
    pd.DataFrame(
        [
            {
                "repo_full_name": REPO,
                "repo_slug": "fixture__quarterly",
                "url": str(remote),
                "skill_ids": f"{REPO}:.claude/skills/dedup/SKILL.md",
                "content_shas": "p1",
                "n_primary_copies": 1,
                "language": "Python",
                "stars": 1,
                "is_fork": False,
                "language_code": "py",
                "eligibility": "eligible",
                "exclusion_reason": "",
                "sha_status": "gitskills_no_sha",
            }
        ]
    ).to_csv(out / "repositories.csv", index=False)
    env = {
        "DUPSKILLS_PATHS__REPOS_DIR": str(tmp_path / "repos"),
        "DUPSKILLS_GENEALOGY__STUB_COUNTS": "2,2,1,1,1",
    }
    return data, out, env


def _run(stages, db, data, env):
    for name, *args in stages:
        result = run_script(name, db, data, *args, **env)
        assert result.returncode == 0, f"{name}: {result.stderr}"
        yield result


def test_quarterly_pipeline_stub(gitskills_db, tmp_path):
    data, out, env = _seed_pipeline(tmp_path, gitskills_db)
    list(_run(STAGES, gitskills_db, data, env))

    adoption = pd.read_csv(out / "adoptions.csv", keep_default_na=False).iloc[0]
    assert adoption["status"] == "recovered" and adoption["adoption_quarter"] == "2025-Q3"

    versions = pd.read_csv(out / "quarterly_versions.csv", keep_default_na=False)
    metrics = pd.read_csv(out / "quarterly_metrics.csv", keep_default_na=False)
    assert len(versions) == len(metrics) == 7
    runs = pd.read_csv(out / "genealogy_runs.csv")
    assert len(runs) == 5 and runs["omniccg_match"].all() and set(runs["run_status"]) == {"ok"}
    q4 = metrics.set_index("quarter").loc["2025-Q4"]
    assert q4["status"] == "no_commits" and str(q4["carried_forward"]) == "True"
    counts = metrics.set_index("quarter")["n_clone_classes"].to_dict()
    assert (counts["2025-Q2"], counts["2025-Q4"], counts["2026-Q3"]) == ("2", "2", "1")
    assert counts["2025-Q1"] == ""  # no_version

    # Script 20 never modifies stage 19's output, and resumes by skipping finished repositories.
    before = _digest(out / "quarterly_versions.csv")
    (rerun,) = _run([STAGES[3]], gitskills_db, data, env)
    assert "skipped=1" in rerun.stderr
    assert _digest(out / "quarterly_versions.csv") == before


# --------------------------------------------------------------------------- script 22


def test_final_outputs_stub(gitskills_db, tmp_path):
    import json

    from dupskills.schemas import DICTIONARY_DIR, validate_dataset
    from tests.stages import ROOT

    data, out, env = _seed_pipeline(tmp_path, gitskills_db)
    # Stage 16's funnel, as written by script 16 for this repository list.
    pd.DataFrame(
        [("primary_repositories", "", "", 1), ("eligible", "", "Python", 1)],
        columns=["step", "reason", "language", "n_repositories"],
    ).to_csv(out / "repository_funnel.csv", index=False)
    list(_run([*STAGES, ("22_compare_adoption",)], gitskills_db, data, env))

    final_dir = data / "processed" / "primary_quarterly"
    final = pd.read_csv(final_dir / "quarterly_clone_dataset.csv", keep_default_na=False)
    assert len(final) == 7
    analyzed = final[final["status"] == "analyzed"]
    assert (analyzed["version_sha"] != "").all()
    no_commits = final[final["status"] == "no_commits"]
    assert (no_commits["carried_from_quarter"] != "").all()  # SC-003

    comparison = pd.read_csv(final_dir / "adoption_comparison.csv", keep_default_na=False)
    main = comparison.set_index("metric").loc["n_clone_classes"]
    assert main["direction"] == "decreased" and str(main["comparable"]) == "True"

    summary = json.loads((final_dir / "adoption_summary.json").read_text())
    assert summary["interpretation"] == "descriptive association"
    assert {r["test_status"] for r in summary["results"]} == {"not_run_insufficient_n"}

    funnel = pd.read_csv(final_dir / "repository_funnel.csv", keep_default_na=False)
    assert ("comparable", "", "Python", 1) in set(funnel.itertuples(index=False, name=None))

    schemas = ROOT / DICTIONARY_DIR
    for dataset, path in [
        ("quarterly_clone_dataset", final_dir / "quarterly_clone_dataset.csv"),
        ("adoption_comparison", final_dir / "adoption_comparison.csv"),
        ("final_repository_funnel", final_dir / "repository_funnel.csv"),
        ("quarterly_metrics", out / "quarterly_metrics.csv"),
        ("quarterly_versions", out / "quarterly_versions.csv"),
        ("genealogy_runs", out / "genealogy_runs.csv"),
        ("primary_clones", out / "clones.csv"),
        ("primary_skill_introductions", out / "skill_introductions.csv"),
        ("primary_adoptions", out / "adoptions.csv"),
        ("genealogies_quarterly", out / "genealogies" / "fixture__quarterly.jsonl"),
    ]:
        assert validate_dataset(path, schemas / f"{dataset}.schema.json") == [], dataset

    figures = [final_dir / "figures" / f"fixture__quarterly.{ext}" for ext in ("pdf", "png")]
    assert all(f.exists() for f in figures)

    produced = [
        *figures,
        final_dir / "quarterly_clone_dataset.csv",
        final_dir / "adoption_comparison.csv",
        final_dir / "adoption_summary.json",
        final_dir / "repository_funnel.csv",
        out / "quarterly_metrics.csv",
        out / "genealogies" / "fixture__quarterly.jsonl",
    ]
    before = {p: _digest(p) for p in produced}
    rebuild = [(name, *args, "--rebuild") for name, *args in STAGES[3:]] + [
        ("22_compare_adoption", "--rebuild")
    ]
    list(_run(rebuild, gitskills_db, data, env))
    assert {p: _digest(p) for p in produced} == before
