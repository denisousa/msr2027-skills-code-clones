"""Clone genealogy extractors (stub and OmniCCG) behind one adapter contract."""

from dupskills.experiments.primary_quarterly.genealogy.base import (
    OBSERVATION_FIELDS,
    DetectorConfig,
    GenealogyError,
    GenealogyExtractor,
    GenealogyRequest,
    get_extractor,
)
from dupskills.experiments.primary_quarterly.genealogy.omniccg import supported_language_codes

__all__ = [
    "OBSERVATION_FIELDS",
    "DetectorConfig",
    "GenealogyError",
    "GenealogyExtractor",
    "GenealogyRequest",
    "get_extractor",
    "supported_language_codes",
]
