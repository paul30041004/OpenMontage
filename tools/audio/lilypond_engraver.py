"""LilyPond music engraving tool for OpenMontage.

Engraves LilyPond (.ly) scores to PDF / PNG / SVG sheet music and MIDI.
MusicXML (.xml/.musicxml/.mxl) and MIDI (.mid/.midi) inputs are first
converted to .ly with LilyPond's bundled musicxml2ly / midi2ly.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ToolResult,
    ToolStability,
    ToolTier,
)

MUSICXML_EXTS = {".xml", ".musicxml", ".mxl"}
MIDI_EXTS = {".mid", ".midi"}


class LilyPondEngraver(BaseTool):
    name = "lilypond_engraver"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "music_engraving"
    provider = "lilypond"
    stability = ToolStability.PRODUCTION
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC

    dependencies = ["cmd:lilypond"]
    install_instructions = "Install LilyPond on macOS:\n  brew install lilypond"
    agent_skills = ["musescore-synthv-freeshow"]

    input_schema = {
        "type": "object",
        "required": ["input_path", "output_dir"],
        "properties": {
            "input_path": {
                "type": "string",
                "description": "Score to engrave: .ly, MusicXML (.xml/.musicxml/.mxl) or MIDI (.mid/.midi)."
            },
            "output_dir": {
                "type": "string",
                "description": "Directory for the engraved files (and the converted .ly, if any)."
            },
            "formats": {
                "type": "array",
                "items": {"type": "string", "enum": ["pdf", "png", "svg"]},
                "default": ["pdf", "png"],
                "description": "Sheet music output formats."
            },
            "png_resolution": {
                "type": "integer",
                "default": 150,
                "description": "PNG resolution in DPI."
            },
            "midi": {
                "type": "boolean",
                "default": True,
                "description": "Add a \\midi block when converting MusicXML. A .ly input produces MIDI only if it has its own \\midi block."
            },
            "timeout_seconds": {
                "type": "integer",
                "default": 180,
                "description": "Timeout for each LilyPond command."
            }
        }
    }

    def execute(self, params: Dict[str, Any]) -> ToolResult:
        input_path = params.get("input_path")
        if not input_path or not os.path.exists(input_path):
            return ToolResult(success=False, error=f"악보 파일을 찾을 수 없습니다: {input_path}")

        output_dir = params.get("output_dir")
        if not output_dir:
            return ToolResult(success=False, error="출력 폴더가 지정되지 않았습니다.")

        formats = [f for f in params.get("formats", ["pdf", "png"]) if f in ("pdf", "png", "svg")]
        if not formats:
            return ToolResult(success=False, error="출력 형식(pdf/png/svg)이 하나도 없습니다.")
        resolution = int(params.get("png_resolution", 150))
        timeout = int(params.get("timeout_seconds", 180))

        src = Path(input_path).resolve()
        out = Path(output_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        stem = src.stem
        ext = src.suffix.lower()

        # 1. Convert MusicXML / MIDI to .ly
        if ext == ".ly":
            ly_path = src
        elif ext in MUSICXML_EXTS:
            ly_path = out / f"{stem}.ly"
            cmd = ["musicxml2ly", "-o", str(ly_path), str(src)]
            if params.get("midi", True):
                cmd.insert(1, "-m")
            self.run_command(cmd, timeout=timeout)
        elif ext in MIDI_EXTS:
            ly_path = out / f"{stem}.ly"
            self.run_command(["midi2ly", "-o", str(ly_path), str(src)], timeout=timeout)
        else:
            return ToolResult(success=False, error=f"지원하지 않는 악보 형식입니다: {ext}")

        # 2. Engrave. SVG needs LilyPond's svg backend, so it is a separate pass.
        base = ["lilypond", "-dno-point-and-click", "-o", str(out / stem)]
        log = ""
        if "pdf" in formats or "png" in formats:
            cmd = list(base)
            if "pdf" in formats:
                cmd.append("--pdf")
            if "png" in formats:
                cmd += ["--png", f"-dresolution={resolution}"]
            log += self.run_command(cmd + [str(ly_path)], timeout=timeout, cwd=ly_path.parent).stderr
        if "svg" in formats:
            cmd = base + ["-dbackend=svg", "--svg", str(ly_path)]
            log += self.run_command(cmd, timeout=timeout, cwd=ly_path.parent).stderr

        # Multi-page PNG/SVG output is named stem-page1.png, stem-page2.png, ...
        outputs: Dict[str, List[str]] = {}
        for fmt in formats + ["midi"]:
            patterns = [f"{stem}.{fmt}", f"{stem}-page*.{fmt}"]
            if fmt == "midi":
                patterns = [f"{stem}.midi", f"{stem}.mid", f"{stem}-*.midi"]
            found = sorted({str(p) for pat in patterns for p in out.glob(pat)})
            if found:
                outputs[fmt] = found

        missing = [f for f in formats if f not in outputs]
        if missing:
            return ToolResult(
                success=False,
                error=f"LilyPond가 {', '.join(missing)} 파일을 만들지 못했습니다.\n{log[-2000:]}",
            )

        artifacts = [p for files in outputs.values() for p in files]
        if ly_path != src:
            artifacts.insert(0, str(ly_path))

        return ToolResult(
            success=True,
            data={
                "ly_path": str(ly_path),
                "outputs": outputs,
                "page_count": len(outputs.get("png", outputs.get("svg", []))) or None,
                "log_tail": log[-800:],
            },
            artifacts=artifacts,
        )
