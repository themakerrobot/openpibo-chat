#!/usr/bin/env bash
# 번역 도우미(한↔영 + 아주 짧은 설명) 0.8B·2B: 선생 데이터 → 원본 기준점 → 학습 → 시험을 한 번에 (학습 PC에서). HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_translate.sh
# 진행: tail -f logs/train-translate.log   멈추기: sudo systemctl stop translate (다시 돌리면 선생 기록은 이어서)
set -eu
cd "$(dirname "$0")"
if pgrep -f "[t]rain.py --base" > /dev/null; then echo "다른 학습이 돌고 있어요. 끝난 뒤에 다시"; exit 1; fi
if systemctl is-active --quiet translate; then echo "이미 돌고 있어요 (unit translate)"; exit 1; fi
mkdir -p logs
sudo systemctl reset-failed translate 2>/dev/null || true
# runuser -l 은 로그인 세션을 따로 만들어 systemctl stop으로 학습이 안 꺼졌음 → -u (서비스 안에 그대로 남음)
sudo systemd-run --unit translate -p IgnoreOnIsolate=yes bash -c "systemctl isolate multi-user.target
runuser -u $USER -- env HOME=$HOME USER=$USER bash -c 'cd $PWD && ONLY=translate bash train_general.sh > logs/train-translate.log 2>&1'
systemctl isolate graphical.target"
echo "시작함 (unit translate). 진행: tail -f $PWD/logs/train-translate.log"
