#!/usr/bin/env bash
# themaker-4b 도구 없는 판 (체험 페이지 "기타 → 대화", 기기에는 안 들어감): 대화만 + 도구 부탁에는 "여기서는 할 수 없어요"
# (chat4b.py). 도구 목록을 한 번도 보여 주지 않고 학습 (train.py --no-tools). 나머지는 train_4b_all.sh와 같게.
#
#   cd ~/openpibo-chat && git pull && bash train_4b_chat.sh > logs/train-4b-chat.log 2>&1
#   CANT=0 bash train_4b_chat.sh ...   # "할 수 없어요" 대화도 빼고 대화 파일만
#
# 합격 (미리 정함, 지금 web/themaker-4b.gguf = themaker-all-4b와 견줌):
#   - 대화: 한국어·영어 각각 확인 통과·이어 묻기 통과가 지금 4B보다 3%p 넘게 떨어지지 않음
#   - 도구 없이 불빛·동작·보기 부탁에 한 척한 대답(mytest/notools_4b.py, 낱말로 대강): 언어마다 2개 이하
# 합격하면 같은 이름(web/themaker-4b.gguf)으로 바꿔 올림 → 체험 페이지는 그대로
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
run=runs/themaker-chat-4b
name=themaker-chat-4b
data=data/train-themaker-chat4b.jsonl

for i in $(seq 1 90); do           # 앞 작업(en2 등)이 GPU를 다 놓을 때까지 (최대 30분)
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done

$PY chat4b.py build
echo "$(date '+%m-%d %H:%M') 학습 → $run"
rm -rf "$run"
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
$PY train.py --base Qwen/Qwen3.5-4B --data "$data" --out "$run" --lang ko --extra /dev/null --lr 1e-5 \
    --batch 1 --accum 32 --optim adafactor --no-tools
$PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
$PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix "$data" --lang ko

for lang in ko en; do
    sfx=""; [ "$lang" = en ] && sfx="-en"
    res="results-mytest$sfx"
    # 지금 4B 대답이 없으면 먼저 (대화 질문은 원래 도구 없이 물음)
    [ -f "$res/answers-themaker-all-4b.json" ] || $PY score.py answer --gguf out/themaker-all-4b-Q4_K_M.gguf --name themaker-all-4b \
        --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" --tools-heldout "mytest/mytest-tools$sfx.jsonl" --results "$res"
    $PY score.py answer --gguf "out/$name-Q4_K_M.gguf" --name "$name" --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" \
        --tools-heldout mytest/none.jsonl --results "$res"
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models themaker-all-4b "$name"
done
for g in out/themaker-all-4b-Q4_K_M.gguf "out/$name-Q4_K_M.gguf"; do
    $PY mytest/notools_4b.py --gguf "$g"
done
echo "$(date '+%m-%d %H:%M') 끝"
