"""감정봇 멘트 표·규칙·시스템 글을 webrunner/emotion.json으로 (웹 실행기와 체험 Space가 기기 앱과 같은 표를 쓰게).

    python emotion/web.py        # lines.py나 model.py를 고친 뒤 다시
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lines import EMOTIONS, HELP, HELP_WORDS, LABELS, LIVING  # noqa: E402
from model import SYSTEM  # noqa: E402

OUT = HERE.parent / "webrunner" / "emotion.json"


def main():
    data = {"system": SYSTEM, "labels": LABELS, "emotions": EMOTIONS, "help": HELP,
            "help_words": HELP_WORDS.pattern, "living": LIVING.pattern}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{OUT}: 감정 {len(EMOTIONS)}개, 멘트 {sum(len(e['WITH']) + len(e['WITHOUT']) for e in EMOTIONS.values())}개")


if __name__ == "__main__":
    main()
