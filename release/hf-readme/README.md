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

- 대화 모델은 아이와 짧고 안전하게 말하도록 맞춘 모델입니다. 지식 질문은 틀릴 수 있습니다.
- 실행: `llama-server@<이름>` (llama.cpp, `--ctx-size 2048`). 파일별 원래 판과 sha256은 `.model/VERSION`.
- 4B sha256: `81b86b3375cdae2cc64c4e5538e4fcb13681ec139999a6ab730d74ca104cab82`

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

- The chat models are tuned to talk with children briefly and safely. They can get facts wrong.
- Run with `llama-server@<name>` (llama.cpp, `--ctx-size 2048`). Source versions and sha256 per file are in `.model/VERSION`.

## 고지 / Notices
- Qwen3.5: Apache License 2.0, Copyright Alibaba Cloud.
- Gemma 3 is provided under and subject to the Gemma Terms of Use found at https://ai.google.dev/gemma/terms
- tts/: Supertonic 3 (OpenRAIL-M), converted to int8 — see `LICENSE-OpenRAIL-M.txt`, `MODIFICATIONS.md`.
- Other models follow the LICENSE in each folder.
