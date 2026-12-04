#!/usr/bin/env bash
# 더메이커 KO·EN v3.1을 Hugging Face leeyunjai/themaker 에 올립니다 (학습 PC에서, huggingface-cli login 된 상태).
#   bash release/hf-v31/upload.sh          # 확인만 (올리지 않음)
#   bash release/hf-v31/upload.sh --push   # 올림
set -eu
cd "$(dirname "$0")/../.."
STAGE=~/hf-v31
rm -rf "$STAGE" && mkdir -p "$STAGE/.model/llm"
cp out/themaker-ko-v31-0.8b-Q4_K_M.gguf "$STAGE/.model/llm/themaker-ko.gguf"
cp out/themaker-en-v31-0.8b-Q4_K_M.gguf "$STAGE/.model/llm/themaker-en.gguf"
cp release/hf-v31/VERSION "$STAGE/.model/VERSION"
cp release/hf-v31/README.md "$STAGE/README.md"
# VERSION에 적힌 sha256과 실제 파일이 같은지 (두 파일만)
cd "$STAGE/.model"
grep -E "\./llm/themaker-(ko|en)\.gguf$" VERSION | sha256sum -c
cd "$STAGE"
if [ "${1:-}" = "--push" ]; then
    huggingface-cli upload leeyunjai/themaker . . --commit-message "더메이커 KO·EN v3.1"
else
    echo "확인 끝. 올리려면: bash release/hf-v31/upload.sh --push"
fi
