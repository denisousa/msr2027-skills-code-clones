"""The commits matched by the skill duplication terms, checked by Claude: true or false match?

Same method as the skill labeling (feature 003, `dupskills.agent_review`): one fresh,
tool-less `claude -p` session per commit, run from an empty folder, with a fixed prompt
template (`config/prompts/commit_labeling_v1.md`) that shows the matched terms and text and
the full message. Covers every keyword-matched commit of the full windows (the symmetric
windows are a subset). Needs the Claude Code CLI logged in; resumable: a commit with a valid
response is not sent again.

    uv run python message_agent.py            # label pending commits, then summarize
    uv run python message_agent.py --summary  # summarize only (no CLI calls)

Outputs in `results/`: `message_agent/raw/<id>.json` (CLI output), `message_agent/prompts/`,
`message_agent_labels.csv` (one row per matched commit) and `message_agent_summary.csv`.
"""

import argparse
import collections
import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import INTERIM, RESULTS, ROOT, message_window_of, read_jsonl, symmetric_k, write_rows

from dupskills.agent_review import parse_run, render_prompt, run_agent
from dupskills.heuristics import find_hits, load_terms, match_text

MODEL = "claude-opus-5-5"  # same as the skill labeling (config agent_labeling.model)
TEMPLATE = ROOT / "config" / "prompts" / "commit_labeling_v1.md"
TERMS = load_terms(ROOT / "config" / "heuristics" / "skill_terms_v1.yaml")
OUT = RESULTS / "message_agent"
ACTIONS = {"removes", "introduces", "other", "none"}


def commit_id(r: dict) -> str:
    repo = hashlib.sha1(r["repo_full_name"].encode()).hexdigest()[:8]
    return f"{r['sha'][:12]}-{repo}"


def matched_commits() -> list[dict]:
    rows = []
    for r in read_jsonl(INTERIM / "window_commit_messages.jsonl"):
        m = match_text(TERMS, {"message": r["message"]})
        if m.terms:
            hits = find_hits(TERMS, {"message": r["message"]})
            r |= {
                "id": commit_id(r),
                "terms": ";".join(m.terms),
                "strength": m.strength,
                "matched_text": "; ".join(h.text for h in hits),
            }
            rows.append(r)
    return rows


def parse_response(text: str) -> dict:
    """The JSON reply; raise ValueError when it is not a valid label."""
    reply = json.loads(text[text.find("{") : text.rfind("}") + 1])
    if reply.get("decision") not in ("true", "false"):
        raise ValueError(f"decision {reply.get('decision')!r}")
    if reply.get("action") not in ACTIONS or not isinstance(reply.get("main_purpose"), bool):
        raise ValueError("bad action or main_purpose")
    if not str(reply.get("comment", "")).strip():
        raise ValueError("empty comment")
    return reply


def label(r: dict, template: str, workdir: Path) -> str:
    prompt = render_prompt(template, r["terms"], r["matched_text"], r["message"])
    (OUT / "prompts" / f"{r['id']}.md").write_text(prompt)
    run = run_agent(prompt, MODEL, workdir)
    (OUT / "raw" / f"{r['id']}.json").write_text(run.stdout)
    if run.returncode != 0:
        return f"{r['id']}: exit {run.returncode}: {run.stderr.strip()[:200]}"
    try:
        parse_response(parse_run(run.stdout)["result_text"])
    except ValueError as error:
        return f"{r['id']}: invalid: {error}"
    return f"{r['id']}: ok"


def done(r: dict) -> dict | None:
    raw = OUT / "raw" / f"{r['id']}.json"
    if not raw.exists():
        return None
    try:
        run = parse_run(raw.read_text())
        return run | parse_response(run["result_text"])
    except ValueError:
        return None


def summarize(rows: list[dict], template_sha: str, cli: str) -> None:
    k = symmetric_k()
    labels, counts = [], collections.defaultdict(collections.Counter)
    for r in rows:
        reply = done(r)
        point = r["point_index"]
        sym = message_window_of(point, k[r["repo_full_name"]])
        labels.append(
            {
                "id": r["id"],
                "repo_full_name": r["repo_full_name"],
                "sha": r["sha"],
                "window": r["window"],
                "point_index": point,
                "in_symmetric_window": sym in ("before", "after"),
                "is_adoption": point == 0,
                "strength": r["strength"],
                "terms": r["terms"],
                "matched_text": r["matched_text"],
                "subject": r["message"].splitlines()[0],
                "decision": reply["decision"] if reply else "",
                "action": reply["action"] if reply else "",
                "main_purpose": reply["main_purpose"] if reply else "",
                "comment": " ".join(reply["comment"].split()) if reply else "",
                "cost_usd": reply["cost_usd"] if reply else "",
                "model": MODEL,
                "template_sha256": template_sha,
                "cli_version": cli,
            }
        )
        if not reply or point == 0:
            continue
        for cut, w in (("full", r["window"]), ("symmetric", sym)):
            if w is None:
                continue
            c = counts[(cut, r["repo_full_name"], w)]
            c["matched"] += 1
            if reply["decision"] == "true":
                c["true"] += 1
                c[f"true_{reply['action']}"] += 1
                c["true_main_purpose"] += reply["main_purpose"]
    commits = collections.Counter()
    for r in read_jsonl(INTERIM / "window_commit_messages.jsonl"):
        if r["point_index"] == 0:
            continue
        commits[("full", r["repo_full_name"], r["window"])] += 1
        w = message_window_of(r["point_index"], k[r["repo_full_name"]])
        if w:
            commits[("symmetric", r["repo_full_name"], w)] += 1
    summary = []
    for cut in ("full", "symmetric"):
        for repo in sorted(k):
            for w in ("before", "after"):
                c = counts[(cut, repo, w)]
                summary.append(
                    {
                        "cut": cut,
                        "repo_full_name": repo,
                        "window": w,
                        "commits_excl_adoption": commits[(cut, repo, w)],
                        "matched": c["matched"],
                        "true": c["true"],
                        "false": c["matched"] - c["true"],
                        "true_removes": c["true_removes"],
                        "true_introduces": c["true_introduces"],
                        "true_other": c["true_other"],
                        "true_main_purpose": c["true_main_purpose"],
                    }
                )
    print(write_rows(labels, "message_agent_labels.csv"))
    print(write_rows(summary, "message_agent_summary.csv"))
    missing = sum(1 for x in labels if not x["decision"])
    if missing:
        print(f"{missing} commits without a valid label: rerun to retry", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--summary", action="store_true", help="no CLI calls")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    template = TEMPLATE.read_text()
    template_sha = hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()
    rows = matched_commits()
    cli = ""
    if not args.summary:
        cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout
        cli = cli.strip()
        (OUT / "prompts").mkdir(parents=True, exist_ok=True)
        (OUT / "raw").mkdir(parents=True, exist_ok=True)
        todo = [r for r in rows if done(r) is None][: args.limit]
        print(f"matched={len(rows)} pending={len(todo)}", flush=True)
        with tempfile.TemporaryDirectory() as workdir, ThreadPoolExecutor(args.workers) as pool:
            for line in pool.map(lambda r: label(r, template, Path(workdir)), todo):
                print(line, flush=True)
        (OUT / "run.json").write_text(
            json.dumps({"model": MODEL, "template_sha256": template_sha, "cli_version": cli}) + "\n"
        )
    elif (OUT / "run.json").exists():
        cli = json.loads((OUT / "run.json").read_text())["cli_version"]
    summarize(rows, template_sha, cli)


if __name__ == "__main__":
    main()
