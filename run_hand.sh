#!/usr/bin/env bash
# 손글씨 읽기 0.8B 작은 시험 학습 (학습 PC에서). HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_hand.sh
# 암호를 넣으면 준비(글꼴·자료·모델 받기)부터 판정까지 모두 뒤에서 돌아감. 창을 닫아도 됨. 기록은 모두 logs/train-hand.log
# 순서: 준비 → GPU가 5분 내내 비면 짧은 예행연습 → HF 1위·원본 점수 → 두 바탕(원본, 1위)에서 학습 → 판정
# 점수가 이상할 때: bash run_hand.sh check
# 진행: tail -f logs/train-hand.log   멈추기: sudo systemctl stop hand
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
MODELS="Qwen/Qwen3.5-0.8B ATH-MaaS/OvisOCR3"
say() { echo "$(date '+%m-%d %H:%M') $*"; }
if [ "${1:-}" = inside ]; then
    trap 'c=$?; [ $c = 0 ] || say "멈춤 (Error): ${STEP:-} 에서 멈췄어요. 바로 위 글이 까닭"' EXIT
    STEP="꾸러미 설치"; say "준비 1/3 $STEP"
    need() { $PY -c "import pyarrow, torchvision, PIL, numpy, huggingface_hub, transformers"; }
    if ! need 2> /dev/null; then
        UV=$(command -v uv || ls "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv" "$HOME/miniforge3/bin/uv" 2> /dev/null | head -1 || true)
        if $PY -m pip --version > /dev/null 2>&1; then $PY -m pip install pyarrow torchvision pillow
        elif [ -n "$UV" ]; then "$UV" pip install --python "$PY" pyarrow torchvision pillow
        else $PY -m ensurepip && $PY -m pip install pyarrow torchvision pillow; fi
        need
    fi
    $PY -c "import torch; assert torch.cuda.is_available(), 'torch가 GPU를 못 봄'; print('torch', torch.__version__)"
    STEP="글꼴·자료 받기"; say "준비 2/3 $STEP"
    $PY general/hand.py get
    STEP="모델 받기"; say "준비 3/3 $STEP"
    $PY general/hand.py ready --models $MODELS
    STEP="GPU 기다리기"; say "준비 끝. $STEP (5분 내내 비면 시작)"
    bash run_translate.sh wait
    export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
    STEP="예행연습"
    $PY general/hand.py train --base ATH-MaaS/OvisOCR3 --out runs/hand-smoke --n 64 --log 1 --test 1
    rm -rf runs/hand-smoke
    say "예행연습 끝"
    STEP="1위·원본 점수"
    for m in $MODELS; do $PY general/hand.py score --model "$m"; done
    n=0
    for x in "qwen Qwen/Qwen3.5-0.8B" "ovis ATH-MaaS/OvisOCR3"; do
        set -- $x; n=$((n + 1)); STEP="학습 $n/2"
        if [ -f "runs/hand-$1/model.safetensors" ]; then         # 이미 배운 것은 다시 채점만
            say "$STEP 은 이미 끝남 → 채점만"
            $PY general/hand.py score --model "runs/hand-$1"
        else
            say "$STEP"
            $PY general/hand.py train --base "$2" --out "runs/hand-$1" --n "${N:-24000}"
        fi
        $PY general/hand.py verdict
        grep -A2 "진짜 메모" "results-general/hand-hand-$1.md"    # 진짜 메모를 어떻게 읽었나
    done
    say "끝"
    exit 0
fi
if [ "${1:-}" = check ]; then                        # 학습이 끝난 뒤: 원인 점검 + 저장된 모델을 다시 채점 (몇 분)
    while systemctl is-active --quiet hand; do echo "$(date +%H:%M) 학습이 끝나기를 기다리는 중"; sleep 60; done
    { grep "손실" logs/train-hand.log | awk 'NR > 4 && (NR - 4) % 5 == 0'
      M=""; for m in runs/hand-qwen runs/hand-ovis; do [ -f $m/config.json ] && M="$M $m"; done
      $PY general/hand.py check --models $M
      for m in $M; do $PY general/hand.py score --model $m; done
      $PY general/hand.py verdict; } 2>&1 | grep -avE "Loading weights|falling back|Warning|not valid" | tee logs/hand-check.log
    exit 0
fi
if systemctl is-active --quiet hand; then echo "이미 걸려 있어요. 진행: tail -f $PWD/logs/train-hand.log"; exit 1; fi
mkdir -p logs
say "걸어 둠" > logs/train-hand.log
sudo systemctl reset-failed hand 2>/dev/null || true
sudo systemd-run --unit hand -p IgnoreOnIsolate=yes runuser -u "$USER" -- env HOME="$HOME" USER="$USER" PATH="$PATH" PYTHONUNBUFFERED=1 bash -c \
    "cd '$PWD' && bash run_hand.sh inside >> logs/train-hand.log 2>&1"
echo "걸어 둠. 이제 창을 닫아도 됩니다. 아래는 진행 화면 (Ctrl+C로 나가도 계속 돌아감)"
[ -t 1 ] && exec tail -f logs/train-hand.log
