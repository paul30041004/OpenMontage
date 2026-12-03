"""Render VoxCPM2 takes from a jobs file in one model process (run with the tts-venv python).

    tts-venv/bin/python voice_recipes/worker.py JOBS.jsonl MODEL_DIR

Each line: {"control", "text", "cfg", "steps", "out"}. Existing outputs are skipped, so an
interrupted run resumes where it stopped. One JSON line per finished take goes to stdout.
"""

import json
import sys
import time
from pathlib import Path


def main() -> None:
    jobs_path, model_dir = Path(sys.argv[1]), sys.argv[2]
    jobs = [json.loads(line) for line in jobs_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    todo = [j for j in jobs if not Path(j["out"]).exists()]
    print(json.dumps({"event": "start", "jobs": len(jobs), "todo": len(todo)}), flush=True)
    if not todo:
        return
    import soundfile as sf
    from voxcpm import VoxCPM
    # design mode has no reference audio, so the denoiser is never used
    model = VoxCPM(voxcpm_model_path=model_dir, enable_denoiser=False, device="mps")
    sr = model.tts_model.sample_rate
    for j in todo:
        t0 = time.time()
        # control goes in the leading parentheses; normalize stays off (no Korean normalizer upstream)
        wav = model.generate(text=f"({j['control']}){j['text']}", cfg_value=j["cfg"],
                             inference_timesteps=j["steps"], normalize=False, retry_badcase=True)
        out = Path(j["out"])
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".part.wav")
        sf.write(str(tmp), wav, sr)
        tmp.rename(out)
        print(json.dumps({"event": "take", "out": str(out), "seconds": round(len(wav) / sr, 2),
                          "elapsed": round(time.time() - t0, 1)}), flush=True)


if __name__ == "__main__":
    main()
