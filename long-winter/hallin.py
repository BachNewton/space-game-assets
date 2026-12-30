"""The Hallin body: skeleton, mesh helpers, weighting and a limb solver, shared by build_character.py and build_eva_suit.py.

Two metres tall, round-shouldered and thick-necked, three broad fingers and a thumb. Feet on the origin, facing -Y.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from kit import HERE, S3, smart_uv

ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.235, .010, 1.525))
UPPER, FORE, PALM = .33, .29, .115
HIP, KNEE, ANKLE = Vector((.115, .005, 1.00)), Vector((.122, -.002, .545)), Vector((.128, .015, .105))
FINGERS = (-.040, 0, .040)                            # three broad fingers across the palm

BONES = {"hips": ((0, .005, 1.02), (0, .005, 1.14), None), "spine": ((0, .005, 1.14), (0, 0, 1.34), "hips"),
         "chest": ((0, 0, 1.34), (0, .012, 1.60), "spine"), "neck": ((0, .012, 1.60), (0, .002, 1.70), "chest"),
         "head": ((0, .002, 1.70), (0, .002, 2.00), "neck")}
for tag, sx in (("L", 1), ("R", -1)):
    flip = lambda v, sx=sx: Vector((sx * v[0], v[1], v[2]))
    at = lambda t, flip=flip: flip(SHOULDER + ARM_DIR * t)
    BONES[f"shoulder_{tag}"] = (flip((.05, .01, 1.56)), at(0), "chest")
    BONES[f"upper_arm_{tag}"] = (at(0), at(UPPER), f"shoulder_{tag}")
    BONES[f"forearm_{tag}"] = (at(UPPER), at(UPPER + FORE), f"upper_arm_{tag}")
    BONES[f"hand_{tag}"] = (at(UPPER + FORE), at(UPPER + FORE + PALM), f"forearm_{tag}")
    BONES[f"fingers_{tag}"] = (at(UPPER + FORE + PALM), at(UPPER + FORE + PALM + .09), f"hand_{tag}")
    BONES[f"thigh_{tag}"] = (flip(HIP), flip(KNEE), "hips")
    BONES[f"shin_{tag}"] = (flip(KNEE), flip(ANKLE), f"thigh_{tag}")
    BONES[f"foot_{tag}"] = (flip(ANKLE), flip((.132, -.17, .035)), f"shin_{tag}")
BONES = {k: (Vector(h), Vector(t), p) for k, (h, t, p) in BONES.items()}


def side(tag, v):
    return Vector((v[0] if tag == "L" else -v[0], v[1], v[2]))


def catmull(rows, per):
    out, ext = [], lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def at_z(rows, z):
    fine = catmull(rows, 10)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def surf(rows, z, ang, grow=0.0, square=2.0):
    """Point on a stack of sections; `square` above 2 fills out the corners of the ellipse."""
    _, rx, ry, yc = at_z(rows, z)
    c, s = math.cos(ang), math.sin(ang)
    k = (abs(c) ** square + abs(s) ** square) ** (-1 / square)
    return Vector(((rx + grow) * c * k, yc + (ry + grow) * s * k, z))


class Figure:
    def __init__(self, name, mats):
        self.name, self.mats = name, mats
        self.bm, self.owners, self.parts, self.weights = bmesh.new(), [], {}, {}

    # ---- mesh; every helper returns its vertices
    def own(self, verts, bones, part=None):
        self.owners.append((verts, bones))
        if part:
            self.parts.setdefault(part, []).extend(verts)
        return verts

    def loops(self, loops, mat, bones, cap=True, closed=True, part=None, smooth=True):
        vs = [[self.bm.verts.new(p) for p in loop] for loop in loops]
        n, faces = len(vs[0]), []
        for a, b in zip(vs, vs[1:]):
            faces += [self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n if closed else n - 1)]
        if cap:
            faces += [self.bm.faces.new(vs[0][::-1]), self.bm.faces.new(vs[-1])]
        for f in faces:
            f.material_index, f.smooth = mat, smooth
        return self.own([v for loop in vs for v in loop], bones, part)

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True, square=2.0, part=None):
        ring = lambda r: [surf([r, r], r[0], 2 * math.pi * k / sides, 0, square) + Vector((x, 0, 0)) for k in range(sides)]
        return self.loops([ring(r) for r in catmull(rows, per)], mat, bones, cap, part=part)

    def tube(self, origin, direction, rows, mat, bones, wide=(0, 1, 0), sides=18, per=3, part=None, cap=True):
        """rows: distance, radius along `wide`, radius across it."""
        d, wide = Vector(direction).normalized(), Vector(wide)
        wide = (wide - d * wide.dot(d)).normalized()
        v = d.cross(wide)
        return self.loops([[Vector(origin) + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
                            for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones, cap, part=part)

    def blob(self, center, size, mat, bones, rot=None, n=16, part=None):
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        vs = bmesh.ops.create_uvsphere(self.bm, u_segments=n, v_segments=max(6, n * 5 // 8), radius=1, matrix=m)["verts"]
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index, f.smooth = mat, True
        return self.own(vs, bones, part)

    def box(self, m, size, mat, bones, bevel=.0, part=None):
        """Block on frame m, its edges cut back by `bevel`."""
        x, y, z = (s / 2 for s in size)
        b = min(bevel, x * .8, y * .8, z * .8)
        rings = [(x - b, y - b, -z), (x, y, -z + b), (x, y, z - b), (x - b, y - b, z)] if b else [(x, y, -z), (x, y, z)]
        c = min(b * 1.2, (min(x, y) - b) * .9)
        ring = lambda a, e, h: [Vector(p) for p in ((a, -e + c, h), (a, e - c, h), (a - c, e, h), (-a + c, e, h),
                                                    (-a, e - c, h), (-a, -e + c, h), (-a + c, -e, h), (a - c, -e, h))] if b else \
            [Vector(p) for p in ((a, -e, h), (a, e, h), (-a, e, h), (-a, -e, h))]
        return self.loops([[m @ p for p in ring(*r)] for r in rings], mat, bones, part=part, smooth=False)

    def ring(self, m, r, w, mat, bones, sides=24, n=8, squash=1.0, part=None):
        """Torus on frame m, radius r, thickness w."""
        loops = [[m @ Vector(((r + w * math.cos(t)) * math.cos(a), (r + w * math.cos(t)) * math.sin(a) * squash, w * math.sin(t)))
                  for t in (2 * math.pi * j / n for j in range(n))] for a in (2 * math.pi * k / sides for k in range(sides + 1))]
        return self.loops(loops, mat, bones, cap=False, part=part)

    # ---- rig
    def build(self, skirt=None):
        """Weights the mesh to the nearest allowed bones, makes the armature, splits off named parts."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        groups = {}
        for verts, bones in self.owners:
            for v in verts:
                w = {}
                for b in bones:
                    a, e, _ = BONES[b]
                    t = min(max((v.co - a).dot(e - a) / (e - a).length_squared, 0), 1)
                    w[b] = 1 / max((v.co - a.lerp(e, t)).length, .004) ** 5
                if skirt and "thigh_L" in bones and "hips" in bones:
                    top, hem = skirt                  # the coat's skirt follows whichever leg is under it
                    pull = min(max((top - v.co.z) / (top - hem), 0), 1)
                    left = min(max(.5 + v.co.x / .16, 0), 1)
                    body = sum(x for b, x in w.items() if not b.startswith("thigh"))
                    w = {b: x / body * (1 - pull) for b, x in w.items() if not b.startswith("thigh")}
                    w.update(thigh_L=pull * left, thigh_R=pull * (1 - left))
                top4 = sorted(w.items(), key=lambda i: -i[1])[:4]
                total = sum(x for _, x in top4)
                for b, x in top4:
                    if x / total > .01:
                        groups.setdefault(b, []).append((v.index, x / total))
        for name, verts in self.parts.items():
            groups["part:" + name] = [(v.index, 1) for v in verts]
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(42))
        for m in self.mats:
            mesh.materials.append(m)
        body = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(body)
        for b, items in groups.items():
            g = body.vertex_groups.new(name=b)
            for i, x in items:
                g.add([i], x, "REPLACE")
        smart_uv(body)
        arm = self.arm = bpy.data.objects.new(self.name + "Rig", bpy.data.armatures.new(self.name + "Rig"))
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
        self.pieces = [body]
        for name in self.parts:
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
            self.pieces.append(piece)
        for ob in self.pieces:
            for g in [g for g in ob.vertex_groups if g.name.startswith("part:")]:
                ob.vertex_groups.remove(g)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.material_slot_remove_unused()
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        arm.animation_data_create()
        self.nodes = []
        for tag in "LR":                              # palm frames: -Y runs along the grip's forward, +Z out of the thumb side
            self.node(f"Hand_{tag}", f"hand_{tag}", side(tag, SHOULDER + ARM_DIR * (UPPER + FORE + .085)) + side(tag, (-.766, 0, -.643)) * .045,
                      Matrix(((1, 0, 0), -side(tag, ARM_DIR), (0, 0, 1))).transposed())
        return arm

    def node(self, name, bone, at, rot=None):
        """Attachment empty carried by a bone, placed in rest-pose coordinates. `rot` columns need only be roughly square."""
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_size = .06
        bpy.context.collection.objects.link(ob)
        ob.parent, ob.parent_type, ob.parent_bone = self.arm, "BONE", bone
        m = Matrix.Translation(at)
        if rot:
            y = rot.col[1].normalized()
            x = (rot.col[0] - y * rot.col[0].dot(y)).normalized()
            m = m @ Matrix((x, y, x.cross(y))).transposed().to_4x4()
        b = self.arm.data.bones[bone]
        ob.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
        ob.matrix_basis = m
        self.nodes.append(ob)
        return ob

    # ---- posing
    def solve(self, spec):
        """spec: bone -> world turn from rest [(axis, degrees), ...]; 'arm_L': (wrist, elbow hint, finger dir, palm dir);
        'leg_L': (ankle, knee hint, toe pitch degrees); 'move': hips offset. Returns world turns and joint positions."""
        turn, pos = {}, {}

        def two_bone(root, target, hint, a, b):
            to = target - root
            dist = min(max(to.length, abs(a - b) + .01), (a + b) * .9985)
            to = to.normalized()
            hint = Vector(hint)
            hint = (hint - to * hint.dot(to)).normalized()
            c = (a * a + dist * dist - b * b) / (2 * a * dist)
            mid = root + to * (a * c) + hint * (a * math.sqrt(max(1 - c * c, 0)))
            return mid, root + to * dist

        for name, (h, t, parent) in BONES.items():
            base = turn[parent] if parent else Quaternion()
            pos[name] = pos[parent] + base @ (h - BONES[parent][0]) if parent else h + Vector(spec.get("move", (0, 0, 0)))
            q = base
            for axis, deg in spec.get(name, ()):
                q = Quaternion(axis, math.radians(deg)) @ q
            limb, tag = name[:-2], name[-1]
            if limb in ("upper_arm", "thigh") and spec.get(("arm_" if limb == "upper_arm" else "leg_") + tag):
                target, hint = (Vector(v) for v in spec[("arm_" if limb == "upper_arm" else "leg_") + tag][:2])
                low = BONES[("forearm_" if limb == "upper_arm" else "shin_") + tag]
                mid, end = two_bone(pos[name], target, hint, (t - h).length, (low[1] - low[0]).length)
                q = (t - h).rotation_difference(mid - pos[name])
                turn["next_" + limb + tag] = (low[1] - low[0]).rotation_difference(end - mid)
            if limb == "forearm" and "next_upper_arm" + tag in turn:
                q = turn["next_upper_arm" + tag]
            if limb == "shin" and "next_thigh" + tag in turn:
                q = turn["next_thigh" + tag]
            if limb == "hand" and len(spec.get("arm_" + tag, ())) > 3:
                d1, p1 = (Vector(v).normalized() for v in spec["arm_" + tag][2:4])
                p1 = (p1 - d1 * p1.dot(d1)).normalized()
                d0, p0 = side(tag, ARM_DIR), side(tag, (-.766, 0, -.643))
                q = (Matrix((d1, p1, d1.cross(p1))).transposed() @ Matrix((d0, p0, d0.cross(p0)))).to_quaternion()
            if limb == "foot" and spec.get("leg_" + tag):
                q = Quaternion((1, 0, 0), math.radians(spec["leg_" + tag][2]))
            if limb == "fingers":
                curl = spec.get("curl_" + tag, 14)
                q = q @ Quaternion((0, 1, 0), math.radians(curl if tag == "L" else -curl))
            turn[name] = q
        return turn, pos

    def pose(self, spec, frame=None):
        turn, _ = self.solve(spec)
        for pb in self.arm.pose.bones:
            rest = pb.bone.matrix_local.to_quaternion()
            parent = BONES[pb.name][2]
            local = (turn[parent].inverted() if parent else Quaternion()) @ turn[pb.name]
            q = rest.inverted() @ local @ rest
            if q.dot(pb.rotation_quaternion) < 0:
                q.negate()
            pb.rotation_quaternion = q
            if frame:
                pb.keyframe_insert("rotation_quaternion", frame=frame)
        hips = self.arm.pose.bones["hips"]
        hips.location = hips.bone.matrix_local.to_quaternion().inverted() @ Vector(spec.get("move", (0, 0, 0)))
        if frame:
            hips.keyframe_insert("location", frame=frame)

    def clip(self, name, keys):
        ad = self.arm.animation_data
        ad.action = bpy.data.actions.new(name)
        for f, spec in keys:
            self.pose(spec, f)
        act, slot = ad.action, ad.action_slot
        track = ad.nla_tracks.new()
        track.name = name
        st = track.strips.new(name, 1, act)
        if st.action_slot is None:
            st.action_slot = slot
        track.mute, ad.action = True, None

    def triangles(self):
        n = 0
        for ob in self.pieces:
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
        return n


# ---------------------------------------------------------------- the talking head, and body parts every Hallin shares
def talking_head(fig, tone="dark", chin=1.700, top=2.015, floor=1.585, y=0.0, hair=None, tweaks=None, skin="Skin"):
    """The species' head from the shared tools on this figure's skeleton. floor: where the collar hides the neck. Colors the hands too."""
    import sys
    tools = os.path.join(os.path.dirname(HERE), "tools")
    if tools not in sys.path:
        sys.path.append(tools)
    from face_species import dressed
    from head_model import attach, build
    spec = dressed("hallin", tone, hair)
    spec["head"] = dict(spec["head"])
    for k, v in (tweaks or {}).items():
        old = spec["head"].get(k)
        spec["head"][k] = old | v if isinstance(v, dict) and isinstance(old, dict) else v
    trial = build("hallin", spec, clips=False)
    size = (top - chin) / (max(v.co.z for v in trial.data.vertices) + trial["half_height"])
    bpy.data.objects.remove(trial)
    fig.arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    head = build("hallin", spec, floor=(floor - chin) / size - spec["head"]["height"])
    attach(head, fig.arm, top, chin, y=y)
    tuck_neck(head, chin)
    fig.arm.data.pose_position = "POSE"
    head.name = "Head"
    fig.pieces.append(head)
    fig.head = head
    for m in fig.mats:
        if m.name.split(".")[0] == skin:
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
    return head


def tuck_neck(head, chin):
    """Draws the neck skin, which the fur hides all round, well inside the fur in every face shape."""
    import numpy as np
    me = head.data
    uv, cells = me.uv_layers.active.data, {}
    for p in me.polygons:
        u = uv[p.loop_start].uv
        cells.setdefault((int(u[0] * 8), int(u[1] * 8)), set()).update(p.vertices)
    skin = max((c for c in cells.items() if c[0] == (0, 0)), key=lambda c: len(c[1]))[1]      # the palette's first cell is skin
    ids = np.array(sorted(skin))
    for block in [me] + list(me.shape_keys.key_blocks):
        pts = block.vertices if block is me else block.data
        co = np.empty(len(pts) * 3, np.float32)
        pts.foreach_get("co", co)
        co = co.reshape(-1, 3)
        t = np.clip((chin - .012 - co[ids, 2]) / .030, 0, 1)
        k = 1 - .30 * t * t * (3 - 2 * t)
        co[ids, 0] *= k
        co[ids, 1] = .004 + (co[ids, 1] - .004) * k
        pts.foreach_set("co", co.ravel())


def face_clips(fig, on):
    """Mouth_Talk and Blink play in the exported file only; pictures and saved scenes have a resting face."""
    keys = fig.head.data.shape_keys
    for t in keys.animation_data.nla_tracks:
        t.mute = not on
    if not on:
        for k in keys.key_blocks[1:]:
            k.value = 0


def write_tones(path):
    """Beside a finished .glb: every skin tone as a face picture, with the matching hand and fur colors."""
    import json
    from face_species import TONES, dressed
    from head_model import colors, palette
    folder, info = os.path.splitext(path)[0] + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES["hallin"]:
        s = dressed("hallin", t)
        m, _ = palette("t", colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=f"{os.path.basename(folder)}/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    json.dump(info, open(os.path.splitext(path)[0] + ".tones.json", "w"), indent=1)


def bare_hand(fig, tag, mat):
    """Broad mitten-like hand: palm, three fingers and a thumb."""
    d, o = side(tag, ARM_DIR), side(tag, SHOULDER)
    hand, palm = [f"hand_{tag}"], UPPER + FORE
    fig.tube(o, d, [(palm - .02, .036, .030), (palm + .02, .044, .028), (palm + .065, .057, .027), (palm + .105, .058, .024), (palm + .128, .050, .015)],
             mat, hand, sides=16, per=3)
    for f, length in zip(FINGERS, (.082, .092, .078)):
        fig.tube(o + d * (palm + .108) + Vector((0, f, 0)), d + Vector((0, f * 1.1, 0)), [(0, .0185, .0175), (length * .5, .0178, .0170), (length * .85, .0155, .0145), (length, .006, .006)],
                 mat, [f"hand_{tag}", f"fingers_{tag}"], sides=10, per=2)
    fig.tube(o + d * (palm + .030) + Vector((0, -.030, 0)), d + Vector((0, -.95, 0)), [(0, .021, .020), (.04, .0195, .0185), (.070, .0165, .016), (.084, .006, .006)],
             mat, hand, wide=(0, 0, 1), sides=12, per=2)


# ---------------------------------------------------------------- poses both figures use
def standing(breath=0.0, look=0.0):
    out = {"chest": [((1, 0, 0), breath)], "head": [((1, 0, 0), -breath * .7), ((0, 0, 1), look)], "curl_L": 22, "curl_R": 22}
    for tag in "LR":
        out["arm_" + tag] = (side(tag, (.385 + breath * .003, -.075, .985)), side(tag, (.45, .9, 0)), side(tag, (.05, -.16, -1)), side(tag, (-1, .1, 0)))
    return out


def seated(breath=0.0, tap=0.0):
    """Sits with the hips .46 m lower: seat top at .46 m, knees at .54 m, hands resting on a console .74 m up."""
    out = {"move": (0, .10, -.455), "chest": [((1, 0, 0), 3 + breath)], "head": [((1, 0, 0), 3 - breath)], "curl_L": 10 + tap, "curl_R": 10 - tap}
    for tag, dz in (("L", tap), ("R", -tap)):
        out["leg_" + tag] = (side(tag, (.150, -.36, .105)), (0, -1, .6), 0)
        out["arm_" + tag] = (side(tag, (.24, -.42, .86 + dz * .0008)), side(tag, (.7, .3, -.6)), side(tag, (-.10, -1, -.12)), (0, .1, -1))
    return out
