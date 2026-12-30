"""Builds a Selvane crew member of the Veiled Assembly: 1.8 m, rigged and animated.

Run:  python ../tools/run_blender.py build_character.py [view names]

Writes selvane_crew.blend, selvane_crew.glb and renders/8 to 11.
Metres, feet on the origin, facing -Y in Blender. The part above "SHARED END" (skeleton, head, hands,
weighting, clips, studio) is also used by build_eva_suit.py, build_equipment.py and build_bridge.py.
"""
import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FAST = "SHIP_FAST" in os.environ
ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.146, .006, 1.408))
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

BONES = {   # name: head, tail, parent
    "hips": ((0, 0, .96), (0, 0, 1.08), None),
    "spine": ((0, 0, 1.08), (0, 0, 1.26), "hips"),
    "chest": ((0, 0, 1.26), (0, .008, 1.48), "spine"),
    "neck": ((0, .008, 1.48), (0, .004, 1.56), "chest"),
    "head": ((0, .004, 1.56), (0, .004, 1.80), "neck"),
}
for tag, sx in (("L", 1), ("R", -1)):
    at = lambda t, sx=sx: (sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t)
    BONES[f"shoulder_{tag}"] = ((sx * .035, .005, 1.445), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(.29), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(.29), at(.56), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(.56), at(.655), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(.655), at(.70), f"hand_{tag}")
    BONES[f"fingertips_{tag}"] = (at(.70), at(.745), f"fingers_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .085, 0, .94), (sx * .092, -.004, .51), "hips")
    BONES[f"shin_{tag}"] = ((sx * .092, -.004, .51), (sx * .098, .012, .09), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .098, .012, .09), (sx * .102, -.14, .03), f"shin_{tag}")
for name, (h, t, p) in list(BONES.items()):
    BONES[name] = (Vector(h), Vector(t), p)

if "SELVANE_GUEST" not in globals():         # another build script may already have set up the scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.render.fps = 30


def pmaterial(name, color, metallic=0.0, rough=0.6, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


class Body:
    """Collects smooth lofted parts with the bones allowed to move them, then becomes a skinned mesh."""

    def __init__(self, materials):
        self.bm, self.owners, self.mats = bmesh.new(), [], materials

    def loops(self, loops, mat, bones, cap=True, closed=True, smooth=True):
        vs = [[self.bm.verts.new(p) for p in lp] for lp in loops]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:]):
            for k in range(n if closed else n - 1):
                f = self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
                f.material_index, f.smooth = mat, smooth
        if cap:
            for end in (vs[0], vs[-1]):
                f = self.bm.faces.new(end)
                f.material_index, f.smooth = mat, smooth
        self.owners.append(([v for lp in vs for v in lp], bones))

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True, sink=None):
        """Horizontal sections: z, half width, half depth, y centre. sink(x, z) can lower points, for slanted hems."""
        sink = sink or (lambda px, z: 0)
        self.loops([[Vector((x + rx * math.cos(a), yc + ry * math.sin(a), z - sink(x + rx * math.cos(a), z)))
                     for a in (2 * math.pi * k / sides for k in range(sides))] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)

    def tube(self, origin, direction, rows, mat, bones, wide=Y, sides=20, per=3, cap=True):
        """rows: distance, radius along `wide`, radius across it."""
        d = direction.normalized()
        v = d.cross(wide).normalized()
        self.loops([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
                     for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones, cap)

    def blob(self, center, size, mat, bones, rot=None, u=20, v=12):
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=m)
        for f in {f for w in geo["verts"] for f in w.link_faces}:
            f.material_index, f.smooth = mat, True
        self.owners.append((geo["verts"], bones))

    def block(self, matrix, size, mat, bones, bevel=.18):
        """A box with cut corners. bevel is a share of the smallest side."""
        sx, sy, sz = (s / 2 for s in size)
        c = min(size) * bevel
        ring = lambda ix, iy, z: [matrix @ Vector(p) for p in ((-ix + c, -iy, z), (ix - c, -iy, z), (ix, -iy + c, z), (ix, iy - c, z),
                                                               (ix - c, iy, z), (-ix + c, iy, z), (-ix, iy - c, z), (-ix, -iy + c, z))]
        self.loops([ring(sx - c, sy - c, -sz), ring(sx, sy, -sz + c), ring(sx, sy, sz - c), ring(sx - c, sy - c, sz)], mat, bones, smooth=False)

    def skin(self, name, rig, tweak=None):
        """Mesh, weights and UVs. Returns the skinned object."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.verts.index_update()
        groups = {}
        for verts, bones in self.owners:
            for v in verts:
                w = {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
                if tweak:
                    tweak(v.co, bones, w)
                top = sorted(w.items(), key=lambda i: -i[1])[:4]
                total = sum(x for _, x in top)
                for b, x in top:
                    if x / total > .01:
                        groups.setdefault(b, []).append((v.index, x / total))
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.set_sharp_from_angle(angle=math.radians(42))
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        for b, items in groups.items():
            g = ob.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.material_slot_remove_unused()
        ob.parent = rig
        ob.modifiers.new("Armature", "ARMATURE").object = rig
        return ob


def distance(p, a, b):
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return (p - (a + ab * t)).length


def catmull(rows, per):
    out = []
    ext = lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def at_z(rows, z):
    fine = catmull(rows, 12)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def surf(rows, z, ang, grow=0.0):
    _, rx, ry, yc = at_z(rows, z)
    return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


lerp = lambda a, b, u: a + (b - a) * u
side = lambda v, sx: Vector((sx * v.x, v.y, v.z))
TOOLS = os.path.join(HERE, "..", "tools")
sys.path.insert(0, TOOLS)
from face_species import TONES, dressed
from head_model import attach, build as build_head, colors, palette

skin_of = lambda tone: tuple(TONES["selvane"][tone][0])
CROWN, CHIN = 1.828, 1.556                    # top of the hair and point of the chin, in metres


def selvane_face(rig, tone, change=None, name="SelvaneHead", crown=CROWN, chin=CHIN, y=.004, sink=.05, hair=None):
    """The species' shared talking head, fitted to this skeleton. change: small differences for one person."""
    spec = dressed("selvane", tone, hair)
    spec["head"] = dict(spec["head"])
    for k, v in (change or {}).items():
        old = spec["head"].get(k)
        spec["head"][k] = {**old, **v} if isinstance(v, dict) and isinstance(old, dict) else v
    half = spec["head"]["height"]
    size = (crown - chin) / (2 * half)
    collar = rig.data.bones["neck"].head_local.z - sink
    ob = build_head("selvane", spec, floor=-(chin + half * size - collar) / size)
    attach(ob, rig, crown, chin, y=y)
    ob.name = ob.data.name = name
    ob.data.materials[0].name = "Selvane face"
    for t in ob.data.shape_keys.animation_data.nla_tracks:
        t.mute = True
    return ob


def export_tones(path):
    """Beside a character: every skin tone of the species as a face picture, with the matching hand and hair colors."""
    base = os.path.join(HERE, os.path.splitext(path)[0])
    folder, info = base + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["selvane"]:
        d = dressed("selvane", t)
        m, _ = palette("tones", colors(d), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        bpy.data.materials.remove(m)
        info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in d["skin"]], hair_linear=[round(c, 4) for c in d["hair"]])
    with open(base + ".tones.json", "w", encoding="utf8") as f:
        json.dump(info, f, indent=1)


def selvane_hand(b, tag, sx, skin, fat=0.0):
    d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
    hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingertips_{tag}"]
    b.tube(o, d, [(.545, .021 + fat, .017 + fat), (.575, .026 + fat, .016 + fat), (.61, .036 + fat, .0145 + fat), (.645, .037 + fat, .013 + fat), (.668, .034 + fat, .010 + fat)], skin, hand)
    for i, length in enumerate((.072, .084, .080, .062)):
        base = o + d * .655 + Vector((0, -.027 + i * .018, 0))
        fan = (d + Vector((0, (i - 1.5) * .035, 0))).normalized()
        r = .0084 + fat * .8
        b.tube(base, fan, [(0, r, r), (length * .3, r, r), (length * .5, r * .95, r * .95), (length * .7, r * .9, r * .9), (length * .92, r * .75, r * .75), (length, r * .3, r * .3)],
               skin, fingers, sides=12)
    b.tube(o + d * .585 + Vector((0, -.022, 0)), (d + Vector((0, -.75, 0))).normalized(),
           [(0, .012 + fat, .012 + fat), (.03, .0105 + fat, .010 + fat), (.058, .009 + fat, .0085 + fat), (.068, .004, .004)], skin, hand,
           wide=Y.cross(d).normalized(), sides=12)


def make_rig(name):
    rig = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (h, t, parent) in BONES.items():
        eb = rig.data.edit_bones.new(n)
        eb.head, eb.tail = h, t
        if parent:
            eb.parent = rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.animation_data_create()
    return rig


def bone_empty(rig, name, bone, matrix, size=.05):
    """An empty that follows a bone; matrix is its place in the rest pose."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.empty_display_size = size
    e.empty_display_type = "ARROWS"
    e.parent, e.parent_type, e.parent_bone = rig, "BONE", bone
    bpy.context.view_layer.update()
    e.matrix_world = rig.matrix_world @ matrix
    return e


def hand_empties(rig):
    """Hand_R and Hand_L sit in the closed palm: -Y points along the forearm, +Z towards the thumb."""
    out = []
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
        palm = Vector((-sx * .766, 0, -.643))
        y, z = -d, -Y
        m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
        m.translation = o + d * .640 + palm * .034
        out.append(bone_empty(rig, f"Hand_{tag}", f"hand_{tag}", m))
    return out


def pose(rig, turns, frame=None, shift=(0, 0, 0), only=None, skip=()):
    """turns: bone -> [(world axis, degrees), ...] measured from the rest pose. shift moves the hips, in world axes."""
    for pb in rig.pose.bones:
        if pb.name in skip or only and pb.name not in only:
            continue
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        for axis, deg in turns.get(pb.name, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    if only:
        return
    hips = rig.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ Vector(shift)
    if frame is not None:
        hips.keyframe_insert("location", frame=frame)


def clip_track(rig, name, frames, only=None, skip=()):
    """frames: (frame, turns, hips shift). Stores the clip as a muted NLA track, for all bones or only some."""
    rig.animation_data.action = bpy.data.actions.new(name)
    for f, turns, shift in frames:
        pose(rig, turns, f, shift, only, skip)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    rig.animation_data.action = None
    return act, slot


def play(rig, clip_, frame):
    rig.animation_data.action, rig.animation_data.action_slot = clip_
    bpy.context.scene.frame_set(frame)


def stand(breath=0.0, look=0.0):
    return {"upper_arm_L": [(Y, 33 - breath)], "upper_arm_R": [(Y, -33 + breath)], "forearm_L": [(X, -12)], "forearm_R": [(X, -12)],
            "fingers_L": [(Y, 12)], "fingers_R": [(Y, -12)], "fingertips_L": [(Y, 12)], "fingertips_R": [(Y, -12)],
            "chest": [(X, breath * .8)], "head": [(X, -breath * .6), (Z, look)]}


def merged(base, **more):
    return {**base, **more}


STILL = (0, 0, 0)
SEAT_DROP = -.42                             # hips in the Seated clip; chairs put their cushion top .43 m above the feet


def sit(breath=0.0, reach=0.0, look=0.0):
    p = {"chest": [(X, breath * .8)], "head": [(X, 4 - breath * .6), (Z, look)]}
    for tag, sx in (("L", 1), ("R", -1)):
        p[f"thigh_{tag}"] = [(X, -86), (Z, sx * 4)]
        p[f"shin_{tag}"] = [(X, 86)]
        p[f"upper_arm_{tag}"] = [(Y, sx * 36), (X, -24 - reach * sx)]
        p[f"forearm_{tag}"] = [(X, -58 + reach * sx)]
        p[f"hand_{tag}"] = [(Z, -sx * 6)]
        p[f"fingers_{tag}"] = [(Y, sx * 10)]
    return p


def fist(tag, sx, close):
    return {f"fingers_{tag}": [(Y, sx * 78 * close)], f"fingertips_{tag}": [(Y, sx * 80 * close)]}


def studio(frame=(900, 1200)):
    """A plain mid-gray floor, a warm key from the upper left, a soft front fill and a cool rim."""
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.30, .30, .31, 1)
    for loc, energy, size, color in (((-1.9, -3.0, 2.7), 210, 1.4, (1, .92, .84)), ((1.6, -3.4, 1.7), 90, 2.4, (.72, .78, 1)),
                                     ((1.4, 2.6, 2.6), 220, 1.0, (.62, .74, 1)), ((-1.8, 2.2, 1.5), 80, 1.0, (1, .55, .74))):
        d = bpy.data.lights.new("Area", "AREA")
        d.energy, d.size, d.color = energy, size, color
        o = bpy.data.objects.new("Area", d)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, 1.1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)
    # one seamless sweep: a flat floor that curves up into the wall all round, partly self-lit so it never falls into black
    rings, sides_ = [(0.0, 0.0), (6.0, 0.0), (7.2, .12), (8.6, .62), (9.8, 1.7), (10.6, 3.2), (11.0, 5.5), (11.0, 16.0)], 64
    vs = [(r_ * math.cos(t), r_ * math.sin(t), z_) for r_, z_ in rings[1:] for t in (math.tau * i / sides_ for i in range(sides_))]
    fs = [tuple(range(sides_))] + [(k * sides_ + i, k * sides_ + (i + 1) % sides_, (k + 1) * sides_ + (i + 1) % sides_, (k + 1) * sides_ + i) for k in range(len(rings) - 2) for i in range(sides_)]
    me = bpy.data.meshes.new("StudioFloor")
    me.from_pydata(vs, [], fs)
    me.polygons.foreach_set("use_smooth", [i > 0 for i in range(len(fs))])
    m_ = pmaterial("Studio floor", (.16, .16, .163), 0, .8)
    glow_ = m_.node_tree.nodes["Principled BSDF"]
    glow_.inputs["Emission Color"].default_value, glow_.inputs["Emission Strength"].default_value = (.165, .165, .17, 1), 1.0
    me.materials.append(m_)
    bpy.context.collection.objects.link(bpy.data.objects.new("StudioFloor", me))
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if FAST else 48
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -.45               # keeps the lighter skin tones from washing out
    scene.render.resolution_x, scene.render.resolution_y = frame
    scene.render.resolution_percentage = 50 if FAST else 100
    return cam


def picture(cam, name, loc, target, lens):
    wanted_ = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if wanted_ and name not in wanted_:
        return
    cam.location, cam.data.lens = loc, lens
    cam.data.clip_start = .02
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(os.environ["TEMP"] if name.startswith("test") else HERE + "/renders", name + ".png")
    bpy.ops.render.render(write_still=True)


def export_character(path, objects, rig):
    faces = [t for ob in objects if ob.type == "MESH" and ob.data.shape_keys for t in ob.data.shape_keys.animation_data.nla_tracks]
    for t in [*rig.animation_data.nla_tracks, *faces]:
        t.mute = False
    pose(rig, {})
    bpy.ops.object.select_all(action="DESELECT")
    hidden = [ob for ob in objects if ob.hide_render]
    for ob in objects:
        ob.hide_render = False
        ob.select_set(True)
    path = os.path.join(HERE, path)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_morph=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS")
    for ob in hidden:
        ob.hide_render = True
    for t in [*rig.animation_data.nla_tracks, *faces]:
        t.mute = True
    only_own_channels(path)


def only_own_channels(path):
    """The exporter writes everything into every clip. Afterwards the face clips move only the face, Visor_Close only the
    sun shield, and body clips neither, so a game can play them on top of each other."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20:20 + n])
    kind = lambda c: "face" if c["target"]["path"] == "weights" else "visor" if j["nodes"][c["target"]["node"]]["name"] == "sunshield" else "body"
    for a in j.get("animations", ()):
        want = dict(Mouth_Talk="face", Blink="face", Visor_Close="visor").get(a["name"], "body")
        a["channels"] = [c for c in a["channels"] if kind(c) == want]
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][k] for k in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
        print("CLIP", a["name"], want, "channels", len(a["channels"]))
    head = json.dumps(j, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    rest = raw[20 + n:]
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(head) + len(rest)) + struct.pack("<II", len(head), 0x4E4F534A) + head + rest)


def triangles(objects):
    n = 0
    for ob in objects:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


# half width and depth of the uniform; also the reference body for the suit
TORSO = [(.76, .188, .142, .005), (.86, .176, .132, .004), (.97, .160, .120, .002), (1.06, .143, .106, 0),
         (1.12, .136, .100, 0), (1.22, .146, .108, -.002), (1.32, .160, .115, -.002), (1.40, .160, .106, .002),
         (1.445, .136, .088, .008), (1.485, .080, .068, .012), (1.51, .056, .058, .012)]
# ======================== SHARED END ========================
CLOTH = [pmaterial("Selvane skin", skin_of("violet"), 0, .6), pmaterial("Jacket plum", (.105, .034, .092), 0, .8), pmaterial("Uniform black violet", (.024, .019, .036), 0, .8),
         pmaterial("Boots", (.013, .011, .018), .1, .5), pmaterial("Seam light", (1.0, .07, .36), 0, .5, 1.8), pmaterial("Dull silver", (.40, .39, .43), .92, .36)]
SKIN, PLUM_, BLACK_, BOOT, SEAM, METAL = range(6)
b = Body(CLOTH)
TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
slant = lambda x, z: .075 * (x / .19) * min(max((1.02 - z) / .26, 0), 1)       # the hem hangs lower on the left
b.stack(TORSO, BLACK_, TRUNK, sides=44, per=4, sink=slant)


def seam_angle(z):
    """The closing edge runs from the left of the throat across to the right hip."""
    u = min(max((1.49 - z) / .73, 0), 1)
    return math.radians(lerp(302, 224, u ** .85))


def wrap(z, ang, grow):
    p = surf(TORSO, z, ang, grow)
    p.z -= slant(p.x, z)
    return p


zs = [lerp(.752, 1.500, i / 32) for i in range(33)]
loops = []
for z in zs:                                 # outer plum panel, lapped over the black one from the seam round the left side to the back
    a0, a1 = seam_angle(z), math.radians(360 + 118)
    row = [wrap(z, a0, -.004)] + [wrap(z, lerp(a0, a1, k / 30), .0065) for k in range(31)] + [wrap(z, a1, -.004)]
    loops.append(row)
tucked = [wrap(zs[-1], a, -.014) for a in [seam_angle(zs[-1])] + [lerp(seam_angle(zs[-1]), math.radians(478), k / 30) for k in range(31)] + [math.radians(478)]]
b.loops([[p + Vector((0, 0, .001)) for p in loops[0]]] + loops + [tucked], PLUM_, TRUNK, cap=False, closed=False)     # the top edge turns in behind the collar
b.loops([[wrap(z, seam_angle(z) - .024, -.002), wrap(z, seam_angle(z) - .024, .0070), wrap(z, seam_angle(z) + .012, .0085), wrap(z, seam_angle(z) + .012, -.002)] for z in zs],
        SEAM, TRUNK)
a0 = math.radians(118)                       # plain back seam where the panel ends
b.loops([[wrap(z, a0 - .02, -.002), wrap(z, a0 - .02, .0085), wrap(z, a0 + .03, .0070), wrap(z, a0 + .03, -.002)] for z in zs], PLUM_, TRUNK)
for grow, m in ((0, BLACK_),):               # high collar, taller on the left, open at the seam side
    loops = []
    for h, g in ((-.35, .011), (0, .0135), (.22, .013), (.5, .008), (1, .010), (1, .003), (.3, .000)):
        lp = []
        for k in range(48):
            a = 2 * math.pi * k / 48
            top = 1.541 + .020 * math.cos(a) + .010 * math.sin(a)
            r = .056 + g
            lp.append(Vector((r * math.cos(a), .010 + r * 1.06 * math.sin(a), lerp(1.488, top, h))))
        loops.append(lp)
    b.loops(loops, PLUM_, ["chest", "neck"], cap=False)

for tag, sx in (("L", 1), ("R", -1)):
    d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
    sleeve = PLUM_ if sx > 0 else BLACK_             # one sleeve belongs to each half of the jacket
    b.tube(o, d, [(-.048, .020, .018), (-.030, .040, .034), (0, .051, .045), (.05, .052, .047), (.14, .046, .043),
                  (.24, .041, .040), (.29, .040, .039), (.35, .041, .038), (.47, .034, .032), (.555, .031, .028)],
           sleeve, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], per=4)
    b.tube(o, d, [(.525, .0335, .0305), (.527, .0355, .0325), (.556, .0345, .0315), (.559, .030, .027)], BLACK_ if sx > 0 else PLUM_, [f"forearm_{tag}"], per=1)
    selvane_hand(b, tag, sx, SKIN)
    b.stack([(.27, .042, .046, .010), (.40, .050, .055, .004), (.51, .051, .056, -.002), (.65, .061, .068, 0),
             (.80, .068, .080, .002), (.95, .052, .078, .002)], BLACK_, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .092, sides=24, per=5)
    b.stack([(0, .041, .118, -.043), (.012, .044, .123, -.043), (.030, .044, .122, -.042), (.055, .042, .106, -.032),
             (.080, .040, .078, -.012), (.110, .041, .056, .008), (.170, .043, .050, .012), (.27, .052, .057, .009),
             (.36, .056, .062, .004), (.385, .057, .063, .003)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .098, sides=28)
# affiliation mark on the left chest: one facet, folded in two
for pts in (((0, .020), (.011, .002), (0, -.020)), ((-.004, .016), (-.004, -.016), (-.013, .002))):
    lay = lambda g: [surf(TORSO, 1.345 + v, math.radians(306) + u / .15, g) for u, v in pts]
    b.loops([lay(.004), lay(.0100)], METAL, ["chest"], smooth=False)


def skirt(co, bones, w):
    if "thigh_L" in bones and "hips" in bones:       # the jacket hem follows the legs only a little
        pull = min(max((.95 - co.z) / .19, 0), 1) * (.9 if co.y < 0 else .5)
        for n in ("thigh_L", "thigh_R"):
            w[n] *= pull


rig = make_rig("SelvaneRig")
body = b.skin("SelvaneCrew", rig, skirt)
face = selvane_face(rig, "violet")
rank = []
for i in range(3):                           # one to three cuff bars show rank; hide some to lower it
    r = Body(CLOTH)
    d, o = side(ARM_DIR, 1), side(SHOULDER, 1)
    out = d.cross(Y).normalized() * (1 if d.cross(Y).z > 0 else -1)
    rows = []
    for k in range(9):
        a = math.radians(-38 + 76 * k / 8)
        rows.append([o + d * (.512 - i * .016 + t) + Y * ((.0335 + g) * math.sin(a)) + out * ((.0310 + g) * math.cos(a))
                     for t, g in ((-.003, -.002), (-.003, .003), (.003, .003), (.003, -.002))])
    r.loops(rows, METAL, ["forearm_L"])
    rank.append(r.skin(f"RankBar_{i + 1}", rig))
HANDS = hand_empties(rig)

idle = clip_track(rig, "Idle", [(1, stand(), STILL), (31, stand(1.4, 3), STILL), (61, stand(0, 0), STILL), (91, stand(1.4, -4), STILL), (121, stand(), STILL)])


def offer(close, up=1.0):
    """The Assembly's greeting: an open hand, then closed on what it holds. I know something. You may ask."""
    p = stand(1)
    p.update({"upper_arm_R": [(Y, lerp(-33, -12, up)), (X, -34 * up)], "forearm_R": [(X, lerp(-12, -92, up)), (Z, 14 * up)],
              "hand_R": [(X, -10 * up)], "head": [(X, 5 * close), (Z, -5 * up)]})
    p.update(fist("R", -1, .12 + .72 * close))
    return p


greeting = clip_track(rig, "Greeting", [(1, stand(), STILL), (22, offer(0), STILL), (44, offer(0), STILL), (66, offer(1), STILL), (84, offer(1), STILL), (112, stand(), STILL)])
seated = clip_track(rig, "Seated", [(f, sit(br, re, lk), (0, 0, SEAT_DROP)) for f, br, re, lk in ((1, 0, 0, 0), (31, 1.2, 3, 4), (61, 0, 0, 0), (91, 1.2, -3, -5), (121, 0, 0, 0))])
scene.frame_start, scene.frame_end = 1, 121
CREW = [rig, body, face, *rank, *HANDS]
export_character("selvane_crew.glb", CREW, rig)
export_tones("selvane_crew.glb")
print("TRIANGLES", triangles(CREW), "height", round(max(v.co.z for v in face.data.vertices), 3), "influences", max(len(v.groups) for v in body.data.vertices))
cam = studio()
play(rig, idle, 1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "selvane_crew.blend"))
picture(cam, "8_crew_front", (-1.0, -4.4, 1.25), (0, 0, .905), 74)
picture(cam, "9_crew_back", (1.4, 4.2, 1.35), (0, 0, .905), 73)
picture(cam, "10_crew_face", (-.34, -1.25, 1.70), (0, 0, 1.655), 95)
play(rig, greeting, 75)
picture(cam, "11_crew_greeting", (-1.0, -4.4, 1.30), (0, 0, .905), 74)
play(rig, seated, 1)
picture(cam, "test_seated", (-2.6, -3.0, 1.2), (0, -.2, .7), 80)
print("BUILD OK")
