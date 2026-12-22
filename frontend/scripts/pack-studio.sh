#!/usr/bin/env bash
# One transparent texture per companion. Preserve the edge, never blend across poses.
set -eu
frames=${1:?Blender render directory}
out=${2:?WebP directory}
id=${3:?Mascot id}
mkdir -p "$out"
name=$id
if [ "$id" = yappo ]; then id=parrot; fi
atlas="$out/$name-studio.webp"
ffmpeg -v error -y -threads 2 -start_number 1 -i "$frames/frame-%04d.png" \
  -filter_threads 2 -vf 'format=gbrap,premultiply=inplace=1,scale=256:256:flags=lanczos,unpremultiply=inplace=1,format=rgba,tile=12x5' \
  -frames:v 1 -c:v libwebp -quality 84 "$atlas"
# Make the reduced motion poses from the original render, avoiding a second lossy encode.
for entry in point:0001 idle:0025 celebrate:0049; do
  pose=${entry%:*}
  frame=${entry#*:}
  ffmpeg -v error -y -i "$frames/frame-$frame.png" -filter_threads 2 \
    -vf "format=gbrap,premultiply=inplace=1,scale=256:256:flags=lanczos,unpremultiply=inplace=1,format=rgba" \
    -frames:v 1 -c:v libwebp -quality 91 "$out/$id-$pose.webp"
done
