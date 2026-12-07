"""tools.hint_call: 모델이 도구를 안 불렀을 때 앱이 대신 부르는 분명한 부탁만 잡는지."""

from tools import hint_call


def test_requests():
    assert hint_call("지금 카메라에 뭐가 찍히는지 말해 줘") == ("look", {})
    assert hint_call("방에 나 말고 누가 있는지 둘러봐 줘") == ("look", {})
    assert hint_call("책 다 읽었으니까 불빛 꺼도 돼") == ("light", {"color": "끄기"})
    assert hint_call("영화 볼 거라서 불빛 좀 꺼 줄래") == ("light", {"color": "끄기"})
    assert hint_call("use your camera to check whats on my desk", "en") == ("look", {})
    assert hint_call("were watching a movie so turn the light off please", "en") == ("light", {"color": "끄기"})


def test_not_requests():
    for t in ["어젯밤에 불 끄고 이불 속에서 손전등으로 책 읽었어", "불 끄지 마", "불 꺼졌어", "카메라 렌즈가 뭐야?",
              "카메라 갖고 싶어", "물 쏴서 불 꺼", "불 꺼진 방에서 눈 감으면 뭐가 보여?", "어떻게 살펴봐"]:
        assert hint_call(t) is None, t
    for t in ["when i turn off the lights the star stickers glow", "what do you see when you close your eyes?",
              "don't turn off the light", "how do i look around the museum"]:
        assert hint_call(t, "en") is None, t
