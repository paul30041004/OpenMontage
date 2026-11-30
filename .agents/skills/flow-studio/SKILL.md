---
name: flow-studio
description: |
  Automate Google Flow end to end through a logged-in Chrome tab: text-to-image,
  reference-to-image (attach local files or project assets as ingredients), text-to-video,
  image-to-video (start/end frames), and reference-to-video (ingredients), single or batch,
  with a hard credits gate. Use when the user asks for Google Flow automation
  ("구글 플로우 자동화", "Flow로 영상 생성", "레퍼런스 이미지로 생성", "이미지→비디오"),
  wants look-consistent stills from an anchor image, or wants video clips made in Flow.
  Images cost 0 credits; video costs credits (measured 2026-11). For a plain illustration set
  with no references, `flow-illustrations` is the lighter path.
---

# flow-studio — Google Flow 전 기능 자동화

로그인된 Flow 탭을 CDP로 조작해 이미지, 레퍼런스 이미지, 비디오를 만든다.
스크립트 하나(`scripts/flow_studio.py`)에 네 가지 명령이 있다.

| 명령 | 하는 일 |
|---|---|
| `status` | 현재 모드, 모델, 크레딧 표시, 프로젝트 안의 에셋 제목 목록 |
| `image` | 텍스트→이미지, `--ref`를 주면 레퍼런스→이미지 |
| `video` | 텍스트→비디오, `--start`/`--end`면 이미지→비디오, `--ref`면 레퍼런스→비디오 |
| `batch` | 설정 파일의 작업들을 순서대로, 재개 가능하게 |

## When to Use

- 앵커 이미지 하나를 기준으로 화풍·인물·사물이 이어지는 이미지 세트가 필요할 때
- 스틸 이미지를 움직이는 클립으로 만들 때 (모션이 꼭 필요한 컷)
- 사용자가 Flow 사용을 지시했을 때. 프로바이더 선택이므로 승인 후 `decision_log`에 남긴다.

## Prerequisites

| 항목 | 내용 |
|---|---|
| 자동화 전용 Chrome | 포트 9222, 전용 프로필, Flow 로그인 상태 (`flow-illustrations` Step 1과 동일) |
| 하니스 | `.agents/skills/flow-shorts/scripts/browser_harness.py` |
| ffmpeg | WebP → PNG 변환 |
| 크레딧 승인 | **비디오는 크레딧을 쓴다.** 사용자가 허용한 크레딧 수를 `--max-credits`로 넘긴다 |

## 크레딧 (2026-11-26 실측, x1 기준)

| 종류 | 모델 | 크레딧 | 비고 |
|---|---|---|---|
| 이미지 | Nano Banana 2.1 / Pro / 2 Lite | 0 | 1376x768 (16:9) |
| 비디오 | Veo 3.1 - Lite | 5 | 4s·6s·8s 모두 5, 720p + 오디오 |
| 비디오 | Veo 3.1 - Fast | 10 | "Leaving Dec 5" 표시 |
| 비디오 | Veo 3.1 - Quality | 100 | "Leaving Dec 5" 표시 |
| 비디오 | Omni 1.2 Flash | 24 (Ingredients) / 12 (Frames, 시작 프레임 지정 시) | 길이 선택 없음, 720p 4초 |
| 비디오 | Omni 1.1 Flash | 4s 7 / 6s 10 / 8s 12 / 10s 15 | "Leaving Dec 5" 표시 |

- **0크레딧 비디오 모델은 없어졌다.** `flow-shorts`가 기록한 `Veo 3.1 - Lite [Lower Priority]`는 목록에 없다.
- 가격과 모델 목록은 자주 바뀐다. 표를 믿지 말고 매번 `status`로 확인한다.

### 크레딧 게이트 (스크립트가 강제)

- `--max-credits`의 기본값은 **0**이다. 넘기지 않으면 비디오는 생성되지 않는다.
- 생성 버튼을 누르기 직전에 Flow 설정 패널의 "Generating will use N credits"를 읽고, N이 한도를 넘으면 거부한다(종료 코드 2).
- 크레딧 문구를 읽지 못해도 거부한다.
- `batch`의 `--max-credits`는 그 실행 전체의 예산이고, 작업마다 차감한다.

에이전트 규칙: 크레딧이 드는 호출은 **모델, 길이, 개수, 예상 크레딧을 사용자에게 먼저 알리고** 승인받은 한도만 넘긴다.

## Process

### Step 1: 상태 확인

```bash
python .agents/skills/flow-studio/scripts/flow_studio.py status
```

`in_project`가 false여도 된다 — 생성 명령이 새 프로젝트를 연다(계정에 프로젝트가 하나 생긴다).

### Step 2: 이미지

```bash
# 텍스트 → 이미지 (0크레딧)
python flow_studio.py image --prompt "…" --out assets/images/anchor.png --model "Nano Banana 2.1"

# 레퍼런스 → 이미지: 로컬 파일은 업로드되고, 프로젝트에 이미 있는 에셋은 제목으로 지정
python flow_studio.py image --prompt "The same ark as in the reference image, …" \
  --ref assets/images/anchor.png --out assets/images/ark-wide.png
```

- `--ref`는 여러 번 줄 수 있다.
- 레퍼런스는 **생성 한 번마다 사라진다.** 스크립트가 작업마다 다시 붙인다.
- 한 번 올린 파일은 같은 파일 이름으로 프로젝트에 남으므로 다시 올리지 않고 선택만 한다.
- `--model`을 주지 않으면 탭에 남아 있던 모델을 그대로 쓴다. 세트의 화풍을 맞추려면 항상 지정한다.

### Step 3: 비디오

```bash
# 이미지 → 비디오 (Start 프레임). Veo 3.1 Lite 4초 = 5크레딧
python flow_studio.py video --prompt "Keep the first frame exactly. …" \
  --start assets/images/anchor.png --model "Veo 3.1 - Lite" --duration 4s \
  --max-credits 5 --out assets/video/dove.mp4

# 텍스트 → 비디오
python flow_studio.py video --prompt "…" --model "Veo 3.1 - Lite" --duration 4s --max-credits 5 --out a.mp4

# 레퍼런스 → 비디오 (Ingredients)
python flow_studio.py video --prompt "The dove from the reference image flies …" \
  --ref assets/images/anchor.png --max-credits 5 --out b.mp4
```

- `--start`/`--end`가 있으면 Frames 모드, 없으면 Ingredients 모드로 전환된다.
- 화풍만 이어받고 장면은 바꾸려면 프롬프트를 "Same painting style, paper and brushwork as the reference image, a different scene."으로 시작한다.
  창세기 9장에서 9장 세트가 주제 번짐 없이 한 화풍으로 나왔다.
- 결과는 1280x720 h264 + aac. Veo Lite 4초는 약 50초에 끝났다.
- `--count 2` 이상이면 `-v2`, `-v3` 파일이 추가로 저장되고 크레딧도 그만큼 든다.

### Step 4: 배치

`examples/jobs.example.json` 형식. `refs`/`start`/`end`에는 로컬 경로, 프로젝트 에셋 제목,
또는 **앞선 작업의 id**를 쓸 수 있다(그 작업의 출력 PNG가 레퍼런스가 된다).

```bash
python flow_studio.py batch --config jobs.json --output projects/<id>/assets/flow --max-credits 10
```

- 출력 파일이 이미 있으면 건너뛴다. 끊기면 같은 명령으로 이어서 한다.
- 예산이 모자란 비디오 작업은 `refused`로 남고 나머지는 계속 진행된다.
- `flow_log.json`에 작업별 모델, 크레딧, Flow가 붙인 에셋 제목이 기록된다.
- 권장 순서: 이미지 작업을 `--max-credits 0`으로 먼저 전부 돌려 눈으로 확인 → 승인받은 예산으로 다시 실행해 비디오만 생성.

### Step 5: 검수와 기록

- 이미지는 콘택트 시트로, 비디오는 첫 프레임과 끝 프레임을 뽑아 확인한다.
- `asset_manifest`에 `source_tool: "flow_studio"`, `provider: "google_flow"`, 모델, 프롬프트를 적는다.
  Flow 크레딧은 달러가 아니므로 `cost_usd: 0.0`으로 두고 사용 크레딧은 `generation_summary`에 적는다.

### Step 6: Self-Evaluate

| 기준 | 질문 |
|---|---|
| 크레딧 통제 | 승인받은 한도 안에서만 썼고, 쓴 양을 보고했는가? |
| 레퍼런스 반영 | 결과가 레퍼런스의 인물·사물·화풍을 실제로 이어받았는가? |
| 첫 프레임 | 이미지→비디오의 첫 프레임이 원본과 같은가? |
| 완결성 | 모든 작업의 출력 파일이 있고 `file`/`ffprobe`로 정상인가? |
| 정직한 보고 | 거부되거나 실패한 작업을 사용자에게 알렸는가? |

## 프롬프트 계약

1. **부정문을 쓰지 않는다.** "no text"라고 쓰면 그린다. 있어야 할 것만 적는다.
2. **레퍼런스는 문장으로 가리킨다.** "the same ark as in the reference image", "the dove from the reference image".
   무엇을 유지하고 무엇을 바꿀지 둘 다 적는다.
3. **이미지→비디오는 한 줄.** "Keep the first frame exactly" + 움직임 하나 + 카메라 이동 하나.
4. **화면의 글자는 맡기지 않는다.** 자막·라벨·숫자는 Remotion/HyperFrames에서 그린다.

## 동작 원리와 함정 (전부 2026-11 실측)

1. **홈 화면에는 입력창이 없다.** 프로젝트 안으로 들어가야 한다 → `ensure_project`.
2. **JS `.click()`은 Angular 버튼을 자주 놓친다.** 좌표 기반 실제 마우스 클릭만 쓴다.
3. **레퍼런스 첨부는 입력창의 `+` 버튼 → 에셋 선택 창.** 행을 고르고 "Add to prompt"를 누른다.
4. **로컬 파일 업로드는 파일 선택 창을 가로챈다.** `Page.setInterceptFileChooserDialog` → "Upload media" 클릭 →
   `Page.fileChooserOpened`의 `backendNodeId`에 `DOM.setFileInputFiles`. DOM에 `input[type=file]`은 없다.
5. **Frames 모드의 Start/End 칸은 행을 클릭하는 순간 지정된다.** "Add to prompt" 버튼이 없다.
6. **실패한 시도의 레퍼런스가 입력창에 남는다.** 다음 시도 전에 지운다 → `clear_attachments`.
7. **완료 판정:** 새 타일(`flow-grid-tile-container`)에 미디어 주소가 생겼고 화면에 `NN%` 진행률이 없을 때.
   타일 자체는 생성 시작과 동시에 생기므로 타일 개수로 판정하면 안 된다.
8. **다운로드는 탭의 쿠키로.** 에셋 주소(`flow.google.com/asb/…`)는 세션이 필요하고, 비디오는 다른 호스트로
   리다이렉트되어 탭 안의 `fetch`가 실패한다. `Network.getCookies`로 쿠키를 받아 요청한다.
9. **이미지는 WebP로 온다.** PNG로 변환해 저장한다.
10. **모델 이름에 이모지와 꼬리표가 붙는다** ("🍌 Nano Banana 2.1", "… | Leaving Dec 5"). 이름 비교는 앞의 기호를 떼고 한다.
11. **Omni 1.2 Flash는 길이 선택이 없다.** `--duration`은 그 모델에서 무시된다.
12. **연결은 작업마다 새로.** 긴 배치에서 CDP 소켓이 끊긴다.
13. **Flow 창이 닫혀 있을 수 있다.** 탭이 없으면 스크립트가 새 탭을 연다. Chrome은 `/json/new`에 PUT만 받는다
    (하니스의 GET 대체 경로는 HTTP 405가 난다). 새 탭은 새 프로젝트가 되므로 이전 프로젝트의 에셋 제목은 못 쓰고, 로컬 파일로 다시 올린다.
14. **빈 프로젝트의 에셋 선택 창에는 "Add to prompt" 버튼이 없다.** 에셋을 고르기 전까지 나타나지 않으므로,
    창이 열렸는지는 "Upload media" 문구로 판정한다.
15. **`+` 버튼은 입력창 안의 것만.** 사이드바(Library, Create tool)에도 같은 `add` 아이콘 버튼이 있다.
16. **비디오 타일의 주소를 그대로 받으면 512x288 미리보기가 온다.** 주소 끝에 `=mm,22,15`를 붙여야 720p가 온다.
    받은 뒤 `ffprobe`로 해상도와 길이를 확인한다.
17. **언젠가 또 깨진다.** 실패 시 `_flow_screenshots/`의 화면부터 본다.

## 검증 범위 (정직 고지)

| 기능 | 상태 |
|---|---|
| 텍스트→이미지, 레퍼런스→이미지(제목·로컬 파일) | 실제 생성으로 검증 |
| 텍스트→비디오 (Veo 3.1 Lite, Ingredients) | 실제 생성으로 검증 (탐색 스크립트, 5크레딧) |
| 이미지→비디오 (Start 프레임, Veo 3.1 Lite) | 실제 생성으로 검증 (5크레딧), 첫 프레임 일치 확인 |
| 배치, 재개, 크레딧 거부 | 검증 |
| 레퍼런스→비디오 (Ingredients + `--ref`) | 첨부 경로는 이미지에서 검증, 비디오 생성은 **미검증** |
| End 프레임 | 코드 경로는 Start와 같으나 **미검증** |
| Omni 1.2 Flash 이미지→비디오 (Start 프레임) | 실제 생성으로 검증 (12크레딧, `projects/genesis-9-longform` sc12) |
| Omni 1.2 Flash Ingredients, Veo Fast/Quality | 모델 전환과 크레딧 읽기만 확인, 생성은 **미검증** |
| Voices, Characters, Avatars, Scenes, Tools, 비디오 확장/편집 | **미구현** |

## 하지 말 것

- 승인받지 않은 크레딧을 쓰지 않는다. `--max-credits`를 넉넉히 주는 것도 하지 않는다.
- 사용자의 개인 Chrome 프로필로 돌리지 않는다.
- 프로바이더를 사용자 승인 없이 바꾸지 않는다.

## Related

- `.agents/skills/flow-illustrations/` — 레퍼런스 없는 일러스트 세트 (더 단순)
- `.agents/skills/flow-shorts/` — 하니스, 쇼츠 전 과정
- `.agents/skills/flow-storyboard/` — 3x3 스토리보드 그리드
