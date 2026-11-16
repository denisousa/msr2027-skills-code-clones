"""Pipeline configuration: YAML file, overridable by DUPSKILLS_* environment variables."""

from pathlib import Path
from typing import Literal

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
    scan: Scan
    github_token: SecretStr | None = Field(default=None, validation_alias="GITHUB_TOKEN")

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
