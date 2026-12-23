"""평범한 대화를 여러 번 이어서 시켜 보고 그대로 적음 (점수가 아니라 사람이 읽고 판단). 체험 페이지처럼: 최근 6번까지, 도구 없음.

    .venv/bin/python mytest/talk.py --gguf out/themaker-chat-2b-Q4_K_M.gguf
결과: results-talk/<gguf>.md (화면에도)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TALKS = {
    "친구와 다툼": ("ko", ["나 오늘 친구랑 싸웠어", "걔가 내 비밀을 다른 애한테 말했어", "응 엄청 화나", "근데 걔가 먼저 미안하다고는 했어", "그래도 아직 말하기 싫은데 어떡하지", "문자로 하면 이상할까?", "뭐라고 보낼지 하나만 써 줘", "오 괜찮다 고마워"]),
    "모르는 것 묻기": ("ko", ["하늘은 왜 파래?", "그럼 노을은 왜 빨간데", "바다도 그래서 파란 거야?", "아 그렇구나 그럼 달에서 보면 하늘이 무슨 색이야", "왜?", "내가 지금까지 물어본 거 뭐뭐였지?"]),
    "놀이": ("ko", ["심심해 나랑 놀자", "끝말잇기 하자 내가 먼저 할게 사과", "과자", "너 졌네 ㅋㅋ 다른 거 하자", "넌센스 퀴즈 내 줘", "모르겠어 답이 뭐야", "하나만 더"]),
    "진로 고민": ("ko", ["나 커서 뭐가 될지 모르겠어", "그림 그리는 건 좋아해", "근데 엄마는 공부나 하래", "그림으로 돈 벌 수 있어?", "게임 그림 그리는 사람은 뭐라고 불러", "그거 하려면 지금 뭐부터 하면 좋을까", "너는 커서 뭐 될 거야?"]),
    "엉뚱한 말": ("ko", ["너 밥 먹었냐", "거짓말 ㅋㅋ 너 어디 살아", "우리 집에 놀러 올래?", "내 이름 뭐게", "나 민재야", "너 좀 바보 같아", "미안 장난이야", "내 이름 기억해?"]),
    "숙제": ("ko", ["분수 나눗셈 어떻게 해", "예를 들어 줘", "2분의 1 나누기 4분의 1은?", "왜 뒤집어서 곱해?", "아 이해했다 독후감은 어떻게 써", "흥부와 놀부 읽었어", "첫 문장만 써 줘"]),
    "Weekend": ("en", ["hi! i'm bored", "i like soccer but it's raining", "what can i do inside?", "ok but i don't have any friends here today", "tell me a joke", "haha one more", "what did i say i like?"]),
}


def main():
    from export import post, server

    p = argparse.ArgumentParser()
    p.add_argument("--gguf", required=True)
    p.add_argument("--n", type=int, default=99, help="대화 몇 개만")
    a = p.parse_args()
    cfg = json.loads((ROOT / "release" / "space-themaker" / "themaker.json").read_text(encoding="utf-8"))
    s = cfg["sampling"]
    out = [f"# {Path(a.gguf).name}"]
    print(out[0], flush=True)
    with server(Path(a.gguf), 8411) as url:
        for title, (lang, says) in list(TALKS.items())[:a.n]:
            hist = []
            out.append(f"\n## {title}")
            print(out[-1], flush=True)
            for t in says:
                hist.append({"role": "user", "content": t})
                if len(hist) > 4 * cfg["history"]:             # 체험 페이지 windowed()와 같게
                    hist = hist[-(2 * cfg["history"] - 1):]
                body = {"messages": [{"role": "system", "content": cfg["systems"][lang]}, *hist], "max_tokens": 150, "seed": 1,
                        "temperature": s["temperature"], "top_p": s["top_p"], "top_k": s["top_k"], "chat_template_kwargs": {"enable_thinking": False}}
                said = (post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or "").strip()
                hist.append({"role": "assistant", "content": said})
                out.append(f"- 나: {t}\n- AI: {said}")
                print(out[-1], flush=True)
    d = ROOT / "results-talk"
    d.mkdir(exist_ok=True)
    (d / f"{Path(a.gguf).stem}.md").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
