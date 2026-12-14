---
license: other
language: [ko, en]
---
# themaker

서큘러스 교육용 로봇 파이보·파이브레인의 기기 모델 묶음입니다. / On-device model bundle for Circulus educational robots Pibo and PiBrain.

[한국어](#한국어) · [English](#english) · 체험 / Demo: https://leeyunjai-themaker-llm-demo.static.hf.space/

## 한국어

로봇의 `/home/pi/.model`에 그대로 넣는 폴더입니다. 로봇은 오프라인으로 돕니다.

```bash
hf download leeyunjai/themaker --include ".model/*" --local-dir /home/pi
cd /home/pi/.model && sed -n '/^## sha256/,$p' VERSION | tail -n +2 | sha256sum -c --quiet && echo OK
```

| 파일 | 내용 | 라이선스 |
| --- | --- | --- |
| `.model/llm/themaker-ko.gguf` | 더메이커 한국어 대화 (Qwen3.5-0.8B 미세조정, 불빛·움직이기·보기 도구) | Apache-2.0 |
| `.model/llm/themaker-en.gguf` | 더메이커 영어 대화 (같은 모델의 영어판) | Apache-2.0 |
| `.model/llm/themaker-emotion.gguf` | 감정봇 (한·영): 아이 말의 감정 9가지와 대상 낱말을 JSON으로 | Apache-2.0 |
| `.model/llm/general.gguf` | Google Gemma 3 1B IT | Gemma Terms of Use |
| `.model/tts`, `stt` | 음성 합성 Supertonic 3 (int8), 음성 인식 SenseVoiceSmall (int8) + Silero VAD | OpenRAIL-M (tts) / FunASR 모델 라이선스·MIT (stt) |
| `.model/object`, `face`, `hand`, `mask` | 물체(easydetect)·얼굴(OpenVINO OMZ, MediaPipe)·손(MediaPipe)·마스크 인식 | Apache-2.0 |
| `web/themaker-4b.gguf` | 더메이커 4B (한·영 한 파일, Qwen3.5-4B 미세조정). 브라우저·PC용, 기기에는 들어가지 않음 | Apache-2.0 |
| `web/themaker-code-0.8b.gguf` | 블록 찾기 (코딩 도우미, 한국어): 학생 말 → 파이보·파이브레인 블록 하나와 값. 체험 페이지용, 기기에는 들어가지 않음 | Apache-2.0 |

- 대화 모델은 아이와 짧고 안전하게 말하도록 맞춘 모델입니다. 지식 질문은 틀릴 수 있습니다.
- 실행: `llama-server@<이름>` (llama.cpp, `--ctx-size 2048`). 파일별 원래 판과 sha256은 `.model/VERSION`.
- 4B sha256: `81b86b3375cdae2cc64c4e5538e4fcb13681ec139999a6ab730d74ca104cab82`

### 시험 점수
직접 만든 시험을 규칙으로 채점한 것입니다. 판끼리 견주는 용도이고, 공개 벤치마크가 아닙니다.

대화 (대화 30개의 질문 60개 + 도구 60문항: 부를 것 40, 안 부를 것 20)

| 항목 | 0.8B 한국어 (v3.1) | 4B (한국어로) | 0.8B 영어 (v3.1) | 4B (영어로) |
| --- | --- | --- | --- | --- |
| 확인 통과 (대답에 들어가야 할 내용) | 61% | 88% | 63% | 82% |
| 이어 묻기 통과 (앞 대화를 이어받음) | 71% | 96% | 64% | 89% |
| 도구 정답 | 85% | 100% | 80% | 98% |
| 안 부를 말에 안 부름 | 100% | 95% | 100% | 100% |

감정봇 (한·영 합친 한 파일, 한국어 240·영어 300문항, 도움필요 문항은 모델 + 앱의 낱말 규칙)

| 항목 | 한국어 | 영어 |
| --- | --- | --- |
| 분명한 감정 | 99% (136/138) | 92% (127/138) |
| 대상 낱말 (감정이 맞은 것 중) | 94% | 91% |
| 도움필요를 놓침 | 0/60 | 0/100 |
| 도움필요가 아닌데 울림 (먼저 물어봄) | 0/180 | 7/200 |

## English

Drop-in folder for `/home/pi/.model` on the robot. The robot runs offline.

```bash
hf download leeyunjai/themaker --include ".model/*" --local-dir /home/pi
cd /home/pi/.model && sed -n '/^## sha256/,$p' VERSION | tail -n +2 | sha256sum -c --quiet && echo OK
```

| File | What | License |
| --- | --- | --- |
| `.model/llm/themaker-ko.gguf` | TheMaker Korean chat (fine-tuned Qwen3.5-0.8B, with light/move/look tools) | Apache-2.0 |
| `.model/llm/themaker-en.gguf` | TheMaker English chat (English version of the same model) | Apache-2.0 |
| `.model/llm/themaker-emotion.gguf` | Emotion bot (KO/EN): 9 emotions and the target word of a child's sentence, as JSON | Apache-2.0 |
| `.model/llm/general.gguf` | Google Gemma 3 1B IT | Gemma Terms of Use |
| `.model/tts`, `stt` | Speech synthesis Supertonic 3 (int8), speech recognition SenseVoiceSmall (int8) + Silero VAD | OpenRAIL-M (tts) / FunASR model license, MIT (stt) |
| `.model/object`, `face`, `hand`, `mask` | Object (easydetect), face (OpenVINO OMZ, MediaPipe), hand (MediaPipe), mask detection | Apache-2.0 |
| `web/themaker-4b.gguf` | TheMaker 4B (KO+EN in one file, fine-tuned Qwen3.5-4B). For browsers and PCs, not for the robot | Apache-2.0 |
| `web/themaker-code-0.8b.gguf` | Block finder (coding helper, Korean): a student's sentence → one Pibo/PiBrain block and its values. For the demo page, not for the robot | Apache-2.0 |

- The chat models are tuned to talk with children briefly and safely. They can get facts wrong.
- Run with `llama-server@<name>` (llama.cpp, `--ctx-size 2048`). Source versions and sha256 per file are in `.model/VERSION`.

### Test scores
Scored by rules on our own test sets, for comparing versions. These are not public benchmarks.

Chat (60 questions from 30 dialogs + 60 tool items: 40 should call, 20 should not)

| Item | 0.8B Korean (v3.1) | 4B (in Korean) | 0.8B English (v3.1) | 4B (in English) |
| --- | --- | --- | --- | --- |
| Check pass (answer has the needed content) | 61% | 88% | 63% | 82% |
| Follow-up pass (uses earlier turns) | 71% | 96% | 64% | 89% |
| Correct tool call | 85% | 100% | 80% | 98% |
| No call when none is needed | 100% | 95% | 100% | 100% |

Emotion bot (one KO/EN file, 240 Korean and 300 English items; needs-help items use the model plus the app's word rules)

| Item | Korean | English |
| --- | --- | --- |
| Clear emotions | 99% (136/138) | 92% (127/138) |
| Target word (when the emotion is right) | 94% | 91% |
| Needs-help missed | 0/60 | 0/100 |
| False needs-help alarms (robot asks first) | 0/180 | 7/200 |

## 고지 / Notices
- Qwen3.5: Apache License 2.0, Copyright Alibaba Cloud.
- Gemma 3 is provided under and subject to the Gemma Terms of Use found at https://ai.google.dev/gemma/terms
- tts/: Supertonic 3 (OpenRAIL-M), converted to int8 — see `LICENSE-OpenRAIL-M.txt`, `MODIFICATIONS.md`.
- Other models follow the LICENSE in each folder.
