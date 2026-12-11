"""Pack stage 14's OmniCCG/MeClonDe output for the replication package (threshold 0.90).

Writes `data/processed/before_after/stage14_omniccg_0.90.tar.xz` and a `.meta.json` with the
SHA-256 of every packed file. Per project (`data/interim/before_after/omniccg/<repo>/0.9/`):
`provenance.json`, `config.json`, `omniccg.log`, `output/` (MeClonDe settings, OmniCCG run
record, `ccg_*.xml`) and `work/<repo>/` (one `meclonde-pairs-<sha>.json` per commit in
`aggregated_results/`, `githistory.txt`, `density.csv`, `genealogy.xml`, `metrics.xml`), plus
the stage's `run.log`. Left out: the repository clone (`repo/`), the source snapshots
(`dataset/`), the embedding cache (`meclonde-cache/`, about 0.5 GB per project; recomputed by
rerunning stage 14), and `observations.jsonl`/`versions.csv` (joined into
`data/processed/before_after/`). Needs GNU tar and xz (multi-threaded); a few minutes.

    uv run python pack_stage14.py
"""

import hashlib
import json
import subprocess
from pathlib import Path

from common import INTERIM, PROCESSED

PROJECTS = ["Cosmian__kms", "hardisgroupcom__vscode-sfdx-hardis", "SheepReaper__IHeartFiction"]
SRC = INTERIM / "omniccg"
TARGET = PROCESSED / "stage14_omniccg_0.90.tar.xz"
EXCLUDED_DIRS = {"repo", "dataset", "meclonde-cache"}
EXCLUDED_FILES = {"observations.jsonl", "versions.csv"}


def members() -> list[Path]:
    files = [SRC / "run.log"]
    for project in PROJECTS:
        for path in sorted((SRC / project / "0.9").rglob("*")):
            rel = path.relative_to(SRC / project / "0.9")
            if not path.is_file() or EXCLUDED_DIRS & set(rel.parts[:-1]):
                continue
            if len(rel.parts) == 1 and rel.name in EXCLUDED_FILES:
                continue
            files.append(path)
    return files


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    files = members()
    names = [str(f.relative_to(SRC)) for f in files]
    listing = TARGET.with_suffix(".list")
    listing.write_text("\n".join(names) + "\n")
    tar = ["tar", "-C", str(SRC), "--owner=0", "--group=0", "--numeric-owner"]
    tar += ["-cf", "-", "-T", str(listing)]
    with open(TARGET, "wb") as out:
        packer = subprocess.Popen(tar, stdout=subprocess.PIPE)
        subprocess.run(["xz", "-9", "-T0"], stdin=packer.stdout, stdout=out, check=True)
        if packer.wait() != 0:
            raise SystemExit("tar failed")
    listing.unlink()
    packed = subprocess.run(
        ["tar", "-tJf", str(TARGET)], capture_output=True, text=True, check=True
    ).stdout.split()
    if packed != names:
        raise SystemExit("archive listing differs from the files packed")
    meta = {
        "description": __doc__.splitlines()[0],
        "source": str(SRC.relative_to(PROCESSED.parents[2])),
        "projects": PROJECTS,
        "files": len(files),
        "bytes_unpacked": sum(f.stat().st_size for f in files),
        "bytes_packed": TARGET.stat().st_size,
        "sha256": sha256(TARGET),
        "members": {n: sha256(f) for n, f in zip(names, files, strict=True)},
    }
    meta_path = TARGET.with_name(TARGET.name + ".meta.json")
    meta_path.write_text(json.dumps(meta, indent=1) + "\n")
    print(
        f"{TARGET}: {meta['files']} files, {meta['bytes_unpacked'] / 1e9:.2f} GB -> "
        f"{meta['bytes_packed'] / 1e6:.1f} MB"
    )


if __name__ == "__main__":
    main()
