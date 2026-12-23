"""영어 첨삭: 시험 파일, 실수 넣기 규칙(까닭이 문장 속 낱말을 짚는지), 채점, 가짜 선생으로 자료 만들기 끝까지."""
import json
import random
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "general"), str(ROOT)]
import eng_fix as ef  # noqa: E402


def test_testfile():
    T = ef.tests()
    assert len(T) == 100 and sum(bool(a) for _, a, _ in T) == 60
    for q, a, k in T:
        assert bool(a) == bool(k) and set(k) <= set(ef.KINDS), q
        assert all(ef.norm(q) != ef.norm(x) for x in a), q


def test_spoil_and_reasons():
    r, kinds = random.Random(0), set()
    good = [x for q, a, _ in ef.tests() for x in (a or [q])]
    for s in good:
        for x in ef.spans(s):
            kinds.add(x[0])
            assert x[0] in ef.KINDS and ef.why_ok(x[4], s), x
            assert "{" not in x[3] + x[4], x
        for _ in range(5):
            b = ef.spoil(s, r, 3)
            assert b is None or (ef.norm(b[0]) != ef.norm(s) and b[1] and b[0][0].isupper())
    assert kinds == set(ef.KINDS) - {"그 밖"}
    assert "for she project" not in " ".join(x[3] for x in ef.spans("I made a robot for her project."))


def test_judge():
    out = json.dumps({"고침": "He doesn't eat breakfast.", "까닭": [{"종류": "수일치", "말": '주어 "He" 하나라서 "doesn\'t" 꼴을 써요.'}]}, ensure_ascii=False)
    assert ef.judge("He don't eat breakfast.", ["He does not eat breakfast."], ["수일치"], out)[:3] == (True, True, True)
    assert ef.judge("The news was good.", [], [], '{"고침": "", "까닭": []}')[0]
    assert not ef.judge("The news was good.", [], [], '{"고침": "The news were good.", "까닭": []}')[0]
    assert not ef.judge("x", ["y"], [], "깨진 글")[0]


def test_gen_build_with_fake_teacher(tmp_path, monkeypatch):
    monkeypatch.setattr(ef, "LOG", tmp_path / "data" / "log.jsonl")
    monkeypatch.setattr(ef, "TRAIN", tmp_path / "data" / "eng-fix.jsonl")
    right, n = {}, [0]
    names = "robot sensor motor camera arm wheel battery screen button cable".split()

    def ask(llm, prompts, max_tokens, think=True):
        out = []
        for p in prompts:
            n[0] += 1
            if "20 different" in p:
                out.append(json.dumps({"sentences": [f"The {x} works well and I have {'two three four five six seven'.split()[n[0] % 6]} {y}s in room {n[0]}." for x in names for y in names[:3]]}))
            elif "실수를 15개" in p:
                out.append(json.dumps({"items": [{"wrong": f"I very like the {x} number {n[0]}.", "right": f"I like the {x} number {n[0]} very much.", "종류": "그 밖", "말": '"very"는 "like" 바로 앞에 쓰지 않아요.'} for x in names]}, ensure_ascii=False))
            else:
                w = p.split("Sentence: ")[1].split("\n")[0]
                out.append(right.get(w, w))
        return out

    orig = ef.cases

    def cases(done, r):
        c = orig(done, r)
        right.update({w: s for w, s, _ in c})
        return c

    monkeypatch.setattr(ef, "cases", cases)
    monkeypatch.setitem(sys.modules, "teacher", types.SimpleNamespace(ask=ask, load_teacher=lambda x: None, first_json=json.loads))
    a = types.SimpleNamespace(teacher=None, topics=1, open=1, chunk=16, least=50)
    ef.gen(a)
    before = n[0]
    ef.gen(a)
    assert n[0] == before                     # 이어서: 다시 묻지 않음
    ef.build(a)
    rows = [json.loads(x) for x in ef.TRAIN.read_text(encoding="utf-8").splitlines()]
    assert {bool(json.loads(x["messages"][2]["content"])["고침"]) for x in rows} == {True, False}
