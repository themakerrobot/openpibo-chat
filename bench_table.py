"""bench.sh 결과(results-bench/*/…/results_*.json)를 모델 카드에 넣을 표로.

    python bench_table.py            # 화면에 표 (마크다운), results-bench/README.md에도 씀
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path("results-bench")
#: (시험, 보여 줄 이름, 지표 후보 순서). lm_eval json의 results[시험]["지표,none"]
COLS = [("kobest_boolq", "KoBEST BoolQ", ["acc"]), ("kobest_copa", "COPA", ["acc"]),
        ("kobest_hellaswag", "HellaSwag", ["acc_norm", "acc"]), ("kobest_sentineg", "SentiNeg", ["acc"]),
        ("kobest_wic", "WiC", ["acc"]), ("haerae", "HAE-RAE", ["acc_norm", "acc"]), ("kmmlu", "KMMLU", ["acc"]),
        ("ifeval", "IFEval (prompt strict)", ["prompt_level_strict_acc"]),
        ("ifeval", "IFEval (inst strict)", ["inst_level_strict_acc"])]
ORDER = ["qwen3.5-0.8b", "themaker-ko-v31", "themaker-en-v31", "qwen3.5-4b", "themaker-4b"]


def load() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted(ROOT.glob("*/*/results_*.json")):
        name = f.parent.parent.name.rsplit("-", 1)[0]
        out.setdefault(name, {}).update(json.loads(f.read_text())["results"])
    return out


def cell(res: dict, task: str, metrics: list[str]) -> str:
    r = res.get(task)
    if not r:
        return "-"
    for m in metrics:
        if f"{m},none" in r:
            return f"{100 * r[f'{m},none']:.1f}"
    return "-"


def main():
    data = load()
    cols = [c for c in COLS if any(c[0] in d for d in data.values())]
    names = [n for n in ORDER if n in data] + sorted(set(data) - set(ORDER))
    lines = ["| 모델 | " + " | ".join(c[1] for c in cols) + " |", "| --- |" + " --- |" * len(cols)]
    lines += ["| " + n + " | " + " | ".join(cell(data[n], t, m) for t, _, m in cols) + " |" for n in names]
    text = "\n".join(lines) + ("\n\nlm-evaluation-harness 0.4.13, hf bf16, 대화 템플릿 적용, 생각 끔, 기본 few-shot. "
                               "더메이커는 기기와 같은 시스템 글, 원본은 시스템 글 없이. 숫자는 %(정확도).\n")
    print(text)
    ROOT.mkdir(exist_ok=True)
    (ROOT / "README.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
