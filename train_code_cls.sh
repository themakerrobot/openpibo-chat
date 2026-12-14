#!/usr/bin/env bash
# 코딩 도우미 분류기 방식 1단계 (code_cls.py): 데이터 만들기 → 0.8B 학습 → 실제 말투 50문항 채점·판정 (학습 PC에서, 한 번에 끝까지).
#
#   cd ~/openpibo-chat && bash train_code_cls.sh > logs/train-code-cls.log 2>&1
#   SIZES="0.8b 2b" bash train_code_cls.sh ...      # 2B도 (기본은 0.8B만)
#
# 1. 선생(Qwen3-32B-AWQ): 블록마다 학생 말 + 값마다 학생 말 + "없음" 말 → 선생이 블록 목록을 보고 다시 골라 맞는 것만, 값도 붙임
#    (예전 고르기 방식 질문 data/code-choose-log.jsonl도 다시 검사해 씀, 기록 data/code-cls-log.jsonl: 다시 돌리면 한 것은 건너뜀)
# 2. 학습·시험 나누기 (build) → 3. 학습 (시스템 글이 짧아 감정봇처럼) → GGUF → 4. 선생 질문 시험, 실제 말투 시험 + 판정
# 합격: 실제 말투 50문항에서 블록 89%·값 64%·없음 50% 이상 (원본 4B + 블록 목록 방식: 89%·64%·17%)
# 결과: 로그 끝, 문항마다(파이썬 코드 포함) results-code/cls-real-<모델>.md
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
export PIBO_REPO=${PIBO_REPO:-$HOME/openpibo-os.pibo} PIBRAIN_REPO=${PIBRAIN_REPO:-$HOME/openpibo-os.pibrain}
QUANT=${QUANT:-Q4_K_M}

# 기기 저장소(블록 정의)는 블록 목록(data/code-units.jsonl)을 처음 만들 때만 꼭 필요. 있으면 채점 결과에 파이썬 코드도 붙임
repos_ok=1
for r in "$PIBO_REPO" "$PIBRAIN_REPO"; do
    [ -f "$r/ide/static/customblock.js" ] || repos_ok=0
done
command -v node > /dev/null || repos_ok=0
if [ ! -f data/code-units.jsonl ]; then
    [ "$repos_ok" = 1 ] || { echo "data/code-units.jsonl을 만들려면 기기 저장소(ide/static/customblock.js)와 node가 필요해요"; exit 1; }
    $PY code_docs.py --repo 파이보="$PIBO_REPO" --repo 파이브레인="$PIBRAIN_REPO"
fi
[ "$repos_ok" = 1 ] || echo "기기 저장소나 node가 없어 채점 결과에 파이썬 코드는 빼요 (블록·값 채점은 그대로)"
# 앞 작업이 GPU를 다 놓을 때까지 (바로 이어 띄우다 cuBLAS 메모리 오류로 멈춘 적이 있음)
for i in $(seq 1 30); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done

echo "$(date '+%m-%d %H:%M') 1. 질문 만들기·검사 (선생)"
$PY code_cls.py gen
$PY code_cls.py build

for size in ${SIZES:-0.8b}; do
    base=Qwen/Qwen3.5-${size^^}
    run=runs/code-cls-$size
    name=themaker-code-cls-$size
    rm -rf "$run" "out/$name-$QUANT.gguf"      # 학습 파일이 바뀌었을 수 있어 예전 결과를 지움 (train.py·export.py는 있으면 건너뜀)
    free=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
    if [ "$size" = 0.8b ] && [ "${free:-0}" -ge 30000 ]; then BATCH="--batch 8 --accum 4"; else BATCH="--batch 4 --accum 8"; fi
    lr=2e-5
    # 4B는 메모리 때문에 adafactor·배치 1·임베딩 고정 (고르기 방식 4B 학습에서 첫 걸음 메모리 부족이었음)
    # 2B는 adamw면 가중치·기울기·상태만 약 24GB라 32GB에서 빠듯함 → adafactor
    [ "$size" = 2b ] && BATCH="--batch 4 --accum 8 --optim adafactor"
    [ "$size" = 4b ] && { BATCH="--batch 1 --accum 32 --optim adafactor --freeze-embed"; lr=1e-5; }
    echo "$(date '+%m-%d %H:%M') 2. $size 학습 → $run ($BATCH, lr $lr)"
    # --extra /dev/null: 대화 모델용 직접 쓴 대화를 섞지 않음
    $PY train.py --base "$base" --data data/code-cls.jsonl --out "$run" --lang ko --extra /dev/null \
        --lr "$lr" --epochs 3 --max-len 256 $BATCH
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data data/code-cls.jsonl
    $PY export.py --model "$run/small" --name "$name" --quant "$QUANT" --imatrix data/code-cls.jsonl --lang ko
    echo "$(date '+%m-%d %H:%M') 3. $size 시험"
    $PY code_cls.py score --gguf "out/$name-$QUANT.gguf"
    $PY code_cls.py score --gguf "out/$name-$QUANT.gguf" --real
    # 보충 데이터(dataset/code-cls-extra.jsonl)를 쓴 뒤에 처음 쓴 실제 말투 20문항: 보충이 처음 보는 말에도 통하는지
    $PY code_cls.py score --gguf "out/$name-$QUANT.gguf" --real --file mytest/code-real2.jsonl
    # 3차 보충(기기별 짝, 값이 드러나는 말) 뒤에 처음 쓴 20문항: 판정은 이것으로
    $PY code_cls.py score --gguf "out/$name-$QUANT.gguf" --real --file mytest/code-real3.jsonl
done
echo "$(date '+%m-%d %H:%M') 끝"
