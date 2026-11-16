import pandas as pd

from dupskills.experiments.primary_quarterly.primary_selection import select_primary_repositories

LANGUAGES = {"Python": "py", "Java": "java", "C#": "cs", "Ruby": "rb", "C": "c", "PHP": "php"}
SUPPORTED = {"py", "java", "cs", "rb"}


def _inputs():
    decisions = pd.DataFrame(
        {
            "ref": ["p1", "p2", "s1", "n1"],
            "final_decision": ["primary", "primary", "secondary", "not_relevant"],
        }
    )
    population = pd.DataFrame(
        [
            # repo, path, content_sha, filename
            ("py/app", ".claude/skills/a/SKILL.md", "p1", "SKILL.md"),
            ("py/app", ".claude/skills/b/SKILL.md", "p2", "SKILL.md"),
            ("ts/web", "skills/a/SKILL.md", "p1", "SKILL.md"),
            ("nolang/x", "SKILL.md", "p2", "SKILL.md"),
            ("rb/fork", "SKILL.md", "p1", "SKILL.md"),
            ("lower/case", "skills/a/skill.md", "p1", "skill.md"),
            ("sec/only", "SKILL.md", "s1", "SKILL.md"),
            ("none/only", "SKILL.md", "n1", "SKILL.md"),
        ],
        columns=["repo_full_name", "path", "content_sha", "filename"],
    )
    population["skill_id"] = population["repo_full_name"] + ":" + population["path"]
    meta = pd.DataFrame(
        [
            ("py/app", "Python", 3, 0),
            ("ts/web", "TypeScript", 50, 0),
            ("nolang/x", None, 0, 0),
            ("rb/fork", "Ruby", 9, 1),
            ("sec/only", "Python", 1, 0),
        ],
        columns=["full_name", "language", "stars", "is_fork"],
    )
    return decisions, population, meta


def test_selects_only_primary_skill_md_copies():
    repos, _ = select_primary_repositories(*_inputs(), LANGUAGES, SUPPORTED)
    assert list(repos["repo_full_name"]) == ["nolang/x", "py/app", "rb/fork", "ts/web"]
    app = repos.set_index("repo_full_name").loc["py/app"]
    assert app["skill_ids"] == "py/app:.claude/skills/a/SKILL.md;py/app:.claude/skills/b/SKILL.md"
    assert app["content_shas"] == "p1;p2"
    assert app["n_primary_copies"] == 2
    assert app["url"] == "https://github.com/py/app"
    assert app["repo_slug"] == "py__app"
    assert app["sha_status"] == "gitskills_no_sha"


def test_eligibility_and_reasons():
    repos, _ = select_primary_repositories(*_inputs(), LANGUAGES, SUPPORTED)
    r = repos.set_index("repo_full_name")
    assert (r.loc["py/app", "eligibility"], r.loc["py/app", "language_code"]) == ("eligible", "py")
    assert r.loc["py/app", "exclusion_reason"] == ""
    assert r.loc["ts/web", "exclusion_reason"] == "unsupported_language"
    assert r.loc["nolang/x", "exclusion_reason"] == "unknown_language"
    assert r.loc["rb/fork", "exclusion_reason"] == "fork"
    assert set(r.loc[["ts/web", "nolang/x", "rb/fork"], "eligibility"]) == {"excluded"}


def test_funnel_counts():
    _, funnel = select_primary_repositories(*_inputs(), LANGUAGES, SUPPORTED)
    f = funnel.set_index(["step", "reason", "language"])["n_repositories"]
    assert f[("primary_repositories", "", "")] == 4
    assert f[("eligible", "", "Python")] == 1
    assert f[("excluded", "unsupported_language", "TypeScript")] == 1
    assert f[("excluded", "unknown_language", "")] == 1
    assert f[("excluded", "fork", "Ruby")] == 1
