"""Table 1: genealogy events in symmetric windows, every lineage present in the window."""

import collections
import json

from common import PROCESSED, first_point, symmetric_k, window_of, write_rows

K, FIRST = symmetric_k(), first_point()
lineages = collections.defaultdict(set)
stats = collections.defaultdict(collections.Counter)
with open(PROCESSED / "observations.jsonl") as fh:
    for line in fh:
        o = json.loads(line)
        repo, point = o["repo_full_name"], o["point_index"]
        w = window_of(point, K[repo])
        if w is None:
            continue
        s = stats[(repo, w)]
        lineages[(repo, w)].add(o["lineage_id"])
        if o["change_pattern"] in ("consistent", "inconsistent"):
            s[o["change_pattern"]] += 1
        if o["evolution_pattern"] in ("addition", "subtraction"):
            s[o["evolution_pattern"]] += 1
        if o["state"] == "dead":
            s["dead"] += 1
        if o["state"] == "born":
            s["born" if point != FIRST[repo] else "present_at_first_commit"] += 1

rows = []
for repo, k in K.items():
    for w in ("before", "after"):
        s = stats[(repo, w)]
        c, i = s["consistent"], s["inconsistent"]
        rows.append(
            {
                "repo_full_name": repo,
                "commits_per_window": k,
                "window": w,
                "lineages": len(lineages[(repo, w)]),
                "born": s["born"],
                "present_at_first_commit": s["present_at_first_commit"],
                "consistent": c,
                "inconsistent": i,
                "consistent_share": round(c / (c + i), 4) if c + i else "",
                "additions": s["addition"],
                "subtractions": s["subtraction"],
                "deaths": s["dead"],
            }
        )
print(write_rows(rows, "genealogy_all_lineages.csv"))
