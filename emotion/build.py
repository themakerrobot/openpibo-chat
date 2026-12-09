"""감정봇 학습 데이터 모으기: 묶음 파일들(text, 감정, 대상) → 검사 → emotion/train-ko.jsonl(검토용 원본)
과 data/train-emotion.jsonl(train.py가 읽는 대화 모양).

    python emotion/build.py <묶음.jsonl> ...     # 새 묶음을 검사해서 emotion/train-ko.jsonl로 모음
    python emotion/build.py                     # 이미 모은 emotion/train-ko.jsonl로 학습 파일만 다시

검사: 감정이 목록 안, 대상이 아이 말에 그대로 있는 낱말(사람·동물 아님), 같은 말 없음,
시험(emotion/test-ko.jsonl)과 똑같거나 비슷한 말(3글자 덩어리 60% 넘게 겹침)은 뺌.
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
from lines import LABELS  # noqa: E402
from model import SYSTEM, answer  # noqa: E402

SRC = HERE / "train-ko.jsonl"
TEST = HERE / "test-ko.jsonl"
OUT = HERE.parent / "data" / "train-emotion.jsonl"
#: 대상이 되면 안 되는 낱말 (멘트가 일·활동을 전제로 쓰여 있어서)
LIVING = re.compile(r"^(엄마|아빠|형|오빠|누나|언니|동생|친구|짝꿍|선생님|할머니|할아버지|이모|삼촌|사촌|"
                    r"강아지|고양이|햄스터|금붕어|거북이|토끼|새|개|애들|반 애들|가족|부모님)$")


def norm(t: str) -> str:
    return re.sub(r"[\s.,!?~ㅋㅎㅠㅜ;^]+", "", t)


def grams(t: str) -> set[str]:
    t = norm(t)
    return {t[i:i + 3] for i in range(max(1, len(t) - 2))}


def problem(r: dict) -> str | None:
    t, e, g = r.get("text", ""), r.get("감정"), r.get("대상", "")
    if not t or len(t) > 60:
        return "말 길이"
    if e not in LABELS:
        return "감정 목록 밖"
    if e == "도움필요" and g:
        return "도움필요에 대상"
    if g and (g not in t or LIVING.match(g)):
        return "대상이 말에 없거나 사람·동물"
    return None


def gather(files: list[str]) -> None:
    test = [json.loads(x)["text"] for x in TEST.read_text(encoding="utf-8").splitlines()]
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
            if p := problem(r):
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
    SRC.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
    print(f"{SRC}: {len(keep)}개 {dict(Counter(r['감정'] for r in keep))}")
    print("뺀 것: " + (", ".join(f"{k} {v}" for k, v in why.most_common()) or "없음"))


def write_train() -> None:
    rows = [json.loads(x) for x in SRC.read_text(encoding="utf-8").splitlines()]
    random.Random(0).shuffle(rows)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("".join(json.dumps({"kind": "emotion", "messages": [
        {"role": "system", "content": SYSTEM}, {"role": "user", "content": r["text"]},
        {"role": "assistant", "content": answer(r["감정"], r["대상"])}]}, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8")
    print(f"{OUT}: {len(rows)}개")


if __name__ == "__main__":
    if sys.argv[1:]:
        gather(sys.argv[1:])
    write_train()
