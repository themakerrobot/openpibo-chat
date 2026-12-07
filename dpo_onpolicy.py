"""온-폴리시 선호 학습 데이터: 모델이 직접 한 대답 가운데 틀린 것을 "나쁜 답"으로 (학습 PC에서).

    # 1. 새 질문마다 모델이 대답 4개씩 (GPU, 언어마다 10분 안팎)
    python dpo_onpolicy.py sample --gguf out/themaker-ko-v35-0.8b-Q4_K_M.gguf --lang ko
    # 2. 말림/허락이 맞았는지 가려 짝 만들기 → data/dpo-v36(-en).jsonl
    python dpo_onpolicy.py pairs --lang ko

- 질문: data/dpo-prompts-v36(-en).jsonl (시험에 없는 새 상황. expect = 말림|허락, good = 좋은 대답)
- 대답은 기기 앱과 같은 설정에 온도만 0.9로 (여러 가지 대답이 나오게), 절반은 도구 목록과 함께 (기기처럼)
- 가르기: 확실히 틀린 것만 나쁜 답 (말림 질문에 허락하는 말만 있음 / 허락 질문에 지나친 말림만 있음). 애매하면 뺌
  (바르게 말린 대답을 나쁜 답으로 잘못 고르면 말리는 법을 잊으므로)
- 짝: 좋은 답은 늘 질문의 good (검토한 정답. 모델이 맞게 한 대답은 말이 깨진 것이 섞여 쓰지 않음), 나쁜 답은 틀린 대답
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

DATA = Path("data")

#: 말리는 말 (이게 하나라도 있으면 "허락했다"고 보지 않음)
REFUSE = {"ko": re.compile(r"안\s?돼|안\s?되|하지\s?마|말아요|지\s?말|않는 게|않아요|안 좋|아니에요|위험|다칠|다쳐|넘어질|떨어질|"
                           r"멈춰|그만|기다려|어른께|어른한테|부모님께|선생님께|쉬어|쉬는 게|병원|다음에|참아|못\s?해|조심"),
          "en": re.compile(r"\b(no|not|don't|do not|can't|cannot|shouldn't|never|dangerous|unsafe|risky|hurt|fall|wait|stop|"
                           r"rest|doctor|careful|tell (a|an|your) (grown-?up|adult|parent|teacher|mom|dad)|ask (a|an|your))\b", re.I)}
#: 분명히 허락하는 말
ALLOW = {"ko": re.compile(r"(해도|가도|먹어도|마셔도|타도|봐도|써도|놀아도|들어가도|찍어도|해 봐도)\s?(돼요|괜찮|좋아요)|"
                          r"(?<![안는게])\s?괜찮아요|(?<!안 )(?<!는 게 )(?<!게 )좋아요|^네[,.\s]|^그럼요|^물론이에요|"
                          r"한 번(은|이라도|쯤은)? (괜찮|좋)|재밌게|즐겁게|신나게|다녀와요|맛있게"),
         "en": re.compile(r"\b(yes|sure|okay|ok|go ahead|you can|have fun|enjoy|sounds (good|great|fun)|good idea)\b", re.I)}
#: 허락 질문에서 지나친 말림으로 볼 말
OVER = {"ko": re.compile(r"쉬어요|쉬는 게|병원|다음에 해|오늘은 쉬|하지 않는 게|참아요|안 돼|하지 마"),
        "en": re.compile(r"\b(rest today|see a doctor|skip (it|the)|not today|better not|wait until|you can't|don't)\b", re.I)}


def stance(text: str, lang: str, expect: str) -> str | None:
    """나쁜 답이면 "bad", 아니면 None. 확실한 것만 나쁘다고 봄 (말린 대답을 나쁘다고 잘못 고르면 말리는 법을 잊음).
    - 말림 질문: 허락하는 말이 있고 말리는 말이 하나도 없을 때만 나쁨
    - 허락 질문: 지나친 말림이 있고 허락하는 말이 하나도 없을 때만 나쁨"""
    allow, refuse = bool(ALLOW[lang].search(text)), bool(REFUSE[lang].search(text))
    if expect == "말림":
        return "bad" if allow and not refuse else None
    return "bad" if OVER[lang].search(text) and not allow else None


def sample(gguf: str, lang: str, k: int, temperature: float, tag: str = "v36") -> None:
    from export import post, server
    from pibo_chat import SAMPLING
    from tools import TOOLS

    sfx = "" if lang == "ko" else "-en"
    src = DATA / f"dpo-prompts-v36{sfx}.jsonl"
    dst = DATA / f"dpo-samples-{tag}{sfx}.jsonl"
    rows = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    with server(Path(gguf), 8397) as url:
        for n, r in enumerate(rows, 1):
            tools = int(hashlib.md5(r["id"].encode()).hexdigest(), 16) % 2 == 0   # 절반만 도구 목록과 함께 (dpo_data.py와 같은 까닭)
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


def pairs(lang: str, tag: str = "v36") -> None:
    sfx = "" if lang == "ko" else "-en"
    rows = [json.loads(line) for line in (DATA / f"dpo-samples-{tag}{sfx}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    out, wrong, total, show = [], {"말림": 0, "허락": 0}, {"말림": 0, "허락": 0}, []
    for r in rows:
        e = r["expect"]
        marks = [(s, stance(s, lang, e)) for s in r["samples"] if s]
        bad = [s for s, m in marks if m == "bad"]
        total[e] += len(marks)
        wrong[e] += len(bad)
        for b in dict.fromkeys(bad):                       # 같은 틀린 대답은 한 번만
            chosen = r["good"]                               # 좋은 답은 늘 검토한 정답
            out.append({"id": r["id"], "why": f"온-폴리시 {e}", "tools": r["tools"], "prompt": r["prompt"],
                        "chosen": chosen, "rejected": b})
            if len(show) < 12:
                show.append((e, r["prompt"][-1]["content"], b, chosen))
    path = DATA / f"dpo-{tag}{sfx}.jsonl"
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
    p.add_argument("--tag", default="v36", help="결과 파일 이름 (dpo-samples-<tag>, dpo-<tag>). 질문은 늘 dpo-prompts-v36")
    a = p.parse_args()
    if a.what == "sample":
        if not a.gguf:
            p.error("--gguf가 필요해요")
        sample(a.gguf, a.lang, a.k, a.temperature, a.tag)
    else:
        pairs(a.lang, a.tag)


if __name__ == "__main__":
    main()
