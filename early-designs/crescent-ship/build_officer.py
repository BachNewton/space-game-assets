"""Builds an original humanoid bridge officer, 1.8 m tall, rigged and animated.

Run:  blender --background --factory-startup --python build_officer.py

Writes bridge_officer.blend, one officer_<color>.glb per coat color and renders/officer_*.png.
Rank is one to four cuff bars: each bar is its own mesh, RankBar_1 to RankBar_4, so hiding bars lowers the rank.
Metres, feet on the origin, facing -Y in Blender (+Z forward in glTF).
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.166, .005, 1.402))

# Horizontal sections: z, half width, half depth, y centre
TORSO = [(.74, .212, .158, .005), (.85, .200, .146, .004), (.97, .180, .130, .002), (1.06, .158, .113, 0),
         (1.12, .150, .106, 0), (1.22, .164, .115, -.002), (1.32, .181, .123, -.002), (1.40, .184, .114, .002),
         (1.445, .158, .094, .008), (1.485, .092, .072, .012), (1.51, .060, .060, .012)]
HEAD = [(1.545, .030, .040, -.022), (1.56, .048, .064, -.020), (1.59, .064, .083, -.012), (1.63, .074, .093, -.004),
        (1.67, .077, .099, 0), (1.71, .078, .101, .003), (1.75, .071, .092, .005), (1.78, .051, .067, .007),
        (1.797, .018, .026, .008)]

BONES = {   # name: head, tail, parent
    "hips": ((0, 0, .96), (0, 0, 1.08), None),
    "spine": ((0, 0, 1.08), (0, 0, 1.26), "hips"),
    "chest": ((0, 0, 1.26), (0, .008, 1.48), "spine"),
    "neck": ((0, .008, 1.48), (0, .004, 1.56), "chest"),
    "head": ((0, .004, 1.56), (0, .004, 1.80), "neck"),
}
for tag, sx in (("L", 1), ("R", -1)):
    at = lambda t, sx=sx: (sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t)
    BONES[f"shoulder_{tag}"] = ((sx * .04, .005, 1.44), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(.29), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(.29), at(.55), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(.55), at(.65), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(.65), at(.73), f"hand_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .095, 0, .94), (sx * .102, -.004, .51), "hips")
    BONES[f"shin_{tag}"] = ((sx * .102, -.004, .51), (sx * .108, .012, .09), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .108, .012, .09), (sx * .112, -.14, .03), f"shin_{tag}")
for name, (h, t, p) in list(BONES.items()):
    BONES[name] = (Vector(h), Vector(t), p)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


def material(name, color, metallic=0.0, rough=0.6, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


MATS = [material("Skin", (.40, .21, .125), 0, .6), material("Coat plum", (.105, .028, .075), 0, .75),
        material("Trousers", (.030, .032, .042), 0, .8), material("Boots", (.018, .015, .016), .1, .5),
        material("Hair", (.022, .012, .010), 0, .75), material("Eyes", (.012, .010, .012), 0, .35),
        material("Insignia", (.66, .62, .52), .7, .35)]
SKIN, COAT, TROUSER, BOOT, HAIR, EYE, INSIGNIA = range(7)
COATS = {"plum": (.105, .028, .075), "slate": (.040, .085, .150), "moss": (.075, .105, .040)}

bm = bmesh.new()
owners = []                                  # (vertices, bones allowed to move them)
parts = {}                                   # vertices that become separate, swappable meshes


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
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat
            f.smooth = True
    if cap:
        for end in (vs[0], vs[-1]):
            f = bm.faces.new(end)
            f.material_index = mat
            f.smooth = True
    owners.append(([v for loop in vs for v in loop], bones))


def stack(rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
    skin_loops([[Vector((x + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z))
                 for k in range(sides)] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)


def tube(origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=20, per=3):
    """rows: distance, radius along `wide`, radius across it."""
    d = direction.normalized()
    v = d.cross(wide).normalized()
    skin_loops([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
                 for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones)


def blob(center, size, mat, bones, rot=None):
    m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
    geo = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1, matrix=m)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((geo["verts"], bones))


def box(matrix, size, mat, bones):
    geo = bmesh.ops.create_cube(bm, size=1, matrix=matrix @ Matrix.Diagonal((*size, 1)))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat
    owners.append((geo["verts"], bones))


# ---------------------------------------------------------------- coat
TRUNK = ["hips", "spine", "chest"]
SKIRT = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
stack(TORSO, COAT, SKIRT, sides=48, per=5)
# plain belt
skin_loops([[surf(TORSO, z, 2 * math.pi * k / 48, g) for k in range(48)]
            for z, g in ((1.070, -.004), (1.072, .005), (1.108, .005), (1.110, -.004))], BOOT, ["hips", "spine"], cap=False)

lerp = lambda a, b, u: a + (b - a) * u
# standing collar, higher at the back
loops = []
for h, grow in ((0, .001), (.5, .003), (1, .006), (1, -.001), (.4, -.004)):
    loop = []
    for k in range(40):
        a = 2 * math.pi * k / 40
        top = 1.528 + .016 * math.sin(a)
        r = .061 + grow
        loop.append(Vector((r * math.cos(a), .010 + r * 1.04 * math.sin(a), lerp(1.492, top, h))))
    loops.append(loop)
skin_loops(loops, COAT, ["chest", "neck"], cap=False)

# affiliation emblem on the left chest: an arc rising over a horizon line
def emblem_strip(path, half):
    """path: (across, up) points in metres, laid onto the coat."""
    loops = []
    for i, (u, w) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        n = Vector((-t.y, t.x)) * half
        at = lambda k, g: surf(TORSO, 1.335 + w + n.y * k, math.radians(-56) + (u + n.x * k) / .165, g)
        loops.append([at(-1, -.002), at(-1, .0028), at(1, .0028), at(1, -.002)])
    skin_loops(loops, INSIGNIA, ["chest"])
    parts.setdefault("Emblem", []).extend(owners[-1][0])


emblem_strip([(.0185 * math.cos(math.pi * i / 24), .0185 * math.sin(math.pi * i / 24)) for i in range(25)], .0024)
emblem_strip([(-.027 + .054 * i / 10, -.0065) for i in range(11)], .0018)

# ---------------------------------------------------------------- arms and hands
for tag, sx in (("L", 1), ("R", -1)):
    mirror = lambda v: Vector((sx * v.x, v.y, v.z))
    d, o = mirror(ARM_DIR), mirror(SHOULDER)
    arm = [f"upper_arm_{tag}", f"forearm_{tag}"]
    tube(o, d, [(-.050, .022, .020), (-.030, .044, .038), (0, .057, .050), (.05, .058, .052), (.14, .052, .048),
                (.24, .047, .045), (.29, .045, .044), (.35, .046, .043), (.46, .038, .036), (.545, .034, .031)],
         COAT, [f"shoulder_{tag}", *arm])
    # palm, four fingers, thumb
    hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}"]
    tube(o, d, [(.535, .024, .019), (.565, .029, .017), (.60, .038, .0155), (.64, .040, .0135), (.660, .036, .010)], SKIN, hand)
    for i, length in enumerate((.070, .080, .076, .060)):
        base = o + d * .650 + Vector((0, -.029 + i * .0193, 0))
        fan = (d + Vector((0, (i - 1.5) * .045, 0))).normalized()
        tube(base, fan, [(0, .0092, .0092), (length * .5, .0086, .0086), (length * .9, .0072, .0070), (length, .003, .003)],
             SKIN, fingers, sides=12)
    tube(o + d * .575 + Vector((0, -.022, 0)), (d + Vector((0, -.75, 0))).normalized(),
         [(0, .013, .013), (.03, .0115, .011), (.058, .0095, .009), (.068, .004, .004)], SKIN, hand,
         wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)

    # rank bars on the outside of the cuff
    out = d.cross(Vector((0, 1, 0))).normalized()
    if out.z < 0:
        out = -out
    for i in range(4):
        loops = []
        for k in range(9):
            a = math.radians(-30 + 60 * k / 8)
            row = []
            for t, g in ((-.0032, -.003), (-.0032, .0022), (.0032, .0022), (.0032, -.003)):
                q = .528 - i * .0135 + t
                u = (q - .46) / .085
                row.append(o + d * q + Vector((0, 1, 0)) * ((lerp(.038, .034, u) + g) * math.sin(a))
                           + out * ((lerp(.036, .031, u) + g) * math.cos(a)))
            loops.append(row)
        skin_loops(loops, INSIGNIA, [f"forearm_{tag}"])
        parts.setdefault(f"RankBar_{i + 1}", []).extend(owners[-1][0])

    # ------------------------------------------------------------ legs
    leg = [f"thigh_{tag}", f"shin_{tag}"]
    stack([(.27, .046, .050, .010), (.40, .055, .060, .004), (.51, .057, .061, -.002), (.65, .069, .075, 0),
           (.80, .076, .088, .002), (.95, .060, .085, .002)], TROUSER, leg, x=sx * .102, sides=24)
    foot = [f"shin_{tag}", f"foot_{tag}"]
    stack([(0, .044, .124, -.045), (.012, .047, .129, -.045), (.030, .047, .128, -.044), (.055, .045, .112, -.034),
           (.080, .043, .083, -.012), (.110, .044, .060, .008), (.170, .047, .054, .012), (.27, .058, .063, .009),
           (.37, .063, .068, .003), (.395, .064, .069, .003)], BOOT, foot, x=sx * .108, sides=28)

# ---------------------------------------------------------------- head
H = ["head"]
stack([(1.47, .052, .054, .014), (1.52, .046, .049, .012), (1.56, .046, .050, .006), (1.60, .048, .052, .008)],
      SKIN, ["neck", "head"], sides=24)
stack(HEAD, SKIN, H, sides=40, per=4)
for sx in (-1, 1):
    blob((sx * .030, -.0885, 1.668), (.0075, .0045, .0105), EYE, H, Matrix.Rotation(sx * .30, 4, "Z"))
    blob((sx * .0785, .008, 1.660), (.0065, .0130, .0200), SKIN, H, Matrix.Rotation(sx * .25, 4, "Z"))
blob((0, -.0965, 1.643), (.0085, .0100, .0105), SKIN, H)

# short, plain hair as a single shell with a soft hairline
cols, rows_n = 56, 12
loops = []
for r in range(rows_n + 1):
    u = r / rows_n
    loop = []
    for k in range(cols):
        a = 2 * math.pi * k / cols
        front = -math.sin(a)                 # 1 at the face, -1 at the nape
        low = 1.575 + .155 * min(max((front + .35) / 1.0, 0), 1) ** .8 + .012 * max(front, 0)
        z = lerp(low, 1.797, math.sin(u * math.pi / 2))
        p = surf(HEAD, z, a)
        c = Vector((0, .004, 1.680))
        lift = .015 + .115 * math.sin(min(u * 1.5, 1) * math.pi / 2)
        loop.append(c + (p - c) * (1 + lift))
    loops.append(loop)
skin_loops(loops, HAIR, H)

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
        if "thigh_L" in bones and "hips" in bones:      # coat skirt follows the legs only near the hem
            pull = min(max((.93 - v.co.z) / .19, 0), 1) * .55
            for b in ("thigh_L", "thigh_R"):
                w[b] *= pull if v.co.z < .93 else 0
        top = sorted(w.items(), key=lambda i: -i[1])[:4]
        total = sum(x for _, x in top)
        for b, x in top:
            if x / total > .01:
                groups.setdefault(b, []).append((v.index, x / total))
for name, verts in parts.items():
    groups["part:" + name] = [(v.index, 1) for v in verts]
mesh = bpy.data.meshes.new("BridgeOfficer")
bm.to_mesh(mesh)
bm.free()
mesh.set_sharp_from_angle(angle=math.radians(42))
for m in MATS:
    mesh.materials.append(m)
body = bpy.data.objects.new("BridgeOfficer", mesh)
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

arm = bpy.data.objects.new("OfficerRig", bpy.data.armatures.new("OfficerRig"))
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
pieces = [body]
for name in parts:
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    body.vertex_groups.active_index = body.vertex_groups["part:" + name].index
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.vertex_group_select()
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    piece = next(o for o in bpy.context.selected_objects if o != body)
    piece.name = piece.data.name = name
    pieces.append(piece)
for ob in pieces:                            # drop helper groups and unused material slots
    for g in [g for g in ob.vertex_groups if g.name.startswith("part:")]:
        ob.vertex_groups.remove(g)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.material_slot_remove_unused()

# ---------------------------------------------------------------- animation
arm.animation_data_create()


def pose(frame, turns, bob=0.0):
    """turns: bone -> [(world axis, degrees), ...] measured from the rest pose."""
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        for axis, deg in turns.get(pb.name, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = arm.pose.bones["hips"]
    hips.location = (0, bob, 0)
    hips.keyframe_insert("location", frame=frame)


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def stand(breath=0.0, look=0.0):
    return {"upper_arm_L": [(Y, 29 - breath)], "upper_arm_R": [(Y, -29 + breath)],
            "forearm_L": [(X, -12)], "forearm_R": [(X, -12)], "fingers_L": [(Y, 14)], "fingers_R": [(Y, -14)],
            "chest": [(X, breath * .8)], "head": [(X, -breath * .6), (Z, look)]}


def clip(name, keys):
    arm.animation_data.action = bpy.data.actions.new(name)
    for f, turns in keys:
        pose(f, turns)
    act, slot = arm.animation_data.action, arm.animation_data.action_slot
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    arm.animation_data.action = None
    return act, slot


idle = clip("Idle", [(1, stand()), (31, stand(1.6, 3)), (61, stand(0, 0)), (91, stand(1.6, -4)), (121, stand())])


def greet(wag):
    p = stand(1)
    p.update({"upper_arm_R": [(Y, 22), (X, -12)], "forearm_R": [(Y, 104 + wag)], "hand_R": [(Y, wag * .5)],
              "fingers_R": [(Y, 0)], "head": [(Z, 5), (Y, -3)]})
    return p


wave = clip("Greeting", [(1, stand()), (18, greet(0)), (28, greet(16)), (38, greet(-12)), (48, greet(16)), (58, greet(0)),
                         (80, stand())])

# ---------------------------------------------------------------- export
for t in arm.animation_data.nla_tracks:
    t.mute = False
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for ob in pieces:
    ob.select_set(True)
scene.frame_start, scene.frame_end = 1, 121


def dye(m, color):
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)


for color_name, color in COATS.items():
    MATS[COAT].name = f"Coat {color_name}"
    dye(MATS[COAT], color)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, f"officer_{color_name}.glb"), export_format="GLB",
                              use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS")
MATS[COAT].name = "Coat plum"
dye(MATS[COAT], COATS["plum"])
for t in arm.animation_data.nla_tracks:
    t.mute = True

# ---------------------------------------------------------------- presentation scene, not exported
world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.16, .18, .21, 1)


def area(loc, energy, size, color, target=(0, 0, 1.1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


area((1.8, -2.6, 2.7), 130, 1.4, (1, .94, .86))
area((-2.6, -1.6, 1.6), 45, 2, (.7, .85, 1))
area((-1.2, 2.6, 2.6), 150, 1.2, (.75, .95, 1))
bpy.ops.mesh.primitive_plane_add(size=60)
bpy.context.object.data.materials.append(material("Floor", (.10, .115, .135), 0, .55))

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "bridge_officer.blend"))
for name, loc, target, lens, (act, slot), f, size in (
        ("front", (1.25, -4.2, 1.35), (0, 0, .92), 62, idle, 1, (900, 1200)),
        ("back", (-1.7, 4.0, 1.5), (0, 0, .92), 62, idle, 1, (900, 1200)),
        ("face", (.38, -1.15, 1.66), (0, 0, 1.60), 70, idle, 1, (1000, 1000)),
        ("greeting", (.5, -4.4, 1.4), (-.05, 0, .95), 62, wave, 28, (900, 1200))):
    arm.animation_data.action = act
    arm.animation_data.action_slot = slot
    scene.frame_set(f)
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(HERE, "renders", f"officer_{name}.png")
    bpy.ops.render.render(write_still=True)

# line-up: every coat color, each at a different rank, plus close-ups of the insignia
arm.animation_data.action, arm.animation_data.action_slot = idle
scene.frame_set(1)
for x, color_name, rank in ((-.85, "slate", 1), (0, "plum", 4), (.85, "moss", 2)):
    if x == 0:
        continue
    coat = MATS[COAT].copy()
    dye(coat, COATS[color_name])
    rig = arm.copy()
    rig.location.x = x
    bpy.context.collection.objects.link(rig)
    for ob in pieces:
        if ob.name.startswith("RankBar_") and int(ob.name[-1]) > rank:
            continue
        c = ob.copy()
        c.data = ob.data.copy()
        c.parent = rig
        c.modifiers["Armature"].object = rig
        for i, m in enumerate(c.data.materials):
            if m == MATS[COAT]:
                c.data.materials[i] = coat
        bpy.context.collection.objects.link(c)
for name, loc, target, lens, size in (("lineup", (0, -5.6, 1.3), (0, 0, .92), 58, (1400, 1100)),
                                      ("emblem", (.42, -1.05, 1.42), (.07, 0, 1.36), 85, (1000, 1000)),
                                      ("rank", (1.05, -.55, 1.15), (.24, 0, .92), 95, (1000, 1000))):
    if name != "lineup":                     # the close-ups show the plum officer alone
        for ob in bpy.data.objects:
            if ob.parent and ob.parent.type == "ARMATURE" and ob.parent != arm:
                ob.hide_render = True
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(HERE, "renders", f"officer_{name}.png")
    bpy.ops.render.render(write_still=True)
total = 0
for ob in pieces:
    ob.data.calc_loop_triangles()
    total += len(ob.data.loop_triangles)
print("BUILD OK triangles:", total, "parts:", [ob.name for ob in pieces])
print("BUILD OK triangles:", len(mesh.loop_triangles), "height:", max(v.co.z for v in mesh.vertices))
