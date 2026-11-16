"""Stage 19: replicate OmniCCG's quarterly selection; one row per repository and quarter."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_stages import select_versions

if __name__ == "__main__":
    run_stage("19_select_quarterly_versions", select_versions)
