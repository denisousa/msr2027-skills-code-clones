"""MeClonDe genealogy requests on the fixture repositories (feature 004 contract tests)."""

from datetime import date
from pathlib import Path

from git import Repo

from dupskills.genealogy.base import DetectorConfig, GenealogyRequest

SINCE = date(2025, 5, 1)
UNTIL = date(2026, 9, 30)
EVERY_DAYS = 30


def meclonde_detector(threshold: float = 0.598) -> DetectorConfig:
    return DetectorConfig(
        name="meclonde",
        unit="methods",
        normalization="raw",
        comparator="char-ngram-dice",
        threshold=threshold,
        min_lines=5,
        review="none",
    )


def meclonde_request(repo: Repo, work_dir: Path, threshold: float = 0.598) -> GenealogyRequest:
    """Every first-parent commit of the quarterly fixture between SINCE and UNTIL, oldest first."""
    shas = repo.git.rev_list(
        "--first-parent", "--reverse", f"--since={SINCE}", f"--until={UNTIL}T23:59:59Z", "HEAD"
    ).split()
    return GenealogyRequest(
        repo_path=Path(repo.working_tree_dir),
        repo_full_name="fixture/quarterly",
        language="py",
        versions=tuple(shas),
        detector=meclonde_detector(threshold),
        work_dir=work_dir,
        selection="every_days",
        since=SINCE,
        until=UNTIL,
        every_days=EVERY_DAYS,
        git_url="https://github.com/fixture/quarterly",
    )
