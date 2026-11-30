"""Piper local text-to-speech provider tool."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)


class PiperTTS(BaseTool):
    name = "piper_tts"
    version = "0.1.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "piper"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL

    dependencies = ["cmd:piper"]
    install_instructions = (
        "Install Piper TTS:\n"
        "  pip install piper-tts\n"
        "Or download from https://github.com/rhasspy/piper/releases\n"
        "Then download a voice model:\n"
        "  python -m piper.download_voices --download-dir ~/.piper/models en_US-lessac-medium"
    )
    agent_skills = ["text-to-speech"]

    capabilities = [
        "text_to_speech",
        "offline_generation",
    ]
    supports = {
        "voice_cloning": False,
        "multilingual": False,
        "offline": True,
        "native_audio": True,
    }
    best_for = [
        "offline narration fallback",
        "privacy-sensitive local-only workflows",
    ]
    not_good_for = [
        "best-in-class expressive voice quality",
        "voice clone matching",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "text": {"type": "string"},
            "model": {
                "type": "string",
                "default": "en_US-lessac-medium",
            },
            "speaker_id": {
                "type": "integer",
                "default": 0,
            },
            "length_scale": {
                "type": "number",
                "default": 1.0,
            },
            "sentence_silence": {
                "type": "number",
                "default": 0.3,
            },
            "output_path": {"type": "string"},
        },
    }

    resource_profile = ResourceProfile(
        cpu_cores=2, ram_mb=512, vram_mb=0, disk_mb=200, network_required=False
    )
    retry_policy = RetryPolicy(max_retries=1, retryable_errors=[])
    idempotency_key_fields = ["text", "model", "speaker_id", "length_scale"]
    side_effects = ["writes audio file to output_path"]
    user_visible_verification = ["Listen to generated audio for intelligibility"]

    def vouches_for_model(self, model: str) -> bool:
        """True when `piper --model <model>` (as _generate invokes it) finds a voice.

        Mirrors piper's own lookup: an existing file path (absolute or relative),
        else `<name>.onnx` in the cwd or the configured home voice directory.
        False means "can't confirm", not "unsupported":
        provider_routing then applies its generic free-form-model policy.
        """
        return Path(model).is_file() or any(
            (directory / f"{model}.onnx").is_file()
            for directory in (Path.cwd(), self._voice_data_dir())
        )

    @staticmethod
    def _voice_data_dir() -> Path:
        """Home voice directory shared by the CLI call and vouches_for_model."""
        return Path(os.environ.get("PIPER_DATA_DIR", Path.home() / ".piper" / "models"))

    def get_status(self) -> ToolStatus:
        if shutil.which("piper"):
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return 0.0

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error="Piper TTS not available. " + self.install_instructions)

        start = time.time()
        try:
            result = self._generate(inputs)
        except Exception as exc:
            return ToolResult(success=False, error=f"Local TTS generation failed: {exc}")

        result.duration_seconds = round(time.time() - start, 2)
        return result

    def _generate(self, inputs: dict[str, Any]) -> ToolResult:
        output_path = Path(inputs.get("output_path", "tts_output.wav"))
        output_path.parent.mkdir(parents=True, exist_ok=True)

        model = inputs.get("model", "en_US-lessac-medium")
        model_path = self._resolve_model(model)

        proc = subprocess.run(
            [
                "piper",
                "--model", str(model_path),
                "--data-dir", str(self._voice_data_dir()),
                "--speaker", str(inputs.get("speaker_id", 0)),
                "--length-scale", str(inputs.get("length_scale", 1.0)),
                "--sentence-silence", str(inputs.get("sentence_silence", 0.3)),
                "--output_file", str(output_path),
            ],
            input=inputs["text"],
            capture_output=True,
            text=True,
            # Both sides UTF-8: the Windows default (cp1252) turns accented text
            # into input piper can't decode, which yields an empty WAV.
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            timeout=300,
        )

        if proc.returncode != 0:
            return ToolResult(success=False, error=f"Piper failed (exit {proc.returncode}): {proc.stderr}")
        if not output_path.exists():
            return ToolResult(success=False, error=f"Piper output file missing: {output_path}")

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "model": model,
                "speaker_id": inputs.get("speaker_id", 0),
                "text_length": len(inputs["text"]),
                "output": str(output_path),
                "format": "wav",
            },
            artifacts=[str(output_path)],
            model=model,
        )

    def _resolve_model(self, model: str) -> Path:
        """Resolve a voice name to a local .onnx model path.

        Newer piper-tts builds require an explicit model file path. If the
        requested name is already a file, use it directly; otherwise download
        the voice into ~/.piper/models (or $PIPER_DATA_DIR) and return the
        .onnx path there.
        """
        candidate = Path(model).expanduser()
        if candidate.is_file():
            return candidate

        data_dir = self._voice_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        model_file = data_dir / f"{model}.onnx"
        if not model_file.is_file():
            try:
                from piper.download_voices import download_voice
            except ImportError:
                raise RuntimeError(
                    "Piper voice model missing and piper.download_voices unavailable. "
                    "Run: piper --download-dir ~/.piper/models --model <voice>"
                )
            download_voice(model, data_dir)
        if not model_file.is_file():
            raise RuntimeError(f"Piper voice model not found after download: {model_file}")
        return model_file
