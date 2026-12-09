"""감정봇: 아이 말 → 감정봇 모델이 감정·대상을 고름 → 앱이 멘트·불빛·동작을 고름 (모델은 말을 짓지 않음).

    # 감정봇 모델을 띄운 뒤 (파이보·파이브레인: llama-server@themaker-emotion, PC: 아래처럼)
    llama-server -m themaker-emotion-0.8b-Q4_K_M.gguf --jinja -c 1024 -np 1 --port 50020
    sudo ~/.pyenv/bin/python3 emotion_chat.py                    # 파이보 (불빛·동작, root 필요)
    sudo ~/.pyenv/bin/python3 emotion_chat.py --device pibrain   # 파이브레인 (불빛만)
    python3 emotion/emotion_chat.py --fake                       # openpibo 없는 PC에서 (동작은 한 척만)
    (themaker-emotion.gguf는 한·영 합친 모델: 아이 말에 한글이 있으면 한국어, 없으면 영어로 판단·대답. --lang ko/en으로 고정 가능)

한 차례:
1. 모델에 아이 말을 보내 {"감정", "대상"}을 받음 (model.SCHEMA로 목록 밖 감정·깨진 JSON이 못 나오게)
2. lines.reply: 낱말 규칙(HELP_WORDS)에 걸리면 어른께 말하라는 말, 모델만 도움필요면 먼저 묻는 말,
   그 밖에는 감정별 멘트 틀에 대상 낱말을 넣음 (아이 말에 없거나 사람·동물인 대상은 버림, 바로 앞 멘트는 다시 안 고름)
3. 감정의 불빛을 켜고, 파이보면 동작도 (파이브레인은 몸이 없어 불빛만)
모델 서버가 안 되면 낱말 규칙만으로 도움필요를 잡고, 아니면 "보통" 멘트로 대답 (앱은 멈추지 않음).
"그만"·"종료"(영어는 "stop"·"quit")로 끝냄. 기억은 쓰지 않음 (한 마디씩 따로 판단).

파일: 이 파일과 lines.py, lines_en.py, model.py가 한 폴더에, pibo_chat.py·pibrain_chat.py·tools.py가 같은 폴더나 바로 위 폴더에.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
for d in (HERE, HERE.parent):            # 기기에서는 한 폴더, 이 저장소에서는 emotion/ 과 그 위
    if str(d) not in sys.path:
        sys.path.append(str(d))

import pibo_chat  # noqa: E402
from lines import lang_of, reply, table  # noqa: E402
from model import SCHEMA, messages, parse  # noqa: E402

NAME = "더메이커"
READY = {"ko": "  (준비 끝. 오늘 있었던 일을 말해 줘요. 끝내려면 '그만')",
         "en": "  (Ready. Tell me about your day. Say 'stop' to finish)"}
WARM = {"ko": "안녕", "en": "hi"}
EXIT = {"그만", "종료", "quit", "stop", "exit", "bye"}


def classify(url: str, text: str, timeout: int = 60, lang: str = "ko") -> tuple[str, str]:
    """감정봇 모델 → (감정, 대상)."""
    body = {"messages": messages(text, lang), "temperature": 0.0, "max_tokens": 60,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}}
    req = urllib.request.Request(f"{url}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return parse(data["choices"][0]["message"].get("content") or "")


def act(robot, out: dict) -> None:
    """감정의 불빛과 동작. 기기 오류가 나도 말은 하도록 삼킴."""
    try:
        robot.light(out["불빛"])
    except Exception as exc:                 # noqa: BLE001 (LED 응답 없음 등)
        print(f"  (불빛 실패: {exc})", flush=True)
    if out["동작"] and robot.can_move:
        try:
            robot.move(out["동작"])
        except Exception as exc:             # noqa: BLE001
            print(f"  (동작 실패: {exc})", flush=True)


def turn(url: str, robot, text: str, last: str | None, lang: str = "auto") -> dict:
    """아이 말 하나 → {"말", "불빛", "동작", "감정"} (실행까지). lang auto: 말마다 한글 여부로."""
    lang = lang_of(text) if lang == "auto" else lang
    try:
        emotion, target = classify(url, text, lang=lang)
    except OSError as exc:                   # 서버 오류·끊김: 규칙만으로
        print(f"  (모델 서버 오류: {exc})", flush=True)
        emotion, target = "보통", ""
    out = reply(text, emotion, target, last, lang=lang)
    rule = " · 낱말 규칙" if table(lang)[2].search(text) else ""
    print(f"  [감정] 모델 {emotion} · 대상 {target or '(없음)'} → {out['감정']}{rule} · 불빛 {out['불빛']}"
          f"{' · 동작 ' + out['동작'] if out['동작'] and robot.can_move else ''}", flush=True)
    act(robot, out)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:50020")
    p.add_argument("--device", choices=["pibo", "pibrain"], default="pibo")
    p.add_argument("--fake", action="store_true", help="openpibo 없이 불빛·동작을 한 척만")
    p.add_argument("--lang", choices=["auto", "ko", "en"], default="auto", help="auto: 말마다 한글이 있으면 한국어")
    args = p.parse_args()
    if args.device == "pibrain":
        import pibrain_chat
        robot = pibrain_chat.PiBrain(fake=args.fake)
    else:
        robot = pibo_chat.Pibo(fake=args.fake)
    try:
        urllib.request.urlopen(f"{args.url}/health", timeout=10).read()
        classify(args.url, WARM["en" if args.lang == "en" else "ko"], timeout=900, lang="en" if args.lang == "en" else "ko")     # 시스템 글을 서버가 미리 읽어 두게 (기기에서 수십 초)
    except OSError as exc:
        raise SystemExit(f"감정봇 모델 서버에 연결할 수 없어요 ({args.url}): {exc}") from None
    print(READY["en" if args.lang == "en" else "ko"], flush=True)
    last = None
    while True:
        try:
            text = pibo_chat.listen()
        except EOFError:
            break
        if not text:
            continue
        if text.strip().lower().strip(".!") in EXIT:
            break
        t = time.time()
        out = turn(args.url, robot, text, last, args.lang)
        last = out["말"]
        pibo_chat.speak(NAME, out["말"])
        print(f"  (모두 {time.time() - t:.1f}초)", flush=True)
    try:
        robot.light("끄기")
    except Exception:                        # noqa: BLE001
        pass


if __name__ == "__main__":
    main()
