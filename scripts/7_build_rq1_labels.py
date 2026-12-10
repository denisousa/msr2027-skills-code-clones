"""Stage 7: final RQ1 labels of all candidates, counts, and the primary ranking (feature 003)."""

from dupskills.cli import run_stage
from dupskills.rq1_labels import add_arguments, run

if __name__ == "__main__":
    run_stage("7_build_rq1_labels", run, add_arguments)
