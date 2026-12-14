#!/usr/bin/env bash
# 감정봇 학습부터 시험까지 (학습 PC에서). 대화 모델과 따로, 원본 Qwen3.5-0.8B에서 처음부터.
#
#   cd ~/openpibo-chat && bash train_emotion.sh > logs/train-emotion.log 2>&1         # 한국어 감정봇
#   cd ~/openpibo-chat && bash train_emotion.sh en > logs/train-emotion-en.log 2>&1   # 영어 감정봇
#   cd ~/openpibo-chat && bash train_emotion.sh all > logs/train-emotion-all.log 2>&1 # 한·영 합친 감정봇 (시험은 한·영 둘 다)
#
# 학습 파일: emotion/build.py → data/train-emotion(-en).jsonl (아이 말 한 줄 → {"감정", "대상"})
# 결과: out/themaker-emotion(-en)-0.8b-$QUANT.gguf, results-emotion/<모델>.md, 화면의 채점표 (emotion/score.py)
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
L=${1:-ko}                 # ko, en 또는 all (LANG은 로케일 변수라 쓰지 않음)
TL=$([ "$L" = en ] && echo en || echo ko)   # train.py·export.py의 --lang (all은 ko: 학습엔 영향 없고 점검 문장만 고름)
QUANT=${QUANT:-Q4_K_M}     # 기기용 Q4_K_M (Q6_K는 따로 정하기 전까지 쓰지 않음)
EPOCHS=${EPOCHS:-3}
LR=${LR:-2e-5}
if [ "$L" = ko ]; then
    run=runs/themaker-emotion; name=themaker-emotion-0.8b; data=data/train-emotion.jsonl
else
    run=runs/themaker-emotion-$L; name=themaker-emotion-$L-0.8b; data=data/train-emotion-$L.jsonl
fi

$PY emotion/build.py --lang "$L"
# 학습 파일이 바뀌면 다시 돌릴 때 예전 결과를 지움 (train.py는 final이 있으면 건너뛰고, export.py는 gguf가 있으면 건너뜀)
rm -rf "$run" "out/$name-$QUANT.gguf"
free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
if [ "${free:-0}" -lt 30000 ]; then BATCH="--batch 4 --accum 8"; else BATCH="--batch 8 --accum 4"; fi
echo "$(date '+%m-%d %H:%M') 감정봇($L) 학습 → $run ($BATCH, ${EPOCHS}바퀴, lr $LR)"
# --extra /dev/null: 대화 모델용 직접 쓴 대화(dataset/extra.txt)를 섞지 않음
$PY train.py --base Qwen/Qwen3.5-0.8B --data "$data" --out "$run" --lang "$TL" --extra /dev/null \
    --lr "$LR" --epochs "$EPOCHS" --max-len 256 $BATCH
$PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
$PY export.py --model "$run/small" --name "$name" --quant "$QUANT" --imatrix "$data" --lang "$TL"
$PY emotion/score.py "out/$name-$QUANT.gguf" --lang "$L"
echo "$(date '+%m-%d %H:%M') 감정봇($L) 끝"
