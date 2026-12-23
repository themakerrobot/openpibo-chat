"""한국어 수학 풀이 (체험 페이지 web/용, 0.8B·2B): 초등·중등 수학과 로봇 수학 문제 → 짧은 차례 풀이와 답.

원본 2B도 한국어 문제를 꽤 풂. 목표는 틀린 식 세우기(농도, 함께 하는 일, 평균 되돌리기)를 고치고, 섞여 나오는 한자·영어를 없애는 것.
자료: 선생이 단원마다 문제를 쓰고, 생각을 켜고 푼 답과 생각 없이 푼 풀이의 답이 같은 것만 남김 + 숫자로 정답을 계산하는 틀 문제.
시험: general/math-test.txt 50문항 (직접 씀, 정답은 식으로 계산. 숫자만 바꾼 같은 문제도 학습에서 뺌)
합격 (미리 정함): 정답 90% 이상, 다른 나라 글자·수식 기호가 섞인 풀이 2% 이하, 원본보다 5%p 이상 높음

    python general/math_tutor.py score --gguf <원본이나 새 모델>
    python general/math_tutor.py gen      # 선생 (학습 PC). 끊겨도 이어서
    python general/math_tutor.py build    # → data/math.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
TEST = HERE / "math-test.txt"
LOG = HERE.parent / "data" / "math-log.jsonl"
TRAIN = HERE.parent / "data" / "math.jsonl"
PASS, DIRTY = 90, 2
SYSTEM = "너는 수학 풀이 선생님이야. 풀이를 한국어로 짧게 차례대로 쓰고, 마지막 줄에 \"답: \"과 답을 써."
RULE = ("규칙: 1. 2. 3. 처럼 번호를 붙여 2~7줄. 한 줄에 한 걸음. 왜 그 식을 세우는지 첫 줄에 쉬운 말로. ×, ÷, ², √ 를 쓰고 $나 \\ 같은 수식 기호, 별표, 한자, 영어 낱말은 쓰지 마 (x, y, cm, km 같은 것은 됨). "
        "존댓말(-요/-습니다)로. 마지막 줄은 \"답: \"과 숫자(단위는 붙여도 됨). 분수는 3/8처럼.")
UNITS = {
    "초등": ["나눗셈과 나머지", "곱셈과 뺄셈이 섞인 문장제", "시각과 시간", "직사각형의 넓이와 둘레", "들이와 무게 단위", "분수의 덧셈과 뺄셈", "분수의 곱셈", "소수의 나눗셈", "단위 가격과 비례", "삼각형과 사각형의 각도", "비례배분", "원의 둘레와 넓이 (원주율 3.14)", "직육면체의 부피와 겉넓이", "거꾸로 풀기", "최대공약수와 최소공배수", "규칙 찾기", "평균", "백분율과 할인", "약수와 배수", "줄 서기와 간격 (나무 심기)", "올림이 필요한 나눗셈 (며칠, 몇 대가 필요한가)", "거스름돈"],
    "중등": ["일차방정식 활용", "연립방정식", "연립방정식 활용 (다리 수, 나이, 가격)", "이차방정식의 근", "인수분해와 전개", "소금물 농도", "소금물에 물을 더 넣거나 섞기", "함께 하는 일 (일률)", "거리·속력·시간 (왕복, 만나기)", "피타고라스 정리", "일차함수의 기울기와 절편", "부등식을 만족하는 자연수", "경우의 수", "확률", "평균을 맞추려면 몇 점이 필요한가", "원가·정가·이익", "소인수분해와 약수의 개수", "다각형의 내각과 외각", "거듭제곱과 지수법칙", "제곱근 계산", "연속하는 수", "대푯값 (평균, 중앙값, 최빈값)", "닮은 도형의 비"],
    "로봇": ["바퀴 둘레와 간 거리 (원주율 3.14)", "바퀴 회전수 구하기", "기어비와 회전수", "엔코더 펄스와 바퀴 회전", "로봇 속도와 걸리는 시간", "센서 값의 평균과 튀는 값 빼기", "로봇이 간 뒤의 좌표", "출발점까지 곧은 거리", "로봇팔 관절 각도와 도는 속도", "배터리가 줄어드는 빠르기", "카메라 초당 장수와 사진 수", "센서 값을 전압이나 거리로 바꾸기 (범위는 문제에 줌)", "작업 성공률", "물건을 여러 번에 나눠 옮기는 시간", "두 바퀴의 거리 차이", "지도 한 칸의 크기와 실제 거리"]}


def number(t: str):
    """답 글에서 수: 3/8, 1과 2/3은 못 읽음, 1,200원, -15, 31.4cm. 없으면 None."""
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t.replace("−", "-").replace("*", "").replace("$", ""))
    k = re.search(r"(\d+)\s*분의\s*(\d+)", t)                       # 8분의 3
    if k and int(k[1]):
        return Fraction(int(k[2]), int(k[1]))
    m = re.search(r"-?\d+(?:\.\d+)?(?:\s*/\s*\d+)?", t)
    if not m:
        return None
    a, _, b = m[0].replace(" ", "").partition("/")
    return Fraction(a) / Fraction(b) if b and Fraction(b) else Fraction(a)


def final(t: str):
    """마지막 '답:' 줄의 수. x = 7 꼴이면 = 뒤."""
    m = re.findall(r"답\s*[:：은]\s*([^\n]+)", t)
    return number(m[-1].split("=")[-1]) if m else None


def same(a, b) -> bool:
    """같은 수인지. 1/3처럼 소수로 끝나지 않는 답은 둘째 자리까지 맞으면 같음 (5.83 = 35/6)."""
    if a is None or b is None:
        return False
    d = b.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return a == b or (d > 1 and abs(a - b) <= Fraction(1, 100))


def dirty(t: str) -> str:
    """풀이에 섞이면 안 되는 것 (한자·가나, 수식 기호, 영어 낱말). 없으면 빈 글."""
    m = re.search(r"[\u3040-\u30ff\u4e00-\u9fff]|[$\\]|\*\*|(?<![a-zA-Z])(?!RPM|rpm|LED)[a-zA-Z]{4,}", t)
    return m[0] if m else ""


def tests() -> list[tuple[str, str, Fraction]]:
    out = []
    for line in TEST.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            k, q, a = (x.strip() for x in line.split(" | "))
            m = re.fullmatch(r"(-?\d+)/(\d+)", a)
            out.append((k, q, Fraction(int(m[1]), int(m[2])) if m else Fraction(str(eval(a)))))   # noqa: S307 (직접 쓴 식)
    return out


def bones(q: str) -> str:
    return re.sub(r"[\d\s.,?!]+", "", q)


def grams(q: str) -> set:
    b = bones(q)
    return {b[i:i + 4] for i in range(len(b) - 3)}


TESTG = None


def near_test(q: str) -> bool:
    """시험 문제와 숫자만 다르거나 거의 같은 글이면 참."""
    global TESTG
    TESTG = TESTG or [grams(t) for _, t, _ in tests()]
    g = grams(q)
    return any(len(g & t) >= .6 * min(len(g), len(t)) for t in TESTG if t and g)


def templates(r) -> tuple[str, str, Fraction]:
    """정답을 식으로 아는 문제 (원본이 잘 틀리는 갈래 위주)."""
    F, i = Fraction, r.randint
    k = i(0, 11)
    if k == 0:
        a, w, b = i(2, 9) * 2, i(2, 8) * 50, i(1, 6) * 50
        return "중등", r.choice([f"{a}% 소금물 {w}g이 있어요. 여기에 물을 {b}g 부으면 몇 % 소금물이 되나요?", f"소금물 {w}g의 농도가 {a}%예요. 물 {b}g을 섞은 뒤의 농도를 구하세요."]), F(a * w, w + b)
    if k == 1:
        a, b = r.choice([(3, 6), (4, 12), (6, 3), (12, 6), (20, 30), (8, 24), (30, 15), (9, 18), (5, 20), (12, 24), (10, 40), (21, 28)])
        n = r.choice(["수도꼭지 두 개로 물통을 채워요. 하나만 틀면 {a}분, 다른 하나만 틀면 {b}분이 걸려요. 둘 다 틀면 몇 분 만에 차나요?", "로봇 하나는 창고 정리를 {a}시간에, 다른 로봇은 {b}시간에 끝내요. 두 로봇이 같이 하면 몇 시간이 걸리나요?", "벽을 칠하는 데 민수는 {a}일, 지아는 {b}일이 걸려요. 같이 칠하면 며칠이 걸리나요?"])
        return "중등", r.choice([n]).format(a=a, b=b), F(a * b, a + b)
    if k == 2:
        n, m, t = i(2, 6), i(60, 88), i(1, 5)
        return "중등", f"지금까지 {n}번 본 쪽지 시험의 평균이 {m}점이에요. 한 번 더 봐서 평균을 {m + t}점으로 올리려면 이번에 몇 점이 필요한가요?", F((n + 1) * (m + t) - n * m)
    if k == 3:
        c, d = i(4, 15), i(3, 12)
        return "중등", r.choice([f"학과 강아지가 모두 {c + d}마리 있고 다리를 세니 {c * 2 + d * 4}개예요. 강아지는 몇 마리인가요?", f"세발자전거와 두발자전거가 {c + d}대 있고 바퀴는 모두 {c * 2 + d * 3}개예요. 세발자전거는 몇 대인가요?"]) if r.random() < .5 else f"학과 강아지가 모두 {c + d}마리 있고 다리를 세니 {c * 2 + d * 4}개예요. 강아지는 몇 마리인가요?", F(d)
    if k == 4:
        a, b, n = i(10, 24), i(2, 5), i(2, 9)
        return "로봇", f"이가 {a}개인 작은 기어가 이가 {a * b}개인 큰 기어를 돌려요. 큰 기어를 {n}번 돌리려면 작은 기어는 몇 번 돌아야 하나요?", F(b * n)
    if k == 5:
        d, n = i(3, 20), i(2, 30)
        return "로봇", f"지름 {d}cm짜리 바퀴를 단 로봇이 바퀴를 {n}번 굴렸어요. 로봇이 간 거리는 몇 cm인가요? 원주율은 3.14예요.", F(314, 100) * d * n
    if k == 6:
        p, n = r.choice([20, 100, 200, 400, 500, 600]), i(2, 18)
        return "로봇", f"엔코더가 바퀴 한 바퀴에 신호를 {p}번 보내요. 신호가 {p * n // 2}번 왔다면 바퀴는 몇 바퀴 돌았나요?", F(n, 2) if p % 2 == 0 else F(p * n // 2, p)
    if k == 7:
        a, b, s = r.choice([(3, 4), (5, 12), (8, 15), (7, 24), (20, 21)]), 0, i(1, 5)
        return "로봇", f"로봇이 앞으로 {a[0] * s}m 간 다음 직각으로 돌아 {a[1] * s}m 더 갔어요. 처음 자리에서 직선으로 몇 m 떨어져 있나요?", F(round((a[0] ** 2 + a[1] ** 2) ** .5) * s)
    if k == 8:
        a, n, s = i(3, 9), i(20, 90), i(10, 60)
        return "로봇", f"배달 로봇이 물건을 한 번에 {a}개까지 싣고, 한 번 다녀오는 데 {s}초가 걸려요. 물건 {n}개를 모두 나르는 데 몇 초가 걸리나요?", F(-(-n // a) * s)
    if k == 9:
        c, p, d = i(2, 30) * 1000, i(1, 8) * 5, i(1, 6) * 100
        return "중등", f"{c}원에 사 온 인형에 이익을 {p}% 붙여 값을 매긴 뒤, {d}원 싸게 팔았어요. 남은 이익은 얼마인가요?", F(c * p, 100) - d
    if k == 10:
        g, a, b = i(2, 12), *r.choice([(2, 3), (3, 4), (3, 5), (4, 5), (5, 7)])
        return "초등", f"두 수 {g * a}, {g * b}의 최대공약수를 구하세요.", F(g)
    v, u, t = i(2, 12), i(2, 12), i(1, 6)
    return "중등", f"두 사람이 {(v + u) * t}km 떨어진 곳에서 서로를 보고 동시에 출발했어요. 한 사람은 시속 {v}km, 다른 사람은 시속 {u}km로 가면 몇 시간 뒤에 만나나요?", F(t)


def read_log() -> dict:
    out = {}
    if LOG.exists():
        for x in LOG.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(x)
            except json.JSONDecodeError:
                continue
            out[r["key"]] = r
    return out


def good_solution(t: str) -> str:
    t = re.sub(r"\n{2,}", "\n", t.strip())
    lines = t.split("\n")
    ok = 2 <= len(lines) <= 9 and len(t) <= 700 and lines[-1].startswith("답:") and t.count("답:") == 1 and not dirty(t)
    return t if ok else ""


def gen(args):
    from teacher import ask, first_json, load_teacher

    done, r = read_log(), random.Random(0)
    LOG.parent.mkdir(exist_ok=True)
    out = LOG.open("a", encoding="utf-8")

    def put(rec):
        done[rec["key"]] = rec
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()

    llm = load_teacher(args.teacher)
    # 1) 문제 쓰기: 단원마다 여러 번, 한 번에 10개
    jobs = [(k, u, n) for k, us in UNITS.items() for u in us for n in range(args.rounds) if f"q|{k}|{u}|{n}" not in done]
    where = ["학교", "가게", "캠핑", "운동장", "요리", "도서관", "여행", "농장", "공장", "동아리", "생일", "게임"]
    for s in range(0, len(jobs), args.chunk):
        part = jobs[s:s + args.chunk]
        texts = ask(llm, [f"한국 {'로봇을 배우는 학생' if k == '로봇' else k + '학생'}이 풀 수학 문제를 10개 써. 단원: {u}. 소재는 {', '.join(r.sample(where, 3))} 등으로 골고루, 숫자와 묻는 것과 문장 꼴이 서로 다르게. "
                          "한국어 존댓말, 문제마다 답은 수 하나만 나오게, 답이 하나로 정해지게, 그림 없이 풀 수 있게. 필요한 수는 문제에 다 써 줘. 쉬운 것부터 어려운 것까지.\n"
                          'JSON으로만 답해: {"문제": ["…", …]}' for k, u, _ in part], 2500, think=False)
        for (k, u, n), t in zip(part, texts):
            j = first_json(t) or {}
            put({"key": f"q|{k}|{u}|{n}", "kind": k, "items": [str(q).strip() for q in j.get("문제", []) if isinstance(q, str) and 12 <= len(q) <= 260]})
        print(f"문제 {min(s + args.chunk, len(jobs))}/{len(jobs)}", flush=True)
    seen, qs = set(), []
    for key in sorted(k for k in done if k.startswith("q|")):
        for q in done[key]["items"]:
            if bones(q) not in seen and not near_test(q) and not dirty(q):
                seen.add(bones(q))
                qs.append((done[key]["kind"], q, None))
    per, tr = Counter(), random.Random(1)
    while sum(per.values()) < args.templates:
        k, q, a = templates(tr)
        if q not in seen and not near_test(q):
            seen.add(q)
            per[k] += 1
            qs.append((k, q, a))
    print(f"풀 문제 {len(qs)}개 (정답을 식으로 아는 것 {args.templates})", flush=True)
    # 2) 답을 모르는 문제는 생각을 켜고 답만, 3) 풀이는 생각 없이 두 번. 답이 같은 풀이만 나중에 씀
    todo = [(k, q, a) for k, q, a in qs if f"s|{q}" not in done]
    for s in range(0, len(todo), args.chunk):
        part = todo[s:s + args.chunk]
        need = [q for _, q, a in part if a is None]
        gold = dict(zip(need, (final(t) for t in ask(llm, [f"{q}\n\n문제를 풀고 마지막 줄에 \"답: 숫자\"로만 써. 분수는 3/8처럼. 문제가 말이 안 되거나 답이 하나로 정해지지 않으면 \"답: 없음\"." for q in need], 3000)))) if need else {}
        two = ask(llm, [f"{q}\n\n학생에게 보여 줄 풀이를 써. {RULE}" for _, q, _ in part for _ in range(2)], 700, think=False)
        for n, (k, q, a) in enumerate(part):
            g = a if a is not None else gold.get(q)
            sols = list(dict.fromkeys(x for x in map(good_solution, two[2 * n:2 * n + 2]) if x and same(final(x), g)))
            put({"key": f"s|{q}", "kind": k, "q": q, "gold": str(g) if g is not None else "", "sols": sols, "made": a is not None})
        print(f"풀이 {min(s + args.chunk, len(todo))}/{len(todo)} · 쓸 수 있는 것 {sum(bool(v.get('sols')) for x, v in done.items() if x.startswith('s|'))}", flush=True)


def build(args):
    r, rows, c = random.Random(0), [], Counter()
    recs = [v for k, v in read_log().items() if k.startswith("s|") and v["sols"] and not near_test(v["q"])]
    for v in recs:
        for t in v["sols"][:2]:
            c[v["kind"]] += 1
            rows.append({"kind": "math", "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": v["q"]}, {"role": "assistant", "content": t}]})
    if len(recs) < args.least:
        raise SystemExit(f"쓸 수 있는 문제가 {len(recs)}개뿐이라 멈춤 (적어도 {args.least}개)")
    r.shuffle(rows)
    TRAIN.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    print(f"{TRAIN}: 문제 {len(recs)}개, 풀이 {len(rows)}개 · " + ", ".join(f"{k} {n}" for k, n in c.most_common()))


def score(args):
    from export import post, server

    gguf, lines, ok, by, bad = Path(args.gguf), [], 0, Counter(), 0
    rows = tests()
    with server(gguf, 8413) as url:
        for k, q, g in rows:
            t = post(f"{url}/v1/chat/completions", {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}], "temperature": 0.0, "max_tokens": 500,
                                                    "chat_template_kwargs": {"enable_thinking": False}})["choices"][0]["message"].get("content") or ""
            o, d = same(final(t), g), dirty(t)
            ok += o
            by[k] += o
            bad += bool(d)
            lines.append(f"### {'O' if o else 'X'} [{k}] {q} (정답 {g})" + (f" · 섞임 {d}" if d else "") + f"\n{t.strip()}\n")
    n, tot = len(rows), Counter(k for k, _, _ in rows)
    pct, dp = 100 * ok / n, 100 * bad / n
    d = HERE.parent / "results-general"
    d.mkdir(exist_ok=True)
    first = d / f"math-base-{args.size}.json"
    if args.base:
        first.write_text(json.dumps({"pct": pct}))
    b = json.loads(first.read_text())["pct"] if first.exists() else None
    head = [f"## {gguf.name} · 수학 풀이 시험", f"- 정답: {pct:.0f}% ({ok}/{n}) · " + ", ".join(f"{k} {by[k]}/{tot[k]}" for k in tot), f"- 다른 나라 글자·수식 기호가 섞인 풀이: {dp:.0f}%"]
    if not args.base:
        good = pct >= PASS and dp <= DIRTY and (b is None or pct >= b + 5)
        head.append(f"- 판정: {'합격' if good else '불합격'} (정답 {PASS}% 이상, 섞임 {DIRTY}% 이하, 원본{'' if b is None else f' {b:.0f}%'}보다 5%p 이상 높음)")
    (d / f"math-{gguf.stem}.md").write_text("\n".join(head) + "\n\n" + "\n".join(lines), encoding="utf-8")
    print("\n".join(head), flush=True)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("gen")
    s.add_argument("--rounds", type=int, default=10, help="단원마다 문제 쓰기를 몇 번 (한 번에 10개)")
    s.add_argument("--templates", type=int, default=1200)
    s.add_argument("--chunk", type=int, default=256)
    s.add_argument("--teacher")
    s = sub.add_parser("build")
    s.add_argument("--least", type=int, default=2500)
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--size", default="2b")
    s.add_argument("--base", action="store_true", help="원본 기준점으로 적어 둠")
    a = p.parse_args()
    {"gen": gen, "build": build, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
