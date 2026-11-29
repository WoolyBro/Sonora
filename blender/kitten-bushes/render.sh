#!/bin/zsh
# Renders the full 7 s loop (168 frames, 1920x1080) on the GPU, then encodes an MP4.
set -e
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
mkdir -p renders/final
"$B" -b kitten_bushes.blend -P gpu.py -o //renders/final/frame_#### -F PNG -x 1 -a
"$B" -b --factory-startup -P encode.py
