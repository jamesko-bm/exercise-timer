#!/usr/bin/env bash
# 대기열의 동작을 차례로 만든다: 장면 생성 → 검사 → 본 렌더(기본 시점 + 회전 7개).
# 사용: bash scripts/render-motions.sh [id...]  (인수는 대기열 blender/renders/queue.txt 끝에 추가된다)
# 실행 중에 queue.txt 에 줄을 더하면 이어서 처리한다. 이미 있는 프레임은 건너뛰고,
# 한 동작이 두 번 실패하면 FAIL 을 남기고 다음으로 넘어간다. 장면을 고쳤으면 FORCE=1.
set -uo pipefail
cd "$(dirname "$0")/.."
B="${BLENDER_EXE:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
Q=${QUEUE:-blender/renders/queue.txt}  # FORCE=1 은 대기열 전체를 다시 만들므로 QUEUE 로 새 파일을 지정한다
mkdir -p blender/renders/logs
for id in "$@"; do echo "$id" >> "$Q"; done

render_one() {
  local id=$1 log=blender/renders/logs/$1.log view
  "$B" -b --factory-startup --python-exit-code 1 --python blender/scripts/build_motion.py -- --id "$id" --force > "$log" 2>&1 || return 1
  "$B" -b "blender/scenes/$id.blend" --python-exit-code 1 --python blender/scripts/validate_scene.py >> "$log" 2>&1 || return 1
  for view in 0 1 2 3 4 5 6 7; do
    "$B" -b "blender/scenes/$id.blend" --python-exit-code 1 --python blender/scripts/render_exercise.py -- \
      --exercise "$id" --quality final --view "$view" ${FORCE:+--force} >> "$log" 2>&1 || return 1
  done
  [ "$(find "blender/renders/$id" -path '*frames*' -name '*.png' | wc -l)" -ge 960 ]
}

line=1
while id=$(sed -n "${line}p" "$Q" | tr -d '\r') && [ -n "$id" ]; do
  line=$((line + 1))
  if [ -z "${FORCE:-}" ] && [ "$(find "blender/renders/$id" -path '*frames*' -name '*.png' 2>/dev/null | wc -l)" -ge 960 ]; then
    continue
  fi
  start=$(date +%s)
  if render_one "$id" || { echo "RETRY $id"; sleep 20; render_one "$id"; }; then
    echo "DONE $id $(( $(date +%s) - start ))s"
  else
    echo "FAIL $id (blender/renders/logs/$id.log)"
  fi
done
echo QUEUE_EMPTY
