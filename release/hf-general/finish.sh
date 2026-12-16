#!/usr/bin/env bash
# 한 줄로: 합격한 모델은 바로 올리고, 스무고개 2B가 없거나 불합격이면 다시 학습 → 끝나면 합격한 것만 자동으로 올림.
#   cd ~/openpibo-chat && git pull && bash release/hf-general/finish.sh
# 학습 진행: tail -f ~/openpibo-chat/logs/train-tq3.log   (끝에 시험 판정과 올리기 결과가 붙음)
set -eu
cd "$(dirname "$0")/../.."
HF_BIN=$(command -v hf || true)
[ -n "$HF_BIN" ] || { echo "hf 명령이 없어요 (venv를 켜고 다시)"; exit 1; }
PATH="$(dirname "$HF_BIN"):$PATH" bash release/hf-general/upload.sh --push

TQ_MD=results-general/twentyq-themaker-twentyq-2b-Q4_K_M.md
if [ -f out/themaker-twentyq-2b-Q4_K_M.gguf ] && grep -q "판정: 합격" "$TQ_MD" 2>/dev/null; then
    echo "스무고개 2B도 합격 → 다시 학습할 것 없음"; exit 0
fi
echo "스무고개 2B 다시 학습 시작 (unit tq3, 로그 logs/train-tq3.log). 끝나면 합격한 것만 자동으로 올림"
sudo systemctl reset-failed tq3 2>/dev/null || true
sudo systemd-run --unit tq3 -p IgnoreOnIsolate=yes bash -c "systemctl isolate multi-user.target; runuser -l $USER -c 'cd $PWD && ONLY=twentyq TQ_SIZES=2b bash train_general.sh > logs/train-tq3.log 2>&1; PATH=$(dirname "$HF_BIN"):\$PATH bash release/hf-general/upload.sh --push >> logs/train-tq3.log 2>&1'; systemctl isolate graphical.target"
