"""Atomic outputs, provenance sidecars, unit checkpoints, and failure logs."""

import csv
import hashlib
import json
import os
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from dupskills import __version__

HASH_LIMIT_BYTES = 1 << 30  # inputs above 1 GiB (e.g., the 44 GB database) use size + mtime
FAILURES_FILE = "failures.csv"


def write_atomic(path: Path, write: Callable[[Path], None]) -> None:
    """Write through a temporary file and rename, so readers never see partial outputs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        write(tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_csv(df: pd.DataFrame, path: Path) -> None:
    write_atomic(path, lambda tmp: df.to_csv(tmp, index=False))


def write_json(obj: Any, path: Path) -> None:
    text = json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n"
    write_atomic(path, lambda tmp: tmp.write_text(text, encoding="utf-8"))


def write_jsonl(records: Iterable[Mapping[str, Any]], path: Path) -> None:
    def write(tmp: Path) -> None:
        with open(tmp, "w", encoding="utf-8") as fh:
            for record in records:
                fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    write_atomic(path, write)


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def fingerprint(path: Path) -> dict[str, Any]:
    """Identify an input file: SHA-256 for normal files, size + mtime for very large ones."""
    stat = path.stat()
    info: dict[str, Any] = {"path": str(path), "size": stat.st_size}
    if stat.st_size > HASH_LIMIT_BYTES:
        info["mtime"] = datetime.fromtimestamp(stat.st_mtime, UTC).isoformat()
        return info
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    info["sha256"] = digest.hexdigest()
    return info


def write_provenance(
    output: Path,
    *,
    stage: str,
    params: Mapping[str, Any],
    inputs: Iterable[Path],
    started_at: str,
    counts: Mapping[str, Any],
) -> None:
    """Write `<output>.meta.json` describing how the output was produced."""
    meta = {
        "output": str(output),
        "stage": stage,
        "package_version": __version__,
        "params": dict(params),
        "inputs": [fingerprint(Path(p)) for p in inputs],
        "started_at": started_at,
        "finished_at": now_iso(),
        "counts": dict(counts),
    }
    write_json(meta, output.with_name(output.name + ".meta.json"))


def is_done(path: Path) -> bool:
    return path.exists()


def log_failure(stage_dir: Path, unit: str, reason: str) -> None:
    """Append a failed unit to `<stage_dir>/failures.csv`."""
    stage_dir.mkdir(parents=True, exist_ok=True)
    path = stage_dir / FAILURES_FILE
    is_new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if is_new:
            writer.writerow(["unit", "reason", "failed_at"])
        writer.writerow([unit, reason, now_iso()])


def concat_csv(parts: Iterable[Path], path: Path) -> None:
    """Concatenate CSV files with identical headers, streaming, into one atomic output."""

    def write(tmp: Path) -> None:
        with open(tmp, "w", encoding="utf-8", newline="") as out:
            header_written = False
            for part in parts:
                with open(part, encoding="utf-8", newline="") as fh:
                    header = fh.readline()
                    if not header_written:
                        out.write(header)
                        header_written = True
                    for line in fh:
                        out.write(line)

    write_atomic(path, write)


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
