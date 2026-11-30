#!/bin/zsh
# Double-click in Finder: start the Brickyard web UI (with inbox watching) and open it.
# Close this Terminal window (or press Ctrl+C) to stop.
cd "${0:A:h}" || exit 1

if [[ ! -d "/Volumes/My Passport" ]]; then
  echo "외장 드라이브(My Passport)가 연결되어 있지 않습니다. 연결한 뒤 다시 실행하세요."
  read -k1 "?아무 키나 누르면 닫힙니다."
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  echo "처음 실행: 필요한 프로그램을 설치합니다 (몇 분 걸립니다)…"
  uv venv -q -p 3.12 .venv && uv pip install -q -p .venv/bin/python -r requirements.txt torch || exit 1
fi

PORT=8790
( sleep 4; open "http://127.0.0.1:$PORT" ) &
exec .venv/bin/python -m brickyard web --port $PORT 2> >(grep -vE "objc\[|W[0-9]{4} " >&2)
