"""Pixeltable schema: one sources table plus one brick table per media kind.

Import only after ``config.require_root()`` so PIXELTABLE_HOME points at the drive.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import hashlib
import shutil
import threading
from pathlib import Path

import pixeltable as pxt
import pixeltable_pgserver.postgres_server as _pg
from pixeltable.functions.huggingface import clip, sentence_transformer

from . import config

# Pixeltable's embedded Postgres puts its unix socket in pgdata and passes that path
# unquoted inside pg_ctl -o "-k <dir>", so "/Volumes/My Passport/..." splits at the
# space and the server never starts. Keep pgdata on the drive; move only the socket.
_find_socket_dir = _pg.find_suitable_socket_dir


def _space_free_socket_dir(pgdata, runtime_path):
    socket_dir = _find_socket_dir(pgdata, runtime_path)
    if " " in str(socket_dir):
        socket_dir = runtime_path / hashlib.sha256(str(pgdata).encode()).hexdigest()[:10]
        socket_dir.mkdir(parents=True, exist_ok=True)
    return socket_dir


_pg.find_suitable_socket_dir = _space_free_socket_dir

DIR = "brickyard"
# The watcher thread and the web UI share one Pixeltable runtime; serialize access.
LOCK = threading.RLock()

# Pixeltable columns are non-nullable unless Optional; only the primary keys are required.
SCHEMAS: Dict[str, Dict[str, Any]] = {
    "sources": {
        "sha256": pxt.String, "kind": Optional[pxt.String], "path": Optional[pxt.String], "status": Optional[pxt.String],
        "error": Optional[pxt.String], "brick_count": Optional[pxt.Int], "meta": Optional[pxt.Json], "processed_at": Optional[pxt.Timestamp],
    },
    "music_bricks": {
        "brick_id": pxt.String, "source_sha": Optional[pxt.String], "title": Optional[pxt.String], "stem": Optional[pxt.String],
        "bars": Optional[pxt.Int], "bar_start": Optional[pxt.Int], "bpm": Optional[pxt.Float], "key": Optional[pxt.String], "section": Optional[pxt.String],
        "start_sec": Optional[pxt.Float], "duration_sec": Optional[pxt.Float], "rms_db": Optional[pxt.Float], "audio": Optional[pxt.Audio], "meta": Optional[pxt.Json],
    },
    "video_bricks": {
        "brick_id": pxt.String, "source_sha": Optional[pxt.String], "title": Optional[pxt.String], "scene": Optional[pxt.Int],
        "start_sec": Optional[pxt.Float], "end_sec": Optional[pxt.Float], "duration_sec": Optional[pxt.Float], "width": Optional[pxt.Int], "height": Optional[pxt.Int],
        "fps": Optional[pxt.Float], "clip": Optional[pxt.Video], "keyframe": Optional[pxt.Image], "meta": Optional[pxt.Json],
    },
    "text_bricks": {
        "brick_id": pxt.String, "source_sha": Optional[pxt.String], "title": Optional[pxt.String], "chunk": Optional[pxt.Int],
        "heading": Optional[pxt.String], "start_char": Optional[pxt.Int], "end_char": Optional[pxt.Int], "token_count": Optional[pxt.Int],
        "text": Optional[pxt.String], "path": Optional[pxt.String], "meta": Optional[pxt.Json],
    },
    "format_bricks": {
        "brick_id": pxt.String, "source_sha": Optional[pxt.String], "format": Optional[pxt.String], "project": Optional[pxt.String],
        "file": Optional[pxt.String], "role": Optional[pxt.String], "name": Optional[pxt.String], "lang": Optional[pxt.String],
        "start_line": Optional[pxt.Int], "end_line": Optional[pxt.Int], "code": Optional[pxt.String],
        "description": Optional[pxt.String], "doc": Optional[pxt.String], "path": Optional[pxt.String], "meta": Optional[pxt.Json],
    },
}
PRIMARY_KEYS = {"sources": "sha256"}
BRICK_TABLE = {"music": "music_bricks", "video": "video_bricks", "text": "text_bricks", "format": "format_bricks"}


def table(name: str) -> pxt.Table:
    return pxt.get_table(f"{DIR}.{name}")


def setup() -> None:
    pxt.create_dir(DIR, if_exists="ignore")
    for name, schema in SCHEMAS.items():
        pxt.create_table(f"{DIR}.{name}", schema, primary_key=PRIMARY_KEYS.get(name, "brick_id"), if_exists="ignore")
    # Embedding indexes are computed on insert: CLIP on video keyframes, multilingual MiniLM on text and format docs.
    table("video_bricks").add_embedding_index(
        "keyframe", idx_name="keyframe_clip", embedding=clip.using(model_id=config.CLIP_MODEL), if_exists="ignore"
    )
    table("text_bricks").add_embedding_index(
        "text", idx_name="text_minilm", string_embed=sentence_transformer.using(model_id=config.TEXT_EMBED_MODEL),
        if_exists="ignore",
    )
    table("format_bricks").add_embedding_index(
        "doc", idx_name="doc_minilm", string_embed=sentence_transformer.using(model_id=config.TEXT_EMBED_MODEL),
        if_exists="ignore",
    )


def is_done(sha: str) -> bool:
    t = table("sources")
    return t.where((t.sha256 == sha) & (t.status == "done")).count() > 0


def record(sha: str, kind: str, path: str, *, status: str, error: str | None = None,
           brick_count: int = 0, meta: Dict[str, Any] | None = None) -> None:
    t = table("sources")
    t.delete(where=t.sha256 == sha)
    t.insert([{
        "sha256": sha, "kind": kind, "path": path, "status": status, "error": error, "brick_count": brick_count,
        "meta": meta or {}, "processed_at": datetime.now(timezone.utc),
    }])


def drop_superseded(kind: str, path: str, sha: str) -> None:
    """Remove earlier loads of the same inbox unit (an edited format pack replaces its previous version)."""
    src, t = table("sources"), table(BRICK_TABLE[kind])
    old = list(src.where((src.path == path) & (src.sha256 != sha)).select(src.sha256, src.meta).collect())
    for r in old:
        t.delete(where=t.source_sha == r["sha256"])
        src.delete(where=src.sha256 == r["sha256"])
        out_dir = Path((r["meta"] or {}).get("dir", ""))
        if out_dir.name and out_dir.resolve().is_relative_to(config.BRICKS.resolve() / kind) and out_dir.is_dir():
            shutil.rmtree(out_dir)


def replace_bricks(kind: str, sha: str, rows: List[Dict[str, Any]]) -> None:
    t = table(BRICK_TABLE[kind])
    t.delete(where=t.source_sha == sha)
    if rows:
        t.insert(rows)
