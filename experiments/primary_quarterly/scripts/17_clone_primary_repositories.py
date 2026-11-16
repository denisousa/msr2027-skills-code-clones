"""Stage 17: clone or update the eligible primary-skill repositories and record their anchor."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_stages import clone_repositories


def add_arguments(parser):
    parser.add_argument("--workers", type=int, default=1, help="parallel clones")


if __name__ == "__main__":
    run_stage("17_clone_primary_repositories", clone_repositories, add_arguments)
