#!/bin/zsh
# Renders the cartoon 7 s loop (168 frames, 1920x1080, Eevee + Freestyle), then encodes an MP4.
set -e
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
rm -rf renders/toon_final && mkdir -p renders/toon_final
"$B" -b kitten_toon.blend -o //renders/toon_final/frame_#### -F PNG -x 1 -a
SRC=toon_final OUT=kitten_toon_loop.mp4 "$B" -b --factory-startup -P encode.py
