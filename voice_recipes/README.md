# VoxCPM2 보이스 레시피 100

VoxCPM2의 보이스 디자인으로 만든 합성 목소리 100개와 검증된 기준 샘플입니다. 실존 인물의 목소리는 복제하지 않았습니다.

```bash
.venv/bin/python -m voice_recipes.build                   # 전체 (레시피당 3테이크, 25스텝)
.venv/bin/python -m voice_recipes.build --only id1 id2     # 일부만 다시
.venv/bin/python -m voice_recipes.build --takes 6 --only id   # 테이크 추가 (기존 테이크는 그대로 둠)
.venv/bin/python -m voice_recipes.build --stage pick       # 생성 없이 다시 고르기만
```

결과물은 `/Volumes/My Passport/OpenMontage/voice_recipes/`에 저장됩니다.
- `anchors/<id>.wav`: 기준 샘플
- `voice_recipes_100.json`: 매니페스트
- `CATALOG.md`: 목록과 수치
- `listen/<분류>.mp3`: 분류별 연속 듣기
- `research/`: Aside로 모은 VoxCPM2 자료

## 사용

`voice_library_tts`에서 `voice="recipe/<id>"`로 씁니다(예: `recipe/news_anchor_f`).

- 감정(`emotion`)을 따로 주지 않으면 기준 샘플과 그 전사를 함께 넣는 reference + continuation으로 생성합니다. VoxCPM2가 권장하는 최대 유사도 모드로, 말투와 리듬까지 기준 샘플을 따릅니다.
- `emotion`을 주면 reference-only 클론에 감정 제어를 붙입니다. 음색은 유지하면서 말투를 바꿀 때 씁니다.

## 레시피를 만든 기준 (Aside 조사 결과)

- **제어문은 영어로만** 썼습니다. 공식 지원은 영어와 중국어이고, 한국어 제어문은 근거가 없습니다.
- 제어문 한 문장에 **누구(나이·성별·역할) + 음색 + 말투 + 장면**을 담았습니다. 공식 Cookbook이 권하는 형식입니다.
- 기준 문장은 그 목소리가 실제로 할 법한 한국어 2문장으로, 5~12초 분량입니다. 숫자와 영문은 넣지 않았습니다. 공식 권장 레퍼런스 길이는 5~30초입니다.
- 생성 설정:
  - `normalize=False`: 업스트림 정규화기에 한국어 처리가 없습니다.
  - `inference_timesteps=25`: 기본값은 10이고, 문서 권장은 10에서 20~30으로 올려 비교하는 것입니다.
  - `cfg=2.0`: 속삭임·ASMR처럼 숨이 섞이는 목소리는 1.6~1.8, 고함은 2.2~2.4로 조정했습니다.
- **테이크 선별** 순서:
  1. Whisper 전사 일치율이 0.85 미만이거나 길이가 4.5초 미만인 테이크는 탈락시킵니다.
  2. 남은 테이크 중 일치율이 가장 높은 것을 고릅니다.
  3. 0.8초 넘는 긴 쉼, 거의 꽉 찬 피크, 설명과 동떨어진 음높이는 감점합니다. 예를 들어 '깊은 남성'은 낮은 테이크, 어린이는 높은 테이크를 우선합니다.
- 기준 샘플은 앞뒤 무음을 0.15초만 남기고 잘라 -20 LUFS로 맞췄습니다.

## 알려진 한계

- 힘 있는 남성 목소리는 제어문에 `loud`·`shouting`을 쓰거나 대본에 느낌표가 많으면 비명처럼 음이 뜹니다(230~450Hz). `deep, low-pitched bass voice ... from the chest`로 쓰고 느낌표를 줄이면 남성 음역(100Hz 안팎)으로 내려옵니다. 훈련 교관, 운전 강사, 세일 광고, 해적 선장을 이렇게 다시 만들었습니다.
- 음높이 검사는 대략적인 기준입니다. 남녀 구분이나 나이 인상은 사람이 듣고 확인해야 합니다.
