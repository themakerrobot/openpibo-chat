#!/usr/bin/env bash
# 코딩 도우미를 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기본: 블록 프로그램 4B (code_prog.py, out/themaker-code-prog-4b) → web/themaker-code-4b.gguf
# 예전 블록 찾기 0.8B: SRC=out/themaker-code-cls-0.8b-Q4_K_M.gguf DEST=web/themaker-code-0.8b.gguf bash release/hf-code/upload.sh
# 기기용 .model/ 과 VERSION은 건드리지 않음 (기기에는 넣지 않기로 함: 체험 페이지 "블록 찾기" 탭용).
# README는 release/hf-readme/README.md(표에 이 파일 줄이 있음)를 따로 올림: bash release/hf-readme/upload.sh --push
#   bash release/hf-code/upload.sh          # 확인만: 올릴 파일·크기·sha256
#   bash release/hf-code/upload.sh --push   # 올림
# 원본: train_code_prog.sh
set -eu
cd "$(dirname "$0")/../.."
SRC=${SRC:-out/themaker-code-prog-4b-Q4_K_M.gguf}
DEST=${DEST:-web/themaker-code-4b.gguf}
[ -f "$SRC" ] || { echo "$SRC 이 없어요"; exit 1; }
ls -la "$SRC"
sha256sum "$SRC"
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker "$SRC" "$DEST" --commit-message "코딩 도우미 $(basename "$DEST")"
else
    echo "확인 끝. 올리려면: bash release/hf-code/upload.sh --push"
fi
