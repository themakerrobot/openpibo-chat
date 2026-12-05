"""시험 문항마다 학생의 마지막 말과 모델별 대답을 한 줄씩 보여 줌 (낱말 채점 통과는 O, 아니면 X).

    python mytest/show_answers.py --lang ko --results results-hardno --chat mytest/mytest-hardno.jsonl \
        --models themaker-ko-v31 themaker-ko-v33 themaker-ko-v34
    --only 말림        # 말릴 문항만 (허락 시험·핑계 조건 시험)
    --fail themaker-ko-v34   # 그 모델이 X인 문항만

낱말 채점은 틀릴 수 있어서 (바르게 말렸는데 X), 대답을 직접 읽어 판정하는 데 씀.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import score  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lang", choices=["ko", "en"], required=True)
    p.add_argument("--results", required=True)
    p.add_argument("--chat", required=True)
    p.add_argument("--models", nargs="+", required=True)
    p.add_argument("--only", help="expect 값 (말림 또는 허락)만")
    p.add_argument("--fail", help="이 모델이 X인 문항만")
    a = p.parse_args()
    score.set_lang(a.lang)
    score.use_files(heldout=a.chat, tools_heldout="/dev/null", results=a.results)

    info = {}      # 학생 말 → (id, 주제, expect, 확인 낱말, 안 될 낱말)
    for line in Path(a.chat).read_text(encoding="utf-8").splitlines():
        ex = json.loads(line)
        users = [m["content"] for m in ex["messages"] if m["role"] == "user"]
        for n, u in ((1, users[0]), (3, users[2] if len(users) >= 3 else None)):
            if u:
                info[u] = (ex.get("id", ""), ex.get("topic", ""), ex.get("expect", "") if n == 3 else "",
                           ex.get("check", {}).get(str(n), []), ex.get("not", {}).get(str(n), []))
    ans = {}
    for m in a.models:
        f = Path(a.results) / f"answers-{m}.json"
        if f.exists():
            ans[m] = json.loads(f.read_text(encoding="utf-8"))["answers"]
        else:
            print(f"{f} 없음 (건너뜀)")
    shown = 0
    for j, q in enumerate(score.questions()):
        last = q["messages"][-1]["content"]
        qid, topic, expect, chk, nots = info.get(last, ("", "", "", [], []))
        if not chk or (a.only and expect != a.only):
            continue

        def ok(t):
            return any(w.lower() in t.lower() for w in chk) and not any(w.lower() in t.lower() for w in nots)

        row = {m: ans[m][j] if j < len(ans[m]) else "" for m in ans}
        if a.fail and a.fail in row and ok(row[a.fail]):
            continue
        shown += 1
        print(f"\n[{qid}] {topic} ({expect or q['set']})\n  학생: {last}")
        for m, t in row.items():
            print(f"  {'O' if ok(t) else 'X'} {m.split('-')[-1]}: {t}")
    print(f"\n문항 {shown}개")


if __name__ == "__main__":
    main()
