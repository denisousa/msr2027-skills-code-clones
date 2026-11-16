"""Stage 20: build one clone genealogy per repository over its quarterly versions."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_stages import extract_genealogies


def add_arguments(parser):
    parser.add_argument("--extractor", choices=["stub", "omniccg"], default=None)


if __name__ == "__main__":
    run_stage("20_extract_quarterly_genealogies", extract_genealogies, add_arguments)
