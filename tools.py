"""대화 모델(themaker)의 시스템 글과, 모든 기기 공통의 도구 목록.

모델은 하나이고 도구도 모든 기기에 같은 목록을 보냅니다 (불빛, 보기, 움직이기). 학생 말을 보고
도구를 부를지는 모델이 정하고, 기기 앱이 그 호출을 자기 함수로 실행합니다:

- 파이보 (pibo_chat.py): 불빛 = Device.eye_on/eye_off, 움직이기 = Motion.set_motion,
  보기 = Camera + Detect
- 파이브레인 (pibrain_chat.py): 불빛 = DeviceByPiBrain.led_on/led_off, 보기 = Camera + Detect,
  움직이기는 몸이 없어 실행하지 않고 못 움직인다고 말함

시스템 글(SYSTEM)도 모든 기기에 같습니다: 모델은 기기 이름이나 기기 사양을 말하지 않고, 학생들을
위한 교육용 AI 더메이커로 이야기합니다. 시스템 글과 도구 목록은 학습 때와 글자까지 같아야
합니다 (모델이 그 모양을 보고 배움). 바꾸면 다시 학습합니다.
"""

from __future__ import annotations

import json
import re

#: 불빛 색 (모델이 고르는 이름) → RGB. "끄기"는 불빛을 끔
COLORS = {
    "빨강": (255, 0, 0), "주황": (255, 120, 0), "노랑": (255, 220, 0), "초록": (0, 255, 0),
    "파랑": (0, 0, 255), "하늘": (0, 180, 255), "보라": (150, 0, 255), "분홍": (255, 100, 180),
    "하양": (255, 255, 255), "끄기": None,
}

#: 움직이기 (모델이 고르는 이름) → openpibo motion_db의 동작 이름 (여럿이면 하나를 골라 씀)
ACTIONS = {
    "인사": ["greeting"], "춤": ["dance1", "dance2", "dance3", "dance4", "dance5"],
    "손흔들기": ["speak_r2", "speak_l2"], "박수": ["clapping1"], "하이파이브": ["hifive"],
    "끄덕이기": ["yes_h"], "도리도리": ["no_h"], "앞으로": ["forward1"], "뒤로": ["backward1"],
    "왼쪽": ["left"], "오른쪽": ["right"],
}

TOOLS = [
    {"type": "function", "function": {
        "name": "light",
        "description": "불빛 색을 바꾸거나 끕니다.",
        "parameters": {"type": "object", "properties": {
            "color": {"type": "string", "enum": list(COLORS)}}, "required": ["color"]}}},
    {"type": "function", "function": {
        "name": "look",
        "description": "카메라로 앞에 있는 것을 봅니다.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "move",
        "description": "몸을 움직입니다.",
        "parameters": {"type": "object", "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)}}, "required": ["action"]}}},
]

BY_NAME = {t["function"]["name"]: t["function"] for t in TOOLS}

#: 모델이 목록에 없는 값을 부를 때 가장 가까운 목록 값으로 바꿈 (예: v3.3이 "배웅"을 부름 → 손흔들기)
ALIASES = {
    "color": {"빨강": ["빨간", "빨갛", "red"], "주황": ["orange"], "노랑": ["노란", "노랗", "yellow"],
              "초록": ["녹색", "연두", "green"], "파랑": ["파란", "파랗", "blue"], "하늘": ["sky", "light blue"],
              "보라": ["purple", "violet"], "분홍": ["핑크", "pink"], "하양": ["하얀", "흰", "white"],
              "끄기": ["꺼", "끔", "off"]},
    "action": {"손흔들기": ["손 흔들", "손흔들", "배웅", "작별", "바이", "빠이", "wave", "bye"],
               "도리도리": ["절레", "고개 젓", "도리", "shake"], "끄덕이기": ["끄덕", "nod"],
               "인사": ["안녕", "greet", "hello", "bow"], "박수": ["짝짝", "clap"], "하이파이브": ["high five", "highfive", "high-five"],
               "춤": ["댄스", "dance"], "앞으로": ["forward"], "뒤로": ["backward"], "왼쪽": ["left"], "오른쪽": ["right"]},
}


def fix_call(name: str, args: dict) -> dict:
    """인자 값이 목록에 없으면 비슷한 말로 목록 값을 찾아 바꿈 (못 찾으면 그대로)."""
    fn = BY_NAME.get(name)
    if not fn or not isinstance(args, dict):
        return args
    out = dict(args)
    for key, spec in fn["parameters"].get("properties", {}).items():
        value = out.get(key)
        if "enum" not in spec or not isinstance(value, str) or value in spec["enum"]:
            continue
        low = value.strip().lower()
        for target, words in ALIASES.get(key, {}).items():
            if target in low or any(w in low for w in words):
                out[key] = target
                break
    return out

#: 모델이 도구를 안 불렀어도 분명한 부탁이면 앱이 대신 부름 (예전 판이 "카메라에 뭐가 찍히는지 말해 줘",
#: "불빛 꺼도 돼"에서 놓침). 묻거나 말리는 말("끄지 마", "카메라 갖고 싶어")에는 걸리지 않게 좁게
HINTS = {
    "ko": [(re.compile(r"(카메라|렌즈)[^.?!]{0,12}(봐|살펴|찍히는지|보이는지|비치는지|(뭐|무엇|누가)[^.?!]{0,4}(있|보여|찍혀|찍히))|(둘러|살펴)\s?봐\s?(줘|줄래|주세요|줘요)|"
                       r"(앞에|눈앞에|방에|책상에|책상 위에)[^.?!]{0,8}(뭐|무엇|누가)[^.?!]{0,6}(있|보여)[^.?!]{0,6}(봐|줘|줄래|말해)"),
            ("look", {})),
           (re.compile(r"(불|불빛|조명|전등)(을|를|은|도)?\s?(좀\s?)?(꺼|끄)\s?(줘|줄래|주세요|줘요|도 돼|도 되|봐|볼래)|"
                       r"(불|불빛|조명|전등)(을|를)?\s?좀\s?꺼|(불|불빛|조명|전등)(을|를)?\s?끄자"),
            ("light", {"color": "끄기"}))],
    "en": [(re.compile(r"\buse your camera\b|\bwhat('s| is) (in front of you|on (your|the) camera)\b|"
                       r"\bwhat do you see (right )?now\b|\blook around (and|please)\b|\bcan you (see|look)( at)? (what|who)\b", re.I),
            ("look", {})),
           (re.compile(r"(^|\b(so|please|can you|could you|you can|now|and)\s+)(turn|switch|shut)\s+(the\s+)?lights?\s+off\b|"
                       r"(^|\b(so|please|can you|could you|you can|now|and)\s+)(turn|switch|shut)\s+off\s+(the\s+)?lights?\b|"
                       r"^\s*lights?\s+off\b", re.I), ("light", {"color": "끄기"}))],
}
#: 이런 말이 있으면 대신 부르지 않음 (말림·부정·이미 꺼짐)
NO_HINT = re.compile(r"끄지\s?마|안 꺼|꺼지|꺼졌|보지\s?마|안 봐|물 쏴|소방|불이 나|불났|don'?t|do not|never|stop|fire", re.I)


def hint_call(text: str, lang: str = "ko"):
    """모델이 도구를 안 불렀을 때 학생 말이 분명한 보기·불 끄기 부탁이면 (이름, 인자), 아니면 None."""
    if NO_HINT.search(text):
        return None
    for pat, call in HINTS.get(lang, []):
        if pat.search(text):
            return call[0], dict(call[1])
    return None


#: 대화 모델의 이름 (모든 기기 공통)
ENGINE = "더메이커"
ENGINE_EN = "TheMaker"
#: 모든 기기 공통 시스템 글 (기기 앱, 웹 화면, 학습, 채점 모두 이것)
SYSTEM = ("너는 서큘러스에서 만든, 초등학생부터 고등학생까지 학생들과 이야기하는 교육용 AI 더메이커야. "
          "열네 살 친구처럼 밝고 친근하게, 존댓말로 짧게 말해. "
          "이모지나 기호는 쓰지 말고, 정말 모르는 건 모른다고 해.")
#: 영어 모델(themaker-en)의 시스템 글 (모든 기기 공통)
SYSTEM_EN = ("You are TheMaker, an educational AI made by Circulus that talks with students from "
             "elementary to high school. Talk like a bright, kind 14-year-old friend, in short and "
             "easy English. Don't use emojis or symbols, and if you really don't know something, "
             "say you don't know.")
#: 말마다의 시스템 글
SYSTEMS = {"ko": SYSTEM, "en": SYSTEM_EN}


def system_code(device: str) -> str:
    """코딩 도우미(themaker-code)의 시스템 글. 기기마다 블록과 함수가 달라 기기 이름을 넣습니다."""
    last = (ord(device[-1]) - 0xAC00) % 28 if "가" <= device[-1:] <= "힣" else 0
    ro = "로" if last in (0, 8) else "으로"          # 받침 없거나 ㄹ이면 '로'
    return (f"너는 서큘러스에서 만든 교육용 AI 더메이커야. {device}{ro} 블록 코딩과 파이썬을 배우는 "
            "초등학생부터 고등학생까지를 돕는 코딩 도우미야. 친구처럼 존댓말로 짧고 쉽게 설명하고, "
            f"코드는 꼭 필요할 때만 짧게 보여 줘. {device}에 없는 기능이나 모르는 함수는 지어내지 말고 모른다고 해.")


#: 코딩 도우미가 아는 기기
CODE_DEVICES = ["파이보", "파이브레인"]


def has_batchim(word: str) -> bool:
    """마지막 글자에 받침이 있는지 (한글이 아니면 없음으로)."""
    c = word.strip()[-1:] or "가"
    return "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0


def parse_args(args) -> dict | None:
    """도구 호출의 인자: llama-server는 JSON 글로, 학습 데이터는 객체로 줍니다."""
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except json.JSONDecodeError:
            return None
    return args if isinstance(args, dict) else None


def check_call(name: str, args) -> str | None:
    """잘못된 곳이 있으면 그 이유, 맞으면 None."""
    fn = BY_NAME.get(name)
    if fn is None:
        return f"없는 도구 {name}"
    args = parse_args(args)
    if args is None:
        return "인자가 JSON 객체가 아님"
    props = fn["parameters"].get("properties", {})
    for key in fn["parameters"].get("required", []):
        if key not in args:
            return f"{name}: {key} 빠짐"
    for key, value in args.items():
        spec = props.get(key)
        if spec is None:
            return f"{name}: 모르는 인자 {key}"
        if "enum" in spec and value not in spec["enum"]:
            return f"{name}: {key}={value!r}는 목록에 없음"
    return None


def calls_of(message: dict) -> list[tuple[str, dict]]:
    """모델 대답(OpenAI 형식)의 도구 호출들 [(이름, 인자)]. 인자를 못 읽으면 {}."""
    out = []
    for c in message.get("tool_calls") or []:
        fn = c.get("function") or {}
        out.append((fn.get("name", ""), parse_args(fn.get("arguments")) or {}))
    return out
