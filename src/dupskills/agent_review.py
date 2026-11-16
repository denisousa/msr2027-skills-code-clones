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
from pathlib import Path

import pandas as pd

from dupskills.io import write_atomic, write_csv
from dupskills.validation import DECISIONS

DEFAULT_DIR = Path("data/interim/validation/skills")
DEFAULT_TEMPLATE = Path("config/prompts/skill_labeling_v1.md")
# content/<item_id>.md starts with a provenance comment (repo, path, link) the agent must not see.
HEADER = re.compile(r"\A<!--.*?-->\n\n", re.DOTALL)


def render_prompts(out_dir: Path, template: Path) -> int:
    text = template.read_text()
    sheet = pd.read_csv(out_dir / "agent.csv", keep_default_na=False, dtype=str)
    for row in sheet.itertuples(index=False):
        content = HEADER.sub("", (out_dir / "content" / f"{row.item_id}.md").read_text(), 1)
        prompt = text.format(
            matched_terms=row.matched_terms, matched_text=row.matched_text, content=content
        )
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


def label_one(out_dir: Path, item_id: str, model: str, workdir: Path) -> str:
    """Label one item in a fresh, tool-less headless session; keep the raw CLI output."""
    prompt = (out_dir / "agent_prompts" / f"{item_id}.md").read_text()
    command = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config"]
    command += ["--no-session-persistence", "--output-format", "json"]
    run = subprocess.run(command, input=prompt, capture_output=True, text=True, cwd=workdir)
    raw = out_dir / "agent_raw" / f"{item_id}.json"
    write_atomic(raw, lambda p: p.write_text(run.stdout))
    if run.returncode != 0:
        return f"{item_id}: exit {run.returncode}: {run.stderr.strip()[:200]}"
    result = json.loads(run.stdout)
    target = out_dir / "agent_responses" / f"{item_id}.json"
    write_atomic(target, lambda p: p.write_text(result["result"]))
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
