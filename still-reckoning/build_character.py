"""An Oshene of the Quiet Order: 2.05 m, slender, long-necked, rigged and animated.

Run: python ../tools/run_blender.py build_character.py [draft] [none | render names]
Writes oshene_crew.blend, oshene_crew.glb, its skin tones and renders/8_* to 11_*. The other scripts import the body,
skeleton and posing from here; the head comes from ../tools/head_model.py, presentation helpers from build_ship.py.
Meters, feet on the origin, facing -Y, left hand on +X.
"""
import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as kit
sys.path.insert(1, os.path.join(kit.HERE, "..", "tools"))
from face_species import TONES, dressed as species
import head_model

HERE, scene, TAU = kit.HERE, kit.scene, math.tau
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
ARM_DIR = Vector((.643, 0, -.766))         # rest pose: arms 40 degrees out from the sides
SHOULDER = Vector((.158, .004, 1.592))
UPPER, FORE, PALM, FINGER = .335, .325, .130, .135
KNUCKLES = (.184, .218)                    # the two outer finger joints, measured from the wrist

# horizontal sections: z, half width, half depth, center y
TORSO = [(.60, .196, .150, .006), (.75, .186, .142, .005), (.92, .172, .130, .003), (1.06, .160, .118, .002), (1.18, .146, .104, 0),
         (1.27, .141, .099, 0), (1.38, .150, .105, -.002), (1.49, .167, .110, -.002), (1.565, .172, .102, .002), (1.61, .152, .084, .008),
         (1.65, .098, .064, .012), (1.672, .058, .054, .013)]
TOP, CHIN, NECK_LOW, NECK_AT = 2.050, 1.786, 1.655, .013     # head heights, where the neck ends inside the collar, its center in y

BONES = {   # name: head, tail, parent
    "hips": ((0, 0, 1.09), (0, 0, 1.22), None),
    "spine": ((0, 0, 1.22), (0, 0, 1.42), "hips"),
    "chest": ((0, 0, 1.42), (0, .008, 1.64), "spine"),
    "neck": ((0, .008, 1.64), (0, .000, 1.81), "chest"),
    "head": ((0, .000, 1.81), (0, .000, 2.05), "neck"),
}


THUMB = {}


def mirrored(v, sx):
    return Vector((sx * v[0], v[1], v[2]))


def palm_normal(sx):
    """Rest pose: palms face the body and down."""
    return Vector((-sx * .766, 0, -.643))


for tag, sx in (("L", 1), ("R", -1)):
    d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
    BONES[f"shoulder_{tag}"] = ((sx * .035, .005, 1.61), o, "chest")
    BONES[f"upper_arm_{tag}"] = (o, o + d * UPPER, f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (o + d * UPPER, o + d * (UPPER + FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (o + d * (UPPER + FORE), o + d * (UPPER + FORE + PALM), f"forearm_{tag}")
    w = UPPER + FORE
    BONES[f"fingers_{tag}"] = (o + d * (w + PALM), o + d * (w + KNUCKLES[0]), f"hand_{tag}")
    BONES[f"fingermid_{tag}"] = (o + d * (w + KNUCKLES[0]), o + d * (w + KNUCKLES[1]), f"fingers_{tag}")
    BONES[f"fingertip_{tag}"] = (o + d * (w + KNUCKLES[1]), o + d * (w + PALM + FINGER), f"fingermid_{tag}")
    THUMB[tag] = (o + d * (w + .030) + Vector((0, -.020, 0)) + palm_normal(sx) * .006, (d + Vector((0, -.62, 0)) + palm_normal(sx) * .22).normalized())
    BONES[f"thumb_{tag}"] = (THUMB[tag][0] + THUMB[tag][1] * .016, THUMB[tag][0] + THUMB[tag][1] * .096, f"hand_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * .088, 0, 1.08), (sx * .096, -.004, .58), "hips")
    BONES[f"shin_{tag}"] = ((sx * .096, -.004, .58), (sx * .100, .012, .09), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * .100, .012, .09), (sx * .104, -.15, .03), f"shin_{tag}")
BONES = {k: (Vector(h), Vector(t), p) for k, (h, t, p) in BONES.items()}


def catmull(rows, per):
    out = []

    def at(k):
        return rows[min(max(k, 0), len(rows) - 1)]

    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(at(i - 1), at(i), at(i + 1), at(i + 2))])
    return out + [list(rows[-1])]


def surf(rows, z, ang, grow=0.0):
    """Point on a stack of sections; angle -90 degrees is the front."""
    fine = catmull(rows, 12)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            _, rx, ry, yc = [p + (q - p) * u for p, q in zip(a, b)]
            return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


def segment_distance(p, a, b):
    ab = b - a
    t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
    return (p - (a + ab * t)).length


class Figure:
    """Collects body parts, each with the bones allowed to move it, then builds one skinned mesh and its rig."""

    def __init__(self, mats):
        self.bm, self.owners, self.mats, self.mix = bmesh.new(), [], mats, {}
        self.worn = {}                     # vertices that move exactly like the point of the cloth or body beneath them
        self.soft = {}                     # shading direction of vertices in a fillet

    def loops(self, loops, mat, bones, cap=True, closed=True):
        vs = [[self.bm.verts.new(p) for p in loop] for loop in loops]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:]):
            for k in range(n if closed else n - 1):
                f = self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
                f.material_index, f.smooth = mat, True
        if cap:
            for end in (vs[0], vs[-1]):
                f = self.bm.faces.new(end)
                f.material_index, f.smooth = mat, True
        self.owners.append(([v for loop in vs for v in loop], bones))

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
        self.loops([[Vector((x + rx * math.cos(TAU * k / sides), yc + ry * math.sin(TAU * k / sides), z)) for k in range(sides)]
                    for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap)

    def tube(self, origin, direction, rows, mat, bones, wide=Y, sides=20, per=3):
        """rows: distance, radius along wide, radius across it."""
        d = Vector(direction).normalized()
        v = d.cross(wide).normalized()
        self.loops([[origin + d * t + wide * (a * math.cos(TAU * k / sides)) + v * (b * math.sin(TAU * k / sides)) for k in range(sides)]
                    for t, a, b in catmull(rows, per)], mat, bones)

    def blob(self, center, size, mat, bones, rot=None, seg=20):
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=seg * 3 // 5, radius=1, matrix=m)
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index, f.smooth = mat, True
        self.owners.append((geo["verts"], bones))

    def hard(self, build, bones):
        """Hard-surface parts made with the ship helpers: build(bm) adds them."""
        before = set(self.bm.verts)
        build(self.bm)
        self.owners.append(([v for v in self.bm.verts if v not in before], bones))

    def melt(self, i, j, k=.060):
        """Runs part i and part j (closed shapes, by order of making) into each other with a soft fillet about k wide."""
        trees, own = [], []
        for n in (i, j):
            verts, faces = self.owners[n][0], []
            at = {v: q for q, v in enumerate(verts)}
            faces = list({f for v in verts for f in v.link_faces})
            bmesh.ops.recalc_face_normals(self.bm, faces=faces)
            trees.append(BVHTree.FromPolygons([v.co.copy() for v in verts], [[at[v] for v in f.verts] for f in faces]))
            for v in verts:
                v.normal_update()
            own.append([(v, v.normal.copy()) for v in verts])
        moves = []
        for me, other in ((0, 1), (1, 0)):
            for v, n in own[me]:
                at, m, _, d = trees[other].find_nearest(v.co)
                away = v.co - at
                d = math.copysign(d, away.dot(m))
                if abs(d) < k:
                    m = (away / d if abs(d) > .002 else m).normalized()
                    h = 1 - abs(d) / k
                    way = n.lerp(m, h / 2)
                    moves.append((v, way.normalized() * (h * h * k / 4 / max(way.length, .5)), h / 2, self.owners[(i, j)[other]][1], way.normalized()))
        for v, by, share, bones, n in moves:
            v.co += by
            self.soft[v] = n
            self.mix[v] = (share, bones)

    def weights(self, skirt_top=1.06, skirt_low=.86):
        groups, found = {}, {}
        for verts, bones in self.owners:
            for v in verts:
                if v in self.worn:
                    continue
                p = v.co
                w = {b: 1 / max(segment_distance(p, BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
                if v in self.mix:
                    share, others = self.mix[v]
                    q = {b: 1 / max(segment_distance(p, BONES[b][0], BONES[b][1]), .004) ** 5 for b in others}
                    a, c = sum(w.values()), sum(q.values())
                    w = {b: w.get(b, 0) / a * (1 - share) + q.get(b, 0) / c * share for b in {**w, **q}}
                if "thigh_L" in bones and "hips" in bones:     # the coat below the hips goes with the legs, side by side
                    pull = kit.smooth(skirt_top, skirt_low, p.z) if p.z > skirt_low else 1
                    left = kit.smooth(-.10, .10, p.x)
                    w = {"hips": 1 - pull, "thigh_L": pull * left, "thigh_R": pull * (1 - left)} if p.z < skirt_top else \
                        {b: x for b, x in w.items() if not b.startswith("thigh")}
                if "shin_L" in bones and "thigh_R" in bones and p.z < .68:          # a long robe also bends at the knee
                    s = kit.smooth(.68, .50, p.z)
                    w = {k: x for b, x in w.items() for k, x in ((b, x * (1 - s)), (b.replace("thigh", "shin"), x * s))}
                found[v] = w
        for v, under in self.worn.items():
            found[v] = {}
            for u, share in under:
                for b, x in found[u].items():
                    found[v][b] = found[v].get(b, 0) + share * x / sum(found[u].values())
        for v, w in found.items():
            top = sorted(w.items(), key=lambda i: -i[1])[:4]
            total = sum(x for _, x in top)
            for b, x in top:
                if x / total > .01:
                    groups.setdefault(b, []).append((v.index, x / total))
        return groups

    def drape(self, parts, center, rows, mat, sides=64):
        """Cloth lying over earlier parts. rows: functions of the angle round the center giving (elevation in degrees, height above
        what is below). Every point then moves with whatever it lies on."""
        verts = [v for i in parts for v in self.owners[i][0]]
        at = {v: q for q, v in enumerate(verts)}
        faces = [tuple(at[v] for v in t) for f in {f for v in verts for f in v.link_faces} for t in ((f.verts[0], f.verts[i], f.verts[i + 1]) for i in range(1, len(f.verts) - 1))]
        tree, c = BVHTree.FromPolygons([v.co.copy() for v in verts], faces), Vector(center)
        dirs, reach_, under = [], [], []
        for row in rows:
            for k in range(sides):
                a = TAU * k / sides
                el, g = row(a)
                e = math.radians(el)
                d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
                hit = tree.ray_cast(c + d * 1.2, -d)
                dirs.append(d)
                reach_.append((hit[0] - c).length + g)
                tri = [verts[i] for i in faces[hit[2]]]
                near = [1 / max((v.co - hit[0]).length, 1e-4) for v in tri]
                under.append([(v, x / sum(near)) for v, x in zip(tri, near)])
        n = len(rows)
        for _ in range(2):                 # cloth spans small hollows
            old = list(reach_)
            for i in range(1, n - 1):
                for k in range(sides):
                    q = i * sides + k
                    mean = (old[q - sides] + old[q + sides] + old[i * sides + (k + 1) % sides] + old[i * sides + (k - 1) % sides]) / 4
                    reach_[q] = max(old[q], mean)
        self.loops([[c + dirs[i * sides + k] * reach_[i * sides + k] for k in range(sides)] for i in range(n)], mat, [], cap=False)
        for v, u in zip(self.owners[-1][0], under):
            self.worn[v] = u

    def build(self, name, extra_bones=None):
        return Rig(name + "Rig", [self.mesh(name)])

    def mesh(self, name):
        """The parts as one mesh with its bone weights, not yet on a skeleton."""
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.verts.index_update()
        groups = self.weights()
        soft = {v.index: n for v, n in self.soft.items()}
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(42))
        if soft:
            corner = [Vector(c.vector) for c in mesh.corner_normals]
            mesh.normals_split_custom_set([soft.get(l.vertex_index, corner[l.index]) for l in mesh.loops])
        for m in self.mats:
            mesh.materials.append(m)
        body = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(body)
        for b, items in groups.items():
            g = body.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        kit.unwrap(body)
        return body


class Rig:
    def __init__(self, name, bodies):
        self.arm = arm = bpy.data.objects.new(name, bpy.data.armatures.new(name))
        self.bodies = bodies
        bpy.context.collection.objects.link(arm)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for b, (h, t, parent) in BONES.items():
            eb = arm.data.edit_bones.new(b)
            eb.head, eb.tail = h, t
            if parent:
                eb.parent = arm.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        arm.data.display_type = "STICK"
        for body in bodies:
            self.skin(body)
        self.marks = {}
        for tag, sx in (("L", 1), ("R", -1)):                  # held items: -Y runs along the hand, +Z to the thumb
            d = mirrored(ARM_DIR, sx)
            m = Matrix(((-d).cross(-Y), -d, -Y)).transposed().to_4x4()
            m.translation = palm_point(sx)
            self.mark(f"Hand_{tag}", f"hand_{tag}", m)

    def skin(self, body):
        body.parent = self.arm
        body.modifiers.new("Armature", "ARMATURE").object = self.arm

    def mark(self, name, bone, matrix, size=.06):
        """Empty fixed to a bone; matrix is in rest-pose world space."""
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_size = size
        bpy.context.collection.objects.link(ob)
        self.attach(ob, bone, matrix)
        self.marks[name] = ob
        return ob

    def attach(self, ob, bone, matrix):
        b = self.arm.data.bones[bone]
        ob.parent, ob.parent_type, ob.parent_bone = self.arm, "BONE", bone
        ob.matrix_parent_inverse = Matrix()
        ob.matrix_basis = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted() @ matrix

    # ------------------------------------------------------------ posing
    def pose(self, frame, turns=None, aims=None, hips=(0, 0, 0), only=None):
        """turns: bone -> [(axis, degrees)] from rest. aims: bone -> direction, or (direction, palm normal), in world space."""
        turns, aims, total = turns or {}, aims or {}, {}
        for tag in "LR":                   # outer finger joints follow the first unless told otherwise
            for b in ("fingermid", "fingertip"):
                turns = {f"{b}_{tag}": turns.get(f"fingers_{tag}", ()), **turns}
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            head, tail, parent = BONES[pb.name]
            rest = pb.bone.matrix_local.to_quaternion()
            up = total.get(parent, Quaternion())
            if pb.name in aims:
                a = aims[pb.name]
                d0 = (tail - head).normalized()
                if isinstance(a, tuple) and len(a) == 2:
                    q = frame3(*a) @ frame3(d0, palm_normal(1 if pb.name.endswith("L") else -1)).transposed()
                    q = q.to_quaternion()
                else:
                    now = up @ d0
                    q = now.rotation_difference(Vector(a).normalized()) @ up
                local = up.inverted() @ q
            else:
                local = Quaternion()
                for axis, deg in turns.get(pb.name, ()):
                    local = Quaternion(axis, math.radians(deg)) @ local
            total[pb.name] = up @ local
            q = rest.inverted() @ local @ rest
            if frame > 1 and q.dot(pb.rotation_quaternion) < 0:
                q.negate()
            pb.rotation_quaternion = q
            if frame and (only is None or pb.name in only):
                pb.keyframe_insert("rotation_quaternion", frame=frame)
        h = self.arm.pose.bones["hips"]
        h.location = h.bone.matrix_local.to_quaternion().inverted() @ Vector(hips)
        if frame and only is None:
            h.keyframe_insert("location", frame=frame)

    def clip(self, name, keys):
        """keys: (frame, dict of pose arguments)."""
        arm = self.arm
        if not arm.animation_data:
            arm.animation_data_create()
        arm.animation_data.action = bpy.data.actions.new(name)
        for f, args in keys:
            self.pose(f, **args)
        act, slot = arm.animation_data.action, arm.animation_data.action_slot
        track = arm.animation_data.nla_tracks.new()
        track.name = name
        st = track.strips.new(name, 1, act)
        if st.action_slot is None:
            st.action_slot = slot
        track.mute = True
        arm.animation_data.action = None

    def grips(self):
        """One clip per hand that moves nothing but its fingers, to layer over any other clip while an item is held."""
        for tag in "LR":
            bones = [f"{b}_{tag}" for b in FINGERS]
            self.clip(f"Grip_{tag}", [(1, {"turns": grip(tag, 0), "only": bones}), (13, {"turns": grip(tag), "only": bones})])

    def show(self, *names):
        for t in self.arm.animation_data.nla_tracks:
            t.mute = t.name not in names
        self.arm.update_tag()

    def face(self, tone="mid", tweaks=None, top=TOP, chin=CHIN, low=NECK_LOW):
        """Puts on the species' head with its moving mouth, in one of its skin tones, and colors the hands to match."""
        spec = species("oshene", tone)
        spec["head"] = {**spec["head"], "neck_len": .16, **(tweaks or {})}
        half = spec["head"]["height"]
        k = (top - chin) / (2 * half)
        ob = head_model.build("oshene", spec, floor=(low - chin) / k - half)
        head_model.attach(ob, self.arm, top, chin, y=NECK_AT - .012 * k)
        below = [v.index for v in ob.data.vertices if v.co.z < chin - .07 * half * k]        # rings and skin of the neck bend together
        ob.vertex_groups["head"].remove(below)
        ob.vertex_groups["neck"].add(below, 1, "REPLACE")
        for body in self.bodies:
            for m in body.data.materials:
                if m.name.startswith("Oshene skin"):
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
        self.bodies.append(ob)
        self.head = ob
        self.speak(False)
        return ob

    def resize(self, k):
        """Makes the whole person k times as tall. Do this before adding clips."""
        bpy.context.view_layer.update()
        spots = [(ob, ob.matrix_world.copy()) for ob in self.marks.values()]
        m = Matrix.Diagonal((k, k, k, 1))
        for body in self.bodies:
            body.data.transform(m, shape_keys=True)
        self.arm.data.transform(m)
        bpy.context.view_layer.update()
        for ob, w in spots:
            w.translation = w.translation * k
            self.attach(ob, ob.parent_bone, w)

    def speak(self, on):
        for t in self.head.data.shape_keys.animation_data.nla_tracks:
            t.mute = not on

    def mouth(self, **shapes):
        """Holds morph targets for a picture, such as viseme_aa=.6."""
        for b in self.head.data.shape_keys.key_blocks[1:]:
            b.value = shapes.get(b.name, 0)


def frame3(d, n):
    """Rotation matrix with columns: direction, normal made square to it, and their cross product."""
    d = Vector(d).normalized()
    n = (Vector(n) - d * Vector(n).dot(d)).normalized()
    return Matrix((d, n, d.cross(n))).transposed()


FINGERS = ("fingers", "fingermid", "fingertip", "thumb")


def grip(tag, k=1.0, bends=(100, 80, 46)):
    """Fingers closed round a grip that lies across the palm, thumb along its side. k = 0 is an open hand."""
    sx = 1 if tag == "L" else -1
    d = mirrored(ARM_DIR, sx)
    out = {f"{b}_{tag}": [(Y, sx * a * k)] for b, a in zip(FINGERS, bends)}
    q = THUMB[tag][1].rotation_difference((d - Y * .80 - palm_normal(sx) * .06).normalized())
    out[f"thumb_{tag}"] = [(q.axis, math.degrees(q.angle) * k)]
    return out


def palm_point(sx):
    return mirrored(SHOULDER, sx) + mirrored(ARM_DIR, sx) * (UPPER + FORE + PALM * .66) + palm_normal(sx) * .034


def reach(sx, wrist, pole):
    """Two-bone arm: directions of upper arm and forearm that bring the wrist to a point, elbow toward pole."""
    s = mirrored(SHOULDER, sx)
    d = Vector(wrist) - s
    n = min(d.length, UPPER + FORE - .004)
    u = d.normalized()
    a = (UPPER ** 2 - FORE ** 2 + n * n) / (2 * n)
    h = math.sqrt(max(0, UPPER ** 2 - a * a))
    p = Vector(pole)
    p = (p - u * p.dot(u)).normalized()
    elbow = s + u * a + p * h
    return (elbow - s).normalized(), (s + u * n - elbow).normalized()


REST_AT = Vector((0, -.222, .040))         # hand rest of the long weapon, measured from its grip


def aim_long(rig, breath=0.0):
    """A long weapon along the right forearm, the left palm under its hand rest."""
    base = stand()
    base["turns"].update({"chest": [(X, breath * .5)], **grip("R"), **grip("L", 1, (72, 50, 26))})
    fore = Vector((.30, -.95, -.115 + breath * .003))
    base["aims"] = {"upper_arm_R": Vector((-.35, .22, -.90)), "forearm_R": fore, "hand_R": (fore, (1, .3, 0))}
    rig.pose(0, **base)
    bpy.context.view_layer.update()
    rest = rig.marks["Hand_R"].matrix_world @ REST_AT
    across = Vector((-.80, -.60, .05)).normalized()
    up, low = reach(1, rest - across * (PALM * .66) - Vector((0, 0, .0165)), (.5, .2, -.9))
    base["aims"].update({"upper_arm_L": up, "forearm_L": low, "hand_L": (across, (0, 0, 1))})
    turn = Matrix.Rotation(math.radians(-17.5), 3, "Z")        # the body stands a little side-on, so the weapon points straight ahead
    base["aims"] = {b: tuple(turn @ Vector(v) for v in a) if isinstance(a, tuple) else turn @ Vector(a) for b, a in base["aims"].items()}
    base["turns"].update({"hips": [(Z, -17.5)], "head": [(Z, 14)]})
    return base


def merge(base, **more):
    """Copy of a pose with some turns or aims replaced."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for k, v in more.items():
        out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) else v
    return out


def stand(breath=0.0, look=0.0):
    return {"turns": {"upper_arm_L": [(Y, 32 - breath)], "upper_arm_R": [(Y, -32 + breath)], "forearm_L": [(X, -9)], "forearm_R": [(X, -9)],
                      "fingers_L": [(Y, 10)], "fingers_R": [(Y, -10)], "chest": [(X, breath * .7)], "head": [(X, -breath * .5), (Z, look)]}}


SIT = .486                                 # how far the hips come down; seat pads top out about 0.48 m


def sit(breath=0.0, look=0.0):
    """Upright, thighs level, hands resting on the knees."""
    p = {"turns": {"chest": [(X, breath * .7)], "head": [(X, 2 - breath * .5), (Z, look)]}, "aims": {}, "hips": (0, 0, -SIT)}
    for tag, sx in (("L", 1), ("R", -1)):
        p["turns"][f"thigh_{tag}"] = [(X, -88)]
        p["turns"][f"shin_{tag}"] = [(X, 86)]
        p["turns"][f"foot_{tag}"] = [(X, 2)]
        up, fore = reach(sx, (sx * .125, -.345, .735 + SIT + breath * .001), (sx * .7, .4, -.5))
        p["aims"].update({f"upper_arm_{tag}": up, f"forearm_{tag}": fore, f"hand_{tag}": (Vector((-sx * .10, -1, -.16)), Vector((0, .16, -1)))})
    return p


def greet(amount=1.0, lift=0.0):
    """One hand laid flat on the other forearm, with a slow bow of the head. lift makes room for a thicker sleeve."""
    left_up, left_fore = Vector((.10, -.30, -.95)), Vector((-.80, -.58, .12))
    elbow = mirrored(SHOULDER, 1) + left_up.normalized() * UPPER
    along = left_fore.normalized()
    rest_on = elbow + along * (FORE * .52) + Vector((0, 0, .058 + lift))
    hand = -along
    up, fore = reach(-1, rest_on - hand * (PALM * .75), (-.8, -.1, -.6))
    return {"turns": {"neck": [(X, 9 * amount)], "head": [(X, 15 * amount)], "chest": [(X, 3 * amount)], "fingers_L": [(Y, 6)]},
            "aims": {"upper_arm_L": left_up, "forearm_L": left_fore, "hand_L": (left_fore, Vector((.2, .5, -1))),
                     "upper_arm_R": up, "forearm_R": fore, "hand_R": (hand, Vector((0, 0, -1)))}}


# ---------------------------------------------------------------- the Oshene body
SKIN, COAT, TROUSER, BOOT, EYE, GOLD = range(6)


def crew_materials():
    return [kit.material("Oshene skin", (.50, .44, .68), 0, .6), kit.material("Charcoal coat", (.042, .041, .046), 0, .8),
            kit.material("Trousers", (.085, .080, .076), 0, .8), kit.material("Soft boots", (.018, .017, .018), .1, .5),
            kit.material("Eyes", (.010, .009, .013), 0, .30), kit.material("Pale gold", (.86, .68, .40), 1.0, .28)]


def hands(fig, skin, grow=0.0):
    """Long hands: three fingers and a thumb. grow thickens them into gloves."""
    g = grow
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
        hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingermid_{tag}", f"fingertip_{tag}"]
        w = UPPER + FORE
        fig.tube(o, d, [(w - .02, .022 + g, .019 + g), (w + .02, .027 + g, .016 + g), (w + .065, .036 + g, .0145 + g), (w + .105, .037 + g, .013 + g),
                        (w + .134, .032 + g, .010 + g)], skin, hand)
        for i, n in enumerate((.118, .135, .120)):
            base = o + d * (w + .118) + Vector((0, (i - 1) * .0235, 0))
            fan = (d + Vector((0, (i - 1) * .05, 0))).normalized()
            joints = [KNUCKLES[0] - .118, KNUCKLES[1] - .118]          # rings crowd round each joint, so a closed finger keeps its shape
            at = [0, .007, .013, .020, .040, *[j + e for j in joints for e in (-.007, 0, .007)], n * .92]
            fig.tube(base, fan, [(t, .0105 - .0027 * t / (n * .92) + g, .0102 - .0028 * t / (n * .92) + g) for t in at] + [(n + .006, .005 + g * .8, .005 + g * .8), (n + .010, .002, .002)],
                     skin, fingers, sides=12, per=1)
        fig.tube(*THUMB[tag],
                 [(0, .0135 + g, .0130 + g), (.045, .0110 + g, .0105 + g), (.082, .0090 + g, .0085 + g), (.096 + g, .003, .003)], skin, [f"hand_{tag}", f"thumb_{tag}"],
                 wide=Y.cross(d).normalized(), sides=12)


def collar(fig, mat, base=1.652, height=.040, dip=.012, r0=.066, r1=.0405, inner=.0275):
    """Low standing collar, open at the throat. Its lining closes in on the neck, so no gap shows from any side."""
    loops = []
    for h, r in ((0, r0), (.35, r0 * .55 + r1 * .45), (.7, r1 + .002), (.94, r1), (1, r1 - .002), (.97, r1 - .0040), (.92, r1 - .0055), (.86, (r1 + inner) / 2), (.80, inner)):
        loops.append([Vector((r * math.cos(a), NECK_AT + r * math.sin(a) * .96, base + (height + dip * math.sin(a)) * h)) for a in (TAU * k / 40 for k in range(40))])
    fig.loops(loops, mat, ["chest", "neck"], cap=False)


def dressed(fig, accent=None):
    """The crew's coat, trousers and boots. accent: material for collar and cuffs, for the people kit's role colors."""
    fig.stack(TORSO, COAT, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=56, per=5)

    def line(z, side, g):                  # one pale gold line from collar to hem, left of center
        half = .0045
        a = math.radians(-90 + 17)
        p = surf(TORSO, z, a, g)
        return Vector((p.x + side * half, p.y + side * half * .3, z))

    zs = kit.span(.606, 1.600, 46)
    fig.loops([[line(z, -1, -.003), line(z, -1, .0036), line(z, 1, .0036), line(z, 1, -.003)] for z in zs], GOLD,
              ["hips", "spine", "chest", "thigh_L", "thigh_R"])
    for side, z0, z1 in ((-.0075, 1.440, 1.500), (.0045, 1.452, 1.488)):      # the Order's mark: two upright strokes, one shorter
        for_z = [surf(TORSO, z, math.radians(-90 - 26), 0) for z in kit.span(z0, z1, 6)]
        t = Vector((.9, -.35, 0)).normalized()
        n = Vector((-.35, -.94, 0)).normalized()
        fig.loops([[p + t * (side + s * .0022) + n * g for s, g in ((-1, -.003), (-1, .0024), (1, .0024), (1, -.003))] for p in for_z], GOLD, ["chest"])
    collar(fig, COAT if accent is None else accent, r0=.066 if accent is None else .053)
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
        fig.tube(o, d, [(-.034, .003, .003), (-.031, .013, .012), (-.022, .025, .023), (-.008, .035, .033), (.015, .042, .040), (.06, .046, .043), (.16, .045, .042), (.28, .042, .040), (.335, .041, .040),
                        (.42, .042, .040), (.55, .037, .035), (.655, .034, .031), (.660, .028, .025)], COAT, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], sides=32)
        fig.melt(0, len(fig.owners) - 1)
        if accent is not None:
            fig.tube(o + d * .628, d, [(0, .032, .029), (.002, .0375, .0345), (.028, .0368, .0338), (.031, .030, .027)], accent, [f"forearm_{tag}"], sides=32, per=1)
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        fig.stack([(.28, .043, .047, .010), (.44, .050, .055, .004), (.58, .053, .057, -.002), (.72, .061, .066, 0), (.83, .060, .068, .001)],
                  TROUSER, leg, x=sx * .096, sides=24)
        fig.stack([(0, .041, .130, -.048), (.012, .044, .135, -.048), (.030, .044, .134, -.047), (.055, .042, .116, -.036), (.080, .040, .084, -.012), (.110, .041, .058, .008),
                   (.18, .044, .051, .012), (.28, .052, .056, .009), (.34, .054, .059, .006), (.36, .050, .055, .006)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .101, sides=28)


def make_oshene(tone="mid"):
    """The dressed, rigged crew member with its clips. Returns the rig."""
    fig = Figure(crew_materials())
    dressed(fig)
    hands(fig, SKIN)
    rig = fig.build("OsheneCrew")
    rig.face(tone)
    rig.clip("Idle", [(1, stand()), (41, stand(1.5, 3)), (81, stand()), (121, stand(1.5, -4)), (161, stand())])
    g = greet()
    rig.clip("Greeting", [(1, stand()), (36, merge(greet(0))), (62, g), (92, g), (112, greet(0)), (150, stand())])
    rig.grips()
    rig.clip("Aim_Long", [(1 + 10 * i, aim_long(rig, math.sin(TAU * i / 9))) for i in range(10)])
    rig.clip("Seated", [(1, sit()), (41, sit(1.5, 3)), (81, sit()), (121, sit(1.5, -4)), (161, sit())])
    return rig


def export_figure(rig, filename, last, extra=(), skip=()):
    for t in rig.arm.animation_data.nla_tracks:
        t.mute = t.name in skip
    rig.pose(0)
    rig.speak(True)
    scene.frame_start, scene.frame_end = 1, last
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (rig.arm, *rig.arm.children_recursive, *extra):
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, filename), export_format="GLB", use_selection=True, export_apply=False,
                              export_animations=True, export_animation_mode="NLA_TRACKS")
    trim_grips(os.path.join(HERE, filename))
    rig.speak(False)
    rig.mouth()
    write_tones(os.path.splitext(os.path.join(HERE, filename))[0])


def write_tones(path):
    """Every skin tone of the species: a face picture for the game to swap in, and the matching color of the hands."""
    folder, info = path + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["oshene"]:
        spec = species("oshene", t)
        m, _ = head_model.palette("t", head_model.colors(spec), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        bpy.data.materials.remove(m)
        info[t] = dict(face_picture=f"{os.path.basename(folder)}/{t}.png", skin_linear=[round(c, 4) for c in spec["skin"]], hair_linear=[round(c, 4) for c in spec["hair"]])
    with open(path + ".tones.json", "w") as f:
        json.dump(info, f, indent=1)


def trim_grips(path):
    """The exporter writes every bone into every clip; the grip clips must leave all but the fingers alone."""
    raw = open(path, "rb").read()
    size = struct.unpack_from("<I", raw, 12)[0]
    j = json.loads(raw[20:20 + size])
    for a in j["animations"]:
        if a["name"].startswith("Grip_"):
            a["channels"] = [c for c in a["channels"] if j["nodes"][c["target"]["node"]]["name"].split("_")[0] in FINGERS
                             and j["nodes"][c["target"]["node"]]["name"].endswith(a["name"][-2:]) and c["target"]["path"] == "rotation"]
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = raw[20 + size:]
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) + struct.pack("<I4s", len(text), b"JSON") + text + rest)


# ---------------------------------------------------------------- presentation, never exported
def area(loc, energy, size, color, target):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


def studio(center=(0, 0, 1.2), floor=True, size=(900, 1200)):
    cam = kit.space_scene(suns=False)
    cam.data.lens, cam.data.clip_start = 70, .02
    c = Vector(center)
    area(c + Vector((-2.4, -2.8, 2.2)), 135, 1.6, (1, .92, .82), c)
    area(c + Vector((2.8, -1.8, .6)), 36, 2.6, (.80, .88, 1), c)
    area(c + Vector((1.8, 2.6, 1.8)), 130, 1.4, (.62, .76, 1), c)
    world = scene.world.node_tree
    for link in list(world.nodes["Background"].inputs["Color"].links):
        world.links.remove(link)
    world.nodes["Background"].inputs["Color"].default_value = (.20, .205, .215, 1)
    scene.render.resolution_x, scene.render.resolution_y = size
    if floor:
        bm = bmesh.new()
        kit.box(bm, (-40, -40, -.02), (40, 40, 0), kit.COMP)
        ob = kit.finish(bm, "StudioFloor", None)
        ob.data.materials[0] = kit.material("Studio floor", (.20, .205, .215), 0, .8, .62)
    return cam


MOVEMENT = {"stride": .96, "cadence": .84, "run_cadence": .9, "bounce": .45, "sway": .5, "hip_turn": .6, "arm_swing": .5, "head_pitch": 0,
            "toe_out": 3, "energy": .55, "gesture": "restrained", "gesture_size": .7, "finger_curl": 12, "hem_fix": .3, "seat_height": .48,
            "clips": {"Fall": {"crouch": .06}}}


def add_movement(filename, settings=MOVEMENT):
    """Adds the twelve shared movement clips to an exported character."""
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    from movement import build
    build(os.path.join(HERE, filename), os.path.join(HERE, filename), settings)


def main():
    rig = make_oshene()
    print("BUILD character triangles", kit.triangles(rig.bodies))
    export_figure(rig, "oshene_crew.glb", 161, skip=("Idle",))
    add_movement("oshene_crew.glb")
    cam = studio()
    rig.show("Idle")
    kit.aim(cam, 25, 5, 5.0, (0, 0, 1.05))
    kit.save_blend("oshene_crew.blend")
    for name, clip, f, az, el, dist, target in (("8_crew_front", "Idle", 1, 22, 4, 5.0, (0, 0, 1.03)), ("9_crew_back", "Idle", 1, 205, 6, 5.0, (0, 0, 1.03)),
                                                ("10_crew_face", "Idle", 1, 24, 2, 1.5, (0, 0, 1.84)), ("11_crew_greeting", "Greeting", 78, 28, 5, 5.0, (0, 0, 1.03)),
                                                ("test_seated", "Seated", 1, 50, 8, 5.0, (0, -.1, .8)), ("test_grip", "Grip_R", 13, -60, 5, 1.1, (-.55, 0, 1.0)),
                                                ("test_mark", "Idle", 1, 5, 2, 1.7, (0, 0, 1.6))):
        if (kit.VIEWS and name not in kit.VIEWS) or (name.startswith("test") and name not in kit.VIEWS):
            continue
        rig.show(clip)
        scene.frame_set(f)
        kit.aim(cam, az, el, dist, target)
        kit.shoot(name)
    print("BUILD OK")


if __name__ == "__main__":
    main()
