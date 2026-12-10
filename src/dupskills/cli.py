"""Shared command-line entry point for the numbered pipeline scripts."""

import argparse
import logging
import sys
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from dupskills.config import DEFAULT_CONFIG, Settings, load_settings
from dupskills.io import now_iso

EXIT_OK, EXIT_FATAL, EXIT_PARTIAL = 0, 1, 2


class StageError(Exception):
    """Fatal configuration or input error: the stage cannot run."""


@dataclass
class StageContext:
    name: str
    settings: Settings
    args: argparse.Namespace
    started_at: str = field(default_factory=now_iso)
    counts: Counter = field(default_factory=Counter)
    log: logging.Logger = field(default_factory=lambda: logging.getLogger("dupskills"))

    @property
    def data_dir(self) -> Path:
        return self.settings.paths.data_dir

    def layer(self, name: str) -> Path:
        """Return `data/<raw|interim|processed>`."""
        return self.data_dir / name


def run_stage(
    name: str,
    main: Callable[[StageContext], None],
    add_arguments: Callable[[argparse.ArgumentParser], None] | None = None,
) -> None:
    parser = argparse.ArgumentParser(prog=name)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--rebuild", action="store_true", help="recompute finished units")
    parser.add_argument("--only", action="append", default=[], help="restrict to a repository")
    parser.add_argument("--log-level", default="INFO")
    if add_arguments:
        add_arguments(parser)
    args = parser.parse_args()

    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger(name)
    start = time.monotonic()
    try:
        ctx = StageContext(name=name, settings=load_settings(args.config), args=args, log=log)
        main(ctx)
    except (StageError, ValidationError, FileNotFoundError) as exc:
        log.error("fatal: %s", exc)
        sys.exit(EXIT_FATAL)

    c = ctx.counts
    log.info(
        "processed=%d skipped=%d failed=%d elapsed=%.0f",
        c["processed"],
        c["skipped"],
        c["failed"],
        time.monotonic() - start,
    )
    sys.exit(EXIT_PARTIAL if c["failed"] or c["stopped"] else EXIT_OK)
