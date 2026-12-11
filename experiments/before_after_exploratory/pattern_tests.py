"""Table 4: do change patterns and evolution patterns differ before and after adoption?

Same cut as genealogy_born_in_window.py: symmetric windows of k commits, only lineages born in
each window, and only their events inside that window.

- Change pattern: consistent vs inconsistent class changes.
- Evolution pattern: addition vs subtraction.

Per project: Fisher's exact test (two-sided) on the 2x2 table window x pattern, with the odds
ratio after/before of `consistent` (or `addition`). Holm correction over the per-project tests
of each pattern. Pooled: Cochran-Mantel-Haenszel test stratified by project, with the
Breslow-Day test of equal odds ratios across projects. Event-level tests count every change of a
lineage, so a lineage with many changes weighs more and events are not independent. The
lineage-level tests use one outcome per lineage (any inconsistent change; any subtraction)
among the lineages with at least one change (or evolution) in the window.
"""

import collections

from common import PROCESSED, first_point, read_jsonl, symmetric_k, window_of, write_rows
from scipy.stats import fisher_exact
from statsmodels.stats.contingency_tables import StratifiedTable
from statsmodels.stats.multitest import multipletests

K, FIRST = symmetric_k(), first_point()
obs = collections.defaultdict(list)
for o in read_jsonl(PROCESSED / "observations.jsonl"):
    obs[(o["repo_full_name"], o["lineage_id"])].append(
        (o["point_index"], o["change_pattern"], o["evolution_pattern"])
    )

# events[(repo, window)] -> Counter; lineage outcomes -> Counter
events = collections.defaultdict(collections.Counter)
lineage = collections.defaultdict(collections.Counter)
for (repo, _), rows in obs.items():
    rows.sort()
    k, birth = K[repo], rows[0][0]
    w = window_of(birth, k)
    if birth == FIRST[repo] or w is None:
        continue
    seen = collections.Counter()
    for point, cp, ev in rows[1:]:
        if window_of(point, k) != w:
            break
        if cp in ("consistent", "inconsistent"):
            seen[cp] += 1
        if ev in ("addition", "subtraction"):
            seen[ev] += 1
    events[(repo, w)].update(seen)
    if seen["consistent"] + seen["inconsistent"]:
        lineage[(repo, w)]["changed"] += 1
        lineage[(repo, w)]["any_inconsistent"] += seen["inconsistent"] > 0
    if seen["addition"] + seen["subtraction"]:
        lineage[(repo, w)]["evolved"] += 1
        lineage[(repo, w)]["any_subtraction"] += seen["subtraction"] > 0

TESTS = [
    # (pattern, level, positive, negative)
    ("change", "event", "consistent", "inconsistent"),
    ("evolution", "event", "addition", "subtraction"),
    ("change", "lineage", "no_inconsistent", "any_inconsistent"),
    ("evolution", "lineage", "no_subtraction", "any_subtraction"),
]


def cell(repo: str, window: str, level: str, name: str) -> int:
    if level == "event":
        return events[(repo, window)][name]
    c = lineage[(repo, window)]
    derived = {
        "no_inconsistent": c["changed"] - c["any_inconsistent"],
        "no_subtraction": c["evolved"] - c["any_subtraction"],
    }
    return derived.get(name, c[name])


rows = []
for pattern, level, pos, neg in TESTS:
    block, strata = [], []
    for repo in K:
        a, b = cell(repo, "before", level, pos), cell(repo, "before", level, neg)
        c, d = cell(repo, "after", level, pos), cell(repo, "after", level, neg)
        table = [[c, d], [a, b]]  # rows: after, before; cols: pos, neg
        testable = a + b > 0 and c + d > 0 and a + c > 0 and b + d > 0
        odds, p = fisher_exact(table) if testable else (float("nan"), float("nan"))
        if testable:
            strata.append(table)
        block.append(
            {
                "pattern": pattern,
                "level": level,
                "repo_full_name": repo,
                "positive": pos,
                "negative": neg,
                "before_pos": a,
                "before_neg": b,
                "after_pos": c,
                "after_neg": d,
                "before_share": round(a / (a + b), 4) if a + b else "",
                "after_share": round(c / (c + d), 4) if c + d else "",
                "odds_ratio_after_vs_before": round(odds, 4) if testable else "",
                "fisher_p": round(p, 6) if testable else "",
                "p_holm": "",
            }
        )
    tested = [r for r in block if r["fisher_p"] != ""]
    if tested:
        adj = multipletests([r["fisher_p"] for r in tested], method="holm")[1]
        for r, q in zip(tested, adj, strict=True):
            r["p_holm"] = round(q, 6)
    rows += block
    if len(strata) >= 2:
        st = StratifiedTable([[[float(x) for x in r] for r in t] for t in strata])
        cmh = st.test_null_odds(correction=True)
        bd = st.test_equal_odds()
        rows.append(
            {
                "pattern": pattern,
                "level": level,
                "repo_full_name": f"POOLED (CMH, {len(strata)} projects)",
                "positive": pos,
                "negative": neg,
                "before_pos": sum(t[1][0] for t in strata),
                "before_neg": sum(t[1][1] for t in strata),
                "after_pos": sum(t[0][0] for t in strata),
                "after_neg": sum(t[0][1] for t in strata),
                "before_share": "",
                "after_share": "",
                "odds_ratio_after_vs_before": round(st.oddsratio_pooled, 4),
                "fisher_p": round(cmh.pvalue, 6),
                "p_holm": f"Breslow-Day p={bd.pvalue:.4f}",
            }
        )

print(write_rows(rows, "pattern_tests.csv"))
for r in rows:
    print(
        r["pattern"],
        r["level"],
        r["repo_full_name"][:28].ljust(28),
        f"antes {r['before_pos']}/{r['before_neg']}  depois {r['after_pos']}/{r['after_neg']}",
        "OR",
        r["odds_ratio_after_vs_before"],
        "p",
        r["fisher_p"],
        "| holm",
        r["p_holm"],
    )
