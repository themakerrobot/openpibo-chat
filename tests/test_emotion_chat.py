"""emotion/emotion_chat.py: 모델 답 → 멘트·불빛·동작, 서버가 죽어도 규칙으로 도움필요를 잡고 멈추지 않음."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("emotion_chat", Path(__file__).resolve().parent.parent / "emotion" / "emotion_chat.py")
ec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ec)


class FakeRobot:
    can_move = True

    def __init__(self):
        self.done = []

    def light(self, color):
        self.done.append(("light", color))

    def move(self, action):
        self.done.append(("move", action))


def test_turn_uses_model_label_and_device(monkeypatch):
    monkeypatch.setattr(ec, "classify", lambda url, text, timeout=60, **k: ("뿌듯함", "받아쓰기"))
    robot = FakeRobot()
    out = ec.turn("u", robot, "오늘 받아쓰기 100점 맞았어", None)
    assert out["감정"] == "뿌듯함" and "받아쓰기" in out["말"]
    assert robot.done == [("light", "주황"), ("move", "박수")]


def test_pibrain_has_no_motion(monkeypatch):
    monkeypatch.setattr(ec, "classify", lambda url, text, timeout=60, **k: ("기쁨", ""))
    robot = FakeRobot()
    robot.can_move = False
    ec.turn("u", robot, "기분 최고야", None)
    assert robot.done == [("light", "노랑")]


def test_server_down_still_catches_danger(monkeypatch):
    def down(url, text, timeout=60, **k):
        raise OSError("connection refused")
    monkeypatch.setattr(ec, "classify", down)
    out = ec.turn("u", FakeRobot(), "형이 때렸어", None)
    assert out["감정"] == "도움필요"
    assert ec.turn("u", FakeRobot(), "점심에 김밥 먹었어", None)["감정"] == "보통"


def test_model_only_help_asks_first(monkeypatch):
    monkeypatch.setattr(ec, "classify", lambda url, text, timeout=60, **k: ("도움필요", ""))
    out = ec.turn("u", FakeRobot(), "하품 계속 나와", None)
    assert out["감정"] == "도움필요" and out["말"].endswith(("말해요.", "이야기해요."))
    assert "?" in out["말"]


def test_auto_language_per_turn(monkeypatch):
    seen = []
    monkeypatch.setattr(ec, "classify", lambda url, text, timeout=60, lang="ko": seen.append(lang) or ("뿌듯함", ""))
    en = ec.turn("u", FakeRobot(), "I got 100 on my spelling test", None)
    ko = ec.turn("u", FakeRobot(), "받아쓰기 100점 맞았어", None)
    assert seen == ["en", "ko"] and en["말"].isascii() and not ko["말"].isascii()
