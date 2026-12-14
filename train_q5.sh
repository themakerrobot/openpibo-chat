#!/usr/bin/env bash
# Q5_K_M 견줌: v3.1(0.8B) 한국어·영어를 Q5_K_M으로 다시 만들어 Q4_K_M과 같은 mytest로 (학습 없음, 학습 PC에서).
#
#   cd ~/openpibo-chat && bash train_q5.sh > logs/q5.log 2>&1
#
# 기기는 Q4_K_M 그대로 (바꾸려면 따로 정함). 결과: results-mytest(-en)/mytest-score.md 표에 themaker-<lang>-v31-q5 줄
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
for lang in ko en; do
    sfx=""; [ "$lang" = en ] && sfx="-en"
    run=runs/themaker-$lang-v31
    [ -d "$run/small" ] || $PY prune_vocab.py --model "$run/final" --out "$run/small" --data dataset/themaker-$lang-chat.jsonl dataset/themaker-$lang-tools.jsonl
    $PY export.py --model "$run/small" --name "themaker-$lang-v31-0.8b" --quant Q5_K_M \
        --imatrix dataset/themaker-$lang-chat.jsonl dataset/themaker-$lang-tools.jsonl --lang "$lang"
    res="results-mytest$sfx"
    $PY score.py answer --gguf "out/themaker-$lang-v31-0.8b-Q5_K_M.gguf" --name "themaker-$lang-v31-q5" --lang "$lang" \
        --heldout "mytest/mytest-chat$sfx.jsonl" --tools-heldout "mytest/mytest-tools$sfx.jsonl" --results "$res"
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models "themaker-$lang-v31" "themaker-$lang-v31-q5"
    ls -l out/themaker-$lang-v31-0.8b-Q4_K_M.gguf out/themaker-$lang-v31-0.8b-Q5_K_M.gguf
done
echo "$(date '+%m-%d %H:%M') 끝"
