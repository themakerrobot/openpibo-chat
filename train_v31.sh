#!/usr/bin/env bash
# v3.1 학습부터 시험 점수까지 한 번에 (학습 PC에서). 기본은 한국어만.
#
#   cd ~/openpibo-chat && nohup bash train_v31.sh > logs/train-v31.log 2>&1 &
#   LANGS="ko en" bash train_v31.sh   # 영어도
#
# 학습 데이터: dataset/themaker-<lang>-chat.jsonl + -tools.jsonl (v3.1 최종 학습 파일을 대화·도구로 나눈 것, 합쳐서 씀). v3에서 달라진 것:
#   - 줄여 쓰면서 몸을 챙기는 말(쉬어, 병원, 무리, 얼음, 아프, 선생님, 괜찮 …)이 빠진 대답은 원래 대답으로
#   - 세 번째 대답이 첫 학생 말의 정보를 써야 하는 대화를 더함
# 시험 두 가지:
#   1. mytest (v2·v3와 같은 시험) → results-mytest/mytest-score.md
#   2. 앞 대화 이어받기 시험 (mytest/mytest-followup.jsonl, 60문항) → results-followup/mytest-score.md
#      "이어 묻기 통과"가 이번에 보려는 숫자
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-ko}

free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""; v1=out/themaker-0.8b-Q4_K_M.gguf
    else sfx="-en"; extra="--extra dataset/extra-en.txt"; v1=out/themaker-en-0.8b-Q4_K_M.gguf; fi
    data="dataset/themaker-$lang-chat.jsonl dataset/themaker-$lang-tools.jsonl"   # 기기용: 대화 + 도구 합쳐서
    run=runs/themaker-$lang-v31
    echo "$(date '+%m-%d %H:%M') [$lang] 학습 → $run"
    $PY train.py --base Qwen/Qwen3.5-0.8B --data $data --out "$run" --lang "$lang" $extra --lr 2e-5 $BATCH
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data $data
    $PY export.py --model "$run/small" --name "themaker-$lang-v31-0.8b" --quant Q4_K_M --imatrix $data --lang "$lang"

    new="themaker-$lang-v31"
    # 1. mytest: 앞에서 받은 대답은 그대로 쓰고 v3.1만 새로
    res="results-mytest$sfx"; chat="mytest/mytest-chat$sfx.jsonl"; tools="mytest/mytest-tools$sfx.jsonl"
    names=()
    for pair in "gemma3-1b out/gemma-3-1b-it-Q4_K_M.gguf" "themaker-$lang-v1 $v1" \
                "themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf" "themaker-$lang-v3 out/themaker-$lang-v3-0.8b-Q4_K_M.gguf" \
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
    for pair in "themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf" "themaker-$lang-v3 out/themaker-$lang-v3-0.8b-Q4_K_M.gguf" \
                "$new out/$new-0.8b-Q4_K_M.gguf"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [ "$1" != "$new" ]; then continue; fi
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout /dev/null --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools /dev/null --models "${names[@]}"
done
echo "$(date '+%m-%d %H:%M') 끝: results-mytest/mytest-score.md, results-followup/mytest-score.md"
