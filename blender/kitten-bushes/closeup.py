import bpy
from mathutils import Vector
s = bpy.context.scene
s.frame_set(50)
rig = bpy.data.objects["KittenRig"]
t = rig.matrix_world.translation + Vector((0.0, 0, 0.13))
c = s.camera
c.location = t + Vector((0.25, -0.75, 0.12))
c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler()
c.data.lens = 60
c.data.dof.focus_distance = (t - c.location).length
c.data.dof.aperture_fstop = 5.6
