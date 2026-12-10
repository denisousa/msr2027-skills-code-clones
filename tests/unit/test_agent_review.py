import json

import pandas as pd

from dupskills.agent_review import fill_sheet, render_prompts
from dupskills.validation import build_sheets


def make(tmp_path):
    items = pd.DataFrame(
        {"item_id": ["a", "b", "c"], "link": "http://x", "matched_terms": "dry_acronym"}
    )
    items["matched_text"] = "DRY"
    build_sheets(items, "skill", tmp_path)
    for item_id in items["item_id"]:
        (tmp_path / "content").mkdir(exist_ok=True)
        (tmp_path / "content" / f"{item_id}.md").write_text(
            f"<!-- owner/repo:{item_id}/SKILL.md | http://x -->\n\nKeep it DRY {{x}}."
        )


def test_render_hides_provenance_and_fills_placeholders(tmp_path):
    make(tmp_path)
    template = tmp_path / "t.md"
    template.write_text('terms={matched_terms} text={matched_text} {{"j": 1}}\n{content}')
    assert render_prompts(tmp_path, template) == 3
    prompt = (tmp_path / "agent_prompts" / "a.md").read_text()
    assert prompt == 'terms=dry_acronym text=DRY {"j": 1}\nKeep it DRY {x}.'


def test_fill_copies_valid_responses_only(tmp_path):
    make(tmp_path)
    responses = tmp_path / "agent_responses"
    responses.mkdir()
    (responses / "a.json").write_text(
        '```json\n{"decision": "secondary", "comment": "Says\\n keep it DRY."}\n```'
    )
    (responses / "b.json").write_text(json.dumps({"decision": "maybe", "comment": "x"}))
    status = fill_sheet(tmp_path)
    assert status["filled"] == ["a"] and status["missing"] == ["c"]
    assert status["invalid"][0].startswith("b:")
    sheet = pd.read_csv(tmp_path / "agent.csv", keep_default_na=False).set_index("item_id")
    assert sheet.loc["a", "decision"] == "secondary"
    assert sheet.loc["a", "comment"] == "Says keep it DRY."

    (responses / "a.json").write_text(json.dumps({"decision": "primary", "comment": "y"}))
    fill_sheet(tmp_path)
    sheet = pd.read_csv(tmp_path / "agent.csv", keep_default_na=False).set_index("item_id")
    assert sheet.loc["a", "decision"] == "secondary"


# --------------------------------------------------------------------------- shared helpers

from dupskills.agent_review import (  # noqa: E402
    AGENT_ARGS,
    parse_run,
    render_prompt,
    run_agent,
    strip_provenance,
)


def test_strip_provenance_only_leading_header():
    text = "<!-- a:b | http://x -->\n\nBody <!-- keep -->\n\nend"
    assert strip_provenance(text) == "Body <!-- keep -->\n\nend"
    assert strip_provenance("no header") == "no header"


def test_render_prompt():
    out = render_prompt("t={matched_terms} x={matched_text}\n{content}", "dry", "DRY", "c {y}")
    assert out == "t=dry x=DRY\nc {y}"


def test_run_agent_and_parse(fake_claude_bin, tmp_path):
    run = run_agent("hello STUB_PRIMARY", "claude-opus-5-5", tmp_path, fake_claude_bin)
    assert run.returncode == 0
    parsed = parse_run(run.stdout)
    assert json.loads(parsed["result_text"])["decision"] == "primary"
    assert parsed["cost_usd"] == 0.05 and parsed["output_tokens"] == 20
    assert parsed["cache_read_tokens"] == 100 and parsed["duration_ms"] == 10
    assert AGENT_ARGS == [
        "--tools",
        "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--output-format",
        "json",
    ]
