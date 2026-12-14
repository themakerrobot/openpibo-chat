#!/usr/bin/env bash
# 주의: HF README는 이제 release/hf-readme/README.md(간결한 한글/영문판)로 관리. 이 스크립트를 다시 쓰면 README 표 모양이 달라 README 고치기는 맞지 않음
# 더메이커 4B(한·영 합친 판 하나)를 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기기용 .model/ 과 VERSION은 건드리지 않음 (4B는 라즈베리파이에 안 들어감: 체험 Space·노트북 브라우저용).
#   bash release/hf-4b/upload.sh          # 확인만: 올릴 파일·sha, README에 넣을 표
#   bash release/hf-4b/upload.sh --push   # 올림: web/themaker-4b.gguf, README.md. 예전 언어별 4B(web/themaker-ko-4b·en-4b)는 지움
# 원본: train_4b_all.sh (한국어·영어 v3.1 데이터를 합쳐 Qwen3.5-4B 하나로, out/themaker-all-4b-Q4_K_M.gguf)
set -eu
cd "$(dirname "$0")/../.."
SRC=${SRC:-out/themaker-all-4b-Q4_K_M.gguf}
STAGE=~/hf-4b
[ -f "$SRC" ] || { echo "$SRC 이 없어요"; exit 1; }
rm -rf "$STAGE" && mkdir -p "$STAGE/web"
cp "$SRC" "$STAGE/web/themaker-4b.gguf"
hf download leeyunjai/themaker README.md --local-dir "$STAGE" > /dev/null
python3 - "$STAGE" "$(basename "$SRC" .gguf)" <<'PY'
import hashlib, re, sys
from pathlib import Path
stage, name = Path(sys.argv[1]), sys.argv[2]
p = stage / "web" / "themaker-4b.gguf"
h = hashlib.sha256()
with open(p, "rb") as f:
    for b in iter(lambda: f.read(1 << 20), b""):
        h.update(b)
sec = ("## web — 브라우저·PC용 (기기에는 들어가지 않음)\n\n"
       "체험 Space와 노트북 브라우저(WebGPU 권장)용 큰 모델입니다. 라즈베리파이(2GB)에는 올라가지 않습니다.\n"
       "한국어·영어 한 파일이고, 시스템 글로 언어를 고릅니다 (한국어 tools.SYSTEM, 영어 SYSTEM_EN).\n"
       "mytest(대화·도구 각 60문항)에서 같은 데이터의 0.8B(v3.1)보다 확인 통과 61→88%(한국어)·63→82%(영어), "
       "이어 묻기 71→96%·64→89%, 도구 정답 85→100%·80→98%. 부르면 안 되는 말 20개 중 한국어 1개에 도구를 부름.\n\n"
       "| 파일 | 원래 판 | 내용 | 라이선스 | sha256 |\n| --- | --- | --- | --- | --- |\n"
       f"| themaker-4b.gguf | {name} | 서큘러스 교육용 AI 더메이커 4B, 한국어·영어 (Qwen3.5-4B를 v3.1 한·영 데이터로 미세조정, "
       f"{p.stat().st_size / 2**30:.1f}GiB) | Apache-2.0 (바탕 모델) | {h.hexdigest()} |\n")
r = (stage / "README.md").read_text(encoding="utf-8")
r = re.sub(r"## web — 브라우저·PC용.*?(?=\n## |\Z)", "", r, flags=re.S).rstrip() + "\n"
(stage / "README.md").write_text(r + "\n" + sec, encoding="utf-8")
print(sec)
PY
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker "$STAGE" . --include "web/*" --include "README.md" \
        --delete "web/themaker-ko-4b.gguf" --delete "web/themaker-en-4b.gguf" --commit-message "더메이커 4B 한·영 합친 판 하나로"
else
    echo "확인 끝. 올리려면: bash release/hf-4b/upload.sh --push"
fi
