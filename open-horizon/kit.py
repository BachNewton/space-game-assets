"""Shared toolkit for the Concord of Harbors assets: palette, mesh helpers,
clips, docking markers, collision meshes, glTF export and the render stage.
Each build_*.py beside this file imports it."""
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


WHITE, SHELL, GOLD, TAN, DARK, GLASS, LEAF, CABIN, DRIVE, RED, GREEN, STERN = range(12)
BRONZE = SHELL
PALETTE = [
    ("Warm white hull", (.88, .775, .60), dict(metallic=.2, rough=.42)),
    ("Bare alloy", (.52, .48, .42), dict(metallic=.90, rough=.40)),
    ("Marigold marking", (.80, .33, .03), dict(metallic=.2, rough=.42)),
    ("Tan hull", (.37, .255, .15), dict(metallic=.25, rough=.50)),
    ("Dark recess", (.028, .026, .025), dict(metallic=.4, rough=.35)),
    ("Armored glazing", (.70, .86, .80), dict(rough=.06, alpha=.13)),
    ("Crop green", (.075, .25, .035), dict(rough=.75)),
    ("Cabin light", (1, .72, .42), dict(glow=1.35)),
    ("Amber drive light", (1, .30, .0), dict(glow=1.45)),
    ("Port running light", (1, .03, .02), dict(glow=3.0)),
    ("Starboard running light", (.03, 1, .12), dict(glow=2.5)),
    ("Stern running light", (1, .97, .92), dict(glow=2.5)),
]
MATS = []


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


def finish(bm, name, parent, bevel=0.0, loc=(0, 0, 0), segments=1):
    ob = link(bpy.data.objects.new(name, make_mesh(bm, name)), parent)
    ob.location = loc
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, segments, "ANGLE"
    return ob


def soften(ob, angle=35):
    """Smooth shading with hard edges kept above the given angle."""
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.modifiers.new("Edge split", "EDGE_SPLIT").split_angle = rad(angle)
    return ob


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


def nozzle(bm, p, d, s):
    """Small bell nozzle at p, exhausting along d. Returns the exit point."""
    p, d = Vector(p), Vector(d).normalized()
    q = p + d * .55 * s
    turned(bm, p, q, ((0, .10 * s), (.3, .13 * s), (1, .25 * s)), TAN, 8, DARK)
    return q


def dish(bm, at, aim, r):
    """High-gain antenna: shallow reflector with a feed on three struts."""
    at, aim = Vector(at), Vector(aim).normalized()
    turned(bm, at, at + aim * r * .5, ((0, r * .15), (.35, r * .62), (.95, r), (1, r), (.45, r * .60), (.2, r * .1)), WHITE, 20)
    tip = at + aim * r * .95
    m, _ = axis_frame(at, at + aim)
    for a in range(3):
        e = (m @ R(a * 120, "Y")).to_3x3()
        rod(bm, at + e @ Vector((r * .7, r * .24, 0)), tip, .04, SHELL, 5)
    rod(bm, tip - aim * .18, tip + aim * .14, .14, DARK)


def blob(bm, at, r, detail, squash=1.0, mat=LEAF):
    geo = bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r, matrix=T(at))
    for v in geo["verts"]:
        d = v.co - Vector(at)
        d.z *= squash
        v.co = Vector(at) + d * random.uniform(.82, 1.15)
        for f in v.link_faces:
            f.material_index = mat


def tree(bm, x, y, z, height):
    box(bm, T((x, y, z + height * .3)), (.14, .14, height * .6), TAN)
    blob(bm, (x, y, z + height * .70), height * .27, 2, .9)
    blob(bm, (x + .35, y - .3, z + height * .50), height * .18, 1, .8)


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
        setattr(ob, path, value)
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
        self.sun((.34, .70, -.62), 4.9, (1, .90, .74))               # key from the upper left of the hero view
        self.sun((-.72, -.62, -.10), 1.15, (.70, .82, 1))             # cool rim from behind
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


def docking_collar(bm, p, d):
    """Shared universal collar: 2.4 m across, 1.6 m clear opening, 12 bolts. p is the mating face, d points out."""
    p, d = Vector(p), Vector(d).normalized()
    ring(bm, p, d, ((-.55, 1.2), (-.06, 1.2), (0, 1.14), (0, .86), (-.06, .8), (-.55, .8)), (SHELL, SHELL, SHELL, SHELL, GOLD, SHELL), 20)
    m, _ = axis_frame(p, p + d)
    e = m.to_3x3()
    for i in range(12):
        a = 2 * math.pi * (i + .5) / 12
        q = p + e @ Vector((math.cos(a), 0, math.sin(a)))
        rod(bm, q - d * .02, q + d * .05, .07, DARK, 4)
    turned(bm, p - d * .50, p - d * .22, ((0, .80), (.6, .80), (1, .62)), TAN, 14)      # pressure hatch set inside the ring
    rod(bm, p - d * .24, p - d * .17, .16, CABIN, 10)


def running_light(bm, p, n, mat, s=.3):
    """Shared running light: a 0.3 m lens on a dark base, standing on the surface at p."""
    p, n = Vector(p), Vector(n).normalized()
    rod(bm, p - n * .08, p + n * .06, s * .72, DARK, 10)
    turned(bm, p + n * .04, p + n * (.04 + s * .5), ((0, s * .5), (.6, s * .42), (1, s * .15)), mat, 10)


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


def skin_patch(bm, surface, a0, a1, b0, b1, na, nb, t0, t1, mat):
    """Curved plate on surface(a, b) -> (point, normal), from depth t0 to t1 along the normal."""
    def sheet(t):
        out = []
        for i in range(na + 1):
            row = []
            for j in range(nb + 1):
                p, n = surface(a0 + (a1 - a0) * i / na, b0 + (b1 - b0) * j / nb)
                row.append(bm.verts.new(p + n * t))
            out.append(row)
        return out
    lo, hi = sheet(t0), sheet(t1)
    faces = []
    for i in range(na):
        for j in range(nb):
            faces.append(bm.faces.new((hi[i][j], hi[i + 1][j], hi[i + 1][j + 1], hi[i][j + 1])))
            faces.append(bm.faces.new((lo[i][j], lo[i][j + 1], lo[i + 1][j + 1], lo[i + 1][j])))
    rim = [(i, 0) for i in range(na)] + [(na, j) for j in range(nb)] + [(i, nb) for i in range(na, 0, -1)] + [(0, j) for j in range(nb, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        faces.append(bm.faces.new((lo[i][j], lo[k][l], hi[k][l], hi[i][j])))
    for f in faces:
        f.material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=faces)


# ---------------------------------------------------------------- the bridge's windscreen, shared by the hull and the room behind it
BRIDGE_DR = curve([(-57.2, 2.25), (-54, 2.75), (-48, 3.25), (-42, 3.4), (-36, 3.8), (-20, 4.8), (-3, 5.2), (10, 5.0), (24, 3.8), (36, 2.5), (48, 1.3)])
BRIDGE_Y, BRIDGE_SILL, BRIDGE_POSTS = 50.5, .17, (-1.22, 0, 1.22)    # the room's origin aft of the bow, sill height, posts across


def windscreen(bm, glass, r, up, y, pane, m=None):
    """Raked wheelhouse window across the front of the bridge arch, in the room's axes. r, up: the arch at its end, y."""
    m = m or Matrix()
    top = r + up
    crown = lambda x: math.sqrt(max(1 - (x / r) ** 2, 0)) * top
    lean = lambda z: y - .38 * (top - z)
    P = lambda x, z, d=0.0: m @ Vector((x, lean(z) + d, z))
    rim = [(r * math.cos(math.pi * i / 20), top * math.sin(math.pi * i / 20)) for i in range(21)]
    loft(bm, [[m @ Vector((x * a, q, z * a)) for a, q in ((.985, y + .06), (1.07, y + .06), (1.07, lean(z) - .10), (.985, lean(z) - .10))] for x, z in rim], lambda i, k: WHITE)
    loft(bm, [[P(s * r * 1.03, BRIDGE_SILL + a, d) for a, d in ((-.10, -.12), (.02, -.12), (.02, .12), (-.10, .12))] for s in (-1, 1)], lambda i, k: WHITE)
    for x in BRIDGE_POSTS:
        z0, z1 = BRIDGE_SILL, crown(x) + .02
        loft(bm, [[P(x + a, z, d) for a, d in ((-.045, -.08), (.045, -.08), (.045, .08), (-.045, .08))] for z in (z0, z1)], lambda i, k: WHITE)
    edges = [-r * .985, *BRIDGE_POSTS, r * .985]
    for x0, x1 in zip(edges, edges[1:]):
        pts = [(x0, BRIDGE_SILL), (x1, BRIDGE_SILL)] + [(x1 + (x0 - x1) * i / 6, max(crown(x1 + (x0 - x1) * i / 6), BRIDGE_SILL + .02)) for i in range(7)]
        loft(glass, [[P(x, z, d) for x, z in pts] for d in (-.03, .02)], lambda i, k: pane)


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


def energy(name, alpha, glow, low=(1, .20, .0), high=(1, .50, .10)):
    """Amber energy material whose color and opacity follow alpha (rows by columns). Returns its slot."""
    a = np.clip(alpha, 0, 1).astype(np.float32)
    h, w = a.shape
    px = np.empty((h, w, 4), np.float32)
    for c in range(3):
        px[..., c] = low[c] + (high[c] - low[c]) * a ** 1.3
    px[..., :3] = np.where(px[..., :3] <= .0031308, px[..., :3] * 12.92, 1.055 * np.maximum(px[..., :3], 1e-6) ** (1 / 2.4) - .055)
    px[..., 3] = a
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (1, .3, 0), glow=glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    MATS.append(m)
    return len(MATS) - 1


def bay_field(name, parent, outline, thickness=0.0):
    """Air-retaining force field: one sheet across an opening, clear in the middle and bright at its rim."""
    n = 256
    gy, gx = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, 2 * n), indexing="ij")
    edge = np.minimum((1 - np.abs(gx)) * 2, 1 - np.abs(gy))
    slot = energy("Bay force field", .004 + .020 * veils(n, 2 * n, 5) + .60 * np.exp(-edge / .035), 1.4)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    x0, x1 = min(p.x for p in outline), max(p.x for p in outline)
    z0, z1 = min(p.z for p in outline), max(p.z for p in outline)
    f = bm.faces.new([bm.verts.new(p) for p in outline])
    f.material_index = slot
    for loop in f.loops:
        c = loop.vert.co
        loop[uv].uv = ((c.x - x0) / (x1 - x0), (c.z - z0) / (z1 - z0))
    ob = finish(bm, name, parent)
    ob["keep_uv"] = True
    return ob


# ---------------------------------------------------------------- spacewalk fittings
def handrail(bm, line, normal, height=1.0, step=3.0, r=.05):
    """One-metre handrail over a polyline of surface points, standing along normal."""
    n = Vector(normal).normalized() * height
    line = [Vector(p) for p in line]
    for a, b in zip(line, line[1:]):
        rod(bm, a + n, b + n, r, GOLD, 4)
        count = max(int((b - a).length / step), 1)
        for i in range(count):
            p = a.lerp(b, i / count)
            rod(bm, p - n * .1, p + n, r * .9, SHELL, 4)
    rod(bm, line[-1] - n * .1, line[-1] + n, r * .9, SHELL, 4)


def grab_handle(bm, p, n, along, w=.7):
    """D-shaped hold standing 0.18 m off the surface."""
    p, n, a = Vector(p), Vector(n).normalized(), Vector(along).normalized() * w / 2
    rod(bm, p - a + n * .18, p + a + n * .18, .04, GOLD, 4)
    for e in (-a, a):
        rod(bm, p + e - n * .1, p + e + n * .18, .05, GOLD, 4)


# ---------------------------------------------------------------- finished assets as props in a render
def bring(name, at=None, held=()):
    """Imports name.glb for a render or a fit check, with the clips in held frozen at their end. Never exported.
    Returns the root and a dictionary of its objects by the name they have in the file."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, name + ".glb"))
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
            for path, i, v in values:
                getattr(ob, path)[i] = v
        if is_helper(ob):
            ob.hide_render = True
    top = next(o for o in new if o.parent is None)
    if at is not None:
        top.matrix_world = at if isinstance(at, Matrix) else T(at)
    bpy.context.view_layer.update()
    return top, {o.name.split(".")[0]: o for o in new}


def solid(objects):
    """World-space BVH and points of the visible meshes, for fit checks."""
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()
    vs, fs = [], []
    for ob in objects:
        if ob.type == "MESH" and not is_helper(ob):
            e = ob.evaluated_get(deps)
            me = e.to_mesh()
            n = len(vs)
            vs += [ob.matrix_world @ v.co for v in me.vertices]
            fs += [[n + i for i in p.vertices] for p in me.polygons]
            e.to_mesh_clear()
    return BVHTree.FromPolygons(vs, fs), vs
