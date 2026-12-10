"""Clone genealogy extractors; moved to `dupskills.genealogy` (feature 004), kept for 002."""

from dupskills.experiments.primary_quarterly.genealogy.base import (
    OBSERVATION_FIELDS,
    DetectorConfig,
    GenealogyError,
    GenealogyExtractor,
    GenealogyRequest,
    get_extractor,
)
from dupskills.genealogy.omniccg import supported_language_codes

__all__ = [
    "OBSERVATION_FIELDS",
    "DetectorConfig",
    "GenealogyError",
    "GenealogyExtractor",
    "GenealogyRequest",
    "get_extractor",
    "supported_language_codes",
]
