"""OmniCCG output parsing and expansion into adapter observations (fixtures in tests/fixtures)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from dupskills.experiments.primary_quarterly.genealogy import (
    DetectorConfig,
    GenealogyError,
    GenealogyRequest,
)
from dupskills.experiments.primary_quarterly.genealogy.omniccg import (
    OmniCCGExtractor,
    expand_lineages,
    parse_ccg_data,
    parse_clone_density,
    parse_githistory,
)
from dupskills.experiments.primary_quarterly.quarters import select_quarterly_versions

FIX = Path(__file__).parent / "fixtures" / "omniccg"
START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 9, 30, 23, 59, 59, tzinfo=UTC)


def test_parse_githistory():
    assert parse_githistory(FIX / "githistory.txt") == [
        ("2025-Q2", "aaaaaaa"),
        ("2025-Q3", "bbbbbbb"),
        ("2026-Q1", "ccccccc"),
    ]


def test_parse_clone_density_fills_dropped_points():
    assert parse_clone_density(FIX / "ccg_metrics.xml", 4) == {1: 12.5, 2: 12.5, 3: 4.0, 4: 4.0}


def test_parse_ccg_data():
    lineages = parse_ccg_data(FIX / "ccg_data.xml")
    assert [lin["genealogy"] for lin in lineages] == ["1", "2"]
    first = lineages[0]
    assert (first["birth"], first["death"]) == ("Unknown", "Complete-Removal")
    v = first["versions"][0]
    assert (v["nr"], v["change"], v["evolution"]) == (1, "none", "none")
    assert v["fragments"][0] == {
        "file": "src/a.py",
        "start_line": 1,
        "end_line": 8,
        "function": "total_a",
    }


def _request(repo, n):
    versions = select_quarterly_versions(repo, "HEAD", START, END, None, "fixture/q")
    shas = tuple(versions[versions["status"] == "analyzed"].sort_values("seq")["version_sha"])
    return GenealogyRequest(
        repo_path=Path(repo.working_tree_dir),
        repo_full_name="fixture/q",
        language="py",
        versions=shas[:n],
        detector=DetectorConfig(),
        work_dir=Path("unused"),
    )


def _lineages_for(request, repo):
    """Fixture lineages with real hashes/dates of the request's versions."""
    lineages = parse_ccg_data(FIX / "ccg_data.xml")
    for lin in lineages:
        for el in lin["versions"]:
            sha = request.versions[el["nr"] - 1]
            el["hash"], el["date"] = sha, repo.commit(sha).committed_datetime.isoformat()
    return lineages


def test_expand_merged_versions_and_deaths(quarterly_repo):
    request = _request(quarterly_repo, 3)
    rows = expand_lineages(
        _lineages_for(request, quarterly_repo), request, quarterly_repo, "omniccg"
    )
    by = {(r["genealogy_id"], r["version_sha"]): r for r in rows}
    v1, v2, v3 = request.versions
    # Genealogy 1: present at v1 only, dead at v2 with its death label.
    assert by[("1", v1)]["state"] == "born" and by[("1", v1)]["birth_type"] == "Unknown"
    assert by[("1", v2)]["state"] == "dead"
    assert by[("1", v2)]["death_type"] == "Complete-Removal"
    assert ("1", v3) not in by
    # Genealogy 2: element nr=3 also covers the merged unchanged version nr=2.
    assert by[("2", v2)]["committed_at_source"] == "git"
    assert by[("2", v2)]["change_pattern"] == "same"
    assert by[("2", v3)]["committed_at_source"] == "omniccg"
    assert [r["version_sha"] for r in rows] == sorted(
        (r["version_sha"] for r in rows), key=request.versions.index
    )


def test_expand_rejects_unrequested_version(quarterly_repo):
    request = _request(quarterly_repo, 3)
    lineages = _lineages_for(request, quarterly_repo)
    lineages[1]["versions"][1]["hash"] = "f" * 40
    with pytest.raises(GenealogyError):
        expand_lineages(lineages, request, quarterly_repo, "omniccg")


def test_expand_rejects_date_mismatch(quarterly_repo):
    request = _request(quarterly_repo, 3)
    lineages = _lineages_for(request, quarterly_repo)
    lineages[0]["versions"][0]["date"] = "2000-01-01T00:00:00+00:00"
    with pytest.raises(GenealogyError, match="date"):
        expand_lineages(lineages, request, quarterly_repo, "omniccg")


def test_config_layout():
    request = GenealogyRequest(
        repo_path=Path("/r/owner__name"),
        repo_full_name="owner/name",
        language="py",
        versions=("a",),
        detector=DetectorConfig(),
        work_dir=Path("/w"),
        since=START.date(),
        until=END.date(),
        period="quarterly",
        git_url="https://github.com/owner/name",
    )
    config = OmniCCGExtractor().config(request)
    assert config["git_repository"] == "https://github.com/owner/name"
    assert config["local_path"] == "/r/owner__name"
    assert config["work_dir"] == "/w/work" and config["output_path"] == "/w/output"
    assert config["user_settings"] == {
        "since": "2025-01-01",
        "until": "2026-09-30",
        "period": "quarterly",
        "language": "py",
        "clone_detector": "nicad",
    }
    assert "merge_commit" not in config["user_settings"]
