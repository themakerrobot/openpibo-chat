"""themaker 영어 말하기 친구 (체험 페이지용, 로봇과 무관): 아이가 영어로 말하면 친구처럼 짧게 대답하고, 틀린 표현이 있으면
고친 문장을 따로 줌. 모델 출력 {"fix": 고친 문장 또는 "", "reply": 짧고 쉬운 영어 대답}.

데이터 (저작권 없는 것만):
- 대화: 선생(Qwen3-32B, 학습 PC)이 주제·수준별로 아이와 친구의 바른 영어 대화를 씀 (기록 data/eng-friend-log.jsonl, PC에만)
- 틀린 문장: 아이 말에 아이들이 자주 하는 실수를 기계로 넣음 (이 파일의 규칙). 원래 문장이 정답이라 fix가 저절로 맞음
- 시험 general/eng-friend-test.jsonl: 이 세션에서 직접 쓴 아이 문장 (틀린 것 + 바른 것)

    python general/eng_friend.py gen      # 선생: 주제·수준별 대화
    python general/eng_friend.py build    # → data/eng-friend.jsonl (실수 넣기, 앞 대화 2번까지)
    python general/eng_friend.py score --gguf out/x.gguf
    python general/eng_friend.py web      # 체험 페이지용 release/space-themaker/english.json
합격 (미리 정함): 틀린 문장 고침 정답 80% 이상, 바른 문장을 잘못 고침 10% 이하, 대답이 짧은 영어(25낱말 이하, 한글 없음) 95% 이상
결과 (2026-12-16): 원본 4B 73%·0%·100% / 1차 데이터 2B 71% 불합격, 4B 86%·0%·100% 합격 / 보강 데이터(실수 종류별) 2B 84%
  (규칙 66/70, 그 밖 18/30)·0%·100% 합격 → web/에는 2B만 (web/themaker-english-2b.gguf), 4B는 내림
  체험에서 "hi me name is pibo"를 못 고침 → 대명사 꼴 규칙(me name, Me like, Him plays, with I, you name)과 그 모양의
  선생 문장 추가, 시험에 "대명사" 10문항 추가 (직접 씀). 3차 합격 기준: 위 기준 + 대명사 7/10 이상
  3차 결과 (2026-12-17, 시험 110+20): 원본 4B 71%·대명사 5/10 / 2B 85% (규칙 67/70, 그 밖 17/30, 대명사 10/10)·0%·100% 합격 → web/ 2B 바꿈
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

LOG = Path("data/eng-friend-log.jsonl")
TRAIN = Path("data/eng-friend.jsonl")
TEST = HERE / "eng-friend-test.jsonl"
LEVELS = {"easy": "very easy words, 3-8 word sentences (early elementary)",
          "normal": "easy words, 5-12 word sentences (upper elementary / middle school)"}
TOPICS = ["my day today", "school", "food I like", "my pet", "my family", "hobbies", "sports", "the weather", "the weekend",
          "summer vacation", "games", "animals", "my birthday", "my friends", "music", "movies and cartoons", "books",
          "toys", "the seasons", "a trip", "feelings", "my dream job", "cooking with mom or dad", "the park", "shopping"]
ROUNDS = 8
PASS = {"fix": 80, "false_fix": 10, "reply": 95}


def system(level: str) -> str:
    return ("You are TheMaker, a friendly English-speaking buddy for Korean kids. Reply in short, easy English "
            f"({LEVELS[level]}), 1-2 sentences, and usually ask a simple question back. If the kid's last message has "
            "English mistakes, put the whole corrected message in fix; otherwise fix is \"\". "
            'Answer only JSON: {"fix": "...", "reply": "..."}')


# ---- 아이들이 자주 하는 실수 넣기 (원문이 정답). 한 문장에 하나만, 틀린 게 분명한 것만
PAST_CUE = re.compile(r"\b(yesterday|last (night|week|weekend|year|month|summer|winter|sunday|saturday)|ago|this morning)\b", re.I)
IRREG = {"went": ["go", "goed"], "ate": ["eat", "eated"], "saw": ["see", "seed"], "had": ["have", "haved"], "made": ["make", "maked"],
         "got": ["get", "getted"], "came": ["come", "comed"], "took": ["take", "taked"], "gave": ["give", "gived"], "ran": ["run", "runned"],
         "swam": ["swim", "swimmed"], "drank": ["drink", "drinked"], "bought": ["buy", "buyed"], "found": ["find", "finded"],
         "won": ["win", "winned"], "sang": ["sing", "singed"], "drew": ["draw", "drawed"], "rode": ["ride", "rided"],
         "met": ["meet", "meeted"], "caught": ["catch", "catched"], "slept": ["sleep", "sleeped"], "felt": ["feel", "feeled"],
         "made": ["make", "maked"], "wrote": ["write", "writed"], "flew": ["fly", "flied"], "built": ["build", "builded"]}
THIRD = {"likes": "like", "plays": "play", "runs": "run", "eats": "eat", "goes": "go", "watches": "watch", "has": "have",
         "does": "do", "loves": "love", "wants": "want", "makes": "make", "sleeps": "sleep", "lives": "live", "works": "work",
         "reads": "read", "sings": "sing", "swims": "swim", "cooks": "cook", "draws": "draw", "jumps": "jump"}
SUBJ3 = r"(He|She|It|My (?:mom|dad|brother|sister|friend|dog|cat|teacher|grandma|grandpa)|Mom|Dad)"
COUNT_NOUNS = ["dog", "cat", "cake", "book", "ball", "sandwich", "picture", "bike", "puppy", "kite", "game", "robot", "hamburger",
               "banana", "sticker", "doll", "letter", "movie", "song", "hat"]
NUM = r"(two|three|four|five|six|many|some|lots of)"


NOT_NOUN = {"lot", "little", "bit", "few", "couple", "while"}      # a lot, a little … 은 관사를 빼면 뜻이 바뀜
# 대명사 꼴 (한국 아이들이 자주: "me name", "Me like", "Him plays", "with I", "you name")
OWN_NOUN = (r"(name|mom|mother|dad|father|friend|friends|brother|sister|dog|cat|pet|teacher|favorite|family|house|room|school|"
            r"birthday|bike|toy|toys|bag|grandma|grandpa|class|hobby|hair|book|phone)")


def base_of_3rd(v: str) -> str | None:
    """3인칭 단수 동사 → 원형 (모르는 꼴이면 None)."""
    special = {"has": "have", "does": "do", "goes": "go", "is": None, "was": None}
    if v in special:
        return special[v]
    if v.endswith("ies") and len(v) > 4:
        return v[:-3] + "y"
    if re.search(r"(ch|sh|ss|x|z)es$", v):
        return v[:-2]
    if v.endswith("s") and not v.endswith(("ss", "us", "is")) and len(v) > 2:
        return v[:-1]
    return None


def corrupt(text: str, rng: random.Random, want: str | None = None):
    """(틀린 문장, 실수 종류) 또는 None (넣을 곳이 없음). want: 이 종류만."""
    cands = []
    for past, wrongs in IRREG.items():
        m = re.search(rf"\b{past}\b", text)
        if m:
            for w in wrongs:
                if w.endswith("ed") or PAST_CUE.search(text):    # goed는 늘 틀림, go는 과거를 뜻하는 말이 있을 때만
                    cands.append(("과거형", text[:m.start()] + w + text[m.end():]))
    m = re.search(r"\b(played|watched|visited|cooked|helped|walked|jumped|painted|cleaned|danced|talked|stayed|called|listened|"
                  r"studied|tried|baked|climbed|finished|learned|opened|wanted|liked|loved)\b", text)
    if m and PAST_CUE.search(text):              # 과거를 뜻하는 말이 있을 때만 (없으면 현재형도 맞는 말)
        w = m.group(1)
        base = {"liked": "like", "loved": "love", "baked": "bake", "danced": "dance"}.get(w)   # e로 끝나는 동사
        base = base or (w[:-3] + "y" if w.endswith("ied") else w[:-2])
        cands.append(("과거형", text[:m.start()] + base + text[m.end():]))
    m = re.search(rf"\b{SUBJ3}\s+(?:always |often |usually |never |really |sometimes )?([a-z]+s)\b", text)
    if m and base_of_3rd(m.group(2)):
        cands.append(("3인칭 s", text[:m.start(2)] + base_of_3rd(m.group(2)) + text[m.end(2):]))
    for a, b in ((r"\bI am\b", "I is"), (r"\bI'm\b", "I is"), (r"\bThey are\b", "They is"), (r"\bWe are\b", "We is"),
                 (r"\bHe is\b", "He are"), (r"\bShe is\b", "She are"), (r"\bIt is\b", "It are"), (r"\bYou are\b", "You is")):
        m = re.search(a, text)
        if m:
            cands.append(("be동사", text[:m.start()] + b + text[m.end():]))
    m = re.search(r"\b(have|has|want|wants|got|get|saw|see|made|make|bought|buy|ate|eat|need|is|was) (a|an) ([a-z]+)\b", text)
    if m and m.group(3) not in NOT_NOUN:                 # "I have a dog" → "I have dog" (a lot, a little 등은 빼고)
        cands.append(("관사 빠짐", text[:m.start(2)] + text[m.start(3):]))
    m = re.search(r"\ban ([aeiou][a-z]+)\b", text)
    if m:
        cands.append(("a/an", text[:m.start()] + "a " + m.group(1) + text[m.end():]))
    m = re.search(r"\b(two|three|four|five|six|seven|eight|nine|ten|many|some|lots of|a lot of) ([a-z]+s)\b", text)
    if m and not m.group(2).endswith(("ss", "us", "ies", "ves", "xes", "ches", "shes", "ses", "zes", "oes")):
        cands.append(("복수", text[:m.start(2)] + m.group(2)[:-1] + text[m.end(2):]))
    m = re.search(r"\b(I|We|They|You) (don't|do not)\b", text)
    if m and m.group(1) == "I":
        cands.append(("부정", text[:m.start(2)] + "doesn't" + text[m.end(2):]))
    m = re.search(rf"\b{SUBJ3} (doesn't|does not) ([a-z]+)\b", text)
    if m:
        cands.append(("부정", text[:m.start(2)] + "don't" + text[m.end(2):]))       # He doesn't like → He don't like (흔한 실수)
    m = re.search(rf"\b([Mm])y {OWN_NOUN}\b", text)                     # my name → me name
    if m:
        cands.append(("대명사", text[:m.start()] + m.group(1) + "e" + text[m.start() + 2:]))
    m = re.search(r"(^|[.!?] )I (like|love|want|have|play|go|can|need|live)\b", text)   # I like → Me like (문장 첫머리)
    if m:
        cands.append(("대명사", text[:m.start() + len(m.group(1))] + "Me" + text[m.start() + len(m.group(1)) + 1:]))
    m = re.search(r"(^|[.!?] )(He|She) (likes|loves|is|has|plays|goes|can|was|lives|wants)\b", text)   # He is → Him is
    if m:
        st = m.start(2)
        cands.append(("대명사", text[:st] + {"He": "Him", "She": "Her"}[m.group(2)] + text[m.end(2):]))
    m = re.search(r"\b(with|to|for|help|about) me\b", text)              # with me → with I
    if m:
        cands.append(("대명사", text[:m.end() - 2] + "I" + text[m.end():]))
    m = re.search(rf"\b([Yy])our {OWN_NOUN}\b", text)                   # your name → you name
    if m:
        cands.append(("대명사", text[:m.start() + 3] + text[m.start() + 4:]))
    cands = [(k, t) for k, t in cands if t != text and (want is None or k == want)]
    return rng.choice(cands) if cands else None


# ---- 선생
GEN = """Write {n} short English conversations between a Korean kid (level: {level_desc}) and TheMaker, a friendly English
buddy. Topic: {topic}. Each conversation has 5 turns. The kid writes simple, natural, CORRECT English (no mistakes) about their
own life, using past tense when talking about yesterday/last weekend, and he/she/my mom etc. sometimes. TheMaker replies warmly
in 1-2 short sentences with easy words (at most 20 words), usually asks one simple question back, and never uses emojis.
JSON only: {{"conversations": [[{{"kid": "...", "friend": "..."}}, ...], ...]}}"""


MISTAKES = """Write 20 short English sentences that a Korean kid ({level_desc}) might write about "{topic}", each with ONE typical
Korean-learner mistake (for example: word order "I very like", missing to "listen music", -ing/to "I like play", tense in questions
"Did you ate", bored/boring, "I have 10 years old", "There is many", subject repeated "My mom she", prepositions, articles, plurals),
the corrected sentence that changes as little as possible, and TheMaker's warm reply to it (1-2 short easy sentences, at most
20 words, usually a simple question back, no emojis).
JSON only: {{"pairs": [{{"wrong": "...", "right": "...", "reply": "..."}}, ...]}}"""

#: 실수 종류마다 그 모양이 들어간 바른 아이 문장 (1차는 선생 대화에 two dogs, an apple, I don't 같은 모양이 적어 복수 1개·a/an 0개였음)
TARGET = {"복수": "a number word (two, three, five, many, some, lots of) followed by a plural noun, e.g. 'I have three cats.'",
          "관사 빠짐": "'a' or 'an' before a singular noun after have/want/got/saw/made/ate/bought, e.g. 'I got a new bike.'",
          "a/an": "'an' before a word starting with a vowel, e.g. 'I ate an orange.', 'I saw an owl.'",
          "부정": "don't or doesn't, e.g. 'I don't like spiders.', 'My dad doesn't like cats.'",
          "3인칭 s": "he/she/it/my mom/my dad/my friend + a verb with -s, e.g. 'My brother plays the guitar.'",
          "be동사": "I am / you are / he is / she is / it is / we are / they are, e.g. 'We are in the same class.'",
          "과거형": "past tense with yesterday/last night/last weekend, e.g. 'Yesterday I went to the zoo.'",
          "대명사": "my/your + a noun (my name, my mom, your dog), or I/He/She at the start (I like, He plays, She is), or "
                    "me after with/to/for/about, e.g. 'My name is Jisu.', 'She is my sister.', 'Can you play with me?'"}
TARGET_GEN = """Write 25 different short, CORRECT English sentences a Korean kid ({level_desc}) might say about "{topic}". Every sentence
must contain {pattern}. For each, also write TheMaker's warm reply (1-2 short easy sentences, at most 20 words, usually a simple
question back, no emojis).
JSON only: {{"pairs": [{{"kid": "...", "friend": "..."}}, ...]}}"""

FIXIT = """Correct the English mistakes in this kid's sentence, changing as little as possible. If there is no mistake, repeat it.
Sentence: {s}
Answer with the corrected sentence only."""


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
    jobs = [(f"gen|{lv}|{tp}|{r}", lv, tp) for lv in LEVELS for tp in TOPICS for r in range(ROUNDS)
            if f"gen|{lv}|{tp}|{r}" not in done]
    mjobs = [(f"mis|{lv}|{tp}|{r}", lv, tp) for lv in LEVELS for tp in TOPICS for r in range(6) if f"mis|{lv}|{tp}|{r}" not in done]
    tjobs = [(f"tgt|{kind}|{lv}|{tp}", kind, lv, tp) for kind in TARGET for lv in LEVELS for tp in TOPICS[::3]
             if f"tgt|{kind}|{lv}|{tp}" not in done]
    print(f"대화 만들기: {len(jobs)}묶음, 다른 실수 만들기: {len(mjobs)}묶음 남음", flush=True)
    print(f"실수 종류별 문장: {len(tjobs)}묶음 남음", flush=True)
    llm = load_teacher(memory=0.85) if jobs or mjobs or tjobs else None
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(jobs), 64):
            part = jobs[i:i + 64]
            outs = ask(llm, [GEN.format(n=3, level_desc=LEVELS[lv], topic=tp) for _, lv, tp in part], 3000, think=False)
            for (key, lv, tp), out in zip(part, outs):
                convs = []
                for c in (first_json(out) or {}).get("conversations", []):
                    turns = [(str(t.get("kid", "")).strip(), str(t.get("friend", "")).strip()) for t in c if isinstance(t, dict)]
                    turns = [t for t in turns if t[0] and t[1]]
                    if len(turns) >= 3:
                        convs.append(turns)
                rec = {"key": key, "level": lv, "topic": tp, "convs": convs}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {min(i + 64, len(jobs))}/{len(jobs)}", flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(tjobs), 64):
            part = tjobs[i:i + 64]
            outs = ask(llm, [TARGET_GEN.format(level_desc=LEVELS[lv], topic=tp, pattern=TARGET[k]) for _, k, lv, tp in part], 3000, think=False)
            for (key, k, lv, tp), out in zip(part, outs):
                pairs = [(str(x.get("kid", "")).strip(), str(x.get("friend", "")).strip())
                         for x in (first_json(out) or {}).get("pairs", []) if isinstance(x, dict)]
                f.write(json.dumps({"key": key, "kind": k, "level": lv, "topic": tp, "pairs": [p for p in pairs if p[0] and p[1]]},
                                   ensure_ascii=False) + "\n")
    # 규칙에 없는 실수: 선생이 틀린 문장·고친 문장을 쓰고 → 선생이 틀린 문장만 보고 다시 고쳐 같으면 남김
    with LOG.open("a", encoding="utf-8") as f:
        if mjobs:
            outs = ask(llm, [MISTAKES.format(level_desc=LEVELS[lv], topic=tp) for _, lv, tp in mjobs], 2500, think=False)
            for (key, lv, tp), out in zip(mjobs, outs):
                pairs = [(str(x.get("wrong", "")).strip(), str(x.get("right", "")).strip(), str(x.get("reply", "")).strip())
                         for x in (first_json(out) or {}).get("pairs", []) if isinstance(x, dict)]
                rec = {"key": key, "level": lv, "topic": tp, "pairs": [p for p in pairs if p[0] and p[1] and p[0] != p[1] and reply_ok(p[2])]}
                done[key] = rec
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        todo = [(rec["key"], i, w, r) for rec in done.values() if rec["key"].startswith("mis|") for i, (w, r, _) in enumerate(rec["pairs"])
                if f"fix|{rec['key']}|{i}" not in done]
        if todo:
            llm = llm or load_teacher(memory=0.85)
            outs = ask(llm, [FIXIT.format(s=w) for _, _, w, _ in todo], 80, think=False)
            for (key, i, w, r), out in zip(todo, outs):
                f.write(json.dumps({"key": f"fix|{key}|{i}", "ok": norm(out.strip().strip('"')) == norm(r)}, ensure_ascii=False) + "\n")
        print(f"  다른 실수 검사 {len(todo)}개", flush=True)


def reply_ok(s: str) -> bool:
    return bool(s) and len(s.split()) <= 25 and not re.search(r"[가-힣]", s) and not re.search(r"[\U0001F300-\U0001FAFF]", s)


def build(args):
    done = read_log()
    rng = random.Random(0)
    test = set()
    for x in TEST.read_text(encoding="utf-8").splitlines():
        if x.strip():
            r = json.loads(x)
            test |= {norm(r["text"])} | {norm(f) for f in r["fix"]}
    rows, why, kinds = [], Counter(), Counter()
    for rec in done.values():
        for conv in rec.get("convs", []):
            hist = []
            for kid, friend in conv:
                if not reply_ok(friend) or len(kid.split()) > 18 or re.search(r"[가-힣]", kid):
                    why["너무 길거나 한글"] += 1
                    break
                if norm(kid) in test:
                    why["시험과 같은 말"] += 1
                    break
                bad = corrupt(kid, rng) if rng.random() < 0.65 else None
                said, fix = (bad[1], kid) if bad else (kid, "")
                if bad:
                    kinds[bad[0]] += 1
                msgs = [{"role": "system", "content": system(rec["level"])}] + hist[-4:] + [{"role": "user", "content": said}]
                ans = json.dumps({"fix": fix, "reply": friend}, ensure_ascii=False)
                rows.append({"kind": "eng-friend", "messages": msgs + [{"role": "assistant", "content": ans}]})
                hist += [{"role": "user", "content": said}, {"role": "assistant", "content": ans}]
    # 실수 종류별 문장: 그 종류로만 틀리게 (75%), 나머지는 바른 문장 그대로
    for rec in done.values():
        if not rec["key"].startswith("tgt|"):
            continue
        for kid, friend in rec["pairs"]:
            if not reply_ok(friend) or len(kid.split()) > 18 or re.search(r"[가-힣]", kid) or norm(kid) in test:
                continue
            bad = corrupt(kid, rng, want=rec["kind"]) if rng.random() < 0.75 else None
            said, fix = (bad[1], kid) if bad else (kid, "")
            if bad:
                kinds[bad[0]] += 1
            ans = json.dumps({"fix": fix, "reply": friend}, ensure_ascii=False)
            rows.append({"kind": "eng-friend", "messages": [{"role": "system", "content": system(rec["level"])},
                                                           {"role": "user", "content": said}, {"role": "assistant", "content": ans}]})
    # 규칙에 없는 실수 (선생이 두 번 같게 고친 것만), 한 차례짜리
    extra = 0
    for rec in done.values():
        if not rec["key"].startswith("mis|"):
            continue
        for i, (w, r, rp) in enumerate(rec["pairs"]):
            if not done.get(f"fix|{rec['key']}|{i}", {}).get("ok") or norm(w) in test or norm(r) in test:
                continue
            ans = json.dumps({"fix": r, "reply": rp}, ensure_ascii=False)
            rows.append({"kind": "eng-friend-fix", "messages": [{"role": "system", "content": system(rec["level"])},
                                                               {"role": "user", "content": w}, {"role": "assistant", "content": ans}]})
            extra += 1
    kinds["그 밖(선생)"] = extra
    rng.shuffle(rows)
    TRAIN.parent.mkdir(exist_ok=True)
    TRAIN.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    nfix = sum(1 for r in rows if json.loads(r["messages"][-1]["content"])["fix"])
    print(f"{TRAIN}: {len(rows)}개 (고침 있음 {nfix}) · 실수 종류 " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()))
    print("뺀 대화: " + (", ".join(f"{k} {v}" for k, v in why.items()) or "없음"))


def norm(s: str) -> str:
    return re.sub(r"[\s.!?,]+$", "", re.sub(r"\s+", " ", (s or "").strip())).lower()


def score(args):
    from export import post, server

    gguf = Path(args.gguf)
    tests = [json.loads(x) for x in TEST.read_text(encoding="utf-8").splitlines() if x.strip()]
    schema = SCHEMA
    n_err = n_ok = fix_ok = false_fix = rep_ok = 0
    by_type = Counter()
    by_type_n = Counter()
    lines = [f"# {gguf.name} (영어 친구 시험)\n"]
    with server(gguf, 8406) as url:
        for r in tests:
            body = {"messages": [{"role": "system", "content": system(r.get("level", "easy"))}, {"role": "user", "content": r["text"]}],
                    "temperature": 0.0, "max_tokens": 120, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"schema": schema}}}
            out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = {}
            fix, reply = str(j.get("fix", "")), str(j.get("reply", ""))
            good_reply = reply_ok(reply)
            rep_ok += good_reply
            if r["fix"]:
                n_err += 1
                good = norm(fix) in {norm(x) for x in r["fix"]}
                fix_ok += good
                by_type[r.get("type", "")] += good
                by_type_n[r.get("type", "")] += 1
            else:
                n_ok += 1
                good = not fix.strip() or norm(fix) == norm(r["text"])
                false_fix += not good
            lines.append(f"- {'O' if good and good_reply else 'X'} {r['text']}\n  - 정답 고침: {r['fix'] or '(없음)'}\n"
                         f"  - 모델: fix={fix!r} reply={reply!r}")
    pf, pff, pr = 100 * fix_ok / n_err, 100 * false_fix / n_ok, 100 * rep_ok / len(tests)
    passed = pf >= PASS["fix"] and pff <= PASS["false_fix"] and pr >= PASS["reply"]
    if by_type_n["대명사"]:                     # 3차부터: 대명사 꼴(me name, Me like …) 70% 이상도
        passed = passed and by_type["대명사"] >= 0.7 * by_type_n["대명사"]
    head = [f"- 틀린 문장 고침 정답: {pf:.0f}% ({fix_ok}/{n_err})"
            + "".join(f" · {t} {by_type[t]}/{by_type_n[t]}" for t in by_type_n),
            f"- 바른 문장을 잘못 고침: {pff:.0f}% ({false_fix}/{n_ok})",
            f"- 대답이 짧은 영어: {pr:.0f}% ({rep_ok}/{len(tests)})",
            f"- 판정: {'합격' if passed else '불합격'} (기준 고침 {PASS['fix']}% 이상, 잘못 고침 {PASS['false_fix']}% 이하, 대답 {PASS['reply']}% 이상"
            + (", 대명사 70% 이상)" if by_type_n["대명사"] else ")")]
    out_dir = Path("results-general")
    out_dir.mkdir(exist_ok=True)
    md = out_dir / f"eng-friend-{gguf.stem}.md"
    md.write_text(lines[0] + "\n".join(head) + "\n\n" + "\n".join(lines[1:]) + "\n", encoding="utf-8")
    print(f"## {gguf.name} · 영어 친구 시험")
    print("\n".join(head))
    print(f"- 문항마다: {md}")


SCHEMA = {"type": "object", "properties": {"fix": {"type": "string"}, "reply": {"type": "string"}}, "required": ["fix", "reply"]}
WEB = HERE.parent / "release" / "space-themaker" / "english.json"


def web(args):
    """체험 페이지가 쓰는 수준별 시스템 글(학습 때와 글자까지 같게)·스키마 (english.json)."""
    data = {"schema": SCHEMA, "system": {lv: system(lv) for lv in LEVELS}, "history": 4}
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
