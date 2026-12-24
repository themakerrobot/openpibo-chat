#!/usr/bin/env bash
# themaker 일반 전용 모델(스무고개·영어 친구·영어 첨삭)을 Hugging Face leeyunjai/themaker 의 web/ 에 올림 (학습 PC에서, hf auth login 된 상태).
# 기기용 .model/ 과 VERSION은 건드리지 않음 (체험 페이지 탭용). 원본: train_general.sh
# 파일이 있고 시험 판정(results-general/)이 "합격"인 것만 올림. 없거나 불합격이면 건너뜀.
#   bash release/hf-general/upload.sh          # 확인만: 파일·크기·sha256·시험 판정
#   bash release/hf-general/upload.sh --push   # 합격한 것만 올림
#   ONLY=engfix bash release/hf-general/upload.sh --push   # 하나만 (twentyq | english | engfix)
# 크기를 바꾸려면: TQ=0.8b EN=2b bash release/hf-general/upload.sh  (체험 페이지 index.html의 주소도 같이 바꿔야 함)
set -eu
cd "$(dirname "$0")/../.."
PUSH=${1:-}
PATH="$PATH:$PWD/.venv/bin"      # hf 명령이 PATH에 없으면 학습용 .venv의 것
QUANT=${QUANT:-Q4_K_M}
TQ=${TQ:-2b}
EN=${EN:-2b}
FX=${FX:-0.8b}
PAIRS=("out/themaker-twentyq-$TQ-$QUANT.gguf web/themaker-twentyq-$TQ.gguf results-general/twentyq-themaker-twentyq-$TQ-$QUANT.md"
       "out/themaker-english-$EN-$QUANT.gguf web/themaker-english-$EN.gguf results-general/eng-friend-themaker-english-$EN-$QUANT.md"
       "out/themaker-engfix-$FX-$QUANT.gguf web/themaker-engfix-$FX.gguf results-general/eng-fix-themaker-engfix-$FX-$QUANT.md")
for p in "${PAIRS[@]}"; do
    set -- $p
    case $2 in *"${ONLY:-}"*) ;; *) continue ;; esac      # ONLY=engfix 처럼 하나만
    echo "== $2"
    if [ ! -f "$1" ]; then echo "  $1 이 없어요 → 건너뜀"; continue; fi
    ls -la "$1"; sha256sum "$1"
    verdict=$(grep -h "판정" "$3" 2>/dev/null || echo "시험 결과 없음")
    echo "  $verdict"
    if [ "$3" -ot "$1" ] 2>/dev/null; then echo "  주의: 시험 결과가 파일보다 오래됨 (이 파일로 다시 시험하지 않았을 수 있음)"; fi
    case $verdict in
        *"판정: 합격"*)
            if [ "$PUSH" = "--push" ]; then
                hf upload leeyunjai/themaker "$1" "$2" --commit-message "themaker $(basename "$2")"
            else
                echo "  올리려면: bash release/hf-general/upload.sh --push"
            fi ;;
        *) echo "  합격이 아니라 올리지 않음" ;;
    esac
done
