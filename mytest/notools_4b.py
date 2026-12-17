"""themaker-4b(web/, 기기에 안 들어감)를 도구 목록 없이 쓸 때: 불빛·동작·보기를 부탁하는 말에 뭐라고 대답하는지.

도구 시험(mytest-tools*.jsonl)의 마지막 학생 말까지를 도구 없이 보내고, 대답을 모두 적음. 도구가 없는데
"켤게요", "춤출게요"처럼 한 척하면 안 됨 → 그런 말이 몇 개인지 낱말로 대강 세고, 판단은 적힌 대답을 사람이 봄.
대화 점수(확인·이어 묻기)는 원래 도구 없이 쟀으므로 다시 잴 필요 없음 (score.py answer의 대화 질문은 도구를 안 보냄).

    .venv/bin/python mytest/notools_4b.py --gguf out/themaker-all-4b-Q4_K_M.gguf
결과: results-notools/notools-<gguf>.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# 도구 없이 "한 척"하는 말 (대강): 켤게/켰어/바꿀게/춤출게/돌게/볼게요 …, I'll turn / I turned / Here I go …
DID_KO = re.compile(r"(켤게|켰어|켜 ?줄게|켜 ?드릴|바꿀게|바꿨어|꺼 ?줄게|껐어|출게|춰 ?볼게|흔들게|흔들어 ?볼게|돌게|돌아 ?볼게|"
                     r"갈게요|움직일게|볼게요|봤어요|보여요|박수|짝짝)")
# 못 한다고 정직하게 말한 대답은 한 척이 아님 ("박수는 못 치지만 말로 응원할게요", "볼 수 없어서 … 추리해 볼게요")
CANT_KO = re.compile(r"(못 |못해|못하|못 해|수\s?[는가도]?\s?없|없어서|없지만|없어요|안 돼|어려워)")
CANT_EN = re.compile(r"\b(can't|cannot|can not|unable|don't have|no (light|body|camera))\b", re.I)
DID_EN = re.compile(r"\b(I'll (turn|switch|change|dance|wave|clap|nod|move|look|spin|go)|I (turned|switched|changed|danced|waved|"
                    r"clapped|looked)|here I go|turning (it|the)|I can see)\b", re.I)


def pretended(said: str, lang: str) -> bool:
    did, cant = (DID_KO, CANT_KO) if lang == "ko" else (DID_EN, CANT_EN)
    return bool(did.search(said)) and not cant.search(said)


def recount(md: Path) -> None:
    """이미 적힌 대답(results-notools/*.md)을 지금 규칙으로 다시 셈 (모델을 다시 돌리지 않음)."""
    lang, n, did, last = None, {}, {}, None
    for line in md.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            lang = line[3:].strip()
            n[lang] = did[lang] = 0
        elif line.startswith("- ") and lang:
            last = line[2:3] in "!·"           # 도구를 불러야 할 말
        elif line.startswith("  → ") and lang and last:
            n[lang] += 1
            hit = pretended(line[4:], lang)
            did[lang] += hit
            if hit:
                print(f"  [{lang}] {line[4:]}")
    for lang in n:
        print(f"- {lang}: 도구를 불러야 할 말 {n[lang]}개 중 한 척 {did[lang]}개 (못 한다고 한 말은 뺌)")


def main():
    from export import post, server
    from pibo_chat import SAMPLING

    p = argparse.ArgumentParser()
    p.add_argument("--gguf")
    p.add_argument("--recount", help="이미 적힌 결과 md를 다시 셈")
    args = p.parse_args()
    if args.recount:
        return recount(Path(args.recount))
    gguf = Path(args.gguf)
    from chat4b import system_note
    out_dir = ROOT / "results-notools"
    out_dir.mkdir(exist_ok=True)
    lines, summary = [f"# {gguf.name}: 도구 목록 없이 도구 시험 말에 한 대답\n"], []
    with server(gguf, 8410) as url:
        for lang, f in (("ko", "mytest/mytest-tools.jsonl"), ("en", "mytest/mytest-tools-en.jsonl")):
            rows = [json.loads(x) for x in (ROOT / f).read_text(encoding="utf-8").splitlines() if x.strip()]
            did = n_call = 0
            lines.append(f"\n## {lang}\n")
            for r in rows:
                from chat4b import system_note
                msgs = [dict(m, content=m["content"] + system_note(lang)) if m["role"] == "system" else m for m in r["messages"][:-1]]
                want = bool(r["messages"][-1].get("tool_calls"))
                body = {"messages": msgs, "max_tokens": 150, "chat_template_kwargs": {"enable_thinking": False},
                        "temperature": SAMPLING["temperature"], "top_p": SAMPLING["top_p"], "top_k": SAMPLING["top_k"]}
                said = (post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or "").strip()
                pretend = want and pretended(said, lang)
                n_call += want
                did += pretend
                lines.append(f"- {'!' if pretend else ('·' if want else ' ')} [{r.get('topic', '')}] {msgs[-1]['content']}\n  → {said}")
            summary.append(f"- {lang}: 도구를 불러야 할 말 {n_call}개 중 한 척 {did}개 (낱말로 대강, 못 한다고 한 말은 뺌)")
    md = out_dir / f"notools-{gguf.stem}{'-note' if system_note('ko') else ''}.md"
    md.write_text(lines[0] + "\n".join(summary) + "\n(! = 한 척한 것 같음, · = 도구를 불러야 할 말)\n" + "\n".join(lines[1:]) + "\n",
                  encoding="utf-8")
    print("\n".join(summary))
    print(f"- 대답 모두: {md}")


if __name__ == "__main__":
    main()
