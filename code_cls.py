"""코딩 도우미 분류기 방식 (감정봇처럼): 학생 말 한 줄 → 블록 하나와 그 블록에 넣을 값. 블록 목록은 보여 주지 않음.

고르기 방식(code_choose.py: 시스템 글에 블록 요약 약 5천 토큰)은 학습한 4B가 원본보다 나빠졌음
(실제 말투 50문항: 원본 4B 블록 89%·값 64%·없음 17%, 학습 4B 84%·27%·50%). 까닭: 학습 답의 값이 대부분 비어
값을 안 내게 배움, "없음" 연습이 적음, 긴 목록에서 비슷한 블록을 헷갈림. 이번에는:
- 시스템 글은 짧게 (기기 이름만). 모델 대답은 {"블록": 블록 이름(type) | "없음", "값": {칸 이름: 값}} JSON 하나
- 값은 선생이 질문마다 다시 붙임 (고르는 칸은 목록 값, 숫자·글 칸은 학생 말에 그대로 있는 것만)
- "없음" 질문을 많이 (없는 부품·동작, 파이브레인에 없는 동작, 잡담, 숙제, 화면 사용법)
- 블록 그림은 앱이 블록 이름과 값으로, 파이썬은 기기 IDE의 코드 생성기로 (code_blocks.js --render): 모델이 코드를 쓰지 않음

    python code_cls.py gen      # 선생(Qwen3-32B): 새 질문 + 예전 고르기 방식 질문(data/code-choose-log.jsonl) → 선생이 블록 목록을 보고 다시 골라 맞는 것만, 값도 이때 붙임
    python code_cls.py build    # → data/code-cls.jsonl(학습), data/code-cls-test.jsonl(선생 질문 10%)
    python code_cls.py score --gguf out/x.gguf          # 선생 질문 시험
    python code_cls.py score --gguf out/x.gguf --real   # 실제 말투 50문항 (mytest/code-real.jsonl) + 합격 판정
    python code_cls.py render --device 파이보 --block motion_set_motion_dropdown --values '{"name": "wave1"}'

합격 (미리 정함, 실제 말투 50문항, 원본 4B + 블록 목록 방식보다 나아야): 블록 89% 이상, 값 64% 이상, 없음 50% 이상
2차 (보충 데이터 dataset/code-cls-extra.jsonl 뒤, 미리 정함): 위 기준 + 처음 보는 20문항(mytest/code-real2.jsonl)에서
없음 7개 중 5개 이상, 블록 13개 중 11개 이상
   → 2차 결과: 50문항 합격(95%·80%·83%), 20문항 블록 9/13로 불합격 (파이보 몸 동작까지 없음으로: 보충이 기기 구분을 흐림)
3차 (기기별 짝 질문·값이 드러나는 말을 보충한 뒤, 미리 정함): 50문항 기준 유지 + 처음 보는 20문항(mytest/code-real3.jsonl)에서
블록 13개 중 11개 이상, 없음 7개 중 5개 이상. 0.8B·2B 둘 다 재고, 둘 다 되면 작은 쪽
   → 3차 결과 (2026-12-14): 0.8B로 확정 (out/themaker-code-cls-0.8b-Q4_K_M.gguf)
     0.8B: 50문항 블록 95%·값 93%·없음 83%, real3 블록 12/13·값 6/8·없음 6/7
     2B:   50문항 블록 95%·값 93%·없음 100%, real3 블록 12/13·값 5/8·없음 6/7 (0.8B보다 나은 점 없음)
   → 기기에는 넣지 않음 (사용자 결정): 블록 하나를 찾아 주는 일이라 화면 옆 "블록 찾기"가 맞는 자리이고,
     기기는 모델을 하나씩만 띄우며, 시험이 모두 직접 쓴 것이라 기기에 배포할 만큼 확인되지 않음.
   → 체험 페이지에만: HF web/themaker-code-0.8b.gguf (release/hf-code/upload.sh), 탭 "블록 찾기"
     (release/space-themaker/index.html + blocks.html: 블록 그림·파이썬은 IDE와 같은 Blockly로)
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from code_sheet import load, sheet

DEVICES = ("파이보", "파이브레인")
REPOS = {"파이보": os.environ.get("PIBO_REPO", "~/openpibo-os.pibo"),
         "파이브레인": os.environ.get("PIBRAIN_REPO", "~/openpibo-os.pibrain")}
LOG = Path("data/code-cls-log.jsonl")
OLD_LOG = Path("data/code-choose-log.jsonl")     # 고르기 방식 때 선생이 만든 질문 (블록은 B번호)
TRAIN = Path("data/code-cls.jsonl")
TEST = Path("data/code-cls-test.jsonl")
REAL = Path("mytest/code-real.jsonl")
EXTRA = Path("dataset/code-cls-extra.jsonl")   # 선생 데이터에 모자란 갈래를 직접 쓴 것 (기기에 없는 몸 동작은 없음, 말하기 블록, 소리 폴더 등)
EXTRA_TIMES = 3
NONE = "없음"
PER_BLOCK = 15          # 블록마다 새로 만들 질문 수
PER_VALUE = 3           # 고르는 값마다 질문 수
VALUE_CHUNK = 8
CAP = 150               # 블록 하나의 학습 질문 상한 (동작 블록이 값 82개라 너무 많아지지 않게)
PASS = {"블록": 89, "값": 64, "없음": 50}
NONE_SEEDS = ["", "이번엔 이 로봇에 없는 부품·센서(바퀴, 온도계, 프로펠러 등 목록에 없는 것)를 쓰려는 말 위주로.",
              "이번엔 인사·기분·잡담 위주로.", "이번엔 다른 과목 숙제나 지식 질문 위주로.",
              "이번엔 쇼핑·게임 설치·전화처럼 로봇 블록으로 못 하는 일 위주로.",
              "이번엔 코딩 화면 사용법(저장, 로그인, 와이파이, 업데이트) 질문 위주로.",
              "이번엔 블록으로 할 것처럼 들리지만 목록의 어떤 블록으로도 안 되는 일 위주로."]
NONE_SEEDS_DEVICE = {"파이브레인": ["이번엔 파이브레인에는 없는 몸 동작(걷기, 팔·손 흔들기, 춤, 고개 끄덕이기, 모터 각도) 부탁 위주로.",
                                "이번엔 파이브레인에는 없는 몸 동작을 짧은 반말로 부탁하는 말 위주로."]}


def system(device: str) -> str:
    return (f"너는 {device} 블록 코딩 도우미야. 학생 말에 맞는 블록 하나와 그 블록 칸에 넣을 값을 JSON으로만 답해. "
            f"맞는 블록이 없거나 코딩과 상관없는 말이면 블록은 \"{NONE}\".")


def blocks(device: str) -> dict[str, dict]:
    return {u["type"]: u for u in load(device) if u["kind"] == "block"}


def dropdowns(u: dict) -> dict[str, list[tuple[str, str]]]:
    """고르는 칸 → [(보이는 이름, 코드 값)] (빈 안내 값 뺌)."""
    return {f["name"]: [(lab, val) for lab, val in f.get("options", []) if val not in ("", None)]
            for f in u.get("fields", []) if f.get("type") == "field_dropdown" and f.get("options")}


def inputs(u: dict) -> dict[str, str]:
    """숫자·글 칸 → 종류 (Number, String …). 그림·배열·변수 칸은 학생 말에서 꺼낼 수 없어 뺌."""
    return {f["name"]: f.get("check") or "" for f in u.get("fields", [])
            if f.get("type") == "input_value" and f.get("check") in ("Number", "String")}


def answer(block: str, values: dict) -> str:
    return json.dumps({"블록": block, "값": dict(sorted(values.items()))}, ensure_ascii=False)


def schema(device: str) -> dict:
    return {"type": "object", "properties": {"블록": {"type": "string", "enum": sorted(blocks(device)) + [NONE]},
                                             "값": {"type": "object"}}, "required": ["블록", "값"]}


def clean_values(device: str, block: str, vals, q: str) -> dict:
    """모델이나 선생이 낸 값에서 쓸 수 있는 것만: 고르는 칸은 목록 값(뜻 "(앞으로)"은 뗌), 숫자·글 칸은 학생 말에 있는 것."""
    u = blocks(device).get(block)
    if not u or not isinstance(vals, dict):
        return {}
    dd, ins, out = dropdowns(u), inputs(u), {}
    squeezed = re.sub(r"\s", "", q)
    for f, v in vals.items():
        v = str(v).strip()
        if f in dd:
            v = v.split("(")[0].strip() if v.split("(")[0].strip() in {lab for lab, _ in dd[f]} else v
            if v in {lab for lab, _ in dd[f]}:
                out[f] = v
        elif f in ins and v and v not in ("없음", "모름", "None"):
            if ins[f] == "Number" and re.fullmatch(r"-?\d+(\.\d+)?", v) and v in q:
                out[f] = v
            elif ins[f] == "String" and re.sub(r"\s", "", v) in squeezed:
                out[f] = v
    return out


# ---- 블록 그림·파이썬 (앱이 할 일)
def render(device: str, items: list[tuple[str, dict]]) -> list[dict]:
    """[(블록 이름, 값)] → [{"code", "imports"}]: 기기 IDE의 코드 생성기를 그대로 돌림 (node, 기기 저장소 필요)."""
    static = Path(REPOS[device]).expanduser() / "ide" / "static"
    reqs = []
    for block, vals in items:
        u = blocks(device).get(block, {})
        dd, ins = dropdowns(u), inputs(u)
        fields = {}
        for f, v in vals.items():
            if f in dd:
                lab = v if v in dict(dd[f]) else str(v).split("(")[0].strip()   # "wave1(물결·춤)" → "wave1"
                fields[f] = dict(dd[f]).get(lab, lab)
        reqs.append({"type": block, "fields": fields, "inputs": {f: v for f, v in vals.items() if f in ins}})
    if not reqs:
        return []
    out = subprocess.run(["node", str(Path(__file__).resolve().parent / "code_blocks.js"), str(static), "--render"],
                         input=json.dumps(reqs, ensure_ascii=False), capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def python_of(device: str, block: str, vals: dict) -> str:
    if block == NONE:
        return ""
    r = render(device, [(block, vals)])[0]
    if not r.get("code"):
        return ""
    return "\n".join(r["imports"] + ["", r["code"].rstrip()]) if r["imports"] else r["code"].rstrip()


# ---- 선생에게 묻는 글
def line_of(device: str, block: str) -> str:
    """블록 요약 한 줄 (code_sheet: 모양 | 하는 일 | 고르는 값, 동작은 뜻까지) + 숫자·글 칸."""
    text, ids = sheet(device, blocks_only=True)
    by_type = {uid.split(":")[-1]: ln.split(" | ", 1)[1] for ln, uid in zip(text.splitlines(), ids.values())}
    ins = inputs(blocks(device)[block])
    return by_type[block] + (" | 넣는 칸: " + ", ".join(f"{f}({'숫자' if c == 'Number' else '글'})" for f, c in ins.items())
                             if ins else "")


GEN = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}로 블록 코딩을 하다가 도우미에게 묻는 말을 쓰는 사람이야.
아래 [이 블록] 하나로 해결되는 학생 말을 {n}개 써.
- 블록 화면 글자를 베끼지 말고 하고 싶은 일로 말해 (예: "눈 빨갛게 하고 싶어", "로봇이 손 흔들게 하려면?")
- 짧은 말(15자 안팎)과 상황을 설명하는 말을 반반, 존댓말·반말·맞춤법 실수를 섞어. 같은 뜻을 되풀이하지 말 것
- [같은 갈래의 다른 블록]으로 해결되는 말은 쓰지 말 것
- 고르는 칸이 있으면 말마다 원하는 값이 드러나게 쓰고, 넣는 칸(숫자·글)은 절반쯤의 말에 구체적인 숫자나 글을 넣어
[이 블록] {line}
[같은 갈래의 다른 블록]
{others}
JSON 하나로만 답해: {{"질문": ["학생 말", ...]}}"""

GEN_VALUE = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}로 블록 코딩을 하다가 도우미에게 묻는 말을 쓰는 사람이야.
아래 블록의 칸 "{field}"에서 고르는 값마다, 그 값을 원한다는 게 드러나는 학생 말을 {n}개씩 써.
값 이름을 그대로 쓰지 말고 원하는 결과로 말해 (괄호 안 뜻을 참고). 말투는 짧게·길게, 존댓말·반말을 섞어. 뜻을 모르겠는 값은 빼.
[블록] {line}
[값] {values}
JSON 하나로만 답해: {{"질문": ["학생 말", ...]}}"""

NONE_GEN = """너는 초등학교 고학년~중학생이 교육용 로봇 {device}의 블록 코딩 도우미에게 하는 말을 쓰는 사람이야.
아래 [블록 목록]의 어떤 블록으로도 할 수 없는 일을 묻는 말과, 코딩과 상관없는 말을 30개 써. 존댓말·반말 섞기. {seed}
[블록 목록]
{sheet}
JSON 하나로만 답해: {{"질문": ["학생 말", ...]}}"""

CHECK = """[학생 말]에 맞는 블록을 [블록 목록]에서 하나 골라 번호를 적고, 값도 적어.
- 고르는 칸이 있으면 학생이 원하는 값을 목록에 적힌 이름 그대로 (괄호 안 뜻은 빼고). 학생 말로 알 수 없으면 적지 않음
- 숫자·글을 넣는 칸({inputs})은 학생 말에 그대로 나온 숫자나 글만
- 맞는 블록이 없거나 코딩과 상관없는 말이면 "{none}"
JSON 하나로만: {{"블록": "B번호 또는 {none}", "값": {{"칸 이름": "값"}}}}
[블록 목록]
{sheet}
[학생 말] {q}"""


def input_names(device: str) -> str:
    names = sorted({f for u in blocks(device).values() for f in inputs(u)})
    return ", ".join(names) or "없음"


def read_log(path: Path) -> dict:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def old_questions() -> list[tuple[str, str, str]]:
    """고르기 방식 때 만든 질문 (기기, 블록 이름 또는 없음, 말). 블록은 B번호라 같은 설명 파일로 이름으로 바꿈."""
    out = []
    num = {d: sheet(d, blocks_only=True)[1] for d in DEVICES}
    for r in read_log(OLD_LOG).values():
        if r["key"].split("|")[0] not in ("gen", "val", "none"):
            continue
        d = r["device"]
        b = NONE if r["block"] == NONE else num[d].get(r["block"], "").split(":")[-1]
        if b:
            out += [(d, b, it["q"]) for it in r["items"]]
    return out


def gen(args):
    from teacher import ask, first_json, load_teacher

    done = read_log(LOG)
    jobs = []                                   # (key, prompt, meta)
    for d in DEVICES:
        bs = blocks(d)
        by_cat = defaultdict(list)
        for t, u in bs.items():
            by_cat[u.get("category")].append(t)
        for t, u in bs.items():
            others = "\n".join(line_of(d, k) for k in by_cat[u.get("category")] if k != t) or "(없음)"
            jobs.append((f"gen|{d}|{t}", GEN.format(device=d, n=PER_BLOCK, line=line_of(d, t), others=others),
                         {"device": d, "block": t}))
            for field, opts in dropdowns(u).items():
                labels = [lab for lab, _ in opts]
                for i in range(0, len(labels), VALUE_CHUNK):
                    chunk = labels[i:i + VALUE_CHUNK]
                    jobs.append((f"val|{d}|{t}|{field}|{i}", GEN_VALUE.format(
                        device=d, field=field, n=PER_VALUE, line=line_of(d, t), values=", ".join(chunk)),
                        {"device": d, "block": t}))
        text = sheet(d, blocks_only=True)[0]
        for i, seed in enumerate(NONE_SEEDS + NONE_SEEDS_DEVICE.get(d, [])):
            jobs.append((f"none|{d}|{i}", NONE_GEN.format(device=d, sheet=text, seed=seed), {"device": d, "block": NONE}))
    todo = [j for j in jobs if j[0] not in done]
    print(f"질문 만들기: {len(jobs)}묶음 중 {len(todo)}개 남음", flush=True)
    llm = load_teacher(memory=0.85) if todo else None
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 64):
            part = todo[i:i + 64]
            outs = ask(llm, [p for _, p, _ in part], 2048, think=False)
            for (key, _, meta), out in zip(part, outs):
                qs = (first_json(out) or {}).get("질문", [])
                items = [str(x if isinstance(x, str) else x.get("q", "")).strip() for x in qs]
                rec = {"key": key, **meta, "items": [q for q in items if q]}
                done[key] = rec
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {min(i + 64, len(todo))}/{len(todo)}", flush=True)
    # 검사 + 값 붙이기: 선생이 블록 목록만 보고 다시 골라 (값까지) — 예전 질문도 동작 뜻이 붙은 새 목록으로 다시
    qs = [(rec["device"], rec["block"], q) for rec in done.values() if rec["key"].split("|")[0] in ("gen", "val", "none")
          for q in rec["items"]] + old_questions()
    keys = {}
    for d, b, q in qs:
        keys.setdefault(f"chk|{d}|{q}", (d, q))
    todo = [(k, d, q) for k, (d, q) in keys.items() if k not in done]
    print(f"검사·값: {len(keys)}개 중 {len(todo)}개 남음", flush=True)
    if todo and llm is None:
        llm = load_teacher(memory=0.85)
    sheets = {d: sheet(d, blocks_only=True)[0] for d in DEVICES}
    ins = {d: input_names(d) for d in DEVICES}
    with LOG.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), 128):
            part = todo[i:i + 128]
            outs = ask(llm, [CHECK.format(none=NONE, inputs=ins[d], sheet=sheets[d], q=q) for _, d, q in part],
                       200, think=False)
            for (key, d, q), out in zip(part, outs):
                j = first_json(out) or {}
                r = {"key": key, "pick": str(j.get("블록", "")).strip(), "값": j.get("값") or {}}
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"  {min(i + 128, len(todo))}/{len(todo)}", flush=True)
    print("끝: python code_cls.py build", flush=True)


def build(args):
    recs = read_log(LOG)
    num = {d: sheet(d, blocks_only=True)[1] for d in DEVICES}
    qs = [(rec["device"], rec["block"], q, rec["key"].split("|")[0]) for rec in recs.values()
          if rec["key"].split("|")[0] in ("gen", "val", "none") for q in rec["items"]]
    qs += [(d, b, q, "old") for d, b, q in old_questions()]
    real = {re.sub(r"[\s.,!?~]", "", json.loads(x)["q"]) for x in REAL.read_text(encoding="utf-8").splitlines()}
    rows, why, seen = [], Counter(), set()
    for d, block, raw, kind in qs:
        q = re.sub(r"\s+", " ", raw).strip()[:120]
        norm = (d, re.sub(r"[\s.,!?~]", "", q))
        if norm in seen:
            why["같은 질문"] += 1
            continue
        if norm[1] in real:
            why["실제 말투 시험과 같은 말"] += 1
            continue
        chk = recs.get(f"chk|{d}|{raw}")
        if not chk:
            why["검사 안 됨"] += 1
            continue
        pick = chk["pick"] if chk["pick"] == NONE else num[d].get(chk["pick"], "?").split(":")[-1]
        if pick != block:
            why["선생이 다른 블록을 고름"] += 1
            continue
        vals = clean_values(d, block, chk.get("값"), q) if block != NONE else {}
        if kind == "val" and not any(f in dropdowns(blocks(d)[block]) for f in vals):
            why["값 질문인데 값을 못 고름"] += 1
            continue
        seen.add(norm)
        rows.append({"device": d, "q": q, "block": block, "values": vals})
    rng = random.Random(0)
    rng.shuffle(rows)
    by_block = defaultdict(list)
    for r in rows:
        by_block[(r["device"], r["block"])].append(r)
    train, test = [], []
    for key, group in by_block.items():
        k = max(1, round(len(group) * 0.1)) if len(group) >= 5 else 0
        test += group[:k]
        cap = CAP * 4 if key[1] == NONE else CAP
        if len(group) - k > cap:
            why["블록 상한으로 뺌"] += len(group) - k - cap
        train += group[k:k + cap]
    if EXTRA.exists():
        extra = [json.loads(x) for x in EXTRA.read_text(encoding="utf-8").splitlines() if x.strip()]
        train += [{**r, "values": dict(r.get("values") or {})} for r in extra] * EXTRA_TIMES
        print(f"직접 쓴 질문 {len(extra)}개 × {EXTRA_TIMES} ({EXTRA})", flush=True)
    rng.shuffle(train)
    TEST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in test), encoding="utf-8")
    TRAIN.write_text("".join(json.dumps({"kind": "code-cls", "messages": [
        {"role": "system", "content": system(r["device"])}, {"role": "user", "content": r["q"]},
        {"role": "assistant", "content": answer(r["block"], r["values"])}]}, ensure_ascii=False) + "\n"
        for r in train), encoding="utf-8")
    c = Counter((r["device"], r["block"] == NONE) for r in train)
    with_vals = sum(bool(r["values"]) for r in train)
    print(f"{TRAIN}: {len(train)}개 (값 있는 것 {with_vals}), {TEST}: {len(test)}개 · " +
          ", ".join(f"{d}{' 없음' if n else ''} {v}" for (d, n), v in sorted(c.items())), flush=True)
    print("뺀 것: " + ", ".join(f"{k} {v}" for k, v in why.most_common()), flush=True)
    missing = [f"{d}:{t}" for d in DEVICES for t in blocks(d) if not by_block.get((d, t))]
    print(f"질문이 하나도 안 남은 블록 {len(missing)}개: {' '.join(missing[:20])}", flush=True)


def ask_model(url: str, device: str, q: str) -> tuple[str, dict]:
    from export import post

    body = {"messages": [{"role": "system", "content": system(device)}, {"role": "user", "content": q}],
            "temperature": 0.0, "max_tokens": 80, "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"schema": schema(device)}}}
    out = post(f"{url}/v1/chat/completions", body)["choices"][0]["message"].get("content") or ""
    try:
        j = json.loads(out)
    except json.JSONDecodeError:
        j = {}
    pick = str(j.get("블록", ""))
    return pick, clean_values(device, pick, j.get("값"), q)


def score(args):
    from export import server

    gguf = Path(args.gguf)
    if args.real:
        real = Path(args.file) if args.file else REAL
        rows = [{**r, "blocks": [b.split(":")[-1] for b in r["blocks"]]} for r in
                map(json.loads, real.read_text(encoding="utf-8").splitlines())]
    else:
        rows = [{**r, "blocks": [r["block"]], "values": {f: [v] for f, v in r["values"].items()
                                                         if f in dropdowns(blocks(r["device"]).get(r["block"], {}))}}
                for r in map(json.loads, TEST.read_text(encoding="utf-8").splitlines())]
    import shutil
    has_node = bool(shutil.which("node")) and all((Path(p).expanduser() / "ide" / "static" / "customblock.js").exists()
                                                  for p in REPOS.values())
    n, ok, vn, vok = Counter(), Counter(), 0, 0
    lines = [f"# {gguf.name} ({'실제 말투 시험' if args.real else '선생 질문 시험'})\n"]
    with server(gguf, 8403) as url:
        for r in rows:
            d = r["device"]
            pick, vals = ask_model(url, d, r["q"])
            kind = "없음" if r["blocks"] == [NONE] else "블록"
            n[kind] += 1
            good = pick in r["blocks"]
            ok[kind] += good
            v_good = None
            if good and r["values"]:          # 고르는 칸 값만 채점 (숫자·글은 학생 말 그대로라 따로 안 셈)
                vn += 1
                v_good = all(vals.get(f) in allowed for f, allowed in r["values"].items())
                vok += v_good
            mark = "O" if good and v_good is not False else "X"
            lines.append(f"- {mark} [{d}] {r['q']}\n  - 정답: {'/'.join(r['blocks'])} {r['values'] or ''}\n"
                         f"  - 모델: {pick} {vals or ''}")
            if has_node and pick and pick != NONE:
                code = python_of(d, pick, vals)
                if code:
                    lines.append("  ```python\n" + "\n".join("  " + x for x in code.splitlines()) + "\n  ```")
    out_dir = Path("results-code")
    out_dir.mkdir(exist_ok=True)
    tag = ("real-" + (Path(args.file).stem + "-" if args.file else "")) if args.real else ""
    md = out_dir / f"cls-{tag}{gguf.stem}.md"
    pct = (lambda a, b: 100 * a / b if b else 0.0)
    res = {"블록": pct(ok["블록"], n["블록"]), "값": pct(vok, vn), "없음": pct(ok["없음"], n["없음"])}
    head = [f"- 블록 정답: {res['블록']:.0f}% ({ok['블록']}/{n['블록']})",
            f"- 값 정답 (블록이 맞은 것 중): {res['값']:.0f}% ({vok}/{vn})",
            f"- 없는 일에 없음: {res['없음']:.0f}% ({ok['없음']}/{n['없음']})"]
    if args.real:
        passed = all(res[k] >= v for k, v in PASS.items())
        head.append(f"- 판정: {'합격' if passed else '불합격'} (기준 블록 {PASS['블록']}%·값 {PASS['값']}%·없음 {PASS['없음']}% 이상)")
    md.write_text(lines[0] + "\n".join(head) + "\n\n" + "\n".join(lines[1:]) + "\n", encoding="utf-8")
    print(f"## {gguf.name} · {'실제 말투 시험' if args.real else '선생 질문 시험'}")
    print("\n".join(head))
    print(f"- 문항마다 (파이썬 포함): {md}")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    sub.add_parser("build")
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--real", action="store_true", help="실제 말투 시험(mytest/code-real.jsonl)과 합격 판정")
    s.add_argument("--file", help="--real과 함께: 다른 실제 말투 시험 파일 (예: mytest/code-real2.jsonl)")
    r = sub.add_parser("render")
    r.add_argument("--device", choices=DEVICES, default="파이보")
    r.add_argument("--block", required=True)
    r.add_argument("--values", default="{}")
    args = p.parse_args()
    if args.cmd == "render":
        print(python_of(args.device, args.block, json.loads(args.values)))
        return
    {"gen": gen, "build": build, "score": score}[args.cmd](args)


if __name__ == "__main__":
    main()
