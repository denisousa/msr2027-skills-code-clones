"""OmniCCG adapter in MeClonDe mode (004 genealogy-adapter-meclonde.md), with a fake OmniCCG."""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from dupskills.genealogy import MECLONDE_OBSERVATION_FIELDS, OBSERVATION_FIELDS
from dupskills.genealogy.base import ExtractionError
from dupskills.genealogy.omniccg import (
    OmniCCGExtractor,
    expand_lineages,
    pair_files,
    parse_ccg_data,
    parse_githistory,
    parse_meclonde_record,
)
from tests.fixtures.genealogy import meclonde_request

FIX = Path(__file__).parents[2] / "fixtures" / "omniccg_meclonde"
FAKE = FIX / "fake_omniccg.py"
SUBJECTS = ("init", "change c", "Remove duplicated code in b")


def _request(repo, work_dir, threshold=0.598):
    by_subject = {c.summary: c for c in repo.iter_commits("HEAD", first_parent=True)}
    versions = tuple(by_subject[s].hexsha for s in SUBJECTS)
    return replace(meclonde_request(repo, work_dir, threshold), versions=versions)


def _stage(request, repo, dest: Path) -> Path:
    """Copy the fixtures to `dest`, with SHA<n>/DATE<n> replaced by the request's commits."""
    dest.mkdir(parents=True, exist_ok=True)
    tokens = {}
    for n, sha in enumerate(request.versions, start=1):
        tokens[f"SHA{n}"] = sha
        tokens[f"DATE{n}"] = repo.commit(sha).committed_datetime.isoformat()

    def fill(text: str, short: bool) -> str:
        for key in sorted(tokens, key=len, reverse=True):
            value = tokens[key][:7] if short and key.startswith("SHA") else tokens[key]
            text = text.replace(key, value)
        return text

    (dest / "ccg_data.xml").write_text(fill((FIX / "ccg_data.xml").read_text(), short=False))
    (dest / "githistory.txt").write_text(fill((FIX / "githistory.txt").read_text(), short=True))
    shutil.copy(FIX / "meclonde-settings.json", dest)
    shutil.copy(FIX / "ccg_metrics.xml", dest)
    pairs = fill((FIX / "meclonde-pairs-SHA1.json").read_text(), short=False)
    (dest / f"meclonde-pairs-{request.versions[0][:7]}.json").write_text(pairs)
    return dest


def test_config_has_every_days_and_meclonde_section(quarterly_repo, tmp_path):
    config = OmniCCGExtractor().config(_request(quarterly_repo, tmp_path))
    assert config["user_settings"] == {
        "since": "2025-05-01",
        "until": "2026-09-30",
        "every_days": 30,
        "language": "py",
        "clone_detector": "meclonde",
        "merge_commit": False,
    }
    assert config["meclonde"] == {
        "unit": "methods",
        "normalization": "raw",
        "comparator": "char-ngram-dice",
        "threshold": 0.598,
        "min_lines": 5,
        "review": "none",
    }


def test_parse_meclonde_record_and_missing_record(tmp_path):
    assert parse_meclonde_record(FIX / "meclonde-settings.json") == {
        "meclonde_version": "0.9.1",
        "meclonde_vendored_commit": "abc1234",
    }
    assert parse_meclonde_record(tmp_path / "absent.json")["meclonde_version"] == ""


def test_pair_files_keyed_by_short_sha(tmp_path):
    (tmp_path / "meclonde-pairs-abcdef1.json").write_text("{}")
    (tmp_path / "result.xml").write_text("")
    assert pair_files(tmp_path) == {"abcdef1": tmp_path / "meclonde-pairs-abcdef1.json"}


def test_expand_keeps_death_label_threshold_and_window(quarterly_repo, tmp_path):
    request = _request(quarterly_repo, tmp_path)
    stage = _stage(request, quarterly_repo, tmp_path / "stage")
    rows = expand_lineages(parse_ccg_data(stage / "ccg_data.xml"), request, quarterly_repo, "x")
    v1, v2, v3 = request.versions
    by = {(r["genealogy_id"], r["version_sha"]): r for r in rows}
    assert all(list(r) == MECLONDE_OBSERVATION_FIELDS for r in rows)
    assert {r["threshold"] for r in rows} == {0.598}
    # Lineage 1 dies at v2: every row of it carries the death label.
    assert by[("1", v1)]["death_label"] == "Complete-Removal"
    assert by[("1", v2)]["state"] == "dead"
    # Lineage 2 is alive at the last version.
    assert {by[("2", v)]["death_label"] for v in (v1, v2, v3)} == {"None"}
    assert by[("2", v2)]["change_pattern"] == "inconsistent"
    assert (by[("2", v3)]["change_pattern"], by[("2", v3)]["evolution_pattern"]) == (
        "consistent",
        "addition",
    )
    assert by[("2", v1)]["selection"] == "2025-05-01..2025-05-30"
    assert by[("2", v3)]["selection"] == "2025-08-29..2025-09-27"


def test_extract_with_fake_omniccg(quarterly_repo, tmp_path, monkeypatch):
    request = _request(quarterly_repo, tmp_path / "run")
    stage = _stage(request, quarterly_repo, tmp_path / "stage")
    monkeypatch.setenv("FAKE_OMNICCG_STAGE", str(stage))
    extractor = OmniCCGExtractor(binary=str(FAKE), timeout_s=60)
    rows = extractor.extract(request)
    assert {r["genealogy_id"] for r in rows} == {"1", "2"}
    assert list(extractor.density.values()) == [10.0, 10.0, 6.5]
    assert [label for label, _ in extractor.analyzed] == [
        "2025-05-01..2025-05-30",
        "2025-06-30..2025-07-29",
        "2025-08-29..2025-09-27",
    ]
    assert list(extractor.pair_files) == [request.versions[0][:7]]
    assert extractor.provenance["meclonde_version"] == "0.9.1"
    assert "omniccg_commit" in extractor.provenance
    assert (tmp_path / "run" / "config.json").exists()


def test_extract_rejects_versions_other_than_the_replica(quarterly_repo, tmp_path, monkeypatch):
    request = _request(quarterly_repo, tmp_path / "run")
    stage = _stage(request, quarterly_repo, tmp_path / "stage")
    monkeypatch.setenv("FAKE_OMNICCG_STAGE", str(stage))
    shifted = replace(request, versions=request.versions[1:])
    with pytest.raises(ExtractionError, match="replica"):
        OmniCCGExtractor(binary=str(FAKE)).extract(shifted)


def test_extract_reports_omniccg_failure(quarterly_repo, tmp_path, monkeypatch):
    request = _request(quarterly_repo, tmp_path / "run")
    monkeypatch.setenv("FAKE_OMNICCG_FAIL", "1")
    with pytest.raises(ExtractionError, match="exit 3"):
        OmniCCGExtractor(binary=str(FAKE)).extract(request)


def test_meclonde_request_needs_every_days(quarterly_repo, tmp_path):
    request = replace(_request(quarterly_repo, tmp_path), every_days=None)
    with pytest.raises(ExtractionError, match="every_days"):
        OmniCCGExtractor(binary=str(FAKE)).extract(request)


def test_parse_githistory_window_labels():
    assert parse_githistory(FIX / "githistory.txt")[0] == ("2025-05-01..2025-05-30", "SHA1")


def test_nicad_request_keeps_002_fields(quarterly_repo, tmp_path):
    request = replace(
        _request(quarterly_repo, tmp_path),
        detector=replace(_request(quarterly_repo, tmp_path).detector, name="nicad"),
    )
    assert request.fields == OBSERVATION_FIELDS
