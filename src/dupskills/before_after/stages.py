"""Stages 10-12 of feature 004: list, clone and select the projects (US1)."""

from datetime import date
from pathlib import Path

import pandas as pd
from git import Repo

from dupskills.before_after.selection import (
    CANDIDATE_COLUMNS,
    apply_rules,
    list_candidates,
    pin_inputs,
    rank_and_select,
    selection_summary,
)
from dupskills.before_after.windows import (
    ADOPTION_COLUMNS,
    WINDOW_COMMIT_COLUMNS,
    WINDOW_MESSAGE_FIELDS,
    adoption_row,
    commit_list_text,
    has_source_files,
    window_commits,
)
from dupskills.cli import StageContext, StageError
from dupskills.gitskills import connect_ro, copies_by_sha, repos_by_name
from dupskills.io import (
    log_failure,
    read_jsonl,
    write_csv,
    write_json,
    write_jsonl,
    write_provenance,
)
from dupskills.repos import clone_or_update
from dupskills.timeutil import to_iso

REF = "HEAD"  # the clone's HEAD is the default branch at clone time (see repos.clone_or_update)
CLONE_COLUMNS = [
    "repo_full_name",
    "clone_status",
    "failure_reason",
    "default_branch",
    "head_sha",
    "fetched_at",
]
PINNED = ("kept_skills.csv", "curation_decisions.csv", "rq1_labels.csv")


def stage_dir(ctx: StageContext) -> Path:
    return ctx.layer("interim") / "before_after"


def _provenance(ctx: StageContext, output: Path, inputs: list[Path], params: dict) -> None:
    write_provenance(
        output,
        stage=ctx.name,
        params=params,
        inputs=inputs,
        started_at=ctx.started_at,
        counts=ctx.counts,
    )


OVERRIDE_COLUMNS = ["repo_full_name", "language", "gitskills_language", "evidence"]


def load_language_overrides(path: Path, languages: dict[str, str]) -> dict[str, str]:
    """Researcher's corrections of a project's main language (FR-013); none without the file."""
    if not path.exists():
        return {}
    table = pd.read_csv(path, keep_default_na=False)
    if list(table.columns) != OVERRIDE_COLUMNS:
        raise StageError(f"{path}: columns must be {OVERRIDE_COLUMNS}, found {list(table.columns)}")
    if table["repo_full_name"].duplicated().any():
        raise StageError(f"{path}: a project is listed twice")
    for line, row in enumerate(table.itertuples(index=False), start=2):
        if row.language not in languages:
            raise StageError(f"{path}:{line}: language {row.language!r} not in {sorted(languages)}")
        if not row.evidence:
            raise StageError(f"{path}:{line}: evidence is required")
    return dict(zip(table["repo_full_name"], table["language"], strict=True))


def _read(path: Path, script: str) -> pd.DataFrame:
    if not path.exists():
        raise StageError(f"{path} missing: run {script} first")
    return pd.read_csv(path, keep_default_na=False)


# --------------------------------------------------------------------------- stage 10


def list_projects(ctx: StageContext) -> None:
    """Stage 10: candidates holding a curated primary skill, with pinned inputs (FR-001, FR-002)."""
    curation = ctx.layer("processed") / "curation"
    sources = [
        curation / "kept_skills.csv",
        curation / "curation_decisions.csv",
        ctx.layer("processed") / "rq1_labels.csv",
    ]
    for path, script in zip(
        sources, ("8_curate_primary_skills.py",) * 2 + ("7_build_rq1_labels.py",), strict=True
    ):
        if not path.exists():
            raise StageError(f"{path} missing: run {script} first")
    out = stage_dir(ctx)
    pinned = pin_inputs(sources, out / "pinned")
    write_json(pinned, out / "pinned" / "pinned_inputs.json")
    kept, decisions, labels = (
        pd.read_csv(out / "pinned" / name, keep_default_na=False) for name in PINNED
    )
    settings = ctx.settings.before_after
    primary = labels.loc[labels["final_label"] == "primary", "content_sha"]
    with connect_ro(ctx.settings.paths.database) as conn:
        copies = copies_by_sha(conn, primary)
        meta = repos_by_name(conn, sorted(set(copies["repo_full_name"])))
    overrides_path = settings.language_overrides
    overrides = load_language_overrides(overrides_path, settings.languages)
    try:
        candidates = list_candidates(
            kept,
            decisions,
            labels,
            copies,
            meta,
            settings.languages,
            settings.clone_url_template,
            overrides,
        )
    except ValueError as exc:
        raise StageError(str(exc)) from exc
    ctx.counts["processed"] = len(candidates)
    path = out / "candidates.csv"
    write_csv(candidates, path)
    params = {
        "filename": "SKILL.md",
        "languages": settings.languages,
        "language_overrides": overrides,
        "pinned": pinned,
    }
    inputs = [*sources, ctx.settings.paths.database]
    if overrides_path.exists():
        inputs.append(overrides_path)
    _provenance(ctx, path, inputs, params)
    ctx.log.info("listed projects=%d", len(candidates))


# --------------------------------------------------------------------------- stage 11


def _candidates(ctx: StageContext) -> pd.DataFrame:
    return _read(stage_dir(ctx) / "candidates.csv", "10_list_primary_projects.py")


def clone_projects(ctx: StageContext) -> None:
    """Stage 11: clone or update every listed project; resumable, one unit per project."""
    out = stage_dir(ctx)
    candidates = _candidates(ctx)
    log_path = out / "clone_log.csv"
    log = (
        pd.read_csv(log_path, keep_default_na=False).set_index("repo_full_name")
        if log_path.exists()
        else pd.DataFrame(columns=CLONE_COLUMNS).set_index("repo_full_name")
    )
    token = ctx.settings.github_token.get_secret_value() if ctx.settings.github_token else None
    only = set(ctx.args.only)
    for row in candidates.itertuples():
        name = row.repo_full_name
        if only and name not in only:
            continue
        done = name in log.index and log.loc[name, "clone_status"] in ("cloned", "updated")
        if done and not ctx.args.rebuild:
            ctx.counts["skipped"] += 1
            continue
        dest = ctx.settings.paths.repos_dir / row.repo_slug
        result = clone_or_update(row.url, dest, ctx.settings.repositories.clone_timeout_s, token)
        log.loc[name, CLONE_COLUMNS[1:]] = [result[c] for c in CLONE_COLUMNS[1:]]
        if result["clone_status"] == "failed":
            ctx.counts["failed"] += 1
            log_failure(out, name, result["failure_reason"])
        else:
            ctx.counts["processed"] += 1
        write_csv(log.sort_index().reset_index()[CLONE_COLUMNS], log_path)
    write_csv(log.sort_index().reset_index()[CLONE_COLUMNS], log_path)
    _provenance(ctx, log_path, [out / "candidates.csv"], {"ref": REF})


# --------------------------------------------------------------------------- stage 12


def _facts(ctx: StageContext, candidates: pd.DataFrame, clones: pd.DataFrame) -> tuple:
    """Adoption rows and the per-project facts the rules need."""
    settings = ctx.settings.before_after
    reachable = set(
        clones.loc[clones["clone_status"].isin(["cloned", "updated"]), "repo_full_name"]
    )
    adoptions, facts = [], []
    for row in candidates.itertuples():
        name = row.repo_full_name
        fact = {"repo_full_name": name, "reachable": name in reachable, "has_source": False}
        fact |= {"adoption_sha": "", "history_before_days": "", "skill_age_days": ""}
        fact |= {"intervals_n": "", "commits_before": 0, "commits_after": 0}
        fact["active_intervals_before"] = 0
        if name in reachable:
            repo = Repo(ctx.settings.paths.repos_dir / row.repo_slug)
            # An unsupported language cannot be checked by extension: GitHub's main language
            # then stands for the source, and the language rule gives the reason.
            fact["has_source"] = (
                has_source_files(repo, REF, row.language_code)
                if row.language_code
                else bool(row.language)
            )
            skills = list(
                zip(row.skill_item_ids.split(";"), row.skill_paths.split(";"), strict=True)
            )
            adoption = adoption_row(
                repo, REF, name, skills, settings.cutoff, settings.interval_days
            )
            adoptions.append(adoption)
            fact |= {
                k: adoption[k] for k in ("adoption_sha", "history_before_days", "skill_age_days")
            }
            keys = ("intervals_n", "commits_before", "commits_after", "active_intervals_before")
            fact |= {k: adoption[k] for k in keys}
            fact["commits_before"] = fact["commits_before"] or 0
            fact["commits_after"] = fact["commits_after"] or 0
        facts.append(fact)
    return pd.DataFrame(adoptions, columns=ADOPTION_COLUMNS), pd.DataFrame(facts)


def select_projects(ctx: StageContext) -> None:
    """Stage 12: adoption, windows, rules, ranking and the selection summary (FR-003 to FR-010)."""
    out = stage_dir(ctx)
    settings = ctx.settings.before_after
    candidates = _candidates(ctx)
    clones = _read(out / "clone_log.csv", "11_clone_projects.py")
    adoptions, facts = _facts(ctx, candidates, clones)
    ruled = apply_rules(
        candidates,
        facts,
        settings.min_commits_per_window,
        settings.require_active_before_intervals,
    )
    ranked = rank_and_select(ruled, facts, settings.top_n)[CANDIDATE_COLUMNS]
    cutoff = to_iso(settings.cutoff)
    summary = selection_summary(ranked, settings.top_n, cutoff)
    ctx.counts["processed"] = len(ranked)
    ctx.counts["selected"] = summary["selected"]
    params = {
        "cutoff": cutoff,
        "interval_days": settings.interval_days,
        "min_commits_per_window": settings.min_commits_per_window,
        "require_active_before_intervals": settings.require_active_before_intervals,
        "top_n": settings.top_n,
        "ref": REF,
    }
    inputs = [out / "candidates.csv", out / "clone_log.csv"]
    for name, df in (
        ("adoption.csv", adoptions.sort_values("repo_full_name")),
        ("candidates.csv", ranked),
    ):
        write_csv(df, out / name)
        _provenance(ctx, out / name, inputs, params)
    write_json(summary, out / "selection_summary.json")
    _provenance(ctx, out / "selection_summary.json", inputs, params)
    ctx.log.info(
        "listed=%d eligible=%d selected=%d shortfall=%d",
        summary["listed"],
        summary["eligible"],
        summary["selected"],
        summary["shortfall"],
    )


# --------------------------------------------------------------------------- stage 12b


def list_window_commits(ctx: StageContext) -> None:
    """Stage 12b: every commit of the selected projects' windows, for OmniCCG `--commits`."""
    out = stage_dir(ctx)
    candidates = _read(out / "candidates.csv", "12_select_projects.py")
    adoption = _read(out / "adoption.csv", "12_select_projects.py").set_index("repo_full_name")
    selected = candidates[candidates["status"] == "selected"].sort_values("rank")
    lists = out / "commits"
    lists.mkdir(parents=True, exist_ok=True)
    only = set(ctx.args.only)
    rows = []
    for row in selected.itertuples():
        name = row.repo_full_name
        if only and name not in only:
            continue
        a = adoption.loc[name]
        repo = Repo(ctx.settings.paths.repos_dir / row.repo_slug)
        since, until = date.fromisoformat(a["since_date"]), date.fromisoformat(a["until_date"])
        try:
            found = window_commits(repo, REF, name, since, until, a["adoption_sha"])
        except ValueError as exc:
            ctx.counts["failed"] += 1
            log_failure(out, name, str(exc))
            continue
        header = {
            "project": name,
            "language": f"{row.language} ({row.language_code})",
            "adoption": f"{a['adoption_sha']} {a['adoption_at']}",
            "range": f"{since} to {until} (UTC committer dates)",
            "commits": f"{len(found)} (before {sum(r['window'] == 'before' for r in found)}, "
            f"after {sum(r['window'] == 'after' for r in found)})",
            "usage": f"omniccg --commits {row.repo_slug}.txt --language {row.language_code}",
        }
        (lists / f"{row.repo_slug}.txt").write_text(commit_list_text(found, header))
        rows += found
        ctx.counts["processed"] += 1
        ctx.log.info("%s commits=%d", name, len(found))
    path = out / "window_commits.csv"
    table = pd.DataFrame(rows, columns=WINDOW_COMMIT_COLUMNS)
    messages_path = out / "window_commit_messages.jsonl"
    messages = [{k: r[k] for k in WINDOW_MESSAGE_FIELDS} for r in rows]
    if only and path.exists():  # keep the projects this run did not touch
        kept = pd.read_csv(path, keep_default_na=False)
        table = pd.concat([kept[~kept["repo_full_name"].isin(only)], table])
    if only and messages_path.exists():
        kept_messages = [m for m in read_jsonl(messages_path) if m["repo_full_name"] not in only]
        messages = kept_messages + messages
    write_csv(table, path)
    write_jsonl(messages, messages_path)
    params = {"ref": REF, "lists": str(lists)}
    inputs = [out / "candidates.csv", out / "adoption.csv"]
    _provenance(ctx, path, inputs, params)
    _provenance(ctx, messages_path, inputs, params)
