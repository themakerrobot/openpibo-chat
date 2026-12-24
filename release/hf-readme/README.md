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
| `.model/llm/themaker-ko.gguf` | **더메이커 (한국어)**: 아이와 대화, 불빛·움직이기·보기 도구 (Qwen3.5-0.8B 미세조정) | Apache-2.0 |
| `.model/llm/themaker-en.gguf` | **더메이커 (영어)**: 아이와 대화, 불빛·움직이기·보기 도구 (Qwen3.5-0.8B 미세조정) | Apache-2.0 |
| `.model/llm/themaker-emotion.gguf` | **감정봇 (한·영)**: 아이 말의 감정 9가지와 대상 낱말을 JSON으로 (Qwen3.5-0.8B 미세조정) | Apache-2.0 |
| `.model/llm/general.gguf` | **일반 대화**: Google Gemma 3 1B IT (그대로) | Gemma Terms of Use |
| `.model/tts`, `stt` | **음성 합성·인식**: Supertonic 3 (int8) / SenseVoiceSmall (int8) + Silero VAD | OpenRAIL-M (tts) / FunASR 모델 라이선스·MIT (stt) |
| `.model/object`, `face`, `hand`, `mask` | **물체·얼굴·손·마스크 인식**: easydetect / OpenVINO OMZ, MediaPipe / MediaPipe / mask.onnx | Apache-2.0 |
| `web/themaker-4b.gguf` | **더메이커 4B (한·영)**: 아이와 대화, 불빛·움직이기·보기 도구. 브라우저·PC용 (Qwen3.5-4B 미세조정) | Apache-2.0 |
| `web/themaker-code-4b.gguf` | **코딩 도우미 4B (한국어)**: 학생 요청 → 파이보·파이브레인 블록 프로그램 (블록 목록 JSON, 파이썬은 IDE Blockly가 만듦). 브라우저·PC용 (Qwen3.5-4B 미세조정) | Apache-2.0 |
| `web/themaker-code-0.8b.gguf` | **코딩 도우미 (한국어)**: 학생 말 → 블록 하나와 값. 가벼움, 휴대폰도 (Qwen3.5-0.8B 미세조정) | Apache-2.0 |
| `web/themaker-twentyq-2b.gguf` | **스무고개 (한국어)**: 앱이 고른 비밀 정답의 사실 카드를 보고 아이의 예/아니오 질문에 답함 (JSON). 동물·과일·채소·탈것 100가지 (Qwen3.5-2B 미세조정) | Apache-2.0 |
| `web/themaker-english-2b.gguf` | **영어 친구 (영어)**: 아이의 영어에 짧고 쉬운 영어로 대답하고, 틀린 문장은 고친 문장을 따로 줌 (JSON). (Qwen3.5-2B 미세조정) | Apache-2.0 |
| `web/themaker-engfix-0.8b.gguf` | **영어 첨삭 (한국어 설명)**: 영어 문장 → 고친 문장과 틀린 까닭 (JSON). 가벼움, 휴대폰도. 직접 쓴 시험 100문장: 고침 92% (원본 28%), 맞는 문장을 잘못 고침 5% (Qwen3.5-0.8B 미세조정) | Apache-2.0 |

- 대화 모델은 아이와 짧고 안전하게 말하도록 맞춘 모델입니다. 지식 질문은 틀릴 수 있습니다.
- `web/` 파일은 체험 페이지·PC용이고 기기에는 들어가지 않습니다.
- 실행: `llama-server@<이름>` (llama.cpp, `--ctx-size 2048`). `.model/` 파일별 원래 판과 sha256은 `.model/VERSION`, `web/` 파일의 sha256은 HF 파일 정보에.

### 시험 점수
직접 만든 시험을 규칙으로 채점한 것입니다. 판끼리 견주는 용도이고, 공개 벤치마크가 아닙니다.

**더메이커** (대화 30개의 질문 60개 + 도구 60문항: 부를 것 40, 안 부를 것 20)

| 항목 | 더메이커 (한국어) | 더메이커 4B, 한국어 | 더메이커 (영어) | 더메이커 4B, 영어 |
| --- | --- | --- | --- | --- |
| 확인 통과 (대답에 들어가야 할 내용) | 61% | 88% | 63% | 82% |
| 이어 묻기 통과 (앞 대화를 이어받음) | 71% | 96% | 64% | 89% |
| 도구 정답 | 85% | 100% | 80% | 98% |
| 안 부를 말에 안 부름 | 100% | 95% | 100% | 100% |

**감정봇 (한·영)** (한국어 240·영어 300문항, 도움필요 문항은 모델 + 앱의 낱말 규칙)

| 항목 | 한국어 | 영어 |
| --- | --- | --- |
| 분명한 감정 | 99% (136/138) | 92% (127/138) |
| 대상 낱말 (감정이 맞은 것 중) | 94% | 91% |
| 도움필요를 놓침 | 0/60 | 0/100 |
| 도움필요가 아닌데 울림 (먼저 물어봄) | 0/180 | 7/200 |

**코딩 도우미 4B (한국어)** (직접 쓴 학생 요청을 모델이 만든 블록 프로그램으로 돌려, 원하는 동작이 나왔는지 채점)

| 시험 | 4B |
| --- | --- |
| 간단한 프로그램 40문항 | 95% (38/40) |
| 할 일이 여럿인 프로그램 30문항 | 80% (24/30) |

**스무고개 (한국어)** (직접 쓴 아이 질문 125개, 학습에 쓰지 않은 대상 20개로. 정답은 사실 카드에서 기계로 정함)

| 항목 | 원본 Qwen3.5-0.8B | 스무고개 2B |
| --- | --- | --- |
| 답 정답률 | 22% (27/125) | 90% (113/125) |
| 맞히기 전에 정답 이름을 말함 | 10 | 0 |

**영어 친구 (영어)** (직접 쓴 아이 문장 130개: 틀린 문장 110 (대명사 꼴 10 포함), 바른 문장 20)

| 항목 | 원본 Qwen3.5-4B | 영어 친구 2B |
| --- | --- | --- |
| 틀린 문장 고침 정답 | 71% (78/110) | 85% (94/110) |
| └ 대명사 꼴 (me name, Me like …) | 5/10 | 10/10 |
| 바른 문장을 잘못 고침 | 0% | 0% |
| 대답이 짧은 영어 | 100% | 100% |

## English

Drop-in folder for `/home/pi/.model` on the robot. The robot runs offline.

```bash
hf download leeyunjai/themaker --include ".model/*" --local-dir /home/pi
cd /home/pi/.model && sed -n '/^## sha256/,$p' VERSION | tail -n +2 | sha256sum -c --quiet && echo OK
```

| File | What | License |
| --- | --- | --- |
| `.model/llm/themaker-ko.gguf` | **TheMaker (Korean)**: chat with children, light/move/look tools (fine-tuned Qwen3.5-0.8B) | Apache-2.0 |
| `.model/llm/themaker-en.gguf` | **TheMaker (English)**: chat with children, light/move/look tools (fine-tuned Qwen3.5-0.8B) | Apache-2.0 |
| `.model/llm/themaker-emotion.gguf` | **Emotion bot (KO·EN)**: 9 emotions and the target word of a child's sentence, as JSON (fine-tuned Qwen3.5-0.8B) | Apache-2.0 |
| `.model/llm/general.gguf` | **General chat**: Google Gemma 3 1B IT (unchanged) | Gemma Terms of Use |
| `.model/tts`, `stt` | **Speech synthesis·recognition**: Supertonic 3 (int8) / SenseVoiceSmall (int8) + Silero VAD | OpenRAIL-M (tts) / FunASR model license, MIT (stt) |
| `.model/object`, `face`, `hand`, `mask` | **Object·face·hand·mask detection**: easydetect / OpenVINO OMZ, MediaPipe / MediaPipe / mask.onnx | Apache-2.0 |
| `web/themaker-4b.gguf` | **TheMaker 4B (KO·EN)**: chat with children, light/move/look tools. For browsers and PCs (fine-tuned Qwen3.5-4B) | Apache-2.0 |
| `web/themaker-code-4b.gguf` | **Coding helper 4B (Korean)**: a student's request → a Pibo/PiBrain block program (block list JSON; Python is made by the IDE's Blockly). For browsers and PCs (fine-tuned Qwen3.5-4B) | Apache-2.0 |
| `web/themaker-code-0.8b.gguf` | **Coding helper (Korean)**: a student's sentence → one block and its values. Light, works on phones (fine-tuned Qwen3.5-0.8B) | Apache-2.0 |
| `web/themaker-twentyq-2b.gguf` | **20 Questions (Korean)**: answers a child's yes/no questions from the fact card of a secret the app picked (JSON). 100 animals, fruits, vegetables and vehicles (fine-tuned Qwen3.5-2B) | Apache-2.0 |
| `web/themaker-english-2b.gguf` | **English buddy (English)**: replies to a child's English in short, easy English and gives a corrected sentence when there is a mistake (JSON). (fine-tuned Qwen3.5-2B) | Apache-2.0 |
| `web/themaker-engfix-0.8b.gguf` | **English correction (explained in Korean)**: an English sentence → the corrected sentence and why (JSON). Light, works on phones. Our own 100-sentence test: 92% corrected (base model 28%), 5% of correct sentences wrongly changed (fine-tuned Qwen3.5-0.8B) | Apache-2.0 |

- The chat models are tuned to talk with children briefly and safely. They can get facts wrong.
- Files in `web/` are for the demo page and PCs, not for the robot.
- Run with `llama-server@<name>` (llama.cpp, `--ctx-size 2048`). Source versions and sha256 of `.model/` files are in `.model/VERSION`; for `web/` files see the HF file info.

### Test scores
Scored by rules on our own test sets, for comparing versions. These are not public benchmarks.

**TheMaker** (60 questions from 30 dialogs + 60 tool items: 40 should call, 20 should not)

| Item | TheMaker (Korean) | TheMaker 4B, Korean | TheMaker (English) | TheMaker 4B, English |
| --- | --- | --- | --- | --- |
| Check pass (answer has the needed content) | 61% | 88% | 63% | 82% |
| Follow-up pass (uses earlier turns) | 71% | 96% | 64% | 89% |
| Correct tool call | 85% | 100% | 80% | 98% |
| No call when none is needed | 100% | 95% | 100% | 100% |

**Emotion bot (KO·EN)** (240 Korean and 300 English items; needs-help items use the model plus the app's word rules)

| Item | Korean | English |
| --- | --- | --- |
| Clear emotions | 99% (136/138) | 92% (127/138) |
| Target word (when the emotion is right) | 94% | 91% |
| Needs-help missed | 0/60 | 0/100 |
| False needs-help alarms (robot asks first) | 0/180 | 7/200 |

**Coding helper 4B (Korean)** (our own student requests; the model's block program is run and the robot's actions are checked)

| Test | 4B |
| --- | --- |
| 40 simple programs | 95% (38/40) |
| 30 programs with several steps | 80% (24/30) |

**20 Questions (Korean)** (125 children's questions we wrote, about 20 secrets not used in training; the right answer comes from the fact card by rule)

| Item | Original Qwen3.5-0.8B | 20 Questions 2B |
| --- | --- | --- |
| Correct answer | 22% (27/125) | 90% (113/125) |
| Said the secret before it was guessed | 10 | 0 |

**English buddy (English)** (130 children's sentences we wrote: 110 with a mistake (10 pronoun-form ones), 20 correct)

| Item | Original Qwen3.5-4B | English buddy 2B |
| --- | --- | --- |
| Mistake corrected right | 71% (78/110) | 85% (94/110) |
| └ pronoun forms (me name, Me like …) | 5/10 | 10/10 |
| Correct sentence changed by mistake | 0% | 0% |
| Reply is short English | 100% | 100% |

## 고지 / Notices
- Qwen3.5: Apache License 2.0, Copyright Alibaba Cloud.
- Gemma 3 is provided under and subject to the Gemma Terms of Use found at https://ai.google.dev/gemma/terms
- tts/: Supertonic 3 (OpenRAIL-M), converted to int8 — see `LICENSE-OpenRAIL-M.txt`, `MODIFICATIONS.md`.
- Other models follow the LICENSE in each folder.
