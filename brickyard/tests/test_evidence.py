"""Evidence store: immutable records, content-addressed files, tamper-evident chain."""

import importlib
import json
import os

import pytest


@pytest.fixture
def ev(tmp_path, monkeypatch):
    monkeypatch.setenv("BRICKYARD_EVIDENCE_DIR", str(tmp_path / "evidence"))
    from brickyard import evidence
    return importlib.reload(evidence)


def test_record_chain_and_ledger_row(ev, tmp_path):
    f = tmp_path / "master.wav"
    f.write_bytes(b"RIFF fake master")
    r1 = ev.record("mastering", "drum bus to tape", {"x": 1}, attach=[f], human_contribution="comp settings")
    r2 = ev.record("brickyard", "split song", {"y": 2})
    assert ev.verify() == {"ok": True, "entries": 2}
    assert not os.access(r1, os.W_OK)  # read-only
    doc = json.loads(r1.read_text())
    stored = ev.EVIDENCE / doc["attachments"][0]["stored"]
    assert stored.read_bytes() == b"RIFF fake master" and not os.access(stored, os.W_OK)
    rows = (ev.EVIDENCE / "LEDGER.md").read_text().splitlines()
    assert len(rows) == 2 and "drum bus to tape" in rows[0] and r2.name in rows[1]
    assert [e["seq"] for e in ev.recent()] == [2, 1]


def test_tampering_is_detected(ev):
    rec = ev.record("edit", "first", {})
    ev.record("edit", "second", {})
    rec.chmod(0o644)
    rec.write_text(rec.read_text().replace("first", "FORGED"))
    result = ev.verify()
    assert result["ok"] is False and result["broken_at"] == 1


def test_deleted_ledger_line_is_detected(ev):
    for i in range(3):
        ev.record("other", f"r{i}", {})
    ledger = ev.EVIDENCE / "ledger.jsonl"
    lines = ledger.read_text().splitlines()
    ledger.write_text("\n".join([lines[0], lines[2]]) + "\n")
    assert ev.verify()["ok"] is False


def test_unknown_category_rejected(ev):
    with pytest.raises(ValueError):
        ev.record("nope", "x", {})
