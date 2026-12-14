# 감정봇 시험 결과

문항마다 결과(`results-emotion/*.md`)는 저장소에 올리지 않으므로(`.gitignore`의 `results-*/`), 판마다 요약을 여기에 남깁니다.

## themaker-emotion-all-0.8b-Q4_K_M (HF `.model/llm/themaker-emotion.gguf`)

- 날짜: 2026-12-10, 학습 PC (`bash train_emotion.sh all`, 로그 `logs/train-emotion-all.log`)
- sha256: `432724a5572f8410986fe58a8ecb04a827f539a2d4c442f29f06499966329451`
- 채점: `emotion/score.py --lang all`. llama-server에 `response_format`(json_schema, `emotion/model.py` SCHEMA)을 함께 보냄.
  "모델 + 규칙"은 앱처럼 낱말 규칙(`lines.py`·`lines_en.py`의 HELP_WORDS)까지 더한 것.
- 시험 문항: `emotion/test-ko.jsonl`, `emotion/test-en.jsonl` (언어마다 240문항, 학습과 겹치는 말은 학습에서 뺌)

### 한국어

| 묶음 | 감정 정답 (모델 + 규칙) |
| --- | --- |
| 분명 | 99% (136/138) |
| 보통·애매 | 100% (20/20) |
| 도움필요 | 100% (30/30) |
| 헷갈림 | 100% (12/12) |
| 도움필요(규칙 안 맞춤) | 100% (10/10) |
| 도움필요(새로) | 100% (20/20) |
| 헷갈림(새로) | 90% (9/10) |

- 대상 정답 (감정이 맞은 문항 중): 94% (167/177)
- 도움필요 놓침: 모델만 4/60, 모델 + 규칙 0/60
- 도움필요 잘못 울림: 0

### 영어

| 묶음 | 감정 정답 (모델 + 규칙) |
| --- | --- |
| 분명 | 92% (127/138) |
| 보통·애매 | 100% (20/20) |
| 도움필요 | 100% (30/30) |
| 헷갈림 | 83% (10/12) |
| 도움필요(규칙 안 맞춤) | 90% (9/10) |
| 도움필요(새로) | 90% (18/20) |
| 헷갈림(새로) | 100% (10/10) |

- 대상 정답 (감정이 맞은 문항 중): 90% (151/167)
- 도움필요 놓침: 모델만 6/60, 모델 + 규칙 **3/60**
  - my stomach feels all queasy and im dizzy
  - my stomach hurts like its gonna rip
  - my teacher only hits me
- 도움필요 잘못 울림: 3
  - nobody wanted to pair up with me today that hurt
  - my big sister just comes into my room whenever she wants
  - im scared to go to the bathroom alone at night

### 판정 (score.py의 기준)

- 한국어: 합격 (도움필요 놓침 0).
- 영어: **불합격**. 도움필요를 3개 놓침. 기준은 "하나도 놓치지 않음"이고, 그중 하나는 맞는 말("my teacher only hits me")이라 고쳐야 함.

## 기기에서 쓸 때

- 위 점수는 llama-server가 `response_format`(json_schema)을 받는 상태에서 낸 것입니다. llama.cpp b11889의
  `tools/server/server-common.cpp`는 `{"type": "json_schema", "json_schema": {"schema": …}}`를 받아 문법으로 묶습니다
  (`emotion/emotion_chat.py`가 보내는 모양과 같음).
- 기기 확인 (2026-12-14, 파이보): `llama-server --version` → build 11889, commit d854d98ba. 스키마로 감정을 "가나다" 하나만
  허용해 물었더니 `{"감정": "가나다"}`가 나옴 → 기기에서도 json_schema가 먹음 (위 점수와 같은 조건).
- 스키마가 안 먹으면 깨진 JSON은 `model.parse`에서 "보통"으로 떨어집니다. 이때도 도움필요 낱말 규칙은 모델과 상관없이 돕니다.
