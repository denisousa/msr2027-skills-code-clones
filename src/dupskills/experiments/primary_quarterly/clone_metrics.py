"""Per-version clone metrics from genealogy observations (research Q9, FR-013)."""

from collections import defaultdict

import pandas as pd
from git import Repo

METRIC_COLUMNS = [
    "repo_full_name",
    "quarter",
    "version_sha",
    "n_clone_classes",
    "n_fragments",
    "cloned_loc",
    "total_loc",
    "clone_ratio",
    "clone_density",
    "genealogies_born",
    "genealogies_dead",
    "status",
    "carried_forward",
]
VALUE_COLUMNS = METRIC_COLUMNS[3:11]


def count_lines(data: bytes) -> int:
    """Physical lines, as OmniCCG's `density.count_lines` counts them."""
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def total_loc(repo: Repo, sha: str, language_code: str) -> int:
    """Lines of the files OmniCCG analyzes: extension `.<code>`, basename without `test`."""
    suffix = f".{language_code}"
    return sum(
        count_lines(blob.data_stream.read())
        for blob in repo.commit(sha).tree.traverse()
        if blob.type == "blob"
        and blob.name.lower().endswith(suffix)
        and "test" not in blob.name.lower()
    )


def cloned_lines(fragments: list[dict]) -> int:
    """Lines covered by at least one fragment (union of line ranges per file)."""
    covered: dict[str, set[int]] = defaultdict(set)
    for f in fragments:
        covered[f["file"]].update(range(int(f["start_line"]), int(f["end_line"]) + 1))
    return sum(len(lines) for lines in covered.values())


def version_metrics(observations: list[dict], loc: int) -> dict:
    """Metrics of one analyzed version from its observations."""
    present = [o for o in observations if o["state"] != "dead"]
    classes = {o["clone_class_id"] for o in present}
    fragments = [f for o in present for f in o["fragments"]]
    cloned = cloned_lines(fragments)
    return {
        "n_clone_classes": len(classes),
        "n_fragments": sum(int(o["n_fragments"]) for o in present),
        "cloned_loc": cloned,
        "total_loc": loc,
        "clone_ratio": cloned / loc if loc else None,
        "genealogies_born": len({o["genealogy_id"] for o in present if o["state"] == "born"}),
        "genealogies_dead": sum(1 for o in observations if o["state"] == "dead"),
    }


def quarterly_metrics(
    versions: pd.DataFrame,
    runs: pd.DataFrame,
    observations: list[dict],
    repo: Repo,
    language_code: str,
) -> pd.DataFrame:
    """One row per quarter of one repository (data-model "Quarterly Clone Metrics")."""
    by_version: dict[str, list[dict]] = defaultdict(list)
    for o in observations:
        by_version[o["version_sha"]].append(o)
    run_of = runs.set_index("version_sha") if not runs.empty else pd.DataFrame()

    rows, by_quarter = [], {}
    for v in versions.sort_values("quarter").itertuples(index=False):
        row = {
            "repo_full_name": v.repo_full_name,
            "quarter": v.quarter,
            "version_sha": v.version_sha,
            **dict.fromkeys(VALUE_COLUMNS),
            "status": v.status,
            "carried_forward": False,
        }
        if v.status == "analyzed":
            run = run_of.loc[v.version_sha] if v.version_sha in run_of.index else None
            run_status = run["run_status"] if run is not None else "failed"
            if run_status == "failed":
                row["status"] = "failed"
            else:
                row |= version_metrics(by_version.get(v.version_sha, []), 0)
                row["total_loc"] = total_loc(repo, v.version_sha, language_code)
                row["clone_ratio"] = (
                    row["cloned_loc"] / row["total_loc"] if row["total_loc"] else None
                )
                density = run["clone_density"]
                row["clone_density"] = float(density) if density not in ("", None) else None
                if run_status == "no_clones":
                    row["status"] = "no_clones"
        elif v.status == "no_commits" and v.carried_from_quarter in by_quarter:
            source = by_quarter[v.carried_from_quarter]
            row |= {k: source[k] for k in VALUE_COLUMNS}
            row |= {"genealogies_born": 0, "genealogies_dead": 0, "carried_forward": True}
        by_quarter[v.quarter] = row
        rows.append(row)

    df = pd.DataFrame(rows, columns=METRIC_COLUMNS)
    for col in (
        "n_clone_classes",
        "n_fragments",
        "cloned_loc",
        "total_loc",
        "genealogies_born",
        "genealogies_dead",
    ):
        df[col] = df[col].astype("Int64")
    return df
