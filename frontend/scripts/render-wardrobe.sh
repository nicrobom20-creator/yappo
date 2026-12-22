#!/usr/bin/env bash
# Run from frontend/ with a scratch directory as argument.
set -eu
out=${1:?Scratch directory}
blender -b -t "${THREADS:-3}" --python-exit-code 1 -P scripts/model-wardrobe.py -- "$out"
ffmpeg -v error -y -threads 2 -start_number 0 -i "$out/piece-%02d.png" -filter_complex_threads 2 \
  -vf "scale=256:256:flags=lanczos,tile=5x6" -frames:v 1 -c:v libwebp -quality 91 public/mascots/wardrobe.webp
cp "$out/pieces.json" src/components/wardrobePieces.json
