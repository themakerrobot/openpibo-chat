"""영어 첨삭 (체험 페이지 web/용, 0.8B·2B): 영어 문장 → 고친 문장 + 왜 틀렸는지 한국어로. 글은 앱이 문장으로 나눠 하나씩 물음.
영어 친구(eng_friend.py)는 아이와 이야기하며 고친 문장만 보여 줌. 이것은 자기소개서·메일·발표 글까지, 까닭을 설명하는 것이 목표.

    "I am interesting in robotics." → {"고침": "I am interested in robotics.", "까닭": [{"종류": "형용사", "말": "…"}]}
    바른 문장 → {"고침": "", "까닭": []}

자료: 선생이 쓴 바른 문장에 이 파일의 규칙으로 실수를 넣음 (까닭은 규칙이 만들어 정확함) → 선생이 실수 문장만 보고 다시 고쳐 원문과 같은 것만 남김
      + 규칙에 없는 실수는 선생이 까닭까지 씀 (따로 다시 고쳐 같은 것만)
시험: general/eng-fix-test.txt 틀린 문장 60 + 바른 문장 40 (직접 씀, 학습에서 뺌)
원본 2B는 고치기는 잘하는데(예시를 준 25문장: 15개 중 12) 까닭이 자주 틀림. 목표는 맞는 설명.
합격 (미리 정함): 고침 85% 이상, 바른 문장을 잘못 고침 5% 이하, 맞게 고친 것 중 종류까지 맞음 85% 이상, 까닭이 한국어이고 문장 속 낱말을 짚음 95% 이상
      + 까닭을 모두 읽어 보아 맞는 설명이 90% 이상 (기계로는 못 재서 로그에 다 찍음)

결과 (2026-12-23): 원본 2B 고침 37%, 0.8B 28% → 0.8B 고침 92%·잘못 고침 5%·종류 98%·까닭 98% 합격 (맞게 고친 55개의 까닭을 읽어 보니 52개 맞음, 95%) / 2B 90%·8%·98%·100% 불합격 (잘못 고침)
      → web/에는 0.8B
      앞 문장에 이어서 묻지 말 것 (브라우저에서 빨라지지만 까닭에 앞 문장 낱말이 섞임: "happy" 꼴이 아니라 "interested"). 문장마다 따로 물음

    python general/eng_fix.py score --gguf … | gen | build | web (체험 페이지 설정 eng-fix.json)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
TEST = HERE / "eng-fix-test.txt"
LOG = HERE.parent / "data" / "eng-fix-log.jsonl"
TRAIN = HERE.parent / "data" / "eng-fix.jsonl"
PASS = {"고침": 85, "잘못 고침": 5, "종류": 85, "까닭": 95}
KINDS = ["시제", "수일치", "복수", "관사", "전치사", "대명사", "동사꼴", "비교", "형용사", "be동사", "이음말", "셀수없음", "그 밖"]
SYSTEM = ("너는 영어 첨삭 선생님이야. 학생이 쓴 영어 문장에서 틀린 곳만 고치고, 틀린 까닭을 한국어로 짧게 설명해. 맞는 문장이면 고치지 마.\n"
          f"종류: {', '.join(KINDS)}\n"
          'JSON으로만 답해: {"고침": "고친 문장 전체 (맞으면 빈 글)", "까닭": [{"종류": "…", "말": "…"}]}')
SCHEMA = {"type": "object", "properties": {"고침": {"type": "string"}, "까닭": {"type": "array", "maxItems": 4, "items": {
    "type": "object", "properties": {"종류": {"enum": KINDS}, "말": {"type": "string"}}, "required": ["종류", "말"]}}}, "required": ["고침", "까닭"]}

# ---- 동사 꼴
IRR = {x.split()[0]: x.split()[1:] for x in """go went gone;eat ate eaten;see saw seen;have had had;make made made;get got got;come came come;take took taken;give gave given;run ran run
swim swam swum;drink drank drunk;buy bought bought;find found found;win won won;sing sang sung;draw drew drawn;ride rode ridden;meet met met;catch caught caught;sleep slept slept;feel felt felt
write wrote written;fly flew flown;build built built;lose lost lost;leave left left;teach taught taught;think thought thought;tell told told;speak spoke spoken;send sent sent;spend spent spent
begin began begun;break broke broken;choose chose chosen;drive drove driven;forget forgot forgotten;know knew known;sell sold sold;wear wore worn;learn learned learned;lead led led;become became become;hold held held;keep kept kept""".replace("\n", ";").split(";")}
REG = ("play watch visit cook help walk clean dance talk stay call listen study try climb finish open want like love work live need use test join plan start stop move change improve develop design create attend apply receive "
       "prepare present solve collect measure install check fix explain discuss graduate volunteer participate manage research practice travel move enjoy share invite order arrive ask answer decide complete submit update connect "
       "control program repair replace record analyze review organize support deliver print").split()
VERBS = list(dict.fromkeys([*IRR, *REG]))
DOUBLE = {"stop", "plan", "control", "program", "run", "swim", "get", "win", "begin", "forget", "submit"}


def past(v):
    if v in IRR:
        return IRR[v][0]
    return v + "d" if v.endswith("e") else v[:-1] + "ied" if re.search(r"[^aeiou]y$", v) else (v + ("l" if v == "control" else v[-1]) if v in DOUBLE else v) + "ed"


def pp(v):
    return IRR[v][1] if v in IRR else past(v)


def third(v):
    return "has" if v == "have" else v + "es" if re.search(r"(ch|sh|ss|x|z|o)$", v) else v[:-1] + "ies" if re.search(r"[^aeiou]y$", v) else v + "s"


def ing(v):
    return v[:-1] + "ing" if re.search(r"[^e]e$", v) and v != "be" else (v + v[-1] if v in DOUBLE else v) + "ing"


def table(f):
    return {f(v): v for v in VERBS if f(v) != v}


PAST, THIRD, ING = table(past), table(third), table(ing)
alt = lambda d: "(" + "|".join(sorted(d, key=len, reverse=True)) + ")"   # noqa: E731
CUE = r"(yesterday|last (?:night|week|weekend|year|month|summer|winter|semester|Monday|Friday)|\w+ (?:days|weeks|months|years) ago|in 20[012]\d)"
ONE = r"(?:He|She|It|My (?:\w+)|The (?:\w+)|This (?:\w+)|Our (?:\w+)|Everyone|Every (?:\w+))"
NUMW = r"(two|three|four|five|six|seven|eight|nine|ten|twenty|many|several|a few|these|those)"
PEOPLE = {"children": "child", "people": "person", "men": "man", "women": "woman", "feet": "foot"}
UNC = "information advice homework furniture knowledge equipment software research evidence luggage feedback traffic".split()
FEEL = {"interested": "interesting", "excited": "exciting", "bored": "boring", "tired": "tiring", "surprised": "surprising", "confused": "confusing", "satisfied": "satisfying", "disappointed": "disappointing"}
ADV = {"successfully": "successful", "quickly": "quick", "slowly": "slow", "carefully": "careful", "easily": "easy", "clearly": "clear", "correctly": "correct", "smoothly": "smooth", "quietly": "quiet", "accurately": "accurate", "safely": "safe", "regularly": "regular"}
COMP = {"taller": "tall", "faster": "fast", "cheaper": "cheap", "smaller": "small", "smarter": "smart", "stronger": "strong", "bigger": "big", "easier": "easy", "older": "old", "lighter": "light", "heavier": "heavy", "longer": "long", "shorter": "short", "harder": "hard", "happier": "happy", "slower": "slow"}
SUP = {"tallest": "tall", "fastest": "fast", "cheapest": "cheap", "smallest": "small", "smartest": "smart", "biggest": "big", "easiest": "easy", "oldest": "old", "strongest": "strong", "hardest": "hard", "happiest": "happy", "longest": "long"}
TO = "want wants wanted need needs needed hope hopes hoped decide decides decided plan plans planned would like|'d like".replace("would like|'d like", "").split()
GER = "enjoy enjoys enjoyed finish finished keep kept avoid avoided suggest suggested practice practiced".split()
# (바른 꼴, 틀린 꼴들, 까닭)
PREP = [(r"\b(good|bad) at\b", ["{1} in", "{1} on"], '잘한다·못한다고 할 때는 "{1}" 뒤에 "at"을 써요.'),
        (r"\b(interested) in\b", ["{1} at", "{1} on", "{1} about"], '"interested" 뒤에는 "in"을 써요.'),
        (r"\b(responsible) for\b", ["{1} of", "{1} to"], '"responsible" 뒤에는 "for"를 써요.'),
        (r"\b(arrived?s?) (?:at|in)\b", ["{1} to"], '"arrive" 뒤에는 "to"가 아니라 "at"이나 "in"을 써요.'),
        (r"\b(graduated) from\b", ["{1}"], '"graduate" 뒤에 학교를 쓰려면 "from"이 있어야 해요.'),
        (r"\b([Ll]isten(?:s|ed|ing)?) to\b", ["{1}"], '무엇을 듣는지 쓰려면 "listen" 뒤에 "to"가 있어야 해요.'),
        (r"\b(wait(?:s|ed|ing)?) for\b", ["{1}"], '누구를 기다리는지 쓰려면 "wait" 뒤에 "for"가 있어야 해요.'),
        (r"\b(discuss(?:ed)?) (the|our|this|my)\b", ["{1} about {2}"], '"discuss"는 그 자체로 "~에 대해 이야기하다"라서 "about"을 붙이지 않아요.'),
        (r"\b(join(?:ed)?) (the|a|an|our)\b", ["{1} to {2}", "{1} in {2}"], '"join" 뒤에는 전치사 없이 바로 모임 이름을 써요.'),
        (r"\b(explained?) (the \w+|my \w+|it) to (me|him|her|us|them)\b", ["{1} {3} {2}"], '"explain" 다음에는 설명한 것을 먼저 쓰고 사람은 "to {3}" 꼴로 뒤에 써요.'),
        (r"\b(depends?) on\b", ["{1} of", "{1} in"], '"depend" 뒤에는 "on"을 써요.'),
        (r"\bin ((?:19|20)\d\d)\b", ["at {1}", "on {1}"], '연도 앞에는 "in"을 써요.'),
        (r"\bin (January|February|March|April|June|July|August|September|October|November|December)\b(?! \d)", ["at {1}", "on {1}"], '달 이름 앞에는 "in"을 써요.'),
        (r"\bon (Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", ["in {1}", "at {1}"], '요일 앞에는 "on"을 써요.'),
        (r"\bat (\d+(?::\d\d)?|noon|night|six|seven|eight|nine|ten|three|four|five)\b(?! (?:schools|companies|people))", ["in {1}", "on {1}"], '시각 앞에는 "at"을 써요.'),
        (r"\b(ha(?:ve|s) (?:\w+ ){1,8}?)for ((?:two|three|four|five|six|ten|many|several|\d+) (?:hours|days|weeks|months|years))\b", ["{1}since {2}"], '"{2}"처럼 기간을 쓸 때는 "since"가 아니라 "for"를 써요.'),
        (r"\b((?:[Ss]end|[Ss]ubmit|[Ff]inish|[Rr]eply|[Cc]omplete|hand)\b.*?) by (Monday|Tuesday|Wednesday|Thursday|Friday|tomorrow|noon|next week)\b", ["{1} until {2}"], '그때까지 끝내 달라는 마감은 "until"이 아니라 "by"를 써요.')]
VOWELISH = {"hour", "honest", "honor"}
CONSISH = ("uni", "use", "eur", "one")


def spans(s: str) -> list[tuple[str, int, int, str, str]]:
    """바른 문장에서 실수를 넣을 수 있는 자리: (종류, 처음, 끝, 틀린 글, 까닭)."""
    o = []
    add = lambda k, a, b, w, why: o.append((k, a, b, w, why))   # noqa: E731
    cue = re.search(rf"\b{CUE}\b", s, re.I)
    for m in re.finditer(rf"(?<!to )(?<!have )(?<!has )(?<!had )(?<!was )(?<!were )(?<!been )(?<!be )(?<!is )(?<!are )(?<!a )(?<!the )\b{alt(PAST)}\b", s):
        w, v = m[1], PAST[m[1]]
        head = s[:m.start()]
        if not re.search(r"\b(I|we|he|she|they|it|you|who|that|and|" + r"[Mm]y \w+|[Oo]ur \w+|[Tt]he \w+) $", head, re.I):
            continue
        if cue:
            add("시제", *m.span(1), v, f'"{cue[1]}"처럼 지난 때를 말하니 "{v}"의 과거형인 "{w}" 꼴을 써야 해요.')
            subj = re.search(r"\b(I|we|they|you) $", head, re.I)
            if subj and "and" not in head:
                add("시제", *m.span(1), f"have {pp(v)}", f'"{cue[1]}"처럼 지난 때가 정해져 있으면 "have {pp(v)}" 꼴이 아니라 과거형 "{w}" 꼴을 써요.')
        if v in IRR and not (v + "ed").startswith("learn"):
            bad = v + "d" if v.endswith("e") else v + "ed"
            add("시제", *m.span(1), bad, f'"{v}"의 과거형은 "{bad}" 꼴이 아니라 "{w}" 꼴이에요.')
    if " will " in s:
        for m in re.finditer(r"\b[Ii]f (it|he|she|we|you|they|I) (\w+)\b", s):
            v = THIRD.get(m[2]) or {"rains": "rain", "snows": "snow", "is": "be", "are": "be"}.get(m[2]) or (m[2] if m[2] in VERBS else None)
            if v:
                add("시제", *m.span(2), f"will {v}", f'"if" 뒤에서는 앞으로의 일이라도 "will" 없이 현재형 "{m[2]}" 꼴로 써요.')
    for m in re.finditer(rf"\b({ONE}) (?:always |often |usually |never |also |sometimes )?{alt(THIRD)}\b", s):
        if not m[1].endswith("s") or m[1].split()[0] in ("This",):
            add("수일치", *m.span(2), THIRD[m[2]], f'주어 "{m[1]}" 하나를 말하니 동사는 "{m[2]}" 꼴로 써요.')
    for m in re.finditer(rf"\b({ONE}) (doesn't)\b", s):
        add("수일치", *m.span(2), "don't", f'주어 "{m[1]}" 하나를 말하니 "don\'t" 꼴이 아니라 "doesn\'t" 꼴을 써요.')
    for m in re.finditer(r"\b(I) (don't|have)\b", s):
        w = {"don't": "doesn't", "have": "has"}[m[2]]
        add("수일치", *m.span(2), w, f'주어가 "I"일 때는 "{w}" 꼴이 아니라 "{m[2]}" 꼴을 써요.')
    for m in re.finditer(r"\b(There|there) (are|were) (\w+(?: \w+){0,3})", s):
        add("수일치", *m.span(2), {"are": "is", "were": "was"}[m[2]], f'뒤에 여럿이 나오니 "There {m[2]}" 꼴로 써요.')
    for m in re.finditer(r"\b(We|They|You|we|they|you) (are|were)\b", s):
        add("수일치", *m.span(2), {"are": "is", "were": "was"}[m[2]], f'주어 "{m[1]}" 뒤에서는 여럿으로 보고 "{m[2]}" 꼴을 써요.' if m[1].lower() != "you" else f'주어 "{m[1]}" 뒤에서는 "{m[2]}" 꼴을 써요.')
    for m in re.finditer(r"\b[Tt]he (\w+) of (?:the|our|my|these) (\w+s) (is|was)\b", s):
        add("수일치", *m.span(3), {"is": "are", "was": "were"}[m[3]], f'주어는 바로 앞의 "{m[2]}" 말이 아니라 "the {m[1]}" 하나라서 "{m[3]}" 꼴을 써요.')
    for m in re.finditer(rf"\b{NUMW} (?:(?:new|different|small|big|important|main|other|good|old) )?([a-z]+)\b", s, re.I):
        w = m[2]
        one = PEOPLE.get(w) or (w[:-3] + "y" if w.endswith("ies") else w[:-2] if re.search(r"(ch|sh|ss|x)es$", w) else w[:-1] if re.search(r"[^su]s$", w) else None)
        if one and w not in ("times",) or w == "times":
            add("복수", *m.span(2), one or "time", f'"{m[1]}" 뒤에는 여럿을 말하니 "{w}"처럼 복수로 써요.')
    for m in re.finditer(r"\b(a|an) ((?:\w+ )?[a-z]+)\b", s):
        nxt = m[2].split()[0]
        if nxt in ("lot", "little", "few", "bit", "couple", "while", "number") or re.search(r"\b(such|quite|once|twice|times|many) $", s[:m.start()]):
            continue
        add("관사", m.start(), m.start(2), "", f'셀 수 있는 것 하나를 처음 말하니 "{nxt}" 앞에 "{m[1]}"를 붙여요.' if m[1] == "a" else f'셀 수 있는 것 하나를 처음 말하니 "{nxt}" 앞에 "an"을 붙여요.')
        if m[1] == "an":
            add("관사", *m.span(1), "a", f'"{nxt}" 낱말은 모음 소리로 시작해서 "a"가 아니라 "an"을 써요.')
        elif nxt.startswith(CONSISH):
            add("관사", *m.span(1), "an", f'"{nxt}" 낱말은 글자는 모음이어도 자음 소리로 시작해서 "a"를 써요.')
    for rx, wrongs, why in PREP:
        for m in re.finditer(rx, s):
            g = {str(i + 1): x for i, x in enumerate(m.groups())}
            fill = lambda t: re.sub(r"\{(\d)\}", lambda q: g[q[1]], t)   # noqa: E731
            for w in wrongs:
                add("전치사", *m.span(), fill(w), fill(why).strip())
    for m in re.finditer(r"(?:^|(?<=[.!?] ))(My \w+) and I\b", s):
        add("대명사", *m.span(), f"Me and {m[1][0].lower() + m[1][1:]}", f'주어 자리라서 "me"가 아니라 "I"를 쓰고, 남을 먼저 말해 "{m[1]} and I" 꼴로 써요.')
    for m in re.finditer(r"\b(gave|told|asked|helped|showed|sent|taught|with|for|to|between|about) (me|him|her|us|them)\b(?=[.,?!]|$| (?:a|an|the|to|with|about|at|in|on|and|that)\b)", s):
        w = {"me": "I", "him": "he", "her": "she", "us": "we", "them": "they"}[m[2]]
        add("대명사", *m.span(2), w, f'"{m[1]}" 뒤의 목적어 자리라서 "{w}" 꼴이 아니라 "{m[2]}" 꼴을 써요.')
    for m in re.finditer(rf"\b(want|wants|wanted|need|needs|needed|hope|hopes|hoped|decided|plan|planned|would like) to {alt(dict.fromkeys(VERBS))}\b", s):
        add("동사꼴", m.end(1), m.end(2), f" {m[2]}", f'"{m[1]}" 뒤에 동사를 쓸 때는 "to {m[2]}" 꼴로 써요.')
        if m[1] in ("decided", "want", "hope", "plan"):
            add("동사꼴", m.end(1) + 1, m.end(2), ing(m[2]), f'"{m[1]}" 뒤에는 "-ing"가 아니라 "to {m[2]}" 꼴을 써요.')
    for m in re.finditer(rf"\b({'|'.join(GER)}) {alt(ING)}\b", s):
        add("동사꼴", *m.span(2), f"to {ING[m[2]]}", f'"{m[1]}" 뒤에 동사를 쓸 때는 "to"가 아니라 "{m[2]}"처럼 "-ing" 꼴로 써요.')
    for m in re.finditer(rf"\b(look(?:ing)? forward to|for|by|without|about|before|after|in) {alt(ING)}\b", s):
        add("동사꼴", *m.span(2), ING[m[2]], f'"{m[1].split()[-1]}"는 여기서 전치사라서 뒤의 동사를 "{m[2]}"처럼 "-ing" 꼴로 써요.' if m[1].split()[-1] in ("to", "for", "before", "after") else f'전치사 "{m[1]}" 뒤의 동사는 "{m[2]}"처럼 "-ing" 꼴로 써요.')
    for m in re.finditer(rf"\b(can|could|will|would|should|must|may|might) (?:also |not |always |easily )?{alt(dict.fromkeys(VERBS))}\b", s):
        for w in {third(m[2]), past(m[2])} - {m[2]}:
            add("동사꼴", *m.span(2), w, f'"{m[1]}" 뒤에는 동사를 그대로 "{m[2]}" 꼴로 써요.')
    for m in re.finditer(rf"\b(didn't|doesn't|don't) {alt(dict.fromkeys(VERBS))}\b", s):
        w = past(m[2]) if m[1] == "didn't" else third(m[2])
        if w != m[2] and m[1] != "don't":
            add("동사꼴", *m.span(2), w, f'"{m[1]}" 뒤에는 동사를 그대로 "{m[2]}" 꼴로 써요.')
    for m in re.finditer(rf"\b(Did|did) (?:you|he|she|they|we|your \w+) {alt(dict.fromkeys(VERBS))}\b", s):
        if past(m[2]) != m[2]:
            add("동사꼴", *m.span(2), past(m[2]), f'"did"가 이미 과거를 나타내서 뒤의 동사는 그대로 "{m[2]}" 꼴로 써요.')
    for d, sup in ((COMP, 0), (SUP, 1)):
        for m in re.finditer(rf"\b{alt(d)}\b", s):
            if not sup and not re.search(r"^ than\b| than ", s[m.end():]):
                continue
            a = d[m[1]]
            if sup:
                add("비교", *m.span(1), f"most {a}", f'"{a}"처럼 짧은 말은 "most"를 쓰지 않고 "{m[1]}" 꼴로 써요.')
            else:
                add("비교", *m.span(1), f"more {a}", f'"{a}"처럼 짧은 말은 "more"를 쓰지 않고 "{m[1]}" 꼴로 써요.')
                add("비교", *m.span(1), f"more {m[1]}", f'"{m[1]}" 자체가 "더 ~한"이라는 뜻이라 "more"를 또 붙이지 않아요.')
    for m in re.finditer(rf"\b(am|is|are|was|were|felt|feel|got) (?:very |really |so |also )?{alt(FEEL)}\b", s):
        add("형용사", *m.span(2), FEEL[m[2]], f'사람이 느끼는 마음은 "{FEEL[m[2]]}" 꼴이 아니라 "{m[2]}" 꼴로 써요.')
    for m in re.finditer(r"\b(movie|book|class|lecture|game|project|trip|story|result|news|job|topic) (is|was) (?:very |really |so )?" + alt({v: 1 for v in FEEL.values()}) + r"\b", s):
        w = {v: k for k, v in FEEL.items()}[m[3]]
        add("형용사", *m.span(3), w, f'"{m[1]}" 쪽이 그런 느낌을 주는 것이니 "{w}" 꼴이 아니라 "{m[3]}" 꼴로 써요.')
    for m in re.finditer(rf"\b{alt(ADV)}\b(?=[.,]| and| in| on| at| to|$)", s):
        add("형용사", *m.span(1), ADV[m[1]], f'어떻게 하는지 동사를 꾸미니 "{ADV[m[1]]}" 꼴이 아니라 "{m[1]}" 꼴로 써요.')
    for m in re.finditer(r"\b(I|He|She|We|They|It|My \w+) (am|is|are) (very|really|so|good|happy|tired|busy|interested|kind|ready|proud|working|looking|studying|learning|afraid|responsible)\b", s):
        add("be동사", m.end(1), m.end(2), "", f'"{m[3]}" 앞에 "~이다, ~하다"를 뜻하는 be동사 "{m[2]}" 낱말이 있어야 해요.')
    for m in re.finditer(r"\bI (agree|like|want|hope|think|need|believe|enjoy|love)\b", s):
        add("be동사", *m.span(1), f"am {m[1]}", f'"{m[1]}" 자체가 동사라서 앞에 "am"을 붙이지 않아요.')
    m = re.match(r"(Although|Though|Because|Since) ([^,]+), (?!but|so)(.+)$", s)
    if m:
        w = "but" if m[1] in ("Although", "Though") else "so"
        add("이음말", m.start(3), m.start(3), f"{w} ", f'"{m[1]}"가 이미 두 문장을 이어 주니 "{w}" 낱말을 또 쓰지 않아요.')
    for m in re.finditer(rf"\b({'|'.join(UNC)})\b(?! (?:engineer|company|developer|desk|team|center|project|lab|update))", s):
        add("셀수없음", *m.span(1), m[1] + ("es" if m[1] == "research" else "s"), f'"{m[1]}" 낱말은 셀 수 없는 말이라 "s"를 붙이지 않아요.')
    return [x for x in o if s[x[1]:x[2]] != x[3]]


def spoil(s: str, r: random.Random, n: int = 1, want: str | None = None):
    """바른 문장에 실수 n개까지: (틀린 문장, [{종류, 말}]) 또는 None."""
    c = spans(s)
    if want:
        c = [x for x in c if x[0] == want]
    by = {}
    for x in c:
        by.setdefault(x[0], []).append(x)
    pick = []
    kinds = list(by)
    r.shuffle(kinds)
    for k in kinds:                                   # 종류를 고르게, 서로 겹치지 않게
        x = r.choice(by[k])
        if len(pick) < n and all(x[2] < p[1] - 1 or p[2] < x[1] - 1 for p in pick):
            pick.append(x)
    if not pick:
        return None
    pick.sort(key=lambda x: x[1])
    t = s
    for _, a, b, w, _ in reversed(pick):
        t = t[:a] + w + t[b:]
    t = re.sub(r"\s+", " ", t).strip()
    t = t[:1].upper() + t[1:]
    return (t, [{"종류": k, "말": why} for k, *_, why in pick]) if norm(t) != norm(s) else None


SHORT = [("n't", " not"), ("i'm", "i am"), ("it's", "it is"), ("'ve", " have"), ("'re", " are"), ("'ll", " will")]


def norm(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip().lower().replace("’", "'").replace("can't", "can not").replace("cannot", "can not").replace("won't", "will not"))
    for a, b in SHORT:
        s = s.replace(a, b)
    return re.sub(r"[.,!?;:\"]", "", s).strip()


def tests() -> list[tuple[str, list[str], list[str]]]:
    out = []
    for line in TEST.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            q, a, k = (x.strip() for x in (line + " ").split("|"))
            out.append((q, [x.strip() for x in a.split(";") if x.strip()], [x.strip() for x in k.split(",") if x.strip()]))
    return out


# ---- 선생
TOPICS = ["self-introduction for a job", "cover letter: strengths and experience", "email to a company about an internship", "email to a teacher or professor", "email to a teammate about a deadline",
          "robot project report", "sensor and motor test log", "presentation about an AI project", "what I learned in a coding class", "team project and roles", "a problem I solved at work or in class", "future career plans",
          "diary: yesterday", "last weekend", "family and friends", "hobbies and sports", "school life", "travel", "food and cooking", "health and exercise", "shopping and prices", "opinion about technology", "comparing two products", "plans for next week"]
LEVEL = {"쉬움": "middle-school level, 5-10 words", "보통": "high-school to adult level, 8-18 words"}
SHAPE = ["past tense with yesterday / last week / two years ago / in 2023", "he/she/it/my friend/the robot + verb with -s, or doesn't", "a or an before a singular noun", "number word or many/several + plural noun", "There are … / The quality of the parts is …",
         "good at / interested in / responsible for / graduated from / arrived at / depends on", "on Monday / in March / in 2024 / at nine / for three years / by Friday", "want to / decided to / plan to / would like to + verb", "enjoy / finished / suggested + -ing, look forward to -ing, thank you for -ing",
         "can / will / should / didn't / doesn't + verb", "taller than / faster than / the easiest / the biggest", "interested / excited / surprised / boring / interesting / tired", "adverbs such as successfully, carefully, quickly, easily", "Although … , … / Because … , …",
         "information / advice / knowledge / equipment / research / feedback", "My friend and I … / gave me / with us / told him", "I am / she is / they are + adjective or -ing", "If it rains, we will … / If you send …, I will …"]
WRITE = """Write 20 different natural, fully CORRECT English sentences a Korean learner might write. Topic: {t}. Level: {lv}.
Every sentence must contain this pattern: {p}. One sentence each, no names of real companies or people, no contractions except don't/doesn't/didn't.
JSON only: {{"sentences": ["...", ...]}}"""
OPEN = """한국 학생이 "{t}" 글에서 흔히 하는 영어 실수를 15개 만들어. 수준: {lv}. 문장마다 실수는 하나. 어순, 빠진 낱말, 콩글리시, 낱말 잘못 고르기, 의문문 순서, 주어 되풀이처럼 다양하게.
까닭은 한국어 한 문장(60자 이내, 존댓말 -요)으로 쓰고 틀린 낱말이나 맞는 낱말을 큰따옴표로 짚어. 고친 문장은 꼭 필요한 만큼만 바꿔.
종류는 다음에서 하나: {k}
JSON으로만: {{"items": [{{"wrong": "...", "right": "...", "종류": "...", "말": "..."}}, ...]}}"""
FIXIT = """Correct the grammar mistakes in this sentence, changing as little as possible. If it is already correct, repeat it exactly.
Sentence: {s}
Answer with the sentence only."""


def read_log() -> dict:
    out = {}
    if LOG.exists():
        for x in LOG.read_text(encoding="utf-8").splitlines():
            try:
                j = json.loads(x)
            except json.JSONDecodeError:
                continue
            out[j["key"]] = j
    return out


def why_ok(say: str, *sents: str) -> bool:
    """까닭: 한국어이고, 한자가 없고, 문장(고친 것이나 틀린 것)에 있는 영어 낱말을 짚음."""
    words = set(re.findall(r"[a-z']+", " ".join(sents).lower()))
    return bool(re.search(r"[가-힣]{2}", say)) and not re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", say) and len(say) <= 110 and any(
        w in words or (len(w) > 3 and any(x.startswith(w[:4]) for x in words)) for w in re.findall(r"[a-z']+", say.lower()))


def fine(s: str) -> bool:
    return 3 <= len(s.split()) <= 24 and s[:1].isupper() and s[-1:] in ".?!" and not re.search(r"[^\x20-\x7e]", s) and len(re.findall(r"[.?!](?= |$)", s)) == 1


def cases(done, r) -> list[tuple[str, str, list]]:
    """(학생 문장, 바른 문장, 까닭들). 늘 같은 순서·같은 난수라 다시 돌려도 같음."""
    out, seen = [], {norm(q) for q, _, _ in tests()} | {norm(a) for _, A, _ in tests() for a in A}
    for key in sorted(k for k in done if k.startswith("w|")):
        for s in done[key]["items"]:
            if not fine(s) or norm(s) in seen:
                continue
            seen.add(norm(s))
            x = r.random()
            bad = spoil(s, r, 1 if x < .5 else 2 if x < .68 else 3) if x < .74 else None
            if bad and norm(bad[0]) not in seen:
                out.append((bad[0], s, bad[1]))
            elif x >= .74:
                out.append((s, s, []))
    for key in sorted(k for k in done if k.startswith("o|")):
        for w, s, k, say in done[key]["items"]:
            if fine(w) and fine(s) and norm(w) != norm(s) and norm(w) not in seen and norm(s) not in seen and k in KINDS and why_ok(say, w, s):
                seen |= {norm(w), norm(s)}
                out.append((w, s, [{"종류": k, "말": say}]))
    return out


def gen(args):
    from teacher import ask, first_json, load_teacher

    done = read_log()
    LOG.parent.mkdir(exist_ok=True)
    f = LOG.open("a", encoding="utf-8")

    def put(rec):
        done[rec["key"]] = rec
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()

    llm = load_teacher(args.teacher)
    jobs = [(f"w|{t}|{lv}|{i}", t, lv, i) for t in TOPICS[:args.topics] for lv in LEVEL for i in range(len(SHAPE))]
    jobs = [j for j in jobs if j[0] not in done]
    for s in range(0, len(jobs), args.chunk):
        part = jobs[s:s + args.chunk]
        for (key, *_), t in zip(part, ask(llm, [WRITE.format(t=t, lv=LEVEL[lv], p=SHAPE[i]) for _, t, lv, i in part], 1200, think=False)):
            put({"key": key, "items": [str(x).strip() for x in (first_json(t) or {}).get("sentences", []) if isinstance(x, str)]})
        print(f"바른 문장 {min(s + args.chunk, len(jobs))}/{len(jobs)}", flush=True)
    jobs = [(f"o|{t}|{lv}|{i}", t, lv) for t in TOPICS[:args.topics] for lv in LEVEL for i in range(args.open)]
    jobs = [j for j in jobs if j[0] not in done]
    for s in range(0, len(jobs), args.chunk):
        part = jobs[s:s + args.chunk]
        for (key, *_), t in zip(part, ask(llm, [OPEN.format(t=t, lv=LEVEL[lv], k=", ".join(KINDS)) for _, t, lv in part], 2200, think=False)):
            put({"key": key, "items": [[str(x.get(k, "")).strip() for k in ("wrong", "right", "종류", "말")] for x in (first_json(t) or {}).get("items", []) if isinstance(x, dict)]})
        print(f"다른 실수 {min(s + args.chunk, len(jobs))}/{len(jobs)}", flush=True)
    # 검사: 선생이 학생 문장만 보고 고친 것이 바른 문장과 같아야 씀 (바른 문장은 그대로 두어야 씀)
    todo = [(w, s) for w, s, _ in cases(done, random.Random(0)) if f"c|{w}" not in done]
    for s in range(0, len(todo), args.chunk * 4):
        part = todo[s:s + args.chunk * 4]
        for (w, g), t in zip(part, ask(llm, [FIXIT.format(s=w) for w, _ in part], 70, think=False)):
            put({"key": f"c|{w}", "ok": norm(t.strip().strip('"')) == norm(g)})
        print(f"검사 {min(s + args.chunk * 4, len(todo))}/{len(todo)}", flush=True)
    c = [v["ok"] for k, v in done.items() if k.startswith("c|")]
    print(f"쓸 수 있는 것 {sum(c)}/{len(c)}", flush=True)


def build(args):
    done, r = read_log(), random.Random(0)
    rows, k = [], Counter()
    for w, s, why in cases(done, random.Random(0)):
        if not done.get(f"c|{w}", {}).get("ok"):
            continue
        for x in why or [{"종류": "바름"}]:
            k[x["종류"]] += 1
        rows.append({"kind": "eng-fix", "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": w},
                                                     {"role": "assistant", "content": json.dumps({"고침": s if why else "", "까닭": why}, ensure_ascii=False)}]})
    if len(rows) < args.least:
        raise SystemExit(f"쓸 수 있는 문장이 {len(rows)}개뿐이라 멈춤 (적어도 {args.least}개)")
    r.shuffle(rows)
    TRAIN.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    print(f"{TRAIN}: {len(rows)}개 · " + ", ".join(f"{a} {b}" for a, b in k.most_common()), flush=True)


def judge(q, gold, kinds, out):
    """(맞음, 종류 맞음, 까닭 괜찮음, 읽은 것)."""
    try:
        j = json.loads(out)
        fix, why = str(j.get("고침", "")), [x for x in j.get("까닭", []) if isinstance(x, dict)]
    except (json.JSONDecodeError, AttributeError):
        return False, False, False, ("", [])
    ok = norm(fix) in {norm(a) for a in gold} if gold else (not fix.strip() or norm(fix) == norm(q))
    return ok, bool({x.get("종류") for x in why} & set(kinds)), bool(why) and all(why_ok(str(x.get("말", "")), q, fix) for x in why), (fix, why)


def score(args):
    from export import post, server

    gguf, lines, n = Path(args.gguf), [], Counter()
    with server(gguf, 8414) as url:
        for q, gold, kinds in tests():
            out = post(f"{url}/v1/chat/completions", {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}], "temperature": 0.0, "max_tokens": 260, "chat_template_kwargs": {"enable_thinking": False},
                                                      "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}})["choices"][0]["message"].get("content") or ""
            ok, k, w, (fix, why) = judge(q, gold, kinds, out)
            if gold:
                n["틀린"] += 1
                n["고침"] += ok
                n["종류"] += ok and k
                n["까닭"] += ok and w
            else:
                n["바른"] += 1
                n["잘못"] += not ok
            lines.append(f"- {'O' if ok else 'X'} {q} → {fix or '(그대로)'}" + ("" if ok else f" · 정답 {gold or '그대로'}") + "".join(f"\n  - [{x.get('종류')}] {x.get('말')}" for x in why))
    p = {"고침": 100 * n["고침"] / n["틀린"], "잘못 고침": 100 * n["잘못"] / n["바른"], "종류": 100 * n["종류"] / max(1, n["고침"]), "까닭": 100 * n["까닭"] / max(1, n["고침"])}
    good = all(p[k] <= v if k == "잘못 고침" else p[k] >= v for k, v in PASS.items())
    head = [f"## {gguf.name} · 영어 첨삭 시험", f"- 고침 정답: {p['고침']:.0f}% ({n['고침']}/{n['틀린']})", f"- 바른 문장을 잘못 고침: {p['잘못 고침']:.0f}% ({n['잘못']}/{n['바른']})",
            f"- 맞게 고친 것 중 종류 맞음 {p['종류']:.0f}%, 까닭이 한국어로 낱말을 짚음 {p['까닭']:.0f}%"]
    head.append("- 원본 기준점" if args.base else f"- 판정: {'합격 (까닭은 읽어 보고)' if good else '불합격'} (고침 {PASS['고침']}% 이상, 잘못 고침 {PASS['잘못 고침']}% 이하, 종류 {PASS['종류']}% 이상, 까닭 {PASS['까닭']}% 이상)")
    d = HERE.parent / "results-general"
    d.mkdir(exist_ok=True)
    (d / f"eng-fix-{gguf.stem}.md").write_text("\n".join(head + [""] + lines) + "\n", encoding="utf-8")
    print("\n".join(head), flush=True)
    print("\n".join(x for x, (_, a, _) in zip(lines, tests()) if a or x.startswith("- X")), flush=True)      # 까닭은 눈으로도 봄 (원본과 나란히)


WEB = HERE.parent / "release" / "space-themaker" / "eng-fix.json"


def web(args):
    """체험 페이지가 쓰는 시스템 글(학습 때와 글자까지 같게)·스키마 (eng-fix.json)."""
    WEB.write_text(json.dumps({"system": SYSTEM, "schema": SCHEMA}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(WEB)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("gen")
    s.add_argument("--teacher")
    s.add_argument("--topics", type=int, default=len(TOPICS))
    s.add_argument("--open", type=int, default=6)
    s.add_argument("--chunk", type=int, default=256)
    s = sub.add_parser("build")
    s.add_argument("--least", type=int, default=6000)
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--base", action="store_true")
    sub.add_parser("web")
    a = p.parse_args()
    {"gen": gen, "build": build, "score": score, "web": web}[a.cmd](a)


if __name__ == "__main__":
    main()
