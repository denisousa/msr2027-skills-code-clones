import pytest

from tests.fixtures.gitskills_db import build_gitskills_db


@pytest.fixture
def gitskills_db(tmp_path):
    """Path to a tiny GitSkills-shaped SQLite database."""
    return build_gitskills_db(tmp_path / "gitskills.db")
