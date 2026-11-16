"""Stage 4: consolidate the human and agent decisions (human label wins on disagreement)."""

from dupskills.cli import run_stage
from dupskills.skill_validation import consolidate_skill_validation

if __name__ == "__main__":
    run_stage("4_consolidate_skill_validation", consolidate_skill_validation)
