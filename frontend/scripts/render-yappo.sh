#!/usr/bin/env bash
# Usage: bash frontend/scripts/render-yappo.sh /path/to/Yappo.blend /path/to/empty/output
# The final argument is a new directory so an existing animation cannot be overwritten.
set -eu
scene=${1:?Pass Yappo.blend}
out=${2:?Pass a new output directory}
mkdir "$out"
blender -b "$scene" -t 3 -o "$out/frame-####" -F PNG -s 1 -e 60 -a
ffmpeg -v error -n -start_number 1 -i "$out/frame-%04d.png" \
  -vf 'scale=300:300:flags=lanczos,format=rgba,tile=12x5' \
  -frames:v 1 -c:v libwebp -quality 83 "$out/yappo-studio.webp"
