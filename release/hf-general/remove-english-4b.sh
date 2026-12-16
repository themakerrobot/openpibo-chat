#!/usr/bin/env bash
# HF leeyunjai/themaker 의 web/themaker-english-4b.gguf 를 지움 (영어 친구는 2B만 둠: 고침 84% vs 4B 86%).
# 학습 PC에서, hf auth login 된 상태. PC의 out/ 파일은 그대로 둠
#   bash release/hf-general/remove-english-4b.sh
set -eu
python3 - <<'PY'
from huggingface_hub import delete_file
delete_file("web/themaker-english-4b.gguf", repo_id="leeyunjai/themaker",
            commit_message="영어 친구 4B 내림 (2B만 둠)")
print("지움: web/themaker-english-4b.gguf")
PY
