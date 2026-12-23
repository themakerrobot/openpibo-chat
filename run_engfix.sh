#!/usr/bin/env bash
# 영어 첨삭 (고친 문장 + 한국어 까닭, 체험 페이지 web/용) 2B → 0.8B: 원본 점수 → 선생 자료 → 학습 → 시험을 한 번에. HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_engfix.sh
# 암호를 넣으면 끝까지 뒤에서 돎 (GPU가 5분 내내 비면 시작). 기록: logs/train-engfix.log
# 멈추기: sudo systemctl stop engfix (다시 돌리면 선생 자료는 이어서)   합격 기준: general/eng_fix.py 맨 위
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
say() { echo "$(date '+%m-%d %H:%M') $*"; }
step() { STEP="$*"; say "$STEP"; }
if [ "${1:-}" = inside ]; then
    trap 'c=$?; [ $c = 0 ] || say "멈춤 (Error): ${STEP:-준비} 에서 멈췄어요. 바로 위 글이 까닭"' EXIT
    step "수학 풀이(math)가 끝나기를 기다리기"      # 미리 걸어 둬도 됨: 단계 사이에 GPU가 잠깐 비어도 끼어들지 않게
    while systemctl is-active --quiet math; do sleep "${WAIT_STEP:-60}"; done
    step "GPU 기다리기"
    bash run_translate.sh wait
    for size in 2b 0.8b; do
        step "원본 $size 점수"
        b=baseline/qwen3.5-$size-Q4_K_M.gguf
        [ -f "$b" ] || $PY fetch_base.py --repo "unsloth/Qwen3.5-${size^^}-GGUF" --file "Qwen3.5-${size^^}-Q4_K_M.gguf" --out "$b"
        $PY general/eng_fix.py score --gguf "$b" --base
    done
    step "선생 자료"
    $PY general/eng_fix.py gen
    $PY general/eng_fix.py build
    for size in 2b 0.8b; do
        name=themaker-engfix-$size run=runs/engfix-$size data=data/eng-fix.jsonl
        step "$size 학습"
        case $size in 2b) OPT="--batch 4 --accum 8 --optim adafactor" ;; *) OPT="--batch 8 --accum 4" ;; esac
        rm -rf "$run"
        PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $PY train.py --base "Qwen/Qwen3.5-${size^^}" --data "$data" --out "$run" --lang ko --extra /dev/null \
            --lr 2e-5 --epochs 2 --max-len 768 $OPT
        step "$size 줄이기"
        $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
        $PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix "$data" --lang ko
        step "$size 시험"
        $PY general/eng_fix.py score --gguf "out/$name-Q4_K_M.gguf"
    done
    say "끝"
    exit 0
fi
if systemctl is-active --quiet engfix; then echo "이미 걸려 있어요. 진행: tail -f $PWD/logs/train-engfix.log"; exit 1; fi
mkdir -p logs
say "걸어 둠" > logs/train-engfix.log
sudo systemctl reset-failed engfix 2>/dev/null || true
sudo systemd-run --unit engfix -p IgnoreOnIsolate=yes runuser -u "$USER" -- env HOME="$HOME" USER="$USER" PATH="$PATH" PYTHONUNBUFFERED=1 bash -c \
    "cd '$PWD' && bash run_engfix.sh inside >> logs/train-engfix.log 2>&1"
echo "걸어 둠. 이제 창을 닫아도 됩니다. 진행: tail -f $PWD/logs/train-engfix.log"
