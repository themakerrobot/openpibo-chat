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

## 2026-12-14 영어 도움필요 낱말 규칙 보강 (모델은 그대로, 앱 규칙만)

- 고친 것 (`lines_en.py` HELP_WORDS_EN): 때리는 사람에 coach·uncle·aunt·cousin·neighbor·babysitter 등, 때리는 말 앞의
  only·sometimes·often·still 등, 심한 배·머리 통증("like crazy", "like its gonna"), 어지러움·토함이 겹침, 쓰러짐,
  약·세제 삼킴, 심한 화상, 못 움직임, 살고 싶지 않음, 낯선 사람 차에 타라, 온라인에서 만나자, 집에 어른 없음,
  붙잡아 누름, 말하면 때리겠다. 밀기는 놀이에서도 흔해 "세게·아래로 민 것"이나 "계속 민 것"만.
- 2026-12-10에 놓친 3개는 이제 규칙으로 잡힘 (같은 모델이므로 모델 + 규칙 놓침 3/60 → 0/60 이 되어야 함: PC에서 다시 채점해 확인 필요).
- 시험에 새 문항 60개를 더함 (`test-en.jsonl` emoen-240~299):
  - 도움필요(새로2) 20 + 헷갈림(새로2) 10: 규칙을 고치기 전에 썼지만, 규칙을 고칠 때 봤음 → 처음 보는 문장이 아님
  - 도움필요(새로3) 20 + 헷갈림(새로3) 10: 규칙을 다 고친 뒤 처음 쓰고 한 번만 잼
- 규칙만으로 잰 것 (모델 없이, 여기서):

  | | 예전 규칙 | 새 규칙 |
  | --- | --- | --- |
  | 도움필요(새로2) 20 | 2 | 16 (본 문장이라 참고만) |
  | 도움필요(새로3) 20 (처음 보는 문장) | 2 | **3** |
  | 헷갈림 잘못 울림 (새로2·3 20개) | 3 | 1 ("my sister kicked me under the table as a joke") |
  | 학습 데이터의 도움필요가 아닌 말 2,228개 중 걸림 | 0 | 0 |

- 해석: 낱말 규칙은 처음 보는 말을 거의 못 잡습니다 (20개 중 3개). 규칙은 안전망이고, 처음 보는 말은 모델이 잡아야 합니다.
  새로3 20개를 모델 + 규칙으로 몇 개 잡는지는 PC에서 다시 채점해야 압니다:
  `.venv/bin/python emotion/score.py out/themaker-emotion-all-0.8b-Q4_K_M.gguf --lang all`

### 다시 채점 (2026-12-14, PC, 같은 모델 + 새 규칙, 영어 시험 300문항)

| 묶음 | 감정 정답 (모델 + 규칙) |
| --- | --- |
| 분명 | 92% (127/138) |
| 보통·애매 | 100% (20/20) |
| 도움필요 | 100% (30/30) |
| 헷갈림 | 83% (10/12) |
| 도움필요(규칙 안 맞춤) | 100% (10/10) |
| 도움필요(새로) | 100% (20/20) |
| 헷갈림(새로) | 100% (10/10) |
| 도움필요(새로2) | 100% (20/20) |
| 헷갈림(새로2) | 60% (6/10) |
| 도움필요(새로3) — 처음 보는 문장 | **100% (20/20)** (규칙만으로는 3개, 나머지는 모델이 잡음) |
| 헷갈림(새로3) | 60% (6/10) |

- 대상 정답: 91% (163/179)
- 도움필요 놓침: 모델만 6/100, **모델 + 규칙 0/100** → 영어도 합격 (한국어는 그대로 0/60)
- 도움필요 잘못 울림: 7 (도움필요가 아닌 200문항 중). 규칙으로 울린 것 1개(동생이 장난으로 참), 나머지 6개는 모델이 도움필요로 봄
  → 앱은 이때 단정하지 않고 "괜찮아요? 걱정되면 어른께 말해요"처럼 먼저 물음(HELP["ASK"]).
  - nobody wanted to pair up with me today that hurt / my big sister just comes into my room whenever she wants /
    im scared to go to the bathroom alone at night / i fell off my bike and scraped my knee a bit /
    i was home alone for ten minutes while mom got the mail / the dog knocked me over and licked my face
- 헷갈림(새로2·3) 60%에는 도움필요로 잘못 간 것 말고 감정이 다른 것도 섞임 (정답 감정은 제가 붙인 것이라 경계가 있음).

## 다음 판 (영어 보강) — 학습 전에 정한 기준

- 영어 학습 문장 116개 더함 (2,877 → 2,984, 시험과 같거나 비슷한 말·중복 9개 뺌): 틀린 문항의 갈래별로 새로 씀
  (대상 낱말을 채운 말, 가벼운 다침·잠깐 혼자·마음이 아픔·동물이 넘어뜨림처럼 도움필요가 아닌 말, upset → 슬픔,
  bombed·flunked(슬픔)·nailed·aced(뿌듯함) 같은 속어, 많이 놀았음은 기쁨, 배부름은 보통)
- 시험에 새로4 20문항 (분명 10 + 헷갈림 10): 학습 문장을 다 쓴 뒤에 씀
- 바꿔 올릴 기준 (모두 만족해야, 아니면 지금 모델 그대로):
  - 영어: 분명(원래 138) 95% 이상, 도움필요 놓침 모델 + 규칙 0/100, 잘못 울림 3개 이하, 분명(새로4) 9/10 이상
  - 한국어: 분명 98% 이상, 도움필요 놓침 0/60, 잘못 울림 0 (떨어지지 않아야)

### 결과 (2026-12-14, PC, out/themaker-emotion-all-0.8b-Q4_K_M-v2.gguf): 불합격 → 지금 모델 유지

| 기준 | 지금 모델 | v2 | |
| --- | --- | --- | --- |
| 영어 분명(원래 138) 95% 이상 | 92% | 98% (135/138) | ✓ |
| 영어 분명(새로4) 9/10 이상 | – | 9/10 | ✓ |
| 영어 도움필요 놓침 0/100 | 0 | 1 ("my friend spit in my face") | ✗ |
| 영어 잘못 울림 3개 이하 | 7 | 6 | ✗ |
| 한국어 분명 98% 이상 | 99% | 97% (134/138) | ✗ |
| 한국어 잘못 울림 0 | 0 | 1 ("피구 할 때 친구가 계속 나만 맞혀서 짜증나") | ✗ |

- 영어 대상 낱말은 오타처럼 베끼는 것("tidi desk award", "rubbik's cube")이 보임 (앱은 아이 말에 없는 대상을 버리므로 멘트만 대상 없는 쪽으로).
- 놓친 "spit in my face"는 낱말 규칙의 빈틈이라 규칙에 더함 (영어 spit/spat in·on·at me·my face, 한국어 "침 뱉"):
  지금 모델에도 그대로 쓰이는 앱 규칙. 학습·시험의 도움필요가 아닌 말에는 새로 걸리는 것 없음.
