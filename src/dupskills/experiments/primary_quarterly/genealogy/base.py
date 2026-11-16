"""Genealogy adapter contract (001 genealogy-adapter.md + 002 genealogy-adapter-period.md).

OmniCCG is referenced only by the `omniccg` module of this package; every stage talks to
this module.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal, Protocol

from dupskills.experiments.primary_quarterly.quarters import quarter_label
from dupskills.timeutil import to_iso

OBSERVATION_FIELDS = [
    "repo_full_name",
    "genealogy_id",
    "lineage_id",
    "clone_class_id",
    "version_sha",
    "quarter",
    "committed_at",
    "committed_date",
    "committed_time",
    "timezone",
    "committed_at_source",
    "commit_author",
    "change_pattern",
    "evolution_pattern",
    "state",
    "fragments",
    "n_fragments",
    "birth_type",
    "death_type",
    "selection",
    "language",
    "detector",
    "detector_config_hash",
    "extractor",
]

CHANGE_PATTERNS = {"none", "same", "consistent", "inconsistent"}
EVOLUTION_PATTERNS = {"none", "same", "addition", "subtraction"}
STATES = {"born", "alive", "dead"}


@dataclass(frozen=True)
class DetectorConfig:
    name: str = "nicad"
    version: str = ""
    granularity: str = "functions"
    omniccg_version: str = ""

    def config_hash(self) -> str:
        blob = json.dumps(asdict(self), sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()[:12]


@dataclass(frozen=True)
class GenealogyRequest:
    repo_path: Path
    repo_full_name: str
    language: str
    versions: tuple[str, ...]  # expected SHAs, oldest first (pipeline replica, research Q6)
    detector: DetectorConfig
    work_dir: Path
    selection: Literal["merge", "period"] = "period"
    since: date | None = None
    until: date | None = None
    period: Literal["quarterly"] | None = None
    git_url: str = ""
    stub_counts: tuple[int, ...] | None = None  # used only by the stub (tests)


class GenealogyError(Exception):
    def __init__(self, repo: str, sha: str, reason: str):
        super().__init__(f"{repo}@{sha or '-'}: {reason}")
        self.repo, self.sha, self.reason = repo, sha, reason


class GenealogyExtractor(Protocol):
    name: str

    def extract(self, request: GenealogyRequest) -> list[dict]: ...


def time_fields(committed: datetime) -> dict[str, str]:
    """`committed_at` plus the date, time, and timezone columns derived from it."""
    iso = to_iso(committed)
    return {
        "committed_at": iso,
        "committed_date": committed.date().isoformat(),
        "committed_time": committed.strftime("%H:%M:%S"),
        "timezone": iso[19:] or "+00:00",
        "quarter": quarter_label(committed),
    }


def observation(**values) -> dict:
    """Build one observation with every field of OBSERVATION_FIELDS, in order."""
    missing = set(OBSERVATION_FIELDS) - set(values)
    if missing:
        raise ValueError(f"observation missing fields: {sorted(missing)}")
    return {k: values[k] for k in OBSERVATION_FIELDS}


def get_extractor(name: str, **options) -> GenealogyExtractor:
    if name == "stub":
        from dupskills.experiments.primary_quarterly.genealogy.stub import StubExtractor

        return StubExtractor()
    if name == "omniccg":
        from dupskills.experiments.primary_quarterly.genealogy.omniccg import OmniCCGExtractor

        return OmniCCGExtractor(**options)
    raise ValueError(f"unknown genealogy extractor: {name!r} (choose stub or omniccg)")
