"""Stage 3: build the skill validation set and blank human/agent sheets."""

from dupskills.cli import run_stage
from dupskills.skill_validation import build_skill_validation


def add_arguments(parser):
    parser.add_argument("--seed", type=int, help="sampling seed (default from config)")
    parser.add_argument("--max-population", type=int, help="validate all items up to this size")
    parser.add_argument("--sample-size", type=int, help="override Cochran's sample size")


if __name__ == "__main__":
    run_stage("3_build_skill_validation", build_skill_validation, add_arguments)
