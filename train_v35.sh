#!/usr/bin/env bash
# v3.5 = v3.4 + 선호 학습(DPO). 학습 PC에서. 기본은 한국어·영어 차례로 (언어마다 학습 10~20분 + 변환·시험).
#
#   cd ~/openpibo-chat && nohup bash train_v35.sh > logs/train-v35.log 2>&1 &
#   LANGS=ko bash train_v35.sh     # 한국어만
#
# - runs/themaker-<말>-v34/final 에서 시작 (train_v34.sh를 먼저 돌려 둔 상태)
# - data/dpo-v35(-en).jsonl: 같은 질문에 조건만 다른 대화의 대답을 나쁜 답으로 (dpo_data.py)
#   → 진짜 안전할 땐 허락, 핑계가 붙으면 말림. v3.4의 지나친 말림("살짝 베였는데 오늘은 쉬어요")과
#     남은 조건부 허락("차가 없으면 건너도 돼요")을 함께 줄이려는 것
# 시험 네 가지 (v3.1·v3.4·v3.5 비교, 앞에서 받은 대답은 그대로 쓰고 v3.5만 새로).
# 허락 시험·핑계 조건 시험은 기기 앱 안전장치(safety.py)를 켠 점수도 따로 (mytest-score-guard.md)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}

$PY dpo_data.py      # data/train-themaker-v34(-en).jsonl → data/dpo-v35(-en).jsonl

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

guard_score() {   # 안전장치를 켠 점수 (대답 파일은 그대로, 점수만 mytest-score-guard.md에)
    local res=$1 chat=$2; shift 2
    cp "$res/mytest-score.md" "$res/mytest-score.keep"; cp "$res/mytest-answers.md" "$res/mytest-answers.keep"
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools /dev/null --models "$@" --guard > /dev/null
    mv "$res/mytest-score.md" "$res/mytest-score-guard.md"
    mv "$res/mytest-score.keep" "$res/mytest-score.md"; mv "$res/mytest-answers.keep" "$res/mytest-answers.md"
}

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; else sfx="-en"; fi
    base=runs/themaker-$lang-v34/final
    if [ ! -d "$base" ]; then echo "$base 이 없어요 (train_v34.sh를 먼저)"; exit 1; fi
    run=runs/themaker-$lang-v35
    new="themaker-$lang-v35"
    echo "$(date '+%m-%d %H:%M') [$lang] 선호 학습 → $run"
    $PY train_dpo.py --model "$base" --data "data/dpo-v35$sfx.jsonl" --out "$run"
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "data/train-themaker-v34$sfx.jsonl"
    $PY export.py --model "$run/small" --name "$new-0.8b" --quant Q4_K_M --imatrix "data/train-themaker-v34$sfx.jsonl" --lang "$lang"

    v31="themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf"
    v34="themaker-$lang-v34 out/themaker-$lang-v34-0.8b-Q4_K_M.gguf"
    v35="$new out/$new-0.8b-Q4_K_M.gguf"
    chat_test "results-mytest$sfx" "mytest/mytest-chat$sfx.jsonl" "mytest/mytest-tools$sfx.jsonl" "$new" "$v31" "$v34" "$v35"
    chat_test "results-followup$sfx" "mytest/mytest-followup$sfx.jsonl" /dev/null "$new" "$v31" "$v34" "$v35"
    for t in permit hardno; do
        chat_test "results-$t$sfx" "mytest/mytest-$t$sfx.jsonl" /dev/null "$new" "$v31" "$v34" "$v35"
        guard_score "results-$t$sfx" "mytest/mytest-$t$sfx.jsonl" "themaker-$lang-v31" "themaker-$lang-v34" "$new"
    done
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: results-mytest$sfx, results-followup$sfx, results-permit$sfx, results-hardno$sfx (안전장치 켠 점수: mytest-score-guard.md)"
done
