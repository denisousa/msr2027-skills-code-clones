"""Candidate projects, eligibility rules, ranking and pinning (004 FR-001 to FR-010).

The candidates are the projects holding a copy named exactly `SKILL.md` of a skill that 005 kept;
a copy of a skill excluded only as a near-duplicate joins through its group's representative
(005 FR-012). Rules run in a fixed order; the first failure is the reason and the rules after it
stay empty, except the two activity rules, which are evaluated together (FR-007). The last rule
(FR-007a, 2026-12-11) asks for commits in every 30-day interval of the before window.
"""

import hashlib
import shutil
from pathlib import Path

import pandas as pd

from dupskills.repos import repo_slug

# (rule column, reason when it fails), in evaluation order.
RULES = [
    ("rule_reachable", "unreachable"),
    ("rule_not_fork", "fork"),
    ("rule_has_source", "no_source"),
    ("rule_language_supported", "unsupported_language"),
    ("rule_adoption_known", "adoption_unknown"),
    ("rule_lifetime", "insufficient_before_history"),
    ("rule_full_interval", "no_full_interval"),
    ("rule_activity_before", "insufficient_activity_before"),
    ("rule_activity_after", "insufficient_activity_after"),
    ("rule_active_intervals_before", "inactive_before_intervals"),
]
RULE_COLUMNS = [rule for rule, _ in RULES]
CANDIDATE_COLUMNS = [
    "repo_full_name",
    "repo_slug",
    "url",
    "skill_item_ids",
    "skill_paths",
    "representative_item_ids",
    "label_origin",
    "language",
    "language_source",
    "language_code",
    "stars",
    "is_fork",
    *RULE_COLUMNS,
    "status",
    "reason",
    "rank",
]
ORIGIN_STRENGTH = {"validated": 3, "manual": 2, "agent_only": 1}


def _representatives(kept: pd.DataFrame, decisions: pd.DataFrame) -> dict[str, str]:
    """item_id -> the kept skill it counts as: itself, or its near-duplicate representative."""
    reps = {item: item for item in kept["item_id"]}
    near = decisions[
        (decisions["decision"] == "excluded")
        & (decisions["reasons"] == "near_duplicate")
        & (decisions["representative_item_id"] != "")
    ]
    reps |= dict(zip(near["item_id"], near["representative_item_id"], strict=True))
    return reps


def list_candidates(
    kept: pd.DataFrame,
    decisions: pd.DataFrame,
    labels: pd.DataFrame,
    copies: pd.DataFrame,
    repos_meta: pd.DataFrame,
    languages: dict[str, str],
    url_template: str,
    overrides: dict[str, str] | None = None,
) -> pd.DataFrame:
    """One row per project (status `listed`), sorted by name (FR-001).

    `overrides` maps a project to the main language the researcher found in its code, replacing
    the GitSkills language (`language_source = manual`, FR-013).
    """
    reps = _representatives(kept, decisions)
    chosen = labels[labels["item_id"].isin(reps)]
    not_primary = sorted(set(chosen.loc[chosen["final_label"] != "primary", "item_id"]))
    missing = sorted(set(reps) - set(chosen["item_id"]))
    if not_primary or missing:
        raise ValueError(f"curated skills not labeled primary: {not_primary + missing}")
    sha_item = dict(zip(chosen["content_sha"], chosen["item_id"], strict=True))
    sha_origin = dict(zip(chosen["content_sha"], chosen["origin"], strict=True))

    held = copies[copies["file_sha"].isin(sha_item)].copy()
    held["item_id"] = held["file_sha"].map(sha_item)
    held["representative"] = held["item_id"].map(reps)
    held["origin"] = held["file_sha"].map(sha_origin)
    held = held.sort_values(["repo_full_name", "item_id", "path"])

    rows = []
    for name, group in held.groupby("repo_full_name", sort=True):
        rows.append(
            {
                "repo_full_name": name,
                "skill_item_ids": ";".join(group["item_id"]),
                "skill_paths": ";".join(group["path"]),
                "representative_item_ids": ";".join(sorted(set(group["representative"]))),
                "label_origin": max(group["origin"], key=ORIGIN_STRENGTH.__getitem__),
            }
        )
    out = pd.DataFrame(rows, columns=["repo_full_name", "skill_item_ids", "skill_paths",
                                      "representative_item_ids", "label_origin"])  # fmt: skip
    meta = repos_meta.set_index("full_name")[["language", "stars", "is_fork"]]
    out = out.join(meta, on="repo_full_name")
    out["language"] = out["language"].fillna("").astype(str)
    overrides = overrides or {}
    unknown = sorted(set(overrides) - set(out["repo_full_name"]))
    if unknown:
        raise ValueError(f"language overrides for projects that are not candidates: {unknown}")
    manual = out["repo_full_name"].isin(overrides)
    out.loc[manual, "language"] = out.loc[manual, "repo_full_name"].map(overrides)
    out["language_source"] = manual.map({True: "manual", False: "gitskills"})
    out["language_code"] = out["language"].map(languages).fillna("")
    out["stars"] = out["stars"].astype("Int64")
    out["is_fork"] = out["is_fork"].fillna(0).astype(bool)
    out["repo_slug"] = out["repo_full_name"].map(repo_slug)
    out["url"] = [
        url_template.format(full_name=n, slug=s)
        for n, s in zip(out["repo_full_name"], out["repo_slug"], strict=True)
    ]
    for rule in RULE_COLUMNS:
        out[rule] = ""
    out["status"], out["reason"], out["rank"] = "listed", "", pd.NA
    out["rank"] = out["rank"].astype("Int64")
    return out[CANDIDATE_COLUMNS]


def pin_inputs(paths: list[Path], dest: Path) -> dict[str, dict[str, str]]:
    """Copy each input to `dest` and record its SHA-256 (FR-002, research R14)."""
    dest.mkdir(parents=True, exist_ok=True)
    pinned = {}
    for path in paths:
        target = dest / path.name
        shutil.copyfile(path, target)
        pinned[path.name] = {
            "source": str(path),
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        }
    return pinned


def _outcomes(
    cand: pd.Series, fact: pd.Series, min_commits: int, active_intervals: bool
) -> dict[str, bool]:
    """Every rule's outcome for one project, in order; later rules may be unevaluable."""
    known = bool(fact["adoption_sha"])
    return {
        "rule_reachable": bool(fact["reachable"]),
        "rule_not_fork": not bool(cand["is_fork"]),
        "rule_has_source": bool(fact["has_source"]),
        "rule_language_supported": bool(cand["language_code"]),
        "rule_adoption_known": known,
        "rule_lifetime": known
        and bool(float(fact["history_before_days"]) >= float(fact["skill_age_days"])),
        "rule_full_interval": known and int(fact["intervals_n"]) >= 1,
        "rule_activity_before": known and int(fact["commits_before"]) >= min_commits,
        "rule_activity_after": known and int(fact["commits_after"]) >= min_commits,
        "rule_active_intervals_before": known
        and (
            not active_intervals or int(fact["active_intervals_before"]) >= int(fact["intervals_n"])
        ),
    }


def apply_rules(
    candidates: pd.DataFrame,
    facts: pd.DataFrame,
    min_commits: int,
    active_intervals: bool = True,
) -> pd.DataFrame:
    """Fill the `rule_*` columns, `reason` and `status` (`eligible` or `excluded`).

    `active_intervals=False` passes FR-007a without checking it (the 2026-12-10 selection).
    """
    facts = facts.set_index("repo_full_name")
    out = candidates.copy()
    for rule in RULE_COLUMNS:
        out[rule] = out[rule].astype(object) if rule in out else ""
    out["status"], out["reason"] = "excluded", ""
    for i, cand in out.iterrows():
        fact = facts.loc[cand["repo_full_name"]]
        outcomes = _outcomes(cand, fact, min_commits, active_intervals)
        evaluated, reasons = {}, []
        for rule, reason in RULES:
            evaluated[rule] = outcomes[rule]
            if not outcomes[rule]:
                reasons.append(reason)
            # Stop at the first failure; the activity rules are evaluated together.
            if reasons and rule != "rule_activity_before":
                break
        for rule in RULE_COLUMNS:
            out.at[i, rule] = evaluated.get(rule, "")
        out.at[i, "reason"] = ";".join(reasons)
        out.at[i, "status"] = "excluded" if reasons else "eligible"
    return out


def rank_and_select(candidates: pd.DataFrame, facts: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """Rank eligible projects by stars, window commits, name; the first `top_n` are selected."""
    out = candidates.copy()
    commits = facts.set_index("repo_full_name")
    eligible = out[out["status"] == "eligible"].copy()
    eligible["_stars"] = eligible["stars"].fillna(-1).astype(int)
    eligible["_commits"] = [
        int(commits.loc[n, "commits_before"]) + int(commits.loc[n, "commits_after"])
        for n in eligible["repo_full_name"]
    ]
    eligible = eligible.sort_values(
        ["_stars", "_commits", "repo_full_name"], ascending=[False, False, True]
    )
    ranks = {name: k for k, name in enumerate(eligible["repo_full_name"], start=1)}
    out["rank"] = out["repo_full_name"].map(ranks).astype("Int64")
    out.loc[out["rank"] <= top_n, "status"] = "selected"
    out.loc[out["rank"] > top_n, "status"] = "eligible_not_selected"
    return out


def selection_summary(candidates: pd.DataFrame, top_n: int, cutoff: str) -> dict:
    """Counts per status and reason, and the shortfall (FR-009, FR-010, SC-003)."""
    reasons: dict[str, int] = {}
    for value in candidates.loc[candidates["status"] == "excluded", "reason"]:
        for reason in value.split(";"):
            reasons[reason] = reasons.get(reason, 0) + 1
    eligible = int(candidates["status"].isin(["selected", "eligible_not_selected"]).sum())
    return {
        "cutoff": cutoff,
        "top_n": top_n,
        "listed": len(candidates),
        "eligible": eligible,
        "selected": int((candidates["status"] == "selected").sum()),
        "shortfall": max(0, top_n - eligible),
        "by_status": {
            k: int(v) for k, v in candidates["status"].value_counts().sort_index().items()
        },
        "by_reason": dict(sorted(reasons.items())),
    }
