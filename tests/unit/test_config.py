from pathlib import Path

import pytest
from pydantic import ValidationError

from dupskills.config import load_settings

EXAMPLE = Path(__file__).parents[2] / "config" / "config.example.yaml"


def test_loads_example_config():
    settings = load_settings(EXAMPLE)
    assert settings.analysis.window_days == 90
    assert settings.analysis.end.utcoffset() is not None
    assert settings.repositories.languages["Python"] == "py"
    assert settings.repositories.min_stars == 100


def test_env_override(monkeypatch):
    monkeypatch.setenv("DUPSKILLS_ANALYSIS__WINDOW_DAYS", "30")
    assert load_settings(EXAMPLE).analysis.window_days == 30


def test_github_token_from_dotenv(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("GITHUB_TOKEN=secret-value\n")
    token = load_settings(EXAMPLE).github_token
    assert token is not None and token.get_secret_value() == "secret-value"


def test_rejects_naive_analysis_end(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        EXAMPLE.read_text().replace('"2026-10-29T23:59:59Z"', '"2026-10-29T23:59:59"')
    )
    with pytest.raises(ValidationError):
        load_settings(config)


def test_primary_quarterly_section():
    pq = load_settings(EXAMPLE).primary_quarterly
    assert pq.start.isoformat() == "2025-01-01T00:00:00+00:00"
    assert pq.end.isoformat() == "2026-09-30T23:59:59+00:00"
    assert pq.period == "quarterly" and pq.min_comparable_for_test == 5


def test_primary_quarterly_rejects_reversed_bounds(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        EXAMPLE.read_text().replace('end: "2026-09-30T23:59:59Z"', 'end: "2024-09-30T23:59:59Z"')
    )
    with pytest.raises(ValidationError):
        load_settings(config)
