"""Stem brick builder — bar-aligned stem loops as a reusable music material library.

Takes a song (e.g. a Suno download) either as one mixed file, which is split with
Demucs via ``stem_separator``, or as a folder of ready-made stems (e.g. a Suno
Studio stem export). Detects tempo and downbeats, cuts every stem into
non-overlapping 4/8-bar "bricks", drops near-silent ones, and files them with
metadata (BPM, key, bar position, loudness, section) into a shared library:

    <library_dir>/
        index.jsonl                      one JSON line per brick (all tracks)
        tracks/<track_id>/track.json     track-level analysis
        tracks/<track_id>/stems/<stem>.wav
        tracks/<track_id>/bricks/<stem>/<track_id>__<stem>__bar001-8.wav

``mode: "search"`` filters the index (stem, bpm range, key, bars, loudness).
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolStability,
    ToolTier,
)

DEFAULT_LIBRARY = "/Volumes/My Passport/OpenMontage/music_bricks"
AUDIO_EXTS = {".wav", ".flac", ".mp3", ".m4a", ".aif", ".aiff", ".ogg"}

# Suno Studio / DAW stem names -> canonical stem ids. First match wins.
STEM_KEYWORDS = [
    ("backing_vocals", ["backing vocal", "backing", "bgv"]),
    ("vocals", ["vocal", "vox", "voice"]),
    ("drums", ["drum", "kit"]),
    ("percussion", ["perc"]),
    ("bass", ["bass"]),
    ("guitar", ["guitar", "gtr"]),
    ("piano", ["piano"]),
    ("keyboard", ["keyboard", "keys", "organ", "rhodes"]),
    ("synth", ["synth", "pad"]),
    ("strings", ["string", "violin", "cello", "orchestra"]),
    ("brass", ["brass", "trumpet", "horn", "trombone"]),
    ("woodwinds", ["woodwind", "flute", "sax", "clarinet"]),
    ("fx", ["fx", "sfx", "effect"]),
    ("other", ["other", "instrumental", "inst"]),
]
NON_TONAL_STEMS = {"drums", "percussion", "fx"}

PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl-Kessler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _slug(text: str) -> str:
    s = re.sub(r"[^\w가-힣]+", "-", text.strip().lower(), flags=re.UNICODE).strip("-")
    return s or "track"


def _canonical_stem(label: str) -> str:
    low = label.lower().replace("_", " ")
    for stem_id, words in STEM_KEYWORDS:
        if any(w in low for w in words):
            return stem_id
    return _slug(label)


def _common_prefix(names: List[str]) -> str:
    """Shared leading text of stem filenames, cut back to a separator ("Song (Vocals)" -> "Song (")."""
    if len(names) < 2:
        return ""
    p = names[0]
    for s in names[1:]:
        while not s.startswith(p):
            p = p[:-1]
    m = re.search(r".*[\s_\-\(\[]", p)
    return m.group(0) if m else ""


def _estimate_key(chroma: np.ndarray) -> Dict[str, Any]:
    """Best-correlated major/minor key for a 12 x frames chroma matrix."""
    profile = chroma.mean(axis=1)
    if not np.any(profile > 0):
        return {"key": None, "key_confidence": 0.0}
    best = (-2.0, None)
    for i in range(12):
        for mode, ref in (("major", MAJOR_PROFILE), ("minor", MINOR_PROFILE)):
            r = float(np.corrcoef(profile, np.roll(ref, i))[0, 1])
            if r > best[0]:
                best = (r, f"{PITCHES[i]} {mode}")
    return {"key": best[1], "key_confidence": round(best[0], 3)}


def _rms_db(y: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(y)))) if y.size else 0.0
    return round(20 * np.log10(max(rms, 1e-10)), 1)


def _section_spans(per_bar: List[str]) -> List[Dict[str, Any]]:
    spans: List[Dict[str, Any]] = []
    for i, lab in enumerate(per_bar):
        if spans and spans[-1]["section"] == lab and spans[-1]["bar_end"] == i:
            spans[-1]["bar_end"] = i + 1
        else:
            spans.append({"section": lab, "bar_start": i + 1, "bar_end": i + 1})
    return spans


class StemBrickBuilder(BaseTool):
    name = "stem_brick_builder"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "audio_processing"
    provider = "local"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC

    dependencies = ["python:librosa", "python:soundfile"]
    install_instructions = (
        "Install dependencies:\n  pip install librosa soundfile\n"
        "Splitting a mixed file also needs Demucs (stem_separator): pip install demucs"
    )
    agent_skills = ["music"]

    capabilities = ["stem_bricks", "loop_library", "music_material_search"]
    best_for = [
        "turning Suno songs into bar-aligned stem loops for re-assembly",
        "finding a loop by stem, BPM, key and length for a background bed",
    ]
    not_good_for = [
        "free-tempo or rubato music (bars cannot be detected reliably)",
        "semantic section names (verse/chorus) — sections are similarity letters A, B, C",
    ]

    input_schema = {
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": ["build", "search"], "default": "build"},
            "source_path": {
                "type": "string",
                "description": "build: mixed song file, split into stems with Demucs. Give this or stems_dir.",
            },
            "stems_dir": {
                "type": "string",
                "description": "build: folder of ready-made stem files (e.g. Suno Studio export). Names are mapped to stem ids.",
            },
            "track_id": {"type": "string", "description": "Library id for the song. Defaults to a slug of the file/folder name."},
            "title": {"type": "string"},
            "source": {"type": "string", "default": "suno", "description": "Where the song came from, kept in metadata."},
            "library_dir": {"type": "string", "default": DEFAULT_LIBRARY},
            "bar_lengths": {"type": "array", "items": {"type": "integer"}, "default": [4, 8]},
            "beats_per_bar": {"type": "integer", "default": 4},
            "bpm": {"type": "number", "description": "Tempo hint for beat tracking (use if detection doubles/halves it)."},
            "demucs_model": {
                "type": "string",
                "enum": ["htdemucs", "htdemucs_ft", "htdemucs_6s"],
                "default": "htdemucs_6s",
                "description": "htdemucs_6s adds guitar and piano stems.",
            },
            "silence_db": {"type": "number", "default": -45.0, "description": "Bricks quieter than this RMS dBFS are dropped."},
            "fade_ms": {"type": "number", "default": 8.0, "description": "Edge fade to avoid clicks at brick boundaries."},
            "filters": {
                "type": "object",
                "description": "search: {stem, bpm_min, bpm_max, key, bars, min_db, track_id, section}",
            },
            "limit": {"type": "integer", "default": 20},
        },
    }

    resource_profile = ResourceProfile(cpu_cores=4, ram_mb=4096, vram_mb=0, disk_mb=2000, network_required=False)
    side_effects = ["writes stems, bricks and index.jsonl under library_dir"]
    user_visible_verification = ["Loop a few bricks — the start should land on beat 1 and the loop should be seamless"]

    def execute(self, inputs: Dict[str, Any]) -> ToolResult:
        library = Path(inputs.get("library_dir") or DEFAULT_LIBRARY)
        if library.parts[:2] == ("/", "Volumes") and not Path(*library.parts[:3]).is_dir():
            return ToolResult(success=False, error=f"외장 드라이브가 연결되어 있지 않습니다: {Path(*library.parts[:3])}")
        if inputs.get("mode", "build") == "search":
            return self._search(library, inputs.get("filters") or {}, int(inputs.get("limit", 20)))
        return self._build(library, inputs)

    # ---- build ----

    def _build(self, library: Path, inputs: Dict[str, Any]) -> ToolResult:
        import librosa
        import soundfile as sf

        source_path = inputs.get("source_path")
        stems_dir = inputs.get("stems_dir")
        if bool(source_path) == bool(stems_dir):
            return ToolResult(success=False, error="source_path(완성곡) 또는 stems_dir(스템 폴더) 중 하나만 지정하세요.")
        origin = Path(source_path or stems_dir).expanduser().resolve()
        if not origin.exists():
            return ToolResult(success=False, error=f"입력을 찾을 수 없습니다: {origin}")

        # 1. Collect stems -> {stem_id: source file}
        if source_path:
            stem_files = self._split(origin, inputs.get("demucs_model", "htdemucs_6s"))
            if isinstance(stem_files, ToolResult):
                return stem_files
        else:
            files = sorted(p for p in origin.iterdir() if p.suffix.lower() in AUDIO_EXTS and not p.name.startswith("."))
            if not files:
                return ToolResult(success=False, error=f"스템 폴더에 오디오 파일이 없습니다: {origin}")
            common = _common_prefix([f.stem for f in files])
            stem_files = {}
            for f in files:
                stem_id = _canonical_stem(f.stem[len(common):] or f.stem)
                while stem_id in stem_files:
                    stem_id += "_2"
                stem_files[stem_id] = f

        track_id = _slug(inputs.get("track_id") or origin.stem)
        track_dir = library / "tracks" / track_id
        if track_dir.exists():
            shutil.rmtree(track_dir)
        (track_dir / "stems").mkdir(parents=True)

        stems: Dict[str, np.ndarray] = {}
        sr = None
        for stem_id, path in stem_files.items():
            y, file_sr = librosa.load(str(path), sr=sr, mono=False)
            sr = sr or file_sr
            stems[stem_id] = np.atleast_2d(y)
        n = max(y.shape[1] for y in stems.values())
        for k, y in stems.items():
            if y.shape[1] < n:
                stems[k] = np.pad(y, ((0, 0), (0, n - y.shape[1])))
            sf.write(str(track_dir / "stems" / f"{k}.wav"), stems[k].T, sr, subtype="PCM_24")

        # 2. Tempo, beats, downbeat phase on the mono mix
        mix = np.sum([y.mean(axis=0) for y in stems.values()], axis=0)
        hop = 512
        onset = librosa.onset.onset_strength(y=mix, sr=sr, hop_length=hop)
        bpm_hint = inputs.get("bpm")
        kwargs = {"start_bpm": float(bpm_hint)} if bpm_hint else {}
        tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, units="frames", **kwargs)
        tempo = float(np.atleast_1d(tempo)[0])
        bpb = int(inputs.get("beats_per_bar", 4))
        if len(beats) < bpb * 2:
            return ToolResult(success=False, error="박자를 충분히 찾지 못했습니다. 자유 템포 곡이거나 너무 짧습니다.")

        # Downbeat = beat phase whose beats carry the most low-end onset energy.
        low = mix
        if "drums" in stems:
            low = stems["drums"].mean(axis=0) + (stems["bass"].mean(axis=0) if "bass" in stems else 0)
        low_onset = librosa.onset.onset_strength(y=low, sr=sr, hop_length=hop, fmax=200)
        scores = [float(low_onset[beats[p::bpb]].mean()) for p in range(bpb)]
        phase = int(np.argmax(scores))
        downbeat_conf = round((max(scores) - np.mean(scores)) / (np.mean(scores) + 1e-9), 3)
        bar_starts = librosa.frames_to_samples(beats, hop_length=hop)[phase::bpb]

        # 3. Key and sections from the mix chroma
        chroma_mix = librosa.feature.chroma_cqt(y=mix, sr=sr, hop_length=hop)
        track_key = _estimate_key(chroma_mix)
        sections = self._sections(chroma_mix, bar_starts, hop)

        # 4. Cut bricks
        fade = int(sr * float(inputs.get("fade_ms", 8.0)) / 1000)
        ramp = np.linspace(0.0, 1.0, fade) if fade > 0 else None
        silence_db = float(inputs.get("silence_db", -45.0))
        bar_lengths = sorted({int(b) for b in inputs.get("bar_lengths", [4, 8]) if int(b) > 0})
        title = inputs.get("title") or origin.stem
        source = inputs.get("source", "suno")
        entries: List[Dict[str, Any]] = []
        dropped = 0
        for stem_id, y in stems.items():
            out_dir = track_dir / "bricks" / stem_id
            out_dir.mkdir(parents=True, exist_ok=True)
            for bars in bar_lengths:
                for i in range(0, len(bar_starts) - bars, bars):
                    a, b = int(bar_starts[i]), int(bar_starts[i + bars])
                    seg = y[:, a:b].copy()
                    level = _rms_db(seg)
                    if level < silence_db:
                        dropped += 1
                        continue
                    if ramp is not None and seg.shape[1] > 2 * fade:
                        seg[:, :fade] *= ramp
                        seg[:, -fade:] *= ramp[::-1]
                    brick_id = f"{track_id}__{stem_id}__bar{i + 1:03d}-{bars}"
                    path = out_dir / f"{brick_id}.wav"
                    sf.write(str(path), seg.T, sr, subtype="PCM_24")
                    key = {"key": None, "key_confidence": 0.0}
                    if stem_id not in NON_TONAL_STEMS:
                        key = _estimate_key(librosa.feature.chroma_cqt(y=seg.mean(axis=0), sr=sr, hop_length=hop))
                    entries.append({
                        "brick_id": brick_id, "track_id": track_id, "title": title, "source": source,
                        "stem": stem_id, "bars": bars, "bar_start": i + 1, "beats_per_bar": bpb,
                        "bpm": round(tempo, 2), "key": key["key"], "key_confidence": key["key_confidence"],
                        "track_key": track_key["key"], "section": sections[i],
                        "start_sec": round(a / sr, 3), "duration_sec": round((b - a) / sr, 3),
                        "rms_db": level, "sample_rate": sr, "channels": seg.shape[0],
                        "path": str(path.relative_to(library)),
                    })

        track_info = {
            "track_id": track_id, "title": title, "source": source, "origin": str(origin),
            "input_kind": "mix+demucs" if source_path else "stems",
            "demucs_model": inputs.get("demucs_model", "htdemucs_6s") if source_path else None,
            "stems": sorted(stems), "bpm": round(tempo, 2), "bpm_hint": bpm_hint,
            **track_key, "beats_per_bar": bpb, "downbeat_phase": phase, "downbeat_confidence": downbeat_conf,
            "bar_count": len(bar_starts) - 1, "duration_sec": round(n / sr, 3), "sample_rate": sr,
            "sections": _section_spans(sections[: len(bar_starts) - 1]),
            "brick_count": len(entries), "dropped_silent": dropped,
        }
        (track_dir / "track.json").write_text(json.dumps(track_info, ensure_ascii=False, indent=2), encoding="utf-8")
        self._write_index(library, track_id, entries)

        return ToolResult(
            success=True,
            data={**track_info, "track_dir": str(track_dir), "index": str(library / "index.jsonl"),
                  "bricks_per_stem": {s: sum(e["stem"] == s for e in entries) for s in sorted(stems)}},
            artifacts=[str(track_dir / "track.json"), str(library / "index.jsonl")],
        )

    def _split(self, mix_path: Path, model: str):
        from tools.tool_registry import registry

        registry.discover()
        tmp = Path(tempfile.mkdtemp(prefix="bricks-demucs-"))
        r = registry.get("stem_separator").execute({"input_path": str(mix_path), "output_dir": str(tmp), "model": model, "stems": []})
        if not r.success:
            return ToolResult(success=False, error=f"Demucs 스템 분리 실패: {r.error}")
        return {_canonical_stem(k): Path(v) for k, v in r.data["stems"].items()}

    @staticmethod
    def _sections(chroma: np.ndarray, bar_starts: np.ndarray, hop: int) -> List[str]:
        """Per-bar section letters: agglomerative segments, similar segments share a letter."""
        import librosa

        frames = librosa.samples_to_frames(bar_starts, hop_length=hop)
        frames = frames[frames < chroma.shape[1]]
        bar_chroma = librosa.util.sync(chroma, frames, aggregate=np.median)[:, 1:len(frames)]
        n_bars = bar_chroma.shape[1]
        if n_bars < 4:
            return ["A"] * len(bar_starts)
        k = int(np.clip(n_bars // 8, 2, 10))
        bounds = list(librosa.segment.agglomerative(bar_chroma, k)) + [n_bars]
        labels: List[str] = []
        protos: List[np.ndarray] = []
        for j in range(len(bounds) - 1):
            v = bar_chroma[:, bounds[j]:bounds[j + 1]].mean(axis=1)
            sims = [float(np.dot(v, p) / (np.linalg.norm(v) * np.linalg.norm(p) + 1e-9)) for p in protos]
            if sims and max(sims) > 0.97:
                labels.append(chr(ord("A") + int(np.argmax(sims))))
            else:
                protos.append(v)
                labels.append(chr(ord("A") + len(protos) - 1))
        per_bar: List[str] = []
        for j, lab in enumerate(labels):
            per_bar += [lab] * (bounds[j + 1] - bounds[j])
        return per_bar + [per_bar[-1]] * (len(bar_starts) - len(per_bar))

    @staticmethod
    def _write_index(library: Path, track_id: str, entries: List[Dict[str, Any]]) -> None:
        index = library / "index.jsonl"
        kept = []
        if index.exists():
            for line in index.read_text(encoding="utf-8").splitlines():
                if line.strip() and json.loads(line).get("track_id") != track_id:
                    kept.append(line)
        kept += [json.dumps(e, ensure_ascii=False) for e in entries]
        tmp = index.with_suffix(".jsonl.tmp")
        tmp.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
        tmp.replace(index)

    # ---- search ----

    @staticmethod
    def _search(library: Path, f: Dict[str, Any], limit: int) -> ToolResult:
        index = library / "index.jsonl"
        if not index.exists():
            return ToolResult(success=False, error=f"브릭 라이브러리 목록이 없습니다: {index}")
        hits = []
        for line in index.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if f.get("stem") and e["stem"] != f["stem"]:
                continue
            if f.get("track_id") and e["track_id"] != f["track_id"]:
                continue
            if f.get("bars") and e["bars"] != int(f["bars"]):
                continue
            if f.get("section") and e["section"] != f["section"]:
                continue
            if f.get("bpm_min") and e["bpm"] < float(f["bpm_min"]):
                continue
            if f.get("bpm_max") and e["bpm"] > float(f["bpm_max"]):
                continue
            if f.get("min_db") is not None and e["rms_db"] < float(f["min_db"]):
                continue
            if f.get("key") and (e["key"] or e["track_key"] or "").lower() != str(f["key"]).lower():
                continue
            e["abs_path"] = str(library / e["path"])
            hits.append(e)
        hits.sort(key=lambda e: -e["rms_db"])
        return ToolResult(success=True, data={"count": len(hits), "results": hits[:limit]})
