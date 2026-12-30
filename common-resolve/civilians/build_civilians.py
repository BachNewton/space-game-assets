"""Builds the three human civilians on the officer's body and skeleton, with heads from the shared tools, and takes their pictures.

    python ..\\..\\tools\\run_blender.py build_civilians.py [build] [60] [61] [--draft --out <folder>] [--only resident,elder]

Writes human_resident.glb, human_townsperson.glb and human_elder.glb, with a .movement.json and .tones.json beside each, and
pictures 60_civilians and 61_civilians_home in ..\\renders. Metres, feet on the origin, facing -Y in Blender (+Z in glTF).
The body is built here, then new_head.py puts on the head and movement.py adds the clips.
"""
import json
import math
import os
import runpy
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.dirname(HERE)
sys.dont_write_bytecode = True
TOOLS = os.path.normpath(os.path.join(SET, "..", "tools"))
sys.path[:0] = [TOOLS, os.path.join(SET, "crew")]
from face import Head
from face_species import SPECIES
from pictures import args, crew, light, load, scene_for, shoot, studio

WHO = args[args.index("--only") + 1].split(",") if "--only" in args else ["resident", "townsperson", "elder"]
JOBS = [a for a in args if a in ("build", "60", "61")] or ["build", "60", "61"]
CHIN, TOP = 1.538, 1.812

ARM_DIR = Vector((.643, 0, -.766))
HEAD = [(1.545, .030, .040, -.022), (1.56, .048, .064, -.020), (1.59, .064, .083, -.012), (1.63, .074, .093, -.004),
        (1.67, .077, .099, 0), (1.71, .078, .101, .003), (1.75, .071, .092, .005), (1.78, .051, .067, .007), (1.797, .018, .026, .008)]
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
FRONT = -math.pi / 2
lerp = lambda a, b, u: a + (b - a) * u
clamp = lambda v, a=0.0, b=1.0: min(max(v, a), b)


def material(name, color, rough=.8, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    return m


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
    fine = catmull(rows, 8)
    z = clamp(z, fine[0][0], fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def surf(rows, z, ang, grow=0.0):
    _, rx, ry, yc = at_z(rows, z)
    return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


TRUNK, SKIRT, H = ["hips", "spine", "chest"], ["hips", "spine", "chest", "thigh_L", "thigh_R"], ["head"]


class Person:
    """Shapes are drawn at the officer's height; `tall` scales the finished person, bones included."""

    def __init__(self, name, tall, shoulder, mats, face):
        self.face = face
        self.name, self.tall, self.shoulder = name, tall, Vector((shoulder, .005, 1.402))
        self.bm, self.owners = bmesh.new(), []
        self.mats = {k: material(*v) for k, v in mats.items()}
        self.slot = {k: i for i, k in enumerate(mats)}
        B = {"hips": ((0, 0, .96), (0, 0, 1.08), None), "spine": ((0, 0, 1.08), (0, 0, 1.26), "hips"), "chest": ((0, 0, 1.26), (0, .008, 1.48), "spine"),
             "neck": ((0, .008, 1.48), (0, .004, 1.56), "chest"), "head": ((0, .004, 1.56), (0, .004, 1.80), "neck")}
        for t, sx in (("L", 1), ("R", -1)):
            at = lambda d: (sx * (shoulder + ARM_DIR.x * d), .005, 1.402 + ARM_DIR.z * d)
            B[f"shoulder_{t}"] = ((sx * .04, .005, 1.44), at(0), "chest")
            for bone, a, b, up in (("upper_arm", 0, .29, "shoulder"), ("forearm", .29, .55, "upper_arm"), ("hand", .55, .65, "forearm"), ("fingers", .65, .73, "hand")):
                B[f"{bone}_{t}"] = (at(a), at(b), f"{up}_{t}")
            B[f"thigh_{t}"] = ((sx * .095, 0, .94), (sx * .102, -.004, .51), "hips")
            B[f"shin_{t}"] = ((sx * .102, -.004, .51), (sx * .108, .012, .09), f"thigh_{t}")
            B[f"foot_{t}"] = ((sx * .108, .012, .09), (sx * .112, -.14, .03), f"shin_{t}")
        self.bones = {n: (Vector(h), Vector(t), p) for n, (h, t, p) in B.items()}

    # ---- shapes
    def loops(self, loops, mat, bones, cap=True, closed=True):
        vs = [[self.bm.verts.new(p) for p in loop] for loop in loops]
        n = len(vs[0])
        faces = [(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]) for a, b in zip(vs, vs[1:]) for k in range(n if closed else n - 1)]
        for f in faces + ([vs[0], vs[-1]] if cap is True else [vs[-1]] if cap == "end" else []):
            f = self.bm.faces.new(f)
            f.material_index, f.smooth = self.slot[mat], True
        self.owners.append(([v for loop in vs for v in loop], bones))

    def stack(self, rows, mat, bones, x=0.0, sides=28, per=3):
        self.loops([[Vector((x + rx * math.cos(2 * math.pi * k / sides), yc + ry * math.sin(2 * math.pi * k / sides), z)) for k in range(sides)]
                    for z, rx, ry, yc in catmull(rows, per)], mat, bones)

    def tube(self, o, d, rows, mat, bones, wide=Vector((0, 1, 0)), sides=16, per=2):
        d = d.normalized()
        v = d.cross(wide).normalized()
        self.loops([[o + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
                    for t, a, b in catmull(rows, per)], mat, bones)

    def blob(self, center, size, mat, bones, rot=None, u=14, v=8):
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1)))
        for f in {f for v in geo["verts"] for f in v.link_faces}:
            f.material_index, f.smooth = self.slot[mat], True
        self.owners.append((geo["verts"], bones))

    def sheet(self, fn, mat, bones, nu=24, nv=12, thick=.006):
        """Cloth with real thickness. fn(across 0..1, up 0..1, outward) gives a point."""
        rows = []
        for j in range(nv + 1):
            edge = [fn(i / nu, j / nv, 0) for i in range(nu + 1)]
            rows.append([fn(i / nu, j / nv, thick) for i in range(nu + 1)] + edge[::-1])
        self.loops(rows, mat, bones)

    def wire(self, pts, r, mat, bones, closed=False, sides=8, flat=1.0, lay=False):
        """A cord through points; flat < 1 squashes it into a band standing on edge, or lying flat with lay."""
        pts, n, loops = [Vector(p) for p in pts], len(pts), []
        for i, p in enumerate(pts):
            a, b = (pts[(i - 1) % n], pts[(i + 1) % n]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)])
            d = (b - a).normalized()
            up = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((0, 1, 0))
            s = d.cross(up).normalized() if not lay else (Vector((1, 0, 0)) - d * d.x).normalized()
            up = s.cross(d)
            loops.append([p + s * (r * (1 if lay else flat) * math.cos(2 * math.pi * k / sides)) + up * (r * (flat if lay else 1) * math.sin(2 * math.pi * k / sides)) for k in range(sides)])
        if closed:
            loops.append([Vector(v) for v in loops[0]])
        self.loops(loops, mat, bones, cap=not closed)

    # ---- body parts all three share
    def old_head(self):
        """A plain stand-in that tells new_head.py where the head goes; it is replaced."""
        self.stack(HEAD, "skin", H, sides=12, per=1)

    def on_head(self):
        """The finished head as a surface to fit hats and glasses to: at(az, el, lift) in this body's space."""
        spec = {**SPECIES["human"]["head"]}
        for k, v in self.face.items():
            spec[k] = {**spec.get(k, {}), **v} if isinstance(v, dict) else v
        h = Head(**spec)
        high = max(q[0][:, 2].max() for q in h.parts().values())
        k = (TOP - CHIN) / (high + h.s["h"])
        return lambda az, el, lift=0.0: Vector((h.on(az, el, lift / k) * k).tolist()) + Vector((0, 0, CHIN + h.s["h"] * k))

    def arms(self, mat, size=1.0, rolled=False):
        for t, sx in (("L", 1), ("R", -1)):
            d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * self.shoulder.x, .005, 1.402))
            arm = [f"upper_arm_{t}", f"forearm_{t}"]
            grow = lambda rows: [(q, a * size, b * size) for q, a, b in rows]
            top = [(-.050, .022, .020), (-.030, .044, .038), (0, .057, .050), (.05, .058, .052), (.14, .053, .050)]
            if rolled:
                self.tube(o, d, [(.22, .034, .033), (.29, .040, .038), (.35, .040, .037), (.46, .031, .028), (.555, .025, .020)], "skin", arm)
                self.tube(o, d, grow(top + [(.24, .050, .049), (.31, .050, .049)]), mat, [f"shoulder_{t}", *arm])
                self.tube(o, d, grow([(.292, .044, .043), (.297, .056, .055), (.312, .059, .058), (.332, .058, .057), (.344, .054, .053), (.346, .043, .042)]), mat, arm, per=2)
            else:
                self.tube(o, d, grow(top + [(.24, .049, .048), (.29, .048, .047), (.35, .049, .046), (.46, .042, .040), (.535, .040, .037), (.548, .036, .033)]), mat, [f"shoulder_{t}", *arm])
                self.tube(o, d, grow([(.497, .038, .036), (.500, .044, .042), (.520, .045, .042), (.543, .043, .040), (.550, .036, .033)]), mat, [f"forearm_{t}"], per=1)
            hand, fingers = [f"hand_{t}"], [f"hand_{t}", f"fingers_{t}"]
            self.tube(o, d, [(.535, .024, .019), (.565, .029, .017), (.60, .038, .0155), (.64, .040, .0135), (.660, .036, .010)], "skin", hand)
            for i, length in enumerate((.070, .080, .076, .060)):
                fan = (d + Vector((0, (i - 1.5) * .045, 0))).normalized()
                self.tube(o + d * .650 + Vector((0, -.029 + i * .0193, 0)), fan,
                          [(0, .0092, .0092), (length * .5, .0086, .0086), (length * .9, .0072, .0070), (length, .003, .003)], "skin", fingers, sides=12)
            self.tube(o + d * .575 + Vector((0, -.022, 0)), (d + Vector((0, -.75, 0))).normalized(), [(0, .013, .013), (.03, .0115, .011), (.058, .0095, .009), (.068, .004, .004)],
                      "skin", hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)

    def legs(self, mat, size=1.0, cuff=None, seat=1.0):
        """Trousers down to the shoe; cuff widens them at the ankle, None tucks them into boots."""
        self.stack([(.765, .110 * seat, .085, .004), (.80, .158 * seat, .108, .004), (.88, .174 * seat, .122, .003), (1.0, .160 * seat, .116, .002)], mat, ["hips", "thigh_L", "thigh_R"], sides=40)
        for t, sx in (("L", 1), ("R", -1)):
            rows = [(.40, .058, .063, .004), (.51, .061, .066, -.002), (.65, .072, .079, 0), (.80, .080, .092, .002), (.95, .062, .088, .002)]
            rows = [(.26, .046, .050, .010)] + rows if cuff is None else [(.070, .054 * cuff, .061 * cuff, .012), (.074, .058 * cuff, .066 * cuff, .012), (.10, .058 * cuff, .066 * cuff, .012), (.27, .060 * cuff, .066 * cuff, .008)] + rows
            self.stack([(z, a * (size if z > .3 else 1), b * (size if z > .3 else 1), c) for z, a, b, c in rows], mat, [f"thigh_{t}", f"shin_{t}"], x=sx * .102, sides=24)

    def shoes(self, high=None):
        for t, sx in (("L", 1), ("R", -1)):
            foot = [f"shin_{t}", f"foot_{t}"]
            low = [(.020, .046, .127, -.045), (.034, .046, .126, -.044), (.055, .045, .112, -.034), (.080, .043, .083, -.012)]
            if high:                                                          # rubber boots, folded at the top
                self.stack(low + [(.110, .046, .062, .008), (.170, .050, .057, .012), (.27, .061, .066, .009), (high, .066, .071, .004)], "shoes", foot, x=sx * .108, sides=28)
                self.stack([(high - .030, .064, .069, .005), (high - .028, .070, .075, .005), (high, .071, .076, .004), (high + .003, .062, .067, .004)], "sole", foot, x=sx * .108, sides=28, per=1)
            else:
                self.stack(low + [(.104, .041, .056, .006), (.118, .037, .048, .010)], "shoes", foot, x=sx * .108, sides=28)
            self.stack([(0, .046, .128, -.045), (.004, .050, .133, -.045), (.022, .050, .133, -.045), (.025, .046, .127, -.045)], "sole", foot, x=sx * .108, sides=28, per=1)

    # ---- mesh, skeleton, clips, file
    def rigged(self):
        """Turns the shapes into a mesh on its skeleton; returns both."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()

        def distance(p, a, b):
            ab = b - a
            return (p - (a + ab * clamp((p - a).dot(ab) / ab.length_squared))).length

        groups = {}
        for verts, bones in self.owners:
            for v in verts:
                w = {b: 1 / max(distance(v.co, *self.bones[b][:2]), .004) ** 5 for b in bones}
                if "thigh_L" in bones and "hips" in bones:                    # cloth follows the legs only below the hips
                    pull = clamp((.93 - v.co.z) / .19) * .55
                    for b in ("thigh_L", "thigh_R"):
                        w[b] *= pull
                top = sorted(w.items(), key=lambda i: -i[1])[:4]
                total = sum(x for _, x in top)
                for b, x in top:
                    if x / total > .01:
                        groups.setdefault(b, []).append((v.index, x / total))
        for v in bm.verts:
            v.co *= self.tall
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.set_sharp_from_angle(angle=math.radians(42))
        for m in self.mats.values():
            mesh.materials.append(m)
        body = bpy.data.objects.new(self.name, mesh)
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
        rig = bpy.data.objects.new(self.name + "Rig", bpy.data.armatures.new(self.name + "Rig"))
        bpy.context.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for name, (h, t, parent) in self.bones.items():
            eb = rig.data.edit_bones.new(name)
            eb.head, eb.tail = h * self.tall, t * self.tall
            if parent:
                eb.parent = rig.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        body.parent = rig
        body.modifiers.new("Armature", "ARMATURE").object = rig
        return body, rig

    def finish(self, tone, settings, keep=""):
        body, rig = self.rigged()
        greeting(rig)
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        body.select_set(True)
        path = os.path.join(HERE, f"human_{self.name.lower()}.glb")
        with tempfile.TemporaryDirectory() as tmp:
            raw, face = os.path.join(tmp, "body.glb"), os.path.join(tmp, "face.json")
            bpy.ops.export_scene.gltf(filepath=raw, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS")
            with open(face, "w", encoding="utf-8") as f:
                json.dump(self.face, f)
            sys.argv = ["blender", "--", raw, path, "human", f"tone={tone}", f"chin={CHIN * self.tall}", f"top={TOP * self.tall}", "y=0.0", f"head={face}", f"keep={keep}"]
            runpy.run_path(os.path.join(TOOLS, "new_head.py"))
        import movement
        movement.build(path, path, settings)
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent]
        print(f"BUILT {self.name}: {sum(len(q.vertices) - 2 for o in meshes for q in o.data.polygons)} triangles, {len({m.name for o in meshes for m in o.data.materials})} materials", flush=True)


def greeting(rig):
    """A small wave, the same one the officers know."""
    rig.animation_data_create()

    def stand():
        return {"upper_arm_L": [(Y, 29)], "upper_arm_R": [(Y, -29)], "forearm_L": [(X, -12)], "forearm_R": [(X, -12)], "fingers_L": [(Y, 14)], "fingers_R": [(Y, -14)]}

    def wave(wag):
        return {**stand(), "upper_arm_R": [(Y, 22), (X, -12)], "forearm_R": [(Y, 104 + wag)], "hand_R": [(Y, wag * .5)], "fingers_R": [], "head": [(Z, 5), (Y, -3)]}

    act = rig.animation_data.action = bpy.data.actions.new("Greeting")
    for f, turns in ((1, stand()), (18, wave(0)), (28, wave(16)), (38, wave(-12)), (48, wave(16)), (58, wave(0)), (80, stand())):
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
            rest, q = pb.bone.matrix_local.to_quaternion(), Quaternion()
            for axis, deg in turns.get(pb.name, ()):
                q = Quaternion(axis, math.radians(deg)) @ q
            pb.rotation_quaternion = rest.inverted() @ q @ rest
            pb.keyframe_insert("rotation_quaternion", frame=f)
    slot = rig.animation_data.action_slot
    track = rig.animation_data.nla_tracks.new()
    track.name = "Greeting"
    st = track.strips.new("Greeting", 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    rig.animation_data.action = None


# ================================================================ the people
def band(p, rows, z, mat, bones, tall=.045, out=.004, sides=40):
    """A ribbed band around a garment."""
    p.loops([[surf(rows, z + h, 2 * math.pi * k / sides, g) for k in range(sides)] for h, g in ((.001, -.006), (0, out), (tall, out), (tall + .003, -.003))], mat, bones, cap=False)


def neckline(p, rows, mat, r=.069, top=1.512, thick=.010, tilt=.013):
    """A collar that grows out of the garment, clear of the neck when the head turns."""
    loops = []
    for rise, grow in ((0, None), (.45, thick), (.90, thick), (1, thick * .5), (.90, 0), (-.1, -.002)):
        loop = []
        for a in (2 * math.pi * k / 40 for k in range(40)):
            if grow is None:
                loop.append(surf(rows, 1.474, a, .001))
            else:
                loop.append(Vector(((r + grow) * math.cos(a), .012 + (r + grow) * 1.02 * math.sin(a), lerp(1.482, top + tilt * math.sin(a), rise))))
        loops.append(loop)
    p.loops(loops, mat, ["chest"], cap=False)


def resident():
    """Keeps the commons garden aboard: knitted sweater with the sleeves rolled, canvas apron, soft deck shoes."""
    p = Person("Resident", .955, .158, dict(skin=("Skin", (.215, .100, .055), .6), sweater=("Knit oat", (.50, .37, .22), .85), apron=("Canvas indigo", (.050, .085, .165), .8),
               trousers=("Trousers clay", (.115, .062, .040), .8), shoes=("Deck shoes", (.25, .21, .17), .75), sole=("Soles", (.045, .038, .034), .7)),
               dict(width=.075, height=.110, jaw=.74, nose=dict(size=.0155, wide=12.5), mouth=dict(wide=13.5, lips=.0030, smile=2.0), eyes=dict(w=.0132, h=.0182), brows=dict(thick=1.6, arch=3.2),
                    hair=dict(front=45, temple=36, thick=.010, bun=.037, bun_el=22, lumps=.35, lump_size=18)))
    T = [(.83, .194, .146, .004), (.89, .192, .142, .004), (.97, .178, .130, .002), (1.06, .156, .116, 0), (1.12, .150, .112, -.002), (1.22, .158, .122, -.008), (1.30, .168, .130, -.010),
         (1.40, .172, .112, .002), (1.445, .150, .092, .008), (1.485, .088, .078, .012), (1.497, .070, .070, .012)]
    p.stack(T, "sweater", SKIRT, sides=40)
    band(p, T, .832, "sweater", SKIRT)
    neckline(p, T, "sweater")
    p.arms("sweater", .94, rolled=True)
    p.legs("trousers", 1.0, cuff=1.06, seat=1.04)
    p.shoes()
    A = [(.56, .222, .172, .002), (.70, .214, .164, .003), (.83, .202, .154, .004)] + [(z, a + .004, b + .004, c) for z, a, b, c in T[2:]]

    def apron(u, v, g):
        z = lerp(.585, 1.335, v)
        wide = lerp(66, 62, clamp((z - .585) / .4)) if z < 1.09 else lerp(62, 30, math.sin(clamp((z - 1.09) / .20) * math.pi / 2))
        return surf(A, z, FRONT + math.radians(wide) * (2 * u - 1), .007 + g)
    p.sheet(apron, "apron", SKIRT, 20, 20)
    p.sheet(lambda u, v, g: surf(A, lerp(.80, .945, v), FRONT + math.radians(27) * (2 * u - 1), .012 + g), "apron", SKIRT, 10, 3, .005)
    p.loops([[surf(A, z, 2 * math.pi * k / 40, g) for k in range(40)] for z, g in ((1.070, .004), (1.072, .016), (1.096, .016), (1.098, .004))], "apron", ["hips", "spine"], cap=False)

    def shoulder(x, y):                                                      # height of the sweater under a strap
        lo, hi = 1.30, 1.50
        for _ in range(24):
            z = (lo + hi) / 2
            _, rx, ry, yc = at_z(T, z)
            lo, hi = (z, hi) if (x / rx) ** 2 + ((y - yc) / ry) ** 2 < 1 else (lo, z)
        return lo
    for sx in (-1, 1):                                                       # straps over the shoulders, down to the waist tie
        def beside(z, x, side):                                              # a point on the bib's surface at this distance from the middle
            return surf(A, z, side * math.acos(sx * x / at_z(A, z)[1]), .010)
        path = [beside(z, x, -1) for z, x in ((1.322, .080), (1.365, .084), (1.40, .088))]
        path += [Vector((sx * .092, y, shoulder(.092, y) + .009)) for y in (-.050, -.020, .010, .040, .070)]
        path += [beside(z, x, 1) for z, x in ((1.39, .088), (1.32, .083), (1.22, .077), (1.085, .070))]
        p.wire(catmull([list(q) for q in path], 3), .0135, "apron", ["chest", "spine"], flat=.32, lay=True)
    p.old_head()
    p.finish("deep", dict(hem_fix=.9, stride=.98, cadence=1.02, sway=1.15, gesture="open"))


def townsperson():
    """Ferry hand on the Commonhold harbor: rain jacket, knitted cap, rubber boots."""
    p = Person("Townsperson", 1.0, .184, dict(skin=("Skin", (.56, .315, .225), .6), jacket=("Rain jacket brick", (.300, .070, .040), .62), trim=("Reflective band", (.60, .60, .56), .45),
               trousers=("Trousers grey", (.085, .092, .100), .8), shoes=("Rubber boots", (.030, .048, .050), .45), sole=("Boot trim", (.075, .100, .100), .55), cap=("Cap navy", (.022, .034, .062), .9)),
               dict(width=.083, height=.110, jaw=.84, square=2.6, nose=dict(size=.0195, wide=13), mouth=dict(wide=14, lips=.0014), eyes=dict(w=.0118, h=.0155), brows=dict(thick=2.9, arch=1.4, el=22),
                    hair=dict(front=46, temple=36, thick=.007)))
    T = [(.80, .230, .188, -.006), (.87, .229, .190, -.010), (.97, .222, .186, -.014), (1.06, .210, .176, -.016), (1.12, .206, .168, -.014), (1.22, .210, .158, -.008), (1.32, .214, .148, -.002),
         (1.40, .206, .128, .004), (1.445, .176, .104, .008), (1.485, .104, .088, .012), (1.497, .082, .080, .012)]
    p.stack(T, "jacket", SKIRT, sides=40)
    band(p, T, .800, "jacket", SKIRT, .030, .005)
    neckline(p, T, "jacket", .076, 1.518, .014)
    p.arms("jacket", 1.14)
    p.legs("trousers", 1.10, seat=1.16)
    p.shoes(high=.335)
    p.sheet(lambda u, v, g: surf(T, lerp(.812, 1.455, v), FRONT + .10 + math.radians(9) * (2 * u - 1), .003 + g), "jacket", SKIRT, 4, 18, .007)
    for sx in (-1, 1):
        at = FRONT + .03 + sx * math.radians(43)
        p.sheet(lambda u, v, g: surf(T, lerp(.850, .985, v), at + math.radians(17) * (2 * u - 1), .002 + g), "jacket", SKIRT, 8, 3, .009)
        p.sheet(lambda u, v, g: surf(T, lerp(.965, 1.005, v), at + math.radians(18.5) * (2 * u - 1), .009 + g), "jacket", SKIRT, 8, 2, .007)
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * .184, .005, 1.402))
        t = "L" if sx > 0 else "R"
        p.tube(o, d, [(.170, .056, .054), (.172, .0625, .0595), (.205, .0615, .0590), (.207, .055, .053)], "trim", [f"upper_arm_{t}", f"forearm_{t}"], per=1)
    p.old_head()
    at, rows, n = p.on_head(), [], 48                                        # the cap follows the head it sits on
    for up, lift in ((0, .003), (0, .017), (1.5, .023), (11, .024), (13, .019), (14, .017), *((q, .018) for q in (22, 32, 42, 50)), (200, .018)):
        ring = []
        for k in range(n):
            a = 360 * k / n
            low = 27 + 5 * math.cos(math.radians(a))                          # higher over the brow than at the back
            ring.append(at(a, min(low + up, 89.5), lift))
        rows.append(ring)
    p.loops(rows, "cap", H, cap="end")
    p.finish("olive", dict(hem_fix=.9, stride=.97, cadence=.95, sway=1.25, stance_width=1.15, gesture="broad", gesture_size=.8, toe_out=9), keep="Cap navy")


def elder():
    """Retired ship's teacher: long cardigan over a linen shirt, wide trousers, glasses."""
    p = Person("Elder", .905, .152, dict(skin=("Skin", (.400, .235, .145), .6), cardigan=("Wool heather", (.155, .175, .215), .88), shirt=("Linen", (.58, .54, .46), .8),
               trousers=("Trousers umber", (.060, .043, .036), .8), shoes=("Soft shoes", (.135, .060, .035), .7), sole=("Soles", (.040, .034, .030), .7), bronze=("Bronze", (.42, .25, .12), .35, .9)),
               dict(width=.076, height=.115, jaw=.70, nose=dict(size=.0165, wide=10, up=19), mouth=dict(wide=12, lips=.0011, smile=2.2), eyes=dict(w=.0120, h=.0150, open_up=33), brows=dict(el=21, thick=1.5, arch=1.6),
                    hair=dict(front=52, temple=46, side=6, nape=-46, thick=.0085)))
    T = [(.79, .196, .148, .004), (.89, .190, .144, .003), (.97, .180, .136, 0), (1.06, .166, .126, -.003), (1.12, .160, .120, -.004), (1.22, .160, .116, -.004), (1.32, .164, .112, -.002),
         (1.40, .163, .102, .006), (1.445, .142, .088, .012), (1.485, .086, .076, .014), (1.497, .070, .070, .013)]
    p.stack(T, "shirt", SKIRT, sides=32)
    neckline(p, T, "shirt", .069, 1.514, .008)
    p.arms("cardigan", .96)
    p.legs("trousers", 1.10, cuff=1.24, seat=1.06)
    p.shoes()
    K = [(.60, .222, .176, .010), (.70, .216, .170, .008), (.80, .208, .162, .006)] + [(z, a + .006, b + .006, c) for z, a, b, c in T[1:]]
    gap = lambda z: math.radians(lerp(17, 30, clamp((z - 1.05) / .40)))

    settle = lambda z: clamp((1.488 - z) / .035)                              # lies down on the shirt at the neck

    def cardigan(u, v, g):
        z = lerp(.62, 1.490, v)
        return surf(K, z, FRONT + lerp(gap(z), 2 * math.pi - gap(z), u), .006 * settle(z) + g * max(settle(z), .3))
    p.sheet(cardigan, "cardigan", SKIRT, 36, 20, .007)
    for sx in (-1, 1):
        def edge(u, v, g):                                                    # ribbed front edge
            z = lerp(.617, 1.488, v)
            return surf(K, z, FRONT + sx * (gap(z) + math.radians(1 - 9 * u)), .009 * max(settle(z), .35) + g * max(settle(z), .3))
        p.sheet(edge, "cardigan", SKIRT, 3, 20, .009)
        p.sheet(lambda u, v, g: surf(K, lerp(.735, .885, v), FRONT + sx * math.radians(53) + math.radians(16) * (2 * u - 1), .010 + g), "cardigan", SKIRT, 8, 3, .008)
    for z in (.86, .98, 1.10):
        p.blob(surf(K, z, FRONT + gap(z) - math.radians(3), .020), (.0095, .005, .0095), "bronze", SKIRT, u=12, v=6)
    p.old_head()
    at = p.on_head()                                                          # thin wire glasses, standing clear of lids and brows
    for sx in (-1, 1):
        rim = [at(sx * 25 + 12.5 * math.cos(a), 1.5 + 13 * math.sin(a), .011) for a in (2 * math.pi * k / 24 for k in range(24))]
        p.wire(rim, .0014, "bronze", H, closed=True, sides=6)
        p.wire([at(sx * q, 3, h) for q, h in ((37.5, .011), (50, .011), (62, .010), (74, .010), (84, .010))], .0014, "bronze", H, sides=6)
    p.wire([at(q, 4, h) for q, h in ((-12.5, .011), (-6, .010), (0, .008), (6, .010), (12.5, .011))], .0014, "bronze", H, sides=6)
    p.finish("silver_elder", dict(hem_fix=.9, energy=.6, stride=.80, cadence=.84, run_stride=.74, run_cadence=.86, bounce=.75, sway=1.1, arm_swing=.65, stoop=9, head_pitch=-2, toe_out=9, toe_off=38,
                  gesture="precise", gesture_size=.9), keep="Bronze")


# ================================================================ build and pictures
person = lambda who: os.path.join(HERE, f"human_{who}.glb")
if __name__ == "__main__":
    if "build" in JOBS:
        for who in WHO:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.render.fps = 30
            dict(resident=resident, townsperson=townsperson, elder=elder)[who]()
    if "60" in JOBS:
        studio()
        load(crew("slate"), (-1.42, .10, 0), 10, "Idle", .1, smile=.4)
        load(person("resident"), (-.48, -.05, 0), 6, "Talk", .27, smile=.5, viseme_E=.4)
        load(person("townsperson"), (.50, .05, 0), -4, "Idle", .3, smile=.4)
        load(person("elder"), (1.42, -.05, 0), -12, "Talk", .5, smile=.7)
        shoot("60_civilians", (0, -7.4, 1.18), (0, 0, .915), 69)
    if "61" in JOBS:                                                              # tending the planters on the bridge, with an officer off watch
        scene_for((.075, .085, .105))
        load(os.path.join(SET, "common_resolve_bridge.glb"))
        STEP = .16
        load(person("resident"), (1.72, 4.40, STEP), 42, "Talk", .27, smile=.5, viseme_E=.5)
        load(crew("moss"), (3.45, 4.22, STEP), -60, "Idle", .1, smile=.6)
        for loc, e, size, col, to in (((.6, 2.6, 2.7), 60, 1.4, (1, .93, .84), (2.2, 4.5, 1.1)), ((4.4, 3.3, 2.5), 34, 1.2, (1, .93, .84), (2.2, 4.6, 1.0)), ((-3, 3.6, 2.5), 40, 1.6, (1, .95, .88), (0, 5, 1))):
            light("AREA", loc, e, size, col, to)
        shoot("61_civilians_home", (.30, 3.05, 1.68), (2.28, 4.55, .98), 20)
    print("CIVILIANS OK")
