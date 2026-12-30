"""Toolkit for the civilian ships: liveries, shaped hulls, fittings, clips, game markers, export and render stage.
Every other script in this folder imports it."""
import colorsys
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
T = Matrix.Translation
# Options after "--": draft (800x450, 16 samples), views=1_hero,4_rear (only those renders; views=none skips all),
# out=folder (another place for the renders), close (extra inspection views)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a.split("=", 1) if "=" in a else (a, "1") for a in ARGS)
rad = math.radians


def R(deg, axis):
    return Matrix.Rotation(rad(deg), 4, axis)


# ---------------------------------------------------------------- scene and materials
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    MATS.clear()
    animated.clear()
    MATS.extend(material(*a[:2], **a[2]) for a in PALETTE)


def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*color, alpha)
    m.use_backface_culling = True
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
        m.use_transparent_shadow = True
    return m



LIV, TRIM, GREY, METAL, DARK, CABIN, DRIVE, HEAT, RED, GREEN, LAMP, GLASS, OFF = range(13)
# Paint per culture, linear RGB: Livery, Livery_Trim, Drive_Light
CULTURES = {
    "common-resolve": ("Human", (.56, .60, .64), (.018, .065, .23), (.05, .25, 1)),
    "open-horizon": ("Concord of Harbors", (.82, .70, .52), (.80, .33, .03), (1, .30, .02)),
    "still-reckoning": ("Quiet Order", (.17, .155, .14), (.62, .46, .21), (1, .80, .50)),
    "unspoken-answer": ("Veiled Assembly", (.105, .028, .125), (.44, .44, .50), (1, .05, .35)),
    "oathkeepers-anvil": ("Hearth-Oath Clans", (.58, .30, .035), (.15, .014, .011), (1, .13, .02)),
    "borrowed-fortune": ("Loose Tide", (.065, .33, .32), (.66, .15, .085), (.02, .70, 1)),
    "compound-interest": ("Ledger Houses", (.21, .014, .030), (.76, .62, .41), (1, .40, .025)),
    "long-winter": ("Rimewatch", (.80, .83, .86), (.74, .060, .045), (1, .20, .19)),
    "standing-order": ("Directorate", (.29, .30, .275), (.64, .32, .02), (.72, .90, .08)),
    "lamp-unbroken": ("The Kindled", (.50, .135, .05), (.035, .045, .22), (1, .35, .06)),
    "second-memory": ("Palimpsest College", (.105, .20, .06), (.74, .67, .50), (.50, .25, 1)),
}
PALETTE = [
    ("Livery", (.6, .6, .6), dict(metallic=.22, rough=.44)),
    ("Livery_Trim", (.3, .3, .3), dict(metallic=.22, rough=.46)),
    ("Hull_Grey", (.25, .255, .26), dict(metallic=.30, rough=.50)),
    ("Bare_Metal", (.50, .49, .47), dict(metallic=.90, rough=.36)),
    ("Dark_Recess", (.026, .027, .030), dict(metallic=.3, rough=.50)),
    ("Cabin_Light", (1, .72, .42), dict(glow=1.5)),
    ("Drive_Light", (.05, .25, 1), dict(glow=1.7)),
    ("Radiator_Warm", (1, .16, .035), dict(rough=.6, glow=.55)),
    ("Light_Red", (1, .03, .02), dict(glow=3.0)),
    ("Light_Green", (.03, 1, .12), dict(glow=2.5)),
    ("Light_White", (1, .95, .88), dict(glow=3.0)),
    ("Glass", (.70, .84, .90), dict(rough=.05, alpha=.14)),
    ("Window_Off", (.030, .036, .046), dict(metallic=.2, rough=.12)),
]
MATS = []


def livery(culture):
    """Repaints the whole scene in one culture's colors."""
    _, a, b, c = CULTURES[culture]
    for name, col in (("Livery", a), ("Livery_Trim", b), ("Drive_Light", c)):
        for m in bpy.data.materials:
            if m.name.split(".")[0] == name:
                p = m.node_tree.nodes["Principled BSDF"]
                p.inputs["Base Color"].default_value = (*col, 1)
                m.diffuse_color = (*col, 1)
                if name == "Drive_Light":
                    p.inputs["Emission Color"].default_value = (*col, 1)

# ---------------------------------------------------------------- objects
def link(ob, parent):
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def empty(name, parent=None, loc=(0, 0, 0), rot=None, size=1.0):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    ob.empty_display_type = "ARROWS"
    ob.location = loc
    if rot is not None:
        ob.rotation_euler = rot.to_euler()
    return link(ob, parent)


def aim_marker(name, parent, loc, direction, size=.5):
    """Empty whose -Y axis points along direction."""
    q = Vector(direction).to_track_quat("-Y", "Z")
    return empty(name, parent, loc, q, size)


def make_mesh(bm, name):
    """Turns a bmesh into a mesh that carries only the materials it uses."""
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for i in used:
        mesh.materials.append(MATS[i])
    return mesh



# ---------------------------------------------------------------- mesh pieces
CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
SIDES = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1)]


def box(bm, m, size, mat, floor=True):
    """Box centred on m. floor=False drops the hidden -Z face."""
    vs = [bm.verts.new(m @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2))) for x, y, z in CORNERS]
    for idx in SIDES if floor else SIDES[:5]:
        bm.faces.new([vs[i] for i in idx]).material_index = mat


def block(bm, x0, x1, y0, y1, z0, z1, mat):
    box(bm, T(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat)


def axis_frame(p, q, up=(0, 0, 1)):
    """Frame centred between p and q with +Y running along the line."""
    p, q, up = Vector(p), Vector(q), Vector(up)
    d = (q - p).normalized()
    if abs(d.dot(up)) > .98:
        up = Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))
    side = d.cross(up).normalized()
    m = Matrix((side, d, side.cross(d))).transposed().to_4x4()
    m.translation = (p + q) / 2
    return m, (q - p).length


def beam(bm, p, q, w, h, mat, up=(0, 0, 1)):
    m, length = axis_frame(p, q, up)
    box(bm, m, (w, length, h), mat)


def loft(bm, loops, pick):
    """Closed skin through equal-length point loops. pick(i, k) gives the material; i is None for caps."""
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n, faces = len(loops[0]), []
    for i in range(len(vs) - 1):
        for k in range(n):
            f = bm.faces.new((vs[i][k], vs[i][(k + 1) % n], vs[i + 1][(k + 1) % n], vs[i + 1][k]))
            f.material_index = pick(i, k)
            faces.append(f)
    for end in (vs[0], vs[-1]):
        f = bm.faces.new(end)
        f.material_index = pick(None, 0)
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def turned(bm, p, q, profile, mat, sides=8, cap=None):
    """Lathed part along p-q. profile: (fraction along, radius)."""
    m, length = axis_frame(p, q)
    loops = [[m @ Vector((r * math.cos(2 * math.pi * (k + .5) / sides), (u - .5) * length,
                          r * math.sin(2 * math.pi * (k + .5) / sides))) for k in range(sides)] for u, r in profile]
    loft(bm, loops, lambda i, k: cap if i is None and cap is not None else mat)


def rod(bm, p, q, r, mat, sides=8):
    turned(bm, p, q, ((0, r), (1, r)), mat, sides)


def capsule(bm, p, q, r, mat, sides=16):
    length = (Vector(q) - Vector(p)).length
    dome = [(r * .55 * (1 - math.cos(a)) / length, max(r * math.sin(a), .05)) for a in (rad(5), rad(30), rad(60), rad(90))]
    turned(bm, p, q, dome + [(1 - u, rr) for u, rr in reversed(dome)], mat, sides)
# ---------------------------------------------------------------- game data: collision and triggers
def helper_material():
    m = bpy.data.materials.get("Invisible helper")
    return m or material("Invisible helper", (1, .5, .1), alpha=0.0)


def collision(name, parent, x0, x1, y0, y1, z0, z1, m=None):
    """Convex box named Collision_* or Trigger_*. It is invisible in renders and in glTF viewers."""
    bm = bmesh.new()
    box(bm, (m or Matrix()) @ T(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), 0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(helper_material())
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


def is_helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def unwrap(objects):
    """Smart UVs for every mesh in the list, once per shared mesh."""
    seen = set()
    for ob in objects:
        if ob.type != "MESH" or ob.data.name in seen or ob.get("keep_uv"):
            continue
        seen.add(ob.data.name)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=.002)
        bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------- clips
animated = {}                                                        # object -> (clip, path, index, rest value)


def put(ob, path, index, value):
    if index < 0:
        setattr(ob, path, (value,) * 3 if isinstance(value, (int, float)) else value)
    else:
        getattr(ob, path)[index] = value


def clip(ob, name, path, index, keys, interpolation="BEZIER", rest=0):
    """Keys (seconds, value) on one channel, or on all three when index is -1. Clips start at frame 1."""
    for s, v in keys:
        put(ob, path, index, v)
        ob.keyframe_insert(path, index=index, frame=1 + s * FPS)
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name                                                # same-named tracks export as one clip
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
    animated[ob] = (name, path, index, keys[rest][1])
    put(ob, path, index, keys[rest][1])


def length(name):
    return max(int(tr.strips[0].frame_end) for ob in animated for tr in ob.animation_data.nla_tracks if tr.name == name)


def pose(*names, **frames):
    """Rest pose, except: clips in names are held at their end, clips in frames at the given second."""
    want = {n: length(n) for n in names}
    want.update({n: 1 + s * FPS for n, s in frames.items()})
    scene = bpy.context.scene
    for ob, (name, path, index, value) in animated.items():
        for tr in ob.animation_data.nla_tracks:
            tr.mute = True
        put(ob, path, index, value)
    scene.frame_set(1)
    held = []
    for name, frame in want.items():
        group = [ob for ob, a in animated.items() if a[0] == name]
        for ob in group:
            ob.animation_data.nla_tracks[0].mute = False
        scene.frame_set(int(frame))
        held += [(ob, animated[ob][1], getattr(ob, animated[ob][1]).copy()) for ob in group]
        for ob in group:
            ob.animation_data.nla_tracks[0].mute = True
    scene.frame_set(1)
    for ob, path, value in held:
        setattr(ob, path, value)
    bpy.context.view_layer.update()


def fix_rest(path, at_end):
    """Writes each animated node's rest transform into the glb from the first (or last) sample of its clip."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc, tail = json.loads(data[20:20 + n]), data[20 + n:]
    for an in doc.get("animations", []):
        for ch in an["channels"]:
            if ch["target"]["path"] not in ("rotation", "translation", "scale"):
                continue
            acc = doc["accessors"][an["samplers"][ch["sampler"]]["output"]]
            view = doc["bufferViews"][acc["bufferView"]]
            size = {"VEC3": 3, "VEC4": 4}[acc["type"]]
            pick = acc["count"] - 1 if an["name"] in at_end else 0
            at = 8 + view.get("byteOffset", 0) + acc.get("byteOffset", 0) + pick * size * 4
            doc["nodes"][ch["target"]["node"]][ch["target"]["path"]] = list(struct.unpack(f"<{size}f", tail[at:at + size * 4]))
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(tail)) + struct.pack("<I4s", len(text), b"JSON") + text + tail)


def export(name, top, at_end=()):
    """Exports top and everything below it, with only the clips that belong to it."""
    scene = bpy.context.scene
    path = os.path.join(HERE, name + ".glb")
    pose()
    parts = [top, *top.children_recursive]
    mine = [ob for ob in animated if ob in parts]
    scene.frame_start = 1
    scene.frame_end = max([length(animated[ob][0]) for ob in mine], default=1)
    for ob in mine:
        for tr in ob.animation_data.nla_tracks:
            tr.mute = False
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in parts:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=bool(mine), export_animation_mode="NLA_TRACKS", export_anim_slide_to_zero=True)
    fix_rest(path, at_end)
    pose()


def report(top, label):
    deps = bpy.context.evaluated_depsgraph_get()
    total = 0
    for ob in [top, *top.children_recursive]:
        if ob.type == "MESH" and not is_helper(ob):
            me = ob.evaluated_get(deps).to_mesh()
            me.calc_loop_triangles()
            total += len(me.loop_triangles)
            print(f"  {ob.name:34s}{len(me.loop_triangles):7d}")
    print(f"BUILD OK {label} triangles: {total}")


# ---------------------------------------------------------------- render stage, never exported
class Stage:
    def __init__(self, space=True, bloom=.30, samples=48):
        scene = bpy.context.scene
        self.col = bpy.data.collections.new("Presentation")
        scene.collection.children.link(self.col)
        world = bpy.data.worlds.new("Backdrop")
        scene.world = world
        world.use_nodes = True
        nt = world.node_tree
        bg = nt.nodes["Background"]
        if space:
            coord, total = nt.nodes.new("ShaderNodeTexCoord"), None
            for scale, size, color in ((150, .045, (1, .93, .82, 1)), (310, .06, (.42, .50, .62, 1))):
                vor = nt.nodes.new("ShaderNodeTexVoronoi")
                vor.inputs["Scale"].default_value = scale
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                e = ramp.color_ramp.elements
                e[0].position, e[0].color, e[1].position, e[1].color = size * .4, color, size, (0, 0, 0, 1)
                nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
                nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
                add = nt.nodes.new("ShaderNodeMixRGB")
                add.blend_type, add.inputs[0].default_value = "ADD", 1
                add.inputs[1].default_value = (.006, .008, .015, 1)
                if total:
                    nt.links.new(total, add.inputs[1])
                nt.links.new(ramp.outputs["Color"], add.inputs[2])
                total = add.outputs[0]
            nt.links.new(total, bg.inputs["Color"])
        else:
            bg.inputs["Color"].default_value = (.055, .05, .045, 1)
        scene.use_nodes = True
        ct = scene.node_tree
        layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
        comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
        glare = ct.nodes.new("CompositorNodeGlare")
        glare.glare_type = "BLOOM"
        for key, val in (("Threshold", 1.3), ("Strength", bloom), ("Size", .40)):
            if key in glare.inputs:
                glare.inputs[key].default_value = val
        ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
        ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
        self.cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        self.cam.data.clip_end = 6000
        self.cam.data.clip_start = .05
        self.col.objects.link(self.cam)
        scene.camera = self.cam
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = 16 if "draft" in OPT else samples
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.render.resolution_x, scene.render.resolution_y = 1600, 900
        scene.render.resolution_percentage = 50 if "draft" in OPT else 100

    def lamp(self, kind, energy, color, at=(0, 0, 0), size=.6, name="Glow"):
        d = bpy.data.lights.new(name, kind)
        d.energy, d.color = energy, color
        o = bpy.data.objects.new(name, d)
        o.location = at
        if kind == "POINT":
            d.shadow_soft_size = size
        elif kind == "AREA":
            d.size = size
        self.col.objects.link(o)
        return o

    def sun(self, toward, energy, color, angle=2):
        o = self.lamp("SUN", energy, color, name="Sun")
        o.data.angle = rad(angle)
        o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
        return o

    def space_light(self):
        self.sun((-.26, .74, -.62), 4.9, (1, .90, .76))               # key from the upper left of the hero view
        self.sun((.80, -.58, -.12), 1.5, (.70, .82, 1))             # cool rim from behind
        self.sun((-.15, .25, 1), .9, (.85, .78, .70), 30)
        self.sun((.35, .85, -.25), .5, (.80, .85, 1), 30)

    def shoot(self, name, loc, target, lens=60, top=False):
        if "views" in OPT and name not in OPT["views"].split(","):
            return
        cam, scene = self.cam, bpy.context.scene
        cam.location, cam.data.lens = loc, lens
        cam.rotation_euler = (0, 0, math.pi / 2) if top else (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out = OPT.get("out") or os.path.join(HERE, "renders")
        scene.render.filepath = os.path.join(out, name + ".png")
        bpy.ops.render.render(write_still=True)


def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, name + ".blend"))


def ring(bm, p, d, profile, mats, sides=24):
    """Closed ring around the axis p + d. profile: (distance along d, radius), in order around the section."""
    p, d = Vector(p), Vector(d).normalized()
    m, _ = axis_frame(p, p + d)
    e = m.to_3x3()
    vs = [[bm.verts.new(p + e @ Vector((r * math.cos(2 * math.pi * k / sides), a, r * math.sin(2 * math.pi * k / sides))))
           for k in range(sides)] for a, r in profile]
    faces = []
    for i in range(len(vs)):
        j = (i + 1) % len(vs)
        for k in range(sides):
            f = bm.faces.new((vs[i][k], vs[i][(k + 1) % sides], vs[j][(k + 1) % sides], vs[j][k]))
            f.material_index = mats[i] if isinstance(mats, (list, tuple)) else mats
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


# ---------------------------------------------------------------- convex shapes, curves and curved plates
def place(bm, m):
    """Moves everything built so far in local coordinates to its spot."""
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)


def convex(name, parent, points, loc=(0, 0, 0)):
    """Convex Collision_* mesh wrapped around a point cloud."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(helper_material())
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.location = loc
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


def curve(points):
    """Smooth monotone interpolation through (x, value) points, flat beyond the ends."""
    xs, vs = zip(*points)
    n = len(xs)
    d = [(vs[i + 1] - vs[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]

    def f(x):
        if x <= xs[0]:
            return vs[0]
        if x >= xs[-1]:
            return vs[-1]
        i = max(k for k in range(n - 1) if xs[k] <= x)
        h = xs[i + 1] - xs[i]
        u = (x - xs[i]) / h
        return ((1 + 2 * u) * (1 - u) ** 2 * vs[i] + u * (1 - u) ** 2 * h * m[i]
                + u * u * (3 - 2 * u) * vs[i + 1] + u * u * (u - 1) * h * m[i + 1])
    return f


# ---------------------------------------------------------------- amber energy: textures with plain alpha
def veils(h, w, seed, bands=3, sway=.16):
    """Broad overlapping curtains of light, seamless in both directions, 0..1."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid(np.arange(h) / h, np.arange(w) / w, indexing="ij")

    def drift(cycles):
        out = np.zeros((h, w))
        for _ in range(7):
            a, b = rng.integers(-cycles, cycles + 1), rng.integers(1, cycles + 1)
            out += np.sin(2 * np.pi * (a * u + b * v + rng.random())) / 7 ** .5
        return out
    total = np.zeros((h, w))
    for i in range(bands):                                           # each curtain: soft body, one crisp trailing hem
        x = ((i + rng.random() * .5) / bands + sway * drift(2) * .5 + .04 * drift(4) - u) % 1.0
        body = np.exp(-x / .16) * np.clip(x / .012, 0, 1)
        folds = .72 + .28 * np.sin(2 * np.pi * (6 * v + 2.2 * drift(2)) + 9 * x)
        total += body * folds * (.62 + .38 * drift(2))
    return np.clip(total, 0, 1)


# ================================================================ civilian ships from here on
def part(bm, name, parent, loc=(0, 0, 0), angle=32):
    """Finished part: smooth shading, with hard edges kept above angle."""
    mesh = make_mesh(bm, name)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=rad(angle))
    ob = link(bpy.data.objects.new(name, mesh), parent)
    ob.location = loc
    return ob


def slab(bm, m, size, mat, c=.15, top=None):
    """Block with chamfered edges all round. top recolors the upper face."""
    x, y, z = size[0] / 2, size[1] / 2, size[2] / 2
    c = min(c, x * .8, y * .8, z * .8)

    def loop(k, h):
        a, b = x - k, y - k
        return [m @ Vector(p) for p in ((a - c, -b, h), (a, -b + c, h), (a, b - c, h), (a - c, b, h),
                                        (-a + c, b, h), (-a, b - c, h), (-a, -b + c, h), (-a + c, -b, h))]
    n = len(bm.faces)
    loft(bm, [loop(c, -z), loop(0, -z + c), loop(0, z - c), loop(c, z)], lambda i, k: mat)
    if top is not None:
        bm.faces.ensure_lookup_table()
        bm.faces[len(bm.faces) - 1].material_index = top


def sblock(bm, x0, x1, y0, y1, z0, z1, mat, c=.15, top=None):
    slab(bm, T(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat, c, top)


def frame_on(p, n, up=(0, 0, 1)):
    """Frame on a surface: Z out along n, Y as close to up as it can be."""
    n, up = Vector(n).normalized(), Vector(up)
    if abs(n.dot(up)) > .97:
        up = Vector((0, 1, 0))
    x = up.cross(n).normalized()
    m = Matrix((x, n.cross(x), n)).transposed().to_4x4()
    m.translation = Vector(p)
    return m


def val(v):
    return v if callable(v) else curve(v) if isinstance(v, (list, tuple)) else (lambda y: v)


class Hull:
    """Shaped hull along Y. w, up, dn, cz, cx and n are numbers or (y, value) curves: half width, height above and
    depth below the centre line, centre line, and squareness of the section (2 is an ellipse, 6 nearly a box)."""

    def __init__(self, y0, y1, w, up, dn, cz=0, cx=0, n=3.0, ny=36, na=32):
        self.y0, self.y1, self.ny, self.na = y0, y1, ny, na
        self.w, self.up, self.dn, self.cz, self.cx, self.n = (val(v) for v in (w, up, dn, cz, cx, n))

    def ring(self, y, t=0.0):
        n, out = self.n(y), []
        for k in range(self.na):
            a = 2 * math.pi * (k + .5) / self.na
            c, s = math.cos(a), math.sin(a)
            h = self.up(y) if s > 0 else self.dn(y)
            out.append(Vector((self.cx(y) + (self.w(y) + t) * math.copysign(abs(c) ** (2 / n), c), y,
                               self.cz(y) + (h + t) * math.copysign(abs(s) ** (2 / n), s))))
        return out

    def lines(self, extra=()):
        ys = []
        for i in range(self.ny + 1):
            u = i / self.ny
            ys.append(self.y0 + (self.y1 - self.y0) * (.45 * u + .55 * (.5 - .5 * math.cos(math.pi * u))))
        ys = [y for y in ys if all(abs(y - e) > .02 * (self.y1 - self.y0) / 2 for e in extra)]
        return sorted(set(ys) | set(extra))

    def mesh(self, bm, mat, seams=(), gap=.18, extra=()):
        """mat is a slot, or pick(y, x, z) with x, z measured from the centre line in half widths and heights."""
        cuts = [e for y in seams for e in (y - gap / 2, y + gap / 2)]
        ys = self.lines([*cuts, *extra])
        dark = {round(y - gap / 2, 4) for y in seams}
        loops = [self.ring(y) for y in ys]

        def pick(i, k):
            if i is None:
                return mat if isinstance(mat, int) else mat(None, 0, 0)
            if round(ys[i], 4) in dark:
                return DARK
            if isinstance(mat, int):
                return mat
            a = 2 * math.pi * (k + 1) / self.na
            y, n = (ys[i] + ys[i + 1]) / 2, 2 / self.n(ys[i])
            return mat(y, math.copysign(abs(math.cos(a)) ** n, math.cos(a)), math.copysign(abs(math.sin(a)) ** n, math.sin(a)))
        loft(bm, loops, pick)

    def _out(self, p, a, b, sg):
        n = a.cross(b).normalized()
        mid = Vector((self.cx(p.y), p.y, self.cz(p.y)))
        return p, n if n.dot(p - mid) > 0 else -n

    def _side(self, y, sg, z):
        d = z - self.cz(y)
        h = max(self.up(y) if d > 0 else self.dn(y), 1e-3)
        n = self.n(y)
        return Vector((self.cx(y) + sg * self.w(y) * max(1 - min(abs(d / h), 1) ** n, 1e-9) ** (1 / n), y, z))

    def side(self, y, sg, z):
        """Point and outward normal on the port (sg 1) or starboard (sg -1) flank at height z."""
        e = .02
        return self._out(self._side(y, sg, z), self._side(y + e, sg, z) - self._side(y - e, sg, z),
                         self._side(y, sg, z + e) - self._side(y, sg, z - e), sg)

    def _top(self, y, x, sg):
        n = self.n(y)
        h = self.up(y) if sg > 0 else self.dn(y)
        return Vector((self.cx(y) + x, y, self.cz(y) + sg * h * max(1 - min(abs(x) / max(self.w(y), 1e-3), 1) ** n, 1e-9) ** (1 / n)))

    def top(self, y, x=0, sg=1):
        """Point and outward normal on the roof (sg 1) or belly (sg -1), x from the centre line."""
        e = .02
        return self._out(self._top(y, x, sg), self._top(y + e, x, sg) - self._top(y - e, x, sg),
                         self._top(y, x + e, sg) - self._top(y, x - e, sg), sg)

    def hoop(self, bm, y0, y1, t, mat, edge=.0):
        """Raised band all the way round."""
        a, b = y0 + edge, y1 - edge
        loops = [self.ring(y0, -.05), self.ring(a, t), self.ring(b, t), self.ring(y1, -.05)]
        vs = [[bm.verts.new(p) for p in l] for l in loops]
        fs = []
        for i in range(3):
            for k in range(self.na):
                j = (k + 1) % self.na
                fs.append(bm.faces.new((vs[i][k], vs[i + 1][k], vs[i + 1][j], vs[i][j])))
                fs[-1].material_index = mat
        orient(fs, Vector((self.cx(y0), (y0 + y1) / 2, self.cz(y0))))

    def collide(self, ship, ys, tag="Hull"):
        """Convex slices between the given places. Rooms opened in this hull (ship.holes) stay open."""
        holes = [q for q in ship.holes if q[0] is self]
        ys = sorted(set(ys) | {y for q in holes for y in q[2:4]})
        for a, b in zip(ys, ys[1:]):
            pts = [p for y in np.linspace(a, b, 5) for p in self.ring(y)]
            here = [q for q in holes if q[2] < (a + b) / 2 < q[3]]
            pieces = [[]]
            for _, sg, _, _, x, z0, z1 in here:                          # inboard of the room, above it and below it
                deep, over, under = ((x, 0, 0), (sg, 0, 0)), ((0, 0, z1), (0, 0, -1)), ((0, 0, z0), (0, 0, 1))
                back = ((x, 0, 0), (-sg, 0, 0))
                if len(here) == 1:
                    pieces = [[deep], [back, over], [back, under]]
                else:
                    pieces[0].append(deep)
                    pieces += [[back, over], [back, under]]
            for planes in pieces:
                bm = bmesh.new()
                bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in pts])
                for co, no in planes:
                    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=co, plane_no=no, clear_outer=True)
                left = [v.co.copy() for v in bm.verts]
                bm.free()
                if len(left) > 5:
                    convex(ship.count(f"Collision_{tag}"), ship.root, left)

    def cloud(self, step=2.0):
        return [p for y in np.arange(self.y0, self.y1 + step, step) for p in self.ring(min(y, self.y1))]


def orient(faces, centre):
    """Turns an open strip of faces so that it looks away from centre (taken in the plane across Y)."""
    s = 0
    for f in faces:
        f.normal_update()
        d = f.calc_center_median() - centre
        s += f.normal.dot(Vector((d.x, 0, d.z)))
    if s < 0:
        for f in faces:
            f.normal_flip()


def patch(bm, f, u0, u1, v0, v1, nu, nv, t, mat, base=-.05):
    """Raised plate on f(u, v) -> (point, normal)."""
    hi, lo = [], []
    for i in range(nu + 1):
        a, b = [], []
        for j in range(nv + 1):
            p, n = f(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv)
            a.append(bm.verts.new(p + n * t))
            b.append(bm.verts.new(p + n * base) if i in (0, nu) or j in (0, nv) else None)
        hi.append(a)
        lo.append(b)
    fs = [bm.faces.new((hi[i][j], hi[i + 1][j], hi[i + 1][j + 1], hi[i][j + 1])) for i in range(nu) for j in range(nv)]
    p, n = f((u0 + u1) / 2, (v0 + v1) / 2)
    s = 0
    for q in fs:
        q.normal_update()
        s += q.normal.dot(n)
    flip = s < 0
    rim = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        fs.append(bm.faces.new((lo[i][j], lo[k][l], hi[k][l], hi[i][j])))
    for q in fs:
        q.material_index = mat
        if flip:
            q.normal_flip()


def stripe(bm, h, sg, y0, y1, z0, z1, mat, t=.05, n=12, m=1):
    """Plate or painted band along a flank between two heights. z0 and z1 may be curves."""
    a, b = val(z0), val(z1)
    patch(bm, lambda y, v: h.side(y, sg, a(y) + (b(y) - a(y)) * v), y0, y1, 0, 1, n, m, t, mat)


def deckplate(bm, h, y0, y1, x0, x1, mat, t=.05, n=8, m=2, sg=1):
    a, b = val(x0), val(x1)
    patch(bm, lambda y, v: h.top(y, a(y) + (b(y) - a(y)) * v, sg), y0, y1, 0, 1, n, m, t, mat)


def pane(bm, m, w, h, mat=CABIN, rim=.16, frame=DARK, out=.07):
    """Window: a raised frame sloping in to a recessed pane. m has Z out and Y up."""
    a, b = (w / 2 + rim, h / 2 + rim), (w / 2, h / 2)
    o = [bm.verts.new(m @ Vector((sx * a[0], sy * a[1], -.12))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    r = [bm.verts.new(m @ Vector((sx * (a[0] - .05), sy * (a[1] - .05), out))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    i = [bm.verts.new(m @ Vector((sx * b[0], sy * b[1], -.0))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k in range(4):
        j = (k + 1) % 4
        bm.faces.new((o[k], o[j], r[j], r[k])).material_index = frame
        bm.faces.new((r[k], r[j], i[j], i[k])).material_index = frame
    bm.faces.new(i).material_index = mat


def windows(bm, h, sg, z, ys, w=.5, tall=.9, lit=.78, rim=.16, frame=DARK):
    zz = val(z)
    for y in ys:
        p, n = h.side(y, sg, zz(y))
        pane(bm, frame_on(p, n), w, tall, CABIN if random.random() < lit else OFF, rim, frame)


def span(y0, y1, pitch, skip=()):
    """Evenly spaced places from y0 to y1, leaving out the (from, to) ranges in skip."""
    k = max(int(round((y1 - y0) / pitch)), 1)
    return [y for y in (y0 + (y1 - y0) * i / k for i in range(k + 1)) if not any(a <= y <= b for a, b in skip)]


def picture_window(bm, m, w, h, ribs=3, mat=CABIN, shutter=0.0, frame=TRIM):
    """Large window behind an armored frame, with upright ribs and a shutter part way down in its top box."""
    pane(bm, m, w, h, mat, .35, frame, .22)
    for i in range(ribs):
        x = -w / 2 + w * (i + 1) / (ribs + 1)
        box(bm, m @ T((x, 0, .09)), (.16, h, .2), DARK)
    if shutter:
        s = h * shutter
        for i in range(max(int(s / .3), 1)):
            box(bm, m @ T((0, h / 2 - .15 - i * .3, .10)) @ R(-14, "X"), (w, .28, .05), GREY)


def radiator(bm, m, w, l, fins, depth=.5):
    """Heat radiator: deep pale fins with rounded ends over a warm glowing core. Fins run along m's Y."""
    slab(bm, m @ T((0, 0, .06)), (w + .7, l * .8, .3), GREY, .1)
    box(bm, m @ T((0, 0, .23)), (w, l * .72, .05), HEAT)
    for i in range(fins):
        x = -w / 2 + w * i / (fins - 1)
        a, b, t = l / 2, w / fins * .22, .2 + depth
        loft(bm, [[m @ Vector((x + s * b, y, z)) for y, z in ((-a, 0), (a, 0), (a, t * .55), (a - t * .6, t), (-a + t * .6, t), (-a, t * .55))]
                  for s in (-1, 1)], lambda i, k: GREY)


def hatch(bm, m, w=1.2, h=2.0, mat=TRIM):
    """Closed service hatch with a frame, hinges and a wheel."""
    slab(bm, m @ T((0, 0, .02)), (w + .4, h + .4, .16), DARK, .06)
    slab(bm, m @ T((0, 0, .09)), (w, h, .16), mat, .07)
    turned(bm, m @ Vector((0, 0, .15)), m @ Vector((0, 0, .26)), ((0, .24), (1, .2)), METAL, 8)


def rail(bm, pts, n, mat=TRIM, h=1.0, r=.045, step=3.0):
    """One-metre handrail over surface points."""
    n = Vector(n).normalized() * h
    pts = [Vector(p) for p in pts]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a + n, b + n, r, mat, 4)
        c = max(int((b - a).length / step), 1)
        for i in range(c):
            p = a.lerp(b, i / c)
            rod(bm, p - n * .1, p + n, r, mat, 4)
    rod(bm, pts[-1] - n * .1, pts[-1] + n, r, mat, 4)


def dish(bm, at, aim, r, mat=GREY):
    at, aim = Vector(at), Vector(aim).normalized()
    turned(bm, at, at + aim * r * .5, ((0, r * .15), (.35, r * .62), (.95, r), (1, r), (.45, r * .60), (.2, r * .1)), mat, 18)
    rod(bm, at + aim * r * .15, at + aim * r * .8, r * .04, METAL, 5)
    rod(bm, at + aim * r * .75, at + aim * r * .9, r * .11, DARK, 6)


def mast(bm, p, h, r=.12, mat=METAL):
    p = Vector(p)
    turned(bm, p, p + Vector((0, 0, h)), ((0, r * 2.2), (.08, r), (1, r * .35)), mat, 6)


def pipe(bm, pts, r, mat=METAL, sides=6):
    pts = [Vector(p) for p in pts]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, r, mat, sides)
    for p in pts[1:-1]:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r * 1.25, matrix=T(p))
        for f in bm.faces[-20:]:
            f.material_index = mat


def hoopring(bm, c, rx, rz, n, prof, mats, sides=48, axis=None, a0=0.0):
    """Closed ring around Y through c. prof: (offset along Y, offset outward) in order round the cross-section."""
    m = axis or Matrix()
    vs = []
    for k in range(sides):
        a = 2 * math.pi * (k + .5) / sides + a0
        co, si = math.cos(a), math.sin(a)
        dx, dz = math.copysign(abs(co) ** (2 / n), co), math.copysign(abs(si) ** (2 / n), si)
        vs.append([bm.verts.new(m @ (Vector(c) + Vector(((rx + o) * dx, y, (rz + o) * dz)))) for y, o in prof])
    fs = []
    for k in range(sides):
        for i in range(len(prof)):
            j, l = (k + 1) % sides, (i + 1) % len(prof)
            f = bm.faces.new((vs[k][i], vs[k][l], vs[j][l], vs[j][i]))
            f.material_index = mats[i] if isinstance(mats, (list, tuple)) else mats
            fs.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def solid_of(bm):
    me = bpy.data.meshes.new("cut")
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(m)
    ob = bpy.data.objects.new("cut", me)
    bpy.context.collection.objects.link(ob)
    return ob


def carve(ob, cutters):
    """Subtracts closed shapes from a finished part. The new inner faces keep the cutter's material."""
    for bm in cutters:
        c = solid_of(bm)
        bpy.context.view_layer.update()
        c.matrix_world = ob.matrix_world.copy()                         # cutters are drawn in the space of the part
        mod = ob.modifiers.new("Cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object, mod.material_mode = "DIFFERENCE", "EXACT", c, "TRANSFER"
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        ob.modifiers.clear()
        old, name = ob.data, ob.data.name
        ob.data = me
        bpy.data.meshes.remove(old)
        me.name = name
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=rad(32))
        bpy.data.objects.remove(c)


class Ship:
    """Root empty plus counters for numbered game nodes, and the fittings every ship needs."""

    def __init__(self, name):
        self.root, self.n, self.name = empty(name, size=5), {}, name
        self.holes = []                                                  # rooms open to the outside, for the collision

    def count(self, kind):
        self.n[kind] = self.n.get(kind, 0) + 1
        return f"{kind}_{self.n[kind]:02d}"

    def mark(self, kind, p, d, up=(0, 0, 1), size=1.0):
        """Numbered empty at p whose -Y points along d and +Z along up."""
        d, up = Vector(d).normalized(), Vector(up)
        if abs(d.dot(up)) > .97:
            up = Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((0, 0, 1))
        x = (-d).cross(up).normalized()
        m = Matrix((x, -d, x.cross(-d))).transposed()
        return empty(kind if kind[-1].isdigit() or kind.count("_") > 1 else self.count(kind), self.root, p, m, size)

    # ---- propulsion
    def thruster(self, bm, p, n, dirs, s=1.0):
        """Thruster cluster: armored block on the surface and one bell per direction."""
        m = frame_on(p, n)
        slab(bm, m @ T((0, 0, .22 * s)), (1.7 * s, 1.7 * s, .8 * s), GREY, .22 * s)
        slab(bm, m @ T((0, 0, .0)), (2.3 * s, 2.3 * s, .3 * s), DARK, .1 * s)
        n = Vector(n).normalized()
        for d in dirs:
            d = Vector(d).normalized()
            a = m @ Vector((0, 0, .34 * s)) + (d - n * d.dot(n) * .35) * .62 * s
            q = a + d * .62 * s
            turned(bm, a, q, ((0, .16 * s), (.3, .17 * s), (1, .34 * s)), METAL, 8, DARK)
            self.mark("RCS", q, d, size=.5)

    def engine(self, bm, p, r, l, sides=24, depth=.75):
        """Main engine at p (exit plane), firing aft. The glow is its own part, hidden deep in the bell until Drive_Ignite."""
        p = Vector(p)
        a = p - Vector((0, l, 0))
        y = Vector((0, 1, 0))
        turned(bm, a, p - y * l * .45, ((0, r * .55), (.15, r * .82), (1, r * .82)), GREY, sides)
        for u in (.62, .74, .86):
            hoopring(bm, a + y * l * (u - .45), r * .82, r * .82, 2, ((-r * .05, -.02), (-r * .05, r * .07), (r * .05, r * .07), (r * .05, -.02)), METAL, sides)
        inner = [(-l * .5, r * .60), (-l * .45, r * .80), (-l * .10, r), (0, r), (0, r * .90), (-l * .12, r * .84), (-l * .45, r * .46)]
        vs = [[bm.verts.new(p + Vector((q * math.cos(2 * math.pi * k / sides), yy, q * math.sin(2 * math.pi * k / sides)))) for k in range(sides)]
              for yy, q in inner]
        fs = []
        for i in range(len(vs) - 1):
            for k in range(sides):
                f = bm.faces.new((vs[i][k], vs[i][(k + 1) % sides], vs[i + 1][(k + 1) % sides], vs[i + 1][k]))
                f.material_index = (GREY, TRIM, METAL, METAL, DARK, DARK)[i]
                fs.append(f)
        fs.append(bm.faces.new(vs[-1]))
        fs[-1].material_index = DARK
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        name = self.mark("Main", p, (0, 1, 0), size=2).name
        g = bmesh.new()
        turned(g, (0, 0, 0), (0, l * .23, 0), ((0, r * .43), (.62, r * .60), (.86, r * .36), (1, r * .05)), DRIVE, sides)
        ob = part(g, name.replace("Main", "Drive_Glow"), self.root, p - y * l * .43)
        clip(ob, "Drive_Ignite", "scale", -1, ((0, .25), (.35, .55), (.6, .40), (1.6, 1.0)))
        return ob

    def coil(self, bm, c, rx, rz, n=2.0, wide=3.0, thick=1.8, blocks=8, sides=48, shell=GREY, cover=TRIM, axis=None):
        """Faster-than-light field coil round Y at c: housing, power blocks, and a glow band that rises out of a slot."""
        h, t = wide / 2, thick / 2
        s = wide * .13
        hoopring(bm, c, rx, rz, n, ((-h, -t * .6), (-h * .7, -t), (h * .7, -t), (h, -t * .6), (h, t * .6), (h * .7, t), (s, t),
                                    (s, t * .55), (-s, t * .55), (-s, t), (-h * .7, t), (-h, t * .6)),
                 [shell, DARK, shell, METAL, shell, shell, DARK, DARK, DARK, shell, shell, METAL], sides, axis)
        for k in range(blocks):
            a = 2 * math.pi * (k + .5) / blocks
            co, si = math.cos(a), math.sin(a)
            p = Vector((rx * math.copysign(abs(co) ** (2 / n), co), 0, rz * math.copysign(abs(si) ** (2 / n), si)))
            d = Vector((co / rx, 0, si / rz)).normalized() if n < 3 else p.normalized() if min(abs(co), abs(si)) > .5 else Vector((round(co), 0, round(si)))
            m = T(c) @ frame_on(p, d, (0, 1, 0))
            for sy in (-1, 1):
                slab(bm, m @ T((0, sy * wide * .33, 0)), (wide * .85, wide * .44, thick * 1.22), cover, thick * .12)
        name = self.mark("FTL", c, (0, -1, 0), size=3).name
        g = bmesh.new()
        hoopring(g, (0, 0, 0), rx, rz, n, ((-s * .9, t * .60), (-s * .9, t * .98), (s * .9, t * .98), (s * .9, t * .60)), DRIVE, sides)
        ob = part(g, name.replace("FTL", "FTL_Glow"), self.root, c)
        k = 1 - t * .5 / min(rx, rz)
        clip(ob, "FTL_Charge", "scale", -1, ((0, k), (.8, k + (1 - k) * .35), (1.4, k + (1 - k) * .2), (3.0, 1.0)))
        return ob

    # ---- docking, doors, boats
    def port(self, bm, p, d, up=(0, 0, 1), closed=True):
        """Shared universal collar: 2.4 m across, 1.6 m clear, 12 bolts. p is the mating face, d points out."""
        p, d = Vector(p), Vector(d).normalized()
        ring(bm, p, d, ((-.55, 1.2), (-.06, 1.2), (0, 1.14), (0, .86), (-.06, .8), (-.55, .8)), (METAL, METAL, METAL, METAL, TRIM, METAL), 20)
        m, _ = axis_frame(p, p + d)
        e = m.to_3x3()
        for i in range(12):
            a = 2 * math.pi * (i + .5) / 12
            q = p + e @ Vector((math.cos(a), 0, math.sin(a)))
            rod(bm, q - d * .02, q + d * .05, .07, DARK, 4)
        if closed:
            turned(bm, p - d * .50, p - d * .22, ((0, .80), (.6, .80), (1, .62)), GREY, 14)
            rod(bm, p - d * .24, p - d * .17, .16, CABIN, 10)
        return self.mark("Port", p, d, up)

    def port_tunnel(self, bm, h, sg, y, z=0.0, reach=1.0, r=1.55):
        """Collar on a short vestibule out of the hull side, so that it meets a gangway squarely."""
        p, _ = h.side(y, sg, z)
        q = Vector((p.x + sg * reach, y, z))
        rod_in = Vector((p.x - sg * 1.5, y, z))
        turned(bm, rod_in, q - Vector((sg * .5, 0, 0)), ((0, r * 1.25), (.55, r * 1.2), (.8, r), (1, r * .82)), GREY, 20, DARK)
        return self.port(bm, q, (sg, 0, 0))

    def airlock(self, h, sg, y, floor, trim, room=(2.6, 2.4), depth=None):
        """Real crew airlock in the flank: a doorway 1.2 x 2.2 m, sliding door, room, inner door and status lights.
        Returns the cutters for carve(); trim receives the frame and furniture."""
        name = self.count("Airlock")
        x = min(abs(h.side(y + dy, sg, floor + dz)[0].x - h.cx(y)) for dy in (-1.2, 1.2) for dz in (-.15, 2.35))
        out = max(abs(h.side(y + dy, sg, floor + dz)[0].x - h.cx(y)) for dy in (-1, 0, 1) for dz in (0, 1.1, 2.3)) + .18
        cx = h.cx(y)
        a, d = x - .45, depth or room[1]                            # room runs from a inward by d
        X = lambda v: cx + sg * v
        cut1, cut2 = bmesh.new(), bmesh.new()
        block(cut1, X(a - d), X(a), y - room[0] / 2, y + room[0] / 2, floor, floor + 2.5, GREY)
        block(cut2, X(a - .3), X(out + 3), y - .6, y + .6, floor + .001, floor + 2.2, DARK)
        for y0, y1, z0, z1 in ((-1.0, -.6, -.25, 2.55), (.6, 1.0, -.25, 2.55), (-.6, .6, 2.2, 2.55), (-.6, .6, -.25, 0)):
            block(trim, X(a + .02), X(out), y + y0, y + y1, floor + z0, floor + z1, TRIM)
        box(trim, T((X(a - d / 2), y, floor + .02)), (d, room[0], .04), DARK)          # grip floor
        for i in range(5):
            box(trim, T((X(a - d + (i + .5) * d / 5), y, floor + .05)), (.06, room[0] * .8, .03), METAL)
        for e in (-1, 1):                                                # benches, rail, strip lights
            yy = y + e * (room[0] / 2 - .2)
            slab(trim, T((X(a - d * .5), yy, floor + .45)), (d * .6, .36, .1), TRIM, .03)
            box(trim, T((X(a - d * .5), yy + e * .1, floor + .2)), (d * .5, .06, .4), METAL)
            box(trim, T((X(a - d * .5), y + e * (room[0] / 2 - .03), floor + 2.25)), (d * .8, .05, .10), CABIN)
            rod(trim, (X(a - .25), y + e * .9, floor + .9), (X(a - .25), y + e * .9, floor + 1.7), .03, METAL, 6)
        door = bmesh.new()
        slab(door, Matrix(), (.12, 1.34, 2.24), TRIM, .04)
        box(door, T((sg * .06, 0, .45)), (.04, .4, .4), CABIN)
        box(door, T((sg * .07, 0, -.35)), (.05, .9, .08), METAL)
        ob = part(door, name + "_Door", self.root, (X(a + .22), y, floor + 1.1))
        clip(ob, name + "_Open", "location", 1, ((0, y), (1.2, y + 1.38)))
        inner = bmesh.new()
        slab(inner, Matrix(), (.10, 1.24, 2.1), LIV, .04)
        box(inner, T((sg * .05, 0, .4)), (.04, .5, .3), CABIN)
        inner_door = ob = part(inner, name + "_Inner_Door", self.root, (X(a - d + .10), y, floor + 1.06))
        clip(ob, name + "_Inner_Open", "location", 1, ((0, y), (1.2, y + 1.3)))
        # a short lit lobby stands behind the inner door
        cut3 = bmesh.new()
        block(cut3, X(a - d - 1.5), X(a - d + .02), y - .58, y + .58, floor + .002, floor + 2.1, LIV)
        box(trim, T((X(a - d - 1.45), y, floor + 1.6)), (.05, .7, .5), CABIN)
        collision(name.replace("Airlock", "Collision_Airlock_Door"), self.root, -.06, .06, -.67, .67, -1.12, 1.12)
        for tag, mat, dy in (("Safe", GREEN, -.18), ("Unsafe", OFF, .18)):       # one lit; the game swaps the two materials
            g = bmesh.new()
            turned(g, (0, 0, 0), (sg * .1, 0, 0), ((0, .11), (1, .07)), mat, 10)
            part(g, f"{name}_Light_{tag}", self.root, (X(out - .02), y + dy, floor + 2.38))
        c = collision(name.replace("Airlock", "Collision_Airlock_Inner"), self.root, -.05, .05, -.62, .62, -1.05, 1.05)
        c.parent = inner_door
        c = bpy.data.objects[name.replace("Airlock", "Collision_Airlock_Door")]
        c.parent = bpy.data.objects[name + "_Door"]
        self.mark(name, (X(out), y, floor + 1.1), (sg, 0, 0))
        for e in (-1, 1):
            p, n = h.side(y + e * 1.5, sg, floor + 1.2)
            grab(self, trim, p, n)
        self.holes.append((h, sg, y - room[0] / 2, y + room[0] / 2, X(a - d - 1.5), floor, floor + 2.5))
        for e in (-1, 1):
            q = sorted((y + e * .6, y + e * room[0] / 2))
            collision(self.count("Collision_Jamb"), self.root, X(a), X(out - .2), *q, floor, floor + 2.5)
            collision(self.count("Collision_Jamb"), self.root, X(a - d - 1.5), X(a - d), *q, floor, floor + 2.5)
        return [cut1, cut2, cut3]

    def boat(self, bm, h, sg, y, z, l=8.0, r=1.7, mat=TRIM, sides=12):
        """Lifeboat lying half sunk in a cradle in the flank: its own part, with a hatch, windows and a small engine."""
        p, n = h.side(y, sg, z)
        t = (h.side(y + .5, sg, z)[0] - h.side(y - .5, sg, z)[0]).normalized()
        c = p - n * r * .15
        m = Matrix((t, n, t.cross(n))).transposed().to_4x4()
        g = bmesh.new()
        capsule(g, m @ Vector((-l / 2, 0, 0)), m @ Vector((l / 2, 0, 0)), r, mat, sides)
        slab(g, m @ T((0, r * .94, 0)), (1.3, .35, 1.7), GREY, .08)
        box(g, m @ T((0, r * 1.13, .3)), (.4, .06, .4), CABIN)
        for u in (-.25, .25):
            box(g, m @ T((u * l, r * .97, .1)), (l * .16, .12, .45), CABIN, False)
        for u in (-.36, .36):
            hoopring(g, (0, 0, 0), r, r, 2, ((-.15, -.05), (-.15, .06), (.15, .06), (.15, -.05)), METAL, sides, m @ T((u * l, 0, 0)) @ R(-90, "Z"))
        name = self.count("Escape")
        part(g, name.replace("Escape", "Lifeboat"), self.root, c)
        for u in (-.42, .42):                                            # cradle arms
            beam(bm, c + t * u * l - n * r * .5 + Vector((0, 0, r * 1.05)), c + t * u * l + n * r * .9 + Vector((0, 0, r * 1.05)), .3, .3, METAL)
        patch(bm, lambda a, b: h.side(y + a, sg, z + b), -l * .56, l * .56, -r * 1.25, r * 1.25, 6, 2, .04, DARK)
        self.mark(name, c + n * r * 1.15, n)

    # ---- small fittings
    def running(self, bm, port, starboard, stern):
        for ps, n, mat in ((port, (1, 0, 0), RED), (starboard, (-1, 0, 0), GREEN), (stern, (0, 1, 0), LAMP)):
            for p in ps:
                p, d = Vector(p), Vector(n)
                rod(bm, p - d * .25, p + d * .06, .22, DARK, 10)
                turned(bm, p + d * .04, p + d * .19, ((0, .15), (.6, .13), (1, .05)), mat, 10)

    def emblem(self, places, r=2.0):
        """Owner's mark on its own part, so a game can hide it: a ring round two waymarks joined by a path."""
        g = bmesh.new()
        for p, n in places:
            m = frame_on(p, n)
            for a in range(20):
                if a in (2, 12):
                    continue
                box(g, m @ R(a * 18, "Z") @ T((r * .9, 0, .05)), (r * .14, r * .285, .06), TRIM, False)
            box(g, m @ R(38, "Z") @ T((0, 0, .05)), (r * .95, r * .13, .06), TRIM)
            for s in (-1, 1):
                q = m @ R(38, "Z") @ T((s * r * .47, 0, .05))
                turned(g, q @ Vector((0, 0, -.03)), q @ Vector((0, 0, .05)), ((0, r * .2), (1, r * .2)), TRIM, 14)
        return part(g, "Emblem", self.root)

    def gun(self, bm, p, up=(0, 0, 1), aim=(0, -1, 0), s=1.0):
        """Small point-defence mount for debris: a turntable and one short emitter."""
        m = frame_on(p, up, aim)
        rod(bm, m @ Vector((0, 0, -.2)), m @ Vector((0, 0, .3 * s)), .7 * s, GREY, 12)
        slab(bm, m @ T((0, -.1 * s, .65 * s)), (.9 * s, 1.2 * s, .8 * s), LIV, .15 * s)
        a, b = m @ Vector((0, .4 * s, .7 * s)), m @ Vector((0, 1.9 * s, .7 * s))
        turned(bm, a, b, ((0, .22 * s), (.5, .13 * s), (.9, .13 * s), (.9, .2 * s), (1, .18 * s)), METAL, 8, DARK)
        self.mark("Muzzle", b, b - a)

    def dock(self, i, rest, approach, hold, fwd=(0, -1, 0), size=(8, 24, 8)):
        """Docking markers and trigger for a visiting craft."""
        for tag, p in (("Rest", rest), ("Approach", approach), ("Hold", hold)):
            self.mark(f"Dock_{i:02d}_{tag}", p, fwd)
        s = Vector(size) / 2
        r = Vector(rest)
        collision(f"Trigger_{i:02d}", self.root, r.x - s.x, r.x + s.x, r.y - s.y, r.y + s.y, r.z - s.z, r.z + s.z)


def grab(ship, bm, p, n, along=(0, 1, 0)):
    p, n, a = Vector(p), Vector(n).normalized(), Vector(along).normalized() * .35
    rod(bm, p - a + n * .18, p + a + n * .18, .04, TRIM, 5)
    for e in (-a, a):
        rod(bm, p + e - n * .1, p + e + n * .18, .05, TRIM, 4)
    ship.mark("Grab", p + n * .18, n, size=.3)


def done(ship, culture, gate, save_blend=True):
    """Paints, unwraps, counts, exports and saves a finished ship. gate is the triangle limit."""
    livery(culture)
    unwrap([o for o in ship.root.children_recursive])
    deps = bpy.context.evaluated_depsgraph_get()
    total, rows = 0, []
    for ob in ship.root.children_recursive:
        if ob.type == "MESH" and not is_helper(ob):
            ob.data.calc_loop_triangles()
            rows.append((len(ob.data.loop_triangles), ob.name))
            total += rows[-1][0]
    print(ship.name, "TRIANGLES", total, "of", gate, "|", ", ".join(f"{n} {t}" for t, n in sorted(rows, reverse=True)[:9]))
    if "noexport" not in OPT:
        export(ship.name, ship.root)
        if save_blend:
            save(ship.name)


# ---------------------------------------------------------------- shields
def shield(name, points, culture, clearance=4.6, seed=3, cell=2.4):
    """Light civilian shield: a smooth skin around a cloud of hull points, as ShieldFlow and ShieldEdge."""
    p = np.array([tuple(q) for q in points], np.float32)
    lo, hi = p.min(0) - clearance * 2.2, p.max(0) + clearance * 2.2
    dims = np.ceil((hi - lo) / cell).astype(int) + 1
    gx = [lo[i] + cell * np.arange(dims[i]) for i in range(3)]
    G = np.stack(np.meshgrid(*gx, indexing="ij"), -1).reshape(-1, 3)
    d = np.empty(len(G), np.float32)
    for i in range(0, len(G), 4000):
        q = G[i:i + 4000]
        dist = np.sqrt(((q[:, None] - p[None]) ** 2).sum(-1))
        d[i:i + 4000] = dist.min(1)
    bm = bmesh.new()
    inside = (d < clearance).reshape(dims)
    idx = {}

    def v(i, j, k):
        if (i, j, k) not in idx:
            idx[i, j, k] = bm.verts.new((lo[0] + cell * (i - .5), lo[1] + cell * (j - .5), lo[2] + cell * (k - .5)))
        return idx[i, j, k]
    for ax in range(3):
        a = np.moveaxis(inside, ax, 0)
        for s in (0, 1):
            f = a[:-1] & ~a[1:] if s == 0 else ~a[:-1] & a[1:]
            for u, b, c in zip(*np.nonzero(f)):
                quad = []
                for db, dc in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    q = [0, 0, 0]
                    o = [i for i in range(3) if i != ax]
                    q[ax], q[o[0]], q[o[1]] = u + 1, b + db, c + dc
                    quad.append(v(*map(int, q)))
                try:
                    bm.faces.new(quad)
                except ValueError:
                    pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for _ in range(14):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    me = bpy.data.meshes.new("s")
    bm.to_mesh(me)
    bm.free()
    root = empty(name)
    ob = link(bpy.data.objects.new("ShieldFlow", me), root)
    mod = ob.modifiers.new("d", "DECIMATE")
    me.calc_loop_triangles()
    mod.ratio = min(1, 1400 / max(len(me.loop_triangles), 1))
    dg = bpy.context.evaluated_depsgraph_get()
    ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.data.validate()
    ob.modifiers.clear()
    col = CULTURES[culture][3]
    pts = np.array([v.co for v in ob.data.vertices])
    size = np.ptp(pts, axis=0)
    for tag, grow in (("ShieldFlow", 1.0), ("ShieldEdge", 1.0)):
        if tag == "ShieldEdge":
            ob = link(bpy.data.objects.new(tag, ob.data.copy()), root)
            for vv in ob.data.vertices:
                vv.co += vv.normal * .15
        me = ob.data
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        n = 512
        if tag == "ShieldFlow":
            a = .02 + .16 * veils(n, n, seed, 3, .12) ** 1.4
        else:                                                         # brightest along the outline at mid height
            v_ = np.linspace(-1, 1, n)[:, None] * np.ones((1, n))
            a = .02 + .30 * np.exp(-(v_ / .16) ** 2)
        px = np.empty((n, n, 4), np.float32)
        for c in range(3):
            px[..., c] = (col[c] * .8 + .2 * a / a.max()) ** (1 / 2.2)
        px[..., 3] = a
        img = bpy.data.images.new(tag, n, n, alpha=True)
        img.pixels.foreach_set(px.ravel())
        img.file_format = "PNG"
        img.pack()
        m = material(tag, col, glow=1.6)
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = False
        me.materials.clear()
        me.materials.append(m)
        uv = (me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")).data
        zmid = pts[:, 2].mean()
        for l in me.loops:
            c = me.vertices[l.vertex_index].co
            uv[l.index].uv = ((c.y / 60, (c.z + abs(c.x)) / 40) if tag == "ShieldFlow" else
                              (c.y / size[1] + .5, .5 + .5 * max(-1, min(1, (c.z - zmid) / (size[2] / 2)))))
    print(name, "shield triangles", sum(len(o.data.polygons) for o in root.children))
    return root


# ---------------------------------------------------------------- shared larger fittings
def wheelhouse(bm, cx, y0, y1, z0, z1, w0, w1, rake, mat, brow=1.0, sill=.42, head=.90, ribs=(3, 1, 2), corner=.35, roof=TRIM, lit=CABIN, sides_to=.8):
    """Bridge house with raked windows on its front, corners and sides, under a visor brow.
    w0, w1: half widths at foot and roof; ribs: window counts on front, each corner and each side."""
    def loop(v, grow=0.0):
        z, w, f = z0 + (z1 - z0) * v, w0 + (w1 - w0) * v + grow, y0 + rake * v - grow
        c = corner * w
        return [Vector(p) for p in ((cx - w + c, f, z), (cx + w - c, f, z), (cx + w, f + c, z), (cx + w, y1 + grow * .3, z),
                                    (cx - w, y1 + grow * .3, z), (cx - w, f + c, z))]
    loft(bm, [loop(0), loop(1)], lambda i, k: mat)
    t = z1 - z0
    a, b = loop(1, brow), loop(1, brow * .55)
    up = Vector((0, 0, 1))
    loft(bm, [[p - up * t * .02 for p in b], [p + up * t * .05 for p in a], [p + up * t * .12 for p in a], [p + up * t * .20 for p in loop(1, -brow * .2)]],
         lambda i, k: DARK if i == 0 else roof)
    lo, hi = loop(sill), loop(head)
    mid = Vector((cx, (y0 + y1) / 2, 0))
    for k, count in ((0, ribs[0]), (1, ribs[1]), (5, ribs[1]), (2, ribs[2]), (4, ribs[2])):
        j = (k + 1) % 6
        n = (lo[j] - lo[k]).cross(hi[k] - lo[k]).normalized()
        c = (lo[k] + lo[j] + hi[k] + hi[j]) / 4
        if n.dot(Vector((c.x - mid.x, c.y - mid.y, 0))) < 0:
            n = -n
        s0, s1 = (0, 1) if k not in (2, 4) else ((0, sides_to) if k == 2 else (1 - sides_to, 1))
        for i in range(count):
            u = s0 + (s1 - s0) * (i + .5) / count
            p = (lo[k].lerp(lo[j], u) + hi[k].lerp(hi[j], u)) / 2
            wide = min((lo[j] - lo[k]).length, (hi[j] - hi[k]).length) * (s1 - s0) / count
            r = min(.16, wide * .1)
            pane(bm, frame_on(p + n * .02, n), wide - r * 2.6, (hi[k] - lo[k]).length - r, lit, r, DARK, .09)


def rcs_set(ship, bm, h, bow, stern, z=0.0, s=1.0, sides=(1, -1)):
    """Four clusters near each end of a hull: both flanks, roof and belly."""
    for y, way in ((bow, -1), (stern, 1)):
        for sg in sides:
            p, n = h.side(y, sg, z)
            ship.thruster(bm, p, n, [n, n * .35 + Vector((0, 0, 1)), n * .35 - Vector((0, 0, 1)), n * .45 + Vector((0, way, 0))], s)
        for sg in (1, -1):
            p, n = h.top(y, 0, sg)
            ship.thruster(bm, p, n, [n], s)


def ring_collision(ship, c, rx, rz, w, t, parts=8, n=2.0):
    """Convex pieces that follow a ring and leave its opening clear."""
    def at(a, o, y):
        co, si = math.cos(a), math.sin(a)
        return Vector(c) + Vector(((rx + o) * math.copysign(abs(co) ** (2 / n), co), y, (rz + o) * math.copysign(abs(si) ** (2 / n), si)))
    for i in range(parts):
        a0, a1 = 2 * math.pi * (i + .5) / parts, 2 * math.pi * (i + 1.5) / parts
        convex(ship.count("Collision_Coil"), ship.root, [at(a, o, y) for a in (a0, (a0 + a1) / 2, a1) for o in (-t / 2, t / 2) for y in (-w / 2, w / 2)])


def tube_collision(ship, p, q, r, tag="Engine"):
    m, l = axis_frame(p, q)
    convex(ship.count(f"Collision_{tag}"), ship.root,
           [m @ Vector((r * math.cos(a * math.pi / 5), s * l / 2, r * math.sin(a * math.pi / 5))) for a in range(10) for s in (-1, 1)])


def beam_collision(ship, p, q, w, h, tag="Strut", parent=None):
    m, l = axis_frame(p, q)
    return convex(ship.count(f"Collision_{tag}"), parent or ship.root, [m @ Vector((a * w / 2, b * l / 2, c * h / 2)) for a, b, c in CORNERS])


def window_frame(bm, m, w, h, rim, depth, mat, glass=True):
    """Open window frame seen from both sides, with its pane of glass. m has Z out; the frame spans depth either way."""
    o = [Vector((sx * (w / 2 + rim), sy * (h / 2 + rim), 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    i = [Vector((sx * w / 2, sy * h / 2, 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    z = Vector((0, 0, depth))
    rows = [[bm.verts.new(m @ (p + s)) for p in q] for q, s in ((o, -z), (o, z), (i, z), (i, -z))]
    fs = []
    for a in range(4):
        for k in range(4):
            j, b = (k + 1) % 4, (a + 1) % 4
            fs.append(bm.faces.new((rows[a][k], rows[a][j], rows[b][j], rows[b][k])))
            fs[-1].material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    if glass:
        bm.faces.new([bm.verts.new(m @ p) for p in i]).material_index = GLASS


# ---------------------------------------------------------------- other people's finished models, for pictures only
FLEET = os.path.dirname(HERE)


def bring(path, at=None, held=(), show=lambda n: True):
    """Imports a .glb (path from the fleet folder) for a picture, with the clips in held frozen at their end."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(FLEET, path))
    new = [o for o in bpy.data.objects if o not in before]
    for ob in new:
        ad = ob.animation_data
        if ad and ob.type != "ARMATURE":
            values = []
            for t in ad.nla_tracks:
                st = t.strips[0]
                if t.name in held:
                    bag = st.action.layers[0].strips[0].channelbag(st.action_slot)
                    values += [(fc.data_path, fc.array_index, fc.evaluate(st.action.frame_range[1])) for fc in bag.fcurves]
            m = ob.matrix_basis.copy()
            ob.animation_data_clear()
            ob.matrix_basis = m
            for path_, i, v in values:
                getattr(ob, path_)[i] = v
        if ob.name.startswith(("Collision", "Trigger", "Icosphere")) or not show(ob.name):
            ob.hide_render = True
    top = next(o for o in new if o.parent is None)
    if at is not None:
        top.matrix_world = at if isinstance(at, Matrix) else T(at)
    bpy.context.view_layer.update()
    return top, {o.name.split(".")[0]: o for o in new}


def person(path, clip_name, seconds, at, yaw=0.0):
    """A character from another set, held at one moment of one clip. yaw turns it from facing -Y."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(FLEET, path))
    new = [o for o in bpy.data.objects if o not in before]
    for ob in new:
        if ob.animation_data:
            for t in ob.animation_data.nla_tracks:
                t.mute = t.name != clip_name
                if not t.mute:
                    s = t.strips[0]
                    s.extrapolation = "HOLD"
                    n = s.frame_end - s.frame_start
                    s.frame_start, s.frame_end = 1 - seconds * FPS, 1 - seconds * FPS + n
            ob.animation_data.action = None
        if ob.name.startswith(("Collision", "Trigger", "Icosphere")):
            ob.hide_render = True
    tops = [o for o in new if o.parent is None and not o.name.startswith("Icosphere")]
    for top in tops:
        top.matrix_world = T(at) @ R(yaw, "Z") @ top.matrix_world
    bpy.context.view_layer.update()
    return new
