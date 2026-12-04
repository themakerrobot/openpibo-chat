#!/usr/bin/env bash
# v3 학습부터 새 시험(mytest) 점수까지 한 번에 (학습 PC에서).
#
#   cd ~/openpibo-chat && nohup bash train_v3.sh > logs/train-v3.log 2>&1 &
#   LANGS=ko bash train_v3.sh      # 한국어만
#
# 1. build_v3.py: v2 학습 파일 + 새로 쓴 대화(data/claude-v3.jsonl) + 줄여 쓴 대답(data/shortened-v3.jsonl)
#    → data/train-themaker-v3.jsonl, data/train-themaker-v3-en.jsonl
# 2. 언어마다 학습(2바퀴, v2와 같은 설정) → 어휘 줄이기 → GGUF(Q4_K_M, imatrix)
#    GPU에 다른 일이 돌고 있으면 한 번에 1개씩(같은 32개 묶음)
# 3. mytest로 gemma3·v1·v2·v3 대답을 받고 점수 → results-mytest/mytest-score.md, results-mytest-en/mytest-score.md
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}

$PY build_v3.py
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""; v1=out/themaker-0.8b-Q4_K_M.gguf
    else sfx="-en"; extra="--extra data/extra-en.txt"; v1=out/themaker-en-0.8b-Q4_K_M.gguf; fi
    data=data/train-themaker-v3$sfx.jsonl
    run=runs/themaker-$lang-v3
    echo "$(date '+%m-%d %H:%M') [$lang] 학습 → $run"
    $PY train.py --base Qwen/Qwen3.5-0.8B --data "$data" --out "$run" --lang "$lang" $extra --lr 2e-5 $BATCH
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
    $PY export.py --model "$run/small" --name "themaker-$lang-v3-0.8b" --quant Q4_K_M --imatrix "$data" --lang "$lang"

    res="results-mytest$sfx"; chat="mytest/mytest-chat$sfx.jsonl"; tools="mytest/mytest-tools$sfx.jsonl"
    names=()
    for pair in "gemma3-1b out/gemma-3-1b-it-Q4_K_M.gguf" "themaker-$lang-v1 $v1" \
                "themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf" "themaker-$lang-v3 out/themaker-$lang-v3-0.8b-Q4_K_M.gguf"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [ "$1" != "themaker-$lang-v3" ]; then continue; fi   # 앞에서 받은 대답은 그대로
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout "$tools" --results "$res" \
            || $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout /dev/null --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools "$tools" --models "${names[@]}"
done
echo "$(date '+%m-%d %H:%M') 끝: results-mytest/mytest-score.md, results-mytest-en/mytest-score.md"
