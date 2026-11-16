"""Stage 1: classify every GitSkills row and define the RQ1 population (FR-001, FR-003)."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from dupskills import gitskills
from dupskills.cli import StageContext
from dupskills.io import concat_csv, write_csv, write_json, write_provenance

COLUMNS = (
    "repo_full_name, path, filename, location_class, dedup_primary, frontmatter_valid, "
    "file_sha, content IS NULL AS no_content"
)
OUTPUT_COLUMNS = [
    "artifact_rowid",
    "skill_id",
    "repo_full_name",
    "path",
    "content_sha",
    "filename",
    "location_class",
    "is_representative",
    "in_population",
    "exclusion_reason",
    "commit_sha",
    "sha_status",
]
SKILL_FILENAME = "SKILL.md"
NO_SHA = "gitskills_no_sha"


def classify(rows: pd.DataFrame) -> pd.DataFrame:
    """Apply the population rule: representatives named exactly SKILL.md with valid front matter."""
    is_rep = rows["dedup_primary"].eq(1)
    reason = np.select(
        [
            ~is_rep,
            rows["filename"].ne(SKILL_FILENAME),
            rows["frontmatter_valid"].ne(1),
            rows["no_content"].eq(1),
        ],
        ["", "not_exact_skill_md", "invalid_frontmatter", "no_content"],
        default="",
    )
    return pd.DataFrame(
        {
            "artifact_rowid": rows["artifact_rowid"],
            "skill_id": rows["repo_full_name"] + ":" + rows["path"],
            "repo_full_name": rows["repo_full_name"],
            "path": rows["path"],
            "content_sha": rows["file_sha"],
            "filename": rows["filename"],
            "location_class": rows["location_class"],
            "is_representative": is_rep,
            "in_population": is_rep & (reason == ""),
            "exclusion_reason": reason,
            "commit_sha": "",
            "sha_status": NO_SHA,
        }
    )[OUTPUT_COLUMNS]


def batch_counts(df: pd.DataFrame) -> Counter:
    counts = Counter(
        rows=len(df),
        representatives=int(df["is_representative"].sum()),
        population=int(df["in_population"].sum()),
    )
    counts.update(df.loc[df["exclusion_reason"] != "", "exclusion_reason"].value_counts().to_dict())
    return counts


def batch_paths(batch_dir: Path, start: int) -> tuple[Path, Path]:
    return batch_dir / f"{start:010d}.csv", batch_dir / f"{start:010d}.counts.json"


def extract_population(ctx: StageContext) -> None:
    settings = ctx.settings
    db_path = settings.paths.database
    batch_size = getattr(ctx.args, "batch_size", None) or settings.scan.batch_size
    interim = ctx.layer("interim")
    batch_dir = interim / "population" / "batches"
    conn = gitskills.connect_ro(db_path)

    totals: Counter = Counter()
    parts: list[Path] = []
    for start, end in gitskills.rowid_ranges(gitskills.max_rowid(conn), batch_size):
        part, counts_path = batch_paths(batch_dir, start)
        parts.append(part)
        if counts_path.exists() and not ctx.args.rebuild:
            ctx.counts["skipped"] += 1
        else:
            df = classify(gitskills.read_range(conn, COLUMNS, start, end))
            write_csv(df, part)
            write_json(dict(batch_counts(df)), counts_path)  # written last: marks the unit done
            ctx.counts["processed"] += 1
            ctx.log.info("rows %d-%d: %d rows", start, end, len(df))
        totals.update(json.loads(counts_path.read_text()))

    output = interim / "population.csv"
    concat_csv(parts, output)
    steps = [
        "rows",
        "representatives",
        "not_exact_skill_md",
        "invalid_frontmatter",
        "no_content",
        "population",
    ]
    exclusions = pd.DataFrame({"step": steps, "count": [totals.get(s, 0) for s in steps]})
    write_csv(exclusions, interim / "population_exclusions.csv")

    params = {
        "batch_size": batch_size,
        "rule": "dedup_primary=1 AND filename='SKILL.md' "
        "AND frontmatter_valid=1 AND content IS NOT NULL",
    }
    for out in (output, interim / "population_exclusions.csv"):
        write_provenance(
            out,
            stage=ctx.name,
            params=params,
            inputs=[db_path],
            started_at=ctx.started_at,
            counts=dict(totals),
        )
    ctx.log.info(
        "population=%d of %d representatives", totals["population"], totals["representatives"]
    )
