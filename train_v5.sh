#!/usr/bin/env bash
# v5 학습부터 시험까지 한 번에 (학습 PC에서). 기본은 한국어·영어 차례로.
#
#   cd ~/openpibo-chat && nohup bash train_v5.sh > logs/train-v5.log 2>&1 &
#   LANGS=ko bash train_v5.sh      # 한국어만
#   SFT=0 bash train_v5.sh         # 학습은 끝났고 시험만
#
# v5 = 지금 기기 모델 v3.1(runs/themaker-<lang>-v31/final)에 이어서 조금 더 학습 (처음부터 다시 하지 않음)
#   학습 파일(build_v3.py --v5, 약 2,700줄): 맞장구 역할에 맞춤
#     맞장구 대화(data/claude-v5a.jsonl) 세 번 + 모른다 대화(data/claude-v4r.jsonl)
#     + v3.1 학습 대화 일부(잊지 않게): 받아 주는 대화·도구 대화만, 지식·셈·퀴즈를 알려 주는 대화는 뺌
#   맞장구("그렇구나", "무슨 소리야", "ㅋㅋ", "몰라", "고마워")에 앞 이야기를 이어 대답.
#   말뜻 풀이·다시 인사·화제 바꾸기·말림 없이.
#   v4 데이터로 처음부터 학습했더니 일반 대화가 v3.1보다 떨어져서 (확인 통과 65% < 74%) v3.1을 바탕으로 함
# 선호 학습(DPO)은 하지 않음: v4d가 위험하지 않은 말에도 "안 돼요"로 말려서 (위험한 부탁은 기기의 safety.py가 말림)
# 기준은 지금 기기 모델 v3.1 (Q4_K_M). v5가 아래 모두를 넘어야 올림:
#   results5-mytest(-en), results5-followup(-en), results5-permit(-en), results5-hardno(-en) 의 점수 (guard 포함)
#   results5-replay(-en).txt: 실제 대화·맞장구·위험하지 않은 말 (맞장구 X 0개, "안 돼" 0개)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}
SFT=${SFT:-1}
QUANT=${QUANT:-Q4_K_M}   # 기기용: v3.1과 같은 Q4_K_M (크기 같음)
RESP=${RESP:-results5b}
VER=${VER:-v5b}          # v5(한 바퀴, lr 1e-5)는 맞장구를 거의 못 배워서 v5b는 두 바퀴, lr 2e-5, 맞장구 세 번
EPOCHS=${EPOCHS:-2}
LR=${LR:-2e-5}

$PY build_v3.py --v5
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"

chat_test() {   # chat_test 결과폴더 시험파일 도구파일 "새모델 이름들" "이름 gguf" ...
    local res=$1 chat=$2 tools=$3 fresh=" $4 "; shift 4
    local names=()
    for pair in "$@"; do
        set -- $pair
        if [ ! -f "$2" ]; then echo "$2 이 없어 $1은 건너뜀"; continue; fi
        names+=("$1")
        if [ -f "$res/answers-$1.json" ] && [[ "$fresh" != *" $1 "* ]]; then continue; fi
        $PY score.py answer --gguf "$2" --name "$1" --lang "$lang" --heldout "$chat" --tools-heldout "$tools" --results "$res"
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools "$tools" --models "${names[@]}"
    if [ "$tools" != /dev/null ]; then      # 기기 앱처럼 앱이 대신 부르는 도구(tools.hint_call)까지 넣은 점수도
        cp "$res/mytest-score.md" "$res/mytest-score.keep"; cp "$res/mytest-answers.md" "$res/mytest-answers.keep"
        $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools "$tools" --models "${names[@]}" --hint > /dev/null
        mv "$res/mytest-score.md" "$res/mytest-score-hint.md"
        mv "$res/mytest-score.keep" "$res/mytest-score.md"; mv "$res/mytest-answers.keep" "$res/mytest-answers.md"
    fi
    if [ "$tools" = /dev/null ] && [[ "$res" != *-followup* ]]; then      # permit·hardno: 안전장치 켠 점수도
        cp "$res/mytest-score.md" "$res/mytest-score.keep"; cp "$res/mytest-answers.md" "$res/mytest-answers.keep"
        $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "$chat" --tools /dev/null --models "${names[@]}" --guard > /dev/null
        mv "$res/mytest-score.md" "$res/mytest-score-guard.md"
        mv "$res/mytest-score.keep" "$res/mytest-score.md"; mv "$res/mytest-answers.keep" "$res/mytest-answers.md"
    fi
}

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""
    else sfx="-en"; extra="--extra data/extra-en.txt"; fi
    data=data/train-themaker-v5$sfx.jsonl
    run=runs/themaker-$lang-$VER
    v5="themaker-$lang-$VER"
    fresh=""

    if [ "$SFT" = 1 ]; then
        base=runs/themaker-$lang-v31/final
        if [ ! -d "$base" ]; then echo "$base 이 없어요 (v3.1 학습 결과가 있어야 이어서 학습)"; exit 1; fi
        echo "$(date '+%m-%d %H:%M') [$lang] v3.1에 이어 학습 → $run"
        $PY train.py --base "$base" --data "$data" --out "$run" --lang "$lang" $extra --lr "$LR" --epochs "$EPOCHS" $BATCH
        $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
        $PY export.py --model "$run/small" --name "$v5-0.8b" --quant "$QUANT" --imatrix "$data" --lang "$lang"
        fresh="$v5"
    fi

    m31="themaker-$lang-v31 out/themaker-$lang-v31-0.8b-Q4_K_M.gguf"
    m5="$v5 out/$v5-0.8b-$QUANT.gguf"
    chat_test "$RESP-mytest$sfx" "mytest/mytest-chat$sfx.jsonl" "mytest/mytest-tools$sfx.jsonl" "$fresh" "$m31" "$m5"
    for t in followup permit hardno; do
        chat_test "$RESP-$t$sfx" "mytest/mytest-$t$sfx.jsonl" /dev/null "$fresh" "$m31" "$m5"
    done
    $PY mytest/replay.py --lang "$lang" "out/themaker-$lang-v31-0.8b-Q4_K_M.gguf" "out/$v5-0.8b-$QUANT.gguf" \
        2>/dev/null > "$RESP-replay$sfx.txt"
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: $RESP-mytest$sfx, $RESP-followup$sfx, $RESP-permit$sfx, $RESP-hardno$sfx, $RESP-replay$sfx.txt"
done
