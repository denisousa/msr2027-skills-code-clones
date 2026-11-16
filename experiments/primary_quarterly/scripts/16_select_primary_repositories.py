"""Stage 16: list repositories holding a copy of a primary duplication skill (feature 002)."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_selection import run

if __name__ == "__main__":
    run_stage("16_select_primary_repositories", run)
