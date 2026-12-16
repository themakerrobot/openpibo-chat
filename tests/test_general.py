"""themaker 일반 전용 모델 데이터: 스무고개 사실 표·질문 틀·시험, 영어 친구 실수 넣기·시험."""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "general"))
import eng_friend as ef  # noqa: E402
import twentyq as tq  # noqa: E402


def test_twentyq_questions_cover_all_items():
    F = tq.facts()
    assert len(F) == 100 and len({it["이름"] for it in F}) == 100
    Q = tq.questions()
    for it in F:
        answers = [fn(it) for _, _, fn in Q]
        assert all(a in (None, "예", "아니오", "애매해요") for a in answers), it["이름"]
        assert sum(a is not None for a in answers) >= 25, it["이름"]
    assert tq.HOLDOUT <= {it["이름"] for it in F}


def test_twentyq_test_gold_and_no_name_in_hint():
    by = {it["이름"]: it for it in tq.facts()}
    rows = [json.loads(x) for x in tq.TEST.read_text(encoding="utf-8").splitlines()]
    assert all(r["item"] in tq.HOLDOUT for r in rows)
    for r in rows:
        assert tq.gold_of(r, by[r["item"]]) in tq.ANSWERS, r
    rng = random.Random(0)
    for it in tq.facts():
        for _ in range(5):
            assert not tq.leaked(it["이름"], tq.say("힌트", it, rng))
            assert not tq.leaked(it["이름"], tq.say("예", it, rng))
    assert tq.leaked("게", "정답은 게예요") and not tq.leaked("게", "힌트 줄게요.") and not tq.leaked("말", "다시 말해 봐요")


def test_eng_corrupt_changes_and_is_reversible():
    rng = random.Random(0)
    cases = {"Yesterday I went to the park.": "과거형", "My mom likes pizza.": "3인칭 s", "I am happy.": "be동사",
             "I have a dog.": "관사 빠짐", "I ate an apple.": "a/an", "I have two cats.": "복수", "My name is Mina.": "대명사"}
    for s, kind in cases.items():
        got = [ef.corrupt(s, random.Random(i)) for i in range(6)]
        assert any(g and g[0] == kind and g[1] != s for g in got), (s, got)
    assert ef.corrupt("Music is fun.", rng) is None
    assert ef.corrupt("I played soccer.", rng) is None          # 과거를 뜻하는 말이 없으면 play도 맞는 말


def test_eng_test_file():
    rows = [json.loads(x) for x in ef.TEST.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 130
    for r in rows:
        assert (r["type"] == "바름") == (not r["fix"]), r
        assert all(ef.norm(f) != ef.norm(r["text"]) for f in r["fix"]), r
    assert ef.reply_ok("Wow, fun! What did you do there?")
    assert not ef.reply_ok("좋아요!") and not ef.reply_ok("")


def test_web_json_matches_training_prompts():
    """체험 페이지의 시스템 글이 학습 때와 글자까지 같아야 함 (twentyq.json, english.json은 web 명령으로 다시 만듦)."""
    web = ROOT / "release" / "space-themaker"
    d = json.loads((web / "twentyq.json").read_text(encoding="utf-8"))
    by = {it["이름"]: it for it in tq.facts()}
    assert len(d["items"]) == len(by) and d["schema"] == tq.SCHEMA
    for x in d["items"]:
        assert x["system"] == tq.system(by[x["name"]]) and x["cat"] == by[x["name"]]["갈래"]
    e = json.loads((web / "english.json").read_text(encoding="utf-8"))
    assert e["schema"] == ef.SCHEMA and e["system"] == {lv: ef.system(lv) for lv in ef.LEVELS}


def test_chat4b_has_no_tool_calls_and_cant_replies():
    sys.path.insert(0, str(ROOT))
    import chat4b

    rng = random.Random(0)
    for lang in ("ko", "en"):
        if not (ROOT / "dataset" / f"themaker-{lang}-tools.jsonl").exists():
            return
        rows, n = chat4b.convert_tools(lang, rng)
        assert n["light"] and n["move"] and n["look"]
        for r in rows:
            assert all(not m.get("tool_calls") for m in r["messages"])
            assert r["messages"][-1]["role"] == "assistant"
