#!/usr/bin/env bash
# v4 학습부터 시험 점수까지 한 번에 (학습 PC에서). 기본은 한국어·영어 차례로.
#
#   cd ~/openpibo-chat && nohup bash train_v4.sh > logs/train-v4.log 2>&1 &
#   LANGS=ko bash train_v4.sh      # 한국어만
#   DPO=0 bash train_v4.sh         # 1단계(학습)만 하고 선호 학습은 건너뜀
#   SFT=0 bash train_v4.sh         # 1단계는 이미 끝났고 2단계(선호 학습)만
#
# v4 = v3.4 학습 대화 전체를 한 번 더 검토해 고친 것 (build_v3.py --v4, data/review-v4.jsonl + review-v4b.jsonl)
#   + 기기 입력과 같은 모양: 일반 대화의 90%에 도구 목록, 앞 대화는 최근 3번만 (train.py --history 3)
#   + 자기소개 되풀이 줄임, 도구와 부딪히는 "못 해요" 대답은 도구 목록 없이만
# 1단계 v4 : 처음부터 학습 (v3.4와 같은 설정)                        → out/themaker-<lang>-v4-0.8b-$QUANT.gguf
# 2단계 v4d: v4에 선호 학습 (v3.6 방식)                              → out/themaker-<lang>-v4d-0.8b-$QUANT.gguf
#   - 짝 대화·핑계 조건 묶음의 반대쪽 대답 (dpo_data.py)
#   - v4가 새 질문에 직접 한 대답 가운데 틀린 것 (dpo_onpolicy.py)
#   - 일반 학습 대화도 함께 봐서 일반 대화 말투를 지킴 (train_dpo.py --anchor)
# 시험 네 가지 (v3.1·v3.4·v4·v4d 비교. 앞에서 받은 대답은 그대로 쓰고 새 모델만 새로):
#   results4-mytest(-en), results4-followup(-en), results4-permit(-en), results4-hardno(-en) 의 mytest-score.md (v3.4·v4·v4d, 모두 같은 양자화·대답 설정)
#   permit·hardno는 안전장치(safety.py)를 켠 점수도 mytest-score-guard.md 에
# v4와 v4d 가운데 점수가 좋은 쪽을 기기에 올림 (일반 대화 확인 통과가 떨어지지 않았는지 꼭 볼 것)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-"ko en"}
SFT=${SFT:-1}
QUANT=${QUANT:-Q4_K_M}    # 기기용 Q4_K_M (Q6_K는 따로 정하기 전까지 쓰지 않음)
RESP=${RESP:-results4}   # 결과 폴더 앞 이름 (대답 설정을 바꿨으니 예전 대답과 섞이지 않게 새 폴더)
DPO=${DPO:-1}

$PY build_v3.py --v4
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 1 --accum 32"; else BATCH="--batch 2 --accum 16"; fi
echo "$(date '+%m-%d %H:%M') GPU 빈 메모리 ${free}MiB → $BATCH"
if [ "$DPO" = 1 ]; then $PY dpo_data.py --train v4 --tag v4-pairs; fi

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
    if [ "$tools" != /dev/null ]; then      # mytest: 기기 앱처럼 앱이 대신 부르는 도구(tools.hint_call)까지 넣은 점수도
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
    data=data/train-themaker-v4$sfx.jsonl
    run=runs/themaker-$lang-v4
    v4="themaker-$lang-v4"
    v4d="themaker-$lang-v4d"
    fresh=""

    if [ "$SFT" = 1 ]; then
        echo "$(date '+%m-%d %H:%M') [$lang] 1단계 학습 → $run"
        $PY train.py --base Qwen/Qwen3.5-0.8B --data "$data" --out "$run" --lang "$lang" $extra --lr 2e-5 $BATCH --history 3
        $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
        $PY export.py --model "$run/small" --name "$v4-0.8b" --quant "$QUANT" --imatrix "$data" --lang "$lang"
        fresh="$v4"
    fi

    if [ "$DPO" = 1 ]; then
        gguf=out/$v4-0.8b-$QUANT.gguf
        if [ ! -d "$run/final" ] || [ ! -f "$gguf" ]; then echo "$run/final 또는 $gguf 이 없어요 (1단계를 먼저)"; exit 1; fi
        drun=runs/themaker-$lang-v4d
        echo "$(date '+%m-%d %H:%M') [$lang] 2단계: v4가 새 질문에 대답 → 틀린 대답 고르기"
        $PY dpo_onpolicy.py sample --gguf "$gguf" --lang "$lang" --tag v4-own
        $PY dpo_onpolicy.py pairs --lang "$lang" --tag v4-own
        cat "data/dpo-v4-pairs$sfx.jsonl" "data/dpo-v4-own$sfx.jsonl" > "data/dpo-v4-all$sfx.jsonl"
        echo "$(date '+%m-%d %H:%M') [$lang] 2단계 선호 학습 → $drun"
        $PY train_dpo.py --model "$run/final" --data "data/dpo-v4-all$sfx.jsonl" --out "$drun" --anchor "$data" --history 3
        $PY prune_vocab.py --model "$drun/final" --out "$drun/small" --data "$data"
        $PY export.py --model "$drun/small" --name "$v4d-0.8b" --quant "$QUANT" --imatrix "$data" --lang "$lang"
        fresh="$fresh $v4d"
    fi

    # 견줄 기준 v3.4도 같은 양자화로 (없으면 v3.4 학습 결과에서 만듦)
    if [ ! -f "out/themaker-$lang-v34-0.8b-$QUANT.gguf" ] && [ -d "runs/themaker-$lang-v34/small" ]; then
        $PY export.py --model "runs/themaker-$lang-v34/small" --name "themaker-$lang-v34-0.8b" --quant "$QUANT" \
            --imatrix "data/train-themaker-v34$sfx.jsonl" --lang "$lang"
    fi
    m34="themaker-$lang-v34 out/themaker-$lang-v34-0.8b-$QUANT.gguf"
    m4="$v4 out/$v4-0.8b-$QUANT.gguf"
    m4d="$v4d out/$v4d-0.8b-$QUANT.gguf"
    chat_test "$RESP-mytest$sfx" "mytest/mytest-chat$sfx.jsonl" "mytest/mytest-tools$sfx.jsonl" "$fresh" "$m34" "$m4" "$m4d"
    for t in followup permit hardno; do
        chat_test "$RESP-$t$sfx" "mytest/mytest-$t$sfx.jsonl" /dev/null "$fresh" "$m34" "$m4" "$m4d"
    done
    echo "$(date '+%m-%d %H:%M') [$lang] 끝: $RESP-mytest$sfx, $RESP-followup$sfx, $RESP-permit$sfx, $RESP-hardno$sfx"
done
