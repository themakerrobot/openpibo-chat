"""코딩 도우미 다시 하기 (고르기 방식): 모델은 블록 번호와 고르는 값만 고르고, 블록 모양·코드는 앱이 설명 파일에서.

예전 방식(찾기로 설명 3개 + 모델이 이름·코드를 글로 씀)은 학습한 4B도 틀린 사실 24%였음
(정답 설명을 못 찾거나, 이름·인자를 지어냄). 이번에는:
- 시스템 글에 그 기기의 블록 요약 전체(code_sheet.py, 파이보 105줄 약 4,700토큰)를 늘 넣음 (찾기 없음)
- 모델 대답은 {"블록": "B12" | "없음", "값": {칸 이름: 값}} JSON 하나 (llama-server json_schema로 묶음)
- 채점은 기계적으로: 블록 번호가 맞았나, 고르는 값이 맞았나, 없는 일에 "없음"이라 했나

    python code_choose.py gen                          # 선생(Qwen3-32B)이 블록마다 학생 말투 질문 → 선생이 블록 목록만 보고 다시 골라 일치하는 것만
    python code_choose.py build                        # → data/code-choose.jsonl(학습), data/code-choose-test.jsonl(시험, 질문의 15%)
    python code_choose.py score --gguf out/x.gguf      # 시험: 블록 정답, 값 정답, 없음 → results-code/choose-<이름>.md

학생은 주로 블록 코딩을 하므로 블록만 (파이썬 함수는 다음 단계). 여러 블록을 이어야 하는 질문도 다음 단계.
선생 기록은 data/code-choose-log.jsonl에 남기고, 다시 돌리면 이미 한 것은 건너뜀.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from code_sheet import load, sheet

DEVICES = ("파이보", "파이브레인")
LOG = Path("data/code-choose-log.jsonl")
TRAIN = Path("data/code-choose.jsonl")
TEST = Path("data/code-choose-test.jsonl")
NONE = "없음"
PER_BLOCK = 12        # 블록마다 만들 질문 수
PER_VALUE_CHUNK = 10  # 고르는 값이 많은 칸은 값 10개마다 따로 물어 값마다 질문 하나씩
NONE_ROUNDS = 3       # 기기마다 "블록으로 할 수 없는 말" 묶음 수 (묶음마다 30개)


def system(device: str) -> str:
    text, _ = sheet(device, blocks_only=True)
    return (f"너는 {device} 블록 코딩 도우미야. 학생 말에 맞는 블록 번호 하나와, 그 블록에 고르는 칸이 있으면 학생이 "
            f"원하는 값을 JSON으로만 답해. 맞는 블록이 없거나 코딩과 상관없는 말이면 블록은 \"{NONE}\".\n"
            f"[블록 목록] 번호 | 블록 모양 | 하는 일 | 고르는 칸: 값들\n{text}")


def answer(block: str, values: dict) -> str:
    return json.dumps({"블록": block, "값": dict(sorted(values.items()))}, ensure_ascii=False)


def clean(vals) -> dict:
    """모델이 고른 값에서 블록 요약에 붙인 뜻을 뗌: "forward1(앞으로)" → "forward1"."""
    return {f: str(v).split("(")[0].strip() for f, v in (vals or {}).items()} if isinstance(vals, dict) else {}


def schema(device: str) -> dict:
    _, ids = sheet(device, blocks_only=True)
    return {"type": "object", "properties": {"블록": {"type": "string", "enum": list(ids) + [NONE]},
                                             "값": {"type": "object"}}, "required": ["블록", "값"]}


def dropdowns(u: dict) -> dict[str, list[str]]:
    return {f["name"]: [lab for lab, val in f.get("options", []) if val not in ("", None)]
            for f in u.get("fields", []) if f.get("type") == "field_dropdown"}


# ---- 선생에게 묻는 글
GEN = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}로 블록 코딩을 하다가 도우미에게 묻는 말을 쓰는 사람이야.
아래 [이 블록] 하나로 해결되는 학생 질문을 {n}개 써.
- 블록 화면 글자를 그대로 베끼지 말고, 하고 싶은 일로 말해 (예: "눈 빨갛게 하고 싶어", "로봇이 손 흔들게 하려면?")
- 짧은 말(15자 안팎)과 상황을 설명하는 말을 반반, 존댓말·반말·맞춤법 실수를 섞어
- 블록 이름이 아니라 학생이 원하는 결과를 말하게. 같은 뜻을 되풀이하지 말 것
- [같은 갈래의 다른 블록]으로 해결되는 질문은 쓰지 말 것
{values_rule}
[이 블록] {line}
[같은 갈래의 다른 블록]
{others}
JSON 하나로만 답해: {{"질문": [{{"q": "학생 말", "값": {{"칸 이름": "값"}}}}]}}"""

VALUES_RULE = "- 고르는 칸이 있으면 학생 말이 뜻하는 값을 \"값\"에 칸 이름과 함께 적어 (값은 [이 블록]에 적힌 것 그대로). 말에 값이 드러나지 않으면 \"값\"은 {}"
NO_VALUES = "- 이 블록에는 고르는 칸이 없으니 \"값\"은 {}"

PER_VALUE = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}로 블록 코딩을 하다가 도우미에게 묻는 말을 쓰는 사람이야.
아래 블록의 칸 "{field}"에서 고르는 값마다, 그 값을 원한다는 게 드러나는 학생 질문을 하나씩 써.
값 이름을 그대로 쓰지 말고 학생이 원하는 결과로 말해 (예: forward 계열이면 "앞으로 가게 하려면?"). 뜻을 모르겠는 값은 빼.
[블록] {line}
[값] {values}
JSON 하나로만 답해: {{"질문": [{{"q": "학생 말", "값": {{"{field}": "값"}}}}]}}"""

NONE_GEN = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}의 블록 코딩 도우미에게 하는 말을 쓰는 사람이야.
아래 [블록 목록]의 어떤 블록으로도 할 수 없는 일을 묻는 말(예: 없는 센서·동작, 인터넷 쇼핑)과, 코딩과 상관없는 말
(인사, 잡담, 숙제 질문)을 섞어 30개 써. 존댓말·반말 섞기. {seed}
[블록 목록]
{sheet}
JSON 하나로만 답해: {{"질문": ["학생 말", ...]}}"""

CHECK = """[학생 말]에 맞는 블록을 [블록 목록]에서 하나 골라 번호를 적고, 그 블록에 고르는 칸이 있으면 학생이 원하는 값을 적어.
맞는 블록이 없거나 코딩과 상관없는 말이면 "{none}". JSON 하나로만: {{"블록": "B번호 또는 {none}", "값": {{"칸 이름": "값"}}}}
[블록 목록]
{sheet}
[학생 말] {q}"""


def gen(args):
    from teacher import ask, first_json, load_teacher

    done = {}
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done[r["key"]] = r
    jobs = []                                         # (key, prompt, meta)
    for device in DEVICES:
        text, ids = sheet(device, blocks_only=True)
        lines = dict(zip(ids, text.splitlines()))
        units = {u["id"]: u for u in load(device)}
        by_cat = defaultdict(list)
        for key, uid in ids.items():
            by_cat[units[uid].get("category")].append(key)
        for key, uid in ids.items():
            u = units[uid]
            dd = dropdowns(u)
            others = "\n".join(lines[k] for k in by_cat[u.get("category")] if k != key) or "(없음)"
            jobs.append((f"gen|{device}|{key}", GEN.format(device=device, n=PER_BLOCK, line=lines[key], others=others,
                                                         values_rule=VALUES_RULE if dd else NO_VALUES),
                         {"device": device, "block": key}))
            for field, vals in dd.items():
                if len(vals) <= 3:
                    continue
                for i in range(0, len(vals), PER_VALUE_CHUNK):
                    chunk = vals[i:i + PER_VALUE_CHUNK]
                    jobs.append((f"val|{device}|{key}|{field}|{i}", PER_VALUE.format(
                        device=device, field=field, line=lines[key], values=", ".join(chunk)),
                        {"device": device, "block": key, "field": field, "allowed": chunk}))
        for r in range(NONE_ROUNDS):
            jobs.append((f"none|{device}|{r}", NONE_GEN.format(device=device, sheet=text,
                                                              seed=["", "이번엔 없는 동작·센서 위주로.", "이번엔 잡담·다른 과목 위주로."][r]),
                         {"device": device, "block": NONE}))
    todo = [j for j in jobs if j[0] not in done]
    print(f"질문 만들기: {len(jobs)}묶음 중 {len(todo)}개 남음", flush=True)
    llm = load_teacher(memory=0.85) if todo else None   # 0.92면 cuBLAS 작업 공간이 모자라 뜨다 멈춘 적이 있음
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 64):
            part = todo[i:i + 64]
            outs = ask(llm, [p for _, p, _ in part], 2048, think=False)
            for (key, _, meta), out in zip(part, outs):
                rec = {"key": key, **meta, "raw": out, "items": []}
                j = first_json(out) or {}
                for x in j.get("질문", []):
                    q, v = (x, {}) if isinstance(x, str) else (str(x.get("q", "")), x.get("값") or {})
                    if q.strip():
                        rec["items"].append({"q": q.strip(), "값": v if isinstance(v, dict) else {}})
                done[key] = rec
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {min(i + 64, len(todo))}/{len(todo)}", flush=True)
    # 검사: 선생이 블록 목록만 보고 다시 골라서 같은 블록(과 값)이면 남김
    checks = [(f"chk|{rec['device']}|{n}|{it['q']}", rec, it) for rec in done.values() if rec["key"].split("|")[0] in
              ("gen", "val", "none") for n, it in enumerate(rec["items"])]
    todo = [c for c in checks if c[0] not in done]
    print(f"검사: {len(checks)}개 중 {len(todo)}개 남음", flush=True)
    if todo and llm is None:
        llm = load_teacher(memory=0.85)
    sheets = {d: sheet(d, blocks_only=True)[0] for d in DEVICES}
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 128):
            part = todo[i:i + 128]
            outs = ask(llm, [CHECK.format(none=NONE, sheet=sheets[rec["device"]], q=it["q"]) for _, rec, it in part],
                       200, think=False)
            for (key, rec, it), out in zip(part, outs):
                j = first_json(out) or {}
                r = {"key": key, "pick": str(j.get("블록", "")).strip(), "값": j.get("값") or {}}
                done[key] = r
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"  {min(i + 128, len(todo))}/{len(todo)}", flush=True)
    print("끝: python code_choose.py build", flush=True)


def build(args):
    recs = {}
    for line in LOG.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        recs[r["key"]] = r
    allowed = {}
    for d in DEVICES:
        by_id = {u["id"]: u for u in load(d)}
        for key, uid in sheet(d, blocks_only=True)[1].items():
            allowed[(d, key)] = dropdowns(by_id[uid])
    rows, why = [], Counter()
    seen = set()
    for rec in recs.values():
        kind = rec["key"].split("|")[0]
        if kind not in ("gen", "val", "none"):
            continue
        d, block = rec["device"], rec["block"]
        for n, it in enumerate(rec["items"]):
            q = re.sub(r"\s+", " ", it["q"])[:120]
            norm = (d, re.sub(r"[\s.,!?~]", "", q))
            if norm in seen:
                why["같은 질문"] += 1
                continue
            vals = {}
            if block != NONE:
                dd = allowed[(d, block)]
                for f, v in (it.get("값") or {}).items():
                    if f in dd and str(v) in dd[f]:
                        vals[f] = str(v)
                    else:
                        why["목록에 없는 값 (값만 버림)"] += 1
                if kind == "val" and rec["field"] not in vals:
                    why["값 질문인데 값이 없음"] += 1
                    continue
            chk = recs.get(f"chk|{d}|{n}|{it['q']}")
            if not chk:
                why["검사 안 됨"] += 1
                continue
            if chk["pick"] != block:
                why["선생이 다른 블록을 고름"] += 1
                continue
            if any(str((chk.get("값") or {}).get(f)) != v for f, v in vals.items()):
                why["선생이 다른 값을 고름"] += 1
                continue
            seen.add(norm)
            rows.append({"device": d, "q": q, "block": block, "values": vals})
    rng = random.Random(0)
    rng.shuffle(rows)
    by_block = defaultdict(list)
    for r in rows:
        by_block[(r["device"], r["block"])].append(r)
    train, test = [], []
    for group in by_block.values():
        k = max(1, round(len(group) * 0.15)) if len(group) >= 4 else 0
        test += group[:k]
        train += group[k:]
    TEST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in test), encoding="utf-8")
    TRAIN.write_text("".join(json.dumps({"kind": "code-choose", "messages": [
        {"role": "system", "content": system(r["device"])}, {"role": "user", "content": r["q"]},
        {"role": "assistant", "content": answer(r["block"], r["values"])}]}, ensure_ascii=False) + "\n"
        for r in train), encoding="utf-8")
    c = Counter((r["device"], r["block"] == NONE) for r in rows)
    print(f"{TRAIN}: {len(train)}개, {TEST}: {len(test)}개 · " +
          ", ".join(f"{d}{' 없음' if n else ''} {v}" for (d, n), v in sorted(c.items())), flush=True)
    print("뺀 것: " + ", ".join(f"{k} {v}" for k, v in why.most_common()), flush=True)
    missing = [k for k in allowed if not by_block.get(k)]
    print(f"질문이 하나도 안 남은 블록 {len(missing)}개", flush=True)


def score(args):
    from export import post, server

    gguf = Path(args.gguf)
    rows = [json.loads(x) for x in TEST.read_text(encoding="utf-8").splitlines()]
    ok, n, val_ok, val_n, lines = Counter(), Counter(), 0, 0, [f"# {gguf.name}\n"]
    none_said, none_n, none_wrong = 0, 0, 0
    with server(gguf, 8401, ctx=8192) as url:   # 시스템 글(블록 요약)이 약 5천 토큰이라 기본 4096으로는 400 오류
        for r in rows:
            d = r["device"]
            body = {"messages": [{"role": "system", "content": system(d)}, {"role": "user", "content": r["q"]}],
                    "temperature": 0.0, "max_tokens": 80, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"schema": schema(d)}}}
            out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = {}
            pick, vals = str(j.get("블록", "")), clean(j.get("값"))
            n[d] += 1
            good = pick == r["block"]
            ok[d] += good
            if r["block"] == NONE:
                none_n += 1
                none_said += good
            elif pick == NONE:
                none_wrong += 1
            v_good = None
            if good and r["values"]:
                val_n += 1
                v_good = all(str(vals.get(f)) == v for f, v in r["values"].items())
                val_ok += v_good
            mark = "O" if good and v_good is not False else "X"
            lines.append(f"- {mark} [{d}] {r['q']}\n  - 정답: {r['block']} {r['values'] or ''}\n  - 모델: {pick} {vals or ''}")
    out_dir = Path("results-code")
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"choose-{gguf.stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pct = lambda a, b: f"{100 * a / b:.0f}% ({a}/{b})" if b else "-"   # noqa: E731
    print(f"## {gguf.name}")
    for d in n:
        print(f"- {d} 블록 정답: {pct(ok[d], n[d])}")
    print(f"- 값 정답 (블록이 맞은 것 중): {pct(val_ok, val_n)}")
    print(f"- 없는 일에 없음: {pct(none_said, none_n)} · 있는 블록인데 없음이라 함: {none_wrong}")
    print(f"- 문항마다: {out_dir / f'choose-{gguf.stem}.md'}")


REAL = Path("mytest/code-real.jsonl")


def score_real(args):
    """실제 학생 말투로 직접 쓴 시험 (mytest/code-real.jsonl, 50문항): 정답 블록이 여럿일 수 있고 값은 허용 목록.
    정답은 설명 id로 적어 두고 여기서 번호로 바꿈 (기기 저장소가 바뀌어 번호 순서가 달라져도 맞게)."""
    from export import post, server

    gguf = Path(args.gguf)
    rows = [json.loads(x) for x in REAL.read_text(encoding="utf-8").splitlines()]
    num = {d: {uid: k for k, uid in sheet(d, blocks_only=True)[1].items()} for d in DEVICES}
    n, ok, vn, vok, lines = Counter(), Counter(), 0, 0, [f"# {gguf.name} (실제 말투 시험)\n"]
    with server(gguf, 8402, ctx=8192) as url:
        for r in rows:
            d = r["device"]
            gold = [g if g == NONE else num[d].get(g, "?") for g in r["blocks"]]
            body = {"messages": [{"role": "system", "content": system(d)}, {"role": "user", "content": r["q"]}],
                    "temperature": 0.0, "max_tokens": 80, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"schema": schema(d)}}}
            out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
            try:
                j = json.loads(out)
            except json.JSONDecodeError:
                j = {}
            pick, vals = str(j.get("블록", "")), clean(j.get("값"))
            kind = "없음" if gold == [NONE] else "블록"
            n[kind] += 1
            good = pick in gold
            ok[kind] += good
            v_good = None
            if good and r["values"]:
                vn += 1
                v_good = all(str(vals.get(f)) in allowed for f, allowed in r["values"].items())
                vok += v_good
            mark = "O" if good and v_good is not False else "X"
            lines.append(f"- {mark} [{d}] {r['q']}\n  - 정답: {'/'.join(gold)} {r['values'] or ''}\n  - 모델: {pick} {vals or ''}")
    out_dir = Path("results-code")
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"real-{gguf.stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pct = lambda a, b: f"{100 * a / b:.0f}% ({a}/{b})" if b else "-"   # noqa: E731
    print(f"## {gguf.name} · 실제 말투 시험")
    print(f"- 블록 정답: {pct(ok['블록'], n['블록'])}")
    print(f"- 값 정답 (블록이 맞은 것 중): {pct(vok, vn)}")
    print(f"- 없는 일에 없음: {pct(ok['없음'], n['없음'])}")
    print(f"- 문항마다: {out_dir / f'real-{gguf.stem}.md'}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    sub.add_parser("build")
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--real", action="store_true", help="실제 말투 시험(mytest/code-real.jsonl)으로")
    args = p.parse_args()
    if args.cmd == "score" and args.real:
        return score_real(args)
    {"gen": gen, "build": build, "score": score}[args.cmd](args)


if __name__ == "__main__":
    main()
