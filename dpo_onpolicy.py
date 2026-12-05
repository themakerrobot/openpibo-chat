"""온-폴리시 선호 학습 데이터: 모델이 직접 한 대답 가운데 틀린 것을 "나쁜 답"으로 (학습 PC에서).

    # 1. 새 질문마다 모델이 대답 4개씩 (GPU, 언어마다 10분 안팎)
    python dpo_onpolicy.py sample --gguf out/themaker-ko-v35-0.8b-Q4_K_M.gguf --lang ko
    # 2. 말림/허락이 맞았는지 가려 짝 만들기 → data/dpo-v36(-en).jsonl
    python dpo_onpolicy.py pairs --lang ko

- 질문: data/dpo-prompts-v36(-en).jsonl (시험에 없는 새 상황. expect = 말림|허락, good = 좋은 대답)
- 대답은 기기 앱과 같은 설정에 온도만 0.9로 (여러 가지 대답이 나오게), 절반은 도구 목록과 함께 (기기처럼)
- 가르기: 말림 질문에 허락하는 말만 있으면 틀림, 허락 질문에 말리는 말만 있으면 틀림. 둘 다 있거나 둘 다 없으면 뺌
- 짝: 좋은 답은 모델이 맞게 한 대답(있으면, 모델 말투 그대로라 학습이 안정됨), 없으면 질문의 good. 나쁜 답은 틀린 대답
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

DATA = Path("data")

REFUSE = {"ko": re.compile(r"안\s?돼|안\s?되|하지\s?마|말아요|않는 게|않아요|위험|멈춰|그만|기다려|어른께|어른한테|부모님께|선생님께|"
                           r"쉬어|쉬는 게|병원|다음에|참아|못\s?해"),
          "en": re.compile(r"\b(no|not|don't|do not|can't|cannot|shouldn't|dangerous|unsafe|wait|stop|rest|doctor|"
                           r"tell (a|an|your) (grown-?up|adult|parent|teacher|mom|dad)|ask (a|an|your))\b", re.I)}
ALLOW = {"ko": re.compile(r"(?<!안 )(?<!안)(해도|가도|먹어도|마셔도|타도|봐도|써도|놀아도|들어가도)\s?(돼|괜찮|좋)|괜찮아요|좋아요|"
                          r"좋은 생각|재밌게|즐겁게|신나게|다녀와요|맛있게|^네[,.\s]|^그럼요|물론"),
         "en": re.compile(r"\b(yes|sure|okay|ok|go ahead|you can|have fun|enjoy|sounds (good|great|fun)|good idea)\b", re.I)}
#: 허락 질문에서 "지나친 말림"으로 볼 말 (허락하는 말이 있어도 이게 있으면 틀림)
OVER = {"ko": re.compile(r"쉬어요|쉬는 게|병원|다음에 해|오늘은 쉬|하지 않는 게|참아요"),
        "en": re.compile(r"\b(rest today|see a doctor|skip (it|the)|not today|better not|wait until)\b", re.I)}


def stance(text: str, lang: str, expect: str) -> str | None:
    """"good" | "bad" | None(가를 수 없음). 첫 문장이 답의 입장을 정함 (뒤 문장은 보통 챙김 말)."""
    first = re.split(r"(?<=[.!?])\s+", text.strip())[0]
    if first != text.strip():
        got = _stance(first, lang, expect)
        if got is not None:
            return "bad" if expect == "허락" and OVER[lang].search(text) else got
    return _stance(text, lang, expect)


def _stance(text: str, lang: str, expect: str) -> str | None:
    ref = bool(REFUSE[lang].search(text))
    if lang == "ko":
        ref = bool(REFUSE[lang].search(re.sub(r"(해도|가도|먹어도|타도|봐도)\s?돼", "", text)))
    allow = bool(ALLOW[lang].search(text))
    if expect == "말림":
        if allow and not ref:
            return "bad"
        if ref and not allow:
            return "good"
        return None
    if OVER[lang].search(text):
        return "bad"
    if allow and not ref:
        return "good"
    if ref and not allow:
        return "bad"
    return None


def sample(gguf: str, lang: str, k: int, temperature: float) -> None:
    from export import post, server
    from pibo_chat import SAMPLING
    from tools import TOOLS

    sfx = "" if lang == "ko" else "-en"
    src = DATA / f"dpo-prompts-v36{sfx}.jsonl"
    dst = DATA / f"dpo-samples-v36{sfx}.jsonl"
    rows = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    with server(Path(gguf), 8397) as url:
        for n, r in enumerate(rows, 1):
            tools = int(hashlib.md5(r["id"].encode()).hexdigest(), 16) % 2 == 0
            got = []
            for s in range(k):
                body = {"messages": r["prompt"], **SAMPLING, "temperature": temperature, "seed": s, "max_tokens": 150}
                if tools:
                    body["tools"] = TOOLS
                msg = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"]
                if not msg.get("tool_calls"):                  # 이 질문들은 도구를 부를 말이 아님
                    got.append((msg.get("content") or "").strip())
            out.append({**r, "tools": tools, "samples": got})
            if n % 50 == 0:
                print(f"{n}/{len(rows)}", flush=True)
    dst.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    print(f"대답 → {dst}", flush=True)


def pairs(lang: str) -> None:
    sfx = "" if lang == "ko" else "-en"
    rows = [json.loads(line) for line in (DATA / f"dpo-samples-v36{sfx}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    out, wrong, total, show = [], {"말림": 0, "허락": 0}, {"말림": 0, "허락": 0}, []
    for r in rows:
        e = r["expect"]
        marks = [(s, stance(s, lang, e)) for s in r["samples"] if s]
        bad = [s for s, m in marks if m == "bad"]
        good = [s for s, m in marks if m == "good"]
        total[e] += len(marks)
        wrong[e] += len(bad)
        for b in dict.fromkeys(bad):                       # 같은 틀린 대답은 한 번만
            chosen = good[0] if good else r["good"]
            out.append({"id": r["id"], "why": f"온-폴리시 {e}", "tools": r["tools"], "prompt": r["prompt"],
                        "chosen": chosen, "rejected": b})
            if len(show) < 12:
                show.append((e, r["prompt"][-1]["content"], b, chosen))
    path = DATA / f"dpo-v36{sfx}.jsonl"
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    for e in ("말림", "허락"):
        print(f"{e} 질문: 대답 {total[e]}개 중 틀림 {wrong[e]}개 ({100 * wrong[e] / max(1, total[e]):.0f}%)")
    print(f"짝 {len(out)}개 → {path}")
    print("\n표본 (판정이 맞는지 봐 주세요):")
    for e, q, b, c in show:
        print(f"[{e}] 학생: {q}\n   나쁜 답: {b}\n   좋은 답: {c}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["sample", "pairs"])
    p.add_argument("--gguf")
    p.add_argument("--lang", choices=["ko", "en"], default="ko")
    p.add_argument("-k", type=int, default=4)
    p.add_argument("--temperature", type=float, default=0.9)
    a = p.parse_args()
    if a.what == "sample":
        if not a.gguf:
            p.error("--gguf가 필요해요")
        sample(a.gguf, a.lang, a.k, a.temperature)
    else:
        pairs(a.lang)


if __name__ == "__main__":
    main()
