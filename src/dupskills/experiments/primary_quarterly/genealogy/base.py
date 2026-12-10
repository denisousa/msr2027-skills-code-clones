"""Moved to `dupskills.genealogy.base` (feature 004, research R2); kept for 002.

002's requests label every observation with its calendar quarter, so `GenealogyRequest` here
defaults `period_label` to the quarter label.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from dupskills.experiments.primary_quarterly.quarters import quarter_label
from dupskills.genealogy.base import (
    CHANGE_PATTERNS,
    EVOLUTION_PATTERNS,
    OBSERVATION_FIELDS,
    STATES,
    DetectorConfig,
    GenealogyError,
    GenealogyExtractor,
    get_extractor,
    observation,
    time_fields,
)
from dupskills.genealogy.base import GenealogyRequest as _GenealogyRequest

__all__ = [
    "CHANGE_PATTERNS",
    "EVOLUTION_PATTERNS",
    "OBSERVATION_FIELDS",
    "STATES",
    "DetectorConfig",
    "GenealogyError",
    "GenealogyExtractor",
    "GenealogyRequest",
    "get_extractor",
    "observation",
    "quarter_label",
    "time_fields",
]


@dataclass(frozen=True)
class GenealogyRequest(_GenealogyRequest):
    period_label: Callable[[datetime], str] | None = quarter_label
