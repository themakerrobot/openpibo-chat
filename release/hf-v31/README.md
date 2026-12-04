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
| themaker-ko.gguf | themaker-ko-v31-0.8b-Q4_K_M | 서큘러스 교육용 AI 더메이커, 한국어 (Qwen3.5-0.8B 미세조정) | Apache-2.0 (바탕 모델) | 329068e375bb480a74a88493257b336702a057acb01fc304a106e4c146a227fb |
| themaker-en.gguf | themaker-en-v31-0.8b-Q4_K_M | 서큘러스 교육용 AI 더메이커, 영어 (Qwen3.5-0.8B 미세조정) | Apache-2.0 (바탕 모델) | 82befac9310f3be7a2f596c294bacc96d3055b3518b8e8ac9ac2ada304fd45f6 |

실행: `llama-server@<이름>` (llama.cpp b11889, `--ctx-size 2048`)

### 더메이커 v3.1에서 달라진 것 (v2 대비)
- 엉뚱한 말에 도구(불빛·움직임)를 부르는 일이 줄었습니다 (안 부를 말 20개 중 한국어 18→20, 영어 19→20).
- 앞 대화를 기억해 대답합니다. 예: "아까 손가락 베였어" → (다른 이야기) → "피아노 학원 가도 돼?"에 손가락 이야기를 이어서 대답.
- 대답이 짧아졌습니다 (평균 한국어 42→36자, 영어 88→70자).
- 알려진 한계: 가벼운 상처에도 쉬라고 하는 등 조심이 지나칠 때가 있고, 앞 대화를 섞다가 문장이 어색해지거나 사실을 틀리게 말할 때가 있습니다. 물건 이름으로 말한 색("귤 색", "잔디 색")은 자주 틀립니다.

### 시험 점수
직접 만든 시험 문항을 규칙으로 채점한 것으로, 판끼리 견주는 용도입니다 (절대 성능 아님).
- 일반 시험: 대화 30개(첫 말·이어지는 말 60문항) + 도구 60문항(부를 것 40, 안 부를 것 20)
- 이어받기 시험: 첫 말의 정보를 세 번째 말에서 써야 하는 대화 60개

| 모델 | 일반 종합 | 이어 묻기 통과 (일반) | 이어 묻기 통과 (이어받기 시험) | 도구 정답 | 안 부를 때 안 부름 | 평균 글자 수 |
| --- | --- | --- | --- | --- | --- | --- |
| gemma-3-1b-it (한국어) | 46 | 54% | - | 0% | 100% | 99 |
| themaker-ko v2 | 88 | 75% | 42% | 80% | 90% | 42 |
| **themaker-ko v3.1** | **91** | 71% | **87%** | **85%** | **100%** | 36 |
| gemma-3-1b-it (영어) | 59 | 54% | - | 0% | 100% | 182 |
| themaker-en v2 | 90 | 71% | 60% | 80% | 95% | 88 |
| **themaker-en v3.1** | 90 | 64% | **75%** | 80% | **100%** | 70 |

- gemma 의 도구 정답 0%는 도구 부르는 형식을 배우지 않은 모델이라서입니다.
- 이어받기 시험과 v3.1 학습 대화는 같은 방식으로 만들어 v3.1에 유리할 수 있습니다. 일반 시험의 이어 묻기는 v2가 조금 높습니다(문항 약 30개, 1~2문항 차이).
- 이전 판: v2 커밋 a67c83b1, v1 커밋 a8499e04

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