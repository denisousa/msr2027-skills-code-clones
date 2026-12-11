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


def test_agent_labeling_section():
    al = load_settings(EXAMPLE).agent_labeling
    assert al.model == "claude-opus-5-5" and al.budget_usd == 1800
    assert al.prompt_template.name == "skill_labeling_v1.md"


def test_agent_labeling_model_must_match_validation(monkeypatch):
    monkeypatch.setenv("DUPSKILLS_AGENT_LABELING__MODEL", "claude-haiku-5-5")
    with pytest.raises(ValidationError):
        load_settings(EXAMPLE)


def test_curation_section():
    curation = load_settings(EXAMPLE).curation
    assert curation.near_duplicate_threshold == 0.50
    assert curation.manual_exclusions == Path("config/curation/manual_exclusions.csv")


def test_curation_rejects_out_of_range_threshold(monkeypatch):
    monkeypatch.setenv("DUPSKILLS_CURATION__NEAR_DUPLICATE_THRESHOLD", "1.5")
    with pytest.raises(ValidationError):
        load_settings(EXAMPLE)


def test_before_after_section():
    ba = load_settings(EXAMPLE).before_after
    assert ba.cutoff.isoformat() == "2026-11-24T00:00:00+00:00"
    assert ba.interval_days == 30 and ba.top_n == 10 and ba.min_commits_per_window == 10
    assert ba.thresholds == [0.90]
    assert ba.detector.comparator == "ollama-cosine" and ba.detector.min_lines == 5
    assert ba.detector.ollama_model == "qwen3-embedding:8b-q4_K_M"
    assert ba.detector.threshold_source == "explicit"
    assert "Amazon Q" in ba.agent_trailers.names


def test_before_after_rejects_naive_cutoff(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        EXAMPLE.read_text().replace(
            'cutoff: "2026-11-24T00:00:00Z"', 'cutoff: "2026-11-24T00:00:00"'
        )
    )
    with pytest.raises(ValidationError):
        load_settings(config)


def test_before_after_rejects_duplicated_threshold(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        EXAMPLE.read_text().replace(
            "sensitivity_thresholds: []", "sensitivity_thresholds: [0.90, 0.75]"
        )
    )
    with pytest.raises(ValidationError):
        load_settings(config)


def test_before_after_rejects_out_of_range_threshold(monkeypatch):
    monkeypatch.setenv("DUPSKILLS_BEFORE_AFTER__MAIN_THRESHOLD", "0")
    with pytest.raises(ValidationError):
        load_settings(EXAMPLE)
