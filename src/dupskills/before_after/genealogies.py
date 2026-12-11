"""Stage 14 of feature 004: clone genealogies of every window commit (US2, FR-012, FR-013).

For each selected project and threshold, OmniCCG (MeClonDe) analyzes exactly the commits of
`window_commits.csv` (stage 12b), in history order, through its `--commits` selection. Each
(project, threshold) run keeps its OmniCCG output and its own `versions.csv` and
`observations.jsonl` under `interim/before_after/omniccg/<slug>/<threshold>/`; a finished run is
skipped unless `--rebuild`. The parts are then joined into `processed/before_after/`.
"""

import json
from pathlib import Path

import pandas as pd

from dupskills.before_after.stages import REF, _provenance, _read, stage_dir
from dupskills.cli import StageContext, StageError
from dupskills.genealogy import MECLONDE_OBSERVATION_FIELDS
from dupskills.genealogy.base import DetectorConfig, GenealogyError, GenealogyRequest, get_extractor
from dupskills.genealogy.omniccg import omniccg_version
from dupskills.io import log_failure, read_jsonl, write_csv, write_json, write_jsonl

VERSION_COLUMNS = [
    "repo_full_name",
    "threshold",
    "history_index",
    "window",
    "point_index",
    "version_sha",
    "committed_at",
    "is_merge",
    "is_adoption",
    "is_baseline",
    "status",
    "clone_classes",
    "clone_density",
]
OBSERVATION_COLUMNS = [*MECLONDE_OBSERVATION_FIELDS, "window", "point_index"]


def add_arguments(parser) -> None:
    parser.add_argument("--extractor", choices=["omniccg", "stub"], default=None)
    parser.add_argument(
        "--threshold", type=float, action="append", default=[], help="default: all configured"
    )


def threshold_label(threshold: float) -> str:
    return repr(float(threshold))


def detector_config(ctx: StageContext, threshold: float, omniccg_commit: str) -> DetectorConfig:
    ba = ctx.settings.before_after
    d = ba.detector
    calibrated = d.threshold_source == "calibrated" and threshold == ba.main_threshold
    return DetectorConfig(
        name="meclonde",
        omniccg_version=omniccg_commit,
        unit=d.unit,
        normalization=d.normalization,
        comparator=d.comparator,
        threshold=threshold,
        min_lines=d.min_lines,
        review=d.review,
        ollama_model=d.ollama_model if d.comparator == "ollama-cosine" else None,
        threshold_source="calibrated" if calibrated else "explicit",
    )


def version_rows(
    commits: pd.DataFrame, threshold: float, status: str, rows: list[dict], density: dict
) -> list[dict]:
    """One `versions.csv` row per window commit; clone classes are the live classes there."""
    classes: dict[str, int] = {}
    for r in rows:
        if r["state"] != "dead":
            classes[r["version_sha"]] = classes.get(r["version_sha"], 0) + 1
    return [
        {
            "repo_full_name": c.repo_full_name,
            "threshold": threshold,
            "history_index": c.history_index,
            "window": c.window,
            "point_index": c.point_index,
            "version_sha": c.sha,
            "committed_at": c.committed_at,
            "is_merge": c.is_merge,
            "is_adoption": c.is_adoption,
            "is_baseline": c.is_baseline,
            "status": status,
            "clone_classes": classes.get(c.sha, 0) if status == "analyzed" else "",
            "clone_density": density.get(c.sha, "") if status == "analyzed" else "",
        }
        for c in commits.itertuples()
    ]


def extract_genealogies(ctx: StageContext) -> None:
    """Stage 14: one OmniCCG run per (selected project, threshold) over its window commits."""
    ba = ctx.settings.before_after
    out = stage_dir(ctx)
    candidates = _read(out / "candidates.csv", "12_select_projects.py")
    commits = _read(out / "window_commits.csv", "12b_list_window_commits.py")
    for col in ("is_merge", "is_adoption", "is_baseline"):
        commits[col] = commits[col].astype(str).eq("True")
    commits["history_index"] = commits["history_index"].astype(int)
    commits["point_index"] = commits["point_index"].astype(int)
    selected = candidates[candidates["status"] == "selected"].sort_values("rank")
    thresholds = ctx.args.threshold or ba.thresholds
    unknown = set(thresholds) - set(ba.thresholds)
    if unknown:
        raise StageError(f"--threshold {sorted(unknown)} not configured (FR-013a): {ba.thresholds}")
    name = ctx.args.extractor or ctx.settings.genealogy.extractor
    options = {}
    if name == "omniccg":
        token = ctx.settings.github_token
        options = {
            "binary": ba.omniccg_bin,
            "timeout_s": ba.timeout_s,
            "token": token.get_secret_value() if token else None,
        }
    extractor = get_extractor(name, **options)
    omniccg_commit = omniccg_version(ba.omniccg_bin) if name == "omniccg" else ""
    runs_dir = out / "omniccg"
    only = set(ctx.args.only)
    parts = []
    for project in selected.itertuples():
        repo_name = project.repo_full_name
        mine = commits[commits["repo_full_name"] == repo_name].sort_values("history_index")
        if mine.empty:
            raise StageError(f"{repo_name}: no commits in window_commits.csv; run stage 12b")
        for threshold in thresholds:
            run_dir = runs_dir / project.repo_slug / threshold_label(threshold)
            parts.append(run_dir)
            if only and repo_name not in only:
                continue
            if (run_dir / "versions.csv").exists() and not ctx.args.rebuild:
                ctx.counts["skipped"] += 1
                continue
            _run_one(ctx, extractor, project, mine, threshold, run_dir, omniccg_commit)
    _join(ctx, parts, out)


def _run_one(ctx, extractor, project, commits, threshold, run_dir: Path, omniccg_commit) -> None:
    repo_name = project.repo_full_name
    ba = ctx.settings.before_after
    request = GenealogyRequest(
        repo_path=ctx.settings.paths.repos_dir / project.repo_slug,
        repo_full_name=repo_name,
        language=project.language_code,
        versions=tuple(commits["sha"]),
        detector=detector_config(ctx, threshold, omniccg_commit),
        work_dir=run_dir,
        selection="commits",
        git_url=ba.clone_url_template.format(full_name=repo_name, slug=project.repo_slug),
    )
    ctx.log.info("%s threshold=%s versions=%d", repo_name, threshold, len(request.versions))
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "versions.csv").unlink(missing_ok=True)
    try:
        rows = extractor.extract(request)
    except GenealogyError as exc:
        ctx.counts["failed"] += 1
        log_failure(stage_dir(ctx), f"{repo_name}@{threshold}", exc.reason)
        ctx.log.error("%s threshold=%s failed: %s", repo_name, threshold, exc.reason)
        failed = version_rows(commits, threshold, "failed", [], {})
        write_csv(pd.DataFrame(failed, columns=VERSION_COLUMNS), run_dir / "versions.failed.csv")
        return
    by_sha = commits.set_index("sha")
    for r in rows:
        r["window"] = by_sha.at[r["version_sha"], "window"]
        r["point_index"] = int(by_sha.at[r["version_sha"], "point_index"])
    density = getattr(extractor, "density", {})
    write_jsonl(rows, run_dir / "observations.jsonl")
    provenance = {
        "repo_full_name": repo_name,
        "threshold": threshold,
        "ref": REF,
        "detector": request.detector.__dict__,
        "detector_config_hash": request.detector.config_hash(),
        "extractor": extractor.name,
        **getattr(extractor, "provenance", {}),
    }
    write_json(provenance, run_dir / "provenance.json")
    (run_dir / "versions.failed.csv").unlink(missing_ok=True)
    versions = version_rows(commits, threshold, "analyzed", rows, density)
    write_csv(pd.DataFrame(versions, columns=VERSION_COLUMNS), run_dir / "versions.csv")
    ctx.counts["processed"] += 1
    ctx.log.info("%s threshold=%s observations=%d", repo_name, threshold, len(rows))


def _join(ctx: StageContext, parts: list[Path], out: Path) -> None:
    """`processed/before_after/versions.csv` and `observations.jsonl` from every run part."""
    tables, observations = [], []
    for run_dir in parts:
        done, failed = run_dir / "versions.csv", run_dir / "versions.failed.csv"
        if done.exists():
            tables.append(pd.read_csv(done, keep_default_na=False))
            observations += list(read_jsonl(run_dir / "observations.jsonl"))
        elif failed.exists():
            tables.append(pd.read_csv(failed, keep_default_na=False))
    processed = ctx.layer("processed") / "before_after"
    versions = pd.concat(tables) if tables else pd.DataFrame(columns=VERSION_COLUMNS)
    write_csv(versions[VERSION_COLUMNS], processed / "versions.csv")
    write_jsonl(
        ({k: o[k] for k in OBSERVATION_COLUMNS} for o in observations),
        processed / "observations.jsonl",
    )
    params = {
        "thresholds": ctx.args.threshold or ctx.settings.before_after.thresholds,
        "extractor": ctx.args.extractor or ctx.settings.genealogy.extractor,
        "detector": ctx.settings.before_after.detector.model_dump(),
        "runs": [str(p) for p in parts],
    }
    _provenance(ctx, processed / "versions.csv", [out / "window_commits.csv"], params)
    ctx.log.info(
        "versions=%d observations=%d runs=%s", len(versions), len(observations),
        json.dumps({s: int(n) for s, n in versions["status"].value_counts().items()}),
    )  # fmt: skip
