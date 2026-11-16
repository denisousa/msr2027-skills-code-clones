"""Any genealogy extractor honors the adapter contract (001 + 002 genealogy-adapter-period.md)."""

import json
import os
import shutil
import subprocess
from collections import Counter
from datetime import UTC, datetime

import pytest

from dupskills.experiments.primary_quarterly.genealogy import (
    OBSERVATION_FIELDS,
    DetectorConfig,
    GenealogyRequest,
    get_extractor,
)
from dupskills.experiments.primary_quarterly.genealogy.base import (
    CHANGE_PATTERNS,
    EVOLUTION_PATTERNS,
    STATES,
)
from dupskills.experiments.primary_quarterly.quarters import (
    quarter_label,
    select_quarterly_versions,
)
from dupskills.schemas import DICTIONARY_DIR
from tests.stages import ROOT

START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 9, 30, 23, 59, 59, tzinfo=UTC)


OMNICCG_BIN = os.environ.get("DUPSKILLS_GENEALOGY__OMNICCG_BIN", "omniccg")


def _omniccg_ready() -> bool:
    binary = shutil.which(OMNICCG_BIN)
    if not binary or not os.environ.get("GITHUB_TOKEN"):
        return False
    help_text = subprocess.run([binary, "--help"], capture_output=True, text=True).stdout
    return "--period" in help_text


# OmniCCG resolves every commit author through the GitHub API, so it cannot run on the local
# fixture repository; it is validated on the real repositories by scripts 20-22 (task T050).
EXTRACTORS = [
    "stub",
    pytest.param(
        "omniccg",
        marks=pytest.mark.skip(
            reason="OmniCCG needs a repository published on GitHub (author lookup); "
            "validated on real repositories by script 20"
            if _omniccg_ready()
            else "OmniCCG with --period and GITHUB_TOKEN not available"
        ),
    ),
]


def _request(repo, tmp_path) -> GenealogyRequest:
    versions = select_quarterly_versions(repo, "HEAD", START, END, None, "fixture/quarterly")
    analyzed = versions[versions["status"] == "analyzed"].sort_values("seq")
    return GenealogyRequest(
        repo_path=repo.working_tree_dir,
        repo_full_name="fixture/quarterly",
        language="py",
        versions=tuple(analyzed["version_sha"]),
        detector=DetectorConfig(),
        work_dir=tmp_path / "work",
        selection="period",
        since=START.date(),
        until=END.date(),
        period="quarterly",
        git_url="https://github.com/fixture/quarterly",
    )


@pytest.mark.parametrize("name", EXTRACTORS)
def test_extractor_contract(name, quarterly_repo, tmp_path):
    request = _request(quarterly_repo, tmp_path)
    options = {"binary": OMNICCG_BIN, "timeout_s": 1800} if name == "omniccg" else {}
    extractor = get_extractor(name, **options)
    rows = extractor.extract(request)
    assert rows, "the fixture has a clone pair"

    schema = json.loads((ROOT / DICTIONARY_DIR / "genealogies_quarterly.schema.json").read_text())
    assert [f["name"] for f in schema["fields"]] == OBSERVATION_FIELDS
    for row in rows:
        assert list(row) == OBSERVATION_FIELDS
        assert row["change_pattern"] in CHANGE_PATTERNS
        assert row["evolution_pattern"] in EVOLUTION_PATTERNS
        assert row["state"] in STATES
        assert row["version_sha"] in request.versions
        assert row["quarter"] == quarter_label(datetime.fromisoformat(row["committed_at"]))
        assert row["n_fragments"] == len(row["fragments"])

    origins = Counter(r["genealogy_id"] for r in rows if r["change_pattern"] == "none")
    assert set(origins.values()) == {1}
    assert set(origins) == {r["genealogy_id"] for r in rows}

    assert extractor.extract(request) == rows  # deterministic
