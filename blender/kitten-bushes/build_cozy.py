"""
Cozy fireside nap: a cel-shaded, ink-outlined, seamless 12-second loop (Eevee + Freestyle).

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P build_cozy.py
Writes kitten_cozy.blend next to this file. Render with render_cozy.sh.

A warm room in the evening: a crackling fireplace, snow falling past the window, a rug and a
plump cushion bed. The fluffy ginger kitten sleeps curled up on it, breathing slowly with a
faint purr and floating "z"s; once per loop it stretches its front paws, yawns, and settles back.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
FRAMES = 288  # 12 s loop: four slow breaths, one stretch
rnd = random.Random(5)


def log(*a):
    print("[toon]", *a, flush=True)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


INK = "#4a2f2a"  # warm dark-brown ink
SHADOW_TINT = "#cf9f98"  # warm rosy shadows

# ───────────────────────── Scene ─────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, FRAMES
scene.render.fps = FPS
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 32
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
coll = scene.collection
noline = bpy.data.collections.new("NoLine")
coll.children.link(noline)
furry = bpy.data.collections.new("FurryLine")
noline.children.link(furry)  # nested: the main line set skips it; the fur line set draws it


def link(ob, line=True):
    (coll if line else noline).objects.link(ob)
    return ob


# Ink lines (Freestyle): silhouettes, borders, creases; constant pixel width.
scene.render.use_freestyle = True
scene.render.line_thickness_mode = "ABSOLUTE"
scene.render.line_thickness = 1.0
fs = bpy.context.view_layer.freestyle_settings
fs.crease_angle = math.radians(80)  # only genuinely sharp folds get lines
ls = fs.linesets[0]
ls.select_by_visibility = True
ls.visibility = "VISIBLE"
ls.select_by_edge_types = True
ls.select_silhouette = True
ls.select_border = True
ls.select_crease = True
ls.select_external_contour = True
ls.select_by_collection = True
ls.collection = noline
ls.collection_negation = "EXCLUSIVE"
style = ls.linestyle or bpy.data.linestyles.new("Ink")
ls.linestyle = style
style.color = srgb(INK)[:3]
style.thickness = 2.0
style.thickness_position = "CENTER"
style.use_chaining = True
style.chaining = "PLAIN"

# The kitten's own line set: same ink, but a soft wavy, fuzzy stroke that reads as fur.
fur_ls = fs.linesets.new("Fur")
for k in ("select_by_visibility", "select_by_edge_types", "select_external_contour", "select_by_collection"):
    setattr(fur_ls, k, True)
# Freestyle draws a line on every tuft, which turns the coat into scribbles, so it stays off
# for the kitten; its outline comes from an inverted hull around the body instead (below).
fur_ls.select_silhouette = True
fur_ls.select_border = False
fur_ls.show_render = False
fur_ls.visibility = "VISIBLE"
fur_ls.select_crease = False
fur_ls.collection = furry
fur_ls.collection_negation = "INCLUSIVE"
fur_style = bpy.data.linestyles.new("FurInk")
fur_ls.linestyle = fur_style
fur_style.color = srgb(INK)[:3]
fur_style.thickness = 2.2
fur_style.thickness_position = "CENTER"
fur_style.use_chaining = True
fur_style.chaining = "PLAIN"
fur_style.use_length_min = True
fur_style.length_min = 34.0
sinus = fur_style.geometry_modifiers.new("Fuzz", "SINUS_DISPLACEMENT")
sinus.wavelength = 9.0
sinus.amplitude = 1.8
noise = fur_style.geometry_modifiers.new("Wobble", "PERLIN_NOISE_1D")
noise.frequency = 10.0
noise.amplitude = 1.2
noise.seed = 3
taper = fur_style.thickness_modifiers.new("Taper", "ALONG_STROKE")
taper.mapping = "CURVE"
taper.value_min = 0.6
taper.value_max = 1.0

# ───────────────────────── Toon materials ─────────────────────────


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def ramp(nt, stops, interp="LINEAR"):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = interp
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0]
    el[1].position, el[1].color = stops[-1]
    for pos, col in stops[1:-1]:
        e = el.new(pos)
        e.color = col
    return r


def toon(name, base, shade=None, hi=0.12, threshold=0.38, color_socket=None, nt_mat=None, normal_attr=None):
    """Two-tone cel shading (lit / lavender shadow) with a thin highlight band, output as emission."""
    if nt_mat:
        m, nt, out = nt_mat
    else:
        m, nt, out = new_mat(name)
    N, Lk = nt.nodes, nt.links.new
    dif = N.new("ShaderNodeBsdfDiffuse")
    if normal_attr:
        na = N.new("ShaderNodeAttribute")
        na.attribute_type = "GEOMETRY"
        na.attribute_name = normal_attr
        to_world = N.new("ShaderNodeVectorTransform")
        to_world.vector_type = "NORMAL"
        to_world.convert_from = "OBJECT"
        to_world.convert_to = "WORLD"
        Lk(na.outputs["Vector"], to_world.inputs["Vector"])
        nn = N.new("ShaderNodeVectorMath")
        nn.operation = "NORMALIZE"
        Lk(to_world.outputs["Vector"], nn.inputs[0])
        Lk(nn.outputs["Vector"], dif.inputs["Normal"])
    s2r = N.new("ShaderNodeShaderToRGB")
    Lk(dif.outputs[0], s2r.inputs[0])
    bw = N.new("ShaderNodeRGBToBW")
    Lk(s2r.outputs["Color"], bw.inputs[0])
    step = ramp(nt, [(0.0, (0, 0, 0, 1)), (threshold, (1, 1, 1, 1))], "CONSTANT")
    Lk(bw.outputs[0], step.inputs["Fac"])
    hstep = ramp(nt, [(0.0, (0, 0, 0, 1)), (0.92, (1, 1, 1, 1))], "CONSTANT")
    Lk(bw.outputs[0], hstep.inputs["Fac"])
    if color_socket is None:
        rgb = N.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = srgb(base)
        color_socket = rgb.outputs[0]
    if shade:
        sh = N.new("ShaderNodeRGB")
        sh.outputs[0].default_value = srgb(shade)
        shade_socket = sh.outputs[0]
    else:
        mul = N.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        Lk(color_socket, mul.inputs["A"])
        mul.inputs["B"].default_value = srgb(SHADOW_TINT)
        shade_socket = mul.outputs["Result"]
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    Lk(step.outputs["Color"], mix.inputs["Factor"])
    Lk(shade_socket, mix.inputs["A"])
    Lk(color_socket, mix.inputs["B"])
    hmix = N.new("ShaderNodeMix")
    hmix.data_type = "RGBA"
    hmul = N.new("ShaderNodeMath")
    hmul.operation = "MULTIPLY"
    hmul.inputs[1].default_value = hi
    Lk(hstep.outputs["Color"], hmul.inputs[0])
    Lk(hmul.outputs[0], hmix.inputs["Factor"])
    Lk(mix.outputs["Result"], hmix.inputs["A"])
    hmix.inputs["B"].default_value = (1, 1, 1, 1)
    # Warm hues: tint by the colour of the light falling here (firelight, lamp), not just its strength.
    bwc = N.new("ShaderNodeCombineColor")
    bmax = N.new("ShaderNodeMath")
    bmax.operation = "MAXIMUM"
    bmax.inputs[1].default_value = 0.08
    Lk(bw.outputs[0], bmax.inputs[0])
    for ch in ("Red", "Green", "Blue"):
        Lk(bmax.outputs[0], bwc.inputs[ch])
    hue = N.new("ShaderNodeMix")
    hue.data_type = "RGBA"
    hue.blend_type = "DIVIDE"
    hue.inputs["Factor"].default_value = 1.0
    Lk(s2r.outputs["Color"], hue.inputs["A"])
    Lk(bwc.outputs["Color"], hue.inputs["B"])
    tint = N.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs["Factor"].default_value = 0.42
    tint.inputs["A"].default_value = (1, 1, 1, 1)
    Lk(hue.outputs["Result"], tint.inputs["B"])
    warm = N.new("ShaderNodeMix")
    warm.data_type = "RGBA"
    warm.blend_type = "MULTIPLY"
    warm.clamp_result = True
    warm.inputs["Factor"].default_value = 1.0
    Lk(hmix.outputs["Result"], warm.inputs["A"])
    Lk(tint.outputs["Result"], warm.inputs["B"])
    em = N.new("ShaderNodeEmission")
    Lk(warm.outputs["Result"], em.inputs["Color"])
    Lk(em.outputs[0], out.inputs["Surface"])
    return m


def flat(name, top, bottom=None, axis="Z", mid=None):
    """Unlit flat colour, optionally a soft gradient (bottom → mid → top) over generated coordinates."""
    m, nt, out = new_mat(name)
    em = nt.nodes.new("ShaderNodeEmission")
    if bottom:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        stops = [(0.0, srgb(bottom))] + ([(0.45, srgb(mid))] if mid else []) + [(1.0, srgb(top))]
        r = ramp(nt, stops)
        nt.links.new(sep.outputs[axis], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = srgb(top)
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def glow(name, color, strength=1.0, falloff=2.0):
    """A soft radial glow (the sun's halo): emission fading to transparent at the edge."""
    m, nt, out = new_mat(name)
    N, Lk = nt.nodes, nt.links.new
    tc = N.new("ShaderNodeTexCoord")
    grad = N.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    Lk(tc.outputs["Object"], grad.inputs["Vector"])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = falloff
    Lk(grad.outputs["Fac"], pw.inputs[0])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = srgb(color)
    em.inputs["Strength"].default_value = strength
    tr = N.new("ShaderNodeBsdfTransparent")
    mix = N.new("ShaderNodeMixShader")
    Lk(pw.outputs[0], mix.inputs["Fac"])
    Lk(tr.outputs[0], mix.inputs[1])
    Lk(em.outputs[0], mix.inputs[2])
    Lk(mix.outputs[0], out.inputs["Surface"])
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    return m


def kitten_material():
    """Ginger with soft darker stripes; cream belly, chest, muzzle and paws (from rest positions)."""
    m, nt, out = new_mat("KittenToon")
    N, Lk = nt.nodes, nt.links.new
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
        n.use_clamp = True
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                Lk(v, n.inputs[i])
        return n.outputs[0]

    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 14
    wave.inputs["Distortion"].default_value = 2.5
    Lk(rc.outputs["Vector"], wave.inputs["Vector"])
    stripe = ramp(nt, [(0.0, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))], "CONSTANT")  # crisp tabby stripes
    Lk(wave.outputs["Fac"], stripe.inputs["Fac"])
    on_back = mr(sep.outputs["Z"], 0.03, 0.07)  # stripes on the back, flanks and legs, not the belly
    not_face = mr(sep.outputs["X"], 0.11, 0.14, 1.0, 0.0)
    stripes = op("MULTIPLY", op("MULTIPLY", stripe.outputs["Color"], on_back), not_face)
    absy = N.new("ShaderNodeMath")
    absy.operation = "ABSOLUTE"
    Lk(sep.outputs["Y"], absy.inputs[0])
    belly = op("MULTIPLY", mr(sep.outputs["Z"], 0.09, 0.075), mr(absy.outputs[0], 0.03, 0.02))
    chest = op("MULTIPLY", op("MULTIPLY", mr(sep.outputs["X"], 0.06, 0.085), mr(sep.outputs["Z"], 0.14, 0.122)), mr(absy.outputs[0], 0.034, 0.024))  # cream chest
    muzzle = op("MULTIPLY", mr(sep.outputs["X"], 0.165, 0.18), mr(sep.outputs["Z"], 0.175, 0.165))
    paws = mr(sep.outputs["Z"], 0.014, 0.008)  # just the toes
    # Cream blaze: narrow between the eyes, widening down over the muzzle.
    widen = N.new("ShaderNodeMath")
    widen.operation = "MULTIPLY_ADD"
    Lk(sep.outputs["Z"], widen.inputs[0])
    widen.inputs[1].default_value = 0.42
    widen.inputs[2].default_value = -0.075  # 0.42 * z - 0.075: grows as z drops below the brow
    dist = N.new("ShaderNodeMath")
    dist.operation = "ADD"
    Lk(absy.outputs[0], dist.inputs[0])
    Lk(widen.outputs[0], dist.inputs[1])
    blaze = op("MULTIPLY", op("MULTIPLY", mr(dist.outputs[0], 0.013, 0.008), mr(sep.outputs["X"], 0.12, 0.14)), mr(sep.outputs["Z"], 0.222, 0.21))
    chin = op("MULTIPLY", mr(sep.outputs["X"], 0.12, 0.14), mr(sep.outputs["Z"], 0.16, 0.148))
    front = op("MAXIMUM", blaze, chin)
    cream = op("MAXIMUM", op("MAXIMUM", op("MAXIMUM", belly, chest), op("MAXIMUM", muzzle, paws)), front)
    c1 = N.new("ShaderNodeMix")
    c1.data_type = "RGBA"
    Lk(stripes, c1.inputs["Factor"])
    c1.inputs["A"].default_value = srgb("#f2a462")
    c1.inputs["B"].default_value = srgb("#c66f3b")
    c2 = N.new("ShaderNodeMix")
    c2.data_type = "RGBA"
    Lk(cream, c2.inputs["Factor"])
    Lk(c1.outputs["Result"], c2.inputs["A"])
    c2.inputs["B"].default_value = srgb("#fff0dc")
    return toon("KittenToon", None, color_socket=c2.outputs["Result"], nt_mat=(m, nt, out), threshold=0.36, normal_attr="shade_n")


# ───────────────────────── Cozy room materials ─────────────────────────
M_KIT = kitten_material()
M_INK = flat("Ink", INK)
M_EAR_IN = toon("EarIn", "#f6b3bd")
M_NOSE = toon("Nose", "#b8606a")
M_MOUTH = flat("MouthIn", "#7a3b3e")
M_ZZZ = flat("Zzz", "#fff3dc")
M_BLUSH = flat("Blush", "#f3a19a")


def pattern_toon(name, a, b, kind, scale, shade_tint=None, threshold=0.34, axis="X", dist=0.0, hard=0.5):
    """Toon material whose base colour alternates between two tones (stripes, planks or rings)."""
    m, nt, out = new_mat(name)
    N, Lk = nt.nodes, nt.links.new
    tc = N.new("ShaderNodeTexCoord")
    wave = N.new("ShaderNodeTexWave")
    wave.wave_type = kind
    if kind == "BANDS":
        wave.bands_direction = axis
    else:
        wave.rings_direction = "SPHERICAL"
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = dist
    Lk(tc.outputs["Object"], wave.inputs["Vector"])
    step = ramp(nt, [(0.0, (0, 0, 0, 1)), (hard, (1, 1, 1, 1))], "CONSTANT")
    Lk(wave.outputs["Fac"], step.inputs["Fac"])
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    Lk(step.outputs["Color"], mix.inputs["Factor"])
    mix.inputs["A"].default_value = srgb(a)
    mix.inputs["B"].default_value = srgb(b)
    return toon(name, None, color_socket=mix.outputs["Result"], nt_mat=(m, nt, out), threshold=threshold)


M_WALL = pattern_toon("Wall", "#eaa97e", "#e19c72", "BANDS", 9.0, hard=0.82)
M_WAINSCOT = toon("Wainscot", "#b9674c", threshold=0.3)
M_TRIM = toon("Trim", "#f4d4b2", threshold=0.3)
M_FLOOR = pattern_toon("Floor", "#b57352", "#8f5238", "BANDS", 7.0, axis="Y", dist=0.6, hard=0.92, threshold=0.28)
M_RUG = pattern_toon("Rug", "#c8644b", "#e39a6c", "RINGS", 3.2, hard=0.62, threshold=0.28)
M_BED = toon("Bed", "#e3a845", threshold=0.34)
M_BED_IN = toon("BedInner", "#f6dba4", threshold=0.3)
M_STONE = toon("Stone", "#d7b49c", threshold=0.32)
M_HEARTH = toon("Hearth", "#a17d6b", threshold=0.3)
M_FIREBOX = flat("Firebox", "#3b2423", "#2a1819")
M_WOOD = toon("Mantel", "#8c4f36", threshold=0.32)
M_LOG = toon("Log", "#6e3f2b", threshold=0.4)
M_FLAME_O = flat("FlameOuter", "#ff8a3d")
M_FLAME_M = flat("FlameMid", "#ffb84d")
M_FLAME_C = flat("FlameCore", "#fff1a6")
M_NIGHT = flat("Night", "#6d80c0", "#3a4985")
M_SNOW = flat("Snow", "#ffffff")
M_FRAME = toon("WindowFrame", "#f6e1c6", threshold=0.3)
M_CURTAIN = toon("Curtain", "#b8584d", threshold=0.34)
M_POT = toon("Pot", "#cb7550", threshold=0.34)
M_LEAF = toon("Leaf", "#86ad6e", threshold=0.34)
M_BOOK_A = toon("BookBlue", "#5f7fa6", threshold=0.34)
M_BOOK_B = toon("BookMustard", "#d0a64c", threshold=0.34)
M_BOOK_C = toon("BookRed", "#ad5848", threshold=0.34)
M_MUG = toon("Mug", "#f5e8d8", threshold=0.32)
M_CANDLE = toon("Candle", "#fbecd2", threshold=0.3)
M_PICTURE = flat("Picture", "#e9b98b", "#c47e62")
M_MOON = flat("Moon", "#fff4d8")

# ───────────────────────── Light, world, camera ─────────────────────────
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = srgb("#e7b48f")
bgn.inputs["Strength"].default_value = 0.45

FIRE_POS = Vector((0.72, 0.86, 0.13))
fire_d = bpy.data.lights.new("FireLight", "POINT")
fire_d.color = (1.0, 0.55, 0.25)
fire_d.shadow_soft_size = 0.08
fire = link(bpy.data.objects.new("FireLight", fire_d), line=False)
fire.location = FIRE_POS + Vector((0, -0.12, 0.04))
# Flicker: a sum of sines with whole cycles per loop, so it repeats seamlessly.
for f in range(1, FRAMES + 2):
    a = 2 * math.pi * (f - 1) / FRAMES
    fire_d.energy = 46 + 7 * math.sin(a * 17) + 5 * math.sin(a * 29 + 1.3) + 3 * math.sin(a * 43 + 2.1)
    fire_d.keyframe_insert("energy", frame=f)

# Warm key light from a lamp off-screen at the front left, so the sleeping face reads.
lamp_d = bpy.data.lights.new("LampLight", "AREA")
lamp_d.energy = 26
lamp_d.size = 0.8
lamp_d.color = (1.0, 0.83, 0.62)
lamp = link(bpy.data.objects.new("LampLight", lamp_d), line=False)
lamp.location = (-0.9, -0.9, 0.95)
lamp.rotation_euler = (Vector((0.0, 0.12, 0.1)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
light_from = (lamp.location - Vector((0, 0.12, 0.1))).normalized()

# Cool moonlight through the window: a faint blue rim for contrast with the warm room.
moon_d = bpy.data.lights.new("WindowLight", "AREA")
moon_d.energy = 6
moon_d.size = 0.6
moon_d.color = (0.6, 0.7, 1.0)
moonl = link(bpy.data.objects.new("WindowLight", moon_d), line=False)
moonl.location = (-0.55, 0.9, 0.75)
moonl.rotation_euler = (Vector((0.0, 0.12, 0.1)) - moonl.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("Camera")
cam_d.lens = 33
cam = link(bpy.data.objects.new("Camera", cam_d), line=False)
cam.location = (-0.06, -0.96, 0.56)
cam.rotation_euler = (Vector((0.06, 0.25, 0.17)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

# ───────────────────────── Helpers ─────────────────────────


def mesh_from_meta(name, elements, resolution=0.008):
    mb = bpy.data.metaballs.new(name)
    mb.resolution = resolution
    mb.render_resolution = resolution
    mb.threshold = 0.6
    for kind, co, axes in elements:
        e = mb.elements.new()
        m = max(axes)
        e.type = kind
        e.co = co
        e.radius = m * 1.3
        if kind == "ELLIPSOID":
            e.size_x, e.size_y, e.size_z = (a / m for a in axes)
        e.stiffness = 2.0
    tmp = bpy.data.objects.new(name + "Tmp", mb)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.metaballs.remove(mb)
    me.name = name
    for p in me.polygons:
        p.use_smooth = True
    return me


def ball(co, r):
    return ("BALL", co, (r, r, r))


def ell(co, axes):
    return ("ELLIPSOID", co, axes)


def box(name, mat, lo, hi, line=True, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), line=line)
    lo, hi = Vector(lo), Vector(hi)
    ob.location = (lo + hi) / 2
    ob.scale = hi - lo
    ob.data.materials.append(mat)
    if bevel:
        bv = ob.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 3
        bv.affect = "EDGES"
    return ob


def cylinder(name, mat, loc, r, depth, rot=(0, 0, 0), line=True, segs=24):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=depth)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.location = loc
    ob.rotation_euler = rot
    ob.data.materials.append(mat)
    return ob


def plane(name, mat, lo, hi, axis="Y", line=True):
    """Axis-aligned rectangle; axis is the normal (Y: facing the camera, Z: floor)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    lo, hi = Vector(lo), Vector(hi)
    if axis == "Y":
        vs = [bm.verts.new((lo.x, lo.y, lo.z)), bm.verts.new((hi.x, lo.y, lo.z)), bm.verts.new((hi.x, lo.y, hi.z)), bm.verts.new((lo.x, lo.y, hi.z))]
    else:
        vs = [bm.verts.new((lo.x, lo.y, lo.z)), bm.verts.new((hi.x, lo.y, lo.z)), bm.verts.new((hi.x, hi.y, lo.z)), bm.verts.new((lo.x, hi.y, lo.z))]
    bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.data.materials.append(mat)
    return ob


def loop_keys(ob, path, fn, step=2, index=-1):
    for f in range(1, FRAMES + 2, step):
        a = 2 * math.pi * (f - 1) / FRAMES
        setattr(ob, path, fn(a, f))
        ob.keyframe_insert(path, frame=f, index=index)


# ───────────────────────── Room ─────────────────────────
WALL_Y = 1.0
plane("Floor", M_FLOOR, (-3, -3, 0), (3, WALL_Y, 0), axis="Z", line=False)
plane("Wall", M_WALL, (-3, WALL_Y, 0.16), (3, WALL_Y, 2.4), line=False)
plane("Wainscot", M_WAINSCOT, (-3, WALL_Y - 0.002, 0.0), (3, WALL_Y - 0.002, 0.16), line=False)
box("ChairRail", M_TRIM, (-3, WALL_Y - 0.02, 0.155), (3, WALL_Y, 0.175))
box("Skirting", M_TRIM, (-3, WALL_Y - 0.015, 0.0), (3, WALL_Y, 0.03))

# Round rug under the bed.
rug_me = bpy.data.meshes.new("Rug")
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=1.0)
bm.to_mesh(rug_me)
bm.free()
rug = link(bpy.data.objects.new("Rug", rug_me))
rug.location = (0.02, 0.14, 0.003)
rug.scale = (0.62, 0.46, 1)
rug.data.materials.append(M_RUG)

# ── fireplace ──
FX = 0.72
box("FireLeft", M_STONE, (FX - 0.4, WALL_Y - 0.15, 0), (FX - 0.27, WALL_Y, 0.47), bevel=0.01)
box("FireRight", M_STONE, (FX + 0.27, WALL_Y - 0.15, 0), (FX + 0.4, WALL_Y, 0.47), bevel=0.01)
box("FireTop", M_STONE, (FX - 0.4, WALL_Y - 0.15, 0.4), (FX + 0.4, WALL_Y, 0.56), bevel=0.01)
box("Mantel", M_WOOD, (FX - 0.46, WALL_Y - 0.2, 0.56), (FX + 0.46, WALL_Y, 0.6), bevel=0.006)
box("Hearth", M_HEARTH, (FX - 0.46, WALL_Y - 0.26, 0), (FX + 0.46, WALL_Y - 0.15, 0.03), bevel=0.006)
plane("Firebox", M_FIREBOX, (FX - 0.27, WALL_Y - 0.03, 0.0), (FX + 0.27, WALL_Y - 0.03, 0.4), line=False)
plane("FireFloor", M_FIREBOX, (FX - 0.27, WALL_Y - 0.15, 0.001), (FX + 0.27, WALL_Y - 0.03, 0.001), axis="Z", line=False)
cylinder("Log1", M_LOG, (FX - 0.05, WALL_Y - 0.09, 0.035), 0.03, 0.34, rot=(0, math.radians(90), math.radians(12)))
cylinder("Log2", M_LOG, (FX + 0.06, WALL_Y - 0.1, 0.06), 0.027, 0.3, rot=(0, math.radians(90), math.radians(-18)))


def flame_mesh(name, w, h):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    n = 14
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        x = w * math.sin(math.pi * (0.12 + 0.88 * t) ** 0.85) ** 1.1 * (1 - t) ** 0.35
        z = h * t
        wob = 0.12 * w * math.sin(t * 9)
        left.append(bm.verts.new((-x + wob, 0, z)))
        right.append(bm.verts.new((x + wob, 0, z)))
    tip = bm.verts.new((0.18 * w, 0, h * 1.12))
    for i in range(n):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    bm.faces.new((left[n], right[n], tip))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    return me


# Three flame tongues, each layered outer/mid/core, flickering on looping sines.
for k, (dx, w, h, c) in enumerate([(-0.08, 0.055, 0.17, (13, 19)), (0.02, 0.07, 0.24, (11, 23)), (0.11, 0.05, 0.15, (17, 29))]):
    for j, (mat, sc, dy) in enumerate([(M_FLAME_O, 1.0, 0.0), (M_FLAME_M, 0.68, -0.004), (M_FLAME_C, 0.38, -0.008)]):
        ob = link(bpy.data.objects.new(f"Flame{k}{j}", flame_mesh(f"Flame{k}{j}", w * sc, h * sc)), line=(j == 0))
        ob.location = (FX + dx, WALL_Y - 0.1 + dy, 0.05)
        ob.data.materials.append(mat)
        ph = k * 1.7 + j * 0.6
        loop_keys(ob, "scale", lambda a, f, ph=ph, c=c: (1 + 0.12 * math.sin(a * c[1] + ph), 1, 1 + 0.18 * math.sin(a * c[0] + ph) + 0.07 * math.sin(a * 37 + ph)), step=1)
        loop_keys(ob, "rotation_euler", lambda a, f, ph=ph, c=c: (0, 0.12 * math.sin(a * c[0] * 0.5 + ph) + 0.05 * math.sin(a * 31 + ph), 0), step=1)

# Mantel things: two candles with tiny flames, a small framed picture, a little plant.
for i, x in enumerate((FX - 0.32, FX - 0.23)):
    hgt = 0.09 if i == 0 else 0.065
    cylinder(f"Candle{i}", M_CANDLE, (x, WALL_Y - 0.1, 0.6 + hgt / 2), 0.018, hgt)
    fl = link(bpy.data.objects.new(f"CandleFlame{i}", flame_mesh(f"CandleFlame{i}", 0.009, 0.03)), line=True)
    fl.location = (x, WALL_Y - 0.12, 0.6 + hgt + 0.003)
    fl.data.materials.append(M_FLAME_M)
    loop_keys(fl, "scale", lambda a, f, i=i: (1, 1, 1 + 0.15 * math.sin(a * (19 + i * 4) + i)), step=1)
box("PictureFrame", M_WOOD, (FX - 0.05, WALL_Y - 0.03, 0.62), (FX + 0.17, WALL_Y - 0.01, 0.82), bevel=0.004)
plane("Picture", M_PICTURE, (FX - 0.035, WALL_Y - 0.032, 0.635), (FX + 0.155, WALL_Y - 0.032, 0.805), line=False)
cylinder("MantelPot", M_POT, (FX + 0.32, WALL_Y - 0.1, 0.635), 0.03, 0.07)
for i in range(5):
    a = -0.9 + i * 0.45
    lf = link(bpy.data.objects.new(f"MantelLeaf{i}", mesh_from_meta(f"MantelLeaf{i}", [ell((0, 0, 0.045), (0.012, 0.004, 0.045))], resolution=0.004)))
    lf.location = (FX + 0.32, WALL_Y - 0.1, 0.66)
    lf.rotation_euler = (0, a * 0.6, 0)
    lf.data.materials.append(M_LEAF)

# ── window with a snowy night outside ──
WX0, WX1, WZ0, WZ1 = -0.98, -0.3, 0.44, 1.12
plane("NightSky", M_NIGHT, (WX0, WALL_Y - 0.004, WZ0), (WX1, WALL_Y - 0.004, WZ1), line=False)
moon = link(bpy.data.objects.new("Moon", mesh_from_meta("Moon", [ball((0, 0, 0), 0.05)], resolution=0.006)), line=False)
moon.location = (-0.5, WALL_Y - 0.006, 0.98)
moon.scale = (1, 0.05, 1)
moon.data.materials.append(M_MOON)
for i in range(46):
    fl = cylinder(f"Snow{i}", M_SNOW, (0, 0, 0), rnd.uniform(0.0035, 0.0065), 0.001, rot=(math.radians(90), 0, 0), line=False, segs=8)
    x0 = rnd.uniform(WX0 + 0.02, WX1 - 0.02)
    ph = rnd.random()
    spd = rnd.choice((2, 3, 4))  # whole falls per loop
    sway = rnd.uniform(0.006, 0.02)
    loop_keys(fl, "location", lambda a, f, x0=x0, ph=ph, spd=spd, sway=sway: (x0 + sway * math.sin(a * 5 + ph * 6), WALL_Y - 0.007, WZ1 - ((a / (2 * math.pi) * spd + ph) % 1.0) * (WZ1 - WZ0)), step=1)
fw = 0.035
box("WinTop", M_FRAME, (WX0 - fw, WALL_Y - 0.03, WZ1), (WX1 + fw, WALL_Y, WZ1 + fw))
box("WinLeft", M_FRAME, (WX0 - fw, WALL_Y - 0.03, WZ0), (WX0, WALL_Y, WZ1))
box("WinRight", M_FRAME, (WX1, WALL_Y - 0.03, WZ0), (WX1 + fw, WALL_Y, WZ1))
box("WinMidV", M_FRAME, ((WX0 + WX1) / 2 - 0.01, WALL_Y - 0.025, WZ0), ((WX0 + WX1) / 2 + 0.01, WALL_Y, WZ1))
box("WinMidH", M_FRAME, (WX0, WALL_Y - 0.025, (WZ0 + WZ1) / 2 - 0.01), (WX1, WALL_Y, (WZ0 + WZ1) / 2 + 0.01))
box("WinSill", M_FRAME, (WX0 - 0.07, WALL_Y - 0.08, WZ0 - 0.035), (WX1 + 0.07, WALL_Y, WZ0), bevel=0.005)
for i, x in enumerate((WX0 - 0.09, WX1 + 0.09)):
    els = [ell((0, 0, 0.62 - k * 0.14), (0.07 - 0.008 * (k % 2), 0.02, 0.09)) for k in range(5)]
    cur = link(bpy.data.objects.new(f"Curtain{i}", mesh_from_meta(f"Curtain{i}", els, resolution=0.008)))
    cur.location = (x, WALL_Y - 0.05, 0.45)
    cur.data.materials.append(M_CURTAIN)
    loop_keys(cur, "rotation_euler", lambda a, f, i=i: (0, 0.015 * math.sin(a + i * 1.5), 0), step=4)

# ── plant and a book stack with a mug ──
cylinder("PlantPot", M_POT, (-1.02, 0.55, 0.08), 0.11, 0.16)
for i in range(9):
    a = i / 9 * math.tau
    lf = link(bpy.data.objects.new(f"PlantLeaf{i}", mesh_from_meta(f"PlantLeaf{i}", [ell((0, 0, 0.13), (0.035, 0.01, 0.13))], resolution=0.008)))
    lf.location = (-1.02, 0.55, 0.15)
    lf.rotation_euler = (0.5 * math.cos(a), 0.5 * math.sin(a), a)
    lf.data.materials.append(M_LEAF)
    loop_keys(lf, "rotation_euler", lambda a2, f, a=a: (0.5 * math.cos(a) + 0.02 * math.sin(a2 + a), 0.5 * math.sin(a), a), step=4)
for i, (m, h, rz) in enumerate([(M_BOOK_A, 0.03, 0.1), (M_BOOK_C, 0.026, -0.12), (M_BOOK_B, 0.028, 0.05)]):
    z0 = sum(x[1] for x in [(M_BOOK_A, 0.03), (M_BOOK_C, 0.026), (M_BOOK_B, 0.028)][:i])
    b = box(f"Book{i}", m, (-0.09, -0.065, z0), (0.09, 0.065, z0 + h), bevel=0.003)
    b.location = (0.47, -0.02, z0 + h / 2)
    b.rotation_euler = (0, 0, rz)
mug = cylinder("Mug", M_MUG, (0.47, -0.02, 0.084 + 0.04), 0.03, 0.08)
handle_me = bpy.data.meshes.new("MugHandle")
bm = bmesh.new()
for k in range(13):
    a = -math.pi / 2 + k / 12 * math.pi
    bm.verts.new((0.03 + 0.02 * math.cos(a), 0, 0.124 + 0.024 * math.sin(a)))
bm.to_mesh(handle_me)
bm.free()
hob = bpy.data.objects.new("MugHandleCurve", handle_me)
coll.objects.link(hob)
hob.location = (0.47, -0.02, 0)
sk = hob.modifiers.new("Skin", "SKIN")
for v in handle_me.skin_vertices[0].data:
    v.radius = (0.006, 0.006)
handle_me.vertices.foreach_set("co", [c for v in handle_me.vertices for c in v.co])
bme = bmesh.new()
bme.from_mesh(handle_me)
for a_, b_ in zip(bme.verts[:-1], bme.verts[1:]):
    bme.edges.new((a_, b_))
bme.to_mesh(handle_me)
bme.free()
hob.data.materials.append(M_MUG)
# ── the cat bed: a plump round cushion with a soft rim ──
BED = Vector((0.0, 0.12, 0.0))
bed_els = [ell((0, 0, 0.035), (0.25, 0.21, 0.035))]
for k in range(40):
    a = k / 40 * math.tau
    bed_els.append(ball((math.cos(a) * 0.235, math.sin(a) * 0.196, 0.05), 0.043))
bed = link(bpy.data.objects.new("Bed", mesh_from_meta("Bed", bed_els, resolution=0.008)))
bed.location = BED
bed.data.materials.append(M_BED)
inner = link(bpy.data.objects.new("BedInner", mesh_from_meta("BedInner", [ell((0, 0, 0.05), (0.19, 0.155, 0.028))], resolution=0.006)))
inner.location = BED
inner.data.materials.append(M_BED_IN)
BED_TOP = 0.074
# ───────────────────────── Kitten ─────────────────────────
# Chibi proportions: big round head, short body and legs, fluffy tail. Faces +X.
TAIL = [(-0.088, 0, 0.12), (-0.122, 0, 0.134), (-0.15, 0, 0.158), (-0.166, 0, 0.192), (-0.168, 0, 0.23), (-0.156, 0, 0.262)]
# Healthy and round, like Guangdang today: short chubby body, small head, plump whisker pads.
els = [
    ell((0.05, 0, 0.11), (0.05, 0.05, 0.05)),
    ell((0.0, 0, 0.1), (0.056, 0.058, 0.053)),
    ell((-0.05, 0, 0.107), (0.05, 0.055, 0.054)),
    ell((0.088, 0, 0.138), (0.032, 0.034, 0.033)),
    ell((0.123, 0, 0.178), (0.056, 0.067, 0.056)),
]
for side in (1, -1):
    els.append(ell((0.148, 0.038 * side, 0.157), (0.028, 0.024, 0.022)))  # cheeks
    els.append(ball((0.158, 0.0145 * side, 0.158), 0.0172))  # whisker pads, tucked in for a short, flat cat face


def seg(a, b, ra, rb, n=5):
    a, b = Vector(a), Vector(b)
    return [ball(tuple(a.lerp(b, i / n)), ra + (rb - ra) * i / n) for i in range(n + 1)]


for side in (1, -1):
    y = 0.034 * side
    els += seg((0.07, y, 0.1), (0.065, y, 0.05), 0.029, 0.023)
    els += seg((0.065, y, 0.05), (0.07, y, 0.02), 0.023, 0.02)
    els += seg((0.07, y, 0.016), (0.085, y, 0.013), 0.023, 0.023, 2)
    y = 0.038 * side
    els += seg((-0.06, y, 0.105), (-0.036, y, 0.066), 0.045, 0.028)
    els += seg((-0.036, y, 0.066), (-0.074, y, 0.035), 0.023, 0.018)
    els += seg((-0.074, y, 0.035), (-0.066, y, 0.015), 0.018, 0.02, 2)
    els += seg((-0.066, y, 0.014), (-0.053, y, 0.013), 0.022, 0.022, 1)
for (a, b), (ra, rb) in zip(zip(TAIL, TAIL[1:]), [(0.022, 0.022), (0.022, 0.022), (0.022, 0.023), (0.023, 0.023), (0.023, 0.021)]):
    els += seg(a, b, ra, rb, 3)
kmesh = mesh_from_meta("Kitten", els, resolution=0.0045)
kitten = bpy.data.objects.new("Kitten", kmesh)
furry.objects.link(kitten)
kitten.data.materials.append(M_KIT)
log("kitten verts", len(kmesh.vertices))

HEAD_C = Vector((0.125, 0.0, 0.178))
_bvh = BVHTree.FromPolygons([v.co for v in kmesh.vertices], [p.vertices[:] for p in kmesh.polygons])


def on_head(direction, sink):
    d = Vector(direction).normalized()
    hit = _bvh.ray_cast(HEAD_C + d * 0.2, -d)[0]
    return (hit if hit else HEAD_C + d * 0.06) - d * sink, d


# Big triangular ears join the body mesh (so they get tufts and ink lines too).
bm = bmesh.new()
bm.from_mesh(kmesh)
n_before = len(bm.verts)
ear_bases = []
for side in (1, -1):
    # Cat ears: short, wide at the base, softly rounded tips, set wide apart (tall narrow ones read as a fox).
    base, d = on_head((-0.02, 0.66 * side, 0.75), 0.011)
    up = d.lerp(Vector((0.08, 0.3 * side, 1)).normalized(), 0.25).normalized()
    m = Matrix.Translation(base) @ up.to_track_quat("Z", "X").to_matrix().to_4x4() @ Matrix.Diagonal((0.42, 1.0, 1.0, 1.0)) @ Matrix.Translation((0, 0, 0.0195))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.031, radius2=0.009, depth=0.039, matrix=m)
    ear_bases.append((base, up, side))
for f in bm.faces:
    f.smooth = True
bm.to_mesh(kmesh)
bm.free()
EAR_IDX = list(range(n_before, len(kmesh.vertices)))

# ── rig ──
arm = bpy.data.armatures.new("KittenRig")
rig = link(bpy.data.objects.new("KittenRig", arm), line=False)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.edit_bones
LAT = Vector((0, 1, 0))


def bone(name, head, tail, parent=None, connect=False, deform=True):
    b = eb.new(name)
    b.head, b.tail = head, tail
    d = (Vector(tail) - Vector(head)).normalized()
    z = LAT.cross(d)
    if z.length > 1e-6:
        b.align_roll(z.normalized())
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    b.use_deform = deform
    return b


bone("root", (0, 0, 0), (0, 0, 0.04), deform=False)
bone("hips", (-0.065, 0, 0.108), (-0.015, 0, 0.11), "root")
bone("spine", (-0.015, 0, 0.11), (0.04, 0, 0.112), "hips", True)
bone("chest", (0.04, 0, 0.112), (0.08, 0, 0.125), "spine", True)
bone("neck", (0.08, 0, 0.125), (0.1, 0, 0.15), "chest", True)
bone("head", (0.1, 0, 0.15), (0.2, 0, 0.17), "neck", True)
prev = "hips"
for i, (a, b) in enumerate(zip(TAIL, TAIL[1:])):
    bone(f"tail{i}", a, b, prev, connect=i > 0)
    prev = f"tail{i}"
for side, sfx in ((1, "L"), (-1, "R")):
    y = 0.032 * side
    bone(f"f_upper.{sfx}", (0.07, y, 0.1), (0.065, y, 0.05), "chest")
    bone(f"f_lower.{sfx}", (0.065, y, 0.05), (0.07, y, 0.018), f"f_upper.{sfx}", True)
    bone(f"f_paw.{sfx}", (0.07, y, 0.018), (0.088, y, 0.01), f"f_lower.{sfx}", True)
    y = 0.035 * side
    bone(f"h_thigh.{sfx}", (-0.06, y, 0.105), (-0.036, y, 0.066), "hips")
    bone(f"h_shin.{sfx}", (-0.036, y, 0.066), (-0.074, y, 0.035), f"h_thigh.{sfx}", True)
    bone(f"h_foot.{sfx}", (-0.074, y, 0.035), (-0.056, y, 0.01), f"h_shin.{sfx}", True)
bpy.ops.object.mode_set(mode="OBJECT")
DEFORM = [b for b in arm.bones if b.use_deform]
for b in DEFORM:
    kitten.vertex_groups.new(name=b.name)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


SIGMA = {"hips": 0.04, "spine": 0.04, "chest": 0.04, "neck": 0.028, "head": 0.06}
segs = [(b.name, b.head_local.copy(), b.tail_local.copy()) for b in DEFORM]
ear_set = set(EAR_IDX)
for v in kmesh.vertices:
    if v.index in ear_set:
        kitten.vertex_groups["head"].add([v.index], 1.0, "REPLACE")
        continue
    p = v.co
    ws = []
    for name, a, b in segs:
        if name.startswith(("f_", "h_")):
            side = 1 if name.endswith(".L") else -1
            if p.y * side < -0.005 or p.z > 0.115:
                continue
        sig = SIGMA.get(name, 0.016 if name.startswith("tail") else 0.018)
        ws.append((math.exp(-((seg_dist(p, a, b) / sig) ** 2)) + 1e-12, name))
    ws.sort(reverse=True)
    ws = ws[:3]
    tot = sum(w for w, _ in ws)
    for w, name in ws:
        if w / tot > 0.02:
            kitten.vertex_groups[name].add([v.index], w / tot, "REPLACE")
kitten.parent = rig
am = kitten.modifiers.new("Rig", "ARMATURE")
am.object = rig


def child_of_bone(ob, bone_name):
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone_name
    pb = rig.data.bones[bone_name]
    ob.matrix_parent_inverse = (rig.matrix_world @ Matrix.Translation(pb.tail_local) @ pb.matrix_local.to_3x3().to_4x4()).inverted()


def sphere(name, loc, r, mat, line=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.location = loc
    ob.data.materials.append(mat)
    return ob


# ── face: closed, sleepy eyes ──
face, EYES, eye_objs = [], [], []
for side in (1, -1):
    at, d = on_head((0.74, 0.5 * side, 0.12), 0.006)
    EYES.append(at)
nose_at, _ = on_head((1.0, 0.0, -0.18), -0.002)
nose = sphere("Nose", nose_at, 0.0055, M_NOSE)
nose.scale = (0.7, 1.2, 0.72)
face.append(nose)


def surf(direction, out=0.0014):
    return on_head(direction, -out)[0]


def stroke(name, pts, width, mat=None):
    """A drawn line on the face (eye, fold, mouth or whisker)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    cu.bevel_resolution = 2
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for i, pt in enumerate(pts):
        sp.points[i].co = (pt.x, pt.y, pt.z, 1.0)
    sp.order_u = 3
    sp.use_endpoint_u = True
    cu.materials.append(mat or M_INK)
    return link(bpy.data.objects.new(name, cu), line=False)


# A soft kawaii face: small sleepy eyes, rosy cheeks, a tiny nose and an "ω" mouth.
for side in (1, -1):
    s_ = side
    # Closed, sleepy eyes: small soft arcs set a little low and wide.
    face.append(stroke(f"EyeClosed.{side}", [surf((0.8, 0.31 * s_, 0.06)), surf((0.77, 0.41 * s_, 0.025)), surf((0.72, 0.5 * s_, 0.055))], 0.0019))
    # The "ω" mouth: two little arcs meeting under the nose.
    face.append(stroke(f"Mouth.{side}", [surf((0.985, 0.0, -0.255), 0.0016), surf((0.98, 0.028 * s_, -0.292), 0.0016), surf((0.97, 0.056 * s_, -0.262), 0.0016)], 0.00115))
    # Rosy cheeks.
    at, d = on_head((0.74, 0.55 * s_, -0.14), -0.0007)
    blush = sphere(f"Blush.{side}", at, 0.0135, M_BLUSH, line=False)
    blush.rotation_euler = d.to_track_quat("X", "Z").to_euler()
    blush.scale = (0.08, 1.15, 0.8)
    face.append(blush)
# Whiskers: three fine dark lines on each side, reaching out past the cheeks.
for side in (1, -1):
    for k in range(3):
        p0 = surf((0.86, 0.42 * side, -0.16 - 0.06 * k), 0.0008)
        p1 = p0 + Vector((0.004, 0.035 * side, 0.003 - 0.006 * k))
        p2 = p0 + Vector((0.0, 0.07 * side, 0.001 - 0.016 * k))
        face.append(stroke(f"Whisker.{side}.{k}", [p0, p1, p2], 0.0006))
# The yawn: a small dark mouth under the ω, nearly shut until the stretch.
mouth_at, mdir = on_head((0.96, 0.0, -0.36), -0.001)
yawn = sphere("Yawn", mouth_at, 0.012, M_MOUTH)
yawn.rotation_euler = mdir.to_track_quat("X", "Z").to_euler()
yawn.scale = (0.35, 0.85, 0.03)
face.append(yawn)
for base, up, side in ear_bases:
    me = bpy.data.meshes.new("EarIn")
    bmi = bmesh.new()
    bmesh.ops.create_cone(bmi, cap_ends=True, segments=12, radius1=0.019, radius2=0.006, depth=0.028)
    bmesh.ops.translate(bmi, vec=(0, 0, 0.014), verts=bmi.verts)
    bmi.to_mesh(me)
    bmi.free()
    ob = link(bpy.data.objects.new(f"EarIn.{side}", me), line=False)
    ob.location = base + Vector((0.009, 0, 0.002))
    ob.rotation_euler = up.to_track_quat("Z", "X").to_euler()
    ob.scale = (0.2, 1.0, 1.0)
    ob.data.materials.append(M_EAR_IN)
    face.append(ob)
for ob in face:
    child_of_bone(ob, "head")

# ── fluffy coat: tufts grown on the deformed body with geometry nodes ──
fur_w = kmesh.attributes.new("fur_w", "FLOAT", "POINT")
len_w = kmesh.attributes.new("furlen_w", "FLOAT", "POINT")
rest = kmesh.attributes.new("restco", "FLOAT_VECTOR", "POINT")
comb_a = kmesh.attributes.new("comb", "FLOAT_VECTOR", "POINT")
TAIL_V = [Vector(t) for t in TAIL]
for v in kmesh.vertices:
    p = v.co
    w = 1.0
    for e in EYES:
        w = min(w, max(0.0, ((p - e).length - 0.027) / 0.01))
    w = min(w, max(0.0, ((p - nose_at).length - 0.012) / 0.01))
    # A thick, healthy coat: fluff everywhere, extra on the cheeks, chest mane, belly,
    # hind-leg "pantaloons" and plume tail; short on the face and paws.
    ln, dens = 0.6, 0.38
    if v.index in ear_set:
        ln, dens = 0.3, 0.0
    elif p.x < -0.085:
        ln, dens = 0.5, 0.3  # a soft, slim cat tail (a big plume reads as a fox)
    elif 0.12 < p.x and 0.13 < p.z < 0.19 and abs(p.y) > 0.03:
        ln, dens = 0.7, 0.45  # a little cheek fluff
    elif p.x > 0.15:
        ln, dens = 0.4, 0.0  # muzzle stays clean so the folds read
    elif 0.04 < p.x < 0.1 and 0.05 < p.z < 0.135 and abs(p.y) < 0.035:
        ln, dens = 0.8, 0.55  # chest fluff
    elif p.x < -0.015 and 0.035 < p.z < 0.1 and abs(p.y) > 0.02:
        ln, dens = 0.9, 0.9  # pantaloons
    elif abs(p.y) < 0.03 and p.z < 0.065:
        ln, dens = 0.8, 0.7  # fluffy belly
    elif p.x > 0.06 and p.z > 0.215 and p.x < 0.12:
        ln, dens = 0.6, 0.45  # crown
    elif p.x > 0.1:
        ln, dens = 0.4, 0.15  # face
    elif p.z < 0.03:
        ln, dens = 0.3, 0.0
    elif p.z < 0.06:
        ln, dens = 0.45, 0.25  # lower legs
    w *= dens
    fur_w.data[v.index].value = w
    len_w.data[v.index].value = ln
    rest.data[v.index].vector = p
    # Comb direction: along the tail toward its tip, out on the cheeks, down on the chest, back elsewhere.
    if p.x < -0.085:
        best = min(range(len(TAIL_V) - 1), key=lambda i: (p - TAIL_V[i].lerp(TAIL_V[i + 1], 0.5)).length)
        c = (TAIL_V[best + 1] - TAIL_V[best]).normalized()
    elif 0.12 < p.x and 0.13 < p.z < 0.19 and abs(p.y) > 0.03:
        c = Vector((-0.4, 1.0 if p.y > 0 else -1.0, -0.35)).normalized()
    elif 0.045 < p.x < 0.1 and p.z < 0.13:
        c = Vector((0.25, 0, -1)).normalized()
    else:
        c = Vector((-0.9, 0, -0.35)).normalized()
    comb_a.data[v.index].vector = c

# Tuft template: a curved, pointed clump (base at origin, along +Z).
tme = bpy.data.meshes.new("TuftShape")
bm = bmesh.new()
rings = []
for i, (z, r, bend) in enumerate([(0, 1.0, 0), (0.4, 0.95, 0.05), (0.72, 0.62, 0.13), (0.92, 0.28, 0.21), (1.0, 0.0, 0.25)]):
    if r == 0:
        rings.append([bm.verts.new((bend, 0, z))])
        continue
    rings.append([bm.verts.new((bend + math.cos(a) * r * 0.5, math.sin(a) * r * 0.32, z)) for a in [k / 10 * math.tau for k in range(10)]])
for a, b in zip(rings, rings[1:]):
    if len(b) == 1:
        for k in range(10):
            bm.faces.new((a[k], a[(k + 1) % 10], b[0]))
    else:
        for k in range(10):
            bm.faces.new((a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k]))
bm.to_mesh(tme)
bm.free()
for p in tme.polygons:
    p.use_smooth = True
tuft_tpl = bpy.data.objects.new("TuftTemplate", tme)
noline.objects.link(tuft_tpl)
tuft_tpl.hide_render = True
tuft_tpl.hide_viewport = True


def build_tufts():
    ng = bpy.data.node_groups.new("KittenTufts", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links.new
    gin = N.new("NodeGroupInput")
    out = N.new("NodeGroupOutput")
    fw = N.new("GeometryNodeInputNamedAttribute")
    fw.data_type = "FLOAT"
    fw.inputs["Name"].default_value = "fur_w"
    dens = N.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = 4200
    Lk(fw.outputs["Attribute"], dens.inputs[0])
    store = N.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT_VECTOR"
    store.domain = "POINT"
    store.inputs["Name"].default_value = "shade_n"
    nin = N.new("GeometryNodeInputNormal")
    Lk(gin.outputs[0], store.inputs["Geometry"])
    Lk(nin.outputs["Normal"], store.inputs["Value"])
    body = store.outputs["Geometry"]
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    Lk(body, dist.inputs["Mesh"])
    Lk(dens.outputs[0], dist.inputs["Density"])
    dist.inputs["Seed"].default_value = 4

    def vm(op, a=None, b=None, sc=None):
        n = N.new("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                Lk(v, n.inputs[i])
        if sc is not None:
            if isinstance(sc, (int, float)):
                n.inputs["Scale"].default_value = sc
            else:
                Lk(sc, n.inputs["Scale"])
        return n

    nrm = dist.outputs["Normal"]
    comb_n = N.new("GeometryNodeInputNamedAttribute")
    comb_n.data_type = "FLOAT_VECTOR"
    comb_n.inputs["Name"].default_value = "comb"
    comb = comb_n.outputs["Attribute"]
    dot = vm("DOT_PRODUCT", comb, nrm)
    proj = vm("SCALE", nrm, sc=dot.outputs["Value"])
    tang = vm("SUBTRACT", comb, proj.outputs["Vector"])
    tnrm = vm("NORMALIZE", tang.outputs["Vector"])
    lift = vm("SCALE", nrm, sc=0.32)
    dirv = vm("ADD", lift.outputs["Vector"], tnrm.outputs["Vector"])
    jit = N.new("FunctionNodeRandomValue")
    jit.data_type = "FLOAT_VECTOR"
    jit.inputs["Min"].default_value = (-0.35, -0.35, -0.35)
    jit.inputs["Max"].default_value = (0.35, 0.35, 0.35)
    jit.inputs["Seed"].default_value = 9
    dirj = vm("ADD", dirv.outputs["Vector"], jit.outputs["Value"])
    align = N.new("FunctionNodeAlignRotationToVector")
    align.axis = "Z"
    Lk(dirj.outputs["Vector"], align.inputs["Vector"])
    spin = N.new("FunctionNodeRandomValue")
    spin.data_type = "FLOAT"
    spin.inputs["Min"].default_value = -3.1
    spin.inputs["Max"].default_value = 3.1
    spin.inputs["Seed"].default_value = 2
    rot2 = N.new("FunctionNodeAxisAngleToRotation")
    rot2.inputs["Axis"].default_value = (0, 0, 1)
    Lk(spin.outputs["Value"], rot2.inputs["Angle"])
    comb_rot = N.new("FunctionNodeRotateRotation")
    Lk(align.outputs["Rotation"], comb_rot.inputs["Rotation"])
    Lk(rot2.outputs["Rotation"], comb_rot.inputs["Rotate By"])
    # Scale: width ~1.3 cm, length from furlen.
    fl = N.new("GeometryNodeInputNamedAttribute")
    fl.data_type = "FLOAT"
    fl.inputs["Name"].default_value = "furlen_w"
    rl = N.new("FunctionNodeRandomValue")
    rl.data_type = "FLOAT"
    rl.inputs["Min"].default_value = 0.7
    rl.inputs["Max"].default_value = 1.15
    rl.inputs["Seed"].default_value = 5
    lmul = N.new("ShaderNodeMath")
    lmul.operation = "MULTIPLY"
    Lk(fl.outputs["Attribute"], lmul.inputs[0])
    Lk(rl.outputs["Value"], lmul.inputs[1])
    length = N.new("ShaderNodeMath")
    length.operation = "MULTIPLY"
    length.inputs[1].default_value = 0.032
    Lk(lmul.outputs[0], length.inputs[0])
    sxyz = N.new("ShaderNodeCombineXYZ")
    sxyz.inputs["X"].default_value = 0.027
    sxyz.inputs["Y"].default_value = 0.027
    Lk(length.outputs[0], sxyz.inputs["Z"])
    tinfo = N.new("GeometryNodeObjectInfo")
    tinfo.inputs["Object"].default_value = tuft_tpl
    # Tufts sit on silhouettes, where the surface turns away from the light. Lean their
    # shading normal toward the light so they read as lit fluff, not dark flaps.
    lean = vm("SCALE", tuple(light_from), None, sc=0.9)
    nl = vm("ADD", nrm, lean.outputs["Vector"])
    nln = vm("NORMALIZE", nl.outputs["Vector"])
    tstore = N.new("GeometryNodeStoreNamedAttribute")
    tstore.data_type = "FLOAT_VECTOR"
    tstore.domain = "POINT"
    tstore.inputs["Name"].default_value = "shade_n"
    Lk(dist.outputs["Points"], tstore.inputs["Geometry"])
    Lk(nln.outputs["Vector"], tstore.inputs["Value"])
    inst = N.new("GeometryNodeInstanceOnPoints")
    Lk(tstore.outputs["Geometry"], inst.inputs["Points"])
    Lk(tinfo.outputs["Geometry"], inst.inputs["Instance"])
    Lk(comb_rot.outputs["Rotation"], inst.inputs["Rotation"])
    Lk(sxyz.outputs["Vector"], inst.inputs["Scale"])
    real = N.new("GeometryNodeRealizeInstances")
    Lk(inst.outputs["Instances"], real.inputs["Geometry"])
    join = N.new("GeometryNodeJoinGeometry")
    Lk(body, join.inputs[0])
    Lk(real.outputs["Geometry"], join.inputs[0])
    setm = N.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = M_KIT
    Lk(join.outputs["Geometry"], setm.inputs["Geometry"])
    Lk(setm.outputs["Geometry"], out.inputs[0])
    return ng


tm = kitten.modifiers.new("Tufts", "NODES")
tm.node_group = build_tufts()

# Ink outline: an inverted hull around the tuft-free body. Where fluff sticks out it covers
# the line, so the silhouette reads as a soft, broken, furry edge.
m_clear, ntc, outc = new_mat("Clear")
ntc.links.new(ntc.nodes.new("ShaderNodeBsdfTransparent").outputs[0], outc.inputs["Surface"])
if hasattr(m_clear, "surface_render_method"):
    m_clear.surface_render_method = "BLENDED"
m_hull = flat("HullInk", INK)
m_hull.use_backface_culling = True
hull = link(bpy.data.objects.new("KittenOutline", kmesh.copy()), line=False)
hull.data.materials.clear()
hull.data.materials.append(m_clear)
hull.data.materials.append(m_hull)
hull.parent = rig
hm = hull.modifiers.new("Rig", "ARMATURE")
hm.object = rig
for vg in kitten.vertex_groups:
    hull.vertex_groups.new(name=vg.name)
for v in kmesh.vertices:
    for g in v.groups:
        hull.vertex_groups[kitten.vertex_groups[g.group].name].add([v.index], g.weight, "REPLACE")
sol = hull.modifiers.new("Hull", "SOLIDIFY")
sol.thickness = 0.0026
sol.offset = 1.0
sol.use_flip_normals = True
sol.use_rim = False
sol.material_offset = 1
hull.visible_shadow = False


# ───────────────────────── Animation: asleep, breathing, one big stretch ─────────────────────────
for pb in rig.pose.bones:
    pb.rotation_mode = "XYZ"
rig.rotation_euler = (0, 0, -0.62)  # turned so the sleeping face rests toward the camera
BREATH = 3.0  # seconds per breath (four per loop)
STRETCH = (6.0, 9.3)


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def stretch_amt(t):
    a, b = STRETCH
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    if u < 0.3:
        return smooth(u / 0.3)
    if u < 0.62:
        return 1.0
    return 1.0 - smooth((u - 0.62) / 0.38)


def yawn_amt(t):
    a, b = 6.95, 8.15
    return math.sin(math.pi * (t - a) / (b - a)) ** 1.5 if a < t < b else 0.0


# (x = bend, z = turn, y = tilt) per bone, for the curled sleep and the stretch.
SLEEP = {
    "hips": (0.06, 0.12, 0.0),
    "spine": (0.02, 0.12, 0.0),
    "chest": (0.06, 0.1, 0.0),
    "neck": (0.45, 0.25, 0.0),
    "head": (0.32, 0.35, 0.16),
    "f_upper": (-1.32, 0.0, 0.0),
    "f_lower": (0.22, 0.0, 0.0),
    "f_paw": (0.55, 0.0, 0.0),
    "h_thigh": (-1.1, 0.0, 0.0),
    "h_shin": (2.0, 0.0, 0.0),
    "h_foot": (-0.9, 0.0, 0.0),
}
STRETCHED = {  # a forward stretch: chest low, rear up, paws reaching, head lifted for the yawn
    "hips": (0.24, 0.05, 0.0),
    "spine": (0.06, 0.04, 0.0),
    "chest": (0.04, 0.03, 0.0),
    "neck": (-0.3, 0.12, 0.0),
    "head": (-0.38, 0.22, 0.08),
    "f_upper": (-1.5, 0.0, 0.0),
    "f_lower": (-0.05, 0.0, 0.0),
    "f_paw": (0.2, 0.0, 0.0),
    "h_thigh": (-1.0, 0.0, 0.0),
    "h_shin": (1.8, 0.0, 0.0),
    "h_foot": (-0.8, 0.0, 0.0),
}

dt = 1.0 / FPS
for f in range(1, FRAMES + 1):
    t = (f - 1) * dt
    s = stretch_amt(t)
    br = (0.5 - 0.5 * math.cos(2 * math.pi * t / BREATH)) * (1 - s)
    purr = math.sin(2 * math.pi * t * 7)  # a faint, quick tremble on top of the breath
    rig.location = (BED.x - 0.03, BED.y + 0.03, BED_TOP - 0.06 + 0.026 * s)
    rig.keyframe_insert("location", frame=f)
    rig.scale = (1.0, 1.0 + 0.012 * br, 1.0 + 0.03 * br + 0.0025 * purr * (1 - s))
    rig.keyframe_insert("scale", frame=f)

    def rot(name, v):
        pb = rig.pose.bones[name]
        pb.rotation_euler = (v[0], v[2], v[1])
        pb.keyframe_insert("rotation_euler", frame=f)

    def blend(key):
        a, b = SLEEP[key], STRETCHED[key]
        return tuple(x + (y - x) * s for x, y in zip(a, b))

    for key in ("hips", "spine", "chest", "neck", "head"):
        v = list(blend(key))
        if key == "chest":
            v[0] += 0.04 * br
        rot(key, v)
    for side in ("L", "R"):
        off = 0.0 if side == "L" else 0.05  # paws not perfectly mirrored
        for key in ("f_upper", "f_lower", "f_paw", "h_thigh", "h_shin", "h_foot"):
            v = list(blend(key))
            v[0] += off * (1 if key.startswith("f") else 0)
            rot(f"{key}.{side}", v)
    for i in range(len(TAIL) - 1):
        # Wrapped around toward the camera; the tip flicks slowly while asleep, rises in the stretch.
        swish = 0.07 * math.sin(2 * math.pi * t / 6.0 - i * 0.6) * (1 - s)
        z = (0.7 if i == 0 else 0.48) * (1 - s) + 0.2 * s + swish * (i / 4)
        x = (-0.32 if i == 0 else -0.04) * (1 - s) + (0.3 if i == 0 else 0.06) * s
        rot(f"tail{i}", (x, z, 0.0))

# The yawn: a small mouth opens wide during the stretch, then closes.
for f in range(1, FRAMES + 1):
    t = (f - 1) * dt
    y = yawn_amt(t)
    yawn.scale = (0.35, 0.85 + 0.25 * y, 0.03 + 1.1 * y)
    yawn.keyframe_insert("scale", frame=f)

# Floating "z"s rising from the sleeping head (paused around the stretch).
scene.frame_set(1)
head_tail = rig.matrix_world @ rig.pose.bones["head"].tail
Z_START = head_tail + Vector((0.03, 0.03, 0.075))  # above and behind the head, clear of the face


def z_mesh(char, size):
    cu = bpy.data.curves.new("Z" + char, "FONT")
    cu.body = char
    cu.size = size
    cu.extrude = 0.0025
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    tmp = bpy.data.objects.new("Ztmp", cu)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    return me


ZPERIOD = 3.0
for k, (char, size) in enumerate((("z", 0.05), ("z", 0.062), ("Z", 0.072))):
    zo = link(bpy.data.objects.new(f"Zzz{k}", z_mesh(char, size)))
    zo.data.materials.append(M_ZZZ)
    for f in range(1, FRAMES + 1):
        t = (f - 1) * dt
        u = ((t / ZPERIOD) + k / 3.0) % 1.0
        quiet = 1.0 - smooth((t - (STRETCH[0] - 0.6)) / 0.5) * (1.0 - smooth((t - (STRETCH[1] + 0.2)) / 0.6))
        grow = smooth(u / 0.18) * (1.0 - smooth((u - 0.72) / 0.28)) * quiet
        sc = (0.55 + 0.7 * u) * grow + 1e-4
        zo.location = Z_START + Vector((0.08 * u + 0.012 * math.sin(u * 6.3), -0.01 * u, 0.17 * u))
        zo.rotation_euler = (math.radians(90), 0.25 - 0.35 * u, 0)
        zo.scale = (sc, sc, sc)
        zo.keyframe_insert("location", frame=f)
        zo.keyframe_insert("rotation_euler", frame=f)
        zo.keyframe_insert("scale", frame=f)

def constant_interp(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    curves = list(getattr(act, "fcurves", []) or [])
    if not curves and hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    curves += list(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


for ob in bpy.data.objects:
    constant_interp(ob)

scene.frame_set(1)
out = os.path.join(HERE, "kitten_cozy.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
log("saved", out)
