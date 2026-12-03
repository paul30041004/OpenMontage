# 리뷰 큐레이터 쇼츠 파이프라인

두 제품을 60초 안에 비교하는 세로 쇼츠(1080×1920)를 만듭니다.
구성은 훅 → 체감 스펙 1개 → 실구매자 단점 → 편의성 체크 → 결론·고정댓글 안내입니다.

```
research.json ──check──▶ script.json ──voice──▶ audio/*.wav + transcripts ──props──▶ props.json ──render──▶ renders/final.mp4 + exports/
```

## 실행 (OpenMontage 루트에서)

```bash
P="/Volumes/My Passport/OpenMontage/projects/review-<제품들>"
.venv/bin/python -m review_curator init   --project "$P" --products "JMW 에어젯" "샤오미 초고속 드라이기"
#   → research.json을 채웁니다 (아래 규칙). 쿠팡 상세페이지에서 복사한 리뷰는 inputs/A_reviews.txt, inputs/B_reviews.txt
.venv/bin/python -m review_curator check  --project "$P"   # 리뷰 키워드 집계 + 출처 검사
.venv/bin/python -m review_curator script --project "$P"   # 대본 확인, 어색하면 script.json을 직접 고침
.venv/bin/python -m review_curator voice  --project "$P"   # 로컬 VoxCPM(고정 보이스 review_honest), 비용 0
.venv/bin/python -m review_curator props  --project "$P"
.venv/bin/python -m review_curator render --project "$P"
#   한 번에: all
#   한 구간만 다시 녹음: voice --only hook spec
```

## research.json 규칙

- 화면에 나오거나 말로 읽는 숫자에는 모두 `src`(출처 URL 또는 붙여넣은 파일)가 붙어야 합니다. 출처가 없으면 `check`가 멈춥니다.
- `sources_read`에는 실제로 읽은 리뷰·자료 수를 넣습니다. 훅의 "공개 리뷰 N건 정리"가 이 숫자입니다. 부풀리지 않습니다.
- 리뷰를 붙여넣으면 `check`가 테마별 언급 수("리뷰 120건 중 31건")를 세어 단점 칩에 씁니다.
- 스펙 비교에는 숫자 하나만 씁니다. 무게, 풍속, 회전수, 선 길이 중 차이를 가장 크게 체감할 항목을 자동으로 고릅니다. `spec_focus`로 직접 정할 수도 있습니다.
- `for_whom`은 결론 문장("~분이라면 A")입니다. `checklist`의 `basis`에는 근거로 쓴 스펙 키나 출처를 넣습니다.

## 지켜지는 것

- **광고 표시**: 첫 5초 동안 화면 상단에 `disclosure.video` 문구가 나오고, 그 뒤로는 "광고 · 파트너스 활동" 태그가 끝까지 유지됩니다. 결론 화면에도 문구를 한 번 더 넣습니다. 제목에는 `#광고`가 붙고, 설명란 첫 줄과 고정댓글에도 문구가 들어갑니다. 고정댓글만으로는 부족하기 때문입니다.
- **사용 후기 아님**: 직접 써본 척하지 않습니다. 설명란에 "공개된 자료를 정리한 영상"이라고 쓰고 출처 URL 목록을 붙입니다.
- **제품 사진 없음**: 제품 사진은 브랜드·판매처 저작물이라 쓰지 않습니다. 대신 색으로 구분한 아이콘을 씁니다.
- **음성 고정**: 리뷰 영상은 항상 `review_honest`(솔직 리뷰 톤 남성 합성 보이스, 6개 후보 중 직접 들어보고 고른 목소리)로 읽습니다. 기준 샘플은 `review_curator/voice/review_honest.wav`에 따로 보관하고 SHA-256으로 검사합니다. 그래서 `voice_library/`를 다시 만들어도 목소리가 바뀌지 않고, 파일이 바뀌면 `voice` 단계가 멈춥니다. 다른 목소리는 `--voice <key>`로 직접 지정할 때만 씁니다.
- **목소리 일관성**: 구간마다 3번 녹음해 잘못 읽은 테이크를 빼고, 음높이·말 속도가 다른 구간들과 가장 가까운 테이크를 고릅니다. 1반음 넘게 벗어나면 최대 3번 더 녹음합니다. 말 속도가 5% 넘게 다르면 atempo로 맞추고(최대 12%), 모든 구간을 -20 LUFS로 맞춥니다. 기준 샘플이 실제로 말하는 문장(`prompt_text`)을 함께 넣어 말투까지 기준 샘플을 따르게 합니다. 고른 테이크와 수치는 `audio_check.json`, 모든 테이크는 `audio/takes/`에 남습니다.
- **음성**: voice_library의 합성 보이스를 쓰며, 실존 인물 음성은 복제하지 않습니다. 브랜드명은 한글 발음(`tts_short`)으로, 숫자는 한글 읽기로 바꿔 읽혀서 오독을 줄입니다.

## 파일

| 파일 | 역할 |
|---|---|
| `research.py` | research.json 형식, 붙여넣은 리뷰 집계(`ingest`), 출처 검사(`validate`) |
| `script.py` | 5구간 대본 생성. 화면용 글과 읽기용 글을 나란히 만들어 자막·큐 타이밍에 씁니다 |
| `produce.py` | 음성·전사, props, Remotion 렌더, 검토 스틸, 업로드 문구(exports/) |
| `remotion/ReviewCurator.tsx` | 세로 인포그래픽 컴포지션(훅·막대 비교·단점 칩·체크표·결론 카드·자막) |
