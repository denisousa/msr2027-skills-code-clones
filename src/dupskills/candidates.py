"""Stage 2: apply the skill heuristic to the RQ1 population (FR-002 – FR-005)."""

import json
from collections import Counter
from pathlib import Path

import pandas as pd

from dupskills import gitskills
from dupskills.cli import StageContext, StageError
from dupskills.heuristics import TermSet, load_terms, match_text, selection_reason
from dupskills.io import read_jsonl, write_json, write_jsonl, write_provenance
from dupskills.population import NO_SHA

TEXT_COLUMNS = "name, description, content"


def match_batch(population: pd.DataFrame, texts: pd.DataFrame, terms: TermSet) -> list[dict]:
    rows = population[population["in_population"]].merge(texts, on="artifact_rowid")
    records = []
    for row in rows.itertuples(index=False):
        m = match_text(
            terms, {"name": row.name, "description": row.description, "content": row.content}
        )
        if not m.terms:
            continue
        records.append(
            {
                "content_sha": row.content_sha,
                "skill_id": row.skill_id,
                "name": row.name,
                "description": row.description,
                "content": row.content,
                "matched_terms": m.terms,
                "matched_fields": m.fields,
                "match_snippets": m.snippets,
                "strength": m.strength,
                "noncode_flags": m.noncode_flags,
                "selection_reason": selection_reason(m),
                "heuristic_version": terms.version,
                "commit_sha": "",
                "sha_status": NO_SHA,
            }
        )
    return records


def batch_counts(population: pd.DataFrame, records: list[dict]) -> Counter:
    counts = Counter(scanned=int(population["in_population"].sum()), candidates=len(records))
    counts.update(f"term:{t}" for r in records for t in r["matched_terms"])
    counts.update(f"strength:{r['strength']}" for r in records)
    return counts


def apply_skill_heuristic(ctx: StageContext) -> None:
    settings = ctx.settings
    heuristic = Path(getattr(ctx.args, "heuristic", None) or settings.scan.skill_heuristic)
    terms = load_terms(heuristic)
    interim = ctx.layer("interim")
    population_dir = interim / "population" / "batches"
    batch_dir = interim / "skill_candidates" / "batches" / terms.version
    if not (interim / "population.csv").exists():
        raise StageError("population.csv missing: run 1_extract_population.py first")

    conn = gitskills.connect_ro(settings.paths.database)
    totals: Counter = Counter()
    parts: list[Path] = []
    for population_part in sorted(population_dir.glob("*.csv")):
        start = int(population_part.stem)
        part = batch_dir / f"{start:010d}.jsonl"
        counts_path = batch_dir / f"{start:010d}.counts.json"
        parts.append(part)
        if counts_path.exists() and not ctx.args.rebuild:
            ctx.counts["skipped"] += 1
        else:
            population = pd.read_csv(
                population_part,
                keep_default_na=False,
                dtype={"content_sha": str, "commit_sha": str},
            )
            population["in_population"] = population["in_population"].astype(str).eq("True")
            end = int(population["artifact_rowid"].max()) if len(population) else start
            texts = gitskills.read_range(conn, TEXT_COLUMNS, start, end)
            records = match_batch(population, texts, terms)
            write_jsonl(records, part)
            write_json(dict(batch_counts(population, records)), counts_path)
            ctx.counts["processed"] += 1
            ctx.log.info("batch %d: %d candidates", start, len(records))
        totals.update(json.loads(counts_path.read_text()))

    candidates = sorted((r for p in parts for r in read_jsonl(p)), key=lambda r: r["content_sha"])
    copies = gitskills.count_named_occurrences(conn, (r["content_sha"] for r in candidates))
    for record in candidates:
        record["n_copies"] = copies.get(record["content_sha"], 0)
    totals["copies"] = sum(r["n_copies"] for r in candidates)

    output = interim / "skill_candidates.jsonl"
    write_jsonl(candidates, output)
    write_provenance(
        output,
        stage=ctx.name,
        params={"heuristic": str(heuristic), "heuristic_version": terms.version},
        inputs=[heuristic, interim / "population.csv", settings.paths.database],
        started_at=ctx.started_at,
        counts=dict(sorted(totals.items())),
    )
    ctx.log.info("candidates=%d of %d scanned", totals["candidates"], totals["scanned"])
