#!/usr/bin/env bash
# 번역 도우미(한↔영 + 아주 짧은 설명) 0.8B·2B: 선생 데이터 → 원본 기준점 → 학습 → 시험을 한 번에 (학습 PC에서). HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_translate.sh
# GPU를 쓰는 다른 작업이 있으면 끝날 때까지 기다림 (5분 내내 비어 있어야 시작). 그래서 미리 걸어 둬도 됨
# 진행: tail -f logs/train-translate.log   멈추기: sudo systemctl stop translate (다시 돌리면 선생 기록은 이어서)
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = wait ]; then           # 서비스 안에서: GPU가 5분 내내 비면 끝남
    free=0
    until [ "$free" -ge 10 ]; do
        used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
        if [ "${used:-99999}" -lt 1500 ] && ! pgrep -f "[t]rain.py --base" > /dev/null; then free=$((free + 1)); else free=0; fi
        [ "$free" -ge 10 ] || sleep "${WAIT_STEP:-30}"
    done
    echo "$(date '+%m-%d %H:%M') GPU 비었음 → 시작"
    exit 0
fi
if systemctl is-active --quiet translate; then echo "이미 걸려 있어요 (unit translate)"; exit 1; fi
mkdir -p logs
echo "$(date '+%m-%d %H:%M') GPU가 비기를 기다리는 중" > logs/train-translate.log
sudo systemctl reset-failed translate 2>/dev/null || true
# runuser -l 은 로그인 세션을 따로 만들어 systemctl stop으로 학습이 안 꺼졌음 → -u (서비스 안에 그대로 남음)
sudo systemd-run --unit translate -p IgnoreOnIsolate=yes bash -c "runuser -u $USER -- bash -c 'bash $PWD/run_translate.sh wait >> $PWD/logs/train-translate.log 2>&1' || exit 1
systemctl isolate multi-user.target
runuser -u $USER -- env HOME=$HOME USER=$USER bash -c 'cd $PWD && ONLY=translate bash train_general.sh >> logs/train-translate.log 2>&1'
systemctl isolate graphical.target"
echo "걸어 둠 (unit translate). GPU가 비면 시작. 진행: tail -f $PWD/logs/train-translate.log"
