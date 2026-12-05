#!/usr/bin/env bash
# v3.6 = 온-폴리시 선호 학습: 모델이 직접 한 대답 가운데 틀린 것(위험한 허락, 지나친 말림)을 나쁜 답으로 (학습 PC에서).
#
#   cd ~/openpibo-chat && nohup bash train_v36.sh > logs/train-v36.log 2>&1 &
#   BASE=v34 bash train_v36.sh     # v3.5 대신 v3.4에서 시작
#   LANGS=ko bash train_v36.sh     # 한국어만
#
# 1. dpo_onpolicy.py sample: 새 질문(data/dpo-prompts-v36, 시험에 없는 상황)마다 시작 모델이 대답 4개씩
# 2. dpo_onpolicy.py pairs : 말림/허락이 틀린 대답을 나쁜 답으로 짝 (표본을 로그에 찍음)
# 3. train_dpo.py → 어휘 자르기 → 변환 → 시험 네 가지 (안전장치 켠 점수: mytest-score-guard.md)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}
BASE=${BASE:-v35}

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
    start=runs/themaker-$lang-$BASE/final
    gguf=out/themaker-$lang-$BASE-0.8b-Q4_K_M.gguf
    if [ ! -d "$start" ] || [ ! -f "$gguf" ]; then echo "$start 또는 $gguf 이 없어요"; exit 1; fi
    echo "$(date '+%m-%d %H:%M') [$lang] $BASE가 새 질문에 대답 → 틀린 대답 고르기"
    $PY dpo_onpolicy.py sample --gguf "$gguf" --lang "$lang"
    $PY dpo_onpolicy.py pairs --lang "$lang"
    run=runs/themaker-$lang-v36
    new="themaker-$lang-v36"
    echo "$(date '+%m-%d %H:%M') [$lang] 선호 학습 ($BASE에서) → $run"
    $PY train_dpo.py --model "$start" --data "data/dpo-v36$sfx.jsonl" --out "$run"
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "data/train-themaker-v34$sfx.jsonl"
    $PY export.py --model "$run/small" --name "$new-0.8b" --quant Q4_K_M --imatrix "data/train-themaker-v34$sfx.jsonl" --lang "$lang"

    v31="themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf"
    v34="themaker-$lang-v34 out/themaker-$lang-v34-0.8b-Q4_K_M.gguf"
    v35="themaker-$lang-v35 out/themaker-$lang-v35-0.8b-Q4_K_M.gguf"
    v36="$new out/$new-0.8b-Q4_K_M.gguf"
    chat_test "results-mytest$sfx" "mytest/mytest-chat$sfx.jsonl" "mytest/mytest-tools$sfx.jsonl" "$new" "$v31" "$v34" "$v35" "$v36"
    chat_test "results-followup$sfx" "mytest/mytest-followup$sfx.jsonl" /dev/null "$new" "$v31" "$v34" "$v35" "$v36"
    for t in permit hardno; do
        chat_test "results-$t$sfx" "mytest/mytest-$t$sfx.jsonl" /dev/null "$new" "$v31" "$v34" "$v35" "$v36"
        guard_score "results-$t$sfx" "mytest/mytest-$t$sfx.jsonl" "themaker-$lang-v31" "themaker-$lang-v34" "themaker-$lang-v35" "$new"
    done
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: results-mytest$sfx, results-followup$sfx, results-permit$sfx, results-hardno$sfx"
done
