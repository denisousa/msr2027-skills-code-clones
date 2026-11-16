"""Stage entry points 17-21 of feature 002 (clone, adoption, quarterly versions, genealogies,
metrics). Each reads only lower-numbered outputs and never modifies them (Constitution II, XI)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd
from git import Repo

from dupskills.cli import StageContext, StageError
from dupskills.experiments.primary_quarterly.clone_metrics import METRIC_COLUMNS, quarterly_metrics
from dupskills.experiments.primary_quarterly.genealogy import (
    DetectorConfig,
    GenealogyError,
    GenealogyRequest,
    get_extractor,
)
from dupskills.experiments.primary_quarterly.genealogy.omniccg import omniccg_version
from dupskills.experiments.primary_quarterly.primary_selection import stage_dir
from dupskills.experiments.primary_quarterly.quarters import select_quarterly_versions
from dupskills.experiments.primary_quarterly.repos import (
    anchor_commit,
    clone_or_update,
    commit_times,
    repository_adoption,
    skill_introductions,
)
from dupskills.io import (
    concat_csv,
    is_done,
    log_failure,
    read_jsonl,
    write_csv,
    write_jsonl,
    write_provenance,
)
from dupskills.timeutil import to_iso, to_utc

CLONE_COLUMNS = [
    "repo_full_name",
    "clone_status",
    "failure_reason",
    "default_branch",
    "head_sha",
    "fetched_at",
    "anchor_sha",
    "anchor_committed_at",
]
INTRO_COLUMNS = [
    "repo_full_name",
    "skill_id",
    "path",
    "intro_sha",
    "intro_authored_at",
    "intro_committed_at",
    "intro_quarter",
    "removed_sha",
    "removed_at",
    "readded",
    "status",
]
ADOPTION_COLUMNS = [
    "repo_full_name",
    "adoption_sha",
    "adoption_committed_at",
    "adoption_committed_at_utc",
    "adoption_quarter",
    "adoption_skill_id",
    "n_primary_skills",
    "status",
    "reason",
]
RUN_COLUMNS = [
    "repo_full_name",
    "quarter",
    "version_sha",
    "omniccg_match",
    "run_status",
    "reason",
    "extractor",
    "omniccg_version",
    "clone_density",
]
REF = "HEAD"  # OmniCCG analyzes the HEAD of its copy of the clone


def _read(path: Path, script: str) -> pd.DataFrame:
    if not path.exists():
        raise StageError(f"{path.name} missing: run {script} first")
    return pd.read_csv(path, keep_default_na=False)


def _only(ctx: StageContext, df: pd.DataFrame) -> pd.DataFrame:
    return df[df["repo_full_name"].isin(ctx.args.only)] if ctx.args.only else df


def _provenance(ctx: StageContext, output: Path, inputs: list[Path], **params) -> None:
    write_provenance(
        output,
        stage=ctx.name,
        params=params,
        inputs=[p for p in inputs if p.is_file()],
        started_at=ctx.started_at,
        counts=ctx.counts,
    )


def _repo_path(ctx: StageContext, slug: str) -> Path:
    return ctx.settings.paths.repos_dir / slug


def _pq(ctx: StageContext) -> tuple[datetime, datetime]:
    pq = ctx.settings.primary_quarterly
    return to_utc(pq.start), to_utc(pq.end)


# --------------------------------------------------------------------------- 17 clone


def clone_repositories(ctx: StageContext) -> None:
    out = stage_dir(ctx)
    repos_path = out / "repositories.csv"
    repos = _only(ctx, _read(repos_path, "16_select_primary_repositories.py"))
    repos = repos[repos["eligibility"] == "eligible"]
    parts = out / "clones"
    token = ctx.settings.github_token.get_secret_value() if ctx.settings.github_token else None
    _, end = _pq(ctx)

    def one(row) -> None:
        part = parts / f"{row.repo_slug}.csv"
        if is_done(part) and not ctx.args.rebuild:
            ctx.counts["skipped"] += 1
            return
        dest = _repo_path(ctx, row.repo_slug)
        result = clone_or_update(row.url, dest, ctx.settings.repositories.clone_timeout_s, token)
        result |= {
            "repo_full_name": row.repo_full_name,
            "anchor_sha": "",
            "anchor_committed_at": "",
        }
        if result["clone_status"] != "failed":
            anchor = anchor_commit(Repo(dest), REF, end)
            if anchor is not None:
                result |= {
                    "anchor_sha": anchor.hexsha,
                    "anchor_committed_at": commit_times(anchor)["committed_at"],
                }
            ctx.counts["processed"] += 1
        else:
            log_failure(out / ctx.name, row.repo_full_name, result["failure_reason"])
            ctx.counts["failed"] += 1
        write_csv(pd.DataFrame([result], columns=CLONE_COLUMNS), part)

    with ThreadPoolExecutor(max_workers=max(1, ctx.args.workers)) as pool:
        list(pool.map(one, repos.itertuples(index=False)))

    all_parts = sorted(parts.glob("*.csv")) if parts.exists() else []
    if not all_parts:
        raise StageError("no eligible repositories to clone")
    concat_csv(all_parts, out / "clones.csv")
    _provenance(ctx, out / "clones.csv", [repos_path], end=to_iso(end), ref=REF)


# --------------------------------------------------------------------------- 18 adoption


def detect_adoption(ctx: StageContext) -> None:
    out = stage_dir(ctx)
    repos_path, clones_path = out / "repositories.csv", out / "clones.csv"
    repos = _read(repos_path, "16_select_primary_repositories.py").set_index("repo_full_name")
    clones = _only(ctx, _read(clones_path, "17_clone_primary_repositories.py"))
    start, end = _pq(ctx)
    intros, adoptions = [], []
    for row in clones[clones["clone_status"] != "failed"].itertuples(index=False):
        repo = Repo(_repo_path(ctx, repos.loc[row.repo_full_name, "repo_slug"]))
        rows = [
            {"repo_full_name": row.repo_full_name}
            | skill_introductions(repo, REF, skill_id, skill_id.split(":", 1)[1], end)
            for skill_id in repos.loc[row.repo_full_name, "skill_ids"].split(";")
        ]
        intros.extend(rows)
        adoption = {"repo_full_name": row.repo_full_name} | repository_adoption(rows, start, end)
        when = adoption["adoption_committed_at"]
        adoption["adoption_committed_at_utc"] = (
            to_iso(to_utc(datetime.fromisoformat(when))) if when else ""
        )
        adoptions.append(adoption)
        ctx.counts["processed"] += 1
        ctx.counts[adoption["status"]] += 1

    for name, rows, columns in (
        ("skill_introductions.csv", intros, INTRO_COLUMNS),
        ("adoptions.csv", adoptions, ADOPTION_COLUMNS),
    ):
        write_csv(pd.DataFrame(rows, columns=columns), out / name)
        _provenance(
            ctx, out / name, [repos_path, clones_path], start=to_iso(start), end=to_iso(end)
        )


# --------------------------------------------------------------------------- 19 versions


def select_versions(ctx: StageContext) -> None:
    out = stage_dir(ctx)
    repos_path, clones_path, adoptions_path = (
        out / "repositories.csv",
        out / "clones.csv",
        out / "adoptions.csv",
    )
    repos = _read(repos_path, "16_select_primary_repositories.py").set_index("repo_full_name")
    clones = _only(ctx, _read(clones_path, "17_clone_primary_repositories.py"))
    adoptions = _read(adoptions_path, "18_detect_primary_adoption.py").set_index("repo_full_name")
    start, end = _pq(ctx)
    frames = []
    for row in clones[clones["clone_status"] != "failed"].itertuples(index=False):
        repo = Repo(_repo_path(ctx, repos.loc[row.repo_full_name, "repo_slug"]))
        when = (
            adoptions.loc[row.repo_full_name, "adoption_committed_at_utc"]
            if row.repo_full_name in adoptions.index
            else ""
        )
        adoption_utc = datetime.fromisoformat(when) if when else None
        frames.append(
            select_quarterly_versions(repo, REF, start, end, adoption_utc, row.repo_full_name)
        )
        ctx.counts["processed"] += 1
    if not frames:
        raise StageError("no cloned repositories")
    versions = pd.concat(frames, ignore_index=True).sort_values(["repo_full_name", "quarter"])
    write_csv(versions, out / "quarterly_versions.csv")
    _provenance(
        ctx,
        out / "quarterly_versions.csv",
        [repos_path, clones_path, adoptions_path],
        start=to_iso(start),
        end=to_iso(end),
        period=ctx.settings.primary_quarterly.period,
        ref=REF,
    )


# --------------------------------------------------------------------------- 20 genealogies


def _stub_counts(raw: str | None) -> tuple[int, ...] | None:
    return tuple(int(x) for x in raw.split(",")) if raw else None


def extract_genealogies(ctx: StageContext) -> None:
    out = stage_dir(ctx)
    repos_path, versions_path = out / "repositories.csv", out / "quarterly_versions.csv"
    repos = _only(ctx, _read(repos_path, "16_select_primary_repositories.py"))
    versions = _read(versions_path, "19_select_quarterly_versions.py")
    settings = ctx.settings.genealogy
    name = ctx.args.extractor or settings.extractor
    token = ctx.settings.github_token.get_secret_value() if ctx.settings.github_token else None
    options = (
        {"binary": settings.omniccg_bin, "timeout_s": settings.timeout_s, "token": token}
        if name == "omniccg"
        else {}
    )
    extractor = get_extractor(name, **options)
    version_tag = omniccg_version(settings.omniccg_bin) if name == "omniccg" else ""
    start, end = _pq(ctx)
    gen_dir, runs_dir = out / "genealogies", out / "genealogy_runs"

    for repo_row in repos.itertuples(index=False):
        analyzed = versions[
            (versions["repo_full_name"] == repo_row.repo_full_name)
            & (versions["status"] == "analyzed")
        ].sort_values("seq")
        if analyzed.empty:
            continue
        gen_file = gen_dir / f"{repo_row.repo_slug}.jsonl"
        run_file = runs_dir / f"{repo_row.repo_slug}.csv"
        if is_done(gen_file) and is_done(run_file) and not ctx.args.rebuild:
            ctx.counts["skipped"] += 1
            continue
        request = GenealogyRequest(
            repo_path=_repo_path(ctx, repo_row.repo_slug),
            repo_full_name=repo_row.repo_full_name,
            language=repo_row.language_code,
            versions=tuple(analyzed["version_sha"]),
            detector=DetectorConfig(name=settings.detector, omniccg_version=version_tag),
            work_dir=out / "omniccg" / repo_row.repo_slug,
            selection="period",
            since=start.date(),
            until=end.date(),
            period=ctx.settings.primary_quarterly.period,
            git_url=repo_row.url,
            stub_counts=_stub_counts(settings.stub_counts),
        )
        base = {
            "repo_full_name": repo_row.repo_full_name,
            "extractor": name,
            "omniccg_version": version_tag,
        }
        try:
            rows = extractor.extract(request)
            status, reason, match = ("ok" if rows else "no_clones"), "", True
            ctx.counts["processed"] += 1
        except GenealogyError as exc:
            rows, status, reason, match = [], "failed", exc.reason, False
            log_failure(out / ctx.name, repo_row.repo_full_name, exc.reason)
            ctx.counts["failed"] += 1
        runs = pd.DataFrame(
            [
                base
                | {
                    "quarter": v.quarter,
                    "version_sha": v.version_sha,
                    "omniccg_match": match,
                    "run_status": status,
                    "reason": reason,
                    "clone_density": extractor.density.get(v.version_sha, ""),
                }
                for v in analyzed.itertuples(index=False)
            ],
            columns=RUN_COLUMNS,
        )
        if status != "failed":
            write_jsonl(rows, gen_file)
        write_csv(runs, run_file)

    parts = sorted(runs_dir.glob("*.csv")) if runs_dir.exists() else []
    if not parts:
        raise StageError("no repository with analyzed quarterly versions")
    concat_csv(parts, out / "genealogy_runs.csv")
    _provenance(
        ctx,
        out / "genealogy_runs.csv",
        [repos_path, versions_path],
        extractor=name,
        omniccg_version=version_tag,
        since=start.date().isoformat(),
        until=end.date().isoformat(),
        period=ctx.settings.primary_quarterly.period,
    )


# --------------------------------------------------------------------------- 21 metrics


def compute_metrics(ctx: StageContext) -> None:
    out = stage_dir(ctx)
    repos_path = out / "repositories.csv"
    versions_path, runs_path = out / "quarterly_versions.csv", out / "genealogy_runs.csv"
    repos = _read(repos_path, "16_select_primary_repositories.py").set_index("repo_full_name")
    versions = _only(ctx, _read(versions_path, "19_select_quarterly_versions.py"))
    runs = _read(runs_path, "20_extract_quarterly_genealogies.py")
    frames = []
    for name, group in versions.groupby("repo_full_name", sort=True):
        slug = repos.loc[name, "repo_slug"]
        gen_file = out / "genealogies" / f"{slug}.jsonl"
        observations = list(read_jsonl(gen_file)) if gen_file.exists() else []
        frames.append(
            quarterly_metrics(
                group,
                runs[runs["repo_full_name"] == name],
                observations,
                Repo(_repo_path(ctx, slug)),
                repos.loc[name, "language_code"],
            )
        )
        ctx.counts["processed"] += 1
    metrics = pd.concat(frames, ignore_index=True)[METRIC_COLUMNS]
    write_csv(metrics, out / "quarterly_metrics.csv")
    _provenance(ctx, out / "quarterly_metrics.csv", [repos_path, versions_path, runs_path])
