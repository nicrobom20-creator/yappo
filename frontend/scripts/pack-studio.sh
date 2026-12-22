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
  -filter_complex_threads 2 -filter_complex '[0:v]split[color][mask];[mask]alphaextract[a];[color]format=yuv444p,hqdn3d=9:7:0:0[clean];[clean][a]alphamerge,format=rgba,scale=256:256:flags=lanczos,tile=12x5' \
  -frames:v 1 -c:v libwebp -quality 83 "$atlas"
# Small stills avoid decoding the full set in menus and wardrobe grids.
ffmpeg -v error -y -threads 2 -i "$atlas" \
  -vf "crop=256:256:0:0" -frames:v 1 -c:v libwebp -quality 89 "$out/$id-point.webp" \
  -vf "crop=256:256:0:512" -frames:v 1 -c:v libwebp -quality 89 "$out/$id-idle.webp" \
  -vf "crop=256:256:0:1024" -frames:v 1 -c:v libwebp -quality 89 "$out/$id-celebrate.webp"
