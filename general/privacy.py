"""themaker 개인정보 가리기 (한국어, 체험 페이지 web/용): 글에서 이름·주소·전화·번호를 찾아 가림. 글이 브라우저 밖으로 나가지 않음.

바탕: monologg/koelectra-small-v3-discriminator (Apache-2.0, 1,400만 개). 글을 쓰지 않고 글자 조각마다 표시만 함.
데이터: 이 파일에서 만듦 (지어낸 사람·번호를 이 파일에 직접 쓴 문장 틀에 끼움 → 정답이 저절로 정확함). 개인정보가 없는 글도 많이 섞음
  (우리 대화 데이터, 이름과 모양이 같은 낱말 "하늘색", 역사 인물, 가게 대표번호, 물건 값, 약속 시간).
모양이 정해진 것(전화, 주민번호, 이메일, 카드…)은 규칙(RULES)으로 한 번 더 잡음.
시험: general/privacy-test.txt (직접 씀, 학습 틀과 겹치지 않음. [[...]] 가 가려야 할 것)

    python general/privacy.py train --out runs/privacy      # CPU로도 됨
    python general/privacy.py score --model runs/privacy
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEST = HERE / "privacy-test.txt"
BASE = "monologg/koelectra-small-v3-discriminator"
KINDS = ["이름", "전화", "주소", "이메일", "주민·여권", "계좌·카드", "생일", "아이디·비번", "차번호", "기타번호"]
LABELS = ["O"] + [f"{p}-{k}" for k in KINDS for p in "BI"]

# ---- 재료 (모두 여기서 지어냄)
SUR = "김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민나진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용"
SUR2 = ["남궁", "황보", "선우", "제갈", "사공", "독고", "서문"]
G1 = "민서지예하수도윤시준현우재성은유주연채아태승영동건정혜경진소다나가라세상종병창희미보선원규찬호인기명광대용철순옥춘금말복일형석"
G2 = "준서윤우현진민영수연아은희정호훈빈원율하린솔경미숙자순옥철석환식규태혁성재범국남길복덕례주찬람온결슬"
PURE = ["하늘", "바다", "보라", "가람", "슬기", "이슬", "아름", "한별", "새봄", "나래", "초롱", "빛나", "샛별", "다솜", "가온", "소리", "버들", "단비", "해솔", "새롬", "한결", "마루", "누리", "라온", "별", "솔", "봄", "산", "준", "빈", "찬"]
FOREIGN = ["응우옌 티 란", "마이클 존슨", "에밀리", "왕웨이", "다나카 유키", "소피아 리", "제임스 박"]
SI = ["서울", "서울시", "서울특별시", "부산", "부산광역시", "대구", "대구시", "인천", "인천광역시", "광주", "광주광역시", "대전", "대전시", "울산", "세종시", "경기도", "경기", "강원도", "강원특별자치도", "충북", "충청남도", "전북", "전라남도", "경북", "경상남도", "제주", "제주특별자치도"]
GU = ("강서구 마포구 송파구 노원구 관악구 은평구 서대문구 성북구 중랑구 양천구 해운대구 수영구 사하구 달서구 수성구 남동구 연수구 부평구 유성구 동구 서구 남구 북구 중구 광산구 수원시 성남시 분당구 고양시 일산동구 "
      "용인시 기흥구 부천시 안산시 단원구 화성시 평택시 의정부시 파주시 김포시 광명시 춘천시 원주시 강릉시 속초시 청주시 흥덕구 충주시 천안시 서북구 아산시 전주시 완산구 익산시 군산시 목포시 여수시 순천시 포항시 경주시 구미시 안동시 창원시 "
      "성산구 진주시 김해시 거제시 제주시 서귀포시 양평군 가평군 홍천군 태안군 해남군").split()
RD = ["중앙", "새마을", "평화", "번영", "충무", "세종", "퇴계", "율곡", "한강", "동산", "은행나무", "벚꽃", "솔밭", "학교", "시청", "호수", "강변", "대학", "문화", "봉은사", "양재천", "월드컵", "백제", "신라", "가야", "무학", "당산", "연희", "금빛", "푸른"]
DONG = ["상도", "신림", "봉천", "합정", "서교", "연남", "성수", "자양", "길음", "수유", "방학", "화곡", "목", "신정", "구로", "가산", "사당", "방배", "서초", "역삼", "대치", "잠실", "문정", "거여", "우", "좌", "중", "대연", "용호", "범어", "만촌", "봉선", "수완", "노은", "정자", "야탑", "백석", "풍무"]
APT = ["래미안", "푸르지오", "자이", "힐스테이트", "롯데캐슬", "은하수마을", "현대아파트", "주공아파트", "삼성아파트", "한빛마을", "무지개아파트", "그린빌", "행복주택", "대림아파트", "우성아파트", "벽산아파트", "샛별마을", "목련아파트"]
BANK = ["국민", "신한", "우리", "하나", "농협", "기업", "카카오뱅크", "토스뱅크", "케이뱅크", "새마을금고", "우체국", "부산은행", "대구은행", "수협", "신협", "SC제일", "국민은행", "신한은행", "우리은행", "하나은행"]
HISTORY = ["세종대왕", "이순신", "장영실", "신사임당", "유관순", "안중근", "김구", "정약용", "허준", "윤동주", "광개토대왕", "율곡 이이", "퇴계 이황", "홍길동전", "아인슈타인", "베토벤", "에디슨", "나폴레옹", "심청전", "흥부와 놀부", "콩쥐", "뽀로로"]
KO = dict(zip("0123456789", "공일이삼사오육칠팔구"))
DOM = ["gmail.com", "naver.com", "daum.net", "hanmail.net", "kakao.com", "nate.com", "outlook.com", "company.co.kr", "school.go.kr", "univ.ac.kr", "icloud.com"]
EN = ["min", "jun", "seo", "ha", "yeon", "kim", "lee", "park", "sun", "moon", "blue", "happy", "love", "star", "choi", "jin", "won", "soo", "tiger", "cat", "sky", "rain", "coffee", "dev", "art", "lucky"]


def d(r, n):
    return "".join(r.choice("0123456789") for _ in range(n))


def given(r):
    k = r.random()
    return r.choice(PURE) if k < .16 else r.choice(G1) + r.choice(G2) if k < .97 else r.choice(G1 + G2)


def name(r):
    if r.random() < .03:
        return r.choice(FOREIGN)
    g = given(r)
    return (r.choice(SUR2) if r.random() < .04 else r.choice(SUR[:30] if r.random() < .75 else SUR)) + g


def batchim(w):
    c = w[-1]
    return "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0


def phone(r):
    a, b = r.choice(["010"] * 8 + ["011", "016", "070", "02", "031", "032", "042", "051", "053", "062", "064"]), d(r, 3 if r.random() < .15 else 4)
    c = d(r, 4)
    if r.random() < .05:
        return r.choice([" ", "-", ""]).join("".join(KO[x] for x in p) for p in (a, b, c))
    s = r.choice(["-", "-", "-", "-", " ", ".", ""])
    return r.choice([f"{a}{s}{b}{s}{c}"] * 6 + [f"({a}) {b}-{c}", f"+82 {a[1:]}-{b}-{c}", f"{b}-{c}"])


def address(r):
    k = r.random()
    head = r.choice([r.choice(SI) + " " + r.choice(GU), r.choice(GU), r.choice(SI) + " " + r.choice(GU) + " " + r.choice(DONG) + "동", ""])
    road = r.choice(RD) + r.choice(["로", "로", "길", f"로{r.randint(1, 60)}길", f"로 {r.randint(1, 30)}번길", "대로"]) + f" {r.randint(1, 480)}" + (f"-{r.randint(1, 40)}" if r.random() < .25 else "")
    lot = r.choice(DONG) + "동 " + f"{r.randint(1, 990)}" + (f"-{r.randint(1, 60)}" if r.random() < .6 else "") + r.choice(["번지", "", "번지"])
    unit = r.choice([f"{r.randint(101, 130)}동 {r.randint(1, 25)}0{r.randint(1, 8)}호", f"{r.randint(1, 19)}층", f"{r.randint(1, 6)}0{r.randint(1, 6)}호", "지하 1층", f"B0{r.randint(1, 4)}호", f"{r.randint(1, 5)}층 {r.randint(1, 5)}0{r.randint(1, 4)}호"])
    apt = r.choice(DONG + [""]) + r.choice(APT) + r.choice(["", " " + str(r.randint(1, 9)) + "단지"])
    core = road if k < .6 else lot if k < .82 else apt
    s = f"{head} {core}".strip()
    if k < .6 and r.random() < .25:
        s += " " + apt
    if core is apt or r.random() < .6:
        s += r.choice([" ", ", "]) + unit
    if r.random() < .08:
        s = f"({d(r, 5)}) " + s
    return s


def birth(r):
    y, m, x = r.randint(1938, 2022), r.randint(1, 12), r.randint(1, 28)
    return r.choice([f"{y}년 {m}월 {x}일", f"{y}.{m:02}.{x:02}", f"{y}-{m:02}-{x:02}", f"{y % 100:02}{m:02}{x:02}", f"{y % 100:02}년 {m}월 {x}일", f"{y}. {m}. {x}.", f"{y}년 {m}월 {x}일생", f"{y}/{m}/{x}"])


def rrn(r):
    y, m, x = r.randint(0, 99), r.randint(1, 12), r.randint(1, 28)
    s = f"{y:02}{m:02}{x:02}" + r.choice(["-", "-", "", " - "]) + r.choice("1234") + r.choice([d(r, 6), d(r, 6), "******"])
    return r.choice([s] * 5 + [r.choice("MSRG") + d(r, 8), r.choice("MSR") + d(r, 3) + r.choice("ABCDEF") + d(r, 4), f"{r.randint(11, 28)}-{d(r, 2)}-{d(r, 6)}-{d(r, 2)}"])


def account(r):
    if r.random() < .3:
        s = r.choice(["-", "-", " ", ""])
        return s.join(d(r, 4) for _ in range(4))
    n = r.choice(["-".join(d(r, k) for k in p) for p in ((3, 3, 6), (6, 2, 6), (3, 6, 2, 3), (4, 3, 6), (3, 4, 4, 2), (4, 2, 7), (3, 2, 6, 1))] + [d(r, r.randint(11, 14))])
    return r.choice([r.choice(BANK) + " " + n, n])


def ident(r):
    w = r.choice(EN) + r.choice(["", "_", ".", "", r.choice(EN)]) + r.choice(["", d(r, r.randint(1, 4)), r.choice(EN)])
    return w if len(w) > 4 else w + d(r, 3)


SLOT = {
    "이름": name, "전화": phone, "주소": address, "이메일": lambda r: ident(r).strip("._") + "@" + r.choice(DOM), "주민·여권": rrn, "계좌·카드": account, "생일": birth,
    "아이디·비번": lambda r: r.choice([ident(r), "@" + ident(r), d(r, r.choice([4, 6])) + r.choice(["", "", "*", "#"]), ident(r) + r.choice("!@#$") + d(r, 2)]),
    "차번호": lambda r: r.choice(["", "", "", r.choice(["서울", "경기", "부산"]) + " "]) + d(r, r.choice([2, 3])) + r.choice("가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주하허호") + r.choice([" ", ""]) + d(r, 4),
    "기타번호": lambda r: r.choice([r.choice("ABCDEFGHKLPST") + r.choice("ABCDEFGHKLPST0123") + r.choice(["-", ""]) + d(r, r.randint(4, 8)), d(r, 4) + "-" + d(r, r.randint(4, 7)), f"{r.randint(20, 223)}.{r.randint(0, 255)}.{r.randint(0, 255)}.{r.randint(1, 254)}", d(r, r.randint(7, 12))]),
}
# {이름}: 성까지, {부름}: 이름만 (지우, 하늘이), 나머지는 갈래 이름. 뒤의 (은/는) 꼴은 받침에 맞춤
P = """{이름}(이에요/예요).
저는 {이름}(이라고/라고) 합니다.
{이름} 드림
보내는 사람: {이름} / 받는 사람: {이름}
{이름} 님 안녕하세요.
{이름}님께서 신청하신 건이 접수되었습니다.
{이름}(이/가) 어제 그만뒀대.
{이름}(은/는) 오늘 못 온다고 했어요.
{이름}(을/를) 찾습니다.
{이름}(과/와) {이름}(이/가) 같은 조예요.
{이름}, {이름}, {이름} 참석
{이름} 부장님이 결재하셨어요.
{이름} 주임한테 물어보세요.
팀장 {이름}, 차장 {이름}, 사원 {이름}
{부름}(아/야) 밥 먹어!
{부름}(이가/가) 울어요.
우리 {부름}(이는/는) 일곱 살이에요.
{부름}(이한테/한테) 전해 줘.
{부름} 엄마예요.
{부름}(이랑/랑) 놀이터에서 놀았어요.
어제 {부름}(이/) 생일이었어.
{이름} 어린이가 상을 받았습니다.
{이름} 교수님 연구실로 와 주세요.
{이름} 원장 진료는 예약하셔야 합니다.
신청인 {이름}, 보호자 {이름}
고객명: {이름}
성명 {이름} 연락처 {전화}
이름: {이름}
이름은 {이름}, 나이는 서른둘입니다.
{이름} {전화}
{이름} ({전화})
제 번호는 {전화}(이에요/예요).
{전화}(으로/로) 연락 주세요.
전화 {전화}, 팩스 {전화}
휴대폰: {전화}
급하면 {전화} 여기로 걸어.
{전화} 이 번호 누구야?
부재중 전화 {전화}
문자는 {전화}(으로/로) 남겨 주시면 됩니다. {이름}
비상 연락망: {이름} {전화}, {이름} {전화}
{주소}
주소: {주소}
배송지는 {주소}입니다.
{주소}(으로/로) 이사했어요.
{주소}에 살아요.
저희 집은 {주소}이고 벨은 고장 났어요.
받는 곳 {주소} {이름} {전화}
{이름}, {주소}, {전화}
{주소}에서 화재 신고가 들어왔습니다.
기사님 {주소} 앞으로 와 주세요.
본적 {주소}
{이메일}
이메일: {이메일}
자료는 {이메일}(으로/로) 보내 주세요.
{이름} <{이메일}>
{이메일} 계정이 잠겼습니다.
회신은 {이메일} 또는 {전화}
주민등록번호 {주민·여권}
주민번호는 {주민·여권}입니다.
{이름} {주민·여권}
{이름}({주민·여권})
여권 {주민·여권} 만료 예정
운전면허 {주민·여권}
외국인등록번호: {주민·여권}
성명: {이름}, 주민등록번호: {주민·여권}, 주소: {주소}
{계좌·카드} {이름}
계좌번호 {계좌·카드}
{계좌·카드}(으로/로) 입금해 주세요.
환불 계좌: {계좌·카드} (예금주 {이름})
회비는 {계좌·카드} {이름} 앞으로 보내 주세요.
카드번호 {계좌·카드} 승인되었습니다.
{계좌·카드} 여기로 5만 원 이체했어.
자동이체 {계좌·카드} 매달 25일
생년월일 {생일}
생년월일: {생일} / 성별: 여
{이름} {생일}
{이름}, {생일}생, 남
{생일}에 태어났습니다.
제 생일은 {생일}(이에요/예요).
출생 {생일}
환자 {이름} ({생일})
아이디 {아이디·비번}
아이디는 {아이디·비번}, 비밀번호는 {아이디·비번}입니다.
ID: {아이디·비번} PW: {아이디·비번}
비번 {아이디·비번}
현관 비밀번호 {아이디·비번} 누르고 들어오세요.
와이파이 비밀번호는 {아이디·비번}(이에요/예요).
인스타 {아이디·비번} 팔로우해 주세요.
카톡 {아이디·비번}(으로/로) 주세요.
공동 현관은 {아이디·비번}(이고/고) 집은 3층이에요.
{차번호}
차량번호 {차번호}
{차번호} 차 빼 주세요.
{차번호} 흰색 승용차가 신호를 어겼습니다.
주차 등록: {차번호} {이름}
제 차는 {차번호}(이에요/예요).
학번 {기타번호} {이름}
사원번호 {기타번호}
환자번호 {기타번호}
계약번호 {기타번호} 건으로 문의드립니다.
회원번호는 {기타번호}입니다.
접속 IP {기타번호}
군번 {기타번호}
운송장 {기타번호} {이름}
{이름} 고객님의 회원번호 {기타번호}(이/가) 발급되었습니다.
{이름} / {생일} / {전화} / {주소}
가해 차량 {차번호}, 운전자 {이름}, 연락처 {전화}
수신 {이름} {주소}
안녕하세요 {이름}입니다. {전화}(으로/로) 전화 부탁드려요.
어제 통화한 {이름}(이에요/예요). 메일 {이메일}(으로/로) 견적 보내 주세요.
{이름} 씨가 {주소}(으로/로) 물건을 받고 싶대요.
{이름} 씨 전화번호가 {전화} 맞나요?
{이름}한테 {전화}(으로/로) 전화해서 {주소} 맞는지 물어봐.""".split("\n")
# 가리면 안 되는 글 ({n}: 수, {역사}: 역사 인물)
N = """{역사} 이야기를 읽었어요.
{역사}(은/는) 어떤 사람이에요?
학교에서 {역사}(을/를) 배웠다.
대표번호 1{k}-{n4}로 전화하세요.
고객센터 1{k}-{n4} (평일 9시~6시)
상담 전화 080-{n3}-{n4}
신고는 112, 화재는 119입니다.
사업자등록번호 {n3}-{n2}-{n5}
{n2},{n3}원입니다.
모두 {n2}만 {n1}천 원이에요.
{n1}월 {n2}일 {n1}시에 만나요.
{y}년 {n1}월 {n2}일 회의록
{y}.{n2}.{n2} 공지
오후 {n1}시 {n2}분 출발, {n1}번 승강장
{역}역 {n1}번 출구에서 봐.
{역}역에서 {역}역까지 {n2}분 걸려요.
서울에서 부산까지 KTX로 갔다.
서울 날씨가 어때요?
제주도 여행 가고 싶다.
{구}청에 문의하세요.
{구} 맛집 추천해 줘.
하늘색 원피스가 예뻐요.
보라색 꽃이 피었다.
바다가 보이는 카페에 갔어요.
이슬비가 내린다.
새봄맞이 할인 행사
하늘이 맑고 바람이 솔솔 불어요.
별이 빛나는 밤이에요.
산에 올라가면 마루금이 보여요.
민들레가 피었어요.
고객님 주문이 완료되었습니다.
선생님 질문 있어요!
담당자가 곧 연락드리겠습니다.
어머니가 전화하셨어요.
과장님은 외근 중이십니다.
주민번호 뒷자리는 적지 마세요.
비밀번호를 잊어버렸어요.
주소를 알려 주세요.
이름이 뭐예요?
전화번호를 바꿨어요.
계좌번호 보내 줘.
생일 축하해!
이메일로 보내 주세요.
주문번호를 확인해 주세요.
{n3}번 버스 타면 돼요.
{n1}층 {n1}번 회의실
우유 {n1}개, 달걀 {n2}개
키 {n3}cm 몸무게 {n2}kg
버전 {n1}.{n1}.{n1}로 업데이트하세요.
점수는 {n2}점, 등수는 {n1}등
{n4}년에 지어진 건물
전체 {n5}명 중 {n4}명 참여
삼성전자 {n5}원, 현대차 {n5}원
네이버 지도에서 찾아봐.
스타벅스 {역}점에서 기다릴게.
{역}동에 새로 생긴 빵집 가 봤어?
{구} 인구는 {n2}만 명이다.""".split("\n")
STN = ["강남", "홍대입구", "신촌", "잠실", "사당", "종로3가", "시청", "왕십리", "건대입구", "수원", "부평", "서면", "동대구", "신림", "합정", "여의도"]


def josa(t: str) -> str:
    """앞말에 맞춰 (은/는) 고르기."""
    def f(m):
        a, b, prev = m[1], m[2], t2[:m.start()].rstrip("\x02")
        if not prev:
            return b
        c = prev[-1]
        fin = batchim(c) if "가" <= c <= "힣" else c in "013678lmnLMNR"
        if a == "으로":
            return b if (not fin or ("가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 == 8) or c in "17l8") else a
        return a if fin else b
    t2 = t
    while True:
        m = re.search(r"\(([^()/\d]{0,4})/([^()/\d]{0,4})\)", t2)
        if not m:
            return t2
        t2 = t2[:m.start()] + f(m) + t2[m.end():]


def fill(p: str, r) -> str:
    """틀 → \x01갈래번호\x03글\x02 로 표시한 글."""
    def one(m):
        k = m[1]
        if k == "부름":
            return f"\x010\x03{given(r)}\x02"
        return f"\x01{KINDS.index(k)}\x03{SLOT[k](r)}\x02"
    return josa(re.sub(r"\{([^{}]+)\}", one, p))


def plain(r) -> str:
    n = lambda k: r.choice("123456789") + d(r, k - 1)   # noqa: E731
    t = r.choice(N).replace("{역사}", r.choice(HISTORY)).replace("{k}", r.choice(["588", "577", "544", "566", "600", "644", "670", "899"])).replace("{y}", str(r.randint(2015, 2030)))
    t = re.sub(r"\{역\}", lambda m: r.choice(STN), t).replace("{구}", r.choice(GU))
    return josa(re.sub(r"\{n(\d)\}", lambda m: n(int(m[1])), t))


_chat: list[str] = []


def chat(r) -> str:
    if not _chat:
        for line in (ROOT / "dataset" / "themaker-ko-chat.jsonl").read_text(encoding="utf-8").splitlines():
            _chat.extend(m["content"] for m in json.loads(line)["messages"] if m["role"] != "system" and m.get("content") and len(m["content"]) < 120)
    return r.choice(_chat)


def sample(r) -> tuple[str, list[tuple[int, int, int]]]:
    """(글, [(시작, 끝, 갈래)])."""
    parts = []
    for _ in range(r.choice([1, 1, 2, 2, 3, 4])):
        k = r.random()
        parts.append(fill(r.choice(P), r) if k < .62 else plain(r) if k < .84 else chat(r))
    raw = r.choice([" ", " ", "\n"]).join(parts)
    if r.random() < .15:
        raw = raw.replace(".", "")
    out, spans, i = "", [], 0
    for m in re.finditer("\x01(\\d+)\x03(.*?)\x02", raw, re.S):
        out += raw[i:m.start()]
        spans.append((len(out), len(out) + len(m[2]), int(m[1])))
        out += m[2]
        i = m.end()
    return out + raw[i:], spans


# ---- 규칙: 모양이 정해진 것
RULES = [("이메일", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"),
         ("주민·여권", r"(?<!\d)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\s?-\s?[1-8](?:\d{6}|\*{6})(?!\d)"),
         ("전화", r"(?<![\d-])(?:\+82[ -]?)?0?1[016789][ .-]?\d{3,4}[ .-]?\d{4}(?![\d-])"),
         ("전화", r"(?<![\d-])0(?:2|[3-6]\d|70)[ .)-]{1,2}\d{3,4}[ .-]\d{4}(?![\d-])"),
         ("계좌·카드", r"(?<![\d-])\d{4}[ -]\d{4}[ -]\d{4}[ -]\d{4}(?![\d-])")]


def merge(text: str, spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """모델이 찾은 것 + 규칙으로 찾은 것 (겹치면 합침), 앞뒤 빈칸·문장부호는 뺌."""
    out = []
    for k, p in RULES:
        spans = spans + [(m.start(), m.end(), k) for m in re.finditer(p, text)]
    for a, b, k in sorted(spans):
        while a < b and text[a] in " \n,.:;":
            a += 1
        while a < b and text[b - 1] in " \n,.:;":
            b -= 1
        if a >= b:
            continue
        if out and a < out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]), out[-1][2])
        else:
            out.append((a, b, k))
    return out


# ---- 학습·시험
def encode(tok, rows, n=160):
    import torch

    x = tok([t for t, _ in rows], truncation=True, max_length=n, padding=True, return_offsets_mapping=True, return_tensors="pt")
    y = torch.full(x["input_ids"].shape, -100)
    for i, (_, sp) in enumerate(rows):
        for j, (a, b) in enumerate(x["offset_mapping"][i].tolist()):
            if a == b:
                continue
            y[i, j] = 0
            for s, e, k in sp:
                if a < e and b > s:
                    y[i, j] = 1 + 2 * k + (a > s)
    x.pop("offset_mapping")
    return x, y


def find(tok, model, text: str) -> list[tuple[int, int, str]]:
    import torch

    x = tok(text, truncation=True, max_length=512, return_offsets_mapping=True, return_tensors="pt")
    off = x.pop("offset_mapping")[0].tolist()
    with torch.no_grad():
        y = model(**x).logits[0].argmax(-1).tolist()
    out = []
    for (a, b), l in zip(off, y):
        if a == b or l == 0:
            continue
        k = KINDS[(l - 1) // 2]
        if out and out[-1][2] == k and l % 2 == 0 and a - out[-1][1] <= 2:
            out[-1] = (out[-1][0], b, k)
        else:
            out.append((a, b, k))
    return out


def tests() -> list[tuple[str, list[tuple[int, int]]]]:
    out = []
    for line in TEST.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        t, sp = "", []
        for i, p in enumerate(re.split(r"\[\[(.+?)\]\]", line)):
            if i % 2:
                sp.append((len(t), len(t) + len(p)))
            t += p
        out.append((t, sp))
    return out


def grade(pred: list[list[tuple]]) -> dict:
    """놓침: 가려야 할 것 하나에서 글자의 20% 넘게 드러난 것. 잘못 가림: 안 가려도 되는 글자를 가린 비율."""
    miss = n = over = safe = 0
    note = []
    for (t, gold), pr in zip(tests(), pred):
        m = [any(p[0] <= i < p[1] for p in pr) for i in range(len(t))]
        g = [any(a <= i < b for a, b in gold) for i in range(len(t))]
        for a, b in gold:
            c = [i for i in range(a, b) if t[i].isalnum()]
            n += 1
            if sum(not m[i] for i in c) > .2 * len(c):
                miss += 1
                note.append("놓침: " + t[a:b])
        o = [i for i in range(len(t)) if m[i] and not g[i] and t[i].isalnum()]
        over += len(o)
        safe += sum(not g[i] and t[i].isalnum() for i in range(len(t)))
        if o:
            note.append("잘못 가림: " + "".join(t[i] for i in o) + " ← " + t[:30])
    return {"놓침": miss, "모두": n, "놓침%": 100 * miss / n, "잘못%": 100 * over / safe, "내용": note}


def report(name, g):
    print(f"## {name}: 놓침 {g['놓침']}/{g['모두']} ({g['놓침%']:.0f}%), 잘못 가린 글자 {g['잘못%']:.1f}%")
    print("\n".join("   " + x for x in g["내용"]), flush=True)


def score(args):
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    tok, model = AutoTokenizer.from_pretrained(args.model), AutoModelForTokenClassification.from_pretrained(args.model).eval()
    t0 = time.time()
    raw = [find(tok, model, t) for t, _ in tests()]
    ms = 1000 * (time.time() - t0) / len(raw)
    report("모델만", grade(raw))
    report("모델 + 규칙", grade([merge(t, p) for (t, _), p in zip(tests(), raw)]))
    print(f"한 줄 {ms:.0f}ms")


def train(args):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    torch.manual_seed(0)
    dev = "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
    tok = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForTokenClassification.from_pretrained(args.base, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id={x: i for i, x in enumerate(LABELS)}).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=.01)
    r, run, t0 = random.Random(0), 0.0, time.time()
    model.train()
    for s in range(1, args.steps + 1):
        for g in opt.param_groups:
            g["lr"] = args.lr * min(1, s / 100) * (.03 + .97 * .5 * (1 + math.cos(math.pi * s / args.steps)))
        x, y = encode(tok, [sample(r) for _ in range(args.batch)])
        out = model(**x.to(dev)).logits
        loss = torch.nn.functional.cross_entropy(out.view(-1, len(LABELS)), y.to(dev).view(-1), ignore_index=-100)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        run += loss.item()
        if s % args.log == 0:
            print(f"{s}/{args.steps} 손실 {run / args.log:.4f} · {(time.time() - t0) / 60:.1f}분", flush=True)
            run = 0.0
    model.eval().cpu()
    model.save_pretrained(args.out)
    tok.save_pretrained(args.out)
    args.model = args.out
    score(args)


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("train")
    s.add_argument("--base", default=BASE)
    s.add_argument("--out", required=True)
    s.add_argument("--steps", type=int, default=3000)
    s.add_argument("--batch", type=int, default=32)
    s.add_argument("--lr", type=float, default=2e-4)
    s.add_argument("--log", type=int, default=100)
    s.add_argument("--cpu", action="store_true")
    s = sub.add_parser("score")
    s.add_argument("--model", required=True)
    s = sub.add_parser("show")
    args = p.parse_args()
    if args.cmd == "show":
        r = random.Random(5)
        for _ in range(14):
            t, sp = sample(r)
            print(repr(t), [t[a:b] + "/" + KINDS[k] for a, b, k in sp])
    else:
        {"train": train, "score": score}[args.cmd](args)


if __name__ == "__main__":
    main()
