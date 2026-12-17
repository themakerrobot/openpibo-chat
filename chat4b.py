"""themaker-4b 도구 없는 판(체험 페이지 "기타 → 대화", 기기에는 안 들어감)의 학습 데이터.

- 대화: dataset/themaker-{ko,en}-chat.jsonl 그대로 + 직접 쓴 대화(extra.txt, extra-en.txt) 세 번씩
- 도구 대화(dataset/themaker-{ko,en}-tools.jsonl):
  - 도구를 안 부르는 대화(불빛 이야기만 하는 것 등)는 그대로
  - 도구를 부르는 대화는 마지막 대답을 "여기서는 불빛·움직이기·보기를 할 수 없다"는 정직한 말로 바꿔, 도구(갈래)마다
    고르게 언어마다 PER_LANG개만 (같은 말이 너무 많이 반복되지 않게). 바꾼 말은 이 파일에 직접 쓴 것
- 모든 대화를 도구 목록 없이 (train.py --no-tools)

    python chat4b.py build     # → data/train-themaker-chat4b.jsonl

결과 (2026-12-17, train_4b_chat.sh): 불합격 → 올리지 않음 (web/themaker-4b.gguf는 그대로 themaker-all-4b)
  확인·이어 묻기  한국어 88%·96% → 79%·86% (-9·-10), 영어 82%·89% → 81%·86%
  도구 없이 부탁에 한 척(낱말로 대강, 40개 중): 지금 4B 한국어 16·영어 0 → 새 4B 한국어 13·영어 0
  도구 대화 안의 앞쪽 대화 차례들(여러 차례짜리)도 대화 실력에 보탬이 됐던 것으로 보임 (추정)

2차 (cont): 처음부터가 아니라 지금 4B(themaker-all-4b, 대화 실력 그대로)에서 이어 짧게 학습
  - 도구를 부르는 대화는 언어마다 CONT_CANT개를 '할 수 없어요'로 (앞쪽 대화 차례는 그대로 둠)
  - 도구 안 부르는 도구 대화 전부 + 대화 파일에서 언어마다 CONT_REPLAY개를 섞어 원래 대화를 잊지 않게
  - 직접 쓴 대화 한 번씩. 도구 목록 없이, 낮은 학습률(5e-6) 1에폭 (train_4b_chat2.sh)
    python chat4b.py cont      # → data/train-themaker-chat4b-cont.jsonl
  결과 (2026-12-17): 한국어 확인·이어 84%·89% (지금 4B 88%·96%, -4·-7), 영어 82%·89% (같음), 한 척 한국어 6·영어 0
  → 1차보다 나아졌지만 미리 정한 기준(3%p, 2개)에 못 미쳐 불합격. 다음: 시스템 글에 한 줄(NOTE)만 붙여 보기 (eval_note.sh)
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "train-themaker-chat4b.jsonl"
import os
PER_LANG = int(os.environ.get("CANT", 900))   # 언어마다 "할 수 없어요"로 바꿔 넣는 도구 부탁 대화 수 (갈래마다 고르게). CANT=0이면 대화만

# 도구 없이 부탁받았을 때의 대답 (이 파일에 직접 씀). 한 척하지 않고, 짧게 이유를 말하고 대화로 이어 감
CANT = {
    "ko": {
        "light": ["여기서는 제가 불빛을 바꿀 수 없어요. 대신 좋아하는 색이 뭔지 알려 줄래요?",
                  "아쉽지만 이 화면에는 불빛이 없어요. 그 색을 고른 까닭이 궁금해요.",
                  "지금은 불을 켜거나 끌 수 없어요. 대신 이야기는 얼마든지 할 수 있어요.",
                  "저는 여기서 말로만 이야기할 수 있어서 불빛은 못 바꿔요. 다른 이야기 해 볼까요?",
                  "불빛 기능은 로봇에 있을 때만 돼요. 지금은 이야기 친구가 되어 줄게요."],
        "move": ["여기서는 제가 움직일 수 없어요. 대신 말로 힘껏 응원할게요.",
                 "아쉽지만 지금은 몸이 없어서 동작은 못 해요. 같이 이야기해요.",
                 "이 화면에서는 움직이는 기능이 없어요. 대신 재미있는 이야기 들려줄래요?",
                 "동작은 로봇에 있을 때만 할 수 있어요. 지금은 말로 함께할게요.",
                 "몸을 움직일 수는 없지만 마음으로는 같이 하고 있어요."],
        "look": ["저는 지금 카메라로 볼 수 없어요. 앞에 뭐가 있는지 말해 줄래요?",
                 "여기서는 주변을 볼 수 없어요. 무엇이 보이는지 알려 주면 같이 이야기해요.",
                 "아쉽지만 눈으로 볼 수는 없어요. 어떤 게 궁금했어요?",
                 "보는 기능은 로봇에 있을 때만 돼요. 대신 설명해 주면 잘 들을게요."],
    },
    "en": {
        "light": ["I can't change any lights here. What's your favorite color, though?",
                  "Sorry, there's no light on this screen. Why did you pick that color?",
                  "I can't turn lights on or off right now, but I'm happy to keep talking.",
                  "I can only talk here, so I can't change the light. Want to talk about something else?",
                  "The light only works when I'm in the robot. For now, I can be your chat buddy."],
        "move": ["I can't move here, but I can cheer for you with words!",
                 "Sorry, I don't have a body right now, so I can't do moves. Let's keep talking.",
                 "There's no moving on this screen. Can you tell me a fun story instead?",
                 "I can only do moves when I'm in the robot. For now, I'll join you with words.",
                 "I can't move, but I'm with you in spirit."],
        "look": ["I can't see through a camera right now. Can you tell me what's in front of you?",
                 "I can't look around here. Tell me what you see, and we can talk about it.",
                 "Sorry, I can't see anything. What did you want to know?",
                 "Looking only works when I'm in the robot. If you describe it, I'll listen."],
    },
}


# 도구 대화의 앞쪽 차례에 도구 호출 없이 "파란색으로 바꿀게요"만 남은 대답 (한국어 67개, 영어 0개): 도구가 없으면 한 척이 됨
# → 도구 없는 판에서는 '할 수 없어요'로 바꿈 (지금 4B가 한국어 불빛 부탁에만 한 척하는 까닭으로 보임)
import re
LIGHT_DID = re.compile(r"(켤게|켜 ?드릴|바꿀게|꺼 ?줄게|꺼 볼게|끌게)")
LIGHT_ASK = re.compile(r"(불|색|켜|꺼)")


def fix_history(msgs: list[dict], lang: str, rng: random.Random) -> tuple[list[dict], int]:
    out, n = [], 0
    for i, m in enumerate(msgs):
        if (lang == "ko" and m["role"] == "assistant" and not m.get("tool_calls") and LIGHT_DID.search(m.get("content") or "")
                and i > 0 and LIGHT_ASK.search(msgs[i - 1].get("content") or "")):
            m = {"role": "assistant", "content": rng.choice(CANT[lang]["light"])}
            n += 1
        out.append(m)
    return out, n


# 도구 없는 화면에서 시스템 글 끝에 붙이는 한 줄 (환경 변수 SYSTEM_NOTE=1일 때만, 시험용. 체험 페이지에도 같은 글)
NOTE = {"ko": " 지금은 화면 속에서 말로만 이야기해서 불빛을 바꾸거나 움직이거나 카메라로 볼 수는 없어.",
        "en": " Right now you only chat on a screen, so you can't change lights, move, or see through a camera."}


def system_note(lang: str) -> str:
    import os
    return NOTE.get(lang, "") if os.environ.get("SYSTEM_NOTE") == "1" else ""


def extra_rows(lang: str) -> list[str]:
    from train import read_extra

    f = ROOT / "dataset" / ("extra.txt" if lang == "ko" else "extra-en.txt")
    return [json.dumps(e, ensure_ascii=False) for e in read_extra(f, lang)] * 3 if f.exists() else []


def convert_tools(lang: str, rng: random.Random) -> tuple[list[dict], Counter]:
    """도구 대화 → (도구 안 부르는 것 그대로 + 부르는 것은 '할 수 없어요'로 바꿔 갈래마다 고르게)."""
    keep, by_tool, fixed = [], {"light": [], "move": [], "look": []}, 0
    for line in (ROOT / "dataset" / f"themaker-{lang}-tools.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        msgs, k = fix_history(r["messages"], lang, rng)
        fixed += k
        last = msgs[-1]
        if not last.get("tool_calls"):
            keep.append({"kind": "chat", "messages": msgs})
            continue
        name = last["tool_calls"][0]["function"]["name"]
        if name in by_tool:
            by_tool[name].append(msgs[:-1])
    n = Counter(keep=len(keep), fixed=fixed)
    each = PER_LANG // len(by_tool)
    for name, convs in by_tool.items():
        rng.shuffle(convs)
        for msgs in convs[:each]:
            keep.append({"kind": "cant", "messages": msgs + [{"role": "assistant", "content": rng.choice(CANT[lang][name])}]})
            n[name] += 1
    return keep, n


CONT = ROOT / "data" / "train-themaker-chat4b-cont.jsonl"
CONT_CANT = 1500        # 언어마다 (갈래마다 500)
CONT_REPLAY = 4000      # 언어마다 대화 파일에서 섞는 수


def build_cont() -> None:
    global PER_LANG
    rng = random.Random(1)
    rows = []
    for lang in ("ko", "en"):
        PER_LANG = CONT_CANT
        tools, n = convert_tools(lang, rng)
        chat = (ROOT / "dataset" / f"themaker-{lang}-chat.jsonl").read_text(encoding="utf-8").splitlines()
        replay = rng.sample(chat, min(CONT_REPLAY, len(chat)))
        extra = sorted(set(extra_rows(lang)))
        rows += [json.dumps(t, ensure_ascii=False) for t in tools] + replay + extra
        print(f"{lang}: 할 수 없어요 (불빛 {n['light']}, 움직이기 {n['move']}, 보기 {n['look']}, 앞 차례 '바꿀게요' 고침 {n['fixed']}), 도구 안 부르는 대화 {n['keep']}, "
              f"대화 섞기 {len(replay)}, 직접 쓴 대화 {len(extra)}", flush=True)
    rng.shuffle(rows)
    for line in rows:
        assert '"tool_calls"' not in line, line[:200]
    CONT.parent.mkdir(exist_ok=True)
    CONT.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{CONT.relative_to(ROOT)}: {len(rows)}개", flush=True)


def build() -> None:
    rng = random.Random(0)
    rows = []
    for lang in ("ko", "en"):
        chat = (ROOT / "dataset" / f"themaker-{lang}-chat.jsonl").read_text(encoding="utf-8").splitlines()
        tools, n = convert_tools(lang, rng)
        extra = extra_rows(lang)
        rows += chat + [json.dumps(t, ensure_ascii=False) for t in tools] + extra
        print(f"{lang}: 대화 {len(chat)}, 도구 안 부르는 대화 {n['keep']}, 할 수 없어요로 바꾼 것 "
              f"(불빛 {n['light']}, 움직이기 {n['move']}, 보기 {n['look']}), 직접 쓴 대화 {len(extra)}(세 번씩)", flush=True)
    rng.shuffle(rows)
    for line in rows:                       # 도구 호출이 남으면 안 됨
        assert '"tool_calls"' not in line, line[:200]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(rows)}개", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] not in (["build"], ["cont"]):
        raise SystemExit("python chat4b.py build | cont")
    build() if sys.argv[1] == "build" else build_cont()
