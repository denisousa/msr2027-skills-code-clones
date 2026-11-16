import csv
import json

import pandas as pd
import pytest

from dupskills import io


def test_write_atomic_leaves_no_partial_file(tmp_path):
    target = tmp_path / "out.csv"

    def crash(path):
        path.write_text("partial")
        raise RuntimeError("crash")

    with pytest.raises(RuntimeError):
        io.write_atomic(target, crash)
    assert not target.exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_write_csv_and_jsonl_round_trip(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    io.write_csv(df, tmp_path / "t.csv")
    assert pd.read_csv(tmp_path / "t.csv").equals(df)

    records = [{"k": 1, "v": ["á"]}, {"k": 2, "v": []}]
    io.write_jsonl(records, tmp_path / "t.jsonl")
    assert list(io.read_jsonl(tmp_path / "t.jsonl")) == records


def test_provenance_sidecar(tmp_path):
    source = tmp_path / "in.csv"
    source.write_text("a\n1\n")
    output = tmp_path / "out.csv"
    output.write_text("a\n1\n")
    io.write_provenance(
        output,
        stage="test",
        params={"seed": 1},
        inputs=[source],
        started_at="2026-10-29T10:00:00+00:00",
        counts={"rows": 1},
    )
    meta = json.loads((tmp_path / "out.csv.meta.json").read_text())
    assert meta["stage"] == "test"
    assert meta["params"] == {"seed": 1}
    assert meta["counts"] == {"rows": 1}
    assert meta["package_version"]
    assert len(meta["inputs"][0]["sha256"]) == 64
    assert meta["started_at"] and meta["finished_at"]


def test_large_input_fingerprint_uses_size_and_mtime(tmp_path, monkeypatch):
    monkeypatch.setattr(io, "HASH_LIMIT_BYTES", 1)
    source = tmp_path / "big.db"
    source.write_bytes(b"0123456789")
    fingerprint = io.fingerprint(source)
    assert fingerprint["size"] == 10 and "mtime" in fingerprint and "sha256" not in fingerprint


def test_is_done_and_log_failure(tmp_path):
    unit = tmp_path / "unit.csv"
    assert not io.is_done(unit)
    unit.write_text("x")
    assert io.is_done(unit)

    io.log_failure(tmp_path, "owner/repo", "clone failed")
    io.log_failure(tmp_path, "owner/other", "timeout")
    with open(tmp_path / "failures.csv") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["unit"] for r in rows] == ["owner/repo", "owner/other"]
    assert rows[1]["reason"] == "timeout"
