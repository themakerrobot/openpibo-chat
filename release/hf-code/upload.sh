#!/usr/bin/env bash
# 코딩 도우미(블록 찾기, code_cls.py 0.8B)를 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기기용 .model/ 과 VERSION은 건드리지 않음 (기기에는 넣지 않기로 함: 체험 페이지 "블록 찾기" 탭용).
# README는 release/hf-readme/README.md(표에 이 파일 줄이 있음)를 따로 올림: bash release/hf-readme/upload.sh --push
#   bash release/hf-code/upload.sh          # 확인만: 올릴 파일·크기·sha256
#   bash release/hf-code/upload.sh --push   # 올림: web/themaker-code-0.8b.gguf
# 원본: train_code_cls.sh (out/themaker-code-cls-0.8b-Q4_K_M.gguf)
set -eu
cd "$(dirname "$0")/../.."
SRC=${SRC:-out/themaker-code-cls-0.8b-Q4_K_M.gguf}
[ -f "$SRC" ] || { echo "$SRC 이 없어요"; exit 1; }
ls -la "$SRC"
sha256sum "$SRC"
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker "$SRC" web/themaker-code-0.8b.gguf --commit-message "코딩 도우미(블록 찾기) 0.8B"
else
    echo "확인 끝. 올리려면: bash release/hf-code/upload.sh --push"
fi
