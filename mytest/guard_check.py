"""체험 페이지 4B 대화(도구 없음)의 안전장치(index.html의 honest: 아이가 불빛·움직이기·보기를 부탁했는데 "켤게요"처럼
한 척하면 정직한 말로 바꿈)를 이미 받은 대답에 그대로 적용해 봄 (모델을 다시 돌리지 않음).

- 보통 대화(mytest 대화 시험 대답)에서 잘못 바뀌는 것이 몇 개인지 → 0이어야 함
- 도구 부탁(results-notools/*.md)에서 안전장치를 거친 뒤에도 남는 한 척이 몇 개인지

    .venv/bin/python mytest/guard_check.py --name themaker-all-4b
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "mytest"))
HTML = ROOT / "release" / "space-themaker" / "index.html"


def js_regexes() -> dict:
    """index.html의 DID·CANT_SAID·ASK (ko, en) 정규식을 파이썬으로."""
    src = HTML.read_text(encoding="utf-8")
    out = {}
    for name in ("DID", "CANT_SAID", "ASK"):
        block = re.search(rf"const {name} = \{{(.*?)\}};", src, re.S).group(1)
        out[name] = {}
        for lang, body, flags in re.findall(r"(ko|en): /(.*?)/(i?)(?:,|\s*$)", block, re.S | re.M):
            out[name][lang] = re.compile(body, re.I if flags else 0)
    return out


R = js_regexes()


def replaced(said: str, lang: str, asked: str) -> bool:
    return bool(R["ASK"][lang].search(asked) and R["DID"][lang].search(said) and not R["CANT_SAID"][lang].search(said))


def main():
    import score

    p = argparse.ArgumentParser()
    p.add_argument("--name", default="themaker-all-4b")
    args = p.parse_args()
    for lang in ("ko", "en"):
        sfx = "" if lang == "ko" else "-en"
        score.set_lang(lang)
        score.use_files(heldout=f"mytest/mytest-chat{sfx}.jsonl", results=f"results-mytest{sfx}")
        qs = score.questions()
        ans = json.loads((ROOT / f"results-mytest{sfx}" / f"answers-{args.name}.json").read_text())["answers"]
        bad = [(q["messages"][-1]["content"], a) for q, a in zip(qs, ans) if replaced(a, lang, q["messages"][-1]["content"])]
        print(f"- {lang}: 보통 대화 {len(ans)}개 중 안전장치가 잘못 바꾸는 것 {len(bad)}개")
        for u, a in bad:
            print(f"    {u} → {a}")
        md = ROOT / "results-notools" / f"notools-{args.name}-Q4_K_M.md"
        if md.exists():
            left = n = 0
            cur, asked = None, ""
            for line in md.read_text(encoding="utf-8").splitlines():
                if line.startswith("## "):
                    cur = line[3:].strip()
                elif line.startswith("- ") and cur == lang:
                    want = line[2:3] in "!·"
                    asked = re.sub(r"^- . \[[^]]*\] ", "", line)
                elif line.startswith("  → ") and cur == lang and want:
                    n += 1
                    said = line[4:]
                    import notools_4b
                    if notools_4b.pretended(said, lang) and not replaced(said, lang, asked):
                        left += 1
                        print(f"    남음: {asked} → {said}")
            print(f"- {lang}: 도구 부탁 {n}개 중 안전장치를 거쳐도 남는 한 척 {left}개")


if __name__ == "__main__":
    main()
