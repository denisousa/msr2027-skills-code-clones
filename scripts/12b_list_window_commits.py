"""Stage 12b: every commit of the selected projects' windows, as OmniCCG `--commits` lists."""

from dupskills.before_after.stages import list_window_commits
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("12b_list_window_commits", list_window_commits)
