"""Small shared helpers."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import List


def slug(text: str) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", text.strip().lower(), flags=re.UNICODE).strip("-")
    return s[:60] or "item"


def sha256_of(unit: Path) -> str:
    """Content hash of a file, or of every visible file in a folder (names + bytes, sorted)."""
    h = hashlib.sha256()
    files = [unit] if unit.is_file() else sorted(p for p in unit.rglob("*") if p.is_file() and not p.name.startswith("."))
    for f in files:
        if unit.is_dir():
            h.update(str(f.relative_to(unit)).encode())
        with open(f, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()


_PARTICLES = tuple("을를이가은는의에서로와과도만")


def query_terms(query: str) -> List[str]:
    """Query words with a trailing Korean particle dropped (자막을 -> 자막), 2+ chars only."""
    out = []
    for w in re.findall(r"[\w가-힣]+", query.lower()):
        if len(w) >= 3 and w.endswith(_PARTICLES):
            w = w[:-1]
        if len(w) >= 2:
            out.append(w)
    return out
