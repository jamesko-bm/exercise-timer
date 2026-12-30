#!/usr/bin/env bash
# 미리보기 프레임(1,31,55,91)을 한 장으로 모은다. 사용: bash scripts/restyle-sheet.sh out.png id...
cd "$(dirname "$0")/.."
out=$1; shift
args=(); f=""; l=""; n=0; row=0
for id in "$@"; do
  c=0
  for fr in 0001 0031 0055 0091; do
    args+=(-i blender/renders/$id/frames/$fr.png); f+="[$n]scale=400:225[s$n];"; l+="$((c*400))_$((row*225))|"; n=$((n+1)); c=$((c+1))
  done
  row=$((row+1))
done
for i in $(seq 0 $((n-1))); do f+="[s$i]"; done
ffmpeg -loglevel error -y "${args[@]}" -filter_complex "${f}xstack=inputs=$n:layout=${l%|}" "$out"
