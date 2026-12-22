#!/usr/bin/env bash
# Run from frontend/ with a scratch directory as argument.
set -eu
out=${1:?Scratch directory}
blender -b -t "${THREADS:-3}" --python-exit-code 1 -P scripts/model-compass.py -- "$out/compass.png"
ffmpeg -v error -y -i "$out/compass.png" -vf "scale=384:144:flags=lanczos" \
  -frames:v 1 -c:v libwebp -quality 91 public/journey/compass.webp
