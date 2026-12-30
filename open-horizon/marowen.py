"""The Marowen body, skeleton and poses, shared by build_character.py and build_eva_suit.py.

About 1.75 m tall, sturdy and open-postured, with four-fingered hands (three fingers and a thumb). Heads come from marowen_faces.py. Bone names match the fleet's
bridge officer. Metres, feet on the origin, facing -Y, left hand at +X.
"""
from kit import *  # noqa: F403
from mathutils import Quaternion

ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.192, .005, 1.335))
UPPER, FORE = .275, .525                                             # elbow and wrist, measured down the arm
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

BONES = {
    "hips": ((0, 0, .90), (0, 0, 1.02), None),
    "spine": ((0, 0, 1.02), (0, 0, 1.20), "hips"),
    "chest": ((0, 0, 1.20), (0, .008, 1.41), "spine"),
    "neck": ((0, .008, 1.41), (0, .004, 1.49), "chest"),
    "head": ((0, .004, 1.49), (0, .004, 1.74), "neck"),
}
for tag, sx in (("L", 1), ("R", -1)):
    at = lambda t, sx=sx: (sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t)
    BONES[f"shoulder_{tag}"] = ((sx * .045, .005, 1.37), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(FORE), at(FORE + .10), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(FORE + .10), at(FORE + .18), f"hand_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .105, 0, .885), (sx * .114, -.004, .485), "hips")
    BONES[f"shin_{tag}"] = ((sx * .114, -.004, .485), (sx * .120, .012, .09), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .120, .012, .09), (sx * .126, -.14, .03), f"shin_{tag}")
BONES = {n: (Vector(h), Vector(t), p) for n, (h, t, p) in BONES.items()}

# Horizontal sections: z, half width, half depth, y centre
TORSO = [(.755, .222, .166, .004), (.86, .216, .160, .003), (.96, .200, .146, .002), (1.04, .186, .134, 0),
         (1.13, .190, .134, -.002), (1.23, .204, .138, -.003), (1.31, .210, .132, 0), (1.365, .188, .112, .006),
         (1.405, .124, .087, .013), (1.434, .066, .066, .017)]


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
        self.skin([[Vector((x + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z))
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

    def adopt(self, bones):
        """Gives bones to everything added straight to self.bm. New points can land anywhere in its order, so take all that have none."""
        owned = {v for verts, _ in self.owners for v in verts if v.is_valid}
        self.owners.append(([v for v in self.bm.verts if v not in owned], bones))

    def build(self, name, mats, sharp=42, extra=None):
        """Mesh, weights (at most four bones a vertex), UVs and armature. Returns (rig, body)."""
        bm = self.bm
        bm.verts.index_update()

        def distance(p, a, b):
            ab = b - a
            t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
            return (p - (a + ab * t)).length
        groups = {}
        assert sum(len(verts) for verts, _ in self.owners) == len(bm.verts), "every point needs bones, once"
        for verts, bones in self.owners:
            for v in verts:
                w = {b: 1 / max(distance(v.co, BONES[b][0], BONES[b][1]), .004) ** 5 if len(bones) > 1 else 1 for b in bones}
                if {"thigh_L", "thigh_R", "hips"} <= {*bones}:          # jacket skirt: only the hem follows the legs
                    pull = min(max((.90 - v.co.z) / .15, 0), 1) * .55
                    pull *= 1 + 2.5 * min(max(-v.co.y / .12, 0), 1)     # the front panel rides up on a raised knee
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
    sx = 1 if tag == "L" else -1
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    inner = Vector((-sx * .766, 0, -.643))                           # out of the palm
    m = Matrix((d.cross(Vector((0, 1, 0))), -d, Vector((0, -1, 0)))).transposed().to_4x4()
    m.translation = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (FORE + .065) + inner * .040
    return m


def turn_to(rig, name, q):
    """Gives a bone the rotation q (measured from its rest pose) in the rig's axes, whatever its parents do."""
    pb = rig.pose.bones[name]
    pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()
    pb.matrix = Matrix.LocRotScale(pb.matrix.translation, q @ pb.bone.matrix_local.to_quaternion(), None)
    bpy.context.view_layer.update()


def place_hand(rig, tag, target, elbow=(0, .4, -1), curl=97):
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
    turn_to(rig, f"fingers_{tag}", qh @ Quaternion((0, 1, 0), rad(sx * curl)))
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
    e = empty(name, rig, size=.05)
    e.parent_type, e.parent_bone = "BONE", bone
    bpy.context.view_layer.update()
    e.matrix_world = rig.matrix_world @ m
    return e


def hand(body, tag, mat, bones=None, fat=1.0, sides=12):
    """Palm, three broad fingers and a thumb."""
    sx = 1 if tag == "L" else -1
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    o = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    palm_bones, tips = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}"]
    f = lambda v: v * fat
    body.tube(o, d, [(FORE - .012, f(.027), f(.022)), (FORE + .02, f(.034), f(.020)), (FORE + .06, f(.043), f(.0185)), (FORE + .10, f(.043), f(.0165)),
                     (FORE + .116, f(.037), f(.012))], mat, palm_bones)
    for i, long in enumerate((.074, .084, .072)):
        base = o + d * (FORE + .104) + Vector((0, (-.0275 + i * .0275) * (1 + (fat - 1) * .5), 0))
        fan = (d + Vector((0, (i - 1) * .06, 0))).normalized()
        body.tube(base, fan, [(0, f(.0128), f(.0125)), (long * .5, f(.0120), f(.0115)), (long * .88, f(.0100), f(.0095)), (long, f(.0045), f(.0045))],
                  mat, tips, sides=sides)
    body.tube(o + d * (FORE + .032) + Vector((0, -.026, 0)), (d + Vector((0, -.78, 0))).normalized(),
              [(0, f(.0165), f(.016)), (.034, f(.0145), f(.0135)), (.062, f(.0118), f(.011)), (.073, f(.005), f(.005))], mat, palm_bones,
              wide=Vector((0, 1, 0)).cross(d).normalized(), sides=sides)


# ---------------------------------------------------------------- poses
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
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_anim_slide_to_zero=True, export_morph=True)
    for t in [*rig.animation_data.nla_tracks, *(t for k in faces for t in k.animation_data.nla_tracks)]:
        t.mute = True


def stand(breath=0.0, look=0.0):
    return {"upper_arm_L": [(Y, 27 - breath)], "upper_arm_R": [(Y, -27 + breath)], "forearm_L": [(X, -14)], "forearm_R": [(X, -14)],
            "fingers_L": [(Y, 16)], "fingers_R": [(Y, -16)], "chest": [(X, breath * .8)], "head": [(X, -breath * .6), (Z, look)]}


SEAT_DROP = .405                                                     # hips above the floor when seated: 0.495 m


def seated(breath=0.0, look=0.0, reach=0.0):
    """Upright on a 0.42 m seat, hands resting on the table edge or on the thighs."""
    p = {"chest": [(X, breath)], "head": [(X, -breath * .7), (Z, look)]}
    for tag, s in (("L", 1), ("R", -1)):
        p[f"thigh_{tag}"] = [(X, -88), (Z, s * 5)]
        p[f"shin_{tag}"] = [(X, 88)]
        p[f"upper_arm_{tag}"] = [(Y, s * 30), (X, -34 - reach)]
        p[f"forearm_{tag}"] = [(X, -46 + reach * .4), (Z, -s * 12)]
        p[f"fingers_{tag}"] = [(Y, s * 10)]
    return p


def lounge(sizes=((900, 1200),)):
    """Neutral warm studio for the character renders, matching the fleet's officer renders."""
    st = Stage(space=False, bloom=.15)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.20, .20, .205, 1)

    def area(loc, energy, size, color, target=(0, 0, 1.05)):
        o = st.lamp("AREA", energy, color, loc, size)
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    area((-1.9, -2.7, 2.7), 135, 1.5, (1, .93, .84))
    area((2.6, -1.6, 1.6), 45, 2, (.75, .86, 1))
    area((1.2, 2.6, 2.6), 150, 1.2, (.80, .90, 1))
    bpy.ops.mesh.primitive_plane_add(size=60)
    floor = bpy.context.object
    floor.data.materials.append(material("Floor", (.30, .30, .3075), 0, .85, glow=.46))
    st.col.objects.link(floor)
    bpy.context.collection.objects.unlink(floor)
    return st


def portrait(st, name, loc, target, lens, size):
    r = bpy.context.scene.render
    old = r.resolution_x, r.resolution_y
    r.resolution_x, r.resolution_y = size
    st.shoot(name, loc, target, lens)
    r.resolution_x, r.resolution_y = old
