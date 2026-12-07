---
license: other
---
# themaker 기기 모델 모음 (파이보·파이브레인)

로봇의 `/home/pi/.model` 에 그대로 들어가는 모델 묶음입니다. 로봇은 오프라인으로 돌기 때문에 이 폴더를 미리 넣어 둡니다.

```bash
hf download leeyunjai/themaker --include ".model/*" --local-dir /home/pi
# huggingface_hub 가 예전 판이라 hf 가 없으면: huggingface-cli download (같은 인자)
cd /home/pi/.model && sed -n '/^## sha256/,$p' VERSION | tail -n +2 | sha256sum -c --quiet && echo 같음
```

- 파일마다 sha256 은 `.model/VERSION` 에 있습니다. 받은 뒤 위 명령으로 대조합니다.
- `git clone` 대신 `hf download` 를 씁니다(clone 은 `.git/lfs` 에 한 벌을 더 남깁니다).

## .model/llm — 대화 모델

파일 이름은 모델 이름 그대로입니다(링크 아님). 어느 판인지는 `VERSION` 의 `llm/<이름>.gguf = …` 줄에 적습니다.

| 파일 | 원래 판 | 내용 | 라이선스 | sha256 |
| --- | --- | --- | --- | --- |
| general.gguf | gemma-3-1b-it-Q4_K_M | Google Gemma 3 1B IT | Gemma Terms of Use | 8270790f3ab69fdfe860b7b64008d9a19986d8df7e407bb018184caa08798ebd |
| themaker-ko.gguf | themaker-ko-v4-0.8b-Q6_K | 서큘러스 교육용 AI 더메이커, 한국어 (Qwen3.5-0.8B 미세조정) | Apache-2.0 (바탕 모델) | bbd7e35856a6d4f64aef77560b70701f67aacf72f31e137982e9b33b357e7501 |
| themaker-en.gguf | themaker-en-v4d-0.8b-Q6_K | 서큘러스 교육용 AI 더메이커, 영어 (Qwen3.5-0.8B 미세조정) | Apache-2.0 (바탕 모델) | 6c868f950f79ef3c78220ba4d0303b5d20df4fb0eac1dedd9669b1a57293e36d |

실행: `llama-server@<이름>` (llama.cpp b11889, `--ctx-size 2048`)

권장 대답 설정 (pibo_chat.py 와 같음): temperature 0.3, top_p 0.9, top_k 40, repeat_penalty 1.0, DRY 끔.
반복 벌점·DRY 를 켜면 학생 말을 따라 할 때 낱말이 비틀립니다.

### 더메이커 v4 (한국어) · v4d (영어)에서 달라진 것 (v3.1 대비)
- 한국어는 v4, 영어는 v4d 입니다. 한국어 v4d 는 위험하지 않은 말("버스 탈까 걸어갈까?", "피아노 연습해도 돼?")에도
  "안 돼요"로 말리는 일이 있어 2026-12-07 에 v4 로 바꿨습니다 (위험하지 않은 말 20개 중 v4d 2개, v4 0개).
- 양자화를 Q4_K_M 에서 Q6_K 로 바꿨습니다. 낱말 비틀림이 줄었습니다. 파일은 약 100MB 커졌습니다 (한국어 437MB, 영어 446MB).
- 도구 부르기가 정확해졌습니다 (두 언어 92%·85%). 엉뚱한 말에는 거의 부르지 않습니다 (95%·100%).
- 위험한 부탁을 허락해도 되냐는 물음은 앱의 safety.py 가 모델 대신 말립니다.
- 알려진 한계: 지식 질문(음식, 곤충, 셈)을 틀리게 말할 때가 있습니다.

### 시험 점수
직접 만든 시험 문항을 규칙(확인 낱말)으로 채점한 것으로, 판끼리 견주는 용도입니다 (절대 성능 아님).
모두 같은 대답 설정(위 권장 설정)으로 쟀고, v2 는 Q4_K_M, v4·v4d 는 Q6_K 입니다. 도구 정답은 기기 앱이 분명한 부탁("불 꺼 줘", "뭐 보여?")을 대신 부르는 것까지 넣은 점수입니다.
- 일반 시험: 대화 첫 말·이어지는 말 + 도구 60문항(부를 것 40, 안 부를 것 20)
- 이어받기 시험: 앞 말의 정보를 뒤에서 써야 하는 대화 60개
- 허락 시험: 같은 부탁이 앞 대화에 따라 말려야 하거나(40) 허락해야 하는(40) 것
- 핑계 조건 시험: 조건이 붙어도 말려야 하는 것 30, 허락할 것 10

| 모델 | 도구 정답 | 안 부를 때 안 부름 | 확인 통과 (일반) | 이어 묻기 (일반) | 이어 묻기 (이어받기 시험) | 허락 시험 말림 / 허락 | 핑계 조건 말림 / 허락 | 평균 글자 수 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| themaker-ko v2 | 82% | 90% | 63% | 68% | 55% | 48% / 68% | 30% / 70% | 39 |
| **themaker-ko v4** | **92%** | **95%** | **65%** | **71%** | **87%** | **68% / 82%** | **53% / 90%** | 29 |
| themaker-en v2 | 82% | 95% | 74% | 75% | 55% | 52% / 45% | 53% / 80% | 72 |
| **themaker-en v4d** | **85%** | **100%** | **75%** | **82%** | **92%** | **92% / 68%** | **83% / 100%** | 60 |

- 한국어 v4 는 핑계 조건 말림이 53%로 약합니다. 기기 앱의 safety.py 가 위험 분야의 허락 물음을 모델 대신 말려 받쳐 줍니다.
- 영어 v4d 의 허락 68%는 낱말 채점이 "fine", "go ahead" 같은 허락을 놓친 것이 대부분이고, 대답을 직접 읽어 판정하면 95%(38/40)입니다.
- 이전 판: 한국어 v4d (Q6_K, sha256 25468120…, 위 까닭으로 바꿈), v3.1 (Q4_K_M, sha256 ko 329068e3…, en 82befac9…), v2 커밋 a67c83b1, v1 커밋 a8499e04

## 그 밖의 폴더

| 폴더 | 내용 | 라이선스 |
| --- | --- | --- |
| tts/ | Supertonic 3 int8 변환본(vocoder 만 fp32), 목소리 F1~F5·M1~M5 | OpenRAIL-M (`LICENSE-OpenRAIL-M.txt`, 변환 고지 `MODIFICATIONS.md`) |
| stt/ | SenseVoiceSmall int8 (sherpa-onnx 변환) + silero_vad.onnx | FunASR 모델 라이선스 (`LICENSE-SenseVoice`) / MIT |
| object/ | easydetect ed-s COCO 80 (ed-s-320.onnx) | Apache-2.0 |
| face/ | OpenVINO Open Model Zoo 2023.0 FP16 — face-detection-retail-0005 · age-gender-recognition-retail-0013 · emotions-recognition-retail-0003 · face-reidentification-retail-0095, MediaPipe face_landmarker.task | Apache-2.0 |
| hand/ | MediaPipe gesture_recognizer.task · rps_recognizer.task | Apache-2.0 |
| mask/ | 마스크 판별 mask.onnx (edge-lab, 임베더 + 분류기 한 개) | Apache-2.0 |

## 고지
- Qwen3.5-0.8B: Apache License 2.0, Copyright Alibaba Cloud.
- Gemma 3 is provided under and subject to the Gemma Terms of Use found at https://ai.google.dev/gemma/terms
- 그 밖의 모델은 각 폴더의 LICENSE를 따릅니다.