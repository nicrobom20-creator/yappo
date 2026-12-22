#!/bin/sh
# Run from the repository root. Pass an empty scratch directory as argument.
set -eu
frames=${1:?pass a scratch directory}
out=frontend/public/journey/london-trip
blender -b -t 3 -P tools/london.py -- "$frames" all
ffmpeg -loglevel error -y -framerate 24 -i "$frames/%03d.png" \
  -vf "format=yuv420p,median=radius=2:planes=1,hqdn3d=9:13:7:8,unsharp=5:5:0.65,eq=saturation=1.15" \
  -an -vcodec libx264 -preset slow -threads 3 -crf 20 -movflags +faststart "$out.mp4"
ffmpeg -loglevel error -y -ss 2 -i "$out.mp4" -frames:v 1 -quality 91 "$out.webp"
