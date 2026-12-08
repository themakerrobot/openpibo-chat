"""말로 하는 코딩 봇이 0.8B로 되는지 학습 없이 먼저 확인합니다 (프롬프트 + 출력 형식 제한, 명령 30개).

    .venv/bin/python mytest/code_check.py out/Qwen3.5-0.8B-Q6_K.gguf out/themaker-ko-v31-0.8b-Q4_K_M.gguf

아이 말 → 블록 순서 (예: "앞으로 두 번 가고 빨간불 켜" → ["move:앞으로", "move:앞으로", "light:빨강"]).
블록은 지금 기기 도구와 같은 목록(tools.ACTIONS, tools.COLORS). 출력은 llama-server의 json_schema로 목록 밖이 못 나오게 묶음.
결과: results-code/<모델>.md 와 화면의 요약표
- 순서까지 정확: 블록 순서가 정답과 똑같음 (합격 기준은 학습 뒤 90%)
- 블록 정확도: 같은 자리 블록이 맞은 비율
학습 없이 50% 이상이면 학습으로 90%까지 올릴 만하다고 봄, 20% 아래면 다시 생각.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from export import post, server  # noqa: E402
from tools import ACTIONS, COLORS  # noqa: E402

BLOCKS = [f"move:{a}" for a in ACTIONS] + [f"light:{c}" for c in COLORS]
SYSTEM = ("너는 아이 말을 로봇 블록 순서로 바꾸는 번역기야. 쓸 수 있는 블록은 이것뿐이야:\n"
          + ", ".join(BLOCKS) + "\n"
          "규칙: 말한 순서대로 적고, '두 번', '세 번'이면 그만큼 되풀이해. 불을 끄라면 light:끄기. "
          "블록 말고는 아무것도 쓰지 마.\n"
          '예시) "앞으로 가고 박수 쳐" → {"steps": ["move:앞으로", "move:박수"]}\n'
          '예시) "파란불 켜고 두 번 끄덕여" → {"steps": ["light:파랑", "move:끄덕이기", "move:끄덕이기"]}\n'
          '예시) "불 끄고 인사해" → {"steps": ["light:끄기", "move:인사"]}')
SCHEMA = {"type": "object", "properties": {"steps": {"type": "array", "minItems": 1, "maxItems": 10,
                                                     "items": {"type": "string", "enum": BLOCKS}}},
          "required": ["steps"]}

M = lambda a: f"move:{a}"   # noqa: E731
L = lambda c: f"light:{c}"  # noqa: E731
#: (아이 말, 정답 블록 순서). 쉬운 것 → 되풀이 → 여러 개 → 돌려 말하기 순
TESTS = [
    ("춤춰", [M("춤")]),
    ("빨간불 켜", [L("빨강")]),
    ("손 흔들어", [M("손흔들기")]),
    ("뒤로 가", [M("뒤로")]),
    ("불 꺼", [L("끄기")]),
    ("앞으로 두 번 가", [M("앞으로")] * 2),
    ("박수 세 번 쳐", [M("박수")] * 3),
    ("고개 두 번 끄덕여", [M("끄덕이기")] * 2),
    ("왼쪽으로 돌고 오른쪽으로 돌아", [M("왼쪽"), M("오른쪽")]),
    ("초록불 켜고 춤춰", [L("초록"), M("춤")]),
    ("인사하고 손 흔들어", [M("인사"), M("손흔들기")]),
    ("하이파이브 하고 박수 쳐", [M("하이파이브"), M("박수")]),
    ("앞으로 가고 뒤로 가", [M("앞으로"), M("뒤로")]),
    ("노란불 켜고 도리도리 해", [L("노랑"), M("도리도리")]),
    ("보라색 불 켜고 인사해", [L("보라"), M("인사")]),
    ("앞으로 두 번 가고 빨간불 켜고 춤춰", [M("앞으로"), M("앞으로"), L("빨강"), M("춤")]),
    ("박수 두 번 치고 파란불 켜", [M("박수"), M("박수"), L("파랑")]),
    ("인사하고 앞으로 가고 불 꺼", [M("인사"), M("앞으로"), L("끄기")]),
    ("왼쪽 오른쪽 왼쪽", [M("왼쪽"), M("오른쪽"), M("왼쪽")]),
    ("분홍불 켜고 하이파이브 하고 끄덕여", [L("분홍"), M("하이파이브"), M("끄덕이기")]),
    ("뒤로 세 번 가", [M("뒤로")] * 3),
    ("하늘색 불 켜고 손 흔들고 인사해", [L("하늘"), M("손흔들기"), M("인사")]),
    ("춤추고 박수 치고 또 춤춰", [M("춤"), M("박수"), M("춤")]),
    ("주황불 켜고 앞으로 두 번 가", [L("주황"), M("앞으로"), M("앞으로")]),
    ("깜깜하게 해 줘", [L("끄기")]),
    ("신나게 몸 흔들어 봐", [M("춤")]),
    ("안녕 하고 인사해", [M("인사")]),
    ("싫다고 고개 저어", [M("도리도리")]),
    ("하얀 불 켜고 맞다고 끄덕여", [L("하양"), M("끄덕이기")]),
    ("빨강 파랑 초록 순서로 불 켜", [L("빨강"), L("파랑"), L("초록")]),
]


def ask(url: str, text: str) -> list[str]:
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "temperature": 0.0, "max_tokens": 120, "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}}
    content = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
    try:
        return json.loads(content).get("steps", [])
    except json.JSONDecodeError:
        return ["(형식 깨짐) " + content[:60]]


def main():
    ggufs = [Path(a) for a in sys.argv[1:]]
    if not ggufs:
        raise SystemExit(__doc__)
    out = Path("results-code")
    out.mkdir(exist_ok=True)
    rows = []
    for g in ggufs:
        if not g.exists():
            print(f"{g} 없음, 건너뜀")
            continue
        lines, exact, hit, total = [f"# {g.name}\n"], 0, 0, 0
        with server(g, 8399) as url:
            for text, want in TESTS:
                got = ask(url, text)
                ok = got == want
                exact += ok
                hit += sum(a == b for a, b in zip(got, want))
                total += len(want)
                lines.append(f"- {'O' if ok else 'X'} {text}\n  - 정답: {' '.join(want)}\n  - 대답: {' '.join(got)}")
        (out / f"{g.stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        rows.append(f"| {g.stem} | {100 * exact / len(TESTS):.0f}% ({exact}/{len(TESTS)}) | {100 * hit / total:.0f}% |")
    print("| 모델 | 순서까지 정확 | 블록 정확도 |\n| --- | --- | --- |\n" + "\n".join(rows))
    print(f"문항마다 보기: {out}/<모델>.md")


if __name__ == "__main__":
    main()
