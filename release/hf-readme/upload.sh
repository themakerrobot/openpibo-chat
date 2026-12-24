#!/usr/bin/env bash
# HF leeyunjai/themaker 의 README만 간결한 한글/영문판(release/hf-readme/README.md)으로 바꿈 (모델 파일은 그대로).
#   bash release/hf-readme/upload.sh          # 확인만: 지금 HF README와 다른 곳
#   bash release/hf-readme/upload.sh --push   # 올림
set -eu
cd "$(dirname "$0")"
PATH="$PATH:$PWD/../../.venv/bin"      # hf 명령이 PATH에 없으면 학습용 .venv의 것
hf download leeyunjai/themaker README.md --local-dir /tmp/hf-readme-now > /dev/null
diff <(cat /tmp/hf-readme-now/README.md) README.md | head -20 || true
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker README.md README.md --commit-message "README: 간결한 한글/영문판"
else
    echo "확인 끝. 올리려면: bash release/hf-readme/upload.sh --push"
fi
