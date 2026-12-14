"""코딩 도우미 다시 하기(고르기 방식)의 API 요약: 기기마다 블록·함수를 한 줄씩 (data/code-units.jsonl에서).

찾기(RAG)로 설명 3개만 붙이던 방식은 정답을 못 찾으면 4B도 절반 넘게 틀렸음. 파이보 API는 작아서(블록 105, 함수 116)
요약 전체를 시스템 글에 항상 넣고, 모델은 이 목록의 번호(B12, F7)와 고르는 값만 고르게 함. 블록 모양·코드는 앱이
설명 파일에서 그대로 꺼냄 (이름·인자를 모델이 지어낼 수 없게).

    python code_sheet.py --device 파이보                 # 요약 보기 + 크기 (글자 수, 토크나이저가 있으면 토큰 수)
    python code_sheet.py --device 파이보 --blocks-only    # 블록만 (학생은 주로 블록 코딩)
    python code_sheet.py --all --tokenizer Qwen/Qwen3.5-4B   # 두 기기 크기만

한 줄: 번호 | 이름(블록 모양 또는 함수 부르는 모양) | 한 줄 뜻 | 고르는 값(있으면 모두)
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

UNITS = Path("data/code-units.jsonl")


#: 파이보 동작(motion_db) 이름의 뜻. 확인: openpibo-os.pibo 의 play/content.json(조종하기), tools/static/index.js
#: (도구 화면 예제 이름), chat/run_chat.py MOTIONS(손흔들기 speak_r2·l2, 춤 wave1~6), openpibo/motion.py(stop = 처음 자세).
#: 번호만 다른 것(forward2, dance2 …)은 같은 갈래로 봄. 저장소에 뜻이 없던 것(lookup = 살펴보기, sleep, breath, speak_* 등)은 사용자 확인
MOTION_NAMES = {
    "stop": "멈춤·처음 자세", "lookup": "살펴보기", "left": "왼쪽으로 돌기", "left_half": "왼쪽으로 조금", "right": "오른쪽으로 돌기",
    "right_half": "오른쪽으로 조금", "forward1": "앞으로", "forward2": "앞으로", "backward1": "뒤로", "backward2": "뒤로",
    "step1": "제자리 걸음", "step2": "제자리 걸음", "hifive": "하이파이브", "cheer1": "만세", "cheer2": "만세", "cheer3": "만세",
    "wave1": "물결·춤", "wave2": "물결·춤", "wave3": "물결·춤", "wave4": "물결·춤", "wave5": "물결·춤", "wave6": "물결·춤",
    "think1": "생각하기", "think2": "생각하기", "think3": "생각하기", "think4": "생각하기",
    "wake_up1": "기지개", "wake_up2": "기지개", "wake_up3": "기지개", "hey1": "이봐", "hey2": "이봐",
    "yes_h": "끄덕", "no_h": "도리도리", "head_h": "고개 돌리기", "spin_h": "빙글", "clapping1": "박수", "clapping2": "박수",
    "handshaking": "악수", "bow": "꾸벅 인사", "greeting": "인사", "hand1": "손 동작", "hand2": "손 동작", "hand3": "손 동작",
    "hand4": "손 동작", "foot1": "발 동작", "foot2": "발 동작", "foot3": "발 동작", "speak1": "말하기", "speak2": "말하기",
    "speak_r2": "손흔들기", "speak_l2": "손흔들기", "welcome": "환영", "happy1": "기뻐", "happy2": "기뻐", "happy3": "기뻐",
    "excite1": "신나", "excite2": "신나", "boring1": "심심해", "boring2": "심심해", "sad1": "슬퍼", "sad2": "슬퍼", "sad3": "슬퍼",
    "handup_r": "오른손 들기", "handup_l": "왼손 들기", "look_r": "오른쪽 보기", "look_l": "왼쪽 보기",
    "dance1": "춤", "dance2": "춤", "dance3": "춤", "dance4": "춤", "dance5": "춤",
    "stop_body": "몸 멈춤", "sleep": "잠자기", "breath1": "숨쉬기", "breath2": "숨쉬기",
                "breath3": "숨쉬기", "breath_long": "길게 숨쉬기", "speak_n1": "말하기", "speak_n2": "말하기",
                "speak_q": "묻는 말하기", "speak_r1": "말하기(오른손)", "speak_l1": "말하기(왼손)",
}
MOTION_GUESS: dict[str, str] = {}   # 짐작한 것 없음 (모두 사용자 확인)


def load(device: str) -> list[dict]:
    return [u for u in map(json.loads, UNITS.read_text(encoding="utf-8").splitlines()) if u["device"] == device]


def first_sentence(text: str, limit: int = 60) -> str:
    t = re.sub(r"\s+", " ", (text or "").split("example::")[0].split("\n\n")[0]).strip()
    t = re.split(r"(?<=[.다요])\s", t)[0]
    t = re.sub(r"^\(인터넷 필요!\)\s*", "(인터넷) ", t)
    return t if len(t) <= limit else t[:limit - 1] + "…"


def choices(u: dict) -> str:
    """고르는 칸(드롭다운)의 값. "폴더 선택"·"파일 선택" 같은 빈 안내 값은 뺌."""
    out = []
    for f in u.get("fields", []):
        if f.get("type") != "field_dropdown":
            continue
        opts = [label for label, value in f.get("options", []) if value not in ("", None)]
        if f["name"] == "name" and any(o in MOTION_NAMES for o in opts):   # 동작 이름에 뜻을 붙임: forward1(앞으로)
            opts = [f"{o}({MOTION_NAMES.get(o) or MOTION_GUESS.get(o, '?')})" for o in opts]
        if opts:
            out.append(f"{f['name']}: " + ", ".join(opts))
    return " / ".join(out)


def sheet(device: str, blocks_only: bool = False) -> tuple[str, dict[str, str]]:
    """(요약 글, 번호 → 설명 id)."""
    rows, ids = [], {}
    units = load(device)
    for kind, tag in (("block", "B"), ("func", "F")):
        if blocks_only and kind == "func":
            continue
        n = 0
        for u in units:
            if u["kind"] != kind:
                continue
            n += 1
            key = f"{tag}{n}"
            ids[key] = u["id"]
            if kind == "block":
                name = "「" + (u.get("shape") or u.get("name") or u["text"]) + "」"
                mean = first_sentence(u.get("tooltip") or u.get("guide") or "")
            else:
                name = f"{u['instance']}.{u['signature']}" if u.get("instance") else f"{u['alias']}.{u['signature']}"
                mean = first_sentence(u.get("doc") or "")
            line = f"{key} | {name} | {mean}"
            if c := choices(u):
                line += f" | {c}"
            rows.append(line)
    return "\n".join(rows), ids


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", choices=["파이보", "파이브레인"])
    p.add_argument("--all", action="store_true")
    p.add_argument("--blocks-only", action="store_true")
    p.add_argument("--tokenizer", help="토큰 수를 셀 토크나이저 (예: Qwen/Qwen3.5-4B). 없으면 글자 수만")
    args = p.parse_args()
    tok = None
    if args.tokenizer:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(args.tokenizer)
    for device in (["파이보", "파이브레인"] if args.all else [args.device or "파이보"]):
        for blocks_only in ([False, True] if args.all else [args.blocks_only]):
            text, ids = sheet(device, blocks_only)
            if not args.all:
                print(text)
            size = f"{len(text):,}자" + (f", {len(tok(text)['input_ids']):,}토큰" if tok else "")
            print(f"# {device}{' 블록만' if blocks_only else ''}: {len(ids)}줄, {size}")


if __name__ == "__main__":
    main()
