---
name: flow-illustrations
description: |
  Generate a look-unified set of still illustrations for a long-form or explainer video
  through Google Flow browser automation — zero credits, no API key. Use when a pipeline's
  asset stage needs scene illustrations and the user asks for Google Flow ("구글 플로우로",
  "Flow 자동화", "무료 이미지", "나노바나나 API 안 써도 돼"), or wants to avoid paid image APIs.
  Covers the launch sequence, the resumable batch script, the prompt contract, and the
  failure modes measured in production (2026-11). For shorts with video clips use
  `flow-shorts`; for 3x3 storyboard grids use `flow-storyboard`.
---

# flow-illustrations — Google Flow로 장면 일러스트 세트 만들기

롱폼·해설 영상의 에셋 단계에서 장면 일러스트 여러 장을 **Google Flow 탭 자동화**로 뽑는 방법.
이미지 생성은 0크레딧이고 API 키가 필요 없다. 글자·도식·자막은 Flow에 맡기지 않고 합성 단계에서 코드로 그린다.

검증 사례: `projects/genesis-8-longform` (16:9 수묵·수채 일러스트 8장, 이미지 비용 $0).

## When to Use

- 에셋 단계에서 `generated` 장면용 일러스트가 여러 장 필요하고, 사용자가 Flow 사용을 지시했거나 유료 이미지 API를 피하려 할 때.
- 프로바이더 변경이므로 **사용자 승인 후에만** 쓰고, `decision_log`에 `provider_selection`으로 남긴다.

## Prerequisites

| 항목 | 내용 |
|---|---|
| 자동화 전용 Chrome | 포트 9222, 별도 프로필 (`~/.flow-automation-chrome-profile`), Flow에 로그인된 상태 |
| 하니스 | `.agents/skills/flow-shorts/scripts/browser_harness.py` (이 스킬의 스크립트가 가져다 쓴다) |
| ffmpeg | WebP → PNG 변환 |
| 선행 승인 | 화풍 샘플 1장 승인 (에셋 디렉터의 샘플 게이트) |

## Process

### Step 1: 자동화 Chrome 띄우기

```bash
nohup "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.flow-automation-chrome-profile" \
  "https://flow.google.com" >/dev/null 2>&1 &

python .agents/skills/flow-shorts/scripts/browser_harness.py check   # {"ok": true, "flow_tabs": 1}
```

로그인이 풀려 있으면 사용자가 그 창에서 한 번 로그인해야 한다. 대신 로그인해 주지 않는다.

### Step 2: 설정 파일 쓰기

`examples/stills.example.json` 형식. 키는 장면 id, 값은 그 장면의 프롬프트.

```json
{
  "aspect_ratio": "16:9",
  "look_prompt": "모든 이미지에 공통으로 붙는 화풍 문장",
  "images": { "sc02": "…", "sc11": "…" }
}
```

**프롬프트 계약 (실측):**

1. **부정문을 쓰지 않는다.** "no text, no border, no people"라고 쓰면 오히려 그린다. 유료 API 샘플에서
   "no border"를 넣었더니 종이 테두리가 생겼고, 같은 장면을 긍정문("filling the entire frame edge to edge")으로
   바꾸자 사라졌다. 없어야 할 것은 언급하지 않는다.
2. **화풍은 `look_prompt` 한 문장으로 통일한다.** 매체, 질감, 가장자리 처리, 분위기까지. 색은 여기 넣지 않는다.
3. **장면 프롬프트는 5가지를 순서대로:** 샷 크기와 빛 → 주체와 화면 내 위치(3분할) → 배경 → 팔레트.
   장면마다 팔레트를 다르게 적어 영상의 색 흐름을 만든다.
4. **화면에 글자가 필요한 장면은 만들지 않는다.** 본문·라벨·숫자는 Remotion/HyperFrames에서 그린다.
5. **개수 지시는 잘 안 지켜진다.** "one single leaf"를 요청해도 잔가지가 나왔다. 개수가 의미상 중요하면
   결과를 보고 다시 뽑는다(무료).

### Step 3: 한 장만 먼저 뽑아 화풍 확인

```bash
python .agents/skills/flow-illustrations/scripts/run_stills.py \
  --config stills.json --output projects/<id>/assets/images --only sc11
```

결과를 눈으로 확인하고 사용자에게 보여 준다. 화풍이 어긋나면 `look_prompt`를 고쳐 다시 뽑는다.

### Step 4: 전체 배치

```bash
python .agents/skills/flow-illustrations/scripts/run_stills.py \
  --config stills.json --output projects/<id>/assets/images
```

- 장당 30–60초. 8장이면 5–8분이므로 백그라운드로 돌린다.
- **재개 가능:** 이미 PNG가 있는 id는 건너뛴다. 중간에 끊기면 같은 명령을 다시 실행한다.
- 실패한 장면은 `<output>/_flow_screenshots/`에 화면이 저장된다.

### Step 5: 검수

- 전체를 한 장의 콘택트 시트로 붙여 화풍 일관성을 본다.
- 해상도는 **1376x768** (16:9). 1920x1080 영상에서는 1.4배 확대되므로 수채·수묵처럼 부드러운 화풍에 맞고,
  선이 날카로운 화풍에는 불리하다.
- 수채 화풍은 가장자리에 종이 여백이 남는다. 합성에서 배경을 종이색으로 깔고 1.1–1.2배 확대해 쓴다.
- `asset_manifest`에는 `source_tool: "flow_image"`, `provider: "google_flow"`, `cost_usd: 0.0`,
  전체 프롬프트(화풍 문장 + 장면 문장)를 기록한다.

### Step 6: Self-Evaluate

| 기준 | 질문 |
|---|---|
| 화풍 일관성 | 콘택트 시트에서 한 영상의 그림으로 보이는가? |
| 구도 준수 | 주체가 요청한 3분할 위치에 있는가? |
| 글자 없음 | 그림 안에 생성된 글자가 없는가? |
| 완결성 | 모든 `generated` 장면에 PNG가 있는가? |
| 정직한 보고 | 어긋난 장면(개수, 화풍 차이)을 사용자에게 알렸는가? |

## 함정 (2026-11 실측, 전부 실제로 당한 것)

1. **홈 화면에서는 아무 일도 일어나지 않는다.** Flow를 열면 프로젝트 목록이 뜨고 프롬프트 입력창(`.ProseMirror`)이
   없다. 프로젝트 안으로 들어가야 한다. `run_stills.py`가 "New project"를 실제 마우스 클릭으로 누른다.
   계정에 새 프로젝트가 하나 생긴다는 점을 사용자에게 알린다.
2. **이미지 주소 형식이 바뀌었다.** `flow-content.google/image/…`가 아니라 `flow.google.com/asb/…=s1600-rw`로
   온다. 예전 형식만 찾으면 이미지가 완성돼도 시간 초과가 난다. 두 형식을 모두 본다.
3. **그냥 내려받으면 로그인 HTML이 온다.** 새 주소는 세션이 필요하다. 탭 안에서
   `fetch(url, {credentials: 'include'})` → base64로 꺼낸다. 받은 파일은 `file` 명령으로 이미지인지 확인한다.
4. **받은 파일은 WebP다.** 확장자를 `.png`로 저장해도 내용은 WebP이므로 ffmpeg로 변환한다.
5. **JS `.click()`은 생성 버튼을 못 누르는 때가 있다.** 프롬프트만 입력된 채 멈춘다. 좌표 기반 실제 마우스
   클릭(`_mouse_click_center`, `_click_create`)을 쓴다.
6. **긴 배치에서 CDP 소켓이 끊긴다.** 연결 하나로 7장을 돌리다 5장째에 `TimeoutError`가 났다. 이미지마다 새로
   연결하고, 실패하면 재시도한다.
7. **이 스킬의 스크립트는 기준 이미지 참조를 쓰지 않는다** (참조가 필요하면 `flow-studio`의 `--ref`를 쓴다 — 거기서는 동작한다). `flow_image` 도구가 호출하는 `attach_ingredient_by_path`가
   `FlowClient`에 없고, 하니스의 `_attach_reference_image`는 수동 보정이 필요한 상태다. 화풍은 `look_prompt`로만
   맞춘다. 8장 중 1장(산 풍경)이 다른 장면보다 전통 산수화 쪽으로 기울었다 — 참조 없이는 이 정도 편차가 난다.
8. **`flow_image` 레지스트리 도구는 프로젝트 안에 들어가 있을 때만 쓴다.** 도구 자체는 홈 화면을 처리하지 못한다.
   한 장씩 부를 때는 도구를, 여러 장은 이 스킬의 스크립트를 쓴다.
9. **언젠가 또 깨진다.** 화면을 보고 누르는 방식이다. 실패하면 저장된 스크린샷을 먼저 본다 —
   이번에도 스크린샷 한 장으로 원인(홈 화면, 미클릭)을 찾았다.

## 하지 말 것

- 사용자 승인 없이 유료 프로바이더에서 Flow로, 또는 그 반대로 바꾸지 않는다.
- 사용자의 개인 Chrome 프로필로 돌리지 않는다. 반드시 전용 포트와 전용 프로필.
- 완성 여부를 이미지 개수나 파일 이름으로 판정하지 않는다. "새 주소가 생겼고 진행률 표시가 없다"로 판정한다.
- 화면에 들어갈 한글·숫자를 Flow에 맡기지 않는다.

## Related

- `.agents/skills/flow-studio/SKILL.md` — 레퍼런스→이미지, 비디오 생성, 크레딧 게이트
- `.agents/skills/flow-shorts/SKILL.md` — 하니스, 쇼츠 전 과정
- `.agents/skills/flow-storyboard/SKILL.md` — 3x3 스토리보드 그리드
- `skills/pipelines/explainer/asset-director.md` — 샘플 게이트와 에셋 매니페스트
- `tools/graphics/flow_image.py`, `tools/graphics/_flow_client.py` — 레지스트리 도구
