"""Run numbered scripts as subprocesses against fixture data (integration tests)."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
SCRIPT_DIRS = [ROOT / "scripts", *sorted((ROOT / "experiments").glob("*/scripts"))]


def script_path(name: str) -> Path:
    """Main pipeline scripts first, then those of the separate experiments."""
    for directory in SCRIPT_DIRS:
        if (path := directory / f"{name}.py").exists():
            return path
    raise FileNotFoundError(name)


def run_script(name: str, db: Path, data_dir: Path, *args: str, **env: str):
    environ = {
        **os.environ,
        "DUPSKILLS_PATHS__DATABASE": str(db),
        "DUPSKILLS_PATHS__DATA_DIR": str(data_dir),
        **env,
    }
    return subprocess.run(
        [
            sys.executable,
            str(script_path(name)),
            "--config",
            str(ROOT / "config" / "config.example.yaml"),
            *args,
        ],
        cwd=ROOT,
        env=environ,
        capture_output=True,
        text=True,
    )
