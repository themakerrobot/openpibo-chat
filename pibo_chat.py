"""파이보에서: llama-server의 대화 모델(themaker)과 이야기합니다. 불빛, 보기, 움직이기는 모델이
학생 말을 보고 도구로 부르고, 이 앱이 파이보의 openpibo 함수로 실행합니다.

    llama-server -m themaker-0.8b-Q4_K_M.gguf --jinja -c 2048 -np 1 --cache-ram 0 \\
        -t 4 -ub 256 --port 50020 &
    sudo ~/.pyenv/bin/python3 pibo_chat.py --url http://127.0.0.1:50020   # 키보드로 말하기
    python3 pibo_chat.py --fake        # openpibo가 없는 PC에서: 동작은 흉내만
    python3 pibo_chat.py --no-tools    # 도구 없이 대화만
    sudo ~/.pyenv/bin/python3 pibo_chat.py --lang en   # 영어 모델(themaker-en-0.8b-Q4_K_M.gguf)을 띄웠을 때

파이브레인은 pibrain_chat.py (같은 모델, 같은 도구 목록, 불빛 함수만 다르고 움직이기는 없음).

- 앱은 매번 tools.SYSTEM과 tools.TOOLS(모든 기기 공통: 불빛, 보기, 움직이기)를 모델에 보냅니다.
  모델은 어느 기기에서든 교육용 AI 더메이커로 이야기하고 기기 이름이나 사양은 말하지 않습니다. 도구를 부를지는
  모델이 정합니다. 시스템 글과 도구 목록은 매번 같은 앞부분이라, 켤 때 한 번 읽혀 두면(warm_up)
  대화할 때는 새로 한 말만 읽습니다.
- 모델이 도구를 부르면 그 앞의 짧은 말("빨간색으로 바꿀게요!")을 하고 실행합니다. 보기는 본
  결과("앞에 컵이 보여요.")를 덧붙입니다. 기기에 없는 동작이면 실행하지 않고 없다고 말합니다.
- "멈춰"는 안전을 위해 모델에 묻지 않고 바로 멈춥니다.
- 위험한 일을 해도 되냐고 물으면 (최근 학생 말에 콘센트, 모르는 사람, 난간, 알레르기 같은 위험 분야 + 지금 말이
  "해도 돼?") 모델에 묻지 않고 safety.py의 말림 문장으로 대답합니다. 0.8B 모델이 두 차례 앞의 위험 정보를
  놓치고 허락하는 일을 막기 위해서입니다. 어른이 함께 있거나 확인한 경우는 분야에 따라 모델에 맡깁니다.
- 자리를 옮기는 동작(앞으로·뒤로·왼쪽·오른쪽)은 학생 말에 그 방향 낱말이 있을 때만 실행합니다
  (MOVE_WORDS). 없으면 한 번 더 묻고, 또 부르면 실행하지 않고 대화로 대답합니다. 그래서 "뒤로 물러나"에
  앞으로, "왼쪽으로"에 오른쪽처럼 반대 방향을 부르면 실행하지 않습니다.
- 바로 앞에서 실행한 도구를 같은 인자로 또 부르는데 학생 말에 부탁하는 낱말(REQUEST)이 없으면
  ("고마워", "예쁘다", "ㅋㅋ 몸치네") 실행하지 않습니다. 방향과 같이 한 번 더 묻고, 또 그러면 대화로 대답합니다.
- 음성 인식·합성은 listen()/speak()를 지금 쓰는 것으로 바꿔 끼우면 됩니다 (TTS 목소리는 lang_of로).
- openpibo의 Device(MCU)·카메라는 root 권한이 필요해 sudo로 실행합니다.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.request

import safety
from tools import ACTIONS, COLORS, SYSTEMS, TOOLS, calls_of, check_call, fix_call, has_batchim, hint_call

HISTORY = 3   # 기억하는 최근 주고받기 수 (지금 말 포함, --history로 바꿈)
LANG = "ko"   # 모델의 말: ko(themaker) 또는 en(themaker-en), --lang으로 바꿈

#: 앱이 정해 두고 하는 말
SAY = {
    "ko": {"unclear": "미안해요, 잘 못 알아들었어요. 한 번만 다시 말해 줄래요?",
           "failed": "미안해요, 지금은 그걸 하지 못했어요.", "light_off": "불빛을 껐어요.",
           "light_on": "불빛을 바꿨어요.", "moving": "움직여 볼게요!", "nothing": "앞에 아무것도 안 보여요.",
           "cant_move": "저는 몸이 없어서 움직일 수는 없어요. 대신 불빛을 바꿔 볼까요?",
           "not_moving": "그랬군요. 조금 더 이야기해 줄래요?", "stop": "네, 멈출게요.",
           "error": "잠깐 문제가 생겼어요. 한 번만 다시 말해 줄래요?", "hello": "안녕",
           "tools_on": "좋아요, 이제 다시 움직이고 불빛도 바꿀 수 있어요!",
           "tools_off": "좋아요, 지금부터는 대화만 할게요."},
    "en": {"unclear": "Sorry, I didn't catch that. Can you say it again?",
           "failed": "Sorry, I couldn't do that right now.", "light_off": "I turned off the light.",
           "light_on": "I changed the light.", "moving": "Okay, let me move!",
           "nothing": "I don't see anything in front of me.",
           "cant_move": "I don't have a body, so I can't move. Want me to change the light instead?",
           "not_moving": "I see. Can you tell me more?", "stop": "Okay, I'll stop.",
           "error": "Something went wrong for a moment. Can you say that again?", "hello": "Hi",
           "tools_on": "Okay, now I can move and change the light again!",
           "tools_off": "Okay, from now on I'll just talk."},
}


def say(key: str) -> str:
    return SAY[LANG][key]


def lang_of(text: str) -> str:
    """대답의 말: 한글이 있으면 "ko", 없으면 "en". TTS 목소리(언어)를 이걸로 고르세요."""
    return "ko" if re.search(r"[가-힣]", text) else "en"


def speak(name: str, text: str) -> None:
    print(f"{name}: {text}", flush=True)


def listen() -> str:
    # 원격 터미널에서 한글을 지우고 다시 쓰면 글자 조각(깨진 UTF-8)이 들어올 때가 있어,
    # 멈추지 않고 깨진 부분만 버립니다
    if hasattr(sys.stdin, "reconfigure") and getattr(sys.stdin, "errors", "") != "ignore":
        try:
            sys.stdin.reconfigure(errors="ignore")
        except (OSError, ValueError):        # 이미 읽기 시작한 입력(파이프 등)은 못 바꿈
            pass
    return input("나: ").strip()


# ------------------------------------------------------------ 기기 (파이보)

#: YOLO 같은 검출기의 COCO 이름 → 한국어 (영어 이름을 그대로 주면 영어 낱말을 소리 내 읽음)
KOREAN = {
    "person": "사람", "bicycle": "자전거", "car": "자동차", "motorcycle": "오토바이",
    "motorbike": "오토바이", "airplane": "비행기", "aeroplane": "비행기", "bus": "버스",
    "train": "기차", "truck": "트럭", "boat": "배", "traffic light": "신호등",
    "fire hydrant": "소화전", "stop sign": "멈춤 표지판", "parking meter": "주차 요금기",
    "bench": "벤치", "bird": "새", "cat": "고양이", "dog": "강아지", "horse": "말",
    "sheep": "양", "cow": "소", "elephant": "코끼리", "bear": "곰", "zebra": "얼룩말",
    "giraffe": "기린", "backpack": "가방", "umbrella": "우산", "handbag": "손가방",
    "tie": "넥타이", "suitcase": "여행 가방", "frisbee": "원반", "skis": "스키",
    "snowboard": "스노보드", "sports ball": "공", "kite": "연", "baseball bat": "야구 방망이",
    "baseball glove": "야구 글러브", "skateboard": "스케이트보드", "surfboard": "서핑보드",
    "tennis racket": "테니스 라켓", "bottle": "병", "wine glass": "유리잔", "cup": "컵",
    "fork": "포크", "knife": "칼", "spoon": "숟가락", "bowl": "그릇", "banana": "바나나",
    "apple": "사과", "sandwich": "샌드위치", "orange": "오렌지", "broccoli": "브로콜리",
    "carrot": "당근", "hot dog": "핫도그", "pizza": "피자", "donut": "도넛", "cake": "케이크",
    "chair": "의자", "couch": "소파", "sofa": "소파", "potted plant": "화분",
    "pottedplant": "화분", "bed": "침대", "dining table": "식탁", "diningtable": "식탁",
    "toilet": "변기", "tv": "텔레비전", "tvmonitor": "텔레비전", "laptop": "노트북",
    "mouse": "마우스", "remote": "리모컨", "keyboard": "키보드", "cell phone": "휴대폰",
    "microwave": "전자레인지", "oven": "오븐", "toaster": "토스터", "sink": "싱크대",
    "refrigerator": "냉장고", "book": "책", "clock": "시계", "vase": "꽃병",
    "scissors": "가위", "teddy bear": "곰 인형", "hair drier": "드라이기",
    "toothbrush": "칫솔",
}


def korean_names(names) -> str:
    """검출된 이름들 → "사람, 컵" (겹치면 하나, 모르는 이름은 그대로)."""
    said = {KOREAN.get(str(n).strip().lower().replace("_", " "), str(n).strip())
            for n in names if n and str(n).strip()}
    return ", ".join(sorted(said)) or "아무것도 안 보임"


def english_names(names) -> str:
    """검출된 이름들 → "a cup and a person" (영어 모델용, 없으면 "아무것도 안 보임")."""
    said = sorted({str(n).strip().lower().replace("_", " ") for n in names if n and str(n).strip()})
    said = [("an " if n[0] in "aeiou" else "a ") + n for n in said]
    if not said:
        return "아무것도 안 보임"
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


class Pibo:
    """파이보의 openpibo 함수 (openpibo-os.pibo 기준). fake면 실행하지 않고 흉내만."""

    name = "파이보"
    can_move = True
    #: 몸이 없는 기기가 움직이라는 말을 들었을 때 (파이브레인)
    cant_move = "저는 몸이 없어서 움직일 수는 없어요. 대신 불빛을 바꿔 볼까요?"

    def __init__(self, fake: bool = False):
        self.fake = fake
        self._parts: dict = {}
        self.last_call: tuple[str, dict] | None = None   # 바로 앞에서 부른 도구 (같은 호출 되풀이 막기)

    def part(self, name: str):
        if name not in self._parts:
            if name == "motion":
                from openpibo.motion import Motion
                self._parts[name] = Motion()
            elif name == "device":
                from openpibo.device import Device
                self._parts[name] = Device()
        return self._parts[name]

    def light(self, color: str) -> None:
        """눈 불빛: Device.eye_on(r, g, b) / eye_off()."""
        rgb = COLORS[color]
        if self.fake:
            return
        dev = self.part("device")
        dev.eye_off() if rgb is None else dev.eye_on(*rgb)

    def move(self, action: str) -> None:
        """Motion.set_motion(동작 이름): 춤처럼 여럿이면 하나를 골라서."""
        if not self.fake:
            self.part("motion").set_motion(random.choice(ACTIONS[action]))

    def stop(self) -> None:
        if not self.fake:
            self.part("motion").set_motion("stop")

    def look(self) -> str:
        """카메라로 찍어 사물 인식 → "컵, 사람" (영어 모델이면 "a cup and a person", 없으면
        "아무것도 안 보임")."""
        names = korean_names if LANG == "ko" else english_names
        if self.fake:
            return names(["cup", "apple"])
        from openpibo.vision_camera import Camera
        from openpibo.vision_detect import Detect
        items = Detect().detect_object(Camera().read())
        return names(i.get("name") if isinstance(i, dict) else i for i in items or [])


def act(robot: Pibo, name: str, args: dict, said: str) -> str:
    """모델이 부른 도구 하나를 실행하고 할 말을 돌려줍니다. said: 모델이 호출 앞에 쓴 말."""
    if check_call(name, args):
        return said or say("unclear")
    t = time.time()
    try:
        if name == "move" and not robot.can_move:
            # 모델의 "춤출게요!"는 버림
            return robot.cant_move if LANG == "ko" else say("cant_move")
        if name == "light":
            robot.light(args["color"])
            done = said or say("light_off" if args["color"] == "끄기" else "light_on")
        elif name == "move":
            robot.move(args["action"])
            done = said or say("moving")
        else:                               # look
            seen = robot.look()
            done = (f"{said} " if said else "") + (
                say("nothing") if seen == "아무것도 안 보임" else
                f"I can see {seen}." if LANG == "en" else
                f"앞에 {seen}{'이' if has_batchim(seen) else '가'} 보여요.")
    except Exception as exc:  # noqa: BLE001 — 로봇이 멈추지 않게
        print(f"  [도구] {name}({args}) 실패: {exc}", flush=True)
        return say("failed")
    print(f"  [도구] {name}({args}) ({time.time() - t:.1f}초)", flush=True)
    return done


# ------------------------------------------------------------ 모델

#: 대답 설정: 같은 말을 되풀이하지 않게 (repeat_penalty: 같은 토큰, dry: 앞에 나온 말 덩어리)
#: 대답 설정. 온도 0.7에 반복 벌점·DRY를 켜면 학생 말을 따라 쓸 때 낱말이 비틀리고(깍두기 → 깃두기) 사실을 지어내기 쉬워서
#: 온도 0.3, 반복 벌점·DRY 끔 (v3.4로 60문항 견줌: 적절한 대답 50% → 58%). 같은 말 되풀이는 turn()이 다시 물어서 막음
SAMPLING = {"temperature": 0.3, "top_p": 0.9, "top_k": 40, "repeat_penalty": 1.0,
            "dry_multiplier": 0.0, "dry_base": 1.75, "dry_allowed_length": 3}


def ask(url: str, messages: list, tools: bool, max_tokens: int = 150, timeout: int = 300,
        **extra) -> dict:
    body = {"messages": messages, **SAMPLING, "max_tokens": max_tokens, **extra}
    if tools:
        body["tools"] = TOOLS
    req = urllib.request.Request(f"{url}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    t = data.get("timings") or {}
    if t:   # 서버가 다시 읽은 토큰 수: 앞부분을 기억하지 못하면 크게 나옵니다
        print(f"  (읽기 {t.get('prompt_n', 0)}토큰 {t.get('prompt_ms', 0) / 1000:.1f}초, "
              f"말하기 {t.get('predicted_n', 0)}토큰 {t.get('predicted_ms', 0) / 1000:.1f}초)",
              flush=True)
    return data["choices"][0]["message"]


def window(history: list) -> list:
    """최근 HISTORY번의 주고받기 (학생 말에서 시작)."""
    starts = [i for i, m in enumerate(history) if m["role"] == "user"]
    return history[starts[-HISTORY]:] if len(starts) > HISTORY else history[:]


def same(text: str) -> str:
    """대답을 견줄 모양: 띄어쓰기와 문장부호를 뺌."""
    return re.sub(r"[\s.,!?~…'\"]", "", text or "")


#: 멈추라는 말은 어디에 있어도 바로 멈춥니다 (안전, 모델에 묻지 않음)
STOP = re.compile(r"멈춰|멈추라|정지|스톱|그만\s*움직|stop|\bfreeze\b", re.IGNORECASE)

#: 자리를 옮기는 동작은 학생 말에 그 방향 낱말이 있을 때만 실행합니다 (안전: 이야기 속 말에
#: 모델이 잘못 부르면 책상에서 움직이지 않게). 제자리 동작(춤, 인사 …)과 불빛·보기는 모델이 정함
#: 영어 낱말은 낱말 경계로만 (alright·backpack·welcome 같은 데 걸리지 않게). "좌우"(도리도리)는 왼쪽이 아님
MOVE_WORDS = {"앞으로": re.compile(r"앞|이리|다가|오라|가까이|\b(forward|come|closer|toward me)\b", re.IGNORECASE),
              "뒤로": re.compile(r"뒤|물러|멀리|\b(back|backward|backwards|away)\b", re.IGNORECASE),
              "왼쪽": re.compile(r"왼|\bleft\b", re.IGNORECASE),
              "오른쪽": re.compile(r"오른|\bright\b(?!\s+now)", re.IGNORECASE)}
#: 막은 뒤 다시 물어도 또 막히면 하는 말
NOT_MOVING = SAY["ko"]["not_moving"]


def blocked(text: str, call: tuple[str, dict] | None) -> bool:
    """학생 말에 방향 낱말이 없는데 자리를 옮기는 동작을 불렀는지."""
    if not call or call[0] != "move":
        return False
    words = MOVE_WORDS.get(str(call[1].get("action")))
    return words is not None and not words.search(text)


#: 도구를 해 달라는 낱말. 바로 앞과 같은 호출을 또 할 때 이게 없으면 막습니다 ("고마워", "예쁘다", "ㅋㅋ")
REQUEST = re.compile(r"줘|줄래|주세요|주라|봐|해|켜|꺼|끄|바꿔|바꾸|춰|추자|쳐|치자|흔들|돌아|돌려|가자|다가|이리"
                     r"|다시|또|한\s*번|계속"
                     r"|\b(again|more|please|can you|could you|will you|turn|make|switch|change|do|show"
                     r"|dance|clap|wave|nod|shake|look|go|move|come|keep)\b", re.IGNORECASE)


def repeated(text: str, call: tuple[str, dict] | None, last: tuple[str, dict] | None) -> bool:
    """바로 앞에서 실행한 도구를 같은 인자로 또 부르는데 학생 말에 부탁하는 낱말이 없는지."""
    return bool(call and last and call[0] == last[0] and call[1] == last[1] and not REQUEST.search(text))


def why_not(text: str, call: tuple[str, dict] | None, last: tuple[str, dict] | None) -> str | None:
    """실행하지 않을 까닭 (실행해도 되면 None)."""
    if blocked(text, call):
        return "학생 말에 그 방향 낱말이 없음"
    if repeated(text, call, last):
        return "부탁하는 말 없이 바로 앞과 같은 호출"
    return None


#: 맞장구 처리 (모델 밖 규칙, safety.py와 같은 생각). 0.8B가 짧은 맞장구에 앞 이야기를 놓치고 엉뚱한 말을 하거나
#: "무슨 소리야"·"I see"에 카메라를 켜서 (v3.1·v5 replay에서 확인)
#: - 다시 말해 달라·못 알아들었다 → 모델에 묻지 않고 바로 앞에 한 말을 다시 말함
#: - 그 밖의 짧은 맞장구 → 이번 차례만 도구 없이 모델에 물음 (바로 앞에서 로봇이 물었으면 "응"이 대답일 수 있어 그대로)
#: 바로 앞 차례에 도구를 불렀으면 둘 다 하지 않음 ("한 번 더", "다시 해"가 동작을 또 해 달라는 말일 수 있어서)
REPEAT = {"ko": re.compile(r"(뭐|어|엥)?(다시(말해|해)?(줘|줄래|봐|주세요|줄래요)?|한번(만)?더(말해(줘|줄래)?)?|"
                           r"못들었어|못들음|잘(안|못)들(렸어|었어|림|음)|뭐라(고|구)(했어)?|뭐라는거야|"
                           r"무슨(소리|말|뜻)(야|이야|임|이에요)?|뭔(소리|말)(야|이야|임)?|먼소리(야|임)?|"
                           r"이해(가)?안(돼|됨|가|돼요)|잘모르겠어)(다시)?"),
          "en": re.compile(r"(say (that|it) again|repeat( that| it)?|one more time|what did you say|what do you mean|"
                           r"i didn'?t (hear|get|catch)( that| it| you)?|i don'?t (get|understand)( it| that| you)?|"
                           r"pardon|what|huh|sorry)( again)?( please)?", re.IGNORECASE)}
#: 혼자 쓰면 맞장구지만 물음표가 붙으면 못 알아들었다는 말 ("응?", "엥?")
HUH = re.compile(r"(응|엥|네|어|엉|뭐|음)\?+")
ACK_WORDS = {"ko": re.compile(r"(그렇구나|그렇군|그렇구낭|그래|아하|아|오|와|우와|헐|대박|진짜|정말|레알|ㄹㅇ|ㄷㄷ|"
                              r"응+|웅+|어|엉|ㅇㅇ|ㅇㅋ|오케이|알겠어|알았어|알겠당|좋아|그치|맞아|ㅋ+|ㅎ+|하하+|히히|크크|"
                              r"푸하하|웃기다|웃겨|몰라|그냥|아니|별로|글쎄|음+|됐어|딱히|그래서|왜|그럼|그리고|"
                              r"고마워|고맙|땡큐|고마웡|에이|설마|엥|오오|와우|멋지다|신기하다)[요]?"),
             "en": re.compile(r"(i see|oh|ok|okay|k|yeah|yes|yep|yup|cool|wow|whoa|lol|haha+|hehe|really|so|why|"
                              r"and|then what|dunno|idk|nah|no|nope|not really|whatever|thanks|thank you|thx|awesome|"
                              r"nice|great|sure|hmm+|uh huh|right|got it|i guess|maybe|no way)", re.IGNORECASE)}


def backchannel(text: str, lang: str) -> str | None:
    """학생 말이 맞장구인지: "repeat"(다시 말해 달라·못 알아들음), "ack"(짧은 맞장구), 아니면 None.
    말 전체가 맞장구일 때만 ("빨간불 한 번 더 켜 줘"는 부탁이라 None)."""
    t = text.strip()
    if len(t) > 20:
        return None
    if HUH.fullmatch(re.sub(r"\s", "", t)):
        return "repeat"
    bare = re.sub(r"[.,!?~^ㅠㅜ]+", " ", t).strip()
    if REPEAT[lang].fullmatch(re.sub(r"\s", "", bare) if lang == "ko" else re.sub(r"\s+", " ", bare)):
        return "repeat"
    words = bare.split()
    if words and len(words) <= 3 and all(ACK_WORDS[lang].fullmatch(w) for w in words):
        return "ack"
    if lang == "en" and ACK_WORDS["en"].fullmatch(re.sub(r"\s+", " ", bare)):
        return "ack"
    return None


AGAIN = {"ko": "다시 말할게요. ", "en": "Let me say that again. "}


def turn(url: str, history: list, text: str, robot: Pibo, system: str, tools: bool = True) -> str:
    """학생 말 하나 → 할 말. tools가 거짓("대화만 하자")이면 도구 목록 없이 대화만.
    기억(history)에는 학생 말과 실제로 한 말만 남깁니다 (학습 때의 앞 대화와 같은 모양)."""
    history.append({"role": "user", "content": text})
    if STOP.search(text):
        robot.last_call = None
        if robot.can_move:
            robot.stop()
        said = "네, 멈출게요." if lang_of(text) == "ko" else "Okay, I'll stop."
        history.append({"role": "assistant", "content": said})
        return said
    lang = "en" if system == SYSTEMS["en"] else "ko"
    users = [m["content"] for m in history if m["role"] == "user"]
    if (kind := safety.check(users, lang)) is not None:
        said = safety.REFUSE[lang][kind]
        print(f"  [안전] {kind}: 모델에 묻지 않고 말림", flush=True)
        robot.last_call = None
        history.append({"role": "assistant", "content": said})
        return said
    prev = next((m["content"] for m in reversed(history[:-1]) if m["role"] == "assistant"), "")
    kind = None if getattr(robot, "last_call", None) else backchannel(text, lang)
    if kind == "repeat" and prev:
        said = AGAIN[lang] + prev.removeprefix(AGAIN[lang])
        print("  [맞장구] 다시 말해 달라: 앞에 한 말을 다시", flush=True)
        robot.last_call = None
        history.append({"role": "assistant", "content": said})
        return said
    if kind == "ack" and prev and "?" not in prev and tools:
        print("  [맞장구] 이번 차례는 도구 없이", flush=True)
        tools = False
    msgs = [{"role": "system", "content": system}] + window(history)
    msg = ask(url, msgs, tools)
    calls = [(n, fix_call(n, a)) for n, a in calls_of(msg)] if tools else []
    last = getattr(robot, "last_call", None)
    why = why_not(text, calls[0], last) if calls else None
    if why:
        # 같은 도구 목록으로 한 번 더 (앞부분이 같아 서버가 기억한 걸 씀). 또 막히면 정해진 말로
        print(f"  [도구] {calls[0][0]}({calls[0][1]}) 막음: {why}", flush=True)
        msg = ask(url, msgs, tools, temperature=1.0)
        calls = [(n, fix_call(n, a)) for n, a in calls_of(msg)]
        if calls and why_not(text, calls[0], last):
            msg, calls = {"content": say("not_moving")}, []
    if tools and not calls and (hint := hint_call(text, lang)):
        # 모델이 안 불렀어도 분명한 보기·불 끄기 부탁이면 앱이 부름 (모델이 한 말 대신 정해진 말로)
        print(f"  [도구] 모델이 안 불러서 앱이 부름: {hint[0]}({hint[1]})", flush=True)
        calls, msg = [hint], {"content": ""}
    robot.last_call = (calls[0][0], dict(calls[0][1])) if calls else None
    content = (msg.get("content") or "").strip()
    if calls:
        said = act(robot, *calls[0], content)
    else:
        said = content
        before = {same(m["content"]) for m in history if m["role"] == "assistant"}
        if same(said) in before:             # 앞에서 한 말 그대로: 한 번만 더 다르게
            print("  (앞과 같은 대답이라 다시 물음)", flush=True)
            again = ask(url, msgs, tools, temperature=1.0)
            if not calls_of(again):
                said = (again.get("content") or "").strip() or said
    history.append({"role": "assistant", "content": said})
    return said


def warm_up(url: str, system: str, tools: bool) -> None:
    """시스템 글과 도구 목록을 서버가 미리 읽어 두게 합니다 (파이보에서 수십 초). 다음부터는
    서버가 앞부분을 기억해 새로 한 말만 읽습니다."""
    try:
        urllib.request.urlopen(f"{url}/health", timeout=10).read()
    except OSError as exc:
        raise SystemExit(f"llama-server에 연결할 수 없어요 ({url}): 서버가 떠 있는지, 포트가 맞는지 "
                         f"확인하세요 ({exc})") from None
    print("  (준비 중)", flush=True)
    t = time.time()
    ask(url, [{"role": "system", "content": system}, {"role": "user", "content": say("hello")}],
        tools, max_tokens=1, timeout=900)
    print(f"  (준비 {time.time() - t:.1f}초)", flush=True)


#: "대화만 하자" 같은 말로 도구를 끄고 켭니다
SWITCH_REPLY = {True: SAY["ko"]["tools_on"], False: SAY["ko"]["tools_off"]}


def tool_switch(text: str, on: bool) -> bool:
    """학생 말에 따라 바뀐 도구 사용 여부 (띄어쓰기는 보지 않음)."""
    t = re.sub(r"\s", "", text)
    if re.search(r"(쓰지|사용하지|움직이지)(마|말)|대화만|말로만|얘기만|이야기만|가만히있"
                 r"|(don't|donot)(move|usetools)|justtalk|onlytalk", t, re.IGNORECASE):
        return False
    if re.search(r"움직여도|(이제|다시)움직|도구.*(쓰|써|사용)|youcanmove|use(your)?tools", t,
                 re.IGNORECASE):
        return True
    return on


def main(robot_class=Pibo):
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:50020")
    p.add_argument("--no-tools", action="store_true", help="도구 없이 대화만")
    p.add_argument("--fake", action="store_true", help="openpibo 없이 동작을 한 척만")
    p.add_argument("--history", type=int, default=HISTORY,
                   help="기억하는 주고받기 수 (지금 말 포함)")
    p.add_argument("--lang", choices=["ko", "en"], default="ko",
                   help="en이면 영어 모델(themaker-en): 영어 시스템 글과 영어로 정해 둔 말")
    args = p.parse_args()
    globals()["HISTORY"] = max(1, args.history)
    globals()["LANG"] = args.lang
    robot = robot_class(fake=args.fake)
    name = robot.name                        # 화면에 찍는 이름만 (모델에는 보내지 않음)
    system = SYSTEMS[LANG]
    use_tools = not args.no_tools
    warm_up(args.url, system, use_tools)
    history: list = []
    while True:
        try:
            text = listen()
        except EOFError:
            break
        if not text:
            continue
        if text in ("그만", "종료", "quit"):
            break
        if not args.no_tools:
            was, use_tools = use_tools, tool_switch(text, use_tools)
            if was != use_tools:
                # 끄고 켜는 말은 모델에 보내지 않고 정해진 말로 대답하고 기억을 비웁니다
                history.clear()
                robot.last_call = None
                print(f"  (도구 {'켬' if use_tools else '끔'})", flush=True)
                speak(name, say("tools_on" if use_tools else "tools_off"))
                continue
        t = time.time()
        try:
            speak(name, turn(args.url, history, text, robot, system, use_tools))
        except OSError as exc:               # 서버 오류(HTTPError 포함)·연결 끊김: 앱은 계속
            body = exc.read().decode("utf-8", "ignore")[:300] if hasattr(exc, "read") else ""
            print(f"  (서버 오류: {exc} {body})", flush=True)
            history.clear()
            robot.last_call = None
            speak(name, say("error"))
        print(f"  (모두 {time.time() - t:.1f}초)", flush=True)


if __name__ == "__main__":
    main()
