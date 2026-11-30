"""Read-side queries shared by the CLI and the web UI. Results are plain dicts."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import db


def _rows(q) -> List[Dict[str, Any]]:
    return [dict(r) for r in q.collect()]


def status() -> Dict[str, Any]:
    with db.LOCK:
        t = db.table("sources")
        sources = _rows(t.select(t.sha256, t.kind, t.status, t.brick_count, t.path, t.error, t.meta,
                                 t.processed_at).order_by(t.processed_at, asc=False))
        counts = {kind: db.table(name).count() for kind, name in db.BRICK_TABLE.items()}
    return {"sources": sources, "brick_counts": counts}


def music_facets() -> Dict[str, List[Any]]:
    with db.LOCK:
        t = db.table("music_bricks")
        rows = _rows(t.select(t.title, t.stem, t.section, t.key, t.bars))
    return {k: sorted({r[k] for r in rows if r[k] is not None}) for k in ("title", "stem", "section", "key", "bars")}


def music(stem: Optional[str] = None, bars: Optional[int] = None, section: Optional[str] = None,
          key: Optional[str] = None, title: Optional[str] = None, bpm_min: Optional[float] = None,
          bpm_max: Optional[float] = None, limit: int = 30) -> List[Dict[str, Any]]:
    with db.LOCK:
        t = db.table("music_bricks")
        q = t.select(t.brick_id, t.title, t.stem, t.bars, t.bar_start, t.bpm, t.key, t.section, t.start_sec,
                     t.duration_sec, t.rms_db, audio=t.audio.localpath)
        conds = [c for c in (
            t.stem == stem if stem else None,
            t.bars == int(bars) if bars else None,
            t.section == section if section else None,
            t.key == key if key else None,
            t.title == title if title else None,
            t.bpm >= float(bpm_min) if bpm_min is not None else None,
            t.bpm <= float(bpm_max) if bpm_max is not None else None,
        ) if c is not None]
        if conds:
            # Pixeltable allows a single where(); combine the filters with &.
            where = conds[0]
            for c in conds[1:]:
                where = where & c
            q = q.where(where)
        return _rows(q.order_by(t.title, t.stem, t.bars, t.bar_start).limit(int(limit)))


def video(query: Optional[str] = None, limit: int = 12) -> List[Dict[str, Any]]:
    with db.LOCK:
        t = db.table("video_bricks")
        cols = dict(clip=t.clip.localpath, keyframe=t.keyframe.localpath)
        if query:
            sim = t.keyframe.similarity(string=query)
            q = t.select(t.brick_id, t.title, t.scene, t.start_sec, t.end_sec, t.duration_sec, score=sim, **cols)
            q = q.order_by(sim, asc=False)
        else:
            q = t.select(t.brick_id, t.title, t.scene, t.start_sec, t.end_sec, t.duration_sec, **cols)
            q = q.order_by(t.title, t.scene)
        return _rows(q.limit(int(limit)))


def text(query: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    with db.LOCK:
        t = db.table("text_bricks")
        if query:
            sim = t.text.similarity(string=query)
            q = t.select(t.brick_id, t.title, t.chunk, t.heading, t.text, t.path, score=sim).order_by(sim, asc=False)
        else:
            q = t.select(t.brick_id, t.title, t.chunk, t.heading, t.text, t.path).order_by(t.title, t.chunk)
        return _rows(q.limit(int(limit)))
