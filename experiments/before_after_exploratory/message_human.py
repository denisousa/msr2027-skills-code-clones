"""Researcher's labels of every keyword-matched commit (all 23, not a sample): the final result.

Input: `data/manual/commit_review/revisao_humano.csv` (labels of 2026-12-11, read from the
review sheet; `correction` records the 8 labels changed after the researcher confirmed the
rules). Rules: a commit is about duplication when the message says it removes, refactors,
copies or detects duplicated source code; duplicate CI steps, runtime commands, UI or docs
entries do not count. In a squashed pull request, one item dedicated to duplicated code makes
duplication a main purpose (e.g. "refactor(pipeline): reuse the merge date sort helper instead
of duplicating it").

Outputs in `results/`: `message_human_summary.csv` (per project and window, full and symmetric
cut: k commits on each side, after = points 1..k, adoption commits apart) and
`message_human_agreement.csv` (agreement with `message_agent.py`, kept only as a note).

    uv run python message_human.py
"""

import collections
import csv

from common import INTERIM, RESULTS, ROOT, message_window_of, read_jsonl, symmetric_k, write_rows
from sklearn.metrics import cohen_kappa_score

LABELS = ROOT / "data" / "manual" / "commit_review" / "revisao_humano.csv"


def main() -> None:
    with open(LABELS, encoding="utf-8") as fh:
        human = list(csv.DictReader(fh))
    k = symmetric_k()
    counts = collections.defaultdict(collections.Counter)
    for r in read_jsonl(INTERIM / "window_commit_messages.jsonl"):
        repo, point = r["repo_full_name"], r["point_index"]
        if point == 0:
            continue
        counts[("full", repo, r["window"])]["commits"] += 1
        w = message_window_of(point, k[repo])
        if w in ("before", "after"):
            counts[("symmetric", repo, w)]["commits"] += 1
    adoption = {}
    for h in human:
        repo, point = h["repo_full_name"], int(h["point_index"])
        if point == 0:
            adoption[repo] = h["human_decision"]
            continue
        for cut, w in (("full", h["window"]), ("symmetric", message_window_of(point, k[repo]))):
            if w not in ("before", "after"):
                continue
            c = counts[(cut, repo, w)]
            c["matched"] += 1
            if h["human_decision"] == "true":
                c["true"] += 1
                c["true_main_purpose"] += h["human_main_purpose"] == "true"
    summary = [
        {
            "cut": cut,
            "repo_full_name": repo,
            "window": w,
            "commits_excl_adoption": counts[(cut, repo, w)]["commits"],
            "matched": counts[(cut, repo, w)]["matched"],
            "true": counts[(cut, repo, w)]["true"],
            "false": counts[(cut, repo, w)]["matched"] - counts[(cut, repo, w)]["true"],
            "true_main_purpose": counts[(cut, repo, w)]["true_main_purpose"],
            "adoption_commit_true": adoption.get(repo, ""),
        }
        for cut in ("full", "symmetric")
        for repo in sorted(k)
        for w in ("before", "after")
    ]
    print(write_rows(summary, "message_human_summary.csv"))

    with open(RESULTS / "message_agent_labels.csv") as fh:
        agent = {r["id"]: r for r in csv.DictReader(fh)}
    pairs = [(h, agent[h["id"]]) for h in human]
    agreement = []
    fields = (("human_decision", "decision"), ("human_main_purpose", "main_purpose"))
    for field, agent_field in fields:
        a = [h[field] for h, _ in pairs]
        b = [g[agent_field].lower() for _, g in pairs]
        agreement.append(
            {
                "field": agent_field,
                "commits": len(a),
                "agree": sum(x == y for x, y in zip(a, b, strict=True)),
                "cohen_kappa": round(cohen_kappa_score(a, b), 3),
            }
        )
    print(write_rows(agreement, "message_human_agreement.csv"))


if __name__ == "__main__":
    main()
