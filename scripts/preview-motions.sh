#!/usr/bin/env bash
# 장면을 만들고 1·61 프레임 미리보기를 렌더한다. 사용: bash scripts/preview-motions.sh <id>...
cd "$(dirname "$0")/.."
B="${BLENDER_EXE:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
for id in "$@"; do
  echo "== $id"
  "$B" -b --factory-startup --python-exit-code 1 --python blender/scripts/build_motion.py -- --id "$id" --force 2>&1 \
    | grep -E "Error|Traceback|line [0-9]|^QA" | sed 's/.*"handToGripErrorM": \(\[[^]]*\]\).*"unintendedIntersections": \(.*\)}/grip \1 hit \2/' | cut -c1-250
  "$B" -b "blender/scenes/$id.blend" --python-exit-code 1 --python blender/scripts/render_exercise.py -- --exercise "$id" --quality preview --frames "${FRAMES:-1,61}" 2>&1 | grep -E "Error"
done
true
