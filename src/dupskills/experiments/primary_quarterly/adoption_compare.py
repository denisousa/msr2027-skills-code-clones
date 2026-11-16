"""Stage 22: clone counts before vs after primary-skill adoption, final dataset, funnel, figures
(feature 002, US4-US5). Results are descriptive associations, never causal effects (FR-018)."""

import math
from pathlib import Path

import pandas as pd
from scipy.stats import rankdata, wilcoxon

from dupskills.cli import StageContext, StageError
from dupskills.experiments.primary_quarterly.primary_selection import stage_dir
from dupskills.experiments.primary_quarterly.quarters import quarters_between
from dupskills.io import write_csv, write_json, write_provenance
from dupskills.timeutil import to_iso, to_utc

COMPARED_METRICS = ["n_clone_classes", "n_fragments", "cloned_loc", "clone_ratio"]
COMPARISON_COLUMNS = [
    "repo_full_name",
    "language",
    "metric",
    "adoption_committed_at_utc",
    "n_before",
    "n_after",
    "mean_before",
    "median_before",
    "first_before",
    "last_before",
    "mean_after",
    "median_after",
    "first_after",
    "last_after",
    "delta_median",
    "delta_adjacent",
    "direction",
    "comparable",
    "flag",
]
FINAL_COLUMNS = [
    "repo_full_name",
    "language",
    "stars",
    "quarter",
    "quarter_end_utc",
    "version_sha",
    "committed_at",
    "status",
    "carried_from_quarter",
    "carried_forward",
    "entered_later",
    "n_commits_in_quarter",
    "period",
    "adoption_sha",
    "adoption_committed_at_utc",
    "n_clone_classes",
    "n_fragments",
    "cloned_loc",
    "total_loc",
    "clone_ratio",
    "clone_density",
    "genealogies_born",
    "genealogies_dead",
]
FUNNEL_COLUMNS = ["step", "reason", "language", "n_repositories"]
INTERPRETATION = "descriptive association"


def _num(value):
    """JSON/CSV-friendly number: None for NaN, int when integral."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    value = float(value)
    return int(value) if value.is_integer() else value


def _direction(before: float, after: float) -> str:
    return "decreased" if after < before else "increased" if after > before else "unchanged"


def compare_repository(df: pd.DataFrame) -> pd.DataFrame:
    """One row per compared metric for one repository (data-model "Adoption Comparison")."""
    df = df.sort_values("quarter")
    head = df.iloc[0]
    rows = []
    for metric in COMPARED_METRICS:
        values = pd.to_numeric(df[metric], errors="coerce")
        before = values[(df["period"] == "before") & values.notna()]
        after = values[(df["period"] == "after") & values.notna()]
        row = {
            "repo_full_name": head["repo_full_name"],
            "language": head["language"],
            "metric": metric,
            "adoption_committed_at_utc": head["adoption_committed_at_utc"],
            "n_before": len(before),
            "n_after": len(after),
        }
        for name, part in (("before", before), ("after", after)):
            row |= {
                f"mean_{name}": _num(part.mean()) if len(part) else None,
                f"median_{name}": _num(part.median()) if len(part) else None,
                f"first_{name}": _num(part.iloc[0]) if len(part) else None,
                f"last_{name}": _num(part.iloc[-1]) if len(part) else None,
            }
        comparable = bool(len(before) and len(after))
        if (df["period"] == "unknown").all():
            flag = "adoption_unknown"
        elif not len(before):
            flag = "no_before_period"
        elif not len(after):
            flag = "no_after_period"
        else:
            flag = ""
        row |= {
            "delta_median": _num(row["median_after"] - row["median_before"])
            if comparable
            else None,
            "delta_adjacent": _num(row["first_after"] - row["last_before"]) if comparable else None,
            "direction": _direction(row["median_before"], row["median_after"])
            if comparable
            else "",
            "comparable": comparable,
            "flag": flag,
        }
        rows.append(row)
    return pd.DataFrame(rows, columns=COMPARISON_COLUMNS)


def rank_biserial(before: list[float], after: list[float]) -> float | None:
    """Matched-pairs rank-biserial correlation of `after - before` (positive: after is larger)."""
    diffs = [a - b for a, b in zip(after, before, strict=True) if a != b]
    if not diffs:
        return None
    ranks = rankdata([abs(d) for d in diffs])
    plus = sum(r for r, d in zip(ranks, diffs, strict=True) if d > 0)
    minus = sum(r for r, d in zip(ranks, diffs, strict=True) if d < 0)
    return _num((plus - minus) / (plus + minus))


def _summary_entry(group: pd.DataFrame, language: str, metric: str, min_n: int) -> dict:
    comparable = group[group["comparable"]]
    entry = {
        "language": language,
        "metric": metric,
        "n_repositories": int(len(group)),
        "n_comparable": int(len(comparable)),
        "decreased": int((comparable["direction"] == "decreased").sum()),
        "increased": int((comparable["direction"] == "increased").sum()),
        "unchanged": int((comparable["direction"] == "unchanged").sum()),
        "test": "wilcoxon",
        "test_status": "not_run_insufficient_n",
        "statistic": None,
        "p_value": None,
        "effect_size_rank_biserial": None,
        "min_comparable_for_test": min_n,
    }
    if len(comparable) < min_n:
        return entry
    before = comparable["median_before"].astype(float).tolist()
    after = comparable["median_after"].astype(float).tolist()
    if before == after:
        return entry | {"test_status": "not_run_no_differences"}
    result = wilcoxon(after, before, alternative="two-sided")
    return entry | {
        "test_status": "run",
        "statistic": _num(result.statistic),
        "p_value": _num(result.pvalue),
        "effect_size_rank_biserial": rank_biserial(before, after),
    }


def summarize(
    comparison: pd.DataFrame, min_n: int, start: str, end: str, quarters: list[str]
) -> dict:
    """Counts per direction and the paired test, per language and over all languages."""
    results = []
    languages = sorted(comparison["language"].unique())
    for language in [*languages, "all"] if len(languages) > 1 else languages:
        subset = comparison if language == "all" else comparison[comparison["language"] == language]
        for metric in COMPARED_METRICS:
            group = subset[subset["metric"] == metric]
            results.append(_summary_entry(group, language, metric, min_n))
    return {
        "start": start,
        "end": end,
        "quarters": quarters,
        "min_comparable_for_test": min_n,
        "interpretation": INTERPRETATION,
        "results": results,
    }


def comparison_input(
    metrics: pd.DataFrame,
    versions: pd.DataFrame,
    adoptions: pd.DataFrame,
    repositories: pd.DataFrame,
) -> pd.DataFrame:
    """Quarterly metrics with period, language, and adoption boundary."""
    df = metrics.merge(
        versions[
            [
                "repo_full_name",
                "quarter",
                "period",
                "quarter_end_utc",
                "committed_at",
                "carried_from_quarter",
                "entered_later",
                "n_commits_in_quarter",
            ]
        ],
        on=["repo_full_name", "quarter"],
        how="left",
    )
    df = df.merge(repositories[["repo_full_name", "language", "stars"]], on="repo_full_name")
    return df.merge(
        adoptions[["repo_full_name", "adoption_sha", "adoption_committed_at_utc"]],
        on="repo_full_name",
        how="left",
    ).fillna({"adoption_sha": "", "adoption_committed_at_utc": ""})


def compare_all(df: pd.DataFrame) -> pd.DataFrame:
    frames = [compare_repository(group) for _, group in df.groupby("repo_full_name", sort=True)]
    return (
        pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COMPARISON_COLUMNS)
    )


def build_final_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """One row per repository and quarter (FR-019, SC-003)."""
    return df[FINAL_COLUMNS].sort_values(["repo_full_name", "quarter"], ignore_index=True)


def final_funnel(
    funnel16: pd.DataFrame,
    repositories: pd.DataFrame,
    clones: pd.DataFrame,
    adoptions: pd.DataFrame,
    comparison: pd.DataFrame,
) -> pd.DataFrame:
    """Repository counts from selection to comparison, with exclusion reasons (FR-004)."""
    lang = repositories.set_index("repo_full_name")["language"]
    rows = [tuple(r) for r in funnel16[FUNNEL_COLUMNS].itertuples(index=False)]

    def add(step: str, reason: str, names) -> None:
        for language, n in pd.Series([lang[x] for x in names], dtype=str).value_counts().items():
            rows.append((step, reason, language, int(n)))

    cloned = clones[clones["clone_status"] != "failed"]["repo_full_name"]
    add("cloned", "", sorted(cloned))
    add(
        "excluded",
        "clone_failed",
        sorted(clones[clones["clone_status"] == "failed"]["repo_full_name"]),
    )
    known = adoptions[adoptions["adoption_sha"] != ""]["repo_full_name"]
    add("adoption_recovered", "", sorted(known))
    add("excluded", "adoption_unknown", sorted(set(adoptions["repo_full_name"]) - set(known)))
    main = comparison[comparison["metric"] == "n_clone_classes"]
    add("comparable", "", sorted(main[main["comparable"]]["repo_full_name"]))
    for flag in ("no_before_period", "no_after_period"):
        add("excluded", flag, sorted(main[main["flag"] == flag]["repo_full_name"]))
    return pd.DataFrame(rows, columns=FUNNEL_COLUMNS).sort_values(
        ["step", "reason", "language"], ignore_index=True, kind="stable"
    )


def _read(path: Path, script: str) -> pd.DataFrame:
    if not path.exists():
        raise StageError(f"{path.name} missing: run {script} first")
    return pd.read_csv(path, keep_default_na=False)


def run(ctx: StageContext) -> None:
    pq_in = stage_dir(ctx)
    paths = {
        "metrics": pq_in / "quarterly_metrics.csv",
        "versions": pq_in / "quarterly_versions.csv",
        "adoptions": pq_in / "adoptions.csv",
        "repositories": pq_in / "repositories.csv",
        "clones": pq_in / "clones.csv",
        "funnel16": pq_in / "repository_funnel.csv",
    }
    scripts = {"metrics": "21", "versions": "19", "adoptions": "18", "clones": "17"}
    t = {k: _read(p, f"script {scripts.get(k, '16')}") for k, p in paths.items()}
    settings = ctx.settings.primary_quarterly
    start, end = to_iso(to_utc(settings.start)), to_iso(to_utc(settings.end))
    quarters = quarters_between(to_utc(settings.start), to_utc(settings.end))

    df = comparison_input(t["metrics"], t["versions"], t["adoptions"], t["repositories"])
    comparison = compare_all(df)
    summary = summarize(comparison, settings.min_comparable_for_test, start, end, quarters)
    final = build_final_dataset(df)
    funnel = final_funnel(t["funnel16"], t["repositories"], t["clones"], t["adoptions"], comparison)

    out = ctx.layer("processed") / "primary_quarterly"
    outputs = {
        "adoption_comparison.csv": comparison,
        "quarterly_clone_dataset.csv": final,
        "repository_funnel.csv": funnel,
    }
    params = {
        "start": start,
        "end": end,
        "min_comparable_for_test": settings.min_comparable_for_test,
    }
    ctx.counts["processed"] = int(df["repo_full_name"].nunique())
    for name, frame in outputs.items():
        write_csv(frame, out / name)
        write_provenance(
            out / name,
            stage=ctx.name,
            params=params,
            inputs=paths.values(),
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    write_json(summary, out / "adoption_summary.json")
    write_provenance(
        out / "adoption_summary.json",
        stage=ctx.name,
        params=params,
        inputs=paths.values(),
        started_at=ctx.started_at,
        counts=ctx.counts,
    )

    if not ctx.args.no_figures:
        from dupskills.experiments.primary_quarterly.figures import plot_repository

        slugs = t["repositories"].set_index("repo_full_name")["repo_slug"]
        for name, group in final.groupby("repo_full_name", sort=True):
            if (group["status"].isin(["analyzed", "no_clones"])).any():
                plot_repository(group, out / "figures", slugs[name])
                ctx.counts["figures"] += 1
