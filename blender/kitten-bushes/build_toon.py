"""
Cartoon kitten in the garden: a cel-shaded, ink-outlined, seamless 7-second loop (Eevee + Freestyle).

Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P build_toon.py
Writes kitten_toon.blend next to this file. Render with render_toon.sh.

Style: flat two-tone shading with lavender shadows, violet ink lines, a lilac-to-pink
evening sky, blue/teal plants. A fluffy ginger kitten (tufted coat built with geometry
nodes) dashes in through the bushes, stops to look at the camera, blinks, then bounds off.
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
FRAMES = 168
rnd = random.Random(5)


def log(*a):
    print("[toon]", *a, flush=True)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


INK = "#4d3c4f"  # warm plum-brown ink
SHADOW_TINT = "#d6c0d4"  # soft, warm lilac shadows: gentle contrast for a calm mood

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
        nn = N.new("ShaderNodeVectorMath")
        nn.operation = "NORMALIZE"
        Lk(na.outputs["Vector"], nn.inputs[0])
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
    em = N.new("ShaderNodeEmission")
    Lk(hmix.outputs["Result"], em.inputs["Color"])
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
    stripe = ramp(nt, [(0.0, (0, 0, 0, 1)), (0.68, (1, 1, 1, 1))], "CONSTANT")  # crisp cartoon stripes
    Lk(wave.outputs["Fac"], stripe.inputs["Fac"])
    on_back = mr(sep.outputs["Z"], 0.085, 0.12)  # stripes on the back and flanks, not the belly
    not_face = mr(sep.outputs["X"], 0.11, 0.14, 1.0, 0.0)
    stripes = op("MULTIPLY", op("MULTIPLY", stripe.outputs["Color"], on_back), not_face)
    absy = N.new("ShaderNodeMath")
    absy.operation = "ABSOLUTE"
    Lk(sep.outputs["Y"], absy.inputs[0])
    belly = op("MULTIPLY", mr(sep.outputs["Z"], 0.09, 0.075), mr(absy.outputs[0], 0.03, 0.02))
    chest = op("MULTIPLY", mr(sep.outputs["X"], 0.06, 0.085), mr(sep.outputs["Z"], 0.14, 0.12))
    muzzle = op("MULTIPLY", mr(sep.outputs["X"], 0.165, 0.18), mr(sep.outputs["Z"], 0.175, 0.165))
    paws = mr(sep.outputs["Z"], 0.024, 0.016)
    cream = op("MAXIMUM", op("MAXIMUM", belly, chest), op("MAXIMUM", muzzle, paws))
    c1 = N.new("ShaderNodeMix")
    c1.data_type = "RGBA"
    Lk(stripes, c1.inputs["Factor"])
    c1.inputs["A"].default_value = srgb("#f2a462")
    c1.inputs["B"].default_value = srgb("#dc8a50")
    c2 = N.new("ShaderNodeMix")
    c2.data_type = "RGBA"
    Lk(cream, c2.inputs["Factor"])
    Lk(c1.outputs["Result"], c2.inputs["A"])
    c2.inputs["B"].default_value = srgb("#fff0dc")
    return toon("KittenToon", None, color_socket=c2.outputs["Result"], nt_mat=(m, nt, out), threshold=0.36, normal_attr="shade_n")


M_KIT = kitten_material()
M_LID = toon("Lid", "#f2a462", threshold=0.36)
M_INK = flat("Ink", INK)
M_EAR_IN = toon("EarIn", "#f6b3bd")
M_NOSE = toon("Nose", "#ef9aa6")
M_EYE_W = toon("EyeWhite", "#fffaf2", shade="#efe3ec", hi=0.0)
M_PUPIL = flat("Pupil", "#3a2c3e")
M_SHINE = flat("Shine", "#ffffff")
# Golden-hour meadow in Sonora's colours: cream, peach, lavender, sage.
M_GROUND = toon("Lawn", "#bcd7a3", shade="#a2c0a3", threshold=0.3)
M_PATH = toon("Path", "#f3e5cb", shade="#dccbbb", threshold=0.3)
M_BUSH_A = toon("BushSage", "#8fbf98", shade="#6f9b93", hi=0.16)
M_BUSH_B = toon("BushLavender", "#c6b7ea", shade="#a395cc", hi=0.18)
M_LEAF_A = toon("LeafSage", "#9fcfa4", shade="#77a596", hi=0.18)
M_LEAF_B = toon("LeafMint", "#b5d9a8", shade="#8cb39c", hi=0.18)
M_STEM = toon("Stem", "#78a98f", shade="#5f8a80")
M_GRASS = toon("Grass", "#a9cc91", shade="#86ab94", threshold=0.3)
M_PETAL_P = toon("PetalPeach", "#f6b896", shade="#dca091")
M_PETAL_Y = toon("PetalLavender", "#c8b8f0", shade="#a99bd2")
M_PETAL_C = toon("PetalCream", "#fff4dc", shade="#e9dccb")
M_TREE = toon("Tree", "#93bb98", shade="#79a093", threshold=0.34)
M_HILL_1 = flat("Hill1", "#e2d6ea", "#ebe1ec")  # far: lavender haze
M_HILL_2 = flat("Hill2", "#ccd5de", "#dbe0e4")  # blue-sage mist
M_HILL_3 = flat("Hill3", "#b5ceb7", "#c8dac6")  # sage
M_HILL_4 = flat("Hill4", "#a3c69e", "#b2d0a8")  # near meadow hill
M_TREE_FAR = flat("TreeFar", "#bccdbf")
M_SKY = flat("Sky", "#d9cdea", "#fff1dd", mid="#f8d8c3")
M_CLOUD = flat("Cloud", "#fff1e6", "#f6d9cf")
M_SUN = flat("Sun", "#fff7e6")
M_SUN_GLOW = glow("SunGlow", "#ffe9c7", strength=1.0, falloff=2.4)
M_MOTE = flat("Mote", "#fff6e2")

# ───────────────────────── Light, world, camera ─────────────────────────
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = srgb("#f1e3d6")
bgn.inputs["Strength"].default_value = 0.55

sun_d = bpy.data.lights.new("Sun", "SUN")
sun_d.energy = 3.2
sun_d.angle = math.radians(2)
sun_d.color = (1.0, 0.94, 0.84)  # warm late-afternoon light
sun = link(bpy.data.objects.new("Sun", sun_d), line=False)
light_from = Vector((0.6, -0.62, 0.62)).normalized()  # from the upper right, in front of the running kitten
sun.rotation_euler = (-light_from).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("Camera")
cam_d.lens = 50
cam = link(bpy.data.objects.new("Camera", cam_d), line=False)
cam.location = (0.0, -1.85, 0.17)
cam.rotation_euler = (Vector((0.0, 0.0, 0.25)) - cam.location).to_track_quat("-Z", "Y").to_euler()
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


def leaf_mesh(name, length=1.0, width=0.36):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    n = 8
    mid, left, right = [], [], []
    for i in range(n + 1):
        t = i / n
        w = width * math.sin(math.pi * t) ** 0.8 * (1 - 0.3 * t)
        z = 0.12 * math.sin(math.pi * t * 0.9)  # gentle arch
        mid.append(bm.verts.new((t * length, 0, z + 0.03 * math.sin(math.pi * t))))
        left.append(bm.verts.new((t * length, w, z)))
        right.append(bm.verts.new((t * length, -w, z)))
    for i in range(n):
        for side in (left, right):
            try:
                quad = (mid[i], mid[i + 1], side[i + 1], side[i]) if side is left else (side[i], side[i + 1], mid[i + 1], mid[i])
                bm.faces.new(quad)
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def loop_rot(ob, axis, amp, phase=0.0, cycles=1, base=None):
    """Keyframe a seamless sway: whole cycles per loop, linear interpolation."""
    base = tuple(ob.rotation_euler) if base is None else base
    for f in range(1, FRAMES + 2, 2):
        a = 2 * math.pi * cycles * (f - 1) / FRAMES + phase
        r = list(base)
        r[axis] = base[axis] + amp * math.sin(a)
        ob.rotation_euler = r
        ob.keyframe_insert("rotation_euler", index=axis, frame=f)


def plane(name, mat, loc, scale, line=False, rot=(math.radians(90), 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    ob.data.materials.append(mat)
    return ob


def disc(name, mat, loc, r, line=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=r)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.location = loc
    ob.rotation_euler = (math.radians(90), 0, 0)
    ob.data.materials.append(mat)
    return ob


# ───────────────────────── Sky, sun, clouds ─────────────────────────
plane("Sky", M_SKY, (0, 16, 2.6), (44, 14, 1))
# A big, low sun with a soft halo, sitting just above the far hills.
SUN_POS = Vector((1.3, 15.0, 1.15))
disc("SunDisc", M_SUN, SUN_POS, 0.72)
halo = disc("SunHalo", M_SUN_GLOW, SUN_POS + Vector((0, 0.3, 0)), 1.0)
halo.scale = (3.4, 3.4, 3.4)

# Long, soft cloud wisps that drift a little and come back each loop.
for i, (x, z, s, d) in enumerate([(-3.2, 3.4, 1.4, 0.0), (2.6, 4.1, 1.8, 1.4), (5.8, 2.6, 1.0, 2.8), (-6.5, 2.4, 1.2, 4.1), (0.2, 2.2, 0.8, 5.0)]):
    els = []
    for k in range(9):
        bx = (k - 4) * 0.34 * s + rnd.uniform(-0.06, 0.06)
        br = (0.3 - abs(k - 4) * 0.045) * s * rnd.uniform(0.85, 1.1)
        els.append(ball((bx, 0, br * 0.4), br))
    els.append(ell((0, 0, 0.06 * s), (1.6 * s, 0.2, 0.12 * s)))
    me = mesh_from_meta(f"Cloud{i}", els, resolution=0.04)
    ob = link(bpy.data.objects.new(f"Cloud{i}", me), line=False)
    ob.location = (x, 13.5, z)
    ob.scale = (1, 0.05, 0.62)
    ob.data.materials.append(M_CLOUD)
    for f in range(1, FRAMES + 2, 4):
        a = 2 * math.pi * (f - 1) / FRAMES + d
        ob.location.x = x + 0.3 * math.sin(a)
        ob.keyframe_insert("location", index=0, frame=f)

# ───────────────────────── Layered hills (fading into the haze) ─────────────────────────


def hill(name, y, base_z, amp, freq, phase, mat, line=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    pts = []
    for i in range(161):
        x = -16 + i * 0.2
        z = base_z + amp * (0.6 * math.sin(x * freq + phase) + 0.4 * math.sin(x * freq * 2.3 + phase * 1.7))
        pts.append(bm.verts.new((x, 0, max(0.01, z))))
    bot = [bm.verts.new((p.co.x, 0, -0.01)) for p in pts]
    for i in range(len(pts) - 1):
        bm.faces.new((bot[i], bot[i + 1], pts[i + 1], pts[i]))
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me), line=line)
    ob.location = (0, y, 0)
    ob.data.materials.append(mat)
    return ob, (lambda x: base_z + amp * (0.6 * math.sin(x * freq + phase) + 0.4 * math.sin(x * freq * 2.3 + phase * 1.7)))


hill("Hill1", 13.0, 1.0, 0.35, 0.32, 0.4, M_HILL_1)
_, h2 = hill("Hill2", 10.0, 0.62, 0.25, 0.45, 2.1, M_HILL_2)
_, h3 = hill("Hill3", 7.0, 0.38, 0.18, 0.62, 4.0, M_HILL_3)
_, h4 = hill("Hill4", 4.2, 0.17, 0.09, 0.95, 1.2, M_HILL_4, line=True)


def round_tree(name, loc, h, r, mat, line):
    trunk_me = bpy.data.meshes.new(name + "Trunk")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r * 0.12, radius2=r * 0.08, depth=h * 0.5)
    bmesh.ops.translate(bm, vec=(0, 0, h * 0.25), verts=bm.verts)
    bm.to_mesh(trunk_me)
    bm.free()
    trunk = link(bpy.data.objects.new(name + "Trunk", trunk_me), line=line)
    trunk.location = loc
    trunk.data.materials.append(M_STEM if line else M_TREE_FAR)
    crown = mesh_from_meta(name, [ell((0, 0, h * 0.62), (r, r * 0.9, r * 1.15)), ball((r * 0.35, 0, h * 0.75), r * 0.7), ball((-r * 0.3, 0, h * 0.7), r * 0.72)], resolution=r * 0.12)
    ob = link(bpy.data.objects.new(name, crown), line=line)
    ob.location = loc
    ob.data.materials.append(mat)
    return ob


# Soft trees along the misty ridges; a few nearer ones with ink.
for i in range(14):
    x = -9 + i * 1.35 + rnd.uniform(-0.3, 0.3)
    round_tree(f"FarTree{i}", (x, 7.0, h3(x) - 0.02), rnd.uniform(0.32, 0.48), rnd.uniform(0.13, 0.19), M_TREE_FAR, False)
for i, x in enumerate([-3.1, -2.4, 2.0, 2.9, 3.6]):
    round_tree(f"NearTree{i}", (x, 4.2, h4(x) - 0.01), rnd.uniform(0.38, 0.5), rnd.uniform(0.15, 0.2), M_TREE, True)

# ───────────────────────── Meadow and path ─────────────────────────
lawn = plane("Lawn", M_GROUND, (0, 4, 0), (30, 14, 1), rot=(0, 0, 0))

pme = bpy.data.meshes.new("Path")
bm = bmesh.new()
verts_l, verts_r = [], []
for i in range(41):
    x = -4 + i * 0.2
    w = 0.21 + 0.03 * math.sin(x * 2.1)
    verts_l.append(bm.verts.new((x, -w + 0.02 * math.sin(x * 3.3), 0.002)))
    verts_r.append(bm.verts.new((x, w + 0.02 * math.sin(x * 2.7), 0.002)))
for i in range(40):
    bm.faces.new((verts_l[i], verts_l[i + 1], verts_r[i + 1], verts_r[i]))
bm.to_mesh(pme)
bm.free()
path = link(bpy.data.objects.new("Path", pme), line=False)
path.data.materials.append(M_PATH)

# ───────────────────────── Plants ─────────────────────────
LEAF_ME = leaf_mesh("LeafShape")


def bush(name, loc, r, mat, leaf_mat, n_leaves=9, seed=0, blossoms=0):
    rr = random.Random(seed)
    els = [ell((0, 0, r * 0.55), (r * 1.15, r * 0.9, r * 0.6))]
    for k in range(5):
        a = k / 5 * math.tau + rr.uniform(-0.4, 0.4)
        els.append(ball((math.cos(a) * r * 0.62, math.sin(a) * r * 0.45, r * rr.uniform(0.55, 0.85)), r * rr.uniform(0.45, 0.6)))
    els.append(ball((rr.uniform(-0.15, 0.15) * r, 0, r * 1.05), r * 0.55))
    me = mesh_from_meta(name, els, resolution=r * 0.08)
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.data.materials.append(mat)
    for k in range(n_leaves):
        a = k / n_leaves * math.tau + rr.uniform(-0.3, 0.3)
        el = rr.uniform(0.25, 0.95)
        d = Vector((math.cos(a) * math.cos(el * 0.9), math.sin(a) * math.cos(el * 0.9) * 0.8, math.sin(el * 1.2) + 0.2)).normalized()
        lf = link(bpy.data.objects.new(f"{name}Leaf{k}", LEAF_ME))
        lf.material_slots[0].link = "OBJECT"
        lf.material_slots[0].material = leaf_mat
        lf.parent = ob
        lf.location = Vector((d.x * r * 0.85, d.y * r * 0.7, r * 0.55 + d.z * r * 0.55))
        lf.rotation_euler = d.to_track_quat("X", "Z").to_euler()
        sc = r * rr.uniform(0.45, 0.7)
        lf.scale = (sc, sc, sc)
        loop_rot(lf, 0, 0.12, phase=rr.uniform(0, math.tau), cycles=2)
    # Little blossoms dotted over flowering bushes.
    for k in range(blossoms):
        a = rr.uniform(0, math.tau)
        el = rr.uniform(0.15, 1.2)
        d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el) * 0.8, math.sin(el))).normalized()
        fl = link(bpy.data.objects.new(f"{name}Bloom{k}", FLOWER_ME))
        fl.material_slots[0].link = "OBJECT"
        fl.material_slots[0].material = rr.choice((M_PETAL_C, M_PETAL_P))
        fl.parent = ob
        fl.location = Vector((d.x * r * 1.0, d.y * r * 0.82, r * 0.5 + d.z * r * 0.62))
        fl.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        fl.scale = [r * 4.5] * 3
    loop_rot(ob, 1, 0.02, phase=rr.uniform(0, math.tau), cycles=1)
    return ob


FLOWER_ME = bpy.data.meshes.new("Flower")
bm = bmesh.new()
for k in range(5):
    a = k / 5 * math.tau
    bmesh.ops.create_circle(bm, cap_ends=True, segments=10, radius=0.009, matrix=Matrix.Translation((math.cos(a) * 0.011, math.sin(a) * 0.011, 0)))
bm.to_mesh(FLOWER_ME)
bm.free()
FLOWER_ME.materials.append(M_PETAL_P)
LEAF_ME.materials.append(M_LEAF_A)

BUSHES = [
    ((-0.95, -0.95, 0.0), 0.2, M_BUSH_A, M_LEAF_A, 0),  # foreground left: the kitten bursts out from behind it
    ((0.85, -0.42, 0.0), 0.15, M_BUSH_B, M_LEAF_B, 10),
    ((-1.1, 0.6, 0.0), 0.24, M_BUSH_A, M_LEAF_B, 0),
    ((-0.25, 0.85, 0.0), 0.2, M_BUSH_B, M_LEAF_A, 14),
    ((0.55, 0.7, 0.0), 0.26, M_BUSH_A, M_LEAF_A, 0),
    ((1.45, 1.0, 0.0), 0.3, M_BUSH_A, M_LEAF_B, 0),
    ((-1.9, 1.3, 0.0), 0.32, M_BUSH_B, M_LEAF_A, 20),
    ((2.4, 1.8, 0.0), 0.38, M_BUSH_A, M_LEAF_A, 0),
]
for i, (loc, r, m, lm, bl) in enumerate(BUSHES):
    bush(f"Bush{i}", loc, r, m, lm, n_leaves=7 + int(r * 20), seed=i * 7 + 1, blossoms=bl)

# A tall leafy plant at the left edge.
plant = link(bpy.data.objects.new("Plant", None), line=False)
plant.location = (-1.32, -0.55, 0)
for k in range(6):
    a = -0.9 + k * 0.38 + rnd.uniform(-0.1, 0.1)
    h = rnd.uniform(0.22, 0.4)
    stem_me = bpy.data.meshes.new(f"Stem{k}")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=0.006, radius2=0.004, depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    bm.to_mesh(stem_me)
    bm.free()
    st = link(bpy.data.objects.new(f"Stem{k}", stem_me))
    st.data.materials.append(M_STEM)
    st.parent = plant
    st.rotation_euler = (0, a * 0.35, rnd.uniform(-0.5, 0.5))
    lf = link(bpy.data.objects.new(f"PlantLeaf{k}", LEAF_ME))
    lf.material_slots[0].link = "OBJECT"
    lf.material_slots[0].material = M_LEAF_A
    lf.parent = st
    lf.location = (0, 0, h)
    lf.rotation_euler = (rnd.uniform(-0.3, 0.3), -math.radians(55) + a * 0.3, rnd.uniform(-0.6, 0.6))
    lf.scale = (0.2, 0.2, 0.2)
    loop_rot(st, 1, 0.05, phase=k * 0.9, cycles=1)
    loop_rot(lf, 0, 0.1, phase=k * 1.3, cycles=2)

# Grass tufts and wildflowers along the path.
tuft_me = bpy.data.meshes.new("Tuft")
bm = bmesh.new()
for k in range(3):
    a = (k - 1) * 0.35
    base_l = bm.verts.new((-0.006 + k * 0.006, 0, 0))
    base_r = bm.verts.new((0.004 + k * 0.006, 0, 0))
    tip = bm.verts.new((k * 0.006 + math.sin(a) * 0.05, 0, 0.055 - abs(k - 1) * 0.012))
    bm.faces.new((base_l, base_r, tip))
bm.to_mesh(tuft_me)
bm.free()
tuft_me.materials.append(M_GRASS)
for i in range(46):
    side = rnd.choice((-1, 1))
    x = rnd.uniform(-2.2, 2.2)
    y = side * rnd.uniform(0.25, 0.7) + rnd.uniform(-0.05, 0.05)
    t = link(bpy.data.objects.new(f"Tuft{i}", tuft_me))
    t.location = (x, y, 0)
    t.rotation_euler = (0, 0, rnd.uniform(-0.4, 0.4))
    sc = rnd.uniform(0.8, 1.5)
    t.scale = (sc, sc, sc)
    loop_rot(t, 1, 0.12, phase=x * 1.7, cycles=2)
for i in range(14):
    t = link(bpy.data.objects.new(f"FrontTuft{i}", tuft_me))
    t.location = (rnd.uniform(-1.1, 1.1), rnd.uniform(-1.25, -0.95), 0)
    t.rotation_euler = (0, 0, rnd.uniform(-0.4, 0.4))
    sc = rnd.uniform(1.3, 1.9)
    t.scale = (sc, sc, sc)
    loop_rot(t, 1, 0.1, phase=i * 0.7, cycles=2)

stem_line = bpy.data.meshes.new("FlowerStem")
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=0.0022, radius2=0.0016, depth=1.0)
bmesh.ops.translate(bm, vec=(0, 0, 0.5), verts=bm.verts)
bm.to_mesh(stem_line)
bm.free()
stem_line.materials.append(M_STEM)
for i in range(30):
    m = (M_PETAL_P, M_PETAL_Y, M_PETAL_C)[i % 3]
    side = rnd.choice((-1, 1))
    x, y = rnd.uniform(-2.0, 2.0), side * rnd.uniform(0.27, 0.85)
    h = rnd.uniform(0.04, 0.09)
    st = link(bpy.data.objects.new(f"FlowerStem{i}", stem_line))
    st.location = (x, y, 0)
    st.scale = (1, 1, h)
    st.rotation_euler = (rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0)
    fl = link(bpy.data.objects.new(f"Flower{i}", FLOWER_ME))
    fl.material_slots[0].link = "OBJECT"
    fl.material_slots[0].material = m
    fl.location = (x, y, h)
    fl.rotation_euler = (math.radians(rnd.uniform(40, 70)), 0, rnd.uniform(-0.6, 0.6))
    fl.scale = [rnd.uniform(0.9, 1.4)] * 3
    loop_rot(fl, 1, 0.08, phase=x * 1.3, cycles=2)

# Floating pollen: slow, looping drifts in the warm light.
mote_me = bpy.data.meshes.new("Mote")
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.0035)
bm.to_mesh(mote_me)
bm.free()
mote_me.materials.append(M_MOTE)
for i in range(30):
    ob = link(bpy.data.objects.new(f"Mote{i}", mote_me), line=False)
    cx, cy, cz = rnd.uniform(-1.4, 1.4), rnd.uniform(-0.6, 1.4), rnd.uniform(0.08, 0.6)
    ax, az = rnd.uniform(0.05, 0.16), rnd.uniform(0.03, 0.08)
    ph = rnd.uniform(0, math.tau)
    sc = rnd.uniform(0.7, 1.6)
    ob.scale = (sc, sc, sc)
    for f in range(1, FRAMES + 2, 3):
        a = 2 * math.pi * (f - 1) / FRAMES
        ob.location = (cx + ax * math.sin(a + ph), cy + 0.03 * math.sin(2 * a + ph), cz + az * math.sin(2 * a + ph * 1.3))
        ob.keyframe_insert("location", frame=f)

# ───────────────────────── Kitten ─────────────────────────
# Chibi proportions: big round head, short body and legs, fluffy tail. Faces +X.
TAIL = [(-0.088, 0, 0.12), (-0.122, 0, 0.134), (-0.15, 0, 0.158), (-0.166, 0, 0.192), (-0.168, 0, 0.23), (-0.156, 0, 0.262)]
# Healthy and round, like Guangdang today: short chubby body, small head, plump whisker pads.
els = [
    ell((0.05, 0, 0.11), (0.05, 0.05, 0.05)),
    ell((0.0, 0, 0.1), (0.056, 0.058, 0.053)),
    ell((-0.05, 0, 0.107), (0.05, 0.055, 0.054)),
    ell((0.088, 0, 0.138), (0.032, 0.034, 0.033)),
    ell((0.125, 0, 0.178), (0.058, 0.062, 0.053)),
]
for side in (1, -1):
    els.append(ell((0.148, 0.038 * side, 0.157), (0.028, 0.024, 0.022)))  # cheeks
    els.append(ball((0.168, 0.0135 * side, 0.157), 0.0175))  # whisker pads (the deep nose-to-lip folds)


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
for (a, b), (ra, rb) in zip(zip(TAIL, TAIL[1:]), [(0.024, 0.027), (0.027, 0.03), (0.03, 0.032), (0.032, 0.033), (0.033, 0.03)]):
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
    base, d = on_head((-0.05, 0.55 * side, 0.83), 0.01)
    up = d.lerp(Vector((0.1, 0.3 * side, 1)).normalized(), 0.3).normalized()
    m = Matrix.Translation(base) @ up.to_track_quat("Z", "X").to_matrix().to_4x4() @ Matrix.Diagonal((0.38, 1.0, 1.0, 1.0)) @ Matrix.Translation((0, 0, 0.03))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.032, radius2=0.004, depth=0.06, matrix=m)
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


# ── face: big cartoon eyes, pink nose, inner ears ──
face, EYES, eye_objs = [], [], []
for side in (1, -1):
    at, d = on_head((0.74, 0.5 * side, 0.12), 0.006)
    q = d.to_track_quat("X", "Z")
    white = sphere(f"EyeWhite.{side}", at, 0.024, M_EYE_W)
    white.rotation_euler = q.to_euler()
    white.scale = (0.42, 0.85, 1.05)
    pupil = sphere(f"Pupil.{side}", at + d * 0.0075 + Vector((0.004, 0, -0.0025)), 0.0172, M_PUPIL, line=False)
    pupil.rotation_euler = q.to_euler()
    pupil.scale = (0.35, 0.78, 1.0)
    shine = sphere(f"Shine.{side}", at + d * 0.0125 + Vector((0, 0.003 * side, 0.005)), 0.005, M_SHINE, line=False)
    # Droopy upper lid, lower at the outer corner: Guangdang's doleful look.
    lid_me = bpy.data.meshes.new("Lid")
    bml = bmesh.new()
    bmesh.ops.create_uvsphere(bml, u_segments=28, v_segments=18, radius=0.0255)
    bmesh.ops.delete(bml, geom=[v for v in bml.verts if v.co.z < 0.0085], context="VERTS")
    bml.to_mesh(lid_me)
    bml.free()
    for pl in lid_me.polygons:
        pl.use_smooth = True
    lid = link(bpy.data.objects.new(f"Lid.{side}", lid_me))
    lid.location = at
    lid.rotation_euler = (q @ Quaternion((1, 0, 0), -0.38 * side)).to_euler()
    lid.scale = (0.46, 0.9, 1.06)
    lid.data.materials.append(M_LID)
    face += [white, pupil, shine, lid]
    EYES.append(at)
    eye_objs.append((white, pupil, shine))
nose_at, _ = on_head((1.0, 0.0, -0.18), -0.002)
nose = sphere("Nose", nose_at, 0.0075, M_NOSE)
nose.scale = (0.7, 1.25, 0.75)
face.append(nose)


def surf(direction, out=0.0014):
    return on_head(direction, -out)[0]


def stroke(name, pts, width):
    """A drawn ink line on the face (brow, fold or mouth)."""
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
    cu.materials.append(M_INK)
    return link(bpy.data.objects.new(name, cu), line=False)


for side in (1, -1):
    s_ = side
    # Sad brows: inner ends lifted.
    face.append(stroke(f"Brow.{side}", [surf((0.84, 0.17 * s_, 0.5)), surf((0.74, 0.36 * s_, 0.47)), surf((0.6, 0.55 * s_, 0.37))], 0.0016))
    # Deep folds from the nose down around the whisker pads.
    face.append(stroke(f"Fold.{side}", [surf((0.99, 0.05 * s_, -0.27)), surf((0.95, 0.16 * s_, -0.36)), surf((0.87, 0.27 * s_, -0.42))], 0.0012))
    # Small mouth under the pads.
    face.append(stroke(f"Mouth.{side}", [surf((0.975, 0.0, -0.33)), surf((0.955, 0.07 * s_, -0.4)), surf((0.925, 0.13 * s_, -0.38))], 0.0011))
for base, up, side in ear_bases:
    me = bpy.data.meshes.new("EarIn")
    bmi = bmesh.new()
    bmesh.ops.create_cone(bmi, cap_ends=True, segments=12, radius1=0.02, radius2=0.002, depth=0.044)
    bmesh.ops.translate(bmi, vec=(0, 0, 0.022), verts=bmi.verts)
    bmi.to_mesh(me)
    bmi.free()
    ob = link(bpy.data.objects.new(f"EarIn.{side}", me), line=False)
    ob.location = base + Vector((0.0085, 0, 0.003))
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
        ln, dens = (1.0, 1.0) if p.z > 0.235 else (0.85, 0.75)  # plume tail
    elif 0.12 < p.x and 0.13 < p.z < 0.19 and abs(p.y) > 0.03:
        ln, dens = 1.15, 1.0  # cheek fluff
    elif p.x > 0.15:
        ln, dens = 0.4, 0.0  # muzzle stays clean so the folds read
    elif 0.04 < p.x < 0.1 and 0.05 < p.z < 0.135 and abs(p.y) < 0.035:
        ln, dens = 1.1, 1.0  # chest mane
    elif p.x < -0.015 and 0.035 < p.z < 0.1 and abs(p.y) > 0.02:
        ln, dens = 0.9, 0.9  # pantaloons
    elif abs(p.y) < 0.03 and p.z < 0.065:
        ln, dens = 0.8, 0.7  # fluffy belly
    elif p.x > 0.06 and p.z > 0.215 and p.x < 0.12:
        ln, dens = 0.6, 0.45  # crown
    elif p.x > 0.11:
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


# ───────────────────────── Animation ─────────────────────────
for pb in rig.pose.bones:
    pb.rotation_mode = "XYZ"
STRIDE = 0.4


def speed_at(t):
    if t < 1.0:
        return 1.25
    if t < 1.6:
        return 1.25 * (1 - (t - 1.0) / 0.6) ** 1.6
    if t < 4.3:
        return 0.0
    if t < 4.75:
        u = (t - 4.3) / 0.45
        return 1.5 * u * u * (3 - 2 * u)
    return 1.5


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


x, phase, dt = -1.75, 0.0, 1.0 / FPS
for f in range(1, FRAMES + 1):
    t = (f - 1) * dt
    v = speed_at(t)
    g = min(1.0, v / 0.9)
    if f > 1:
        x += v * dt
        phase = (phase + v * dt / STRIDE) % 1.0
    ext = math.cos(2 * math.pi * phase)
    look = smooth((t - 1.8) / 0.4) * (1 - smooth((t - 3.9) / 0.35))
    tilt = math.sin(max(0.0, min(1.0, (t - 2.9) / 0.6)) * math.pi)  # a curious head tilt
    rig.location = (x, 0.0, g * 0.04 * max(0.0, ext))
    rig.keyframe_insert("location", frame=f)

    def rot(name, xr=0.0, zr=0.0, yr=0.0):
        pb = rig.pose.bones[name]
        pb.rotation_euler = (xr, yr, zr)
        pb.keyframe_insert("rotation_euler", frame=f)

    k = (ext + 1) / 2
    rot("hips", g * (-0.28 + 0.36 * k))
    rot("spine", g * (0.04 - 0.06 * k))
    rot("chest", g * (0.24 - 0.32 * k), zr=look * 0.1)
    rot("neck", g * (0.06 - 0.12 * k) - look * 0.08, zr=look * 0.35)
    rot("head", g * 0.07 * ext + look * 0.1, zr=look * 0.55, yr=tilt * 0.22)
    for side, off in (("L", 0.0), ("R", 0.07)):
        pf = 2 * math.pi * (phase + off)
        ph = 2 * math.pi * (phase + off + 0.12)
        rot(f"f_upper.{side}", g * (-0.9 * math.cos(pf)))
        flex_f = g * max(0.0, math.sin(pf))
        rot(f"f_lower.{side}", 1.15 * flex_f)
        rot(f"f_paw.{side}", 0.6 * flex_f - g * 0.15)
        rot(f"h_thigh.{side}", g * (0.85 * math.cos(ph)))
        flex_h = g * max(0.0, math.sin(ph))
        rot(f"h_shin.{side}", -0.8 * flex_h)
        rot(f"h_foot.{side}", 0.7 * flex_h)
    stand = 1 - g
    for i in range(len(TAIL) - 1):
        run_wave = 0.16 * math.sin(2 * math.pi * phase - i * 0.7)
        idle = 0.14 * math.sin(t * 2.4 - i * 0.6)
        base = (0.3 if i == 0 else 0.04) * g + (0.7 if i == 0 else 0.12) * stand
        rot(f"tail{i}", base + g * run_wave + stand * 0.05 * math.sin(t * 1.8 - i), zr=stand * idle)

# Blinks while looking at the camera (squash the eye parts vertically for two frames).
BLINKS = [int(2.55 * FPS), int(3.45 * FPS)]
for white, pupil, shine in eye_objs:
    for ob in (white, pupil, shine):
        sc = tuple(ob.scale)
        for f in range(1, FRAMES + 1):
            closed = any(0 <= f - b < 3 for b in BLINKS)
            ob.scale = (sc[0], sc[1], sc[2] * (0.12 if closed else 1.0))
            ob.keyframe_insert("scale", index=2, frame=f)
        ob.scale = sc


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
out = os.path.join(HERE, "kitten_toon.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
log("saved", out)
