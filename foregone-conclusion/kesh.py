"""The Kesh body, skeleton, clothes and poses, shared by build_character.py, build_civilians.py and build_eva_suit.py.

Every Kesh is made to one pattern: 1.95 m, broad, four fingers and a thumb, the same face and the same skin. Only rank and
clothes differ. The head comes from tools/head_model.py. Bones use the names all crews share. Metres, feet on the
origin, facing -Y, left hand at +X. The skinning and posing helpers follow open-horizon/marowen.py.
"""
import os
import sys

HERE_ = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE_, os.path.join(HERE_, "..", "tools")]
from kit import *  # noqa: E402,F403
from mathutils import Quaternion  # noqa: E402
from face_species import dressed  # noqa: E402
import head_model  # noqa: E402

ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.240, .005, 1.495))
UPPER, FORE = .305, .580                                             # elbow and wrist, measured down the arm
KNUCKLE, MIDDLE = FORE + .100, FORE + .146
CHIN, TOP = 1.694, 1.950
rad = math.radians
T = Matrix.Translation
S = {"L": 1, "R": -1}


def R(deg, axis):
    return Matrix.Rotation(rad(deg), 4, axis)


def link(ob, parent):
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


def inward(tag):
    """Out of the palm, with the arm at rest."""
    return Vector((-S[tag] * .766, 0, -.643))


BONES = {
    "hips": ((0, 0, .995), (0, 0, 1.13), None),
    "spine": ((0, 0, 1.13), (0, 0, 1.32), "hips"),
    "chest": ((0, 0, 1.32), (0, .008, 1.59), "spine"),
    "neck": ((0, .008, 1.59), (0, .004, 1.69), "chest"),
    "head": ((0, .004, 1.69), (0, .004, 1.95), "neck"),
}
for tag, sx in S.items():
    at = lambda t, y=0, n=0, sx=sx, tag=tag: tuple(Vector((sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y + y, SHOULDER.z + ARM_DIR.z * t)) + inward(tag) * n)
    BONES[f"shoulder_{tag}"] = ((sx * .05, .005, 1.54), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(FORE), at(KNUCKLE), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(KNUCKLE), at(MIDDLE), f"hand_{tag}")
    BONES[f"fingertips_{tag}"] = (at(MIDDLE), at(FORE + .19), f"fingers_{tag}")
    BONES[f"thumb_{tag}"] = (at(FORE + .034, -.030, .006), at(FORE + .088, -.074, .010), f"hand_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .108, 0, .975), (sx * .116, -.004, .535), "hips")
    BONES[f"shin_{tag}"] = ((sx * .116, -.004, .535), (sx * .122, .014, .098), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .122, .014, .098), (sx * .128, -.155, .032), f"shin_{tag}")
BONES = {n: (Vector(h), Vector(t), p) for n, (h, t, p) in BONES.items()}

# Horizontal sections: z, half width, half depth, y centre
PELVIS = [(.893, .050, .060, .012), (.905, .105, .092, .012), (.940, .158, .112, .007), (.985, .180, .124, .005), (1.05, .184, .133, .003), (1.10, .168, .120, 0)]
TORSO = [(1.045, .186, .133, .002), (1.10, .183, .131, 0), (1.18, .193, .135, -.001), (1.28, .222, .148, -.002), (1.38, .247, .159, 0), (1.45, .250, .155, .002),
         (1.51, .240, .140, .006), (1.555, .203, .122, .010), (1.592, .134, .103, .012), (1.615, .092, .093, .012)]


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


class Body:
    """Collects skinned shapes. Each shape lists the bones allowed to move it."""

    def __init__(self):
        self.bm, self.owners = bmesh.new(), []

    def skin(self, loops, mat, bones, cap=True, closed=True, smooth=True):
        bm = self.bm
        vs = [[bm.verts.new(p) for p in loop] for loop in loops]
        n, faces = len(vs[0]), []
        for a, b in zip(vs, vs[1:]):
            for k in range(n if closed else n - 1):
                faces.append(bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])))
        if cap:
            faces += [bm.faces.new(vs[0]), bm.faces.new(vs[-1])]
        for f in faces:
            f.material_index, f.smooth = mat, smooth
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        self.owners.append(([v for loop in vs for v in loop], bones))

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
        self.skin([[Vector(((x(z) if callable(x) else x) + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z))
                    for k in range(sides)] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)

    def tube(self, origin, direction, rows, mat, bones, wide=(0, 1, 0), sides=20, per=3, cap=True):
        """rows: distance, radius along `wide`, radius across it."""
        d, wide = Vector(direction).normalized(), Vector(wide)
        v = d.cross(wide).normalized()
        self.skin([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
                    for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones, cap)

    def band(self, rows, z0, z1, g, mat, bones, sides=40):
        self.skin([[surf(rows, z, 2 * math.pi * k / sides, gg) for k in range(sides)] for z, gg in ((z0, -.004), (z0 + .002, g), (z1 - .002, g), (z1, -.004))],
                  mat, bones, cap=False)

    def blob(self, center, size, mat, bones, rot=None, u=18, v=10):
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=T(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1)))
        for f in {f for q in geo["verts"] for f in q.link_faces}:
            f.material_index, f.smooth = mat, True
        self.owners.append((geo["verts"], bones))

    def block(self, m, size, mat, bones, bevel=.004):
        geo = bmesh.ops.create_cube(self.bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
        vs = geo["verts"]
        if bevel:
            out = bmesh.ops.bevel(self.bm, geom=list({e for v in vs for e in v.link_edges}), offset=bevel, segments=1, affect="EDGES")
            vs = list({v for f in out["faces"] for v in f.verts} | {v for v in vs if v.is_valid})
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mat
        self.owners.append((vs, bones))

    def adopt(self, before, bones):
        """Gives bones to everything added straight to self.bm since before = set(self.bm.verts) was taken."""
        self.owners.append(([v for v in self.bm.verts if v not in before], bones))

    def build(self, name, mats, sharp=42, extra=None):
        """Mesh, weights (at most four bones a vertex), UVs and armature. Returns (rig, body)."""
        bm = self.bm
        bm.verts.index_update()

        def distance(p, a, b):
            ab = b - a
            t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
            return (p - (a + ab * t)).length
        groups = {}
        for verts, bones in self.owners:
            for v in verts:
                w = {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 if len(bones) > 1 else 1 for b in bones}
                if {"thigh_L", "thigh_R", "hips"} <= {*bones}:          # jacket skirt: only the hem follows the legs
                    pull = min(max((1.03 - v.co.z) / .20, 0), 1) * .55
                    pull *= 1 + 2.5 * min(max(-v.co.y / .12, 0), 1)     # the front panel rides up on a raised knee
                    pull *= 1 - .6 * min(max(v.co.y / .08, 0), 1)       # and the back stays over the seat
                    for b in ("thigh_L", "thigh_R"):
                        w[b] *= pull
                best = sorted(w.items(), key=lambda i: -i[1])[:4]
                total = sum(x for _, x in best)
                for b, x in best:
                    if x / total > .01:
                        groups.setdefault(b, []).append((v.index, x / total))
        used = sorted({f.material_index for f in bm.faces})
        for f in bm.faces:
            f.material_index = used.index(f.material_index)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=rad(sharp))
        for i in used:
            mesh.materials.append(mats[i])
        body = link(bpy.data.objects.new(name, mesh), None)
        for b, items in groups.items():
            g = body.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        unwrap([body])
        rig = link(bpy.data.objects.new(name + "Rig", bpy.data.armatures.new(name + "Rig")), None)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for n, (h, t, parent) in {**BONES, **(extra or {})}.items():
            eb = rig.data.edit_bones.new(n)
            eb.head, eb.tail = h, t
            if parent:
                eb.parent = rig.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        body.parent = rig
        body.modifiers.new("Armature", "ARMATURE").object = rig
        rig.animation_data_create()
        return rig, body


def palm(tag):
    """Rest matrix of the Hand empty: at the middle of the closed fist, -Y along the forearm, +Z to the thumb side."""
    d = Vector((S[tag] * ARM_DIR.x, 0, ARM_DIR.z))
    m = Matrix((d.cross(Vector((0, 1, 0))), -d, Vector((0, -1, 0)))).transposed().to_4x4()
    m.translation = Vector((S[tag] * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (FORE + .082) + inward(tag) * .040
    return m


def fist(rig, tag, qh, curl=1.0, thumb=1.0):
    """Closes the fingers of a hand already turned to qh. curl 1 fits a tool grip of about 4 cm."""
    s = S[tag]
    d = Vector((s * ARM_DIR.x, 0, ARM_DIR.z))
    turn_to(rig, f"fingers_{tag}", qh @ Quaternion((0, 1, 0), rad(s * 78 * curl)))
    turn_to(rig, f"fingertips_{tag}", qh @ Quaternion((0, 1, 0), rad(s * 172 * curl)))
    over = Vector((0, -1, 0)).cross(inward(tag))
    turn_to(rig, f"thumb_{tag}", qh @ Quaternion(d, rad(62 * thumb) * (1 if over.dot(d) > 0 else -1)) @ Quaternion((0, 1, 0), rad(s * 22 * thumb)))


def turn_to(rig, name, q):
    """Gives a bone the rotation q (measured from its rest pose) in the rig's axes, whatever its parents do."""
    pb = rig.pose.bones[name]
    pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()
    pb.matrix = Matrix.LocRotScale(pb.matrix.translation, q @ pb.bone.matrix_local.to_quaternion(), None)
    bpy.context.view_layer.update()


def place_hand(rig, tag, target, elbow=(0, .4, -1), curl=1.0):
    """Two-bone reach: puts the Hand empty on target (rig axes) with the elbow toward the given direction, and closes the fist."""
    sx = 1 if tag == "L" else -1
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    grip = palm(tag)
    qh = (target.to_3x3() @ grip.to_3x3().inverted()).to_quaternion()
    wrist_rest = BONES[f"hand_{tag}"][0]
    wrist = target.translation - qh @ (grip.translation - wrist_rest)
    bpy.context.view_layer.update()
    s = rig.pose.bones[f"upper_arm_{tag}"].head.copy()
    a, b = UPPER, FORE - UPPER
    line = wrist - s
    reach = min(max(line.length, abs(a - b) + .01), a + b - .002)
    line.normalize()
    pole = Vector(elbow) - line * Vector(elbow).dot(line)
    pole.normalize()
    c = (a * a + reach * reach - b * b) / (2 * a * reach)
    e = s + line * (a * c) + pole * (a * math.sqrt(max(1 - c * c, 0)))
    back = Vector((0, 1, 0))
    for name, v in ((f"upper_arm_{tag}", e - s), (f"forearm_{tag}", s + line * reach - e)):
        q = d.rotation_difference(v.normalized())
        side, want = q @ back, qh @ back                             # share the hand's twist along the arm
        u = v.normalized()
        side, want = (side - u * side.dot(u)).normalized(), (want - u * want.dot(u))
        if want.length > 1e-4:
            ang = side.angle(want.normalized()) * (1 if side.cross(want).dot(u) > 0 else -1)
            q = Quaternion(u, ang * (.35 if "upper" in name else .75)) @ q
        turn_to(rig, name, q)
    turn_to(rig, f"hand_{tag}", qh)
    fist(rig, tag, qh, curl)
    return (target.translation - (rig.pose.bones[f"hand_{tag}"].matrix @ rig.data.bones[f"hand_{tag}"].matrix_local.inverted() @ grip).translation).length


def place_foot(rig, tag, ankle, pitch=0.0, knee=(0, -1, 0)):
    """Two-bone reach for a leg: ankle in rig axes, pitch lifts the heel (degrees)."""
    hip, k, a = (BONES[f"{n}_{tag}"][0] for n in ("thigh", "shin", "foot"))
    bpy.context.view_layer.update()
    s = rig.pose.bones[f"thigh_{tag}"].head.copy()
    la, lb = (k - hip).length, (a - k).length
    line = Vector(ankle) - s
    reach = min(max(line.length, abs(la - lb) + .01), la + lb - .001)
    line.normalize()
    pole = Vector(knee) - line * Vector(knee).dot(line)
    pole.normalize()
    c = (la * la + reach * reach - lb * lb) / (2 * la * reach)
    e = s + line * (la * c) + pole * (la * math.sqrt(max(1 - c * c, 0)))
    turn_to(rig, f"thigh_{tag}", (k - hip).rotation_difference(e - s))
    turn_to(rig, f"shin_{tag}", (a - k).rotation_difference(s + line * reach - e))
    turn_to(rig, f"foot_{tag}", Quaternion((1, 0, 0), rad(pitch)))


def bake(rig, name, frames, step, act_on, linear=True):
    """Clip from a function: act_on(u) poses the rig for u in 0..1, sampled every `step` frames."""
    rig.animation_data.action = bpy.data.actions.new(name)
    last = {}
    marks = list(range(1, frames + 1, step))
    if marks[-1] != frames:
        marks.append(frames)
    for frame in marks:
        act_on((frame - 1) / (frames - 1))
        for pb in rig.pose.bones:
            if pb.name in last and pb.rotation_quaternion.dot(last[pb.name]) < 0:
                pb.rotation_quaternion.negate()
            last[pb.name] = pb.rotation_quaternion.copy()
            if pb.name in BONES:
                pb.keyframe_insert("rotation_quaternion", frame=frame)
        rig.pose.bones["hips"].keyframe_insert("location", frame=frame)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    for fc in act.layers[0].strips[0].channelbag(slot).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if linear else "BEZIER"
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    s = track.strips.new(name, 1, act)
    if s.action_slot is None:
        s.action_slot = slot
    track.mute = True
    rig.animation_data.action = None
    return act, slot


def attach(rig, name, bone, m):
    """Empty fixed to a bone, given its rest-pose matrix in the rig's space."""
    e = empty(name, .05, rig)
    e.parent_type, e.parent_bone = "BONE", bone
    bpy.context.view_layer.update()
    e.matrix_world = rig.matrix_world @ m
    return e


def hand(body, tag, mat, fat=1.0, sides=10):
    """Palm, four fingers and a thumb."""
    d = Vector((S[tag] * ARM_DIR.x, 0, ARM_DIR.z))
    o = Vector((S[tag] * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    f = lambda v: v * fat
    body.tube(o, d, [(FORE - .030, f(.031), f(.027)), (FORE, f(.031), f(.024)), (FORE + .03, f(.042), f(.0215)), (FORE + .07, f(.0480), f(.0195)), (FORE + .100, f(.0465), f(.0170)),
                     (FORE + .112, f(.040), f(.011))], mat, [f"hand_{tag}"], sides=20)
    for i, long in enumerate((.084, .094, .088, .070)):
        u = i - 1.5
        base = o + d * (KNUCKLE - .004) + Vector((0, u * .0236 * (1 + (fat - 1) * .7), 0))
        fan = (d + Vector((0, u * .035, 0))).normalized()
        body.tube(base, fan, [(-.008, f(.0110), f(.0125)), (long * .3, f(.0122), f(.0122)), (long * .55, f(.0117), f(.0115)), (long * .86, f(.0102), f(.0098)), (long * .97, f(.0070), f(.0066)),
                              (long, f(.0025), f(.0025))], mat, [f"fingers_{tag}", f"fingertips_{tag}"], sides=sides)
    a, b = BONES[f"thumb_{tag}"][:2]
    v = (b - a).normalized()
    body.tube(a - v * .012, v, [(0, f(.016), f(.0165)), (.025, f(.0165), f(.0165)), (.055, f(.0142), f(.0138)), (.078, f(.0108), f(.0104)), (.088, f(.0035), f(.0035))], mat, [f"thumb_{tag}"],
              wide=inward(tag), sides=sides)


def head(rig, age="served"):
    """The one Kesh face at one of its ages (new, served, long_served), fitted to the collar. Returns the head object.
    The ages are the faces of people-kit/spec.json: the plates laid over the hinge of the jaw grow by one every few years."""
    with open(os.path.join(HERE, "people-kit", "spec.json"), encoding="utf-8") as f:
        face = json.load(f)["faces"][age]["head"]
    s = dressed("kesh")
    s["head"] = {**s["head"], **{k: {**s["head"][k], **v} if isinstance(v, dict) else v for k, v in face.items()}}
    o = head_model.build("kesh", s, floor=NECK_FLOOR)
    head_model.attach(o, rig, TOP, CHIN, y=HEAD_Y)
    return o


def batch_mark(rig, face, mat):
    """The batch: three upright bars and a dot on the left of the neck, below the jaw. Lies on the skin and moves with it."""
    v = np.array([q.co for q in face.data.vertices])
    tree = BVHTree.FromPolygons([Vector(q) for q in v], [tuple(p.vertices) for p in face.data.polygons])
    names = {g.index: g.name for g in face.vertex_groups}
    pts, faces, weights = [], [], []
    for a, z0, z1, w in ((108, -.009, .009, 2.2), (116, -.009, .009, 2.2), (124, -.009, .009, 2.2), (132, -.003, .003, 2.2)):
        n = len(pts)
        for i in range(4):
            for q in (-w, w):
                d = Vector((math.sin(rad(a + q)), -math.cos(rad(a + q)), 0))
                o = Vector((0, .003, MARK_Z + z0 + (z1 - z0) * i / 3))
                hit = tree.ray_cast(o + d * .3, -d, .3)
                pts.append(hit[0] + hit[1] * .0007)
                near = min(face.data.polygons[hit[2]].vertices, key=lambda k: (face.data.vertices[k].co - hit[0]).length)
                weights.append({names[g.group]: g.weight for g in face.data.vertices[near].groups})
        faces += [(n + 2 * i, n + 2 * i + 1, n + 2 * i + 3, n + 2 * i + 2) for i in range(3)]
    me = bpy.data.meshes.new("BatchMark")
    me.from_pydata(pts, [], faces)
    me.materials.append(mat)
    ob = link(bpy.data.objects.new("BatchMark", me), rig)
    for b in ("head", "neck"):
        g = ob.vertex_groups.new(name=b)
        for i, w in enumerate(weights):
            if w.get(b, 0) > .001:
                g.add([i], w[b], "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    unwrap([ob])
    return ob


NECK_FLOOR, HEAD_Y, MARK_Z = -.190, -.008, 1.700


def pose_rig(rig, turns, at=(0, 0, 0)):
    """turns: bone -> [(axis, degrees), ...] in the rig's own axes, added to whatever the parent bone already does.
    The axis "roll" twists the bone around its own length. at moves the hips."""
    done = {}
    for name in BONES:                                               # parents come first in BONES
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        r = pb.bone.matrix_local.to_quaternion()
        above = done[pb.parent.name] if pb.parent else Quaternion()
        q = above.copy()
        for axis, deg in turns.get(name, ()):
            q = Quaternion(q @ (pb.bone.tail_local - pb.bone.head_local).normalized() if axis == "roll" else axis, rad(deg)) @ q
        done[name] = q
        pb.rotation_quaternion = r.inverted() @ above.inverted() @ q @ r
    hips = rig.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_quaternion().inverted() @ Vector(at)


def rig_clip(rig, name, keys):
    """keys: (frame, turns[, hip offset])."""
    rig.animation_data.action = bpy.data.actions.new(name)
    last = {}
    for frame, turns, *at in keys:
        pose_rig(rig, turns, *at)
        for pb in rig.pose.bones:
            if pb.name in last and pb.rotation_quaternion.dot(last[pb.name]) < 0:
                pb.rotation_quaternion.negate()
            last[pb.name] = pb.rotation_quaternion.copy()
            pb.keyframe_insert("rotation_quaternion", frame=frame)
        rig.pose.bones["hips"].keyframe_insert("location", frame=frame)
    act, slot = rig.animation_data.action, rig.animation_data.action_slot
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    s = track.strips.new(name, 1, act)
    if s.action_slot is None:
        s.action_slot = slot
    track.mute = True
    rig.animation_data.action = None
    return act, slot


def show(rig, clip_, frame):
    rig.animation_data.action, rig.animation_data.action_slot = clip_
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def export_rig(rig, name, last):
    """The rig, its meshes and every clip."""
    rig.animation_data.action = None
    pose_rig(rig, {})
    for t in rig.animation_data.nla_tracks:
        t.mute = False
    faces = [o.data.shape_keys for o in rig.children_recursive if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data]
    for t in (t for k in faces for t in k.animation_data.nla_tracks):
        t.mute = False
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, last
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [rig, *rig.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, name + ".glb"), export_format="GLB", use_selection=True, export_apply=False,
                              export_morph=True, export_skins=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_anim_slide_to_zero=True)
    for t in [*rig.animation_data.nla_tracks, *(t for k in faces for t in k.animation_data.nla_tracks)]:
        t.mute = True


def stand(breath=0.0, look=0.0):
    return {"upper_arm_L": [(Y, 27 - breath)], "upper_arm_R": [(Y, -27 + breath)], "forearm_L": [(X, -14)], "forearm_R": [(X, -14)],
            "fingers_L": [(Y, 16)], "fingers_R": [(Y, -16)], "chest": [(X, breath * .8)], "head": [(X, -breath * .6), (Z, look)]}


SEAT_DROP = .400                                                     # hips above the floor when seated on the bridge seats: 0.575 m


def seated(breath=0.0, look=0.0):
    """Upright on a 0.50 m seat, hands on the thighs."""
    p = {"chest": [(X, breath)], "head": [(X, -breath * .7), (Z, look)]}
    for tag, s in S.items():
        p[f"thigh_{tag}"] = [(X, -85), (Z, s * 5)]
        p[f"shin_{tag}"] = [(X, 85)]
        p[f"upper_arm_{tag}"] = [(Y, s * 30), (X, -26)]
        p[f"forearm_{tag}"] = [("roll", -s * 40), (X, -40), (Z, -s * 12)]
        p[f"fingers_{tag}"] = [(Y, s * 12)]
        p[f"fingertips_{tag}"] = [(Y, s * 14)]
    return p


def torus(b, p, r, t, mat, bones, axis, n=16, m=8):
    """Ring of tube radius t."""
    q = Vector(axis).to_track_quat("Z", "Y")
    loops = [[Vector(p) + q @ Vector(((r + t * math.cos(w)) * math.cos(a), (r + t * math.cos(w)) * math.sin(a), t * math.sin(w)))
              for w in (2 * math.pi * k / m for k in range(m))] for a in (2 * math.pi * k / n for k in range(n + 1))]
    b.skin(loops, mat, bones, cap=False)


def cord(b, pts, mat, bones, r=.0032, knots=()):
    """Knotted cord through the given points. knots: which points carry a knot."""
    pts = [Vector(p) for p in pts]
    loops = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = t.orthogonal().normalized()
        w = t.cross(u)
        loops.append([p + (u * math.cos(a) + w * math.sin(a)) * r for a in (2 * math.pi * k / 6 for k in range(6))])
    b.skin(loops, mat, bones)
    for i in knots:
        b.blob(pts[i], (r * 2.1, r * 2.1, r * 1.8), mat, bones, u=8, v=6)


def patch(b, rows, z0, z1, a0, a1, lift, mat, bones, nz=4, na=6, sink=.004):
    """Panel lying on the body between two heights and two angles (degrees; -90 is the front)."""
    loops = []
    for i in range(nz + 1):
        z = z0 + (z1 - z0) * i / nz
        ang = [rad(a0 + (a1 - a0) * k / na) for k in range(na + 1)]
        loops.append([surf(rows, z, a, lift) for a in ang] + [surf(rows, z, a, -sink) for a in ang[::-1]])
    b.skin(loops, mat, bones)


def limb(tag):
    """Start and direction of the arm at rest."""
    return Vector((S[tag] * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((S[tag] * ARM_DIR.x, 0, ARM_DIR.z))


def collar(b, mat, top=1.662, r=.0850, grow=0.0):
    """Low standing collar, closed inside, a little higher at the back."""
    loops = []
    for h, g in ((0, .004), (.45, .005), (.92, .006), (1, .002), (1, -.003), (.90, -.006), (.78, -.011), (.3, -.012)):
        loops.append([Vector(((r + g + grow) * math.cos(a), .007 + (r - .001 + g + grow) * math.sin(a), 1.602 + h * (top - 1.602 + .010 * math.sin(a))))
                      for a in (2 * math.pi * k / 40 for k in range(40))])
    b.skin(loops, mat, ["chest", "neck"], cap=False)


ARM = [(0, .077, .073), (.05, .081, .076), (.14, .077, .072), (.24, .066, .063), (.305, .062, .059), (.36, .066, .061), (.45, .058, .053), (FORE - .02, .045, .041), (FORE, .044, .040)]


def sleeves(b, mat, k=1.0, end=FORE - .020):
    for tag in S:
        o, d = limb(tag)
        rows = [(-.068, .010, .010), (-.060, .030, .034), (-.036, .050, .055), (0, .064, .068), (.05, .076, .075), *ARM[2:]]
        rows = [r for r in rows if r[0] < end - .02] + [(end, *[at_t(rows, end)[i] for i in (0, 1)])]
        b.tube(o, d, [(t, p * k, q * k) for t, p, q in rows], mat, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], sides=24)


def at_t(rows, t):
    for (t0, a0, b0), (t1, a1, b1) in zip(rows, rows[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0)
            return a0 + (a1 - a0) * u, b0 + (b1 - b0) * u
    return rows[-1][1:]


def cuff(b, tag, t0, t1, grow, mat, bones=None):
    """Ring round the sleeve between two distances down the arm."""
    o, d = limb(tag)
    (a0, b0), (a1, b1) = at_t(ARM, t0), at_t(ARM, t1)
    b.tube(o, d, [(t0, a0 - .004, b0 - .004), (t0 + .002, a0 + grow, b0 + grow), (t1 - .002, a1 + grow, b1 + grow), (t1, a1 - .004, b1 - .004)], mat,
           bones or ([f"upper_arm_{tag}"] if t1 < UPPER else [f"forearm_{tag}"]), per=1, sides=24, cap=False)


def legs(b, mat, k=1.0, low=.36):
    b.stack(PELVIS, mat, ["hips"], sides=40)
    for tag, sx in S.items():
        b.stack([(z, p * k, q * k, y) for z, p, q, y in ((low, .058, .064, .012), (.44, .060, .067, .008), (.535, .063, .069, -.002), (.64, .075, .083, -.001), (.78, .092, .103, .001), (.88, .095, .110, .002),
                 (.945, .086, .108, .003), (.995, .066, .100, .004), (1.03, .040, .070, .005))], mat, [f"thigh_{tag}", f"shin_{tag}"], x=lambda z, sx=sx: sx * (.121 - .013 * min(max((z - .45) / .40, 0), 1)), sides=28)


def skirt(b, z1, mat, flare, z0=1.058, grow=.004, sides=48):
    """Hanging cloth from the waist to z1, open below, moved by the hips and thighs."""
    _, a, d, c = at_z(TORSO, z0)
    n = max(3, round((z0 - z1) / .035))
    outer = [(z0 + (z1 - z0) * i / n, grow + flare * (i / n) ** .8) for i in range(n + 1)]
    rows = [(z0 - .004, -.010)] + outer + [(z1 + .001, grow + flare - .007), (z1 + .05, grow + flare * .7 - .010)]
    b.skin([[Vector(((a + g) * math.cos(t), c + (d + g * 1.9) * math.sin(t), z)) for t in (2 * math.pi * k / sides for k in range(sides))] for z, g in rows], mat, ["hips", "thigh_L", "thigh_R"], cap=False)


def boots(b, mat, top=.42):
    for tag, sx in S.items():
        rows = [(0, .054, .142, -.045), (.014, .058, .148, -.045), (.036, .058, .147, -.044), (.066, .055, .128, -.034), (.095, .053, .096, -.012), (.125, .055, .074, .010),
                 (.20, .060, .069, .014), (.30, .070, .078, .012), (.40, .071, .079, .009), (.42, .069, .077, .009)]
        rows = [r for r in rows if r[0] < top - .012] + [tuple([top, *at_z(rows, top)[1:]])]
        b.stack(rows, mat, [f"shin_{tag}", f"foot_{tag}"], x=sx * .121, sides=28)


PAINT = dict(skin=("Kesh skin", (.30, .33, .24), 0, .6), tunic=("Issue tunic", (.036, .026, .088), 0, .80), trousers=("Graphite cloth", (.036, .038, .044), 0, .85),
             boots=("Black boots", (.012, .012, .014), .1, .50), count=("Count mark", (.42, .66, .035), 0, .55), pale=("Pale issue", (.46, .49, .42), 0, .70),
             cord=("Knotted cord", (.45, .31, .045), 0, .85), shell=("Lacquered shell", (.010, .014, .042), .40, .28))


def paints(*names, **own):
    """Materials by name, in order, plus any of your own as name=(label, color, metallic, roughness)."""
    return {n: i for i, n in enumerate([*names, *own])}, [material(*{**PAINT, **own}[n]) for n in [*names, *own]]


def studio():
    """Plain mid-gray room for the character pictures. Returns the camera."""
    cam = camera_and_look()
    world = bpy.data.worlds.new("Studio")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.20, .205, .215, 1)
    for loc, e, size, col in (((-1.9, -2.9, 2.9), 170, 1.6, (1, .95, .88)), ((2.8, -1.8, 1.8), 60, 2, (.80, .88, 1)), ((1.3, 2.8, 2.8), 170, 1.3, (.84, .92, 1)), ((-2.0, 2.4, 1.6), 50, 1.3, (1, .95, .9))):
        lamp("Studio", "AREA", e, col, loc, Vector((0, 0, 1.1)) - Vector(loc), size=size)
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in ((-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0))])
    me = bpy.data.meshes.new("Floor")
    bm.to_mesh(me)
    floor = material("Studio floor", (.10, .10, .104), 0, .95)
    floor.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (.17, .174, .182, 1)
    floor.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1
    me.materials.append(floor)
    link(bpy.data.objects.new("StudioFloor", me), None)
    return cam


def view(cam, out, name, loc, target, lens, size=(900, 1200)):
    aim(cam, loc, target)
    cam.data.lens = lens
    shoot(out, name, size)


# ---------------------------------------------------------------- finished people, for pictures of other things
def person(filename):
    """Loads a finished .glb and returns its rig, at rest, with every clip muted."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, filename))
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        o.hide_render = True
        k = o.data.shape_keys if o.type == "MESH" else None
        for ad in (o.animation_data, k.animation_data if k else None):
            if ad:
                ad.action = None
                for t in ad.nla_tracks:
                    t.mute = True
        if k:
            for q in k.key_blocks[1:]:
                q.value = 0
    return rig


def strike(rig, clip, frame):
    """Leaves the rig in the pose of a clip at a frame, free to be posed further."""
    s = next(t for t in rig.animation_data.nla_tracks if t.name.split(".")[0] == clip).strips[0]
    rig.animation_data.action, rig.animation_data.action_slot = s.action, s.action_slot
    bpy.context.scene.frame_set(int(min(frame, s.frame_end)))
    bpy.context.view_layer.update()
    rig.animation_data.action = None
    bpy.context.view_layer.update()


def say(rig, **shapes):
    """Sets face shapes, such as viseme_aa=.5, smile=.4."""
    for o in rig.children_recursive:
        if o.type == "MESH" and o.data.shape_keys:
            for n, v in shapes.items():
                o.data.shape_keys.key_blocks[n].value = v


def frozen(rig, matrix, keep=lambda o: True):
    """Plain mesh copies of a posed person, standing at matrix. The rig can then be posed again."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in rig.children_recursive:
        if o.type == "MESH" and not o.name.startswith(("Collision", "Icosphere")) and keep(o):
            c = link(bpy.data.objects.new("Cast", bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)), None)
            c.matrix_world = matrix @ rig.matrix_world.inverted() @ o.matrix_world
            out.append(c)
    return out


def standing(x, y, z=0.0, yaw=0.0):
    """Where someone stands and which way they face, in degrees from -Y."""
    return T((x, y, z)) @ R(yaw, "Z")


def to_front(rig, tag, at, along=(0, -1, 0), thumb=(0, 0, 1), elbow=(0, .4, -1), curl=1.0):
    """Puts the middle of the palm at a point in the person's own space, forearm side pointing along, thumb toward thumb."""
    a = Vector(along).normalized()
    u = (Vector(thumb) - a * Vector(thumb).dot(a)).normalized()
    m = Matrix((a.cross(u), -a, u)).transposed()
    if m.determinant() < 0:
        m = Matrix((-a.cross(u), -a, u)).transposed()
    m = m.to_4x4()
    m.translation = Vector(at)
    err = place_hand(rig, tag, m, elbow, curl)
    if err > .004:
        print(f"REACH {tag}: hand is {err * 100:.1f} cm short")
    return m
