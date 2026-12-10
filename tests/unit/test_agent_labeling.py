import json

import pandas as pd
import pytest

from dupskills.agent_labeling import (
    CandidateIndex,
    build_prompt,
    check_prompt_parity,
    dry_run_estimate,
    item_id,
    label_item,
    ledger_row,
    load_or_create_manifest,
    pending,
    project,
    scope,
    would_exceed,
)
from dupskills.agent_review import render_prompt, strip_provenance
from dupskills.cli import StageError
from dupskills.heuristics import load_terms
from dupskills.skill_validation import reviewer_view
from tests.stages import ROOT

TEMPLATE = (ROOT / "config" / "prompts" / "skill_labeling_v1.md").read_text()
TERMS = load_terms(ROOT / "config" / "heuristics" / "skill_terms_v1.yaml")


def _record(sha, content, strength="strong"):
    """Candidate record as script 2 writes it (heuristic fields from the real term set)."""
    from dupskills.heuristics import find_hits

    hits = find_hits(TERMS, {"name": "n", "description": "d", "content": content})
    return {
        "content_sha": sha,
        "skill_id": f"o/r:{sha}/SKILL.md",
        "name": "n",
        "description": "d",
        "content": content,
        "matched_terms": [h.term for h in hits],
        "strength": strength,
        "heuristic_version": TERMS.version,
    }


@pytest.fixture
def candidates(tmp_path):
    records = [
        _record("a" * 40, "Avoid code duplication. STUB_PRIMARY"),
        _record("b" * 40, "Keep it DRY: extract shared helpers.", "weak"),
        _record("c" * 40, "Remove duplicated code before review."),
    ]
    path = tmp_path / "skill_candidates.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return path, records


# ------------------------------------------------------------------ scope and prompts (US1)


def test_index_and_scope(candidates):
    path, records = candidates
    index = CandidateIndex(path)
    assert len(index) == 3 and index.get(item_id("b" * 40))["strength"] == "weak"
    in_scope = scope(index, {item_id("a" * 40)})
    assert in_scope == [item_id("b" * 40), item_id("c" * 40)]


def test_scope_rejects_id_collision(tmp_path):
    path = tmp_path / "c.jsonl"
    rows = [_record("d" * 12 + "1" * 28, "dup code"), _record("d" * 12 + "2" * 28, "dup code")]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(StageError, match="collision"):
        scope(CandidateIndex(path), set())


def test_build_prompt_matches_validation_rendering(candidates):
    _, records = candidates
    view = reviewer_view(records[0], TERMS)
    expected = render_prompt(
        TEMPLATE, view["matched_terms"], view["matched_text"], records[0]["content"]
    )
    assert build_prompt(records[0], TERMS, TEMPLATE) == expected


def _validation_dir(tmp_path, records, tamper=False):
    out = tmp_path / "validation"
    (out / "content").mkdir(parents=True)
    rows = []
    for r in records:
        iid = item_id(r["content_sha"])
        view = reviewer_view(r, TERMS)
        (out / "content" / f"{iid}.md").write_text(
            f"<!-- {r['skill_id']} | x -->\n\n{r['content']}"
        )
        rows.append({"item_id": iid, **view, "decision": "secondary", "comment": "c"})
    if tamper:
        rows[0]["matched_text"] = "something else"
    pd.DataFrame(rows).to_csv(out / "agent.csv", index=False)
    return out


def test_prompt_parity(candidates, tmp_path):
    path, records = candidates
    index = CandidateIndex(path)
    ids = [item_id(r["content_sha"]) for r in records[:2]]
    check_prompt_parity(index, ids, TERMS, TEMPLATE, _validation_dir(tmp_path, records[:2]))
    bad = _validation_dir(tmp_path / "bad", records[:2], tamper=True)
    with pytest.raises(StageError, match=ids[0]):
        check_prompt_parity(index, ids, TERMS, TEMPLATE, bad)


def test_prompt_parity_also_checks_stored_prompts(candidates, tmp_path):
    path, records = candidates
    out = _validation_dir(tmp_path, records[:1])
    iid = item_id(records[0]["content_sha"])
    (out / "agent_prompts").mkdir()
    (out / "agent_prompts" / f"{iid}.md").write_text("different prompt")
    with pytest.raises(StageError, match="agent_prompts"):
        check_prompt_parity(CandidateIndex(path), [iid], TERMS, TEMPLATE, out)
    content = strip_provenance((out / "content" / f"{iid}.md").read_text())
    assert content == records[0]["content"]


def test_manifest_guard(tmp_path, fake_claude_bin):
    template = tmp_path / "t.md"
    template.write_text("v1 {matched_terms}{matched_text}{content}")
    path = tmp_path / "run_manifest.json"
    m = load_or_create_manifest(path, "claude-opus-5-5", template, "v1", fake_claude_bin, 10, 1800)
    assert m["cli_version"].startswith("0.0.0") and m["scope_size"] == 10
    assert set(m) == {
        "labeling_version",
        "model",
        "prompt_template",
        "template_sha256",
        "cli_version",
        "created_at",
        "scope_size",
        "budget_usd",
    }
    load_or_create_manifest(path, "claude-opus-5-5", template, "v1", fake_claude_bin, 10, 1800)
    with pytest.raises(StageError, match="model"):
        load_or_create_manifest(path, "other", template, "v1", fake_claude_bin, 10, 1800)
    template.write_text("v2 {matched_terms}{matched_text}{content}")
    with pytest.raises(StageError, match="template"):
        load_or_create_manifest(path, "claude-opus-5-5", template, "v1", fake_claude_bin, 10, 1800)


# ------------------------------------------------------------------ label one item (US1)


def _label(tmp_path, fake_claude_bin, prompt="x STUB_PRIMARY", **kw):
    return label_item(
        "skill-1",
        prompt,
        "claude-opus-5-5",
        fake_claude_bin,
        tmp_path / "al",
        tmp_path,
        1,
        sleep=lambda s: None,
        **kw,
    )


def test_label_item_ok(tmp_path, fake_claude_bin):
    rec = _label(tmp_path, fake_claude_bin)
    assert rec["status"] == "ok" and rec["cost_usd"] == 0.05 and rec["output_tokens"] == 20
    assert (
        json.loads((tmp_path / "al" / "responses" / "skill-1.json").read_text())["decision"]
        == "primary"
    )
    assert (tmp_path / "al" / "raw" / "skill-1.json").exists()
    assert len(rec["prompt_sha256"]) == 64


def test_label_item_invalid_and_failed(tmp_path, fake_claude_bin, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_MODE", "invalid")
    rec = _label(tmp_path, fake_claude_bin)
    assert rec["status"] == "invalid" and "maybe" in rec["reason"]
    assert not (tmp_path / "al" / "responses" / "skill-1.json").exists()
    monkeypatch.setenv("FAKE_CLAUDE_MODE", "fail")
    rec = _label(tmp_path, fake_claude_bin)
    assert rec["status"] == "failed" and "stub failure" in rec["reason"]


def test_label_item_backs_off_on_rate_limit(tmp_path, fake_claude_bin, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_MODE", "ratelimit_once")
    waits = []
    rec = label_item(
        "skill-1",
        "p",
        "claude-opus-5-5",
        fake_claude_bin,
        tmp_path / "al",
        tmp_path,
        1,
        sleep=waits.append,
    )
    assert rec["status"] == "ok" and waits == [2]


def test_pending(tmp_path):
    al = tmp_path / "al"
    (al / "responses").mkdir(parents=True)
    (al / "responses" / "a.json").write_text(json.dumps({"decision": "primary", "comment": "x"}))
    (al / "responses" / "b.json").write_text("not json")
    attempts = pd.DataFrame({"item_id": ["c", "c", "c", "d"], "status": ["failed"] * 4})
    assert pending(["a", "b", "c", "d", "e"], al, attempts, max_attempts=3) == ["b", "d", "e"]


# ------------------------------------------------------------------ cost and budget (US2)


def test_project_and_budget():
    assert project([], prior=0.05, n_pending=10) == pytest.approx(0.5)
    assert project([0.1, 0.3], prior=0.05, n_pending=10) == pytest.approx(0.4 + 10 * 0.2)
    assert not would_exceed(cumulative=1.0, mean=0.1, batch_size=5, budget=1.5)
    assert would_exceed(cumulative=1.0, mean=0.2, batch_size=5, budget=1.5)


def test_ledger_row_columns():
    row = ledger_row(
        "r", 1, "s", "f", [{"status": "ok", "cost_usd": 0.1}], 0.1, 5, 7, 0.1, 1.0, 1800, ""
    )
    assert list(row) == [
        "run_id",
        "batch",
        "started_at",
        "finished_at",
        "items_sent",
        "ok",
        "invalid",
        "failed",
        "batch_cost_usd",
        "cumulative_cost_usd",
        "done_total",
        "pending_total",
        "mean_cost_per_item",
        "projected_total_usd",
        "budget_usd",
        "stop_reason",
    ]
    assert (row["ok"], row["items_sent"], row["batch_cost_usd"]) == (1, 1, 0.1)


def test_dry_run_estimate_fits_cost_on_length():
    runs = pd.DataFrame({"chars": [1000 * i for i in range(1, 13)]})
    runs["cost_usd"] = 0.01 + runs["chars"] * 1e-5
    est = dry_run_estimate([2000, 4000], runs, prior=0.05)
    assert est == pytest.approx(0.01 * 2 + 6000 * 1e-5)
    assert dry_run_estimate([2000, 4000], runs.head(5), prior=0.05) == pytest.approx(0.1)


def test_build_prompt_normalizes_newlines_like_the_validation(candidates, tmp_path):
    """content/<id>.md was read back in text mode, so CRLF reached the agent as LF."""
    path, records = candidates
    crlf = _record("e" * 40, "Avoid code duplication.\r\nKeep it DRY.\r\n")
    path.write_text("".join(json.dumps(r) + "\n" for r in [*records, crlf]))
    out = _validation_dir(tmp_path, [crlf])
    iid = item_id(crlf["content_sha"])
    (out / "content" / f"{iid}.md").write_bytes(f"<!-- x -->\n\n{crlf['content']}".encode())
    check_prompt_parity(CandidateIndex(path), [iid], TERMS, TEMPLATE, out)
    assert "\r" not in build_prompt(crlf, TERMS, TEMPLATE)


def test_usage_limit_pauses_without_backoff_or_attempt(tmp_path, fake_claude_bin, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_MODE", "usage_limit")
    waits = []
    rec = label_item(
        "skill-1",
        "p",
        "claude-opus-5-5",
        fake_claude_bin,
        tmp_path / "al",
        tmp_path,
        1,
        sleep=waits.append,
    )
    assert rec["status"] == "usage_limit" and waits == []
    attempts = pd.DataFrame(
        {
            "item_id": ["x"] * 3,
            "status": ["failed", "usage_limit", "failed"],
            "reason": ["exit 1: You've hit your 5-hour limit", "x", "exit 1: boom"],
        }
    )
    (tmp_path / "al" / "responses").mkdir(parents=True, exist_ok=True)
    assert pending(["x"], tmp_path / "al", attempts, max_attempts=2) == ["x"]
