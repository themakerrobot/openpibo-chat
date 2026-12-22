"""손글씨: 채점, 그림·정답 짝, 글자 비틀기, 판정 (글꼴·모델을 받지 않고 PIL 기본 글꼴로)."""
import json
import random
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "general"))
import hand  # noqa: E402


def test_score_counts_wrong_letters():
    assert hand.dist(hand.norm("옆집 고양이가!"), hand.norm("먼짐 고양이가")) == 2
    assert hand.norm("```\n1) 장 보기\n```") == "1장보기"
    assert hand.dist("", "가나") == 2 and hand.dist("가나", "가나") == 0


def test_text_kinds():
    seen = set()
    for i in range(300):
        t = hand.text_of(random.Random(i))
        assert t and all(isinstance(s, str) and s and len(s) < 60 for s in t)
        seen.add(len(t))
    assert len(seen) >= 6 and len(hand.sentences()) > 5000


def test_wrap_keeps_words():
    s = "할아버지는 겨울이면 처마 밑에 무청을 엮어 널었다"
    assert " ".join(hand.wrap(s, 9)) == s


def test_photo_never_cuts_ink():
    """종이를 기울여도 글자가 그림 밖으로 나가지 않음 (잘리면 정답과 어긋남)."""
    ink = np.zeros((200, 700), "uint8")
    for x, c in ((60, 255), (620, 255)):             # 양 끝에 굵은 표시
        ink[60:140, x:x + 30] = c
    for i in range(40):
        r = random.Random(i)
        im = np.asarray(hand.photo(ink, 90, r, 1.0).convert("L")).astype(float)
        H, W = im.shape
        assert W <= hand.MAX_SIDE and H <= hand.MAX_SIDE and W > 300 * W / 700
        assert np.isfinite(im).all()


def test_real_answers():
    j = json.loads((ROOT / "general" / "hand-real.json").read_text(encoding="utf-8"))
    assert len(j["items"]) == 7 and sum(len(hand.norm(x["text"])) for x in j["items"]) > 200
    assert all(len(x["box"]) == 4 and x["box"][0] < x["box"][2] for x in j["items"])


def test_verdict(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hand, "ROOT", tmp_path)
    o = tmp_path / "results-general"
    o.mkdir()
    k = ("진짜 메모", "안 배운 글꼴", "배운 사람, 안 배운 줄", "인쇄")
    for n, v in {"OvisOCR3": (32, 20, 16, 1), "Qwen3.5-0.8B": (50, 30, 30, 3), "hand-qwen": (17, 5, 3, 1), "hand-ovis": (15, 5, 3, 1), "hand-smoke": (99, 9, 9, 9)}.items():
        (o / f"hand-{n}.json").write_text(json.dumps(dict(zip(k, v))), encoding="utf-8")
    hand.verdict(None)
    out = capsys.readouterr().out
    assert "판정 hand-qwen: 불합격" in out and "판정 hand-ovis: 합격" in out and "smoke" not in out
