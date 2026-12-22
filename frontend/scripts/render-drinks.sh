#!/usr/bin/env bash
# Run from frontend/ with a scratch directory as argument.
set -eu
out=${1:?Scratch directory}
blender -b -t "${THREADS:-3}" --python-exit-code 1 -P scripts/model-drinks.py -- "$out"
for name in tea coffee; do
  ffmpeg -v error -y -i "$out/$name.png" -vf "scale=224:224:flags=lanczos" \
    -frames:v 1 -c:v libwebp -quality 91 "public/journey/$name.webp"
done
