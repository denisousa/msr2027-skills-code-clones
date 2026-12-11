"""Sheet for the researcher's review of the 23 keyword-matched commits checked by Claude.

Writes `data/manual/commit_review/` (and a zip of it):
- `revisao.csv`: one row per commit, without Claude's verdict (blind review), with blank
  columns to fill: `human_decision` (true/false), `human_action` (removes/introduces/other/none),
  `human_main_purpose` (true/false), `human_comment`;
- `mensagens/<n>_<id>.txt`: the full commit message, with the matched text on top;
- `claude.csv`: Claude's verdicts, to compare after the review.

CSV files are UTF-8 with BOM and `;` as separator, so Excel opens them directly.

    uv run python make_commit_review.py
"""

import csv
import shutil

from common import INTERIM, RESULTS, ROOT, read_jsonl

OUT = ROOT / "data" / "manual" / "commit_review"


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with open(RESULTS / "message_agent_labels.csv") as fh:
        labels = list(csv.DictReader(fh))
    messages = {
        (r["repo_full_name"], r["sha"]): r["message"]
        for r in read_jsonl(INTERIM / "window_commit_messages.jsonl")
    }
    (OUT / "mensagens").mkdir(parents=True, exist_ok=True)
    review, claude = [], []
    for n, x in enumerate(labels, 1):
        name = f"{n:02d}_{x['id']}.txt"
        message = messages[(x["repo_full_name"], x["sha"])]
        (OUT / "mensagens" / name).write_text(
            f"{x['repo_full_name']}  {x['sha']}\n"
            f"https://github.com/{x['repo_full_name']}/commit/{x['sha']}\n"
            f"window={x['window']} point_index={x['point_index']} adoption={x['is_adoption']}\n"
            f"matched terms: {x['terms']}\nmatched text: {x['matched_text']}\n"
            f"{'=' * 72}\n{message}",
            encoding="utf-8",
        )
        review.append(
            {
                "n": n,
                "id": x["id"],
                "repo_full_name": x["repo_full_name"],
                "window": x["window"],
                "point_index": x["point_index"],
                "is_adoption": x["is_adoption"],
                "in_symmetric_window": x["in_symmetric_window"],
                "subject": x["subject"],
                "matched_text": x["matched_text"],
                "message_file": f"mensagens/{name}",
                "commit_url": f"https://github.com/{x['repo_full_name']}/commit/{x['sha']}",
                "human_decision": "",
                "human_action": "",
                "human_main_purpose": "",
                "human_comment": "",
            }
        )
        claude.append(
            {"n": n, "id": x["id"]}
            | {k: x[k] for k in ("decision", "action", "main_purpose", "comment")}
        )
    write(OUT / "revisao.csv", review)
    write(OUT / "claude.csv", claude)
    archive = shutil.make_archive(str(OUT), "zip", OUT.parent, OUT.name)
    print(f"{OUT} ({len(review)} commits), {archive}")


if __name__ == "__main__":
    main()
