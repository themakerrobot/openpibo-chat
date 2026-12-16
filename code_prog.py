"""코딩 도우미 2단계 (블록 프로그램): 학생 요청 → 간단한 블록 프로그램 (블록 3~10개). 모델은 블록 구조(JSON)만 내고,
블록 그림·파이썬은 기기 IDE와 같은 Blockly가 만듦 (code_prog.js). 데이터와 채점은 만든 파이썬을 가짜 openpibo로 돌려 확인
(code_prog_mock.py).

    python code_prog.py gen      # 선생(Qwen3-32B)이 요청·프로그램을 만듦 → Blockly 검사 → 가짜 실행 → 선생이 요청대로인지 판정
    python code_prog.py build    # → data/code-prog.jsonl (학습), 씨앗(dataset/code-prog-seed.jsonl)은 세 번씩
    python code_prog.py score --gguf out/x.gguf   # 시험(mytest/code-prog.jsonl): 모델 출력을 Blockly·가짜 실행으로 돌려 동작 확인
    python code_prog.py check-test                # 시험 문항의 채점식이 맞는지 (정답 예시로)

블록 구조: 블록 목록. 블록 하나는 {"b": 블록 이름, 칸 이름: 값} (code_prog.js 맨 위 설명).
합격 (미리 정함): 시험 40문항에서 2B·4B 중 하나가 동작 통과 70% 이상이면 체험 페이지에 붙임. 둘 다 되면 작은 쪽.
결과 (2026-12-15, 선생 데이터 1,426개 + 씨앗 40×3, 학습 PC):
  원본 4B + 블록 설명·예시(약 6천 토큰): 88% (35/40) · 학습 2B: 88% (35/40) · 학습 4B: 92% (37/40)
  → 2B로 (기준대로 작은 쪽). 원본 4B도 설명을 붙이면 비슷하게 되지만 질문마다 긴 글을 읽어야 해서 느림.
  시험 40문항은 직접 쓴 것이라 1~2문항 차이(2B와 4B의 차이)는 우연일 수 있음.
2차 보강 (1차 2B가 할 일이 둘인 요청의 뒷부분을 자주 빠뜨림): 할 일이 여럿인 주제 12개 추가, 판정을 할 일마다 확인으로
  엄하게(모든 후보 다시 판정), 요청 낱말과 동작 이름 기계 검사(MOTION_WORDS). 새 시험 mytest/code-prog2.jsonl 30문항
  (보강을 다 쓴 뒤 씀, 할 일이 여럿인 요청 위주). 바꿀 기준 (미리 정함): 새 2B가 새 시험에서 1차 2B보다 2문항 이상 많고,
  1차 시험(40문항)에서 85% 이상
  → 결과 (2026-12-16): 보강 2B 90%·60%(18/30), 1차 2B 88%·60%(18/30) → 기준 못 넘음(보강 실패). 1차 4B 92%·77%(23/30).
    할 일이 여럿인 요청은 데이터를 늘려도 2B에서 안 늘고 4B에서 늚 → 2B 크기 한계로 봄. 체험 페이지에는 4B(1차)를 권함.
    채점식 2개를 고침(보라 (128,0,128) 인정, "웃고"는 말·기뻐하는 동작 둘 다 인정): 위 숫자는 고치기 전.
  → 체험 페이지에 올리는 4B (out/themaker-code-prog-4b, 12-15 다시 학습한 것): 40문항 95%, 30문항 80% (고친 채점),
    출력 스키마(code-prog.json)를 켜도 같음 → 체험 페이지는 스키마를 켬 (없는 블록·동작 이름이 못 나오게)
  → 원본 4B + 블록 설명·예시(약 6천 토큰): 40문항 88%, 30문항 70% (21/30). 학습 4B가 두 시험 모두 3문항씩 많고,
    질문마다 짧은 시스템 글 한 줄만 읽어 브라우저에서 훨씬 빠름
"""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from code_prog_mock import run as mock_run
from code_sheet import MOTION_NAMES

HERE = Path(__file__).resolve().parent
DEVICES = {"파이보": "pibo", "파이브레인": "pibrain"}
SEED = Path("dataset/code-prog-seed.jsonl")
TEST = Path("mytest/code-prog.jsonl")
LOG = Path("data/code-prog-log.jsonl")
TRAIN = Path("data/code-prog.jsonl")
SEED_TIMES = 3
ROUNDS = 8            # 주제마다 선생에게 묻는 횟수 (한 번에 8개씩)
PASS = 70


def system(device: str) -> str:
    return f"너는 {device} 블록 코딩 도우미야. 학생 요청을 블록 프로그램으로 만들어 JSON 목록으로만 답해."


# ---- 선생에게 보여 줄 블록 설명 (프로그램에 쓰는 블록만)
COMMON = """[흐름] (값 칸은 숫자·글을 그대로 쓰거나 블록 {"b": …})
- {"b":"controls_repeat_ext","TIMES":3,"DO":[…]}  N번 반복
- {"b":"controls_whileUntil","MODE":"WHILE","BOOL":true,"DO":[…]}  계속 반복 (MODE "UNTIL"이면 BOOL이 참이 될 때까지)
- {"b":"controls_for","VAR":"i","FROM":1,"TO":10,"BY":1,"DO":[…]}  i를 FROM부터 TO까지 바꾸며 반복 (거꾸로 셀 때도 BY는 1)
- {"b":"controls_if","IF0":조건,"DO0":[…],"IF1":조건,"DO1":[…],"ELSE":[…]}  만약 (IF1·ELSE는 필요할 때만)
- {"b":"controls_flow_statements","FLOW":"BREAK"}  반복 멈추기
- {"b":"utils_sleep","time":0.5}  초 동안 기다리기 (계속 반복 안에는 꼭 짧게 기다리기를 넣음)
[논리·수]
- {"b":"logic_compare","OP":"EQ","A":…,"B":…}  비교 (OP: EQ NEQ LT LTE GT GTE)
- {"b":"logic_operation","OP":"AND","A":…,"B":…}  그리고/또는 (OP: AND OR), {"b":"logic_negate","BOOL":…} 아니다, 참·거짓은 true/false
- {"b":"math_arithmetic","OP":"ADD","A":…,"B":…}  (OP: ADD MINUS MULTIPLY DIVIDE), {"b":"math_random_int","FROM":1,"TO":6} 무작위 정수
[변수] 이름은 영어 (count, words, dice …)
- {"b":"variables_set","VAR":"count","VALUE":0}, {"b":"variables_get","VAR":"count"}, {"b":"math_change","VAR":"count","DELTA":1}
[말하기·듣기·화면]
- {"b":"speech_tts_play","text":"안녕"}  말하기 (text에 숫자·변수 블록도 됨, 목소리 "voice":"여성 1"은 원할 때만)
- {"b":"speech_stt","timeout":5}  N초 듣고 글자로 (값 블록: 변수에 넣거나 비교에 씀)
- 화면에 글자: {"b":"oled_clear"}, {"b":"oled_draw_text","x":0,"y":0,"text":"안녕"}, {"b":"oled_show"} 차례로
- {"b":"text_print","TEXT":"…"}  코딩 화면(IDE)에 글자 출력"""

DEVICE_DOC = {
    "파이보": """[파이보 몸·눈·센서]
- {"b":"motion_set_motion_dropdown","name":"speak_r2","cycle":3}  동작 N번 (cycle 없으면 1번). 동작 이름(뜻): {motions}
- {"b":"motion_init_motion"}  처음 자세로
- {"b":"motion_set_motor","no":"오른팔[2]","pos":-70}  모터 하나 각도 (no: 오른발[0] 오른다리[1] 오른팔[2] 오른손[3] 목[4] 머리[5] 왼발[6] 왼다리[7] 왼팔[8] 왼손[9])
- {"b":"device_eye_on","val0":255,"val1":0,"val2":0,"val3":255,"val4":0,"val5":0}  눈 색 (오른눈 R G B, 왼눈 R G B, 0~255, 모두 0이면 끔)
- 터치: {"b":"logic_compare","OP":"EQ","A":{"b":"device_get_touch"},"B":"touch"}  (머리를 만지면 "touch", 아니면 "")
- 사람 감지: {"b":"logic_compare","OP":"EQ","A":{"b":"device_get_pir"},"B":"person"}  (사람이 있으면 "person")""",
    "파이브레인": """[파이브레인 불빛·버튼] 파이브레인은 몸·눈·모터·터치·사람 감지가 없음 (동작 블록 쓰지 않음)
- {"b":"device_pibrain_led_on","val0":255,"val1":0,"val2":0}  불빛 색 (R G B, 0~255), {"b":"device_pibrain_led_off"} 불 끄기
- 버튼: {"b":"logic_compare","OP":"EQ","A":{"b":"device_pibrain_button","num":"SW1"},"B":"on"}  (num: SW1~SW4, 누르면 "on", 아니면 "off")""",
}


def doc(device: str) -> str:
    motions = ", ".join(f"{k}({v})" for k, v in MOTION_NAMES.items())
    return DEVICE_DOC[device].replace("{motions}", motions) + "\n" + COMMON


THEMES = {
    "파이보": ["동작 여러 개를 차례로", "동작을 N번 반복", "말하기와 동작을 섞어서", "눈 색 바꾸기와 기다리기", "눈 깜빡이기 반복",
             "터치하면 어떤 일 하기 (계속 반복 안에서 만약)", "터치하면 A 아니면 B", "사람이 오면 반응하기", "터치 횟수 세기 (변수)",
             "숫자 세며 말하기 (controls_for)", "거꾸로 세기", "무작위 숫자·무작위 눈 색", "들은 말 따라 하기·들은 말에 따라 반응",
             "화면에 글자 보여 주기", "모터로 팔·머리 움직이기", "터치할 때까지 기다렸다가 하기", "N초 기다렸다가 하기",
             "조건 두 개 (IF0, IF1)", "반복 멈추기 (BREAK)", "퀴즈·게임처럼 묻고 들은 대답 비교",
             # 2차 보강: 할 일이 둘 이상인 요청 (1차 2B가 뒷부분을 자주 빠뜨림)
             "할 일 두세 가지를 차례로 (동작하고 말하고 눈 바꾸기)", "동작하면서 말하기를 N번 반복 (반복 안에 둘 다)",
             "~하면 A 아니면 B (ELSE에 꼭 다른 일)", "숫자를 세고 나서 동작하기", "말하고 나서 동작하고 처음 자세로",
             "터치하면 동작과 말을 같이", "사람이 오면 눈 색 바꾸고 인사, 가면 눈 끄기", "끄덕·도리도리·손 흔들기처럼 비슷한 동작 가려 쓰기"],
    "파이브레인": ["불빛 색 바꾸기와 기다리기", "불빛 깜빡이기 반복", "버튼 누르면 어떤 일 하기", "버튼 여러 개에 다른 일",
                "버튼 누르는 동안만 불 켜기", "버튼 누른 횟수 세기 (변수)", "숫자 세며 말하기·화면에 보여 주기", "무작위 숫자·무작위 색",
                "들은 말 따라 하기·화면에 쓰기", "버튼 누를 때까지 기다렸다가 하기", "말하기와 불빛을 섞어서", "반복 멈추기 (BREAK)",
                # 2차 보강
                "할 일 두세 가지를 차례로 (불빛 켜고 말하고 화면에 쓰기)", "버튼 누르면 A 아니면 B (ELSE에 꼭 다른 일)",
                "불빛 바꾸면서 말하기를 N번 반복", "숫자를 세고 나서 불빛·말하기"],
}

GEN = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}로 블록 코딩을 배우면서 도우미에게 하는 요청과, 그 요청을 이루는
간단한 블록 프로그램을 쓰는 사람이야. 주제: {theme}
- 요청은 학생 말투로 짧게 (15~40자), 존댓말·반말 섞기. 프로그램은 블록 3~12개 정도로 간단하게
- 아래 [블록]에 있는 블록과 칸 이름만 써. 값 칸에는 숫자·글을 그대로 쓰거나 블록. 블록 묶음 칸(DO 등)은 목록
- 계속 반복(controls_whileUntil WHILE true)하며 센서를 볼 때는 안에 utils_sleep 0.1을 넣어
- 요청에 할 일이 둘 이상이면("~하고", "~하면서", "~하면 A 아니면 B", "~하고 나서") 하나도 빠뜨리지 말고 모두 넣어
- 요청에 없는 일은 넣지 말 것 (요청에 없는 말을 덧붙이지 말 것). 서로 다른 요청 8개
[블록]
{doc}
[예시]
{examples}
JSON 하나로만 답해: {{"예": [{{"요청": "학생 요청", "프로그램": [블록 목록]}}, …]}}"""

JUDGE = """학생이 교육용 로봇 {device}에게 한 요청과, 그 요청으로 만든 파이썬 프로그램이야. 요청을 할 일 하나하나로 나누고
(예: "인사를 세 번 하면서 안녕이라고 말해" → 인사 동작 3번, 안녕이라고 말하기 3번), 프로그램에 할 일마다 있는지 확인해.
하나라도 빠졌거나, 동작·색·횟수가 다르거나, 요청에 없는 엉뚱한 일(요청에 없는 말을 덧붙이는 것 포함)이 있으면 "아니오".
(센서를 계속 보는 프로그램은 끝나지 않아도 됨)
참고: device.get_touch()는 머리를 만지면 'touch', device.get_pir()는 사람이 있으면 'person', 파이브레인 device.get_button(n)는
누르면 'on'. eye_on(오른R,G,B, 왼R,G,B), led_on(R,G,B). 동작 이름(뜻): {motions}
[요청] {q}
[파이썬]
{python}
JSON 하나로만: {{"할 일": ["…"], "빠진 것": ["…"], "답": "예" 또는 "아니오"}}"""

#: 요청에 이 낱말이 있으면 동작은 이 이름(앞부분) 중 하나여야 함 (파이보, 기계로 거름: 1차 2B가 도리도리에 head_h를 씀)
MOTION_WORDS = {"도리도리": ("no_h",), "끄덕": ("yes_h",), "손 흔들": ("speak_r2", "speak_l2"), "손흔들": ("speak_r2", "speak_l2"),
                "박수": ("clapping",), "만세": ("cheer",), "하이파이브": ("hifive",), "기지개": ("wake_up",),
                "인사": ("greeting", "bow"), "춤": ("dance", "wave")}


def motion_words_ok(q: str, trace) -> bool:
    got = motions(trace)
    for word, names in MOTION_WORDS.items():
        if word in q and not any(m.startswith(names) for m in got):
            return False
    return True


def run_programs(device: str, items: list[tuple[str, object]]) -> dict[str, dict]:
    """[(id, 블록 구조)] → {id: {"ok", "python" | "error"}} (code_prog.js, IDE와 같은 Blockly)."""
    if not items:
        return {}
    inp = "".join(json.dumps({"id": i, "program": p}, ensure_ascii=False) + "\n" for i, p in items)
    out = subprocess.run(["node", str(HERE / "code_prog.js"), "run", DEVICES[device]], input=inp,
                         capture_output=True, text=True, check=True).stdout
    return {r["id"]: r for r in map(json.loads, out.splitlines()) if r.get("id") is not None}


def catalog(device: str) -> list[dict]:
    out = subprocess.run(["node", str(HERE / "code_prog.js"), "catalog", DEVICES[device]], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def schema(device: str) -> dict:
    """모델 출력을 묶는 JSON 스키마 (llama-server·wllama의 response_format): 블록 이름은 기기 블록 상자의 것만,
    파이보 동작 블록의 name은 동작 목록 안에서만. 칸 이름·값의 맞고 틀림은 여전히 Blockly가 검사."""
    cat = catalog(device)
    types = sorted(b["type"] for b in cat)
    defs = {"val": {"anyOf": [{"type": "number"}, {"type": "string"}, {"type": "boolean"}, {"$ref": "#/$defs/blk"},
                              {"type": "array", "items": {"$ref": "#/$defs/blk"}}]}}
    motion = next((b for b in cat if b["type"] == "motion_set_motion_dropdown"), None)
    branches = []
    if motion:
        names = [v for _, v in motion["fields"]["name"]]
        defs["motion"] = {"type": "object", "properties": {"b": {"const": "motion_set_motion_dropdown"}, "name": {"enum": names},
                                                           "cycle": {"$ref": "#/$defs/val"}},
                          "required": ["b", "name"], "additionalProperties": False}
        branches.append({"$ref": "#/$defs/motion"})
        types = [t for t in types if t != "motion_set_motion_dropdown"]
    defs["other"] = {"type": "object", "properties": {"b": {"enum": types}}, "required": ["b"],
                     "additionalProperties": {"$ref": "#/$defs/val"}}
    branches.append({"$ref": "#/$defs/other"})
    defs["blk"] = {"anyOf": branches}
    return {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/blk"}, "$defs": defs}


WEB = HERE / "release" / "space-themaker" / "code-prog.json"


def web(args):
    """체험 페이지가 쓰는 시스템 글·스키마 (code-prog.json): 학습 때와 글자까지 같게."""
    data = {"system": {d: system(d) for d in DEVICES}, "schema": {d: schema(d) for d in DEVICES}}
    WEB.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(WEB, f"{WEB.stat().st_size // 1024}KB")


def compact(program) -> str:
    return json.dumps(program, ensure_ascii=False, separators=(",", ":"))


def parse_program(text: str):
    """모델·선생 대답에서 블록 목록을 꺼냄 (```json 감쌈, 앞뒤 말 허용)."""
    t = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    s, e = t.find("["), t.rfind("]")
    if s < 0 or e <= s:
        return None
    try:
        p = json.loads(t[s:e + 1])
    except json.JSONDecodeError:
        return None
    return p if isinstance(p, list) else None


# ---- 동작 기록을 보는 도우미 (시험 채점식에서 씀): t = 기록 [[이름, 인자, 이름 붙은 인자], …]
def n(t, name):
    return sum(1 for c in t if c[0] == name)


def first(t, name):
    return next((i for i, c in enumerate(t) if c[0] == name), 10**9)


def motions(t):
    out = []
    for name, args, kw in t:
        if name == "motion.set_motion":
            cyc = args[1] if len(args) > 1 else kw.get("cycle", 1)
            try:
                cyc = int(cyc)
            except (TypeError, ValueError):
                cyc = 1
            out += [str(args[0] if args else kw.get("name"))] * max(cyc, 0)
    return out


def said(t):
    return [_s(kw.get("text", args[0] if args else "")) for name, args, kw in t if name == "speech.tts"]


def shown(t):
    return [_s(args[1] if len(args) > 1 else kw.get("text", "")) for name, args, kw in t if name == "oled.draw_text"]


def eyes(t):
    return [tuple(int(x) for x in args) for name, args, kw in t if name == "device.eye_on" and len(args) == 6]


def leds(t):
    return [tuple(int(x) for x in args) for name, args, kw in t if name == "device.led_on" and len(args) == 3]


def motors(t):
    return [(int(args[0]), float(args[1])) for name, args, kw in t if name == "motion.set_motor" and len(args) >= 2]


def slept(t):
    return sum(float(args[0]) for name, args, kw in t if name == "time.sleep" and args)


def _s(x):
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x)


HELPERS = {"n": n, "first": first, "motions": motions, "said": said, "shown": shown, "eyes": eyes, "leds": leds,
           "motors": motors, "slept": slept, "any": any, "all": all, "sum": sum, "len": len, "min": min, "max": max}


def check_runs(python: str, runs: list[dict]) -> tuple[bool, str]:
    for r in runs:
        out = mock_run(python, r.get("scenario") or {})
        if not out["ok"]:
            return False, "실행 오류: " + str(out["error"])
        try:
            good = bool(eval(r["check"], {"__builtins__": {}}, {**HELPERS, "t": out["trace"]}))   # noqa: S307 (채점식은 직접 쓴 것)
        except Exception as e:                       # noqa: BLE001
            good, out["error"] = False, f"채점식 오류: {e}"
        if not good:
            return False, f"동작이 다름 ({r['check']})"
    return True, ""


# ---- 선생 데이터
def read_log() -> dict:
    out = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def seeds() -> list[dict]:
    return [json.loads(x) for x in SEED.read_text(encoding="utf-8").splitlines() if x.strip()]


def gen(args):
    from teacher import ask, first_json, load_teacher

    done = read_log()
    rng = random.Random(0)
    sd = seeds()
    jobs = []
    for device, themes in THEMES.items():
        mine = [s for s in sd if s["device"] == device]
        for theme in themes:
            for r in range(ROUNDS):
                key = f"gen|{device}|{theme}|{r}"
                if key in done:
                    continue
                ex = "\n".join(json.dumps({"요청": s["q"], "프로그램": s["program"]}, ensure_ascii=False)
                               for s in rng.sample(mine, min(5, len(mine))))
                jobs.append((key, device, GEN.format(device=device, theme=theme, doc=doc(device), examples=ex)))
    print(f"요청·프로그램 만들기: {len(jobs)}묶음 남음", flush=True)
    llm = load_teacher(memory=0.85) if jobs else None
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(jobs), 64):
            part = jobs[i:i + 64]
            outs = ask(llm, [p for _, _, p in part], 4096, think=False)
            for (key, device, _), out in zip(part, outs):
                items = []
                for x in (first_json(out) or {}).get("예", []):
                    if isinstance(x, dict) and isinstance(x.get("프로그램"), list) and str(x.get("요청", "")).strip():
                        items.append({"q": str(x["요청"]).strip(), "program": x["프로그램"]})
                rec = {"key": key, "device": device, "items": items}
                done[key] = rec
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {min(i + 64, len(jobs))}/{len(jobs)}", flush=True)
    # 검사: Blockly에 올라가고 → 가짜로 돌려 오류가 없고 → 선생이 요청대로라고 판정한 것만
    # 판정은 2차 기준(할 일마다 확인, 동작 낱말 검사)으로 모두 다시: 키 judge2|
    cands = [(rec["device"], f"{rec['key']}|{k}", it) for rec in done.values() if rec["key"].startswith("gen|")
             for k, it in enumerate(rec["items"])]
    todo, failed = [], []
    why = Counter()
    for device in DEVICES:
        mine = [(cid, it) for d, cid, it in cands if d == device and f"judge2|{cid}" not in done]
        res = run_programs(device, [(cid, it["program"]) for cid, it in mine])
        for cid, it in mine:
            r = res.get(cid, {})
            if not r.get("ok"):
                why["Blockly에 안 올라감"] += 1
                failed.append({"key": f"judge2|{cid}", "ok": False, "why": "blockly: " + str(r.get("error", ""))[:200]})
                continue
            out = mock_run(r["python"], {"touch": ["", "touch"] * 3, "pir": ["", "person"] * 3, "stt": ["안녕"],
                                         "button": {str(k): ["off", "on"] * 3 for k in range(1, 5)}, "limit": 120})
            if not out["ok"]:
                why["실행 오류"] += 1
                failed.append({"key": f"judge2|{cid}", "ok": False, "why": "run: " + str(out["error"])[:200]})
                continue
            if device == "파이보" and not motion_words_ok(it["q"], out["trace"]):
                why["동작 이름이 요청 낱말과 다름"] += 1
                failed.append({"key": f"judge2|{cid}", "ok": False, "why": "motion: 요청 낱말과 다른 동작"})
                continue
            todo.append((cid, device, it, r["python"]))
    with LOG.open("a", encoding="utf-8") as f:
        for rec in failed:
            done[rec["key"]] = rec
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"검사: 후보 {len(cands)}, 판정할 것 {len(todo)} · " + ", ".join(f"{k} {v}" for k, v in why.items()), flush=True)
    if todo and llm is None:
        llm = load_teacher(memory=0.85)
    motions_doc = ", ".join(f"{k}({v})" for k, v in MOTION_NAMES.items())
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 128):
            part = todo[i:i + 128]
            outs = ask(llm, [JUDGE.format(device=device, motions=motions_doc, q=it["q"], python=python)
                             for _, device, it, python in part], 400, think=False)
            for (cid, device, it, python), out in zip(part, outs):
                j = first_json(out) or {}
                missing = [x for x in (j.get("빠진 것") or []) if str(x).strip() and str(x).strip() not in ("없음", "-")]
                rec = {"key": f"judge2|{cid}", "ok": str(j.get("답", "")).strip().startswith("예") and not missing,
                       "missing": missing, "python": python}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  판정 {min(i + 128, len(todo))}/{len(todo)}", flush=True)
    print("끝: python code_prog.py build", flush=True)


def build(args):
    done = read_log()
    test = {re.sub(r"\s", "", json.loads(x)["q"]) for x in TEST.read_text(encoding="utf-8").splitlines()}
    rows, why, seen = [], Counter(), set()
    for rec in done.values():
        if not rec["key"].startswith("gen|"):
            continue
        for k, it in enumerate(rec["items"]):
            j = done.get(f"judge2|{rec['key']}|{k}")
            if not j:
                why["검사 안 됨"] += 1
                continue
            if not j["ok"]:
                why[(j.get("why") or "선생이 아니라고 함").split(":")[0]] += 1
                continue
            q = re.sub(r"\s+", " ", it["q"]).strip()
            key = (rec["device"], re.sub(r"\s", "", q))
            if key in seen or key[1] in test:
                why["같은 요청·시험과 같음"] += 1
                continue
            seen.add(key)
            rows.append({"device": rec["device"], "q": q, "program": it["program"]})
    by_dev = Counter(r["device"] for r in rows)
    sd = seeds()
    rows += sd * SEED_TIMES
    random.Random(0).shuffle(rows)
    TRAIN.write_text("".join(json.dumps({"kind": "code-prog", "messages": [
        {"role": "system", "content": system(r["device"])}, {"role": "user", "content": r["q"]},
        {"role": "assistant", "content": compact(r["program"])}]}, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{TRAIN}: {len(rows)}개 (선생 {dict(by_dev)}, 씨앗 {len(sd)} × {SEED_TIMES})", flush=True)
    print("뺀 것: " + ", ".join(f"{k} {v}" for k, v in why.most_common()), flush=True)


def score(args):
    from export import post, server

    gguf = Path(args.gguf)
    test_file = Path(args.test) if args.test else TEST
    tests = [json.loads(x) for x in test_file.read_text(encoding="utf-8").splitlines()]
    res = Counter()
    schemas = {d: schema(d) for d in DEVICES} if args.schema else {}
    lines = [f"# {gguf.name} (블록 프로그램 시험{', 스키마로 묶음' if args.schema else ''})\n"]
    with server(gguf, 8404, ctx=8192 if args.prompt_doc else 4096) as url:   # 블록 설명·예시를 붙이면 약 6천 토큰
        outs = []
        for r in tests:
            body = {"messages": [{"role": "system", "content": system(r["device"])}, {"role": "user", "content": r["q"]}],
                    "temperature": 0.0, "max_tokens": 700, "chat_template_kwargs": {"enable_thinking": False}}
            if args.schema:          # 출력을 스키마로 묶음 (체험 페이지와 같게)
                body["response_format"] = {"type": "json_schema", "json_schema": {"name": "prog", "schema": schemas[r["device"]]}}
            if args.prompt_doc:      # 학습하지 않은 원본 모델: 블록 설명과 예시를 시스템 글에 붙여 물음
                ex = "\n".join(f"요청: {s['q']}\n답: {compact(s['program'])}" for s in seeds() if s["device"] == r["device"])
                body["messages"][0]["content"] += "\n[블록]\n" + doc(r["device"]) + "\n[예시]\n" + ex
            outs.append(post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or "")
    by_dev = defaultdict(Counter)
    for r, out in zip(tests, outs):
        d = r["device"]
        prog = parse_program(out)
        if prog is None:
            status, detail, python = "JSON 아님", out[:200], ""
        else:
            b = run_programs(d, [("x", prog)]).get("x", {})
            if not b.get("ok"):
                status, detail, python = "Blockly 오류", str(b.get("error"))[:200], ""
            else:
                python = b["python"]
                good, why = check_runs(python, r["runs"])
                status, detail = ("통과", "") if good else ("동작 다름", why)
        by_dev[d][status] += 1
        res[status] += 1
        lines.append(f"- {'O' if status == '통과' else 'X'} [{d}] {r['q']} → {status} {detail}\n  - `{compact(prog) if prog else out[:300]}`")
        if python:
            lines.append("  ```python\n" + "\n".join("  " + x for x in python.split("\n\n")[-1].splitlines()) + "\n  ```")
    total = sum(res.values())
    pct = 100 * res["통과"] / total
    out_dir = Path("results-code")
    out_dir.mkdir(exist_ok=True)
    tag = "" if test_file == TEST else "-" + test_file.stem
    md = out_dir / f"prog{tag}-{gguf.stem}{'-doc' if args.prompt_doc else ''}{'-schema' if args.schema else ''}.md"
    head = [f"- 동작 통과: {pct:.0f}% ({res['통과']}/{total})"] + \
           [f"- {d}: 통과 {c['통과']}/{sum(c.values())} · " + ", ".join(f"{k} {v}" for k, v in c.items() if k != "통과")
            for d, c in by_dev.items()] + [f"- 판정: {'합격' if pct >= PASS else '불합격'} (기준 {PASS}% 이상)"]
    md.write_text(lines[0] + "\n".join(head) + "\n\n" + "\n".join(lines[1:]) + "\n", encoding="utf-8")
    print(f"## {gguf.name}{' (블록 설명을 붙여 물음)' if args.prompt_doc else ''}{' (스키마로 묶음)' if args.schema else ''}"
          f" · 블록 프로그램 시험 ({test_file.name})")
    print("\n".join(head))
    print(f"- 문항마다: {md}")


def check_test(args):
    """시험 채점식 확인: 정답 예시(mytest/code-prog-gold.jsonl)가 모두 통과해야 함."""
    gold_file = Path(getattr(args, "gold", None) or "mytest/code-prog-gold.jsonl")
    test_file = Path(getattr(args, "test", None) or TEST)
    gold = {json.loads(x)["q"]: json.loads(x)["program"] for x in gold_file.read_text(encoding="utf-8").splitlines()}
    bad = 0
    for r in map(json.loads, test_file.read_text(encoding="utf-8").splitlines()):
        prog = gold.get(r["q"])
        if prog is None:
            print("정답 예시 없음:", r["q"])
            bad += 1
            continue
        b = run_programs(r["device"], [("x", prog)])["x"]
        if not b.get("ok"):
            print("Blockly 오류:", r["q"], b.get("error"))
            bad += 1
            continue
        good, why = check_runs(b["python"], r["runs"])
        if not good:
            print("통과 못 함:", r["q"], why)
            bad += 1
    print(f"정답 예시 확인: 틀림 {bad}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    sub.add_parser("build")
    sub.add_parser("check-test")
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--prompt-doc", action="store_true", help="학습 안 한 원본 모델: 블록 설명·예시를 시스템 글에 붙여 물음")
    s.add_argument("--test", help="시험 파일 (기본 mytest/code-prog.jsonl)")
    s.add_argument("--schema", action="store_true", help="출력을 JSON 스키마로 묶음 (없는 블록·동작 이름이 못 나오게, 체험 페이지와 같게)")
    sub.add_parser("web")
    c = sub.choices["check-test"]
    c.add_argument("--test", help="시험 파일 (기본 mytest/code-prog.jsonl)")
    c.add_argument("--gold", help="정답 예시 파일 (기본 mytest/code-prog-gold.jsonl)")
    args = p.parse_args()
    {"gen": gen, "build": build, "score": score, "check-test": check_test, "web": web}[args.cmd](args)


if __name__ == "__main__":
    main()
