"""Stage 8: curation of the primary skills (manual exclusions and near-duplicates)."""

from dupskills.cli import run_stage
from dupskills.curation import add_arguments, run

if __name__ == "__main__":
    run_stage("8_curate_primary_skills", run, add_arguments)
