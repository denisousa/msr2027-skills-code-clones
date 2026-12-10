"""Stage 9: qualitative coding sheets for the curated primary skills."""

from dupskills.cli import run_stage
from dupskills.coding_sheets import add_arguments, run

if __name__ == "__main__":
    run_stage("9_build_coding_sheets", run, add_arguments)
