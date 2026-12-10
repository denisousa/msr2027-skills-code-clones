"""Qualitative coding sheets for the curated primary skills (stage 9).

Reads the skills kept by the curation (stage 8, `processed/curation/`), sorts them into rounds
(10, then 6 each) in a seeded random order, assigns each skill to a rotating pair of human
coders (Constitution VI: two independent coders per skill), and writes:

- `coding_assignments.csv`: round and coder pair of every kept skill;
- `coding_exclusions.csv`: every skill excluded by the curation, one row per reason
  (Constitution IV);
- `coding_<coder>.csv`: one pre-filled row per (skill, dimension) for each coder;
- `consensus_<a>_<b>.csv`: one row per (skill, dimension) of each pair, where the two coders,
  after coding independently, pick the best extraction (Constitution VI: consensus stored
  apart from both coders' files, recording agreement or discussion);
- `codebook.csv`: codebook v0 (dimensions, closed clone-type codes, `ausente`).

Coder sheets, consensus sheets and the codebook are hand-edited after creation, so they are
never overwritten unless `--rebuild` is given.
"""

import random
from pathlib import Path

import pandas as pd

from dupskills.cli import StageContext, StageError
from dupskills.curation import skill_name
from dupskills.io import write_csv, write_provenance

CURATION_RELATIVE = Path("curation")
OUT_RELATIVE = Path("coding")
DEFAULT_SEED = 2027
FIRST_ROUND, NEXT_ROUNDS = 10, 6
CODEBOOK_VERSION = "v0"
CODERS = ("denis", "italo", "thiago")
PAIRS = (("denis", "italo"), ("denis", "thiago"), ("italo", "thiago"))

DIMENSIONS: tuple[tuple[str, str], ...] = (
    ("RQ1-objetivo", "Objetivo que a skill atribui ao agente (codificação aberta)."),
    (
        "RQ2-deteccao",
        "Como a skill manda o agente encontrar duplicação: técnica, ferramenta, limiar, "
        "escopo (codificação aberta).",
    ),
    ("RQ2-tipo-declarado", "Tipo de clone que a skill diz tratar (codificação fechada)."),
    (
        "RQ2-tipo-alcancavel",
        "Tipo de clone mais alto que a técnica de detecção descrita consegue capturar "
        "(codificação fechada).",
    ),
    (
        "RQ3-gerencia",
        "Decisões sobre os clones encontrados (refatorar, tolerar, registrar como dívida...) "
        "e os critérios usados (codificação aberta).",
    ),
)
CLONE_TYPES: tuple[tuple[str, str, str], ...] = (
    (
        "tipo1",
        "Fragmentos idênticos, exceto espaços em branco, layout e comentários.",
        "exact/identical copy; grep ou hash do texto",
    ),
    (
        "tipo2",
        "Fragmentos sintaticamente idênticos, exceto identificadores, literais e tipos "
        "(além das variações do Tipo 1).",
        "renamed/parameterized; normalização de tokens",
    ),
    (
        "tipo3",
        "Cópias com modificações adicionais: comandos alterados, adicionados ou removidos "
        "(além das variações do Tipo 2).",
        "near-miss/structural; limiar de similaridade",
    ),
    (
        "tipo4",
        "Fragmentos que realizam a mesma computação com sintaxe diferente (semânticos).",
        "semantic/functional; julgamento do agente sobre comportamento equivalente",
    ),
    (
        "nao_especificado",
        "A skill trata de duplicação, mas não permite identificar o tipo de clone.",
        "",
    ),
)

ASSIGNMENT_COLUMNS = [
    "round", "item_id", "n", "skill", "repo", "path", "link", "file", "origin",
    "coder_a", "coder_b",
]  # fmt: skip
EXCLUSION_COLUMNS = ["item_id", "n", "skill", "reason", "comment"]
CODER_COLUMNS = [
    "round", "item_id", "n", "skill", "link", "dimension", "excerpt", "code",
    "codebook_version", "coder",
]  # fmt: skip
CONSENSUS_COLUMNS = [
    "round", "item_id", "n", "skill", "link", "dimension", "coder_a", "coder_b", "best",
    "excerpt", "code", "origin", "codebook_version",
]  # fmt: skip
CODEBOOK_COLUMNS = [
    "codebook_version", "dimension", "code", "definition", "include_when", "exclude_when",
    "example_item_id", "example_excerpt", "added_round", "added_by", "source",
]  # fmt: skip


def round_of(position: int) -> int:
    """Round of the skill at 0-based `position`: 10 skills in round 1, then 6 per round."""
    if position < FIRST_ROUND:
        return 1
    return 2 + (position - FIRST_ROUND) // NEXT_ROUNDS


def exclusions(reasons: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    """One row per (excluded skill, reason) of the curation, in `n` order."""
    skill_of = decisions.set_index("item_id")["skill"]
    out = reasons.assign(skill=reasons["item_id"].map(skill_of))
    return out.sort_values(["n", "reason"])[EXCLUSION_COLUMNS].reset_index(drop=True)


def assignments(kept: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Seeded random order, rounds (10, 6, 6, ...) and rotating coder pairs."""
    order = sorted(kept["item_id"])
    random.Random(seed).shuffle(order)
    rows = kept.set_index("item_id")
    out = []
    for i, item_id in enumerate(order):
        r = rows.loc[item_id]
        coder_a, coder_b = PAIRS[i % len(PAIRS)]
        out.append(
            {
                "round": round_of(i),
                "item_id": item_id,
                "n": int(r["n"]),
                "skill": skill_name(r["file"]),
                "repo": r["repo"],
                "path": r["path"],
                "link": r["link"],
                "file": r["file"],
                "origin": r["origin"],
                "coder_a": coder_a,
                "coder_b": coder_b,
            }
        )
    return pd.DataFrame(out, columns=ASSIGNMENT_COLUMNS)


def coder_sheet(assigned: pd.DataFrame, coder: str) -> pd.DataFrame:
    """One empty row per (skill, dimension) of the coder's skills, in round order."""
    mine = assigned[(assigned["coder_a"] == coder) | (assigned["coder_b"] == coder)]
    rows = [
        {
            "round": a.round,
            "item_id": a.item_id,
            "n": a.n,
            "skill": a.skill,
            "link": a.link,
            "dimension": dimension,
            "excerpt": "",
            "code": "",
            "codebook_version": CODEBOOK_VERSION,
            "coder": coder,
        }
        for a in mine.itertuples(index=False)
        for dimension, _ in DIMENSIONS
    ]
    return pd.DataFrame(rows, columns=CODER_COLUMNS)


def consensus_sheet(assigned: pd.DataFrame, pair: tuple[str, str]) -> pd.DataFrame:
    """One empty row per (skill, dimension) of the pair's skills, in round order.

    `best` names the coder whose extraction was chosen (or `nova` for a new one written
    together); `origin` is `acordo` or `discussao`.
    """
    coder_a, coder_b = pair
    mine = assigned[(assigned["coder_a"] == coder_a) & (assigned["coder_b"] == coder_b)]
    rows = [
        {
            "round": a.round,
            "item_id": a.item_id,
            "n": a.n,
            "skill": a.skill,
            "link": a.link,
            "dimension": dimension,
            "coder_a": coder_a,
            "coder_b": coder_b,
            "best": "",
            "excerpt": "",
            "code": "",
            "origin": "",
            "codebook_version": CODEBOOK_VERSION,
        }
        for a in mine.itertuples(index=False)
        for dimension, _ in DIMENSIONS
    ]
    return pd.DataFrame(rows, columns=CONSENSUS_COLUMNS)


def codebook() -> pd.DataFrame:
    rows = []
    base = {"codebook_version": CODEBOOK_VERSION, "added_round": 0, "added_by": "protocolo"}
    for dimension, description in DIMENSIONS:
        rows.append(
            {
                **base,
                "dimension": dimension,
                "code": "ausente",
                "definition": f"A skill não traz trecho sobre esta dimensão. ({description})",
                "include_when": "Nenhum trecho da skill trata da dimensão.",
                "exclude_when": "Há ao menos um trecho codificável.",
                "source": "protocolo",
            }
        )
        if dimension.startswith("RQ2-tipo"):
            for code, definition, hint in CLONE_TYPES:
                rows.append(
                    {
                        **base,
                        "dimension": dimension,
                        "code": code,
                        "definition": definition,
                        "include_when": hint,
                        "source": "protocolo"
                        if code == "nao_especificado"
                        else "Roy, Cordy & Koschke (2009)",
                    }
                )
    return pd.DataFrame(rows, columns=CODEBOOK_COLUMNS).fillna("")


def add_arguments(parser) -> None:
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="order of the skills")


def run(ctx: StageContext) -> None:
    interim = ctx.layer("interim")
    curation = ctx.layer("processed") / CURATION_RELATIVE
    inputs = [curation / f for f in ("kept_skills.csv", "curation_reasons.csv",
                                      "curation_decisions.csv")]  # fmt: skip
    for path in inputs:
        if not path.exists():
            raise StageError(f"{path} missing: run stage 8 (curation) first")
    kept, reasons, decisions = (pd.read_csv(p, keep_default_na=False) for p in inputs)
    excluded = exclusions(reasons, decisions)
    assigned = assignments(kept, ctx.args.seed)

    out = interim / OUT_RELATIVE
    generated = {"coding_assignments.csv": assigned, "coding_exclusions.csv": excluded}
    hand_edited = {f"coding_{c}.csv": coder_sheet(assigned, c) for c in CODERS}
    hand_edited |= {f"consensus_{a}_{b}.csv": consensus_sheet(assigned, (a, b)) for a, b in PAIRS}
    hand_edited["codebook.csv"] = codebook()
    for name, frame in hand_edited.items():
        if (out / name).exists() and not ctx.args.rebuild:
            ctx.log.warning("%s exists and may hold coding: kept (use --rebuild)", name)
            ctx.counts["skipped"] += 1
            continue
        generated[name] = frame

    ctx.counts["processed"] = len(decisions)
    ctx.counts["kept"] = len(kept)
    ctx.counts["excluded"] = excluded["item_id"].nunique()
    params = {
        "seed": ctx.args.seed,
        "first_round": FIRST_ROUND,
        "next_rounds": NEXT_ROUNDS,
        "codebook_version": CODEBOOK_VERSION,
        "coders": list(CODERS),
    }
    for name, frame in generated.items():
        write_csv(frame, out / name)
        write_provenance(
            out / name,
            stage=ctx.name,
            params=params,
            inputs=inputs,
            started_at=ctx.started_at,
            counts=ctx.counts,
        )
    ctx.log.info(
        "kept=%d excluded=%d rounds=%s",
        len(kept),
        ctx.counts["excluded"],
        {int(k): int(v) for k, v in assigned["round"].value_counts().sort_index().items()},
    )
