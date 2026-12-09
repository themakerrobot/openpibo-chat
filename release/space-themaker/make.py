"""체험 페이지가 읽는 themaker.json (기기 앱과 같은 시스템 글·도구 목록·정해 둔 말)을 만듭니다.

    python release/space-themaker/make.py      # tools.py나 pibo_chat.py의 SAY를 고친 뒤 다시
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import pibo_chat  # noqa: E402
from tools import SYSTEMS, TOOLS  # noqa: E402

data = {"systems": SYSTEMS, "tools": TOOLS, "say": pibo_chat.SAY, "sampling": pibo_chat.SAMPLING,
        "history": pibo_chat.HISTORY}
(HERE / "themaker.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print(HERE / "themaker.json")
