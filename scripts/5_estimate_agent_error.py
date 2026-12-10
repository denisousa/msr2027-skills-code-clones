"""Stage 5: estimate the agent's error on the human-validated sample (feature 003)."""

from dupskills.agent_error import run
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("5_estimate_agent_error", run)
