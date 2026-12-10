import os
from pathlib import Path

import pytest

FAKE_CLAUDE = Path(__file__).with_name("fake_claude.py")


@pytest.fixture
def fake_claude_bin(tmp_path, monkeypatch):
    """Executable stub of the Claude CLI; its call log goes to a per-test state directory."""
    os.chmod(FAKE_CLAUDE, 0o755)
    monkeypatch.setenv("FAKE_CLAUDE_STATE", str(tmp_path / "fake-claude-state"))
    return str(FAKE_CLAUDE)
