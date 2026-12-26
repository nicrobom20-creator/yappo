#!/usr/bin/env bash
# From frontend/ run bash scripts/render-london.sh <scratch folder> [day|dusk]
set -euo pipefail
out=${1:?Scratch folder}
light=${2:-dusk}
case "$light" in
  day) asset=public/journey/doorway-day ;;
  dusk) asset=public/journey/doorway ;;
  *) exit 2 ;;
esac
mkdir -p "$out/travel"
blender -b -t "${THREADS:-3}" --factory-startup --python-exit-code 1 \
  -P scripts/model-london.py -- "$out" 960 36 "$light"
ffmpeg -v error -y -i "$out/london.png" -vf "hqdn3d=4:3:0:0" -frames:v 1 -c:v libwebp -quality 84 "$asset.webp"
blender -b "$out/London.blend" -t "${THREADS:-3}" --python-exit-code 1 \
  --python-expr 'import bpy; s=bpy.context.scene; s.render.resolution_percentage=50; s.cycles.samples=6' \
  -o "$out/travel/####" -s 1 -e 17 -a
ffmpeg -v error -y -framerate 30 -i "$out/travel/%04d.png" -vf "hqdn3d=7:6:5:4,gblur=sigma=0.78" \
  -pix_fmt yuv420p -an -c:v libx264 -preset slow -crf 24 -movflags +faststart "$asset.mp4"
