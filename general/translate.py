"""themaker 번역 도우미 (체험 페이지용, 로봇과 무관): "사과 영어로 뭐야?" → 영어, "apple 뜻이 뭐야?" → 한국어. 한 모델로 양방향.
모델 출력 {"번역": 번역 (뜻이 여럿이면 " / "로), "설명": 아주 짧은 한국어 한 줄}.

데이터 (저작권 없는 것만):
- 낱말표 general/translate-words.txt: 직접 씀 (흔한 낱말, 뜻이 여럿인 낱말)
- 낱말·문장: 선생(Qwen3-32B, 학습 PC)이 갈래·주제별로 씀 → 낱말은 선생이 양쪽 방향으로 따로 번역해 같은 말이 나온 것만,
  문장과 설명은 선생이 다시 검사해 맞다고 한 것만. 기록 data/translate-log.jsonl (PC에만)
- 시험 general/translate-test.jsonl: 직접 씀 150문항. 시험에 나오는 낱말·문장은 학습에서 뺌

    python general/translate.py gen      # 선생
    python general/translate.py build    # → data/translate.jsonl
    python general/translate.py score --gguf out/x.gguf
합격 (미리 정함): 방향마다 낱말 90%·문장 80% 이상, 여러 뜻 8/10 이상, 설명 모양(한국어 한 줄, 40자 이하) 95% 이상,
  낱말 설명 내용(뜻과 이어지는 낱말이 있는지) 85% 이상

결과 (2026-12-22): 불합격, 접음 (HF·체험 페이지에 올리지 않음)
  낱말 한→영·영→한 / 문장 한→영·영→한 / 여러 뜻: 0.8B 45%·20% / 87%·63% / 1/10, 2B 48%·38% / 80%·73% / 0/10
  까닭: ① 원본이 낱말을 모름 (어휘를 안 줄인 원본에 영→한 앞 26개: 2B 19개, 4B 13개 틀림) ② 시험 낱말을 학습에서 뺌
  ③ prune_vocab.py(--ascii-merges 20000)로 시험 영어 낱말 80개 중 39개가 잘게 나뉨 (80000이면 6개)
  다시 한다면: 낱말은 사전에서 찾고, 문장만 모델이 (문장 속 낱말 뜻을 사전에서 붙여 줌)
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

WORDS = HERE / "translate-words.txt"
TEST = HERE / "translate-test.jsonl"
LOG = Path("data/translate-log.jsonl")
TRAIN = Path("data/translate.jsonl")
EXP_MAX = 40
PASS = {"낱말": 90, "문장": 80, "여러 뜻": 80, "모양": 95, "설명": 85}
SCHEMA = {"type": "object", "properties": {"번역": {"type": "string", "maxLength": 160}, "설명": {"type": "string", "maxLength": EXP_MAX}},
          "required": ["번역", "설명"]}
SYSTEM = ("너는 아이에게 낱말과 문장을 번역해 주는 더메이커야. 한국어를 물으면 쉬운 영어로, 영어를 물으면 쉬운 한국어로 번역해. "
          "뜻이 여럿이면 \" / \"로 나눠 써. 설명은 한국어로 아주 짧게 한 줄만. "
          'JSON으로만 답해: {"번역": "...", "설명": "..."}')

ASK = {"ko-en": ["{x} 영어로 뭐야?", "{x} 영어로 뭐예요?", "{x} 영어로 알려줘", "{x} 영어로 말해줘", "{x} 영어로?", "영어로 {x}", "{x}",
                 "{x}{eun} 영어로 뭐야?", "{x}{eul} 영어로 하면?", "\"{x}\" 영어로 어떻게 말해?", "{x} 영어로 어떻게 해요?"],
       "en-ko": ["{x} 뜻이 뭐야?", "{x} 무슨 뜻이야?", "{x} 한국어로 뭐야?", "{x} 한국말로 알려줘", "{x}", "{x} 뜻", "\"{x}\" 무슨 말이야?",
                 "{x} 이거 뭐야?", "{x} 해석해 줘", "{x} 우리말로 뭐예요?"]}

CATS = ["집 안 물건", "부엌 물건", "학용품", "교실과 학교", "과목과 공부", "운동과 놀이", "놀이터와 장난감", "포유동물", "새와 곤충", "바다 동물",
        "과일", "채소", "음식과 요리", "간식과 음료", "옷과 신발", "몸과 얼굴", "아플 때와 병원", "가족과 친척", "직업", "동네의 장소", "탈것과 교통",
        "날씨", "계절과 자연", "꽃과 나무", "우주와 과학", "색과 모양", "숫자와 단위", "요일과 달과 때", "방향과 위치", "기분을 나타내는 말",
        "성격을 나타내는 말", "크기·무게·빠르기를 나타내는 말", "맛과 냄새를 나타내는 말", "몸으로 하는 동작", "집에서 하는 일", "공부할 때 하는 동작",
        "말하기와 듣기", "생각과 마음의 움직임", "컴퓨터와 로봇", "음악과 악기", "미술과 만들기", "여행", "명절과 생일", "동화에 나오는 말", "인사와 부탁하는 말",
        "재료와 물질", "안전과 규칙", "나라와 도시"]
TOPICS = ["오늘 하루", "학교", "숙제와 시험", "점심시간", "친구와 놀기", "친구와 다툼", "가족", "동생", "할머니 할아버지", "반려동물", "좋아하는 음식", "요리",
          "주말", "방학", "여행", "생일", "운동", "게임", "책", "영화와 만화", "음악", "그림 그리기", "날씨", "아플 때", "병원", "가게에서 물건 사기", "길 묻기",
          "식당에서 주문", "버스와 지하철", "기분", "고맙다고 하기", "사과하기", "부탁하기", "약속 정하기", "장래 희망", "동물원", "바다와 산", "로봇과 과학",
          "잠과 꿈", "처음 만난 사람과 인사"]
FORMS = ["짧은 반말", "존댓말", "묻는 말", "부탁하거나 권하는 말", "지난 일을 말하는 문장", "앞으로 할 일이나 바라는 것", "까닭을 붙인 문장(-아서, -니까)",
         "할 수 있다·없다, 해야 한다"]

GEN_W = """초등학생이 영어로 궁금해할 만한 [{cat}] 낱말을 40개 써. {hint}
낱말마다 ko: 한국어 낱말(움직임·상태는 "먹다", "예쁘다"처럼 기본형), en: 가장 흔히 쓰는 쉬운 영어 낱말 하나,
exp: 그 뜻을 아이에게 알려 주는 아주 짧은 한국어 한 줄 (해요체, 25자 이하, 예: "연필 글씨를 지우는 물건이에요.").
서로 다른 낱말로. 나쁜 말·무서운 말·상표 이름은 쓰지 말 것.
JSON 하나로만: {{"words": [{{"ko": "...", "en": "...", "exp": "..."}}, ...]}}"""
KE = """한국어 낱말 "{x}"의 영어 번역으로 맞는 말을 흔한 것부터 5개까지. JSON 하나로만: {{"a": ["...", ...]}}"""
EK = """영어 낱말 "{x}"의 한국어 번역으로 맞는 말을 흔한 것부터 6개까지 (움직임·상태는 "먹다", "예쁘다"처럼 기본형). JSON 하나로만: {{"a": ["...", ...]}}"""
DESC = """"{ko}"({en})의 뜻을 초등학생에게 알려 주는 아주 짧은 한국어 한 줄 (해요체, 25자 이하, 예: "연필 글씨를 지우는 물건이에요.").
JSON 하나로만: {{"exp": "..."}}"""
GEN_S = """초등학생이 [{topic}]에 대해 일상에서 할 만한 서로 다른 한국어 문장 25개와 그 영어 번역을 써. 모양: {form}.
ko: 자연스러운 아이 말 (4~12어절), en: 뜻이 똑같고 자연스러운 쉬운 영어 (빠뜨리거나 덧붙이지 말 것),
exp: 영어 문장에서 배울 만한 낱말이나 표현 하나를 골라 알려 주는 아주 짧은 한국어 한 줄 (해요체, 30자 이하, 예: "borrow는 빌리다예요.").
나쁜 말은 쓰지 말 것. JSON 하나로만: {{"pairs": [{{"ko": "...", "en": "...", "exp": "..."}}, ...]}}"""
CHECK = """번역 선생님이 되어 꼼꼼히 봐.
한국어: {ko}
영어: {en}
설명: {exp}
trans: 두 말의 뜻(때, 누가, 부정, 묻는 말인지까지)이 똑같고 영어 문법이 맞고 자연스러우면 true, 아니면 false.
exp: 설명이 사실이고 한국어가 자연스러우면 true, 아니면 false.
JSON 하나로만: {{"trans": true 또는 false, "exp": true 또는 false}}"""


# ---- 공통
def batchim(w: str) -> bool:
    c = w.strip()[-1:] or "가"
    return "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0


def norm(s: str) -> str:
    s = (s or "").lower().replace("’", "'").strip()
    s = re.sub(r"^(a|an|the|to|be) (?=[a-z])", "", s)
    return re.sub(r"[\s.!?,~\"]+", " ", s).strip()


def exp_ok(e: str) -> bool:
    return bool(e) and len(e) <= EXP_MAX and "\n" not in e and len(re.findall(r"[가-힣]", e)) >= 4 and not re.search(r"[\u4e00-\u9fff\u3040-\u30ff]", e)


def is_en(s: str) -> bool:
    return bool(re.search(r"[A-Za-z]", s)) and not re.search(r"[^\x00-\x7f’é]", s)


def is_ko(s: str) -> bool:
    return bool(re.search(r"[가-힣]", s)) and not re.search(r"[\u4e00-\u9fff\u3040-\u30ff]", s)


def answer(tr: str, exp: str) -> str:
    return json.dumps({"번역": tr, "설명": exp}, ensure_ascii=False)


def senses_exp(senses: list[tuple[str, str]]) -> str:
    """뜻이 여럿: [(번역, 뜻)] → "과일은 pear, 몸은 stomach." (길면 앞의 둘만)."""
    for n in (3, 2):
        e = ", ".join(f"{m}{'은' if batchim(m) else '는'} {t}" for t, m in senses[:n]) + "."
        if len(e) <= EXP_MAX:
            return e
    return "뜻이 여러 가지인 말이에요."


def table() -> tuple[list[dict], list[dict]]:
    """낱말표 → (뜻 하나 [{ko, en}], 뜻 여럿 [{dir, x, senses}])."""
    one, many = [], []
    for line in WORDS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        d = "en-ko" if line.startswith(">") else "ko-en"
        x, _, v = line.lstrip(">").partition("=")
        senses = [re.fullmatch(r"(.+?)(?:\((.+)\))?", p.strip()).groups() for p in v.split("|")]
        if len(senses) > 1 and all(m for _, m in senses):
            many.append({"dir": d, "x": x.strip(), "senses": senses})
        elif len(senses) == 1:
            one.append({"ko": x.strip(), "en": senses[0][0].split("/")[0]})
    return one, many


def test_keys() -> set[str]:
    """시험에 나오는 낱말·문장 (양쪽 말, 학습에서 뺄 것)."""
    out = set()
    for line in TEST.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        out |= {norm(r["text"])} | ({norm(r["gold"])} if r["kind"] != "여러 뜻" else set())
    return out


def read_log() -> dict:
    out = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["key"]] = r
    return out


# ---- 선생
def gen(args):
    from teacher import ask, first_json, load_teacher

    done = read_log()
    LOG.parent.mkdir(exist_ok=True)
    state = {"llm": None}

    def run(jobs: list[tuple[str, str]], max_tokens: int, what: str) -> None:
        """[(key, 글)] 가운데 안 한 것만 묻고 답 JSON을 기록 (멈췄다 다시 해도 이어서)."""
        todo = [(k, p) for k, p in dict(jobs).items() if k not in done]
        print(f"{what}: {len(jobs)}개 중 {len(todo)}개 남음", flush=True)
        if not todo:
            return
        state["llm"] = state["llm"] or load_teacher(memory=0.85)
        with LOG.open("a", encoding="utf-8") as f:
            for i in range(0, len(todo), 2000):
                part = todo[i:i + 2000]
                for (k, _), out in zip(part, ask(state["llm"], [p for _, p in part], max_tokens, think=False)):
                    done[k] = {"key": k, "out": first_json(out) or {}}
                    f.write(json.dumps(done[k], ensure_ascii=False) + "\n")
                f.flush()

    hints = ["누구나 아는 아주 쉬운 낱말로.", "조금 덜 흔하지만 초등학생이 아는 낱말로.", "이름 말고 움직임이나 상태를 나타내는 말도 섞어서.", "두 낱말로 된 말도 섞어서."]
    run([(f"w|{c}|{i}", GEN_W.format(cat=c, hint=h)) for c in CATS for i, h in enumerate(hints)], 3500, "낱말 쓰기")
    run([(f"s|{t}|{f}", GEN_S.format(topic=t, form=f)) for t in TOPICS for f in FORMS], 3500, "문장 쓰기")
    one, _ = table()
    run([(f"desc|{r['ko']}", DESC.format(**r)) for r in one], 80, "낱말표 설명")
    ws, ss = words(done), sentences(done)
    run([(f"ke|{r['ko']}", KE.format(x=r["ko"])) for r in ws], 100, "낱말 검사 한→영")
    run([(f"ek|{norm(r['en'])}", EK.format(x=r["en"])) for r in ws], 120, "낱말 검사 영→한")
    run([(ck(r), CHECK.format(**r)) for r in ws + ss], 40, "뜻·설명 검사")
    print("끝: python general/translate.py build", flush=True)


def ck(r: dict) -> str:
    return f"ck|{r['ko']}|{r['en']}|{r['exp']}"


def words(done: dict) -> list[dict]:
    """선생이 쓴 낱말 + 낱말표(설명은 선생), 모양이 맞는 것만. 같은 (한국어, 영어)는 하나."""
    raw = [r for k, v in done.items() if k.startswith("w|") for r in (v["out"].get("words") or []) if isinstance(r, dict)]
    raw += [{**r, "exp": done.get(f"desc|{r['ko']}", {"out": {}})["out"].get("exp", "")} for r in table()[0]]
    out = {}
    for r in raw:
        r = {k: str(r.get(k, "")).strip() for k in ("ko", "en", "exp")}
        if is_ko(r["ko"]) and is_en(r["en"]) and len(r["ko"]) <= 12 and len(r["en"].split()) <= 3 and exp_ok(r["exp"]):
            out[(r["ko"], norm(r["en"]))] = r
    return list(out.values())


def sentences(done: dict) -> list[dict]:
    out = {}
    for k, v in done.items():
        if not k.startswith("s|"):
            continue
        for r in v["out"].get("pairs") or []:
            if not isinstance(r, dict):
                continue
            r = {q: str(r.get(q, "")).strip() for q in ("ko", "en", "exp")}
            if is_ko(r["ko"]) and is_en(r["en"]) and 2 <= len(r["en"].split()) <= 20 and exp_ok(r["exp"]):
                out[norm(r["ko"])] = r
    return list(out.values())


# ---- 학습 데이터
def ask_of(d: str, x: str, rng: random.Random, sentence: bool = False) -> str:
    pats = [p for p in ASK[d] if not (sentence and ("{eun}" in p or "{eul}" in p))]
    b = batchim(x)
    return rng.choice(pats).format(x=x, eun="은" if b else "는", eul="을" if b else "를")


def build(args):
    done, rng, skip = read_log(), random.Random(0), test_keys()
    why, rows = Counter(), []
    one, many = table()
    multi = {(m["dir"], norm(m["x"])) for m in many}
    add = lambda d, x, tr, exp, kind: rows.append((kind, d, x, answer(tr, exp)))   # noqa: E731

    def checked(r, k):
        return done.get(ck(r), {"out": {}})["out"].get(k) is True

    seen = {"ko-en": set(), "en-ko": set()}
    for r in words(done):
        if norm(r["ko"]) in skip or norm(r["en"]) in skip:
            why["시험 낱말"] += 1
            continue
        if not (checked(r, "trans") and checked(r, "exp")):
            why["낱말 뜻·설명 검사"] += 1
            continue
        ke = [norm(str(a)) for a in done.get(f"ke|{r['ko']}", {"out": {}})["out"].get("a") or []]
        ek = [norm(str(a)) for a in done.get(f"ek|{norm(r['en'])}", {"out": {}})["out"].get("a") or []]
        # 방향마다: 따로 물었을 때 앞의 두 답 안에 나온 말만, 물은 말마다 하나씩
        for d, x, tr, ok in (("ko-en", r["ko"], r["en"], norm(r["en"]) in ke[:2]), ("en-ko", r["en"], r["ko"], norm(r["ko"]) in ek[:3])):
            if (d, norm(x)) in multi or norm(x) in seen[d]:
                continue
            if not ok:
                why[f"낱말 되묻기 {d}"] += 1
                continue
            seen[d].add(norm(x))
            for _ in range(2):
                add(d, x, tr, r["exp"], "낱말")
    for m in many:
        if norm(m["x"]) in skip:
            why["시험 낱말"] += 1
            continue
        for _ in range(6):                     # 뜻이 여럿인 말은 적어서 여러 번 (묻는 말은 다르게)
            add(m["dir"], m["x"], " / ".join(t for t, _ in m["senses"]), senses_exp(m["senses"]), "여러 뜻")
    for r in sentences(done):
        if norm(r["ko"]) in skip or norm(r["en"]) in skip:
            why["시험 문장"] += 1
        elif not (checked(r, "trans") and checked(r, "exp")):
            why["문장 검사"] += 1
        else:
            add("ko-en", r["ko"], r["en"], r["exp"], "문장")
            add("en-ko", r["en"], r["ko"], r["exp"], "문장")
    out, uniq = [], set()
    for kind, d, x, ans in rows:
        q = ask_of(d, x, rng, kind == "문장")
        if (q, ans) not in uniq:
            uniq.add((q, ans))
            out.append({"kind": f"translate-{d}", "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q},
                                                             {"role": "assistant", "content": ans}]})
    rng.shuffle(out)
    TRAIN.parent.mkdir(exist_ok=True)
    TRAIN.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    c = Counter(f"{k} {d}" for k, d, _, _ in rows)
    print(f"{TRAIN}: {len(out)}개 · " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    print("뺀 것: " + (", ".join(f"{k} {v}" for k, v in why.most_common()) or "없음"))


# ---- 시험
def grade(r: dict, tr: str, exp: str) -> tuple[bool, bool, bool | None]:
    """(번역 맞음, 설명 모양, 설명 내용(낱말만))."""
    tr = (tr or "").replace("’", "'").strip()
    lang = is_en(tr) if r["dir"] == "ko-en" else is_ko(tr)
    if r["kind"] == "낱말":
        parts = [norm(p) for p in re.split(r"\s*[/,]\s*", tr) if p.strip()]
        pat = re.compile(r["ok"], re.I)
        # 여러 말을 늘어놓으면 모두 맞아야 함 (하나만 맞히려고 아무 말이나 대는 것 막기)
        ok = 0 < len(parts) <= 3 and all((pat.fullmatch(p) if r["dir"] == "ko-en" else pat.search(p)) for p in parts)
    else:
        ok = all(re.search(m, tr, re.I) for m in r["must"])
    form = exp_ok(exp)
    return bool(lang and ok), form, (form and bool(re.search(r["exp"], exp))) if r["kind"] == "낱말" else None


def score(args):
    from export import post, server

    gguf = Path(args.gguf)
    tests = [json.loads(x) for x in TEST.read_text(encoding="utf-8").splitlines() if x.strip()]
    n, good, bad = Counter(), Counter(), []
    lines = []
    with server(gguf, 8407) as url:
        for r in tests:
            body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["ask"]}],
                    "temperature": 0.0, "max_tokens": 160, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}}
            out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = {}
            tr, exp = str(j.get("번역", "")), str(j.get("설명", ""))
            ok, form, sense = grade(r, tr, exp)
            key = r["kind"] if r["kind"] == "여러 뜻" else f"{r['kind']} {r['dir']}"
            for k, v in ((key, ok), ("설명 모양", form), *([("낱말 설명", sense)] if sense is not None else [])):
                n[k] += 1
                good[k] += v
            mark = "O" if ok and form and sense is not False else "X"
            lines.append(f"- {mark} [{key}] {r['ask']} → {tr} · {exp}" + ("" if ok else f" (예: {r['gold']})")
                         + ("" if form else " · 설명 모양") + (" · 설명 내용 볼 것" if form and sense is False else ""))
    need = {"낱말 ko-en": "낱말", "낱말 en-ko": "낱말", "문장 ko-en": "문장", "문장 en-ko": "문장", "여러 뜻": "여러 뜻", "설명 모양": "모양", "낱말 설명": "설명"}
    label = {"낱말 ko-en": "낱말 한→영", "낱말 en-ko": "낱말 영→한", "문장 ko-en": "문장 한→영", "문장 en-ko": "문장 영→한"}
    passed, head = True, []
    for k, p in need.items():
        pct = 100 * good[k] / n[k]
        passed &= pct >= PASS[p]
        head.append(f"- {label.get(k, k)} 정답률: {pct:.0f}% ({good[k]}/{n[k]}, 기준 {PASS[p]}%)")
    head.append(f"- 판정: {'합격' if passed else '불합격'} (모든 기준을 넘어야 함)")
    out_dir = Path("results-general")
    out_dir.mkdir(exist_ok=True)
    md = out_dir / f"translate-{gguf.stem}.md"
    md.write_text(f"# {gguf.name} (번역 도우미 시험)\n\n" + "\n".join(head) + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"## {gguf.name} · 번역 도우미 시험")
    print("\n".join(head))
    print(f"- 문항마다: {md}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    sub.add_parser("build")
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    args = p.parse_args()
    {"gen": gen, "build": build, "score": score}[args.cmd](args)


if __name__ == "__main__":
    main()
