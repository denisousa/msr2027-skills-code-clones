from git import Repo

from dupskills.experiments.primary_quarterly.repos import clone_or_update


def test_clone_then_update(history_repo, tmp_path):
    remote = tmp_path / "remote.git"
    Repo.clone_from(history_repo.working_tree_dir, remote, bare=True)
    dest = tmp_path / "clones" / "owner__name"

    first = clone_or_update(str(remote), dest, timeout_s=60)
    assert first["clone_status"] == "cloned" and first["failure_reason"] == ""
    assert first["default_branch"] == "main"
    assert first["head_sha"] == history_repo.head.commit.hexsha

    marker = dest / "local-file.txt"
    marker.write_text("keep me\n")
    second = clone_or_update(str(remote), dest, timeout_s=60)
    assert second["clone_status"] == "updated"
    assert marker.read_text() == "keep me\n"  # the work tree is never reset


def test_unreachable_remote(tmp_path):
    result = clone_or_update(str(tmp_path / "missing.git"), tmp_path / "dest", timeout_s=30)
    assert result["clone_status"] == "failed"
    assert result["failure_reason"]
