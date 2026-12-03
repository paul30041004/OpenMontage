"""Build the 100 recipe anchors: render takes, check them, keep the best, write the manifest.

    .venv/bin/python -m voice_recipes.build [--takes 3] [--steps 25] [--only id ...] [--stage all|render|pick]

Outputs go to /Volumes/My Passport/OpenMontage/voice_recipes/ (the run stops if the drive is missing):
  takes/<id>_t<k>.wav        every take
  anchors/<id>.wav           the chosen take, edge silence trimmed, levelled to -20 LUFS
  takes.json                 per-take checks (transcript match, length, gaps, pitch, peak)
  voice_recipes_100.json     manifest in voice_library format, with prompt_text for continuation
  CATALOG.md                 one row per voice
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

from .recipes import RECIPES, SOURCES, Recipe

DRIVE = Path("/Volumes/My Passport")
OUT = DRIVE / "OpenMontage" / "voice_recipes"
REPO = Path(__file__).resolve().parent.parent
TTS_PY = DRIVE / "OpenMontage" / "projects" / "_shared" / "tts-venv" / "bin" / "python"
MIN_RATIO, MIN_SECONDS, LEVEL_LUFS = 0.85, 4.5, -20.0


def norm(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s)


def take_path(r: Recipe, k: int) -> Path:
    return OUT / "takes" / f"{r.id}_t{k}.wav"


def render_takes(recipes: List[Recipe], takes: int, steps: int) -> None:
    from tools.audio.voxcpm_tts import MODEL_DIR
    jobs = OUT / "jobs.jsonl"
    with jobs.open("w", encoding="utf-8") as f:
        for r in recipes:
            for k in range(takes):
                f.write(json.dumps({"control": r.control, "text": r.text, "cfg": r.cfg, "steps": steps,
                                    "out": str(take_path(r, k))}, ensure_ascii=False) + "\n")
    proc = subprocess.Popen([str(TTS_PY), str(Path(__file__).with_name("worker.py")), str(jobs), str(MODEL_DIR)],
                            stdout=subprocess.PIPE, text=True)
    done = 0
    for line in proc.stdout:
        if line.startswith("{"):
            ev = json.loads(line)
            if ev["event"] == "take":
                done += 1
                print(f"take {done}: {Path(ev['out']).name} {ev['seconds']}s ({ev['elapsed']}s)", flush=True)
            else:
                print(ev, flush=True)
    assert proc.wait() == 0, "worker failed"


def measure(wav: Path) -> Dict[str, Any]:
    """Length, speech span, longest inner pause, peak and median pitch of a take."""
    import librosa
    import numpy as np
    y, sr = librosa.load(str(wav), sr=16000)
    iv = librosa.effects.split(y, top_db=35)
    gaps = [(b[0] - a[1]) / sr for a, b in zip(iv[:-1], iv[1:])]
    f0 = librosa.pyin(y, fmin=60, fmax=500, sr=sr)[0]
    f0 = f0[~np.isnan(f0)]
    return {"seconds": round(len(y) / sr, 2), "speech": round(float((iv[-1][1] - iv[0][0]) / sr), 2) if len(iv) else 0.0,
            "max_gap": round(max(gaps), 2) if gaps else 0.0, "peak": round(float(np.abs(y).max()), 3),
            "f0": round(float(np.median(f0))) if len(f0) else 0}


def check_takes(recipes: List[Recipe], takes: int) -> Dict[str, List[Dict[str, Any]]]:
    from tools.tool_registry import registry
    registry.discover()
    stt = registry.get("transcriber")
    tdir = OUT / "transcripts"
    tdir.mkdir(parents=True, exist_ok=True)
    path = OUT / "takes.json"
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for r in recipes:
        rows = []
        for k in range(takes):
            wav = take_path(r, k)
            if not wav.exists():
                continue
            prev = next((x for x in results.get(r.id, []) if x["take"] == wav.name), None)
            if prev and prev.get("mtime") == wav.stat().st_mtime:
                rows.append(prev)
                continue
            res = stt.execute({"input_path": str(wav), "model_size": "medium", "language": "ko", "output_dir": str(tdir)})
            assert res.success, (wav.name, res.error)
            tj = json.loads((tdir / f"{wav.stem}_transcript.json").read_text(encoding="utf-8"))
            heard = " ".join(s["text"].strip() for s in tj["segments"])
            ratio = round(difflib.SequenceMatcher(None, norm(r.text), norm(heard)).ratio(), 3)
            rows.append({"take": wav.name, "mtime": wav.stat().st_mtime, "ratio": ratio, "heard": heard, **measure(wav)})
            print(r.id, wav.name, ratio, rows[-1]["seconds"], "s gap", rows[-1]["max_gap"], "|", heard, flush=True)
        results[r.id] = rows
        path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return results


def target_f0(control: str) -> float:
    """Typical median pitch for who the control describes; takes far from it sound like someone else."""
    c = control.lower()
    has = lambda pat: re.search(pat, c) is not None  # noqa: E731
    if has(r"\b(little|child|kid)\b"):
        return 290
    if has(r"\b(woman|female|girl|grandmother|mother)\b"):
        return 175 if has(r"\b(husky|smoky|low)\b") else 245 if has(r"\b(high|crystal)\b") else 215
    if has(r"\b(deep|bass|baritone)\b"):
        return 100
    if has(r"\b(shout\w*|loud|barking|commanding|announcer)\b"):
        return 170  # a raised male voice
    return 135 if has(r"\b(young|tenor|twenties)\b") else 120


def score(t: Dict[str, Any], control: str = "") -> float:
    """Transcript match first; long inner pauses, a near-full-scale peak and a pitch far from the described
    speaker cost a little (0.01 per semitone beyond two)."""
    if t["ratio"] < MIN_RATIO or t["seconds"] < MIN_SECONDS:
        return -1.0
    off = abs(12 * math.log2(max(t["f0"], 1) / target_f0(control))) if control else 0.0
    return round(t["ratio"] - 0.05 * max(0.0, t["max_gap"] - 0.8) - (0.02 if t["peak"] > 0.98 else 0.0)
                 - 0.01 * max(0.0, off - 2), 4)


def pick(recipes: List[Recipe], results: Dict[str, List[Dict[str, Any]]], steps: int) -> Dict[str, Any]:
    adir = OUT / "anchors"
    adir.mkdir(parents=True, exist_ok=True)
    mpath = OUT / "voice_recipes_100.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {"version": "1.0", "voices": {}}
    failed = []
    for r in recipes:
        rows = sorted(results.get(r.id, []), key=lambda t: score(t, r.control), reverse=True)
        if not rows or score(rows[0], r.control) < 0:
            failed.append(r.id)
            manifest["voices"].pop(r.id, None)
            continue
        best, anchor = rows[0], adir / f"{r.id}.wav"
        # keep 0.15 s of air at each end, then level every anchor the same
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(OUT / "takes" / best["take"]), "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,"
                        "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse,"
                        f"loudnorm=I={LEVEL_LUFS}:TP=-2:LRA=9", "-ar", "48000", "-ac", "1", str(anchor)], check=True)
        manifest["voices"][r.id] = {
            "label": r.label, "category": r.category, "voice_design": r.control, "emotion": "",
            "sample_text": r.text, "prompt_text": r.text, "sample_path": str(anchor), "device": "mps",
            "cfg": r.cfg, "steps": steps, "take": best["take"], "ratio": best["ratio"], "f0": best["f0"],
            "seconds": best["seconds"], "sha256": hashlib.sha256(anchor.read_bytes()).hexdigest()}
    order = {r.id: i for i, r in enumerate(RECIPES)}
    manifest["voices"] = dict(sorted(manifest["voices"].items(), key=lambda kv: order.get(kv[0], len(order))))
    manifest["sources"] = SOURCES
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    catalog(manifest, failed)
    return {"ok": len(manifest["voices"]), "failed": failed}


def catalog(manifest: Dict[str, Any], failed: List[str]) -> None:
    lines = ["# VoxCPM2 보이스 레시피 100", "",
             "영어 제어문(누구·음색·말투·장면)으로 디자인한 합성 목소리입니다. 실존 인물 목소리를 복제하지 않았습니다.",
             "레시피마다 테이크 여러 개를 만들어 Whisper 전사 일치율과 길이·쉼·피크를 검사하고 가장 좋은 테이크를 기준 샘플로 골랐습니다.",
             "", "| id | 이름 | 분류 | 일치율 | 길이 | 음높이 | 제어문 |", "|---|---|---|---|---|---|---|"]
    for vid, v in manifest["voices"].items():
        lines.append(f"| `{vid}` | {v['label']} | {v['category']} | {v['ratio']} | {v['seconds']}s | {v['f0']}Hz | {v['voice_design']} |")
    if failed:
        lines += ["", "기준 미달(다시 만들 것): " + ", ".join(f"`{f}`" for f in failed)]
    lines += ["", "참고 자료: " + " · ".join(manifest.get("sources", []))]
    (OUT / "CATALOG.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m voice_recipes.build")
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--stage", choices=["all", "render", "pick"], default="all")
    a = ap.parse_args()
    if not DRIVE.exists():
        sys.exit("외장하드(/Volumes/My Passport)가 연결되어 있지 않습니다.")
    sys.path.insert(0, str(REPO))
    recipes = [r for r in RECIPES if not a.only or r.id in a.only]
    (OUT / "takes").mkdir(parents=True, exist_ok=True)
    if a.stage in ("all", "render"):
        render_takes(recipes, a.takes, a.steps)
    if a.stage in ("all", "pick"):
        print(pick(recipes, check_takes(recipes, a.takes), a.steps))


if __name__ == "__main__":
    main()
