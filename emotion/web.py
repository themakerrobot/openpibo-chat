"""감정봇 멘트 표·규칙·시스템 글을 webrunner/emotion.json(한국어)·emotion-en.json(영어)으로
(웹 실행기와 체험 Space가 기기 앱과 같은 표를 쓰게).

    python emotion/web.py        # lines.py, lines_en.py, model.py를 고친 뒤 다시
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lines import LABELS, table  # noqa: E402
from model import SYSTEMS  # noqa: E402


def main():
    for lang in ("ko", "en"):
        out = HERE.parent / "webrunner" / ("emotion.json" if lang == "ko" else f"emotion-{lang}.json")
        emotions, help_, help_words, living = table(lang)
        # JS의 RegExp는 (?i)를 몰라서 대소문자 무시는 flags로 따로 넘김
        data = {"system": SYSTEMS[lang], "labels": LABELS, "emotions": emotions, "help": help_,
                "help_words": help_words.pattern, "living": living.pattern,
                "flags": "i" if help_words.flags & 2 else ""}
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{out}: 감정 {len(emotions)}개, 멘트 {sum(len(e['WITH']) + len(e['WITHOUT']) for e in emotions.values())}개")


if __name__ == "__main__":
    main()
