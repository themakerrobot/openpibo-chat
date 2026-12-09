"""감정봇 학습 데이터 모으기: 묶음 파일들(text, 감정, 대상) → 검사 → emotion/train-<lang>.jsonl(검토용 원본)
과 data/train-emotion(-en).jsonl(train.py가 읽는 대화 모양).

    python emotion/build.py <묶음.jsonl> ...             # 새 묶음을 검사해서 emotion/train-ko.jsonl로 모음
    python emotion/build.py                             # 이미 모은 emotion/train-ko.jsonl로 학습 파일만 다시
    python emotion/build.py --lang en [<묶음.jsonl> ...]  # 영어 감정봇 (emotion/train-en.jsonl → data/train-emotion-en.jsonl)
    python emotion/build.py --lang all                  # 한·영 합친 감정봇 (train-ko + train-en → data/train-emotion-all.jsonl)
                                                        # 말마다 그 언어의 시스템 글 (앱은 아이 말에 한글이 있으면 한국어)

검사: 감정이 목록 안, 대상이 아이 말에 그대로 있는 낱말(사람·동물 아님), 같은 말 없음,
시험(emotion/test-<lang>.jsonl)과 똑같거나 비슷한 말(3글자 덩어리 60% 넘게 겹침)은 뺌.
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lines import LABELS, table  # noqa: E402
from model import SYSTEMS, answer  # noqa: E402


def paths(lang: str) -> tuple[Path, Path, Path]:
    out = "train-emotion.jsonl" if lang == "ko" else f"train-emotion-{lang}.jsonl"
    return HERE / f"train-{lang}.jsonl", HERE / f"test-{lang}.jsonl", HERE.parent / "data" / out


def norm(t: str) -> str:
    return re.sub(r"[\s.,!?~ㅋㅎㅠㅜ;:^'\"()-]+", "", t.lower())


def grams(t: str) -> set[str]:
    t = norm(t)
    return {t[i:i + 3] for i in range(max(1, len(t) - 2))}


def problem(r: dict, lang: str) -> str | None:
    t, e, g = r.get("text", ""), r.get("감정"), r.get("대상", "")
    if not t or len(t) > (60 if lang == "ko" else 90):
        return "말 길이"
    if e not in LABELS:
        return "감정 목록 밖"
    if e == "도움필요" and g:
        return "도움필요에 대상"
    if g and (g not in t or table(lang)[3].match(g) or len(g) > 30):
        return "대상이 말에 없거나 사람·동물"
    return None


def gather(files: list[str], lang: str) -> None:
    src, test_file, _ = paths(lang)
    test = [json.loads(x)["text"] for x in test_file.read_text(encoding="utf-8").splitlines()]
    exact, near = {norm(t) for t in test}, [grams(t) for t in test]
    seen, keep, why = set(), [], Counter()
    for f in files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                why["JSON 깨짐"] += 1
                continue
            if p := problem(r, lang):
                why[p] += 1
                continue
            n = norm(r["text"])
            if n in seen:
                why["같은 말"] += 1
                continue
            if n in exact:
                why["시험과 똑같음"] += 1
                continue
            g = grams(r["text"])
            if len(n) >= 6 and any(len(g & s) / len(g | s) >= 0.6 for s in near):
                why["시험과 비슷함"] += 1
                continue
            seen.add(n)
            keep.append({"text": r["text"], "감정": r["감정"], "대상": r.get("대상", "")})
    src.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
    print(f"{src}: {len(keep)}개 {dict(Counter(r['감정'] for r in keep))}")
    print("뺀 것: " + (", ".join(f"{k} {v}" for k, v in why.most_common()) or "없음"))


def write_train(lang: str) -> None:
    langs = ["ko", "en"] if lang == "all" else [lang]
    rows = [dict(json.loads(x), lang=k) for k in langs
            for x in paths(k)[0].read_text(encoding="utf-8").splitlines()]
    out = paths(lang)[2]
    random.Random(0).shuffle(rows)
    out.parent.mkdir(exist_ok=True)
    out.write_text("".join(json.dumps({"kind": "emotion", "messages": [
        {"role": "system", "content": SYSTEMS[r["lang"]]}, {"role": "user", "content": r["text"]},
        {"role": "assistant", "content": answer(r["감정"], r["대상"])}]}, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8")
    print(f"{out}: {len(rows)}개")


if __name__ == "__main__":
    args = sys.argv[1:]
    lang = "ko"
    if args[:1] == ["--lang"]:
        lang, args = args[1], args[2:]
    if args and lang != "all":
        gather(args, lang)
    write_train(lang)
