"""Build small Git repositories with controlled histories for offline tests."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from git import Actor, Repo

AUTHOR = Actor("Dev", "dev@example.com")
BRT = timezone(timedelta(hours=-3))
SKILL_TEXT = "---\nname: dedup\ndescription: Remove duplicated code\n---\nAvoid code duplication.\n"


def _commit(
    repo: Repo, message: str, when: datetime, files: dict[str, str | None], parents=None
) -> str:
    root = Path(repo.working_tree_dir)
    for rel, text in files.items():
        target = root / rel
        if text is None:
            repo.index.remove([rel], working_tree=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        repo.index.add([rel])
    commit = repo.index.commit(
        message,
        author=AUTHOR,
        committer=AUTHOR,
        author_date=when,
        commit_date=when,
        parent_commits=parents,
    )
    return commit.hexsha


def _merge(repo: Repo, branch: str, message: str, when: datetime) -> str:
    """Create a true merge commit of `branch` into the current branch (no conflicts)."""
    stamp = when.isoformat()
    env = {
        "GIT_AUTHOR_DATE": stamp,
        "GIT_COMMITTER_DATE": stamp,
        "GIT_AUTHOR_NAME": AUTHOR.name,
        "GIT_AUTHOR_EMAIL": AUTHOR.email,
        "GIT_COMMITTER_NAME": AUTHOR.name,
        "GIT_COMMITTER_EMAIL": AUTHOR.email,
    }
    repo.git.merge(branch, "--no-ff", "-m", message, env=env)
    return repo.head.commit.hexsha


def build_history_repo(path: Path) -> Repo:
    """Main branch with merges, a skill that is added, renamed and deleted, and dedup commits.

    Timeline (BRT, UTC-3), all in 2026:
      01-05 init                      (main)
      01-10 feature/a: helper         -> 01-12 merge feature/a
      02-01 add SKILL.md              (main)          <- adoption
      02-10 feature/b: "Remove duplicated code in parser"
      02-11 feature/b: merge main into feature/b (merge inside a branch)
      02-15 merge feature/b
      03-01 rename SKILL.md           (main)
      03-10 "dedup rows in csv"       (main)
      04-01 feature/c: change         -> 04-05 merge feature/c
      05-01 delete SKILL.md           (main)
    """
    repo = Repo.init(path, initial_branch="main")
    d = lambda m, day: datetime(2026, m, day, 12, 0, tzinfo=BRT)  # noqa: E731

    _commit(repo, "init", d(1, 5), {"src/app.py": "def main():\n    pass\n"})
    repo.create_head("feature/a").checkout()
    _commit(repo, "add helper", d(1, 10), {"src/util.py": "def helper():\n    return 1\n"})
    repo.heads.main.checkout()
    _merge(repo, "feature/a", "Merge feature/a", d(1, 12))

    _commit(repo, "add dedup skill", d(2, 1), {".claude/skills/dedup/SKILL.md": SKILL_TEXT})

    repo.create_head("feature/b", repo.heads.main.commit).checkout()
    _commit(
        repo,
        "Remove duplicated code in parser",
        d(2, 10),
        {"src/parser.py": "def parse():\n    return helper()\n"},
    )
    repo.heads.main.checkout()
    _commit(repo, "docs", d(2, 11), {"README.md": "readme\n"})
    repo.heads["feature/b"].checkout()
    _merge(repo, "main", "Merge main into feature/b", d(2, 12))
    repo.heads.main.checkout()
    _merge(repo, "feature/b", "Merge feature/b", d(2, 15))

    (path / ".claude/skills/dedup-code").mkdir(parents=True)
    repo.git.mv(".claude/skills/dedup/SKILL.md", ".claude/skills/dedup-code/SKILL.md")
    _commit(repo, "rename skill", d(3, 1), {})
    _commit(repo, "dedup rows in csv", d(3, 10), {"data/load.py": "rows = set(rows)\n"})

    repo.create_head("feature/c").checkout()
    _commit(repo, "change parser", d(4, 1), {"src/parser.py": "def parse():\n    return 2\n"})
    repo.heads.main.checkout()
    _merge(repo, "feature/c", "Merge feature/c", d(4, 5))

    _commit(repo, "remove skill", d(5, 1), {".claude/skills/dedup-code/SKILL.md": None})
    return repo


def build_squash_repo(path: Path) -> Repo:
    """Linear history without merge commits (squash-merge workflow)."""
    repo = Repo.init(path, initial_branch="main")
    for i in range(1, 5):
        _commit(
            repo,
            f"squashed PR {i}",
            datetime(2026, 2, i, 9, 0, tzinfo=BRT),
            {f"src/m{i}.py": f"x = {i}\n"},
        )
    return repo


CLONE_BODY = """    total = 0
    for item in items:
        if item > 0:
            total += item * 2
        else:
            total -= item
    return total
"""


def build_quarterly_repo(path: Path) -> Repo:
    """Python repository spanning the 7 quarters 2025-Q1 .. 2026-Q3 (dates BRT, UTC-3).

    Timeline:
      2025-05-10 init: clone pair `src/a.py`/`src/b.py`       (2025-Q1 has no version)
      2025-06-20 add src/c.py                                  <- last of 2025-Q2 (before)
      2025-07-15 change src/c.py
      2025-08-15 add .claude/skills/dedup/SKILL.md             <- adoption
      2025-09-10 remove the duplicate from src/b.py            <- last of 2025-Q3
      (no commits in 2025-Q4)                                  <- no_commits, carried from 2025-Q3
      2026-02-10 change src/c.py                    (main)
      2026-03-30 feature/x: add src/x.py            (branch)   <- last of 2026-Q1, entered_later
      2026-03-31 22:30 BRT = 2026-04-01 01:30 UTC   (main)     -> falls in 2026-Q2
      2026-04-03 merge feature/x
      2026-05-20 change src/c.py                               <- last of 2026-Q2
      2026-08-10 change src/a.py                               <- last of 2026-Q3
      2026-10-05 change src/c.py                               (after the analysis end; ignored)
    """
    repo = Repo.init(path, initial_branch="main")
    d = lambda y, m, day, h=12, mi=0: datetime(y, m, day, h, mi, tzinfo=BRT)  # noqa: E731

    clone = lambda name: f"def {name}(items):\n{CLONE_BODY}"  # noqa: E731
    _commit(
        repo,
        "init",
        d(2025, 5, 10),
        {"src/a.py": clone("total_a"), "src/b.py": clone("total_b"), "tests/test_a.py": "x = 1\n"},
    )
    _commit(repo, "add c", d(2025, 6, 20), {"src/c.py": "def c():\n    return 1\n"})
    _commit(repo, "change c", d(2025, 7, 15), {"src/c.py": "def c():\n    return 2\n"})
    _commit(repo, "add dedup skill", d(2025, 8, 15), {".claude/skills/dedup/SKILL.md": SKILL_TEXT})
    _commit(
        repo,
        "Remove duplicated code in b",
        d(2025, 9, 10),
        {"src/b.py": "from src.a import total_a as total_b\n"},
    )
    _commit(repo, "change c", d(2026, 2, 10), {"src/c.py": "def c():\n    return 3\n"})
    repo.create_head("feature/x").checkout()
    _commit(repo, "add x", d(2026, 3, 30), {"src/x.py": "def x():\n    return 0\n"})
    repo.heads.main.checkout()
    _commit(repo, "late night", d(2026, 3, 31, 22, 30), {"src/c.py": "def c():\n    return 4\n"})
    _merge(repo, "feature/x", "Merge feature/x", d(2026, 4, 3))
    _commit(repo, "change c", d(2026, 5, 20), {"src/c.py": "def c():\n    return 5\n"})
    _commit(repo, "change a", d(2026, 8, 10), {"src/a.py": clone("total_a") + "\n# note\n"})
    _commit(repo, "after end", d(2026, 10, 5), {"src/c.py": "def c():\n    return 6\n"})
    return repo
