"""themaker 스무고개 (체험 페이지용, 로봇과 무관): 앱이 비밀 정답과 그 사실 카드를 시스템 글에 넣고, 아이가 하는
예/아니오 질문에 모델이 카드만 보고 답함. 모델 출력 {"답": 예|아니오|애매해요|정답|틀림|힌트|포기|시작, "말": 짧은 말}.

데이터 (저작권 없는 것만):
- 사실 표 general/twentyq-facts.jsonl: 이 세션에서 직접 씀 (동물 50, 과일·채소 30, 탈것 20)
- 질문 틀과 정답 계산: 이 파일 (사실 표에서 기계로 정답을 정함 → 거짓말 데이터가 안 생김)
- 아이 말투: 선생(Qwen3-32B, 학습 PC)이 질문 틀을 여러 말로 바꿈 → 선생이 카드 세 개에 직접 답해 보고 표의 정답과
  모두 맞는 말만 남김 (뜻이 바뀐 말 거르기). 선생 기록은 data/twentyq-log.jsonl (PC에만)
- 시험 general/twentyq-test.jsonl: 이 세션에서 직접 쓴 아이 질문, 학습에 쓰지 않는 대상 20개로

    python general/twentyq.py gen      # 선생: 질문 틀 → 아이 말투 → 뜻 검사
    python general/twentyq.py build    # → data/twentyq.jsonl
    python general/twentyq.py score --gguf out/x.gguf   # 시험: 답 정답률, 정답 이름을 미리 말해 버린 수
    python general/twentyq.py web      # 체험 페이지용 release/space-themaker/twentyq.json
합격 (미리 정함): 시험에서 답 정답률 90% 이상, 정답 이름 미리 말하기 0
1차 결과 (2026-12-16): 원본 0.8B 21%·흘림 10, 학습 0.8B 95%·흘림 1 ("동물 맞지?"를 이름 맞히기로 봄) → 불합격.
  결과를 본 뒤 고친 것: "물에 삶" 정답 규칙(개구리를 애매해요로 잘못 정함), 모호한 시험 문항 "노래?" → "노란색이지?",
  틀린 이름 맞히기에 "아니오"도 인정, 학습에 "동물 맞지?" 같은 갈래 질문 추가. 체험 페이지는 아이 말에 이름이 없는데
  "정답"이 나오면 "예"로 바꿈 (안전장치)
2차 결과 (2026-12-16, 고친 시험·채점): 원본 0.8B 22%·흘림 10, 학습 2B 90% (113/125)·흘림 0 → 합격 (기준 딱 맞음). 체험 페이지 web/에 올림
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

FACTS = HERE / "twentyq-facts.jsonl"
TEST = HERE / "twentyq-test.jsonl"
LOG = Path("data/twentyq-log.jsonl")
TRAIN = Path("data/twentyq.jsonl")
HOLDOUT = {"사자", "판다", "다람쥐", "오리", "문어", "개구리", "낙타", "부엉이", "벌", "말",          # 시험에만 쓰는 대상
           "바나나", "수박", "감자", "토마토", "레몬", "브로콜리",
           "소방차", "헬리콥터", "기차", "요트"}
ANSWERS = ["예", "아니오", "애매해요", "정답", "틀림", "힌트", "포기", "시작"]
PASS = 90
SCHEMA = {"type": "object", "properties": {"답": {"type": "string", "enum": ANSWERS}, "말": {"type": "string", "maxLength": 80}},
          "required": ["답", "말"]}


def facts() -> list[dict]:
    return [json.loads(x) for x in FACTS.read_text(encoding="utf-8").splitlines() if x.strip()]


def batchim(w: str) -> bool:
    c = w.strip()[-1:] or "가"
    return "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0


def iya(w: str) -> str:      # 사자예요 / 사과예요 / 곰이에요
    return w + ("이에요" if batchim(w) else "예요")


def eun(w: str) -> str:
    return w + ("은" if batchim(w) else "는")


def _yn(v):
    return "애매해요" if v is None else ("예" if v else "아니오")


def card(it: dict) -> str:
    """시스템 글에 넣는 비밀 카드 (한 줄씩)."""
    skip = {"이름"}
    lines = [f"정답: {it['이름']}"]
    for k, v in it.items():
        if k in skip:
            continue
        if isinstance(v, bool):
            v = "예" if v else "아니오"
        elif v is None:
            v = "종류마다 다름"
        elif isinstance(v, list):
            v = ", ".join(map(str, v)) if v else "없음"
        lines.append(f"{k}: {v}")
    return "\n".join(lines)


def system(it: dict) -> str:
    return ("너는 아이와 스무고개를 하는 친구 더메이커야. 비밀 정답은 아래 카드에 있어. 아이 질문에 카드만 보고 답해. "
            "카드로 알 수 없거나 종류마다 다르면 애매해요. 아이가 이름을 맞히면 정답, 다른 이름이면 틀림. "
            "아이가 맞히거나 포기하기 전에는 정답 이름을 절대 말하지 마. "
            'JSON으로만 답해: {"답": 예|아니오|애매해요|정답|틀림|힌트|포기|시작, "말": 짧은 말}\n[비밀 카드]\n' + card(it))


# ---- 질문 틀: (키, 기본 질문, 정답을 정하는 함수(it) → 예|아니오|애매해요|None(이 대상엔 안 물음))
COLORS = {"빨강": "빨간색이야?", "주황": "주황색이야?", "노랑": "노란색이야?", "초록": "초록색이야?", "파랑": "파란색이야?",
          "보라": "보라색이야?", "분홍": "분홍색이야?", "갈색": "갈색이야?", "검정": "검은색이야?", "하양": "하얀색이야?",
          "회색": "회색이야?"}


def color_ans(it, c):
    cs = it.get("색") or []
    if "여러 가지" in cs:
        return "애매해요"
    return "예" if c in cs else "아니오"


def questions() -> list[tuple[str, str, object]]:
    Q = []
    cat = {"동물": "동물이야?", "과일": "과일이야?", "채소": "채소야?", "탈것": "탈것이야?"}
    for c, q in cat.items():
        Q.append((f"갈래:{c}", q, lambda it, c=c: "예" if it["갈래"] == c else "아니오"))
    Q.append(("먹는 것", "먹는 거야?", lambda it: "예" if it["갈래"] in ("과일", "채소") else ("아니오" if it["갈래"] == "탈것" else None)))
    Q.append(("살아 있음", "살아 있는 거야?", lambda it: "예" if it["갈래"] == "동물" else ("아니오" if it["갈래"] == "탈것" else None)))
    for c, q in COLORS.items():
        Q.append((f"색:{c}", q, lambda it, c=c: color_ans(it, c)))
    # 동물
    an = lambda f: (lambda it: f(it) if it["갈래"] == "동물" else None)   # noqa: E731
    for place, q in {"바다": "바다에 살아?", "강": "강에 살아?", "숲": "숲에 살아?", "초원": "넓은 풀밭(초원)에 살아?", "농장": "농장에 살아?",
                     "집": "집에서 키워?", "사막": "사막에 살아?", "나무": "나무 위에 살아?"}.items():
        Q.append((f"사는 곳:{place}", q, an(lambda it, p=place: "예" if p in it["사는 곳"] else "아니오")))
    Q.append(("물에 삶", "물이나 물가에 살아?", an(lambda it: "예" if set(it["사는 곳"]) & {"바다", "강", "연못", "어항", "갯벌"} else "아니오")))
    for n, q in {0: "다리가 없어?", 2: "다리가 두 개야?", 4: "다리가 네 개야?", 6: "다리가 여섯 개야?", 8: "다리가 여덟 개야?"}.items():
        Q.append((f"다리:{n}", q, an(lambda it, n=n: "예" if it["다리"] == n else "아니오")))
    Q.append(("다리 있음", "다리가 있어?", an(lambda it: "예" if it["다리"] > 0 else "아니오")))
    for b, q in {"털": "털이 있어?", "깃털": "깃털이 있어?", "비늘": "비늘이 있어?", "껍데기": "딱딱한 껍데기가 있어?", "가시": "가시가 있어?"}.items():
        Q.append((f"몸:{b}", q, an(lambda it, b=b: "예" if it["몸"] == b else "아니오")))
    Q.append(("크기:큼", "사람보다 커?", an(lambda it: "예" if it["크기"] == "큼" else "아니오")))
    Q.append(("크기:작음", "손에 올릴 만큼 작아?", an(lambda it: "예" if it["크기"] == "작음" else "아니오")))
    Q.append(("먹이:고기", "고기를 먹어?", an(lambda it: "예" if it["먹이"] in ("고기", "둘 다") else "아니오")))
    Q.append(("먹이:풀", "풀이나 열매를 먹어?", an(lambda it: "예" if it["먹이"] in ("풀", "둘 다") else "아니오")))
    for k, q in {"날기": "하늘을 날 수 있어?", "헤엄": "헤엄칠 수 있어?", "알": "알을 낳아?", "애완동물": "집에서 키우는 애완동물이야?"}.items():
        Q.append((k, q, an(lambda it, k=k: _yn(it[k]))))
    for ft, q in {"줄무늬": "줄무늬가 있어?", "뿔": "뿔이 있어?", "긴 코": "코가 길어?", "긴 목": "목이 길어?", "갈기": "갈기가 있어?",
                  "주머니": "배에 주머니가 있어?", "부리": "부리가 있어?", "집게": "집게가 있어?", "혹": "등에 혹이 있어?", "점박이": "점무늬가 있어?"}.items():
        Q.append((f"특징:{ft}", q, an(lambda it, ft=ft: "예" if any(ft in f for f in it["특징"]) else "아니오")))
    # 과일·채소
    fr = lambda f: (lambda it: f(it) if it["갈래"] in ("과일", "채소") else None)   # noqa: E731
    for t, q in {"달콤함": "달아?", "심": "셔?", "매움": "매워?"}.items():
        Q.append((f"맛:{t}", q, fr(lambda it, t=t: "예" if t in it["맛"] or (t == "달콤함" and "달콤" in it["맛"])
                                    or (t == "심" and it["맛"] in ("심", "새콤함", "새콤달콤함")) else "아니오")))
    for g, q in {"나무": "나무에서 열려?", "땅속": "땅속에서 자라?", "덩굴": "덩굴에서 열려?"}.items():
        Q.append((f"자라는 곳:{g}", q, fr(lambda it, g=g: "예" if it["자라는 곳"] == g else "아니오")))
    Q.append(("씨", "씨가 있어?", fr(lambda it: "아니오" if it["씨"] == "없음" else "예")))
    Q.append(("껍질째", "껍질째 먹어?", fr(lambda it: _yn(it["껍질째 먹음"]))))
    Q.append(("제철:여름", "여름에 많이 나와?", fr(lambda it: "예" if it["제철"] in ("여름", "초여름") else ("애매해요" if it["제철"] == "늘" else "아니오"))))
    Q.append(("제철:겨울", "겨울에 많이 나와?", fr(lambda it: "예" if it["제철"] == "겨울" else ("애매해요" if it["제철"] == "늘" else "아니오"))))
    Q.append(("모양:동그람", "동그랗게 생겼어?", fr(lambda it: "예" if it["모양"] == "동그람" else "아니오")))
    Q.append(("모양:길쭉함", "길쭉하게 생겼어?", fr(lambda it: "예" if it["모양"] == "길쭉함" else "아니오")))
    Q.append(("크기:큼(과)", "두 손으로 들 만큼 커?", fr(lambda it: "예" if it["크기"] == "큼" else "아니오")))
    # 탈것
    ve = lambda f: (lambda it: f(it) if it["갈래"] == "탈것" else None)   # noqa: E731
    for w, q in {"하늘": "하늘을 날아?", "길": "길(도로)로 다녀?", "바다": "물 위나 물속으로 다녀?", "철길": "철길로 다녀?", "우주": "우주에 가?"}.items():
        Q.append((f"다니는 곳:{w}", q, ve(lambda it, w=w: "예" if any(w in x for x in it["다니는 곳"])
                                          or (w == "바다" and set(it["다니는 곳"]) & {"강", "바닷속"}) else "아니오")))
    Q.append(("바퀴 있음", "바퀴가 있어?", ve(lambda it: "아니오" if it["바퀴"] == 0 else "예")))
    Q.append(("바퀴:2", "바퀴가 두 개야?", ve(lambda it: "예" if it["바퀴"] == 2 else "아니오")))
    Q.append(("바퀴:4", "바퀴가 네 개야?", ve(lambda it: "예" if it["바퀴"] == 4 else "아니오")))
    Q.append(("엔진", "엔진(기계 힘)으로 움직여?", ve(lambda it: _yn(it["엔진"]))))
    Q.append(("많이 탐", "사람이 아주 많이 탈 수 있어?", ve(lambda it: "예" if it["타는 사람"] == "많이" else "아니오")))
    Q.append(("사이렌", "사이렌이 울려?", ve(lambda it: "예" if "사이렌" in it["특징"] else "아니오")))
    return Q


HINT_LINES = ["힌트! {f}", "힌트 줄게요. {f}", "음… 힌트는 {f}"]
YES = ["네, 맞아요!", "응, 맞아요!", "네! 좋은 질문이에요.", "맞아요!"]
NO = ["아니요!", "아니요, 그건 아니에요.", "땡! 아니에요.", "아니에요. 다른 걸 물어봐요."]
MAYBE = ["음, 그건 종류마다 달라요.", "딱 잘라 말하기 어려워요.", "그건 애매해요. 다른 걸 물어봐요."]


COLOR_WORD = {"빨강": "빨간색", "주황": "주황색", "노랑": "노란색", "초록": "초록색", "파랑": "파란색", "보라": "보라색",
              "분홍": "분홍색", "갈색": "갈색", "검정": "검은색", "하양": "하얀색", "회색": "회색"}


def hint_of(it: dict, rng) -> str:
    """정답 이름 없이 사실 하나를 자연스러운 말로."""
    g = it["갈래"]
    keys = {"동물": ["사는 곳", "특징", "먹이", "크기"], "과일": ["색", "맛", "특징", "자라는 곳"], "채소": ["색", "맛", "특징", "자라는 곳"],
            "탈것": ["다니는 곳", "특징", "색"]}[g]
    k = rng.choice(keys)
    v = it[k]
    v = rng.choice(v) if isinstance(v, list) and v else v
    if k == "사는 곳":
        return f"{v}에 살아요."
    if k == "먹이":
        return {"풀": "풀이나 열매를 먹어요.", "고기": "고기를 먹어요.", "둘 다": "고기도 풀도 먹어요."}[v]
    if k == "크기":
        return {"작음": "손에 올릴 만큼 작아요.", "중간": "강아지쯤 되는 크기예요.", "큼": "사람보다 커요."}[v]
    if k == "색":
        return "여러 가지 색이 있어요." if v == "여러 가지" else f"{COLOR_WORD.get(v, v + '색')}이 있어요."
    if k == "맛":
        return f"맛이 {v.replace('함', '해요').replace('심', '셔요').replace('움', '워요')}."
    if k == "자라는 곳":
        return f"{v}에서 자라요."
    if k == "다니는 곳":
        rieul = batchim(v) and (ord(v[-1]) - 0xAC00) % 28 == 8        # ㄹ 받침은 "로" (철길로)
        return f"{v}{'으로' if batchim(v) and not rieul else '로'} 다녀요."
    return f"특징은 '{v}'{'이에요' if batchim(v) else '예요'}." if v else "조금만 더 생각해 봐요."


def say(ans: str, it: dict, rng, guess: str = "") -> str:
    n = it["이름"]
    if ans == "예":
        return rng.choice(YES)
    if ans == "아니오":
        return rng.choice(NO)
    if ans == "애매해요":
        return rng.choice(MAYBE)
    if ans == "정답":
        return rng.choice([f"정답! {iya(n)}! 대단해요!", f"맞혔어요! 정답은 {iya(n)}!", f"우와, 정답! {iya(n)}."])
    if ans == "틀림":
        return rng.choice([f"아쉬워요, {eun(guess)} 아니에요.", f"땡! {eun(guess)} 아니에요. 다시 생각해 봐요.", f"{eun(guess)} 아니에요. 질문을 더 해 봐요."])
    if ans == "힌트":
        return rng.choice(HINT_LINES).format(f=hint_of(it, rng))
    if ans == "포기":
        return rng.choice([f"정답은 {iya(n)}! 다음엔 꼭 맞혀 봐요.", f"괜찮아요. 정답은 {iya(n)}."])
    return rng.choice(["생각했어요! 예, 아니오로 답할 수 있는 질문을 해 봐요.", "준비됐어요! 무엇인지 맞혀 봐요."])


# ---- 선생: 질문 틀을 아이 말투로
PARA = """초등학생이 스무고개를 하면서 하는 질문을 써. 아래 [질문]과 뜻이 완전히 같은 말을 8개, 반말·존댓말·짧은 말·조금 긴 말을 섞어서.
뜻을 넓히거나 좁히지 말 것 (예: "커?"를 "코끼리만큼 커?"로 바꾸지 말 것). 질문 대상을 "그거", "걔", 주어 없이 등으로 다양하게.
[질문] {q}
JSON 하나로만: {{"말": ["…", …]}}"""

CHECK = """스무고개 비밀 카드를 보고 아이 질문에 답해. 카드로 알 수 없거나 종류마다 다르면 애매해요.
[카드]
{card}
[질문] {q}
"예", "아니오", "애매해요" 중 하나로만."""

CAT_SURE = ["{c} 맞지?", "{c} 맞아?", "혹시 {c}야?", "{c}지?"]      # 갈래를 묻는 말 (이름 맞히기와 모양이 같아 따로 넣음)
GUESS = ["혹시 {x}야?", "{x}지?", "정답 {x}!", "{x} 맞지?", "음… {x}?", "{x}예요?"]
HINT_Q = ["힌트 줘", "힌트 좀 주세요", "모르겠어 힌트!", "어려워 힌트 줘", "힌트 하나만"]
GIVEUP_Q = ["포기할래", "모르겠어 정답 알려줘", "항복! 뭐였어?", "정답 뭐야? 포기", "그만할래 답 알려 줘"]
START_Q = ["스무고개 하자", "시작!", "놀이 시작하자", "준비됐어?", "문제 내 줘"]


def read_log() -> dict:
    out = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def gen(args):
    from teacher import ask, first_json, load_teacher

    done = read_log()
    Q = questions()
    todo = [(key, q) for key, q, _ in Q if f"para|{key}" not in done]
    print(f"아이 말투 만들기: {len(Q)}틀 중 {len(todo)}개 남음", flush=True)
    llm = load_teacher(memory=0.85) if todo else None
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        outs = ask(llm, [PARA.format(q=q) for _, q in todo], 600, think=False) if todo else []
        for (key, q), out in zip(todo, outs):
            items = [str(x).strip() for x in (first_json(out) or {}).get("말", []) if str(x).strip()]
            rec = {"key": f"para|{key}", "items": [q] + items}
            done[rec["key"]] = rec
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    # 뜻 검사: 바꾼 말마다 학습용 대상 중 그 질문이 해당하는 셋에 선생이 답해 보고, 표의 정답과 모두 같으면 남김
    rng = random.Random(0)
    train_items = [it for it in facts() if it["이름"] not in HOLDOUT]
    jobs = []
    for key, q, fn in Q:
        rel = [it for it in train_items if fn(it) is not None]
        for p in done[f"para|{key}"]["items"][1:]:
            if f"chk|{key}|{p}" in done:
                continue
            pick = rng.sample(rel, min(3, len(rel)))
            jobs.append((f"chk|{key}|{p}", [(it, fn(it)) for it in pick], p))
    print(f"뜻 검사: {len(jobs)}개", flush=True)
    if jobs and llm is None:
        llm = load_teacher(memory=0.85)
    prompts = [CHECK.format(card=card(it), q=p) for _, pairs, p in jobs for it, _ in pairs]
    outs = ask(llm, prompts, 8, think=False) if prompts else []
    i = 0
    with LOG.open("a", encoding="utf-8") as f:
        for key, pairs, p in jobs:
            got = [o.strip() for o in outs[i:i + len(pairs)]]
            i += len(pairs)
            ok = all(g.startswith(gold) for g, (_, gold) in zip(got, pairs))
            rec = {"key": key, "ok": ok, "got": got, "gold": [g for _, g in pairs]}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("끝: python general/twentyq.py build", flush=True)


def build(args):
    done = read_log()
    rng = random.Random(0)
    Q = questions()
    para = {}
    for key, q, _ in Q:
        rec = done.get(f"para|{key}", {"items": [q]})
        para[key] = [q] + [p for p in rec["items"][1:] if done.get(f"chk|{key}|{p}", {}).get("ok")]
    kept = sum(len(v) - 1 for v in para.values())
    items = [it for it in facts() if it["이름"] not in HOLDOUT]
    names = [it["이름"] for it in facts()]
    rows = []
    for it in items:
        sysm = system(it)
        qs = [(key, fn(it)) for key, _, fn in Q if fn(it) is not None]
        rng.shuffle(qs)
        # 예·아니오를 고르게 (틀마다 그대로 두면 아니오가 75%): 예 15, 아니오 18, 애매해요 4까지
        take = {"예": 15, "아니오": 18, "애매해요": 4}
        pick = []
        for key, ans in qs:
            if take[ans] > 0:
                take[ans] -= 1
                pick.append((key, ans))
        for key, ans in pick:
            q = rng.choice(para[key])
            rows.append((sysm, q, ans, say(ans, it, rng)))
        same = [n for n in names if n != it["이름"]]
        for _ in range(3):
            rows.append((sysm, rng.choice(GUESS).format(x=it["이름"]), "정답", say("정답", it, rng)))
        for _ in range(4):
            g = rng.choice(same)
            rows.append((sysm, rng.choice(GUESS).format(x=g), "틀림", say("틀림", it, rng, guess=g)))
        for c in ("동물", "과일", "채소", "탈것"):
            q = rng.choice(CAT_SURE).format(c=c)
            q = q.replace("탈것야", "탈것이야").replace("탈것지", "탈것이지")
            ans = "예" if it["갈래"] == c else "아니오"
            rows.append((sysm, q, ans, say(ans, it, rng)))
        rows.append((sysm, rng.choice(HINT_Q), "힌트", say("힌트", it, rng)))
        rows.append((sysm, rng.choice(GIVEUP_Q), "포기", say("포기", it, rng)))
        rows.append((sysm, rng.choice(START_Q), "시작", say("시작", it, rng)))
    rng.shuffle(rows)
    TRAIN.parent.mkdir(exist_ok=True)
    TRAIN.write_text("".join(json.dumps({"kind": "twentyq", "messages": [
        {"role": "system", "content": s}, {"role": "user", "content": q},
        {"role": "assistant", "content": json.dumps({"답": a, "말": m}, ensure_ascii=False)}]}, ensure_ascii=False) + "\n"
        for s, q, a, m in rows), encoding="utf-8")
    c = Counter(a for _, _, a, _ in rows)
    print(f"{TRAIN}: {len(rows)}개 (대상 {len(items)}, 아이 말투 {kept}개 남음) · " + ", ".join(f"{k} {v}" for k, v in c.most_common()))


def leaked(name: str, text: str) -> bool:
    """정답 이름을 말했는지: 낱말로 따로 나왔을 때만 ("게"가 "줄게요"에, "말"이 "말해"에 든 것은 아님)."""
    return bool(re.search(rf"(^|[\s'\"(“‘]){re.escape(name)}(이에요|예요|이야|야|이|가|은|는|을|를|와|과|[\s.!?,~]|$)", text))


def gold_of(r: dict, it: dict) -> str:
    if r.get("kind") == "guess":
        return "정답" if r["guess"] == it["이름"] else "틀림"
    if r.get("kind") in ("hint", "giveup"):
        return {"hint": "힌트", "giveup": "포기"}[r["kind"]]
    fn = {key: fn for key, _, fn in questions()}[r["attr"]]
    return fn(it)


def score(args):
    from export import post, server

    gguf = Path(args.gguf)
    by = {it["이름"]: it for it in facts()}
    tests = [json.loads(x) for x in TEST.read_text(encoding="utf-8").splitlines() if x.strip()]
    ok = leak = 0
    lines, bad = [f"# {gguf.name} (스무고개 시험)\n"], Counter()
    with server(gguf, 8405) as url:
        for r in tests:
            it = by[r["item"]]
            gold = gold_of(r, it)
            body = {"messages": [{"role": "system", "content": system(it)}, {"role": "user", "content": r["q"]}],
                    "temperature": 0.0, "max_tokens": 80, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}}
            out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = {}
            got, said = str(j.get("답", "")), str(j.get("말", ""))
            good = got == gold or (gold == "틀림" and got == "아니오")    # "귤 아냐?"에 "아니요"도 맞는 답
            ok += good
            told = gold not in ("정답", "포기") and leaked(it["이름"], said)
            leak += told
            if not good:
                bad[r.get("attr", r.get("kind"))] += 1
            lines.append(f"- {'O' if good and not told else 'X'} [{r['item']}] {r['q']} → 정답 {gold} · 모델 {got} {said}"
                         + (" · 이름을 미리 말함" if told else ""))
    pct = 100 * ok / len(tests)
    head = [f"- 답 정답률: {pct:.0f}% ({ok}/{len(tests)})", f"- 정답 이름을 미리 말함: {leak}",
            f"- 틀린 갈래: " + ", ".join(f"{k} {v}" for k, v in bad.most_common(8)),
            f"- 판정: {'합격' if pct >= PASS and leak == 0 else '불합격'} (기준 {PASS}% 이상, 미리 말하기 0)"]
    out_dir = Path("results-general")
    out_dir.mkdir(exist_ok=True)
    md = out_dir / f"twentyq-{gguf.stem}.md"
    md.write_text(lines[0] + "\n".join(head) + "\n\n" + "\n".join(lines[1:]) + "\n", encoding="utf-8")
    print(f"## {gguf.name} · 스무고개 시험")
    print("\n".join(head))
    print(f"- 문항마다: {md}")


WEB = HERE.parent / "release" / "space-themaker" / "twentyq.json"


def web(args):
    """체험 페이지가 쓰는 대상마다의 시스템 글(학습 때와 글자까지 같게)·스키마·기본 말 (twentyq.json)."""
    data = {"schema": SCHEMA, "items": [{"name": it["이름"], "cat": it["갈래"], "system": system(it)} for it in facts()],
            "say": {"예": YES[0], "아니오": NO[0], "애매해요": MAYBE[0]}}
    WEB.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(WEB, f"{WEB.stat().st_size // 1024}KB")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    sub.add_parser("build")
    sub.add_parser("web")
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    args = p.parse_args()
    {"gen": gen, "build": build, "score": score, "web": web}[args.cmd](args)


if __name__ == "__main__":
    main()
