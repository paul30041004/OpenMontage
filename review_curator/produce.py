"""script.json -> narration, timed props, Remotion render, review stills and upload texts."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

REPO = Path(__file__).resolve().parent.parent
COMPOSER = REPO / "remotion-composer"
STAGE = COMPOSER / "projects" / "review-curator"
TEMPLATE = Path(__file__).resolve().parent / "remotion"
LEAD, GAP, TAIL = 0.3, 0.3, 1.4
# the review voice, locked: its anchor lives here so rebuilding voice_library/ cannot change it
# (voice_library review_honest, picked by ear from a six-voice trial; review_compare sounded less trustworthy)
VOICE = {"key": "review_honest", "anchor": Path(__file__).resolve().parent / "voice" / "review_honest.wav",
         "sha256": "c9ded718f844c075eb20064980dfd675196ee3326845afc4a4e05f17a8e9b4e3",
         "emotion": "솔직하고 직설적으로, 리뷰하듯이", "prompt_text": "솔직히 말해서, 이건 별로예요."}
TAKES = 3           # takes per beat; the one closest to the anchor and to the other beats is kept
RATE_TOL = 0.05     # beats whose pace is off the shared pace by more than this are time-stretched (at most 12%)
LEVEL_LUFS = -20.0  # every beat is levelled to the same loudness before the mix


def norm(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s)


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out), 3)


def locked_anchor() -> str:
    anchor = VOICE["anchor"]
    digest = hashlib.sha256(anchor.read_bytes()).hexdigest() if anchor.exists() else "missing"
    assert digest == VOICE["sha256"], f"review voice anchor changed or missing: {anchor} ({digest})"
    return str(anchor)


def features(wav: Path, text: str) -> Dict[str, Any]:
    """Pitch (median F0), pace (Hangul syllables per second of speech) and timbre (mean MFCC) of a clip."""
    import librosa
    import numpy as np
    y, sr = librosa.load(str(wav), sr=16000)
    y, _ = librosa.effects.trim(y, top_db=35)
    f0 = librosa.pyin(y, fmin=60, fmax=400, sr=sr)[0]
    f0 = f0[~np.isnan(f0)]
    speech = sum(e - s for s, e in librosa.effects.split(y, top_db=35)) / sr
    syl = len(re.sub(r"[^가-힣]", "", text))
    return {"f0": float(np.median(f0)) if len(f0) else 0.0, "rate": syl / max(speech, 0.1),
            "mfcc": librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)[1:].mean(1)}


def consistency(f: Dict[str, Any], ref: Dict[str, Any]) -> float:
    """Distance from the shared voice. Pitch weighs most (it cannot be fixed afterwards), pace less (atempo
    fixes it), timbre only breaks ties (mean MFCC moves with the words as much as with the voice)."""
    import numpy as np
    return round(abs(semitones(f, ref)) / 0.7 + abs(f["rate"] / ref["rate"] - 1) / 0.15
                 + float(np.linalg.norm(f["mfcc"] - ref["mfcc"]) / np.linalg.norm(ref["mfcc"])) / 0.2, 3)


def semitones(f: Dict[str, Any], ref: Dict[str, Any]) -> float:
    import numpy as np
    return float(12 * np.log2(max(f["f0"], 1) / max(ref["f0"], 1)))


def heard_ratio(stt: Any, wav: Path, text: str, tdir: Path) -> tuple:
    r = stt.execute({"input_path": str(wav), "model_size": "medium", "language": "ko", "output_dir": str(tdir)})
    assert r.success, (wav.name, r.error)
    tj = json.loads((tdir / f"{wav.stem}_transcript.json").read_text(encoding="utf-8"))
    heard = " ".join(s["text"].strip() for s in tj["segments"])
    return round(difflib.SequenceMatcher(None, norm(text), norm(heard)).ratio(), 3), heard


def voice(project: Path, script: Dict[str, Any], voice_key: str, only: List[str], takes: int = TAKES) -> Dict[str, Any]:
    from tools.tool_registry import registry
    import numpy as np
    registry.discover()
    stt = registry.get("transcriber")
    if voice_key == VOICE["key"]:
        anchor, vox = locked_anchor(), registry.get("voxcpm_tts")

        def speak(text: str, wav: Path) -> Any:
            return vox.execute({"text": text, "reference_audio": anchor, "prompt_text": VOICE["prompt_text"],
                                "emotion": VOICE["emotion"], "device": "mps", "timesteps": 8, "output_path": str(wav)})
    else:
        lib = registry.get("voice_library_tts")

        def speak(text: str, wav: Path) -> Any:
            return lib.execute({"text": text, "voice": voice_key, "device": "mps", "output_path": str(wav)})
    adir, tdir, kdir = project / "audio", project / "transcripts", project / "audio" / "takes"
    tdir.mkdir(parents=True, exist_ok=True)
    kdir.mkdir(parents=True, exist_ok=True)
    check_path = project / "audio_check.json"
    check = json.loads(check_path.read_text(encoding="utf-8")) if check_path.exists() else {}
    todo = [b for b in script["beats"] if (b["id"] in only if only else not (adir / f"{b['id']}.wav").exists())]

    # 1. takes: every beat several times, each transcribed and measured
    cands: Dict[str, List[Dict[str, Any]]] = {}

    def take(b: Dict[str, Any]) -> None:
        k = len(cands.setdefault(b["id"], []))
        wav = kdir / f"{b['id']}_t{k}.wav"
        r = speak(b["tts"], wav)
        assert r.success, (b["id"], r.error)
        ratio, heard = heard_ratio(stt, wav, b["tts"], kdir)
        cands[b["id"]].append({"wav": wav, "ratio": ratio, "heard": heard, **features(wav, b["tts"])})
        print(b["id"], f"take{k}", ratio, round(cands[b["id"]][-1]["f0"]), "Hz |", heard, flush=True)

    for b in todo:
        for _ in range(takes):
            take(b)

    # 2. pick: drop takes that were misread, then keep the one nearest the shared voice
    #    (median pitch and pace over all good takes of every beat, mean timbre)
    def good(bid: str) -> List[Dict[str, Any]]:
        cs = cands[bid]
        return [c for c in cs if c["ratio"] >= max(x["ratio"] for x in cs) - 0.03]

    pool = [c for b in todo for c in good(b["id"])]
    shared = {"f0": float(np.median([c["f0"] for c in pool])), "rate": float(np.median([c["rate"] for c in pool])),
              "mfcc": np.mean([c["mfcc"] for c in pool], axis=0)}
    for b in todo:
        # a beat whose best take is still more than a semitone off gets up to `takes` more tries
        for _ in range(takes):
            if abs(semitones(min(good(b["id"]), key=lambda c: consistency(c, shared)), shared)) <= 1.0:
                break
            take(b)
        best = min(good(b["id"]), key=lambda c: consistency(c, shared))
        wav = adir / f"{b['id']}.wav"
        # 3. pace and level: stretch an outlier toward the shared pace, then level to the same loudness
        stretch = shared["rate"] / best["rate"]
        tempo = min(1.12, max(0.88, stretch)) if abs(stretch - 1) > RATE_TOL else 1.0
        af = (f"atempo={tempo:.3f}," if tempo != 1.0 else "") + f"loudnorm=I={LEVEL_LUFS}:TP=-2:LRA=7"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(best["wav"]), "-af", af, "-ar", "48000", "-ac", "1", str(wav)],
                       check=True)
        ratio, heard = heard_ratio(stt, wav, b["tts"], tdir)
        check[b["id"]] = {"voice": voice_key, "take": best["wav"].name, "score": consistency(best, shared),
                          "f0": round(best["f0"]), "semitones": round(semitones(best, shared), 2), "rate": round(best["rate"], 2), "tempo": round(tempo, 3),
                          "ratio": ratio, "duration": duration(wav), "expected": b["tts"], "heard": heard}
        print(b["id"], "->", best["wav"].name, check[b["id"]]["f0"], "Hz", check[b["id"]]["rate"], "syl/s",
              "tempo", check[b["id"]]["tempo"], "|", heard, flush=True)
    check["_shared"] = {"f0": round(shared["f0"]), "rate": round(shared["rate"], 2)}
    check_path.write_text(json.dumps(check, ensure_ascii=False, indent=2), encoding="utf-8")
    return check


def timer(words: List[Dict[str, Any]], spoken: str, dur: float) -> Callable[[int], float]:
    """Spoken-text offset -> seconds into the clip, by share of characters along the transcript's word timings."""
    total = len(norm(spoken)) or 1
    spans, acc = [], 0
    for w in words:
        n = len(norm(w["word"]))
        if n:
            spans.append((acc, n, w["start"], w["end"]))
            acc += n
    if not spans:
        return lambda off: dur * len(norm(spoken[:off])) / total

    def at(off: int) -> float:
        target = acc * len(norm(spoken[:off])) / total
        for c0, n, s, e in spans:
            if target <= c0 + n:
                return round(s + (e - s) * max(0.0, target - c0) / n, 3)
        return round(spans[-1][3], 3)
    return at


def props(project: Path, script: Dict[str, Any], research: Dict[str, Any]) -> Dict[str, Any]:
    t, beats = LEAD, []
    for b in script["beats"]:
        wav = project / "audio" / f"{b['id']}.wav"
        dur = duration(wav)
        tj = json.loads((project / "transcripts" / f"{b['id']}_transcript.json").read_text(encoding="utf-8"))
        words = [w for s in tj["segments"] for w in s.get("words", [])]
        at = timer(words, b["tts"], dur)
        caps = [{"text": c["text"], "s": round(t + at(c["s0"]), 3)} for c in b["captions"]]
        for i, c in enumerate(caps):
            c["e"] = caps[i + 1]["s"] if i + 1 < len(caps) else round(t + dur + 0.15, 3)
        beats.append({"id": b["id"], "start": round(t - (LEAD if not beats else GAP / 2), 3), "audio": f"audio/{b['id']}.wav",
                      "audioStart": round(t, 3), "audioDur": dur, "screen": b["screen"],
                      "cues": {k: round(t + at(v), 3) for k, v in b["cues"].items()}, "captions": caps})
        t += dur + GAP
    for i, b in enumerate(beats):
        b["end"] = beats[i + 1]["start"] if i + 1 < len(beats) else round(t - GAP + TAIL, 3)
    A, B = script["products"]
    out = {"fps": 30, "totalSeconds": beats[-1]["end"], "products": [
        {"key": p["key"], "short": p["short"], "name": p["name"], "model": p.get("model") or ""} for p in (A, B)],
        "colors": research.get("colors") or {"A": "#ff7a59", "B": "#4da3ff"},
        "disclosure": script["disclosure"]["video"], "sourceNote": research.get("source_note", ""), "beats": beats}
    (project / "props.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def render(project: Path, out: Path) -> float:
    STAGE.mkdir(parents=True, exist_ok=True)
    for f in TEMPLATE.glob("*.tsx"):
        shutil.copy2(f, STAGE / f.name)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_name(out.stem + "_raw.mp4")
    t0 = time.time()
    subprocess.run(["npx", "remotion", "render", str(STAGE / "index.tsx"), "ReviewCurator", str(raw),
                    f"--props={project / 'props.json'}", f"--public-dir={project}", "--crf=18"], cwd=COMPOSER, check=True)
    # Shorts play loud: bring narration to -14 LUFS, video stream untouched
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(out)], check=True)
    raw.unlink()
    return round(time.time() - t0, 1)


def review(project: Path, out: Path, p: Dict[str, Any]) -> Dict[str, Any]:
    rdir = project / "renders" / "review"
    rdir.mkdir(parents=True, exist_ok=True)
    stills = []
    for b in p["beats"]:
        for tag, sec in (("mid", (b["start"] + b["end"]) / 2), ("end", b["end"] - 0.4)):
            f = rdir / f"{b['id']}_{tag}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{sec:.2f}", "-i", str(out), "-frames:v", "1", str(f)], check=True)
            stills.append(str(f.relative_to(project)))
    vol = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-af", "volumedetect", "-vn", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    mean = re.search(r"mean_volume: (-?[\d.]+)", vol)
    peak = re.search(r"max_volume: (-?[\d.]+)", vol)
    rep = {"output": str(out), "duration": duration(out), "mean_db": float(mean.group(1)) if mean else None,
           "peak_db": float(peak.group(1)) if peak else None, "stills": stills}
    (project / "render_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return rep


def exports(project: Path, script: Dict[str, Any], research: Dict[str, Any]) -> Dict[str, Any]:
    A, B = script["products"]
    links = research.get("links", {})
    title = research.get("title") or f"[광고] {A['short']} vs {B['short']} {research['category']}, 단점까지 60초 정리"
    pinned = "\n".join([
        "📌 영상에 나온 제품 최저가 & 실구매 리뷰 모음",
        *[f"{i}. {p['name']}: {links.get(p['key'], '[링크]')}" for i, p in enumerate((A, B), 1)],
        "", script["disclosure"]["comment"]])
    srcs = sorted({u for p in research["products"] for s in [*p.get("specs", {}).values(), p.get("price_krw") or {}]
                   for u in [s.get("src")] if u}
                  | {u for p in research["products"] for t in p.get("complaints", []) + p.get("praise", []) for u in t.get("urls", [])})
    desc = "\n".join([script["disclosure"]["video"], "",
                      f"{A['name']} · {B['name']}의 공개 스펙과 공개 리뷰 {research['sources_read']}{research.get('basis_unit', '건')}을 정리했습니다.",
                      "제품을 직접 사용한 후기가 아니라, 공개된 자료를 정리한 영상입니다.", "",
                      "자료 출처:", *[f"- {u}" for u in srcs]])
    meta = {"title": title, "description": desc, "pinned_comment": pinned,
            "tags": research.get("tags") or [A["short"], B["short"], research["category"], "비교", "리뷰", "쇼츠"]}
    ex = project / "exports"
    ex.mkdir(exist_ok=True)
    (ex / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (ex / "pinned_comment.txt").write_text(pinned + "\n", encoding="utf-8")
    (ex / "description.txt").write_text(desc + "\n", encoding="utf-8")
    return meta
