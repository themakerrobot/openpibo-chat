#!/usr/bin/env bash
# 체험 페이지 "블록 찾기" 탭이 쓰는 Blockly·블록 정의를 openpibo-os 저장소에서 복사합니다 (저장소는 읽기만, 고치지 않음).
# IDE와 똑같은 블록 그림·파이썬 코드가 나오도록 IDE가 쓰는 파일을 그대로 씀 (Blockly 10.0.0, Apache-2.0).
#
#   bash release/space-themaker/blocks.sh ~/tagwork/openpibo-os.pibo ~/tagwork/openpibo-os.pibrain [기준(기본 HEAD)]
#
# 결과: release/space-themaker/blockly/ (공통), blockly/pibo/, blockly/pibrain/ (기기별 블록), svg/ (블록 아이콘)
set -eu
PIBO=${1:?openpibo-os.pibo 경로}; PIBRAIN=${2:?openpibo-os.pibrain 경로}; REV=${3:-HEAD}
OUT=$(cd "$(dirname "$0")" && pwd)
rm -rf "$OUT/blockly" "$OUT/svg"
mkdir -p "$OUT/blockly/pibo" "$OUT/blockly/pibrain" "$OUT/svg"
show() { git -C "$1" show "$REV:$2"; }
for f in blockly_compressed.js blocks_compressed.js python_compressed.js ko.js ko2en.js field-bitmap.js; do
    show "$PIBO" "ide/static/$f" > "$OUT/blockly/$f"
done
for d in pibo pibrain; do
    repo=$([ $d = pibo ] && echo "$PIBO" || echo "$PIBRAIN")
    for f in customblock.js customblock_callback.js customblock_toolbox.js; do
        show "$repo" "ide/static/$f" > "$OUT/blockly/$d/$f"
    done
done
# 블록 아이콘: customblock.js가 "svg/<이름>.svg"로 부름 (blocks.html 옆의 svg/)
for f in $(git -C "$PIBO" ls-tree --name-only "$REV" ide/svg/); do
    show "$PIBO" "$f" > "$OUT/svg/$(basename "$f")"
done
for f in $(git -C "$PIBRAIN" ls-tree --name-only "$REV" ide/svg/); do
    [ -f "$OUT/svg/$(basename "$f")" ] || show "$PIBRAIN" "$f" > "$OUT/svg/$(basename "$f")"
done
cat > "$OUT/blockly/NOTICE.md" <<EOF
# 출처

이 폴더와 ../svg/ 는 themakerrobot/openpibo-os.pibo · openpibo-os.pibrain 저장소(Apache-2.0)의 ide/static/, ide/svg/
파일을 그대로 복사한 것입니다 (기준: $(git -C "$PIBO" rev-parse --short "$REV") / $(git -C "$PIBRAIN" rev-parse --short "$REV")).

- Blockly 10.0.0 (Google): blockly_compressed.js, blocks_compressed.js, python_compressed.js — Apache-2.0
- @blockly/field-bitmap: field-bitmap.js — Apache-2.0
- 블록 정의·문구(customblock*.js, ko.js, ko2en.js)와 아이콘: openpibo-os — Apache-2.0

다시 복사: bash release/space-themaker/blocks.sh <openpibo-os.pibo> <openpibo-os.pibrain>
EOF
du -sh "$OUT/blockly" "$OUT/svg"
