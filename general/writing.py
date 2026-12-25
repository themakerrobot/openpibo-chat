"""영작 연습 (체험 페이지 web/용, 0.8B·2B): 한국어 문장과 모범답을 앱이 내고, 학생이 쓴 영어가 뜻·문법에 맞는지 보고 고침과 까닭(한국어)을 줌.

    한국어: 우리는 다음 주에 회의가 있다. / 모범답: We have a meeting next week. / 학생: We have a meeting last week.
    → {"맞음": false, "고침": "We have a meeting next week.", "까닭": [{"종류": "때", "말": "\\"다음 주\\"라고 했으니 …"}]}
    모범답과 표현이 달라도 뜻이 같고 문법이 맞으면 {"맞음": true, "고침": "", "까닭": []}

자료: 선생이 한국어·모범답·다른 맞는 답·조각 짝을 씀 → 맞는 답은 그대로, 틀린 답은 규칙으로 만듦
      (문법은 eng_fix.py의 규칙, 뜻은 이 파일의 규칙. 까닭도 규칙이 만들어 정확함) → 선생이 O·X로 다시 판정해 같은 것만 남김
시험: general/writing-test.txt 틀린 답 60 + 맞는 답 40 (직접 씀, 학습에서 뺌)
원본 0.8B는 (예시를 준 25문항) 틀린 답 15개 중 5개만 잡음. 뜻이 틀린 답과 문법이 틀린 답을 그냥 맞다고 함
합격 (미리 정함): 틀린 답을 틀렸다고 함 90% 이상, 맞게 고침 85% 이상, 맞는 답을 맞다고 함 90% 이상, 맞게 고친 것 중 종류 맞음 85% 이상
      + 맞게 고친 것의 까닭을 모두 읽어 맞는 설명이 90% 이상 (로그에 다 찍음)

    python general/writing.py score --gguf … | gen | build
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
sys.path[:0] = [str(HERE), str(HERE.parent)]
import eng_fix as ef  # noqa: E402

TEST = HERE / "writing-test.txt"
LOG = HERE.parent / "data" / "writing-log.jsonl"
TRAIN = HERE.parent / "data" / "writing.jsonl"
PASS = {"잡음": 90, "고침": 85, "인정": 90, "종류": 85}
MEAN = ["때", "부정", "사람", "개수", "낱말", "빠진 말"]
KINDS = MEAN + ef.KINDS[:-1]
SYSTEM = ("너는 영작 선생님이야. 한국어 문장을 학생이 영어로 옮긴 답을 봐. 모범답과 표현이 달라도 뜻이 같고 문법이 맞으면 맞은 답이야. "
          "틀렸으면 틀린 곳만 고치고 까닭을 한국어로 짧게 설명해.\n"
          f"종류: {', '.join(KINDS)}\n"
          'JSON으로만 답해: {"맞음": true나 false, "고침": "고친 문장 (맞으면 빈 글)", "까닭": [{"종류": "…", "말": "…"}]}')
SCHEMA = {"type": "object", "properties": {"맞음": {"type": "boolean"}, "고침": {"type": "string"}, "까닭": {"type": "array", "maxItems": 4, "items": {
    "type": "object", "properties": {"종류": {"enum": KINDS}, "말": {"type": "string"}}, "required": ["종류", "말"]}}}, "required": ["맞음", "고침", "까닭"]}


def user(ko: str, ref: str, said: str) -> str:
    return f"한국어: {ko}\n모범답: {ref}\n학생: {said}"


# ---- 뜻 실수: (영어, 한국어에서 찾을 말들) 묶음. 같은 묶음 안의 다른 것으로 바꿈
def group(text: str) -> list[tuple[str, list[str]]]:
    return [(x.split("=")[0].strip(), x.split("=")[1].strip().split("/")) for x in text.strip().split(",")]


TIME = [group("yesterday=어제, today=오늘, tomorrow=내일"), group("last week=지난주/지난 주, next week=다음 주/다음주, this week=이번 주/이번주"),
        group("last month=지난달/지난 달, next month=다음 달/다음달, this month=이번 달"), group("last year=작년/지난해, next year=내년, this year=올해"),
        group("this morning=오늘 아침, this afternoon=오늘 오후, tonight=오늘 밤/오늘 저녁"), group("in the morning=아침에/오전에, in the evening=저녁에, in the afternoon=오후에"),
        group("Monday=월요일, Tuesday=화요일, Wednesday=수요일, Thursday=목요일, Friday=금요일, Saturday=토요일, Sunday=일요일"),
        group("January=1월, February=2월, March=3월, April=4월, May=5월, June=6월, July=7월, August=8월, September=9월, October=10월, November=11월, December=12월"),
        group("spring=봄, summer=여름, fall=가을, winter=겨울")]
CLOCK = group("one=한 시, two=두 시, three=세 시, four=네 시, five=다섯 시, six=여섯 시, seven=일곱 시, eight=여덟 시, nine=아홉 시, ten=열 시, eleven=열한 시, noon=정오")
NUM = group("two=두 /둘/2, three=세 /셋/3, four=네 /넷/4, five=다섯/5, six=여섯/6, seven=일곱/7, eight=여덟/8, nine=아홉/9, ten=열 /10, twenty=스무/20, thirty=서른/30")
WORD = [group(x) for x in """apples=사과, oranges=오렌지, bananas=바나나, grapes=포도, strawberries=딸기
bread=빵, rice=밥/쌀, pizza=피자, pasta=파스타, chicken=닭/치킨, soup=수프/국, salad=샐러드, cake=케이크, sandwich=샌드위치
milk=우유, water=물, coffee=커피, tea=차, juice=주스
dog=개/강아지, cat=고양이, bird=새, rabbit=토끼, horse=말
dogs=개/강아지, cats=고양이, birds=새, rabbits=토끼, horses=말
red=빨간/빨강, blue=파란/파랑, green=초록/녹색, yellow=노란/노랑, black=검은/검정/까만, white=하얀/흰
school=학교, library=도서관, park=공원, hospital=병원, bank=은행, museum=박물관, restaurant=식당, station=역, airport=공항, office=사무실, store=가게, factory=공장, gym=체육관
doctor=의사, teacher=선생님/교사, nurse=간호사, engineer=기술자/엔지니어, designer=디자이너, chef=요리사, scientist=과학자, writer=작가
bus=버스, train=기차, car=자동차/차, bike=자전거, subway=지하철, plane=비행기, taxi=택시
soccer=축구, baseball=야구, basketball=농구, tennis=테니스
math=수학, science=과학, history=역사, English=영어, music=음악, art=미술
piano=피아노, guitar=기타, violin=바이올린, drums=드럼
Seoul=서울, Busan=부산, Daegu=대구, Incheon=인천, Jeju=제주, Daejeon=대전
rains=비, snows=눈
rained=비, snowed=눈
sensor=센서, motor=모터, camera=카메라, battery=배터리, wheel=바퀴, screen=화면
sensors=센서, motors=모터, cameras=카메라, batteries=배터리, wheels=바퀴
book=책, movie=영화, letter=편지, song=노래, report=보고서, email=이메일/메일
chair=의자, desk=책상, bed=침대, table=탁자/식탁, box=상자
mother=어머니/엄마, father=아버지/아빠, brother=형/오빠/남동생/동생, sister=누나/언니/여동생/동생, friend=친구, grandmother=할머니, grandfather=할아버지
under=아래/밑, in front of=앞, behind=뒤, next to=옆, between=사이
always=항상/늘/언제나, often=자주/종종, sometimes=가끔/때때로, never=절대/전혀/결코, usually=보통/대개""".split("\n")]
OPP = [x.split("=") for x in """open=열=close=닫,opened=열=closed=닫,opens=열=closes=닫,buy=사=sell=팔,bought=샀=sold=팔,expensive=비싸=cheap=싸,expensive=비싼=cheap=싼,cheap=싸=expensive=비싸,cheap=싼=expensive=비싼,easy=쉬=difficult=어려,easy=쉽=difficult=어렵
difficult=어려=easy=쉬,difficult=어렵=easy=쉽,hot=뜨거=cold=차가,hot=더=cold=추,cold=추=hot=더,cold=차가=hot=뜨거,big=큰=small=작은,big=크=small=작,small=작은=big=큰,small=작=big=크,fast=빠르=slow=느리,slow=느리=fast=빠르,fast=빨리=slowly=천천히,quickly=빨리=slowly=천천히,slowly=천천히=quickly=빨리
heavy=무거=light=가벼,light=가벼=heavy=무거,heavy=무겁=light=가볍,long=긴=short=짧은,short=짧은=long=긴,new=새 =old=오래된,new=새로운=old=오래된,old=오래된=new=새로운,happy=행복=sad=슬,sad=슬=happy=행복,happy=기쁘=sad=슬프,early=일찍=late=늦게,late=늦게=early=일찍,won=이겼=lost=졌,win=이기=lose=지
like=좋아=hate=싫어,likes=좋아=hates=싫어,before=전에=after=후에,after=후에=before=전에,after=뒤에=before=전에,start=시작=finish=끝,starts=시작=ends=끝,started=시작=finished=끝,finished=끝=started=시작,finish=끝=start=시작,arrived=도착=left=떠났,left=떠났=arrived=도착
faster=빠=slower=느,slower=느=faster=빠,bigger=크=smaller=작,smaller=작=bigger=크,taller=크=shorter=작,cheaper=싸=more expensive=비싸,easier=쉽=harder=어렵,heavier=무겁=lighter=가볍,lighter=가볍=heavier=무겁,older=많=younger=어리,better=좋=worse=나쁘,more=더 많=less=더 적
remember=기억=forget=잊,forgot=잊=remembered=기억,forgot=잃=remembered=기억,turn on=켜=turn off=끄,turn off=끄=turn on=켜,turned on=켰=turned off=껐,turned off=껐=turned on=켰,left=왼=right=오른,right=오른=left=왼,inside=안=outside=밖,outside=밖=inside=안""".replace("\n", ",").split(",")]
PRON = [("He", "She", ["그는", "그가"]), ("She", "He", ["그녀"]), ("he", "she", ["그는", "그가"]), ("she", "he", ["그녀"]), ("his", "her", ["그의"]), ("his", "her", ["그는", "그가"]), ("her", "his", ["그녀"]),
        ("We", "They", ["우리"]), ("They", "We", ["그들"]), ("we", "they", ["우리"]), ("they", "we", ["그들"]), ("our", "their", ["우리"]), ("their", "our", ["그들"]), ("my", "your", ["나의", "내 ", "제 ", "나는", "저는"]), ("your", "my", ["너의", "당신의", "네 ", "너는"])]
NEGKO = re.compile(r"않|안 |못|아니|없|말(?:아|지|라)|마세요|마라")


def has_ko(ko: str, ws) -> str:
    return next((w.strip() for w in ws if re.search(rf"(?:^|\s){re.escape(w)}" if w[0] not in "0123456789" else rf"(?<!\d){re.escape(w)}(?!\d)", ko + " ")), "")


def spans(ko: str, s: str, chunks=()) -> list[tuple[str, int, int, str, str]]:
    """맞는 영어 문장에서 뜻이 틀리게 바꿀 수 있는 자리: (종류, 처음, 끝, 틀린 글, 까닭)."""
    o = []

    def swaps(kind, g, extra=""):
        for en, kos in g:
            if en not in s:                             # 거의 다 여기서 걸러짐 (정규식은 느림)
                continue
            k = has_ko(ko, kos)
            hits = list(re.finditer(rf"\b{re.escape(en)}\b{extra}", s))
            if k and len(hits) == 1:
                for en2, kos2 in g:
                    if en2 != en and not re.search(rf"\b{re.escape(en2)}\b", s) and not set(kos) & set(kos2):
                        a = hits[0].start()
                        if re.search(r"\b(a|an) $", s[:a]) and (en2[0].lower() in "aeiou") != (en[0].lower() in "aeiou"):
                            continue                    # a/an까지 바뀌는 자리는 뺌
                        o.append((kind, a, a + len(en), en2, f'"{en2}" 말은 "{kos2[0].strip()}" 뜻이에요. "{k}" 뜻의 "{en}" 말을 써야 해요.'))
    for g in TIME:
        swaps("때", g)
    swaps("때", CLOCK, r"(?! (?:days|years|weeks|hours|months|people|\w+s)\b)")
    if not re.search(r"\bat (?:one|two|three|four|five|six|seven|eight|nine|ten)\b", s):
        swaps("개수", NUM)
    for g in WORD:
        swaps("낱말", g)
    for a, ka, b, kb in OPP:
        if a not in s:
            continue
        hits = list(re.finditer(rf"\b{re.escape(a)}\b", s))
        if len(hits) == 1 and ka in ko and not NEGKO.search(ko):
            if re.search(r"\b(a|an) $", s[:hits[0].start()]) and (b[0] in "aeiou") != (a[0] in "aeiou"):
                continue
            o.append(("낱말", *hits[0].span(), b, f'"{b}" 말은 한국어 문장과 반대 뜻이에요. "{a}" 말을 써야 해요.'))
    for a, b, kos in PRON:
        if a not in s:
            continue
        hits = list(re.finditer(rf"\b{a}\b", s))
        k = has_ko(ko, kos)
        if k and len(hits) == 1 and not (a == "her" and not re.match(r" \w+", s[hits[0].end():])):
            o.append(("사람", *hits[0].span(), b, f'한국어에서 말하는 사람은 "{k}" 쪽이라 "{b}" 말이 아니라 "{a}" 말을 써요.'))
    V = ef.alt(dict.fromkeys(ef.VERBS))
    if NEGKO.search(ko):
        why = '한국어가 부정하는 뜻이라 "{0}"처럼 부정하는 말이 있어야 해요.'
        for m in re.finditer(rf"\b(do not|does not|did not|don't|doesn't|didn't) {V}\b", s):
            v = {"do": lambda x: x, "does": ef.third, "did": ef.past}[re.match(r"does|did|do", m[1])[0]](m[2])
            if m.start() and re.search(r"[A-Za-z] $", s[:m.start()]):
                o.append(("부정", *m.span(), v, why.format(m[0])))
        for m in re.finditer(r"\b(is|are|am|was|were|can|could|will|would|should|must|has|have) not\b", s):
            o.append(("부정", *m.span(), m[1], why.format(m[0])))
        for m in re.finditer(r"\b(isn't|aren't|wasn't|weren't|can't|cannot|couldn't|won't|shouldn't|hasn't|haven't)\b", s):
            v = {"can't": "can", "cannot": "can", "won't": "will"}.get(m[1], m[1][:-3])
            o.append(("부정", *m.span(), v, why.format(m[0])))
    else:
        why = '한국어에는 부정하는 말이 없어서 "{0}" 부분을 쓰지 않아요.'
        for m in re.finditer(r"\b(He|She|It|My \w+|The \w+|I|We|They) (is|are|am|was|were|can|will|should)\b(?! not)", s):
            o.append(("부정", *m.span(2), f"{m[2]} not", why.format("not")))
        for m in re.finditer(rf"\b(He|She|It|My \w+|The \w+) {ef.alt(ef.THIRD)}\b", s):
            if m[2] != "has":
                o.append(("부정", *m.span(2), f"doesn't {ef.THIRD[m[2]]}", why.format("doesn't")))
        for m in re.finditer(rf"\b(I|We|They) {V}\b", s):
            if ef.past(m[2]) != m[2]:
                o.append(("부정", *m.span(2), f"don't {m[2]}", why.format("don't")))
    for kc, ec in chunks:                               # 꾸미는 조각이 빠짐
        a = s.find(ec)
        if kc in ko and a > 0 and s.count(ec) == 1 and 1 <= len(ec.split()) <= 5 and re.match(
                r"(with|at|in|on|for|to|by|from|after|before|because|during|without|near|about|every|yesterday|today|tomorrow|last|next|very|really|always|often|together|carefully|quickly)\b", ec):
            b = a + len(ec)
            if s[b:b + 1] in ".?!, " and s[a - 1] == " ":
                o.append(("빠진 말", a - 1, b, "", f'한국어의 "{kc}" 부분이 빠졌어요. "{ec}" 말을 넣어야 해요.'))
    return [x for x in o if s[x[1]:x[2]] != x[3]]


def spoil(ko: str, s: str, r: random.Random, chunks=(), n: int = 1):
    """맞는 문장 → (틀린 문장, 까닭들). 뜻 실수 1개, n이 2면 문법 실수 하나 더. 넣을 곳이 없으면 None."""
    by = {}
    for x in spans(ko, s, chunks):
        by.setdefault(x[0], []).append(x)
    if not by:
        return None
    pick = [r.choice(by[r.choice(sorted(by))])]
    if n > 1:
        g = [x for x in ef.spans(s) if x[2] < pick[0][1] - 1 or pick[0][2] < x[1] - 1]
        if g:
            pick.append(r.choice(g))
    pick.sort(key=lambda x: x[1])
    t = s
    for _, a, b, w, _ in reversed(pick):
        t = t[:a] + w + t[b:]
    t = re.sub(r"\s+([.?!,])", r"\1", re.sub(r"\s+", " ", t)).strip()
    t = t[:1].upper() + t[1:]
    return (t, [{"종류": k, "말": why} for k, *_, why in pick]) if ef.norm(t) != ef.norm(s) else None


def tests() -> list[tuple[str, str, str, list[str], list[str]]]:
    """(한국어, 모범답, 학생 답, 맞는 고침들 — 맞는 답이면 빈 목록, 종류들)"""
    out = []
    for line in TEST.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            ko, ref, said, fix, k = (x.strip() for x in (line + " ").split("|"))
            kinds = [x.strip() for x in k.split(",") if x.strip()]
            out.append((ko, ref, said, [ref] + [x.strip() for x in fix.split(";") if x.strip()] if kinds else [], kinds))
    return out


# ---- 선생
TOPICS = ["일상생활", "학교와 공부", "가족과 친구", "취미와 운동", "음식과 요리", "여행과 길", "날씨와 계절", "쇼핑과 물건값", "건강", "주말과 휴일 계획", "동물과 자연", "집과 방 안의 물건",
          "자기소개와 경력", "회사 면접", "일 메일과 약속", "회의와 발표", "로봇 만들기", "센서와 모터 시험", "인공지능 프로젝트", "공장과 작업 안전"]
LEVEL = {"쉬움": "중학교 1~2학년 수준, 영어 4~8낱말", "보통": "고등학생·취업 준비 수준, 영어 7~14낱말"}
SHAPE = ["어제·지난주·작년처럼 지난 때", "내일·다음 주에 할 일 (will, going to)", "매일·자주·항상 하는 일 (He/She/It 주어 포함)", "부정문 (않는다, 못 한다, 아니다, 없다)", "개수가 나오는 문장 (두, 세, 네, 다섯 …)",
         "비교 (~보다 더, 가장 ~)", "장소와 자리 (~에서, ~ 위에, ~ 아래에, ~ 옆에)", "누구와·누구를 위해·무엇으로", "까닭과 조건 (~해서, ~하면, 비록 ~지만)", "~하고 싶다, ~해야 한다, ~할 수 있다",
         "~하는 것을 좋아한다·즐긴다·잘한다", "질문", "요일·시각·달·계절", "그는/그녀는/우리는/그들은 주어와 소유 (그의, 그녀의, 우리의)", "기간 (3년 동안) 과 마감 (금요일까지)", "반대말이 있는 낱말 (비싸다, 무겁다, 열다, 이기다, 늦게 …)"]
WRITE = """한국 학생의 영작 연습 문제를 12개 만들어. 주제: {t}. 수준: {lv}. 문제마다 꼭 들어갈 것: {p}.
문제마다 한국어 문장 하나(자연스러운 "~다" 또는 "~요/니다"), 뜻이 똑같은 모범답, 모범답과 표현이나 어순이 다르지만 뜻이 똑같고 문법이 맞는 답 2개, 그리고 모범답의 조각과 거기 맞는 한국어 조각을 2~4개 써.
한국어와 영어의 뜻이 정확히 같아야 해 (때, 사람, 개수, 부정까지). 실제 회사나 사람 이름은 쓰지 마.
JSON으로만: {{"items": [{{"ko": "나는 여동생과 공원에 갔다.", "en": "I went to the park with my sister.", "alts": ["My sister and I went to the park.", "I went to the park together with my sister."], "chunks": [["여동생과", "with my sister"], ["공원에", "to the park"]]}}, ...]}}"""
JUDGE = """한국어 문장을 학생이 영어로 옮겼어. 학생 답의 뜻이 한국어와 완전히 같고 (때, 사람, 개수, 부정, 빠진 말까지) 문법도 맞으면 O, 하나라도 다르거나 문법이 틀리면 X. 모범답과 표현이나 어순이 달라도 뜻이 같으면 O야.
한국어: {ko}
모범답: {ref}
학생: {said}
O나 X 한 글자로만 답해."""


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


def item_ok(x) -> bool:
    return (isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ("ko", "en")) and re.search(r"[가-힣]{2}", x["ko"]) is not None and not re.search(r"[A-Za-z\u4e00-\u9fff]{3,}", x["ko"])
            and 6 <= len(x["ko"]) <= 70 and ef.fine(x["en"]))


def cases(done, r) -> list[tuple[str, str, str, str, list]]:
    """(한국어, 모범답, 학생 답, 고침 — 맞으면 빈 글, 까닭들). 늘 같은 순서·같은 난수라 다시 돌려도 같음."""
    seen, out = set(), []
    for ko, ref, said, _, _ in tests():
        seen |= {re.sub(r"[\s.?!]", "", ko), ef.norm(ref), ef.norm(said)}
    for key in sorted(k for k in done if k.startswith("w|")):
        for x in done[key]["items"]:
            ko, ref = x["ko"].strip(), x["en"].strip()
            if not item_ok(x) or re.sub(r"[\s.?!]", "", ko) in seen or ef.norm(ref) in seen:
                continue
            seen |= {re.sub(r"[\s.?!]", "", ko), ef.norm(ref)}
            alts = [a.strip() for a in x.get("alts") or [] if isinstance(a, str) and ef.fine(a.strip()) and ef.norm(a) != ef.norm(ref) and ef.norm(a) not in seen]
            chunks = [(a.strip(), b.strip()) for c in x.get("chunks") or [] if isinstance(c, list) and len(c) == 2 and all(isinstance(q, str) and q.strip() for q in c) for a, b in [c]]
            for a in alts[:2]:                                # 표현이 다른 맞는 답
                out.append((ko, ref, a, "", []))
            if r.random() < .25:
                out.append((ko, ref, ref, "", []))
            used = set()
            for i in range(3):                                # 뜻 실수, 문법 실수, 섞인 것
                src = r.choice([ref, ref, *alts[:2]])
                bad = ef.spoil(src, r, 1 if r.random() < .8 else 2) if i == 1 else spoil(ko, src, r, chunks, 1 if i == 0 or r.random() < .5 else 2)
                if bad and ef.norm(bad[0]) not in used | seen | {ef.norm(a) for a in alts}:
                    used.add(ef.norm(bad[0]))
                    out.append((ko, ref, bad[0], src, bad[1]))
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
    jobs = [(f"w|{t}|{lv}|{i}|{n}", t, lv, i) for t in TOPICS[:args.topics] for lv in LEVEL for i in range(len(SHAPE)) for n in range(args.rounds)]
    jobs = [j for j in jobs if j[0] not in done]
    for s in range(0, len(jobs), args.chunk):
        part = jobs[s:s + args.chunk]
        for (key, *_), t in zip(part, ask(llm, [WRITE.format(t=t, lv=LEVEL[lv], p=SHAPE[i]) for _, t, lv, i in part], 2600, think=False)):
            put({"key": key, "items": [x for x in (first_json(t) or {}).get("items", []) if item_ok(x)]})
        print(f"문제 {min(s + args.chunk, len(jobs))}/{len(jobs)}", flush=True)
    todo = [c for c in cases(done, random.Random(0)) if f"c|{c[0]}|{c[2]}" not in done]
    for s in range(0, len(todo), args.chunk * 8):
        part = todo[s:s + args.chunk * 8]
        for (ko, ref, said, fix, _), t in zip(part, ask(llm, [JUDGE.format(ko=c[0], ref=c[1], said=c[2]) for c in part], 4, think=False)):
            put({"key": f"c|{ko}|{said}", "ok": t.strip()[:1].upper() == ("X" if fix else "O")})
        print(f"검사 {min(s + args.chunk * 8, len(todo))}/{len(todo)}", flush=True)
    c = [v["ok"] for k, v in done.items() if k.startswith("c|")]
    print(f"쓸 수 있는 것 {sum(c)}/{len(c)}", flush=True)


def build(args):
    done, r, rows, k = read_log(), random.Random(0), [], Counter()
    for ko, ref, said, fix, why in cases(done, random.Random(0)):
        if not done.get(f"c|{ko}|{said}", {}).get("ok"):
            continue
        for x in why or [{"종류": "맞음"}]:
            k[x["종류"]] += 1
        rows.append({"kind": "writing", "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(ko, ref, said)},
                                                     {"role": "assistant", "content": json.dumps({"맞음": not fix, "고침": fix, "까닭": why}, ensure_ascii=False)}]})
    if len(rows) < args.least:
        raise SystemExit(f"쓸 수 있는 것이 {len(rows)}개뿐이라 멈춤 (적어도 {args.least}개)")
    r.shuffle(rows)
    rows = rows[:args.most]
    TRAIN.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    print(f"{TRAIN}: {len(rows)}개 · " + ", ".join(f"{a} {b}" for a, b in k.most_common()), flush=True)


def judge(gold, kinds, out):
    """(판정 맞음, 고침 맞음, 종류 맞음, 읽은 것)."""
    try:
        j = json.loads(out)
        right, fix, why = j.get("맞음"), str(j.get("고침") or ""), [x for x in j.get("까닭") or [] if isinstance(x, dict)]
    except (json.JSONDecodeError, AttributeError):
        return False, False, False, (None, "", [])
    if not gold:
        return right is True, False, False, (right, fix, why)
    return right is False, right is False and ef.norm(fix) in {ef.norm(g) for g in gold}, bool({x.get("종류") for x in why} & set(kinds)), (right, fix, why)


def score(args):
    from export import post, server

    gguf, lines, n = Path(args.gguf), [], Counter()
    with server(gguf, 8415) as url:
        for ko, ref, said, gold, kinds in tests():
            out = post(f"{url}/v1/chat/completions", {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user(ko, ref, said)}], "temperature": 0.0, "max_tokens": 260,
                                                      "chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"schema": SCHEMA}}})["choices"][0]["message"].get("content") or ""
            v, x, k, (right, fix, why) = judge(gold, kinds, out)
            if gold:
                n["틀린"] += 1
                n["잡음"] += v
                n["고침"] += x
                n["종류"] += x and k
            else:
                n["맞는"] += 1
                n["인정"] += v
            good = x if gold else v
            lines.append(f"- {'O' if good else 'X'} {ko} | {said} → {'맞음' if right else fix or '(고침 없음)'}" + ("" if good else f" · 정답 {gold or '맞음'}") + "".join(f"\n  - [{y.get('종류')}] {y.get('말')}" for y in why))
    p = {"잡음": 100 * n["잡음"] / n["틀린"], "고침": 100 * n["고침"] / n["틀린"], "인정": 100 * n["인정"] / n["맞는"], "종류": 100 * n["종류"] / max(1, n["고침"])}
    good = all(p[k] >= v for k, v in PASS.items())
    head = [f"## {gguf.name} · 영작 연습 시험", f"- 틀린 답을 틀렸다고 함: {p['잡음']:.0f}% ({n['잡음']}/{n['틀린']}) · 맞게 고침: {p['고침']:.0f}% ({n['고침']}/{n['틀린']})",
            f"- 맞는 답을 맞다고 함: {p['인정']:.0f}% ({n['인정']}/{n['맞는']})", f"- 맞게 고친 것 중 종류 맞음: {p['종류']:.0f}%"]
    head.append("- 원본 기준점" if args.base else f"- 판정: {'합격 (까닭은 읽어 보고)' if good else '불합격'} (틀린 답 잡음 {PASS['잡음']}%, 고침 {PASS['고침']}%, 맞는 답 인정 {PASS['인정']}%, 종류 {PASS['종류']}% 이상)")
    d = HERE.parent / "results-general"
    d.mkdir(exist_ok=True)
    (d / f"writing-{gguf.stem}.md").write_text("\n".join(head + [""] + lines) + "\n", encoding="utf-8")
    print("\n".join(head), flush=True)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("gen")
    s.add_argument("--teacher")
    s.add_argument("--topics", type=int, default=len(TOPICS))
    s.add_argument("--rounds", type=int, default=1)
    s.add_argument("--chunk", type=int, default=256)
    s = sub.add_parser("build")
    s.add_argument("--least", type=int, default=8000)
    s.add_argument("--most", type=int, default=20000)
    s = sub.add_parser("score")
    s.add_argument("--gguf", required=True)
    s.add_argument("--base", action="store_true")
    a = p.parse_args()
    {"gen": gen, "build": build, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
