#!/usr/bin/env bash
# Usage: bash frontend/scripts/render-yappo.sh /path/to/scene.blend /path/to/new/output [mascot]
set -eu
scene=${1:?Pass a .blend file}
out=${2:?Pass a new output directory}
name=${3:-yappo}
mkdir "$out"
blender -b "$scene" -t "${THREADS:-3}" -o "$out/frame-####" -F PNG -s 1 -e 60 -a
bash "$(dirname "$0")/pack-studio.sh" "$out" "$out" "$name"
