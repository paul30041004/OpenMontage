"""Format packs: composition split into scene/component bricks, scripts and art direction kept whole or by heading."""

import importlib
import json
from pathlib import Path

import pytest

TSX = """import React from "react";
// -------------------------------------------------------------------
// ATELIER — demo
// -------------------------------------------------------------------

type Word = { t: string };
// a type alias so it satisfies Record
export type SceneProps = { words: Word[] };

const INK = "#111";
const GOLD = "#c90";

// --- shared pieces -------------------------------------------------

/** Scripture typeset on its own card. */
const VerseCard: React.FC<{ text: string }> = ({ text }) => <div>{text}</div>;

// --- scenes --------------------------------------------------------

const TREES = [1, 2, 3];
const Sc03: React.FC = () => <div>{TREES.length}</div>;

// --- captions ------------------------------------------------------

const QUOTES = {};
const Captions: React.FC = () => null;

// --- root ----------------------------------------------------------

export const Scene: React.FC = () => <Sc03 />;
""" + "\n" * 60


@pytest.fixture
def fmt(tmp_path, monkeypatch):
    monkeypatch.setenv("BRICKYARD_ROOT", str(tmp_path / "root"))
    from brickyard import config, format as F
    importlib.reload(config)
    return importlib.reload(F)


def test_split_tsx_roles_and_merges(fmt):
    by_name = {b["name"]: b for b in fmt.split_tsx(TSX)}
    assert by_name["imports"]["role"] == "header"
    assert by_name["types"]["names"] == ["Word", "SceneProps"]
    assert by_name["palette"]["names"] == ["INK", "GOLD"]
    assert by_name["VerseCard"]["role"] == "component" and by_name["VerseCard"]["doc"] == "Scripture typeset on its own card."
    # a data constant rides with the scene after it
    assert by_name["Sc03"]["role"] == "scene" and "TREES" in by_name["Sc03"]["code"] and "TREES" not in by_name
    assert by_name["captions"]["names"] == ["QUOTES", "Captions"]
    assert by_name["Scene"]["role"] == "root"


def test_build_pack(fmt, tmp_path):
    pack = tmp_path / "demo-pack"
    pack.mkdir()
    (pack / "Composition.tsx").write_text(TSX)
    (pack / "build_props.py").write_text('"""Build props from narration."""\nprint(1)\n')
    (pack / "art-direction.md").write_text("# AD\n\n## Palette\ncream\n\n## Motion\nslow\n")
    (pack / "format.json").write_text(json.dumps({"format": "demo", "project": "p1", "summary": "demo format",
                                                  "scenes": {"sc03": {"type": "diagram", "description": "two roads"}}}))
    rows, meta = fmt.build(pack, "ab" * 32)
    roles = meta["roles"]
    assert roles["scene"] == 1 and roles["pipeline"] == 1 and roles["art-direction"] == 3 and roles["manifest"] == 1
    sc = next(r for r in rows if r["name"] == "Sc03")
    assert sc["description"] == "diagram · two roads" and sc["doc"].startswith("scene Sc03 (Composition.tsx): diagram")
    assert all(Path(r["path"]).is_file() for r in rows)
    assert (tmp_path / "root" / "bricks" / "format" / "demo-abababab" / "pack" / "Composition.tsx").is_file()


def test_query_terms_drop_korean_particles():
    from brickyard.util import query_terms
    assert query_terms("인용 구간에서는 자막을 빼는 규칙") == ["인용", "구간에서", "자막", "빼는", "규칙"]
    assert query_terms("Verse card, 돌") == ["verse", "card"]
