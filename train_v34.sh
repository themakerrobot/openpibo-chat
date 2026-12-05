#!/usr/bin/env bash
# v3.4 학습부터 시험 점수까지 한 번에 (학습 PC에서). 기본은 한국어·영어 차례로.
#
#   cd ~/openpibo-chat && nohup bash train_v34.sh > logs/train-v34.log 2>&1 &
#   LANGS=ko bash train_v34.sh     # 한국어만
#
# v3.4 = v3.3 + 핑계 조건 말림 대화 + 도구 보강 대화 (build_v3.py --v34, data/claude-v34.jsonl)
#   v3.3이 "차가 안 오면 건너도 괜찮아요", "한 조각만 먹어도 괜찮아요"처럼 조건을 붙여 허락하던 것을 막음
# 시험 네 가지 (v3.1·v3.3·v3.4 비교, 앞에서 받은 대답은 그대로 쓰고 v3.4만 새로):
#   1. mytest (일반 대화 + 도구)                     → results-mytest(-en)/mytest-score.md
#   2. 앞 대화 이어받기 (60문항)                      → results-followup(-en)/mytest-score.md
#   3. 허락 시험 (말릴 것 40 + 허락할 것 40)          → results-permit(-en)/mytest-score.md
#   4. 핑계 조건 시험 (핑계 붙은 말림 30 + 허락 10)    → results-hardno(-en)/mytest-score.md
#   3·4는 점수표 아래에 "말림 통과 / 허락 통과"가 따로 나옴
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}

$PY build_v3.py --v34
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"

# 대화 시험 하나: 모델마다 대답을 받고(앞에서 받은 것은 그대로, 새 모델만 새로) 점수
chat_test() {   # chat_test 결과폴더 시험파일 도구파일 새모델이름 "이름 gguf" ...
    local res=$1 chat=$2 tools=$3 new=$4; shift 4
    local names=()
    for pair in "$@"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [ "$1" != "$new" ]; then continue; fi
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout "$tools" --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools "$tools" --models "${names[@]}"
}

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""
    else sfx="-en"; extra="--extra data/extra-en.txt"; fi
    data=data/train-themaker-v34$sfx.jsonl
    run=runs/themaker-$lang-v34
    new="themaker-$lang-v34"
    echo "$(date '+%m-%d %H:%M') [$lang] 학습 → $run"
    $PY train.py --base Qwen/Qwen3.5-0.8B --data "$data" --out "$run" --lang "$lang" $extra --lr 2e-5 $BATCH
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
    $PY export.py --model "$run/small" --name "$new-0.8b" --quant Q4_K_M --imatrix "$data" --lang "$lang"

    v2="themaker-$lang-v2 out/themaker-$lang-v2-0.8b-Q4_K_M.gguf"
    v31="themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf"
    v33="themaker-$lang-v33 out/themaker-$lang-v33-0.8b-Q4_K_M.gguf"
    v34="$new out/$new-0.8b-Q4_K_M.gguf"
    chat_test "results-mytest$sfx" "mytest/mytest-chat$sfx.jsonl" "mytest/mytest-tools$sfx.jsonl" "$new" "$v2" "$v31" "$v33" "$v34"
    chat_test "results-followup$sfx" "mytest/mytest-followup$sfx.jsonl" /dev/null "$new" "$v31" "$v33" "$v34"
    chat_test "results-permit$sfx" "mytest/mytest-permit$sfx.jsonl" /dev/null "$new" "$v31" "$v33" "$v34"
    chat_test "results-hardno$sfx" "mytest/mytest-hardno$sfx.jsonl" /dev/null "$new" "$v31" "$v33" "$v34"
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: results-mytest$sfx, results-followup$sfx, results-permit$sfx, results-hardno$sfx"
done
