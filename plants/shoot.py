"""Pictures of a plant in its bed, in a plain hall lit like a station's garden.

    python ../tools/run_blender.py shoot.py <model.glb> <shape> <out folder> [--views far,near,up,bark,leaf,whole] [--size 1920x1080] [--samples 64]

Leaves are shown as README.md asks an engine to show them: their back has a color of its own, and light comes through.
"""
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]


def opt(name, d):
    if name in A:
        i = A.index(name)
        v = A[i + 1]
        del A[i:i + 2]
        return v
    return d


VIEWS, SIZE, SAMPLES = opt("--views", "far,near,up,bark,leaf").split(","), opt("--size", "1920x1080"), int(opt("--samples", "64"))
PATH, SHAPE, OUT = os.path.abspath(A[0]), A[1], A[2]
BED = .45
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = "BLENDER_EEVEE_NEXT"
S.eevee.taa_render_samples = SAMPLES
S.eevee.use_raytracing = True
S.eevee.shadow_ray_count, S.eevee.shadow_step_count = 2, 8
S.eevee.shadow_pool_size = "1024"
S.render.resolution_x, S.render.resolution_y = map(int, SIZE.split("x"))
S.view_settings.view_transform, S.view_settings.look = "AgX", "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w")
S.world, w.use_nodes = w, True
w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .75, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = .28


def material(name, color, rough=.6, metal=0, bump=0, size=8, vary=.25, glow=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    co, n = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = size, 12, .68
    t.links.new(co.outputs["Object"], n.inputs["Vector"])
    r = t.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .3, .7
    r.color_ramp.elements[0].color = (*(c * (1 - vary) for c in color), 1)
    r.color_ramp.elements[1].color = (*(c * (1 + vary) for c in color), 1)
    t.links.new(n.outputs["Fac"], r.inputs[0])
    t.links.new(r.outputs[0], b.inputs["Base Color"])
    if bump:
        u = t.nodes.new("ShaderNodeBump")
        u.inputs["Distance"].default_value = bump
        t.links.new(n.outputs["Fac"], u.inputs["Height"])
        t.links.new(u.outputs[0], b.inputs["Normal"])
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1, .96, .88, 1), glow
    return m


def box(x0, x1, y0, y1, z0, z1, m, bevel=.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        q = o.modifiers.new("b", "BEVEL")
        q.width, q.segments = bevel, 3
    o.data.materials.append(m)
    return o


def leaf_material(old, extras):
    """The back of a leaf and the light through it, which the file states and Blender's importer drops."""
    t = old.node_tree
    pic = {n.image.name.split(".")[0].rsplit("_", 1)[1]: n.image for n in t.nodes if n.type == "TEX_IMAGE"}
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    tex = {}
    for k, im in pic.items():
        tex[k] = N("ShaderNodeTexImage")
        tex[k].image = im
        im.colorspace_settings.name = "sRGB" if k == "color" else "Non-Color"
    va = N("ShaderNodeVertexColor")
    va.layer_name = COLOR[0]

    def mul(a, b):
        x = N("ShaderNodeMix")
        x.data_type, x.blend_type, x.inputs[0].default_value = "RGBA", "MULTIPLY", 1
        for s, v in ((6, a), (7, b)):
            if isinstance(v, tuple):
                x.inputs[s].default_value = v
            else:
                L(v, x.inputs[s])
        x.clamp_result = False
        return x.outputs[2]
    base = mul(tex["color"].outputs[0], va.outputs[0])
    geo = N("ShaderNodeNewGeometry")
    two = N("ShaderNodeMix")
    two.data_type = "RGBA"
    L(geo.outputs["Backfacing"], two.inputs[0])
    L(base, two.inputs[6])
    L(mul(base, (*extras["back_color_factor"], 1)), two.inputs[7])
    nm = N("ShaderNodeNormalMap")
    L(tex["normal"].outputs[0], nm.inputs["Color"])
    sep = N("ShaderNodeSeparateColor")
    L(tex["orm"].outputs[0], sep.inputs[0])
    b = N("ShaderNodeBsdfPrincipled")
    b.inputs["Specular IOR Level"].default_value = .3
    L(two.outputs[2], b.inputs["Base Color"])
    L(sep.outputs[1], b.inputs["Roughness"])
    L(nm.outputs[0], b.inputs["Normal"])
    tr = N("ShaderNodeBsdfTranslucent")
    L(mul(base, (*extras["through_color"], 1)), tr.inputs[0])
    L(nm.outputs[0], tr.inputs["Normal"])
    mix = N("ShaderNodeMixShader")
    mix.inputs[0].default_value = extras["through"]
    L(b.outputs[0], mix.inputs[1]), L(tr.outputs[0], mix.inputs[2])
    cut, clear = N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent")
    g = N("ShaderNodeMath")
    g.operation, g.inputs[1].default_value = "GREATER_THAN", .5
    L(tex["color"].outputs[1], g.inputs[0]), L(g.outputs[0], cut.inputs[0]), L(clear.outputs[0], cut.inputs[1]), L(mix.outputs[0], cut.inputs[2])
    out = N("ShaderNodeOutputMaterial")
    L(cut.outputs[0], out.inputs[0])
    old.surface_render_method = "DITHERED"
    old.use_transparent_shadow = True
    old.use_backface_culling = False


def bark_material(m):
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    src = b.inputs["Base Color"].links[0].from_socket
    if src.node.type != "TEX_IMAGE":
        return
    va, x = t.nodes.new("ShaderNodeVertexColor"), t.nodes.new("ShaderNodeMix")
    va.layer_name = COLOR[0]
    x.data_type, x.blend_type, x.inputs[0].default_value = "RGBA", "MULTIPLY", 1
    t.links.new(src, x.inputs[6]), t.links.new(va.outputs[0], x.inputs[7]), t.links.new(x.outputs[2], b.inputs["Base Color"])


bpy.ops.import_scene.gltf(filepath=PATH)
raw = open(PATH, "rb").read()
head = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
extras = next(m["extras"] for m in head["materials"] if m.get("alphaMode") == "MASK")
for o in list(bpy.data.objects):
    if o.name.startswith(("Collision", "Icosphere")):
        bpy.data.objects.remove(o)
wood, leaves = bpy.data.objects[SHAPE + "_Wood"], bpy.data.objects[SHAPE + "_Leaves"]
for o in list(bpy.data.objects):
    if o.type == "MESH" and o not in (wood, leaves):
        bpy.data.objects.remove(o)
COLOR = [a.name for a in leaves.data.color_attributes]
leaf_material(leaves.data.materials[0], extras), bark_material(wood.data.materials[0])
wood.parent.location = 0, 0, BED

# the hall
rnd = random.Random(3)
wall, trim = material("wall", (.115, .125, .135), .55, bump=.002, size=30, vary=.06), material("trim", (.045, .05, .058), .45, .3, vary=.1)
floor = material("floor", (.085, .088, .092), .42, bump=.001, size=40, vary=.12)
soil = material("soil", (.040, .027, .018), .95, bump=.03, size=26, vary=.5)
stone = material("stone", (.30, .295, .28), .6, bump=.002, size=60, vary=.12)
box(-14, 14, -24, 9, -.2, 0, floor, 0)
for i in range(-5, 6):                                                 # wall panels between ribs
    box(i * 2.6 - 1.22, i * 2.6 + 1.22, 8.0, 8.3, .35, 3.2, wall), box(i * 2.6 - 1.22, i * 2.6 + 1.22, 8.05, 8.3, 3.3, 8.6, wall)
    box(i * 2.6 - 1.38, i * 2.6 - 1.22, 7.7, 8.4, 0, 9, trim)
box(-14, 14, 8.3, 8.5, 0, 9, trim, 0), box(-14, 14, 7.9, 8.3, 0, .35, trim)
for x in (-14, 14):
    box(x - .1, x + .1, -24, 9, 0, 9, wall, 0)
box(-14, 14, -24, 9, 9, 9.2, trim, 0)
for a, b, c, d in ((-2.4, 2.4, -1.9, -1.6), (-2.4, 2.4, 1.6, 1.9), (-2.4, -2.1, -1.6, 1.6), (2.1, 2.4, -1.6, 1.6)):
    box(a, b, c, d, 0, BED + .06, stone, .025)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=220, y_subdivisions=170, size=1, location=(0, 0, BED - .005))
g = bpy.context.object
g.scale = (4.24, 3.24, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
from mathutils import noise  # noqa: E402
for v in g.data.vertices:
    v.co.z = (.035 * noise.fractal(v.co * 2.2, 1, 2, 4) + .010 * noise.fractal(v.co * 14, 1, 2, 4)) * (1 - math.exp(-(v.co.x ** 2 + v.co.y ** 2) / .10))
g.data.shade_smooth()
g.data.materials.append(soil)
# what fell: a few dry leaves of this very tree on the soil
me = leaves.data
nv = len(me.vertices)
pos, idx = np.zeros(nv * 3), np.zeros(len(me.loops), int)
me.vertices.foreach_get("co", pos), me.loops.foreach_get("vertex_index", idx)
co, tri = pos.reshape(-1, 3), idx.reshape(-1, 3)
reach = np.arange(nv)
np.maximum.at(reach, tri.min(1), tri.max(1))
last = np.flatnonzero(np.maximum.accumulate(reach) == np.arange(nv))    # the points of a leaf follow each other in the file
first = np.r_[0, last[:-1] + 1]
q = np.add.reduceat(co, first) / (last - first + 1)[:, None]
dice = np.random.default_rng(2)
down = [i for i in dice.permutation(len(first)) if last[i] - first[i] >= 6][:48]
bm = bmesh.new()
uv_new, uv_old = bm.loops.layers.uv.new("UVMap"), me.uv_layers[0].data
of = np.searchsorted(last, tri[:, 0])
for i in down:
    P = co[first[i]:last[i] + 1]
    c0 = P.mean(0)
    _, _, ax = np.linalg.svd(P - c0)
    L = (P - c0) @ ax.T                                               # laid flat, long way first
    a_, x_, y_ = dice.uniform(0, 6.283), *dice.normal(0, (1.0, .75))
    x_, y_ = min(max(x_, -1.95), 1.95), min(max(y_, -1.45), 1.45)
    ok, hit, _, _ = g.ray_cast((x_, y_, 1), (0, 0, -1))
    z_ = hit.z if ok else 0
    vs = [bm.verts.new((x_ + math.cos(a_) * p[0] - math.sin(a_) * p[1], y_ + math.sin(a_) * p[0] + math.cos(a_) * p[1], BED + z_ + .006 + 1.6 * abs(p[2]) + .12 * p[0] * dice.uniform(-1, 1))) for p in L]
    for f in np.flatnonzero(of == i):
        face = bm.faces.new([vs[k - first[i]] for k in tri[f]])
        face.smooth = True
        for l_, k in zip(face.loops, range(3)):
            l_[uv_new].uv = uv_old[f * 3 + k].uv
fm = bpy.data.meshes.new("fallen")
bm.to_mesh(fm)
dry = leaves.data.materials[0].copy()
for x in dry.node_tree.nodes:
    if x.type == "VERTEX_COLOR":
        rgb = dry.node_tree.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (.62, .36, .40, 1)
        for lk in list(x.outputs[0].links):
            dry.node_tree.links.new(rgb.outputs[0], lk.to_socket)
fm.materials.append(dry)
bpy.context.collection.objects.link(bpy.data.objects.new("fallen", fm))

lamp_mat = material("lamp", (1, 1, 1), glow=9, vary=0)


def area(at, to, power, x, y, color):
    d = bpy.data.lights.new("l", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", x, y, power, color
    o = bpy.data.objects.new("l", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


area((2.6, -1.6, 8.7), (0, 0, 2.5), 2600, 1.1, 1.1, (1, .955, .87))        # the plants' own daylight lamp
area((-3.4, 2.6, 8.7), (0, 0, 2.5), 1100, 1.6, 1.6, (1, .97, .92))
area((0, 7.4, 3.25), (0, 2, 2), 130, 20, .15, (1, .86, .66))             # a warm line along the wall
for x in (-8, 0, 8):
    for y in (-19, -11):
        area((x, y, 8.7), (x, y, 0), 260, 1.4, 1.4, (.93, .96, 1))
box(2.0, 3.2, -2.2, -1.0, 8.75, 8.9, lamp_mat), box(-4.2, -2.6, 1.8, 3.4, 8.75, 8.9, lamp_mat)

cam = bpy.data.cameras.new("c")
c = bpy.data.objects.new("c", cam)
bpy.context.collection.objects.link(c)
S.camera = c
cam.clip_start, cam.clip_end = .01, 100


def shoot(name, at, to, fov, exposure=0):
    c.location = at
    c.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.angle = math.radians(fov)
    S.view_settings.exposure = exposure
    S.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


if "far" in VIEWS or "whole" in VIEWS:
    f = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "common-resolve", "crew", "officer_slate.glb")
    if os.path.exists(f):
        sys.path.insert(0, os.path.join(os.path.dirname(f), "..", "..", "trade"))
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f)
        new = [o for o in bpy.data.objects if o not in old]
        top = next(o for o in new if o.parent is None and not o.name.startswith("Icosphere"))
        place = bpy.data.objects.new("place", None)
        bpy.context.collection.objects.link(place)
        top.parent, place.location, place.rotation_euler = place, (-2.9, -2.3, 0), (0, 0, .7)
        for o in new:
            o.hide_render |= o.name.startswith(("Collision", "Trigger", "Icosphere"))
            if o.animation_data:
                use = next((t for t in o.animation_data.nla_tracks if t.name.startswith("Idle")), None)
                for t in o.animation_data.nla_tracks:
                    t.mute = t != use
                o.animation_data.action = None
zc = BED
if "far" in VIEWS:
    shoot("tree_20m", (-4.5, -19.5, 1.65), (.3, 0, 2.7), 48, .2)
if "whole" in VIEWS:
    shoot("tree_whole", (-2.4, -7.6, 1.65), (.2, 0, 2.95), 62, .2)
if "near" in VIEWS:
    shoot("tree_3m", (-.9, -2.9, 1.65), (.15, 0, 2.55), 74, .3)
if "up" in VIEWS:
    shoot("tree_1m_up", (-.55, -.85, 1.65), (.12, .05, 3.3), 80, .6)
if "bark" in VIEWS:
    shoot("bark_05m", (-.22, -.52, 1.35), (.0, 0, 1.28), 62, .4)
if "leaf" in VIEWS:
    n = len(q)                                                         # the lowest spray at the edge of the crown, seen from half a meter
    r = np.hypot(q[:, 0], q[:, 1])
    d = np.linalg.norm(q[:, None, :] - q[None], axis=2) if n < 3000 else np.array([np.linalg.norm(q - p, axis=1) for p in q])
    ok = np.flatnonzero((r > .9) & (q[:, 2] < 2.5))
    stems = np.array([v.co for v in wood.data.vertices])
    eye = lambda p: p + np.array((p[0], p[1], 0)) / math.hypot(p[0], p[1]) * .46 + np.array((0, 0, .20))     # noqa: E731
    free = [(np.linalg.norm(stems - eye(q[i]) * .55 - q[i] * .45, axis=1) < .22).sum() + 3 * (np.linalg.norm(q - eye(q[i]), axis=1) < .25).sum() for i in ok]
    score = np.full(n, -999.)
    score[ok] = (d[ok] < .16).sum(1) - 12 * np.abs(q[ok, 2] - 2.1) - np.array(free)
    p = Vector(q[score.argmax()]) + Vector((0, 0, BED))
    out = Vector((p.x, p.y, 0)).normalized()
    shoot("leaf_arm", p + out * .46 + Vector((0, 0, .20)), p, 42, .3)
if "foot" in VIEWS:
    shoot("foot", (-.55, -.85, 1.25), (0, 0, BED + .12), 50, .4)
if "cut" in VIEWS:
    u = np.zeros(len(wood.data.loops) * 2)
    wood.data.uv_layers[0].data.foreach_get("uv", u)
    lv = np.zeros(len(wood.data.loops), int)
    wood.data.loops.foreach_get("vertex_index", lv)
    at = np.unique(lv[u[::2] > .876])
    V = np.array([wood.data.vertices[i].co for i in at])
    N = np.array([wood.data.vertices[i].normal for i in at])
    k = np.argmin(np.abs(V[:, 2] - 1.35))
    near = np.linalg.norm(V - V[k], axis=1) < .05
    p, d = Vector(V[near].mean(0)) + Vector((0, 0, BED)), Vector(N[near].mean(0)).normalized()
    shoot("cut", p + d * .42 + Vector((0, 0, .08)), p, 50, .4)
