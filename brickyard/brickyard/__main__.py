"""CLI: python -m brickyard {web,watch,scan,search,status}"""

from __future__ import annotations

import argparse
import json

from . import config


def main() -> None:
    ap = argparse.ArgumentParser(prog="brickyard", description="음악·비디오·텍스트·영상형식 인박스를 브릭으로 잘라 Pixeltable에 적재")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_web = sub.add_parser("web", help="웹 화면 + 인박스 감시 (기본 http://127.0.0.1:8790)")
    p_web.add_argument("--host", default="127.0.0.1")
    p_web.add_argument("--port", type=int, default=8790)
    p_web.add_argument("--no-watch", action="store_true", help="감시 없이 화면만")
    sub.add_parser("watch", help="인박스를 감시하며 새 파일을 계속 처리")
    p_scan = sub.add_parser("scan", help="인박스를 한 번 훑어 처리하고 종료")
    p_scan.add_argument("--force", action="store_true", help="이미 적재된 것도 다시 처리")
    sub.add_parser("status", help="소스별 처리 상태와 브릭 수")
    p_s = sub.add_parser("search", help="브릭 검색")
    p_s.add_argument("kind", choices=["music", "video", "text", "format"])
    p_s.add_argument("query", nargs="?", help="video/text/format: 의미 검색 문장")
    p_s.add_argument("--role", help="format: scene, component, pipeline, art-direction …")
    p_s.add_argument("--stem")
    p_s.add_argument("--bars", type=int)
    p_s.add_argument("--section")
    p_s.add_argument("--key")
    p_s.add_argument("--bpm-min", type=float)
    p_s.add_argument("--bpm-max", type=float)
    p_s.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()

    config.require_root()
    from . import db, queries, watcher  # noqa: E402  (after PIXELTABLE_HOME is set)

    db.setup()
    if args.cmd == "web":
        from .web import serve

        serve(args.host, args.port, watch=not args.no_watch)
    elif args.cmd == "watch":
        watcher.watch()
    elif args.cmd == "scan":
        watcher.scan(force=args.force)
    elif args.cmd == "status":
        for r in reversed(queries.status()["sources"]):
            line = f"{r['status']:5s} {r['kind']:5s} {r['brick_count'] or 0:5d}  {r['path']}"
            print(line + (f"\n      {r['error'].splitlines()[0]}" if r["error"] else ""))
    else:
        if args.kind == "music":
            res = queries.music(stem=args.stem, bars=args.bars, section=args.section, key=args.key,
                                bpm_min=args.bpm_min, bpm_max=args.bpm_max, limit=args.limit)
        elif args.kind == "format":
            res = queries.format(args.query, role=args.role, limit=args.limit)
        elif not args.query:
            raise SystemExit("video/text 검색에는 검색 문장이 필요합니다.")
        else:
            res = getattr(queries, args.kind)(args.query, limit=args.limit)
        print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
