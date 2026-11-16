"""Stages 3–4: build and consolidate the manual validation of skill candidates (US2)."""

from pathlib import Path
from urllib.parse import quote

import pandas as pd

from dupskills.cli import StageContext, StageError
from dupskills.heuristics import TermSet, find_hits, load_terms
from dupskills.io import read_jsonl, write_atomic, write_csv, write_json, write_provenance
from dupskills.validation import (
    REVIEWERS,
    build_sheets,
    consolidate,
    draw_sample,
    sample_size,
)

KIND = "skill"


def validation_dir(ctx: StageContext) -> Path:
    return ctx.layer("interim") / "validation" / "skills"


def github_link(skill_id: str) -> str:
    repo, path = skill_id.split(":", 1)
    return f"https://github.com/{repo}/blob/HEAD/{quote(path)}"


def content_path(out: Path, item_id: str) -> Path:
    """Full SKILL.md text for reviewers (relative to the project root when data_dir is)."""
    return out / "content" / f"{item_id}.md"


def reviewer_view(record: dict, terms: TermSet) -> dict:
    """Matched terms and the exact matched text for the reviewer sheet."""
    fields = {k: record[k] for k in ("name", "description", "content")}
    hits = find_hits(terms, fields)
    if [h.term for h in hits] != record["matched_terms"]:
        raise StageError(f"{record['content_sha']}: heuristic differs from the candidate run")
    return {
        "matched_terms": "; ".join(h.term for h in hits),
        "matched_text": "; ".join(dict.fromkeys(h.text for h in hits)),
    }


def build_skill_validation(ctx: StageContext) -> None:
    settings, args = ctx.settings.validation, ctx.args
    source = ctx.layer("interim") / "skill_candidates.jsonl"
    if not source.exists():
        raise StageError("skill_candidates.jsonl missing: run 2_apply_skill_heuristic.py first")
    records = {f"skill-{r['content_sha'][:12]}": r for r in read_jsonl(source)}
    if len(records) != len({r["content_sha"] for r in records.values()}):
        raise StageError("item_id collision: two content hashes share their first 12 characters")

    seed = args.seed if args.seed is not None else settings.seed
    max_population = args.max_population or settings.max_population
    candidates = pd.DataFrame(
        {"item_id": list(records), "stratum": [r["strength"] for r in records.values()]}
    )
    sampled = len(candidates) > max_population
    if sampled:
        size = args.sample_size or sample_size(
            len(candidates), settings.confidence, settings.margin
        )
        selection = draw_sample(candidates, "stratum", size, seed)
    else:
        selection = candidates.sort_values("item_id", ignore_index=True)

    chosen = [records[i] for i in selection["item_id"]]
    terms = load_terms(ctx.settings.scan.skill_heuristic)
    if {r["heuristic_version"] for r in chosen} - {terms.version}:
        raise StageError(f"candidates were not built with heuristic {terms.version}")
    views = pd.DataFrame([reviewer_view(r, terms) for r in chosen])
    out = validation_dir(ctx)
    items = selection.assign(
        kind=KIND,
        ref=[r["content_sha"] for r in chosen],
        sampled=sampled,
        sample_seed=seed,
        sample_size=len(selection),
        population_size=len(candidates),
        link=[github_link(r["skill_id"]) for r in chosen],
        content_path=[str(content_path(out, i)) for i in selection["item_id"]],
        **{column: views[column].values for column in views},
    )[
        [
            "item_id",
            "kind",
            "ref",
            "stratum",
            "sampled",
            "sample_seed",
            "sample_size",
            "population_size",
            "link",
            "content_path",
            "matched_terms",
            "matched_text",
        ]
    ]

    build_sheets(items, KIND, out)
    for item_id, record in zip(items["item_id"], chosen, strict=True):
        target = content_path(out, item_id)
        body = f"<!-- {record['skill_id']} | {github_link(record['skill_id'])} -->\n\n"
        write_atomic(target, lambda p, text=body + record["content"]: p.write_text(text))

    counts = {
        "population_size": len(candidates),
        "sample_size": len(items),
        **items["stratum"].value_counts().rename(lambda s: f"stratum:{s}").to_dict(),
    }
    write_provenance(
        out / "items.csv",
        stage=ctx.name,
        params={
            "seed": seed,
            "max_population": max_population,
            "sampled": sampled,
            "confidence": settings.confidence,
            "margin": settings.margin,
        },
        inputs=[source],
        started_at=ctx.started_at,
        counts=counts,
    )
    ctx.counts["processed"] = len(items)
    ctx.log.info(
        "validation items=%d (population %d, sampled=%s)", len(items), len(candidates), sampled
    )


def consolidate_skill_validation(ctx: StageContext) -> None:
    out = validation_dir(ctx)
    if not (out / "items.csv").exists():
        raise StageError("validation sheets missing: run 3_build_skill_validation.py first")
    result = consolidate(out, KIND)
    processed = ctx.layer("processed")
    if result.agreement:
        result.agreement["agent_model"] = ctx.settings.validation.agent_model
        write_json(result.agreement, processed / "skill_agreement.json")
    if result.status == "waiting":
        waiting = ", ".join(f"{r} {n}" for r, n in result.pending.items() if n)
        raise StageError(f"waiting for reviewers: {waiting} items pending")
    write_csv(result.disagreements, out / "disagreements.csv")

    items = pd.read_csv(out / "items.csv", keep_default_na=False, dtype=str)
    final = result.final.merge(items[["item_id", "ref"]], on="item_id")
    final = final[
        [
            "item_id",
            "kind",
            "ref",
            "decision_human",
            "decision_agent",
            "final_decision",
            "origin",
        ]
    ]
    output = processed / "skill_decisions.csv"
    write_csv(final, output)
    sheets = [out / f"{reviewer}.csv" for reviewer in REVIEWERS]
    write_provenance(
        output,
        stage=ctx.name,
        params={"kind": KIND, "agent_model": ctx.settings.validation.agent_model},
        inputs=sheets,
        started_at=ctx.started_at,
        counts={
            "items": len(final),
            **final["origin"].value_counts().to_dict(),
            **final["final_decision"].value_counts().to_dict(),
        },
    )
    ctx.counts["processed"] = len(final)
    ctx.log.info("final decisions=%d, kappa=%s", len(final), result.agreement["kappa"])
