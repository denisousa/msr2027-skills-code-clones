"""Curation of the primary skills (stage 8, feature 005).

Applies the researcher's manual exclusions (a hand-edited CSV, Constitution VI), finds
near-duplicate skills by the Jaccard index of their word sets, keeps one representative per
group (most stars, then smallest `item_id`), and writes one decision per skill plus the list of
kept skills read by the coding sheets (stage 9) and by feature 004 (stage 10).
"""

import itertools
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from dupskills.cli import StageContext, StageError
from dupskills.io import write_csv, write_json, write_provenance

INDEX_RELATIVE = Path("all_62_primary") / "_index.csv"
RANKING_RELATIVE = Path("primary_ranking.csv")
OUT_RELATIVE = Path("curation")

MANUAL_REASONS = ("too_short", "empty_sections", "non_english")
REPRESENTATIVE_RULE = "max_stars_then_min_item_id"

FRONTMATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n?", re.DOTALL)
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\([^)\s]+[^)]*\)")
WORD = re.compile(r"\w+")

INDEX_COLUMNS = ["n", "file", "item_id", "repo", "path", "origin", "stars", "link"]
REASON_COLUMNS = ["item_id", "n", "reason", "source", "comment", "representative_item_id"]
PAIR_COLUMNS = ["item_id_a", "n_a", "item_id_b", "n_b", "jaccard", "at_or_above_threshold"]
GROUP_COLUMNS = ["group_id", "members", "members_n", "representative_item_id", "rule", "note"]
DECISION_COLUMNS = [
    "n", "item_id", "skill", "repo", "path", "link", "origin", "commit_sha", "sha_status",
    "stars", "body_chars", "links", "decision", "reasons", "reason_sources", "comment",
    "group_id", "representative_item_id", "max_similarity", "max_similarity_item_id",
]  # fmt: skip
KEPT_COLUMNS = ["n", "item_id", "skill", "repo", "path", "link", "file", "origin", "stars"]


# --- body and metrics --------------------------------------------------------------------


def skill_name(file: str) -> str:
    """`18_componentize_skill-09a1c2b8c228.md` -> `componentize`."""
    return file.split("_", 1)[1].rsplit("_skill-", 1)[0]


def body(text: str) -> str:
    """Text without a leading `---`-delimited YAML frontmatter, stripped of outer whitespace."""
    return FRONTMATTER.sub("", text, count=1).strip()


def link_count(text: str) -> int:
    """Inline Markdown links `[text](target)`, image links included."""
    return len(MARKDOWN_LINK.findall(text))


def words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def load_skills(index_path: Path) -> pd.DataFrame:
    index = pd.read_csv(index_path, keep_default_na=False)
    missing = set(INDEX_COLUMNS) - set(index.columns)
    if missing:
        raise StageError(f"{index_path} lacks columns {sorted(missing)}")
    skills = index[INDEX_COLUMNS].copy()
    texts = [(index_path.parent / f).read_text(encoding="utf-8") for f in skills["file"]]
    skills["skill"] = skills["file"].map(skill_name)
    skills["body"] = [body(t) for t in texts]
    skills["body_chars"] = skills["body"].str.len()
    skills["links"] = skills["body"].map(link_count)
    return skills.sort_values("n", ignore_index=True)


def join_commit_fields(skills: pd.DataFrame, ranking_path: Path) -> pd.DataFrame:
    """Add `commit_sha` and `sha_status` from the primary ranking of stage 7."""
    ranking = pd.read_csv(ranking_path, keep_default_na=False, dtype=str)
    missing = sorted(set(skills["item_id"]) - set(ranking["item_id"]))
    if missing:
        raise StageError(
            f"{len(missing)} primary skills missing from {ranking_path} (re-run stage 7): "
            + ", ".join(missing)
        )
    fields = ranking[["item_id", "commit_sha", "sha_status"]].drop_duplicates("item_id")
    return skills.merge(fields, on="item_id", how="left")


# --- manual exclusions -------------------------------------------------------------------


def load_manual_exclusions(path: Path, skills: pd.DataFrame) -> pd.DataFrame:
    """Validated researcher decisions as reason rows (`source = manual`)."""
    manual = pd.read_csv(path, keep_default_na=False, dtype={"n": int})
    expected = ["item_id", "n", "reason", "comment"]
    if list(manual.columns) != expected:
        raise StageError(f"{path}: columns must be {expected}, found {list(manual.columns)}")
    n_of = skills.set_index("item_id")["n"]
    for line, row in enumerate(manual.itertuples(index=False), start=2):
        if row.reason not in MANUAL_REASONS:
            raise StageError(f"{path}:{line}: reason {row.reason!r} not in {MANUAL_REASONS}")
        if row.item_id not in n_of.index:
            raise StageError(f"{path}:{line}: unknown item_id {row.item_id}")
        if n_of[row.item_id] != row.n:
            raise StageError(
                f"{path}:{line}: n {row.n} does not match {row.item_id} (n {n_of[row.item_id]})"
            )
    return manual.assign(source="manual", representative_item_id="")[REASON_COLUMNS]


# --- similarity and groups ---------------------------------------------------------------


def similarity_pairs(skills: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Jaccard index of the word sets of every unordered pair, ordered by `n`."""
    ordered = skills.sort_values("n")
    sets = [(r.item_id, r.n, words(r.body)) for r in ordered.itertuples(index=False)]
    rows = []
    for (ia, na, wa), (ib, nb, wb) in itertools.combinations(sets, 2):
        union = len(wa | wb)
        score = len(wa & wb) / union if union else 0.0
        rows.append((ia, na, ib, nb, score, score >= threshold))
    return pd.DataFrame(rows, columns=PAIR_COLUMNS)


def _components(ids: list[str], edges: pd.DataFrame) -> list[list[str]]:
    """Connected components (size >= 1) of `ids` over the given edges."""
    position = {item_id: i for i, item_id in enumerate(ids)}
    rows = edges["item_id_a"].map(position).to_numpy()
    cols = edges["item_id_b"].map(position).to_numpy()
    graph = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(ids), len(ids)))
    _, labels = connected_components(graph, directed=False)
    groups: dict[int, list[str]] = {}
    for item_id, label in zip(ids, labels, strict=True):
        groups.setdefault(label, []).append(item_id)
    return list(groups.values())


def near_duplicate_groups(
    skills: pd.DataFrame, pairs: pd.DataFrame, manual_ids: set[str]
) -> pd.DataFrame:
    """Groups of two or more skills at or above the threshold (research R6).

    Components are built among the skills without a manual exclusion; a manually excluded skill
    with an edge to one of them joins the component of its most similar neighbour, without
    taking part in the choice of the representative. Manually excluded skills linked only to
    each other form `manual_only` groups without a representative.
    """
    edges = pairs[pairs["at_or_above_threshold"]]
    info = skills.set_index("item_id")
    free = [i for i in info.sort_values("n").index if i not in manual_ids]
    free_edges = edges[edges["item_id_a"].isin(free) & edges["item_id_b"].isin(free)]
    component_of = {}
    members: list[list[str]] = []
    for component in _components(free, free_edges):
        for item_id in component:
            component_of[item_id] = len(members)
        members.append(component)

    loose = []
    for item_id in info.sort_values("n").index.intersection(list(manual_ids)):
        mine = edges[(edges["item_id_a"] == item_id) | (edges["item_id_b"] == item_id)]
        other = mine["item_id_b"].where(mine["item_id_a"] == item_id, mine["item_id_a"])
        linked = mine.assign(other=other)[other.isin(component_of)]
        if linked.empty:
            loose.append(item_id)
        else:
            best = linked.sort_values("jaccard", ascending=False).iloc[0]["other"]
            members[component_of[best]].append(item_id)

    manual_edges = edges[edges["item_id_a"].isin(loose) & edges["item_id_b"].isin(loose)]
    manual_only = [c for c in _components(loose, manual_edges) if len(c) > 1] if loose else []

    rows = []
    for component, note in [(c, "") for c in members] + [(c, "manual_only") for c in manual_only]:
        if len(component) < 2:
            continue
        ordered = info.loc[component].sort_values("n")
        candidates = ordered.drop(index=[i for i in component if i in manual_ids])
        representative = ""
        if not candidates.empty:
            ranked = candidates.reset_index().sort_values(
                ["stars", "item_id"], ascending=[False, True]
            )
            representative = ranked.iloc[0]["item_id"]
        rows.append(
            {
                "min_n": int(ordered["n"].min()),
                "members": ";".join(ordered.index),
                "members_n": ";".join(str(n) for n in ordered["n"]),
                "representative_item_id": representative,
                "rule": REPRESENTATIVE_RULE,
                "note": note,
            }
        )
    groups = pd.DataFrame(rows, columns=["min_n", *GROUP_COLUMNS[1:]]).sort_values("min_n")
    groups.insert(0, "group_id", [f"g{i:02d}" for i in range(1, len(groups) + 1)])
    return groups[GROUP_COLUMNS].reset_index(drop=True)


def _jaccard(pairs: pd.DataFrame, a: str, b: str) -> float:
    hit = pairs[
        ((pairs["item_id_a"] == a) & (pairs["item_id_b"] == b))
        | ((pairs["item_id_a"] == b) & (pairs["item_id_b"] == a))
    ]
    return float(hit["jaccard"].iloc[0])


def similarity_reasons(
    skills: pd.DataFrame, groups: pd.DataFrame, pairs: pd.DataFrame, manual_ids: set[str]
) -> pd.DataFrame:
    """`near_duplicate` rows for every group member other than its representative."""
    n_of = skills.set_index("item_id")["n"]
    rows = []
    for group in groups.itertuples(index=False):
        representative = group.representative_item_id
        if not representative:
            continue
        rep_n = int(n_of[representative])
        for item_id in group.members.split(";"):
            if item_id == representative:
                continue
            score = _jaccard(pairs, item_id, representative)
            rows.append(
                {
                    "item_id": item_id,
                    "n": int(n_of[item_id]),
                    "reason": "near_duplicate",
                    "source": "similarity",
                    "comment": f"copy of {rep_n:02d} (Jaccard {score:.3f}); "
                    f"{rep_n:02d} has the most stars",
                    "representative_item_id": representative,
                }
            )
    return pd.DataFrame(rows, columns=REASON_COLUMNS)


# --- decisions, kept list, summary -------------------------------------------------------


def decide(
    skills: pd.DataFrame, reasons: pd.DataFrame, groups: pd.DataFrame, pairs: pd.DataFrame
) -> pd.DataFrame:
    """One row per skill: decision, reasons with sources, group, and similarity evidence."""
    group_of = {
        item_id: g.group_id
        for g in groups.itertuples(index=False)
        for item_id in g.members.split(";")
    }
    both = pd.concat(
        [
            pairs.rename(columns={"item_id_a": "item_id", "item_id_b": "other"}),
            pairs.rename(columns={"item_id_b": "item_id", "item_id_a": "other"}),
        ]
    )
    best = both.sort_values(["jaccard", "other"], ascending=[False, True]).drop_duplicates(
        "item_id"
    )
    best = best.set_index("item_id")
    ordered = reasons.sort_values(["item_id", "reason"])
    by_item = ordered.groupby("item_id")

    representatives = ordered[ordered["representative_item_id"] != ""]
    text_fields = {
        "reasons": by_item["reason"].agg(";".join).to_dict(),
        "reason_sources": by_item["source"].agg(";".join).to_dict(),
        "comment": by_item["comment"].agg(";".join).to_dict(),
        "representative_item_id": representatives.groupby("item_id")["representative_item_id"]
        .first()
        .to_dict(),
        "group_id": group_of,
        "max_similarity_item_id": best["other"].to_dict(),
    }
    out = skills.sort_values("n").copy()
    for column, values in text_fields.items():
        out[column] = [values.get(item_id, "") for item_id in out["item_id"]]
    out["decision"] = np.where(out["reasons"] != "", "excluded", "kept")
    out["max_similarity"] = out["item_id"].map(best["jaccard"]).round(6)
    for column in ("commit_sha", "sha_status"):
        if column not in out:
            out[column] = ""
    return out[DECISION_COLUMNS].reset_index(drop=True)


def kept_skills(decisions: pd.DataFrame, skills: pd.DataFrame) -> pd.DataFrame:
    kept = decisions.loc[decisions["decision"] == "kept", ["item_id"]]
    return kept.merge(skills, on="item_id").sort_values("n")[KEPT_COLUMNS].reset_index(drop=True)


def summary(
    decisions: pd.DataFrame,
    reasons: pd.DataFrame,
    pairs: pd.DataFrame,
    groups: pd.DataFrame,
    threshold: float,
) -> dict:
    manual_ids = set(reasons.loc[reasons["source"] == "manual", "item_id"])
    free = pairs[~pairs["item_id_a"].isin(manual_ids) & ~pairs["item_id_b"].isin(manual_ids)]

    def closest(frame: pd.DataFrame, ascending: bool) -> dict | None:
        if frame.empty:
            return None
        row = frame.sort_values("jaccard", ascending=ascending).iloc[0]
        return {"jaccard": round(float(row["jaccard"]), 6), "n_a": int(row["n_a"]),
                "n_b": int(row["n_b"])}  # fmt: skip

    counts = reasons.groupby(["reason", "source"])["item_id"].nunique()
    return {
        "near_duplicate_threshold": threshold,
        "total": len(decisions),
        "kept": int((decisions["decision"] == "kept").sum()),
        "excluded": int((decisions["decision"] == "excluded").sum()),
        "reason_counts": [
            {"reason": reason, "source": source, "skills": int(count)}
            for (reason, source), count in counts.items()
        ],
        "closest_below": closest(free[~free["at_or_above_threshold"]], ascending=False),
        "closest_above": closest(free[free["at_or_above_threshold"]], ascending=True),
        "groups": groups.to_dict(orient="records"),
    }


# --- stage -------------------------------------------------------------------------------


def add_arguments(parser) -> None:
    del parser  # no stage-specific options


def run(ctx: StageContext) -> None:
    settings = ctx.settings.curation
    index_path = ctx.layer("interim") / INDEX_RELATIVE
    ranking_path = ctx.layer("processed") / RANKING_RELATIVE
    manual_path = settings.manual_exclusions
    for path in (index_path, ranking_path, manual_path):
        if not path.exists():
            raise StageError(f"{path} missing")

    skills = join_commit_fields(load_skills(index_path), ranking_path)
    manual = load_manual_exclusions(manual_path, skills)
    manual_ids = set(manual["item_id"])
    threshold = settings.near_duplicate_threshold
    pairs = similarity_pairs(skills, threshold)
    groups = near_duplicate_groups(skills, pairs, manual_ids)
    reasons = pd.concat(
        [manual, similarity_reasons(skills, groups, pairs, manual_ids)], ignore_index=True
    ).sort_values(["n", "reason"], ignore_index=True)
    decisions = decide(skills, reasons, groups, pairs)
    kept = kept_skills(decisions, skills)
    report = summary(decisions, reasons, pairs, groups, threshold)

    ctx.counts["processed"] = len(skills)
    ctx.counts["kept"] = len(kept)
    ctx.counts["excluded"] = report["excluded"]
    out = ctx.layer("processed") / OUT_RELATIVE
    outputs = {
        "curation_decisions.csv": decisions,
        "curation_reasons.csv": reasons,
        "similarity_pairs.csv": pairs.assign(jaccard=pairs["jaccard"].round(6)),
        "near_duplicate_groups.csv": groups,
        "kept_skills.csv": kept,
    }
    params = {"near_duplicate_threshold": threshold, "representative_rule": REPRESENTATIVE_RULE}
    inputs = [index_path, ranking_path, manual_path, *(index_path.parent / skills["file"])]
    for name, frame in outputs.items():
        write_csv(frame, out / name)
    write_json(report, out / "curation_summary.json")
    for name in [*outputs, "curation_summary.json"]:
        write_provenance(
            out / name,
            stage=ctx.name,
            params=params,
            inputs=inputs,
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    ctx.log.info("kept=%d excluded=%d groups=%d", len(kept), report["excluded"], len(groups))
