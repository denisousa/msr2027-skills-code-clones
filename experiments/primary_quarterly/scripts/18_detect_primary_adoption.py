"""Stage 18: find when each primary skill entered its repository (earliest = adoption)."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_stages import detect_adoption

if __name__ == "__main__":
    run_stage("18_detect_primary_adoption", detect_adoption)
