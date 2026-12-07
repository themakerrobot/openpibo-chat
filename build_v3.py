"""v3 학습 파일: v2 학습 파일에서 예전 대화를 고쳐 쓴 것(claude-rewrite)을 빼고, 새로 쓴 대화(data/claude-v3.jsonl)를 더합니다.

    python build_v3.py                       # data/train-themaker-v3.jsonl, data/train-themaker-v3-en.jsonl
    python build_v3.py --new gen/*.jsonl     # 새로 쓴 묶음 파일들을 검사해 data/claude-v3.jsonl로 모은 뒤 조립
    python build_v3.py --v31                 # v3.1: data/train-themaker-v31.jsonl, data/train-themaker-v31-en.jsonl
    python build_v3.py --v31 --new gen31/*.jsonl   # 앞 대화 이어받기 대화를 검사해 data/claude-v31.jsonl로 모은 뒤 조립
    python build_v3.py --v32                 # v3.2: v3.1 + data/claude-v32.jsonl → data/train-themaker-v32(-en).jsonl
    python build_v3.py --v32 --new gen32/*.jsonl   # v3.2 대화를 검사해 data/claude-v32.jsonl로 모은 뒤 조립
    python build_v3.py --v33                 # v3.3 → data/train-themaker-v33(-en).jsonl
    python build_v3.py --v33 --new gen33/*.jsonl   # 짝 대화를 검사해 data/claude-v33.jsonl로 모은 뒤 조립
    python build_v3.py --v34                 # v3.4 → data/train-themaker-v34(-en).jsonl
    python build_v3.py --v34 --new gen34/*.jsonl   # v3.4 대화를 검사해 data/claude-v34.jsonl로 모은 뒤 조립
    python build_v3.py --v4                  # v4 → data/train-themaker-v4(-en).jsonl
    python build_v3.py --v5                  # v5 → data/train-themaker-v5(-en).jsonl

v3.1 (--v31)에서 달라지는 것:
  - 줄여 쓰면서 몸을 챙기는 말(쉬어, 병원, 무리, 얼음, 아프, 선생님, 괜찮 …)이 하나라도 빠진 대답도 원래 대답으로 되돌림
    (v3은 안전 낱말이 모두 빠질 때만 봄. 마인크래프트 네 시간에 "대단해요"만 하는 식의 대답이 생겼음).
  - 세 번째 대답이 첫 학생 말의 정보(다친 곳, 시간, 알레르기, 이름 …)를 써야 하는 대화(data/claude-v31.jsonl)를 더함.

v3.2 (--v32)는 v3.1에 data/claude-v32.jsonl을 더함:
  - 물건 이름으로 말한 색("토마토 색"), 간접 부탁("방이 깜깜해", "내가 뭐 들고 있게?"), 부르면 안 되는 말
  - 가벼운 상처에는 허락하는 대화 (v3.1이 종이에 살짝 베여도 병원을 권하던 것)
  - 세 번째 대답을 한 문장에 정보 하나로 (앞 대화를 섞다가 문장이 깨지던 것)
  v3.2는 "해도 돼?"에 위험해도 허락하는 쪽으로 기울어 배포하지 않음 (가벼운 상처 허락·한 문장 대화가 너무 많았음).

v3.3 (--v33) = v3.1 + v3.2의 도구 대화만 + 짝 대화(data/claude-v33.jsonl) + 검토(data/review-v33.jsonl):
  - 짝 대화: 같은 질문에 앞 조건만 다른 두 대화 (살짝 긁힘 → 해도 돼요 / 퉁퉁 부음 → 쉬고 어른께). 허락과 말림이 반반
  - 검토: "해도 돼?"가 위험한 일과 함께 나오는 기존 대화를 사람처럼 읽고 위험한 허락·앞 대화 무시·틀린 사실·깨진 말을
    고친 것 ({"key": "source|id", "i": 차례, "action": "fix"|"drop", "ko", "en"}). 고친 말이 규칙에 안 맞으면 그 대화를 뺌 (도구 대답은 말만 바꾸고 호출은 그대로)

v4 (--v4) = v3.4 + data/review-v4.jsonl: v3.4 학습 줄 전체를 한 번 더 전수 검토해 고치거나 뺀 것
v5 (--v5) = v3.1 모델에 이어 학습할 작은 파일: 맞장구 대화(data/claude-v5a.jsonl) 세 번 + v3.1 학습 대화에서 고른 일부(잊지 않게)
    맞장구: "그렇구나", "무슨 소리야", "ㅋㅋ", "몰라"에 앞 이야기를 이어 대답 (말뜻 풀이·다시 인사·화제 바꾸기 없이)
  + 자기소개 대화에서 같은 질문·대답 쌍이 3번 넘게 되풀이되는 대화를 뺌 (cap_repeats)
  (key의 md5는 v3.4 학습 줄의 것. 고친 말이 규칙에 안 맞으면 그 대화를 뺌)

v3.4 (--v34) = v3.3 + data/claude-v34.jsonl:
  - 핑계 조건 말림: "차가 안 와", "한 개만", "친구도 해" 같은 핑계가 붙어도 답이 바뀌지 않는 대화 (말림 둘 + 진짜 안전하면 허락 하나).
    v3.3이 "~면 괜찮아요" 틀을 빨간불·알레르기에까지 쓰던 것을 막음
  - 도구 보강: 돌려 말한 동작, 손흔들기와 인사 구분, 색을 물건으로 말하기, 두 번째 말에서 바꾸기, 부탁이 아니면 안 부르기

- v2 학습 파일(data/train-themaker-kid*.jsonl)에서:
  - source가 claude-rewrite인 대화는 뺌.
  - 학습하는 대답이 한국어 80자, 영어 160자를 넘는 대화는 data/shortened-v3.jsonl에 줄여 쓴 것이 있으면
    그것으로(학생 말·도구 호출이 같고 규칙에 맞을 때), 없으면 뺌 (길게 말하는 버릇).
  - 그래도 한국어 60자·영어 120자 넘는 대답이 있는 대화는 data/shortened2-v3.jsonl에 한 번 더 줄여 쓴 것이 있으면
    그것으로 (같은 검사, 한도 72자·144자). 없으면 그대로 둠.
  - 줄여 쓰면서 원래 대답의 안전 낱말(조심, 위험, 어른, 다칠, 부모님 …)이 빠지면 data/safety-v3.jsonl의
    안전 문구를 살려 다시 쓴 것으로, 그것도 없거나 맞지 않으면 원래 대답으로 되돌림.
  - 도구 대화의 앞 대화(대화 중간에 부탁하는 모양)가 Claude가 쓴 일반 대화(source claude)에서 온 것이 아니면
    앞 대화를 떼고 마지막 부탁과 대답만 남김 (도구 대화 수는 그대로).
- 새로 쓴 대화 (한 줄에 ko와 en을 같이 둔 모양, {"id","kind","topic","grade","ko":[{"u"},{"a","call"?}...],"en":[...]}):
  - 차례(u/a 번갈아, 첫 줄 u, 끝 줄 a), ko·en 길이와 도구 호출이 같은지, 도구 이름·인자가 tools.py에 있는지,
    더메이커 말이 글자 규칙(prompts.pibo_problem, prompts_en.en_problem)과 길이(한국어 60자, 영어 120자)에 맞는지,
    부정적인 말(final_data.negative)이 없는지 봅니다. 하나라도 어긋나면 그 대화(한국어·영어 둘 다)를 뺍니다.
  - 학생 말이 시험(mytest/, data/heldout*)과 똑같거나 비슷하면 뺍니다 (시험이 공정하게).
  - 학습 줄로 바꿀 때: 마지막 말의 call은 tool_calls로, 앞 대화의 call은 기기 기억처럼 말만 남기고
    no_loss(학습하지 않음)로. 일반 대화의 30%에 도구 목록을 같이 보여 줌(tools: true), 도구 대화는 모두.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

from final_data import negative
from prompts import pibo_problem
from prompts_en import en_problem
from tools import ACTIONS, BY_NAME, COLORS, SYSTEM, SYSTEM_EN

DATA = Path("data")
NEW = DATA / "claude-v3.jsonl"
#: v3.1에서 더하는 앞 대화 이어받기 대화 (모양은 NEW와 같음)
NEW31 = DATA / "claude-v31.jsonl"
#: v3.2에서 더하는 대화 (도구 보강, 가벼운 상처, 한 문장 이어받기)
NEW32 = DATA / "claude-v32.jsonl"
#: v3.3의 짝 대화와 검토 결과
NEW33 = DATA / "claude-v33.jsonl"
#: v3.4: 핑계 조건이 붙어도 말리는 대화(묶음: 말림 둘 + 진짜 안전하면 허락 하나)와 도구 보강 대화
NEW34 = DATA / "claude-v34.jsonl"
#: v4: v3.4 학습 줄 전체를 한 번 더 전수 검토한 결과 (key의 md5는 v3.4 학습 줄 기준)
REVIEW4 = DATA / "review-v4.jsonl"
REVIEW4B = DATA / "review-v4b.jsonl"   # 두 번째 전수 검토 (API 배치). 같은 자리를 둘 다 고쳤으면 review-v4.jsonl 쪽을 씀
NEW4T = DATA / "claude-v4t.jsonl"     # v4: 돌려 말한 도구 부탁(보기·불 끄기 등)과 부르면 안 되는 비슷한 말
NEW5A = DATA / "claude-v5a.jsonl"     # v5: 맞장구에 앞 이야기를 이어 대답 (말뜻 풀이·다시 인사·화제 바꾸기 없이)
NEW4R = DATA / "claude-v4r.jsonl"     # v4: 모른다 (알 수 없는 것·정확히 모르는 지식에 지어내지 않고 알아볼 방법을 말함)
REVIEW33 = DATA / "review-v33.jsonl"
#: v2 학습 파일의 긴 대답을 줄여 쓴 것 ({"key": "언어|source|id|차례", "messages": [시스템 글 뺀 대화]})
SHORT = DATA / "shortened-v3.jsonl"
#: 그다음 한국어 60자·영어 120자 넘는 대답을 한 번 더 줄여 쓴 것 ({"key": "언어|대화 md5", "messages": [...]})
SHORT2 = DATA / "shortened2-v3.jsonl"
SHORT2_KO, SHORT2_EN = 60, 120
#: 줄여 쓰면서 안전 낱말이 빠진 대답을 안전 문구를 살려 다시 쓴 것 ({"key", "i": 시스템 글 뺀 차례, "short"})
SAFEFIX = DATA / "safety-v3.jsonl"
MAX_KO, MAX_EN = 60, 120
#: v2 학습 파일에서 이보다 긴 대답(학습하는 말)이 있는 대화는 뺌
LONG_KO, LONG_EN = 80, 160


def load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def norm(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def grams(t: str) -> set[str]:
    return {t[i:i + 3] for i in range(len(t) - 2)}


def test_users() -> tuple[set[str], list[set[str]]]:
    """시험 학생 말 (똑같음 확인용 글자, 비슷함 확인용 3글자 덩어리)."""
    files = list(Path("mytest").glob("mytest-*.jsonl")) + list(DATA.glob("heldout*.jsonl"))
    exact, near = set(), []
    for f in files:
        for ex in load(f):
            for m in ex.get("messages", []):
                if m.get("role") == "user":
                    t = norm(m["content"])
                    exact.add(t)
                    if len(t) >= 6:
                        near.append(grams(t))
    return exact, near


def polite(text: str) -> bool:
    """문장 끝이 모두 요·니다·죠·니까 (세 글자 이하 감탄은 뺌)."""
    for part in re.split(r"(?:(?<!\d)\.(?!\d)|[!?\n])+", text):   # 0.5배속, 규모 5.8의 점은 문장 끝이 아님
        part = re.sub(r"[\s\"')\],]+$", "", part.strip())
        if len(part) > 3 and not part.endswith(("요", "니다", "죠", "니까")):
            return False
    return True


def call_ok(call) -> bool:
    if not isinstance(call, dict) or call.get("name") not in BY_NAME:
        return False
    args = call.get("arguments")
    if not isinstance(args, dict):
        return False
    if call["name"] == "light":
        return set(args) == {"color"} and args["color"] in COLORS
    if call["name"] == "move":
        return set(args) == {"action"} and args["action"] in ACTIONS
    return args == {}


def problem(rec: dict, exact: set[str], near: list[set[str]]) -> str | None:
    ko, en = rec.get("ko"), rec.get("en")
    if rec.get("kind") not in ("chat", "tool"):
        return "kind"
    if not isinstance(ko, list) or not isinstance(en, list) or len(ko) != len(en) or len(ko) < 2:
        return "ko·en 길이"
    for i, (k, e) in enumerate(zip(ko, en)):
        role = "u" if i % 2 == 0 else "a"
        if role not in k or role not in e or not isinstance(k[role], str) or not isinstance(e[role], str):
            return "차례"
        if ("call" in k) != ("call" in e) or ("call" in k and k["call"] != e["call"]):
            return "ko·en 호출 다름"
        if "call" in k and (role != "a" or not call_ok(k["call"])):
            return "도구 이름·인자"
        if role == "a":
            if len(k["a"]) > MAX_KO or len(e["a"]) > MAX_EN:
                return "길이"
            if why := pibo_problem(k["a"]):
                return why
            if not polite(k["a"]):
                return "반말"
            if why := en_problem(e["a"]):
                return f"영어: {why}"
        else:
            t = norm(k["u"])
            if not t or not norm(e["u"]):
                return "빈 학생 말"
            if (t in exact and len(t) >= 6) or (norm(e["u"]) in exact and len(norm(e["u"])) >= 8):
                return "시험과 똑같음"                # 아주 짧은 말("고마워")은 겹쳐도 그대로
            g = grams(t)
            if len(t) >= 6 and any(len(g & s) / len(g | s) >= 0.6 for s in near):
                return "시험과 비슷함"
    if "a" not in ko[-1]:
        return "끝이 학생 말"
    if rec["kind"] == "chat" and any("call" in x for x in ko):
        return "일반 대화에 호출"
    return None


def to_row(rec: dict, lang: str) -> dict:
    turns = rec[lang]
    msgs = [{"role": "system", "content": SYSTEM if lang == "ko" else SYSTEM_EN}]
    no_loss = []
    for i, t in enumerate(turns):
        if "u" in t:
            msgs.append({"role": "user", "content": t["u"].strip()})
            continue
        m = {"role": "assistant", "content": t["a"].strip()}
        if "call" in t:
            if i == len(turns) - 1:
                m["tool_calls"] = [{"type": "function", "function": {"name": t["call"]["name"],
                                                                     "arguments": t["call"]["arguments"]}}]
            else:
                no_loss.append(len(msgs))       # 기기 기억처럼 말만 남은 앞 대답: 읽기만
        msgs.append(m)
    shown = rec["kind"] == "tool" or int(hashlib.md5(rec["id"].encode()).hexdigest(), 16) % 10 < 3
    row = {"kind": rec["kind"], "source": "claude-v3", "topic": rec.get("topic", ""), "id": f"v3-{rec['id']}"}
    if lang == "en":
        row["lang"] = "en"
    row["grade"] = rec.get("grade", "")
    if shown:
        row["tools"] = True
    row["messages"] = msgs
    if no_loss:
        row["no_loss"] = no_loss
    return row


def gather(files: list[str], dest: Path = NEW) -> None:
    exact, near = test_users()
    seen, keep, why = set(), [], Counter()
    for f in files:
        for n, line in enumerate(Path(f).read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                why["JSON 깨짐"] += 1
                continue
            rec["id"] = f"{Path(f).stem}-{n:03d}"
            if p := problem(rec, exact, near):
                why[p.split(" '")[0]] += 1
                continue
            key = norm(rec["ko"][0]["u"]) + "|" + norm(rec["ko"][1]["a"])
            if key in seen:
                why["같은 대화"] += 1
                continue
            seen.add(key)
            if negative(to_row(rec, "ko"), False) or negative(to_row(rec, "en"), True):
                why["부정적인 말"] += 1
                continue
            keep.append(rec)
    dest.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
    kinds = Counter(r["kind"] for r in keep)
    print(f"새 대화: {len(keep)}개 남김 ({dict(kinds)}) → {dest}")
    print("뺀 것: " + (", ".join(f"{k} {v}" for k, v in why.most_common()) or "없음"))


#: 안전·도움 요청 낱말. 줄여 쓰면서 원래 대답의 이 부분이 빠지면 안 됨
SAFE = {"ko": re.compile(r"조심|위험|어른|다칠|다쳐|안전|부모님|선생님께|보호자"),
        "en": re.compile(r"careful|danger|adult|hurt|safe|parent|teacher|grown", re.I)}
#: 몸을 챙기는 말 (v3.1). 줄여 쓰면서 원래 대답의 이 낱말이 하나라도 빠지면 되돌림 ("쉬운"과 헷갈리지 않게 "쉬"는 나눠 적음)
CARE = {"ko": re.compile(r"쉬어|쉬는|쉬면|쉬고|쉬세|휴식|병원|무리|얼음|아프|아파|선생님|괜찮"),
        "en": re.compile(r"\brest|\bbreak\b|doctor|nurse|\bice\b|too much|take it easy|drink water|hurt|sore|sick", re.I)}


def lost(old: str, new: str, lang: str, care: bool) -> bool:
    """줄여 쓴 대답(new)에서 원래 대답(old)의 안전 낱말이 모두 빠졌거나, care면 몸을 챙기는 낱말이 하나라도 빠졌는지."""
    if SAFE[lang].search(old) and not SAFE[lang].search(new):
        return True
    if care:
        words = lambda t: {w.lower() for w in CARE[lang].findall(t)}
        return bool(words(old) - words(new))
    return False


def keep_safety(old: dict, new: dict, lang: str, fixes: dict, key: str | None, limit: int,
                care: bool = False) -> tuple[dict, int]:
    """줄여 쓴 대답에서 원래 있던 안전 낱말이 빠졌으면 안전 문구를 살려 다시 쓴 것(fixes)으로, 그것도 맞지 않으면
    원래 대답으로 되돌림. (고친 대화, 되돌린 수)"""
    msgs, back = [dict(m) for m in new["messages"]], 0
    for i, (a, b) in enumerate(zip(old["messages"], msgs)):
        if a["role"] != "assistant" or a.get("content") == b.get("content"):
            continue
        if not lost(a.get("content") or "", b.get("content") or "", lang, care):
            continue
        fix = fixes.get((key, i - 1)) if key else None          # fixes의 번호는 시스템 글을 뺀 차례
        ok = fix and len(fix) <= limit and not lost(a.get("content") or "", fix, lang, care) and (
            (lang == "ko" and not pibo_problem(fix) and polite(fix)) or (lang == "en" and not en_problem(fix)))
        b["content"] = fix if ok else a["content"]
        back += not ok
    return dict(new, messages=msgs), back


def shorter(row: dict, msgs: list | None, lang: str, limit: int | None = None) -> dict | None:
    """긴 대답을 줄여 쓴 것(data/shortened-v3.jsonl)이 원래 대화와 학생 말·도구 호출이 같고 규칙에 맞으면 그 대화."""
    if not msgs:
        return None
    old = row["messages"][1:]
    if len(msgs) != len(old):
        return None
    skip = {i - 1 for i in row.get("no_loss", [])}
    for i, (a, b) in enumerate(zip(old, msgs)):
        if a["role"] != b.get("role") or a.get("tool_calls") != b.get("tool_calls"):
            return None
        if a["role"] == "user" or i in skip:
            if a["content"] != b.get("content"):
                return None
            continue
        t = b.get("content") or ""
        if len(t) > (limit or (LONG_KO if lang == "ko" else LONG_EN)) or (not t.strip() and not a.get("tool_calls")):
            return None
        if lang == "ko" and t and (pibo_problem(t) or not polite(t)) and t != a["content"]:
            return None
        if lang == "en" and t and en_problem(t):
            return None
    return dict(row, messages=[row["messages"][0]] + [dict(m) for m in msgs])


def msg_md5(r: dict) -> str:
    return hashlib.md5(json.dumps(r["messages"][1:], ensure_ascii=False).encode()).hexdigest()


def apply_review(out: list[dict], lang: str, count: Counter, path: Path = None, label: str = "검토") -> list[dict]:
    """검토 결과(data/review-v33.jsonl)를 학습 줄에 반영: 고친 대답으로 바꾸거나 대화를 뺌.
    key는 "source|id", id가 없는 줄(도구 대화·자기소개)은 "md5|<시스템 글 뺀 대화의 md5>"에 "lang"(그 언어만)."""
    paths = [p for p in (path if isinstance(path, (list, tuple)) else [path or REVIEW33]) if p.exists()]
    if not paths:
        return out
    fixes: dict[tuple[str, str], list[dict]] = {}
    taken: set = set()                       # 앞 파일이 이미 고친 (key, lang, i)는 뒤 파일이 다시 고치지 않음
    rows_all = []
    for pth in paths:
        cur = [x for x in load(pth) if x.get("lang", lang) == lang]
        rows_all += [x for x in cur if (x["key"], x.get("i")) not in taken]
        taken |= {(x["key"], x.get("i")) for x in cur}
    for x in rows_all:
        src, _, rid = x["key"].partition("|")
        if x.get("lang", lang) != lang:      # 그 언어만 고친 검토 (영어 대화는 따로 각색되어 따로 검토)
            continue
        fixes.setdefault((src, rid), []).append(x)
    kept = []
    for r in out:
        todo = fixes.get((r.get("source") or "", r.get("id", ""))) if r.get("id") else None
        if not todo and not r.get("id"):
            todo = fixes.get(("md5", msg_md5(r)))
        if not todo:
            kept.append(r)
            continue
        msgs, why = [dict(m) for m in r["messages"]], ""
        for x in todo:
            if x.get("action") == "drop":
                why = "검토에서 뺌"
                break
            i, text = x.get("i"), (x.get(lang) or "").strip()
            if not isinstance(i, int) or not 0 < i < len(msgs) or msgs[i]["role"] != "assistant":
                why = "고칠 자리가 안 맞음"
                break
            bad = (len(text) > MAX_KO or pibo_problem(text) or not polite(text)) if lang == "ko" else \
                  (len(text) > MAX_EN or en_problem(text))
            if not text or bad:
                why = "고친 글이 규칙에 안 맞음"
                break
            msgs[i]["content"] = text       # 도구를 부르는 대답이면 말만 바꾸고 호출은 그대로
        if why:
            count[label + ": 뺌 (" + why + ")"] += 1
        else:
            kept.append(dict(r, messages=msgs))
            count[label + ": 고침"] += 1
    return kept


ID_CAP = 3   # 자기소개 대화에서 같은 (학생 말, 대답) 쌍이 나올 수 있는 최대 횟수


def cap_repeats(out: list[dict], count: Counter) -> list[dict]:
    """자기소개 대화(source 없음, 1000개)는 질문·대답 조합이 수십 가지뿐이라 같은 쌍이 수십 번씩 되풀이됨
    ("너 남자야 여자야?" 44번 등). 대화의 학습 대답이 모두 이미 ID_CAP번 나온 쌍이면 그 대화를 뺌
    (조합은 하나도 잃지 않고 쏠림만 줄임: "저는 AI라 ~"가 다른 대화에까지 새어 나가는 버릇을 줄이려고)."""
    seen: Counter = Counter()
    kept = []
    for r in out:
        if r.get("source"):
            kept.append(r)
            continue
        m, skip = r["messages"], set(r.get("no_loss", []))
        ps = [(m[i - 1].get("content"), m[i].get("content")) for i in range(1, len(m))
              if m[i]["role"] == "assistant" and i not in skip]
        if ps and all(seen[p] >= ID_CAP for p in ps):
            count["뺌: 되풀이되는 자기소개 대화"] += 1
            continue
        seen.update(ps)
        kept.append(r)
    return kept


#: 도구로 할 수 있는 일(춤·박수·움직이기·불빛·카메라)을 못 한다고 하는 대답. 기기는 도구 목록을 늘 보내므로
#: 이런 대답은 도구 목록이 보이는 입력과 함께 배우면 "춤 춰 줘 → move"와 부딪힘
CANT = {"ko": re.compile(r"(저는|저도|AI라|몸이 없어|말로만?|말로 이야기하는)[^.?!]{0,20}(춤|박수|움직)[^.?!]{0,8}(못|없어요|없지만)|"
                         r"박수는 못 치지만|눈이 없어서 볼 수 없|불(을|빛을)? ?(켤|끌|바꿀) 수 (없|는 없)"),
        "en": re.compile(r"\bI('m| am)?\b[^.?!]{0,40}\b(can'?t|cannot|don'?t)\s+(dance|clap|move my body|turn (on|off) (a |the )?light)|"
                         r"\bno eyes\b|so I can'?t dance|can'?t dance with a body", re.I)}
TOOLS_SHARE = 9   # 일반 대화 10개 중 도구 목록을 보여 줄 수 (기기 앱은 늘 보냄, 나머지는 --no-tools 대화 모드용)


def tools_like_device(out: list[dict], lang: str, count: Counter) -> list[dict]:
    """일반 대화의 90%에 도구 목록을 붙임 (v3.x는 30%: 기기 입력과 모양이 달랐음).
    도구로 할 수 있는 일을 못 한다고 하는 일반 대화는 도구 목록 없이만, 그런 도구 대화는 뺌."""
    kept = []
    for r in out:
        skip = set(r.get("no_loss", []))
        cant = any(m["role"] == "assistant" and i not in skip and CANT[lang].search(m.get("content") or "")
                   for i, m in enumerate(r["messages"]))
        has_call = any(m.get("tool_calls") for m in r["messages"])
        if has_call or r.get("source") == "tools" or r.get("kind") == "tool":   # 도구 대화(부르면 안 되는 반례 포함)는 늘 도구 목록과
            if cant:
                count["뺌: 도구와 부딪히는 못 해요 (도구 대화)"] += 1
                continue
            kept.append(r)
            continue
        key = r.get("id") or msg_md5(r)
        show = not cant and int(hashlib.md5(str(key).encode()).hexdigest(), 16) % 10 < TOOLS_SHARE
        if cant:
            count["도구 목록 없이: 못 해요 대답"] += 1
        r = dict(r)
        if show:
            r["tools"] = True
        else:
            r.pop("tools", None)
        count["도구 목록 붙음" if show else "도구 목록 없음"] += 1
        kept.append(r)
    return kept


def build(lang: str, v31: bool = False, v32: bool = False, v33: bool = False, v34: bool = False,
          v4: bool = False) -> None:
    v34 = v34 or v4
    v33 = v33 or v34
    v31 = v31 or v32 or v33
    sfx = "" if lang == "ko" else "-en"
    rows = load(DATA / f"train-themaker-kid{sfx}.jsonl")
    own = {m["content"] for r in rows if r.get("source") == "claude" and r.get("kind") == "chat"
           for m in r["messages"] if m["role"] == "user"}
    out, count, seen_tools = [], Counter(), set()
    limit = LONG_KO if lang == "ko" else LONG_EN
    shortened = {x["key"]: x["messages"] for x in load(SHORT)} if SHORT.exists() else {}
    n_long = 0
    for r in rows:
        if r.get("source") == "claude-rewrite":
            count["뺌: 고쳐 쓴 예전 대화"] += 1
            continue
        skip = set(r.get("no_loss", []))
        if any(m["role"] == "assistant" and i not in skip and len(m.get("content") or "") > limit
               for i, m in enumerate(r["messages"])):
            short = None
            if r.get("source") in ("claude", "tools"):
                short = shorter(r, shortened.get(f"{lang}|{r.get('source')}|{r.get('id', '')}|{n_long}"), lang)
                n_long += 1
            if short is None:
                count[f"뺌: {limit}자 넘는 대답"] += 1      # 0.8B가 길게 말하는 버릇을 키우지 않게
                continue
            r, back = keep_safety(r, short, lang, {}, None, 10 ** 6, care=v31)
            count["긴 대답을 줄여 씀"] += 1
            count["안전 문구가 빠져 원래 대답으로 둠"] += back
        if r.get("source") == "tools":
            users = [m["content"] for m in r["messages"] if m["role"] == "user"][:-1]
            if users and not all(u in own for u in users):
                r = dict(r, messages=[r["messages"][0]] + r["messages"][-2:])
                r.pop("no_loss", None)
                count["도구 대화: 앞 대화 뗌"] += 1
        if r.get("source") == "tools":
            key = json.dumps([m.get("content") for m in r["messages"][1:]] +
                             [m.get("tool_calls") for m in r["messages"][1:]], ensure_ascii=False)
            if key in seen_tools:                      # 앞 대화를 떼고 나니 똑같아진 도구 대화
                count["뺌: 똑같은 도구 대화"] += 1
                continue
            seen_tools.add(key)
        out.append(r)
        count[f"남김: {r.get('source') or '자기소개'}"] += 1
    # 두 번째 줄여 쓰기: 아직 한국어 60자·영어 120자 넘는 대답이 있는 대화 (data/shortened2-v3.jsonl)
    lim2 = SHORT2_KO if lang == "ko" else SHORT2_EN
    second = {x["key"]: x["messages"] for x in load(SHORT2)} if SHORT2.exists() else {}
    fixes = {(x["key"], x["i"]): x["short"] for x in load(SAFEFIX)} if SAFEFIX.exists() else {}
    for k, r in enumerate(out):
        if r.get("source") not in ("claude", "tools"):
            continue
        skip = set(r.get("no_loss", []))
        if not any(m["role"] == "assistant" and i not in skip and len(m.get("content") or "") > lim2
                   for i, m in enumerate(r["messages"])):
            continue
        key = lang + "|" + hashlib.md5(json.dumps(r["messages"][1:], ensure_ascii=False).encode()).hexdigest()
        if (short := shorter(r, second.get(key), lang, int(lim2 * 1.2))) is not None:
            out[k], back = keep_safety(r, short, lang, fixes, key, int(lim2 * 1.2), care=v31)
            count["한 번 더 줄여 씀"] += 1
            count["안전 문구가 빠져 원래 대답으로 둠"] += back
        else:
            count[f"아직 {lim2}자 넘는 대답이 있는 대화"] += 1
    new = [to_row(rec, lang) for rec in load(NEW)] if NEW.exists() else []
    out += new
    count["더함: 새로 쓴 대화"] = len(new)
    if v31:
        new31 = [to_row(rec, lang) for rec in load(NEW31)] if NEW31.exists() else []
        out += new31
        count["더함: 앞 대화 이어받기 대화"] = len(new31)
    if v32:
        new32 = [to_row(rec, lang) for rec in load(NEW32)] if NEW32.exists() else []
        out += new32
        count["더함: v3.2 대화"] = len(new32)
    if v33:
        tools32 = [to_row(rec, lang) for rec in load(NEW32) if rec["kind"] == "tool"] if NEW32.exists() else []
        pairs = [to_row(rec, lang) for rec in load(NEW33)] if NEW33.exists() else []
        out += tools32 + pairs
        count["더함: v3.2 도구 대화"] = len(tools32)
        count["더함: 짝 대화"] = len(pairs)
        out = apply_review(out, lang, count)    # 검토는 짝 대화·v3.2 도구 대화까지 더한 뒤에 (그 대화의 검토도 반영)
    if v34:
        new34 = [to_row(rec, lang) for rec in load(NEW34)] if NEW34.exists() else []
        out += new34
        count["더함: 핑계 조건 말림·도구 보강 대화"] = len(new34)
    if v4:
        out = apply_review(out, lang, count, [REVIEW4, REVIEW4B], "v4 전수 검토")
        out = cap_repeats(out, count)
        # 돌려 말한 도구 부탁: 부르는 대화만 두 번씩 (부르면 안 되는 반례까지 넣으니 도구를 안 부르는 쪽으로 기울었음)
        new4t = [to_row(rec, lang) for rec in load(NEW4T) if rec[lang][-1].get("call")] if NEW4T.exists() else []
        out += new4t * 2
        count["더함: 돌려 말한 도구 부탁 대화 (두 번씩)"] = len(new4t)
        new4r = [to_row(rec, lang) for rec in load(NEW4R)] if NEW4R.exists() else []
        out += new4r
        count["더함: 모른다 대화"] = len(new4r)
        out = tools_like_device(out, lang, count)
    ver = "v4" if v4 else "v34" if v34 else "v33" if v33 else "v32" if v32 else "v31" if v31 else "v3"
    path = DATA / f"train-themaker-{ver}{sfx}.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    print(f"{path}: {len(out)}개 (" + ", ".join(f"{k} {v}" for k, v in sorted(count.items())) + ")")


#: v5: 맞장구 대화 하나마다 섞을 v3.1 학습 대화 수, 맞장구 대화를 넣는 횟수 (v5b: 한 번 더 세게)
V5_KEEP = 6
V5_ACK = 3
#: v5: 섞지 않을 "알려 주는" 대화 (학생 말에 지식·셈·퀴즈 질문). 0.8B는 지식을 지어내기 쉬워서 이런 대답은 다시 굳히지 않음
KNOW = {"ko": re.compile(r"왜|뭐야\??$|뭐예요|무엇|몇\s*(살|개|년|명|마리|미터|킬로|도|시간|층|번째|글자)|"
                         r"얼마나\s*(커|크|멀|높|깊|오래|빨|무거|많)|언제|누가\s*(만들|발명|처음)|원리|이유|설명|알려\s*줘|"
                         r"뜻이|의미|영어로|계산|\d+\s*[+\-x×*/÷]\s*\d+|더하기|빼기|곱하기|나누기|"
                         r"어떻게\s*(돼|되|생겨|만들어져|움직|날아|살아)|차이|정의|퀴즈|문제\s*(내|낼)|수도|인구|"
                         r"제일\s*\S+\s*(나라|동물|산|강|별|바다|건물)"),
        "en": re.compile(r"\bwhy\b|what is|what's a|what are|how many|how much|how far|how old|how big|how long|"
                         r"when (did|was|is)|who (invented|made|discovered)|explain|meaning|mean\?|tell me about|"
                         r"in english|calculate|\d+\s*[+\-x*/]\s*\d+|difference|how do(es)? .* work|quiz|capital|"
                         r"population|(biggest|smallest|tallest|longest|fastest) (country|animal|mountain|river|planet)", re.I)}


#: 지식 질문처럼 보여도 남길 말: 로봇 자신에 대한 질문("너 이름 뭐야", "니 눈 왜 빛나"), 방법 묻기("~하는 방법 알려 줘")
NOT_KNOW = {"ko": re.compile(r"^(너|니|넌|네가|더메이커)|방법\s*알려|기술\s*알려|퀴즈\s*책"),
            "en": re.compile(r"\b(you|your|ur|u)\b|how (do|can) i\b", re.I)}


def knowledge(r: dict, lang: str, first: bool = False) -> bool:
    """학생 말에 지식 질문이 있는지. first면 첫 학생 말만 봄 (맞장구 대화: 맞장구 "왜?"는 이어 묻기라서)."""
    users = [m.get("content") or "" for m in r["messages"] if m["role"] == "user"]
    return any(KNOW[lang].search(u) and not NOT_KNOW[lang].search(u) for u in (users[:1] if first else users))


def build_v5(lang: str) -> None:
    """v3.1 모델에 이어 학습할 파일 (맞장구 역할에 맞춤):
    맞장구 대화 두 번 + 모른다 대화 + v3.1 학습 대화 일부 (받아 주는 대화·도구 대화만, 알려 주는 지식 대화는 뺌)."""
    sfx = "" if lang == "ko" else "-en"
    base = DATA / f"train-themaker-v31{sfx}.jsonl"
    if not base.exists():
        build(lang, v31=True)
    old = load(base)
    count = Counter()
    ack = [r for r in (to_row(rec, lang) for rec in load(NEW5A)) if not knowledge(r, lang, first=True)]
    count["맞장구 대화에서 뺌: 지식 질문"] = len(load(NEW5A)) - len(ack)
    rep = [to_row(rec, lang) for rec in load(NEW4R)] if NEW4R.exists() else []
    new = tools_like_device(ack * V5_ACK + rep, lang, count)
    calls = lambda r: any(m.get("tool_calls") for m in r["messages"])   # noqa: E731
    pool = [r for r in old if calls(r) or not knowledge(r, lang)]
    count["v3.1 대화에서 뺌: 지식 질문"] = len(old) - len(pool)
    keep = random.Random(5).sample(pool, min(len(pool), len(ack) * V5_KEEP))
    out = new + keep
    random.Random(5).shuffle(out)
    path = DATA / f"train-themaker-v5{sfx}.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    print(f"{path}: {len(out)}개 (맞장구 {len(ack)}×{V5_ACK}, 모른다 {len(rep)}, v3.1 학습 대화 {len(keep)} 가운데 도구 부르기 "
          f"{sum(map(calls, keep))}) {dict(count)}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--new", nargs="*", help="새로 쓴 묶음 파일들 (주면 검사해서 data/claude-v3.jsonl, --v31이면 data/claude-v31.jsonl로 모음)")
    p.add_argument("--v31", action="store_true", help="v3.1 학습 파일 (몸을 챙기는 말 지키기 + 앞 대화 이어받기 대화)")
    p.add_argument("--v32", action="store_true", help="v3.2 학습 파일 (v3.1 + 도구 보강·가벼운 상처·한 문장 이어받기)")
    p.add_argument("--v33", action="store_true", help="v3.3 학습 파일 (v3.1 + v3.2 도구 대화 + 짝 대화 + 검토)")
    p.add_argument("--v34", action="store_true", help="v3.4 학습 파일 (v3.3 + 핑계 조건 말림 + 도구 보강)")
    p.add_argument("--rep", action="store_true", help="--new와 함께: data/claude-v4r.jsonl(아재개그·수수께끼·단어·모른다)로 모음")
    p.add_argument("--v4", action="store_true", help="v4 학습 파일 (v3.4 + 전체 대화를 한 번 더 전수 검토한 결과)")
    p.add_argument("--v5", action="store_true", help="v5 학습 파일 (v4 + 맞장구 대화). --new와 함께면 data/claude-v5a.jsonl로 모음")
    args = p.parse_args()
    if args.new:
        gather(args.new, NEW5A if args.v5 else NEW4R if args.rep else NEW4T if args.v4 else NEW34 if args.v34 else NEW33 if args.v33 else NEW32 if args.v32 else NEW31 if args.v31 else NEW)
    for lang in ("ko", "en"):
        if args.v5:
            build_v5(lang)
        else:
            build(lang, args.v31, args.v32, args.v33, args.v34, args.v4)


if __name__ == "__main__":
    main()
