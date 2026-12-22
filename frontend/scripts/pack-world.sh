#!/usr/bin/env bash
# Convert Blender output to mobile textures. The lower 480 pixels are the river.
set -eu
source_dir=${1:?Directory containing cities/ and props/ renders}
out=${2:?Directory for the art/ and journey/ assets}
mkdir -p "$out/art" "$out/journey"
for path in "$source_dir"/cities/*.png; do
  key=$(basename "$path" .png)
  ffmpeg -v error -y -i "$path" -filter_complex_threads 2 \
    -filter_complex '[0:v]format=yuv444p,hqdn3d=9:7:0:0,split[scene][water];[water]crop=720:480:0:888,avgblur=sizeX=4:sizeY=1[soft];[scene][soft]overlay=0:888:format=yuv444,gblur=sigma=0.56,format=yuv420p' \
    -frames:v 1 -c:v libwebp -quality 76 "$out/art/$key-720.webp"
done
for name in trunk trunk-open padlock token; do
  width=384
  if [[ "$name" = token || "$name" = padlock ]]; then width=128; fi
  ffmpeg -v error -y -i "$source_dir/props/$name.png" -vf "scale=$width:$width:flags=lanczos" \
    -frames:v 1 -c:v libwebp -quality 85 "$out/journey/$name.webp"
done
