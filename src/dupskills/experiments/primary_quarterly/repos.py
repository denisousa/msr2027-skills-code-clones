"""Moved to `dupskills.repos` (feature 004, research R2); kept so 002's code runs unchanged.

`skill_introductions` here fills `intro_quarter` with the calendar quarter, as 002 expects.
"""

from datetime import datetime

from git import Repo

from dupskills.experiments.primary_quarterly.quarters import quarter_label
from dupskills.repos import (
    anchor_commit,
    clone_or_update,
    commit_times,
    default_branch,
    repo_slug,
    repository_adoption,
)
from dupskills.repos import skill_introductions as _skill_introductions

__all__ = [
    "anchor_commit",
    "clone_or_update",
    "commit_times",
    "default_branch",
    "repo_slug",
    "repository_adoption",
    "skill_introductions",
]


def skill_introductions(repo: Repo, ref: str, skill_id: str, path: str, end: datetime) -> dict:
    return _skill_introductions(repo, ref, skill_id, path, end, period_label=quarter_label)
