"""Builds one adult Amarit, 1.65 m tall, crew of the Lamp Unbroken: rigged and animated.

Run:  python ../tools/run_blender.py build_character.py [--views 8,10 --draft]

Then: python ../tools/run_blender.py ../tools/movement.py amarit_crew.glb amarit_crew.glb movement-settings.json

Writes amarit_crew.blend, amarit_crew.glb, the skin tones and renders/8 to 11. The head, its 27 morph targets and the clips
Mouth_Talk and Blink come from ../tools/head_model.py. Skin tone: swap the face picture and set the Skin material's color.
Clips: Idle and Seated loop, Greeting plays once. Hand_R and Hand_L are empties in the palms: put a prop's
Grip_Main on them (-Y is the prop's forward, +Z its up). Seated fits a seat 0.40 m high.
Metres, feet on the origin, facing -Y in Blender (+Z forward in glTF).
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
from face_species import TONES, dressed
from head_model import attach, build, colors, palette

TONE, FACE, HAIR_COLOR, SCALE = "gold", {}, None, 1.0        # one person: skin tone, small changes to the species' face, hair, size
VIEWS = sys.argv[sys.argv.index("--views") + 1].split(",") if "--views" in sys.argv else None
DRAFT = "--draft" in sys.argv
TAU = math.tau
ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.146, .005, 1.283))
UPPER, FORE = .262, .285                         # long forearms are the clearest Amarit trait
WRIST = UPPER + FORE

# Horizontal sections: z, half width, half depth, y centre
TORSO = [(.735, .186, .142, .004), (.80, .180, .136, .003), (.90, .164, .122, .002), (.985, .143, .106, 0), (1.03, .137, .101, 0),
         (1.12, .147, .107, -.002), (1.21, .160, .112, -.002), (1.28, .162, .104, .002), (1.322, .138, .086, .008),
         (1.356, .080, .066, .011), (1.374, .047, .047, .017)]

BONES = {   # name: head, tail, parent
    "hips": ((0, 0, .885), (0, 0, .99), None),
    "spine": ((0, 0, .99), (0, 0, 1.155), "hips"),
    "chest": ((0, 0, 1.155), (0, .008, 1.355), "spine"),
    "neck": ((0, .008, 1.355), (0, .004, 1.43), "chest"),
    "head": ((0, .004, 1.43), (0, .004, 1.65), "neck"),
}
for tag, sx in (("L", 1), ("R", -1)):
    at = lambda t, sx=sx: (sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t)
    BONES[f"shoulder_{tag}"] = ((sx * .036, .005, 1.318), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(WRIST), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(WRIST), at(WRIST + .098), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(WRIST + .098), at(WRIST + .140), f"hand_{tag}")
    BONES[f"fingertips_{tag}"] = (at(WRIST + .140), at(WRIST + .182), f"fingers_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .084, 0, .865), (sx * .090, -.004, .468), "hips")
    BONES[f"shin_{tag}"] = ((sx * .090, -.004, .468), (sx * .095, .011, .083), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .095, .011, .083), (sx * .098, -.128, .028), f"shin_{tag}")
for name, (h, t, p) in list(BONES.items()):
    BONES[name] = (Vector(h), Vector(t), p)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


def material(name, color, metallic=0.0, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return m


MATS = [material("Skin", TONES["amarit"][TONE][0], 0, .6), material("Undyed linen", (.50, .43, .32), 0, .82), material("Terracotta cloth", (.33, .085, .038), 0, .82),
        material("Indigo cloth", (.028, .034, .105), 0, .82), material("Boots", (.030, .020, .016), .1, .55), material("Hair", (.012, .010, .018), 0, .62),
        material("Eyes", (.010, .008, .010), 0, .35), material("Gold seam", (.62, .38, .12), .7, .38)]
SKIN, LINEN, TERRA, INDIGO, BOOT, HAIR, EYE, GOLD = range(8)

bm = bmesh.new()
owners = []                                  # (vertices, bones allowed to move them)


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


def skin_loops(loops, mat, bones, cap=True, closed=True):
    """mat is an index or a function of (loop, side)."""
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(vs[0])
    pick = mat if callable(mat) else lambda i, k: mat
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index, f.smooth = pick(i, k), True
    if cap:
        for i, end in ((0, vs[0]), (len(vs) - 2, vs[-1])):
            f = bm.faces.new(end)
            f.material_index, f.smooth = pick(i, 0), True
    owners.append(([v for loop in vs for v in loop], bones))


def stack(rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
    skin_loops([[Vector((x + rx * math.cos(TAU * k / sides), yc + ry * math.sin(TAU * k / sides), z))
                 for k in range(sides)] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)


def tube(origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=20, per=3):
    """rows: distance, radius along `wide`, radius across it."""
    d = direction.normalized()
    v = d.cross(wide).normalized()
    skin_loops([[origin + d * t + wide * (a * math.cos(TAU * k / sides)) + v * (b * math.sin(TAU * k / sides))
                 for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones)


def blob(center, size, mat, bones, rot=None, seg=20):
    m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
    geo = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg * 3 // 5, radius=1, matrix=m)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((geo["verts"], bones))


def seam(path, half, bones, lift=.0028):
    """Raised gold line laid on the tunic; path holds (angle, z) points."""
    loops = []
    for i, (a, z) in enumerate(path):
        (a0, z0), (a1, z1) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = Vector(((a1 - a0) * .15, z1 - z0)).normalized()
        n = Vector((-t.y, t.x)) * half
        p = lambda k, g: surf(TORSO, z + n.y * k, a + n.x * k / .15, g)
        loops.append([p(-1, -.002), p(-1, lift), p(1, lift), p(1, -.002)])
    skin_loops(loops, GOLD, bones)


lerp = lambda a, b, u: a + (b - a) * u
# ---------------------------------------------------------------- tunic
SKIRT = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
SIDES = 60
P0, P1 = 47, 56                                  # side numbers of the replaced terracotta panel: her left front, waist to hem and up to the chest
lin = lambda i, k: TERRA if P0 <= k < P1 and i < 29 else LINEN
rows = catmull(TORSO, 4)
loops = [[Vector((rx * math.cos(TAU * k / SIDES), yc + ry * math.sin(TAU * k / SIDES), z)) for k in range(SIDES)] for z, rx, ry, yc in rows]
_, rx, ry, yc = rows[0]                          # turned-under hem, so the skirt has an inside
inner = [[Vector(((rx - g) * math.cos(TAU * k / SIDES), yc + (ry - g) * math.sin(TAU * k / SIDES), z)) for k in range(SIDES)] for g, z in ((.012, .80), (.006, .738))]
skin_loops(inner + loops, lambda i, k: lin(max(i - 2, 0), k), SKIRT)
top_z = rows[29][0]
a0, a1 = TAU * P0 / SIDES, TAU * P1 / SIDES
zs = lambda lo, hi, n: [lo + (hi - lo) * q / n for q in range(n + 1)]
seam([(a0, z) for z in zs(.74, top_z, 22)] + [(lerp(a0, a1, q / 8), top_z) for q in range(1, 9)], .0030, SKIRT)
for q in range(6):                               # a few visible stitches cross the repair
    z = 1.10 + q * .026
    seam([(a0 - .085, z), (a0, z + .002), (a0 + .085, z)], .0016, SKIRT, .0036)
skin_loops([[surf(TORSO, z, TAU * k / SIDES, g) for k in range(SIDES)]
            for z, g in ((.975, -.004), (.979, .007), (1.021, .007), (1.025, -.004))], INDIGO, ["hips", "spine"], cap=False)      # woven belt
loops = []                                       # soft low collar
for h, g in ((0, .004), (.5, .007), (1, .007), (1.06, .004), (1, 0), (.4, 0)):
    loops.append([Vector((lerp(.060, .0465, h) * math.cos(TAU * k / 40) + g * math.cos(TAU * k / 40), lerp(.011, .019, h) + (lerp(.056, .0475, h) + g) * math.sin(TAU * k / 40),
                          lerp(1.358, 1.396 + .010 * math.sin(TAU * k / 40), h))) for k in range(40)])
skin_loops(loops, INDIGO, ["chest", "neck"], cap=False)
am = math.radians(-122)                          # affiliation mark: two bands sheltering a light
for flip in (1, -1):
    seam([(am + flip * .100 * math.cos(q) , 1.215 + flip * .0150 * math.sin(q)) for q in [math.pi * (.12 + .62 * i / 14) for i in range(15)]], .0020, ["chest"])
blob(surf(TORSO, 1.215, am, .0005), (.0052, .003, .0052), GOLD, ["chest"], seg=12)

# ---------------------------------------------------------------- arms and hands
for tag, sx in (("L", 1), ("R", -1)):
    mirror = lambda v: Vector((sx * v.x, v.y, v.z))
    d, o = mirror(ARM_DIR), mirror(SHOULDER)
    arm = [f"upper_arm_{tag}", f"forearm_{tag}"]
    tube(o, d, [(-.046, .018, .017), (-.028, .037, .033), (0, .049, .044), (.045, .051, .046), (.13, .046, .043), (.22, .044, .041), (UPPER, .043, .041),
                (.315, .044, .042), (.338, .045, .043)], LINEN, [f"shoulder_{tag}", *arm])
    tube(o, d, [(.326, .040, .038), (.328, .0485, .0465), (.350, .0490, .0470), (.372, .0480, .0460), (.374, .036, .034)], LINEN if sx > 0 else INDIGO, arm)     # rolled cuff
    hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingertips_{tag}"]
    tube(o, d, [(.300, .034, .033), (.36, .0345, .033), (.41, .0325, .031), (.48, .0270, .0245), (WRIST - .012, .0235, .0190), (WRIST + .015, .0255, .0165),
                (WRIST + .050, .0345, .0150), (WRIST + .085, .0365, .0130), (WRIST + .106, .0325, .0095)], SKIN, arm[1:] + hand)
    for i, length in enumerate((.074, .085, .081, .064)):
        base = o + d * (WRIST + .094) + Vector((0, -.0262 + i * .0175, 0))
        fan = (d + Vector((0, (i - 1.5) * .04, 0))).normalized()
        tube(base, fan, [(0, .0084, .0084), (length * .3, .0081, .0081), (length * .55, .0077, .0077), (length * .9, .0063, .0062), (length, .003, .003)], SKIN, fingers, sides=10)
    tube(o + d * (WRIST + .026) + Vector((0, -.020, 0)), (d + Vector((0, -.75, 0))).normalized(),
         [(0, .012, .012), (.03, .0105, .010), (.057, .0087, .0082), (.067, .004, .004)], SKIN, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)

    # ------------------------------------------------------------ legs
    stack([(.25, .041, .045, .009), (.37, .049, .054, .004), (.468, .051, .055, -.002), (.60, .061, .066, 0), (.735, .068, .078, .002), (.87, .056, .076, .002)],
          INDIGO, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .090, sides=24)
    stack([(0, .039, .112, -.041), (.011, .042, .117, -.041), (.028, .042, .116, -.040), (.050, .040, .101, -.031), (.074, .038, .075, -.011), (.101, .039, .054, .007),
           (.156, .042, .049, .011), (.25, .051, .056, .008), (.300, .055, .060, .005), (.318, .056, .061, .004)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .095, sides=28)

# ---------------------------------------------------------------- head
def fit_head(rig, top=1.660, chin=1.410, front=-.099, collar=.050):
    """The species' head on this skeleton: crown, chin and brow at these places; the neck ends inside the collar."""
    spec = dressed("amarit", TONE, HAIR_COLOR)
    spec["head"] = dict(spec["head"])
    for k, v in FACE.items():
        spec["head"][k] = spec["head"].get(k, {}) | v if isinstance(v, dict) else v
    top, chin, front, half = top * SCALE, chin * SCALE, front * SCALE, spec["head"]["height"]
    size = (top - chin) / (2 * half)
    o = build("amarit", spec, floor=-(chin + half * size - rig.data.bones["neck"].head_local.z + collar) / size)
    co = np.array([v.co for v in o.data.vertices])
    attach(o, rig, top, chin, y=front - (top - chin) / (co[:, 2].max() + o["half_height"]) * co[:, 1].min())
    return o


def save_tones(name):
    """Every skin tone as a color picture for the face, with the matching color for the hands."""
    import json
    os.makedirs(os.path.join(HERE, name + "_tones"), exist_ok=True)
    info = {}
    for t in TONES["amarit"]:
        d = dressed("amarit", t, HAIR_COLOR)
        m, _ = palette("t", colors(d), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(HERE, name + "_tones", t + ".png"), "PNG"
        im.save()
        bpy.data.materials.remove(m)
        info[t] = dict(face_picture=f"{os.path.basename(name)}_tones/{t}.png", skin_linear=[round(c, 4) for c in d["skin"]], hair_linear=[round(c, 4) for c in d["hair"]])
    json.dump(info, open(os.path.join(HERE, name + ".tones.json"), "w"), indent=1)


# ---------------------------------------------------------------- mesh, armature, weights
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.verts.index_update()
groups = {}


def distance(p, a, b):
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return (p - (a + ab * t)).length


for verts, bones in owners:
    for v in verts:
        w = {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
        if "thigh_L" in bones and "hips" in bones:      # below the hip joint the skirt goes with the legs
            pull = min(max((.90 - v.co.z) / .11, 0), 1)
            pull = pull * pull * (3 - 2 * pull) * .96
            left = min(max(v.co.x / .12 + .5, 0), 1)
            trunk = {b: x for b, x in w.items() if not b.startswith("thigh")}
            total = sum(trunk.values())
            w = {b: x / total * (1 - pull) for b, x in trunk.items()}
            w["thigh_L"], w["thigh_R"] = pull * left, pull * (1 - left)
        top = sorted(w.items(), key=lambda i: -i[1])[:4]
        total = sum(x for _, x in top)
        for b, x in top:
            if x / total > .01:
                groups.setdefault(b, []).append((v.index, x / total))
mesh = bpy.data.meshes.new("AmaritCrew")
bm.to_mesh(mesh)
bm.free()
mesh.set_sharp_from_angle(angle=math.radians(42))
for m in MATS:
    mesh.materials.append(m)
body = bpy.data.objects.new("AmaritCrew", mesh)
bpy.context.collection.objects.link(body)
for b, items in groups.items():
    g = body.vertex_groups.new(name=b)
    for i, x in items:
        g.add([i], x, "REPLACE")

bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
bpy.ops.object.mode_set(mode="OBJECT")
uv = mesh.uv_layers.active.data                  # skin has one plain color, the face's: v follows the arm towards the fingers
for p in mesh.polygons:
    if p.material_index == SKIN:
        for li in p.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            t = (Vector((abs(co.x), co.y, co.z)) - SHOULDER).dot(ARM_DIR)
            tone = min(max((t - .33) / .25, 0), 1) if co.z < 1.25 and t > 0 else 0
            uv[li].uv = (.2 + .6 * uv[li].uv.x, .01 + .98 * tone * tone * (3 - 2 * tone))

arm = bpy.data.objects.new("AmaritRig", bpy.data.armatures.new("AmaritRig"))
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
for name, (h, t, parent) in BONES.items():
    eb = arm.data.edit_bones.new(name)
    eb.head, eb.tail = h, t
    if parent:
        eb.parent = arm.data.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
body.parent = arm
body.modifiers.new("Armature", "ARMATURE").object = arm
head = fit_head(arm)


def frame_of(along, normal):
    """Rotation whose X runs along the hand and Z out of the palm."""
    x = Vector(along).normalized()
    z = (Vector(normal) - x * x.dot(Vector(normal))).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


palms = []
for tag, sx in (("L", 1), ("R", -1)):
    d, n = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((-sx * .766, 0, -.643))
    e = bpy.data.objects.new(f"Hand_{tag}", None)
    e.empty_display_type, e.empty_display_size = "ARROWS", .06
    bpy.context.collection.objects.link(e)
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", f"hand_{tag}"
    pos = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (WRIST + .078) + n * .030
    fwd, up = d, Vector((0, -1, 0))              # a prop points along the hand, its top towards the thumb
    e.matrix_world = Matrix.Translation(pos) @ Matrix((fwd.cross(up), -fwd, up)).transposed().to_4x4()
    palms.append(e)

# ---------------------------------------------------------------- animation
arm.animation_data_create()
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
rot = lambda axis, deg: Quaternion(axis, math.radians(deg))


def pose(frame, want, bob=0.0, slide=0.0):
    """want: bone -> rotation from rest in world axes. Bones not named follow their parent."""
    world = {}
    for name, (_, _, parent) in BONES.items():
        up = world.get(parent, Quaternion())
        world[name] = want.get(name, up)
        pb = arm.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = rest.inverted() @ (up.inverted() @ world[name]) @ rest
        if pb.rotation_quaternion.dot(q) < 0:
            q.negate()
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = arm.pose.bones["hips"]                # its local Y is up, local Z is forward or back
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ Vector((0, slide, bob))
    hips.keyframe_insert("location", frame=frame)


def reach(tag, wrist, elbow, along, palm, body_q=Quaternion(), pivot=Vector((0, 0, .99)), curl=16, lift=(0, 0, 0)):
    """Arm rotations that put the wrist at a point, the elbow towards a hint and the palm facing a direction."""
    sx = 1 if tag == "L" else -1
    s = body_q @ (Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) - pivot) + pivot + Vector(lift)
    v = Vector(wrist) - s
    dist = min(v.length, UPPER + FORE - .002)
    v.normalize()
    side = Vector(elbow) - v * v.dot(Vector(elbow))
    side.normalize()
    ca = (UPPER ** 2 + dist ** 2 - FORE ** 2) / (2 * UPPER * dist)
    e = s + (v * ca + side * math.sqrt(max(1 - ca * ca, 0))) * UPPER
    w = s + v * dist
    d0, n0 = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((-sx * .766, 0, -.643))
    rest = frame_of(d0, n0)
    turn = lambda a, n: (frame_of(a, n) @ rest.transposed()).to_quaternion()
    up_q = d0.rotation_difference(e - s)
    fore = (w - e).normalized()
    hand = turn(along, palm)
    fore_q = turn(fore, fore_plane(fore, hand @ n0, up_q @ n0))
    axis = (hand @ Vector((0, 1, 0))).normalized() * (1 if (hand @ d0).cross(hand @ n0).dot(hand @ Vector((0, 1, 0))) > 0 else -1)
    return {f"upper_arm_{tag}": up_q, f"forearm_{tag}": fore_q, f"hand_{tag}": hand,
            f"fingers_{tag}": rot(axis, curl) @ hand, f"fingertips_{tag}": rot(axis, curl * 2.1) @ hand}


def fore_plane(fore, a, b):
    """The forearm carries part of the wrist's twist, so the skin turns evenly."""
    pa, pb = (n - fore * fore.dot(n) for n in (a, b))
    return pa.normalized() * .6 + pb.normalized() * .4


def stand(breath=0.0, look=0.0, sway=0.0):
    chest = rot(X, -breath * .8)
    p = {"chest": chest, "neck": rot(X, 0), "head": rot(Z, look) @ rot(X, 1)}
    for tag, sx in (("L", 1), ("R", -1)):
        p.update(reach(tag, (sx * (.232 + .003 * breath), -.045 + sway, .752 + .002 * breath), (sx * .4, 1, 0), (sx * .02, -.10, -1), (-sx, .30, 0), chest, BONES["chest"][0]))
    return p


def clip(name, keys):
    act = bpy.data.actions.new(name)
    arm.animation_data.action = act
    for f, want, *more in keys:
        pose(f, want, *more)
    slot = arm.animation_data.action_slot
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    arm.animation_data.action = None
    return act, slot


def greet(stage, breath=1.0):
    p = stand(breath)
    chest = p["chest"]
    if stage == "heart":                         # palm laid over the breastbone
        p.update(reach("R", (-.105, -.150, 1.163), (-1, .1, -.75), (.93, .06, .36), (.05, 1, 0), chest, BONES["chest"][0], curl=5))
        p["head"] = rot(X, -7)
    else:                                        # then opened, palm up, towards the other person
        p.update(reach("R", (-.215, -.405, 1.075), (-.7, .3, -1), (-.22, -.95, .10), (.10, .12, 1), chest, BONES["chest"][0], curl=9))
        p["head"] = rot(X, 2)
    return p


def seated(breath=0.0, look=0.0):
    p = stand(breath, look)
    for tag, sx in (("L", 1), ("R", -1)):
        thigh, shin = Vector((sx * .006, -.004, -.397)), Vector((sx * .005, .015, -.385))
        p[f"thigh_{tag}"] = thigh.rotation_difference(Vector((sx * .10, -1, 0)))
        p[f"shin_{tag}"] = shin.rotation_difference(Vector((sx * .02, .02, -1)))
        p[f"foot_{tag}"] = Quaternion()
        p.update(reach(tag, (sx * .125, -.255, .572 + .002 * breath), (sx * .9, .7, -.3), (-sx * .06, -1, -.16), (0, -.12, -1), p["chest"], BONES["chest"][0], curl=8, lift=(0, 0, SIT)))
    return p


SIT = -.385
clips = {
    "Idle": clip("Idle", [(1, stand()), (31, stand(1.5, 3)), (61, stand(0, 0, .004)), (91, stand(1.5, -4)), (121, stand())]),
    "Greeting": clip("Greeting", [(1, stand()), (20, greet("heart")), (36, greet("heart", 1.4)), (54, greet("open")), (72, greet("open", 1.3)), (96, stand())]),
    "Seated": clip("Seated", [(1, seated(), SIT), (31, seated(1.4, 4), SIT), (61, seated(), SIT), (91, seated(1.4, -5), SIT), (121, seated(), SIT)]),
}

# ---------------------------------------------------------------- export
for t in arm.animation_data.nla_tracks:
    t.mute = False
bpy.ops.object.select_all(action="DESELECT")
for ob in (arm, body, head, *palms):
    ob.select_set(True)
scene.frame_start, scene.frame_end = 1, 121
bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "amarit_crew.glb"), export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_morph=True, export_apply=False, export_optimize_animation_size=False)
save_tones("amarit_crew")
for t in head.data.shape_keys.animation_data.nla_tracks:
    t.mute = True
for t in arm.animation_data.nla_tracks:
    t.mute = True
mesh.calc_loop_triangles()
head.data.calc_loop_triangles()
print("BUILD OK triangles:", len(mesh.loop_triangles) + len(head.data.loop_triangles), "height:", round(max(v.co.z for v in head.data.vertices), 3), "bones:", len(BONES))

# ---------------------------------------------------------------- presentation, not exported
scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.17, .17, .175, 1)


def area(loc, energy, size, color, target=(0, 0, 1.0)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


area((-1.8, -2.6, 2.7), 125, 1.4, (1, .92, .80))
area((2.6, -1.6, 1.5), 42, 2, (.70, .80, 1))
area((1.3, 2.5, 2.5), 140, 1.2, (.62, .74, 1))
area((-1.5, 2.4, 1.6), 45, 1.4, (1, .62, .34))
bpy.ops.mesh.primitive_plane_add(size=60)
bpy.context.object.name = "Floor"
bpy.context.object.data.materials.append(material("Floor", (.30, .30, .305), 0, .8))
floor = bpy.data.materials["Floor"].node_tree.nodes["Principled BSDF"]      # even mid grey, near and far
floor.inputs["Emission Color"].default_value, floor.inputs["Emission Strength"].default_value = (.105, .105, .108, 1), 1
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 16 if DRAFT else 48
scene.render.resolution_percentage = 50 if DRAFT else 100
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = 900, 1200
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "amarit_crew.blend"))
for name, loc, target, lens, key, f in (
        ("8_crew_front", (1.15, -4.3, 1.30), (0, 0, .82), 82, "Idle", 1),
        ("9_crew_back", (-1.7, 4.1, 1.45), (0, 0, .82), 82, "Idle", 1),
        ("10_crew_face", (.42, -1.25, 1.55), (0, 0, 1.49), 95, "Idle", 1),
        ("11_crew_greeting", (1.3, -4.3, 1.35), (-.05, -.1, .82), 80, "Greeting", 63),
        ("check_heart", (1.3, -4.3, 1.35), (-.05, -.1, .82), 80, "Greeting", 30),
        ("check_seated", (2.9, -3.2, 1.1), (0, -.15, .60), 78, "Seated", 1)):
    if VIEWS and name.split("_")[0] not in VIEWS:
        continue
    if name.startswith("check") and not VIEWS:
        continue
    arm.animation_data.action, arm.animation_data.action_slot = clips[key]
    scene.frame_set(f)
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    folder = os.environ.get("TEMP", HERE) if DRAFT else os.path.join(HERE, "renders")
    scene.render.filepath = os.path.join(folder, name + ".png")
    bpy.ops.render.render(write_still=True)
