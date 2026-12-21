"""번역 도우미: 시험 문항(직접 쓴 정답이 통과하고 틀린 답은 떨어지는지), 낱말표, 가짜 선생으로 데이터 만들기."""
import json
import random
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "general"))
import translate as tr  # noqa: E402

ROWS = [json.loads(x) for x in tr.TEST.read_text(encoding="utf-8").splitlines()]


def test_gold_passes_and_wrong_fails():
    assert len(ROWS) == 150
    for r in ROWS:
        ok, form, sense = tr.grade(r, r["gold"], r["goldexp"])
        assert ok and form and sense is not False, r
    for i, r in enumerate(ROWS):                       # 다른 문항의 정답, 원문 그대로, 빈 답은 틀림
        other = next(x for x in ROWS[i + 1:] + ROWS[:i] if x["dir"] == r["dir"] and x["kind"] == r["kind"])
        for wrong in (other["gold"], r["text"], ""):
            assert not tr.grade(r, wrong, "뜻이 같은 말이에요.")[0], (r["text"], wrong)
    word = next(r for r in ROWS if r["text"] == "지우개")
    assert not tr.grade(word, "eraser / zoo", word["goldexp"])[0]          # 하나만 맞으면 안 됨
    assert not tr.grade(word, "eraser", "아" * 41)[1]


def test_table():
    one, many = tr.table()
    assert len(one) > 230 and len(many) > 45
    for m in many:
        assert len(m["senses"]) >= 2 and tr.exp_ok(tr.senses_exp(m["senses"])), m
        assert all((tr.is_en if m["dir"] == "ko-en" else tr.is_ko)(t) for t, _ in m["senses"]), m


def test_gen_and_build_with_fake_teacher(tmp_path, monkeypatch):
    calls = []

    def ask(llm, prompts, max_tokens, think=True):
        calls.append(len(prompts))
        out = []
        for p in prompts:
            if "낱말을 40개" in p:
                o = {"words": [{"ko": "자석", "en": "magnet", "exp": "쇠붙이를 끌어당겨요."}, {"ko": "지우개", "en": "eraser", "exp": "글씨를 지워요."},
                               {"ko": "나침반", "en": "map", "exp": "방향을 알려 줘요."}, {"ko": "x", "en": "x", "exp": ""}, "깨진 줄"]}
            elif "문장 25개" in p:
                o = {"pairs": [{"ko": "나는 연을 날렸어", "en": "I flew a kite.", "exp": "flew는 fly의 지난 말이에요."},
                               {"ko": "이거 얼마예요?", "en": "How much is this?", "exp": "how much는 얼마예요."},
                               {"ko": "틀린 번역이야", "en": "I am a dog.", "exp": "틀린 설명이에요."}]}
            elif "한국어 낱말" in p:
                o = {"a": ["magnet" if "자석" in p else "compass"]}
            elif "영어 낱말" in p:
                o = {"a": ["자석" if "magnet" in p else "지도"]}
            elif "번역 선생님" in p:
                o = {"trans": "틀린" not in p, "exp": True}
            else:
                o = {"exp": "아이가 잘 아는 말이에요."}
            out.append("```json\n" + json.dumps(o, ensure_ascii=False) + "\n```")
        return out

    from teacher import first_json
    monkeypatch.setitem(sys.modules, "teacher", types.SimpleNamespace(ask=ask, first_json=first_json, load_teacher=lambda memory: object()))
    monkeypatch.chdir(tmp_path)
    tr.gen(None)
    n = len(calls)
    tr.gen(None)
    assert len(calls) == n                             # 다시 돌리면 이어서 (새로 묻지 않음)
    tr.build(None)
    rows = [json.loads(x)["messages"] for x in tr.TRAIN.read_text(encoding="utf-8").splitlines()]
    text = "\n".join(m[1]["content"] + " => " + m[2]["content"] for m in rows)
    assert "magnet" in text and "I flew a kite." in text
    assert not re.search(r"나침반|틀린|eraser|How much is this", text)          # 되묻기 불일치·검사 탈락·시험 문항은 빠짐
    skip = tr.test_keys()
    for m in rows:
        a = json.loads(m[2]["content"])
        assert set(a) == {"번역", "설명"} and tr.exp_ok(a["설명"]) and tr.norm(m[1]["content"]) not in skip


def test_ask_josa():
    got = {tr.ask_of("ko-en", "사과", random.Random(i)) for i in range(200)}
    assert "사과는 영어로 뭐야?" in got and "사과를 영어로 하면?" in got and not any("{" in g for g in got)
