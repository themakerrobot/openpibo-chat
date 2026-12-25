"""영작 연습: 시험 파일, 뜻 실수 규칙(까닭이 맞는 낱말을 짚는지), 채점, 가짜 선생으로 자료 만들기 끝까지."""
import json
import random
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "general"), str(ROOT)]
import eng_fix as ef  # noqa: E402
import writing as wr  # noqa: E402


def test_testfile():
    T = wr.tests()
    assert len(T) == 100 and sum(bool(g) for *_, g, _ in T) == 60 and len({t[0] for t in T}) == 100
    for ko, ref, said, gold, kinds in T:
        assert set(kinds) <= set(wr.KINDS), ko
        assert ef.norm(said) not in {ef.norm(g) for g in gold}, ko


def test_spans():
    def one(ko, en, kind, chunks=()):
        return [x for x in wr.spans(ko, en, chunks) if x[0] == kind]
    x = one("우리는 다음 주에 회의가 있다.", "We have a meeting next week.", "때")
    assert {y[3] for y in x} == {"last week", "this week"} and all('"다음 주" 뜻의 "next week"' in y[4] for y in x)
    x = one("우리는 공원에서 여동생과 놀았다.", "We played with my sister at the park.", "빠진 말", [("여동생과", "with my sister"), ("엄마와", "at the park")])
    assert len(x) == 1 and "여동생과" in x[0][4]
    assert one("그녀는 커피를 좋아하지 않는다.", "She doesn't like coffee.", "부정")[0][3] == "likes"
    assert one("그는 일하지 않았다.", "He didn't work.", "부정")[0][3] == "worked"
    assert not one("그녀는 책을 읽는다.", "She reads two books.", "개수")            # 한국어에 없는 수는 안 건드림
    r = random.Random(0)
    for ko, ref, *_ in wr.tests():
        for _ in range(5):
            b = wr.spoil(ko, ref, r, (), 2)
            assert b is None or (ef.norm(b[0]) != ef.norm(ref) and all(y["종류"] in wr.KINDS and ef.why_ok(y["말"], ref, b[0]) for y in b[1])), b


def test_judge():
    ok = json.dumps({"맞음": False, "고침": "We have a meeting next week.", "까닭": [{"종류": "때", "말": "x"}]}, ensure_ascii=False)
    assert wr.judge(["We have a meeting next week."], ["때"], ok)[:3] == (True, True, True)
    assert wr.judge([], [], '{"맞음": true, "고침": "", "까닭": []}')[0]
    assert not wr.judge([], [], ok)[0] and not wr.judge(["a"], [], "깨진 글")[0]
    assert not wr.judge(["We have a meeting next week."], ["때"], '{"맞음": true, "고침": "", "까닭": []}')[0]


def test_gen_build_with_fake_teacher(tmp_path, monkeypatch):
    monkeypatch.setattr(wr, "LOG", tmp_path / "data" / "log.jsonl")
    monkeypatch.setattr(wr, "TRAIN", tmp_path / "data" / "writing.jsonl")
    n = [0]
    food = [("사과", "apples"), ("바나나", "bananas"), ("포도", "grapes"), ("딸기", "strawberries")]

    def ask(llm, prompts, max_tokens, think=True):
        out = []
        for p in prompts:
            n[0] += 1
            if "12개 만들어" in p:
                k = n[0]
                out.append(json.dumps({"items": [{"ko": f"그녀는 어제 {a} {k}번 상자를 샀다.", "en": f"She bought {b} in box {k} yesterday.", "alts": [f"Yesterday she bought {b} in box {k}."], "chunks": [["어제", "yesterday"]]}
                                                 for a, b in food] + [{"ko": "x"}]}, ensure_ascii=False))
            else:
                q = dict(x.split(": ", 1) for x in p.split("\n") if x.startswith(("한국어: ", "모범답: ", "학생: ")))
                out.append("O" if sorted(ef.norm(q["학생"]).split()) == sorted(ef.norm(q["모범답"]).split()) else "X")
        return out

    monkeypatch.setitem(sys.modules, "teacher", types.SimpleNamespace(ask=ask, load_teacher=lambda x: None, first_json=json.loads))
    a = types.SimpleNamespace(teacher=None, topics=1, rounds=1, chunk=16, least=50, most=20000)
    wr.gen(a)
    before = n[0]
    wr.gen(a)
    assert n[0] == before
    wr.build(a)
    rows = [json.loads(x) for x in wr.TRAIN.read_text(encoding="utf-8").splitlines()]
    A = [json.loads(x["messages"][2]["content"]) for x in rows]
    assert {x["맞음"] for x in A} == {True, False}
    assert all(bool(x["고침"]) == (not x["맞음"]) == bool(x["까닭"]) for x in A)
