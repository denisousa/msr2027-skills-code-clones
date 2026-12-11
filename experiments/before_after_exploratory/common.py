"""Shared helpers: symmetric windows of k commits before and after adoption."""

import collections
import csv
import json
import lzma
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed" / "before_after"
INTERIM = ROOT / "data" / "interim" / "before_after"
RESULTS = Path(__file__).resolve().parent / "results"
WINDOWS = {"before": "antes", "after": "depois"}


def read_jsonl(path: Path) -> Iterator[dict]:
    """Rows of a JSON Lines file, or of its committed `.xz` copy when the file is missing."""
    packed = path.with_name(path.name + ".xz")
    if not path.exists() and not packed.exists():
        raise FileNotFoundError(f"{path} (nor {packed.name}); see README.md")
    opener = open if path.exists() else lzma.open
    with opener(path if path.exists() else packed, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def symmetric_k() -> dict[str, int]:
    """k = min(commits before, commits after) per project, from versions.csv (stage 14)."""
    counts = collections.Counter()
    with open(PROCESSED / "versions.csv") as fh:
        for r in csv.DictReader(fh):
            counts[(r["repo_full_name"], r["window"])] += 1
    projects = dict.fromkeys(p for p, _ in counts)
    return {p: min(counts[(p, "before")], counts[(p, "after")]) for p in projects}


def first_point() -> dict[str, int]:
    """point_index of each project's first analyzed commit."""
    first = {}
    with open(PROCESSED / "versions.csv") as fh:
        for r in csv.DictReader(fh):
            p = r["repo_full_name"]
            first[p] = min(first.get(p, 0), int(r["point_index"]))
    return first


def window_of(point: int, k: int) -> str | None:
    """`before` for points -k..-1, `after` for 0..k-1, None outside the symmetric windows."""
    if -k <= point <= -1:
        return "before"
    if 0 <= point <= k - 1:
        return "after"
    return None


def message_window_of(point: int, k: int) -> str | None:
    """Message analyses: `before` for -k..-1, `after` for 1..k, `adoption` for 0.

    The adoption commit only adds the skill, so the after window skips it and still has k
    commits.
    """
    if point == 0:
        return "adoption"
    if -k <= point <= -1:
        return "before"
    if 1 <= point <= k:
        return "after"
    return None


def write_rows(rows: list[dict], name: str) -> Path:
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path
