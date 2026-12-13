#!/usr/bin/env bash
# 공개 벤치마크 (lm-evaluation-harness, 채점자 모델 없이 기계 채점): 원본 Qwen3.5와 더메이커를 같은 설정으로 (학습 PC에서).
#
#   cd ~/openpibo-chat && bash bench.sh > logs/bench.log 2>&1
#   KMMLU=1 bash bench.sh      # 한국어 전문 지식 KMMLU도 (문항 3만 5천 개라 오래 걸림)
#
# 시험
#   한국어: kobest (BoolQ·COPA·HellaSwag·SentiNeg·WiC), haerae (한국 상식·문화), [kmmlu]  → 한국어 모델·한영 4B
#   영어:   ifeval (지시 따르기, 규칙으로 채점)                                         → 영어 모델·한영 4B
# 모델: 원본 Qwen3.5-0.8B, 더메이커 v3.1(0.8B, 한국어·영어), 원본 Qwen3.5-4B, 더메이커 4B(한·영)
# 설정 (모델 카드에 적을 것): lm_eval 0.4.13, hf 백엔드 bf16 (기기용 Q4 GGUF가 아님), 대화 템플릿 적용,
#   생각 끔(enable_thinking=False), 시험의 기본 few-shot 수, batch auto.
#   더메이커는 기기처럼 시스템 글(tools.SYSTEM / SYSTEM_EN)을 붙이고, 원본은 시스템 글 없이.
# 결과: results-bench/<모델>-<ko|en>/ 의 json, 표는 python bench_table.py
set -eu
cd "$(dirname "$0")"
PY=.venv/bin/python
LME=.venv/bin/lm_eval
KO="kobest,haerae"; [ "${KMMLU:-0}" = 1 ] && KO="$KO,kmmlu"
SYS_KO=$($PY -c "from tools import SYSTEMS; print(SYSTEMS['ko'])")
SYS_EN=$($PY -c "from tools import SYSTEMS; print(SYSTEMS['en'])")

run() {   # run <이름> <모델 경로> <ko|en> <시스템 글 또는 빈칸>
    local out="results-bench/$1-$3"
    if ls "$out"/*/results_*.json >/dev/null 2>&1; then echo "$out: 이미 있음"; return; fi
    [ -e "$2" ] || [[ "$2" == Qwen/* ]] || { echo "$2 이 없어 $1은 건너뜀"; return; }
    local tasks=$KO; [ "$3" = en ] && tasks=ifeval
    echo "$(date '+%m-%d %H:%M') $1 · $tasks"
    local sys=(); [ -n "$4" ] && sys=(--system_instruction "$4")
    $LME run --model hf --model_args "pretrained=$2,dtype=bfloat16,enable_thinking=False" --tasks "$tasks" \
        --batch_size auto --apply_chat_template "${sys[@]}" --output_path "$out" --seed 0
}

run qwen3.5-0.8b      Qwen/Qwen3.5-0.8B               ko ""
run themaker-ko-v31   runs/themaker-ko-v31/final      ko "$SYS_KO"
run qwen3.5-4b        Qwen/Qwen3.5-4B                 ko ""
run themaker-4b       runs/themaker-all-4b/final      ko "$SYS_KO"
run qwen3.5-0.8b      Qwen/Qwen3.5-0.8B               en ""
run themaker-en-v31   runs/themaker-en-v31/final      en "$SYS_EN"
run qwen3.5-4b        Qwen/Qwen3.5-4B                 en ""
run themaker-4b       runs/themaker-all-4b/final      en "$SYS_EN"
$PY bench_table.py
echo "$(date '+%m-%d %H:%M') 끝"
