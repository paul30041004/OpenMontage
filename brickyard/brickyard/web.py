"""Local web UI: drop files into the inboxes (music, video, text, format packs), watch progress, browse and play bricks.

Runs the inbox watcher in a background thread, so `python -m brickyard web` is the
only process needed. Binds to 127.0.0.1 by default; media is served only from the
bricks and inbox folders.
"""

from __future__ import annotations

import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from . import config, db, queries, watcher

STATIC = Path(__file__).parent / "static"


def _safe_name(name: str) -> str:
    name = Path(name.replace("\\", "/")).name.strip()
    name = re.sub(r"[\x00-\x1f/]", "_", name)
    if not name or name.startswith("."):
        raise HTTPException(400, f"잘못된 파일 이름: {name!r}")
    return name


def create_app(watch: bool) -> FastAPI:
    stop = threading.Event()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        thread = None
        if watch:
            thread = threading.Thread(target=watcher.watch, args=(stop,), daemon=True, name="brickyard-watch")
            thread.start()
        yield
        stop.set()
        if thread:
            thread.join(timeout=5)

    app = FastAPI(title="Brickyard", lifespan=lifespan)

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.get("/api/status")
    def status():
        s = queries.status()
        cur = watcher.STATE["current"]
        s["watching"] = watch
        s["current"] = cur
        s["pending"] = [{"kind": k, "name": u.name} for u, (k, *_rest) in list(watcher.STATE["pending"].items())]
        s["log"] = list(watcher.STATE["log"])[:50]
        for src in s["sources"]:
            src["error"] = (src["error"] or "").splitlines()[0] if src["error"] else None
        return s

    @app.get("/api/music/facets")
    def music_facets():
        return queries.music_facets()

    @app.get("/api/music")
    def music(stem: Optional[str] = None, bars: Optional[int] = None, section: Optional[str] = None,
              key: Optional[str] = None, title: Optional[str] = None, bpm_min: Optional[float] = None,
              bpm_max: Optional[float] = None, limit: int = 40):
        return queries.music(stem=stem, bars=bars, section=section, key=key, title=title,
                             bpm_min=bpm_min, bpm_max=bpm_max, limit=min(limit, 500))

    @app.get("/api/video")
    def video(q: Optional[str] = None, limit: int = 24):
        return queries.video(q or None, limit=min(limit, 200))

    @app.get("/api/format/facets")
    def format_facets():
        return queries.format_facets()

    @app.get("/api/format")
    def format_bricks(q: Optional[str] = None, role: Optional[str] = None, fmt: Optional[str] = None, limit: int = 30):
        return queries.format(q or None, role=role or None, fmt=fmt or None, limit=min(limit, 300))

    @app.get("/api/text")
    def text(q: Optional[str] = None, limit: int = 20):
        return queries.text(q or None, limit=min(limit, 200))

    @app.post("/api/upload")
    async def upload(kind: str = Form(...), pack: Optional[str] = Form(None), files: List[UploadFile] = File(...)):
        if kind not in config.KINDS:
            raise HTTPException(400, f"알 수 없는 종류: {kind}")
        dest = config.INBOX / kind
        if pack:
            if kind not in ("music", "format"):
                raise HTTPException(400, "묶음 폴더는 음악 스템과 영상형식에서만 쓸 수 있습니다.")
            dest = dest / _safe_name(pack)
        dest.mkdir(parents=True, exist_ok=True)
        saved, skipped = [], []
        parts = []
        for f in files:
            name = _safe_name(f.filename or "")
            if Path(name).suffix.lower() not in config.KINDS[kind]:
                skipped.append(name)
                continue
            # Write as .part first; the watcher ignores partial files until they are renamed.
            part = dest / f"{name}.part"
            with open(part, "wb") as out:
                while chunk := await f.read(1 << 20):
                    out.write(chunk)
            parts.append((part, dest / name))
        for part, final in parts:
            part.replace(final)
            saved.append(final.name)
        return {"saved": saved, "skipped": skipped, "dest": str(dest)}

    @app.post("/api/reprocess")
    def reprocess(sha: str = Form(...)):
        with db.LOCK:
            t = db.table("sources")
            rows = list(t.where(t.sha256 == sha).select(t.kind, t.path).collect())
        if not rows:
            raise HTTPException(404, "그런 소스가 없습니다.")
        unit = Path(rows[0]["path"])
        if not unit.exists():
            raise HTTPException(410, f"원본이 인박스에 없습니다: {unit}")
        watcher.enqueue(rows[0]["kind"], unit, force=True)
        return {"queued": unit.name}

    @app.get("/api/evidence")
    def evidence_list(limit: int = 50):
        from . import evidence

        return {"dir": str(evidence.EVIDENCE), "categories": evidence.CATEGORIES,
                "verify": evidence.verify(), "records": evidence.recent(min(limit, 500))}

    @app.post("/api/evidence")
    async def evidence_add(category: str = Form(...), summary: str = Form(...),
                           human_contribution: str = Form(""), tool: str = Form(""),
                           files: List[UploadFile] = File(default=[])):
        """Manual work record (e.g. hardware mastering session) with attached files."""
        import tempfile

        from . import evidence

        if category not in evidence.CATEGORIES:
            raise HTTPException(400, f"알 수 없는 분류: {category}")
        with tempfile.TemporaryDirectory(prefix="evidence-") as tmp:
            paths = []
            for f in files:
                if not f.filename:
                    continue
                p = Path(tmp) / _safe_name(f.filename)
                with open(p, "wb") as out:
                    while chunk := await f.read(1 << 20):
                        out.write(chunk)
                paths.append(p)
            try:
                rec = evidence.record(category, summary, {"source": "web-ui"}, attach=paths,
                                      human_contribution=human_contribution, tool=tool)
            except RuntimeError as exc:
                raise HTTPException(503, str(exc))
        return {"record": str(rec.relative_to(evidence.EVIDENCE)), "attachments": len(paths)}

    @app.get("/media")
    def media(path: str, download: bool = False):
        p = Path(path).resolve()
        allowed = [config.BRICKS.resolve(), config.INBOX.resolve()]
        if not any(p.is_relative_to(a) for a in allowed) or not p.is_file():
            raise HTTPException(404)
        return FileResponse(p, filename=p.name if download else None)

    return app


def serve(host: str, port: int, *, watch: bool = True) -> None:
    import uvicorn

    print(f"Brickyard 웹 화면: http://{host}:{port}", flush=True)
    uvicorn.run(create_app(watch), host=host, port=port, log_level="warning")
