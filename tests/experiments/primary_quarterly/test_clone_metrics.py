from dupskills.experiments.primary_quarterly.clone_metrics import (
    cloned_lines,
    count_lines,
    total_loc,
    version_metrics,
)


def _obs(gid, state, frags):
    return {
        "genealogy_id": gid,
        "clone_class_id": "" if state == "dead" else f"{gid}@v",
        "state": state,
        "fragments": frags,
        "n_fragments": len(frags),
    }


def test_overlapping_fragments_counted_once():
    frags = [
        {"file": "a.py", "start_line": 1, "end_line": 10, "function": "f"},
        {"file": "a.py", "start_line": 5, "end_line": 12, "function": "g"},
        {"file": "b.py", "start_line": 1, "end_line": 3, "function": "h"},
    ]
    assert cloned_lines(frags) == 12 + 3


def test_version_metrics():
    observations = [
        _obs("1", "alive", [{"file": "a.py", "start_line": 1, "end_line": 4, "function": ""}] * 2),
        _obs("2", "born", [{"file": "b.py", "start_line": 1, "end_line": 2, "function": ""}]),
        _obs("3", "dead", []),
    ]
    m = version_metrics(observations, 20)
    assert (m["n_clone_classes"], m["n_fragments"], m["cloned_loc"]) == (2, 3, 6)
    assert m["clone_ratio"] == 6 / 20
    assert (m["genealogies_born"], m["genealogies_dead"]) == (1, 1)
    assert version_metrics([], 0)["clone_ratio"] is None


def test_count_lines():
    assert count_lines(b"") == 0
    assert count_lines(b"a\nb\n") == 2
    assert count_lines(b"a\nb") == 2


def test_total_loc_uses_omniccg_file_filter(quarterly_repo):
    init = next(c for c in quarterly_repo.iter_commits("HEAD") if c.summary == "init")
    # src/a.py and src/b.py have 8 lines each; tests/test_a.py is skipped ("test" in its name).
    assert total_loc(quarterly_repo, init.hexsha, "py") == 16
