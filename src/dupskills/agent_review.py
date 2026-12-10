"""Agent reviewer helpers: render one prompt per item and fill agent.csv from the responses.

Each item is labeled by a fresh agent session that reads only `agent_prompts/<item_id>.md`
and writes `agent_responses/<item_id>.json` ({"decision": ..., "comment": ...}).
"""

import argparse
import json
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from dupskills.io import write_atomic, write_csv
from dupskills.validation import DECISIONS

DEFAULT_DIR = Path("data/interim/validation/skills")
DEFAULT_TEMPLATE = Path("config/prompts/skill_labeling_v1.md")
# content/<item_id>.md starts with a provenance comment (repo, path, link) the agent must not see.
HEADER = re.compile(r"\A<!--.*?-->\n\n", re.DOTALL)
# Flags of every agent call after `-p --model <model>` (validation and feature 003 alike).
AGENT_ARGS = ["--tools", "", "--strict-mcp-config", "--no-session-persistence"]
AGENT_ARGS += ["--output-format", "json"]


@dataclass(frozen=True)
class AgentRun:
    returncode: int
    stdout: str
    stderr: str


def strip_provenance(text: str) -> str:
    return HEADER.sub("", text, 1)


def render_prompt(template_text: str, matched_terms: str, matched_text: str, content: str) -> str:
    return template_text.format(
        matched_terms=matched_terms, matched_text=matched_text, content=content
    )


def run_agent(prompt: str, model: str, workdir: Path, claude_bin: str = "claude") -> AgentRun:
    """One fresh, tool-less headless session; `workdir` should be empty (no project context)."""
    command = [claude_bin, "-p", "--model", model, *AGENT_ARGS]
    # New session: a Ctrl-C in the terminal stops the pipeline, not the calls in flight.
    run = subprocess.run(
        command, input=prompt, capture_output=True, text=True, cwd=workdir, start_new_session=True
    )
    return AgentRun(run.returncode, run.stdout, run.stderr)


def parse_run(stdout: str) -> dict:
    """Result text, cost, tokens, and duration from the CLI's JSON output."""
    data = json.loads(stdout)
    usage = data.get("usage") or {}
    return {
        "result_text": data.get("result", ""),
        "is_error": bool(data.get("is_error")),
        "cost_usd": float(data.get("total_cost_usd") or 0.0),
        "input_tokens": int(usage.get("input_tokens") or 0),
        "output_tokens": int(usage.get("output_tokens") or 0),
        "cache_creation_tokens": int(usage.get("cache_creation_input_tokens") or 0),
        "cache_read_tokens": int(usage.get("cache_read_input_tokens") or 0),
        "duration_ms": int(data.get("duration_ms") or 0),
    }


def render_prompts(out_dir: Path, template: Path) -> int:
    text = template.read_text()
    sheet = pd.read_csv(out_dir / "agent.csv", keep_default_na=False, dtype=str)
    for row in sheet.itertuples(index=False):
        content = strip_provenance((out_dir / "content" / f"{row.item_id}.md").read_text())
        prompt = render_prompt(text, row.matched_terms, row.matched_text, content)
        target = out_dir / "agent_prompts" / f"{row.item_id}.md"
        write_atomic(target, lambda p, prompt=prompt: p.write_text(prompt))
    return len(sheet)


def read_response(path: Path, kind: str = "skill") -> dict:
    """Parse one response; raise ValueError when it is not a valid decision."""
    raw = path.read_text().strip()
    response = json.loads(raw[raw.find("{") : raw.rfind("}") + 1])
    if response.get("decision") not in DECISIONS[kind]:
        raise ValueError(f"unknown decision {response.get('decision')!r}")
    if not str(response.get("comment", "")).strip():
        raise ValueError("empty comment")
    return {"decision": response["decision"], "comment": " ".join(response["comment"].split())}


def fill_sheet(out_dir: Path) -> dict[str, list[str]]:
    """Copy valid responses into blank rows of agent.csv; never overwrite a filled decision."""
    sheet_path = out_dir / "agent.csv"
    sheet = pd.read_csv(sheet_path, keep_default_na=False, dtype=str)
    status: dict[str, list[str]] = {"filled": [], "missing": [], "invalid": []}
    for i, item_id in enumerate(sheet["item_id"]):
        if sheet.at[i, "decision"]:
            continue
        path = out_dir / "agent_responses" / f"{item_id}.json"
        if not path.exists():
            status["missing"].append(item_id)
            continue
        try:
            response = read_response(path)
        except ValueError as error:  # json.JSONDecodeError is a ValueError
            status["invalid"].append(f"{item_id}: {error}")
            continue
        sheet.at[i, "decision"], sheet.at[i, "comment"] = response["decision"], response["comment"]
        status["filled"].append(item_id)
    write_csv(sheet, sheet_path)
    return status


def label_one(
    out_dir: Path, item_id: str, model: str, workdir: Path, claude_bin: str = "claude"
) -> str:
    """Label one item in a fresh, tool-less headless session; keep the raw CLI output."""
    prompt = (out_dir / "agent_prompts" / f"{item_id}.md").read_text()
    run = run_agent(prompt, model, workdir, claude_bin)
    raw = out_dir / "agent_raw" / f"{item_id}.json"
    write_atomic(raw, lambda p: p.write_text(run.stdout))
    if run.returncode != 0:
        return f"{item_id}: exit {run.returncode}: {run.stderr.strip()[:200]}"
    target = out_dir / "agent_responses" / f"{item_id}.json"
    result_text = parse_run(run.stdout)["result_text"]
    write_atomic(target, lambda p: p.write_text(result_text))
    try:
        read_response(target)
    except ValueError as error:
        target.unlink()
        return f"{item_id}: {error}"
    return f"{item_id}: ok"


def label_pending(out_dir: Path, model: str, workers: int) -> list[str]:
    """Label items without a response, from a temp dir so no project context loads."""
    sheet = pd.read_csv(out_dir / "agent.csv", keep_default_na=False, dtype=str)
    pending = [
        i for i in sheet["item_id"] if not (out_dir / "agent_responses" / f"{i}.json").exists()
    ]
    with tempfile.TemporaryDirectory() as workdir, ThreadPoolExecutor(workers) as pool:
        jobs = [pool.submit(label_one, out_dir, i, model, Path(workdir)) for i in pending]
        return [job.result() for job in jobs]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["render", "label", "fill"])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.command == "render":
        print(f"rendered {render_prompts(args.dir, args.template)} prompts")
    elif args.command == "label":
        for line in label_pending(args.dir.resolve(), args.model, args.workers):
            print(line, flush=True)
    else:
        status = fill_sheet(args.dir)
        print(json.dumps({k: len(v) for k, v in status.items()}))
        for line in status["invalid"]:
            print("invalid:", line)


if __name__ == "__main__":
    main()
