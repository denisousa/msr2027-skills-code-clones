"""Stage 6: agent-only labeling of the candidates outside the validated sample (feature 003).

Same conditions as the validation's agent reviewer (model, prompt template, fresh tool-less
session per item). Resumable: an item is done once `responses/<item_id>.json` holds a valid
decision; every call is logged in `attempts.csv`; a ledger row is appended per batch; the run
stops before a batch that would exceed the budget.
"""

import argparse
import hashlib
import json
import signal
import tempfile
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from dupskills.agent_review import (
    parse_run,
    read_response,
    render_prompt,
    run_agent,
    strip_provenance,
)
from dupskills.cli import StageContext, StageError
from dupskills.heuristics import TermSet, load_terms
from dupskills.io import now_iso, write_atomic, write_csv, write_json, write_provenance
from dupskills.skill_validation import reviewer_view

ATTEMPT_COLUMNS = [
    "item_id",
    "attempt",
    "status",
    "reason",
    "cost_usd",
    "input_tokens",
    "output_tokens",
    "cache_creation_tokens",
    "cache_read_tokens",
    "duration_ms",
    "prompt_sha256",
    "finished_at",
]
LABEL_COLUMNS = [
    "item_id",
    "content_sha",
    "stratum",
    "status",
    "agent_label",
    "comment",
    "attempts",
    "last_reason",
    "model",
    "template_sha256",
    "prompt_sha256",
    "input_tokens",
    "output_tokens",
    "cache_creation_tokens",
    "cache_read_tokens",
    "cost_usd",
    "duration_ms",
    "labeled_at",
]
LEDGER_COLUMNS = [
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
TOKEN_COLUMNS = ["input_tokens", "output_tokens", "cache_creation_tokens", "cache_read_tokens"]
RATE_LIMIT_MARKERS = ("rate limit", "rate_limit", "429", "overloaded")
# Subscription quota exhausted: retrying is pointless until it resets, so the run pauses.
USAGE_LIMIT_MARKERS = ("usage_limit_reached", "hit your 5-hour limit", "hit your weekly limit")
BACKOFF_BASE_S, BACKOFF_WAITS = 2, 5
MIN_RUNS_FOR_FIT = 10


def item_id(content_sha: str) -> str:
    return f"skill-{content_sha[:12]}"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class CandidateIndex:
    """Byte offsets of `skill_candidates.jsonl` records, so contents are read on demand."""

    def __init__(self, path: Path):
        self.path = path
        self.offsets: dict[str, int] = {}
        self.meta: dict[str, dict] = {}
        self.collisions: list[str] = []
        with open(path, "rb") as fh:
            offset = 0
            for line in fh:
                if line.strip():
                    record = json.loads(line)
                    iid = item_id(record["content_sha"])
                    if iid in self.offsets:
                        self.collisions.append(iid)
                    self.offsets[iid] = offset
                    self.meta[iid] = {
                        "content_sha": record["content_sha"],
                        "skill_id": record["skill_id"],
                        "stratum": record["strength"],
                        "chars": len(record["content"]),
                    }
                offset += len(line)

    def __len__(self) -> int:
        return len(self.offsets)

    def get(self, iid: str) -> dict:
        with open(self.path, "rb") as fh:
            fh.seek(self.offsets[iid])
            return json.loads(fh.readline())


def scope(index: CandidateIndex, validated: set[str]) -> list[str]:
    """In-scope item ids (candidates minus the validated sample), sorted (FR-001)."""
    if index.collisions:
        raise StageError(f"item_id collision on 12-char prefixes: {index.collisions[:3]}")
    return sorted(set(index.offsets) - validated)


def universal_newlines(text: str) -> str:
    """Newlines as Python's text-mode reading yields them (CRLF and CR become LF).

    The validation's prompts were built from `content/<id>.md` read back in text mode, so the
    agent saw normalized newlines; the same normalization keeps prompts identical (research R1).
    """
    return text.replace("\r\n", "\n").replace("\r", "\n")


def build_prompt(record: dict, terms: TermSet, template_text: str) -> str:
    view = reviewer_view(record, terms)
    content = universal_newlines(record["content"])
    return render_prompt(template_text, view["matched_terms"], view["matched_text"], content)


def check_prompt_parity(
    index: CandidateIndex,
    validated_ids: Iterable[str],
    terms: TermSet,
    template_text: str,
    validation_dir: Path,
) -> int:
    """Prompts built here equal the validation's for every validated item (research R1)."""
    sheet = pd.read_csv(validation_dir / "agent.csv", keep_default_na=False, dtype=str)
    views = sheet.set_index("item_id")
    checked = 0
    for iid in sorted(validated_ids):
        built = build_prompt(index.get(iid), terms, template_text)
        content = strip_provenance((validation_dir / "content" / f"{iid}.md").read_text())
        row = views.loc[iid]
        reference = render_prompt(template_text, row["matched_terms"], row["matched_text"], content)
        if built != reference:
            raise StageError(f"prompt differs from the validation's for {iid}")
        stored = validation_dir / "agent_prompts" / f"{iid}.md"
        if stored.exists() and stored.read_text() != built:
            raise StageError(f"prompt differs from agent_prompts/{iid}.md")
        checked += 1
    return checked


def cli_version(claude_bin: str) -> str:
    import subprocess

    out = subprocess.run([claude_bin, "--version"], capture_output=True, text=True, timeout=60)
    return out.stdout.strip()


def load_or_create_manifest(
    path: Path,
    model: str,
    template: Path,
    labeling_version: str,
    claude_bin: str,
    scope_size: int,
    budget_usd: float,
) -> dict:
    """Create the run manifest once; refuse a different model or template later (FR-004)."""
    template_sha = hashlib.sha256(template.read_bytes()).hexdigest()
    if path.exists():
        manifest = json.loads(path.read_text())
        if manifest["model"] != model:
            raise StageError(f"model {model} differs from the manifest's {manifest['model']}")
        if manifest["template_sha256"] != template_sha:
            raise StageError("prompt template changed since the run started (use --new-version)")
        if manifest["labeling_version"] != labeling_version:
            raise StageError("labeling_version differs from the manifest (use --new-version)")
        return manifest
    manifest = {
        "labeling_version": labeling_version,
        "model": model,
        "prompt_template": str(template),
        "template_sha256": template_sha,
        "cli_version": cli_version(claude_bin),
        "created_at": now_iso(),
        "scope_size": scope_size,
        "budget_usd": budget_usd,
    }
    write_json(manifest, path)
    return manifest


def is_done(al_dir: Path, iid: str) -> bool:
    path = al_dir / "responses" / f"{iid}.json"
    if not path.exists():
        return False
    try:
        read_response(path)
    except ValueError:
        return False
    return True


def pending(ids: list[str], al_dir: Path, attempts: pd.DataFrame, max_attempts: int) -> list[str]:
    """Items without a valid response and with fewer than `max_attempts` unsuccessful calls.

    Calls refused by the subscription's usage limit do not count as attempts.
    """
    tries = counted_attempts(attempts)
    return [i for i in ids if not is_done(al_dir, i) and tries.get(i, 0) < max_attempts]


def counted_attempts(attempts: pd.DataFrame) -> pd.Series:
    """Failed or invalid calls per item, excluding usage-limit refusals."""
    if attempts.empty:
        return pd.Series(dtype=int)
    counted = attempts[attempts["status"].isin(["failed", "invalid"])]
    if counted.empty:
        return pd.Series(dtype=int)
    return counted[~refusals(counted)].groupby("item_id").size()


def refusals(attempts: pd.DataFrame) -> pd.Series:
    """Rows refused by the subscription's usage limit (by status or, for older rows, reason)."""
    reason = attempts["reason"] if "reason" in attempts else pd.Series("", index=attempts.index)
    by_reason = reason.astype(str).map(is_usage_limit).astype(bool)
    return by_reason | (attempts["status"] == "usage_limit")


def is_usage_limit(*texts: str) -> bool:
    text = " ".join(texts).lower()
    return any(marker in text for marker in USAGE_LIMIT_MARKERS)


def _is_rate_limited(*texts: str) -> bool:
    text = " ".join(texts).lower()
    return any(marker in text for marker in RATE_LIMIT_MARKERS)


def label_item(
    iid: str,
    prompt: str,
    model: str,
    claude_bin: str,
    al_dir: Path,
    workdir: Path,
    attempt: int,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """One attempt for one item (with backoff on rate limits); returns the attempt record."""
    record = {c: 0 for c in ATTEMPT_COLUMNS} | {
        "item_id": iid,
        "attempt": attempt,
        "reason": "",
        "cost_usd": 0.0,
        "prompt_sha256": sha256_text(prompt),
    }
    for wait in range(BACKOFF_WAITS + 1):
        run = run_agent(prompt, model, workdir, claude_bin)
        if run.returncode == 0 or is_usage_limit(run.stderr, run.stdout):
            break
        if not _is_rate_limited(run.stderr, run.stdout):
            break
        if wait < BACKOFF_WAITS:
            sleep(BACKOFF_BASE_S * 2**wait)
    write_atomic(al_dir / "raw" / f"{iid}.json", lambda p: p.write_text(run.stdout))
    record["finished_at"] = now_iso()
    try:
        parsed = parse_run(run.stdout) if run.stdout.strip() else None
    except (json.JSONDecodeError, ValueError):
        parsed = None
    if parsed:
        record |= {k: parsed[k] for k in ("cost_usd", *TOKEN_COLUMNS, "duration_ms")}
    if run.returncode != 0 or parsed is None or parsed["is_error"]:
        detail = run.stderr.strip() or (parsed or {}).get("result_text", "") or run.stdout
        limited = is_usage_limit(run.stderr, run.stdout)
        record |= {
            "status": "usage_limit" if limited else "failed",
            "reason": " ".join(f"exit {run.returncode}: {detail}".split())[:300],
        }
        return record
    target = al_dir / "responses" / f"{iid}.json"
    tmp = al_dir / "responses" / f".{iid}.candidate"
    write_atomic(tmp, lambda p: p.write_text(parsed["result_text"]))
    try:
        read_response(tmp)
    except ValueError as error:
        tmp.unlink()
        record |= {"status": "invalid", "reason": f"invalid: {error}"[:300]}
        return record
    tmp.replace(target)
    record["status"] = "ok"
    return record


# ------------------------------------------------------------------ cost and budget (US2)


def project(done_costs: list[float], prior: float, n_pending: int) -> float:
    """Cost so far plus the pending items at the running mean (prior before any call)."""
    mean = float(np.mean(done_costs)) if done_costs else prior
    return float(sum(done_costs)) + n_pending * mean


def would_exceed(cumulative: float, mean: float, batch_size: int, budget: float) -> bool:
    return cumulative + batch_size * mean > budget


def ledger_row(
    run_id: str,
    batch: int,
    started_at: str,
    finished_at: str,
    records: list[dict],
    cumulative: float,
    done_total: int,
    pending_total: int,
    mean: float,
    projected: float,
    budget: float,
    stop_reason: str,
) -> dict:
    status = pd.Series([r["status"] for r in records], dtype=str)
    return {
        "run_id": run_id,
        "batch": batch,
        "started_at": started_at,
        "finished_at": finished_at,
        "items_sent": len(records),
        "ok": int((status == "ok").sum()),
        "invalid": int((status == "invalid").sum()),
        "failed": int((status == "failed").sum()),
        "batch_cost_usd": round(sum(r["cost_usd"] for r in records), 6),
        "cumulative_cost_usd": round(cumulative, 6),
        "done_total": done_total,
        "pending_total": pending_total,
        "mean_cost_per_item": round(mean, 6),
        "projected_total_usd": round(projected, 2),
        "budget_usd": budget,
        "stop_reason": stop_reason,
    }


def dry_run_estimate(pending_chars: list[int], runs: pd.DataFrame, prior: float) -> float:
    """Projected cost of the pending items: least-squares cost ~ a + b·chars over past runs."""
    if len(runs) < MIN_RUNS_FOR_FIT:
        return prior * len(pending_chars)
    b, a = np.polyfit(runs["chars"].astype(float), runs["cost_usd"].astype(float), 1)
    return float(sum(max(a + b * c, 0.0) for c in pending_chars))


def validation_runs(validation_dir: Path, index: CandidateIndex) -> pd.DataFrame:
    """Cost and content length of the validation's agent calls (prior for the dry run)."""
    rows = []
    for raw in sorted((validation_dir / "agent_raw").glob("*.json")):
        try:
            cost = parse_run(raw.read_text())["cost_usd"]
        except (json.JSONDecodeError, ValueError, KeyError):
            continue
        if raw.stem in index.meta:
            rows.append({"chars": index.meta[raw.stem]["chars"], "cost_usd": cost})
    return pd.DataFrame(rows, columns=["chars", "cost_usd"])


# ------------------------------------------------------------------ outputs


def read_attempts(al_dir: Path) -> pd.DataFrame:
    path = al_dir / "attempts.csv"
    if not path.exists():
        return pd.DataFrame(columns=ATTEMPT_COLUMNS)
    return pd.read_csv(path, keep_default_na=False)


def append_rows(path: Path, rows: list[dict], columns: list[str]) -> None:
    if not rows:
        return
    pd.DataFrame(rows, columns=columns).to_csv(
        path, mode="a", header=not path.exists(), index=False
    )


def build_labels(
    ids: list[str], index: CandidateIndex, al_dir: Path, manifest: dict
) -> pd.DataFrame:
    """One row per in-scope item (data-model "Agent Label")."""
    attempts = read_attempts(al_dir)
    grouped = {k: g for k, g in attempts.groupby("item_id")} if not attempts.empty else {}
    rows = []
    for iid in ids:
        group = grouped.get(iid)
        row = {
            "item_id": iid,
            "content_sha": index.meta[iid]["content_sha"],
            "stratum": index.meta[iid]["stratum"],
            "status": "pending",
            "agent_label": "",
            "comment": "",
            "attempts": 0,
            "last_reason": "",
            "model": manifest["model"],
            "template_sha256": manifest["template_sha256"],
            "prompt_sha256": "",
            **dict.fromkeys(TOKEN_COLUMNS, 0),
            "cost_usd": 0.0,
            "duration_ms": 0,
            "labeled_at": "",
        }
        if group is not None:
            last = group.iloc[-1]
            row |= {
                "attempts": int(counted_attempts(group).sum())
                + int((group["status"] == "ok").sum()),
                # a usage-limit refusal leaves the item pending (it is retried, not counted)
                "status": "pending" if is_usage_limit(str(last["reason"])) else last["status"],
                "last_reason": last["reason"],
                "prompt_sha256": last["prompt_sha256"],
                "duration_ms": int(last["duration_ms"]),
                "cost_usd": round(float(pd.to_numeric(group["cost_usd"]).sum()), 6),
                **{c: int(pd.to_numeric(group[c]).sum()) for c in TOKEN_COLUMNS},
            }
            ok = group[group["status"] == "ok"]
            if not ok.empty:
                row["labeled_at"] = ok.iloc[-1]["finished_at"]
        if is_done(al_dir, iid):
            response = read_response(al_dir / "responses" / f"{iid}.json")
            row |= {
                "status": "ok",
                "agent_label": response["decision"],
                "comment": response["comment"],
            }
        rows.append(row)
    return pd.DataFrame(rows, columns=LABEL_COLUMNS)


# ------------------------------------------------------------------ stage


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dry-run", action="store_true", help="estimate cost; call no agent")
    parser.add_argument("--limit", type=int, default=None, help="label at most N pending items")
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--new-version", action="store_true", help="archive al/ and start anew")


def run(ctx: StageContext) -> None:
    cfg, args = ctx.settings.agent_labeling, ctx.args
    interim = ctx.layer("interim")
    validation_dir = interim / "validation" / "skills"
    candidates_path = interim / "skill_candidates.jsonl"
    items_path = validation_dir / "items.csv"
    for path in (candidates_path, items_path, validation_dir / "agent.csv", cfg.prompt_template):
        if not path.exists():
            raise StageError(f"{path} missing: run feature 001 stages 1-3 first")
    al_dir = interim / "agent_labels"
    if args.new_version and al_dir.exists():
        archive = al_dir / "archive" / f"{cfg.labeling_version}-{now_iso().replace(':', '')}"
        archive.mkdir(parents=True)
        for entry in al_dir.iterdir():
            if entry.name != "archive":
                entry.rename(archive / entry.name)
    al_dir.mkdir(parents=True, exist_ok=True)

    index = CandidateIndex(candidates_path)
    validated = set(pd.read_csv(items_path, keep_default_na=False)["item_id"])
    ids = scope(index, validated)
    terms = load_terms(ctx.settings.scan.skill_heuristic)
    template_text = cfg.prompt_template.read_text()
    checked = check_prompt_parity(
        index, validated & set(index.offsets), terms, template_text, validation_dir
    )
    ctx.log.info(
        "scope=%d validated=%d prompt parity OK for %d items", len(ids), len(validated), checked
    )
    longest = sorted(ids, key=lambda i: -index.meta[i]["chars"])[:10]
    ctx.log.info("longest items (chars): %s", [(i, index.meta[i]["chars"]) for i in longest])

    attempts = read_attempts(al_dir)
    todo = pending(ids, al_dir, attempts, cfg.max_attempts)
    done_total = sum(is_done(al_dir, i) for i in ids)
    billed = attempts[~refusals(attempts)] if not attempts.empty else attempts
    spent = [float(c) for c in pd.to_numeric(billed["cost_usd"])] if not billed.empty else []
    cumulative = sum(spent)

    if args.dry_run:
        projected = cumulative + dry_run_estimate(
            [index.meta[i]["chars"] for i in todo],
            validation_runs(validation_dir, index),
            cfg.prior_cost_per_item_usd,
        )
        ctx.log.info(
            "dry run: scope=%d done=%d pending=%d spent=%.2f projected_total_usd=%.2f budget=%.0f",
            len(ids),
            done_total,
            len(todo),
            cumulative,
            projected,
            cfg.budget_usd,
        )
        return

    manifest = load_or_create_manifest(
        al_dir / "run_manifest.json",
        cfg.model,
        cfg.prompt_template,
        cfg.labeling_version,
        cfg.claude_bin,
        len(ids),
        cfg.budget_usd,
    )
    if args.limit is not None:
        todo = todo[: args.limit]
    workers, batch_size = args.workers or cfg.workers, args.batch_size or cfg.batch_size
    tries = counted_attempts(attempts)
    run_id, stop_reason, logged_stop = now_iso(), "completed", False
    interrupted, limited = threading.Event(), threading.Event()
    previous = signal.signal(signal.SIGINT, lambda *_: interrupted.set())
    ctx.counts["skipped"] = done_total

    def one(iid: str, workdir: Path) -> dict | None:
        if interrupted.is_set() or limited.is_set():  # not started yet: leave it pending
            return None
        prompt = build_prompt(index.get(iid), terms, template_text)
        attempt = int(tries.get(iid, 0)) + 1
        return label_item(iid, prompt, cfg.model, cfg.claude_bin, al_dir, workdir, attempt)

    def log_batch(batch_no: int, started: str, records: list[dict], reason: str) -> None:
        remaining = len(ids) - done_total
        mean = float(np.mean(spent)) if spent else cfg.prior_cost_per_item_usd
        row = ledger_row(
            run_id,
            batch_no,
            started,
            now_iso(),
            records,
            cumulative,
            done_total,
            remaining,
            mean,
            cumulative + remaining * mean,
            cfg.budget_usd,
            reason,
        )
        append_rows(al_dir / "ledger.csv", [row], LEDGER_COLUMNS)
        ctx.log.info(
            "batch %d: ok=%d invalid=%d failed=%d cost=%.2f cumulative=%.2f done=%d pending=%d "
            "projected=%.2f %s",
            batch_no,
            row["ok"],
            row["invalid"],
            row["failed"],
            row["batch_cost_usd"],
            cumulative,
            done_total,
            remaining,
            row["projected_total_usd"],
            reason,
        )

    batch_no = 0
    try:
        with tempfile.TemporaryDirectory() as workdir, ThreadPoolExecutor(workers) as pool:
            for start in range(0, len(todo), batch_size):
                batch = todo[start : start + batch_size]
                mean = float(np.mean(spent)) if spent else cfg.prior_cost_per_item_usd
                if interrupted.is_set():
                    stop_reason = "interrupted"
                    break
                if would_exceed(cumulative, mean, len(batch), cfg.budget_usd):
                    stop_reason = "budget"
                    break
                batch_no, started = batch_no + 1, now_iso()
                futures = [pool.submit(one, iid, Path(workdir)) for iid in batch]
                records = [r for f in as_completed(futures) if (r := f.result()) is not None]
                records.sort(key=lambda r: r["item_id"])
                append_rows(al_dir / "attempts.csv", records, ATTEMPT_COLUMNS)
                for r in records:
                    if (
                        r["status"] != "usage_limit"
                    ):  # refused calls cost 0; keep them out of the mean
                        spent.append(float(r["cost_usd"]))
                    if r["status"] == "usage_limit":
                        limited.set()
                    else:
                        ctx.counts["processed" if r["status"] == "ok" else "failed"] += 1
                cumulative = sum(spent)
                done_total += sum(r["status"] == "ok" for r in records)
                if limited.is_set():
                    stop_reason = "usage_limit"
                if interrupted.is_set():
                    stop_reason = "interrupted"
                stopping = interrupted.is_set() or limited.is_set()
                final = stopping or start + batch_size >= len(todo)
                log_batch(batch_no, started, records, stop_reason if final else "")
                logged_stop = final
                if stopping:
                    break
        if not logged_stop:
            log_batch(batch_no + 1, now_iso(), [], stop_reason)
    finally:
        signal.signal(signal.SIGINT, previous)

    labels = build_labels(ids, index, al_dir, manifest)
    write_csv(labels, al_dir / "labels.csv")
    write_provenance(
        al_dir / "labels.csv",
        stage=ctx.name,
        params={
            "model": cfg.model,
            "labeling_version": cfg.labeling_version,
            "template_sha256": manifest["template_sha256"],
            "budget_usd": cfg.budget_usd,
            "stop_reason": stop_reason,
        },
        inputs=[candidates_path, items_path, cfg.prompt_template],
        started_at=ctx.started_at,
        counts=ctx.counts,
    )
    ctx.log.info(
        "stop_reason=%s cumulative_cost_usd=%.2f labels=%s",
        stop_reason,
        cumulative,
        labels["status"].value_counts().to_dict(),
    )
    if stop_reason != "completed":
        ctx.counts["stopped"] += 1
