"""Stage 21: clone counts per repository and quarter from the genealogies."""

from dupskills.cli import run_stage
from dupskills.experiments.primary_quarterly.primary_stages import compute_metrics

if __name__ == "__main__":
    run_stage("21_compute_quarterly_metrics", compute_metrics)
