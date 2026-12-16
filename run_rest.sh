#!/usr/bin/env bash
# 남은 일 한 번에 (학습 PC): en2(영어 친구 2B)가 끝나길 기다림 → 2B가 합격이면 HF web/ 에 올림 → 도구 없는 4B(train_4b_chat.sh) 학습·시험.
# 4B는 지금 web/themaker-4b.gguf를 바꾸는 것이라 자동으로 올리지 않음 (결과를 보고 올림).
#   cd ~/openpibo-chat && git pull && bash run_rest.sh
# 진행: tail -f ~/openpibo-chat/logs/rest.log
set -eu
cd "$(dirname "$0")"
HF_BIN=$(command -v hf || true)
[ -n "$HF_BIN" ] || { echo "hf 명령이 없어요 (venv를 켜고 다시)"; exit 1; }
sudo systemctl reset-failed rest 2>/dev/null || true
sudo systemd-run --unit rest -p IgnoreOnIsolate=yes bash -c "
while systemctl is-active --quiet en2; do sleep 60; done
systemctl isolate multi-user.target
runuser -l $USER -c 'cd $PWD && {
  echo \"\$(date \"+%m-%d %H:%M\") en2 끝 → 영어 친구 2B 올리기 (합격일 때만)\"
  PATH=$(dirname "$HF_BIN"):\$PATH EN=2b bash release/hf-general/upload.sh --push
  bash train_4b_chat.sh
} > logs/rest.log 2>&1'
systemctl isolate graphical.target"
echo "걸어 둠 (unit rest). 진행: tail -f $PWD/logs/rest.log"
