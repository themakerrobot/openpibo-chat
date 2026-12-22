#!/usr/bin/env bash
# 손글씨 읽기 0.8B 작은 시험 학습 (학습 PC에서). HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_hand.sh
# 바로 하는 것: 글꼴·자료·모델 받기, 그림 만들어 보기 (몇 분, GPU 안 씀). 문제가 있으면 여기서 바로 보임
# 그다음은 걸어 둠: GPU가 5분 내내 비면 짧은 예행연습 → HF 1위·원본 점수 → 두 바탕(원본, 1위)에서 학습 → 판정
# 진행: tail -f logs/train-hand.log   멈추기: sudo systemctl stop hand
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
MODELS="Qwen/Qwen3.5-0.8B ATH-MaaS/OvisOCR3"
if [ "${1:-}" = inside ]; then
    bash run_translate.sh wait                       # GPU가 빌 때까지 (5분 내내)
    export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
    $PY general/hand.py train --base Qwen/Qwen3.5-0.8B --out runs/hand-smoke --n 64 --log 1 --test 1
    rm -rf runs/hand-smoke
    echo "$(date '+%m-%d %H:%M') 예행연습 끝"
    for m in $MODELS; do $PY general/hand.py score --model "$m"; done
    $PY general/hand.py train --base Qwen/Qwen3.5-0.8B --out runs/hand-qwen --n "${N:-24000}"
    $PY general/hand.py train --base ATH-MaaS/OvisOCR3 --out runs/hand-ovis --n "${N:-24000}"
    $PY general/hand.py verdict
    echo "$(date '+%m-%d %H:%M') 끝"
    exit 0
fi
if systemctl is-active --quiet hand; then echo "이미 걸려 있어요 (unit hand)"; exit 1; fi
mkdir -p logs
$PY -c "import pyarrow, torchvision" 2>/dev/null || $PY -m pip install -q pyarrow torchvision
$PY general/hand.py get
$PY general/hand.py ready --models $MODELS
sudo systemctl reset-failed hand 2>/dev/null || true
sudo systemd-run --unit hand -p IgnoreOnIsolate=yes runuser -u "$USER" -- env HOME="$HOME" USER="$USER" bash -c \
    "cd '$PWD' && bash run_hand.sh inside > logs/train-hand.log 2>&1"
echo "준비 끝, 걸어 둠 (unit hand). GPU가 비면 시작. 진행: tail -f $PWD/logs/train-hand.log"
