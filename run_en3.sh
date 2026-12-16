#!/usr/bin/env bash
# 영어 친구 2B 3차 (대명사 꼴 실수 추가): 앞 작업(rest: 도구 없는 4B)이 끝나길 기다림 → 선생 문장(대명사)만 새로 만들고 2B 학습·시험
# → 합격(고침 80%·잘못 고침 10% 이하·대답 95%·대명사 7/10)이면 HF web/themaker-english-2b.gguf를 바꿔 올림. 불합격이면 그대로 둠
#   cd ~/openpibo-chat && git pull && bash run_en3.sh
# 진행: tail -f ~/openpibo-chat/logs/train-en3.log
set -eu
cd "$(dirname "$0")"
HF_BIN=$(command -v hf || true)
[ -n "$HF_BIN" ] || { echo "hf 명령이 없어요 (venv를 켜고 다시)"; exit 1; }
sudo systemctl reset-failed en3 2>/dev/null || true
sudo systemd-run --unit en3 -p IgnoreOnIsolate=yes bash -c "
while systemctl is-active --quiet rest || systemctl is-active --quiet en2; do sleep 60; done
systemctl isolate multi-user.target
runuser -l $USER -c 'cd $PWD && {
  ONLY=english EN_SIZES=2b bash train_general.sh
  PATH=$(dirname "$HF_BIN"):\$PATH EN=2b bash release/hf-general/upload.sh --push
} > logs/train-en3.log 2>&1'
systemctl isolate graphical.target"
echo "걸어 둠 (unit en3, rest가 끝나면 시작). 진행: tail -f $PWD/logs/train-en3.log"
