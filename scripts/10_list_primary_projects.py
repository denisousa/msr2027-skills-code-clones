"""Stage 10: projects holding a curated primary skill (feature 004, US1)."""

from dupskills.before_after.stages import list_projects
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("10_list_primary_projects", list_projects)
