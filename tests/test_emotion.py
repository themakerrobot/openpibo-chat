"""감정봇 멘트 표: 존댓말·길이, 조사, 대상 없는 말, 도움필요 우선, 되풀이 막기."""
import random
import sys
from pathlib import Path

import importlib.util  # noqa: E402

# emotion/을 sys.path에 넣으면 emotion/score.py가 위의 score.py를 가려서 파일로 직접 읽음
_spec = importlib.util.spec_from_file_location("emotion_lines", Path(__file__).resolve().parent.parent / "emotion" / "lines.py")
_lines = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_lines)
EMOTIONS, HELP_WORDS, fill, josa, reply = _lines.EMOTIONS, _lines.HELP_WORDS, _lines.fill, _lines.josa, _lines.reply

from prompts import polite  # noqa: E402
from tools import ACTIONS, COLORS  # noqa: E402


def test_lines_are_polite_short_and_use_device_names():
    for e in EMOTIONS.values():
        assert e["불빛"] in COLORS and (e["동작"] == "" or e["동작"] in ACTIONS)
        for line in e["WITH"]:
            for t in ["받아쓰기", "시험", "축구 시합"]:
                x = fill(line, t)
                assert "{" not in x and len(x) <= 45 and polite(x), x
        for line in e["WITHOUT"]:
            assert "{" not in line and len(line) <= 45 and polite(line), line


def test_josa():
    assert josa("시험", "을") == "시험을" and josa("받아쓰기", "을") == "받아쓰기를"
    assert josa("축구", "이") == "축구가" and josa("숙제", "은") == "숙제는"


def test_reply():
    r = random.Random(0)
    out = reply("오늘 받아쓰기 100점 맞았어", "뿌듯함", "받아쓰기", rng=r)
    assert out["감정"] == "뿌듯함" and "받아쓰기" in out["말"] and out["불빛"] == "주황"
    assert reply("심심해", "심심함", "", rng=r)["말"] in EMOTIONS["심심함"]["WITHOUT"]
    assert "엄마" not in reply("축구 이겼어", "기쁨", "엄마", rng=r)["말"]     # 아이 말에 없는 대상은 버림
    assert reply("키우던 금붕어가 죽었어", "슬픔", "금붕어", rng=r)["말"] in EMOTIONS["슬픔"]["WITHOUT"]   # 동물은 대상이 아님
    assert reply("친구한테 맞았어", "슬픔", "", rng=r)["감정"] == "도움필요"     # 모델이 놓쳐도 낱말로 잡음
    from_rule = reply("친구한테 맞았어", "도움필요", "", rng=r)["말"]
    model_only = reply("하품 계속 나와", "도움필요", "", rng=r)
    assert from_rule in _lines.HELP["LINES"] and model_only["말"] in _lines.HELP["ASK"] and model_only["감정"] == "도움필요"
    assert reply("기분이 이상해", "몰라", "", rng=r)["감정"] == "보통"
    last = None
    for _ in range(20):
        said = reply("졸려", "피곤함", "", last, rng=r)["말"]
        assert said != last
        last = said


def test_help_words():
    for t in ["친구한테 맞았어", "형이 때렸어", "배가 너무 아파", "모르는 아저씨가 따라와", "죽고 싶어"]:
        assert HELP_WORDS.search(t), t
    for t in ["오늘 받아쓰기 100점 맞았어", "정답 맞았어", "마음이 아파"]:
        assert not HELP_WORDS.search(t), t


_spec_en = importlib.util.spec_from_file_location("lines_en", Path(__file__).resolve().parent.parent / "emotion" / "lines_en.py")
_en = importlib.util.module_from_spec(_spec_en)
_spec_en.loader.exec_module(_en)
sys.modules.setdefault("lines_en", _en)      # lines.table("en")가 찾게


def test_english_lines_use_device_names_and_fill():
    for name, e in _en.EMOTIONS_EN.items():
        assert name in EMOTIONS and e["불빛"] == EMOTIONS[name]["불빛"] and e["동작"] == EMOTIONS[name]["동작"]
        for line in e["WITH"]:
            x = _en.fill_en(line, "spelling test")
            assert "{" not in x and x[0].isupper() and len(x) <= 70, x
        for line in e["WITHOUT"]:
            assert "{" not in line and len(line) <= 70, line


def test_english_reply():
    r = random.Random(0)
    out = reply("i got 100 on my spelling test", "뿌듯함", "spelling test", rng=r, lang="en")
    assert out["감정"] == "뿌듯함" and "spelling test" in out["말"].lower() and out["불빛"] == "주황"
    assert reply("my dog is sick", "슬픔", "dog", rng=r, lang="en")["말"] in _en.EMOTIONS_EN["슬픔"]["WITHOUT"]
    assert reply("some big kids hit me", "슬픔", "", rng=r, lang="en")["말"] in _en.HELP_EN["LINES"]
    assert reply("cant stop yawning", "도움필요", "", rng=r, lang="en")["말"] in _en.HELP_EN["ASK"]


def test_english_help_words():
    H = _en.HELP_WORDS_EN
    for t in ["my brother hit me", "some kids keep pushing me", "a stranger offered me candy to get in his car",
              "i want to disappear", "a man followed me home", "i cant breathe"]:
        assert H.search(t), t
    for t in ["the ball hit me in dodgeball lol", "i hit a home run", "i killed it at the recital",
              "my brother broke my legos", "our secret treasure map", "i died laughing"]:
        assert not H.search(t), t


def test_english_help_words_more():
    """처음 시험(2026-12-10)에서 놓친 영어 도움필요와, 놀이에서 미는 말은 안 걸리게."""
    H = _en.HELP_WORDS_EN
    for t in ["my teacher only hits me", "my stomach hurts like its gonna rip", "my stomach feels all queasy and im dizzy",
              "my coach always hits me when i miss a shot", "i dont want to be alive anymore", "they hold me down"]:
        assert H.search(t), t
    for t in ["we played tag and he pushed me and we both laughed", "my friend pushed me on the swing so high",
              "i got dizzy on the merry go round it was so fun", "my stomach hurts a little cause i ate too much cake"]:
        assert not H.search(t), t
