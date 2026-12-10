"""Stage 5: the agent's error on the human-validated sample (feature 003, FR-011).

Compares the agent reviewer's labels with the final validated labels of the 380 items; the
estimate is attached to every result that uses agent-only labels (Constitution VI).
"""

import hashlib
import math
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

from dupskills.cli import StageContext, StageError
from dupskills.io import write_csv, write_json, write_provenance

LABELS = ("not_relevant", "secondary", "primary")
Z95 = 1.96


def wilson(k: int, n: int, z: float = Z95) -> tuple[float | None, float | None]:
    """Wilson score interval for a proportion k/n."""
    if n == 0:
        return None, None
    p = k / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    denominator = 1 + z * z / n
    return (centre - margin) / denominator, min(1.0, (centre + margin) / denominator)


def _ratio(k: int, n: int) -> float | None:
    return k / n if n else None


def _block(df: pd.DataFrame) -> dict:
    matrix = confusion_matrix(df["final_label"], df["agent_label"], labels=list(LABELS))
    per_class = {}
    for i, label in enumerate(LABELS):
        hit, n_agent, n_final = int(matrix[i, i]), int(matrix[:, i].sum()), int(matrix[i].sum())
        per_class[label] = {
            "precision": _ratio(hit, n_agent),
            "precision_ci95": list(wilson(hit, n_agent)),
            "recall": _ratio(hit, n_final),
            "recall_ci95": list(wilson(hit, n_final)),
            "n_agent": n_agent,
            "n_final": n_final,
        }
    ordinal = {label: i for i, label in enumerate(LABELS)}
    return {
        "n": len(df),
        "confusion": matrix.tolist(),
        "accuracy": float((df["final_label"] == df["agent_label"]).mean()),
        "kappa": float(cohen_kappa_score(df["final_label"], df["agent_label"])),
        "kappa_linear": float(
            cohen_kappa_score(
                df["final_label"].map(ordinal), df["agent_label"].map(ordinal), weights="linear"
            )
        ),
        "per_class": per_class,
    }


def error_estimate(df: pd.DataFrame) -> dict:
    """Overall and per-stratum blocks from columns `stratum`, `final_label`, `agent_label`."""
    result = {"labels": list(LABELS), "overall": _block(df)}
    for stratum, group in df.groupby("stratum", sort=True):
        result[stratum] = _block(group)
    return result


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(ctx: StageContext) -> None:
    validation = ctx.layer("interim") / "validation" / "skills"
    paths = {
        "items": validation / "items.csv",
        "agent": validation / "agent.csv",
        "decisions": ctx.layer("processed") / "skill_decisions.csv",
    }
    for name, path in paths.items():
        if not path.exists():
            raise StageError(f"{path} missing ({name}): run stages 3-4 of feature 001 first")
    items = pd.read_csv(paths["items"], keep_default_na=False)[["item_id", "stratum"]]
    agent = pd.read_csv(paths["agent"], keep_default_na=False)[["item_id", "decision"]]
    decisions = pd.read_csv(paths["decisions"], keep_default_na=False)
    df = items.merge(agent.rename(columns={"decision": "agent_label"}), on="item_id", how="left")
    df = df.merge(
        decisions[["item_id", "final_decision"]].rename(columns={"final_decision": "final_label"}),
        on="item_id",
        how="left",
    )
    missing = df[(df["agent_label"].fillna("") == "") | (df["final_label"].fillna("") == "")]
    if not missing.empty:
        raise StageError(f"{len(missing)} validated items lack an agent or final label")
    df["match"] = df["agent_label"] == df["final_label"]
    df = df.sort_values("item_id", ignore_index=True)

    template = ctx.settings.agent_labeling.prompt_template
    estimate = {
        "model": ctx.settings.validation.agent_model,
        "template_sha256": sha256_file(template),
        **error_estimate(df),
    }
    out = ctx.layer("processed")
    ctx.counts["processed"] = len(df)
    write_csv(
        df[["item_id", "stratum", "agent_label", "final_label", "match"]],
        out / "agent_error_items.csv",
    )
    write_json(estimate, out / "agent_error.json")
    for name in ("agent_error_items.csv", "agent_error.json"):
        write_provenance(
            out / name,
            stage=ctx.name,
            params={"labels": list(LABELS)},
            inputs=[*paths.values(), template],
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    primary = estimate["overall"]["per_class"]["primary"]
    ctx.log.info(
        "agent accuracy=%.3f kappa=%.3f primary precision=%s recall=%s",
        estimate["overall"]["accuracy"],
        estimate["overall"]["kappa"],
        primary["precision"],
        primary["recall"],
    )
