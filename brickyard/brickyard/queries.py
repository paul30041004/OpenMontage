"""Read-side queries shared by the CLI and the web UI. Results are plain dicts."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import db
from .util import query_terms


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


def format_facets() -> Dict[str, List[Any]]:
    with db.LOCK:
        t = db.table("format_bricks")
        rows = _rows(t.select(t.format, t.role))
    return {k: sorted({r[k] for r in rows if r[k] is not None}) for k in ("format", "role")}


def format(query: Optional[str] = None, role: Optional[str] = None, fmt: Optional[str] = None,
           limit: int = 20) -> List[Dict[str, Any]]:
    """Format bricks. A query ranks by embedding similarity plus a keyword bonus: the
    multilingual MiniLM is weak on short Korean queries, and the bricks' names and
    notes carry exact terms (제단, 자막, 인용) worth matching literally."""
    with db.LOCK:
        t = db.table("format_bricks")
        cols = (t.brick_id, t.format, t.project, t.file, t.role, t.name, t.lang, t.start_line, t.end_line,
                t.description, t.code, t.path)
        conds = [c for c in (t.role == role if role else None, t.format == fmt if fmt else None) if c is not None]
        q = t.select(*cols, score=t.doc.similarity(string=query)) if query else t.select(*cols)
        if conds:
            q = q.where(conds[0] & conds[1] if len(conds) == 2 else conds[0])
        if not query:
            return _rows(q.order_by(t.format, t.brick_id).limit(int(limit)))
        rows = _rows(q)  # a format library is hundreds of bricks: rank all of them here
    terms = query_terms(query)
    for r in rows:
        hay = f"{r['name']} {r['description'] or ''}".lower()
        hit = sum(term in hay for term in terms) / len(terms) if terms else 0.0
        r["score"] = round(float(r["score"]) + 0.3 * hit, 4)
    return sorted(rows, key=lambda r: r["score"], reverse=True)[: int(limit)]


def text(query: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    with db.LOCK:
        t = db.table("text_bricks")
        if query:
            sim = t.text.similarity(string=query)
            q = t.select(t.brick_id, t.title, t.chunk, t.heading, t.text, t.path, score=sim).order_by(sim, asc=False)
        else:
            q = t.select(t.brick_id, t.title, t.chunk, t.heading, t.text, t.path).order_by(t.title, t.chunk)
        return _rows(q.limit(int(limit)))
