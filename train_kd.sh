#!/usr/bin/env bash
# 증류판(kd): 큰 Qwen3.5 선생에서 0.8B 학생으로 (학습 PC에서, 한 번에 끝까지). 기본은 한국어만.
#
#   cd ~/openpibo-chat && bash train_kd.sh > logs/train-kd.log 2>&1
#   LANGS="ko en" bash train_kd.sh
#
# 1. 선생: Qwen3.5-4B를 v3.1과 같은 데이터로 학습 (train.py, 메모리 때문에 adafactor)
# 2. 선생 시험: mytest로 v3.1(0.8B)보다 얼마나 나은지 (선생이 낫지 않으면 증류해도 얻을 게 없음)
# 3. 학생: 원본 Qwen3.5-0.8B를 같은 데이터로, 정답 글 + 선생의 다음 토큰 확률을 같이 배우게 (distill.py)
# 4. 학생 시험: v3.1 · 선생 · kd를 같은 mytest 표에 (results-mytest(-en)/mytest-score.md)
# v3.1과 다른 것은 선생 신호 하나뿐 (같은 데이터, 같은 학습률·바퀴·배치)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LANGS=${LANGS:-ko}
TEACHER=${TEACHER:-Qwen/Qwen3.5-4B}
ALPHA=${ALPHA:-0.5}


score() {   # score <이름> <gguf> <lang>
    local sfx=""; [ "$3" = en ] && sfx="-en"
    $PY score.py answer --gguf "$2" --name "$1" --lang "$3" --heldout "mytest/mytest-chat$sfx.jsonl" \
        --tools-heldout "mytest/mytest-tools$sfx.jsonl" --results "results-mytest$sfx"
}

for lang in $LANGS; do
    if [ "$lang" = ko ]; then sfx=""; extra=""; else sfx="-en"; extra="--extra dataset/extra-en.txt"; fi
    data="dataset/themaker-$lang-chat.jsonl dataset/themaker-$lang-tools.jsonl"   # 기기용: 대화 + 도구 합쳐서
    teacher=runs/teacher-$lang-4b
    student=runs/themaker-$lang-kd

    echo "$(date '+%m-%d %H:%M') [$lang] 1. 선생 학습 → $teacher"
    $PY train.py --base "$TEACHER" --data $data --out "$teacher" --lang "$lang" $extra --lr 1e-5 \
        --batch 1 --accum 32 --optim adafactor
    if [ ! -f "out/teacher-$lang-4b-Q4_K_M.gguf" ]; then
        $PY prune_vocab.py --model "$teacher/final" --out "$teacher/small" --data $data
        $PY export.py --model "$teacher/small" --name "teacher-$lang-4b" --quant Q4_K_M --imatrix $data --lang "$lang"
    fi
    echo "$(date '+%m-%d %H:%M') [$lang] 2. 선생 시험"
    score "teacher-$lang-4b" "out/teacher-$lang-4b-Q4_K_M.gguf" "$lang"

    echo "$(date '+%m-%d %H:%M') [$lang] 3. 증류 학습 → $student (alpha $ALPHA)"
    $PY distill.py --student Qwen/Qwen3.5-0.8B --teacher "$teacher/final" --data $data --out "$student" \
        --lang "$lang" $extra --alpha "$ALPHA" --lr 2e-5 --batch 2 --accum 16
    $PY prune_vocab.py --model "$student/final" --out "$student/small" --data $data
    $PY export.py --model "$student/small" --name "themaker-$lang-kd-0.8b" --quant Q4_K_M --imatrix $data --lang "$lang"

    echo "$(date '+%m-%d %H:%M') [$lang] 4. 증류판 시험"
    score "themaker-$lang-kd" "out/themaker-$lang-kd-0.8b-Q4_K_M.gguf" "$lang"
    names=()
    for n in "themaker-$lang-v31" "teacher-$lang-4b" "themaker-$lang-kd"; do
        [ -f "results-mytest$sfx/answers-$n.json" ] && names+=("$n")
    done
    $PY mytest/score_mytest.py --lang "$lang" --results "results-mytest$sfx" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models "${names[@]}"
done
echo "$(date '+%m-%d %H:%M') 끝"
