"""Encodes renders/<SRC>/frame_####.png into a seamless-loop MP4 with Blender's own FFmpeg."""
import os
import bpy

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "renders", os.environ.get("SRC", "final"))
files = sorted(f for f in os.listdir(src) if f.endswith(".png"))
scn = bpy.context.scene
scn.render.fps = 24
scn.frame_start = 1
scn.frame_end = len(files)
scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
scn.render.resolution_percentage = 100
# Frames are already final colours: pass them through untouched (the default AgX view would grey them).
scn.view_settings.view_transform = "Standard"
scn.view_settings.look = "None"
scn.sequencer_colorspace_settings.name = "sRGB"
se = scn.sequence_editor_create()
strips = se.strips if hasattr(se, "strips") else se.sequences  # renamed in Blender 5
strip = strips.new_image("frames", os.path.join(src, files[0]), channel=1, frame_start=1)
for f in files[1:]:
    strip.elements.append(f)
if hasattr(scn.render.image_settings, "media_type"):
    scn.render.image_settings.media_type = "VIDEO"  # Blender 5: video output lives behind a media type
scn.render.image_settings.file_format = "FFMPEG"
ff = scn.render.ffmpeg
ff.format = "MPEG4"
ff.codec = "H264"
ff.constant_rate_factor = "HIGH"
ff.ffmpeg_preset = "GOOD"
ff.gopsize = 24
scn.render.filepath = os.path.join(here, "renders", os.environ.get("OUT", "kitten_bushes_loop.mp4"))
scn.render.use_sequencer = True
bpy.ops.render.render(animation=True)
print("[encode] wrote", scn.render.filepath, len(files), "frames")
