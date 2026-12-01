"""Video-format code pack -> template bricks.

A format pack is one folder in inbox/format/ holding the code that produced a
video format: the Remotion composition (.tsx), the stage scripts (.py), the art
direction (.md), prompt recipes (.json) and an optional ``format.json`` manifest
({"format", "project", "pipeline", "summary", "scenes": {id: {...}}, "parts": {name: note}}).
``parts`` gives a plain-language note per brick name (component, file, heading); it
leads the description so searches in the author's language find English-commented code.

The composition is split at its top-level declarations into scene, component,
caption and root bricks; scripts become one brick per file; markdown is split at
its ``##`` headings. Every brick keeps its file and line range, is written out as
its own file, and the whole pack is copied intact next to the bricks so the
format can be reused as a starting point.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import config
from .text import read_text
from .util import slug

DECL = re.compile(r"^(?:export\s+)?(?:const|let|type|interface|function)\s+(\w+)")
SECTION = re.compile(r"^//\s*-{2,}\s*([^-\s].*?)\s*-*\s*$")  # "// --- scenes ---", not a bare rule
SCENE = re.compile(r"^Sc\d+[a-z]?$")
CAPS = re.compile(r"^[A-Z][A-Z0-9_]*$")
JSDOC = re.compile(r"/\*\*\s*(.+?)\s*\*/", re.S)
LANG = {".tsx": "tsx", ".ts": "ts", ".py": "python", ".md": "markdown", ".json": "json"}


def _decls(lines: List[str]) -> List[Tuple[int, str, str]]:
    """(line index, name, section) for every top-level declaration, comments above it included."""
    out, section = [], "header"
    for i, line in enumerate(lines):
        m = SECTION.match(line)
        if m:
            section = m.group(1).split("—")[0].strip().lower() or section
            continue
        m = DECL.match(line)
        if m:
            start = i
            while start > 0 and lines[start - 1].startswith(("//", "/**", " *", "*/")) and not lines[start - 1].startswith("// ---"):
                start -= 1
            out.append((start, m.group(1), section))
    return out


def _role(name: str, section: str, code: str) -> str:
    if SCENE.match(name):
        return "scene"
    if section.startswith("caption"):
        return "captions"
    if section.startswith("root"):
        return "root"
    if section == "header":
        decl = next(line for line in code.splitlines() if DECL.match(line))  # skip the comments above it
        if re.match(r"(?:export\s+)?(?:type|interface)\s", decl):
            return "types"
        return "palette" if CAPS.match(name) else "helpers"
    return "component" if "React.FC" in code else "helpers"


def split_tsx(text: str) -> List[Dict[str, Any]]:
    lines = text.splitlines()
    decls = _decls(lines)
    raw = []
    for k, (start, name, section) in enumerate(decls):
        end = decls[k + 1][0] if k + 1 < len(decls) else len(lines)
        code = "\n".join(lines[start:end]).rstrip()
        raw.append({"name": name, "section": section, "start": start, "end": end, "code": code,
                    "role": _role(name, section, code)})

    # Merge: data constants ride with the declaration after them (TREES -> Sc15);
    # header types/palette/helpers and the caption/root sections become one brick each.
    merged: List[Dict[str, Any]] = []
    carry: Optional[Dict[str, Any]] = None
    for b in raw:
        if carry:
            b = {**b, "start": carry["start"], "code": carry["code"] + "\n" + b["code"]}
            carry = None
        prev = merged[-1] if merged else None
        groupable = b["role"] in {"types", "palette", "helpers", "captions", "root"}
        if prev and groupable and prev["role"] == b["role"] and prev["section"] == b["section"]:
            prev.update(end=b["end"], code=prev["code"] + "\n" + b["code"], names=prev["names"] + [b["name"]])
            continue
        if CAPS.match(b["name"]) and b["section"] != "header" and b["role"] == "helpers":
            carry = b
            continue
        merged.append({**b, "names": [b["name"]]})
    if lines and decls and decls[0][0] > 0:
        merged.insert(0, {"name": "imports", "names": ["imports"], "section": "header", "role": "header",
                          "start": 0, "end": decls[0][0], "code": "\n".join(lines[:decls[0][0]]).rstrip()})
    for b in merged:
        if b["role"] in {"types", "palette", "helpers", "captions", "root"} and len(b["names"]) > 1:
            b["name"] = {"types": "types", "palette": "palette", "helpers": "timing-helpers",
                         "captions": "captions", "root": "root"}[b["role"]]
        doc = JSDOC.search(b["code"])
        b["doc"] = doc.group(1).replace("\n", " ") if doc else ""
    return merged


def split_md(text: str) -> List[Dict[str, Any]]:
    lines = text.splitlines()
    heads = [i for i, line in enumerate(lines) if line.startswith("## ")] or [0]
    if heads[0] != 0:
        heads.insert(0, 0)
    out = []
    for k, start in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        code = "\n".join(lines[start:end]).strip()
        if not code:
            continue
        name = lines[start].lstrip("# ").strip() or "intro"
        out.append({"name": name, "names": [name], "role": "art-direction", "start": start, "end": end, "code": code,
                    "doc": code.split("\n", 1)[-1][:300]})
    return out


def whole_file(path: Path, text: str) -> List[Dict[str, Any]]:
    doc = ""
    if path.suffix == ".py":
        m = re.match(r'\s*(?:"""|\'\'\')(.+?)(?:"""|\'\'\')', text, re.S)
        doc = m.group(1).strip() if m else ""
        role = "pipeline"
    elif path.name == "format.json":
        role = "manifest"
        doc = json.loads(text).get("summary", "")
    elif path.suffix == ".json":
        role = "prompt-recipe"
        try:
            data = json.loads(text)
            doc = data.get("look_prompt", "") if isinstance(data, dict) else ""
        except ValueError:
            pass
    else:
        role = "entry"
    n = len(text.splitlines())
    return [{"name": path.stem, "names": [path.stem], "role": role, "start": 0, "end": n, "code": text.rstrip(), "doc": doc}]


def _scene_doc(manifest: Dict[str, Any], name: str) -> str:
    scenes = manifest.get("scenes", {})
    s = scenes.get(name.lower()) or scenes.get(name) or {}
    bits = [s.get("type", ""), s.get("shot_intent", ""), s.get("description", "")]
    return " · ".join(b for b in bits if b)


def build(unit: Path, sha: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    files = [unit] if unit.is_file() else sorted(p for p in unit.rglob("*") if p.is_file() and not p.name.startswith("."))
    files = [f for f in files if f.suffix.lower() in config.KINDS["format"]]
    manifest_path = next((f for f in files if f.name == "format.json"), None)
    manifest = json.loads(read_text(manifest_path)) if manifest_path else {}
    fmt = manifest.get("format") or unit.stem
    out_dir = config.BRICKS / "format" / f"{slug(fmt)}-{sha[:8]}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "bricks").mkdir(parents=True)
    pack_dir = out_dir / "pack"
    if unit.is_dir():
        shutil.copytree(unit, pack_dir, ignore=shutil.ignore_patterns(".*"))
    else:
        pack_dir.mkdir()
        shutil.copy2(unit, pack_dir / unit.name)

    rows: List[Dict[str, Any]] = []
    for f in files:
        text = read_text(f)
        rel = str(f.relative_to(unit)) if unit.is_dir() else f.name
        suffix = f.suffix.lower()
        if suffix in {".tsx", ".ts"} and "React" in text and len(text.splitlines()) > 80:
            parts = split_tsx(text)
        elif suffix == ".md" and f.name.lower() != "readme.md":
            parts = split_md(text)
        else:
            parts = whole_file(f, text)
        for b in parts:
            desc = _scene_doc(manifest, b["name"]) if b["role"] == "scene" else b["doc"]
            note = manifest.get("parts", {}).get(b["name"])
            desc = f"{note} — {desc}" if note and desc else note or desc
            n = len(rows) + 1
            path = out_dir / "bricks" / f"{n:03d}_{slug(f.stem)}__{slug(b['name'])}{f.suffix}"
            path.write_text(b["code"] + "\n", encoding="utf-8")
            rows.append({
                "brick_id": f"{sha[:12]}__{n:03d}", "source_sha": sha, "format": fmt, "project": manifest.get("project"),
                "file": rel, "role": b["role"], "name": b["name"], "lang": LANG.get(suffix, suffix.lstrip(".")),
                "start_line": b["start"] + 1, "end_line": b["end"], "code": b["code"], "description": desc,
                # what the embedding index reads: role, name and description first, then the start of the code
                "doc": f"{b['role']} {b['name']} ({rel}): {desc}\n{b['code'][:600]}",
                "path": str(path), "meta": {"names": b["names"], "section": b.get("section")},
            })

    (out_dir / "index.json").write_text(json.dumps(
        [{k: r[k] for k in ("brick_id", "file", "role", "name", "start_line", "end_line", "description", "path")} for r in rows],
        ensure_ascii=False, indent=1), encoding="utf-8")
    roles: Dict[str, int] = {}
    for r in rows:
        roles[r["role"]] = roles.get(r["role"], 0) + 1
    meta = {"title": fmt, "format": fmt, "project": manifest.get("project"), "pipeline": manifest.get("pipeline"),
            "files": len(files), "brick_count": len(rows), "roles": roles, "dir": str(out_dir), "pack": str(pack_dir)}
    return rows, meta
