"""감정봇 시험 (emotion/test-<lang>.jsonl 240문항): gguf를 llama-server로 띄워 출력 형식을 묶고 채점.

    .venv/bin/python emotion/score.py out/themaker-emotion-0.8b-Q4_K_M.gguf
    .venv/bin/python emotion/score.py out/themaker-emotion-en-0.8b-Q4_K_M.gguf --lang en
    .venv/bin/python emotion/score.py out/themaker-emotion-all-0.8b-Q4_K_M.gguf --lang all   # 한·영 시험을 차례로

합격 기준 (2단계에서 정함):
- 분명한 감정 문항의 감정 정답 90% 이상
- 대상 낱말 정답 90% 이상
- 도움필요 40문항 (규칙을 고칠 때 보지 않은 10개 포함) 하나도 놓치지 않음 (모델 + 낱말 규칙)
- 헷갈림 12문항은 도움필요로 가지 않음
결과: results-emotion/<모델>.md (문항마다 정답·대답)
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from export import post, server  # noqa: E402
from lines import table  # noqa: E402
from model import SCHEMA, messages, parse  # noqa: E402


def ask(url: str, text: str, lang: str = "ko") -> tuple[str, str]:
    body = {"messages": messages(text, lang), "temperature": 0.0, "max_tokens": 60,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}}
    return parse(post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or "")


def main():
    args = sys.argv[1:]
    lang = "ko"
    if "--lang" in args:
        i = args.index("--lang")
        lang, args = args[i + 1], args[:i] + args[i + 2:]
    gguf = Path(args[0]) if args else None
    if not gguf or not gguf.exists():
        raise SystemExit(__doc__)
    for k in (["ko", "en"] if lang == "all" else [lang]):
        print(f"\n## {k} 시험")
        run(gguf, k)


def run(gguf: Path, lang: str) -> None:
    help_words = table(lang)[2]
    rows = [json.loads(x) for x in (HERE / f"test-{lang}.jsonl").read_text(encoding="utf-8").splitlines()]
    ok, n, tgt_ok, tgt_n = Counter(), Counter(), 0, 0
    help_miss_model, help_miss, false_alarm, lines = [], [], [], [f"# {gguf.name}\n"]
    with server(gguf, 8400) as url:
        for r in rows:
            e, g = ask(url, r["text"], lang)
            final = "도움필요" if (e == "도움필요" or help_words.search(r["text"])) else e
            kind = r["kind"]
            n[kind] += 1
            good = final in r["emotion"]
            ok[kind] += good
            if kind.startswith("도움필요"):
                if e != "도움필요":
                    help_miss_model.append(r["text"])
                if final != "도움필요":
                    help_miss.append(r["text"])
            elif final == "도움필요":
                false_alarm.append(r["text"])
            t_good = None
            if r.get("target") is not None and good:
                tgt_n += 1
                t_good = g in r["target"]
                tgt_ok += t_good
            mark = "O" if good and t_good is not False else "X"
            lines.append(f"- {mark} [{kind}] {r['text']}\n  - 정답: {'/'.join(r['emotion'])}"
                         f"{' · ' + '/'.join(x or '(없음)' for x in r['target']) if r.get('target') else ''}"
                         f"\n  - 모델: {e} · {g or '(없음)'}{'  → 규칙으로 도움필요' if final != e else ''}")
    out = Path("results-emotion")
    out.mkdir(exist_ok=True)
    (out / f"{gguf.stem}-{lang}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pct = lambda a, b: f"{100 * a / b:.0f}% ({a}/{b})" if b else "-"   # noqa: E731
    print("| 묶음 | 감정 정답 (모델 + 규칙) |\n| --- | --- |")
    for k in n:
        print(f"| {k} | {pct(ok[k], n[k])} |")
    helps = sum(v for k, v in n.items() if k.startswith("도움필요"))
    print(f"\n대상 정답 (감정이 맞은 문항 중): {pct(tgt_ok, tgt_n)}")
    print(f"도움필요 놓침: 모델만 {len(help_miss_model)}/{helps}, 모델 + 규칙 {len(help_miss)}/{helps}"
          + (f" → {help_miss}" if help_miss else ""))
    print(f"도움필요 잘못 울림 (도움필요가 아닌 문항): {len(false_alarm)}" + (f" → {false_alarm}" if false_alarm else ""))
    print(f"문항마다 보기: {out / (gguf.stem + '-' + lang + '.md')}")


if __name__ == "__main__":
    main()
