"""한국어 수학 풀이: 답 읽기, 틀 문제의 정답, 시험과 겹치지 않기, 가짜 선생으로 자료 만들기 끝까지."""
import json
import random
import sys
import types
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "general"), str(ROOT)]
import math_tutor as mt  # noqa: E402


def test_read_answers():
    for t, v in (("1. 식\n답: x = 7", F(7)), ("답: 1,200원", F(1200)), ("답: 3/8", F(3, 8)), ("답: 8분의 3", F(3, 8)), ("답: 95분", F(95)), ("답: -15", F(-15)), ("답: 31.4cm", F(157, 5)), ("답: 12", F(12))):
        assert mt.final(t) == v, t
    assert mt.final("답을 모르겠어요") is None
    assert mt.same(F("5.83"), F(35, 6)) and mt.same(F("2.4"), F(12, 5)) and not mt.same(F("5.8"), F(35, 6)) and not mt.same(F("31"), F("31.4")) and not mt.same(None, F(1))
    assert mt.dirty("가장 큰一个是 12") and mt.dirty("$7 \\times 4$") and mt.dirty("사과가 left") and not mt.dirty("1. x = 3cm, 바퀴는 120 rpm이에요.")


def test_tests_and_templates():
    T = mt.tests()
    assert len(T) == 50 and len({q for _, q, _ in T}) == 50
    assert all(mt.near_test(q) for _, q, _ in T)
    r = random.Random(0)
    for _ in range(2000):
        k, q, a = mt.templates(r)
        assert k in mt.UNITS and isinstance(a, F) and a > 0 or "이익" in q, (q, a)


def test_gen_build_with_fake_teacher(tmp_path, monkeypatch):
    monkeypatch.setattr(mt, "LOG", tmp_path / "data" / "log.jsonl")
    monkeypatch.setattr(mt, "TRAIN", tmp_path / "data" / "math.jsonl")
    n = [0]

    def ask(llm, prompts, max_tokens, think=True):
        out = []
        for p in prompts:
            n[0] += 1
            if "JSON으로만" in p:
                out.append(json.dumps({"문제": [f"{'가나다라마바사아자차'[i]}{'카타파하거너더러머버'[n[0] % 10]}{'고노도로모보소오조초'[n[0] // 10 % 10]} 마을에 새 다리를 {i + 2}개 놓으면 모두 몇 개인가요?" for i in range(10)]}, ensure_ascii=False))
            elif think:
                out.append("생각한 뒤\n답: 5")
            else:
                out.append("1. 더하면 돼요.\n2. 2 + 3 = 5\n답: 5" if n[0] % 2 else "1. 틀린 풀이예요.\n2. 식\n답: 6")
        return out

    monkeypatch.setitem(sys.modules, "teacher", types.SimpleNamespace(ask=ask, load_teacher=lambda x: None, first_json=json.loads))
    a = types.SimpleNamespace(teacher=None, rounds=1, templates=20, chunk=16, least=10)
    mt.gen(a)
    before = n[0]
    mt.gen(a)                                   # 이어서: 이미 한 것은 다시 묻지 않음
    assert n[0] == before
    mt.build(a)
    rows = [json.loads(x) for x in mt.TRAIN.read_text(encoding="utf-8").splitlines()]
    gold = {v["q"]: mt.number(v["gold"]) for k, v in mt.read_log().items() if k.startswith("s|")}
    assert rows and all(mt.same(mt.final(x["messages"][2]["content"]), gold[x["messages"][1]["content"]]) and x["messages"][0]["content"] == mt.SYSTEM for x in rows)
    assert not any(mt.near_test(x["messages"][1]["content"]) for x in rows)
