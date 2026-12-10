"""Stage 6: label the candidates outside the validated sample with the agent (feature 003)."""

from dupskills.agent_labeling import add_arguments, run
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("6_label_remaining_candidates", run, add_arguments)
