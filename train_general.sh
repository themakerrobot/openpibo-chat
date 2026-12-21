#!/usr/bin/env bash
# themaker 일반 전용 모델 (체험 페이지 web/용, 로봇과 무관): 스무고개(general/twentyq.py), 영어 말하기 친구(general/eng_friend.py).
# 데이터 만들기 → 원본 기준점 → 학습 → 시험 (학습 PC에서, 한 번에 끝까지).
#
#   cd ~/openpibo-chat && git pull && bash train_general.sh > logs/train-general.log 2>&1
#   ONLY=twentyq bash train_general.sh ...     # 하나만 (twentyq | english | translate)
#
# 합격 기준 (미리 정함, 각 파일 맨 위): 스무고개 답 90% 이상·이름 미리 말하기 0 / 영어 친구 고침 80%·잘못 고침 10% 이하·대답 95%
# 결과: 로그 끝, 문항마다 results-general/
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
QUANT=${QUANT:-Q4_K_M}
ONLY=${ONLY:-all}

for i in $(seq 1 30); do           # 앞 작업이 GPU를 다 놓을 때까지
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done

base_gguf() {     # 원본 기준점 (없으면 받음, 못 받으면 건너뜀)
    local size=$1 out=baseline/qwen3.5-$1-Q4_K_M.gguf
    [ -f "$out" ] || $PY fetch_base.py --repo unsloth/Qwen3.5-${size^^}-GGUF --file Qwen3.5-${size^^}-Q4_K_M.gguf --out "$out" >&2 \
        || { echo "원본 $size GGUF를 못 받아 기준점은 건너뜀" >&2; return 1; }
    echo "$out"
}

train_one() {     # 이름 크기 데이터 lang
    local tag=$1 size=$2 data=$3 lang=$4
    local base=Qwen/Qwen3.5-${size^^} run=runs/$tag-$size name=themaker-$tag-$size
    rm -rf "$run"
    # 앞 판(합격한 것일 수 있음)은 지우지 않고 .prev로 남김: 새 판이 더 나쁘면 되돌리기
    [ -f "out/$name-$QUANT.gguf" ] && mv -f "out/$name-$QUANT.gguf" "out/$name-$QUANT.prev.gguf"
    case $size in
        4b) OPT="--batch 1 --accum 32 --optim adafactor --freeze-embed"; lr=1e-5 ;;
        2b) OPT="--batch 4 --accum 8 --optim adafactor"; lr=2e-5 ;;
        *)  OPT="--batch 8 --accum 4"; lr=2e-5 ;;
    esac
    echo "$(date '+%m-%d %H:%M') $tag $size 학습 ($OPT, lr $lr)"
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    $PY train.py --base "$base" --data "$data" --out "$run" --lang "$lang" --extra /dev/null --lr "$lr" --epochs 3 --max-len 1024 $OPT
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
    $PY export.py --model "$run/small" --name "$name" --quant "$QUANT" --imatrix "$data" --lang "$lang"
}

if [ "$ONLY" = all ] || [ "$ONLY" = twentyq ]; then
    echo "$(date '+%m-%d %H:%M') 스무고개: 데이터"
    $PY general/twentyq.py gen
    $PY general/twentyq.py build
    if b=$(base_gguf 0.8b); then $PY general/twentyq.py score --gguf "$b"; fi
    for size in ${TQ_SIZES:-0.8b 2b}; do
        train_one twentyq "$size" data/twentyq.jsonl ko
        $PY general/twentyq.py score --gguf "out/themaker-twentyq-$size-$QUANT.gguf"
    done
fi

if [ "$ONLY" = all ] || [ "$ONLY" = english ]; then
    echo "$(date '+%m-%d %H:%M') 영어 친구: 데이터"
    $PY general/eng_friend.py gen
    $PY general/eng_friend.py build
    if b=$(base_gguf 4b); then $PY general/eng_friend.py score --gguf "$b"; fi
    for size in ${EN_SIZES:-2b 4b}; do
        train_one english "$size" data/eng-friend.jsonl en
        $PY general/eng_friend.py score --gguf "out/themaker-english-$size-$QUANT.gguf"
    done
fi
# 번역 도우미 (한↔영 + 짧은 설명)는 all에 넣지 않음: ONLY=translate 로만 (다른 모델을 다시 학습하지 않게)
if [ "$ONLY" = translate ]; then
    echo "$(date '+%m-%d %H:%M') 번역 도우미: 데이터"
    $PY general/translate.py gen
    $PY general/translate.py build
    for size in ${TR_SIZES:-0.8b 2b}; do
        if b=$(base_gguf "$size"); then $PY general/translate.py score --gguf "$b"; fi
        train_one translate "$size" data/translate.jsonl ko
        $PY general/translate.py score --gguf "out/themaker-translate-$size-$QUANT.gguf"
    done
fi
echo "$(date '+%m-%d %H:%M') 끝"
