"""Video -> scene bricks with PySceneDetect (AdaptiveDetector) + a middle keyframe per scene.

Each scene is cut to its own MP4 with ffmpeg (re-encoded, so cuts are frame-accurate)
and gets a JPEG keyframe that Pixeltable indexes with CLIP for text search.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import config
from .util import slug


def build(unit: Path, sha: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    import cv2
    from scenedetect import (AdaptiveDetector, ContentDetector, HistogramDetector, detect, open_video,
                             split_video_ffmpeg)

    video = open_video(str(unit))
    fps = float(video.frame_rate)
    width, height = video.frame_size
    total_sec = video.duration.seconds
    del video

    min_len = max(1, int(round(config.MIN_SCENE_SECONDS * fps)))
    detector_name = config.SCENE_DETECTOR
    if detector_name in ("auto", "adaptive"):
        scenes = detect(str(unit), AdaptiveDetector(adaptive_threshold=config.SCENE_THRESHOLD, min_scene_len=min_len))
        # Adaptive/content detectors miss dissolves; histogram comparison catches them.
        if detector_name == "auto" and len(scenes) < 2:
            detector_name = "histogram"
        else:
            detector_name = "adaptive"
    if detector_name == "histogram":
        scenes = detect(str(unit), HistogramDetector(min_scene_len=min_len))
    elif detector_name == "content":
        scenes = detect(str(unit), ContentDetector(min_scene_len=min_len))
    spans = [(s.seconds, e.seconds) for s, e in scenes] or [(0.0, total_sec)]

    name = f"{slug(unit.stem)}-{sha[:8]}"
    out_dir = config.BRICKS / "video" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    if scenes:
        code = split_video_ffmpeg(str(unit), scenes, output_dir=out_dir, video_name=name,
                                  output_file_template="$VIDEO_NAME-scene$SCENE_NUMBER.mp4")
        if code != 0:
            raise RuntimeError(f"ffmpeg 장면 분할 실패 (exit {code})")
        clips = sorted(out_dir.glob(f"{name}-scene*.mp4"))
    else:
        clips = [unit]
    if len(clips) != len(spans):
        raise RuntimeError(f"장면 {len(spans)}개 중 클립 {len(clips)}개만 만들어졌습니다.")

    cap = cv2.VideoCapture(str(unit))
    rows: List[Dict[str, Any]] = []
    for i, ((start, end), clip_path) in enumerate(zip(spans, clips), start=1):
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + end) / 2 * 1000)
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(f"장면 {i}의 대표 프레임을 읽지 못했습니다.")
        key_path = out_dir / f"{name}-scene{i:03d}.jpg"
        cv2.imwrite(str(key_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        rows.append({
            "brick_id": f"{sha[:12]}__scene{i:03d}", "source_sha": sha, "title": unit.stem, "scene": i,
            "start_sec": round(start, 3), "end_sec": round(end, 3), "duration_sec": round(end - start, 3),
            "width": int(width), "height": int(height), "fps": round(fps, 3),
            "clip": str(clip_path), "keyframe": str(key_path), "meta": {"detector": detector_name,
                                                                          "threshold": config.SCENE_THRESHOLD},
        })
    cap.release()

    meta = {"title": unit.stem, "scene_count": len(rows), "duration_sec": round(total_sec, 3), "fps": round(fps, 3),
            "resolution": f"{width}x{height}", "dir": str(out_dir)}
    return rows, meta
