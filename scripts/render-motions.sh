#!/usr/bin/env bash
# 추가 동작의 장면 생성 → 검사 → 본 렌더(기본 시점 + 회전 7개). 사용: bash scripts/render-motions.sh <id>...
# 다시 실행하면 이미 있는 프레임은 건너뛴다. 장면을 고쳤으면 blender/renders/<id> 의 프레임을 먼저 옮기거나 FORCE=1.
set -euo pipefail
cd "$(dirname "$0")/.."
B="${BLENDER_EXE:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
for id in "$@"; do
  start=$(date +%s)
  "$B" -b --factory-startup --python-exit-code 1 --python blender/scripts/build_motion.py -- --id "$id" --force > /dev/null
  "$B" -b "blender/scenes/$id.blend" --python-exit-code 1 --python blender/scripts/validate_scene.py > /dev/null
  for view in 0 1 2 3 4 5 6 7; do
    "$B" -b "blender/scenes/$id.blend" --python-exit-code 1 --python blender/scripts/render_exercise.py -- \
      --exercise "$id" --quality final --view "$view" ${FORCE:+--force} > /dev/null
  done
  echo "DONE $id $(( $(date +%s) - start ))s"
done
