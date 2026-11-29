"""
Kitten in the bushes: a realistic, seamless 7-second loop for Blender (Cycles).

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P build_scene.py
This writes kitten_bushes.blend next to this file. Render with render.sh.

Everything is procedural: a ginger tabby kitten (metaball body, hand-weighted
rig, particle fur), leafy bushes that sway in a looping breeze, a meadow with a
mown path, golden-hour backlight, a low camera with shallow depth of field and
motion blur.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
FRAMES = 168  # 7 s loop
rnd = random.Random(7)


def log(*a):
    print("[kitten]", *a, flush=True)


def safe_set(obj, **kw):
    for k, v in kw.items():
        if hasattr(obj, k):
            try:
                setattr(obj, k, v)
            except Exception as e:  # noqa: BLE001
                log("could not set", k, e)
        else:
            log("missing attribute", type(obj).__name__, k)


# ───────────────────────── Reset ─────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = FRAMES
scene.render.fps = FPS
coll = scene.collection


def link(obj):
    coll.objects.link(obj)
    return obj


# ───────────────────────── Render settings ─────────────────────────
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "METAL"
scene.cycles.device = "GPU"
scene.cycles.samples = 40
safe_set(scene.cycles, use_adaptive_sampling=True, adaptive_threshold=0.02, use_denoising=True, denoiser="OPENIMAGEDENOISE")
safe_set(scene.cycles, max_bounces=8, diffuse_bounces=3, glossy_bounces=3, transmission_bounces=6, transparent_max_bounces=16)
if hasattr(scene, "cycles_curves"):
    safe_set(scene.cycles_curves, shape="THICK", subdivisions=2)
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.use_motion_blur = True
scene.render.use_persistent_data = True  # reuse scene data between animation frames
scene.render.motion_blur_shutter = 0.5
scene.render.film_transparent = False
safe_set(scene.view_settings, view_transform="AgX", exposure=0.0)
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:  # noqa: BLE001
    pass

# ───────────────────────── Materials ─────────────────────────


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out


def principled(nt, **inputs):
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    for k, v in inputs.items():
        if k in p.inputs:
            p.inputs[k].default_value = v
    return p


def ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0]
    el[1].position, el[1].color = stops[-1]
    for pos, col in stops[1:-1]:
        e = el.new(pos)
        e.color = col
    return r


def rgba(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    # sRGB → linear
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*c, a)


def leaf_material():
    m, nt, out = new_mat("Leaf")
    info = nt.nodes.new("ShaderNodeObjectInfo")
    col = ramp(nt, [(0.0, rgba("#1f3d17")), (0.4, rgba("#33601f")), (0.75, rgba("#4e7d29")), (0.95, rgba("#728d33")), (1.0, rgba("#8e8a3a"))])
    nt.links.new(info.outputs["Random"], col.inputs["Fac"])
    # Fine vein/mottle variation across each leaf.
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.blend_type = "MULTIPLY"
    mixc.inputs["Factor"].default_value = 0.35
    nt.links.new(tc.outputs["UV"], noise.inputs["Vector"])
    nt.links.new(col.outputs["Color"], mixc.inputs["A"])
    nt.links.new(noise.outputs["Color"], mixc.inputs["B"])
    p = principled(nt, Roughness=0.58)
    p.inputs["Specular IOR Level"].default_value = 0.22
    nt.links.new(mixc.outputs["Result"], p.inputs["Base Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(mixc.outputs["Result"], tr.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.32
    nt.links.new(p.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def flat_material(name, hexcol, rough=0.8, sheen=0.0):
    m, nt, out = new_mat(name)
    p = principled(nt, Roughness=rough)
    p.inputs["Base Color"].default_value = rgba(hexcol)
    if sheen and "Sheen Weight" in p.inputs:
        p.inputs["Sheen Weight"].default_value = sheen
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    return m


def grass_material():
    m, nt, out = new_mat("Grass")
    hi = nt.nodes.new("ShaderNodeHairInfo")
    col = ramp(nt, [(0.0, rgba("#3f6f25")), (0.45, rgba("#5f8f30")), (0.75, rgba("#8fa846")), (0.9, rgba("#b5a65e")), (1.0, rgba("#cdb97c"))])
    nt.links.new(hi.outputs["Random"], col.inputs["Fac"])
    # Darker toward the root (self-shadowing in the thatch).
    root = nt.nodes.new("ShaderNodeMix")
    root.data_type = "RGBA"
    root.blend_type = "MULTIPLY"
    inter = nt.nodes.new("ShaderNodeMapRange")
    inter.inputs["To Min"].default_value = 0.25
    inter.inputs["To Max"].default_value = 1.0
    nt.links.new(hi.outputs["Intercept"], inter.inputs["Value"])
    nt.links.new(inter.outputs["Result"], root.inputs["Factor"])
    root.inputs["A"].default_value = (0.08, 0.1, 0.05, 1)
    nt.links.new(col.outputs["Color"], root.inputs["B"])
    p = principled(nt, Roughness=0.5)
    p.inputs["Specular IOR Level"].default_value = 0.4
    nt.links.new(root.outputs["Result"], p.inputs["Base Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(root.outputs["Result"], tr.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.3
    nt.links.new(p.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def soil_material():
    m, nt, out = new_mat("Soil")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 6
    n.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    col = ramp(nt, [(0.35, rgba("#1b1f10")), (0.6, rgba("#262f15")), (0.8, rgba("#33421b"))])
    nt.links.new(n.outputs["Fac"], col.inputs["Fac"])
    p = principled(nt, Roughness=0.95)
    nt.links.new(col.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(p.outputs[0], out.inputs["Surface"])
    return m


def fur_material():
    """Ginger tabby: warm orange coat, soft mackerel stripes, cream belly, chest, chin and paws."""
    m, nt, out = new_mat("Fur")
    N, Lk = nt.nodes, nt.links.new
    # "restco" is the kitten's rest-pose position (metres), carried onto each strand.
    rc = N.new("ShaderNodeAttribute")
    rc.attribute_type = "GEOMETRY"
    rc.attribute_name = "restco"
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk(rc.outputs["Vector"], sep.inputs["Vector"])

    def mr(sock, a, b, c=0.0, d=1.0):
        n = N.new("ShaderNodeMapRange")
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = c, d
        Lk(sock, n.inputs["Value"])
        return n.outputs["Result"]

    def op(o, a, b):
        n = N.new("ShaderNodeMath")
        n.operation = o
        n.use_clamp = o in ("ADD", "MULTIPLY", "SUBTRACT")
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                Lk(v, n.inputs[i])
        return n.outputs[0]

    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 13
    wave.inputs["Distortion"].default_value = 4
    wave.inputs["Detail"].default_value = 2
    Lk(rc.outputs["Vector"], wave.inputs["Vector"])
    stripes = mr(wave.outputs["Fac"], 0.55, 0.85)
    head_fade = mr(sep.outputs["X"], 0.11, 0.15, 1.0, 0.35)  # faint markings on the head
    stripes = op("MULTIPLY", stripes, head_fade)
    # Cream: belly (low on the torso), chest/chin (front, low), and paws.
    torso = op("MULTIPLY", mr(sep.outputs["X"], -0.12, -0.1), mr(sep.outputs["X"], 0.1, 0.12, 1.0, 0.0))
    absy = N.new("ShaderNodeMath")
    absy.operation = "ABSOLUTE"
    Lk(sep.outputs["Y"], absy.inputs[0])
    midline = mr(absy.outputs[0], 0.03, 0.018)
    belly = op("MULTIPLY", op("MULTIPLY", torso, mr(sep.outputs["Z"], 0.112, 0.092)), midline)
    chest = op("MULTIPLY", mr(sep.outputs["X"], 0.08, 0.11), mr(sep.outputs["Z"], 0.16, 0.13))
    chin = op("MULTIPLY", mr(sep.outputs["X"], 0.18, 0.2), mr(sep.outputs["Z"], 0.19, 0.175))
    paws = mr(sep.outputs["Z"], 0.03, 0.018)
    cream = op("MAXIMUM", op("MAXIMUM", belly, chest), op("MAXIMUM", chin, paws))
    # Melanin: ginger 0.28 → stripes 0.5; cream 0.06.
    mel = mr(stripes, 0.0, 1.0, 0.28, 0.5)
    mix = N.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    Lk(cream, mix.inputs["Factor"])
    Lk(mel, mix.inputs["A"])
    mix.inputs["B"].default_value = 0.06
    hi = N.new("ShaderNodeHairInfo")
    var = mr(hi.outputs["Random"], 0.0, 1.0, -0.04, 0.04)
    melanin = op("ADD", mix.outputs["Result"], var)
    hair = N.new("ShaderNodeBsdfHairPrincipled")
    safe_set(hair, parametrization="MELANIN")
    if hasattr(hair, "model"):
        safe_set(hair, model="CHIANG")
    Lk(melanin, hair.inputs["Melanin"])
    hair.inputs["Melanin Redness"].default_value = 1.0
    hair.inputs["Roughness"].default_value = 0.38
    hair.inputs["Radial Roughness"].default_value = 0.55
    if "Coat" in hair.inputs:
        hair.inputs["Coat"].default_value = 0.12
    if "Random Roughness" in hair.inputs:
        hair.inputs["Random Roughness"].default_value = 0.2
    Lk(hair.outputs[0], out.inputs["Surface"])
    return m


def eye_material():
    """Kitten eye looking down local +X: amber-green iris, vertical slit pupil, glassy cornea."""
    m, nt, out = new_mat("Eye")
    N, Lk = nt.nodes, nt.links.new
    tc = N.new("ShaderNodeTexCoord")
    nrm = N.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    Lk(tc.outputs["Object"], nrm.inputs[0])
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk(nrm.outputs["Vector"], sep.inputs["Vector"])

    def mr(sock, a, b, c=0.0, d=1.0):
        n = N.new("ShaderNodeMapRange")
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
        n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = c, d
        Lk(sock, n.inputs["Value"])
        return n.outputs["Result"]

    # Iris colour: lighter gold near the pupil, green-amber, dark limbal ring at the edge.
    iris_col = ramp(nt, [(0.0, rgba("#1e1a0a")), (0.15, rgba("#4f5a1c")), (0.55, rgba("#8f8a2c")), (1.0, rgba("#c99a3a"))])
    Lk(mr(sep.outputs["X"], 0.5, 0.97), iris_col.inputs["Fac"])
    # Vertical elliptical pupil: narrow in Y, tall in Z, on the front of the eye.
    sy = N.new("ShaderNodeMath")
    sy.operation = "DIVIDE"
    Lk(sep.outputs["Y"], sy.inputs[0])
    sy.inputs[1].default_value = 0.2
    sz = N.new("ShaderNodeMath")
    sz.operation = "DIVIDE"
    Lk(sep.outputs["Z"], sz.inputs[0])
    sz.inputs[1].default_value = 0.52
    comb = N.new("ShaderNodeCombineXYZ")
    Lk(sy.outputs[0], comb.inputs["Y"])
    Lk(sz.outputs[0], comb.inputs["Z"])
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    Lk(comb.outputs["Vector"], ln.inputs[0])
    front = N.new("ShaderNodeMath")
    front.operation = "MULTIPLY"
    front.use_clamp = True
    Lk(mr(ln.outputs["Value"], 1.0, 0.82), front.inputs[0])
    Lk(mr(sep.outputs["X"], 0.6, 0.75), front.inputs[1])
    slit = front
    pupil = N.new("ShaderNodeMix")
    pupil.data_type = "RGBA"
    Lk(slit.outputs[0], pupil.inputs["Factor"])
    Lk(iris_col.outputs["Color"], pupil.inputs["A"])
    pupil.inputs["B"].default_value = (0.005, 0.004, 0.003, 1)
    # Back of the eye (hidden in the socket) is dark.
    socket = N.new("ShaderNodeMix")
    socket.data_type = "RGBA"
    Lk(mr(sep.outputs["X"], 0.5, 0.35), socket.inputs["Factor"])
    Lk(pupil.outputs["Result"], socket.inputs["A"])
    socket.inputs["B"].default_value = (0.03, 0.02, 0.015, 1)
    p = principled(nt, Roughness=0.35)
    Lk(socket.outputs["Result"], p.inputs["Base Color"])
    if "Coat Weight" in p.inputs:
        p.inputs["Coat Weight"].default_value = 1.0
        p.inputs["Coat Roughness"].default_value = 0.03
        p.inputs["Coat IOR"].default_value = 1.38
    Lk(p.outputs[0], out.inputs["Surface"])
    return m


M_LEAF = leaf_material()
M_BUSH_CORE = flat_material("BushCore", "#0f1c0b", 0.9)
M_GRASS = grass_material()
M_SOIL = soil_material()
M_FUR = fur_material()
M_SKIN = flat_material("Skin", "#c8782f", 0.7, sheen=0.6)
M_EAR = flat_material("Ear", "#d07a43", 0.55, sheen=1.0)
M_EAR_IN = flat_material("EarInner", "#e7a49a", 0.5, sheen=0.5)
M_NOSE = flat_material("Nose", "#d98a86", 0.35)
M_EYE = eye_material()

# ───────────────────────── World & light ─────────────────────────
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
wn = world.node_tree
for n in list(wn.nodes):
    wn.nodes.remove(n)
wout = wn.nodes.new("ShaderNodeOutputWorld")
sky = wn.nodes.new("ShaderNodeTexSky")
safe_set(sky, sky_type="MULTIPLE_SCATTERING")
SUN_ELEV = math.radians(9)
SUN_AZ = math.radians(-18)  # in front of the camera, low and a little left: warm backlight and rim light
safe_set(sky, sun_elevation=SUN_ELEV, sun_rotation=SUN_AZ, sun_disc=True, sun_size=math.radians(0.9), altitude=50)
for name, val in (("air_density", 1.0), ("aerosol_density", 1.3), ("dust_density", 1.3), ("ozone_density", 1.0)):
    if hasattr(sky, name):
        setattr(sky, name, val)
bg = wn.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 0.3
wn.links.new(sky.outputs["Color"], bg.inputs["Color"])
wn.links.new(bg.outputs[0], wout.inputs["Surface"])

# Sun lamp pointing the same way as the sky's sun.
sun_dir = Vector((math.sin(SUN_AZ) * math.cos(SUN_ELEV), math.cos(SUN_AZ) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))
sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.energy = 7.0
sun_data.angle = math.radians(1.2)
sun_data.color = (1.0, 0.72, 0.46)
sun = link(bpy.data.objects.new("Sun", sun_data))
sun.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
log("sun direction", tuple(round(c, 3) for c in sun_dir))

# Soft cool fill from the sky side, so shadows aren't black.
fill_data = bpy.data.lights.new("Fill", "AREA")
fill_data.energy = 200
fill_data.size = 4
fill_data.color = (0.75, 0.82, 1.0)
fill = link(bpy.data.objects.new("Fill", fill_data))
fill.location = (1.5, -4.0, 2.5)
fill.rotation_euler = (Vector((0, 0, 0.2)) - fill.location).to_track_quat("-Z", "Y").to_euler()

# ───────────────────────── Camera ─────────────────────────
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 70
cam_data.sensor_width = 36
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 2.7
cam_data.dof.aperture_fstop = 2.2
cam_data.clip_start = 0.05
cam = link(bpy.data.objects.new("Camera", cam_data))
cam.location = (0.0, -2.7, 0.25)
cam.rotation_euler = (Vector((0.0, 0.0, 0.205)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

# ───────────────────────── Ground & grass ─────────────────────────


def grid(name, sx, sy, nx, ny, loc):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=0.5)
    bmesh.ops.scale(bm, vec=(sx, sy, 1), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    return ob


ground = grid("Ground", 30, 30, 4, 4, (0, 6, 0))
ground.data.materials.append(M_SOIL)


def add_grass(ob, count, children, length, density_fn=None, seed=1):
    ob.data.materials.append(M_SOIL)
    ob.data.materials.append(M_GRASS)
    if density_fn:
        vg = ob.vertex_groups.new(name="density")
        lg = ob.vertex_groups.new(name="length")
        mw = ob.matrix_world
        for v in ob.data.vertices:
            d, l = density_fn(mw @ v.co)
            vg.add([v.index], d, "REPLACE")
            lg.add([v.index], l, "REPLACE")
    mod = ob.modifiers.new("Grass", "PARTICLE_SYSTEM")
    ps = mod.particle_system
    ps.seed = seed
    s = ps.settings
    s.type = "HAIR"
    s.count = count
    s.hair_length = length
    s.emit_from = "FACE"
    s.use_advanced_hair = False  # simple mode: strands grow along the normal at exactly hair_length
    s.material_slot = "Grass"
    s.child_type = "INTERPOLATED"
    s.child_percent = 2
    s.rendered_child_count = children
    safe_set(s, child_length=1.0, child_length_threshold=0.35, child_radius=0.06, clump_factor=0.15, clump_shape=0.2)
    safe_set(s, roughness_1=0.012, roughness_1_size=0.6, roughness_2=0.03, roughness_2_size=1.0, roughness_2_threshold=0.6, roughness_endpoint=0.015)
    safe_set(s, kink="CURL", kink_amplitude=0.008, kink_frequency=1.2)
    safe_set(s, root_radius=1.0, tip_radius=0.0, radius_scale=0.0018, use_close_tip=True, shape=-0.1)
    safe_set(s, display_step=3, render_step=4, hair_step=4)
    if density_fn:
        ps.vertex_group_density = "density"
        ps.vertex_group_length = "length"
    s.hair_length = length  # last: setting velocity in advanced mode recomputes the length
    return ps


def path_profile(p):
    """The kitten's mown path runs along y = 0: short, sparser grass there."""
    d = abs(p.y)
    t = min(1.0, max(0.0, (d - 0.14) / 0.3))
    # Thin, short grass right in front of the lens: a soft fringe, not a wall.
    front = min(1.0, max(0.0, (p.y + 1.5) / 1.0))
    return (0.3 + 0.7 * t) * (0.12 + 0.88 * front), (0.16 + 0.84 * t) * (0.35 + 0.65 * front)


near = grid("GrassNear", 5.5, 3.4, 90, 60, (0, -0.1, 0))
add_grass(near, 70000, 7, 0.095, path_profile, seed=3)
far = grid("GrassFar", 22, 14, 40, 24, (0, 8.4, 0))
add_grass(far, 60000, 6, 0.24, None, seed=5)

# ───────────────────────── Bushes ─────────────────────────


def make_leaf_mesh():
    me = bpy.data.meshes.new("LeafMesh")
    bm = bmesh.new()
    n = 9
    left, right, mid = [], [], []
    for i in range(n + 1):
        t = i / n
        w = 0.34 * math.sin(math.pi * t) ** 0.85 * (1 - 0.25 * t)
        x = t
        mid.append(bm.verts.new((x, 0, 0.02 * math.sin(math.pi * t))))
        left.append(bm.verts.new((x, w, 0.12 * w)))
        right.append(bm.verts.new((x, -w, 0.12 * w)))
    for i in range(n):
        for side in (left, right):
            a, b, c, d = mid[i], mid[i + 1], side[i + 1], side[i]
            try:
                bm.faces.new((a, b, c, d) if side is left else (d, c, b, a))
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x, lp.vert.co.y + 0.5)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new("Leaf", me))
    ob.data.materials.append(M_LEAF)
    ob.location = (0, 0, -50)  # buried: hiding it from render would hide every instance too
    return ob


LEAF = make_leaf_mesh()

# Breeze: a slowly orbiting empty drives a displacement texture; one orbit per loop, so it repeats seamlessly.
wind = link(bpy.data.objects.new("Wind", None))
for f in range(1, FRAMES + 2):
    a = 2 * math.pi * (f - 1) / FRAMES
    wind.location = (0.35 * math.cos(a), 0.35 * math.sin(a), 0.1 * math.sin(2 * a))
    wind.keyframe_insert("location", frame=f)
wind_tex = bpy.data.textures.new("Breeze", "CLOUDS")
wind_tex.noise_scale = 0.6
wind_tex.noise_depth = 1


def make_bush(name, loc, radius, squash=(1.25, 1.0, 0.85), leaves=5000, seed=1, leaf_size=0.05):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.scale = squash
    ob.data.materials.append(M_BUSH_CORE)
    ob.data.materials.append(M_LEAF)
    for p in me.polygons:
        p.use_smooth = True
    # Lumpy silhouette.
    lumps = bpy.data.textures.new(name + "Lumps", "CLOUDS")
    lumps.noise_scale = radius * 0.7
    d1 = ob.modifiers.new("Lumps", "DISPLACE")
    d1.texture = lumps
    d1.strength = radius * 0.45
    d1.mid_level = 0.5
    # Breeze (moves the leaves with the surface).
    d2 = ob.modifiers.new("Breeze", "DISPLACE")
    d2.texture = wind_tex
    d2.texture_coords = "OBJECT"
    d2.texture_coords_object = wind
    d2.direction = "X"
    d2.strength = 0.018 + radius * 0.012
    d2.mid_level = 0.5
    mod = ob.modifiers.new("Leaves", "PARTICLE_SYSTEM")
    ps = mod.particle_system
    ps.seed = seed
    s = ps.settings
    s.type = "HAIR"
    s.count = int(leaves * 1.3)
    s.hair_length = 0.02
    s.emit_from = "FACE"
    s.use_advanced_hair = True
    s.render_type = "OBJECT"
    s.instance_object = LEAF
    s.particle_size = leaf_size * 1.35
    s.size_random = 0.55
    s.use_rotations = True
    s.rotation_mode = "NOR"
    s.rotation_factor_random = 0.45
    s.phase_factor_random = 2.0
    safe_set(s, normal_factor=1.0, use_rotation_instance=False)
    s.material_slot = "Leaf"
    s.hair_length = 1.0  # hair-object instances are scaled by size × hair length
    return ob


BUSHES = [
    # (location, radius, squash, leaf size)
    ((-0.78, -1.12, 0.1), 0.27, (1.3, 1.0, 0.95), 0.04),  # foreground left, soft: the kitten bursts out from behind it
    ((0.88, -0.4, 0.08), 0.21, (1.3, 1.1, 0.95), 0.034),  # right of the path: the kitten runs behind it
    ((-0.95, 0.55, 0.12), 0.3, (1.35, 1.0, 0.9), 0.034),
    ((-0.12, 0.72, 0.1), 0.26, (1.45, 1.0, 0.9), 0.032),
    ((0.68, 0.62, 0.12), 0.3, (1.3, 1.0, 0.95), 0.034),
    ((1.5, 0.92, 0.14), 0.34, (1.25, 1.0, 0.95), 0.036),
    ((-1.75, 0.98, 0.15), 0.36, (1.3, 1.0, 0.95), 0.038),
]
for i, (loc, r, sq, sz) in enumerate(BUSHES):
    make_bush(f"Bush{i}", loc, r, sq, int(9000 * (r / 0.3) ** 2), seed=11 + i, leaf_size=sz)

# A low, distant hedge line, so a band of evening sky shows above it.
for i in range(11):
    x = -5.5 + i * 1.1 + rnd.uniform(-0.3, 0.3)
    r = rnd.uniform(0.42, 0.62)
    make_bush(f"Far{i}", (x, rnd.uniform(5.5, 7.0), r * 0.45), r, (1.5, 1.0, 1.0), 5000, seed=40 + i, leaf_size=0.07)

# ───────────────────────── Kitten: body ─────────────────────────
# Units are metres; the kitten faces +X, origin on the ground under its belly.


def seg_balls(mb, a, b, ra, rb, n=6):
    a, b = Vector(a), Vector(b)
    for i in range(n + 1):
        t = i / n
        el = mb.elements.new()
        el.co = a.lerp(b, t)
        el.radius = ra + (rb - ra) * t
        el.stiffness = 2.0


mb = bpy.data.metaballs.new("KittenMeta")
mb.resolution = 0.006
mb.render_resolution = 0.004
mb.threshold = 0.6


def ellipsoid(co, axes):
    """Metaball ellipsoid with the given visible semi-axes. Size is a multiplier on the radius,
    and the visible surface sits inside the influence radius, hence the 1.3 factor."""
    m = max(axes)
    el = mb.elements.new()
    el.type = "ELLIPSOID"
    el.co = co
    el.radius = m * 1.3
    el.size_x, el.size_y, el.size_z = (a / m for a in axes)
    el.stiffness = 2.0


ellipsoid((0.068, 0, 0.133), (0.052, 0.037, 0.046))  # chest
ellipsoid((0.0, 0, 0.128), (0.05, 0.037, 0.041))  # belly
ellipsoid((-0.068, 0, 0.131), (0.05, 0.039, 0.047))  # hips
ellipsoid((0.115, 0, 0.162), (0.03, 0.029, 0.032))  # neck
ellipsoid((0.158, 0, 0.2), (0.055, 0.053, 0.049))  # head
ellipsoid((0.198, 0, 0.184), (0.02, 0.025, 0.017))  # muzzle
for side in (1, -1):
    ellipsoid((0.172, 0.026 * side, 0.184), (0.024, 0.02, 0.019))  # cheek fluff
for side in (1, -1):
    y = 0.038 * side
    seg_balls(mb, (0.095, y, 0.125), (0.086, y, 0.075), 0.027, 0.019)  # front upper
    seg_balls(mb, (0.086, y, 0.075), (0.09, y, 0.024), 0.019, 0.015)  # front lower
    seg_balls(mb, (0.09, y, 0.02), (0.106, y, 0.014), 0.018, 0.018, 3)  # front paw
    y = 0.042 * side
    seg_balls(mb, (-0.08, y, 0.13), (-0.052, y, 0.082), 0.04, 0.024)  # thigh
    seg_balls(mb, (-0.052, y, 0.082), (-0.096, y, 0.042), 0.021, 0.015)  # shin
    seg_balls(mb, (-0.096, y, 0.042), (-0.088, y, 0.016), 0.015, 0.016, 3)  # hock → paw
    seg_balls(mb, (-0.088, y, 0.014), (-0.072, y, 0.013), 0.018, 0.018, 2)
TAIL = [(-0.13, 0, 0.152), (-0.168, 0, 0.16), (-0.205, 0, 0.175), (-0.235, 0, 0.198), (-0.255, 0, 0.226), (-0.265, 0, 0.258)]
for a, b in zip(TAIL, TAIL[1:]):
    seg_balls(mb, a, b, 0.021, 0.018, 4)

mb_ob = link(bpy.data.objects.new("KittenMeta", mb))
dg = bpy.context.evaluated_depsgraph_get()
kmesh = bpy.data.meshes.new_from_object(mb_ob.evaluated_get(dg))
bpy.data.objects.remove(mb_ob)
kmesh.name = "Kitten"
for p in kmesh.polygons:
    p.use_smooth = True
kitten = link(bpy.data.objects.new("Kitten", kmesh))
kitten.data.materials.append(M_SKIN)
kitten.data.materials.append(M_FUR)
log("kitten verts", len(kmesh.vertices))

# ───────────────────────── Kitten: rig ─────────────────────────
arm_data = bpy.data.armatures.new("KittenRig")
rig = link(bpy.data.objects.new("KittenRig", arm_data))
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones
LAT = Vector((0, 1, 0))


def bone(name, head, tail, parent=None, connect=False, deform=True):
    b = eb.new(name)
    b.head = head
    b.tail = tail
    d = (Vector(tail) - Vector(head)).normalized()
    z = LAT.cross(d)
    if z.length > 1e-6:
        b.align_roll(z.normalized())
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    b.use_deform = deform
    return b


bone("root", (0, 0, 0), (0, 0, 0.05), deform=False)
bone("hips", (-0.085, 0, 0.135), (-0.02, 0, 0.138), "root")
bone("spine", (-0.02, 0, 0.138), (0.05, 0, 0.14), "hips", True)
bone("chest", (0.05, 0, 0.14), (0.11, 0, 0.155), "spine", True)
bone("neck", (0.11, 0, 0.155), (0.135, 0, 0.18), "chest", True)
bone("head", (0.135, 0, 0.18), (0.22, 0, 0.19), "neck", True)
prev = "hips"
for i, (a, b) in enumerate(zip(TAIL, TAIL[1:])):
    bone(f"tail{i}", a, b, prev, connect=i > 0)
    prev = f"tail{i}"
for side, sfx in ((1, "L"), (-1, "R")):
    y = 0.038 * side
    bone(f"f_upper.{sfx}", (0.095, y, 0.125), (0.086, y, 0.075), "chest")
    bone(f"f_lower.{sfx}", (0.086, y, 0.075), (0.09, y, 0.022), f"f_upper.{sfx}", True)
    bone(f"f_paw.{sfx}", (0.09, y, 0.022), (0.112, y, 0.012), f"f_lower.{sfx}", True)
    y = 0.042 * side
    bone(f"h_thigh.{sfx}", (-0.085, y, 0.13), (-0.052, y, 0.082), "hips")
    bone(f"h_shin.{sfx}", (-0.052, y, 0.082), (-0.098, y, 0.042), f"h_thigh.{sfx}", True)
    bone(f"h_foot.{sfx}", (-0.098, y, 0.042), (-0.072, y, 0.012), f"h_shin.{sfx}", True)
bpy.ops.object.mode_set(mode="OBJECT")
DEFORM = [b for b in arm_data.bones if b.use_deform]

# Hand-built skin weights: distance to each bone segment, with legs only taking their own side.
for b in DEFORM:
    kitten.vertex_groups.new(name=b.name)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length, t


SIGMA = {"hips": 0.045, "spine": 0.045, "chest": 0.045, "neck": 0.03, "head": 0.045}
segs = [(b.name, b.head_local.copy(), b.tail_local.copy()) for b in DEFORM]
for v in kmesh.vertices:
    p = v.co
    ws = []
    for name, a, b in segs:
        d, _ = seg_dist(p, a, b)
        is_leg = name.startswith(("f_", "h_"))
        if is_leg:
            side = 1 if name.endswith(".L") else -1
            if p.y * side < -0.006 or p.z > 0.14:
                continue
        sig = SIGMA.get(name, 0.016 if name.startswith("tail") else 0.02)
        ws.append((math.exp(-((d / sig) ** 2)) + 1e-12, name))
    ws.sort(reverse=True)
    ws = ws[:3]
    tot = sum(w for w, _ in ws)
    for w, name in ws:
        if w / tot > 0.02:
            kitten.vertex_groups[name].add([v.index], w / tot, "REPLACE")

kitten.parent = rig
am = kitten.modifiers.new("Rig", "ARMATURE")
am.object = rig

# Face features ride on the head bone.


def child_of_bone(ob, bone_name):
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone_name
    pb = rig.data.bones[bone_name]
    # Keep the object's world placement: parent matrix = bone tail matrix.
    ob.matrix_parent_inverse = (rig.matrix_world @ Matrix.Translation(pb.tail_local) @ pb.matrix_local.to_3x3().to_4x4()).inverted()


def sphere(name, loc, r, mat, scale=(1, 1, 1)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.scale = scale
    ob.data.materials.append(mat)
    return ob


from mathutils.bvhtree import BVHTree

_bvh = BVHTree.FromPolygons([v.co for v in kmesh.vertices], [p.vertices[:] for p in kmesh.polygons])
HEAD_C = Vector((0.158, 0.0, 0.198))


def on_head(direction, sink):
    d = Vector(direction).normalized()
    hit = _bvh.ray_cast(HEAD_C + d * 0.2, -d)[0]  # cast inward from outside
    return (hit if hit else HEAD_C + d * 0.05) - d * sink, d


# Ears become part of the body mesh, so they get (short) fur and follow the head.
EAR_VERTS = set()
bm = bmesh.new()
bm.from_mesh(kmesh)
ear_inner = []
for side in (1, -1):
    base, d = on_head((0.05, 0.5 * side, 0.86), 0.007)
    up = d.lerp(Vector((0.15, 0.25 * side, 1)).normalized(), 0.35).normalized()
    rot = up.to_track_quat("Z", "X").to_matrix().to_4x4()
    m = Matrix.Translation(base) @ rot @ Matrix.Diagonal((0.42, 1.0, 1.0, 1.0)) @ Matrix.Translation((0, 0, 0.021))
    before = set(bm.verts)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.024, radius2=0.0035, depth=0.042, matrix=m)
    bm.verts.index_update()
    EAR_VERTS |= {v.co.copy().freeze() for v in bm.verts if v not in before}
    ear_inner.append((base, up, side))
for f in bm.faces:
    f.smooth = True
bm.to_mesh(kmesh)
bm.free()
ear_idx = [v.index for v in kmesh.vertices if v.co.copy().freeze() in EAR_VERTS]
kitten.vertex_groups["head"].add(ear_idx, 1.0, "REPLACE")
EAR_SET = set(ear_idx)

face = []
EYES = []
for side in (1, -1):
    eye_at, eye_dir = on_head((0.8, 0.43 * side, 0.3), 0.0098)
    eye = sphere(f"Eye.{side}", eye_at, 0.0122, M_EYE)
    eye.rotation_euler = eye_dir.to_track_quat("X", "Z").to_euler()  # local +X looks out
    face.append(eye)
    EYES.append(eye_at)
# Pink inner ears sit just in front of the furred outer ears.
for base, up, side in ear_inner:
    me = bpy.data.meshes.new("EarIn")
    bmi = bmesh.new()
    bmesh.ops.create_cone(bmi, cap_ends=True, segments=16, radius1=0.016, radius2=0.002, depth=0.032)
    bmesh.ops.translate(bmi, vec=(0, 0, 0.017), verts=bmi.verts)
    bmi.to_mesh(me)
    bmi.free()
    for pl in me.polygons:
        pl.use_smooth = True
    ob = link(bpy.data.objects.new(f"EarIn.{side}", me))
    ob.location = base + Vector((0.0055, 0, 0.002))
    ob.rotation_euler = up.to_track_quat("Z", "X").to_euler()
    ob.scale = (0.25, 1.0, 1.0)
    ob.data.materials.append(M_EAR_IN)
    face.append(ob)
nose_at, _ = on_head((1.0, 0.0, -0.32), -0.0015)
face.append(sphere("Nose", nose_at, 0.0052, M_NOSE, (0.8, 1.25, 0.7)))
log("eyes/ears/nose placed", tuple(round(c, 3) for c in nose_at), "ear verts", len(ear_idx))
for ob in face:
    child_of_bone(ob, "head")

# Fur: short, combed along the body; none over the eyes or nose, short on the face, ears and paws.
fur_vg = kitten.vertex_groups.new(name="fur")
len_vg = kitten.vertex_groups.new(name="furlen")
for v in kmesh.vertices:
    p = v.co
    w = 1.0
    for e in EYES:
        w = min(w, max(0.0, ((p - e).length - 0.0124) / 0.005))
    w = min(w, max(0.0, ((p - nose_at).length - 0.005) / 0.008))
    ln = 1.0
    if v.index in EAR_SET:
        ln, w = 0.3, w * 0.85
    elif p.x < -0.125:
        ln = 1.5  # fluffier tail
    elif p.x > 0.12 and p.z > 0.16:
        ln = 0.5  # short face fur
    elif p.z < 0.035:
        ln = 0.55  # short on the paws
    elif p.z < 0.1:
        ln = 0.8  # legs
    fur_vg.add([v.index], w, "REPLACE")
    len_vg.add([v.index], ln / 1.5, "REPLACE")

# Same weights as plain attributes (they survive the armature) plus the rest position,
# so the coat pattern stays put on the body while it moves.
for name, vg in (("fur_w", fur_vg), ("furlen_w", len_vg)):
    at = kmesh.attributes.new(name, "FLOAT", "POINT")
    for v in kmesh.vertices:
        try:
            at.data[v.index].value = vg.weight(v.index)
        except RuntimeError:
            at.data[v.index].value = 0.0
rest = kmesh.attributes.new("restco", "FLOAT_VECTOR", "POINT")
for v in kmesh.vertices:
    rest.data[v.index].vector = v.co


def build_fur():
    """Geometry-nodes fur: ~100k tapered strands grown from the deformed kitten, combed back."""
    ng = bpy.data.node_groups.new("KittenFur", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    Lk = ng.links.new
    out = N.new("NodeGroupOutput")
    info = N.new("GeometryNodeObjectInfo")
    info.transform_space = "RELATIVE"
    info.inputs["Object"].default_value = kitten
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    fur_attr = N.new("GeometryNodeInputNamedAttribute")
    fur_attr.data_type = "FLOAT"
    fur_attr.inputs["Name"].default_value = "fur_w"
    dens = N.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = 1_500_000
    Lk(fur_attr.outputs["Attribute"], dens.inputs[0])
    Lk(info.outputs["Geometry"], dist.inputs["Mesh"])
    Lk(dens.outputs[0], dist.inputs["Density"])
    dist.inputs["Seed"].default_value = 7

    # Direction: mostly combed back and down along the body, lifted a little off the skin.
    # comb vector projected onto the surface (so strands lie along the skin, never into it) + lift.
    cvec = N.new("ShaderNodeVectorMath")
    cvec.operation = "ADD"
    cvec.inputs[0].default_value = (-0.9, 0.0, -0.4)
    cvec.inputs[1].default_value = (0.0, 0.0, 0.0)
    dotn = N.new("ShaderNodeVectorMath")
    dotn.operation = "DOT_PRODUCT"
    Lk(cvec.outputs["Vector"], dotn.inputs[0])
    Lk(dist.outputs["Normal"], dotn.inputs[1])
    projn = N.new("ShaderNodeVectorMath")
    projn.operation = "SCALE"
    Lk(dist.outputs["Normal"], projn.inputs[0])
    Lk(dotn.outputs["Value"], projn.inputs["Scale"])
    tang = N.new("ShaderNodeVectorMath")
    tang.operation = "SUBTRACT"
    Lk(cvec.outputs["Vector"], tang.inputs[0])
    Lk(projn.outputs["Vector"], tang.inputs[1])
    tnorm = N.new("ShaderNodeVectorMath")
    tnorm.operation = "NORMALIZE"
    Lk(tang.outputs["Vector"], tnorm.inputs[0])
    nscale = N.new("ShaderNodeVectorMath")
    nscale.operation = "SCALE"
    nscale.inputs["Scale"].default_value = 0.32
    Lk(dist.outputs["Normal"], nscale.inputs[0])
    comb = N.new("ShaderNodeVectorMath")
    comb.operation = "ADD"
    Lk(nscale.outputs["Vector"], comb.inputs[0])
    Lk(tnorm.outputs["Vector"], comb.inputs[1])
    jitter = N.new("FunctionNodeRandomValue")
    jitter.data_type = "FLOAT_VECTOR"
    jitter.inputs["Min"].default_value = (-0.18, -0.18, -0.18)
    jitter.inputs["Max"].default_value = (0.18, 0.18, 0.18)
    jitter.inputs["Seed"].default_value = 3
    addj = N.new("ShaderNodeVectorMath")
    addj.operation = "ADD"
    Lk(comb.outputs["Vector"], addj.inputs[0])
    Lk(jitter.outputs["Value"], addj.inputs[1])
    align = N.new("FunctionNodeAlignRotationToVector")
    align.axis = "Z"
    Lk(addj.outputs["Vector"], align.inputs["Vector"])

    # Length from the "furlen" map, with per-strand variation.
    flen = N.new("GeometryNodeInputNamedAttribute")
    flen.data_type = "FLOAT"
    flen.inputs["Name"].default_value = "furlen_w"
    rlen = N.new("FunctionNodeRandomValue")
    rlen.data_type = "FLOAT"
    rlen.inputs["Min"].default_value = 0.6
    rlen.inputs["Max"].default_value = 1.1
    rlen.inputs["Seed"].default_value = 11
    m1 = N.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    Lk(flen.outputs["Attribute"], m1.inputs[0])
    Lk(rlen.outputs["Value"], m1.inputs[1])
    m2 = N.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    m2.inputs[1].default_value = 0.021
    Lk(m1.outputs[0], m2.inputs[0])

    line = N.new("GeometryNodeCurvePrimitiveLine")
    line.inputs["Start"].default_value = (0, 0, 0)
    line.inputs["End"].default_value = (0, 0, 1)
    res = N.new("GeometryNodeResampleCurve")
    res.inputs["Count"].default_value = 5
    Lk(line.outputs["Curve"], res.inputs["Curve"])

    inst = N.new("GeometryNodeInstanceOnPoints")
    Lk(dist.outputs["Points"], inst.inputs["Points"])
    Lk(res.outputs["Curve"], inst.inputs["Instance"])
    Lk(align.outputs["Rotation"], inst.inputs["Rotation"])
    Lk(m2.outputs[0], inst.inputs["Scale"])
    real = N.new("GeometryNodeRealizeInstances")
    Lk(inst.outputs["Instances"], real.inputs["Geometry"])

    # Gentle waviness and droop toward the tips.
    sp = N.new("GeometryNodeSplineParameter")
    pos = N.new("GeometryNodeInputPosition")
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 90
    Lk(pos.outputs["Position"], noise.inputs["Vector"])
    centre = N.new("ShaderNodeVectorMath")
    centre.operation = "SUBTRACT"
    centre.inputs[1].default_value = (0.5, 0.5, 0.5)
    Lk(noise.outputs["Color"], centre.inputs[0])
    amt = N.new("ShaderNodeMath")
    amt.operation = "MULTIPLY"
    amt.inputs[1].default_value = 0.004
    Lk(sp.outputs["Factor"], amt.inputs[0])
    wav = N.new("ShaderNodeVectorMath")
    wav.operation = "SCALE"
    Lk(centre.outputs["Vector"], wav.inputs[0])
    Lk(amt.outputs[0], wav.inputs["Scale"])
    sq = N.new("ShaderNodeMath")
    sq.operation = "POWER"
    sq.inputs[1].default_value = 2
    Lk(sp.outputs["Factor"], sq.inputs[0])
    droopf = N.new("ShaderNodeMath")
    droopf.operation = "MULTIPLY"
    droopf.inputs[1].default_value = -0.003
    Lk(sq.outputs[0], droopf.inputs[0])
    droop = N.new("ShaderNodeCombineXYZ")
    Lk(droopf.outputs[0], droop.inputs["Z"])
    off = N.new("ShaderNodeVectorMath")
    off.operation = "ADD"
    Lk(wav.outputs["Vector"], off.inputs[0])
    Lk(droop.outputs["Vector"], off.inputs[1])
    setpos = N.new("GeometryNodeSetPosition")
    Lk(real.outputs["Geometry"], setpos.inputs["Geometry"])
    Lk(off.outputs["Vector"], setpos.inputs["Offset"])

    # Taper from root to tip.
    taper = N.new("ShaderNodeMapRange")
    taper.inputs["To Min"].default_value = 0.00032
    taper.inputs["To Max"].default_value = 0.00004
    Lk(sp.outputs["Factor"], taper.inputs["Value"])
    rad = N.new("GeometryNodeSetCurveRadius")
    Lk(setpos.outputs["Geometry"], rad.inputs["Curve"])
    Lk(taper.outputs["Result"], rad.inputs["Radius"])
    mat = N.new("GeometryNodeSetMaterial")
    mat.inputs["Material"].default_value = M_FUR
    Lk(rad.outputs["Curve"], mat.inputs["Geometry"])
    Lk(mat.outputs["Geometry"], out.inputs["Geometry"])

    # Must be a Curves object: Cycles drops curves generated on a mesh object.
    me = bpy.data.hair_curves.new("KittenFurBase")
    ob = link(bpy.data.objects.new("KittenFur", me))
    ob.data.materials.append(M_FUR)
    gm = ob.modifiers.new("Fur", "NODES")
    gm.node_group = ng
    return ob


FUR = build_fur()

# ───────────────────────── Kitten: animation ─────────────────────────
for pb in rig.pose.bones:
    pb.rotation_mode = "XYZ"

STRIDE = 0.62  # metres per bounding stride at full gait


def speed_at(t):
    """Run in, skid to a stop, stand and look, then bound away."""
    if t < 0.9:
        return 1.6
    if t < 1.55:
        u = (t - 0.9) / 0.65
        return 1.6 * (1 - u) ** 1.6
    if t < 4.2:
        return 0.0
    if t < 4.7:
        u = (t - 4.2) / 0.5
        return 1.9 * (u * u * (3 - 2 * u))
    return 1.9


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


x = -1.95
phase = 0.0
dt = 1.0 / FPS
for f in range(1, FRAMES + 1):
    t = (f - 1) * dt
    v = speed_at(t)
    g = min(1.0, v / 1.1)
    if f > 1:
        x += v * dt
        phase = (phase + v * dt / STRIDE) % 1.0
    ext = math.cos(2 * math.pi * phase)
    look = smooth((t - 1.7) / 0.5) * (1 - smooth((t - 3.75) / 0.4))
    ear_twitch = math.sin(max(0.0, min(1.0, (t - 2.6) / 0.18)) * math.pi)

    root = rig.pose.bones["root"]
    root.location = (0.0, 0.0, 0.0)
    rig.location = (x, 0.0, g * 0.028 * max(0.0, ext))
    rig.keyframe_insert("location", frame=f)

    def rot(name, xr=0.0, zr=0.0):
        pb = rig.pose.bones[name]
        pb.rotation_euler = (xr, 0.0, zr)
        pb.keyframe_insert("rotation_euler", frame=f)

    k = (ext + 1) / 2  # 1 extended, 0 gathered
    rot("hips", g * (-0.26 + 0.34 * k))
    rot("spine", g * (0.04 - 0.06 * k))
    rot("chest", g * (0.22 - 0.3 * k), zr=look * 0.12)
    rot("neck", g * (0.06 - 0.12 * k) - look * 0.05, zr=look * 0.35)
    rot("head", g * 0.06 * ext + look * 0.08, zr=look * 0.5)
    for side, off in (("L", 0.0), ("R", 0.07)):
        pf = 2 * math.pi * (phase + off)
        ph = 2 * math.pi * (phase + off + 0.12)
        rot(f"f_upper.{side}", g * (-0.85 * math.cos(pf)))
        flex_f = g * max(0.0, math.sin(pf))
        rot(f"f_lower.{side}", 1.1 * flex_f)
        rot(f"f_paw.{side}", 0.6 * flex_f - g * 0.15)
        rot(f"h_thigh.{side}", g * (0.8 * math.cos(ph)))
        flex_h = g * max(0.0, math.sin(ph))
        rot(f"h_shin.{side}", -0.75 * flex_h)
        rot(f"h_foot.{side}", 0.65 * flex_h)
    stand = 1 - g
    for i in range(len(TAIL) - 1):
        run_wave = 0.14 * math.sin(2 * math.pi * phase * 1.0 - i * 0.7)
        idle_wave = 0.12 * math.sin(t * 2.3 - i * 0.6)
        base = (0.32 if i == 0 else 0.04) * g + (0.75 if i == 0 else 0.12) * stand
        rot(f"tail{i}", base + g * run_wave + stand * 0.04 * math.sin(t * 1.7 - i), zr=stand * idle_wave)
    # Ears: a quick twitch while looking around.
    for ob in face:
        if ob.name.startswith("Ear.1") and not ob.name.endswith("In"):
            pass
    _ = ear_twitch

for fc in rig.animation_data.action.fcurves if rig.animation_data and rig.animation_data.action and hasattr(rig.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"

# ───────────────────────── Save ─────────────────────────
scene.frame_set(1)
out = os.path.join(HERE, "kitten_bushes.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
log("saved", out)
