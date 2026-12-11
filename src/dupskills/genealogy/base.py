"""Genealogy adapter contract (001 genealogy-adapter.md, 002 genealogy-adapter-period.md and
004 genealogy-adapter-meclonde.md).

OmniCCG is referenced only by the `omniccg` module of this package; every stage talks to
this module.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal, Protocol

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

# MeClonDe runs (004) add the lineage's death label and the detector threshold; `selection`
# then holds OmniCCG's window label (start..end) instead of the selection mode.
MECLONDE_OBSERVATION_FIELDS = [*OBSERVATION_FIELDS, "death_label", "threshold"]

CHANGE_PATTERNS = {"none", "same", "consistent", "inconsistent"}
EVOLUTION_PATTERNS = {"none", "same", "addition", "subtraction"}
STATES = {"born", "alive", "dead"}


@dataclass(frozen=True)
class DetectorConfig:
    name: str = "nicad"
    version: str = ""
    granularity: str = "functions"
    omniccg_version: str = ""
    # MeClonDe settings (004); None for the NiCad runs of 002.
    unit: str | None = None
    normalization: str | None = None
    comparator: str | None = None
    threshold: float | None = None
    min_lines: int | None = None
    review: str | None = None
    # Embedding comparator (`ollama-cosine`): the Ollama model, and whether `threshold` is
    # MeClonDe's calibrated value (left out of OmniCCG's config, so OmniCCG checks the model
    # digest and the record must report the same threshold) or an explicit one.
    ollama_model: str | None = None
    threshold_source: Literal["calibrated", "explicit"] | None = None

    def config_hash(self) -> str:
        # Unset fields are left out, so 002's hashes do not change with the MeClonDe fields.
        fields = {k: v for k, v in asdict(self).items() if v is not None}
        blob = json.dumps(fields, sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()[:12]

    def meclonde_section(self) -> dict:
        """The `meclonde` section of OmniCCG's config (MeClonDe settings that are set)."""
        keys = ("unit", "normalization", "comparator", "threshold", "min_lines", "review",
                "ollama_model")  # fmt: skip
        section = {k: getattr(self, k) for k in keys if getattr(self, k) is not None}
        if self.threshold_source == "calibrated":
            section.pop("threshold", None)
        return section


@dataclass(frozen=True)
class GenealogyRequest:
    repo_path: Path
    repo_full_name: str
    language: str
    versions: tuple[str, ...]  # expected SHAs, oldest first (pipeline replica, research Q6)
    detector: DetectorConfig
    work_dir: Path
    # "commits" (004, amended 2026-12-10): OmniCCG analyzes exactly `versions` (--commits).
    selection: Literal["merge", "period", "every_days", "commits"] = "period"
    since: date | None = None
    until: date | None = None
    period: Literal["quarterly"] | None = None
    every_days: int | None = None  # 004: OmniCCG --every-days, windows anchored at `since`
    git_url: str = ""
    stub_counts: tuple[int, ...] | None = None  # used only by the stub (tests)
    # Fills the `quarter` field of each observation (002 passes its quarter label).
    period_label: Callable[[datetime], str] | None = None

    @property
    def is_meclonde(self) -> bool:
        return self.detector.name == "meclonde"

    @property
    def fields(self) -> list[str]:
        return MECLONDE_OBSERVATION_FIELDS if self.is_meclonde else OBSERVATION_FIELDS


class GenealogyError(Exception):
    def __init__(self, repo: str, sha: str, reason: str):
        super().__init__(f"{repo}@{sha or '-'}: {reason}")
        self.repo, self.sha, self.reason = repo, sha, reason


# Name used by the 004 contracts; the same exception as 002's.
ExtractionError = GenealogyError


class GenealogyExtractor(Protocol):
    name: str

    def extract(self, request: GenealogyRequest) -> list[dict]: ...


def time_fields(
    committed: datetime, period_label: Callable[[datetime], str] | None = None
) -> dict[str, str]:
    """`committed_at` plus the date, time, timezone and period columns derived from it."""
    iso = to_iso(committed)
    return {
        "committed_at": iso,
        "committed_date": committed.date().isoformat(),
        "committed_time": committed.strftime("%H:%M:%S"),
        "timezone": iso[19:] or "+00:00",
        "quarter": period_label(committed) if period_label else "",
    }


def window_label(when: datetime, anchor: date, days: int) -> str:
    """OmniCCG's `--every-days` label: the `days`-long UTC window holding `when`, from `anchor`."""
    index = (when.astimezone(UTC).date() - anchor).days // days
    start = anchor + timedelta(days=index * days)
    return f"{start.isoformat()}..{(start + timedelta(days=days - 1)).isoformat()}"


def selection_value(request: GenealogyRequest, committed: datetime) -> str:
    """`selection` of an observation: the window label with --every-days, else the mode."""
    if request.every_days and request.since:
        return window_label(committed, request.since, request.every_days)
    return request.selection


def observation(fields: list[str] = OBSERVATION_FIELDS, **values) -> dict:
    """Build one observation with every field of `fields`, in order."""
    missing = set(fields) - set(values)
    if missing:
        raise ValueError(f"observation missing fields: {sorted(missing)}")
    return {k: values[k] for k in fields}


def get_extractor(name: str, **options) -> GenealogyExtractor:
    if name == "stub":
        from dupskills.genealogy.stub import StubExtractor

        return StubExtractor()
    if name == "omniccg":
        from dupskills.genealogy.omniccg import OmniCCGExtractor

        return OmniCCGExtractor(**options)
    raise ValueError(f"unknown genealogy extractor: {name!r} (choose stub or omniccg)")
