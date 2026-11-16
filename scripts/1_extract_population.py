"""Stage 1: define the RQ1 population from the GitSkills database."""

from dupskills.cli import run_stage
from dupskills.population import extract_population


def add_arguments(parser):
    parser.add_argument("--batch-size", type=int, help="rows per resumable scan unit")


if __name__ == "__main__":
    run_stage("1_extract_population", extract_population, add_arguments)
