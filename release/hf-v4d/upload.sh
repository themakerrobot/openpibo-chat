#!/usr/bin/env bash
# 더메이커 KO·EN v4d을 Hugging Face leeyunjai/themaker 에 올립니다 (학습 PC에서, huggingface-cli login 된 상태).
#   bash release/hf-v4d/upload.sh          # 확인만 (올리지 않음)
#   bash release/hf-v4d/upload.sh --push   # 올림
set -eu
cd "$(dirname "$0")/../.."
STAGE=~/hf-v4d
rm -rf "$STAGE" && mkdir -p "$STAGE/.model/llm"
cp out/themaker-ko-v4d-0.8b-Q6_K.gguf "$STAGE/.model/llm/themaker-ko.gguf"
cp out/themaker-en-v4d-0.8b-Q6_K.gguf "$STAGE/.model/llm/themaker-en.gguf"
cp release/hf-v4d/VERSION "$STAGE/.model/VERSION"
cp release/hf-v4d/README.md "$STAGE/README.md"
# VERSION에 적힌 sha256과 실제 파일이 같은지 (두 파일만)
cd "$STAGE/.model"
grep -E "\./llm/themaker-(ko|en)\.gguf$" VERSION | sha256sum -c
cd "$STAGE"
if [ "${1:-}" = "--push" ]; then
    if command -v hf >/dev/null 2>&1; then UP="hf upload"; else UP="huggingface-cli upload"; fi   # 새 huggingface_hub는 hf만 됨
    $UP leeyunjai/themaker . . --commit-message "더메이커 KO·EN v4d"
else
    echo "확인 끝. 올리려면: bash release/hf-v4d/upload.sh --push"
fi
