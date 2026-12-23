"""themaker 손글씨 (한국어 손글씨 읽기 전용, 체험 페이지 web/용): 손글씨 사진 → 글자 그대로. 작은 시험 학습.

자료 (받아서 PC에만 둠, 그림은 학습할 때 그때그때 만듦):
- 나눔손글씨 109종 (네이버, 일반인 손글씨로 만든 글꼴, OFL. npm @kfonts/*): 99종 학습, 10종은 시험에만
- 진짜 펜 글씨 6,448줄 (HF jbaudanza/korean-handwriting-strokes, 한 사람, CC BY-SA 4.0): 획을 비틀어 그림, 60줄은 시험에만
- 인쇄 글꼴 (Google Fonts OFL) 조금: 인쇄 글자 읽기를 잊지 않게
- 문장: 우리 대화 데이터의 아이 말, 펜 글씨 자료의 문장, 여기서 만드는 메모(날짜·장보기·약속)
시험: 진짜 메모 7장(general/hand-real.json, 학습에 없는 사람) / 안 배운 글꼴 10종 / 배운 사람의 안 배운 줄 / 인쇄

    python general/hand.py get                       # 글꼴·자료 받기 (한 번)
    python general/hand.py show --n 12               # 학습 그림 보기 (data/hand/show.png)
    python general/hand.py score --model Qwen/Qwen3.5-0.8B
    python general/hand.py train --base Qwen/Qwen3.5-0.8B --out runs/hand-qwen --n 24000
합격 (미리 정함): 진짜 메모에서 틀린 글자가 HF 1위(ATH-MaaS/OvisOCR3)의 절반 이하, 인쇄 글자 5% 이하

결과 (불합격, 접음). 틀린 글자 %:
                 진짜 메모   안 배운 글꼴   배운 사람, 안 배운 줄   인쇄
  OvisOCR3 (1위)    30.7        16.6            26.9            5.3
  원본에서 학습     47.8         -              7.6             1.8
  1위에서 학습      41.8         3.4            4.6             1.7      (합격선: 진짜 메모 15.3 이하)
까닭: 글꼴과 한 사람의 펜 획만 배워 그쪽은 잘 읽지만, 진짜 여러 사람의 흘려 쓴 메모는 오히려 1위보다 못 읽음 (없는 번호를 붙이거나 그럴듯한 말을 지어냄).
다시 하려면: 여러 사람이 쓴 진짜 손글씨 사진과 정답이 있어야 함. 그림을 더 만들어 내는 것으로는 어려워 보임 (해 보지는 않음).
"""
from __future__ import annotations

import argparse
import io
import json
import math
import random
import re
import tarfile
import time
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
D = ROOT / "data" / "hand"
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
PRINT = ["gowunbatang/GowunBatang-Regular", "gowundodum/GowunDodum-Regular", "nanumgothic/NanumGothic-Regular",
         "nanummyeongjo/NanumMyeongjo-Regular", "sunflower/Sunflower-Light"]
STROKES = "https://huggingface.co/datasets/jbaudanza/korean-handwriting-strokes/resolve/main/data/recordings.parquet"
N_HELD_FONT, N_HELD_LINE = 10, 60
ASK = "사진 속 손글씨를 그대로 옮겨 적어. 줄도 그대로 바꿔 적고, 글만 써."
MAX_SIDE = 960
#: 1위 모델은 그 모델이 정해 둔 지시문으로 잼 (ATH-MaaS/OvisOCR3 prompts/plain_ocr.txt, Apache-2.0)
ASK_TOP = """Read all the text in the image. Directly output the content.

Rules:
1. Preserve the original text exactly without translation, paraphrasing, correction, or completion.
2. Follow the natural human reading order.
3. Output plain text only. Use spaces and line breaks only to preserve text separation and reading order.
4. Do not output Markdown, HTML, JSON, bounding boxes, category labels, explanations, or code fences."""


# ---- 받기
def fetch(url: str, tries: int = 4) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "themaker-hand"}), timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def get(args):
    from concurrent.futures import ThreadPoolExecutor

    for d in ("hand", "print", "real"):
        (D / d).mkdir(parents=True, exist_ok=True)
    names = {}
    for q in ("nanum-handwritting", "나눔손글씨", "kfonts handwritting"):
        for f in (0, 250):
            u = "https://registry.npmjs.org/-/v1/search?" + urllib.parse.urlencode({"text": q, "size": 250, "from": f})
            for o in json.loads(fetch(u))["objects"]:
                p = o["package"]
                if p["name"].startswith("@kfonts/nanum-handwritting-"):
                    names[p["name"]] = p["version"]

    def one(item):
        name, ver = item
        short = name.split("/")[1]
        out = D / "hand" / f"{short.removeprefix('nanum-handwritting-')}.ttf"
        if not out.exists() and not out.with_suffix(".bad").exists():
            with tarfile.open(fileobj=io.BytesIO(fetch(f"https://registry.npmjs.org/{name}/-/{short}-{ver}.tgz"))) as t:
                m = next(m for m in t.getmembers() if m.name.lower().endswith((".ttf", ".otf")))
                out.write_bytes(t.extractfile(m).read())

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, sorted(names.items())))
    for p in PRINT:
        f = D / "print" / (p.split("/")[1] + ".ttf")
        if not f.exists():
            f.write_bytes(fetch(GF + p + ".ttf"))
    if not (D / "strokes.parquet").exists():
        (D / "strokes.parquet").write_bytes(fetch(STROKES))
    j = json.loads((HERE / "hand-real.json").read_text(encoding="utf-8"))
    for x in j["items"]:
        f = D / "real" / f"n{x['n']}.jpg"
        if not f.exists():
            f.write_bytes(fetch(f"https://huggingface.co/datasets/{j['repo']}/resolve/main/" + urllib.parse.quote(j["file"].format(n=x["n"]))))
    bad = [f for f in sorted((D / "hand").glob("*.ttf")) if not usable(str(f))]
    for f in bad:                                    # 그릴 때 오류가 나거나 한글이 거의 없는 글꼴
        f.rename(f.with_suffix(".bad"))
    print(f"손글씨 글꼴 {len(list((D / 'hand').glob('*.ttf')))}종, 인쇄 글꼴 {len(PRINT)}종, 진짜 메모 {len(j['items'])}장" + (f" (못 써서 뺀 글꼴: {', '.join(f.stem for f in bad)})" if bad else ""), flush=True)


# ---- 문장
ITEMS = ("우유 달걀 두부 콩나물 대파 양파 감자 고구마 사과 귤 바나나 식빵 라면 김 참치캔 휴지 세제 치약 칫솔 건전지 쓰레기봉투 고무장갑 물티슈 "
         "요거트 치즈 버터 돼지고기 닭가슴살 고등어 미역 멸치 간장 된장 고추장 식용유 참기름 설탕 소금 커피 녹차 과자 아이스크림 포도 딸기 상추 깻잎 "
         "마늘 생강 당근 오이 애호박 버섯 시금치 김치 만두 어묵 햄").split()
TODO = ("병원 예약하기;은행 가기;택배 보내기;세탁소 들르기;엄마한테 전화;회의 자료 준비;보고서 마감;숙제 제출;우산 챙기기;약 먹기;화분에 물 주기;방 청소;"
        "도서관 책 반납;운동 30분;일기 쓰기;강아지 산책;관리비 내기;설거지;빨래 널기;생일 선물 사기;자료 정리;견적서 확인;메일 답장;사진 인화;"
        "자동차 검사;여권 신청;영수증 모으기;계약서 검토;일정 다시 잡기;담당자 연락").split(";")


@lru_cache(1)
def sentences() -> list[str]:
    out = []
    for f in (ROOT / "dataset" / "themaker-ko-chat.jsonl",):
        for line in f.read_text(encoding="utf-8").splitlines():
            out += [m["content"] for m in json.loads(line)["messages"] if m["role"] in ("user", "assistant") and m.get("content")]
    out = [re.sub(r"\s+", " ", s).strip() for s in out]
    return sorted({s for s in out if 4 <= len(s) <= 90 and re.fullmatch(r"[가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9 .,!?~:/()'\"%\-]+", s) and re.search("[가-힣]", s)})


def wrap(s: str, n: int) -> list[str]:
    lines, cur = [], ""
    for w in s.split(" "):
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + [cur]


def syllables(r: random.Random) -> str:
    """드문 글자도 배우게: 뜻 없는 글자 묶음을 조금."""
    return " ".join("".join(chr(0xAC00 + r.randrange(19) * 588 + r.randrange(21) * 28 + r.choice([0, 0, 0, 1, 4, 8, 16, 17, 21, r.randrange(28)]))
                            for _ in range(r.randint(1, 4))) for _ in range(r.randint(2, 4)))


def text_of(r: random.Random) -> list[str]:
    k = r.random()
    if k < .55:
        t = []
        while len(t) < r.choice([1, 2, 3, 4, 6]):
            t += wrap(r.choice(sentences()), r.randint(9, 24))
        return t[:8]
    if k < .72:
        b = r.choice(["- ", "", "· ", "1", "1)"])
        t = [r.choice(ITEMS) + r.choice(["", "", f" {r.randint(1, 9)}개", f" {r.randint(1, 3)}봉", " 한 단", f" {r.randint(1, 30) * 500:,}원"]) for _ in range(r.randint(3, 8))]
        t = [(f"{i}{'.' if b == '1' else ')'} " if b[0:1] == "1" else b) + s for i, s in enumerate(t, 1)]
        return ([r.choice(["장보기", "살 것", "시장 볼 것", "준비물"])] if r.random() < .6 else []) + t
    if k < .9:
        t = []
        for _ in range(r.randint(1, 6)):
            s = r.choice(TODO)
            w = r.choice(["", "", f"{r.randint(1, 12)}/{r.randint(1, 28)} ", f"{r.choice('월화수목금토일')}요일 ", f"{r.randint(1, 12)}시 ", f"오후 {r.randint(1, 9)}:{r.choice(['00', '30', '20'])} ",
                          f"{r.randint(1, 12)}월 {r.randint(1, 28)}일 "])
            t.append(w + s + r.choice(["", "", "", "!", "?", " (중요)"]))
        if r.random() < .3:
            t.append(f"010-{r.randint(1000, 9999)}-{r.randint(1000, 9999)}")
        return t
    return [syllables(r) for _ in range(r.randint(1, 4))]


# ---- 그리기 (글자는 까만 층에 그리고, 비틀고, 종이에 얹음)
@lru_cache(300)
def font(path: str, size: int):
    from PIL import ImageFont

    return ImageFont.truetype(path, size)


@lru_cache(200000)
def has(path: str, c: str) -> bool:
    """글꼴에 있는 글자인지 (없으면 빈칸이나 네모가 나옴)."""
    m = font(path, 40)
    a = m.getmask(c)
    return a.getbbox() is not None and bytes(a) != bytes(m.getmask("\U0010FFFD"))


def usable(path: str) -> bool:
    chars = "가나다라마바사아자차카타파하각닭됐뭐쉽않옳읽젊찮쳤켰퀴튀폈혔흙괜꿨뜻빨쏟쪽0123456789ABCabc.,!?~:/()-"
    try:
        n = sum(has(path, c) for c in chars)
        for size in (64,):
            for i in range(0xAC00, 0xD7A4, 7):       # 글자마다 힌트 프로그램이 달라 넓게 그려 봄
                font(path, size).getmask(chr(i))
        return n >= len(chars) * .9
    except OSError:
        return False


def draw_font(lines: list[str], path: str, r: random.Random, messy: float):
    import numpy as np
    from PIL import Image, ImageDraw

    f = font(path, 64)
    gap = r.uniform(1.15, 2.0) * 64
    W = int(max(f.getlength(s) for s in lines) * 1.35 + 260)
    im = Image.new("L", (W, int(gap * len(lines) + 190)), 0)
    space, tight = r.uniform(.6, 1.7), r.uniform(-5, 4)
    x_in = r.uniform(20, 70)
    for i, s in enumerate(lines):
        x, y = x_in + r.uniform(0, 26) * messy, 55 + i * gap
        slope = r.gauss(0, .02) * messy
        for c in s:
            w = f.getlength(c)
            if c == " ":
                x += w * space * r.uniform(.7, 1.35)
                continue
            g = Image.new("L", (int(w) + 70, 150), 0)
            ImageDraw.Draw(g).text((35, 25), c, font=f, fill=255)
            a, sx, sy, sh = math.radians(r.gauss(0, 3.2) * messy), 1 + r.gauss(0, .07) * messy, 1 + r.gauss(0, .08) * messy, r.gauss(0, .07) * messy
            cx, cy = g.width / 2, 75
            ca, sa = math.cos(a) / sx, math.sin(a) / sy
            m = (ca, sa + sh, cx - ca * cx - (sa + sh) * cy, -sa, math.cos(a) / sy, cy + sa * cx - math.cos(a) / sy * cy)
            g = g.transform(g.size, Image.AFFINE, m, Image.BILINEAR)
            px, py = int(x - 35), int(y - 25 + slope * x + r.gauss(0, 2.6) * messy)
            if px < 0 or py < 0 or px + g.width > im.width or py + g.height > im.height:
                g = g.crop((max(0, -px), max(0, -py), min(g.width, im.width - px), min(g.height, im.height - py)))
                px, py = max(px, 0), max(py, 0)
            im.paste(255, (px, py), g)
            x += w * sx + tight + r.gauss(0, 1.6) * messy
    return np.asarray(im), gap


@lru_cache(1)
def strokes():
    import pyarrow.parquet as pq

    t = pq.read_table(D / "strokes.parquet", columns=["text", "strokes"])
    idx = [i for i, s in enumerate(t["text"].to_pylist()) if s and 2 <= len(s) <= 34]
    random.Random(0).shuffle(idx)
    return t, idx[:N_HELD_LINE], idx[N_HELD_LINE:]


def draw_strokes(ids: list[int], r: random.Random, messy: float):
    """진짜 획을 사람마다 다르게 보이게: 기울기·너비·굵기를 바꾸고 획마다 조금씩 비틂."""
    import numpy as np
    from PIL import Image, ImageDraw

    t = strokes()[0]
    sc, sx, sh = r.uniform(24, 34), 1 + r.gauss(0, .13) * messy, r.gauss(0, .16) * messy
    pen, texts, L = r.uniform(1.6, 6), [], []
    for i in ids:
        row = t.slice(i, 1).to_pylist()[0]
        ss = [np.c_[z["x"], z["y"]].astype(float) for z in row["strokes"] if len(z["x"])]
        p0 = np.min([s.min(0) for s in ss], 0)
        out = []
        for s in ss:
            s = (s - p0) * sc
            c, a = s.mean(0), r.gauss(0, .06) * messy
            q = (s - c) * (1 + r.gauss(0, .07) * messy) @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) + c + np.array([r.gauss(0, 1.6), r.gauss(0, 1.6)]) * messy
            q[:, 0] = q[:, 0] * sx - q[:, 1] * sh
            out.append(q)
        L.append(out)
        texts.append(row["text"])
    gap = r.uniform(1.25, 1.9) * 2.5 * sc
    lo = min(s[:, 0].min() for o in L for s in o)
    im = Image.new("L", (int(max(s[:, 0].max() for o in L for s in o) - lo) + 120, int(gap * len(L) + 5 * sc) + 60), 0)
    d = ImageDraw.Draw(im)
    for i, o in enumerate(L):
        for s in o:
            p = [(x - lo + 45, y + 40 + i * gap) for x, y in s]
            w = max(1, round(pen * r.uniform(.85, 1.15)))
            if len(p) > 1:
                d.line(p, fill=255, width=w, joint="curve")
            else:
                d.ellipse((p[0][0] - w, p[0][1] - w, p[0][0] + w, p[0][1] + w), fill=255)
    return np.asarray(im), gap, texts


def warp(a, r: random.Random, amp: float):
    """물결처럼 천천히 바뀌는 비틀림 (같은 글꼴도 글자마다 모양이 달라짐)."""
    import numpy as np

    H, W = a.shape[:2]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = dy = 0
    for _ in range(3):
        k, p, q = r.uniform(70, 260), r.uniform(0, 6.3), r.uniform(0, 6.3)
        th = r.uniform(0, 3.14)
        u = (x * math.cos(th) + y * math.sin(th)) / k * 6.28
        dx = dx + np.sin(u + p) * amp
        dy = dy + np.sin(u + q) * amp
    xi, yi = np.clip(x + dx, 0, W - 2), np.clip(y + dy, 0, H - 2)
    x0, y0 = xi.astype(int), yi.astype(int)
    fx, fy, b = xi - x0, yi - y0, a.astype(np.float32)
    return (b[y0, x0] * (1 - fx) * (1 - fy) + b[y0, x0 + 1] * fx * (1 - fy) + b[y0 + 1, x0] * (1 - fx) * fy + b[y0 + 1, x0 + 1] * fx * fy)


INK = [(30, 32, 38), (30, 45, 120), (25, 25, 25), (60, 60, 66), (150, 35, 40), (90, 90, 95)]
PAPER = [(250, 249, 244), (255, 255, 255), (244, 238, 222), (255, 242, 150), (250, 190, 210), (150, 205, 240), (190, 230, 180), (225, 225, 228), (60, 150, 215), (214, 190, 150)]


def photo(ink, gap: float, r: random.Random, hard: float):
    """글자 층 → 휴대폰으로 찍은 종이 사진."""
    import numpy as np
    from PIL import Image, ImageFilter

    n = np.random.default_rng(r.randrange(1 << 30))
    ys, xs = np.nonzero(ink > 40)
    m = lambda: r.randint(12, 90)   # noqa: E731
    y0, y1, x0, x1 = max(0, ys.min() - m()), min(ink.shape[0], ys.max() + m()), max(0, xs.min() - m()), min(ink.shape[1], xs.max() + m())
    off = ys.min() - y0
    a = np.clip(ink[y0:y1, x0:x1] / 255.0, 0, 1)
    H, W = a.shape
    paper = np.array(r.choice(PAPER[:3] if r.random() < .6 else PAPER), float)
    bg = np.ones((H, W, 3)) * paper
    line = np.array(r.choice([(170, 195, 220), (190, 190, 190), (215, 170, 170)]), float)
    kind = r.random()
    if kind < .35:
        for y in np.arange((off + gap * .78) % gap, H, gap):
            bg[int(y):int(y) + 2] = line
    elif kind < .45:
        g = r.uniform(26, 48)
        bg[np.arange(0, H, g).astype(int)] = line
        bg[:, np.arange(0, W, g).astype(int)] = line
    if r.random() < .25:                              # 뒷면 글씨가 비침
        bg -= (np.flip(a, 1) * r.uniform(8, 26))[..., None]
    col = np.array(r.choice(INK), float) + n.normal(0, 8, 3)
    if paper.mean() > 120 and col.mean() > paper.mean() - 70:
        col = np.array((35, 35, 40.0))
    alpha = (a * r.uniform(.72, 1) * (1 - r.uniform(0, .25) * n.random((H, W))))[..., None]
    im = Image.fromarray(np.clip(bg * (1 - alpha) + col * alpha, 0, 255).astype("uint8"))
    desk = tuple(int(v) for v in np.array(r.choice([(92, 74, 58), (130, 128, 120), (45, 45, 48), (190, 180, 165)])))
    if r.random() < .75 * hard:
        p = int(r.uniform(0, .06) * W) if r.random() < .5 else 0
        big = Image.new("RGB", (W + 2 * p, H + 2 * p), desk)
        big.paste(im, (p, p))
        w, h = big.size
        j = lambda s: r.uniform(0, .05) * s * hard   # noqa: E731   네 귀퉁이를 바깥쪽으로만: 안쪽이면 글자가 잘려 정답과 어긋남
        big = big.transform((w, h), Image.QUAD, (-j(w), -j(h), -j(w), h + j(h), w + j(w), h + j(h), w + j(w), -j(h)), Image.BICUBIC, fillcolor=desk)
        im = big.rotate(r.gauss(0, 2.2) * hard, Image.BICUBIC, expand=True, fillcolor=desk)
    s = min(1, MAX_SIDE / max(im.size)) * r.choice([1, 1, .8, .6])
    im = im.resize((max(64, int(im.width * s)), max(64, int(im.height * s))), Image.BICUBIC)
    im = im.filter(ImageFilter.GaussianBlur(r.uniform(0, 1.1) * hard))
    b = np.asarray(im).astype(float)
    H, W = b.shape[:2]
    y, x = np.mgrid[0:H, 0:W]
    th = r.uniform(0, 6.28)
    g = (x / W - .5) * math.cos(th) + (y / H - .5) * math.sin(th)
    b *= (r.uniform(.6, 1.05) + g * r.uniform(0, .5) * hard)[..., None] * np.array([1, r.uniform(.96, 1), r.uniform(.86, 1.02)])
    b += n.normal(0, r.uniform(1, 8) * hard, b.shape)
    buf = io.BytesIO()
    Image.fromarray(np.clip(b, 0, 255).astype("uint8")).save(buf, "JPEG", quality=r.randint(45, 92))
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def fonts() -> tuple[list[str], list[str], list[str]]:
    h = sorted(map(str, (D / "hand").glob("*.ttf")))
    held = random.Random(1).sample(h, min(N_HELD_FONT, len(h) // 4))
    return [f for f in h if f not in held], held, sorted(map(str, (D / "print").glob("*.ttf")))


def sample(seed: int, what: str = "train"):
    """(그림, 글). what: train | font(안 배운 글꼴) | pen(안 배운 줄) | print."""
    r = random.Random(f"{what}{seed}")
    learn, held, printed = fonts()
    k = r.random()
    messy, hard = r.choice([0, .5, 1, 1, 1.5]), r.uniform(.3, 1)
    if what == "pen" or (what == "train" and k < .3):
        ids = strokes()[1 if what == "pen" else 2]
        ink, gap, lines = draw_strokes(r.sample(ids, r.randint(1, 5)), r, 0 if what == "pen" else messy)
    else:
        path = r.choice(held if what == "font" else printed if what == "print" or k > .92 else learn)
        messy = 0 if path in printed else messy
        lines = []
        for s in text_of(r):
            s = re.sub(r"\s+", " ", "".join(c for c in s if c == " " or has(path, c))).strip()
            lines += [s] if s else []
        lines = lines or ["오늘 할 일"]
        ink, gap = draw_font(lines, path, r, messy)
    if messy:
        ink = warp(ink, r, r.uniform(.5, 2.6) * messy)
    return photo(ink, gap, r, hard), "\n".join(lines)


def real() -> list[tuple]:
    from PIL import Image, ImageOps

    out = []
    for x in json.loads((HERE / "hand-real.json").read_text(encoding="utf-8"))["items"]:
        im = ImageOps.exif_transpose(Image.open(D / "real" / f"n{x['n']}.jpg")).convert("RGB")
        im = im.rotate(x.get("turn", 0), expand=True).crop(x["box"])
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out.append((im, x["text"]))
    return out


def show(args):
    from PIL import Image

    sheet = Image.new("RGB", (1500, 330 * ((args.n + 2) // 3)), "white")
    t = time.time()
    for i in range(args.n):
        im, s = sample(i, args.what)
        im.thumbnail((490, 320))
        sheet.paste(im, ((i % 3) * 500, (i // 3) * 330))
        print(i, repr(s))
    print(f"한 장 {(time.time() - t) / args.n:.2f}초")
    sheet.save(D / "show.png")


# ---- 채점
def norm(t: str) -> str:
    t = re.sub(r"```\w*|<br\s*/?>|</?[a-zA-Z][^>]*>", " ", t or "")
    return re.sub(r"[^가-힣ㄱ-ㅎㅏ-ㅣA-Za-z0-9]", "", t).lower()


def dist(a: str, b: str) -> int:
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]


def load(name: str, device: str, train: bool = False):
    """학습은 가중치를 32비트로 둠 (계산만 bf16): bf16 가중치에 3e-5 같은 작은 고침을 더하면 반올림으로 사라져 배우지 못함."""
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor, GenerationConfig

    proc = AutoProcessor.from_pretrained(name)
    model = AutoModelForImageTextToText.from_pretrained(name, dtype=torch.bfloat16 if device == "cuda" and not train else torch.float32).to(device)
    # 원본 Qwen에는 멈춤 설정이 없어 <|im_end|> 뒤로도 계속 쓰고(군말까지 오답이 됨), OvisOCR3의 설정(temperature 0)은 저장할 때 거부됨 → 모두 같은 설정으로
    end, pad = (proc.tokenizer.convert_tokens_to_ids(t) for t in ("<|im_end|>", "<|endoftext|>"))
    model.generation_config = GenerationConfig(eos_token_id=[end, pad], pad_token_id=pad, do_sample=False)
    return proc, model


def prompt_of(proc, ask: str = ASK) -> str:
    return proc.apply_chat_template([{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": ask}]}],
                                    tokenize=False, add_generation_prompt=True, enable_thinking=False)


def score_model(proc, model, name: str, sizes: dict[str, int] | None = None) -> dict[str, float]:
    import torch

    model.eval()
    p, res = prompt_of(proc, ASK_TOP if name == "ATH-MaaS/OvisOCR3" else ASK), {}
    lines = [f"# {name} (손글씨 시험)\n"]
    sets = {"진짜 메모": real(), **{k: [sample(i, w) for i in range((sizes or {}).get(w, 24))] for k, w in (("안 배운 글꼴", "font"), ("배운 사람, 안 배운 줄", "pen"), ("인쇄", "print"))}}
    for k, rows in sets.items():
        bad = n = 0
        for im, gold in rows:
            x = proc(text=[p], images=[im], return_tensors="pt").to(model.device)
            with torch.no_grad():
                y = model.generate(**x, max_new_tokens=len(gold) * 2 + 40, do_sample=False)
            out = proc.batch_decode(y[:, x["input_ids"].shape[1]:], skip_special_tokens=True)[0].strip()
            e = min(dist(norm(gold), norm(out)), len(norm(gold)))        # 같은 말을 되풀이해도 한 장에 100%까지만
            bad, n = bad + e, n + len(norm(gold))
            lines.append(f"- [{k}] {e}/{len(norm(gold))}\n  - 정답 {gold!r}\n  - 모델 {out!r}")
        res[k] = 100 * bad / n
    print(f"## {name}\n" + "\n".join(f"- {k}: 틀린 글자 {v:.1f}%" for k, v in res.items()), flush=True)
    o = ROOT / "results-general"
    o.mkdir(exist_ok=True)
    (o / f"hand-{Path(name).name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (o / f"hand-{Path(name).name}.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


TOP = "OvisOCR3"            # HF 1위: 넘어야 할 선


def verdict(args):
    """시험 결과를 한 표로, 합격 여부까지."""
    o = ROOT / "results-general"
    R = {f.stem.removeprefix("hand-"): json.loads(f.read_text(encoding="utf-8")) for f in sorted(o.glob("hand-*.json")) if "smoke" not in f.stem}
    keys = ["진짜 메모", "안 배운 글꼴", "배운 사람, 안 배운 줄", "인쇄"]
    print("틀린 글자(%) | " + " | ".join(keys))
    for n, r in R.items():
        print(f"{n} | " + " | ".join(f"{r[k]:.1f}" for k in keys))
    line = R[TOP]["진짜 메모"] / 2
    for n, r in R.items():
        if n.startswith("hand-"):
            ok = r["진짜 메모"] <= line and r["인쇄"] <= 5
            print(f"판정 {n}: {'합격' if ok else '불합격'} (진짜 메모 {r['진짜 메모']:.1f}%, 기준 {line:.1f}% 이하 · 인쇄 {r['인쇄']:.1f}%, 기준 5% 이하)")


def ready(args):
    """GPU 없이 미리 볼 것: 꾸러미, 자료, 그림 만들기, 모델 받기 (밤에 돌다 이런 걸로 죽지 않게)."""
    import pyarrow  # noqa: F401
    import torchvision  # noqa: F401
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForImageTextToText, AutoProcessor  # noqa: F401

    for i in range(60):
        sample(i)
    for m in args.models:
        path = snapshot_download(m, allow_patterns=["*.json", "*.txt", "*.jinja", "*.safetensors"])
        proc = AutoProcessor.from_pretrained(path)
        x = proc(text=[prompt_of(proc)], images=[sample(0)[0]], return_tensors="pt")
        print(f"{m}: 준비됨 (그림 한 장 {x['input_ids'].shape[1]}토큰)", flush=True)


def score(args):
    import torch

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    score_model(*load(args.model, dev), args.model, {k: args.n for k in ("font", "pen", "print")} if args.n else None)


# ---- 학습
class Rows:
    def __init__(self, n: int):
        self.n = n

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        return sample(i, "train")


def answer_loss(model, x):
    """대답 자리에서만 낱말 점수를 냄. 그림 자리(한 묶음 6천 칸 넘음)까지 내면 낱말 24만 개 × 4바이트로 6GB짜리가 몇 벌 생겨 32GB도 넘침."""
    import torch

    lab = x["labels"][:, 1:]
    h = model.model(**{k: v for k, v in x.items() if k != "labels"}).last_hidden_state[:, :-1]
    on = lab != -100
    return torch.nn.functional.cross_entropy(model.lm_head(h[on]).float(), lab[on])


def train(args):
    import torch
    from torch.utils.data import DataLoader

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    proc, model = load(args.base, dev, train=True)
    proc.tokenizer.padding_side = "right"
    p, end = prompt_of(proc), proc.tokenizer.convert_tokens_to_ids("<|im_end|>")
    pad = proc.tokenizer.pad_token_id

    def collate(rows):
        x = proc(text=[p + s + "<|im_end|>" for _, s in rows], images=[im for im, _ in rows], return_tensors="pt", padding=True)
        lab = x["input_ids"].clone()
        lab[x["attention_mask"] == 0] = -100
        for i, (_, s) in enumerate(rows):            # 대답 자리만 배움 (뒤에서부터 셈)
            m = len(proc.tokenizer(s + "<|im_end|>", add_special_tokens=False)["input_ids"])
            last = int(x["attention_mask"][i].sum())
            assert x["input_ids"][i, last - 1] == end and pad != end or pad == end
            lab[i, :last - m] = -100
        x["labels"] = lab
        return x

    dl = DataLoader(Rows(args.n), batch_size=args.batch, num_workers=args.workers, collate_fn=collate, drop_last=True, persistent_workers=args.workers > 0,
                    multiprocessing_context="fork" if args.workers else None)
    decay = [q for n, q in model.named_parameters() if q.ndim > 1]
    rest = [q for n, q in model.named_parameters() if q.ndim <= 1]
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": .01}, {"params": rest, "weight_decay": 0}], lr=args.lr, betas=(.9, .98))
    steps, warm = len(dl) // args.accum, 100
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / min(warm, max(1, steps // 5))) * (.05 + .95 * .5 * (1 + math.cos(math.pi * min(1, s / max(1, steps))))))
    if hasattr(model, "gradient_checkpointing_enable") and dev == "cuda":
        model.gradient_checkpointing_enable()
    model.train()
    print(f"{args.base} → {args.out}: 그림 {args.n}장, {steps}걸음 (배치 {args.batch}×{args.accum}), {sum(q.numel() for q in model.parameters()) / 1e6:.0f}M", flush=True)
    if dev == "cuda":                                # 가장 큰 묶음을 먼저 한 번: 메모리가 모자라면 한참 뒤가 아니라 지금 드러남
        from PIL import Image

        big = collate([(Image.new("RGB", (MAX_SIDE, MAX_SIDE), "white"), "가나다라 마바사 " * 20)] * args.batch)
        with torch.autocast(dev, dtype=torch.bfloat16):
            loss = answer_loss(model, big.to(dev))
        loss.backward()
        opt.zero_grad(set_to_none=True)
        del big, loss
        print(f"가장 큰 묶음 메모리 {torch.cuda.max_memory_allocated() / 2**30:.1f}GB + 학습 기록 {8 * sum(q.numel() for q in model.parameters()) / 2**30:.1f}GB", flush=True)
    t0, run, k = time.time(), 0.0, 0
    for i, x in enumerate(dl):
        with torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == "cuda"):
            loss = answer_loss(model, x.to(dev))
        if not torch.isfinite(loss):
            raise SystemExit(f"{i}번째 묶음에서 손실이 숫자가 아님")
        (loss / args.accum).backward()
        run += loss.item()
        k += 1
        if (i + 1) % args.accum == 0:
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            s = (i + 1) // args.accum
            if s % args.log == 0 or s == steps:
                dt = time.time() - t0
                print(f"{s}/{steps} 손실 {run / k:.4f} · {dt / 60:.1f}분, 남은 {dt / s * (steps - s) / 60:.0f}분", flush=True)
                run = k = 0
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    del opt
    model.to(torch.bfloat16)
    model.save_pretrained(out)
    proc.save_pretrained(out)
    del model                                        # 저장한 것을 새로 불러와 잼: .to(bf16)은 위치 숫자(inv_freq)까지 16비트로 뭉개서 앞줄을 빠뜨림
    if dev == "cuda":
        torch.cuda.empty_cache()
    score_model(*load(args.out, dev), args.out, {k: args.test for k in ("font", "pen", "print")})


def check(args):
    """점수가 이상할 때: 손실은 좋은데 못 읽는 까닭을 가름. 학습 그림과 새 그림에서 (손실, 답) × (16비트, 32비트) × (기억 켬, 끔)."""
    import torch
    import transformers

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"transformers {transformers.__version__}, torch {torch.__version__}")
    for name in args.models:
        print(f"## 점검 {name}")
        for full in ((False, True) if dev == "cuda" else (True,)):
            proc, model = load(name, dev, train=full)
            model.eval()
            p = prompt_of(proc)
            bad = [n for n, q in model.named_parameters() if not torch.isfinite(q).all()]
            print(f"- {'32' if full else '16'}비트 (망가진 숫자 {len(bad)}개)")
            for k, i, w in (("학습에 쓴 그림", 3, "train"), ("학습에 쓴 그림", 12, "train"), ("새 인쇄", 1, "print"), ("새 글꼴", 2, "font"))[:args.n]:
                im, gold = sample(i, w)
                x = proc(text=[p + gold + "<|im_end|>"], images=[im], return_tensors="pt").to(dev)
                m = len(proc.tokenizer(gold + "<|im_end|>", add_special_tokens=False)["input_ids"])
                x["labels"] = x["input_ids"].clone()
                x["labels"][:, :-m] = -100
                q = proc(text=[p], images=[im], return_tensors="pt").to(dev)
                same = torch.equal(x["input_ids"][:, :-m], q["input_ids"])
                with torch.no_grad():
                    loss = answer_loss(model, x).item()
                    outs = [proc.batch_decode(model.generate(**q, max_new_tokens=60 if c else 20, do_sample=False, use_cache=c)[:, q["input_ids"].shape[1]:])[0] for c in (True, False)]
                print(f"  - {k} {im.size} 물음 같음 {same} 손실 {loss:.3f}\n    정답 {gold[:60]!r}\n    답 {outs[0][:80]!r}\n    기억 끔 {outs[1][:40]!r}", flush=True)
            del model
            if dev == "cuda":
                torch.cuda.empty_cache()


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("get")
    sub.add_parser("verdict")
    s = sub.add_parser("check")
    s.add_argument("--models", nargs="+", required=True)
    s.add_argument("--n", type=int, default=4)
    s = sub.add_parser("ready")
    s.add_argument("--models", nargs="+", required=True)
    s = sub.add_parser("show")
    s.add_argument("--n", type=int, default=12)
    s.add_argument("--what", default="train")
    s = sub.add_parser("score")
    s.add_argument("--model", required=True)
    s.add_argument("--n", type=int, default=24)
    s = sub.add_parser("train")
    s.add_argument("--base", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--n", type=int, default=24000)
    s.add_argument("--batch", type=int, default=8)
    s.add_argument("--accum", type=int, default=2)
    s.add_argument("--lr", type=float, default=3e-5)
    s.add_argument("--workers", type=int, default=12)
    s.add_argument("--log", type=int, default=50)
    s.add_argument("--test", type=int, default=24)
    args = p.parse_args()
    {"get": get, "show": show, "score": score, "train": train, "verdict": verdict, "check": check, "ready": ready}[args.cmd](args)


if __name__ == "__main__":
    main()
