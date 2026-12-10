"""Stage 7: final RQ1 labels of all candidates, counts, and the primary ranking (feature 003).

Origins stay distinguishable: `validated` (human + agent, feature 001), `agent_only`
(feature 003), `manual` (human label of an item the agent could not label, e.g. refused by
safeguards), `unlabeled` (Constitution VI). Agent-only counts are reported with the agent's
error and with counts corrected for misclassification (research R8).
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from dupskills.agent_error import LABELS
from dupskills.agent_labeling import CandidateIndex
from dupskills.cli import StageContext, StageError
from dupskills.gitskills import connect_ro, repos_by_name
from dupskills.io import write_csv, write_provenance
from dupskills.skill_validation import github_link

SHA_STATUS = "gitskills_no_sha"
STRATA = ("strong", "weak")
LABEL_COLUMNS = [
    "content_sha",
    "item_id",
    "skill_id",
    "stratum",
    "final_label",
    "origin",
    "agent_label",
    "comment",
    "unlabeled_reason",
    "model",
    "prompt_template",
    "template_sha256",
    "n_copies",
    "n_repos",
    "n_fork_repos",
    "total_stars",
    "max_stars",
    "top_repo",
    "top_repo_is_fork",
    "max_stars_nonfork",
    "top_repo_nonfork",
    "stars_missing",
    "commit_sha",
    "sha_status",
]
COUNT_COLUMNS = [
    "label",
    "origin",
    "stratum",
    "n_contents",
    "n_skill_copies",
    "n_repos",
    "corrected_n_contents",
    "ci95_low",
    "ci95_high",
    "agent_precision",
    "agent_precision_ci95_low",
    "agent_precision_ci95_high",
    "agent_recall",
]
RANKING_COLUMNS = [
    "rank",
    "content_sha",
    "item_id",
    "skill_id",
    "origin",
    "max_stars_nonfork",
    "top_repo_nonfork",
    "top_repo_url",
    "n_repos",
    "n_fork_repos",
    "total_stars",
    "skill_url",
    "content_path",
    "commit_sha",
    "sha_status",
]
POPULARITY_COLUMNS = LABEL_COLUMNS[12:22]


def final_labels(
    meta: pd.DataFrame,
    validated: set[str],
    decisions: pd.DataFrame,
    agent_sheet: pd.DataFrame,
    agent_labels: pd.DataFrame,
    conditions: dict,
    manual: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One row per candidate with its final label and origin (FR-012).

    `manual` (item_id, label, comment) labels only items the agent left without a valid label;
    a manual label for a validated or agent-labeled item is an error, so origins never overlap.
    """
    final = decisions.set_index("item_id")["final_decision"]
    sheet = agent_sheet.set_index("item_id")
    labels = agent_labels.set_index("item_id")
    manual = (
        manual.set_index("item_id")
        if manual is not None
        else pd.DataFrame(columns=["label", "comment"])
    )
    _check_manual(manual, set(meta["item_id"]), validated, labels)
    rows = []
    for m in meta.itertuples(index=False):
        row = {
            "content_sha": m.content_sha,
            "item_id": m.item_id,
            "skill_id": m.skill_id,
            "stratum": m.stratum,
            "final_label": "",
            "origin": "unlabeled",
            "agent_label": "",
            "comment": "",
            "unlabeled_reason": "",
            **conditions,
            "commit_sha": "",
            "sha_status": SHA_STATUS,
        }
        if m.item_id in validated:
            row |= {
                "origin": "validated",
                "final_label": final.get(m.item_id, ""),
                "agent_label": sheet.at[m.item_id, "decision"] if m.item_id in sheet.index else "",
                "comment": sheet.at[m.item_id, "comment"] if m.item_id in sheet.index else "",
            }
        elif m.item_id in labels.index and labels.at[m.item_id, "status"] == "ok":
            label = labels.at[m.item_id, "agent_label"]
            row |= {
                "origin": "agent_only",
                "final_label": label,
                "agent_label": label,
                "comment": labels.at[m.item_id, "comment"],
            }
        elif m.item_id in manual.index:
            row |= {
                "origin": "manual",
                "final_label": manual.at[m.item_id, "label"],
                "comment": manual.at[m.item_id, "comment"],
            }
        else:
            reason = labels.at[m.item_id, "last_reason"] if m.item_id in labels.index else ""
            row["unlabeled_reason"] = reason or "not labeled yet (pending)"
        rows.append(row)
    return pd.DataFrame(rows)


def _check_manual(
    manual: pd.DataFrame, known_ids: set[str], validated: set[str], labels: pd.DataFrame
) -> None:
    problems = []
    if manual.index.duplicated().any():
        problems.append(
            f"duplicated item_id: {sorted(set(manual.index[manual.index.duplicated()]))}"
        )
    for item_id, row in manual.iterrows():
        if item_id not in known_ids:
            problems.append(f"{item_id}: not a candidate")
        elif item_id in validated:
            problems.append(f"{item_id}: already validated")
        elif item_id in labels.index and labels.at[item_id, "status"] == "ok":
            problems.append(f"{item_id}: already labeled by the agent")
        if row["label"] not in LABELS:
            problems.append(f"{item_id}: invalid label {row['label']!r}")
        if not str(row["comment"]).strip():
            problems.append(f"{item_id}: comment is required")
    if problems:
        raise StageError("manual_labels.csv: " + "; ".join(problems))


def popularity(population: pd.DataFrame, repos: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-content popularity from its `SKILL.md` copies (research R9) and the copies table."""
    copies = population[population["filename"] == "SKILL.md"][["content_sha", "repo_full_name"]]
    meta = repos.rename(columns={"full_name": "repo_full_name"})[
        ["repo_full_name", "stars", "is_fork"]
    ]
    joined = copies.merge(meta, on="repo_full_name", how="left")
    joined["stars_missing"] = joined["stars"].isna()
    joined["stars"] = joined["stars"].fillna(0).astype(int)
    joined["is_fork"] = joined["is_fork"].fillna(0).astype(bool)
    by_repo = joined.drop_duplicates(["content_sha", "repo_full_name"])
    ordered = by_repo.sort_values(
        ["content_sha", "stars", "repo_full_name"], ascending=[True, False, True]
    )
    top = ordered.groupby("content_sha").first()
    nonfork = ordered[~ordered["is_fork"]].groupby("content_sha").first()
    per = pd.DataFrame(
        {
            "n_copies": joined.groupby("content_sha").size(),
            "n_repos": by_repo.groupby("content_sha").size(),
            "n_fork_repos": by_repo.groupby("content_sha")["is_fork"].sum().astype(int),
            "total_stars": by_repo.groupby("content_sha")["stars"].sum(),
            "max_stars": top["stars"],
            "top_repo": top["repo_full_name"],
            "top_repo_is_fork": top["is_fork"],
            "max_stars_nonfork": nonfork["stars"],
            "top_repo_nonfork": nonfork["repo_full_name"],
            "stars_missing": joined.groupby("content_sha")["stars_missing"].any(),
        }
    )
    per["max_stars_nonfork"] = per["max_stars_nonfork"].fillna(0).astype(int)
    per["top_repo_nonfork"] = per["top_repo_nonfork"].fillna("")
    return per.reset_index(), by_repo[["content_sha", "repo_full_name"]]


def primary_ranking(df: pd.DataFrame, content_dir: Path | None = None) -> pd.DataFrame:
    """Final `primary` skills by popularity (FR-016): stars desc, repos desc, hash asc.

    `content_path` points to `<content_dir>/<item_id>.md` (written by `write_primary_contents`).
    """
    primary = df[df["final_label"] == "primary"].sort_values(
        ["max_stars_nonfork", "n_repos", "content_sha"], ascending=[False, False, True]
    )
    out = primary.assign(
        rank=range(1, len(primary) + 1),
        top_repo_url=["https://github.com/" + r if r else "" for r in primary["top_repo_nonfork"]],
        skill_url=[github_link(s) for s in primary["skill_id"]],
        content_path=[
            str(content_dir / f"{i}.md") if content_dir else "" for i in primary["item_id"]
        ],
    )
    return out[RANKING_COLUMNS].reset_index(drop=True)


def write_primary_contents(ranking: pd.DataFrame, index: CandidateIndex, out: Path) -> None:
    """Full SKILL.md text of every primary in one folder; stale files from earlier runs go."""
    out.mkdir(parents=True, exist_ok=True)
    keep = {f"{i}.md" for i in ranking["item_id"]}
    for old in out.glob("*.md"):
        if old.name not in keep:
            old.unlink()
    for item_id in ranking["item_id"]:
        (out / f"{item_id}.md").write_text(index.get(item_id)["content"])


def _conditional(errors: pd.DataFrame) -> dict[str, dict[str, float]]:
    """P(final = c | agent = a) from validated items; identity when `a` was never predicted."""
    table = {}
    for a in LABELS:
        sub = errors[errors["agent_label"] == a]
        table[a] = (
            {c: float((sub["final_label"] == c).mean()) for c in LABELS}
            if len(sub)
            else {c: float(c == a) for c in LABELS}
        )
    return table


def _correct(agent_counts: dict[str, int], table: dict) -> dict[str, float]:
    return {c: sum(n * table[a][c] for a, n in agent_counts.items()) for c in LABELS}


def corrected_counts(df: pd.DataFrame, error_items: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """Counts corrected for misclassification with bootstrap 95% intervals (research R8).

    Validated and manual items count as known; agent-only items are redistributed per stratum with
    P(final | agent) from that stratum's validated items. Keys: (label, stratum | "all").
    """
    rng = np.random.default_rng(seed)
    known = df[df["origin"].isin(["validated", "manual"])]
    agent = df[df["origin"] == "agent_only"]

    def estimate(errors_by_stratum: dict[str, pd.DataFrame]) -> dict:
        out = {}
        for s in STRATA:
            n_agent = agent[agent["stratum"] == s]["final_label"].value_counts().to_dict()
            fixed = _correct(n_agent, _conditional(errors_by_stratum[s]))
            base = known[known["stratum"] == s]["final_label"].value_counts()
            for c in LABELS:
                out[(c, s)] = fixed[c] + int(base.get(c, 0))
        for c in LABELS:
            out[(c, "all")] = sum(out[(c, s)] for s in STRATA)
        return out

    by_stratum = {s: error_items[error_items["stratum"] == s] for s in STRATA}
    point = estimate(by_stratum)
    replicates = []
    for _ in range(n_boot):
        sample = {
            s: e.iloc[rng.integers(0, len(e), len(e))] if len(e) else e
            for s, e in by_stratum.items()
        }
        replicates.append(estimate(sample))
    result = {}
    for key, value in point.items():
        values = np.array([r[key] for r in replicates])
        low, high = np.percentile(values, [2.5, 97.5]) if n_boot else (value, value)
        result[key] = {
            "point": round(value, 6),
            "low": round(float(low), 6),
            "high": round(float(high), 6),
        }
    return result


def counts(
    df: pd.DataFrame, copies: pd.DataFrame, agent_error: dict, corrected: dict
) -> pd.DataFrame:
    """Counts per label x origin x stratum with the agent's error attached (FR-013, SC-006)."""
    rows = []
    for label in LABELS:
        for origin in ("validated", "agent_only", "manual", "all"):
            for stratum in (*STRATA, "all"):
                sub = df[df["final_label"] == label]
                if origin != "all":
                    sub = sub[sub["origin"] == origin]
                if stratum != "all":
                    sub = sub[sub["stratum"] == stratum]
                repos = copies[copies["content_sha"].isin(sub["content_sha"])]
                row = dict.fromkeys(COUNT_COLUMNS[6:])
                row |= {
                    "label": label,
                    "origin": origin,
                    "stratum": stratum,
                    "n_contents": len(sub),
                    "n_skill_copies": int(sub["n_copies"].fillna(0).sum()),
                    "n_repos": repos["repo_full_name"].nunique(),
                }
                if origin == "all" and (label, stratum) in corrected:
                    c = corrected[(label, stratum)]
                    row |= {
                        "corrected_n_contents": c["point"],
                        "ci95_low": c["low"],
                        "ci95_high": c["high"],
                    }
                if origin in ("agent_only", "all"):
                    block = agent_error.get("overall" if stratum == "all" else stratum)
                    per = block["per_class"][label] if block else None
                    if per:
                        low, high = per["precision_ci95"]
                        row |= {
                            "agent_precision": per["precision"],
                            "agent_precision_ci95_low": low,
                            "agent_precision_ci95_high": high,
                            "agent_recall": per["recall"],
                        }
                rows.append(row)
    return pd.DataFrame(rows, columns=COUNT_COLUMNS)


def _read(path: Path, hint: str) -> pd.DataFrame:
    if not path.exists():
        raise StageError(f"{path} missing: run {hint} first")
    return pd.read_csv(path, keep_default_na=False)


def _population_copies(path: Path, shas: set[str]) -> pd.DataFrame:
    parts = [
        chunk[chunk["content_sha"].isin(shas)]
        for chunk in pd.read_csv(
            path,
            usecols=["repo_full_name", "content_sha", "filename"],
            dtype=str,
            keep_default_na=False,
            chunksize=500_000,
        )
    ]
    return pd.concat(parts, ignore_index=True)


def add_arguments(parser) -> None:
    parser.add_argument("--bootstrap", type=int, default=2000, help="bootstrap resamples")
    parser.add_argument("--seed", type=int, default=None)


def run(ctx: StageContext) -> None:
    interim, processed = ctx.layer("interim"), ctx.layer("processed")
    validation = interim / "validation" / "skills"
    al = interim / "agent_labels"
    paths = {
        "candidates": interim / "skill_candidates.jsonl",
        "items": validation / "items.csv",
        "agent_sheet": validation / "agent.csv",
        "decisions": processed / "skill_decisions.csv",
        "labels": al / "labels.csv",
        "manifest": al / "run_manifest.json",
        "population": interim / "population.csv",
        "error_items": processed / "agent_error_items.csv",
        "error": processed / "agent_error.json",
    }
    manual_path = interim / "manual_labels.csv"
    manual = _read(manual_path, "") if manual_path.exists() else None
    if not paths["candidates"].exists():
        raise StageError("skill_candidates.jsonl missing: run feature 001 stage 2 first")
    index = CandidateIndex(paths["candidates"])
    meta = pd.DataFrame(
        [
            {"item_id": i, **{k: v for k, v in m.items() if k != "chars"}}
            for i, m in index.meta.items()
        ]
    ).sort_values("content_sha", ignore_index=True)
    validated = set(_read(paths["items"], "stage 3")["item_id"])
    manifest = json.loads(paths["manifest"].read_text()) if paths["manifest"].exists() else None
    if manifest is None:
        raise StageError("run_manifest.json missing: run 6_label_remaining_candidates.py first")
    conditions = {
        "model": manifest["model"],
        "prompt_template": Path(manifest["prompt_template"]).name,
        "template_sha256": manifest["template_sha256"],
    }
    df = final_labels(
        meta,
        validated,
        _read(paths["decisions"], "stage 4"),
        _read(paths["agent_sheet"], "stage 3"),
        _read(paths["labels"], "stage 6"),
        conditions,
        manual,
    )
    population = _population_copies(paths["population"], set(df["content_sha"]))
    with connect_ro(ctx.settings.paths.database) as conn:
        repo_meta = repos_by_name(conn, sorted(set(population["repo_full_name"])))
    per_content, copies = popularity(population, repo_meta)
    df = df.merge(per_content, on="content_sha", how="left")
    for column in (
        "n_copies",
        "n_repos",
        "n_fork_repos",
        "total_stars",
        "max_stars",
        "max_stars_nonfork",
    ):
        df[column] = df[column].fillna(0).astype(int)
    for column in ("top_repo", "top_repo_nonfork"):
        df[column] = df[column].fillna("")
    for column in ("top_repo_is_fork", "stars_missing"):
        df[column] = df[column].fillna(False).astype(bool)
    df = df[LABEL_COLUMNS]

    error_items = _read(paths["error_items"], "stage 5")
    agent_error = json.loads(paths["error"].read_text())
    seed = ctx.args.seed if ctx.args.seed is not None else ctx.settings.validation.seed
    corrected = corrected_counts(df, error_items, ctx.args.bootstrap, seed)
    outputs = {
        "rq1_labels.csv": df,
        "rq1_counts.csv": counts(df, copies, agent_error, corrected),
        "primary_ranking.csv": primary_ranking(df, processed / "primary"),
    }
    write_primary_contents(outputs["primary_ranking.csv"], index, processed / "primary")
    ctx.counts["processed"] = len(df)
    ctx.counts |= df["origin"].value_counts().to_dict()
    params = {"seed": seed, "n_boot": ctx.args.bootstrap, **conditions}
    for name, frame in outputs.items():
        write_csv(frame, processed / name)
        write_provenance(
            processed / name,
            stage=ctx.name,
            params=params,
            inputs=list(paths.values()) + ([manual_path] if manual is not None else []),
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    ctx.log.info(
        "labels by origin=%s primary=%d",
        df["origin"].value_counts().to_dict(),
        len(outputs["primary_ranking.csv"]),
    )
