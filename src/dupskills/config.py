"""Pipeline configuration: YAML file, overridable by DUPSKILLS_* environment variables."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, SecretStr, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

DEFAULT_CONFIG = Path("config/config.yaml")


class Paths(BaseModel):
    data_dir: Path
    database: Path
    repos_dir: Path


class Analysis(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    window_days: int = Field(gt=0)


class Repositories(BaseModel):
    languages: dict[str, str]
    min_stars: int
    exclude_forks: bool
    min_merges_per_window: int
    max_size_mb: int
    clone_timeout_s: int


class Validation(BaseModel):
    seed: int
    max_population: int
    confidence: float = Field(gt=0, lt=1)
    margin: float = Field(gt=0, lt=1)
    agent_model: str


class Genealogy(BaseModel):
    extractor: str
    omniccg_bin: str
    detector: str
    timeout_s: int
    # Comma-separated clone-class counts per analyzed version, used only by the stub (tests).
    stub_counts: str | None = None


class PrimaryQuarterly(BaseModel):
    """Feature 002: quarterly genealogies of repositories holding a primary skill."""

    start: AwareDatetime
    end: AwareDatetime
    period: Literal["quarterly"]
    min_comparable_for_test: int = Field(ge=2)

    @model_validator(mode="after")
    def _ordered(self) -> "PrimaryQuarterly":
        if self.start >= self.end:
            raise ValueError("primary_quarterly.start must be before primary_quarterly.end")
        return self


class AgentLabeling(BaseModel):
    """Feature 003: agent-only labeling of the remaining candidates."""

    model: str
    prompt_template: Path
    labeling_version: str
    workers: int = Field(ge=1)
    batch_size: int = Field(ge=1)
    max_attempts: int = Field(ge=1)
    budget_usd: float = Field(gt=0)
    prior_cost_per_item_usd: float = Field(gt=0)
    claude_bin: str


class Curation(BaseModel):
    """Feature 005: curation of the primary skills."""

    near_duplicate_threshold: float = Field(default=0.50, gt=0, le=1)
    manual_exclusions: Path = Path("config/curation/manual_exclusions.csv")


class DetectorSettings(BaseModel):
    """MeClonDe settings shared by every threshold run (feature 004, research R4).

    Defaults (decision of 2026-12-11): methods, raw code, the `qwen3-embedding:8b-q4_K_M`
    embeddings served by Ollama, no review, and an explicit threshold. With
    `threshold_source: calibrated` the main threshold must be MeClonDe's calibrated value; it is
    not sent to OmniCCG, which then checks the model digest it was calibrated on.
    """

    unit: Literal["methods", "files"] = "methods"
    normalization: str = "raw"
    comparator: str = "ollama-cosine"
    min_lines: int = Field(default=5, gt=0)
    review: Literal["none"] = "none"
    ollama_model: str | None = "qwen3-embedding:8b-q4_K_M"
    threshold_source: Literal["calibrated", "explicit"] = "explicit"


class PrecisionSampleSettings(BaseModel):
    seed: int = 2026
    per_band: int = Field(default=10, gt=0)


class AgentTrailerSettings(BaseModel):
    names: list[str] = [
        "Claude",
        "Copilot",
        "Cursor",
        "Codex",
        "Devin",
        "Gemini",
        "Aider",
        "Windsurf",
        "Amazon Q",
    ]
    email_domains: list[str] = ["anthropic.com"]


class BeforeAfterSettings(BaseModel):
    """Feature 004: before/after genealogies of the top primary-skill projects."""

    cutoff: AwareDatetime = datetime(2026, 11, 24, tzinfo=UTC)
    interval_days: int = Field(default=30, gt=0)
    top_n: int = Field(default=10, gt=0)
    min_commits_per_window: int = Field(default=10, ge=0)
    # FR-007a (2026-12-11): commits in every 30-day interval of the before window. False
    # reproduces the selection of 2026-12-10, which kept scylladb/coodie.
    require_active_before_intervals: bool = True
    # Explicit high threshold for qwen3 on raw methods (decision of 2026-12-11, precision).
    main_threshold: float = Field(default=0.90, gt=0, le=1)
    sensitivity_thresholds: list[Annotated[float, Field(gt=0, le=1)]] = []
    detector: DetectorSettings = DetectorSettings()
    precision_sample: PrecisionSampleSettings = PrecisionSampleSettings()
    agent_trailers: AgentTrailerSettings = AgentTrailerSettings()
    its_min_versions_per_window: int = Field(default=4, ge=2)
    min_comparable_for_test: int = Field(default=5, ge=2)
    omniccg_bin: str = "omniccg"
    timeout_s: int = Field(default=21600, gt=0)
    # GitHub main language -> MeClonDe code (OmniCCG DETECTOR_LANGUAGES["meclonde"]).
    languages: dict[str, str] = {
        "C": "c",
        "C#": "cs",
        "Java": "java",
        "Python": "py",
        "JavaScript": "js",
        "TypeScript": "ts",
        "Rust": "rs",
    }
    clone_url_template: str = "https://github.com/{full_name}"  # `{full_name}`, `{slug}`
    # Researcher's corrections of a project's main language (FR-013); optional.
    language_overrides: Path = Path("config/before_after/language_overrides.csv")

    @model_validator(mode="after")
    def _distinct_thresholds(self) -> "BeforeAfterSettings":
        if self.main_threshold in self.sensitivity_thresholds:
            raise ValueError("before_after.main_threshold must not be a sensitivity threshold")
        if len(set(self.sensitivity_thresholds)) != len(self.sensitivity_thresholds):
            raise ValueError("before_after.sensitivity_thresholds must be distinct")
        return self

    @property
    def thresholds(self) -> list[float]:
        """Main threshold first, then the sensitivity thresholds."""
        return [self.main_threshold, *self.sensitivity_thresholds]


class Scan(BaseModel):
    batch_size: int = Field(gt=0)
    skill_heuristic: Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DUPSKILLS_", env_nested_delimiter="__", env_file=".env", extra="ignore"
    )

    paths: Paths
    analysis: Analysis
    repositories: Repositories
    validation: Validation
    genealogy: Genealogy
    primary_quarterly: PrimaryQuarterly
    agent_labeling: AgentLabeling
    scan: Scan
    curation: Curation = Curation()
    before_after: BeforeAfterSettings = BeforeAfterSettings()
    github_token: SecretStr | None = Field(default=None, validation_alias="GITHUB_TOKEN")

    @model_validator(mode="after")
    def _same_agent_model(self) -> "Settings":
        # Agent-only labels are comparable with the validation only under the same model.
        if self.agent_labeling.model != self.validation.agent_model:
            raise ValueError("agent_labeling.model must equal validation.agent_model")
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Precedence: explicit init > environment > .env > YAML file.
        return init_settings, env_settings, dotenv_settings, YamlConfigSettingsSource(settings_cls)


def load_settings(path: Path = DEFAULT_CONFIG) -> Settings:
    """Load settings from a YAML file plus environment overrides."""

    class _FileSettings(Settings):
        model_config = SettingsConfigDict(**{**Settings.model_config, "yaml_file": path})

    return _FileSettings()
