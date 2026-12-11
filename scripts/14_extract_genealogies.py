"""Stage 14: clone genealogies (OmniCCG + MeClonDe) of every window commit of each project."""

from dupskills.before_after.genealogies import add_arguments, extract_genealogies
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("14_extract_genealogies", extract_genealogies, add_arguments)
