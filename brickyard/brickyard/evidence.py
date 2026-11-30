"""Append-only work-record (evidence) store for copyright substantiation.

Every record is written once and never modified:
  <EVIDENCE>/<category>/<YYYY-MM>/<UTC timestamp>-<id>.json   the record (read-only)
  <EVIDENCE>/files/<sha256><ext>                               attached files, content-addressed (read-only)
  <EVIDENCE>/ledger.jsonl    hash chain: each line holds the record's sha256 and the previous line's hash,
                             so editing or deleting any earlier record breaks verify()
  <EVIDENCE>/LEDGER.md       the human-readable table; one row is appended per record

Standard library only, so local-webui (a different venv) can import it too.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import platform
import shutil
import stat
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

EVIDENCE = Path(os.environ.get(
    "BRICKYARD_EVIDENCE_DIR", "/Volumes/My Passport/OpenMontage/projects/music-pipeline/evidence"
))
CATEGORIES = ("brickyard", "generation", "mastering", "composition", "arrangement", "recording", "edit", "other")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _read_only(path: Path) -> None:
    path.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)


def available() -> bool:
    parts = EVIDENCE.parts
    return not (len(parts) > 2 and parts[1] == "Volumes" and not Path(*parts[:3]).is_dir())


def store_file(src: Path) -> Dict[str, Any]:
    """Copy a file into files/ under its content hash (no-op if already stored)."""
    digest = _sha256_file(src)
    dest = EVIDENCE / "files" / f"{digest}{src.suffix.lower()}"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        _read_only(dest)
    return {"name": src.name, "sha256": digest, "bytes": src.stat().st_size, "stored": str(dest.relative_to(EVIDENCE))}


def fingerprint(paths: Iterable[Path]) -> List[Dict[str, Any]]:
    """Hash files without copying them (for large outputs that stay where they are)."""
    return [{"path": str(p), "sha256": _sha256_file(p), "bytes": p.stat().st_size} for p in paths if p.is_file()]


def record(category: str, summary: str, payload: Dict[str, Any], *, attach: Iterable[Path] = (),
           human_contribution: str = "", tool: str = "") -> Path:
    """Write one immutable record, chain it into ledger.jsonl and append a LEDGER.md row."""
    if category not in CATEGORIES:
        raise ValueError(f"unknown evidence category: {category}")
    if not available():
        raise RuntimeError(f"외장 드라이브가 연결되어 있지 않아 작업 기록을 저장할 수 없습니다: {EVIDENCE}")
    now = datetime.now(timezone.utc)
    rec_id = uuid.uuid4().hex[:10]
    doc = {
        "id": rec_id, "category": category, "created_at": now.isoformat(), "summary": summary,
        "human_contribution": human_contribution, "tool": tool, "host": platform.node(),
        "payload": payload, "attachments": [store_file(Path(p)) for p in attach],
    }
    rec_path = EVIDENCE / category / now.strftime("%Y-%m") / f"{now.strftime('%Y%m%dT%H%M%SZ')}-{rec_id}.json"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(doc, ensure_ascii=False, indent=2, default=str).encode("utf-8")
    with open(rec_path, "xb") as fh:  # "x": never overwrite
        fh.write(body)
    _read_only(rec_path)

    ledger = EVIDENCE / "ledger.jsonl"
    with open(ledger, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)  # brickyard and local-webui may append concurrently
        fh.seek(0)
        lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        prev = json.loads(lines[-1])["entry_hash"] if lines else "0" * 64
        entry = {"seq": len(lines) + 1, "created_at": doc["created_at"], "category": category,
                 "record": str(rec_path.relative_to(EVIDENCE)), "record_sha256": hashlib.sha256(body).hexdigest(),
                 "prev_hash": prev}
        entry["entry_hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        fcntl.flock(fh, fcntl.LOCK_UN)

    cell = lambda s: str(s or "—").replace("|", "/").replace("\n", " ")[:200]  # noqa: E731
    with open(EVIDENCE / "LEDGER.md", "a", encoding="utf-8") as fh:
        fh.write(f"| {now.astimezone().strftime('%Y-%m-%d')} | {cell(summary)} | {cell(category)} | {cell(tool)} | "
                 f"{cell(human_contribution)} | 자동 기록 `{rec_path.relative_to(EVIDENCE)}` |\n")
    return rec_path


def recent(limit: int = 50) -> List[Dict[str, Any]]:
    ledger = EVIDENCE / "ledger.jsonl"
    if not ledger.exists():
        return []
    entries = [json.loads(ln) for ln in ledger.read_text(encoding="utf-8").splitlines() if ln.strip()]
    out = []
    for e in reversed(entries[-limit:]):
        try:
            doc = json.loads((EVIDENCE / e["record"]).read_text(encoding="utf-8"))
        except OSError:
            doc = {}
        out.append({**e, "summary": doc.get("summary"), "human_contribution": doc.get("human_contribution"),
                    "tool": doc.get("tool"), "attachments": doc.get("attachments", [])})
    return out


def verify() -> Dict[str, Any]:
    """Re-hash every record and walk the chain. ok=False names the first broken entry."""
    ledger = EVIDENCE / "ledger.jsonl"
    if not ledger.exists():
        return {"ok": True, "entries": 0}
    prev = "0" * 64
    lines = [ln for ln in ledger.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for ln in lines:
        e = json.loads(ln)
        claimed = e.pop("entry_hash")
        if e["prev_hash"] != prev or hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest() != claimed:
            return {"ok": False, "entries": len(lines), "broken_at": e["seq"], "reason": "체인 불일치"}
        rec = EVIDENCE / e["record"]
        if not rec.exists() or hashlib.sha256(rec.read_bytes()).hexdigest() != e["record_sha256"]:
            return {"ok": False, "entries": len(lines), "broken_at": e["seq"], "reason": f"기록 파일 변경/삭제: {e['record']}"}
        prev = claimed
    return {"ok": True, "entries": len(lines)}
