#!/usr/bin/env bash
# 주의: HF README는 이제 release/hf-readme/README.md(간결한 한글/영문판)로 관리. 이 스크립트를 다시 쓰면 README 표 모양이 달라 README 고치기는 맞지 않음
# 감정봇 모델을 Hugging Face leeyunjai/themaker 에 더함 (학습 PC에서, hf auth login 된 상태).
#   bash release/hf-emotion/upload.sh              # 한·영 합친 감정봇 확인만 (올리지 않음)
#   bash release/hf-emotion/upload.sh --push       # 올림: .model/llm/themaker-emotion.gguf 를 합친 모델로 바꿈
#   bash release/hf-emotion/upload.sh ko --push    # (예전) 한국어만 학습한 감정봇으로 되돌릴 때
# 지금 HF에 있는 VERSION·README를 받아서 감정봇 줄만 넣거나 바꿈 (대화 모델 줄은 그대로).
set -eu
cd "$(dirname "$0")/../.."
L=all
if [ "${1:-}" = ko ] || [ "${1:-}" = all ]; then L=$1; shift; fi
FILE=themaker-emotion; AFTER=themaker-en
if [ "$L" = all ]; then
    GGUF=${GGUF:-out/themaker-emotion-all-0.8b-Q4_K_M.gguf}
    DESC="서큘러스 감정봇(한·영): 아이 말 한 줄의 감정 9가지(도움필요 포함)와 대상 낱말을 JSON으로. 한글이 있으면 한국어 시스템 글, 없으면 영어 시스템 글"
else
    GGUF=${GGUF:-out/themaker-emotion-0.8b-Q4_K_M.gguf}
    DESC="서큘러스 감정봇: 아이 말 한 줄의 감정 9가지(도움필요 포함)와 대상 낱말을 JSON으로"
fi
NAME=$(basename "$GGUF" .gguf)
STAGE=~/hf-emotion
[ -f "$GGUF" ] || { echo "$GGUF 이 없어요"; exit 1; }
rm -rf "$STAGE" && mkdir -p "$STAGE/.model/llm"
hf download leeyunjai/themaker .model/VERSION README.md --local-dir "$STAGE" > /dev/null
cp "$GGUF" "$STAGE/.model/llm/$FILE.gguf"
SHA=$(sha256sum "$GGUF" | cut -d' ' -f1)
python3 - "$STAGE" "$NAME" "$SHA" "$FILE" "$AFTER" "$DESC" <<'PY'
import re, sys
from pathlib import Path
stage, name, sha, file, after, desc = Path(sys.argv[1]), *sys.argv[2:]
f, a = re.escape(file), re.escape(after)
v = (stage / ".model/VERSION").read_text(encoding="utf-8")
v = re.sub(r"\nllm/" + f + r"\.gguf = .*", "", v)
v = re.sub(r"\n[0-9a-f]{64}  \./llm/" + f + r"\.gguf", "", v)
v = re.sub(r"(\nllm/" + a + r"\.gguf = .*)", lambda m: m.group(1) + f"\nllm/{file}.gguf = {name}", v, count=1)
v = re.sub(r"(\n[0-9a-f]{64}  \./llm/" + a + r"\.gguf)", lambda m: m.group(1) + f"\n{sha}  ./llm/{file}.gguf", v, count=1)
if f"{file}.gguf (" not in v and f"{file}.gguf ·" not in v:
    v = v.replace(f"{after}.gguf (모델 이름 파일", f"{after}.gguf · {file}.gguf (모델 이름 파일", 1)
(stage / ".model/VERSION").write_text(v, encoding="utf-8")
r = (stage / "README.md").read_text(encoding="utf-8")
r = re.sub(r"\n\| " + f + r"\.gguf \|.*", "", r)
row = (f"\n| {file}.gguf | {name} | {desc} "
       f"(Qwen3.5-0.8B 미세조정, 멘트·불빛·동작은 앱이 고름) | Apache-2.0 (바탕 모델) | {sha} |")
r = re.sub(r"(\n\| " + a + r"\.gguf \|.*)", lambda m: m.group(1) + row, r, count=1)
(stage / "README.md").write_text(r, encoding="utf-8")
assert f"llm/{file}.gguf = {name}" in v and f"| {file}.gguf |" in r, "VERSION·README에 줄을 못 넣었어요"
PY
grep -n "emotion" "$STAGE/.model/VERSION" "$STAGE/README.md"
cd "$STAGE/.model" && grep -E "\./llm/$FILE\.gguf$" VERSION | sha256sum -c && cd "$STAGE"
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker . . --exclude ".cache/*" --commit-message "감정봇 $NAME 더함"
else
    echo "확인 끝. 올리려면: bash release/hf-emotion/upload.sh $L --push"
fi
