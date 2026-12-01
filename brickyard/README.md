# Brickyard

> 처음 쓰는 분은 **[사용설명서.md](사용설명서.md)** 부터 보세요. `Brickyard.command`를 더블클릭하면 웹 화면(http://127.0.0.1:8790)이 열립니다.

음악·비디오·텍스트 인박스를 감시하다가 새 파일이 들어오면 **브릭**(재사용 가능한 조각)으로 자르고
메타데이터와 검색 인덱스를 붙여 **Pixeltable**에 적재합니다.

| 종류 | 자르는 방법 | 붙는 정보 / 검색 |
|---|---|---|
| 음악 | Demucs `htdemucs_6s`로 6스템 분리 → librosa 박·마디 첫 박 → 스템별 4/8마디 브릭 (8ms 페이드, 무음 제거). 폴더를 넣으면 Suno 스템 묶음으로 보고 분리를 건너뜀 | 스템, BPM, 키, 마디 위치, 구간(A/B/C), 음량. 조건 검색 |
| 비디오 | PySceneDetect `AdaptiveDetector`로 장면 경계 → ffmpeg로 장면별 MP4 + 가운데 프레임 JPEG | 길이, 해상도, fps. 대표 프레임 CLIP 인덱스로 문장 검색 |
| 텍스트 | Chonkie `RecursiveChunker` (마크다운은 제목 → 문단 → 문장 순) 800자 단위 | 글자 위치, 가장 가까운 제목. 다국어 MiniLM 인덱스로 의미 검색(한국어 가능) |
| 영상형식 | 직접 작성한 분할기: Remotion 합성은 최상위 선언 단위(장면·공용 조각·자막·배치), 스크립트는 파일 단위, 아트 디렉션은 `##` 제목 단위 | 파일·줄 범위, 역할, format.json의 장면 설명·부품 메모. MiniLM 의미 검색 + 낱말 일치 보정. 묶음 원본은 `pack/`에 그대로 |

## 폴더 (`BRICKYARD_ROOT`, 기본 `/Volumes/My Passport/OpenMontage/brickyard`)

```
inbox/music/   노래 파일 하나 = 완성곡, 하위 폴더 하나 = 스템 묶음 (예: Suno Studio 스템 내보내기)
inbox/video/   영상 파일
inbox/text/    .txt / .md
inbox/format/<묶음>/   .tsx / .ts / .py / .md / .json   (영상형식 코드 묶음 하나)
bricks/<종류>/<이름>-<해시8>/   잘라 낸 브릭 파일
pxt/           Pixeltable 저장소 (네이티브 실행)
pxt-docker/    Pixeltable 저장소 (Docker 실행)
```

- 파일이 `BRICKYARD_SETTLE_SECONDS`(기본 5초) 동안 변하지 않아야 처리합니다. 다운로드 중인 `.crdownload`, `.part` 파일은 무시합니다.
- 내용 해시(sha256)로 중복을 막습니다. 같은 파일은 다시 넣어도 건너뛰고, 내용이 바뀌면 새로 처리합니다.
- 실패한 파일은 `status: error`로 기록하고 감시는 계속됩니다.
- 외장 드라이브가 빠져 있으면 시작하지 않습니다.

## 네이티브 실행 (macOS, MPS 가속)

```bash
cd brickyard
uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -r requirements.txt torch
.venv/bin/python -m brickyard web              # 웹 화면 + 감시 (http://127.0.0.1:8790)
.venv/bin/python -m brickyard watch            # 화면 없이 감시만
.venv/bin/python -m brickyard scan             # 한 번 훑고 종료 (--force: 다시 처리)
.venv/bin/python -m brickyard status           # 소스별 상태와 브릭 수
.venv/bin/python -m brickyard search music --stem vocals --bars 8 --bpm-min 120 --bpm-max 150
.venv/bin/python -m brickyard search video "밤하늘 아래 탑"
.venv/bin/python -m brickyard search text "언어의 혼잡"
.venv/bin/python -m brickyard search format "성경 구절 카드" --role component
```

Python에서 직접:

```python
import os; os.environ["PIXELTABLE_HOME"] = ...  # 또는 brickyard.config.require_root()
import pixeltable as pxt
t = pxt.get_table("brickyard.music_bricks")
t.where((t.stem == "drums") & (t.bars == 4)).select(t.audio, t.bpm).collect()
```

## Docker 실행

```bash
cd brickyard
docker compose up -d --build
docker compose logs -f
docker compose exec brickyard python -m brickyard status
```

- Docker는 CPU로만 돌아서(맥의 MPS 사용 불가) Demucs가 네이티브보다 몇 배 느립니다.
- Docker용 Pixeltable 저장소는 `pxt-docker/`로 따로 둡니다. 네이티브와 Docker를 **동시에** 같은 인박스에 돌리지 마세요.
- 맥 Docker Desktop에서는 `/Volumes`를 파일 공유에 허용해야 합니다.

## 설정 (환경 변수)

| 변수 | 기본값 |
|---|---|
| `BRICKYARD_BAR_LENGTHS` | `4,8` |
| `BRICKYARD_DEMUCS_MODEL` | `htdemucs_6s` |
| `BRICKYARD_SILENCE_DB` | `-45` |
| `BRICKYARD_SCENE_THRESHOLD` | `3.0` (낮을수록 장면을 더 잘게) |
| `BRICKYARD_MIN_SCENE_SECONDS` | `1.0` |
| `BRICKYARD_TEXT_CHUNK_CHARS` | `800` |
| `BRICKYARD_CLIP_MODEL` | `openai/clip-vit-base-patch32` |
| `BRICKYARD_TEXT_EMBED_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| `BRICKYARD_POLLING` | `0` (Docker에서는 `1`) |

## 작업 기록 (evidence)

`brickyard/evidence.py`(표준 라이브러리만 사용)는 추가만 가능한 작업 기록 저장소입니다. 기본 위치는 `BRICKYARD_EVIDENCE_DIR`이고, 기본값은 `…/projects/music-pipeline/evidence`입니다.

- 기록 하나는 `<분류>/<YYYY-MM>/<UTC시각>-<id>.json` 파일 하나이며, 읽기 전용으로 덮어쓰지 않습니다.
- 첨부 파일은 `files/<sha256>.<ext>`에 내용 해시 이름으로 보관합니다.
- `ledger.jsonl`의 각 줄에는 기록 해시와 바로 앞 줄의 해시가 들어 있어, 고치거나 지우면 `verify()`에서 드러납니다.
- `LEDGER.md` 표에는 한 줄씩 덧붙입니다.
- 자동 기록하는 곳은 세 군데입니다.
  - `watcher.process()`: 브릭 분할 결과
  - `local-webui/engines.py`의 `run_acestep`, `run_music`: 생성 기록과 결과 곡 첨부
- 사람 작업은 웹 「작업 기록」 탭이나 `POST /api/evidence`로 남깁니다.
- 테스트: `PYTHONPATH=. ../.venv/bin/python -m pytest tests/test_evidence.py`

## 알려진 한계

- 음악 구간은 intro/verse/chorus가 아니라 비슷한 부분끼리 같은 글자(A, B, C)입니다. 첫 마디 첫 박 이전(인트로 일부)은 브릭이 되지 않습니다.
- 비디오 장면 검출은 하드컷이면 `AdaptiveDetector`, 컷이 안 잡히면(디졸브 위주 영상) `HistogramDetector`로 다시 찾습니다(`BRICKYARD_SCENE_DETECTOR=auto`). 디졸브 영상은 페이드인 1초가 장면 하나로 잡히거나, 느린 전환 몇 개를 놓칠 수 있습니다.
- 텍스트 검색 기본 모델(MiniLM 다국어, 470MB)은 "바벨탑" 같은 구체적인 말은 잘 찾지만 "언어의 혼잡" 같은 추상 표현은 약합니다. 더 좋은 한국어 검색이 필요하면 `BRICKYARD_TEXT_EMBED_MODEL=BAAI/bge-m3`(약 2.2GB)로 바꾸고, `pxt/`를 새로 만들어야 합니다(인덱스 모델이 바뀌므로).
- CLIP 기본 모델은 영어로 학습되어 한국어 검색어는 정확도가 떨어집니다. 영어 검색어를 권장합니다.
- Pixeltable 내장 Postgres는 소켓 폴더 경로에 공백이 있으면 시작하지 못합니다("My Passport"). `db.py`가 소켓 폴더만 공백 없는 런타임 폴더로 옮기고, 데이터(`pxt/pgdata`)는 드라이브에 그대로 둡니다. Pixeltable을 올릴 때 이 패치가 아직 필요한지 확인하세요.
