#!/usr/bin/env bash
# themaker 일반 전용 모델(스무고개·영어 친구)을 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기기용 .model/ 과 VERSION은 건드리지 않음 (체험 페이지 탭용). 원본: train_general.sh
#   bash release/hf-general/upload.sh          # 확인만: 올릴 파일·크기·sha256·시험 판정
#   bash release/hf-general/upload.sh --push   # 올림
# 크기를 바꾸려면: TQ=0.8b EN=2b bash release/hf-general/upload.sh  (체험 페이지 index.html의 주소도 같이 바꿔야 함)
set -eu
cd "$(dirname "$0")/../.."
PUSH=${1:-}
QUANT=${QUANT:-Q4_K_M}
TQ=${TQ:-2b}
EN=${EN:-4b}
PAIRS=("out/themaker-twentyq-$TQ-$QUANT.gguf web/themaker-twentyq-$TQ.gguf results-general/twentyq-themaker-twentyq-$TQ-$QUANT.md"
       "out/themaker-english-$EN-$QUANT.gguf web/themaker-english-$EN.gguf results-general/eng-friend-themaker-english-$EN-$QUANT.md")
for p in "${PAIRS[@]}"; do
    set -- $p
    [ -f "$1" ] || { echo "$1 이 없어요"; exit 1; }
    ls -la "$1"; sha256sum "$1"
    grep -h "판정" "$3" 2>/dev/null || echo "  (시험 결과 $3 없음)"
done
if [ "$PUSH" = "--push" ]; then
    for p in "${PAIRS[@]}"; do
        set -- $p
        hf upload leeyunjai/themaker "$1" "$2" --commit-message "themaker $(basename "$2")"
    done
else
    echo "확인 끝. 판정이 둘 다 합격이면 올리기: bash release/hf-general/upload.sh --push"
fi
