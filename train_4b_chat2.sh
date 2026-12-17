#!/usr/bin/env bash
# themaker-4b 도구 없는 판 2차: 지금 4B(runs/themaker-all-4b/final)에서 이어 짧게 학습 (chat4b.py cont 데이터, 도구 목록 없이).
# 1차(처음부터 대화만)는 한국어 대화가 -9·-10%p 떨어져 불합격 → 대화 실력은 지금 4B 것을 그대로 두고 "도구 없이 정직하게"만 더 가르침.
#
#   cd ~/openpibo-chat && git pull && bash train_4b_chat2.sh > logs/train-4b-chat2.log 2>&1
#
# 합격 (1차와 같음, 지금 4B와 견줌): 한국어·영어 각각 확인·이어 묻기가 3%p 넘게 떨어지지 않음,
#   도구 없이 부탁에 한 척(mytest/notools_4b.py, 낱말로 대강) 언어마다 2개 이하 → 합격하면 web/themaker-4b.gguf로 바꿔 올림
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
from=runs/themaker-all-4b/final
run=runs/themaker-chat2-4b
name=themaker-chat2-4b
data=data/train-themaker-chat4b-cont.jsonl
[ -d "$from" ] || { echo "$from 이 없어요 (지금 4B의 학습 결과 폴더)"; exit 1; }

for i in $(seq 1 90); do           # 앞 작업이 GPU를 다 놓을 때까지 (최대 30분)
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done

$PY chat4b.py cont
echo "$(date '+%m-%d %H:%M') 학습 ($from 에서 이어) → $run"
rm -rf "$run"
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
$PY train.py --base "$from" --data "$data" --out "$run" --lang ko --extra /dev/null --lr 5e-6 --epochs 1 \
    --batch 1 --accum 32 --optim adafactor --no-tools
$PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
$PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix "$data" --lang ko

for lang in ko en; do
    sfx=""; [ "$lang" = en ] && sfx="-en"
    res="results-mytest$sfx"
    $PY score.py answer --gguf "out/$name-Q4_K_M.gguf" --name "$name" --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" \
        --tools-heldout mytest/none.jsonl --results "$res"
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models themaker-all-4b themaker-chat-4b "$name"
done
$PY mytest/notools_4b.py --gguf "out/$name-Q4_K_M.gguf"
echo "$(date '+%m-%d %H:%M') 끝"
