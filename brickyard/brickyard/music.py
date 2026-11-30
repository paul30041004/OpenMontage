"""Music -> bar-aligned stem bricks.

A single file is split with Demucs (``htdemucs_6s``: vocals, drums, bass, guitar,
piano, other). A folder is treated as a ready-made stem pack (e.g. a Suno Studio
export) and its file names are mapped to stem ids. Tempo and downbeats come from
librosa; every stem is cut into non-overlapping 4/8-bar bricks.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from . import config
from .util import slug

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
NON_TONAL = {"drums", "percussion", "fx"}
PITCHES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
# Krumhansl-Kessler key profiles
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
HOP = 512


def canonical_stem(label: str) -> str:
    low = label.lower().replace("_", " ")
    for stem_id, words in STEM_KEYWORDS:
        if any(w in low for w in words):
            return stem_id
    return slug(label)


def common_prefix(names: List[str]) -> str:
    """Shared leading text of stem file names, cut back to a separator ("Song (Vocals)" -> "Song (")."""
    if len(names) < 2:
        return ""
    p = names[0]
    for s in names[1:]:
        while not s.startswith(p):
            p = p[:-1]
    m = re.search(r".*[\s_\-\(\[]", p)
    return m.group(0) if m else ""


def estimate_key(chroma: np.ndarray) -> Tuple[str | None, float]:
    profile = chroma.mean(axis=1)
    if not np.any(profile > 0):
        return None, 0.0
    best = (-2.0, None)
    for i in range(12):
        for mode, ref in (("major", MAJOR), ("minor", MINOR)):
            r = float(np.corrcoef(profile, np.roll(ref, i))[0, 1])
            if r > best[0]:
                best = (r, f"{PITCHES[i]} {mode}")
    return best[1], round(best[0], 3)


def rms_db(y: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(y)))) if y.size else 0.0
    return round(20 * np.log10(max(rms, 1e-10)), 1)


def load_stems(unit: Path) -> Tuple[Dict[str, np.ndarray], int, str]:
    """Return ({stem_id: (channels, samples)}, sample_rate, input_kind)."""
    import librosa

    if unit.is_dir():
        files = sorted(p for p in unit.iterdir()
                       if p.suffix.lower() in config.KINDS["music"] and not p.name.startswith("."))
        if not files:
            raise ValueError(f"스템 폴더에 오디오 파일이 없습니다: {unit}")
        prefix = common_prefix([f.stem for f in files])
        stems: Dict[str, np.ndarray] = {}
        sr = None
        for f in files:
            stem_id = canonical_stem(f.stem[len(prefix):] or f.stem)
            while stem_id in stems:
                stem_id += "_2"
            y, file_sr = librosa.load(str(f), sr=sr, mono=False)
            sr = sr or file_sr
            stems[stem_id] = np.atleast_2d(y)
        n = max(y.shape[1] for y in stems.values())
        return {k: np.pad(y, ((0, 0), (0, n - y.shape[1]))) for k, y in stems.items()}, int(sr), "stems"

    import torch
    from demucs.api import Separator

    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    sep = Separator(model=config.DEMUCS_MODEL, device=device, progress=False)
    y, _ = librosa.load(str(unit), sr=sep.samplerate, mono=False)
    y = np.atleast_2d(y)
    if y.shape[0] == 1:
        y = np.vstack([y, y])
    _, separated = sep.separate_tensor(torch.from_numpy(y), sep.samplerate)
    stems = {canonical_stem(k): v.cpu().numpy() for k, v in separated.items()}
    return stems, int(sep.samplerate), f"mix+demucs:{config.DEMUCS_MODEL}"


def sections(chroma: np.ndarray, bar_starts: np.ndarray) -> List[str]:
    """Per-bar section letters: agglomerative segments, similar segments share a letter."""
    import librosa

    frames = librosa.samples_to_frames(bar_starts, hop_length=HOP)
    frames = frames[frames < chroma.shape[1]]
    bar_chroma = librosa.util.sync(chroma, frames, aggregate=np.median)[:, 1:len(frames)]
    n_bars = bar_chroma.shape[1]
    if n_bars < 4:
        return ["A"] * len(bar_starts)
    bounds = list(librosa.segment.agglomerative(bar_chroma, int(np.clip(n_bars // 8, 2, 10)))) + [n_bars]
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


def build(unit: Path, sha: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    import librosa
    import soundfile as sf

    stems, sr, input_kind = load_stems(unit)
    out_root = config.BRICKS / "music" / f"{slug(unit.stem)}-{sha[:8]}"
    (out_root / "stems").mkdir(parents=True, exist_ok=True)
    for k, y in stems.items():
        sf.write(str(out_root / "stems" / f"{k}.wav"), y.T, sr, subtype="PCM_24")

    # Tempo, beats and downbeat phase on the summed mono mix
    mix = np.sum([y.mean(axis=0) for y in stems.values()], axis=0)
    onset = librosa.onset.onset_strength(y=mix, sr=sr, hop_length=HOP)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=HOP, units="frames")
    tempo = float(np.atleast_1d(tempo)[0])
    bpb = config.BEATS_PER_BAR
    if len(beats) < bpb * 2:
        raise ValueError("박자를 충분히 찾지 못했습니다. 자유 템포 곡이거나 너무 짧습니다.")
    low = mix
    if "drums" in stems:
        low = stems["drums"].mean(axis=0) + (stems["bass"].mean(axis=0) if "bass" in stems else 0)
    low_onset = librosa.onset.onset_strength(y=low, sr=sr, hop_length=HOP, fmax=200)
    scores = [float(low_onset[beats[p::bpb]].mean()) for p in range(bpb)]
    phase = int(np.argmax(scores))
    bar_starts = librosa.frames_to_samples(beats, hop_length=HOP)[phase::bpb]

    chroma = librosa.feature.chroma_cqt(y=mix, sr=sr, hop_length=HOP)
    track_key, key_conf = estimate_key(chroma)
    per_bar = sections(chroma, bar_starts)

    fade = int(sr * config.FADE_MS / 1000)
    ramp = np.linspace(0.0, 1.0, fade) if fade > 0 else None
    title = unit.stem
    rows: List[Dict[str, Any]] = []
    dropped = 0
    for stem_id, y in stems.items():
        out_dir = out_root / "bricks" / stem_id
        out_dir.mkdir(parents=True, exist_ok=True)
        for bars in sorted(set(config.BAR_LENGTHS)):
            for i in range(0, len(bar_starts) - bars, bars):
                a, b = int(bar_starts[i]), int(bar_starts[i + bars])
                seg = y[:, a:b].copy()
                level = rms_db(seg)
                if level < config.SILENCE_DB:
                    dropped += 1
                    continue
                if ramp is not None and seg.shape[1] > 2 * fade:
                    seg[:, :fade] *= ramp
                    seg[:, -fade:] *= ramp[::-1]
                brick_id = f"{sha[:12]}__{stem_id}__bar{i + 1:03d}-{bars}"
                path = out_dir / f"{brick_id}.wav"
                sf.write(str(path), seg.T, sr, subtype="PCM_24")
                key, conf = (None, 0.0)
                if stem_id not in NON_TONAL:
                    key, conf = estimate_key(librosa.feature.chroma_cqt(y=seg.mean(axis=0), sr=sr, hop_length=HOP))
                rows.append({
                    "brick_id": brick_id, "source_sha": sha, "title": title, "stem": stem_id, "bars": bars,
                    "bar_start": i + 1, "bpm": round(tempo, 2), "key": key, "section": per_bar[i],
                    "start_sec": round(a / sr, 3), "duration_sec": round((b - a) / sr, 3), "rms_db": level,
                    "audio": str(path),
                    "meta": {"key_confidence": conf, "track_key": track_key, "beats_per_bar": bpb, "sample_rate": sr},
                })

    meta = {
        "title": title, "input_kind": input_kind, "stems": sorted(stems), "bpm": round(tempo, 2),
        "key": track_key, "key_confidence": key_conf, "downbeat_phase": phase, "bar_count": len(bar_starts) - 1,
        "first_downbeat_sec": round(int(bar_starts[0]) / sr, 3), "dropped_silent": dropped, "dir": str(out_root),
    }
    return rows, meta
