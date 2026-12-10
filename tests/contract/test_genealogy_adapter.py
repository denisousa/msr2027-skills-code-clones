"""Genealogy adapter with MeClonDe and N-day sampling (004 genealogy-adapter-meclonde.md)."""

from dataclasses import replace
from datetime import UTC, datetime

from dupskills.genealogy import (
    MECLONDE_OBSERVATION_FIELDS,
    OBSERVATION_FIELDS,
    get_extractor,
)
from dupskills.genealogy.base import CHANGE_PATTERNS, EVOLUTION_PATTERNS, window_label
from tests.fixtures.genealogy import EVERY_DAYS, SINCE, UNTIL, meclonde_detector, meclonde_request

# OmniCCG's death taxonomy (taxonomy.py) plus "None" for lineages alive at the last version.
DEATH_LABELS = {
    "Complete-Removal",
    "Partial-Removal",
    "Death-Complete-Modification",
    "Death-Partial-Modification",
    "Complete-Removal-Modification",
    "Partial-Removal-Modification",
    "Unclassified",
    "None",
}


def test_request_accepts_sampling_fields(quarterly_repo, tmp_path):
    request = meclonde_request(quarterly_repo, tmp_path)
    assert (request.since, request.until, request.every_days) == (SINCE, UNTIL, EVERY_DAYS)
    assert request.fields == MECLONDE_OBSERVATION_FIELDS


def test_config_hash_covers_threshold():
    assert meclonde_detector(0.598).config_hash() != meclonde_detector(0.75).config_hash()
    assert meclonde_detector(0.598).config_hash() == meclonde_detector(0.598).config_hash()


def test_meclonde_fields_extend_the_002_fields():
    assert MECLONDE_OBSERVATION_FIELDS[: len(OBSERVATION_FIELDS)] == OBSERVATION_FIELDS
    assert MECLONDE_OBSERVATION_FIELDS[len(OBSERVATION_FIELDS) :] == ["death_label", "threshold"]


def test_window_label_is_anchored_at_since():
    when = datetime(2025, 5, 31, 1, tzinfo=UTC)
    assert window_label(when, SINCE, 30) == "2025-05-31..2025-06-29"
    assert (
        window_label(datetime(2025, 5, 30, 23, tzinfo=UTC), SINCE, 30) == "2025-05-01..2025-05-30"
    )


def test_stub_returns_meclonde_observations(quarterly_repo, tmp_path):
    request = meclonde_request(quarterly_repo, tmp_path)
    rows = get_extractor("stub").extract(request)
    assert rows
    for row in rows:
        assert list(row) == MECLONDE_OBSERVATION_FIELDS
        assert row["change_pattern"] in CHANGE_PATTERNS
        assert row["evolution_pattern"] in EVOLUTION_PATTERNS
        assert row["death_label"] in DEATH_LABELS
        assert row["threshold"] == 0.598
        committed = datetime.fromisoformat(row["committed_at"])
        assert row["selection"] == window_label(committed, SINCE, EVERY_DAYS)
        assert row["quarter"] == ""
        assert row["detector"] == "meclonde"
    dead = {r["lineage_id"] for r in rows if r["state"] == "dead"}
    assert dead, "the stub's default counts end at least one lineage"
    for row in rows:
        assert (row["death_label"] != "None") == (row["lineage_id"] in dead)


def test_stub_threshold_follows_the_request(quarterly_repo, tmp_path):
    request = meclonde_request(quarterly_repo, tmp_path)
    strict = replace(request, detector=meclonde_detector(0.75))
    assert {r["threshold"] for r in get_extractor("stub").extract(strict)} == {0.75}
    assert {r["detector_config_hash"] for r in get_extractor("stub").extract(strict)} == {
        meclonde_detector(0.75).config_hash()
    }
