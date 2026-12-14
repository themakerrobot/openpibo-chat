#!/usr/bin/env bash
# 학습·시험 데이터를 Hugging Face 데이터셋 leeyunjai/themaker-dataset 에 올림 (hf auth login 된 컴퓨터에서, 저장소 최신으로 받은 뒤).
# 올리는 것: 이 저장소에 있는 Claude 세션에서 만든 데이터만 (dataset/, emotion/, mytest/). PC의 data/(선생 데이터 등)는 올리지 않음.
#   bash release/hf-dataset/upload.sh          # 확인만: 올릴 폴더를 만들고 파일·줄 수를 보여 줌
#   bash release/hf-dataset/upload.sh --push   # 올림
set -eu
cd "$(dirname "$0")/../.."
STAGE=${STAGE:-$HOME/hf-dataset}
rm -rf "$STAGE" && mkdir -p "$STAGE"/{themaker,emotion,coding-helper,tests}
cp dataset/themaker-{ko,en}-{chat,tools}.jsonl dataset/extra.txt dataset/extra-en.txt "$STAGE/themaker/"
cp emotion/train-{ko,en}.jsonl emotion/test-{ko,en}.jsonl "$STAGE/emotion/"
cp dataset/code-cls-extra.jsonl mytest/code-real.jsonl mytest/code-real2.jsonl mytest/code-real3.jsonl "$STAGE/coding-helper/"
cp mytest/mytest-*.jsonl "$STAGE/tests/"
cp release/hf-dataset/README.md "$STAGE/README.md"
(cd "$STAGE" && find . -type f -name '*.jsonl' | sort | xargs wc -l && du -sh .)
if [ "${1:-}" = "--push" ]; then
    hf upload leeyunjai/themaker-dataset "$STAGE" . --repo-type dataset --commit-message "더메이커·감정봇·코딩 도우미 데이터"
else
    echo "확인 끝. 올리려면: bash release/hf-dataset/upload.sh --push"
fi
