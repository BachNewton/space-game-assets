"""Builds a Lorune, one of the long-memoried scholars who crew the Second Memory: rigged, animated, 1.7 m tall.

Run:  blender --background --factory-startup --python build_character.py

Writes lorune_crew.blend, lorune_crew.glb and renders/8 to 11 next to this script.
Metres, feet on the origin, facing -Y in Blender (+Z forward in glTF).
Bone names follow the shared crew rig; thumb_ and fingertips_ are added for the long six-digit hands.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lorune_head
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ARM_DIR = Vector((.56, 0, -.8285)).normalized()
SHOULDER = Vector((.146, -.022, 1.282))
UPPER, FORE, HAND, KNUCKLE, TIP = .280, .550, .668, .730, .785            # distances down the arm to each joint

# Horizontal sections: z, half width, half depth, y centre. The upper body leans forward a little: a reader's stoop.
COAT = [(.640, .186, .150, .008), (.72, .180, .146, .005), (.82, .170, .136, .002), (.92, .158, .122, 0), (1.00, .143, .108, -.001),
        (1.10, .145, .106, -.007), (1.20, .154, .107, -.016), (1.27, .154, .101, -.025), (1.315, .130, .084, -.031), (1.35, .080, .064, -.036), (1.372, .056, .054, -.039)]

BONES = {   # name: head, tail, parent
    "hips": ((0, 0, .90), (0, 0, 1.01), None),
    "spine": ((0, 0, 1.01), (0, -.010, 1.16), "hips"),
    "chest": ((0, -.010, 1.16), (0, -.036, 1.345), "spine"),
    "neck": ((0, -.036, 1.345), (0, -.055, 1.42), "chest"),
    "head": ((0, -.055, 1.42), (0, -.048, 1.70), "neck"),
}
FRAMES = {}
for tag, sx in (("L", 1), ("R", -1)):
    flip = lambda v, sx=sx: Vector((sx * v.x, v.y, v.z))
    d, o = flip(ARM_DIR), flip(SHOULDER)
    FRAMES[tag] = (o, d, flip(Vector((ARM_DIR.z, 0, -ARM_DIR.x))))          # shoulder, arm direction, palm normal
    at = lambda t, o=o, d=d: o + d * t
    BONES[f"shoulder_{tag}"] = ((sx * .035, -.026, 1.315), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(FORE), at(HAND), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(HAND), at(KNUCKLE), f"hand_{tag}")
    BONES[f"fingertips_{tag}"] = (at(KNUCKLE), at(TIP), f"fingers_{tag}")
    base = at(.590) + Vector((0, -.034, 0))
    BONES[f"thumb_{tag}"] = (base, base + (d + Vector((0, -.8, 0))).normalized() * .07, f"hand_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .080, 0, .885), (sx * .086, -.004, .485), "hips")
    BONES[f"shin_{tag}"] = ((sx * .086, -.004, .485), (sx * .090, .012, .085), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .090, .012, .085), (sx * .094, -.13, .028), f"shin_{tag}")
for name, (h, t, p) in list(BONES.items()):
    BONES[name] = (Vector(h), Vector(t), p)


def material(name, color, metallic=0.0, rough=0.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
MATS = [material("Skin", (.43, .365, .29), 0, .6), material("Coat moss", (.105, .150, .052)), material("Tunic deep moss", (.040, .062, .026)),
        material("Cream cloth", (.60, .53, .39)), material("Trousers", (.045, .045, .042)),
        material("Aged copper", (.50, .245, .135), .9, .35)]
SKIN, MOSS, DEEP, CREAM, DARK, COPPER = range(6)
bm = bmesh.new()
owners = []                                  # vertices, then either candidate bones or a weighting function
smooth = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(min(max((x - a) / (b - a), 0), 1))
lerp = lambda a, b, u: a + (b - a) * u


def catmull(rows, per):
    out, ext = [], lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def surf(rows, z, ang, grow=0.0):
    fine = catmull(rows, 10)
    z0 = min(max(z, fine[0][0]), fine[-1][0])
    row = fine[-1]
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z0 <= b[0]:
            u = (z0 - a[0]) / max(b[0] - a[0], 1e-9)
            row = [p + (q - p) * u for p, q in zip(a, b)]
            break
    _, rx, ry, yc = row
    return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


def skin(loops, mat, bones, cap=True):
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    n = len(vs[0])
    faces = [bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for a, b in zip(vs, vs[1:]) for k in range(n)]
    if cap:
        faces += [bm.faces.new(vs[0]), bm.faces.new(vs[-1])]
    for f in faces:
        f.material_index, f.smooth = mat, True
    owners.append(([v for loop in vs for v in loop], bones))


def stack(rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
    skin([[Vector((x + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z))
           for k in range(sides)] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)


def tube(origin, direction, rows, mat, bones, wide=Y, sides=20, per=3, cap=True):
    """rows: distance, radius along `wide`, radius across it."""
    d = direction.normalized()
    v = d.cross(wide).normalized()
    skin([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
           for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones, cap)


def blob(center, size, mat, bones, rot=None):
    m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
    geo = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=9, radius=1, matrix=m)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((geo["verts"], bones))


# ---------------------------------------------------------------- clothing
def skirt_weights(p):
    """The coat hangs from the hips and hands over to the thighs, so it folds with the lap when seated."""
    pull = smooth(.93, .80, p.z) if p.z < .93 else 0
    left = smooth(-.05, .05, p.x)
    w = {"thigh_L": pull * left, "thigh_R": pull * (1 - left)}
    up = 1 - pull
    s_, c = smooth(.96, 1.08, p.z), smooth(1.08, 1.24, p.z)
    w["hips"], w["spine"], w["chest"] = up * (1 - s_), up * s_ * (1 - c), up * s_ * c
    return w


stack(COAT, DEEP, skirt_weights, sides=40, per=3)                         # the closed under-coat


def open_layer(z0, z1, gap, grow, mat, edge, steps=16):
    """A knitted outer layer, open down the front, with real thickness."""
    loops = []
    for i in range(steps + 1):
        z = lerp(z0, z1, i / steps)
        g = gap(z)
        angs = [math.radians(-90 + lerp(g, 360 - g, k / 32)) for k in range(33)]
        k_ = grow(z)
        loops.append([surf(COAT, z, a, k_) for a in angs] + [surf(COAT, z, a, k_ - .009) for a in reversed(angs)])
    skin(loops, mat, skirt_weights)
    for side in (0, 1):                                                   # plain rolled border along each front edge
        rows = []
        for i in range(steps + 1):
            z = lerp(z0, z1, i / steps)
            g = gap(z) + (1.0 if side == 0 else -1.0) * 0
            a = math.radians(-90 + (g if side == 0 else 360 - g))
            p, n = surf(COAT, z, a, grow(z) - .003), Vector((math.cos(a), math.sin(a), 0))
            t = Vector((-n.y, n.x, 0))
            rows.append([p + n * (.0085 * math.cos(q)) + t * (.0125 * math.sin(q)) for q in [2 * math.pi * k / 10 for k in range(10)]])
        skin(rows, edge, skirt_weights)


open_layer(.735, 1.335, lambda z: 13 + 13 * smooth(1.12, 1.34, z) + 8 * smooth(.95, .74, z) if z < 1.12 else 13 + 13 * smooth(1.12, 1.34, z),
           lambda z: .014 + .006 * smooth(.95, .75, z) if z < .95 else .014, MOSS, CREAM)
for z, half in ((1.045, .030),):                                          # one copper clasp holds the layers closed
    for k in (-1, 1):
        p = surf(COAT, z, math.radians(-90 + k * 6.5), .013)
        blob(p, (.013, .006, .010), COPPER, skirt_weights)
    a, b = (surf(COAT, z, math.radians(-90 + k * 14), .017) for k in (-1, 1))
    tube(a, b - a, [(0, .005, .004), ((b - a).length, .005, .004)], COPPER, skirt_weights, wide=Z, sides=10)

loops = []                                                                # soft cream collar standing behind the neck
for h, grow in ((0, .004), (.5, .008), (1, .010), (1.04, .004), (1, -.002), (.3, -.004)):
    loop = []
    for k in range(40):
        a = 2 * math.pi * k / 40
        top = 1.396 + .009 * math.sin(a)
        r = .0495 + grow
        loop.append(Vector((r * math.cos(a), -.0357 + r * math.sin(a), lerp(1.350, top, h))))
    loops.append(loop)
skin(loops, CREAM, ["chest", "neck"], cap=False)

# affiliation mark: two offset copper pages on the left breast
for k in range(2):
    c = surf(COAT, 1.215 - k * .012, math.radians(-48 + k * 4), .0165)
    n = (c - Vector((0, -.02, c.z))).normalized()
    m = Matrix.Translation(c) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((.024, .014, .003 + .002 * k, 1))
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m)
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = COPPER
    owners.append((geo["verts"], ["chest"]))

# ---------------------------------------------------------------- arms, hands, legs
for tag, sx in (("L", 1), ("R", -1)):
    o, d, palm = FRAMES[tag]
    arm = [f"upper_arm_{tag}", f"forearm_{tag}"]
    tube(o, d, [(-.046, .020, .018), (-.028, .040, .035), (0, .052, .046), (.05, .052, .047), (.14, .046, .043), (.23, .042, .041),
                (.28, .041, .040), (.34, .042, .040), (.43, .040, .038), (.485, .040, .038)], MOSS, [f"shoulder_{tag}", *arm])
    fore = [f"forearm_{tag}"]
    skin([[o + d * t + Y * (r * math.cos(q)) + palm * (r * .95 * math.sin(q)) for q in [2 * math.pi * k / 24 for k in range(24)]]
          for t, r in ((.455, .038), (.455, .044), (.46, .0455), (.525, .0465), (.532, .045), (.532, .030))], CREAM, fore)

    def hand_weights(p, o=o, d=d, tag=tag):
        t = (p - o).dot(d)
        a, b, c = smooth(.535, .565, t), smooth(HAND - .008, HAND + .012, t), smooth(KNUCKLE - .010, KNUCKLE + .010, t)
        return {f"forearm_{tag}": 1 - a, f"hand_{tag}": a * (1 - b), f"fingers_{tag}": b * (1 - c), f"fingertips_{tag}": c}

    tube(o, d, [(.515, .023, .019), (.550, .024, .0175), (.585, .034, .0165), (.625, .042, .0145), (.660, .043, .0115), (.678, .038, .008)], SKIN, hand_weights, sides=24)
    for i, length in enumerate((.088, .108, .116, .110, .090)):            # five long fingers and a thumb
        base = o + d * .660 + Y * (-.0340 + i * .0170)
        fan = (d + Y * ((i - 2) * .035)).normalized()
        tube(base, fan, [(-.006, .0076, .0078), (.012, .0082, .0082), (length * .45, .0076, .0076), (length * .52, .0078, .0078),
                         (length * .92, .0058, .0056), (length, .0022, .0022)], SKIN, hand_weights, sides=9, per=2)
    b0, b1, _ = BONES[f"thumb_{tag}"]
    td = (b1 - b0).normalized()
    tube(b0 - td * .012, td, [(0, .0125, .0125), (.032, .0112, .0105), (.062, .0088, .0084), (.082, .0070, .0066), (.090, .0026, .0026)],
         SKIN, [f"thumb_{tag}"], wide=td.cross(palm).normalized(), sides=12)

    leg = [f"thigh_{tag}", f"shin_{tag}"]
    stack([(.24, .040, .044, .010), (.38, .046, .051, .004), (.485, .049, .053, -.002), (.62, .060, .066, 0), (.76, .068, .078, .002), (.90, .058, .078, .002)],
          DARK, leg, x=sx * .086, sides=24)
    foot = [f"shin_{tag}", f"foot_{tag}"]                                  # soft-soled ship shoes with a cream sole
    stack([(0, .038, .112, -.043), (.010, .041, .117, -.043), (.020, .041, .117, -.043)], CREAM, foot, x=sx * .091, sides=28)
    stack([(.018, .040, .115, -.043), (.045, .039, .103, -.034), (.068, .037, .078, -.014), (.095, .037, .054, .006), (.150, .040, .047, .012),
           (.24, .046, .052, .009), (.275, .047, .053, .008)], DEEP, foot, x=sx * .091, sides=28)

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
        w = bones(v.co) if callable(bones) else {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
        top = sorted(w.items(), key=lambda i: -i[1])[:4]
        top = [(b, x) for b, x in top if x > .01 * top[0][1]]
        total = sum(x for _, x in top)
        for b, x in top:
            groups.setdefault(b, []).append((v.index, x / total))
mesh = bpy.data.meshes.new("Lorune")
bm.to_mesh(mesh)
bm.free()
mesh.set_sharp_from_angle(angle=math.radians(46))
for m in MATS:
    mesh.materials.append(m)
body = bpy.data.objects.new("Lorune", mesh)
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

arm = bpy.data.objects.new("LoruneRig", bpy.data.armatures.new("LoruneRig"))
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

# grip points in the palms: -Y runs along the fingers, +Z toward the thumb side
for tag in "LR":
    o, d, palm = FRAMES[tag]
    m = Matrix((d.cross(Y).normalized() * 1, -d, -Y)).transposed()
    if m.determinant() < 0:
        m = Matrix((-d.cross(Y).normalized(), -d, -Y)).transposed()
    e = bpy.data.objects.new(f"Hand_{tag}", None)
    e.empty_display_type, e.empty_display_size = "ARROWS", .06
    bpy.context.collection.objects.link(e)
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", f"hand_{tag}"
    bpy.context.view_layer.update()
    e.matrix_world = Matrix.Translation(o + d * (HAND - .025) + palm * .031) @ m.to_4x4()     # where a closed fist wraps a 33 mm grip

# ---------------------------------------------------------------- animation
arm.animation_data_create()
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"


def basis(direction, side):
    a = direction.normalized()
    b = (side - a * side.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()


def pose(frame, turns=None, reach=None, curl=None, drop=(0, 0, 0)):
    """turns: bone -> [(axis, degrees)] from rest. reach: tag -> wrist, hand direction, palm normal, elbow hint.
    curl: tag -> (knuckle, fingertip, thumb) degrees toward the palm; the thumb may instead be a direction
    (along the arm, out of the palm, toward the front). drop: hip offset."""
    turns, reach, curl = turns or {}, reach or {}, curl or {}
    world, local = {}, {}
    drop = Vector(drop)
    order = list(BONES)

    def head_of(name):                       # where a joint sits once its parents have turned
        h, _, parent = BONES[name]
        if parent is None:
            return h + drop
        ph = BONES[parent][0]
        return head_of(parent) + world[parent] @ (h - ph)

    for name in order:
        parent = BONES[name][2]
        base = world[parent] if parent else Quaternion()
        q = Quaternion()
        for ax, deg in turns.get(name, ()):
            q = Quaternion(ax, math.radians(deg)) @ q
        w = base @ q
        kind, _, tag = name.rpartition("_")
        if tag in reach and kind in ("upper_arm", "forearm", "hand"):
            o, d, palm = FRAMES[tag]
            wrist, hdir, pnorm, hint = (Vector(v) for v in reach[tag])
            if kind == "upper_arm":
                s0 = head_of(name)
                a, b = UPPER, FORE - UPPER
                gap = wrist - s0
                L = min(gap.length, (a + b) * .995)
                along = gap.normalized()
                cosine = (a * a + L * L - b * b) / (2 * a * L)
                side = (hint - along * hint.dot(along)).normalized()
                aim = along * cosine + side * math.sqrt(max(1 - cosine ** 2, 0))
                w = (basis(aim, Y) @ basis(d, Y).transposed()).to_quaternion() if abs(aim.dot(Y)) < .9 else d.rotation_difference(aim)
                w = (base @ d).rotation_difference(aim) @ base
            elif kind == "forearm":
                aim = wrist - head_of(name)
                w = (base @ d).rotation_difference(aim) @ base
                want = basis(hdir, pnorm) @ basis(d, palm).transposed()       # share half of the wrist's roll with the sleeve
                roll = (w.inverted() @ want.to_quaternion())
                swing = Quaternion((roll.w, *(d * Vector((roll.x, roll.y, roll.z)).dot(d)))).normalized()
                w = w @ Quaternion().slerp(swing, .55)
            else:
                w = (basis(hdir, pnorm) @ basis(d, palm).transposed()).to_quaternion()
        if tag in curl and kind in ("fingers", "fingertips", "thumb"):
            o, d, palm = FRAMES[tag]
            ax = d.cross(palm)
            k = curl[tag][("fingers", "fingertips", "thumb").index(kind)]
            if kind == "thumb" and not isinstance(k, (int, float)):
                h, t_, _ = BONES[name]
                world[name] = w = base @ (t_ - h).rotation_difference(d * k[0] + palm * k[1] - Y * k[2])
                local[name] = base.inverted() @ w
                continue
            w = base @ Quaternion(ax if kind != "thumb" else (Y * -1).cross(palm).normalized(), math.radians(k))
        world[name] = w
        local[name] = base.inverted() @ w
    for pb in arm.pose.bones:
        rest = pb.bone.matrix_local.to_quaternion()
        pb.rotation_quaternion = rest.inverted() @ local[pb.name] @ rest
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = arm.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ drop
    hips.keyframe_insert("location", frame=frame)


def clip(name, keys, exported=True):
    arm.animation_data.action = bpy.data.actions.new(name)
    previous = {}
    for f, kw in keys:
        pose(f, **kw)
    act, slot = arm.animation_data.action, arm.animation_data.action_slot
    for fc_name in {fc.data_path for fc in act.fcurves if fc.data_path.endswith("rotation_quaternion")}:
        quad = sorted((fc for fc in act.fcurves if fc.data_path == fc_name), key=lambda fc: fc.array_index)
        for k in range(1, len(quad[0].keyframe_points)):                  # keep neighbouring keys on the same side, so nothing spins
            if sum(fc.keyframe_points[k - 1].co.y * fc.keyframe_points[k].co.y for fc in quad) < 0:
                for fc in quad:
                    for h in ("co", "handle_left", "handle_right"):
                        getattr(fc.keyframe_points[k], h).y *= -1
        for fc in quad:
            fc.update()
    if not exported:                     # a pose kept in the .blend for posing scenes, never in the .glb
        act.use_fake_user = True
        arm.animation_data.action = None
        return act, slot
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    arm.animation_data.action = None
    return act, slot


def stand(breath=0.0, look=0.0):
    return dict(turns={"upper_arm_L": [(Y, 25 - breath), (X, 3)], "upper_arm_R": [(Y, -25 + breath), (X, 3)], "forearm_L": [(X, -13)], "forearm_R": [(X, -13)],
                       "chest": [(X, breath * .8)], "head": [(X, -breath * .6), (Z, look)]},
                curl={"L": (14, 18, 6), "R": (14, 18, 6)})


def both(wrist, hdir, pnorm, hint=(.6, .5, -.6)):
    return {t: tuple(Vector((s_ * v[0], v[1], v[2])) for v in (wrist, hdir, pnorm, hint)) for t, s_ in (("L", 1), ("R", -1))}


def meet(lift=0.0, nod=0):                    # fingertips together, a closed book
    return dict(turns={"head": [(X, 8 + nod)], "chest": [(X, 2)]}, reach=both((.093, -.262, 1.045 + lift), (-.37, -.30, .88), (-1, 0, -.40)),
                curl={"L": (4, 8, 0), "R": (4, 8, 0)})


def spread(w=0.0):                            # palms turn up and apart, the book opened toward the guest
    return dict(turns={"head": [(X, 3)], "chest": [(X, 0)]}, reach=both((.135 + w, -.270, 1.03), (.42, -.80, .42), (-.42, .20, .88)),
                curl={"L": (6, 8, -4), "R": (6, 8, -4)})


idle = clip("Idle", [(1, stand()), (31, stand(1.5, 4)), (61, stand(0, 0)), (91, stand(1.5, -5)), (121, stand())])
greeting = clip("Greeting", [(1, stand()), (20, meet()), (34, meet(.004, 5)), (56, spread()), (76, spread(.012)), (100, stand())])


def seated(breath=0.0, look=0.0, left=0.0, right=0.0):
    """Hips 0.49 m up, for a seat 0.42 m high; hands on a sloped desk about 0.72 m high in front."""
    hands = both((.150, -.355, .775), (-.12, -.95, -.20), (0, .20, -.98))
    hands["L"] = (hands["L"][0] + Vector((0, left, 0)), *hands["L"][1:])
    hands["R"] = (hands["R"][0] + Vector((right, 0, 0)), *hands["R"][1:])
    legs = {}
    for t, s_ in (("L", 1), ("R", -1)):
        legs[f"thigh_{t}"] = [(X, -86), (Z, s_ * 5)]
        legs[f"shin_{t}"] = [(X, 84)]
        legs[f"foot_{t}"] = [(X, 2)]
    return dict(turns={"spine": [(X, 2)], "chest": [(X, 3 + breath)], "neck": [(X, 1)], "head": [(X, 6 - breath), (Z, look)], **legs},
                reach=hands, curl={"L": (10, 14, 4), "R": (10, 14, 4)}, drop=(0, .04, -.395))


sit = clip("Seated", [(1, seated()), (31, seated(1, 6, -.02, 0)), (61, seated(0, 0, 0, .02)), (91, seated(1, -8, 0, 0)), (121, seated())])

FIST = (90, 88, (.45, .89, .02))                                        # fingers right round a grip, thumb closing the ring
HOLDS = {   # wrist, hand direction, palm normal, elbow hint for each hand
    "Hold_Rod": dict(turns={"head": [(X, 2)]}, reach={"R": ((-.23, -.33, 1.08), (.45, -.85, .10), (.85, .45, 0), (-.6, .5, -.7)),
                                                      "L": ((.27, -.20, .98), (-.2, -.95, -.15), (-.85, .2, -.2), (.6, .5, -.7))}, curl={"R": FIST, "L": (20, 25, 5)}),
    "Hold_Emitter": dict(turns={"head": [(X, 5), (Z, 4)]}, reach={"R": ((-.115, -.23, 1.17), (0, -1, .05), (1, 0, 0), (-.8, .2, -.8)),
                                                                  "L": ((.035, -.415, 1.150), (-.45, -.85, .10), (-.2, 0, 1), (.7, .1, -.9))}, curl={"R": FIST, "L": (45, 50, 20)}),
    "Hold_Recorder": dict(turns={"head": [(X, 14)], "neck": [(X, 4)]}, reach={"R": ((-.155, -.29, 1.08), (.12, -.97, .10), (.35, 0, .94), (-.7, .4, -.8)),
                                                                             "L": ((.155, -.29, 1.08), (-.12, -.97, .10), (-.35, 0, .94), (.7, .4, -.8))}, curl={"R": (22, 26, 20), "L": (22, 26, 20)}),
}
for name, kw in HOLDS.items():
    clip(name, [(1, kw)], exported=False)

# ---------------------------------------------------------------- export
for t in arm.animation_data.nla_tracks:
    t.mute = False
scene.frame_start, scene.frame_end = 1, 121
face, tone = lorune_head.fit(arm, "mid")
lorune_head.skin_color(MATS, tone)
lorune_head.export(os.path.join(HERE, "lorune_crew.glb"), (arm, body, face, bpy.data.objects["Hand_L"], bpy.data.objects["Hand_R"]))
print("CREW triangles", lorune_head.triangles(body, face), "head", lorune_head.triangles(face))
lorune_head.merge(body, face)
for t in arm.animation_data.nla_tracks:
    t.mute = True

# ---------------------------------------------------------------- presentation scene, not exported
world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.42, .43, .45, 1)


def studio_floor():
    """A plain mid-gray floor that curves up into a wall on every side, so no horizon shows."""
    rings, n = [(0.0001, 0), (5, 0), (6, .15), (7, .6), (7.8, 1.5), (8, 3), (8, 14)], 64
    pts = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for r, z in rings for k in range(n)]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n)]
    me = bpy.data.meshes.new("Studio floor")
    me.from_pydata(pts, [], faces)
    me.shade_smooth()
    ob = bpy.data.objects.new("Studio floor", me)
    bpy.context.collection.objects.link(ob)
    gray = material("Floor", (.07, .072, .075), 0, 1)
    glow = gray.node_tree.nodes["Principled BSDF"].inputs        # mostly self-lit, so floor and wall read as one even gray
    glow["Emission Color"].default_value, glow["Emission Strength"].default_value = (.15, .154, .16, 1), 1
    glow["Specular IOR Level"].default_value = 0
    me.materials.append(gray)
    return ob


def area(loc, energy, size, color, target=(0, 0, 1.1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


area((-1.8, -2.6, 2.7), 130, 1.4, (1, .94, .86))
area((2.6, -1.6, 1.6), 45, 2, (.7, .85, 1))
area((1.2, 2.6, 2.6), 150, 1.2, (.75, .85, 1))
studio_floor()
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
FULL = "--final" in sys.argv
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
arm.animation_data.action, arm.animation_data.action_slot = idle
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lorune_crew.blend"))
os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)
for name, loc, target, lens, (act, slot), f, size in (
        ("8_crew_front", (-1.05, -4.1, 1.30), (0, 0, .87), 74, idle, 1, (900, 1200)),
        ("9_crew_back", (1.7, 3.8, 1.45), (0, 0, .87), 73, idle, 1, (900, 1200)),
        ("10_crew_face", (-.42, -1.15, 1.58), (0, -.02, 1.52), 74, idle, 1, (1000, 1000)),
        ("11_crew_greeting", (-.5, -3.3, 1.45), (0, -.05, 1.12), 74, greeting, 66, (1000, 1000)),
        ("test_meet", (-.5, -3.3, 1.45), (0, -.05, 1.12), 74, greeting, 27, (700, 700)),
        ("test_seated", (-2.6, -2.2, 1.2), (0, -.2, .65), 60, sit, 1, (700, 700))):
    arm.animation_data.action, arm.animation_data.action_slot = act, slot
    scene.frame_set(f)
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = size if FULL else [v * 6 // 10 for v in size]
    if FULL and name.startswith("test"):
        continue
    out = os.path.join(HERE, "renders") if not name.startswith("test") else os.path.join(HERE, "test-renders")
    scene.render.filepath = os.path.join(os.path.abspath(out), name + ".png")
    bpy.ops.render.render(write_still=True)
    if name.startswith("test"):
        print("TEST RENDER", scene.render.filepath)
mesh.calc_loop_triangles()
print("BUILD OK triangles:", len(mesh.loop_triangles), "height: %.3f" % max(v.co.z for v in mesh.vertices),
      "most bones on a vertex:", max(len(v.groups) for v in mesh.vertices))
