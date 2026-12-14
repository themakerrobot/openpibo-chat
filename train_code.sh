#!/usr/bin/env bash
# 코딩 도우미 다시 하기 (고르기 방식, code_choose.py): 데이터 만들기부터 4B·2B 학습과 시험까지 (학습 PC에서, 한 번에 끝까지).
#
#   cd ~/openpibo-chat && bash train_code.sh > logs/train-code.log 2>&1
#
# 1. 블록·함수 설명 (data/code-units.jsonl, 없을 때만: ~/openpibo-os.pibo, ~/openpibo-os.pibrain에서)
# 2. 선생(Qwen3-32B-AWQ)이 블록마다 학생 말투 질문 → 선생이 블록 목록만 보고 다시 골라 맞는 것만 (code_choose.py gen)
# 3. 학습·시험 나누기 (build)
# 4. 원본 4B 시험 (학습 전 점수: 학습이 얼마나 보태는지)
# 5. 4B 학습 (SIZES로 2B 등 더할 수 있음) (시스템 글에 블록 요약 전체, 대답은 {"블록","값"} JSON) → GGUF → 시험
# 결과: 로그 끝의 시험 표, 문항마다 results-code/choose-<모델>.md
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python

if [ ! -f data/code-units.jsonl ]; then
    for r in pibo pibrain; do
        [ -f "$HOME/openpibo-os.$r/ide/static/customblock.js" ] || { echo "~/openpibo-os.$r에 블록 정의(ide/static/customblock.js)가 없어요: 그 저장소를 최신으로 받아 주세요"; exit 1; }
    done
    $PY code_docs.py --repo 파이보=$HOME/openpibo-os.pibo --repo 파이브레인=$HOME/openpibo-os.pibrain
fi
# 앞 작업(증류 채점의 llama-server 등)이 GPU를 다 놓을 때까지 (바로 이어 띄우다 cuBLAS 메모리 오류로 멈춘 적이 있음)
for i in $(seq 1 30); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done
echo "$(date '+%m-%d %H:%M') 1. 질문 만들기·검사 (선생)"
$PY code_choose.py gen
$PY code_choose.py build

echo "$(date '+%m-%d %H:%M') 2. 원본 4B 시험"
[ -f baseline/qwen3.5-4b-Q4_K_M.gguf ] || $PY fetch_base.py --repo unsloth/Qwen3.5-4B-GGUF \
    --file Qwen3.5-4B-Q4_K_M.gguf --out baseline/qwen3.5-4b-Q4_K_M.gguf
[ -f results-code/choose-qwen3.5-4b-Q4_K_M.md ] || $PY code_choose.py score --gguf baseline/qwen3.5-4b-Q4_K_M.gguf

for size in ${SIZES:-4b}; do      # 2B도 하려면 SIZES="4b 2b"
    base=Qwen/Qwen3.5-${size^^}
    run=runs/code-choose-$size
    name=themaker-code-choose-$size
    echo "$(date '+%m-%d %H:%M') 3. $size 학습 → $run"
    # 시스템 글(블록 요약)이 약 5천 토큰이라 대답 쪽 로짓만 계산 (--tail-logits), 메모리 때문에 adafactor·배치 1
    # 단어 임베딩은 고정 (4B는 임베딩만 수 GB라 첫 걸음에서 메모리 부족이었음), 메모리 조각남 줄이기
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    $PY train.py --base "$base" --data data/code-choose.jsonl --out "$run" --lang ko --extra /dev/null \
        --lr 1e-5 --epochs 2 --batch 1 --accum 16 --optim adafactor --max-len 6144 --tail-logits --freeze-embed
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data data/code-choose.jsonl
    $PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix data/code-choose.jsonl --lang code
    echo "$(date '+%m-%d %H:%M') 4. $size 시험"
    $PY code_choose.py score --gguf "out/$name-Q4_K_M.gguf"
done
echo "$(date '+%m-%d %H:%M') 끝"
