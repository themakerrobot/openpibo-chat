#!/usr/bin/env bash
# 더메이커 대화 2B (한·영, 체험 페이지 web/용): 4B에서 성공한 자료·방법(train_4b_all.sh) 그대로, 바탕만 Qwen3.5-2B. HF에는 올리지 않음.
#   cd ~/openpibo-chat && git pull && bash run_chat2b.sh
# 암호를 넣으면 끝까지 뒤에서 돎. 기록: logs/train-chat2b.log   멈추기: sudo systemctl stop chat2b
# 합격 (미리 정함): 한국어·영어의 확인 통과·이어 묻기 통과 네 가지가 모두 4B보다 8%p 넘게 낮지 않음
#   (4B: 한국어 88·96, 영어 82·89 → 2B는 80·88, 74·81 이상). 합격해도 대화(results-talk/)를 직접 읽어 보고 올릴지 정함
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
say() { echo "$(date '+%m-%d %H:%M') $*"; }
if [ "${1:-}" = inside ]; then
    trap 'c=$?; [ $c = 0 ] || say "멈춤 (Error): ${STEP:-} 에서 멈췄어요. 바로 위 글이 까닭"' EXIT
    name=themaker-chat-2b run=runs/themaker-chat-2b data=data/train-chat2b.jsonl
    STEP="데이터"; say "$STEP"
    $PY - <<'PY'
import json, random
from pathlib import Path
from train import read_extra
rows = []
for lang, extra in (("ko", "dataset/extra.txt"), ("en", "dataset/extra-en.txt")):
    for part in ("chat", "tools"):
        rows += Path(f"dataset/themaker-{lang}-{part}.jsonl").read_text(encoding="utf-8").splitlines()
    if Path(extra).exists():
        rows += [json.dumps(e, ensure_ascii=False) for e in read_extra(extra, lang)] * 3
random.Random(0).shuffle(rows)
Path("data").mkdir(exist_ok=True)
Path("data/train-chat2b.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
print(f"data/train-chat2b.jsonl: {len(rows)}개", flush=True)
PY
    STEP="GPU 기다리기"; say "$STEP (5분 내내 비면 시작)"
    bash run_translate.sh wait
    if [ ! -f "out/$name-Q4_K_M.gguf" ]; then
        STEP="학습"; say "$STEP"
        PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $PY train.py --base Qwen/Qwen3.5-2B --data "$data" --out "$run" --lang ko --extra /dev/null \
            --lr 2e-5 --batch 2 --accum 16 --optim adafactor
        STEP="줄이기"; say "$STEP"
        $PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
        $PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix "$data" --lang ko
    fi
    STEP="시험"; say "$STEP"
    for lang in ko en; do
        sfx=""; [ "$lang" = en ] && sfx="-en"
        res="results-mytest$sfx"
        $PY score.py answer --gguf "out/$name-Q4_K_M.gguf" --name "$name" --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" \
            --tools-heldout "mytest/mytest-tools$sfx.jsonl" --results "$res"
        $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "mytest/mytest-chat$sfx.jsonl" \
            --tools "mytest/mytest-tools$sfx.jsonl" --models themaker-all-4b "$name"
    done
    STEP="대화 보기"; say "$STEP"
    $PY mytest/talk.py --gguf "out/$name-Q4_K_M.gguf"
    say "끝"
    exit 0
fi
if systemctl is-active --quiet chat2b; then echo "이미 걸려 있어요. 진행: tail -f $PWD/logs/train-chat2b.log"; exit 1; fi
mkdir -p logs
say "걸어 둠" > logs/train-chat2b.log
sudo systemctl reset-failed chat2b 2>/dev/null || true
sudo systemd-run --unit chat2b -p IgnoreOnIsolate=yes runuser -u "$USER" -- env HOME="$HOME" USER="$USER" PATH="$PATH" PYTHONUNBUFFERED=1 bash -c \
    "cd '$PWD' && bash run_chat2b.sh inside >> logs/train-chat2b.log 2>&1"
echo "걸어 둠. 이제 창을 닫아도 됩니다. 진행: tail -f $PWD/logs/train-chat2b.log"
