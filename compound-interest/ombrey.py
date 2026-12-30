"""The Ombrey body, shared by the crew member and the spacewalk suit: proportions, skeleton, mesh tools and clips.

Metres, feet on the origin, facing -Y. Bone names match the fleet's shared humanoid skeleton.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

HEIGHT = 1.90
ARM_DIR = Vector((.560, 0, -.828)).normalized()
SHOULDER = Vector((.172, .006, 1.452))
UPPER, FORE, PALM, REACH = .300, .565, .665, .745       # distances along the arm: elbow, wrist, knuckles, fingertips
HIP_X, KNEE, ANKLE = .112, .50, .09

MIDDLE = .710                                            # the bend halfway along the fingers
TOP, CHIN = 1.905, 1.587                                 # crown of the hair and point of the chin

BONES = {
    "hips": ((0, 0, .96), (0, 0, 1.10), None),
    "spine": ((0, 0, 1.10), (0, 0, 1.30), "hips"),
    "chest": ((0, 0, 1.30), (0, .008, 1.505), "spine"),
    "neck": ((0, .008, 1.505), (0, .004, 1.58), "chest"),
    "head": ((0, .004, 1.58), (0, .004, 1.90), "neck"),
}
for tag, sx in (("L", 1), ("R", -1)):
    def at(t, sx=sx):
        return sx * (SHOULDER.x + ARM_DIR.x * t), SHOULDER.y, SHOULDER.z + ARM_DIR.z * t
    BONES[f"shoulder_{tag}"] = ((sx * .04, .005, 1.475), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(FORE), at(PALM), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(PALM), at(MIDDLE), f"hand_{tag}")
    BONES[f"fingertip_{tag}"] = (at(MIDDLE), at(REACH), f"fingers_{tag}")
    BONES[f"thigh_{tag}"] = ((sx * HIP_X, 0, .94), (sx * (HIP_X + .004), -.004, KNEE), "hips")
    BONES[f"shin_{tag}"] = ((sx * (HIP_X + .004), -.004, KNEE), (sx * (HIP_X + .006), .012, ANKLE), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = ((sx * (HIP_X + .006), .012, ANKLE), (sx * (HIP_X + .010), -.15, .03), f"shin_{tag}")
for _n, (_h, _t, _p) in list(BONES.items()):
    BONES[_n] = (Vector(_h), Vector(_t), _p)
TRUNK = ["hips", "spine", "chest"]
SKIRT = TRUNK + ["thigh_L", "thigh_R"]
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
ROLL_L, ROLL_R = tuple(ARM_DIR), (-ARM_DIR.x, 0, ARM_DIR.z)      # turning a hand about its own arm; + shows R's palm, - L's


def material(name, color, metallic=0.0, rough=.6, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    b.inputs["Alpha"].default_value = alpha
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    return m


def smooth_rows(rows, per):
    """Catmull-Rom interpolation between table rows."""
    out = []
    ext = lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def row_at(rows, z):
    fine = smooth_rows(rows, 12)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def ring_pt(rx, ry, yc, sq, ang, z):
    """Point on a superellipse section."""
    c, s = math.cos(ang), math.sin(ang)
    return Vector((rx * math.copysign(abs(c) ** (2 / sq), c), yc + ry * math.copysign(abs(s) ** (2 / sq), s), z))


def surf(rows, z, ang, grow=0.0):
    _, rx, ry, yc, sq = row_at(rows, z)
    return ring_pt(rx + grow, ry + grow, yc, sq, ang, z)


class Figure:
    """Collects skinned geometry for one character; parts named in `split` become meshes of their own."""

    def __init__(self, mats):
        self.bm, self.owners, self.parts, self.mats, self.part = bmesh.new(), [], {}, mats, None

    def own(self, verts, bones):
        self.owners.append((verts, bones))
        if self.part:
            self.parts.setdefault(self.part, []).extend(verts)

    def loops(self, loops, mat, bones, cap=True, closed=True, wrap=False):
        bm = self.bm
        vs = [[bm.verts.new(p) for p in loop] for loop in loops]
        n = len(vs[0])
        pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if wrap else [])
        for i, (a, b) in enumerate(pairs):
            for k in range(n if closed else n - 1):
                f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
                f.material_index, f.smooth = mat[i] if isinstance(mat, (list, tuple)) else mat, True
        if cap and not wrap:
            for end, m in ((vs[0], mat[0] if isinstance(mat, (list, tuple)) else mat), (vs[-1], mat[-1] if isinstance(mat, (list, tuple)) else mat)):
                f = bm.faces.new(end)
                f.material_index, f.smooth = m, True
        self.own([v for loop in vs for v in loop], bones)

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=3, cap=True):
        """rows: z, half width, half depth, y centre, squareness."""
        rows = [r if len(r) == 5 else (*r, 2) for r in rows]
        self.loops([[ring_pt(rx, ry, yc, sq, 2 * math.pi * k / sides, z) + Vector((x, 0, 0)) for k in range(sides)]
                    for z, rx, ry, yc, sq in smooth_rows(rows, per)], mat, bones, cap)

    def tube(self, origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=20, per=3, cap=True):
        """rows: distance, radius along `wide`, radius across it."""
        d = direction.normalized()
        v = d.cross(wide).normalized()
        wide = v.cross(d).normalized()
        self.loops([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
                    for t, a, b in smooth_rows(rows, per)], mat, bones, cap)

    def ring(self, origin, direction, profile, mat, bones, sides=24, wide=Vector((0, 1, 0)), oval=1.0):
        """A closed band: profile is (radius, distance) points."""
        d = direction.normalized()
        v = d.cross(wide).normalized()
        wide = v.cross(d).normalized()
        self.loops([[origin + d * t + wide * (r * math.cos(2 * math.pi * k / sides)) + v * (r * oval * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
                    for r, t in profile], mat, bones, wrap=True)

    def blob(self, center, size, mat, bones, rot=None, seg=20):
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=seg * 3 // 5, radius=1, matrix=m)
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index, f.smooth = mat, True
        self.own(geo["verts"], bones)

    def block(self, matrix, size, mat, bones, chamfer=0.0):
        geo = bmesh.ops.create_cube(self.bm, size=1, matrix=matrix @ Matrix.Diagonal((*size, 1)))
        verts = geo["verts"]
        if chamfer:
            edges = list({e for v in verts for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges, offset=chamfer, segments=1, affect="EDGES")
            verts = list({v for f in res["faces"] for v in f.verts})
            grown = True
            while grown:                             # collect the whole block, not only its bevels
                more = {w for v in verts for f in v.link_faces for w in f.verts} - set(verts)
                verts += list(more)
                grown = bool(more)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mat
        self.own(verts, bones)

    @staticmethod
    def weigh(p, bones):
        """Bone weights at a point, by distance. `bones` may also be a function of the point that returns them."""
        if callable(bones):
            w = bones(p)
        else:
            def distance(a, b):
                ab = b - a
                return (p - (a + ab * min(max((p - a).dot(ab) / ab.length_squared, 0), 1))).length
            w = {b: 1 / max(distance(BONES[b][0], BONES[b][1]), .004) ** 5 for b in bones}
            if "thigh_L" in bones and "hips" in bones:           # skirts follow the legs only near the hem
                pull = min(max((.98 - p.z) / .24, 0), 1) * .85
                for b in ("thigh_L", "thigh_R"):
                    w[b] *= pull
        top = sorted(w.items(), key=lambda i: -i[1])[:4]
        total = sum(x for _, x in top)
        return {b: x / total for b, x in top if x / total > .01}

    def build(self, name, rig_name, sharp=42):
        """Mesh, armature and distance-based weights. Returns (armature, [meshes])."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        groups = {}

        for verts, bones in self.owners:
            for v in verts:
                for b, x in self.weigh(v.co, bones).items():
                    groups.setdefault(b, []).append((v.index, x))
        for part, verts in self.parts.items():
            groups["part:" + part] = [(v.index, 1) for v in verts]
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(sharp))
        for m in self.mats:
            mesh.materials.append(m)
        body = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(body)
        for b, items in groups.items():
            g = body.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        activate(body)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        arm = bpy.data.objects.new(rig_name, bpy.data.armatures.new(rig_name))
        bpy.context.collection.objects.link(arm)
        activate(arm)
        bpy.ops.object.mode_set(mode="EDIT")
        for b, (h, t, parent) in BONES.items():
            eb = arm.data.edit_bones.new(b)
            eb.head, eb.tail = h, t
            if parent:
                eb.parent = arm.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        body.parent = arm
        body.modifiers.new("Armature", "ARMATURE").object = arm
        pieces = [body]
        for part in self.parts:
            activate(body)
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
            activate(ob)
            bpy.ops.object.material_slot_remove_unused()
        arm.animation_data_create()
        return arm, pieces


def bare_hand(fig, tag, mat, bigger=1.0):
    """Palm, four fingers that bend twice, and a thumb."""
    sx = 1 if tag == "L" else -1
    d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingertip_{tag}"]
    fig.tube(o, d, [(.545, .027, .021), (.580, .031, .0185), (.615, .041, .017), (.655, .043, .0148), (.675, .039, .011)], mat, hand)
    for i, length in enumerate((.074, .084, .080, .064)):
        fan = (d + Vector((0, (i - 1.5) * .045, 0))).normalized()
        fig.tube(o + d * .664 + Vector((0, -.0315 + i * .021, 0)), fan, [(0, .0102, .0102), (length * .5, .0096, .0096), (length * .9, .0080, .0078), (length, .0035, .0035)],
                 mat, fingers, sides=12, per=4)
    fig.tube(o + d * .588 + Vector((0, -.024, 0)), (d + Vector((0, -.72, 0))).normalized(), [(0, .0145, .0145), (.032, .0128, .0122), (.062, .0105, .010), (.073, .0045, .0045)],
             mat, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)


def add_head(arm, tone="mid", look=None, top=TOP, chin=CHIN, y=.002, skin=None):
    """The species' shared head with its moving mouth. look changes one person's face; skin is the material on the hands."""
    from face_species import dressed
    from head_model import attach, build
    spec = dressed("ombrey", tone)
    spec["head"] = dict(spec["head"])
    for k, v in (look or {}).items():
        if k in ("skin", "hair_color"):
            spec["hair" if k == "hair_color" else k] = v
        else:
            old = spec["head"].get(k)
            spec["head"][k] = {**old, **v} if isinstance(v, dict) and isinstance(old, dict) else v
    half = spec["head"]["height"]
    size = (top - chin) / (2 * half)
    collar = arm.data.bones["neck"].head_local.z - .05
    ob = build("ombrey", spec, floor=-(chin + half * size - collar) / size)
    ob.name = ob.data.name = "Ombrey_Head"
    bm = bmesh.new()                                 # the flat end of the neck, deep in the collar, only spoils the shading
    bm.from_mesh(ob.data)
    low = min(v.co.z for v in bm.verts) + 1e-5
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z < low for v in f.verts)], context="FACES")
    crown = [v for v in bm.verts if v.co.z > half + .005 and math.hypot(v.co.x, v.co.y) < .030]
    if crown:                                        # curls die out toward the crown, where they would pinch into a pit
        level = sum(v.co.z for v in crown) / len(crown)
        for v in crown:
            up = (level - v.co.z) * min(max((.030 - math.hypot(v.co.x, v.co.y)) / .018, 0), 1)
            for layer in bm.verts.layers.shape.values():
                v[layer] = v[layer] + Vector((0, 0, up))
            v.co.z += up
    bm.to_mesh(ob.data)
    bm.free()
    k = attach(ob, arm, top, chin, y=y)
    me, wide = ob.data, spec["head"]["neck"] * k     # the neck's long thin faces shade in streaks unless its normals run straight out
    normals = [v.normal.copy() for v in me.vertices]
    ring = [v.co for v in me.vertices if v.co.z < chin - .02 * k]
    mid = (min(c.y for c in ring) + max(c.y for c in ring)) / 2
    for v in me.vertices:
        out = Vector((v.co.x, v.co.y - mid, 0))
        if v.co.z < chin + .012 and out.length < wide * 1.45:
            t = min(max((chin + .012 - v.co.z) / .014, 0), 1) * min(max((1.45 - out.length / wide) / .38, 0), 1)
            normals[v.index] = (normals[v.index] * (1 - t) + out.normalized() * t).normalized()
    me.normals_split_custom_set_from_vertices(normals)
    for t in ob.data.shape_keys.animation_data.nla_tracks:
        t.mute = True
    if skin:
        skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
    return ob


def write_tones(path):
    """Every skin tone as a face picture beside the .glb, with the matching hand and hair colors."""
    from face_species import TONES, dressed
    from head_model import colors, palette
    folder, info = os.path.splitext(path)[0] + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["ombrey"]:
        s = dressed("ombrey", t)
        m, _ = palette("t", colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    with open(os.path.splitext(path)[0] + ".tones.json", "w") as f:
        json.dump(info, f, indent=1)


def activate(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def socket(name, arm, bone, loc=None, forward=None, size=.06, matrix=None):
    """Empty fixed to a bone at a world position in the rest pose; -Y points along `forward`."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.empty_display_type, e.empty_display_size = "ARROWS", size
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    rot = Vector(forward).to_track_quat("-Y", "Z").to_matrix().to_4x4() if forward else Matrix()
    e.matrix_world = matrix or Matrix.Translation(loc) @ rot
    return e


def hold_frame(tag):
    """Where an item's main grip sits in a closed hand, rest pose: item -Y runs on past the knuckles, item Z toward the thumb."""
    sx = 1 if tag == "L" else -1
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    inner = Vector((sx * ARM_DIR.z, 0, -ARM_DIR.x)).normalized()
    p = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (PALM - .032) + inner * .0365
    y, z = -d, Vector((0, -1, 0))
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = p
    return m


FIST_L, FIST_R = [(Y, 97)], [(Y, -97)]                 # fingers closed round a grip


def set_pose(arm, turns, move=(0, 0, 0), frame=None):
    """turns: bone -> [(world axis, degrees), ...] from the rest pose; move: hips offset in world metres."""
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        rest = pb.bone.matrix_local.to_quaternion()
        q = Quaternion()
        turn = turns.get(pb.name, ())
        if pb.name.startswith("fingertip_") and not turn:         # the outer joints follow the knuckles
            turn = [(axis, deg * .5) for axis, deg in turns.get(pb.name.replace("fingertip", "fingers"), ())]
        for axis, deg in turn:
            q = Quaternion(axis, math.radians(deg)) @ q
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    hips = arm.pose.bones["hips"]
    hips.location = hips.bone.matrix_local.to_3x3().inverted() @ Vector(move)
    if frame is not None:
        hips.keyframe_insert("location", frame=frame)


def solve(arm, pose, start, cost, rounds=60, seed=3):
    """Finds joint angles by search: pose(values) returns turns, cost() is measured once they are applied."""
    import random
    q = random.Random(seed)
    hidden = [o for o in arm.children if o.type == "MESH"]
    for o in hidden:
        o.hide_viewport = True

    def score(v):
        set_pose(arm, pose(v))
        bpy.context.view_layer.update()
        return cost()
    best, val, step = list(start), score(start), 25.0
    for _ in range(rounds):
        better = False
        for _ in range(24):
            v = [a + q.gauss(0, step) * (q.random() < .6) for a in best]
            s = score(v)
            if s < val:
                best, val, better = v, s, True
        step = max(step * (1.0 if better else .75), .15)
    score(best)
    for o in hidden:
        o.hide_viewport = False
    return best, val


def add_track(ob, name):
    act, slot = ob.animation_data.action, ob.animation_data.action_slot
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ob.animation_data.action = None
    return act, slot


def clip(arm, name, keys):
    """keys: (frame, turns, hips offset)."""
    arm.animation_data.action = bpy.data.actions.new(name)
    for f, turns, move in keys:
        set_pose(arm, turns, move, f)
    return add_track(arm, name)


def show(ob, clip_pair, frame):
    if clip_pair:
        ob.animation_data.action, ob.animation_data.action_slot = clip_pair
    bpy.context.scene.frame_set(frame)


def stand(breath=0.0, look=0.0):
    """Upright and settled, arms close, weight even."""
    return {"upper_arm_L": [(Y, 20 - breath)], "upper_arm_R": [(Y, -20 + breath)], "forearm_L": [(X, -14), (Y, 6)], "forearm_R": [(X, -14), (Y, -6)],
            "fingers_L": [(Y, 18)], "fingers_R": [(Y, -18)], "fingertip_L": [(Y, 18)], "fingertip_R": [(Y, -18)], "chest": [(X, breath * .7)], "head": [(X, -breath * .5), (Z, look)]}


def seated(breath=0.0, reach=0.0, look=0.0):
    """On a seat with its cushion .50 m up, feet flat, hands forward on a console."""
    p = {"thigh_L": [(X, -88), (Z, 4)], "thigh_R": [(X, -88), (Z, -4)], "shin_L": [(X, 86)], "shin_R": [(X, 86)], "foot_L": [(X, 2)], "foot_R": [(X, 2)],
         "spine": [(X, 2)], "chest": [(X, 1 + breath)], "head": [(X, 3 - breath), (Z, look)],
         "upper_arm_L": [(Y, 20), (X, -30 - reach)], "upper_arm_R": [(Y, -20), (X, -30 + reach)],
         "forearm_L": [(X, -58 + reach * .5), (Z, 10)], "forearm_R": [(X, -58 - reach * .5), (Z, -10)],
         "hand_L": [(ROLL_L, 80)], "hand_R": [(ROLL_R, -80)], "fingers_L": [(X, 8)], "fingers_R": [(X, 8)]}
    return p


SEAT_DROP = (0, 0, -.40)                                 # hips offset that brings the seated body onto the cushion


def tracks(objects):
    for ob in objects:
        for owner in (ob, getattr(ob.data, "shape_keys", None)):
            if owner and owner.animation_data:
                yield from owner.animation_data.nla_tracks


def export(path, objects, end):
    for t in tracks(objects):
        t.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, end
    for _ in range(2):                               # the first export of a session writes the first face clip as zeros, the second is right
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                                  export_morph=True, export_apply=False, export_extras=True, export_optimize_animation_size=False)
    for t in tracks(objects):
        t.mute = True


def tris(objects):
    n = 0
    for ob in objects:
        if ob.type == "MESH" and not ob.name.startswith("Collision_"):
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


def area(loc, energy, size, color, target=(0, 0, 1.1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def studio(draft=False):
    """Plain grey room lit warm from the upper left with a cool rim."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.52, .53, .55, 1)
    area((-1.9, -2.7, 2.8), 150, 1.4, (1, .93, .84))
    area((.5, -2.6, 2.0), 48, .9, (1, .95, .9), (0, 0, 1.72))                    # soft front light for the face
    area((2.6, -1.6, 1.6), 45, 2, (.72, .85, 1))
    area((1.3, 2.6, 2.7), 170, 1.2, (.75, .92, 1))
    bm = bmesh.new()                                 # seamless gray sweep: flat floor that curves up on every side
    prof = [(.001, 0), (7, 0)] + [(7 + 5 * math.sin(a * math.pi / 24), 5 - 5 * math.cos(a * math.pi / 24)) for a in range(1, 13)] + [(12, 14)]
    rows = [[bm.verts.new((r * math.cos(k * math.pi / 32), r * math.sin(k * math.pi / 32), z)) for k in range(64)] for r, z in prof]
    for a, b in zip(rows, rows[1:]):
        for k in range(64):
            bm.faces.new((a[k], a[(k + 1) % 64], b[(k + 1) % 64], b[k])).smooth = True
    me = bpy.data.meshes.new("StudioFloor")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("Floor", (.23, .235, .245), 0, .8))
    bpy.context.collection.objects.link(bpy.data.objects.new("StudioFloor", me))
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if draft else 48
    scene.eevee.shadow_pool_size = "1024"            # rooms with many lamps lose shadows at the default size
    scene.render.resolution_percentage = 50 if draft else 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    return cam


def shoot(cam, path, loc, target, lens, size):
    r = bpy.context.scene.render
    cam.location, cam.data.lens = loc, lens
    cam.data.clip_start = .02
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    r.resolution_x, r.resolution_y = size
    r.filepath = path
    bpy.ops.render.render(write_still=True)
