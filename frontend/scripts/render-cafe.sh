#!/usr/bin/env bash
# From frontend/ run bash scripts/render-cafe.sh path/to/scratch/
set -eu
out=${1:?Scratch directory}
mkdir -p "$out"
for name in window window-day counter walnut apron; do
  blender -b -t "${THREADS:-3}" --python-exit-code 1 -P scripts/model-cafe.py -- "$name" "$out/$name.png" 960
  ffmpeg -y -v error -i "$out/$name.png" -frames:v 1 -c:v libwebp -quality 91 "public/journey/london-$name.webp"
done
