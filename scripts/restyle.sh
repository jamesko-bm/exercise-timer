#!/usr/bin/env bash
# 장면을 다시 만들고(build), 새 스타일로 렌더(render)한다. 사용: bash scripts/restyle.sh build|preview|render [id...]
# 진행 상황은 blender/renders/restyle/status.txt 에 쌓인다. render 는 끝난 동작을 건너뛴다.
cd "$(dirname "$0")/.."
B="${BLENDER_EXE:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
R=blender/renders/restyle
mkdir -p $R
mode=$1; shift
ids=${*:-$(node -e 'console.log(require("./scripts/exercises.source.json").map(e=>e.id).join(" "))')}
for id in $ids; do
  start=$(date +%s)
  case $mode in
    build)
      script=blender/scripts/build_${id//-/_}.py
      if [ -f "$script" ]; then args=(--python "$script" -- --force); else args=(--python blender/scripts/build_motion.py -- --id "$id" --force); fi
      built=1
      for scale in 1 0.4 0; do
        WIDEN_SCALE=$scale "$B" -b --factory-startup --python-exit-code 1 "${args[@]}" > $R/$id.build.log 2>&1 || { built=0; break; }
        node scripts/check-hits.mjs $id >> $R/hits.txt && break
        [ $scale != 0 ] || built=0
      done
      [ $built = 1 ] ;;
    preview)
      "$B" -b blender/scenes/$id.blend --python-exit-code 1 --python blender/scripts/style_xray.py -- "$id" --frames 1,31,55,91 > $R/$id.log 2>&1 ;;
    render)
      [ -f $R/$id.done ] && continue
      rm -f blender/renders/$id/frames/*.png
      "$B" -b blender/scenes/$id.blend --python-exit-code 1 --python blender/scripts/style_xray.py -- "$id" > $R/$id.log 2>&1 \
        && [ "$(ls blender/renders/$id/frames/*.png | wc -l)" -eq 120 ] && touch $R/$id.done ;;
  esac
  if [ $? -eq 0 ]; then result=OK; else result=FAIL; fi
  echo "$(date +%H:%M) $mode $id $result $(( $(date +%s) - start ))s" >> $R/status.txt
done
echo "$(date +%H:%M) $mode QUEUE_DONE" >> $R/status.txt
