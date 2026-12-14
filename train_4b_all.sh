#!/usr/bin/env bash
# 더메이커 4B 한·영 합친 판 (브라우저용 한 파일): 한국어·영어 v3.1 학습 데이터를 합쳐 Qwen3.5-4B 하나로 (학습 PC에서).
#
#   cd ~/openpibo-chat && bash train_4b_all.sh > logs/train-4b-all.log 2>&1
#
# 대화마다 그 언어의 시스템 글 그대로 (한국어 SYSTEM, 영어 SYSTEM_EN): 앱은 고른 언어의 시스템 글을 보냄.
# 직접 쓴 대화(dataset/extra.txt, extra-en.txt)도 따로 학습할 때처럼 세 번씩.
# 시험: 한국어·영어 mytest를 각각, 따로 학습한 4B(teacher-ko-4b, teacher-en-4b)와 같은 표에.
# 합친 판이 두 언어 모두 따로 학습한 4B보다 떨어지지 않으면 web/ 에 한 파일로 올림 (아니면 따로 둠).
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
run=runs/themaker-all-4b
name=themaker-all-4b
data=data/train-themaker-v31-all.jsonl

$PY - <<'PY'
import json, random
from pathlib import Path
from train import read_extra
rows = []
for lang, extra in (("ko", "dataset/extra.txt"), ("en", "dataset/extra-en.txt")):
    for part in ("chat", "tools"):                # 체험 Space도 도구(불빛·동작)를 쓰므로 대화 + 도구 합쳐서
        rows += Path(f"dataset/themaker-{lang}-{part}.jsonl").read_text(encoding="utf-8").splitlines()
    if Path(extra).exists():
        rows += [json.dumps(e, ensure_ascii=False) for e in read_extra(extra, lang)] * 3
random.Random(0).shuffle(rows)
Path("data/train-themaker-v31-all.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
print(f"data/train-themaker-v31-all.jsonl: {len(rows)}개", flush=True)
PY
echo "$(date '+%m-%d %H:%M') 학습 → $run"
$PY train.py --base Qwen/Qwen3.5-4B --data "$data" --out "$run" --lang ko --extra /dev/null --lr 1e-5 \
    --batch 1 --accum 32 --optim adafactor
$PY prune_vocab.py --model "$run/final" --out "$run/small" --data "$data"
$PY export.py --model "$run/small" --name "$name" --quant Q4_K_M --imatrix "$data" --lang ko

for lang in ko en; do
    sfx=""; [ "$lang" = en ] && sfx="-en"
    res="results-mytest$sfx"
    $PY score.py answer --gguf "out/$name-Q4_K_M.gguf" --name "$name" --lang "$lang" --heldout "mytest/mytest-chat$sfx.jsonl" \
        --tools-heldout "mytest/mytest-tools$sfx.jsonl" --results "$res"
    $PY mytest/score_mytest.py --lang "$lang" --results "$res" --chat "mytest/mytest-chat$sfx.jsonl" \
        --tools "mytest/mytest-tools$sfx.jsonl" --models "themaker-$lang-v31" "teacher-$lang-4b" "$name"
done
echo "$(date '+%m-%d %H:%M') 끝"
