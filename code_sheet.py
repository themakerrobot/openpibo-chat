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
