"""Stage 22: compare clone counts before/after adoption; write the final dataset and figures."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.adoption_compare import run


def add_arguments(parser):
    parser.add_argument("--no-figures", action="store_true", help="skip the per-repository charts")


if __name__ == "__main__":
    run_stage("22_compare_adoption", run, add_arguments)
