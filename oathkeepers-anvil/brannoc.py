"""The Brannoc body: proportions, skeleton, skinning, posing and studio lights.

Shared by build_character.py and build_eva_suit.py, so clothes and suit fit one body and share one set of bones.
The Brannoc are an original species: about 1.55 m tall, very broad, with heavy forearms, a wide
head and a shelf of brow above small eyes. Metres, feet on the origin, facing -Y in Blender.
"""
from kit import *  # noqa: F401,F403
from mathutils import Quaternion

ARM_DIR, SHOULDER = Vector((.60, 0, -.80)), Vector((.245, .004, 1.195))
UPPER, FORE, PALM, FINGER = .245, .235, .105, .085

# Horizontal sections: z, half width, half depth, y centre
TORSO = [(.62, .205, .165, .004), (.74, .216, .172, .004), (.86, .214, .166, .002), (.97, .226, .166, 0), (1.07, .256, .172, 0),
         (1.155, .268, .164, .002), (1.215, .236, .140, .006), (1.262, .150, .104, .010), (1.290, .096, .088, .010)]
HEAD = [(1.300, .046, .052, -.022), (1.314, .078, .084, -.020), (1.345, .102, .106, -.013), (1.385, .115, .117, -.006), (1.425, .118, .120, 0),
        (1.465, .114, .117, .004), (1.500, .097, .100, .006), (1.528, .062, .066, .008), (1.545, .020, .024, .008)]
BRAID = [Vector(p) for p in ((0, .118, 1.385), (0, .158, 1.335), (0, .190, 1.265), (0, .206, 1.180), (0, .208, 1.090), (0, .203, 1.005), (0, .200, .930))]

BONES = {"hips": ((0, 0, .78), (0, 0, .90), None), "spine": ((0, 0, .90), (0, 0, 1.05), "hips"), "chest": ((0, 0, 1.05), (0, .008, 1.26), "spine"),
         "neck": ((0, .008, 1.26), (0, .004, 1.32), "chest"), "head": ((0, .004, 1.32), (0, .004, 1.55), "neck"),
         "braid_1": (BRAID[0], BRAID[2], "head"), "braid_2": (BRAID[2], BRAID[4], "braid_1"), "braid_3": (BRAID[4], BRAID[6], "braid_2")}
for tag_, s_ in (("L", 1), ("R", -1)):
    at_ = lambda t, s=s_: (s * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t)
    BONES[f"shoulder_{tag_}"] = ((s_ * .05, .005, 1.225), at_(0), "chest")
    BONES[f"upper_arm_{tag_}"] = (at_(0), at_(UPPER), f"shoulder_{tag_}")
    BONES[f"forearm_{tag_}"] = (at_(UPPER), at_(UPPER + FORE), f"upper_arm_{tag_}")
    BONES[f"hand_{tag_}"] = (at_(UPPER + FORE), at_(UPPER + FORE + PALM), f"forearm_{tag_}")
    BONES[f"fingers_{tag_}"] = (at_(UPPER + FORE + PALM), at_(UPPER + FORE + PALM + FINGER), f"hand_{tag_}")
    BONES[f"thigh_{tag_}"] = ((s_ * .115, 0, .76), (s_ * .124, -.006, .42), "hips")
    BONES[f"shin_{tag_}"] = ((s_ * .124, -.006, .42), (s_ * .130, .014, .09), f"thigh_{tag_}")
    BONES[f"foot_{tag_}"] = ((s_ * .130, .014, .09), (s_ * .136, -.15, .03), f"shin_{tag_}")
BONES = {k: (Vector(h), Vector(t), p) for k, (h, t, p) in BONES.items()}


def smooth(rows, per):
    """Catmull-Rom subdivision of a table of rows."""
    out, ext = [], lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def section(rows, z):
    fine = smooth(rows, 10)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def surf(rows, z, ang, grow=0.0):
    _, rx, ry, yc = section(rows, z)
    return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


class Figure:
    """Collects skinned geometry, then becomes one mesh (plus named swappable parts) on the shared rig."""
    soft_skirt = 0                                                              # height in metres over which a coat goes from following the hips to following the legs; 0: at once

    def __init__(self, mats):
        self.bm, self.owners, self.parts, self.mats, self.skirt = bmesh.new(), [], {}, mats, .6

    def own(self, verts, bones, part):
        self.owners.append((verts, bones))
        if part:
            self.parts.setdefault(part, []).extend(verts)

    def loops(self, loops, mat, bones, cap=True, part=None, flat=False):
        vs = [[self.bm.verts.new(p) for p in lp] for lp in loops]
        n, faces = len(vs[0]), []
        for a, b in zip(vs, vs[1:]):
            faces += [self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n)]
        if cap:
            faces += [self.bm.faces.new(vs[0][::-1]), self.bm.faces.new(vs[-1])]
        for f in faces:
            f.material_index, f.smooth = mat, not flat
        self.own([v for lp in vs for v in lp], bones, part)

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True, part=None):
        self.loops([[Vector((x + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z)) for k in range(sides)]
                    for z, rx, ry, yc in (smooth(rows, per) if per else rows)], mat, bones, cap, part)

    def tube(self, origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=20, per=3, part=None):
        """rows: distance, radius along `wide`, radius across it."""
        d = direction.normalized()
        v = d.cross(wide).normalized()
        self.loops([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
                    for t, a, b in (smooth(rows, per) if per else rows)], mat, bones, True, part)

    def blob(self, center, size, mat, bones, rot=None, u=20, v=12, part=None):
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=m)
        for f in {f for q in geo["verts"] for f in q.link_faces}:
            f.material_index, f.smooth = mat, True
        self.own(geo["verts"], bones, part)

    def solid(self, make, bones, part=None):
        """Adds rigid pieces built with kit helpers: make(bm) draws into the shared mesh."""
        before = len(self.bm.verts)
        make(self.bm)
        self.bm.verts.ensure_lookup_table()
        self.own([self.bm.verts[i] for i in range(before, len(self.bm.verts))], bones, part)

    def build(self, name, recalc=True, size=1.0):
        """size scales the finished body and its bones together, for shorter or taller people."""
        bm = self.bm
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        groups = {}
        for verts, bones in self.owners:
            for v in verts:
                w = {}
                for b in bones:
                    a, e = BONES[b][0], BONES[b][1]
                    t = min(max((v.co - a).dot(e - a) / (e - a).length_squared, 0), 1)
                    w[b] = 1 / max((v.co - a.lerp(e, t)).length, .004) ** 5
                if "thigh_L" in bones and "hips" in bones:                     # a coat skirt follows the legs only near its hem
                    pull = min(max((.76 - v.co.z) / .15, 0), 1) * self.skirt
                    if self.soft_skirt:
                        pull = min(max((.77 - v.co.z) / self.soft_skirt, 0), 1)
                        pull = pull * pull * (3 - 2 * pull) * self.skirt
                        legs = w["thigh_L"] + w["thigh_R"]
                        pull *= sum(x for b, x in w.items() if "thigh" not in b) / legs / max(1 - pull, 1e-3)
                    for b in ("thigh_L", "thigh_R"):
                        w[b] *= pull
                top = sorted(w.items(), key=lambda i: -i[1])[:4]
                total = sum(x for _, x in top)
                for b, x in top:
                    if x / total > .01:
                        groups.setdefault(b, []).append((v.index, x / total))
        for part, verts in self.parts.items():
            groups["part:" + part] = [(v.index, 1) for v in verts]
        bmesh.ops.scale(bm, vec=(size, size, size), verts=bm.verts)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(42))
        for m in self.mats:
            mesh.materials.append(m)
        body = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(body)
        for b, items in groups.items():
            g = body.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        unwrap([body])
        rig = bpy.data.objects.new(name + "Rig", bpy.data.armatures.new(name + "Rig"))
        bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for b, (h, t, parent) in BONES.items():
            eb = rig.data.edit_bones.new(b)
            eb.head, eb.tail = h * size, t * size
            if parent:
                eb.parent = rig.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        body.parent = rig
        body.modifiers.new("Armature", "ARMATURE").object = rig
        pieces = [body]
        for part in self.parts:
            bpy.ops.object.select_all(action="DESELECT")
            body.select_set(True)
            bpy.context.view_layer.objects.active = body
            body.vertex_groups.active_index = body.vertex_groups["part:" + part].index
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            bpy.ops.object.vertex_group_select()
            bpy.ops.mesh.separate(type="SELECTED")
            bpy.ops.object.mode_set(mode="OBJECT")
            piece = next(o for o in bpy.context.selected_objects if o != body)
            piece.name = piece.data.name = part
            pieces.append(piece)
        for ob in pieces:
            for g in [g for g in ob.vertex_groups if g.name.startswith("part:")]:
                ob.vertex_groups.remove(g)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.material_slot_remove_unused()
        rig.animation_data_create()
        return rig, pieces


def bone_empty(rig, name, bone, loc, forward=(0, -1, 0), size=.08):
    """Empty riding on a bone, placed in rest-pose world space with -Y along `forward`."""
    ob = empty(name, size, rig)
    ob.parent_type, ob.parent_bone = "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(loc) @ Vector(forward).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    return ob


# ---------------------------------------------------------------- posing
def pose(rig, frame, aims, turns=None, hips=(0, 0, 0), full=None):
    """aims: bone -> world direction it should point. turns: bone -> [(world axis, degrees)], applied on top. Rest is the T-less A pose."""
    turns, full, world = turns or {}, full or {}, {}
    for b, (h, t, parent) in BONES.items():
        q = world[parent].copy() if parent else Quaternion()
        if b in aims:
            now = q @ (t - h).normalized()
            q = now.rotation_difference(Vector(aims[b]).normalized()) @ q
        if b in full:                                                          # complete world orientation, relative to rest
            q = full[b]
        for axis, deg in turns.get(b, ()):
            q = Quaternion(axis, math.radians(deg)) @ q
        world[b] = q
        pb = rig.pose.bones[b]
        rest = pb.bone.matrix_local.to_quaternion()
        up = world[parent] if parent else Quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = rest.inverted() @ up.inverted() @ q @ rest
        pb.keyframe_insert("rotation_quaternion", frame=frame)
    pb = rig.pose.bones["hips"]
    pb.location = pb.bone.matrix_local.to_quaternion().inverted() @ Vector(hips)
    pb.keyframe_insert("location", frame=frame)


def both(**kw):
    """Left-side directions mirrored to the right: both(upper_arm=(x, y, z)) covers both arms."""
    out = {}
    for b, (x, y, z) in kw.items():
        out[b + "_L"], out[b + "_R"] = (x, y, z), (-x, y, z)
    return out


def leg_aims(ankles, hips=(0, 0, 0)):
    """Thigh and shin directions that put each ankle at a chosen point; feet stay flat. ankles: {"L": (x, y, z), ...}."""
    aims, full = {}, {}
    for tag, target in ankles.items():
        h, k, a = BONES[f"thigh_{tag}"][0], BONES[f"shin_{tag}"][0], BONES[f"foot_{tag}"][0]
        l1, l2, s = (k - h).length, (a - k).length, h + Vector(hips)
        to = Vector(target) - s
        c = min(to.length, l1 + l2 - .0005)
        along = (l1 ** 2 - l2 ** 2 + c * c) / (2 * c)
        d = to.normalized()
        fwd = Vector((0, -1, 0))
        fwd = (fwd - d * fwd.dot(d)).normalized()
        knee = s + d * along + fwd * math.sqrt(max(l1 ** 2 - along ** 2, 0))
        aims[f"thigh_{tag}"], aims[f"shin_{tag}"], full[f"foot_{tag}"] = knee - s, s + d * c - knee, Quaternion()
    return aims, full


def clip(rig, name, keys):
    """keys: (frame, aims, turns, hips). Returns the action and slot; the clip is stored on a muted NLA track."""
    ad = rig.animation_data
    ad.action = bpy.data.actions.new(name)
    for f, aims, turns, hips, *full in keys:
        pose(rig, f, aims, turns, hips, *full)
    act, slot = ad.action, ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ad.action = None
    return act, slot


def hold_at(rig, frame, aims, grips, elbows, turns=None):
    """Two-bone reach: puts Hand_<tag> exactly on each grip matrix. grips and elbows are keyed "R" and "L". Returns the worst miss in metres."""
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    aims, full, inv = dict(aims), {}, rig.matrix_world.inverted()
    for tag, grip in grips.items():
        goal = inv @ grip
        rest = inv @ bpy.data.objects[f"Hand_{tag}{rig.get('suffix', '')}"].matrix_world
        q = goal.to_quaternion() @ rest.to_quaternion().inverted()
        wrist = goal.translation - q @ (rest.translation - BONES[f"hand_{tag}"][0])
        s, pivot_ = BONES[f"upper_arm_{tag}"][0], BONES["chest"][0]
        for axis, deg in (turns or {}).get("chest", ()):                       # shoulders swing with the chest
            s = pivot_ + Quaternion(axis, math.radians(deg)) @ (s - pivot_)
        to = wrist - s
        c = min(max(to.length, .08), UPPER + FORE - .002)
        along = (UPPER ** 2 - FORE ** 2 + c * c) / (2 * c)
        side = Vector(elbows[tag])
        side = (side - to.normalized() * side.dot(to.normalized())).normalized()
        elbow = s + to.normalized() * along + side * math.sqrt(max(UPPER ** 2 - along ** 2, 0))
        aims[f"upper_arm_{tag}"], aims[f"forearm_{tag}"], full[f"hand_{tag}"] = elbow - s, wrist - elbow, q
        aims.pop(f"hand_{tag}", None)
        back = q @ (rest.to_quaternion() @ Vector((0, 0, 1)))                  # fingers close round the handle
        palm = q @ (rest.to_quaternion() @ Vector((1 if tag == "R" else 1, 0, 0)))
        aims[f"fingers_{tag}"] = -back * .25 + palm * (1 if (goal.translation - (wrist - back * .078)).dot(palm) > 0 else -1)
    pose(rig, frame, aims, turns, full=full)
    bpy.context.view_layer.update()
    return max((bpy.data.objects[f"Hand_{t}{rig.get('suffix', '')}"].matrix_world.translation - g.translation).length for t, g in grips.items())


def play(rig, clip_, frame):
    rig.animation_data.action, rig.animation_data.action_slot = clip_
    bpy.context.scene.frame_set(frame)


def export_rig(rig, filename):
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = False
    export(rig, filename, export_apply=False)                                  # applying modifiers would lose the face shapes
    for t in rig.animation_data.nla_tracks:
        t.mute = True


STAND = both(upper_arm=(.30, .02, -.95), forearm=(.20, -.22, -.95), hand=(.10, -.20, -.97), fingers=(-.02, -.28, -.95))
SIT = {**both(upper_arm=(.26, -.36, -.90), forearm=(-.06, -.86, -.47), hand=(-.04, -.95, -.24), fingers=(-.02, -.80, -.60), thigh=(.10, -1, .02), shin=(.02, -.10, -1)),
       "foot_L": (.04, -1, -.36), "foot_R": (-.04, -1, -.36)}
SIT_DROP = (0, .02, -.335)                                                      # hips fall by this much onto a .33 m seat cushion


def studio(target_z=.8):
    """Same soft key, cool side and rim for every hand-held or wearable asset."""
    w = bpy.data.worlds.new("Studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.24, .25, .27, 1)
    for loc, energy, size, color in (((-1.9, -2.6, 2.7), 150, 1.4, (1, .92, .82)), ((2.6, -1.8, 1.5), 45, 2, (.72, .82, 1)), ((1.4, 2.6, 2.5), 170, 1.2, (.65, .80, 1))):
        o = lamp("Area", "AREA", energy, color, loc, Vector((0, 0, target_z)) - Vector(loc), size=size)
    bm = bmesh.new()
    prof = [(0.01, 0), (4.5, 0)] + [(4.5 + 2.5 * math.sin(a), 2.5 - 2.5 * math.cos(a)) for a in [math.pi / 2 * i / 10 for i in range(1, 11)]] + [(7, 9)]
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * k / 48), r * math.sin(2 * math.pi * k / 48), z)) for k in range(48)] for r, z in prof]      # seamless round backdrop
    for a, b in zip(rings, rings[1:]):
        for k in range(48):
            bm.faces.new((a[k], a[(k + 1) % 48], b[(k + 1) % 48], b[k])).smooth = True
    lamp("Backdrop fill", "SUN", 1.3, (1, .97, .94), toward=(.15, .25, -1), angle=math.radians(60))
    me = bpy.data.meshes.new("Floor")
    bm.to_mesh(me)
    me.materials.append(material("Studio floor", (.19, .19, .20), 0, .75))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Floor", me))
