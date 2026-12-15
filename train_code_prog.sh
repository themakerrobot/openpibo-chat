#!/usr/bin/env bash
# 코딩 도우미 2단계 (블록 프로그램, code_prog.py): 데이터 만들기 → 원본 4B 기준점 → 2B·4B 학습 → 시험 (학습 PC에서, 한 번에 끝까지).
#
#   cd ~/openpibo-chat && git pull && bash train_code_prog.sh > logs/train-code-prog.log 2>&1
#   SIZES="2b 4b" bash train_code_prog.sh ... # 4B도 (기본 "2b")
#
# 1. 선생(Qwen3-32B-AWQ): 주제별로 학생 요청 + 블록 프로그램 → IDE Blockly에 올려 보고(code_prog.js) → 가짜 openpibo로
#    돌려 오류 없는 것만(code_prog_mock.py) → 선생이 파이썬을 보고 요청대로인지 판정. 기록 data/code-prog-log.jsonl (다시 돌리면 이어서)
# 2. 학습 파일 data/code-prog.jsonl (+ 직접 쓴 씨앗 40개 × 3)
# 3. 원본 4B에 블록 설명·예시를 붙여 물은 점수 (학습이 얼마나 보태는지)
# 4. 2B·4B 학습 → GGUF → 시험 40문항 (모델이 낸 블록 구조를 Blockly·가짜 실행으로 돌려 동작 확인)
# 합격: 동작 통과 70% 이상 (미리 정함). 결과: 로그 끝, 문항마다 results-code/prog-<모델>.md
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
QUANT=${QUANT:-Q4_K_M}
TAG=${TAG:-code-prog2}         # 학습 결과 이름 (1차는 code-prog: out/themaker-code-prog-2b 를 지우지 않게 2차는 code-prog2)
T2=mytest/code-prog2.jsonl     # 2차 시험 (할 일이 여럿인 요청)
command -v node > /dev/null || { echo "node가 필요해요: sudo apt install -y nodejs"; exit 1; }
[ -f release/space-themaker/blockly/blockly_compressed.js ] || { echo "release/space-themaker/blockly/ 가 없어요 (git pull)"; exit 1; }
$PY code_prog.py check-test        # 시험 채점식 확인 (정답 예시가 모두 통과해야)
$PY code_prog.py check-test --test $T2 --gold mytest/code-prog2-gold.jsonl

for i in $(seq 1 30); do           # 앞 작업이 GPU를 다 놓을 때까지
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "${used:-0}" -lt 1500 ] && break
    sleep 20
done
echo "$(date '+%m-%d %H:%M') 1. 요청·프로그램 만들기·검사 (선생)"
$PY code_prog.py gen
$PY code_prog.py build

echo "$(date '+%m-%d %H:%M') 2. 원본 4B (블록 설명·예시를 붙여 물음)"
[ -f baseline/qwen3.5-4b-Q4_K_M.gguf ] || $PY fetch_base.py --repo unsloth/Qwen3.5-4B-GGUF \
    --file Qwen3.5-4B-Q4_K_M.gguf --out baseline/qwen3.5-4b-Q4_K_M.gguf
[ -f results-code/prog-qwen3.5-4b-Q4_K_M-doc.md ] || $PY code_prog.py score --gguf baseline/qwen3.5-4b-Q4_K_M.gguf --prompt-doc
# 1차 2B를 2차 시험으로 (새 2B와 견줄 기준)
old=out/themaker-code-prog-2b-$QUANT.gguf
if [ -f "$old" ] && [ ! -f "results-code/prog-code-prog2-$(basename "$old" .gguf).md" ]; then
    $PY code_prog.py score --gguf "$old" --test $T2
fi

for size in ${SIZES:-2b}; do
    base=Qwen/Qwen3.5-${size^^}
    run=runs/$TAG-$size
    name=themaker-$TAG-$size
    rm -rf "$run" "out/$name-$QUANT.gguf"
    # 2B·4B 모두 adafactor (32GB에서 adamw는 4B가 안 들어감), 4B는 임베딩 고정
    if [ "$size" = 4b ]; then OPT="--batch 1 --accum 32 --optim adafactor --freeze-embed"; lr=1e-5
    else OPT="--batch 4 --accum 8 --optim adafactor"; lr=2e-5; fi
    echo "$(date '+%m-%d %H:%M') 3. $size 학습 → $run ($OPT, lr $lr)"
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    $PY train.py --base "$base" --data data/code-prog.jsonl --out "$run" --lang ko --extra /dev/null \
        --lr "$lr" --epochs 3 --max-len 1024 $OPT
    $PY prune_vocab.py --model "$run/final" --out "$run/small" --data data/code-prog.jsonl
    $PY export.py --model "$run/small" --name "$name" --quant "$QUANT" --imatrix data/code-prog.jsonl --lang ko
    echo "$(date '+%m-%d %H:%M') 4. $size 시험"
    $PY code_prog.py score --gguf "out/$name-$QUANT.gguf"
    $PY code_prog.py score --gguf "out/$name-$QUANT.gguf" --test $T2
done
echo "$(date '+%m-%d %H:%M') 끝"
