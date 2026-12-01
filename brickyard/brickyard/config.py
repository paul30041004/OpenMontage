"""Paths and tunables. Everything can be overridden with environment variables."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("BRICKYARD_ROOT", "/Volumes/My Passport/OpenMontage/brickyard"))
INBOX = ROOT / "inbox"
BRICKS = ROOT / "bricks"
PXT_HOME = Path(os.environ.get("PIXELTABLE_HOME", str(ROOT / "pxt")))

KINDS = {
    "music": {".wav", ".mp3", ".flac", ".m4a", ".aif", ".aiff", ".ogg"},
    "video": {".mp4", ".mov", ".mkv", ".webm", ".m4v"},
    "text": {".txt", ".md", ".markdown"},
    # a video format's code pack: composition, stage scripts, art direction, prompt recipes
    "format": {".tsx", ".ts", ".py", ".md", ".json"},
}
# Browser / sync partial downloads never get processed.
PARTIAL_SUFFIXES = {".crdownload", ".part", ".download", ".tmp", ".partial"}

SETTLE_SECONDS = float(os.environ.get("BRICKYARD_SETTLE_SECONDS", "5"))
USE_POLLING = os.environ.get("BRICKYARD_POLLING", "0") == "1"

# music
BAR_LENGTHS = [int(x) for x in os.environ.get("BRICKYARD_BAR_LENGTHS", "4,8").split(",") if x.strip()]
BEATS_PER_BAR = int(os.environ.get("BRICKYARD_BEATS_PER_BAR", "4"))
DEMUCS_MODEL = os.environ.get("BRICKYARD_DEMUCS_MODEL", "htdemucs_6s")
SILENCE_DB = float(os.environ.get("BRICKYARD_SILENCE_DB", "-45"))
FADE_MS = float(os.environ.get("BRICKYARD_FADE_MS", "8"))

# video
SCENE_DETECTOR = os.environ.get("BRICKYARD_SCENE_DETECTOR", "auto")  # auto | adaptive | histogram | content
SCENE_THRESHOLD = float(os.environ.get("BRICKYARD_SCENE_THRESHOLD", "3.0"))
MIN_SCENE_SECONDS = float(os.environ.get("BRICKYARD_MIN_SCENE_SECONDS", "1.0"))
CLIP_MODEL = os.environ.get("BRICKYARD_CLIP_MODEL", "openai/clip-vit-base-patch32")

# text
TEXT_CHUNK_CHARS = int(os.environ.get("BRICKYARD_TEXT_CHUNK_CHARS", "800"))
TEXT_EMBED_MODEL = os.environ.get(
    "BRICKYARD_TEXT_EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)


def require_root() -> None:
    """Refuse to run when ROOT lives on an external volume that is not mounted."""
    parts = ROOT.parts
    if len(parts) > 2 and parts[1] == "Volumes" and not Path(*parts[:3]).is_dir():
        raise SystemExit(f"외장 드라이브가 연결되어 있지 않습니다: {Path(*parts[:3])}")
    for kind in KINDS:
        (INBOX / kind).mkdir(parents=True, exist_ok=True)
        (BRICKS / kind).mkdir(parents=True, exist_ok=True)
    PXT_HOME.mkdir(parents=True, exist_ok=True)
    # Pixeltable reads its home from the environment at import time.
    os.environ["PIXELTABLE_HOME"] = str(PXT_HOME)
