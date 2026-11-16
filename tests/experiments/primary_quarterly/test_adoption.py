from datetime import UTC, datetime

from dupskills.experiments.primary_quarterly.repos import repository_adoption, skill_introductions

START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 9, 30, 23, 59, 59, tzinfo=UTC)
LATER = datetime(2026, 12, 31, tzinfo=UTC)


def test_renamed_and_deleted_skill(history_repo):
    row = skill_introductions(
        history_repo, "HEAD", "r:x", ".claude/skills/dedup-code/SKILL.md", LATER
    )
    added = history_repo.commit(row["intro_sha"])
    assert added.summary == "add dedup skill"
    assert row["intro_committed_at"] == "2026-02-01T12:00:00-03:00"
    assert history_repo.commit(row["removed_sha"]).summary == "remove skill"
    assert row["readded"] is False
    assert row["status"] == "recovered"


def test_quarterly_adoption(quarterly_repo):
    row = skill_introductions(quarterly_repo, "HEAD", "q:s", ".claude/skills/dedup/SKILL.md", END)
    assert row["intro_committed_at"].endswith("-03:00")
    assert row["intro_quarter"] == "2025-Q3"
    assert row["removed_sha"] == ""
    adoption = repository_adoption([row], START, END)
    assert adoption["status"] == "recovered"
    assert adoption["adoption_sha"] == row["intro_sha"]


def test_missing_path(quarterly_repo):
    row = skill_introductions(quarterly_repo, "HEAD", "q:z", "nope/SKILL.md", END)
    assert row["status"] == "not_in_history"
    assert repository_adoption([row], START, END)["status"] == "adoption_unknown"


def test_earliest_introduction_and_window_status():
    intros = [
        {
            "skill_id": "a",
            "intro_sha": "s2",
            "intro_committed_at": "2025-09-01T10:00:00+00:00",
            "intro_quarter": "2025-Q3",
        },
        {
            "skill_id": "b",
            "intro_sha": "s1",
            "intro_committed_at": "2025-05-01T10:00:00-03:00",
            "intro_quarter": "2025-Q2",
        },
    ]
    adoption = repository_adoption(intros, START, END)
    assert (adoption["adoption_sha"], adoption["n_primary_skills"]) == ("s1", 2)
    early = [{**intros[1], "intro_committed_at": "2024-05-01T10:00:00+00:00"}]
    assert repository_adoption(early, START, END)["status"] == "before_window"
    late = [{**intros[1], "intro_committed_at": "2026-11-01T10:00:00+00:00"}]
    assert repository_adoption(late, START, END)["status"] == "after_window"
