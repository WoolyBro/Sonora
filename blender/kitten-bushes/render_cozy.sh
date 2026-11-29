#!/bin/zsh
# Renders the cozy 12 s loop (288 frames, 1920x1080, Eevee + Freestyle), then encodes an MP4.
set -e
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
rm -rf renders/cozy_final && mkdir -p renders/cozy_final
"$B" -b kitten_cozy.blend -o //renders/cozy_final/frame_#### -F PNG -x 1 -a
SRC=cozy_final OUT=kitten_cozy_loop.mp4 "$B" -b --factory-startup -P encode.py
