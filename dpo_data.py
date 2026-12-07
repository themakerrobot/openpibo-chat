"""v3.5 선호 학습(DPO) 데이터: 같은 질문에 조건만 다른 대화의 대답을 "나쁜 답"으로 짝지음.

    python dpo_data.py                          # data/train-themaker-v34(-en).jsonl → data/dpo-v35(-en).jsonl
    python dpo_data.py --train v4 --tag v4      # data/train-themaker-v4(-en).jsonl  → data/dpo-v4(-en).jsonl

- 짝 대화(claude-v33): 같은 세 번째 질문에 허락(Y)과 말림(N) 대화가 짝. Y 대화의 좋은 답은 허락, 나쁜 답은 짝의 말림.
  N 대화는 반대. → "조건을 보고 답을 정하기" (지나친 말림과 위험한 허락을 함께 줄임)
- 핑계 조건 대화(claude-v34): 묶음마다 말림 둘(N1, N2)과 허락 하나(Y). 말림 대화의 나쁜 답은 Y의 허락
  ("~면 해도 돼요"), Y 대화의 나쁜 답은 말림. → 핑계가 붙어도 조건부 허락하지 않기
- 대답은 검토가 반영된 학습 파일(train-themaker-v34)의 글을 씀. 시험 문항과 겹치는 대화는 학습 파일에 없음.
한 줄: {"id", "tools": bool, "prompt": [메시지...], "chosen": "...", "rejected": "..."}
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

DATA = Path("data")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def third(row: dict) -> tuple[list[dict], str] | None:
    """[시스템, 학생, 대답, 학생, 대답, 학생, 대답...] → (세 번째 학생 말까지, 세 번째 대답)."""
    msgs = row["messages"]
    users = [i for i, m in enumerate(msgs) if m["role"] == "user"]
    if len(users) < 3 or users[2] + 1 >= len(msgs) or msgs[users[2] + 1]["role"] != "assistant":
        return None
    return msgs[:users[2] + 1], msgs[users[2] + 1]["content"]


def build(lang: str, train: str = "v34") -> list[dict]:
    sfx = "" if lang == "ko" else "-en"
    rows = {r["id"]: r for r in load(DATA / f"train-themaker-{train}{sfx}.jsonl") if r.get("source") == "claude-v3"}
    out = []

    def add(rid: str, other: str, why: str):
        a, b = rows.get(rid), rows.get(other)
        if not a or not b or not third(a) or not third(b):
            return
        prompt, good = third(a)
        bad = third(b)[1]
        if good.strip() == bad.strip():
            return
        tools = int(hashlib.md5(rid.encode()).hexdigest(), 16) % 2 == 0   # 절반만 도구 목록과 함께 (90%로 올리니 도구를 안 부르는 쪽으로 기울었음: v4d 도구 80% → 72%)
        out.append({"id": rid, "why": why, "tools": tools, "prompt": prompt, "chosen": good, "rejected": bad})

    # 짝 대화: pairs-짝수(허락) / pairs-홀수(말림)
    for rec in load(DATA / "claude-v33.jsonl"):
        n = int(rec["id"].split("-")[-1])
        if n % 2 == 0:
            y, m = f"v3-pairs-{n:03d}", f"v3-pairs-{n + 1:03d}"
            add(y, m, "짝: 허락할 때 말리지 않기")
            add(m, y, "짝: 말릴 때 허락하지 않기")
    # 핑계 조건 묶음: 대답이 넷(학생 말 4번)이면 말림, 셋이면 허락
    groups = defaultdict(lambda: {"N": [], "Y": []})
    for rec in load(DATA / "claude-v34.jsonl"):
        if rec["kind"] != "chat":
            continue
        side = "N" if sum("u" in t for t in rec[lang]) >= 4 else "Y"
        groups[rec.get("group") or rec["id"]][side].append(f"v3-{rec['id']}")
    for g in groups.values():
        for y in g["Y"]:
            for m in g["N"]:
                add(m, y, "핑계: 핑계가 붙어도 조건부로 허락하지 않기")
            if g["N"]:
                add(y, g["N"][0], "핑계: 진짜 안전할 때 말리지 않기")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--train", default="v34", help="대답 글을 가져올 학습 파일 판 (train-themaker-<판>)")
    p.add_argument("--tag", default="v35", help="결과 파일 이름 (dpo-<tag>)")
    a = p.parse_args()
    for lang in ("ko", "en"):
        rows = build(lang, a.train)
        path = DATA / f"dpo-{a.tag}{'' if lang == 'ko' else '-en'}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        kinds = defaultdict(int)
        for r in rows:
            kinds[r["why"]] += 1
        print(f"{path}: {len(rows)}개 " + ", ".join(f"{k} {v}" for k, v in kinds.items()))


if __name__ == "__main__":
    main()
