#!/usr/bin/env bash
# Run from frontend/ with an empty scratch directory.
set -eu
out=${1:?Scratch directory}
mkdir -p "$out"
for name in yappo bunny cat fox bear lumi; do
  if [ "$name" = yappo ]; then
    blender -b --python-exit-code 1 -P scripts/model-yappo.py -- "$out/$name.blend"
  else
    blender -b --python-exit-code 1 -P scripts/model-friends.py -- "$name" "$out/$name.blend"
  fi
  blender -b "$out/$name.blend" -t "${THREADS:-3}" --python-exit-code 1 -P scripts/joint-passes.py -- "$name" "$out/$name"
  ffmpeg -v error -y -threads 2 -i "$out/$name/part-%d.png" -filter_threads 2 \
    -vf "format=gbrap,premultiply=inplace=1,scale=512:512:flags=lanczos,unpremultiply=inplace=1,format=rgba,tile=3x3" \
    -frames:v 1 -c:v libwebp -quality 94 "public/mascots/$name-joints.webp"
done
python3 - "$out" <<'PY'
import json
from pathlib import Path
import sys
parts = {p.parent.name: json.loads(p.read_text()) for p in sorted(Path(sys.argv[1]).glob('*/joints.json'))}
assert set(parts) == {"yappo", "cat", "bear", "bunny", "lumi", "fox"}
Path('src/components/joints.json').write_text(json.dumps(parts, indent=2) + '\n')
PY
