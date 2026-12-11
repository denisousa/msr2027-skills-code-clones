"""Table 2: genealogy events in symmetric windows, only lineages born in each window.

A lineage counts in the window of its first observation, and only its events inside that same
window are counted. Lineages already present at the first analyzed commit (unknown birth) and
lineages born outside the symmetric windows are left out.
"""

import collections
import json

from common import PROCESSED, first_point, symmetric_k, window_of, write_rows

K, FIRST = symmetric_k(), first_point()
obs = collections.defaultdict(list)
with open(PROCESSED / "observations.jsonl") as fh:
    for line in fh:
        o = json.loads(line)
        obs[(o["repo_full_name"], o["lineage_id"])].append(
            (o["point_index"], o["change_pattern"], o["evolution_pattern"], o["state"])
        )

stats = collections.defaultdict(collections.Counter)
for (repo, _), rows in obs.items():
    rows.sort()
    k, birth = K[repo], rows[0][0]
    if birth == FIRST[repo]:
        stats[(repo, "left_truncated")]["n"] += 1
        continue
    w = window_of(birth, k)
    if w is None:
        continue
    s = stats[(repo, w)]
    s["born"] += 1
    changed = False
    for point, cp, ev, state in rows[1:]:
        if window_of(point, k) != w:
            break
        if cp in ("consistent", "inconsistent"):
            s[cp] += 1
            changed = True
        if ev in ("addition", "subtraction"):
            s[ev] += 1
        if state == "dead":
            s["dead"] += 1
    s["changed"] += changed

out = []
for repo, k in K.items():
    for w in ("before", "after"):
        s = stats[(repo, w)]
        c, i = s["consistent"], s["inconsistent"]
        out.append(
            {
                "repo_full_name": repo,
                "commits_per_window": k,
                "window": w,
                "left_truncated_excluded": stats[(repo, "left_truncated")]["n"],
                "born": s["born"],
                "changed": s["changed"],
                "consistent": c,
                "inconsistent": i,
                "consistent_share": round(c / (c + i), 4) if c + i else "",
                "additions": s["addition"],
                "subtractions": s["subtraction"],
                "deaths": s["dead"],
                "alive_at_window_end": s["born"] - s["dead"],
            }
        )
print(write_rows(out, "genealogy_born_in_window.csv"))
