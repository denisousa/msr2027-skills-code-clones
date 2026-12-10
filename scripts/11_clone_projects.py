"""Stage 11: clone or update the listed projects (feature 004, US1)."""

from dupskills.before_after.stages import clone_projects
from dupskills.cli import run_stage

if __name__ == "__main__":
    run_stage("11_clone_projects", clone_projects)
