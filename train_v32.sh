#!/usr/bin/env bash
# v3.2 학습부터 시험 점수까지 한 번에 (학습 PC에서). 기본은 한국어·영어 차례로.
#
#   cd ~/openpibo-chat && nohup bash train_v32.sh > logs/train-v32.log 2>&1 &
#   LANGS=ko bash train_v32.sh     # 한국어만
#
# v3.1에서 달라진 것 (build_v3.py --v32, data/claude-v32.jsonl):
#   - 도구: 물건 이름으로 말한 색("토마토 색"), 간접 부탁("방이 깜깜해", "내가 뭐 들고 있게?"), 부르면 안 되는 말
#   - 가벼운 상처에는 허락 (v3.1이 종이에 살짝 베여도 병원을 권하던 것)
#   - 세 번째 대답을 한 문장에 정보 하나로 (앞 대화를 섞다가 문장이 깨지던 것)
# 시험 두 가지 (v2·v3.1·v3.2 비교):
#   1. mytest → results-mytest(-en)/mytest-score.md
#   2. 앞 대화 이어받기 시험 → results-followup(-en)/mytest-score.md
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}

$PY build_v3.py --v32
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""; v1=out/themaker-0.8b-Q4_K_M.gguf
    else sfx="-en"; extra="--extra data/extra-en.txt"; v1=out/themaker-en-0.8b-Q4_K_M.gguf; fi
    data=data/train-themaker-v32$sfx.jsonl
    run=runs/themaker-$lang-v32
    new="themaker-$lang-v32"
    echo "$(date '+%m-%d %H:%M') [$lang] 학습 → $run"
    $PY train.py --base Qwen/Qwen3.5-0.8B --data "$data" --out "$run" --lang "$lang" $extra --lr 2e-5 $BATCH
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
    $PY export.py --model "$run/small" --name "$new-0.8b" --quant Q4_K_M --imatrix "$data" --lang "$lang"

    # 1. mytest: 앞에서 받은 대답은 그대로 쓰고 v3.2만 새로
    res="results-mytest$sfx"; chat="mytest/mytest-chat$sfx.jsonl"; tools="mytest/mytest-tools$sfx.jsonl"
    names=()
    for pair in "gemma3-1b out/gemma-3-1b-it-Q4_K_M.gguf" "themaker-$lang-v1 $v1" \
                "themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf" \
                "themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf" \
                "$new out/$new-0.8b-Q4_K_M.gguf"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [ "$1" != "$new" ]; then continue; fi
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout "$tools" --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools "$tools" --models "${names[@]}"

    # 2. 앞 대화 이어받기 시험 (도구 문항 없음)
    res="results-followup$sfx"; chat="mytest/mytest-followup$sfx.jsonl"
    names=()
    for pair in "themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf" \
                "themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf" \
                "$new out/$new-0.8b-Q4_K_M.gguf"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [ "$1" != "$new" ]; then continue; fi
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout /dev/null --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools /dev/null --models "${names[@]}"
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: results-mytest$sfx/mytest-score.md, results-followup$sfx/mytest-score.md"
done
