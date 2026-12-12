#!/usr/bin/env bash
# 더메이커 4B(한국어·영어)를 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기기용 .model/ 과 VERSION은 건드리지 않음 (4B는 라즈베리파이에 안 들어감: 체험 Space·노트북 브라우저용).
#   bash release/hf-4b/upload.sh          # 확인만: 올릴 파일·sha, README에 넣을 표
#   bash release/hf-4b/upload.sh --push   # 올림: web/themaker-ko-4b.gguf, web/themaker-en-4b.gguf, README.md
# 원본: train_kd.sh의 선생 (v3.1과 같은 데이터로 Qwen3.5-4B 학습, out/teacher-<lang>-4b-Q4_K_M.gguf)
set -eu
cd "$(dirname "$0")/../.."
STAGE=~/hf-4b
rm -rf "$STAGE" && mkdir -p "$STAGE/web"
for l in ko en; do
    src=out/teacher-$l-4b-Q4_K_M.gguf
    [ -f "$src" ] || { echo "$src 이 없어요"; exit 1; }
    cp "$src" "$STAGE/web/themaker-$l-4b.gguf"
done
hf download leeyunjai/themaker README.md --local-dir "$STAGE" > /dev/null
python3 - "$STAGE" <<'PY'
import hashlib, re, sys
from pathlib import Path
stage = Path(sys.argv[1])
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
rows = []
for l, name in (("ko", "한국어"), ("en", "영어")):
    p = stage / "web" / f"themaker-{l}-4b.gguf"
    rows.append(f"| themaker-{l}-4b.gguf | teacher-{l}-4b-Q4_K_M | 서큘러스 교육용 AI 더메이커 4B, {name} "
                f"(Qwen3.5-4B를 v3.1과 같은 데이터로 미세조정, {p.stat().st_size / 2**30:.1f}GB) | Apache-2.0 (바탕 모델) | {sha(p)} |")
sec = ("## web — 브라우저·PC용 (기기에는 들어가지 않음)\n\n"
       "체험 Space와 노트북 브라우저(WebGPU 권장)용 큰 모델입니다. 라즈베리파이(2GB)에는 올라가지 않습니다.\n"
       "mytest(대화·도구 각 60문항)에서 같은 데이터의 0.8B(v3.1)보다 확인 통과 61→81%(한국어)·63→81%(영어), "
       "도구 정답 85→100%(한국어)·80→95%(영어).\n\n"
       "| 파일 | 원래 판 | 내용 | 라이선스 | sha256 |\n| --- | --- | --- | --- | --- |\n" + "\n".join(rows) + "\n")
r = (stage / "README.md").read_text(encoding="utf-8")
r = re.sub(r"## web — 브라우저·PC용.*?(?=\n## |\Z)", "", r, flags=re.S).rstrip() + "\n"
r = r + "\n" + sec                    # 맨 끝에 (기기용 .model 설명 사이에 끼지 않게)
(stage / "README.md").write_text(r, encoding="utf-8")
print(sec)
PY
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker "$STAGE" . --include "web/*" --include "README.md" --commit-message "더메이커 4B(한국어·영어) 브라우저용"
else
    echo "확인 끝. 올리려면: bash release/hf-4b/upload.sh --push"
fi
