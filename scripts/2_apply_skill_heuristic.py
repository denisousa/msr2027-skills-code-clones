"""Stage 2: apply the versioned skill heuristic to the RQ1 population."""

from dupskills.candidates import apply_skill_heuristic
from dupskills.cli import run_stage


def add_arguments(parser):
    parser.add_argument("--heuristic", help="path to the heuristic YAML (default from config)")


if __name__ == "__main__":
    run_stage("2_apply_skill_heuristic", apply_skill_heuristic, add_arguments)
