"""Stage 16: repositories holding a copy of a primary duplication skill (feature 002, US1)."""

from pathlib import Path

import pandas as pd

from dupskills.cli import StageContext, StageError
from dupskills.experiments.primary_quarterly.genealogy import supported_language_codes
from dupskills.experiments.primary_quarterly.repos import repo_slug
from dupskills.gitskills import connect_ro, repos_by_name
from dupskills.io import write_csv, write_provenance

REPO_COLUMNS = [
    "repo_full_name",
    "repo_slug",
    "url",
    "skill_ids",
    "content_shas",
    "n_primary_copies",
    "language",
    "stars",
    "is_fork",
    "language_code",
    "eligibility",
    "exclusion_reason",
    "sha_status",
]
FUNNEL_COLUMNS = ["step", "reason", "language", "n_repositories"]


def stage_dir(ctx: StageContext) -> Path:
    return ctx.layer("interim") / "primary_quarterly"


def _exclusion(language: str, code: str, is_fork: bool, supported: set[str]) -> str:
    if not language:
        return "unknown_language"
    if code not in supported:
        return "unsupported_language"
    if is_fork:
        return "fork"
    return ""


def select_primary_repositories(
    decisions: pd.DataFrame,
    population: pd.DataFrame,
    repos_meta: pd.DataFrame,
    languages: dict[str, str],
    supported_codes: set[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Repository list (data-model "Primary Skill Repository") and its funnel (FR-001..FR-004)."""
    primary = set(decisions.loc[decisions["final_decision"] == "primary", "ref"])
    copies = population[
        population["content_sha"].isin(primary) & (population["filename"] == "SKILL.md")
    ].sort_values(["repo_full_name", "skill_id"])
    grouped = copies.groupby("repo_full_name", sort=True).agg(
        skill_ids=("skill_id", ";".join),
        content_shas=("content_sha", lambda s: ";".join(sorted(set(s)))),
        n_primary_copies=("skill_id", "size"),
    )
    meta = repos_meta.set_index("full_name")[["language", "stars", "is_fork"]]
    repos = grouped.join(meta, how="left").reset_index()
    repos["language"] = repos["language"].fillna("").astype(str)
    repos["stars"] = repos["stars"].astype("Int64")
    repos["is_fork"] = repos["is_fork"].fillna(0).astype(bool)
    repos["language_code"] = repos["language"].map(languages).fillna("")
    repos["exclusion_reason"] = [
        _exclusion(lang, code, fork, supported_codes)
        for lang, code, fork in zip(
            repos["language"], repos["language_code"], repos["is_fork"], strict=True
        )
    ]
    repos["eligibility"] = repos["exclusion_reason"].map(lambda r: "excluded" if r else "eligible")
    repos["repo_slug"] = repos["repo_full_name"].map(repo_slug)
    repos["url"] = "https://github.com/" + repos["repo_full_name"]
    repos["sha_status"] = "gitskills_no_sha"
    repos = repos[REPO_COLUMNS]

    rows = [("primary_repositories", "", "", len(repos))]
    for (step, reason, lang), n in (
        repos.assign(step=repos["eligibility"])
        .groupby(["step", "exclusion_reason", "language"], sort=True)
        .size()
        .items()
    ):
        rows.append((step, reason, lang, int(n)))
    return repos, pd.DataFrame(rows, columns=FUNNEL_COLUMNS)


def run(ctx: StageContext) -> None:
    decisions_path = ctx.layer("processed") / "skill_decisions.csv"
    population_path = ctx.layer("interim") / "population.csv"
    for path, script in ((decisions_path, "4_consolidate"), (population_path, "1_extract")):
        if not path.exists():
            raise StageError(f"{path.name} missing: run {script}_*.py first")
    decisions = pd.read_csv(decisions_path, keep_default_na=False)
    population = pd.read_csv(
        population_path,
        usecols=["repo_full_name", "path", "content_sha", "filename", "skill_id"],
        keep_default_na=False,
    )
    names = sorted(
        set(
            population.loc[
                population["content_sha"].isin(
                    decisions.loc[decisions["final_decision"] == "primary", "ref"]
                ),
                "repo_full_name",
            ]
        )
    )
    with connect_ro(ctx.settings.paths.database) as conn:
        meta = repos_by_name(conn, names)

    supported = supported_language_codes(ctx.settings.genealogy.omniccg_bin, ctx.log)
    repos, funnel = select_primary_repositories(
        decisions, population, meta, ctx.settings.repositories.languages, supported
    )
    out = stage_dir(ctx)
    params = {"supported_language_codes": sorted(supported), "decision": "primary"}
    inputs = [decisions_path, population_path, ctx.settings.paths.database]
    ctx.counts["processed"] = len(repos)
    ctx.counts["eligible"] = int((repos["eligibility"] == "eligible").sum())
    for name, df in (("repositories.csv", repos), ("repository_funnel.csv", funnel)):
        write_csv(df, out / name)
        write_provenance(
            out / name,
            stage=ctx.name,
            params=params,
            inputs=inputs,
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    ctx.log.info("primary repositories=%d eligible=%d", len(repos), ctx.counts["eligible"])
