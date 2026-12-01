"""Inbox watcher: settle, dedupe by content hash, brick, load into Pixeltable.

Units of work:
  inbox/music/<file>            one mixed song  -> Demucs split
  inbox/music/<folder>/...      one stem pack   -> stems as given
  inbox/video/**/<file>         one video
  inbox/text/**/<file>          one document
  inbox/format/<folder>/...     one video-format code pack -> template bricks
A unit is processed once it has been quiet for SETTLE_SECONDS. Units whose content
hash is already loaded are skipped, so restarts and re-scans are cheap.
"""

from __future__ import annotations

import collections
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Deque, Dict, Optional, Tuple

from . import config
from .util import sha256_of

# Shared with the web UI: what is queued, what is running, recent log lines.
STATE: Dict[str, Any] = {"current": None, "pending": {}, "log": collections.deque(maxlen=200)}
_pending_lock = threading.Lock()


def log(line: str) -> None:
    STATE["log"].appendleft(f"{time.strftime('%H:%M:%S')} {line}")
    print(line, flush=True)


def unit_for(path: Path) -> Optional[Tuple[str, Path]]:
    """Map a changed path to (kind, unit path), or None if it is not something to process."""
    try:
        rel = path.relative_to(config.INBOX)
    except ValueError:
        return None
    parts = rel.parts
    if len(parts) < 2 or parts[0] not in config.KINDS or any(p.startswith(".") for p in parts):
        return None
    kind = parts[0]
    if path.suffix.lower() in config.PARTIAL_SUFFIXES:
        return None
    if kind in ("music", "format") and len(parts) >= 3:
        return kind, config.INBOX / kind / parts[1]
    if path.is_dir() or path.suffix.lower() not in config.KINDS[kind]:
        return None
    return kind, path


def signature(unit: Path) -> Tuple[int, float]:
    files = [unit] if unit.is_file() else [p for p in unit.rglob("*") if p.is_file()]
    if not files or any(f.suffix.lower() in config.PARTIAL_SUFFIXES for f in files):
        return (-1, 0.0)
    return sum(f.stat().st_size for f in files), max(f.stat().st_mtime for f in files)


def process(kind: str, unit: Path, *, force: bool = False) -> str:
    import importlib

    from . import db

    sha = sha256_of(unit)
    with db.LOCK:
        done = db.is_done(sha)
    if done and not force:
        return f"skip  {kind:5s} {unit.name} (이미 적재됨)"
    STATE["current"] = {"kind": kind, "name": unit.name, "since": time.time()}
    t0 = time.time()
    try:
        builder = importlib.import_module(f"brickyard.{kind}")
        rows, meta = builder.build(unit, sha)
        meta["seconds"] = round(time.time() - t0, 1)
        with db.LOCK:
            if kind == "format":
                db.drop_superseded(kind, str(unit), sha)
            db.replace_bricks(kind, sha, rows)
            db.record(sha, kind, str(unit), status="done", brick_count=len(rows), meta=meta)
        _evidence(kind, unit, sha, "done", meta=meta, rows=rows)
        return f"done  {kind:5s} {unit.name}: 브릭 {len(rows)}개 ({meta['seconds']}s)"
    except Exception as exc:  # keep watching after a bad file
        with db.LOCK:
            db.record(sha, kind, str(unit), status="error", error=f"{exc}\n{traceback.format_exc()[-1500:]}")
        _evidence(kind, unit, sha, "error", error=str(exc))
        return f"error {kind:5s} {unit.name}: {exc}"
    finally:
        STATE["current"] = None


_BRICK_FILE_COLUMNS = {"music": ("audio",), "video": ("clip", "keyframe"), "text": ("path",), "format": ("path",)}


def _evidence(kind: str, unit: Path, sha: str, status: str, *, meta: Optional[dict] = None,
              rows: Optional[list] = None, error: Optional[str] = None) -> None:
    """Append an immutable work record to the evidence store. Never fails the processing itself."""
    from . import evidence

    try:
        files = [Path(r[c]) for r in rows or [] for c in _BRICK_FILE_COLUMNS[kind] if r.get(c)]
        evidence.record(
            "brickyard",
            f"브릭 분할 {status}: {unit.name} ({kind}, 브릭 {len(rows or [])}개)",
            {
                "source": {"path": str(unit), "sha256": sha, "kind": kind},
                "status": status, "error": error, "meta": meta or {},
                "settings": {k: getattr(config, k) for k in (
                    "BAR_LENGTHS", "BEATS_PER_BAR", "DEMUCS_MODEL", "SILENCE_DB", "FADE_MS", "SCENE_DETECTOR",
                    "SCENE_THRESHOLD", "MIN_SCENE_SECONDS", "TEXT_CHUNK_CHARS", "CLIP_MODEL", "TEXT_EMBED_MODEL")},
                "bricks": evidence.fingerprint(files),
            },
            tool=f"brickyard ({kind})",
        )
    except Exception as exc:
        log(f"warn  evidence 기록 실패 ({unit.name}): {exc}")


def initial_units() -> Dict[Path, str]:
    units: Dict[Path, str] = {}
    for kind in config.KINDS:
        for path in sorted((config.INBOX / kind).rglob("*")):
            hit = unit_for(path)
            if hit:
                units[hit[1]] = hit[0]
    return units


def scan(force: bool = False) -> None:
    for unit, kind in initial_units().items():
        log(process(kind, unit, force=force))


def enqueue(kind: str, unit: Path, *, force: bool = False) -> None:
    with _pending_lock:
        STATE["pending"][unit] = (kind, time.time(), (-2, 0.0), force)


def watch(stop: Optional[threading.Event] = None) -> None:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    from watchdog.observers.polling import PollingObserver

    stop = stop or threading.Event()
    pending: Dict[Path, Tuple[str, float, Tuple[int, float], bool]] = STATE["pending"]

    def touch(path: Path) -> None:
        hit = unit_for(path)
        if hit:
            enqueue(*hit)

    class Handler(FileSystemEventHandler):
        def on_created(self, event):
            touch(Path(event.src_path))

        def on_modified(self, event):
            touch(Path(event.src_path))

        def on_moved(self, event):
            touch(Path(event.dest_path))

    with _pending_lock:
        for unit, kind in initial_units().items():
            pending[unit] = (kind, 0.0, (-2, 0.0), False)

    observer = PollingObserver(timeout=2) if config.USE_POLLING else Observer()
    observer.schedule(Handler(), str(config.INBOX), recursive=True)
    observer.start()
    log(f"watching {config.INBOX} (settle {config.SETTLE_SECONDS}s, "
        f"{'polling' if config.USE_POLLING else 'native events'})")
    try:
        while not stop.is_set():
            ready = []
            now = time.time()
            with _pending_lock:
                for unit, (kind, last, sig, force) in list(pending.items()):
                    if now - last < config.SETTLE_SECONDS:
                        continue
                    if not unit.exists():
                        del pending[unit]
                        continue
                    cur = signature(unit)
                    if cur != sig or cur[0] < 0:  # still growing / partial: check again later
                        pending[unit] = (kind, now, cur, force)
                        continue
                    ready.append((kind, unit, force))
                    del pending[unit]
            for kind, unit, force in ready:
                log(process(kind, unit, force=force))
            stop.wait(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()
