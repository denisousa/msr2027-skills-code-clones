"""Table 3: the skill duplication terms (config/heuristics/skill_terms_v1.yaml) applied to the
full commit messages of the symmetric windows. The adoption commit (point 0) is flagged."""

import collections
import json

from common import INTERIM, ROOT, symmetric_k, window_of, write_rows

from dupskills.heuristics import find_hits, load_terms, match_text

TERMS = load_terms(ROOT / "config" / "heuristics" / "skill_terms_v1.yaml")
K = symmetric_k()
stats = collections.defaultdict(collections.Counter)
hits = []
with open(INTERIM / "window_commit_messages.jsonl") as fh:
    for line in fh:
        r = json.loads(line)
        repo, point = r["repo_full_name"], r["point_index"]
        w = window_of(point, K[repo])
        if w is None:
            continue
        s = stats[(repo, w)]
        s["commits"] += 1
        m = match_text(TERMS, {"message": r["message"]})
        if not m.terms:
            continue
        adoption = point == 0
        s["adoption_match" if adoption else m.strength] += 1
        hits.append(
            {
                "repo_full_name": repo,
                "window": w,
                "point_index": point,
                "sha": r["sha"],
                "is_adoption": adoption,
                "strength": m.strength,
                "terms": ";".join(m.terms),
                "noncode_flags": ";".join(m.noncode_flags),
                "matched_text": "; ".join(
                    h.text for h in find_hits(TERMS, {"message": r["message"]})
                ),
                "snippets": " || ".join(m.snippets),
                "subject": r["message"].splitlines()[0],
            }
        )

summary = []
for repo, k in K.items():
    for w in ("before", "after"):
        s = stats[(repo, w)]
        summary.append(
            {
                "repo_full_name": repo,
                "commits_per_window": k,
                "window": w,
                "commits": s["commits"],
                "matched_strong": s["strong"],
                "matched_weak": s["weak"],
                "matched_total_excl_adoption": s["strong"] + s["weak"],
                "adoption_commit_matched": s["adoption_match"],
            }
        )
print(write_rows(summary, "message_terms_summary.csv"))
print(write_rows(hits, "message_terms_hits.csv"))
