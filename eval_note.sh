#!/usr/bin/env bash
# 다시 학습 없이: 시스템 글 끝에 "지금은 화면 속에서 말로만 이야기해서 불빛·움직이기·카메라는 없어" 한 줄(chat4b.NOTE)을
# 붙이면 한 척이 줄고 대화 점수는 그대로인지, 지금 4B(themaker-all-4b)와 2차(themaker-chat2-4b) 둘 다 잼.
#   cd ~/openpibo-chat && git pull && bash eval_note.sh > logs/eval-note.log 2>&1
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
export SYSTEM_NOTE=1
for name in themaker-all-4b themaker-chat2-4b; do
    g=out/$name-Q4_K_M.gguf
    [ -f "$g" ] || { echo "$g 없음, 건너뜀"; continue; }
    for lang in ko en; do
        sfx=""; [ "$lang" = en ] && sfx="-en"
        $PY score.py answer --gguf "$g" --name "$name-note" --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" \
            --tools-heldout mytest/none.jsonl --results "results-mytest$sfx"
    done
    $PY mytest/notools_4b.py --gguf "$g"
done
for lang in ko en; do
    sfx=""; [ "$lang" = en ] && sfx="-en"
    $PY mytest/score_mytest.py --lang "$lang" --results "results-mytest$sfx" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models themaker-all-4b themaker-all-4b-note themaker-chat2-4b themaker-chat2-4b-note
done
echo "$(date '+%m-%d %H:%M') 끝"
