"""Repository cloning, anchoring, and skill-adoption detection (shared by features 001 and 002)."""

import base64
import os
from datetime import datetime
from pathlib import Path

from git import Commit, GitCommandError, Repo

from dupskills.experiments.primary_quarterly.quarters import quarter_label
from dupskills.io import now_iso
from dupskills.timeutil import to_iso, to_utc


def repo_slug(full_name: str) -> str:
    return full_name.replace("/", "__")


def default_branch(repo: Repo) -> str:
    """Branch `origin/HEAD` points to; the active branch when there is no remote."""
    try:
        ref = repo.git.symbolic_ref("refs/remotes/origin/HEAD").strip()
        return ref.rsplit("/", 1)[-1] if ref.startswith("refs/remotes/origin/") else ref
    except GitCommandError:
        return repo.active_branch.name


def anchor_commit(repo: Repo, branch: str, end: datetime) -> Commit | None:
    """Last first-parent commit of `branch` committed at or before `end`."""
    sha = repo.git.rev_list("-1", "--first-parent", f"--before={to_iso(to_utc(end))}", branch)
    return repo.commit(sha.strip()) if sha.strip() else None


def commit_times(commit: Commit) -> dict[str, str]:
    return {
        "committed_at": to_iso(commit.committed_datetime),
        "authored_at": to_iso(commit.authored_datetime),
    }


# --------------------------------------------------------------------------- cloning


def _auth_env(token: str | None) -> dict[str, str]:
    """Pass the token as an HTTP header through git's environment config (never on disk)."""
    if not token:
        return {}
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {basic}",
    }


def clone_or_update(url: str, dest: Path, timeout_s: int, token: str | None = None) -> dict:
    """Clone `url` into `dest`, or fetch when it exists; never touches an existing work tree."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", **_auth_env(token)}
    result = {"clone_status": "failed", "failure_reason": "", "default_branch": "", "head_sha": ""}
    try:
        if (dest / ".git").exists():
            repo = Repo(dest)
            repo.git.fetch("--prune", "origin", env=env, kill_after_timeout=timeout_s)
            status = "updated"
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            repo = Repo.clone_from(url, dest, env=env, kill_after_timeout=timeout_s)
            status = "cloned"
        # OmniCCG copies the clone and analyzes its HEAD, so HEAD (not origin/<branch>) is the
        # reference of every later stage; a fetch updates remote refs only.
        result |= {
            "clone_status": status,
            "default_branch": default_branch(repo),
            "head_sha": repo.head.commit.hexsha,
        }
    except (GitCommandError, OSError, ValueError) as exc:
        message = str(exc).replace(token, "***") if token else str(exc)
        result["failure_reason"] = " ".join(message.split())[:500]
    result["fetched_at"] = now_iso()
    return result


# --------------------------------------------------------------------------- adoption


def _log(repo: Repo, ref: str, path: str, diff_filter: str) -> list[Commit]:
    """Commits that added (A) or deleted (D) `path` on `ref`'s history, newest first."""
    out = repo.git.log(
        "--follow", f"--diff-filter={diff_filter}", "--format=%H", ref, "--", path
    ).split()
    return [repo.commit(sha) for sha in out]


def skill_introductions(repo: Repo, ref: str, skill_id: str, path: str, end: datetime) -> dict:
    """Introduction of one skill path (following renames) and its later deletion, if any."""
    row = {
        "skill_id": skill_id,
        "path": path,
        "intro_sha": "",
        "intro_authored_at": "",
        "intro_committed_at": "",
        "intro_quarter": "",
        "removed_sha": "",
        "removed_at": "",
        "readded": False,
        "status": "not_in_history",
    }
    added = _log(repo, ref, path, "A")
    if not added:
        return row
    intro = added[-1]
    deleted = [c for c in _log(repo, ref, path, "D") if c.committed_date >= intro.committed_date]
    row |= {
        "intro_sha": intro.hexsha,
        "intro_authored_at": to_iso(intro.authored_datetime),
        "intro_committed_at": to_iso(intro.committed_datetime),
        "intro_quarter": quarter_label(intro.committed_datetime),
        "readded": len(added) > 1,
        "status": "after_window" if to_utc(intro.committed_datetime) > end else "recovered",
    }
    if deleted:
        row |= {
            "removed_sha": deleted[0].hexsha,
            "removed_at": to_iso(deleted[0].committed_datetime),
        }
    return row


def repository_adoption(intros: list[dict], start: datetime, end: datetime) -> dict:
    """Earliest primary-skill introduction of a repository (FR-006)."""
    found = [r for r in intros if r["intro_committed_at"]]
    if not found:
        return {
            "adoption_sha": "",
            "adoption_committed_at": "",
            "adoption_quarter": "",
            "adoption_skill_id": "",
            "n_primary_skills": len(intros),
            "status": "adoption_unknown",
            "reason": "no primary skill path found in the default branch history",
        }
    first = min(found, key=lambda r: to_utc(datetime.fromisoformat(r["intro_committed_at"])))
    when = to_utc(datetime.fromisoformat(first["intro_committed_at"]))
    status = "before_window" if when < start else "after_window" if when > end else "recovered"
    return {
        "adoption_sha": first["intro_sha"],
        "adoption_committed_at": first["intro_committed_at"],
        "adoption_quarter": first["intro_quarter"],
        "adoption_skill_id": first["skill_id"],
        "n_primary_skills": len(intros),
        "status": status,
        "reason": "",
    }
