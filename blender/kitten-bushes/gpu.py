# Enables Metal GPU rendering for this Blender session (device prefs aren't stored in the .blend).
import os
import bpy
p = bpy.context.preferences.addons["cycles"].preferences
p.compute_device_type = "METAL"
p.get_devices()
for d in p.devices:
    d.use = d.type == "METAL"
s = bpy.context.scene
s.cycles.device = "GPU"
pct = os.environ.get("PCT")
if pct:
    s.render.resolution_percentage = int(pct)
spp = os.environ.get("SPP")
if spp:
    s.cycles.samples = int(spp)
print("[gpu] devices", [(d.name, d.use) for d in p.devices], "pct", s.render.resolution_percentage, "spp", s.cycles.samples, flush=True)
