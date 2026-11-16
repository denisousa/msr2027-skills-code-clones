import pytest

from tests.fixtures.git_repos import build_history_repo, build_quarterly_repo, build_squash_repo


@pytest.fixture
def history_repo(tmp_path):
    """Repository with merges, a skill lifecycle, and duplication-related commits."""
    return build_history_repo(tmp_path / "history")


@pytest.fixture
def squash_repo(tmp_path):
    """Repository without merge commits."""
    return build_squash_repo(tmp_path / "squash")


@pytest.fixture
def quarterly_repo(tmp_path):
    """Python repository spanning 2025-Q1 .. 2026-Q3 with an adoption in 2025-Q3."""
    return build_quarterly_repo(tmp_path / "quarterly")
