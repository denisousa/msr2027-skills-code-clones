"""Compress the inputs of these analyses with xz, so they can be committed (2026-12-11).

`observations.jsonl` (stage 14, ~408 MB) and `window_commit_messages.jsonl` (stage 12b) are
git-ignored. Their `.xz` copies (~2 MB and ~0.5 MB) are committed, and the scripts here read
them when the originals are missing. Each copy has a `.xz.meta.json` with the SHA-256 of the
original, so a decompressed copy can be checked. xz output does not depend on time or machine.
"""

import hashlib
import json
import lzma
import shutil
from datetime import UTC, datetime

from common import INTERIM, PROCESSED, ROOT

SOURCES = [PROCESSED / "observations.jsonl", INTERIM / "window_commit_messages.jsonl"]
PRESET = 9 | lzma.PRESET_EXTREME


def sha256(path, opener=open) -> str:
    digest = hashlib.sha256()
    with opener(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


for source in SOURCES:
    target = source.with_name(source.name + ".xz")
    with open(source, "rb") as src, lzma.open(target, "wb", preset=PRESET) as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    original = sha256(source)
    assert sha256(target, lzma.open) == original, f"{target}: round trip differs"
    meta = {
        "packed_by": "experiments/before_after_exploratory/pack_inputs.py",
        "packed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "format": "xz (lzma preset 9e)",
        "original": {
            "path": str(source.relative_to(ROOT)),
            "size": source.stat().st_size,
            "sha256": original,
        },
        "packed": {"size": target.stat().st_size, "sha256": sha256(target)},
        "original_provenance": str(source.relative_to(ROOT)) + ".meta.json",
    }
    target.with_name(target.name + ".meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(target, meta["packed"]["size"])
