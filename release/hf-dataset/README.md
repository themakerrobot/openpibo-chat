---
license: apache-2.0
language: [ko, en]
pretty_name: TheMaker dataset
size_categories: [10K<n<100K]
task_categories: [text-generation, text-classification]
configs:
- config_name: themaker-ko
  data_files:
  - {split: chat, path: themaker/themaker-ko-chat.jsonl}
  - {split: tools, path: themaker/themaker-ko-tools.jsonl}
- config_name: themaker-en
  data_files:
  - {split: chat, path: themaker/themaker-en-chat.jsonl}
  - {split: tools, path: themaker/themaker-en-tools.jsonl}
- config_name: emotion
  data_files:
  - {split: train_ko, path: emotion/train-ko.jsonl}
  - {split: train_en, path: emotion/train-en.jsonl}
- config_name: emotion-test
  data_files:
  - {split: test_ko, path: emotion/test-ko.jsonl}
  - {split: test_en, path: emotion/test-en.jsonl}
- config_name: coding-helper
  data_files:
  - {split: train, path: coding-helper/code-cls-extra.jsonl}
- config_name: coding-helper-test
  data_files:
  - {split: test, path: coding-helper/code-real.jsonl}
  - {split: test2, path: coding-helper/code-real2.jsonl}
  - {split: test3, path: coding-helper/code-real3.jsonl}
---
# themaker-dataset

서큘러스 교육용 로봇 파이보·파이브레인 모델([leeyunjai/themaker](https://huggingface.co/leeyunjai/themaker))을 학습·시험한 데이터입니다. / Training and test data for the models of Circulus educational robots Pibo and PiBrain.

[한국어](#한국어) · [English](#english) · 코드 / Code: [themakerrobot/openpibo-chat](https://github.com/themakerrobot/openpibo-chat)

## 한국어

모든 대화와 문장은 Claude 세션에서 직접 쓰거나, 정해 둔 틀로 만든 것입니다. 실제 아이의 말이나 개인 정보는 없습니다.

| 폴더 | 파일 | 개수 | 내용 |
| --- | --- | --- | --- |
| `themaker/` | `themaker-ko-chat.jsonl` | 11,757 대화 | **더메이커 (한국어)** 일반 대화 |
| | `themaker-ko-tools.jsonl` | 4,632 대화 | 도구 대화 (불빛·보기·움직이기, 부르면 안 되는 말) |
| | `themaker-en-chat.jsonl` | 11,838 대화 | **더메이커 (영어)** 일반 대화 |
| | `themaker-en-tools.jsonl` | 4,633 대화 | 영어 도구 대화 |
| | `extra.txt`, `extra-en.txt` | 40, 31 대화 | 직접 쓴 자기소개·정체성 대화 (학습 때 세 번씩) |
| `emotion/` | `train-ko.jsonl`, `train-en.jsonl` | 2,845, 2,984 문장 | **감정봇 (한·영)** 학습: 아이 말 → 감정 9가지·대상 낱말 |
| | `test-ko.jsonl`, `test-en.jsonl` | 240, 320 문장 | 감정봇 시험 (학습과 겹치는 말은 학습에서 뺌) |
| `coding-helper/` | `code-cls-extra.jsonl` | 236 문장 | **코딩 도우미 (한국어)** 보충 학습: 학생 말 → 블록 하나와 값 |
| | `code-real.jsonl`, `code-real2.jsonl`, `code-real3.jsonl` | 50, 20, 20 문장 | 코딩 도우미 시험 (학생 말투) |
| `tests/` | `mytest-*.jsonl` | 한·영 각 5종 | 더메이커 시험 (대화, 이어 묻기, 도구, 안 되는 일, 허락) |

- 더메이커 0.8B(v3.1)와 4B는 대화 파일과 도구 파일을 합쳐 학습했습니다. 도구 없는 대화 모델에는 대화 파일만 쓰고 도구 목록을 빼면 됩니다.
- 코딩 도우미는 이 보충 문장 말고도 선생 모델(Qwen3-32B)이 만든 질문으로 학습했는데, 그 데이터는 여기에 없습니다.
- 시험 파일은 학습에 쓰지 않았습니다. 다만 모두 같은 방식(Claude 세션)으로 썼으므로 점수는 판끼리 견주는 용도입니다.

## English

Every conversation and sentence was written in Claude sessions or built from fixed templates. There are no real children's words and no personal data.

| Folder | File | Count | What |
| --- | --- | --- | --- |
| `themaker/` | `themaker-ko-chat.jsonl` | 11,757 dialogs | **TheMaker (Korean)** chat |
| | `themaker-ko-tools.jsonl` | 4,632 dialogs | Tool dialogs (light, look, move, and lines that must not call a tool) |
| | `themaker-en-chat.jsonl` | 11,838 dialogs | **TheMaker (English)** chat |
| | `themaker-en-tools.jsonl` | 4,633 dialogs | English tool dialogs |
| | `extra.txt`, `extra-en.txt` | 40, 31 dialogs | Hand-written self-introduction dialogs (seen three times in training) |
| `emotion/` | `train-ko.jsonl`, `train-en.jsonl` | 2,845, 2,984 sentences | **Emotion bot (KO·EN)** training: child's sentence → one of 9 emotions and a target word |
| | `test-ko.jsonl`, `test-en.jsonl` | 240, 320 sentences | Emotion bot tests (sentences close to them were removed from training) |
| `coding-helper/` | `code-cls-extra.jsonl` | 236 sentences | **Coding helper (Korean)** extra training: student's sentence → one block and its values |
| | `code-real.jsonl`, `code-real2.jsonl`, `code-real3.jsonl` | 50, 20, 20 sentences | Coding helper tests (students' style) |
| `tests/` | `mytest-*.jsonl` | 5 sets each in KO and EN | TheMaker tests (chat, follow-up, tools, refusals, permissions) |

- TheMaker 0.8B (v3.1) and 4B were trained on the chat and tool files together. For a chat-only model, use the chat files without the tool list.
- The coding helper was also trained on questions made by a teacher model (Qwen3-32B); that data is not included.
- Test files were not used for training. They were written the same way (Claude sessions), so scores are for comparing versions.
