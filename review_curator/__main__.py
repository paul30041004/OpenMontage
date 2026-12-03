"""python -m review_curator <stage> --project <dir>

stages:
  init     make the project folder with a research.json skeleton for two product names
  check    ingest pasted reviews (inputs/<KEY>_reviews.txt) and validate research.json
  script   research.json -> script.json (edit it by hand if a line reads badly, then continue)
  voice    narration per beat (voice_library_tts) + transcripts;  --only hook spec  to redo some
  props    timed props.json for the Remotion composition
  render   renders/final.mp4, review stills, exports/ (title, description, pinned comment)
  all      check -> script -> voice -> props -> render
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import produce, research as R, script as S

DRIVE = Path("/Volumes/My Passport")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def save(p: Path, data) -> None:
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(prog="review_curator", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["init", "check", "script", "voice", "props", "render", "all"])
    ap.add_argument("--project", required=True, help="project folder (on the external drive)")
    ap.add_argument("--products", nargs=2, metavar=("A", "B"), help="init: the two product names")
    ap.add_argument("--voice", default="review_honest", help="review_honest (default) is locked to review_curator/voice/; other voice_library keys only on request")
    ap.add_argument("--only", nargs="*", default=[], help="voice: redo these beat ids")
    a = ap.parse_args()

    project = Path(a.project).resolve()
    if not DRIVE.is_dir():
        sys.exit("외장하드(/Volumes/My Passport)가 연결되어 있지 않습니다. 결과물은 외장하드에만 저장합니다.")
    project.mkdir(parents=True, exist_ok=True)
    rpath, spath = project / "research.json", project / "script.json"

    if a.stage == "init":
        if rpath.exists():
            sys.exit(f"{rpath} already exists")
        names = a.products or ["제품 A", "제품 B"]
        (project / "inputs").mkdir(exist_ok=True)
        save(rpath, {"category": "", "budget_label": "", "basis_label": "공개 리뷰", "sources_read": 0,
                     "products": [{"key": k, "short": n, "name": n, "model": "", "price_krw": {}, "specs": {},
                                   "praise": [], "complaints": []} for k, n in zip("AB", names)],
                     "checklist": [], "for_whom": {"A": "", "B": ""},
                     "disclosure": {"video": "광고 · 쿠팡 파트너스 활동으로 수수료를 받을 수 있습니다",
                                    "comment": "※ 이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."}})
        print(f"{rpath} — 스펙·리뷰를 채우고(숫자마다 src), 붙여넣은 리뷰는 inputs/A_reviews.txt, inputs/B_reviews.txt")
        return

    stages = ["check", "script", "voice", "props", "render"] if a.stage == "all" else [a.stage]
    for st in stages:
        if st == "check":
            r = R.ingest(project, load(rpath))
            save(rpath, r)
            bad = R.validate(r)
            if bad:
                sys.exit("research.json 확인 필요:\n  " + "\n  ".join(bad))
            print("research ok")
        elif st == "script":
            bad = R.validate(load(rpath))
            if bad:
                sys.exit("research.json 확인 필요:\n  " + "\n  ".join(bad))
            sc = S.build(load(rpath))
            save(spath, sc)
            for b in sc["beats"]:
                print(f"[{b['id']}] {b['narration']}")
        elif st == "voice":
            check = produce.voice(project, load(spath), a.voice, a.only)
            total = sum(v["duration"] for k, v in check.items() if not k.startswith("_"))
            print(f"narration {total:.1f}s" + ("  (60초를 넘습니다: script.json을 줄이세요)" if total > 58 else ""))
        elif st == "props":
            p = produce.props(project, load(spath), load(rpath))
            print("props", p["totalSeconds"], "s")
        elif st == "render":
            out = project / "renders" / "final.mp4"
            secs = produce.render(project, out)
            rep = produce.review(project, out, load(project / "props.json"))
            produce.exports(project, load(spath), load(rpath))
            print("render", secs, "s ->", out, "|", rep["duration"], "s", rep["mean_db"], "dB")


if __name__ == "__main__":
    main()
