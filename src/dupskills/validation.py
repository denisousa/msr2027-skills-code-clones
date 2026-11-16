"""Manual validation: sampling, reviewer sheets, consolidation, agreement (FR-006 – FR-011)."""

import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from scipy.stats import norm
from sklearn.metrics import cohen_kappa_score, confusion_matrix

from dupskills.cli import StageError
from dupskills.io import write_csv

# Ordered from least to most relevant (ordinal for weighted kappa).
DECISIONS = {
    "skill": ("not_relevant", "secondary", "primary"),
    "commit": ("not_duplication_related", "duplication_related"),
}
# Read-only columns shown to reviewers; kept out of items.csv. Missing ones are left blank.
DISPLAY_COLUMNS = ["item_id", "link", "content_path", "matched_terms", "matched_text"]
# The reviewer is identified by the sheet name (human.csv / agent.csv), not by a column.
SHEET_COLUMNS = [*DISPLAY_COLUMNS, "decision", "comment"]


# Two reviewers: a human author and an AI agent. The human's label is final on disagreement.
REVIEWERS = ("human", "agent")


@dataclass
class Consolidation:
    status: str  # waiting | done
    pending: dict[str, int] | None = None
    final: pd.DataFrame | None = None
    agreement: dict | None = None
    disagreements: pd.DataFrame | None = None


def sample_size(population: int, confidence: float, margin: float, p: float = 0.5) -> int:
    """Cochran's sample size with finite-population correction."""
    z = norm.ppf(1 - (1 - confidence) / 2)
    n0 = z**2 * p * (1 - p) / margin**2
    return min(population, math.ceil(n0 / (1 + (n0 - 1) / population)))


def allocate(counts: pd.Series, size: int) -> pd.Series:
    """Proportional allocation with largest remainders (ties broken by stratum name)."""
    exact = counts.sort_index() / counts.sum() * size
    alloc = exact.apply(math.floor)
    remainder = (exact - alloc).sort_values(ascending=False, kind="stable")
    alloc[remainder.index[: size - alloc.sum()]] += 1
    return alloc


def draw_sample(df: pd.DataFrame, strata_col: str, size: int, seed: int) -> pd.DataFrame:
    """Reproducible stratified sample, independent of the input row order."""
    df = df.sort_values("item_id", ignore_index=True)
    alloc = allocate(df[strata_col].value_counts(), size)
    parts = [
        group.sample(n=int(alloc[stratum]), random_state=seed)
        for stratum, group in df.groupby(strata_col)
    ]
    return pd.concat(parts).sort_values("item_id", ignore_index=True)


def build_sheets(items: pd.DataFrame, kind: str, out_dir: Path) -> None:
    """Write items.csv and blank human/agent sheets; never overwrite decisions."""
    items_path = out_dir / "items.csv"
    sheets = [out_dir / f"{reviewer}.csv" for reviewer in REVIEWERS]
    if any(s.exists() for s in sheets) and items_path.exists():
        existing = pd.read_csv(items_path, keep_default_na=False)["item_id"]
        if list(existing) != list(items["item_id"]):
            raise StageError(
                f"{items_path} differs from the new selection but reviewer sheets "
                "exist; move them away or keep the original parameters"
            )
    write_csv(items.drop(columns=DISPLAY_COLUMNS[2:], errors="ignore"), items_path)
    blank = items.reindex(columns=DISPLAY_COLUMNS, fill_value="").assign(decision="", comment="")
    for sheet in sheets:
        if not sheet.exists():
            write_csv(blank, sheet)


def read_sheet(path: Path, kind: str) -> pd.DataFrame:
    sheet = pd.read_csv(path, keep_default_na=False, dtype=str)
    if sheet["item_id"].duplicated().any():
        raise StageError(f"{path}: duplicate item_id values")
    sheet["decision"] = sheet["decision"].str.strip()
    unknown = set(sheet["decision"]) - set(DECISIONS[kind]) - {""}
    if unknown:
        raise StageError(
            f"{path}: unknown decision values {sorted(unknown)}; "
            f"allowed: {', '.join(DECISIONS[kind])}"
        )
    return sheet


def agreement(human: pd.Series, agent: pd.Series, kind: str) -> dict:
    labels = list(DECISIONS[kind])
    weights = "linear" if kind == "skill" else None
    kappa = cohen_kappa_score(human, agent, labels=labels, weights=weights)
    return {
        "kind": kind,
        "reviewers": list(REVIEWERS),
        "n_items": len(human),
        "n_agreements": int((human.values == agent.values).sum()),
        "kappa": None if math.isnan(kappa) else round(float(kappa), 4),
        "weights": weights,
        "confusion_matrix": {
            "labels": labels,
            "rows_human_cols_agent": confusion_matrix(human, agent, labels=labels).tolist(),
        },
    }


def consolidate(out_dir: Path, kind: str) -> Consolidation:
    """Combine the human and agent sheets; the human's label wins on disagreement."""
    human, agent = (read_sheet(out_dir / f"{reviewer}.csv", kind) for reviewer in REVIEWERS)
    if list(human["item_id"]) != list(agent["item_id"]):
        raise StageError("human.csv and agent.csv list different items")
    pending = {
        reviewer: int((sheet["decision"] == "").sum())
        for reviewer, sheet in zip(REVIEWERS, (human, agent), strict=True)
    }
    if any(pending.values()):
        return Consolidation("waiting", pending)

    final = human[DISPLAY_COLUMNS].assign(
        decision_human=human["decision"],
        decision_agent=agent["decision"].values,
        comment_human=human["comment"],
        comment_agent=agent["comment"].values,
    )
    stats = agreement(final["decision_human"], final["decision_agent"], kind)
    agree = final["decision_human"] == final["decision_agent"]
    final["final_decision"] = final["decision_human"]
    final["origin"] = agree.map({True: "agreement", False: "human_decision"})
    final.insert(1, "kind", kind)
    disagreements = final.loc[
        ~agree,
        [*DISPLAY_COLUMNS, "decision_human", "decision_agent", "comment_human", "comment_agent"],
    ]
    columns = ["item_id", "kind", "decision_human", "decision_agent", "final_decision", "origin"]
    return Consolidation("done", final=final[columns], agreement=stats, disagreements=disagreements)
