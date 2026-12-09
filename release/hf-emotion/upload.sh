#!/usr/bin/env bash
# 감정봇 모델을 Hugging Face leeyunjai/themaker 에 더함 (학습 PC에서, hf auth login 된 상태).
#   bash release/hf-emotion/upload.sh          # 확인만 (올리지 않음): 받아 온 VERSION·README에 감정봇 줄을 넣어 보여 줌
#   bash release/hf-emotion/upload.sh --push   # 올림: .model/llm/themaker-emotion.gguf, .model/VERSION, README.md
# 지금 HF에 있는 VERSION·README를 받아서 감정봇 줄만 넣거나 바꿈 (대화 모델 줄은 그대로).
set -eu
cd "$(dirname "$0")/../.."
GGUF=${GGUF:-out/themaker-emotion-0.8b-Q4_K_M.gguf}
NAME=$(basename "$GGUF" .gguf)
STAGE=~/hf-emotion
[ -f "$GGUF" ] || { echo "$GGUF 이 없어요"; exit 1; }
rm -rf "$STAGE" && mkdir -p "$STAGE/.model/llm"
hf download leeyunjai/themaker .model/VERSION README.md --local-dir "$STAGE" > /dev/null
cp "$GGUF" "$STAGE/.model/llm/themaker-emotion.gguf"
SHA=$(sha256sum "$GGUF" | cut -d' ' -f1)
python3 - "$STAGE" "$NAME" "$SHA" <<'PY'
import re, sys
from pathlib import Path
stage, name, sha = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
v = (stage / ".model/VERSION").read_text(encoding="utf-8")
v = re.sub(r"\nllm/themaker-emotion\.gguf = .*", "", v)
v = re.sub(r"\n[0-9a-f]{64}  \./llm/themaker-emotion\.gguf", "", v)
v = re.sub(r"(\nllm/themaker-en\.gguf = .*)", r"\1\nllm/themaker-emotion.gguf = " + name, v, count=1)
v = re.sub(r"(\n[0-9a-f]{64}  \./llm/themaker-en\.gguf)", r"\1\n" + sha + "  ./llm/themaker-emotion.gguf", v, count=1)
if "themaker-emotion.gguf (" not in v:
    v = v.replace("themaker-en.gguf (모델 이름 파일", "themaker-en.gguf · themaker-emotion.gguf (모델 이름 파일", 1)
(stage / ".model/VERSION").write_text(v, encoding="utf-8")
r = (stage / "README.md").read_text(encoding="utf-8")
r = re.sub(r"\n\| themaker-emotion\.gguf \|.*", "", r)
row = (f"\n| themaker-emotion.gguf | {name} | 서큘러스 감정봇: 아이 말 한 줄의 감정 9가지(도움필요 포함)와 대상 낱말을 JSON으로 "
       f"(Qwen3.5-0.8B 미세조정, 멘트·불빛·동작은 앱이 고름) | Apache-2.0 (바탕 모델) | {sha} |")
r = re.sub(r"(\n\| themaker-en\.gguf \|.*)", lambda m: m.group(1) + row, r, count=1)
(stage / "README.md").write_text(r, encoding="utf-8")
PY
grep -n "emotion" "$STAGE/.model/VERSION" "$STAGE/README.md"
cd "$STAGE/.model" && grep -E "\./llm/themaker-emotion\.gguf$" VERSION | sha256sum -c && cd "$STAGE"
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker . . --exclude ".cache/*" --commit-message "감정봇 $NAME 더함"
else
    echo "확인 끝. 올리려면: bash release/hf-emotion/upload.sh --push"
fi
