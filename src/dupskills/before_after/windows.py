"""Adoption, symmetric windows and commit counts (004 FR-003, FR-005, FR-007, FR-011, FR-012).

All times are committer times in UTC (research R3, R13). The windows are [adoption − D, adoption)
and [adoption, cut-off], with D = cut-off − adoption; OmniCCG samples n = floor(D / interval)
intervals on each side, anchored at the UTC adoption day.
"""

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import cache

from git import Repo

from dupskills.repos import path_history, skill_introductions
from dupskills.timeutil import to_iso, to_utc

# Source-file extensions of the languages MeClonDe analyzes (OmniCCG DETECTOR_LANGUAGES).
SOURCE_EXTENSIONS = {
    "c": (".c", ".h"),
    "cs": (".cs",),
    "java": (".java",),
    "py": (".py",),
    "js": (".js", ".jsx", ".mjs", ".cjs"),
    "ts": (".ts", ".tsx"),
    "rs": (".rs",),
}
DAY = 86400.0


@dataclass(frozen=True)
class WindowBounds:
    adoption_at: datetime
    cutoff: datetime
    skill_age_days: float
    intervals_n: int
    since_date: date  # first day of the first before-interval
    until_date: date  # last day of the last after-interval

    @property
    def before_start(self) -> datetime:
        return self.adoption_at - timedelta(days=self.skill_age_days)


def window_bounds(adoption_at: datetime, cutoff: datetime, interval_days: int) -> WindowBounds:
    adoption, end = to_utc(adoption_at), to_utc(cutoff)
    age = (end - adoption).total_seconds() / DAY
    n = max(0, math.floor(age / interval_days))
    day = adoption.date()
    return WindowBounds(
        adoption_at=adoption,
        cutoff=end,
        skill_age_days=age,
        intervals_n=n,
        since_date=day - timedelta(days=interval_days * n),
        until_date=day + timedelta(days=interval_days * n - 1),
    )


@cache
def _non_merge_commits(git_dir: str, head: str) -> tuple[tuple[str, datetime], ...]:
    """(sha, committer time in UTC) of every non-merge commit reachable from `head`."""
    out = Repo(git_dir).git.log("--no-merges", "--format=%H %ct", head)
    rows = []
    for line in out.splitlines():
        sha, epoch = line.split()
        rows.append((sha, datetime.fromtimestamp(int(epoch), UTC)))
    return tuple(rows)


def non_merge_commits(repo: Repo, ref: str) -> tuple[tuple[str, datetime], ...]:
    return _non_merge_commits(repo.git_dir, repo.commit(ref).hexsha)


def count_window_commits(
    repo: Repo, ref: str, bounds: WindowBounds, adoption_sha: str
) -> tuple[int, int]:
    """Non-merge commits in [adoption − D, adoption) and [adoption, cut-off], without adoption."""
    before = after = 0
    for sha, when in non_merge_commits(repo, ref):
        if sha == adoption_sha:
            continue
        if bounds.before_start <= when < bounds.adoption_at:
            before += 1
        elif bounds.adoption_at <= when <= bounds.cutoff:
            after += 1
    return before, after


def active_intervals_before(
    repo: Repo, ref: str, bounds: WindowBounds, adoption_sha: str, interval_days: int
) -> int:
    """Before-intervals with at least one non-merge commit (FR-007a, amended 2026-12-11).

    The n intervals are the analyzed ones, [since_date + i·interval, since_date + (i+1)·interval)
    in UTC dates, so the last one ends the day before the adoption day. The adoption commit and
    commits on the adoption day are not counted (OmniCCG puts them after, research R3).
    """
    n = bounds.intervals_n
    active = set()
    for sha, when in non_merge_commits(repo, ref):
        if sha == adoption_sha:
            continue
        i = (when.date() - bounds.since_date).days // interval_days
        if 0 <= i < n:
            active.add(i)
    return len(active)


def same_day_pre_adoption(repo: Repo, ref: str, adoption_at: datetime, adoption_sha: str) -> int:
    """Commits on the UTC adoption day before adoption; OmniCCG puts them after (research R3)."""
    adoption = to_utc(adoption_at)
    return sum(
        1
        for sha, when in non_merge_commits(repo, ref)
        if sha != adoption_sha and when.date() == adoption.date() and when < adoption
    )


def first_commit_at(repo: Repo, ref: str) -> datetime:
    """Earliest committer time reachable from `ref`, merges included (FR-005)."""
    out = repo.git.log("--format=%ct", ref)
    return datetime.fromtimestamp(min(int(x) for x in out.split()), UTC)


def has_source_files(repo: Repo, ref: str, language_code: str) -> bool:
    """Whether the tree at `ref` holds a file of the language (FR-006)."""
    extensions = SOURCE_EXTENSIONS.get(language_code)
    if not extensions:
        return False
    files = repo.git.ls_tree("-r", "--name-only", ref).splitlines()
    return any(f.lower().endswith(extensions) for f in files)


def _event(kind: str, item_id: str, sha: str, when: str) -> tuple[str, str]:
    day = to_utc(datetime.fromisoformat(when)).date().isoformat()
    return when, f"{kind}:{item_id}:{sha[:7]}:{day}"


def detect_adoption(
    repo: Repo, ref: str, skills: list[tuple[str, str]], cutoff: datetime
) -> dict[str, str]:
    """Earliest primary-skill introduction at or before `cutoff` (FR-003).

    `skills` holds (item_id, path) pairs. Later introductions of other skills, renames and
    removals up to the cut-off go to `later_events`, oldest first.
    """
    end = to_utc(cutoff)
    intros = [
        skill_introductions(repo, ref, item_id, path, end, follow_copies=False)
        | {"item_id": item_id}
        for item_id, path in skills
    ]
    found = [
        r
        for r in intros
        if r["intro_committed_at"]
        and to_utc(datetime.fromisoformat(r["intro_committed_at"])) <= end
    ]
    if not found:
        return {"skill_item_id": "", "skill_path": "", "adoption_sha": "", "adoption_at": "",
                "later_events": ""}  # fmt: skip
    first = min(found, key=lambda r: (to_utc(datetime.fromisoformat(r["intro_committed_at"])),
                                      r["item_id"]))  # fmt: skip
    events = []
    for row in found:
        if row is not first:
            events.append(
                _event("added", row["item_id"], row["intro_sha"], row["intro_committed_at"])
            )
        for sha, status in path_history(repo, ref, row["path"]):
            if status == "R":
                when = to_iso(repo.commit(sha).committed_datetime)
                events.append(_event("renamed", row["item_id"], sha, when))
        if row["removed_sha"]:
            events.append(_event("removed", row["item_id"], row["removed_sha"], row["removed_at"]))
    events = [e for e in events if to_utc(datetime.fromisoformat(e[0])) <= end]
    return {
        "skill_item_id": first["item_id"],
        "skill_path": first["path"],
        "adoption_sha": first["intro_sha"],
        "adoption_at": to_iso(to_utc(datetime.fromisoformat(first["intro_committed_at"]))),
        "later_events": ";".join(text for _, text in sorted(events)),
    }


ADOPTION_COLUMNS = [
    "repo_full_name",
    "skill_item_id",
    "skill_path",
    "adoption_sha",
    "adoption_at",
    "first_commit_at",
    "cutoff_at",
    "skill_age_days",
    "history_before_days",
    "intervals_n",
    "since_date",
    "until_date",
    "commits_before",
    "commits_after",
    "same_day_pre_adoption_commits",
    "later_events",
    "active_intervals_before",
]


def adoption_row(
    repo: Repo,
    ref: str,
    repo_full_name: str,
    skills: list[tuple[str, str]],
    cutoff: datetime,
    interval_days: int,
) -> dict:
    """One row of `adoption.csv` (data-model "Adoption"); window fields empty without adoption."""
    found = detect_adoption(repo, ref, skills, cutoff)
    first = first_commit_at(repo, ref)
    row = dict.fromkeys(ADOPTION_COLUMNS, "") | found
    row |= {
        "repo_full_name": repo_full_name,
        "first_commit_at": to_iso(first),
        "cutoff_at": to_iso(to_utc(cutoff)),
    }
    if not found["adoption_sha"]:
        return row
    adoption = datetime.fromisoformat(found["adoption_at"])
    bounds = window_bounds(adoption, cutoff, interval_days)
    before, after = count_window_commits(repo, ref, bounds, found["adoption_sha"])
    return row | {
        "skill_age_days": round(bounds.skill_age_days, 6),
        "history_before_days": round((adoption - first).total_seconds() / DAY, 6),
        "intervals_n": bounds.intervals_n,
        "since_date": bounds.since_date.isoformat(),
        "until_date": bounds.until_date.isoformat(),
        "commits_before": before,
        "commits_after": after,
        "same_day_pre_adoption_commits": same_day_pre_adoption(
            repo, ref, adoption, found["adoption_sha"]
        ),
        "active_intervals_before": active_intervals_before(
            repo, ref, bounds, found["adoption_sha"], interval_days
        ),
    }


WINDOW_COMMIT_COLUMNS = [
    "repo_full_name",
    "history_index",
    "window",
    "point_index",
    "sha",
    "committed_at",
    "authored_at",
    "is_merge",
    "is_adoption",
    "is_baseline",
    "summary",
]

# window_commit_messages.jsonl (stage 12b): the full message of every window commit.
WINDOW_MESSAGE_FIELDS = ["repo_full_name", "sha", "window", "point_index", "author_name", "message"]


def window_commits(
    repo: Repo, ref: str, name: str, since: date, until: date, adoption_sha: str
) -> list[dict]:
    """Every commit OmniCCG analyzes in [since, until], oldest first (004 FR-012, amended).

    The range is OmniCCG's own (`eligible_commits`): the history of `ref`, merges included,
    filtered by committer date in UTC. Commits before the adoption commit in that order form the
    before window (`point_index` -k..-1, the baseline at -1); the adoption commit opens the after
    window at 0. Each row also carries `author_name` and the full `message` (body and trailers
    included), which go to `window_commit_messages.jsonl`, not to the CSV.
    """
    commits = list(
        repo.iter_commits(
            ref,
            reverse=True,
            since=f"{since:%Y-%m-%d} 00:00:00 +0000",
            until=f"{until:%Y-%m-%d} 23:59:59 +0000",
        )
    )
    shas = [c.hexsha for c in commits]
    if adoption_sha not in shas:
        raise ValueError(f"{name}: adoption {adoption_sha[:7]} is not in [{since}, {until}]")
    start = shas.index(adoption_sha)
    return [
        {
            "repo_full_name": name,
            "history_index": i,
            "window": "before" if i < start else "after",
            "point_index": i - start,
            "sha": c.hexsha,
            "committed_at": to_iso(to_utc(c.committed_datetime)),
            "authored_at": to_iso(to_utc(c.authored_datetime)),
            "is_merge": len(c.parents) > 1,
            "is_adoption": i == start,
            "is_baseline": i == start - 1,
            "summary": c.summary,
            "author_name": c.author.name,
            "message": c.message,
        }
        for i, c in enumerate(commits)
    ]


def commit_list_text(rows: list[dict], header: dict[str, str]) -> str:
    """An OmniCCG `--commits` file: `#` header lines, then `<sha> <window> <point_index>`.

    OmniCCG reads only the first word of each line and skips `#` lines (OmniCCG spec 017).
    """
    lines = [f"# {key}: {value}" for key, value in header.items()]
    lines += [f"{r['sha']} {r['window']} {r['point_index']}" for r in rows]
    return "\n".join(lines) + "\n"
