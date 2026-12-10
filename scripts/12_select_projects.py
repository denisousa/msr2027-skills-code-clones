"""Stage 12: adoption, windows, rules and the top projects (feature 004, US1)."""

from dupskills.before_after.stages import select_projects
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("12_select_projects", select_projects)
