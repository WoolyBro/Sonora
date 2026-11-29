import os, bpy
s = bpy.context.scene
if os.environ.get("PCT"):
    s.render.resolution_percentage = int(os.environ["PCT"])
