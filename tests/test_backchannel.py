"""pibo_chat 맞장구 처리: 다시 말해 달라면 앞에 한 말을 다시, 짧은 맞장구는 도구 없이, 동작 뒤 "한 번 더"는 그대로."""

import pibo_chat
from tools import SYSTEMS


def test_backchannel_kinds():
    for t in ["무슨 소리야", "뭐라고?", "다시 말해 줘", "못 들었어", "이해 안 돼", "응?", "한 번 더"]:
        assert pibo_chat.backchannel(t, "ko") == "repeat", t
    for t in ["그렇구나", "ㅋㅋㅋ", "진짜?", "헐 대박", "몰라", "그냥", "ㅇㅇ", "고마워", "웅웅 그렇구낭", "좋아"]:
        assert pibo_chat.backchannel(t, "ko") == "ack", t
    for t in ["손흔들어봐", "응 불 켜줘", "아니 춤춰", "또", "과학 실험 보고서 써야 돼", "소리가 이상해 무슨 일이지 알아볼래"]:
        assert pibo_chat.backchannel(t, "ko") is None, t
    for t in ["what do you mean", "say that again", "what?"]:
        assert pibo_chat.backchannel(t, "en") == "repeat", t
    for t in ["I see", "lol", "really?", "oh okay", "thanks", "not really"]:
        assert pibo_chat.backchannel(t, "en") == "ack", t
    for t in ["again", "wave your hand", "turn the light blue"]:
        assert pibo_chat.backchannel(t, "en") is None, t


def fake_ask(log, reply):
    def ask(url, messages, tools, **kw):
        log.append(tools)
        return reply
    return ask


def test_turn_repeats_and_drops_tools(monkeypatch):
    pibo_chat.LANG = "ko"
    robot = pibo_chat.Pibo(fake=True)
    log = []
    history = [{"role": "user", "content": "과학 실험 보고서 써야 돼"},
               {"role": "assistant", "content": "결과는 본 것을 차례대로 적으면 돼요."}]
    monkeypatch.setattr(pibo_chat, "ask", fake_ask(log, {"content": "x"}))
    said = pibo_chat.turn("u", history, "무슨 소리야", robot, SYSTEMS["ko"])
    assert said == "다시 말할게요. 결과는 본 것을 차례대로 적으면 돼요." and log == []
    said = pibo_chat.turn("u", history, "다시 말해 줘", robot, SYSTEMS["ko"])
    assert said == "다시 말할게요. 결과는 본 것을 차례대로 적으면 돼요."      # 겹쳐 붙지 않음
    # 짧은 맞장구: 모델이 도구를 부르려 해도 도구 목록 없이 물어서 부를 수 없음
    monkeypatch.setattr(pibo_chat, "ask", fake_ask(log, {"content": "보고서 잘 써 봐요."}))
    assert pibo_chat.turn("u", history, "그렇구나", robot, SYSTEMS["ko"]) == "보고서 잘 써 봐요."
    assert log == [False] and robot.last_call is None


def test_turn_keeps_tools_after_question_or_action(monkeypatch):
    pibo_chat.LANG = "ko"
    robot = pibo_chat.Pibo(fake=True)
    log = []
    call = {"content": "", "tool_calls": [{"function": {"name": "light", "arguments": '{"color": "파랑"}'}}]}
    monkeypatch.setattr(pibo_chat, "ask", fake_ask(log, call))
    history = [{"role": "user", "content": "심심해"},
               {"role": "assistant", "content": "불빛을 파랗게 바꿔 볼까요?"}]
    pibo_chat.turn("u", history, "응", robot, SYSTEMS["ko"])       # 로봇이 물은 뒤의 "응"은 대답
    assert log == [True] and robot.last_call == ("light", {"color": "파랑"})
    pibo_chat.turn("u", history, "한 번 더", robot, SYSTEMS["ko"])  # 동작 바로 뒤 "한 번 더"는 또 해 달라는 말
    assert log == [True, True]
