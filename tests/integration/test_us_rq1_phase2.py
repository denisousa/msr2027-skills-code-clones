"""Feature 003 end-to-end on fixture data with a stub Claude CLI (scripts 5-7)."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pytest

from tests.fixtures.conftest_agent import FAKE_CLAUDE
from tests.stages import ROOT, run_script, script_path


def _fill(path, decisions):
    sheet = pd.read_csv(path, keep_default_na=False)
    sheet["decision"], sheet["comment"] = decisions, "c"
    sheet.to_csv(path, index=False)


@pytest.fixture
def phase1(gitskills_db, tmp_path):
    """Feature 001 stages 1-4 with a 2-item validated sample out of 4 candidates."""
    data = tmp_path / "data"
    for name, *args in [
        ("1_extract_population",),
        ("2_apply_skill_heuristic",),
        ("3_build_skill_validation", "--max-population", "1", "--sample-size", "2", "--seed", "3"),
    ]:
        result = run_script(name, gitskills_db, data, *args)
        assert result.returncode == 0, result.stderr
    out = data / "interim" / "validation" / "skills"
    _fill(out / "human.csv", ["primary", "secondary"])
    _fill(out / "agent.csv", ["primary", "not_relevant"])
    assert run_script("4_consolidate_skill_validation", gitskills_db, data).returncode == 0
    os.chmod(FAKE_CLAUDE, 0o755)
    env = {
        "DUPSKILLS_AGENT_LABELING__CLAUDE_BIN": str(FAKE_CLAUDE),
        "FAKE_CLAUDE_STATE": str(tmp_path / "fake-state"),
    }
    return data, env


def _al(data):
    return data / "interim" / "agent_labels"


def _calls(tmp_path):
    log = tmp_path / "fake-state" / "calls.log"
    return log.read_text().splitlines() if log.exists() else []


def test_label_resume(phase1, gitskills_db, tmp_path):
    data, env = phase1
    first = run_script("6_label_remaining_candidates", gitskills_db, data, **env)
    assert first.returncode == 0, first.stderr
    labels = pd.read_csv(_al(data) / "labels.csv", keep_default_na=False)
    assert len(labels) == 2 and set(labels["status"]) == {"ok"}
    assert (labels["cost_usd"] > 0).all() and (labels["prompt_sha256"].str.len() == 64).all()
    manifest = json.loads((_al(data) / "run_manifest.json").read_text())
    assert manifest["model"] == "claude-opus-5-5" and manifest["scope_size"] == 2
    attempts_before = (_al(data) / "attempts.csv").read_text()

    second = run_script("6_label_remaining_candidates", gitskills_db, data, **env)
    assert second.returncode == 0, second.stderr
    assert "skipped=2" in second.stderr
    assert (_al(data) / "attempts.csv").read_text() == attempts_before
    assert len(_calls(tmp_path)) == 2


def test_budget_stop_and_dry_run(phase1, gitskills_db, tmp_path):
    data, env = phase1
    env = env | {
        "FAKE_CLAUDE_COST": "0.5",
        "DUPSKILLS_AGENT_LABELING__BUDGET_USD": "0.7",
        "DUPSKILLS_AGENT_LABELING__BATCH_SIZE": "1",
    }
    dry = run_script("6_label_remaining_candidates", gitskills_db, data, "--dry-run", **env)
    assert dry.returncode == 0 and "projected_total_usd" in dry.stderr
    assert _calls(tmp_path) == []

    result = run_script("6_label_remaining_candidates", gitskills_db, data, **env)
    assert result.returncode == 2, result.stderr
    ledger = pd.read_csv(_al(data) / "ledger.csv", keep_default_na=False)
    assert ledger["stop_reason"].iloc[-1] == "budget"
    attempts = pd.read_csv(_al(data) / "attempts.csv")
    assert len(attempts) == 1
    assert ledger["cumulative_cost_usd"].iloc[-1] == pytest.approx(attempts["cost_usd"].sum())


def test_interrupt_and_resume(phase1, gitskills_db, tmp_path):
    data, env = phase1
    environ = {
        **os.environ,
        "DUPSKILLS_PATHS__DATABASE": str(gitskills_db),
        "DUPSKILLS_PATHS__DATA_DIR": str(data),
        "DUPSKILLS_AGENT_LABELING__BATCH_SIZE": "1",
        "DUPSKILLS_AGENT_LABELING__WORKERS": "1",
        "FAKE_CLAUDE_SLEEP": "1.5",
        **env,
    }
    command = [
        sys.executable,
        str(script_path("6_label_remaining_candidates")),
        "--config",
        str(ROOT / "config" / "config.example.yaml"),
    ]
    proc = subprocess.Popen(command, cwd=ROOT, env=environ, stderr=subprocess.PIPE, text=True)
    deadline = time.time() + 30
    while not _calls(tmp_path) and time.time() < deadline:
        time.sleep(0.1)
    proc.send_signal(signal.SIGINT)
    _, stderr = proc.communicate(timeout=60)
    assert proc.returncode == 2, stderr
    ledger = pd.read_csv(_al(data) / "ledger.csv", keep_default_na=False)
    assert ledger["stop_reason"].iloc[-1] == "interrupted"
    for response in (_al(data) / "responses").glob("*.json"):
        json.loads(response.read_text())
    labels = pd.read_csv(_al(data) / "labels.csv", keep_default_na=False)
    assert (labels["status"] == "ok").sum() == 1 and (labels["status"] == "pending").sum() == 1

    resume = run_script(
        "6_label_remaining_candidates", gitskills_db, data, **(env | {"FAKE_CLAUDE_SLEEP": "0"})
    )
    assert resume.returncode == 0, resume.stderr
    labels = pd.read_csv(_al(data) / "labels.csv", keep_default_na=False)
    assert set(labels["status"]) == {"ok"}
    assert len(_calls(tmp_path)) == 2


def test_final_dataset(phase1, gitskills_db, tmp_path):
    from dupskills.schemas import DICTIONARY_DIR, validate_dataset

    data, env = phase1
    for name in ("5_estimate_agent_error", "6_label_remaining_candidates", "7_build_rq1_labels"):
        result = run_script(name, gitskills_db, data, **env)
        assert result.returncode == 0, f"{name}: {result.stderr}"
    processed = data / "processed"
    labels = pd.read_csv(processed / "rq1_labels.csv", keep_default_na=False)
    candidates = (data / "interim" / "skill_candidates.jsonl").read_text().splitlines()
    assert len(labels) == len(candidates) == labels["content_sha"].nunique()
    items = pd.read_csv(data / "interim" / "validation" / "skills" / "items.csv")
    validated = labels[labels["origin"] == "validated"]
    assert set(validated["item_id"]) == set(items["item_id"])
    assert set(labels["origin"]) == {"validated", "agent_only"}
    ranking = pd.read_csv(processed / "primary_ranking.csv", keep_default_na=False)
    primary = labels[labels["final_label"] == "primary"]
    assert sorted(ranking["content_sha"]) == sorted(primary["content_sha"])
    folder = processed / "primary"
    assert sorted(p.stem for p in folder.glob("*.md")) == sorted(ranking["item_id"])
    assert all(
        Path(p).name in {f.name for f in folder.glob("*.md")} for p in ranking["content_path"]
    )

    schemas = ROOT / DICTIONARY_DIR
    for dataset, path in [
        ("agent_error_items", processed / "agent_error_items.csv"),
        ("agent_labels", _al(data) / "labels.csv"),
        ("agent_attempts", _al(data) / "attempts.csv"),
        ("agent_ledger", _al(data) / "ledger.csv"),
        ("rq1_labels", processed / "rq1_labels.csv"),
        ("rq1_counts", processed / "rq1_counts.csv"),
        ("primary_ranking", processed / "primary_ranking.csv"),
    ]:
        assert validate_dataset(path, schemas / f"{dataset}.schema.json") == [], dataset

    before = {
        n: (processed / n).read_bytes()
        for n in ("rq1_labels.csv", "rq1_counts.csv", "primary_ranking.csv")
    }
    assert run_script("7_build_rq1_labels", gitskills_db, data, **env).returncode == 0
    assert {n: (processed / n).read_bytes() for n in before} == before


def test_usage_limit_stops_run_and_resumes(phase1, gitskills_db, tmp_path):
    data, env = phase1
    limited = env | {"FAKE_CLAUDE_MODE": "usage_limit", "DUPSKILLS_AGENT_LABELING__BATCH_SIZE": "1"}
    result = run_script("6_label_remaining_candidates", gitskills_db, data, **limited)
    assert result.returncode == 2, result.stderr
    ledger = pd.read_csv(_al(data) / "ledger.csv", keep_default_na=False)
    assert ledger["stop_reason"].iloc[-1] == "usage_limit"
    assert len(_calls(tmp_path)) == 1  # stopped after the first refusal
    labels = pd.read_csv(_al(data) / "labels.csv", keep_default_na=False)
    assert set(labels["status"]) == {"pending"}

    resumed = run_script("6_label_remaining_candidates", gitskills_db, data, **env)
    assert resumed.returncode == 0, resumed.stderr
    labels = pd.read_csv(_al(data) / "labels.csv", keep_default_na=False)
    assert set(labels["status"]) == {"ok"} and (labels["attempts"] == 1).all()
