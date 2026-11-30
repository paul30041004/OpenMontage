"""Text -> chunk bricks with Chonkie.

Markdown is split with Chonkie's markdown recipe (headings, paragraphs, then
sentences); plain text with the default recursive rules. Each chunk keeps its
character offsets and the nearest markdown heading above it, and is also written
out as its own .txt file.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import config
from .util import slug

HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def build(unit: Path, sha: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    from chonkie import RecursiveChunker

    text = read_text(unit)
    is_md = unit.suffix.lower() in {".md", ".markdown"}
    if is_md:
        chunker = RecursiveChunker.from_recipe("markdown", lang="en", chunk_size=config.TEXT_CHUNK_CHARS)
    else:
        chunker = RecursiveChunker(chunk_size=config.TEXT_CHUNK_CHARS)
    chunks = [c for c in chunker(text) if c.text.strip()]

    headings = [(m.start(), m.group(1)) for m in HEADING.finditer(text)] if is_md else []
    out_dir = config.BRICKS / "text" / f"{slug(unit.stem)}-{sha[:8]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    for i, c in enumerate(chunks, start=1):
        heading = None
        for pos, title in headings:
            if pos > c.start_index:
                break
            heading = title
        path = out_dir / f"chunk{i:04d}.txt"
        path.write_text(c.text, encoding="utf-8")
        rows.append({
            "brick_id": f"{sha[:12]}__chunk{i:04d}", "source_sha": sha, "title": unit.stem, "chunk": i,
            "heading": heading, "start_char": int(c.start_index), "end_char": int(c.end_index),
            "token_count": int(c.token_count), "text": c.text, "path": str(path),
            "meta": {"chunker": "recursive-markdown" if is_md else "recursive", "chunk_chars": config.TEXT_CHUNK_CHARS},
        })

    meta = {"title": unit.stem, "chunk_count": len(rows), "chars": len(text), "dir": str(out_dir)}
    return rows, meta
