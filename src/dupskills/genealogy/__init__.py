"""Clone genealogy extractors (stub and OmniCCG) behind one adapter contract."""

from dupskills.genealogy.base import (
    MECLONDE_OBSERVATION_FIELDS,
    OBSERVATION_FIELDS,
    DetectorConfig,
    GenealogyError,
    GenealogyExtractor,
    GenealogyRequest,
    get_extractor,
)
from dupskills.genealogy.omniccg import supported_language_codes

__all__ = [
    "MECLONDE_OBSERVATION_FIELDS",
    "OBSERVATION_FIELDS",
    "DetectorConfig",
    "GenealogyError",
    "GenealogyExtractor",
    "GenealogyRequest",
    "get_extractor",
    "supported_language_codes",
]
