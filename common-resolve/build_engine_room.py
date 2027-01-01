"""Builds the engine room of the Common Resolve as a walkable room, true to scale.

Run through the queue:  python ..\\tools\\run_blender.py build_engine_room.py [draft] [views=62,63] [norender]

The front end of the ship's faster-than-light core. The blue cells and bronze coil rings seen between the two arms
carry on through the aft wall, on the same axis and with the same ring spacing, and end here in a bronze nose. People work round it on two levels.
Origin on the floor in the middle of the room, forward along -Y, metres. Ship position: see SHIP_AT below.
What the surfaces are made of comes from tools/materials.py, and the screens, labels and the light in the core from engine_pictures.py.
Parts that repeat (wall bays, frames, coils, strakes, tanks, spare cells) are one mesh placed many times.
Writes common_resolve_engine_room.blend, common_resolve_engine_room.glb and renders 62 and 63.
"""
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OFFICERS = os.path.join(HERE, "crew")
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import materials
import duty_kit
import room_lamps
import solid_room
from engine_pictures import LABELS, RECTS, SIZE
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "draft" in ARGS
ONLY = next((a[6:].split(",") for a in ARGS if a.startswith("views=")), None)
random.seed(5)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

# ================================================================ shared kit: materials (same values as build_ship.py)
def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
MATS = [material("Armor pearl", (.45, .48, .52), .3, .46), material("Armor pale", (.56, .58, .60), .3, .48),
        material("Armor shade", (.33, .37, .42), .35, .44), material("Deep blue", (.022, .070, .17), .35, .32),
        material("Dark machinery", (.028, .032, .040), .6, .45), material("Bronze fittings", (.46, .27, .13), .95, .30),
        material("Window glass", (.02, .04, .06), .1, .06, alpha=.22), material("Cabin light", (1.0, .86, .70), glow=2.2),
        material("Heat panels", (.10, .030, .018), .3, .6), material("Field light", (.015, .085, 1.0), glow=2.4),
        material("Engine light", (1.0, .30, .05), glow=2.6)]
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, HEAT, FIELD, ENGINE = range(11)


def extra(*args, **kw):
    MATS.append(material(*args, **kw))
    return len(MATS) - 1


root = None


def new_root(name):
    global root
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    return root


# ================================================================ shared kit: mesh helpers
def finish(bm, name, parent=None, loc=(0, 0, 0), sharp=50, recalc=True, rot=None):
    flat = [f for f in bm.faces if f.calc_area() < 1e-9]
    if flat:
        bmesh.ops.delete(bm, geom=flat, context="FACES")
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in MATS:
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.set_sharp_from_angle(angle=math.radians(sharp))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.location = parent or root, loc
    if rot:
        ob.rotation_euler = rot
    if not name.startswith(("Collision", "Trigger")):          # broad faces stay flat, their bevels take the bend
        m = ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        bpy.context.view_layer.update()
        ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        bpy.data.meshes.remove(mesh)
        ob.data.name = name
    return ob


def soften(bm, width=.003, segments=2, angle=40):
    """Rounds every sharp edge added since the last call, so that edges catch the light."""
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if not f.tag])
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and not any(f.tag for f in e.link_faces) and e.calc_face_angle(0) > math.radians(angle)]
    if edges and width:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=.5, affect="EDGES", clamp_overlap=True, material=-1, loop_slide=True)
    for f in bm.faces:
        f.tag = True


def instance(src, name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """Another object on the same mesh."""
    ob = bpy.data.objects.new(name, src.data)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    bpy.context.collection.objects.link(ob)
    return ob


def pivot(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    ob.empty_display_size = .3
    bpy.context.collection.objects.link(ob)
    return ob


def empty(name, loc, forward=(0, -1, 0), parent=None):
    """The empty's -Y axis points along `forward`."""
    ob = pivot(name, loc, parent)
    ob.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    return ob


def paint(geo, mat):
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def box(bm, m, size, mat, bevel=0.0):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    if bevel:
        edges = list({e for v in geo["verts"] for e in v.link_edges})
        out = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * .48), segments=2 if max(size) > 2 or bevel > .002 else 1, profile=.6, affect="EDGES")
        for f in out["faces"]:
            f.material_index = mat


def tube(bm, a, b, r0, r1, mat, seg=32, cap=True):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=(b - a).length, matrix=m), mat)


def ball(bm, m, size, mat, seg=16):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    paint(bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(seg // 2, 4), radius=1, matrix=m @ Matrix.Diagonal((*size, 1))), mat)


def loft(bm, loops, mat, closed=True, cap=True, ring=False, uv=True):
    """Skin a list of equal-length point loops. `mat` is an index or a function of (row, column).
    UVs are drawn in meters, U along the list of loops and V around each, so grain and weave follow the part."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    P = np.array([[tuple(p) for p in loop] for loop in loops], float)
    n = P.shape[1]
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([P, P[:1]]) if ring else P, axis=0), axis=2).mean(1))])
    around = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).mean(0))])
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if ring else [])
    for i, (a, b) in enumerate(pairs):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat(i, k) if callable(mat) else mat
            if uv:
                f[drawn] = 1
                for l, (g, h) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                    l[lay].uv = along[g], around[h]
    if cap and not ring:
        for i, end in ((0, vs[0]), (len(vs) - 2, vs[-1])):
            bm.faces.new(end).material_index = mat(i, 0) if callable(mat) else mat


def sweep(bm, path, r, mat, seg=14, cap=True):
    """Round pipe along a list of points."""
    seg = max(seg, 16)
    path = [Vector(p) for p in path]
    loops, up = [], None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        up = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
        w = t.cross(up)
        q = r(i / (len(path) - 1)) if callable(r) else r
        loops.append([p + up * (q * math.cos(2 * math.pi * k / seg)) + w * (q * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    loft(bm, loops, mat, cap=cap)


def revolve(bm, profile, mats, m=Matrix(), seg=64, closed=True, arc=(0, 2 * math.pi)):
    """profile: (radius, height along Z of m). UVs run round the part in meters, except on deck covering. Bolt heads have six sides, all else is round."""
    seg = seg if seg <= 8 else max(seg, 28)
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    up = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(profile, profile[1:] + profile[:1])])])
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
    count = seg if full else seg + 1
    rings = []
    for s in range(count):
        a = arc[0] + (arc[1] - arc[0]) * s / seg
        rings.append([bm.verts.new(m @ Vector((r * math.cos(a), r * math.sin(a), z))) for r, z in profile])
    n = len(profile)
    for s in range(seg):
        for k in range(n if closed else n - 1):
            q = [rings[s][k], rings[s][(k + 1) % n], rings[(s + 1) % count][(k + 1) % n], rings[(s + 1) % count][k]]
            f = bm.faces.new(q)
            f.material_index = mats if isinstance(mats, int) else mats[k]
            if MATS[f.material_index].name != "Deck covering":
                f[drawn] = 1
                r = (profile[k][0] + profile[(k + 1) % n][0]) / 2 * (arc[1] - arc[0]) / seg
                for l, (g, h) in zip(f.loops, ((s, k), (s, k + 1), (s + 1, k + 1), (s + 1, k))):
                    l[lay].uv = g * r, up[h]
    if not full and closed:
        for r in (rings[0], rings[-1]):
            bm.faces.new(r).material_index = mats if isinstance(mats, int) else mats[0]


def smooth(points, per=6, closed=False):
    """Catmull-Rom through points of any dimension."""
    pts = [np.array(p, float) for p in points]
    n, out = len(pts), []
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for j in range(per):
            u = j / per
            out.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out + ([] if closed else [pts[-1]])


def curve(keys, y):
    """Smooth interpolation that never overshoots its keys."""
    if y <= keys[0][0]:
        return keys[0][1]
    if y >= keys[-1][0]:
        return keys[-1][1]
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    m = [d[0]] + [0 if p * q <= 0 else 2 * p * q / (p + q) for p, q in zip(d, d[1:])] + [d[-1]]
    i = next(k for k in range(len(d)) if y <= keys[k + 1][0])
    h = keys[i + 1][0] - keys[i][0]
    t = (y - keys[i][0]) / h
    return ((1 + 2 * t) * (1 - t) ** 2 * keys[i][1] + t * (1 - t) ** 2 * h * m[i]
            + t * t * (3 - 2 * t) * keys[i + 1][1] + t * t * (t - 1) * h * m[i + 1])


def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def inside(poly, pts):
    """Which 2D points lie in the polygon."""
    poly, pts = np.asarray(poly), np.asarray(pts)
    hit = np.zeros(len(pts), bool)
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, 0)):
        cross = (y0 > pts[:, 1]) != (y1 > pts[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= cross & (pts[:, 0] < (x1 - x0) * (pts[:, 1] - y0) / (y1 - y0) + x0)
    return hit


def even(outline, n):
    """The same closed outline with n points spaced evenly along it."""
    p = np.array(outline + outline[:1], float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p / np.ptp(p, 0), axis=0).T))])
    t = np.linspace(0, d[-1], n, endpoint=False)
    return [tuple(q) for q in np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)]


class Skin:
    """A curved surface fn(u, v) cut cleanly along any drawn outline: windows, doors, seams, painted bands.

    v is in turns when closed. `scale` is the rough length of one unit of v, so triangles come out even.
    Areas are (name, outline in (u, v), material); later ones win. Holes are areas whose material is None.
    """

    def __init__(self, fn, us, vs, scale, base, closed=True, thick=.12, sign=0):
        self.fn, self.us, self.vs, self.scale, self.base, self.closed, self.thick = fn, us, vs, scale, base, closed, thick
        self.areas, self.lines, self.sign, self.meters = [], [], 1, None
        pts = [fn(u, v) for u in us[1:-1:3] for v in vs[:-1:3]]
        mid = sum(pts, Vector()) / len(pts)
        if sign:
            self.sign = sign
        elif closed:
            self.sign = 1 if sum((self.normal(u, v)).dot(fn(u, v) - Vector((mid.x, fn(u, v).y, mid.z))) for u in us[1:-1:3] for v in vs[:-1:3]) > 0 else -1

    def normal(self, u, v):
        e, g = 1e-3 * (self.us[-1] - self.us[0]), 1e-3 * (self.vs[-1] - self.vs[0])
        hi, lo = min(u + e, self.us[-1]), max(u - e, self.us[0])
        n = (self.fn(hi, v) - self.fn(lo, v)).cross(self.fn(u, v + g) - self.fn(u, v - g))
        if n.length < 1e-12:
            return self.normal(u + (3 * e if u < (self.us[0] + self.us[-1]) / 2 else -3 * e), v)
        return n.normalized() * self.sign

    def frame(self, u, v, lift=0.0):
        """Z out of the surface, Y along increasing u."""
        n, e = self.normal(u, v), 1e-3 * (self.us[-1] - self.us[0])
        t = (self.fn(min(u + e, self.us[-1]), v) - self.fn(max(u - e, self.us[0]), v))
        t = (t - n * t.dot(n)).normalized()
        return Matrix.Translation(self.fn(u, v) + n * lift) @ Matrix((t.cross(n), t, n)).transposed().to_4x4()

    def shape(self, u, v, w, h, power=4, n=28, skew=0.0):
        """Rounded outline, w metres along u and h metres along v, centred on (u, v)."""
        e = .01
        du = (self.fn(u + e, v) - self.fn(u - e, v)).length / (2 * e)
        dv = (self.fn(u, v + e * .1) - self.fn(u, v - e * .1)).length / (.2 * e)
        out = []
        for k in range(200):
            a = 2 * math.pi * k / 200
            c, s = math.cos(a), math.sin(a)
            p, q = (math.copysign(abs(t) ** (2 / power), t) for t in (c, s))
            out.append((u + (p * w / 2 + skew * q * h / 2) / du, v + q * h / 2 / dv))
        return even(out, n)

    def area(self, name, outline, mat):
        self.areas.append((name, [tuple(p) for p in outline], mat))

    def band(self, name, u0, u1, mat):
        a, b = self.vs[0], self.vs[-1]
        n = 200
        self.area(name, [(u0, a + (b - a) * k / n) for k in range(n + 1)] + [(u1, b - (b - a) * k / n) for k in range(n + 1)], mat)

    def stripe(self, name, path0, path1, mat):
        self.area(name, list(path0) + list(reversed(path1)), mat)

    def seam(self, path, width=.05, depth=.035, mat=None, loop=False):
        """A recessed panel line along (u, v) points."""
        path = [tuple(p) for p in path]
        left, right, l2, r2 = [], [], [], []
        n = len(path)
        for i, (u, v) in enumerate(path):
            a, b = (path[(i - 1) % n], path[(i + 1) % n]) if loop else (path[max(i - 1, 0)], path[min(i + 1, n - 1)])
            e = 1e-3
            du = (self.fn(min(u + e, self.us[-1]), v) - self.fn(max(u - e, self.us[0]), v)).length / (2 * e) or 1
            dv = (self.fn(u, v + e) - self.fn(u, v - e)).length / (2 * e) or 1
            t = Vector(((b[0] - a[0]) * du, (b[1] - a[1]) * dv)).normalized()
            for lst, k in ((left, 1), (right, -1), (l2, .45), (r2, -.45)):
                lst.append((u - t.y * k * width / 2 / du, v + t.x * k * width / 2 / dv))
        self.lines.append((left, right, l2, r2, loop, [self.fn(*p) for p in path], width, depth, DARK if mat is None else mat))

    def ring(self, u, width=.05, depth=.035, mat=None, v0=None, v1=None):
        a, b = self.vs[0] if v0 is None else v0, self.vs[-1] if v1 is None else v1
        n = max(4, round(200 * (b - a) / (self.vs[-1] - self.vs[0])))
        self.seam([(u, a + (b - a) * k / n) for k in range(n + 1)], width, depth, mat)

    def solve(self):
        s = self.scale
        coords, edges = [], []

        def chain(pts, loop):
            start = len(coords)
            coords.extend((u, v * s) for u, v in pts)
            edges.extend((start + i, start + i + 1) for i in range(len(pts) - 1))
            if loop:
                edges.append((start + len(pts) - 1, start))

        lo, hi = self.vs[0], self.vs[-1]
        clampv = lambda pts: [(min(max(u, self.us[0]), self.us[-1]), min(max(v, lo), hi)) for u, v in pts]
        for _, outline, _ in self.areas:
            chain(clampv(outline), True)
        for l, r, l2, r2, loop, *_ in self.lines:
            for p in (l, r, l2, r2):
                chain(clampv(p), loop)
        seg = np.array([[coords[a], coords[b]] for a, b in edges]) if edges else np.zeros((0, 2, 2))
        cell = min(np.diff(self.us).min(), np.diff(self.vs).min() * s)
        grid = np.array([(u, v * s) for u in self.us for v in self.vs])
        near = np.full(len(grid), 1e9)
        for a, b in seg:
            ab = b - a
            t = np.clip(((grid - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            near = np.minimum(near, np.hypot(*(grid - a - t[:, None] * ab).T))
        rim = np.isclose(grid[:, 0], self.us[0]) | np.isclose(grid[:, 0], self.us[-1]) | np.isclose(grid[:, 1], lo * s) | np.isclose(grid[:, 1], hi * s)
        for p, d, keep in zip(grid, near, rim):
            if d > cell * .42 or (keep and d > 1e-5):
                coords.append(tuple(p))
        for u in (self.us[0], self.us[-1]):      # outer frame keeps the rectangle whole
            coords.extend(((u, lo * s), (u, hi * s)))
        res = delaunay_2d_cdt([Vector(c) for c in coords], edges, [], 0, 1e-6, False)
        self.p2 = np.array([(p.x, p.y / s) for p in res[0]])
        self.tri = [f for f in res[2] if len(f) == 3]
        c = np.array([self.p2[list(f)].mean(0) for f in self.tri])
        names, mats = np.full(len(c), "", object), np.full(len(c), -9, object)
        for name, outline, mat in self.areas:
            hit = inside(clampv(outline), c)
            names[hit], mats[hit] = name, -1 if mat is None else mat
        for l, r, l2, r2, loop, _, _, _, mat in self.lines:
            if loop:
                hit = inside(l, c) ^ inside(r, c)
            else:
                hit = inside(l + r[::-1], c)
            hit &= mats != -1
            mats[hit] = mat
        self.names, self.mats, self.cent = names, mats, c
        co = np.array([self.fn(*p) for p in self.p2])
        sink = np.zeros(len(co))
        for *_, path, width, depth, _ in [(None, *ln[5:]) for ln in self.lines]:
            path = np.array(path)
            for a, b in zip(path, path[1:]):
                ab = b - a
                t = np.clip(((co - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
                d = np.linalg.norm(co - a - t[:, None] * ab, axis=1)
                sink[d < width * .36] = depth
        self.co, self.sink = co, sink
        self.nrm = np.array([self.normal(*p) for p in self.p2])
        return self

    def emit(self, bm, pick=None, offset=0.0, mat=None, skip=(), grooves=True, where=None):
        """Add faces to bm. pick: only these areas; otherwise everything except holes. offset < 0 moves inward."""
        made = {}
        lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")

        def vert(i):
            p = self.co[i] + self.nrm[i] * (offset - (self.sink[i] if grooves else 0))
            key = tuple(np.round(p, 4))
            if key not in made:
                made[key] = bm.verts.new(p)
            return made[key]

        for f, name, m, c in zip(self.tri, self.names, self.mats, self.cent):
            if (name not in pick) if pick is not None else (m == -1 or name in skip):
                continue
            if where and not where(*c):
                continue
            q = [vert(i) for i in f]
            if len(set(q)) < 3:
                continue
            use = mat if mat is not None else self.base(*c) if m in (-9, -1) and callable(self.base) else self.base if m in (-9, -1) else m
            try:
                face = bm.faces.new(q)
                face.material_index = use(*c) if callable(use) else use
                if self.meters:
                    face[drawn] = 1
                    for l, i in zip(face.loops, f):
                        l[lay].uv = self.meters(*self.p2[i])
            except ValueError:
                pass

    def jamb(self, bm, name, mat, a=0.0, b=None):
        """Walls of a hole, from offset a to offset b."""
        b = -self.thick if b is None else b
        for n, outline, _ in self.areas:
            if n == name:
                at = lambda o: [self.fn(*p) + self.normal(*p) * o for p in outline]
                loft(bm, [at(a), at(b)], mat, cap=False)

    def trim(self, bm, name, mat, w=.05, h=.03, seg=12):
        """A rounded frame around an outline."""
        for n, outline, _ in self.areas:
            if n == name:
                pts = [(self.fn(*p), self.normal(*p)) for p in outline]
                loops = []
                for i, (p, nn) in enumerate(pts):
                    t = (pts[(i + 1) % len(pts)][0] - pts[i - 1][0]).normalized()
                    o = t.cross(nn)
                    loops.append([p + o * (w * math.cos(2 * math.pi * k / seg)) + nn * (h * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
                loft(bm, loops, mat, ring=True)


# ================================================================ shared kit: collision, clips, export
def solid(name, center, size, parent=None, rot=None):
    b = bmesh.new()
    m = Matrix.Translation(center) @ (rot.to_matrix().to_4x4() if rot else Matrix())
    box(b, m, size, DARK)
    return hidden(finish(b, name, parent))


def convex(name, points, parent=None):
    b = bmesh.new()
    for q in points:
        b.verts.new(q)
    out = bmesh.ops.convex_hull(b, input=b.verts[:])
    bmesh.ops.delete(b, geom=list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    return hidden(finish(b, name, parent))


def hidden(ob):
    ob.display_type, ob.hide_render = "WIRE", True
    return ob


def unwrap(ob):
    """UVs at true scale: one repeat covers tile_m of the face's material. Faces with drawn UVs (in meters) keep their direction, screens
    keep their picture, and everything else is projected along its main axis."""
    me = ob.data
    nl, np_ = len(me.loops), len(me.polygons)
    lay = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")
    old, co, idx, nrm, tot, mi = np.empty(nl * 2), np.empty(len(me.vertices) * 3), np.empty(nl, int), np.empty(np_ * 3), np.empty(np_, int), np.empty(np_, int)
    lay.data.foreach_get("uv", old)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", idx)
    me.polygons.foreach_get("normal", nrm)
    me.polygons.foreach_get("loop_total", tot)
    me.polygons.foreach_get("material_index", mi)
    own = np.zeros(np_, int)
    if "drawn" in me.attributes:
        me.attributes["drawn"].data.foreach_get("value", own)
        me.attributes.remove(me.attributes["drawn"])
    lay = me.uv_layers[0]
    each = lambda per_face: np.repeat(per_face, tot)     # noqa: E731
    size = np.array([m.get("tile_m", 1.0) if m else 1.0 for m in me.materials] or [1.0])
    axis = np.abs(nrm.reshape(-1, 3)).argmax(1)
    out = np.take_along_axis(co.reshape(-1, 3)[idx], np.array([[1, 2], [0, 2], [0, 1]])[each(axis)], 1)
    keep = each(own) == 1
    old = old.reshape(-1, 2)
    out[keep] = old[keep]
    out /= size[each(mi)][:, None]
    show = np.array([bool(m) and m.name.startswith("Display") for m in me.materials] or [False])[each(mi)]
    out[show] = old[show]
    lay.data.foreach_set("uv", out.ravel())


def tidy(top):
    """UVs on everything and no unused material slots."""
    for ob in {o.data.name: o for o in top.children_recursive if o.type == "MESH"}.values():
        me = ob.data
        unwrap(ob)
        used = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("material_index", used)
        keep = np.unique(used)
        remap = np.zeros(max(len(me.materials), 1), int)
        remap[keep] = np.arange(len(keep))
        mats = [me.materials[k] for k in keep]
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", remap[used])


CLIPS = {}


def clip(name, ob, prop, keys, linear=False):
    """keys: [(frame, value)]. The object is left in its first pose; pose() can set any clip to its end."""
    if ob.animation_data is None:
        ob.animation_data_create()
    act = bpy.data.actions.new(f"{name}_{ob.name}_{prop}")
    ob.animation_data.action = act
    for f, v in keys:
        setattr(ob, prop, v)
        ob.keyframe_insert(prop, frame=f)
    slot = ob.animation_data.action_slot
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if linear else "BEZIER"
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ob.animation_data.action = None
    setattr(ob, prop, keys[0][1])
    CLIPS.setdefault(name, []).append((ob, prop, keys))


def pose(name, t=1.0):
    """Set a mechanism to its start (0), end (1) or in between, for checks and pictures."""
    for ob, prop, keys in CLIPS[name]:
        f = keys[0][0] + (keys[-1][0] - keys[0][0]) * t
        for (f0, a), (f1, b) in zip(keys, keys[1:]):
            if f0 <= f <= f1:
                k = (f - f0) / (f1 - f0)
                setattr(ob, prop, tuple(p + (q - p) * k for p, q in zip(a, b)))
    bpy.context.view_layer.update()


def triangles(top):
    return sum(len(p.vertices) - 2 for d in {o.data for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger"))} for p in d.polygons)


def export(top, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            setattr(ob, prop, keys[0][1])
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (top, *top.children_recursive):
        ob.hide_set(False)
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=bool(CLIPS), export_animation_mode="NLA_TRACKS", export_lights=True, export_extras=True)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    print("EXPORTED", os.path.basename(path), "triangles, each mesh once:", triangles(top),
          "in scene:", sum(len(p.vertices) - 2 for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons),
          "clips:", sorted(CLIPS))


# ================================================================ screens
DISPLAY = LABEL = CORE = None


def displays(glow=1.5):
    """Screens (dark glass over a picture), printed labels from the same sheet, and the light that streams through the core."""
    global DISPLAY, LABEL, CORE
    source = os.path.join(HERE, "engine_pictures.py")
    paths = [os.path.join(HERE, n) for n in ("engine_pictures.jpg", "engine_plasma.jpg")]
    if any(not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(source) for p in paths):
        subprocess.run(["python", source], check=True)
    sheet, light_ = (bpy.data.images.load(p) for p in paths)
    DISPLAY, LABEL = extra("Displays", (.006, .008, .012), 0, .16, glow=glow), extra("Display labels", (1, 1, 1), 0, .42)
    CORE = extra("Core glow", (.06, .22, 1.0), 0, .3, glow=3.4)
    for k, img, socket in ((DISPLAY, sheet, "Emission Color"), (LABEL, sheet, "Base Color"), (CORE, light_, "Emission Color")):
        nt = MATS[k].node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs[socket])


def picture_uv(k, u, v):
    x, y, w, h = RECTS[k]
    return (x + 3 + (w - 6) * u) / SIZE, 1 - (y + h - 3 - (h - 6) * v) / SIZE


def ring_of(at, u0, u1, v0, v1, grow, lift, r, n=None, m=10):
    """A rounded rectangle on a surface at(u, v, lift), all in meters, grown outward by `grow`."""
    n = n or (5 if r < .02 else 8)
    pts = []
    for cu, cv, a0 in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        pts += [(cu + (r + grow) * math.cos(math.radians(a0 + 90 * k / n)), cv + (r + grow) * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):     # long sides follow the bend of the surface
        k = m if math.hypot(b[0] - a[0], b[1] - a[1]) > 3 * r else 1
        out += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    return [at(u, v, lift) for u, v in out]


def framed(bm, at, w, h, k=None, r=.008, rim=.009, high=.007, mat=None, bend=11, crop=(0, 0, 1, 1), fill=None):
    """A screen set in its frame: a rounded metal rim stands around glass that lies a little lower. at(u, v, lift) gives points, u 0 to w to
    the viewer's right, v 0 to h upward. crop shows part of picture k; without k it is a plate of material `fill`."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=bend) for g, l in ((-.0005, .0005), (.0002, high - .0015), (.002, high), (rim - .002, high), (rim + .0005, -.006))]
    loft(bm, rows, SHADE if mat is None else mat, cap=False)
    lay = bm.loops.layers.uv.verify()
    us, vs = np.linspace(0, w, bend + 1), np.linspace(0, h, 3 if bend < 20 else 9)
    grid = [[bm.verts.new(at(u, v, .0015)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = DISPLAY if k is not None else fill
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                if k is not None:
                    l[lay].uv = picture_uv(k, crop[0] + (crop[2] - crop[0]) * us[a] / w, crop[1] + (crop[3] - crop[1]) * vs[b] / h)


def fastener(bm, m, r=.008):
    """A quarter-turn fastener: collar, sunk head and slot. m: Z out of the surface."""
    revolve(bm, [(r * 1.36, -.001), (r * 1.16, .0017), (0, .0011)], SHADE, m, 10, closed=False)
    m = m @ Matrix.Rotation(.6, 4, "Z")
    bm.faces.new([bm.verts.new(m @ Vector((x * r * .62, y * r * .12, .0022))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]).material_index = DARK


def button(bm, m, r=.0075, cap=None):
    """A push button in a metal collar."""
    cap = PALE if cap is None else cap
    revolve(bm, [(r * 1.4, -.001), (r * 1.36, .003), (r * 1.05, .003)], SHADE, m, 14 if r < .01 else 48, closed=False)
    revolve(bm, [(r, .0), (r, .0045), (r * .80, .0060), (0, .0062)], cap, m, 14 if r < .01 else 48, closed=False)


def knob(bm, m, r=.014, high=.016):
    """A turning control with a fluted grip and a pointer."""
    revolve(bm, [(r * 1.35, -.001), (r * 1.35, .0015), (r * 1.2, .0025), (r * .9, .0025)], SHADE, m, 32, closed=False)
    n = 48
    rows = [[m @ Vector(((r * s_ - f * .0009 * (k % 4 < 2)) * math.cos(math.tau * k / n), (r * s_ - f * .0009 * (k % 4 < 2)) * math.sin(math.tau * k / n), z)) for k in range(n)]
            for z, s_, f in ((.002, 1, 1), (high - .003, .95, 1), (high - .001, .90, .3), (high, .80, 0))]
    loft(bm, rows, DARK)
    box(bm, m @ Matrix.Translation((0, r * .45, high + .0002)), (.0016, r * .6, .0008), LIT)


def rocker(bm, m, on=True):
    """A two-way switch in its frame, with a light that shows its state."""
    box(bm, m @ Matrix.Translation((0, 0, .001)), (.020, .034, .003), SHADE, .001)
    box(bm, m @ Matrix.Translation((0, 0, .0045)) @ Matrix.Rotation(.16 if on else -.16, 4, "X"), (.013, .024, .006), DARK, .0015)
    box(bm, m @ Matrix.Translation((0, .0225, .0012)), (.010, .004, .0020), LIT if on else SHADE)


def vent(bm, at, w, h, slats=5):
    """An air outlet: a rounded metal frame with angled slats over a dark opening. at(u, v, lift) as in framed()."""
    framed(bm, at, w, h, r=.012, rim=.012, high=.010, fill=DARK, bend=8)
    c, s, half = math.cos(.7), math.sin(.7), h / slats * .36
    for k in range(slats):
        y = h * (k + .5) / slats
        loft(bm, [[at(x, y + c * a - s * b, .006 + -s * a - c * b) for a, b in ((-half, -.0011), (half - .0008, -.0011), (half, 0), (half - .0008, .0011), (-half, .0011))] for x in (.001, w - .001)], SHADE)


def plate(bm, at, w, h, mat, thick=.006, r=.018, pull=True):
    """A cover that comes off: a rounded plate on four fasteners, with a small pull. at(u, v, lift) as in framed()."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=8) for g, l in ((0, -.02), (0, thick - .002), (-.0006, thick - .0006), (-.002, thick))]
    loft(bm, rows, mat, uv=False, cap=False)
    us, inner = np.linspace(r, w - r, 9), [bm.verts.new(p) for p in rows[-1]]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=[bm.edges.new((a, b)) for a, b in zip(inner, inner[1:] + inner[:1])])
    for f in {f for v in inner for f in v.link_faces}:
        f.material_index = mat
    for x in (.028, w - .028):
        for y in (.028, h - .028):
            fastener(bm, spot(at, x, y, thick), .007)
    if pull:
        m = spot(at, w / 2, h - .072, thick)
        framed(bm, flat_at(m @ Matrix.Translation((-.05, -.013, .0016))), .10, .026, r=.010, rim=.004, high=.003, fill=DARK, bend=1)
        sweep(bm, [m @ Vector(p) for p in ((-.040, 0, 0), (-.034, 0, .008), (.034, 0, .008), (.040, 0, 0))], .0035, BRONZE, 10)


def flat_at(m):
    """at() for a flat screen: m is the frame of its lower left corner."""
    return lambda u, v, lift: m @ Vector((u, v, lift))


# ================================================================ shared kit: pictures
def light(kind, loc, energy, color=(1, 1, 1), target=None, size=1.0, angle=2, spot=60):
    d = bpy.data.lights.new("Light", kind)
    d.energy, d.color = energy, color
    if kind == "SUN":
        d.angle = math.radians(angle)
    elif kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    if kind == "SPOT":
        d.spot_size = math.radians(spot)
    o = bpy.data.objects.new("Light", d)
    o.location = loc
    if target is not None:
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    return o


cam = None


def camera(samples=48, bloom=.4):
    global cam
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for key, val in (("Threshold", 1.2), ("Strength", bloom), ("Size", .45)):
        if key in glare.inputs:
            glare.inputs[key].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_end, cam.data.clip_start = 5000, .05
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16 if DRAFT else samples
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = (800, 450) if DRAFT else (1600, 900)



def wanted(name):
    """views=a,b picks pictures by the start of their name; a trailing = asks for that one alone."""
    return "norender" not in ARGS and (ONLY is None or any(name == v[:-1] if v.endswith("=") else name.startswith(v) for v in ONLY))



def shot(name, loc, target, lens=50, folder="renders"):
    if not wanted(name):
        return
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, folder, name + ".png")
    bpy.ops.render.render(write_still=True)


def bring(path, name, matrix=Matrix(), end=()):
    """Import a .glb under a holder for pictures and checks. Mechanisms named in `end` are shown finished."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    holder = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(holder)
    holder.matrix_world = matrix
    for o in new:
        if o.parent is None:
            o.parent = holder
        if o.name.startswith(("Icosphere", "Collision", "Trigger")):
            o.hide_render = True
            o.display_type = "WIRE"
        ad = o.animation_data
        if ad:
            final = {}
            for tr in ad.nla_tracks:
                if any(tr.name.startswith(e) for e in end):
                    for st in tr.strips:
                        bag = st.action.layers[0].strips[0].channelbag(st.action_slot)
                        for fc in bag.fcurves if bag else ():
                            final[(fc.data_path, fc.array_index)] = fc.keyframe_points[-1].co[1]
                tr.mute = True
            ad.action = None
            for (path_, i), val in final.items():
                if not path_.startswith("pose"):
                    getattr(o, path_)[i] = val
    bpy.context.view_layer.update()
    return holder, new


def officer(color, loc, turn=0.0, clip="Idle", rank=3):
    """A bridge officer in the first frame of a clip, hips over `loc` when seated."""
    holder, new = bring(os.path.join(OFFICERS, f"officer_{color}.glb"), "Officer", Matrix.Translation(loc) @ Matrix.Rotation(math.radians(turn), 4, "Z"))
    rig = next(o for o in new if o.type == "ARMATURE")
    track = next(t for t in rig.animation_data.nla_tracks if t.name.split(".")[0] == clip)
    track.mute, now = False, bpy.context.scene.frame_current
    bpy.context.scene.frame_set(int(track.strips[0].frame_start) + 1)
    held = {pb.name: pb.matrix_basis.copy() for pb in rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones}
    track.mute = True
    bpy.context.scene.frame_set(now)
    for pb in rig.pose.bones:
        pb.matrix_basis = held[pb.name]
    bpy.context.view_layer.update()
    if clip == "Seated":
        off = rig.matrix_world @ rig.pose.bones["hips"].head - Vector(loc)
        holder.location -= Vector((off.x, off.y, 0))
    for o in new:
        if o.type == "MESH" and o.data.shape_keys:                            # a resting face with a slight smile
            o.data.shape_keys.animation_data_clear()
            for key in o.data.shape_keys.key_blocks[1:]:
                key.value = .35 if key.name == "smile" else 0
        if o.name.startswith("RankBar_") and int(o.name[8]) > rank:
            o.hide_render = True
    bpy.context.view_layer.update()
    return holder, rig, new


# ================================================================ parts this room is made of
def mark(bm):
    """Leaves what is there so far as it is when soften() runs next."""
    for f in bm.faces:
        f.tag = True


def orient(bm, base):
    """Turns every part outwards, except the faces in base, which already face the room."""
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f not in base])


def frame_at(p, x, y):
    """A frame at p: X and Y as given (made square), Z out of the surface."""
    x = Vector(x).normalized()
    z = x.cross(Vector(y)).normalized()
    return Matrix.Translation(p) @ Matrix((x, z.cross(x), z)).transposed().to_4x4()


def along(p, d):
    """A frame at p with Z along d."""
    m = Vector(d).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = Vector(p)
    return m


def spot(at, u, v, lift=0.0):
    """A frame on a surface at(u, v, lift): X to the right, Y up, Z out."""
    p, x, y = at(u, v, lift), at(u + .002, v, lift) - at(u - .002, v, lift), at(u, v + .002, lift) - at(u, v - .002, lift)
    return frame_at(p, x, y)


def part(at, u0, v0):
    """The same surface with its corner moved to (u0, v0)."""
    return lambda u, v, lift: at(u0 + u, v0 + v, lift)


def block(bm, m, size, mat, bevel=.004, seg=1):
    """A box with rounded edges: one cut for small parts, two for large ones."""
    m = m if isinstance(m, Matrix) else Matrix.Translation(m)
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    if bevel:
        out = bmesh.ops.bevel(bm, geom=list({e for v in geo["verts"] for e in v.link_edges}), offset=min(bevel, min(size) * .45), segments=seg, profile=.5, affect="EDGES")
        for f in out["faces"]:
            f.material_index = mat


def sheet(bm, at, w, h, mat, thick=.006, r=.03, bevel=.004, back=-.04, nu=1, nv=1, n=3):
    """A plate with round corners and a rounded edge that follows any surface at(u, v, lift). nu and nv: how often its face is divided."""
    def rows(g):
        R = max(r + g, .0004)
        low = [(-g + R - R * math.cos(q), R - R * math.sin(q)) for q in np.linspace(0, math.pi / 2, n + 1)]
        mid = [(v, 0) for v in np.linspace(-g + R, h + g - R, nv + 1)[1:-1]]
        return [(v, -g + i, w + g - i) for v, i in low + mid + [(h - v, i) for v, i in reversed(low)]]

    def rim(g):                                  # points round the edge, as (row, column) of the face
        q = rows(g)
        us = lambda k: np.linspace(q[k][1], q[k][2], nu + 1)     # noqa: E731
        m = len(q)
        return ([(u, q[0][0]) for u in us(0)] + [(q[k][2], q[k][0]) for k in range(1, m - 1)] + [(u, q[-1][0]) for u in us(m - 1)[::-1]] + [(q[k][1], q[k][0]) for k in range(m - 2, 0, -1)])

    face = [[bm.verts.new(at(u, v, thick)) for u in np.linspace(a, b, nu + 1)] for v, a, b in rows(-bevel)]
    m = len(face)
    for a, b in zip(face, face[1:]):
        for k in range(nu):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k])).material_index = mat
    loops = [[bm.verts.new(at(u, v, l)) for u, v in rim(g)] for g, l in ((0, back), (0, thick - bevel), (-bevel * .3, thick - bevel * .3))]
    loops.append(face[0] + [face[k][-1] for k in range(1, m - 1)] + face[-1][::-1] + [face[k][0] for k in range(m - 2, 0, -1)])
    c = len(loops[0])
    for a, b in zip(loops, loops[1:]):
        for k in range(c):
            bm.faces.new((a[k], a[(k + 1) % c], b[(k + 1) % c], b[k])).material_index = mat
    made = list({f for loop in loops for v in loop for f in v.link_faces} | {f for row in face for v in row for f in v.link_faces})
    bmesh.ops.recalc_face_normals(bm, faces=made)
    top = face[m // 2][0].link_faces[0]
    if top.normal.dot(at(w / 2, h / 2, thick + .01) - at(w / 2, h / 2, thick)) < 0:
        bmesh.ops.reverse_faces(bm, faces=made)


def bolt(bm, m, r=.012, washer=True):
    if washer:
        revolve(bm, [(r * 1.7, -.001), (r * .95, .0032)], SHADE, m, 10, closed=False)
    revolve(bm, [(r, 0), (r * .97, r * .8), (0, r * .95)], SHADE, m, 6, closed=False)


def label(bm, m, w, name, h=None, lift=.0018):
    """A printed label, w wide, centered on the frame m."""
    lay = bm.loops.layers.uv.verify()
    x, y, a, b = LABELS[name]
    h = h or w * b / a
    f = bm.faces.new([bm.verts.new(m @ Vector((sx * w / 2, sy * h / 2, lift))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = LABEL
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (x + 2 + (a - 4) * u) / SIZE, 1 - (y + b - 2 - (b - 4) * v) / SIZE


def dial_face(bm, m, r, name, lift):
    """A round picture on the frame m."""
    lay = bm.loops.layers.uv.verify()
    x, y, a, b = LABELS[name]
    turns = [math.tau * k / 48 for k in range(48)]
    f = bm.faces.new([bm.verts.new(m @ Vector((r * math.cos(t), r * math.sin(t), lift))) for t in turns])
    f.material_index = LABEL
    for l, t in zip(f.loops, turns):
        l[lay].uv = (x + a * (.5 + .485 * math.cos(t))) / SIZE, 1 - (y + b * (.5 - .485 * math.sin(t))) / SIZE


def wrap(bm, m, r, half, w, name, n=12):
    """A label wound on a pipe or a drum: m has Z along the axis; it covers `half` degrees either side of X and is w long."""
    lay = bm.loops.layers.uv.verify()
    x, y, a, b = LABELS[name]
    rows = [[bm.verts.new(m @ Vector((r * math.cos(t), r * math.sin(t), z))) for z in (-w / 2, w / 2)] for t in np.linspace(-math.radians(half), math.radians(half), n + 1)]
    for k, (p, q) in enumerate(zip(rows, rows[1:])):
        f = bm.faces.new((p[0], q[0], q[1], p[1]))
        f.material_index = LABEL
        for l, (u, v) in zip(f.loops, ((0, k), (0, k + 1), (1, k + 1), (1, k))):
            l[lay].uv = (x + 2 + (a - 4) * u) / SIZE, 1 - (y + 2 + (b - 4) * v / n) / SIZE


def fillet(points, r, n=6):
    """The same line with every corner turned through a true arc, as a pipe is bent."""
    pts = [Vector(p) for p in points]
    out = [pts[0]]
    for a, p, b in zip(pts, pts[1:], pts[2:]):
        d, e = (a - p), (b - p)
        half = (math.pi - d.angle(e)) / 2
        if half < .02:
            continue
        t = min(r * math.tan(half), d.length * .49, e.length * .49)
        A_, B_, w = p + d.normalized() * t, p + e.normalized() * t, math.cos(half)
        for k in range(n + 1):
            s = k / n
            out.append((A_ * (1 - s) ** 2 + p * (2 * w * s * (1 - s)) + B_ * s ** 2) / ((1 - s) ** 2 + 2 * w * s * (1 - s) + s ** 2))
    return out + [pts[-1]]


def flange(bm, p, d, r, mat, bolts=8, seg=22, long=1.0):
    """Two bolted flanges that join a pipe of radius r."""
    m, k = along(p, d), long
    revolve(bm, [(r * .99, -.060 * k), (r * 1.10, -.042 * k), (r * 1.52, -.038 * k), (r * 1.55, -.005 * k), (r * 1.48, 0), (r * 1.55, .005 * k),
                 (r * 1.52, .038 * k), (r * 1.10, .042 * k), (r * .99, .060 * k)], mat, m, seg, closed=False)
    for a in range(bolts):
        t = m @ Matrix.Rotation(math.tau * a / bolts, 4, "Z") @ Matrix.Translation((r * 1.31, 0, 0))
        for s in (0, math.pi):
            bolt(bm, t @ Matrix.Rotation(s, 4, "X") @ Matrix.Translation((0, 0, .040 * k)), min(.012, r * .10), False)


def collar(bm, p, d, r, mat, wide=.05, thick=.012, seg=28):
    """A clamp or a band round a pipe."""
    a, b, c = r - .002, r + thick, min(.004, thick * .5)
    revolve(bm, [(a, -wide / 2), (b, -wide / 2 + c), (b, wide / 2 - c), (a, wide / 2)], mat, along(p, d), seg, closed=False)


def handwheel(bm, m, r=.09, mat=None):
    """A valve wheel: rounded rim, five spokes, hub and nut. m: Z along the stem."""
    n = 24
    loft(bm, [[m @ Vector(((r + r * .11 * math.cos(q)) * math.cos(t), (r + r * .11 * math.cos(q)) * math.sin(t), r * .11 * math.sin(q))) for q in np.linspace(0, math.tau, 7, endpoint=False)] for t in np.linspace(0, math.tau, n, endpoint=False)], HEAT if mat is None else mat, ring=True)
    for k in range(5):
        t = math.tau * k / 5
        sweep(bm, [m @ Vector((q * r * math.cos(t), q * r * math.sin(t), z * r)) for q, z in ((.1, -.10), (.5, -.08), (.95, 0))], r * .062, SHADE, 6)
    revolve(bm, [(r * .22, -r * .30), (r * .22, r * .04), (r * .18, r * .08), (0, r * .08)], SHADE, m, 16, closed=False)
    bolt(bm, m @ Matrix.Translation((0, 0, r * .07)), r * .11, False)


def valve(bm, p, d, up, r, mat):
    """A valve in a pipe of radius r: body between two flanges, bonnet, stem and wheel towards `up`."""
    p, d, up = Vector(p), Vector(d).normalized(), Vector(up).normalized()
    revolve(bm, [(r, -r * 1.6), (r * 1.15, -r * 1.2), (r * 1.55, -r * .5), (r * 1.62, 0), (r * 1.55, r * .5), (r * 1.15, r * 1.2), (r, r * 1.6)], mat, along(p, d), 24, closed=False)
    for s in (-1, 1):
        flange(bm, p + d * s * r * 2.1, d, r, mat, 6, 18, .55)
    m = along(p, up)
    revolve(bm, [(r * 1.0, r * 1.1), (r * 1.0, r * 1.75), (r * 1.25, r * 1.8), (r * 1.25, r * 2.0), (r * .55, r * 2.1), (r * .5, r * 2.7), (r * .2, r * 2.75), (r * .2, r * 3.6)], [mat, mat, mat, mat, SHADE, SHADE, SHADE], m, 18, closed=False)
    handwheel(bm, m @ Matrix.Translation((0, 0, r * 3.6)), r * 1.5)


def lamp(bm, m, r=.09):
    """A round light let into a surface."""
    revolve(bm, [(r, -.01), (r, .006), (r * .92, .011), (r * .78, .011), (r * .66, -.001)], SHADE, m, 24, closed=False)
    revolve(bm, [(r * .68, .001), (r * .34, .003), (0, .003)], LIT, m, 24, closed=False)


def hatch(bm, at, w, h, mat, thick=.008):
    """A service door: raised plate, two hinges, a sunk pull and quarter-turn locks."""
    sheet(bm, at, w, h, mat, thick, .03, .004, -.01, 1, max(1, round(h / .3)))
    for v in (h * .18, h * .82):
        m = spot(at, .004, v, thick)
        block(bm, m @ Matrix.Translation((.030, 0, .002)), (.052, .070, .005), SHADE, .0015)
        tube(bm, m @ Vector((0, -.035, .003)), m @ Vector((0, .035, .003)), .007, .007, SHADE, 12)
        for q in (-.02, .02):
            fastener(bm, m @ Matrix.Translation((.038, q, .0045)), .0045)
        fastener(bm, spot(at, w - .035, v, thick), .009)
    m = spot(at, w - .075, h / 2, thick) @ Matrix.Rotation(math.pi / 2, 4, "Z")
    framed(bm, flat_at(m @ Matrix.Translation((-.065, -.018, .0016))), .13, .036, r=.014, rim=.005, high=.004, fill=DARK, bend=1)
    sweep(bm, fillet([m @ Vector(p) for p in ((-.052, 0, 0), (-.046, 0, .012), (.046, 0, .012), (.052, 0, 0))], .008, 3), .0045, BRONZE, 10)


def grating(name, w, d, pitch=.040):
    """One panel of open floor: bars across, rods along, an edge frame. Its top lies at z = 0, its middle at the origin."""
    b = bmesh.new()
    for y in np.arange(-d / 2 + pitch * .75, d / 2 - pitch * .3, pitch):
        block(b, (0, y, -.0165), (w - .012, .005, .031), SHADE, 0)
    for x in np.linspace(-w / 2, w / 2, max(4, round(w / .15)) + 1)[1:-1]:
        block(b, (x, 0, -.0045), (.006, d - .012, .006), SHADE, 0)
    for s in (-1, 1):
        block(b, (0, s * (d / 2 - .006), -.017), (w - .004, .007, .034), SHADE, .001)
        block(b, (s * (w / 2 - .006), 0, -.017), (.007, d - .004, .034), SHADE, .001)
        for q in (-1, 1):
            block(b, (s * (w / 2 - .035), q * (d / 2 - .035), -.004), (.045, .045, .008), SHADE, .002)
            fastener(b, Matrix.Translation((s * (w / 2 - .035), q * (d / 2 - .035), 0)), .008)
    return finish(b, name)


# ================================================================ the room and where it lies
SHIP_AT = Vector((0, -33.5, -5.6))               # room origin in the ship: the core's axis is the ship's centre line
HALF_L, WIDE, TALL, AXIS = 12.5, 9.4, 12.6, 5.6  # half length, half width, height, height of the core's axis above the floor
DECK_Z, DECK_X, DECK_Y = 4.6, 6.7, -8.9          # gallery: height, inner edge of the side walks, aft edge of the front deck
RINGS = [-2.833, 7.833]                          # coil rings: ship y -36.33 and -25.67, in step with the ship's
BAY = 3.05                                       # distance between the frames
FRAMES = [-12.2 + BAY * k for k in range(9)]
new_root("CommonResolveEngineRoom")
displays(1.7)
EDGE = extra("Warm composite", (.013, .022, .040), 0, .40)          # deep blue-black, where hands and arms rest
RED = extra("Warning red", (.32, .024, .016), 0, .40)
SIGNAL = extra("Signal light", (.30, .52, 1), glow=1.6)
EMERGENCY = extra("Emergency light", (.70, .84, 1), glow=2.2 * room_lamps.STANDBY)
WORN = extra("Worn deck", (.085, .096, .112), 0, .62)
CLOTH = extra("Seat cloth", (.040, .070, .135), 0, .85)
TINT = extra("Tinted glass", (.012, .018, .026), 0, .07)
DECK = extra("Deck covering", (.13, .15, .18), 0, .75)
ALARM = extra("Alarm light", (1, .05, .02), glow=3.2)
COPPER = extra("Copper windings", (.66, .33, .20), .95, .30)
CEIL = extra("Ceiling panels", (.56, .57, .58), 0, .62)
TUBE = extra("Core glass", (.55, .75, 1.0), 0, .05, alpha=.10)
for k_, set_, color_, rough_, metal_ in (             # what each surface is made of: materials.py
        (PEARL, "painted", (.52, .55, .58), .38, 0), (PALE, "painted", (.56, .58, .60), .44, 0), (SHADE, "cast", (.33, .37, .42), .42, .75),
        (BLUE, "painted", (.022, .070, .17), .36, 0), (DARK, "composite", (.028, .032, .040), .55, 0), (BRONZE, "painted", (.70, .49, .30), .24, 1),
        (COPPER, "brushed", (.70, .36, .22), .30, 1), (HEAT, "painted", (.155, .034, .020), .42, 0), (EDGE, "composite", (.013, .022, .040), .40, 0), (RED, "painted", (.32, .024, .016), .40, 0), (WORN, "deck", (.085, .096, .112), .50, 0), (CLOTH, "cloth", (.040, .070, .135), .85, 0),
        (DECK, "deck", (.13, .15, .18), .84, 0), (CEIL, "ceiling", (.34, .365, .39), .62, 0)):
    materials.dress(MATS[k_], set_, color_, rough_, metal_)
LOCAL = Matrix.Rotation(math.radians(-90), 4, "X")       # Z of this frame runs aft along the core
AXM = Matrix.Translation((0, 0, AXIS)) @ LOCAL
RADIAL = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
turn_y = lambda deg: (0, math.radians(deg), 0)
half_turn = (0, 0, math.pi)


def on_core(a, r, y=0.0):
    """A frame on a drum round the core's axis, a degrees round it: X round the drum, Y aft, Z outwards. Relative to the axis."""
    return LOCAL @ Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Translation((r, 0, y)) @ RADIAL


def wall_x(z):
    """Half width of the barrel-shaped room at height z."""
    t = min(abs(z - 5.8) / (TALL - 5.8 if z > 5.8 else 7.8), 1)
    return WIDE * (1 - t ** 3) ** (1 / 3)


side = [(wall_x(z), z) for z in np.linspace(0, 9.2, 200)]
side += [(x, 5.8 + (TALL - 5.8) * (1 - (x / WIDE) ** 3) ** (1 / 3)) for x in np.linspace(side[-1][0], 0, 200)[1:]]
SIDE_ = np.array(side)
RISE = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(SIDE_, axis=0).T))])     # length of wall from the floor up
up_to = lambda z: float(np.interp(z, SIDE_[:200, 1], RISE[:200]))                 # that length at height z of the wall
in_to = lambda x: float(np.interp(-x, -SIDE_[199:, 0], RISE[199:]))               # and at distance x from the middle of the ceiling


def port(v, lift=0.0):
    """Point (x, z) of the port wall, v meters up from the floor, `lift` meters into the room."""
    x, z = np.interp(v, RISE, SIDE_[:, 0]), np.interp(v, RISE, SIDE_[:, 1])
    dx, dz = np.interp(v + .05, RISE, SIDE_[:, 0]) - np.interp(v - .05, RISE, SIDE_[:, 0]), np.interp(v + .05, RISE, SIDE_[:, 1]) - np.interp(v - .05, RISE, SIDE_[:, 1])
    d = math.hypot(dx, dz)
    return x - dz / d * lift, z + dx / d * lift


def on_port(y0, v0, s=1):
    """at(u, v, lift) on the port wall as someone in the room sees it: u runs forward from y0, v up from v0. s = -1: the starboard wall."""
    def at(u, v, lift=0.0):
        x, z = port(v0 + v, lift)
        return Vector((s * x, y0 - s * u, z))
    return at


def bead(bm, at, w, seg=1):
    """The bronze line where the blue ends, as on the bridge."""
    loft(bm, [[at(u, a, b) for a, b in ((-.021, -.03), (-.021, .007), (-.019, .0105), (-.015, .012), (.015, .012), (.019, .0105), (.021, .007), (.021, -.03))] for u in np.linspace(0, w, seg + 1)], BRONZE)


# ================================================================ shell: lining, floor, frames and the bays between them
bm = bmesh.new()
lining = [port(v, -.05) for v in np.linspace(0, RISE[-1], 60)]
SEC = [(-x, z) for x, z in lining] + [(x, z) for x, z in lining[-2::-1]]
loft(bm, [[Vector((x, y, z)) for x, z in SEC] for y in (-HALF_L, HALF_L)], DARK, closed=False, cap=False)
PIT = (.62, -1.98, 11.86, .28)                   # service channel under the core: half width, from, to, depth
for x0, x1, y0, y1 in ((-7.95, -PIT[0], -HALF_L, HALF_L), (PIT[0], 7.95, -HALF_L, HALF_L), (-PIT[0], PIT[0], -HALF_L, PIT[1]), (-PIT[0], PIT[0], PIT[2], HALF_L)):
    bm.faces.new([bm.verts.new(p) for p in ((x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0))]).material_index = DECK
finish(bm, "Shell", recalc=False)
bm = bmesh.new()                                 # frames that carry the hull's load round the room: a web between two flanges
half_ = [(.20, -.05), (.20, .022), (.192, .030), (.105, .038), (.086, .050), (.080, .068), (.080, .250), (.086, .268), (.128, .280), (.136, .288), (.136, .330), (.128, .340)]
rib = half_ + [(-y, d) for y, d in reversed(half_)]
rows = [[port(v, d) for _, d in rib] for v in [0, *np.linspace(.15, RISE[-1], 50)]]
rows += [[(-x, z) for x, z in r] for r in rows[-2::-1]]
loft(bm, [[Vector((x, y, max(z, 0))) for (x, z), (y, _) in zip(r, rib)] for r in rows], lambda i, k: PALE if k in (10, 11, 12) else PEARL)
for v in (up_to(2.05), up_to(7.35), in_to(4.2)):       # splices, where one length of frame is bolted to the next
    for s in (1, -1):
        at = on_port(s * .10, v - .20, s)
        sheet(bm, part(at, 0, 0), .20, .40, SHADE, .352, .02, .004, .335, 1, 2)
        for a in (.035, .165):
            for q in (.05, .15, .25, .35):
                bolt(bm, spot(at, a, q, .352), .011)
        for f in (-1, 1):                        # and gussets on the web
            for q in (.03, .37):
                p = spot(at, .10, q, .16)
                block(bm, p @ Matrix.Translation((f * .092, 0, 0)), (.024, .012, .20), SHADE, .002)
for s in (1, -1):                                # foot plates
    x, _ = port(0, .15)
    block(bm, (s * (x - .02), 0, .012), (.52, .44, .024), SHADE, .004)
    for y in (-.17, .17):
        for d in (-.10, .10):
            bolt(bm, Matrix.Translation((s * (x - .12 + d), y, .024)), .014)
frame = finish(bm, "Frames", loc=(0, FRAMES[0], 0))
for k, y in enumerate(FRAMES[1:], 2):
    instance(frame, f"Frame_{k:02d}", (0, y, 0))

CLEAR = BAY - .40                                # width of a bay between the feet of two frames
half_w = CLEAR / 2 - .008


def fastened(bm, at, w, h, mat, nv=3, **kw):
    """A wall panel held at its corners."""
    sheet(bm, at, w, h, mat, nv=nv, **kw)
    for u in (.05, w - .05):
        for v in (.05, h - .05):
            fastener(bm, spot(at, u, v, kw.get("thick", .006)), .0085)


def pressed(bm, at, w, h, mat, nv=3, inset=.11):
    """A wall panel stiffened by a raised field."""
    fastened(bm, at, w, h, mat, nv)
    sheet(bm, part(at, inset, inset), w - 2 * inset, h - 2 * inset, mat, .014, .05, .008, 0, 1, nv, 5)


def bay(name, low, kind):
    """What fills the wall between two frames, below the gallery or above it. Port side; a half turn fits it to starboard."""
    b = bmesh.new()
    at = lambda u0, z0: on_port(CLEAR / 2 - u0, up_to(z0))     # noqa: E731
    span = lambda z0, z1: up_to(z1) - up_to(z0)     # noqa: E731
    cols = [(.004, half_w), (CLEAR / 2 + .004, half_w)]
    if low:
        loft(b, [[at(u, 0)(0, a, d) for a, d in ((.0, -.04), (.0, .024), (.090, .024), (.104, .012), (.104, -.04))] for u in (0, CLEAR)], DARK)
        for k, (u, w) in enumerate(cols):        # blue below
            fastened(b, at(u, .115), w, span(.115, 1.27), BLUE, 5)
        if kind == "A":
            hatch(b, part(at(cols[0][0], .33), .20, 0), .90, span(.33, 1.08), BLUE)
            vent(b, part(at(cols[1][0], .40), .22, 0), .86, .24, 7)
            label(b, spot(at(cols[0][0], 1.16), .36, 0, .006), .24, "tag1")
        else:
            for u, _ in cols:
                pressed(b, part(at(u, .30), .10, 0), half_w - .20, span(.30, 1.10), BLUE, 4, .07)
        bead(b, at(0, 1.30), CLEAR)
        for k, (u, w) in enumerate(cols):
            if kind == "A":
                fastened(b, at(u, 1.33), w, span(1.33, 2.62), PALE, 4)
            else:
                pressed(b, at(u, 1.33), w, span(1.33, 2.62), PALE, 4)
            fastened(b, at(u, 2.64), w, span(2.64, 4.20), PALE, 4)
        if kind == "A":                          # a cabinet of breakers behind a door, and a small panel with its state
            hatch(b, part(at(cols[0][0], 1.50), .16, 0), .66, span(1.50, 2.44), PALE, .030)
            label(b, spot(part(at(cols[0][0], 1.50), .16, 0), .33, .74, .030), .13, "bolt")
            label(b, spot(at(cols[0][0], 1.62), 1.06, 0, .006), .24, "tag0")
            m = spot(at(cols[1][0], 1.86), .40, 0, .006)
            block(b, m @ Matrix.Translation((0, 0, .012)), (.42, .30, .030), DARK, .008, 2)
            framed(b, flat_at(m @ Matrix.Translation((-.17, -.055, .0275))), .34, .162, 14, rim=.006, high=.005, bend=1)
            for j in range(5):
                button(b, m @ Matrix.Translation((-.14 + .05 * j, -.105, .0275)), .0085, (LIT, PALE, PALE, BRONZE, PALE)[j])
            knob(b, m @ Matrix.Translation((.135, -.105, .0275)), .015)
            sweep(b, fillet([m @ Vector((x, y, z)) for x, y, z in ((.10, .13, .018), (.10, .26, .018), (.62, .26, .018), (.62, .45, .018), (.62, .45, -.02))], .05), .010, SHADE, 12)
            for x, y, d in ((.24, .26, X), (.50, .26, X)):
                block(b, m @ Matrix.Translation((x, y, .008)), (.022, .044, .018), SHADE, .003)
    else:
        loft(b, [[at(u, DECK_Z + .01)(0, a, d) for a, d in ((.0, -.04), (.0, .024), (.080, .024), (.094, .012), (.094, -.04))] for u in (0, CLEAR)], DARK)
        for u, w in cols:
            fastened(b, at(u, 4.715), w, span(4.715, 5.67), BLUE)
            fastened(b, at(u, 5.73), w, span(5.73, 7.18), PALE, 4)
            fastened(b, at(u, 7.20), w, span(7.20, 8.68), PALE, 5)
            sheet(b, part(at(u, 7.20), .12, .12), w - .24, span(7.20, 8.68) - .24, SHADE, .012, .05, .005, 0, 1, 5)
            sheet(b, part(at(u, 7.20), .135, .135), w - .27, span(7.20, 8.68) - .27, CEIL, .015, .04, .001, 0, 1, 5)     # takes the edge off the core's hum
        bead(b, at(0, 5.70), CLEAR)
        if kind == "A":
            vent(b, part(at(cols[0][0], 4.90), .22, .05), .86, .24, 7)
            pressed(b, part(at(cols[1][0], 4.80), .08, 0), half_w - .16, span(4.80, 5.58), BLUE, 3, .07)
            hatch(b, part(at(cols[1][0], 5.90), .25, 0), .80, 1.05, PALE, .012)
            label(b, spot(at(cols[1][0], 7.06), .37, 0, .006), .24, "tag4")
        else:
            hatch(b, part(at(cols[1][0], 4.84), .28, 0), .74, .66, BLUE)
            pressed(b, part(at(cols[0][0], 4.80), .08, 0), half_w - .16, span(4.80, 5.58), BLUE, 3, .07)
            m = spot(at(cols[0][0], 6.42), half_w / 2, 0, .006)      # local readings for whoever walks the gallery
            block(b, m @ Matrix.Translation((0, 0, .015)), (.98, .52, .034), DARK, .010, 2)
            framed(b, flat_at(m @ Matrix.Translation((-.46, -.219, .0325))), .92, .438, 7, r=.016, rim=.010, high=.007, bend=1)
    return finish(b, name, loc=(0, 0, 0))


def cove(name):
    """The light that washes the ceiling, and the ceiling itself up to the middle."""
    b = bmesh.new()
    z0, z1 = up_to(8.70), in_to(7.45)
    at = on_port(BAY / 2 - .06, z0)
    w, L_ = BAY - .12, z1 - z0
    span = np.array([.050, .120, *np.linspace(.20, L_ - .050, 13)])      # a narrow line of light that washes the bay above it. Bay and back plate bend with the ceiling, so that one never cuts through the other
    sect = [(0, -.046), (0, .055), (.006, .062), (.030, .062), (.038, .054)] + [(a, -.020) for a in span] + [(L_ - .038, .054), (L_ - .030, .062), (L_ - .006, .062), (L_, .055), (L_, -.046)] + [(a, -.046) for a in span[::-1]]
    loft(b, [[at(u, a, d) for a, d in sect] for u in (0, w)], lambda i, k: SIGNAL if k == 5 else CEIL if 5 < k < 19 else SHADE)
    for u in np.linspace(.30, w - .30, 9):       # louvers, so that nobody looks into the light
        loft(b, [[at(u + e, v, d) for v, d in ((.048, -.008), (.041, .046), (L_ - .041, .046), (L_ - .048, -.008))] for e in (-.004, .004)], SHADE)
    edges = [z1 + .012, *(z1 + (RISE[-1] - .42 - z1) * k / 4 for k in (1, 2, 3)), RISE[-1] - .42]
    for k, (a, c) in enumerate(zip(edges, edges[1:])):
        at = on_port(CLEAR / 2 - .004, a)
        h = c - a - .012
        if k in (0, 2):
            for u in (0, CLEAR / 2):
                fastened(b, part(at, u, 0), half_w, h, PALE, 5)
                lamp(b, spot(part(at, u, 0), half_w / 2, h / 2, .006), .10)
        else:
            sheet(b, at, CLEAR - .008, h, SHADE, .006, .03, .004, -.04, 1, 5)
            sheet(b, part(at, .03, .03), CLEAR - .068, h - .06, CEIL, .010, .02, .001, 0, 1, 5)
    return finish(b, name)


LOW, HIGH, TOP_ = {k: bay(f"WallBay_Low_{k}", True, k) for k in "AB"}, {k: bay(f"WallBay_High_{k}", False, k) for k in "AB"}, cove("CeilingBay")
used = set()
for i in range(8):
    y = (FRAMES[i] + FRAMES[i + 1]) / 2
    for s in (1, -1):
        for src, kind in ((LOW["AB"[(i + (s < 0)) % 2]], "Low"), (HIGH["AB"[(i + (s > 0)) % 2]], "High"), (TOP_, "Ceiling")):
            if src.name in used:
                instance(src, f"WallBay_{kind}_{i + 1}{'P' if s > 0 else 'S'}", (0, y, 0), (0, 0, 0) if s > 0 else half_turn)
            else:
                used.add(src.name)
                src.location, src.rotation_euler = (0, y, 0), (0, 0, 0) if s > 0 else half_turn
bm = bmesh.new()                                 # numbers on the frames, and the spine of the ceiling with a hoist that lifts cells and strakes
for k, y in enumerate(FRAMES[1:-1]):
    for s in (1, -1):
        label(bm, spot(on_port(y, up_to(1.72), s), 0, 0, .3405), .22, f"frame{k % 8}")
        label(bm, spot(on_port(y, up_to(6.35), s), 0, 0, .3405), .22, f"frame{k % 8}")
finish(bm, "FrameLabels")
bm = bmesh.new()
sheet(bm, lambda u, v, l: Vector((.40 - v, u - HALF_L + .02, TALL - .03 - l)), 2 * HALF_L - .04, .80, DARK, .006, .02, .004, -.02)
for y0, y1 in zip([-HALF_L] + FRAMES, FRAMES + [HALF_L]):
    if y1 - y0 < 1:
        continue
    for x in (-.24, .24):
        sweep(bm, [Vector((x, y0 + .16, TALL - .09)), Vector((x, y1 - .16, TALL - .09))], .030, SHADE, 14)
    for y in np.linspace(y0 + .5, y1 - .5, 3):
        block(bm, (0, y, TALL - .055), (.62, .05, .035), SHADE, .004)
mark(bm)
I_ = [(-.09, 0), (-.09, .014), (-.010, .024), (-.007, .032), (-.007, .148), (-.010, .156), (-.09, .166), (-.09, .18)]
I_ = I_ + [(-x, z) for x, z in reversed(I_)]
RAIL_Z = 12.07
loft(bm, [[Vector((x, y, RAIL_Z + z)) for x, z in I_] for y in (-9.0, 12.0)], SHADE)
soften(bm, .002, 1)
for y in FRAMES[1:]:
    if y < 12:
        block(bm, (0, y, RAIL_Z + .185), (.26, .22, .012), SHADE, .003)
        for x in (-.105, .105):
            for q in (-.07, .07):
                bolt(bm, Matrix.Translation((x, y + q, RAIL_Z + .179)) @ Matrix.Rotation(math.pi, 4, "X"), .012, False)
for y in (-9.0, 12.0):
    block(bm, (0, y, RAIL_Z + .06), (.20, .04, .16), BRONZE, .006)
H = Vector((0, 2.4, RAIL_Z))                     # hoist: trolley, motor, drum and hook block, parked between the coils
for y in (-.17, .17):
    for x in (-.055, .055):
        s = math.copysign(1, x)
        tube(bm, H + Vector((x - s * .012, y, .052)), H + Vector((x + s * .028, y, .052)), .034, .034, SHADE, 24)
for x in (-.10, .10):
    block(bm, H + Vector((x, 0, -.005)), (.014, .52, .20), PALE, .004)
block(bm, H + Vector((0, 0, -.16)), (.34, .56, .13), PALE, .02, 2)
block(bm, H + Vector((0, 0, -.16)), (.345, .10, .135), BLUE, .02, 2)
tube(bm, H + Vector((0, -.44, -.16)), H + Vector((0, -.27, -.16)), .085, .10, DARK, 32)
for k in range(9):
    collar(bm, H + Vector((0, -.42 + .016 * k, -.16)), Y, .092 + .001 * k, DARK, .006, .012, 32)
for x in (-.028, .028):
    sweep(bm, [H + Vector((x, .10, -.22)), H + Vector((x, .10, -.56))], .0055, SHADE, 8)
block(bm, H + Vector((0, .10, -.62)), (.11, .10, .14), BRONZE, .018, 2)
hook = [H + Vector((x, .10, -.69 + z)) for x, z in smooth([(0, .02), (0, -.03), (.006, -.06), (.040, -.085), (.052, -.125), (.030, -.160), (-.008, -.165), (-.036, -.145), (-.044, -.118)], 5)]
sweep(bm, hook, lambda t: .013 + .007 * math.sin(math.pi * min(t * 1.3, 1)) - .006 * t, SHADE, 14)
finish(bm, "CeilingSpine")

# the front and aft walls: one surface with real joints, cut for the doors
DOORS = [(0, 0, 2.2, 2.3), (0, DECK_Z, 1.7, 2.2)]


def doorway(x, z, w, h, r=.17):
    way = [(x + w / 2, q) for q in np.linspace(z - .06, z + h - r, 16)] + [(x + w / 2 - r + r * math.cos(a), z + h - r + r * math.sin(a)) for a in np.linspace(0, math.pi / 2, 12)[1:]]
    return way + [(x + q, z + h) for q in np.linspace(w / 2 - r, r - w / 2, 9)[1:-1]] + [(2 * x - p, q) for p, q in reversed(way)] + [(x + q, z - .06) for q in np.linspace(-w / 2, w / 2, 9)[1:-1]]


def bulkhead(y, sign, doors, joints, name):
    """End wall. joints: lines of (x, z) points."""
    w = Skin(lambda u, v: Vector((v * sign, y, u)), list(np.linspace(-.10, TALL, 14)), list(np.linspace(-WIDE - .05, WIDE + .05, 20)), 1.0, PALE, closed=False, thick=.3, sign=1)
    w.area("Room", [(z, x * sign) for x, z in [(-7.95, -.10)] + SEC + [(7.95, -.10)]], PALE)
    for z0, z1 in ((0, 1.30), (DECK_Z, 5.70)) if doors else ((0, 1.30),):
        zs = np.linspace(z0, z1, 12)
        w.area("Dado", [(z, x * sign) for x, z in [(-wall_x(z) - .04, z) for z in zs] + [(wall_x(z) + .04, z) for z in zs[::-1]]], BLUE)
    for i, d in enumerate(doors, 1):
        w.area(f"Door{i}", [(z, x * sign) for x, z in doorway(*d)], None)
    for path in joints:
        path = [(p[0] + (q[0] - p[0]) * k / 8, p[1] + (q[1] - p[1]) * k / 8) for p, q in zip(path, path[1:]) for k in range(8)] + [path[-1]] if len(path) < 6 else path
        w.seam([(z, x * sign) for x, z in path], .014, -.014)
    w.solve()
    b = bmesh.new()
    w.emit(b, pick=["Room", "Dado"])
    for i in range(1, len(doors) + 1):
        w.jamb(b, f"Door{i}", BRONZE, 0, .34)
        w.trim(b, f"Door{i}", BRONZE, .05, .035, 12)
    return b


front = lambda x, z: frame_at(Vector((x, -HALF_L, z)), -X, Z)     # frames on the two end walls, Z into the room     # noqa: E731
aft = lambda x, z: frame_at(Vector((x, HALF_L, z)), X, Z)     # noqa: E731
FX = (1.55, 4.70, 6.60)
lines = [[(s * x, z0), (s * x, z1)] for s in (1, -1) for x in FX for z0, z1 in ((0, 4.3), (DECK_Z + .02, 11.6 if x < 6 else 9.7))]
lines += [[(-9.3, z), (9.3, z)] for z in (3.05, 7.45, 9.35)] + [[(s * 9.2, z), (s * 1.2, z)] for s in (1, -1) for z in (2.15,)]
bm = bulkhead(-HALF_L, -1, DOORS, lines, "Front")
base = set(bm.faces)
for z0, w in ((0, 2.2), (DECK_Z, 1.7)):          # blue line, skirting, and what hangs on the wall
    for s in (1, -1):
        a, c = (w / 2 + .055, wall_x(z0 + 1.2) - .2)
        at = flat_at(front(s * a if s < 0 else c, z0 + (1.30 if z0 == 0 else 1.10)))
        bead(bm, at, c - a)
        loft(bm, [[front(x, z0) @ Vector((0, v, d)) for v, d in ((0, -.02), (0, .024), (.090, .024), (.104, .012), (.104, -.02))] for x in (s * a, s * (wall_x(z0) - .1))], DARK)
for x in FX:
    for s in (1, -1):
        for d in (-.06, .06):
            for z in (.20, 1.18, 1.44, 2.02, 2.28, 2.94, 3.20, 4.15, 4.80, 5.58, 5.84, 7.32, 7.58, 9.22, 9.48):
                if abs(s * x + d) < wall_x(z) - .3:
                    fastener(bm, front(s * x + d, z) @ Matrix.Translation((0, 0, .0004)), .0085)
HIGH_PANELS = [(0, 8.40, 2.7, 1.55), (0, 10.45, 2.7, 1.75)]      # sound-absorbing panels, high up where nothing else hangs
HIGH_PANELS += [(s * x, z, w, h) for s in (1, -1) for x, z, w, h in ((2.37, 8.40, 1.28, 1.55), (3.88, 8.40, 1.28, 1.55), (2.37, 10.35, 1.28, 1.40), (5.65, 6.60, 1.50, 1.36), (5.65, 8.40, 1.50, 1.55), (7.30, 6.60, 1.0, 1.36))]
for x, z, w, h in HIGH_PANELS:
    at = flat_at(front(x + w / 2, z - h / 2))
    sheet(bm, at, w, h, SHADE, .016, .06, .004, -.004)
    sheet(bm, part(at, .03, .03), w - .06, h - .06, CEIL, .022, .045, .003, .01)
    for u in (.09, w - .09):
        for v in (.09, h - .09):
            fastener(bm, spot(at, u, v, .0222), .011)
orient(bm, base)
finish(bm, "Bulkhead_Front", recalc=False)
polar = lambda a, r: (r * math.cos(math.radians(a)), AXIS + r * math.sin(math.radians(a)))     # noqa: E731


def reach(a):
    """How far the aft wall runs from the axis of the core in direction a."""
    r = 4.0
    while r < 14 and polar(a, r)[1] > 0 and abs(polar(a, r)[0]) < wall_x(max(0, min(polar(a, r)[1], TALL - .01))):
        r += .02
    return r


SPOKES = [a for a in range(-75, 256, 30)]
lines = [[polar(a, 5.0), polar(a, reach(a) + .1)] for a in range(0, 360, 30)]
lines += [[polar(a, 6.55) for a in np.linspace(-14, 194, 70)]]
lines += [[(s * 9.3, 3.05), (s * 6.0, 3.05)] for s in (1, -1)]
bm = bulkhead(HALF_L, 1, [], lines, "Aft")
base = set(bm.faces)
bead(bm, flat_at(aft(-8.4, 1.30)), 16.8)
loft(bm, [[aft(x, 0) @ Vector((0, v, d)) for v, d in ((0, -.02), (0, .024), (.090, .024), (.104, .012), (.104, -.02))] for x in (-7.8, 7.8)], DARK)
mark(bm)
for a in SPOKES:                                 # the wall carries the core: ribs run from the collar out to the last frame
    (x0, z0), r1 = polar(a, 0), reach(a) - .05
    d = Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))
    t = Vector((-d.z, 0, d.x))
    rows = []
    for r in np.linspace(4.92, r1, 6):
        deep = .34 - .16 * (r - 4.92) / (r1 - 4.92)
        c = Vector((0, HALF_L, AXIS)) + d * r
        rows.append([c + t * w - Y * q for w, q in ((-.17, -.02), (-.17, .022), (-.05, .034), (-.04, .046), (-.04, deep - .05), (-.09, deep - .035), (-.09, deep), (.09, deep), (.09, deep - .035), (.04, deep - .05), (.04, .046), (.05, .034), (.17, .022), (.17, -.02))])
    loft(bm, rows, PEARL)
    soften(bm, .004, 1)
    for r in np.arange(5.25, r1 - .2, .55):
        for w in (-.125, .125):
            bolt(bm, frame_at(Vector((0, HALF_L - .024, AXIS)) + d * r + t * w, X, Z), .015, False)
for a in range(0, 360, 30):
    for r in (5.9, 6.4, 6.7, 7.6):
        if r < reach(a) - .5:
            for w in (-.065, .065):
                x, z = polar(a + math.degrees(w / r), r)
                fastener(bm, aft(x, z) @ Matrix.Translation((0, 0, .0004)), .0085)
for a in (22.5, 37.5, 52.5, 82.5, 97.5, 127.5, 142.5, 157.5):      # sound-absorbing panels between the ribs, and covers nearer the core
    m = lambda r, a=a: aft(*polar(a, r)) @ Matrix.Rotation(math.radians(a - 90), 4, "Z")     # noqa: E731
    long = min(1.86, (reach(a - 5) if a < 90 else reach(a + 5)) - 6.75 - .32)
    if long > .55:
        at = flat_at(m(6.75) @ Matrix.Translation((-.64, 0, 0)))
        sheet(bm, at, 1.28, long, SHADE, .016, .06, .004, -.004)
        sheet(bm, part(at, .03, .03), 1.22, long - .06, CEIL, .022, .045, .003, .01)
        for u in (.09, 1.19):
            for v in (.09, long - .09):
                fastener(bm, spot(at, u, v, .0222), .011)
    if a in (22.5, 157.5, 82.5, 97.5):
        hatch(bm, flat_at(m(5.30) @ Matrix.Translation((-.42, 0, 0))), .84, .96, PALE, .012)
for a in (0, 180):
    x, z = polar(a, 7.55)
    vent(bm, flat_at(aft(x - .45, z - .75)), .90, .30, 8)
for s in (1, -1):
    hatch(bm, flat_at(aft(s * 7.35 - .45, 1.62)), .90, 1.20, PALE, .012)
orient(bm, base)
finish(bm, "Bulkhead_Aft", recalc=False)

# ================================================================ doors and corridors, as on the bridge
for n, (x, z, w, h) in enumerate(DOORS, 1):
    for s in (1, -1):
        y = -HALF_L - .10
        p = pivot(f"Door_{n:02d}_{'P' if s > 0 else 'S'}", (0, y, z))
        b = bmesh.new()
        wide = w / 2 + .008
        box(b, (s * (wide / 2 + .005), -.05, h / 2), (wide - .010, .09, h + .04), PALE)
        soften(b, .006, 3)
        box(b, (s * .005, -.05, h / 2), (.010, .070, h + .03), DARK)      # rubber where the leaves meet
        c = w / 4 + .02
        face_ = frame_at(Vector((s * c, -.005, 0)), -X, Z)
        framed(b, flat_at(face_ @ Matrix.Translation((-.17, 1.10, 0))), .34, .62, r=.05, rim=.022, high=.014, fill=GLASS, bend=1)
        for q in (.36, .40, .44):
            block(b, face_ @ Matrix.Translation((0, q + .02, .002)), (w / 2 - .20, .020, .010), BLUE, .002)
        for q in (.20, .72, 2.00):
            block(b, face_ @ Matrix.Translation((0, q, .001)), (w / 2 - .16, .012, .006), SHADE, .002)
        in_ = s * (c - .085)
        grip = [face_ @ Vector((in_, q, d)) for q, d in ((.80, 0), (.805, .030), (.83, .042), (1.13, .042), (1.155, .030), (1.16, 0))]
        sweep(b, smooth(grip, 5), .011, BRONZE, 16)
        for q in (.80, 1.16):
            revolve(b, [(.022, -.002), (.022, .004), (.018, .007), (0, .007)], BRONZE, face_ @ Matrix.Translation((in_, q, 0)), 28, closed=False)
        finish(b, p.name + "_Leaf", p)
        solid(f"Collision_{p.name}", (s * w / 4, -.05, h / 2), (w / 2, .12, h), p)
        clip(f"Door_{n:02d}_Open", p, "location", [(1, (0, y, z)), (24, (s * (w / 2 - .02), y, z))])
bm = bmesh.new()
for x, z, w, h in DOORS:
    y0, y1, k = -HALF_L - .24, -HALF_L - 3.0, w / 2 + .36
    prof = [tuple(q) for q in smooth([(-k + .06, 0), (-k, .5), (-k, 1.2), (-k + .02, 1.75), (-k + .20, 2.25), (-k + .58, 2.52), (-.30, 2.58), (.30, 2.58), (k - .58, 2.52), (k - .20, 2.25), (k - .02, 1.75), (k, 1.2), (k, .5), (k - .06, 0)], 5)]
    lay = lambda i, j: DECK if j == len(prof) - 1 else LIT if abs(prof[j][0] + prof[j + 1][0]) < .60 and prof[j][1] > 2 and i % 2 else BLUE if prof[j][1] + prof[j + 1][1] < 1.02 else PALE     # noqa: E731
    rows = [[Vector((px, y, z + pz)) for px, pz in prof] for y in np.linspace(y0, y1, 8)]
    old = set(bm.faces)
    loft(bm, rows, lay, cap=False)
    bm.faces.new([bm.verts.new(p) for p in rows[-1]]).material_index = PALE
    bm.normal_update()
    base = [f for f in bm.faces if f not in old]
    if base[0].normal.dot(Vector((0, base[0].calc_center_median().y, z + 1.2)) - base[0].calc_center_median()) < 0:
        bmesh.ops.reverse_faces(bm, faces=base)
    for s in (1, -1):
        block(bm, (s * (k - .09), (y0 + y1) / 2, z + .045), (.06, y0 - y1 - .04, .09), DARK, .004)
        sweep(bm, fillet([(s * (k + .01), y0 - .30, z + .95), (s * (k - .085), y0 - .30, z + .95), (s * (k - .085), y1 + .30, z + .95), (s * (k + .01), y1 + .30, z + .95)], .06), .019, EDGE, 20)
        block(bm, (s * w * .245, y1 + .05, z + 1.10), (w * .48, .06, 2.20), PALE, .006, 2)
        block(bm, (s * (w / 2 + .03), y1 + .055, z + 1.14), (.07, .09, 2.28), BRONZE, .012, 2)
        framed(bm, flat_at(frame_at(Vector((s * w * .245 + .17, y1 + .081, z + 1.10)), -X, Z)), .34, .62, r=.05, rim=.022, high=.014, fill=GLASS, bend=1)
    block(bm, (0, y1 + .055, z + 2.25), (w + .13, .088, .07), BRONZE, .012, 2)
    for s in (1, -1):                            # collar between the wall and the corridor
        block(bm, (s * (w / 2 + .30), y0 - .005, z + 1.3), (.58, .03, 2.7), SHADE, 0)
    block(bm, (0, y0 - .005, z + h + .22), (w, .03, .40), SHADE, 0)
    block(bm, (0, -HALF_L - .12, z - .006), (w - .02, .27, .022), BRONZE, .003)      # threshold
finish(bm, "Corridors", recalc=False)

# ================================================================ the core
R0, R1 = RINGS
CELLS = [(R0 - 3.35, R0 - .45), (R0 + .45, R1 - .45), (R1 + .45, HALF_L - .55)]
SEG = 120                                        # sides of the large rounds: seen from a step away
NOSE_SHAPE = smooth([(.40, -4.955), (.70, -4.655), (1.35, -4.255), (2.2, -3.955), (2.97, -3.785)], 5)
nose_z = lambda r: float(np.interp(r, [p[0] for p in NOSE_SHAPE], [p[1] for p in NOSE_SHAPE]))     # noqa: E731


def petals(bm, m, n, r0, r1, height, mat, gap=.014, thick=.030, rows=8, cols=8, bevel=.006, only=None):
    """n plates that together make a ring, with an even slit between them. height(r): where the surface lies along Z of m."""
    for k in only or range(n):
        a0, a1 = math.tau * k / n, math.tau * (k + 1) / n
        rs = [r0, r0 + bevel, *np.linspace(r0, r1, rows)[1:-1], r1 - bevel, r1]
        lines_ = []
        for i, r in enumerate(rs):
            low = -bevel if i in (0, len(rs) - 1) else 0
            q = gap / 2 / r
            up = -1 if height(r + .01) >= height(r) else 1
            az = [a0 + q, a0 + q + bevel / r, *np.linspace(a0 + q, a1 - q, cols)[1:-1], a1 - q - bevel / r, a1 - q]
            line = [(a, height(r) + thick + low + (-bevel if j in (0, len(az) - 1) else 0)) for j, a in enumerate(az)]
            lines_.append([m @ Vector((r * math.cos(a), r * math.sin(a), z)) for a, z in [(az[0], height(r) - .01)] + line + [(az[-1], height(r) - .01)]])
        loft(bm, lines_, mat, uv=False)


out = AXM @ Matrix.Translation((0, 0, R0)) @ Matrix.Rotation(math.pi, 4, "X")      # Z forward, out of the nose
fwd = lambda r: -nose_z(r)     # noqa: E731
QUARTER = (0, math.pi / 2)


def seamless(ob, m, turn=0.0):
    """A quarter of a round: at its two cuts the normals point straight out from the axis (Z of m), so that no line shows where quarters meet."""
    me, back = ob.data, m.inverted()
    loops = [Vector(n.vector) for n in me.corner_normals]
    for p in me.polygons:
        for k in p.loop_indices:
            q = back @ me.vertices[me.loops[k].vertex_index].co
            for a in (turn, turn + math.pi / 2):
                side = Vector((-math.sin(a), math.cos(a), 0))
                if abs(q.dot(side)) < 1e-5 and q.xy.length > 1e-4:
                    side = (m.to_3x3() @ side).normalized()
                    if abs(p.normal.dot(side)) < .9:
                        loops[k] = (loops[k] - side * loops[k].dot(side)).normalized()
    me.normals_split_custom_set(loops)
    return ob


bm = bmesh.new()
tip = [(0, 5.350), (.012, 5.348), (.030, 5.335), (.10, 5.255), (.19, 5.150), (.215, 5.122), (.216, 5.110), (.228, 5.106), (.236, 5.112), (.30, 5.040), (.312, 5.024), (.313, 5.012), (.325, 5.008), (.333, 5.014), (.372, 4.980), (.385, 4.965), (.388, 4.950), (.388, 4.88)]
revolve(bm, tip, BRONZE, out, 20, closed=False, arc=QUARTER)
revolve(bm, [(.34, 4.86), (.38, 4.86), (.60, 4.68)] + [(r, fwd(r) - .042) for r in np.linspace(.70, 2.94, 9)] + [(2.98, 3.70), (2.98, 3.60)], DARK, out, 18, closed=False, arc=QUARTER)
petals(bm, out, 12, .384, 1.70, fwd, PEARL, thick=0, rows=14, cols=7, only=range(3))
petals(bm, out, 24, 1.80, 2.955, fwd, PEARL, thick=0, rows=6, cols=6, only=range(6))
revolve(bm, [(1.705, fwd(1.705) - .05), (1.708, fwd(1.705) + .004), (1.716, fwd(1.716) + .013), (1.784, fwd(1.784) + .013), (1.792, fwd(1.792) + .004), (1.795, fwd(1.795) - .05)], BRONZE, out, 28, closed=False, arc=QUARTER)
for k in range(6):                               # what holds the petals
    t = out @ Matrix.Rotation(math.tau * (k + .5) / 24, 4, "Z")
    for r, on in ((1.90, 1), (2.86, 1), (1.62, k % 2), (.95, k % 2)):
        if on:
            slope = math.atan2(fwd(r + .02) - fwd(r - .02), .04)
            for q in (-.055, .055) if r > 1.8 else (-.045 * (r / .95), .045 * (r / .95)):
                fastener(bm, t @ Matrix.Translation((r, q, fwd(r) + .0002)) @ Matrix.Rotation(-slope, 4, "Y"), .0095)
revolve(bm, [(2.97, 3.62), (2.97, 3.80), (2.985, 3.815), (3.05, 3.815), (3.065, 3.800), (3.075, 3.792), (3.22, 3.768), (3.33, 3.700), (3.375, 3.625), (3.378, 3.560), (3.366, 3.552), (3.366, 3.500), (3.378, 3.492), (3.378, 3.420), (3.366, 3.412), (3.366, 3.360), (3.378, 3.352), (3.378, 3.315), (3.36, 3.30), (2.60, 3.30), (2.60, 3.62)],
        [BRONZE] * 18 + [SHADE, SHADE, SHADE], out, 32, arc=QUARTER)
for k in range(12):
    t = out @ Matrix.Rotation(math.tau * k / 48, 4, "Z") @ Matrix.Translation((3.145, 0, 3.779)) @ Matrix.Rotation(math.radians(9), 4, "Y")
    bolt(bm, t, .017)
revolve(bm, [(0, 3.34), (2.62, 3.34)], DARK, out, 12, closed=False, arc=QUARTER)
for a, b in CELLS:                               # field rods round the light
    for k in range(-5, 1):                       # the same quarter: `out` turns the other way round than AXM
        c, s = math.cos(math.tau * k / 24), math.sin(math.tau * k / 24)
        tube(bm, AXM @ Vector((2.281 * c, 2.281 * s, a)), AXM @ Vector((2.281 * c, 2.281 * s, b)), .013, .013, BRONZE, 8, cap=False)
z = HALF_L                                       # collar in the aft wall
revolve(bm, [(2.80, z - .56), (3.02, z - .62), (3.10, z - .64), (3.42, z - .64), (3.45, z - .62), (3.46, z - .60), (3.50, z - .60), (3.51, z - .62), (3.54, z - .64), (4.45, z - .60), (4.52, z - .57), (4.53, z - .555), (4.57, z - .555), (4.58, z - .56), (4.75, z - .50), (4.92, z - .38), (4.99, z - .24), (5.0, z - .02), (5.0, z + .03), (2.80, z + .03)],
        [SHADE, BRONZE, BRONZE, BRONZE, DARK, DARK, DARK, PEARL, PEARL, PEARL, DARK, DARK, DARK, BRONZE, BRONZE, BRONZE, BRONZE, DARK, DARK, DARK], AXM, 32, arc=(-math.pi / 2, 0))
for k in range(-6, 0):
    t = AXM @ Matrix.Rotation(math.tau * (k + .5) / 24, 4, "Z")
    for r, zz in ((3.63, .638), (4.36, .606)):
        bolt(bm, t @ Matrix.Translation((r, 0, z - zz)) @ Matrix.Rotation(math.pi, 4, "X"), .024)
bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -AXIS))
body = seamless(finish(bm, "Core_Body", loc=(0, 0, AXIS)), LOCAL)
quarters = lambda k: (LOCAL @ Matrix.Rotation(math.pi / 2 * k, 4, "Z") @ LOCAL.inverted()).to_euler()     # noqa: E731
for k in range(1, 4):
    instance(body, f"Core_Body_Quarter_{k + 1}", (0, 0, AXIS), quarters(k))
bm = bmesh.new()                                 # each cell sits between two bronze rings, and hoops hold its glass
revolve(bm, [(2.60, -.02), (2.60, .05), (2.625, .085), (2.70, .095), (2.785, .09), (2.80, .025), (3.30, .018), (3.44, .012), (3.44, -.02)], [BRONZE] * 5 + [SHADE] * 4, LOCAL, 120)
for k in range(36):
    bolt(bm, LOCAL @ Matrix.Rotation(math.tau * k / 36, 4, "Z") @ Matrix.Translation((2.97, 0, .022)), .014, False)
end = finish(bm, "Core_CellEnd_1", loc=(0, CELLS[0][0], AXIS))
bm = bmesh.new()
revolve(bm, [(2.690, -.024), (2.754, -.024), (2.758, -.018), (2.758, .018), (2.754, .024), (2.690, .024)], BRONZE, LOCAL, 120)
revolve(bm, [(2.262, -.010), (2.300, -.010), (2.300, .010), (2.262, .010)], SHADE, LOCAL, 72)      # comb that keeps the field rods apart
for k in range(24):
    c, s = math.cos(math.tau * k / 24), math.sin(math.tau * k / 24)
    tube(bm, LOCAL @ Vector((2.281 * c, 2.281 * s, -.045)), LOCAL @ Vector((2.281 * c, 2.281 * s, .045)), .024, .024, PALE, 8)
hoop, ends, hoops = None, 1, 0
for a, b in CELLS:
    for z, turn in ((a, (0, 0, 0)), (b, half_turn)):
        if z != CELLS[0][0]:
            ends += 1
            instance(end, f"Core_CellEnd_{ends}", (0, z, AXIS), turn)
    for z in np.linspace(a, b, max(3, round((b - a) / .98)) + 1)[1:-1]:
        hoops += 1
        if hoop is None:
            hoop = finish(bm, "Core_Hoop_01", loc=(0, z, AXIS))
        else:
            instance(hoop, f"Core_Hoop_{hoops:02d}", (0, z, AXIS))

bm = bmesh.new()                                 # the light: a stream in each cell, and the glow that shows between the petals of the nose
lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
MATS[CORE]["tile_m"] = 1.0
for a, b in CELLS:
    zs = [a - .02 + d for d in (0, .03, .08, .15, .24, .36, .50, .72)]
    zs += [a + b - z for z in zs[::-1]]
    rows = []
    for z in zs:
        r = 2.02 - .75 * (1 - min(1, min(z - a + .02, b + .02 - z) / .72)) ** 2.2
        rows.append([bm.verts.new(LOCAL @ Vector((r * math.cos(math.tau * k / 48), r * math.sin(math.tau * k / 48), z))) for k in range(48)])
    for i in range(len(zs) - 1):
        for k in range(48):
            f = bm.faces.new((rows[i][k], rows[i][(k + 1) % 48], rows[i + 1][(k + 1) % 48], rows[i + 1][k]))
            f.material_index, f[drawn] = CORE, 1
            for l, (g, h) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                l[lay].uv = zs[g] / 3.1, h / 48 * 4
glow_z = [(r, fwd(r) - .030) for r in np.linspace(.386, 2.95, 18)]
revolve(bm, glow_z, FIELD, Matrix.Translation((0, 0, -AXIS)) @ out, 48, closed=False)
glow = finish(bm, "Core_Glow", loc=(0, 0, AXIS))
bm = bmesh.new()
for a, b in CELLS:
    revolve(bm, [(2.715, a + .05), (2.715, b - .05)], TUBE, LOCAL, SEG, closed=False)
finish(bm, "Core_Glass", loc=(0, 0, AXIS))

bm = bmesh.new()                                 # a quarter of a coil: windings of copper in a housing of pearl and bronze. Its joints lie under the yokes
flank = [(3.30, .44), (3.305, .465), (3.33, .485), (3.44, .495), (3.50, .500), (3.515, .515), (3.53, .530), (3.68, .537), (3.695, .530), (3.70, .515), (3.705, .500), (4.35, .565), (4.355, .600), (4.365, .618), (4.39, .625), (4.56, .612), (4.76, .565), (4.90, .488), (4.945, .440), (4.95, .425), (4.95, .415), (4.985, .415)]
fmat = [SHADE, SHADE, SHADE, DARK, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, DARK, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, DARK]
turns, wire = 10, .83 / 10
wound = []
for k in range(turns):
    z = .415 - wire * k
    wound += [(4.988, z - .003), (5.036, z - .012), (5.046, z - wire / 2), (5.036, z - wire + .012), (4.988, z - wire + .003)]
prof = flank + wound + [(r, -z) for r, z in reversed(flank)]
revolve(bm, prof, fmat + [DARK] + ([COPPER] * 4 + [DARK]) * turns + fmat[::-1] + [SHADE], LOCAL @ Matrix.Rotation(math.radians(15), 4, "Z"), 30, arc=(0, math.pi / 2))
for s in (1, -1):                                # cover plates on either flank
    m = LOCAL @ (Matrix() if s > 0 else Matrix.Rotation(math.pi, 4, "X"))
    turn = lambda a, m=m, s=s: m @ Matrix.Rotation(math.radians(a * s), 4, "Z")     # noqa: E731
    petals(bm, m, 12, 3.712, 4.345, lambda r: .500 + (r - 3.705) * .101 + .012, PEARL, .014, .022, 3, 6, only=(1, 2, 3) if s > 0 else (8, 9, 10))
    for a in (30, 60, 90):
        for q in (-1, 1):
            for r in (3.79, 4.27):
                fastener(bm, turn(a) @ Matrix.Rotation(q * .060 / r, 4, "Z") @ Matrix.Translation((r, 0, .534 + (r - 3.705) * .101)) @ Matrix.Rotation(-.10, 4, "Y"), .010)
    for k in range(9):
        bolt(bm, turn(20 + 10 * k) @ Matrix.Translation((3.605, 0, .533)), .015, False)
yoke = [(-.665, 4.42), (-.665, 4.86), (-.640, 4.915), (-.545, 5.100), (-.500, 5.135), (.500, 5.135), (.545, 5.100), (.640, 4.915), (.665, 4.86), (.665, 4.42), (.55, 4.40), (-.55, 4.40)]
for a in (15, 45, 75):                           # yokes that hold the turns together against their own field
    loft(bm, [[on_core(a, r, y) @ Vector((x, 0, 0)) for y, r in yoke] for x in (-.15, .15)], SHADE)
    soften(bm, .010, 2)
    top = on_core(a, 5.135)
    block(bm, top @ Matrix.Translation((0, 0, .008)), (.20, .46, .026), DARK, .008, 1)      # pad for the cradle and the emergency jaws
    for x in (-.115, .115):
        for y in (-.42, .42):
            bolt(bm, top @ Matrix.Translation((x, y, 0)), .017)
    for s in (1, -1):
        for r in (4.52, 4.78):
            for x in (-.09, .09):
                bolt(bm, on_core(a, r, s * .665) @ Matrix.Rotation(-s * math.pi / 2, 4, "X") @ Matrix.Translation((x, 0, 0)), .015)
coil = seamless(finish(bm, "Core_Coil_1", loc=(0, R0, AXIS)), LOCAL, math.radians(15))
for i, r in enumerate(RINGS, 1):
    for k in range(4):
        if i + k > 1:
            instance(coil, f"Core_Coil_{i}" + ("" if k == 0 else f"_Quarter_{k + 1}"), (0, r, AXIS), quarters(k))


def slab(bm, r0, r1, half, a, z0, z1, mat, bevel=.010, cols=8):
    """Curved plate round the core's axis, its edges rounded."""
    rows = []
    for z, i in ((z0, bevel), (z0 + bevel, 0), (z1 - bevel, 0), (z1, bevel)):
        q = lambda r, d: math.degrees(d / r)     # noqa: E731
        sec = [(a - half + q(r1, i), r0 + i), (a - half + q(r1, i), r1 - bevel - i * .5)] + [(t, r1 - i) for t in np.linspace(a - half + q(r1, bevel + i), a + half - q(r1, bevel + i), cols + 1)]
        sec += [(a + half - q(r1, i), r1 - bevel - i * .5), (a + half - q(r1, i), r0 + i)] + [(t, r0 + i) for t in np.linspace(a + half - q(r1, bevel), a - half + q(r1, bevel), cols // 2 + 1)]
        rows.append([LOCAL @ Vector((r * math.cos(math.radians(t)), r * math.sin(math.radians(t)), z)) for t, r in sec])
    loft(bm, rows, mat, uv=False)


b = bmesh.new()                                  # one armored strake over all three cells: plates end to end, each with a pack of cooling fins
for lo, hi in CELLS:
    lo, hi = lo + .12, hi - .12
    n = max(1, round((hi - lo) / 1.6))
    long = (hi - lo) / n
    slab(b, 3.02, 3.10, 11.5, 0, lo, hi, DARK, .006, 4)
    for k in range(n):
        z0, z1 = lo + long * k + .006, lo + long * (k + 1) - .006
        for s in (-1, 1):
            slab(b, 3.08, 3.25, 4.2, s * 8.8, z0, z1, PEARL, .012, 4)
            for z in (z0 + .08, (z0 + z1) / 2, z1 - .08):
                fastener(b, on_core(s * 11.4, 3.2503, z), .010)
            slab(b, 3.09, 3.262, .34, s * 4.22, z0, z1, BRONZE, .004, 2)
        slab(b, 3.08, 3.235, 3.8, 0, z0, z0 + .20, PEARL, .010, 4)
        slab(b, 3.08, 3.235, 3.8, 0, z1 - .20, z1, PEARL, .010, 4)
        for z in (z0 + .055, z1 - .055):
            for t in (-2.7, 2.7):
                bolt(b, on_core(t, 3.235, z), .013)
        fins = max(6, round((z1 - z0 - .44) / .050))
        for z in np.linspace(z0 + .225, z1 - .225, fins):
            arc = [(t, 3.215) for t in np.linspace(-3.75, 3.75, 4)] + [(3.75, 3.09), (-3.75, 3.09)]
            loft(b, [[LOCAL @ Vector((r * math.cos(math.radians(t)), r * math.sin(math.radians(t)), z + w)) for t, r in arc] for w in (-.005, .005)], SHADE, uv=False)
    label(b, on_core(0, 3.2355, lo + .125) @ Matrix.Rotation(math.pi, 4, "Z"), .19, "tag2", .05)
strake = None
for k in range(6):                               # six of them, as on the outside; they stand off as the core charges
    p = pivot(f"Core_Strake_{k + 1}", (0, 0, AXIS))
    if strake is None:
        strake = finish(b, p.name + "_Plate", p)
    else:
        instance(strake, p.name + "_Plate", rot=turn_y(60 * k), parent=p)
    ang = 60 * k
    off = Vector((0, 0, AXIS)) + LOCAL @ Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0)) * .30
    clip("Core_Charge", p, "location", [(1, (0, 0, AXIS)), (70, tuple(off)), (150, tuple(off))])
shield = pivot("Core_Shield", (0, 0, AXIS))      # shield plates wait behind the strakes and turn into the gaps
b = bmesh.new()
for lo, hi in CELLS:
    lo, hi = lo + .11, hi - .11
    n = max(1, round((hi - lo) / 1.6))
    long = (hi - lo) / n
    for k in range(n):
        z0, z1 = lo + long * k + .005, lo + long * (k + 1) - .005
        slab(b, 2.80, 2.885, 16.8, 0, z0, z1, SHADE, .008, 10)
        slab(b, 2.87, 2.915, 11.5, 0, z0 + .16, z1 - .16, PEARL, .012, 8)
        for z in (z0 + .07, z1 - .07):
            for t in (-15.4, -5.2, 5.2, 15.4):
                bolt(b, on_core(t, 2.885, z), .013, False)
        for t in (-15.4, 15.4):
            bolt(b, on_core(t, 2.885, (z0 + z1) / 2), .013, False)
        label(b, on_core(0, 2.9152, (z0 + z1) / 2) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .50, "hazard")
plates = finish(b, "Core_Shield_Plates", shield)
for k in range(1, 6):
    instance(plates, f"Core_Shield_Plates_{k + 1}", rot=turn_y(60 * k), parent=shield)
clip("Core_Shutdown", shield, "rotation_euler", [(1, (0, 0, 0)), (30, (0, 0, 0)), (110, turn_y(30)), (150, turn_y(30))])
clip("Core_Shutdown", glow, "scale", [(1, (1, 1, 1)), (40, (1, 1, 1)), (120, (.12, 1, .12)), (150, (.12, 1, .12))])

b = bmesh.new()                                  # the race a rotor runs in: a fixed ring on struts from the coil's flank
revolve(b, [(3.73, .74), (3.73, .82), (3.745, .835), (3.80, .835), (3.80, .815), (3.90, .815), (3.90, .835), (3.955, .835), (3.97, .82), (3.97, .74), (3.955, .725), (3.745, .725)], [SHADE] * 3 + [DARK] * 3 + [SHADE] * 6, LOCAL, 120)
for k in range(12):
    t = LOCAL @ Matrix.Rotation(math.radians(30 * k + 15), 4, "Z")
    tube(b, t @ Vector((3.85, 0, .50)), t @ Vector((3.85, 0, .74)), .035, .035, BRONZE, 18)
    revolve(b, [(.075, .528), (.075, .548), (.068, .555), (.040, .560)], SHADE, t @ Matrix.Translation((3.85, 0, 0)), 24, closed=False)
race = finish(b, "Core_Race_1", loc=(0, R0, AXIS))
instance(race, "Core_Race_2", (0, R1, AXIS), half_turn)
b = bmesh.new()                                  # rotor: a hub, eighteen shaped vanes and a shroud
revolve(b, [(3.725, .90), (3.725, 1.18), (3.74, 1.195), (3.90, 1.195), (3.93, 1.17), (3.935, 1.10), (3.925, 1.09), (3.925, 1.02), (3.935, 1.01), (3.935, .93), (3.915, .905), (3.87, .895), (3.87, .845), (3.83, .845), (3.83, .895), (3.74, .895)], BRONZE, LOCAL, 120)
revolve(b, [(4.435, .90), (4.435, 1.18), (4.445, 1.19), (4.475, 1.19), (4.485, 1.18), (4.490, 1.12), (4.482, 1.11), (4.482, .97), (4.490, .96), (4.485, .90), (4.475, .89), (4.445, .89)], BRONZE, LOCAL, SEG)
foil = [(.150, 0), (.120, .012), (.060, .022), (-.020, .026), (-.090, .020), (-.135, .010), (-.150, 0), (-.135, -.006), (-.090, -.008), (-.020, -.008), (.060, -.005), (.120, -.002)]
for k in range(18):
    t = LOCAL @ Matrix.Rotation(math.radians(20 * k), 4, "Z") @ Matrix.Translation((0, 0, 1.04))
    rows = []
    for r in np.linspace(3.92, 4.445, 4):
        tw = Matrix.Rotation(math.radians(58 - 16 * (r - 3.92) / .525), 4, "X")
        rows.append([t @ (Matrix.Translation((r, 0, 0)) @ tw @ Vector((0, x, y))) for x, y in foil])
    loft(b, rows, BLUE if k % 3 == 0 else PEARL)
    m = t @ Matrix.Translation((3.930, 0, 0)) @ RADIAL
    bolt(b, m @ Matrix.Translation((.075, .06, .004)), .010, False)
    bolt(b, m @ Matrix.Translation((-.075, -.06, .004)), .010, False)
rotor = None
for i, r in enumerate(RINGS, 1):
    way = 1 if i == 1 else -1
    drive = pivot(f"Core_RotorDrive_{i}", (0, 0, AXIS))
    idle = pivot(f"Core_Rotor_{i}", parent=drive)
    if rotor is None:
        rotor = finish(b, f"Core_Rotor_{i}_Vanes", idle, (0, r, 0))
    else:
        instance(rotor, f"Core_Rotor_{i}_Vanes", (0, r, 0), half_turn, idle)
    clip("Core_Idle", idle, "rotation_euler", [(1, (0, 0, 0)), (121, turn_y(60 * way))], linear=True)
    clip("Core_Charge", drive, "rotation_euler", [(1, (0, 0, 0)), (90, turn_y(540 * way)), (150, turn_y(1500 * way))])
    clip("Core_Breach_Warning", drive, "rotation_euler", [(f, turn_y(d * way)) for f, d in ((1, 0), (16, 14), (31, -10), (46, 18), (61, -14), (76, 9), (91, 0))])
b = bmesh.new()                                  # rings of light that travel aft through the cells, from inside one coil to inside the next
revolve(b, [(2.44 + .045 * math.cos(q), .032 * math.sin(q)) for q in np.linspace(0, math.tau, 12, endpoint=False)], FIELD, LOCAL, 120)
step = (R1 - R0) / 4
pulse = finish(b, "Core_Pulse_1", loc=(0, R0, AXIS))
for k in range(4):
    y = R0 + k * step
    ob = instance(pulse, f"Core_Pulse_{k + 1}", (0, y, AXIS)) if k else pulse
    clip("Core_Idle", ob, "location", [(1, (0, y, AXIS)), (121, (0, y + step, AXIS))], linear=True)
n = 0
gauge = seat = None
for i, r in enumerate(RINGS):                    # gauges on the coils fill as energy builds: a bar of light in a bronze frame
    for k in range(12):
        d = LOCAL @ Vector((math.cos(math.radians(30 * k)), math.sin(math.radians(30 * k)), 0))
        if d.z < -.75:
            continue
        n += 1
        at, rot = Vector((0, r, AXIS)) + d * 5.085, (0, -math.atan2(d.z, d.x), 0)
        if gauge is None:
            b = bmesh.new()
            m = Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))      # X round the coil, Y aft across its turns, Z outwards
            sheet(b, flat_at(m @ Matrix.Translation((-.165, -.41, 0))), .33, .82, SHADE, .006, .05, .006, -.075)
            framed(b, flat_at(m @ Matrix.Translation((-.075, -.375, .006))), .15, .75, r=.03, rim=.018, high=.026, mat=BRONZE, bend=1, fill=DARK)
            for y in np.linspace(-.35, .35, 15):
                block(b, m @ Matrix.Translation((.122, y, .0065)), (.040 if round((y + .35) / .05) % 7 == 0 else .024, .004, .002), PALE, 0)
            for x in (-.128, .128):
                for y in (-.375, .375):
                    fastener(b, m @ Matrix.Translation((x, y, .0062)), .010)
            seat = finish(b, "Core_GaugeSeat_01", loc=at, rot=rot)
            b = bmesh.new()
            rows = [[Vector((.022 + .016 * k_ * math.sin(q), y, .058 * k_ * math.cos(q))) for q in np.linspace(0, math.tau, 20, endpoint=False)] for y, k_ in ((-.35, .3), (-.348, .7), (-.342, 1), (.342, 1), (.348, .7), (.35, .3))]
            loft(b, rows, FIELD)
            gauge = ob = finish(b, "Core_Gauge_01", loc=at, rot=rot)
        else:
            instance(seat, f"Core_GaugeSeat_{n:02d}", at, rot)
            ob = instance(gauge, f"Core_Gauge_{n:02d}", at, rot)
        clip("Core_Charge", ob, "scale", [(1, (1, .14, 1)), (10 + k * 5 + i * 20, (1, .14, 1)), (40 + k * 5 + i * 20, (1, 1, 1)), (150, (1, 1, 1))])

# cradles: each coil rests on two, which hold it by its yokes
bm = bmesh.new()
arc_ = lambda r, a: (r * math.cos(math.radians(a)), AXIS + r * math.sin(math.radians(a)))     # noqa: E731
SADDLE = 5.17
body_ = [(1.02, .05), (4.72, .05), (4.66, .40), (4.42, 1.05), (4.12, 1.72), arc_(SADDLE + .03, -41.5)] + [arc_(SADDLE + .03, a) for a in np.linspace(-43, -76, 14)] + [arc_(SADDLE + .03, -77.5), (1.02, .46)]
for w, mat in ((.30, SHADE),):
    loft(bm, [[Vector((x, y, z)) for x, z in body_] for y in (-w, w)], mat)
soften(bm, .012, 2)
inner = [(1.30, .20), (4.46, .20), (4.40, .42), (4.22, .92), (3.98, 1.42)] + [arc_(SADDLE + .26, a) for a in np.linspace(-46.5, -73, 12)] + [(1.30, .40)]
for s in (-1, 1):                                # either side: a frame round sunk panels, with webs between them
    loft(bm, [[Vector((x, s * y, z)) for x, z in inner] for y in (.296, .304)], DARK)
    ring_ = inner
    cen = Vector((2.9, 0, .55))
    rows = []
    for (x, z), (xa, za), (xb, zb) in zip(ring_, ring_[-1:] + ring_[:-1], ring_[1:] + ring_[:1]):
        t = Vector((xb - xa, 0, zb - za)).normalized()
        o = Vector((t.z, 0, -t.x))
        rows.append([Vector((x, 0, z)) + o * q + Y * (s * y) for q, y in ((-.030, .29), (-.030, .322), (-.022, .330), (.022, .330), (.030, .322), (.030, .29))])
    loft(bm, rows, SHADE, ring=True)
    for x in (2.05, 2.85, 3.62):
        top = float(np.interp(x, [p[0] for p in reversed(inner[4:17])], [p[1] for p in reversed(inner[4:17])]))
        block(bm, (x, s * .315, (.20 + top) / 2), (.07, .034, top - .20), SHADE, .006)
    label(bm, frame_at(Vector((3.24, s * .3046, .60)), X if s < 0 else -X, Z), .30, "crate")
    label(bm, frame_at(Vector((2.45, s * .3046, .42)), X if s < 0 else -X, Z), .20, "hand")
rows = []                                        # saddle: a curved flange with a rubber bed where the yokes lie
for a in np.linspace(-41.5, -77.5, 19):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    rows.append([Vector((c * r, y, AXIS + s * r)) for y, r in ((-.52, SADDLE + .012), (-.52, SADDLE + .046), (-.50, SADDLE + .052), (.50, SADDLE + .052), (.52, SADDLE + .046), (.52, SADDLE + .012), (.50, SADDLE + .006), (-.50, SADDLE + .006))])
loft(bm, rows, SHADE)
for a in (-45, -75):
    slab_ = [on_core(-a, SADDLE + .010) @ Vector((x, y, z)) for x, y, z in ()]
    block(bm, on_core(-a, SADDLE - .004), (.34, .92, .030), DARK, .008, 2)
for s in (-1, 1):                                # gussets under the saddle, the base plate and its anchors
    for a in (-48, -57, -66):
        x, z = arc_(SADDLE + .04, a)
        loft(bm, [[Vector((x + dx, s * y, z + dz)) for y, dz in ((.29, .0), (.49, .0), (.49, -.03), (.29, -.36))] for dx in (-.012, .012)], SHADE)
block(bm, (2.87, 0, .025), (4.0, 1.24, .05), SHADE, .008, 2)
for x in np.linspace(1.05, 4.69, 6):
    for y in (-.50, .50):
        bolt(bm, Matrix.Translation((x, y, .05)), .024)
        tube(bm, (x, y, .05), (x, y, .095), .011, .011, SHADE, 10)
cradle = finish(bm, "Core_Cradle", loc=(0, R0, 0))
instance(cradle, "Core_Cradle_2", (0, R0, 0), half_turn)
instance(cradle, "Core_Cradle_3", (0, R1, 0))
instance(cradle, "Core_Cradle_4", (0, R1, 0), half_turn)
bm = bmesh.new()                                 # a post under the rim of the nose
y = R0 - 3.42
block(bm, (0, y, .025), (1.5, 1.3, .05), SHADE, .008, 2)
for x in (-.63, .63):
    for q in (-.52, 0, .52):
        bolt(bm, Matrix.Translation((x, y + q, .05)), .022)
rows = [[Vector((x * a, y + q * b, z)) for x, q in [(math.copysign(abs(math.cos(t)) ** .45, math.cos(t)), math.copysign(abs(math.sin(t)) ** .45, math.sin(t))) for t in np.linspace(0, math.tau, 48, endpoint=False)]]
        for z, a, b in ((.05, .52, .42), (.07, .52, .42), (.10, .50, .40), (.60, .42, .30), (1.40, .37, .24), (1.82, .40, .23), (1.95, .50, .24), (1.99, .52, .25))]
loft(bm, rows, PEARL)
top_ = [arc_(3.395, a) for a in np.linspace(-79.5, -100.5, 17)]
loft(bm, [[Vector((x, q, z)) for x, z in top_] + [Vector((-.62, q, 1.98)), Vector((.62, q, 1.98))] for q in (y - .24, y + .24)], SHADE)
mark(bm)
loft(bm, [[Vector((x * r, q, AXIS + (z - AXIS) * r)) for x, z in top_ for r in (1,)] + [Vector((x * .9945, q, AXIS + (z - AXIS) * .9945)) for x, z in reversed(top_)] for q in (y - .20, y + .20)], DARK)
for x in (-.50, .50):
    for q in (-.255,):
        bolt(bm, frame_at(Vector((x, y - .24, 2.10)), X, Z), .016)
rows = [[Vector((x * (a + .006), y + q * (b + .006), z)) for x, q in [(math.copysign(abs(math.cos(t)) ** .45, math.cos(t)), math.copysign(abs(math.sin(t)) ** .45, math.sin(t))) for t in np.linspace(0, math.tau, 48, endpoint=False)]] for z, a, b in ((.86, .403, .277), (1.02, .391, .265))]
loft(bm, rows, BLUE)
finish(bm, "Core_NosePost")

HINGE_Z = 10.0
hx = wall_x(HINGE_Z) - .55
arm_mesh = None
bm = bmesh.new()                                 # hinge posts on the wall for one pair of jaws
for q in (-.62, .62):
    prof = [(.98, -.42), (.98, .42), (.30, .30), (.06, .235), (-.10, .20), (-.20, .11), (-.235, 0), (-.20, -.11), (-.10, -.20), (.06, -.235), (.30, -.30)]
    loft(bm, [[Vector((x, q + w, z)) for x, z in prof] for w in (-.07, .07)], PEARL)
    soften(bm, .010, 2)
    out_ = math.copysign(1, q)
    revolve(bm, [(.20, .07), (.20, .085), (.19, .095), (.12, .095), (.11, .110), (.06, .115), (0, .115)], [SHADE, SHADE, SHADE, BRONZE, BRONZE, BRONZE], Matrix.Translation((0, q, 0)) @ Matrix.Rotation(-math.pi / 2 * out_, 4, "X"), 40, closed=False)
    for k in range(6):
        bolt(bm, Matrix.Translation((0, q, 0)) @ Matrix.Rotation(-math.pi / 2 * out_, 4, "X") @ Matrix.Rotation(math.tau * k / 6, 4, "Z") @ Matrix.Translation((.155, 0, .095)), .014, False)
block(bm, (.52, .62 + .20, -.02), (.42, .26, .30), DARK, .03, 2)      # the drive that lets the arm fall, and its cable
sweep(bm, fillet([(.60, .98, -.02), (.60, 1.12, -.02), (.60, 1.12, .55), (.98, 1.12, .75)], .10), .022, SHADE, 12)
mounts = finish(bm, "ClampMounts", loc=(hx, R0, HINGE_Z))
for i, r in enumerate(RINGS):                    # emergency clamps: arms that swing down until their jaws hold the coil
    for s in (1, -1):
        c = Vector((s * hx, r, HINGE_Z))
        p = pivot(f"Core_Clamp_{i * 2 + (1 if s > 0 else 2)}", c)
        if arm_mesh is None:
            head = Matrix.Translation(Vector((0, r, AXIS)) - c) @ on_core(-45, 5.158)      # on top of the yoke, square to it
            d = head @ Vector((0, 0, .34))
            arm, L = Matrix.Rotation(math.atan2(-d.x, -d.z), 4, "Y"), d.length
            b = bmesh.new()
            tube(b, (0, -.54, 0), (0, .54, 0), .15, .15, BRONZE, 40)
            for q in (-.30, .30):
                revolve(b, [(.15, -.14), (.25, -.14), (.265, -.125), (.265, .125), (.25, .14), (.15, .14)], SHADE, Matrix.Translation((0, q, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 40)
            mark(b)
            for q in (-.21, .21):                # two girders with cross ties
                loft(b, [[arm @ Vector((x, q + w, z)) for x, z in ((-.17, -.12), (.17, -.12), (.14, -L + .10), (.10, -L), (-.10, -L), (-.14, -L + .10))] for w in (-.035, .035)], SHADE)
                soften(b, .008, 2)
                mark(b)
                for z in np.linspace(.45, L - .60, 6):
                    t = arm @ Matrix.Translation((0, q, -z)) @ Matrix.Rotation(-math.pi / 2 * math.copysign(1, q), 4, "X")
                    revolve(b, [(.075, .035), (.075, .042), (.068, .045), (.058, .042), (.055, .030)], PEARL, t, 28, closed=False)
                    revolve(b, [(0, .0365), (.057, .0365)], DARK, t, 28, closed=False)
            for z in np.linspace(.70, L - .85, 5):
                tube(b, arm @ Vector((0, -.18, -z)), arm @ Vector((0, .18, -z)), .035, .035, BRONZE, 20)
            block(b, head @ Matrix.Translation((0, 0, .30)), (.46, .56, .30), SHADE, .04, 2)
            block(b, head @ Matrix.Translation((0, 0, .10)), (.40, 1.66, .11), SHADE, .02, 2)      # the jaw straddles the coil: a pad on top and one on either flank
            block(b, head @ Matrix.Translation((0, 0, .030)), (.34, .56, .034), DARK, .008)
            for q in (-.765, .765):
                block(b, head @ Matrix.Translation((0, q, -.16)), (.36, .10, .46), SHADE, .02, 2)
                block(b, head @ Matrix.Translation((0, q * .925, -.24)), (.28, .016, .24), DARK, .004)
                label(b, head @ Matrix.Translation((0, q * 1.0654, -.14)) @ Matrix.Rotation(-math.copysign(math.pi / 2, q), 4, "X"), .32, "hazard")
            for x in (-.17, .17):
                for q in (-.36, .36):
                    bolt(b, head @ Matrix.Translation((x, q, .155)), .017)
            arm_mesh = finish(b, p.name + "_Arm", p)
        else:
            instance(arm_mesh, p.name + "_Arm", rot=(0, 0, 0) if s > 0 else half_turn, parent=p)
            instance(mounts, f"ClampMounts_{i * 2 + (1 if s > 0 else 2)}", c, (0, 0, 0) if s > 0 else half_turn)
        clip("Core_Breach_Warning", p, "rotation_euler", [(1, turn_y(s * 26)), (40, turn_y(s * 26)), (75, (0, 0, 0)), (91, (0, 0, 0))])

# ================================================================ service channel under the core
bm = bmesh.new()
px, py0, py1, pd = PIT
loft(bm, [[Vector((x, y, z)) for x, z in ((-px, .0), (-px, -pd), (px, -pd), (px, .0))] for y in (py0, py1)], lambda i, k: DARK if k == 1 else SHADE, closed=False, cap=False)
for y in (py0, py1):
    bm.faces.new([bm.verts.new(p) for p in ((-px, y, 0), (px, y, 0), (px, y, -pd), (-px, y, -pd))]).material_index = SHADE
base = set(bm.faces)
for s in (1, -1):
    block(bm, (s * (px + .022), (py0 + py1) / 2, .000), (.050, py1 - py0 + .09, .008), BRONZE, .002)
    block(bm, (s * (px - .022), (py0 + py1) / 2, -.045), (.044, py1 - py0, .010), SHADE, 0)
    block(bm, (s * (px - .012), (py0 + py1) / 2, -.070), (.016, py1 - py0 - .3, .012), LIT, .003)
for y in (py0 - .022, py1 + .022):
    block(bm, (0, y, .000), (2 * px, .050, .008), BRONZE, .002)
for x, r, mat in ((-.36, .060, BLUE), (-.19, .060, BLUE), (.10, .030, BRONZE), (.20, .030, BRONZE), (.30, .030, BRONZE), (.44, .016, SHADE)):
    sweep(bm, [Vector((x, y, -.16)) for y in (py0, py1)], r, mat, 20, cap=False)
    for y in np.arange(py0 + 1, py1, 2.0):
        collar(bm, (x, y, -.16), Y, r, SHADE if mat != SHADE else BRONZE, .07, .008, 20)
for y in np.arange(py0 + .5, py1, 2.0):
    block(bm, (0, y, -.235), (2 * px - .06, .06, .020), SHADE, .003)
orient(bm, base)
finish(bm, "ServiceChannel", recalc=False)
n = round((py1 - py0) / .99)
floor_grid = grating("FloorGrating_01", 2 * px - .008, (py1 - py0) / n - .006)
floor_grid.location = (0, py0 + (py1 - py0) / n * .5, -.004)
for k in range(1, n):
    instance(floor_grid, f"FloorGrating_{k + 1:02d}", (0, py0 + (py1 - py0) / n * (k + .5), -.004))

# ================================================================ gallery, stairs, railings
edge = wall_x(DECK_Z) + .03
STAIR_X, STAIR_W, STAIR_Y0, STEPS = 5.75, 1.3, -1.9, 24
run, rise = (DECK_Y - STAIR_Y0) / STEPS, DECK_Z / STEPS
AFT = 11.2
GRID_X = DECK_X + 1.02                           # the inner meter of each side walk is open floor, so that people see each other
bm = bmesh.new()
for z, mat in ((DECK_Z, DECK), (DECK_Z - .045, SHADE)):
    for x0, x1, y0, y1 in ((-edge, edge, -HALF_L, DECK_Y), (GRID_X, edge, DECK_Y, AFT), (-edge, -GRID_X, DECK_Y, AFT)):
        q = [bm.verts.new((x, y, z)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        bm.faces.new(q if mat == DECK else q[::-1]).material_index = mat
base = set(bm.faces)
lip = ((.02, -.30), (-.021, -.296), (-.025, -.290), (-.025, -.002), (-.0235, .0025), (-.020, .005), (-.015, .006), (.046, .006), (.050, .003), (.050, -.02), (.02, -.03))


def edging(bm, a, b, inward):
    """The gallery's edge beam: bronze over a folded face, as on the bridge's step."""
    loft(bm, [[Vector(p) + Vector(inward) * o + Z * (DECK_Z + z) for o, z in lip] for p in (a, b)], lambda i, k: SHADE if k in (0, 1, 2, 9, 10) else BRONZE)


GATE = STAIR_X - STAIR_W / 2 - .03
edging(bm, (-GRID_X, DECK_Y, 0), (GRID_X, DECK_Y, 0), (0, -1, 0))
for s in (1, -1):
    edging(bm, (s * DECK_X, DECK_Y, 0), (s * DECK_X, AFT, 0), (s, 0, 0))
    edging(bm, (s * GRID_X, DECK_Y, 0), (s * GRID_X, AFT, 0), (s, 0, 0))
    edging(bm, (s * (DECK_X - .02), AFT, 0), (s * edge, AFT, 0), (0, -1, 0))
    for y in np.linspace(DECK_Y, AFT, 21)[1:-1]:           # joists under the open floor
        block(bm, (s * (DECK_X + GRID_X) / 2, y, DECK_Z - .125), (1.0, .05, .16), SHADE, .004)
        block(bm, (s * (GRID_X + edge) / 2, y, DECK_Z - .125), (edge - GRID_X, .05, .16), SHADE, .004)
orient(bm, base)
finish(bm, "Gallery", recalc=False)
n = 20
walk = grating("WalkGrating_P01", 1.02 - .085, (AFT - DECK_Y - .03) / n - .006)
for s in (1, -1):
    for k in range(n):
        at = (s * (DECK_X + .048 + (1.02 - .085) / 2 + .004), DECK_Y + .015 + (AFT - DECK_Y - .03) / n * (k + .5), DECK_Z + .001)
        if s > 0 and k == 0:
            walk.location = at
        else:
            instance(walk, f"WalkGrating_{'P' if s > 0 else 'S'}{k + 1:02d}", at)
bm = bmesh.new()                                 # ceiling under the front deck, with its lights
for k in range(8):
    x0 = -8.0 + 2.0 * k
    for y0 in (-12.40, -10.72):
        at = lambda u, v, l, x0=x0, y0=y0: Vector((x0 + u, y0 + v, DECK_Z - .26 - l))     # noqa: E731
        if (k + (y0 < -12)) % 2:
            sheet(bm, part(at, .01, .01), 1.98, 1.64, SHADE, .004, .03, .004, -.03)
            sheet(bm, part(at, .04, .04), 1.92, 1.58, CEIL, .008, .02, .001, 0)
        else:
            fastened(bm, part(at, .01, .01), 1.98, 1.64, PALE, 1)
            lamp(bm, frame_at(at(1.0, .83, .006), X, -Y), .12)
        loft(bm, [[Vector((x0 + a, y, z)) for a, z in ((-.05, DECK_Z - .05), (-.05, DECK_Z - .285), (.05, DECK_Z - .285), (.05, DECK_Z - .05))] for y in (y0 - .05, y0 + 1.7)], SHADE)
for y in (-10.73,):
    block(bm, (0, y, DECK_Z - .185), (17.6, .10, .22), SHADE, .004)
finish(bm, "GalleryCeiling")
bm = bmesh.new()                                 # work lights under the side walks: a sealed lamp in a guard that takes a knock
at = lambda u, v, l: Vector((-v, u, -l))     # noqa: E731
loft(bm, [ring_of(at, -.72, .72, -.13, .13, g, l, .03, m=1) for g, l in ((0, -.07), (0, .030), (-.004, .036), (-.026, .036), (-.032, .030), (-.036, .012))], SHADE, cap=False)
loft(bm, [ring_of(at, -.72, .72, -.13, .13, g, l, .03, m=1) for g, l in ((-.0355, .014), (-.0355, .016), (-.040, .018))], LIT, uv=False)
for y in np.linspace(-.54, .54, 5):
    sweep(bm, fillet([Vector((x, y, z)) for x, z in ((-.118, -.030), (-.118, -.062), (.118, -.062), (.118, -.030))], .018, 5), .0055, BRONZE, 16)
for x in (-.06, .06):
    sweep(bm, [(x, y, -.064) for y in (-.56, .56)], .0045, BRONZE, 16)
for y in (-.55, .55):
    for x in (-.07, .07):
        tube(bm, (x, y, .065), (x, y, .26), .009, .009, SHADE, 20)
    block(bm, (0, y, .262), (.20, .06, .012), SHADE, .003)
SIDE_LIGHTS = [(s * 7.24, (FRAMES[k] + FRAMES[k + 1]) / 2, DECK_Z - .475) for s in (1, -1) for k in range(1, 7)]
fixture = finish(bm, "GalleryLight_01", loc=SIDE_LIGHTS[0])
for k, at_ in enumerate(SIDE_LIGHTS[1:], 2):
    instance(fixture, f"GalleryLight_{k:02d}", at_)
BRACKET = [(DECK_X + .06, DECK_Z - .21), (edge - .02, DECK_Z - .21), (wall_x(2.75) - .32, 2.75), (wall_x(2.85) - .45, 2.85), (edge - .74, DECK_Z - .62), (DECK_X + .06, DECK_Z - .36)]
bm = bmesh.new()                                 # a bracket on each frame carries the side walks
loft(bm, [[Vector((x, w, z)) for x, z in BRACKET] for w in (-.022, .022)], SHADE)
soften(bm, .003, 1)
mark(bm)
low = fillet([Vector((x, 0, z)) for x, z in BRACKET[2:]], .35, 8)
rows = []
for p, a, b_ in zip(low, low[:1] + low[:-1], low[1:] + low[-1:]):
    t = (b_ - a).normalized()
    o = Vector((-t.z, 0, t.x))
    o = -o if o.z > 0 else o
    rows.append([p + o * q + Y * w for w, q in ((-.085, -.004), (-.085, .012), (-.080, .017), (.080, .017), (.085, .012), (.085, -.004))])
loft(bm, rows, SHADE)
for x, z in ((7.35, 4.23), (7.95, 4.18), (8.42, 4.12)):          # holes with rolled rims
    for f in (1, -1):
        revolve(bm, [(.075, .022), (.075, .030), (.066, .034), (.056, .030), (.054, .024)], PEARL, Matrix.Translation((x, 0, z)) @ Matrix.Rotation(-f * math.pi / 2, 4, "X"), 28, closed=False)
        revolve(bm, [(0, .0262), (.056, .0262)], DARK, Matrix.Translation((x, 0, z)) @ Matrix.Rotation(-f * math.pi / 2, 4, "X"), 28, closed=False)
support = finish(bm, "GallerySupports", loc=(0, FRAMES[1], 0))
k = 0
for y in FRAMES[1:8]:
    for s in (1, -1):
        if (y, s) != (FRAMES[1], 1):
            k += 1
            instance(support, f"GalleryBracket_{k:02d}", (0, y, 0), (0, 0, 0) if s > 0 else half_turn)
bm = bmesh.new()                                 # columns under the front deck
c = Vector((3.4, DECK_Y - .25, 0))
revolve(bm, [(.30, 0), (.30, .022), (.29, .032), (.205, .036), (.185, .055), (.165, .10), (.16, .14), (.16, 4.10), (.165, 4.14), (.20, 4.20), (.27, 4.24), (.27, 4.31), (0, 4.31)], [SHADE, SHADE, SHADE, BRONZE, BRONZE, BRONZE, PEARL, BRONZE, BRONZE, SHADE, SHADE, SHADE], Matrix(), 64, closed=False)
for z0, z1, r, mat in ((1.00, 1.24, .1625, BLUE), (.985, 1.00, .166, BRONZE), (1.24, 1.255, .166, BRONZE), (2.62, 2.63, .162, DARK)):
    revolve(bm, [(.158, z0), (r - .002, z0), (r, z0 + .002), (r, z1 - .002), (r - .002, z1), (.158, z1)], mat, Matrix(), 64, closed=False)
for a in range(8):
    bolt(bm, Matrix.Rotation(math.tau * (a + .5) / 8, 4, "Z") @ Matrix.Translation((.250, 0, .033)), .016)
wrap(bm, Matrix.Translation((0, 0, 1.12)) @ Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi, 4, "X"), .1642, 24, .06, "frame3")
column = finish(bm, "GalleryColumn_P", loc=c)
instance(column, "GalleryColumn_S", (-c.x, c.y, 0))


def railing(bm, pts, height=1.05, toe=True, first=True, last=True):
    """Handrail on posts, two lines and a toe board that keeps tools from falling. pts: line on the floor."""
    pts = [Vector(p) for p in pts]
    for h, r, mat, seg in ((height, .024, EDGE, 20), (.72, .010, BRONZE, 10), (.40, .010, BRONZE, 10)):
        path = fillet([p + Z * h for p in pts], .10, 6)
        sweep(bm, path, r, mat, seg)
        for p, q in ((path[0], path[1]), (path[-1], path[-2])) if mat == EDGE else ():
            revolve(bm, [(.0250, -.004), (.0262, .000), (.0262, .008), (.0235, .014), (.014, .018), (0, .019)], BRONZE, along(p, p - q), 20, closed=False)
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        flat = Vector((q.x - p.x, q.y - p.y, 0)).normalized()
        n = max(1, round((q - p).length / 1.5))
        if toe:
            block(bm, frame_at((p + q) / 2 + Z * .062, q - p, Z), ((q - p).length - .03, .10, .008), PALE, .002)
        for k in range(n + 1):
            if (k == n and i < len(pts) - 2) or (k == n and not last) or (k == 0 and i == 0 and not first):
                continue
            c = p.lerp(q, k / n)
            if k == 0 and i > 0:                 # posts stand beside a corner, where the rail is straight
                c = c + (q - p).normalized() * .12
            if k == 0 and i == 0:
                c = c + (q - p).normalized() * .05
            if k == n:
                c = c - (q - p).normalized() * .05
            revolve(bm, [(.050, 0), (.050, .010), (.045, .013), (.026, .016), (.0175, .055), (.0175, .378), (.023, .384), (.023, .416), (.0175, .422), (.0175, .698), (.023, .704), (.023, .736), (.0175, .742), (.0140, height - .018)], BRONZE, Matrix.Translation(c), 10, closed=False)
            for a in range(4):
                bolt(bm, Matrix.Translation(c) @ Matrix.Rotation(math.pi * (.25 + a / 2), 4, "Z") @ Matrix.Translation((.038, 0, .012)), .0055, False)
            t = (q - p).normalized()             # a saddle under the rail
            m = frame_at(c + Z * height, t, Z.cross(t))
            loft(bm, [[m @ Vector((dx, .0285 * math.cos(a), .0285 * math.sin(a))) for a in np.linspace(math.radians(200), math.radians(340), 6)] + [m @ Vector((dx, .0238 * math.cos(a), .0238 * math.sin(a))) for a in np.linspace(math.radians(340), math.radians(200), 6)] for dx in (-.040, .040)], BRONZE)


bm = bmesh.new()                                 # one stair; the other is the same mesh
for k in range(STEPS):
    y, z = STAIR_Y0 + run * (k + .5), rise * (k + 1)
    if k == STEPS - 1:
        y, z = y + .01, z - .006
    deep = abs(run) + .035
    loft(bm, [[Vector((x, y + a, z + d)) for a, d in ((-deep / 2, -.003), (-deep / 2, -.046), (-deep / 2 + .012, -.050), (deep / 2 - .03, -.050), (deep / 2 - .008, -.042), (deep / 2 - .044, -.003))] for x in (-STAIR_W / 2 + .004, STAIR_W / 2 - .004)], lambda i, j: DECK if j == 5 else SHADE)
    f = STAIR_Y0 + run * k                       # nosing with two grooves, and under it, on every third step, a light
    a0 = y + deep / 2
    loft(bm, [[Vector((x, a0 - a, z + d)) for a, d in ((.050, -.008), (.050, .000), (.036, .0005), (.034, -.0025), (.030, -.0025), (.028, .0005), (.020, .0005), (.018, -.0025), (.014, -.0025), (.012, .0005), (.004, .000), (.000, -.004), (.000, -.034), (.005, -.036))] for x in (-STAIR_W / 2 + .012, STAIR_W / 2 - .012)], BRONZE)
    if k % 3 == 0:
        block(bm, (0, a0 - .034, z - .054), (STAIR_W - .30, .016, .012), SHADE, .002)
        block(bm, (0, a0 - .034, z - .0605), (STAIR_W - .33, .010, .006), LIT, .002)
    for x in (-STAIR_W / 2 + .025, STAIR_W / 2 - .025):      # angles that hang each step between the stringers, let into it by a millimeter
        block(bm, (x, y - .01, z - .067), (.045, .19, .036), SHADE, 0)
slope = Vector((0, DECK_Y - STAIR_Y0, DECK_Z)).normalized()
for q in (-1, 1):
    x = q * (STAIR_W / 2 + .028)
    prof = ((-.026, -.17), (.030, -.17), (.034, -.166), (.034, -.150), (.030, -.146), (-.008, -.146), (-.008, .196), (.030, .196), (.034, .200), (.034, .216), (.030, .22), (-.026, .22))
    rows = []
    for y, z in ((STAIR_Y0 + .20, .19 - .13), (DECK_Y + .028, DECK_Z - .02)):
        rows.append([Vector((x + q * w, y, max(z + h, .012))) for w, h in prof])
    loft(bm, rows, PEARL)
    block(bm, (x, STAIR_Y0 + .10, .008), (.16, .36, .016), SHADE, .003)
    for a in (-.05, .05):
        bolt(bm, Matrix.Translation((x + a, STAIR_Y0 + .23, .016)), .012)
    for k in range(1, STEPS, 2):
        y, z = STAIR_Y0 + run * (k + .5), rise * (k + 1) - .068
        for o in (-.05, .05):
            bolt(bm, frame_at(Vector((x + q * -.0082, y + o, z)), Y * q, Z), .010, False)
stair = finish(bm, "Stairs", loc=(STAIR_X, 0, 0))
instance(stair, "Stairs_S", (-STAIR_X, 0, 0))
bm = bmesh.new()
for q in (-1, 1):
    x = q * (STAIR_W / 2 + .030)
    railing(bm, [(x, STAIR_Y0 + .06, rise + .145), (x, DECK_Y + .10, DECK_Z + .15)], .92, toe=False)
rails = finish(bm, "StairRailings", loc=(STAIR_X, 0, 0))
instance(rails, "StairRailings_S", (-STAIR_X, 0, 0))
bm = bmesh.new()
railing(bm, [(edge - .42, AFT - .09, DECK_Z + .006), (DECK_X + .09, AFT - .09, DECK_Z + .006), (DECK_X + .09, DECK_Y - .02, DECK_Z + .006)])
side = finish(bm, "Railings_P")
instance(side, "Railings_S").scale = (-1, 1, 1)
bm = bmesh.new()
railing(bm, [(-GATE + .04, DECK_Y - .09, DECK_Z + .006), (GATE - .04, DECK_Y - .09, DECK_Z + .006)])
finish(bm, "Railings")
bm = bmesh.new()                                 # floor lines, set flush: how close is close enough. Service plates beside the machines
for s in (1, -1):
    block(bm, (s * 5.02, 6.2, .001), (.05, 10.6, .006), BRONZE, .002)
    block(bm, (s * 5.02, R0 - .15, .001), (.05, 4.1, .006), BRONZE, .002)
for x in (-1.1, 0, 1.1):                         # stripes where a load may hang or a step begins
    label(bm, Matrix.Translation((x, R0 - 5.6, 0)), 1.09, "hazard", .10, .0025)
for s in (1, -1):
    label(bm, Matrix.Translation((s * STAIR_X, STAIR_Y0 + .42, 0)), 1.20, "hazard", .11, .0025)
    label(bm, Matrix.Translation((s * 1.02, 6.0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), 1.20, "hazard", .11, .0025)
for x, y, w, h in ((-6.55, 1.9, .9, .6), (6.55, 5.9, .9, .6), (1.75, 2.4, .9, .9), (-1.75, 2.4, .9, .9), (2.4, -8.6, .9, .6), (-6.2, -8.3, .6, .6)):
    fastened(bm, lambda u, v, l, x=x, y=y, w=w, h=h: Vector((x - w / 2 + u, y - h / 2 + v, l)), w, h, SHADE, 1, thick=.004, back=-.004)
    for s in (1, -1):                            # sunk lifting rings
        revolve(bm, [(.030, .0040), (.030, .0055), (.024, .0060), (.022, .0045), (0, .0045)], DARK, Matrix.Translation((x + s * w * .32, y, 0)), 24, closed=False)
finish(bm, "FloorLines")
bm = bmesh.new()                                 # the ways people take, in covering that grips when wet: boots have polished the middle of them
for x, y, w, l in ((0, -11.30, 1.10, 2.10), (5.47, 5.35, .80, 11.9), (-5.47, 5.35, .80, 11.9)):
    for k, n in enumerate(range(round(l / 1.05))):
        y_ = y - l / 2 + l * (n + .5) / round(l / 1.05)
        d = l / round(l / 1.05) - .008
        for s in (1, -1):
            block(bm, (x + s * w * .36, y_, .002), (w * .28 - .002, d, .010), DARK, .002)
        block(bm, (x, y_, .002), (w * .44, d, .010), WORN, .002)
for s in (1, -1):                                # across from the door to either stair
    for n in range(4):
        x = s * (.56 + 1.10 * (n + .5))
        for q in (1, -1):
            block(bm, (x, -11.30 + q * .36, .002), (1.092, .278, .010), DARK, .002)
        block(bm, (x, -11.30, .002), (1.092, .44, .010), WORN, .002)
finish(bm, "Walkways")

# ================================================================ consoles: the same family as the bridge's
NOSE = [(-.018 * math.cos(q), .7275 + .0225 * math.sin(q)) for q in np.linspace(-math.pi / 2, math.pi / 2, 11)]
TOP_RAIL = [tuple(p) for p in smooth([(.60, .985), (.622, .999), (.66, 1.004), (.698, .999), (.713, .984), (.713, .970)], 3)]
SEATED_PROFILE = NOSE + [(.30, .765), (.33, .785)] + TOP_RAIL + [(.705, .50), (.702, .47), (.69, .10),
                  (.62, .10), (.60, .60), (.10, .665)]
DESK_MATS = [EDGE] * 4 + [BRONZE] * 2 + [EDGE] * 4 + [SHADE, DARK, DARK] + [EDGE] * 15 + [DARK, BRONZE, DARK, DARK, SHADE, SHADE, SHADE]


def turned(K, R, face, a, d, z, lift=0.0, squeeze=1.0):
    t = math.radians(face + a)
    return Vector(K).to_3d() + Vector((math.cos(t), math.sin(t), 0)) * (R + d * squeeze) + Z * (z + lift)


def top_at(K, R, face, a0, a1, d0, z0, d1, z1, lift=0.0, squeeze=1.0):
    """Width, height and at(u, v, lift) for the part of a desk top between two angles and two points of its profile, seen from the seat."""
    r = R + (d0 + d1) / 2 * squeeze
    w, h = math.radians(a1 - a0) * r, math.hypot((d1 - d0) * squeeze, z1 - z0)

    def at(u, v, up=0):
        a, k = a1 - (a1 - a0) * u / w, v / h
        t = math.radians(face + a)
        n = Vector((-math.cos(t) * (z1 - z0), -math.sin(t) * (z1 - z0), (d1 - d0) * squeeze)).normalized()
        return turned(K, R, face, a, d0 + (d1 - d0) * k, z0 + (z1 - z0) * k, lift, squeeze) + n * up
    return w, h, at



def desk(bm, K, R, face, a0, a1, lift=0.0, squeeze=1.0, n=49, sectors=3):
    """Curved console around point K. face: angle of the middle, a0..a1: sweep either side (degrees)."""
    raise_ = lambda z: lift if z > .2 else 0     # noqa: E731
    loft(bm, [[turned(K, R, face, a, d, z + raise_(z), 0, squeeze) for d, z in SEATED_PROFILE] for a in np.linspace(a0, a1, n)], lambda i, k: DESK_MATS[k])
    loft(bm, [[turned(K, R, face, a, d, z, 0, squeeze) for d, z in ((.58, -.01), (.65, -.01), (.65, .12), (.58, .12))] for a in np.linspace(a0 + 2, a1 - 2, n)], DARK)      # plinth, set back from the feet
    soften(bm, .003)
    joint = math.degrees(.0035 / (R + .7 * squeeze))
    for k in range(sectors):                     # the outside is covered with panels, a finger's breadth of shadow between them
        b0, b1 = a0 + (a1 - a0) * k / sectors + joint, a0 + (a1 - a0) * (k + 1) / sectors - joint
        for z0, z1, mat in ((.115, .462 + lift / 2, BLUE), (.515 + lift / 2, .972 + lift, PALE)):
            lean = lambda z: .690 + .025 * (z - lift - .10) / .885 if lift == 0 else .690 + .025 * (z - .10) / (.885 + lift)     # noqa: E731
            loft(bm, [[turned(K, R, face, a, d, z, 0, squeeze) for d, z in ((lean(z0) - .01, z0), (lean(z0) + .012 / squeeze, z0), (lean(z1) + .012 / squeeze, z1), (lean(z1) - .01, z1))] for a in np.linspace(b0, b1, max(5, n // sectors))], mat)
    soften(bm, .003)
    arc_ = math.radians(a1 - a0) * (R + .7 * squeeze)
    if arc_ > 1:                                 # air for the electronics, low in the middle panel, and the fasteners of the covers
        t = math.radians(face)
        d = Vector((math.cos(t), math.sin(t), 0))
        x_ = Vector((-d.y, d.x, 0))
        m = Matrix.Translation(turned(K, R, face, 0, lean(.29) + .0085, .29)) @ Matrix((x_, d.cross(x_), d)).transposed().to_4x4()
        vent(bm, flat_at(m @ Matrix.Translation((-.17, -.065, 0))), .34, .13, 6)
        for k in range(sectors):
            for a in (a0 + (a1 - a0) * k / sectors + 2.2, a0 + (a1 - a0) * (k + 1) / sectors - 2.2):
                t = math.radians(face + a)
                d = Vector((math.cos(t), math.sin(t), 0))
                x_ = Vector((-d.y, d.x, 0))
                for z in (.155, .425 + lift / 2, .555 + lift / 2, .935 + lift):
                    fastener(bm, Matrix.Translation(turned(K, R, face, a, lean(z) + .0121, z)) @ Matrix((x_, d.cross(x_), d)).transposed().to_4x4(), .006)
    tip = math.degrees(.030 / (R + .036))          # a soft rest for the wrists, with round ends
    near = np.array([0, .03, .10, .22, .40, .65, 1]) * tip
    rows = []
    for a in np.concatenate([a0 + 2.5 + near, np.linspace(a0 + 2.5 + tip, a1 - 2.5 - tip, max(9, n * 2 // 3))[1:-1], a1 - 2.5 - near[::-1]]):
        p = turned(K, R, face, a, .036, .7535, lift, squeeze)
        out = (Vector((p.x, p.y, 0)) - Vector((K[0], K[1], 0))).normalized()
        f = max(.06, math.sqrt(1 - (1 - min(1, min(a - a0 - 2.5, a1 - 2.5 - a) / tip)) ** 2))
        rows.append([p + out * (.026 * squeeze * f * math.cos(q)) + Z * (.011 * f * math.sin(q)) for q in np.linspace(0, math.tau, 14, endpoint=False)])
    loft(bm, rows, DARK)

def dress(bm, K, R, face, spots, lift=0.0, squeeze=1.0):
    """spots: (angle, half its width in degrees, picture on the slope, the picture on the flat part)."""
    for a, half, top, flat in spots:
        w, h, at = top_at(K, R, face, a - half, a + half, .352, .8013, .583, .9724, lift, squeeze)
        framed(bm, at, w, h, top)
        w, h, at = top_at(K, R, face, a - half * .86, a + half * .86, .086, .7543, .282, .7641, lift, squeeze)
        framed(bm, at, w, h, flat)
    for (a, ha, *_), (b, hb, *_) in zip(spots, spots[1:]):       # between two screens: switches on the slope, turning controls on the flat
        w, h, at = top_at(K, R, face, a + ha, b - hb, .352, .8013, .583, .9724, lift, squeeze)
        for k in range(6):
            button(bm, spot(at, w / 2, h * (.10 + .16 * k), .0002), .0058, (LIT, PALE, PALE, PALE, BRONZE, LIT)[(k + int(a > -20)) % 6])
        w, h, at = top_at(K, R, face, a + ha * .86, b - hb * .86, .086, .7543, .282, .7641, lift, squeeze)
        for k in range(2):
            rocker(bm, spot(at, w * (.34 + .32 * k), h * .24, 0), k == 0)
            knob(bm, spot(at, w / 2, h * (.55 + .30 * k), 0) @ Matrix.Rotation(.9 - 1.5 * k, 4, "Z"), .0135)

duty_kit.use(globals())
UP = Vector((0, -12.9, DECK_Z))                  # upper control: two people side by side, the whole core in front of them
bm = bmesh.new()
desk(bm, UP, 2.55, 90, -34, 34, .28, n=29, sectors=5)
dress(bm, UP, 2.55, 90, [(-26, 5.9, 2, 12), (-13, 5.9, 7, 13), (0, 5.9, 1, 12), (13, 5.9, 3, 13), (26, 5.9, 6, 12)], .28)
duty_kit.armour(bm, UP, 2.55, 90, -34, 34, .28)
finish(bm, "Console_Control")
STAND_UP = [UP + Vector((math.cos(math.radians(90 + a)), math.sin(math.radians(90 + a)), 0)) * 2.26 for a in (-17, 17)]
OFF = Vector((-3.0, -7.9, 0))                    # lower desk beside the nose: local readings
bm = bmesh.new()
desk(bm, OFF, .62, 90, -40, 40, .16, n=25)
dress(bm, OFF, .62, 90, [(-19.5, 14.5, 4, 12), (19.5, 14.5, 8, 13)], .16)
duty_kit.armour(bm, OFF, .62, 90, -40, 40, .16)
finish(bm, "Console_Local")

WHEEL = Vector((-4.45, -6.6, 1.12))              # the shut-off: a wheel anyone can turn, working the shield plates by shaft and cable alone
FACE = WHEEL + Vector((0, -.215, 0))
bm = bmesh.new()
sup = lambda t, e: (math.copysign(abs(math.cos(t)) ** e, math.cos(t)), math.copysign(abs(math.sin(t)) ** e, math.sin(t)))     # noqa: E731
loop_ = lambda z, a, c, y=0.0, e=.40: [Vector((WHEEL.x + p * a, WHEEL.y + y + q * c, z)) for p, q in (sup(t, e) for t in np.linspace(0, math.tau, 64, endpoint=False))]     # noqa: E731
loft(bm, [loop_(0, .30, .30), loop_(.018, .30, .30), loop_(.024, .294, .294)], SHADE)
loft(bm, [loop_(.024, .235, .215), loop_(.05, .23, .21), loop_(.09, .20, .175), loop_(.30, .185, .155), loop_(.70, .185, .155), loop_(.80, .21, .175), loop_(.86, .245, .195), loop_(.875, .25, .20), loop_(1.36, .25, .20), loop_(1.39, .243, .193), loop_(1.40, .23, .18)], PEARL)
loft(bm, [loop_(.44, .190, .160), loop_(.442, .192, .162), loop_(.598, .192, .162), loop_(.60, .190, .160)], BLUE)
for z in (.432, .608):
    loft(bm, [loop_(z - .008, .188, .158), loop_(z - .006, .194, .164), loop_(z + .006, .194, .164), loop_(z + .008, .188, .158)], BRONZE)
for x in (-.245, .245):
    for y in (-.245, .245):
        bolt(bm, Matrix.Translation(WHEEL + Vector((x, y, -1.12 + .024))), .018)
dial = frame_at(WHEEL + Vector((0, -.200, 0)), X, Z)
revolve(bm, [(.225, -.03), (.225, .010), (.218, .016), (.206, .016), (.203, .008), (.10, .008)], [BRONZE] * 4 + [DARK], dial, 72, closed=False)
dial_face(bm, dial, .200, "wheel", .0105)
revolve(bm, [(.085, .0), (.085, .045), (.078, .055), (.052, .058), (.050, .075), (.036, .078), (.036, .10)], [SHADE, SHADE, SHADE, BRONZE, BRONZE, BRONZE], dial, 48, closed=False)
for k in range(6):
    bolt(bm, dial @ Matrix.Rotation(math.tau * k / 6, 4, "Z") @ Matrix.Translation((.067, 0, .056)), .008, False)
top = Matrix.Translation(WHEEL + Vector((0, .0, .28)))
framed(bm, flat_at(top @ Matrix.Translation((-.15, -.075, .0))), .30, .15, 3, r=.012, rim=.010, high=.008, bend=1)
m = frame_at(WHEEL + Vector((0, -.1572, -.80)), X, Z)
label(bm, m, .13, "notice")
gear = WHEEL + Vector((0, .20, .02))             # gearbox behind, and the cable in its pipe down to the machine
block(bm, gear + Vector((0, .05, 0)), (.26, .16, .30), SHADE, .025, 2)
for x in (-.095, .095):
    for z in (-.115, .115):
        bolt(bm, frame_at(gear + Vector((x, .13, z)), -X, Z), .010)
cable = fillet([gear + Vector((0, .05, -.13)), gear + Vector((0, .05, -1.02)), Vector((-4.45, R0 - 2.55, .12)), Vector((-1.2, R0 - 2.55, .12)), Vector((-.30, R0 - 2.75, .12)), Vector((-.30, R0 - 2.75, 2.35)), Vector((-.42, R0 - 3.02, 2.52))], .16, 8)
sweep(bm, cable, .030, BRONZE, 20)
for p, d in ((gear + Vector((0, .05, -.17)), Z), (Vector((-4.45, -6.0, .12)), Y), (Vector((-3.4, R0 - 2.55, .12)), X), (Vector((-2.0, R0 - 2.55, .12)), X), (Vector((-.30, R0 - 2.75, .5)), Z), (Vector((-.30, R0 - 2.75, 1.9)), Z)):
    collar(bm, p, d, .030, SHADE, .060, .010, 24)
for x, y in ((-4.45, -6.0), (-3.4, R0 - 2.55), (-2.0, R0 - 2.55)):
    block(bm, (x, y, .045), (.10, .10, .09), SHADE, .008)
finish(bm, "ShutOff_Post")
p = pivot("ShutOff_Wheel", WHEEL + Vector((0, -.34, 0)))
b = bmesh.new()
loft(b, [[LOCAL @ Vector(((.255 + .0175 * math.cos(q)) * math.cos(t), (.255 + .0175 * math.cos(q)) * math.sin(t), (.0175 - .0022 * (k % 4 < 2)) * math.sin(q))) for q in np.linspace(0, math.tau, 12, endpoint=False)] for k, t in enumerate(np.linspace(0, math.tau, 80, endpoint=False))], HEAT, ring=True)
for a in (90, 210, 330):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    sweep(b, smooth([Vector((r * c, y, r * s)) for r, y in ((.03, .042), (.09, .034), (.17, .012), (.243, 0))], 5), lambda t: .015 - .004 * math.sin(math.pi * t), BRONZE, 14)
revolve(b, [(.036, .062), (.055, .062), (.058, .058), (.058, .020), (.050, .008), (.030, .003), (.028, .000), (0, .000)], BRONZE, LOCAL, 40, closed=False)
bolt(b, LOCAL @ Matrix.Translation((0, 0, .0)) @ Matrix.Rotation(math.pi, 4, "X"), .016, False)
block(b, LOCAL @ Matrix.Translation((0, -.17, .088)) @ Matrix.Rotation(0, 4, "Z"), (.010, .075, .005), LIT, .001)      # the pointer on the dial
tube(b, LOCAL @ Vector((0, -.135, .088)), LOCAL @ Vector((0, -.05, .05)), .004, .006, SHADE, 10)
finish(b, "ShutOff_Wheel_Rim", p)
clip("Core_Shutdown", p, "rotation_euler", [(1, (0, 0, 0)), (60, turn_y(-540)), (150, turn_y(-540))])

# ================================================================ heat, power and coolant
bm = bmesh.new()
HX, HZ, HR = 2.30, 11.72, .25
# heat: lagged ducts from the coils, along the ceiling and aft to the radiators on the hull. This is the port side; the starboard one is its mirror image
for i, r in enumerate(RINGS):
    th = math.radians(67.5)
    a, d = Vector((5.02 * math.cos(th), r, AXIS + 5.02 * math.sin(th))), Vector((math.cos(th), 0, math.sin(th)))
    m = along(a, d)
    revolve(bm, [(.40, -.10), (.40, .02), (.385, .035), (.31, .045), (.285, .07), (.28, .12)], [BRONZE] * 5, m, 48, closed=False)
    for k in range(12):
        bolt(bm, m @ Matrix.Rotation(math.tau * k / 12, 4, "Z") @ Matrix.Translation((.355, 0, .038)), .015, False)
    p1 = a + d * .10
    if i == 0:
        path = fillet([p1, a + d * .62, Vector((HX, r + .30, HZ)), Vector((HX, HALF_L + .02, HZ))], .55, 10)
    else:
        path = fillet([p1, a + d * .55, Vector((HX, r + .10, HZ - .10))], .5, 8)
    sweep(bm, path, HR, HEAT, 26)
    flange(bm, a + d * .30, d, HR, SHADE, 10, 26)
for y in np.arange(R0 + 1.4, HALF_L - .2, 1.52):       # bands round the lagging, and flanges where the lengths meet
    collar(bm, (HX, y, HZ), Y, HR, SHADE, .045, .006, 26)
flange(bm, (HX, 2.0, HZ), Y, HR, SHADE, 10, 26)
collar(bm, (HX, HALF_L - .04, HZ), Y, HR, BRONZE, .08, .09, 26)
collar(bm, (HX, R1 + .06, HZ), Y, HR, SHADE, .62, .012, 26)
for y in FRAMES[4:]:                         # hung from the frames
    if y < 12:
        collar(bm, (HX, y, HZ), Y, HR, SHADE, .07, .020, 40)
        for x in (-.14, .14):
            tube(bm, (HX + x, y, HZ + .20), (HX + x, y, 12.45), .014, .014, SHADE, 12)
# power: from each coil out to a rack under the gallery, then aft to the engines in the arms
for i, r in enumerate(RINGS):
    th = math.radians(-22.5)
    box_ = Matrix.Translation((0, r, AXIS)) @ on_core(22.5, 4.99)
    block(bm, box_ @ Matrix.Translation((0, 0, .09)), (.34, .88, .26), SHADE, .03, 2)
    block(bm, box_ @ Matrix.Translation((0, 0, .225)), (.28, .80, .02), PEARL, .008)
    X_ = 8.42 if i == 0 else 8.04
    for q in (-1, 0, 1):
        z = 3.50 + q * .17
        a = box_ @ Vector((0, 0, .20))
        a = Vector((a.x, r + q * .22, a.z))
        d = Vector((math.cos(th), 0, math.sin(th)))
        sweep(bm, fillet([a, a + d * .30, Vector((abs(a.x) + .75, a.y, z)), Vector((X_, a.y, z)), Vector((X_, HALF_L + .02, z))], .20, 5), .045, BRONZE, 12)
        revolve(bm, [(.075, 0), (.075, .035), (.068, .045), (.058, .048), (.056, .085), (.046, .092)], SHADE, along(a + d * .035, d), 24, closed=False)
        for y in np.arange(a.y + 1.1, HALF_L - .3, 2.4):
            collar(bm, (X_, y, z), Y, .045, SHADE, .11, .009, 12)
        collar(bm, (X_, HALF_L - .035, z), Y, .045, SHADE, .06, .035, 24)
for y in np.arange(R0 + 1.35, 12, 1.525):    # ladder rack: two hangers and a rung under each line
    for X_, start in ((8.42, R0), (8.04, R1)):
        if y > start + .5:
            block(bm, ((X_ + .072), y, 3.86), (.018, .045, 1.10), SHADE, 0)
            for q in (-1, 0, 1):
                block(bm, ((X_ - .005), y, 3.50 + q * .17 - .054), (.16, .040, .014), SHADE, 0)
                block(bm, (X_, y, 3.50 + q * .17 + .010), (.104, .028, .090), DARK, 0)
heat = finish(bm, "HeatAndPower")
instance(heat, "HeatAndPower_S").scale = (-1, 1, 1)
bm = bmesh.new()
for s in (1, -1):
    for y in (.6, 5.2, 10.0):
        wrap(bm, frame_at(Vector((s * HX, y, HZ)), Vector((-s * .35, 0, -1)), Vector((-1, 0, s * .35))), HR + .0025, 26, .70, "heat", 8)
    for r in RINGS:
        label(bm, Matrix.Translation((0, r, AXIS)) @ on_core(22.5 if s > 0 else 157.5, 5.2255) @ Matrix.Translation((0, .28, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), .13, "bolt")
finish(bm, "HeatLabels", recalc=False)

MAIN = Vector((7.50, 0, 2.95))                   # coolant, port side: tanks, a pump and blue pipes to the coils
TANKS = (.88, 2.18, 3.92)
bm = bmesh.new()
revolve(bm, [(0, .24), (.30, .25), (.47, .29), (.56, .36), (.60, .45), (.605, .52), (.605, 1.86), (.60, 1.93), (.56, 2.02), (.47, 2.09), (.30, 2.13), (0, 2.14)], PEARL, Matrix(), 60, closed=False)
for z in (.52, 1.86):                            # seams, hoops and the blue band
    revolve(bm, [(.60, z - .022), (.612, z - .020), (.614, z - .016), (.614, z + .016), (.612, z + .020), (.60, z + .022)], SHADE, Matrix(), 60, closed=False)
revolve(bm, [(.600, .82), (.608, .82), (.609, .822), (.609, 1.118), (.608, 1.12), (.600, 1.12)], BLUE, Matrix(), 60, closed=False)
for z in (.805, 1.135):
    revolve(bm, [(.60, z - .012), (.614, z - .012), (.617, z - .009), (.617, z + .009), (.614, z + .012), (.60, z + .012)], BRONZE, Matrix(), 60, closed=False)
for k in range(4):                               # legs on feet
    t = Matrix.Rotation(math.radians(45 + 90 * k), 4, "Z")
    block(bm, t @ Matrix.Translation((.52, 0, .23)), (.09, .10, .46), SHADE, .010)
    block(bm, t @ Matrix.Translation((.52, 0, .010)), (.17, .19, .020), SHADE, .004)
    for q in (-.065, .065):
        bolt(bm, t @ Matrix.Translation((.52 + .035, q, .020)), .012, False)
        bolt(bm, t @ Matrix.Translation((.52 - .035, q, .020)), .012, False)
revolve(bm, [(.19, 2.10), (.19, 2.165), (.183, 2.175), (.10, 2.178), (.09, 2.20), (.085, 2.24)], [SHADE, SHADE, SHADE, BLUE, BLUE], Matrix(), 40, closed=False)
for k in range(10):
    bolt(bm, Matrix.Rotation(math.tau * k / 10, 4, "Z") @ Matrix.Translation((.150, 0, 2.176)), .012, False)
g = frame_at(Vector((-.606, 0, 1.48)), -Y, Z)      # sight glass: a lit column between two cocks, with its scale
block(bm, g @ Matrix.Translation((0, 0, .010)), (.20, .58, .022), DARK, .006)
label(bm, g @ Matrix.Translation((-.055, 0, .0195)), .066, "scale", .46)
tube(bm, g @ Vector((.035, -.23, .050)), g @ Vector((.035, .23, .050)), .018, .018, TUBE, 20)
tube(bm, g @ Vector((.035, -.23, .050)), g @ Vector((.035, .08, .050)), .012, .012, FIELD, 16)
for y in (-.235, .235):
    block(bm, g @ Matrix.Translation((.035, y, .034)), (.052, .052, .066), BRONZE, .010, 2)
    tube(bm, g @ Vector((.055, y, .045)), g @ Vector((.095, y, .045)), .006, .006, SHADE, 10)
    ball(bm, g @ Matrix.Translation((.098, y, .045)), (.011, .011, .011), DARK, 12)
label(bm, frame_at(Vector((-.6092, 0, .97)), -Y, Z), .24, "ring", .24)
finish_tank = finish(bm, "CoolantTank_1", loc=(MAIN.x, TANKS[0], 0))
for k, y in enumerate(TANKS[1:], 2):
    instance(finish_tank, f"CoolantTank_{k}", (MAIN.x, y, 0))
bm = bmesh.new()
for y in TANKS:
    c = Vector((MAIN.x, y, 0))
    sweep(bm, [c + Z * 2.22, c + Z * 2.95], .070, BLUE, 28)
    flange(bm, c + Z * 2.30, Z, .070, SHADE, 8, 20, .7)
    valve(bm, c + Z * 2.56, Z, -X, .070, BLUE)
    collar(bm, c + Z * 2.95, Y, .115, BLUE, .24, .012, 40)
PUMP = Vector((7.42, 5.28, .74))
a0, a1 = Vector((5.075 * math.cos(math.radians(-37.5)), 0, AXIS + 5.075 * math.sin(math.radians(-37.5)))), Vector((math.cos(math.radians(-37.5)), 0, math.sin(math.radians(-37.5))))
Y0 = R0 + 2.05
path = [a0 + a1 * .05 + Y * R0, a0 + a1 * .42 + Y * R0, Vector((4.72, R0 + .30, 2.24)), Vector((4.72, Y0, 2.24)), Vector((4.72, Y0, MAIN.z)), Vector((MAIN.x, Y0, MAIN.z)), Vector((MAIN.x, R1 + .55, MAIN.z)), Vector((5.35, R1 + .55, MAIN.z)), Vector((4.90, R1 + .30, 2.32)), a0 + a1 * .42 + Y * R1, a0 + a1 * .05 + Y * R1]
sweep(bm, fillet(path, .26, 6), .115, BLUE, 24)
for r in RINGS:                                  # where the coolant enters a coil
    m = along(a0 + Y * r, a1)
    revolve(bm, [(.26, -.10), (.26, .015), (.25, .028), (.165, .036), (.14, .06), (.135, .12), (.115, .13)], BRONZE, m, 44, closed=False)
    for k in range(10):
        bolt(bm, m @ Matrix.Rotation(math.tau * k / 10, 4, "Z") @ Matrix.Translation((.215, 0, .032)), .012, False)
for p, d in ((Vector((5.9, Y0, MAIN.z)), X), (Vector((MAIN.x, 3.05, MAIN.z)), Y), (Vector((MAIN.x, 6.35, MAIN.z)), Y), (Vector((6.4, R1 + .55, MAIN.z)), X)):
    flange(bm, p, d, .115, SHADE, 8, 22, .8)
valve(bm, Vector((MAIN.x, 7.15, MAIN.z)), Y, -X, .115, BLUE)
for y in (.10, 3.05 + .45, 6.65):                # hung from the gallery's joists
    collar(bm, (MAIN.x, y, MAIN.z), Y, .115, SHADE, .06, .012, 32)
    for x in (-.10, .10):
        tube(bm, (MAIN.x + x, y, MAIN.z + .08), (MAIN.x + x, y, DECK_Z - .20), .009, .009, SHADE, 10)
    block(bm, (MAIN.x, y, DECK_Z - .215), (.34, .07, .02), SHADE, .003)
for y in (1.52, 4.45):
    wrap(bm, frame_at(Vector((MAIN.x, y, MAIN.z)), Vector((-1, 0, -.35)), Vector((-.35, 0, 1))), .1175, 38, .42, "flow", 8)
wrap(bm, frame_at(Vector((6.55, Y0, MAIN.z)), Vector((0, -1, -.35)), Vector((0, -.35, 1))), .1175, 38, .42, "flow", 8)
finish(bm, "Coolant")
bm = bmesh.new()                                 # the pump on its skid: intake with a guarded wheel, casing, motor
block(bm, (PUMP.x + .03, PUMP.y, .06), (1.10, .84, .12), SHADE, .012, 2)
for x in (-.43, .49):
    for y in (-.36, .36):
        bolt(bm, Matrix.Translation((PUMP.x + x, PUMP.y + y, .12)), .018)
xm = Matrix.Translation(PUMP) @ Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))      # Z of this frame runs along +X
revolve(bm, [(.300, -.455), (.340, -.455), (.350, -.445), (.350, -.405), (.340, -.395), (.375, -.380), (.41, -.33), (.415, -.27), (.415, -.16), (.40, -.10), (.355, -.065), (.27, -.05), (.24, -.03), (.235, .0), (.25, .012), (.25, .04), (.235, .05), (.235, .06)], [SHADE] * 5 + [PEARL] * 8 + [SHADE] * 4, xm, 60, closed=False)
revolve(bm, [(.300, -.455), (.292, -.44), (.290, -.32), (0, -.32)], DARK, xm, 60, closed=False)
for k in range(12):
    bolt(bm, xm @ Matrix.Rotation(math.tau * k / 12, 4, "Z") @ Matrix.Translation((.322, 0, -.455)) @ Matrix.Rotation(math.pi, 4, "X"), .012, False)
revolve(bm, [(.19, .05), (.19, .43), (.18, .455), (.12, .46), (0, .46)], SHADE, xm, 48, closed=False)
for k in range(24):                              # cooling ribs of the motor
    t = math.tau * k / 24
    if abs(math.degrees(t) - 180) > 24:
        block(bm, xm @ Matrix.Rotation(t, 4, "Z") @ Matrix.Translation((.205, 0, .24)), (.045, .007, .34), SHADE, .002)
for x, w in ((-.22, .40), (.27, .30)):
    block(bm, (PUMP.x + x, PUMP.y, .27), (.12, w, .32), SHADE, .012, 2)
block(bm, (PUMP.x + .26, PUMP.y - .0, PUMP.z + .235), (.20, .17, .10), DARK, .012, 2)
label(bm, Matrix.Translation((PUMP.x + .26, PUMP.y, PUMP.z + .285)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), .09, "hand")
sweep(bm, fillet([(PUMP.x + .36, PUMP.y, PUMP.z + .235), (PUMP.x + .52, PUMP.y, PUMP.z + .235), (PUMP.x + .52, PUMP.y, .06)], .08), .016, DARK, 12)
sweep(bm, fillet([(PUMP.x - .22, PUMP.y, PUMP.z + .34), (PUMP.x - .22, PUMP.y, 1.75), (MAIN.x, PUMP.y, 2.05), (MAIN.x, PUMP.y, MAIN.z)], .16, 8), .095, BLUE, 30)
flange(bm, (PUMP.x - .22, PUMP.y, PUMP.z + .50), Z, .095, SHADE, 8, 22, .8)
collar(bm, (MAIN.x, PUMP.y, MAIN.z), Y, .115, BLUE, .28, .012, 40)
valve(bm, (PUMP.x - .22, PUMP.y, 1.52), Z, -X, .095, BLUE)
finish(bm, "Pump")
pump = pivot("Pump_Wheel", PUMP - X * .44)
b = bmesh.new()                                  # the wheel seen through the intake
xl = Matrix(((0, 0, 1, 0), (0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))
revolve(b, [(.010, -.045), (.040, -.035), (.065, -.010), (.075, .030), (.075, .085)], BRONZE, xl, 40, closed=False)
for k in range(7):
    rows = []
    for r in np.linspace(.070, .270, 7):
        a = math.tau * k / 7 + (r - .07) * 2.4
        tw = math.radians(28 + 26 * (r - .07) / .2)
        c = Vector((r * math.cos(a), r * math.sin(a), .045))
        t = Vector((-math.sin(a), math.cos(a), 0)) * math.sin(tw) + Vector((0, 0, 1)) * math.cos(tw)
        o = t.cross(Vector((math.cos(a), math.sin(a), 0)))
        rows.append([xl @ (c + t * (.055 * u) + o * (.005 * v)) for u, v in ((-1, 0), (-.6, 1), (.4, 1), (1, 0), (.4, -1), (-.6, -1))])
    loft(b, rows, BRONZE)
finish(b, "Pump_Wheel_Disc", pump)
clip("Core_Idle", pump, "rotation_euler", [(1, (0, 0, 0)), (121, (math.radians(360), 0, 0))], linear=True)
bm = bmesh.new()                                 # guard over the intake
for r in (.075, .15, .225, .285):
    loft(bm, [[xm @ Vector(((r + .0035 * math.cos(q)) * math.cos(t), (r + .0035 * math.cos(q)) * math.sin(t), -.500 + .0035 * math.sin(q))) for q in np.linspace(0, math.tau, 6, endpoint=False)] for t in np.linspace(0, math.tau, 48, endpoint=False)], SHADE, ring=True)
for k in range(6):
    c, s = math.cos(math.tau * k / 6), math.sin(math.tau * k / 6)
    sweep(bm, fillet([xm @ Vector((r * c, r * s, z)) for r, z in ((.075, -.505), (.292, -.505), (.312, -.455))], .02, 3), .004, SHADE, 8)
finish(bm, "PumpGuard")

# ================================================================ power cabinet, port side aft of the pump
bm = bmesh.new()
C0 = Vector((7.10, 7.62, 0))                     # its face and middle
face = lambda y, z: frame_at(Vector((C0.x, y, z)), -Y, Z)     # noqa: E731
block(bm, (C0.x + .36, C0.y, .05), (.62, 2.36, .10), DARK, .006)
loft(bm, [[Vector((x, y, z)) for x, z in ((C0.x, .10), (C0.x + .55, .10), (C0.x + .80, .60), (C0.x + .92, 2.10), (C0.x, 2.10))] for y in (C0.y - 1.20, C0.y + 1.20)], PEARL)
soften(bm, .012, 2)
mark(bm)
for k in range(3):
    y0 = C0.y + 1.19 - .795 * k
    at = flat_at(face(y0 - .005, .13))
    hatch(bm, at, .78, 1.93, PALE if k != 1 else BLUE, .014)
    f = face(y0 - .395, 1.72) @ Matrix.Translation((0, 0, .014))
    if k == 1:
        framed(bm, flat_at(f @ Matrix.Translation((-.27, -.13, 0))), .54, .257, 6, r=.012, rim=.010, high=.008, bend=1)
        for j in range(6):
            rocker(bm, f @ Matrix.Translation((-.20 + .08 * j, -.24, 0)), j != 4)
        label(bm, f @ Matrix.Translation((0, -.42, 0)), .16, "bolt")
    else:
        vent(bm, flat_at(f @ Matrix.Translation((-.24, -.07, 0))), .48, .20, 6)
        vent(bm, flat_at(f @ Matrix.Translation((-.24, -1.42, 0))), .48, .20, 6)
        label(bm, f @ Matrix.Translation((0, -.24, 0)), .24, f"tag{k + 3}")
for q in (-.6, 0, .6):
    y = C0.y + q
    sweep(bm, fillet([(C0.x + .45, y, 2.08), (C0.x + .45, y, 2.55), (8.04, y, 2.75), (8.04, y, 3.33 - .05)], .14, 7), .038, BRONZE, 18)
    revolve(bm, [(.07, 0), (.07, .03), (.06, .04), (.045, .05)], SHADE, Matrix.Translation((C0.x + .45, y, 2.10)), 24, closed=False)
    collar(bm, (8.04, y, 3.16), Z, .038, SHADE, .10, .012, 20)
finish(bm, "PowerCabinet")

# ================================================================ workshop, starboard side
BX, BY, BL = -7.72, -1.42, 3.10                  # bench: middle and length
bm = bmesh.new()
loft(bm, [[Vector((BX + x, y, .905 + z)) for x, z in ((-.40, 0), (.36, 0), (.385, .008), (.40, .022), (.40, .034), (.385, .048), (.36, .055), (-.40, .055))] for y in (BY - BL / 2, BY + BL / 2)], EDGE)
for y in (BY - BL / 2 - .010, BY + BL / 2 + .010):
    block(bm, (BX, y, .932), (.80, .024, .062), BRONZE, .005)
block(bm, (BX - .36, BY, 1.01), (.024, BL, .10), PALE, .004)      # splash board
for y in (BY - BL / 2 + .06, BY + .42, BY + BL / 2 - .06):       # legs and rails
    block(bm, (BX + .33, y, .45), (.06, .06, .90), SHADE, .006, 2)
    block(bm, (BX + .02, y, .86), (.62, .05, .07), SHADE, .005)
    block(bm, (BX + .33, y, .010), (.12, .12, .020), SHADE, .003)
block(bm, (BX + .33, BY, .14), (.05, BL - .14, .06), SHADE, .005)
block(bm, (BX + .06, BY - .55, .55), (.58, 1.80, .62), PEARL, .010, 2)      # drawers
for i in range(3):
    for j, (z, h) in enumerate(((.76, .16), (.565, .20), (.345, .20))):
        y = BY - 1.13 + .58 * i
        f = frame_at(Vector((BX + .35, y, z)), Y, Z)
        sheet(bm, flat_at(f @ Matrix.Translation((-.28, -h / 2, 0))), .56, h, PALE, .016, .014, .004, -.005)
        g = f @ Matrix.Translation((0, h * .16, .016))
        sweep(bm, fillet([g @ Vector(p) for p in ((-.12, 0, -.002), (-.12, 0, .028), (.12, 0, .028), (.12, 0, -.002))], .014, 4), .0065, BRONZE, 12)
        label(bm, f @ Matrix.Translation((.20, h * .20, .016)), .075, f"tag{(i * 3 + j) % 8}")
block(bm, (BX + .05, BY + .98, .16), (.60, .98, .022), SHADE, .004)      # open shelf with two bins
for y in (BY + .72, BY + 1.22):
    loft(bm, [[Vector((BX + .05 + x * k, y + q * k, z)) for x, q in (sup(t, .3) for t in np.linspace(0, math.tau, 28, endpoint=False))] for z, k in ((.175, .19), (.18, .195), (.40, .215), (.405, .225), (.42, .225), (.42, .213), (.40, .208), (.19, .185))], BLUE)
top = .960
block(bm, (BX + .10, BY + .75, top + .003), (.50, .90, .006), DARK, .002)      # mat
v = Vector((BX + .22, BY - .02, top))            # a vice: base, two jaws, screw and bar
loft(bm, [[v + Vector((x * a, y * b, z)) for x, y in (sup(t, .35) for t in np.linspace(0, math.tau, 40, endpoint=False))] for z, a, b in ((0, .095, .095), (.016, .095, .095), (.022, .085, .085), (.045, .055, .06), (.075, .055, .06), (.085, .065, .065))], SHADE)
block(bm, v + Vector((-.01, 0, .105)), (.24, .075, .045), SHADE, .008, 2)
for x, w in ((-.055, .060), (.055, .045)):
    block(bm, v + Vector((x, 0, .145)), (w, .13, .095), SHADE, .010, 2)
    block(bm, v + Vector((x + (.034 if x < 0 else -.0265), 0, .172)), (.008, .125, .036), BRONZE, .001)
tube(bm, v + Vector((.07, 0, .11)), v + Vector((.165, 0, .11)), .012, .012, SHADE, 20)
revolve(bm, [(0, 0), (.020, 0), (.022, .004), (.022, .026), (.018, .032), (0, .034)], SHADE, along(v + Vector((.150, 0, .11)), X), 24, closed=False)
tube(bm, v + Vector((.168, -.075, .085)), v + Vector((.168, .085, .138)), .0055, .0055, BRONZE, 12)
for t, y in ((-.075, .085), (.085, .138)):
    ball(bm, v + Vector((.168, t, y)), (.010, .010, .010), BRONZE, 12)
c = Matrix.Translation((BX + .06, BY + .72, top + .006))      # a spare winding, opened for repair
revolve(bm, [(.112, 0), (.180, 0), (.184, .004), (.184, .010), (.176, .014), (.116, .014), (.108, .010), (.108, .004)], SHADE, c, 48)
revolve(bm, [(.112, .078), (.180, .078), (.184, .082), (.184, .088), (.176, .092), (.116, .092), (.108, .088), (.108, .082)], SHADE, c, 48)
prof = [(.118, .014)]
for k in range(8):
    prof += [(.160, .0145 + .0079 * k), (.1645, .0184 + .0079 * k), (.160, .0222 + .0079 * k)]
revolve(bm, prof + [(.118, .078)], [DARK] + [COPPER] * (len(prof) - 1) + [DARK], c, 48)
end_ = c @ Vector((.160, .02, .05))
sweep(bm, smooth([end_, end_ + Vector((.05, .05, .005)), end_ + Vector((.09, .14, -.030)), end_ + Vector((.03, .22, -.050)), end_ + Vector((-.06, .20, -.050))], 6), .0036, COPPER, 10)
m = Matrix.Translation((BX + .14, BY + 1.22, top)) @ Matrix.Rotation(.35, 4, "Z")      # meter, with its probe
block(bm, m @ Matrix.Translation((0, 0, .022)), (.12, .22, .044), DARK, .014, 3)
framed(bm, flat_at(m @ Matrix.Translation((-.047, .015, .044))), .094, .072, 14, r=.006, rim=.004, high=.003, bend=1, crop=(0, .25, .62, 1))
knob(bm, m @ Matrix.Translation((0, -.040, .044)), .016, .012)
for x in (-.034, .034):
    button(bm, m @ Matrix.Translation((x, -.082, .044)), .007, BRONZE if x < 0 else HEAT)
sweep(bm, smooth([m @ Vector(p) for p in ((.034, -.11, .02), (.05, -.16, .004), (.13, -.16, .004), (.17, -.05, .004), (.14, .02, .008))], 7), .0028, HEAT, 8)
tube(bm, m @ Vector((.14, .02, .008)), m @ Vector((.11, .13, .008)), .007, .006, HEAT, 14)
tube(bm, m @ Vector((.11, .13, .008)), m @ Vector((.10, .175, .008)), .002, .0008, BRONZE, 8)
tray = Matrix.Translation((BX - .18, BY - .55, top))      # parts trays: bolts, washers
for k in range(4):
    t = tray @ Matrix.Translation((0, .155 * k, 0))
    loft(bm, [[t @ Vector((x * a, y * a * .75, z)) for x, y in (sup(q, .25) for q in np.linspace(0, math.tau, 20, endpoint=False))] for z, a in ((0, .082), (.002, .086), (.045, .092), (.048, .092), (.048, .089), (.010, .083))], (PALE, BLUE)[k % 2])
    for j in range(9):
        q = t @ Matrix.Translation((random.uniform(-.055, .055), random.uniform(-.038, .038), .012)) @ Matrix.Rotation(random.uniform(0, 3), 4, "Z") @ Matrix.Rotation(1.45, 4, "X")
        if k % 2:
            revolve(bm, [(.006, 0), (.012, 0), (.012, .002), (.006, .002)], BRONZE, q, 14)
        else:
            bolt(bm, q, .0075, False)
            tube(bm, q @ Vector((0, 0, -.026)), q @ Vector((0, 0, 0)), .0042, .0042, SHADE, 10)
lampf = Vector((BX - .27, BY - 1.28, top))        # work lamp on two arms
revolve(bm, [(.075, 0), (.075, .012), (.068, .020), (.022, .026), (.018, .05), (0, .05)], DARK, Matrix.Translation(lampf), 40, closed=False)
j0, j1, j2 = lampf + Z * .045, lampf + Vector((-.02, .10, .40)), lampf + Vector((.22, .30, .58))
for p, q in ((j0, j1), (j1, j2)):
    for o in (-.012, .012):
        w = (q - p).cross(Z).normalized() * o
        tube(bm, p + w, q + w, .0045, .0045, SHADE, 12)
for p in (j0, j1, j2):
    d = (j2 - j1).cross(Z).normalized()
    tube(bm, p - d * .020, p + d * .020, .013, .013, BRONZE, 20)
hd = frame_at(j2 + Vector((.05, .02, -.05)), Vector((1, .2, -.25)), Vector((.2, -1, .1)))
sheet(bm, flat_at(hd @ Matrix.Translation((-.10, -.035, 0))), .20, .07, PALE, .010, .030, .005, -.018)
sheet(bm, flat_at(hd @ Matrix.Translation((-.085, -.024, .0))), .17, .048, LIT, .0125, .022, .001, .005)
finish(bm, "Workbench")

b0 = Vector((0, BY - .02, 0))                    # tool board on the wall panels: every tool has its place and its hook
bm = bmesh.new()
board = lambda u, v, l: Vector((-8.52 + .02 * v + l, b0.y - 1.18 + u, 1.20 + v))     # noqa: E731
sheet(bm, board, 2.36, 1.00, SHADE, .018, .03, .004, -.012)
sheet(bm, part(board, .025, .025), 2.31, .95, BLUE, .024, .02, .003, .01)
for u in (.10, 2.26):
    for v in (.10, .90):
        a = board(u, v, 0)
        tube(bm, a - X * .50, a, .018, .018, SHADE, 14)
        fastener(bm, spot(board, u, v, .024), .009)
hang = lambda u, v: spot(board, u, v, .024)     # noqa: E731


def peg(bm, m):
    tube(bm, m @ Vector((0, 0, -.002)), m @ Vector((0, 0, .026)), .0035, .0035, BRONZE, 10)
    ball(bm, m @ Matrix.Translation((0, 0, .027)), (.0055, .0055, .004), BRONZE, 8)


def spanner(bm, m, l):
    """Ring at the top, jaw at the foot. m: the hook it hangs on; it hangs down -Y."""
    w = .05 + l * .16
    r = w * .42
    revolve(bm, [(r * .62, -.005), (r, -.005), (r * 1.04, -.002), (r * 1.04, .002), (r, .005), (r * .62, .005)], SHADE, m @ Matrix.Translation((0, -r * .55, .012)), 28)
    sec = lambda y, a, t: [m @ Vector((x * a, y, .012 + z * t)) for x, z in ((-1, -.6), (-.7, -1), (.7, -1), (1, -.6), (1, .6), (.7, 1), (-.7, 1), (-1, .6))]     # noqa: E731
    loft(bm, [sec(-r * 1.45, w * .20, .004), sec(-r * 2.0, w * .155, .0036), sec(-l * .5, w * .14, .0034), sec(-l + w * .3, w * .17, .0038), sec(-l + w * .12, w * .30, .0048)], SHADE)
    jaw = [(-.28, .20), (-.46, 0), (-.46, -.24), (-.30, -.52), (-.20, -.50), (-.21, -.16), (-.10, -.06), (.10, -.06), (.21, -.16), (.20, -.50), (.30, -.52), (.46, -.24), (.46, 0), (.28, .20)]
    loft(bm, [[m @ Vector((x * w, -l + y * w, .012 + z)) for x, y in jaw] for z in (-.0055, .0055)], SHADE)


def handle(bm, m, l, r, mat):
    """A fluted grip along -Y from m."""
    n = 20
    rows = [[m @ Vector(((q * r - .0012 * (k % 4 < 2) * f) * math.cos(math.tau * k / n), -y * l, (q * r - .0012 * (k % 4 < 2) * f) * math.sin(math.tau * k / n))) for k in range(n)] for y, q, f in ((0, .30, 0), (.02, .66, 0), (.07, .90, 1), (.35, 1.0, 1), (.70, .84, 1), (.90, .96, 1), (.97, .80, 0), (1, .5, 0))]
    loft(bm, rows, mat)


for k, l in enumerate((.30, .27, .24, .215, .19, .17)):
    m = hang(.14 + .115 * k, .86)
    peg(bm, m)
    spanner(bm, m, l)
for k in range(5):                               # screwdrivers in a rack
    m = hang(.92 + .085 * k, .72) @ Matrix.Translation((0, 0, .030))
    handle(bm, m @ Matrix.Translation((0, .125, 0)), .115, .0145, (HEAT, EDGE, BLUE, EDGE, HEAT)[k])
    tube(bm, m @ Vector((0, .012, 0)), m @ Vector((0, -.10 - .012 * k, 0)), .0035, .0030, SHADE, 12)
m = hang(1.09, .725)
block(bm, m @ Matrix.Translation((0, 0, .030)), (.45, .016, .050), SHADE, .004)
m = hang(1.42, .87)                              # hammer
peg(bm, m @ Matrix.Translation((-.030, -.028, 0)))
peg(bm, m @ Matrix.Translation((.030, -.028, 0)))
handle(bm, m @ Matrix.Translation((0, -.05, .030)), .27, .015, EDGE)
revolve(bm, [(0, -.062), (.020, -.062), (.024, -.057), (.024, -.036), (.017, -.026), (.017, .026), (.024, .036), (.024, .057), (.020, .062), (0, .062)], SHADE, m @ Matrix.Translation((0, 0, .030)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 28, closed=False)
block(bm, m @ Matrix.Translation((0, -.025, .030)), (.022, .06, .020), SHADE, .004)
for k in range(3):                               # pliers
    m = hang(1.62 + .11 * k, .84)
    peg(bm, m)
    for s in (1, -1):
        pts = [m @ Vector((s * x, y, .014)) for x, y in ((.004, .012), (.012, -.03), (.022, -.09), (.017, -.155))]
        sweep(bm, smooth(pts, 5), lambda t: .0065 - .001 * t, (HEAT, BLUE, DARK)[k], 12)
        loft(bm, [[m @ Vector((s * x, y, .014 + z)) for x, y in ((0, .0), (.013, .004), (.012, .030), (.003 + .003 * k, .058 - .006 * k), (0, .058 - .006 * k))] for z in (-.005, .005)], SHADE)
    revolve(bm, [(.009, .018), (.009, .021), (.006, .023), (0, .023)], BRONZE, m @ Matrix.Translation((0, .006, 0)), 16, closed=False)
m = hang(2.10, .72)                              # torque wrench, its reading in the grip
peg(bm, m @ Matrix.Translation((0, .150, 0)))
handle(bm, m @ Matrix.Translation((0, -.22, .022)), .17, .017, DARK)
tube(bm, m @ Vector((0, -.225, .022)), m @ Vector((0, .12, .022)), .010, .010, SHADE, 18)
revolve(bm, [(0, -.018), (.024, -.018), (.026, -.015), (.026, .015), (.024, .018), (0, .018)], SHADE, m @ Matrix.Translation((0, .135, .022)), 28, closed=False)
wx_ = part(board, .16, .10)                      # lower row: a long bar, a level, coils of cable
for k in range(2):
    c = hang(.24 + .30 * k, .30) @ Matrix.Translation((0, 0, .020))
    peg(bm, c @ Matrix.Translation((0, .080, -.020)))
    for j in range(5):
        loft(bm, [[c @ Vector(((.075 + .004 * (j % 3) + .0042 * math.cos(q)) * math.cos(t), (.080 + .004 * (j % 3) + .0042 * math.cos(q)) * math.sin(t), -.012 + .007 * j + .0042 * math.sin(q))) for q in np.linspace(0, math.tau, 5, endpoint=False)] for t in np.linspace(0, math.tau, 28, endpoint=False)], (DARK, BLUE)[k], ring=True)
    block(bm, c @ Matrix.Translation((.079, 0, .002)), (.022, .020, .046), BRONZE, .004)
m = hang(1.18, .32)
block(bm, m @ Matrix.Translation((0, 0, .016)), (.62, .055, .024), PALE, .004)
for x in (-.22, 0, .22):
    tube(bm, m @ Vector((x - .028, 0, .030)), m @ Vector((x + .028, 0, .030)), .010, .010, FIELD if x == 0 else TUBE, 16)
for x in (-.27, .27):
    peg(bm, m @ Matrix.Translation((x, -.034, 0)))
for k in range(2):                               # two hand scanners on their chargers
    m = hang(1.74 + .22 * k, .32)
    block(bm, m @ Matrix.Translation((0, -.05, .016)), (.11, .10, .032), DARK, .008, 2)
    block(bm, m @ Matrix.Translation((0, .025, .030)), (.084, .19, .030), PALE, .012, 3)
    framed(bm, flat_at(m @ Matrix.Translation((-.032, .025, .045))), .064, .078, 14, r=.006, rim=.003, high=.002, bend=1, crop=(.55, .0, 1, 1))
    button(bm, m @ Matrix.Translation((0, -.022, .045)), .008, LIT)
finish(bm, "ToolBoard")

RX = -7.36                                       # rack of spare cells: small ones, asleep, a warm guide light above
bm = bmesh.new()
revolve(bm, [(0, -.38), (.20, -.38), (.215, -.365), (.215, -.33), (.205, -.32), (.205, .20), (.215, .21), (.232, .215), (.240, .225), (.240, .285), (.230, .295), (.200, .298), (.195, .290), (.165, .288), (.155, .305), (.090, .312), (0, .312)],
        [SHADE, SHADE, SHADE, SHADE, PEARL, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, DARK, DARK, BLUE, BLUE, BLUE], along((0, 0, 0), X), 56, closed=False)
xr = along((0, 0, 0), X)
for z in (-.18, .06):
    revolve(bm, [(.204, z - .012), (.211, z - .012), (.213, z - .009), (.213, z + .009), (.211, z + .012), (.204, z + .012)], BRONZE, xr, 56, closed=False)
f = frame_at(Vector((.312, 0, 0)), Y, Z)
sweep(bm, fillet([f @ Vector(p) for p in ((-.075, 0, -.004), (-.075, 0, .040), (.075, 0, .040), (.075, 0, -.004))], .018, 5), .0085, BRONZE, 14)
for k in range(8):
    bolt(bm, f @ Matrix.Rotation(math.tau * (k + .5) / 8, 4, "Z") @ Matrix.Translation((.218, 0, -.016)), .009, False)
block(bm, f @ Matrix.Translation((0, .062, .001)), (.040, .010, .006), FIELD, .002)
label(bm, f @ Matrix.Translation((0, -.055, .0005)), .10, "tag5")
wrap(bm, Matrix.Translation((-.06, 0, 0)) @ frame_at(Vector((0, 0, 0)), Y, Z) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .2065, 24, .20, "crate", 8)
RACK_Y = 3.56 + .02
cells_at = [(RX, RACK_Y - 1.02 + .68 * k, z) for z in (.42, 1.13, 1.84) for k in range(4)]
cell = finish(bm, "SpareCells", loc=cells_at[0])
for k, at in enumerate(cells_at[1:], 2):
    instance(cell, f"SpareCell_{k:02d}", at)
bm = bmesh.new()
for y in (RACK_Y - 1.43, RACK_Y + 1.43):
    for x in (RX - .30, RX + .30):
        block(bm, (x, y, 1.16), (.06, .05, 2.32), SHADE, .006, 2)
        block(bm, (x, y, .008), (.13, .12, .016), SHADE, .003)
        for q in (-.040, .040):
            bolt(bm, Matrix.Translation((x + q, y + .036 * math.copysign(1, y - RACK_Y), .016)), .009, False)
    for z in (.10, .80, 1.51, 2.24):
        block(bm, (RX, y, z), (.56, .035, .05), SHADE, .004)
    for a, c in ((.12, .78), (1.49, .82), (1.53, 2.22)):
        tube(bm, (RX - .28, y, a), (RX + .28, y, c), .009, .009, SHADE, 10)
for z in (.42, 1.13, 1.84):
    for x in (RX - .24, RX + .10):
        block(bm, (x, RACK_Y, z - .265), (.055, 2.82, .05), SHADE, .005)
        for k in range(4):                       # two padded cradles under every cell
            y = RACK_Y - 1.02 + .68 * k
            pts = [(.214 * math.cos(a), .214 * math.sin(a)) for a in np.linspace(math.radians(215), math.radians(325), 12)]
            loft(bm, [[Vector((x + w, y + p, z + q)) for p, q in pts] + [Vector((x + w, y + .20, z - .24)), Vector((x + w, y - .20, z - .24))] for w in (-.022, .022)], DARK)
    label(bm, frame_at(Vector((RX + .128, RACK_Y - 1.30, z - .265)), Y, Z), .11, "tag6")
block(bm, (RX, RACK_Y, 2.35), (.72, 2.94, .06), PEARL, .010, 2)
block(bm, (RX + .30, RACK_Y, 2.312), (.050, 2.70, .020), SHADE, .003)
block(bm, (RX + .30, RACK_Y, 2.300), (.032, 2.66, .010), LIT, .003)
finish(bm, "CellRack")

# ================================================================ crates, cart, and what hangs by the doors
bm = bmesh.new()


def crate(bm, c, w, d, h, turn=0.0):
    """A shipping case: ribbed shell with a lid, corner guards, latches, handles and feet."""
    m = Matrix.Translation(c) @ Matrix.Rotation(turn, 4, "Z")
    split = h * .72
    block(bm, m @ Matrix.Translation((0, 0, .06 + split / 2)), (w, d, split), PEARL, .025, 2)
    block(bm, m @ Matrix.Translation((0, 0, .06 + split + .008)), (w - .02, d - .02, .03), DARK, .004)
    block(bm, m @ Matrix.Translation((0, 0, .06 + split + .014 + (h - split) / 2)), (w, d, h - split), PEARL, .025, 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            block(bm, m @ Matrix.Translation((sx * (w / 2 - .045), sy * (d / 2 - .045), .03)), (.09, .09, .06), DARK, .010)
            for z, k in ((.06 + .055, 1), (.06 + h + .014 - .055, 1)):
                block(bm, m @ Matrix.Translation((sx * (w / 2 - .052), sy * (d / 2 - .052), z)), (.125, .125, .125), SHADE, .022, 1)
    for ax, long, off in ((0, w, d), (1, d, w)):
        for s in (-1, 1):
            f = m @ (frame_at(Vector((0, s * off / 2, 0)), -X * s, Z) if ax == 0 else frame_at(Vector((s * off / 2, 0, 0)), Y * s, Z))
            for u in np.linspace(-long / 2 + .19, long / 2 - .19, 3)[::1 if ax else 2]:
                sheet(bm, flat_at(f @ Matrix.Translation((u - .045, .06 + .06, 0))), .09, split - .12, PEARL, .010, .02, .005, -.01, n=2)
            if ax == 0:                          # latches, a sunk handle, a printed label
                for u in (-long * .30, long * .30):
                    block(bm, f @ Matrix.Translation((u, .06 + split + .010, .008)), (.055, .10, .020), BRONZE, .005)
                    block(bm, f @ Matrix.Translation((u, .06 + split - .020, .020)), (.036, .060, .010), SHADE, .003)
                g = f @ Matrix.Translation((0, .06 + split * .80, .002))
                framed(bm, flat_at(g @ Matrix.Translation((-.10, -.035, 0))), .20, .070, r=.025, rim=.012, high=.012, fill=DARK, bend=1)
                sweep(bm, fillet([g @ Vector(p) for p in ((-.085, 0, .002), (-.075, 0, .022), (.075, 0, .022), (.085, 0, .002))], .012, 3), .009, EDGE, 12)
                label(bm, f @ Matrix.Translation((0, .06 + split * .36, 0)), .30, "crate")
    block(bm, m @ Matrix.Translation((0, 0, .06 + h + .014)), (w - .30, d - .30, .012), DARK, .004)      # ribbed mat, so that another stands on it
    for u in np.linspace(-w / 2 + .20, w / 2 - .20, 9):
        block(bm, m @ Matrix.Translation((u, 0, .06 + h + .022)), (.022, d - .34, .008), DARK, .003)


crate(bm, (7.05, -10.62, 0), .86, 1.20, .78)
crate(bm, (7.05, -10.62, .872), .62, .84, .40, .10)
crate(bm, (6.98, -9.42, 0), .80, .84, .56, -.08)
CART = Vector((-6.95, 7.75, 0))
c = CART
loft(bm, [[c + Vector((x * a, y * b, z)) for x, y in (sup(t, .18) for t in np.linspace(0, math.tau, 48, endpoint=False))] for z, a, b in ((.40, .36, .70), (.402, .37, .71), (.46, .385, .725), (.47, .392, .732), (.478, .392, .732), (.482, .388, .728), (.478, .378, .718), (.425, .365, .705))], SHADE)
block(bm, c + Z * .428, (.70, 1.38, .008), DARK, .002)
for x in (-.29, .29):                            # casters in forks
    for y in (-.56, .56):
        q = c + Vector((x, y, 0))
        block(bm, q + Z * .388, (.11, .11, .018), SHADE, .003)
        tube(bm, q + Z * .30, q + Z * .38, .026, .026, SHADE, 20)
        block(bm, q + Vector((0, .02, .29)), (.074, .085, .018), SHADE, .004)
        for s in (-1, 1):
            loft(bm, [[q + Vector((s * .032 + w, a, z)) for a, z in ((-.022, .29), (.060, .29), (.052, .10), (.020, .095))] for w in (-.0025, .0025)], SHADE)
        revolve(bm, [(.040, -.017), (.088, -.021), (.100, -.014), (.103, 0), (.100, .014), (.088, .021), (.040, .017)], DARK, along(q + Vector((0, .035, .103)), X), 32)
        revolve(bm, [(0, -.018), (.060, -.018), (.060, .018), (0, .018)], PALE, along(q + Vector((0, .035, .103)), X), 32, closed=False)
        tube(bm, q + Vector((-.040, .035, .103)), q + Vector((.040, .035, .103)), .010, .010, BRONZE, 14)
sweep(bm, fillet([c + Vector(p) for p in ((-.30, -.70, .42), (-.30, -.86, 1.02), (.30, -.86, 1.02), (.30, -.70, .42))], .10, 7), .016, BRONZE, 18)
sweep(bm, [c + Vector((x, -.86, 1.02)) for x in (-.18, .18)], .022, DARK, 20)
b1 = c + Vector((.02, .16, .433))                # a coil segment on its way to be fitted, strapped down on blocks
for y in (-.26, .26):
    block(bm, b1 + Vector((0, y, .03)), (.50, .09, .06), EDGE, .006)
rows = []
for a in np.linspace(math.radians(58), math.radians(122), 13):
    o = b1 + Vector((0, 0, -.62))
    prof = [(.80, -.17), (.80, .17), (.83, .18), (.86, .18)] + [(r, .165 - .33 * k / 8 + d) for k in range(8) for r, d in ((.905, -.004), (.920, -.012), (.920, -.030), (.905, -.038))] + [(.86, -.18), (.83, -.18)]
    rows.append([o + Vector((x, r * math.cos(a), r * math.sin(a))) for r, x in prof])
loft(bm, rows, lambda i, k: COPPER if 4 <= k < 36 else SHADE)
for y in (-.18, .18):
    rows = []
    for x, z in smooth([(-.375, .01), (-.24, .20), (-.19, .285), (0, .292), (.19, .285), (.24, .20), (.375, .01)], 6):
        rows.append([b1 + Vector((x, y + dy, z + dz)) for dy, dz in ((-.022, 0), (.022, 0), (.022, .004), (-.022, .004))])
    loft(bm, rows, DARK)
    block(bm, b1 + Vector((.20, y, .272)) , (.050, .060, .022), BRONZE, .005)
finish(bm, "CratesAndCart")

bm = bmesh.new()                                 # what hangs by the doors: status, door panels, masks
for s in (1, -1):
    for x, z, w, h, pic in ((3.12, 2.62, 2.06, .98, 0 if s > 0 else 9), (3.12, DECK_Z + 1.96, 1.84, .876, 4 if s > 0 else 10)):
        m = front(s * x, z)
        at = flat_at(m @ Matrix.Translation((-w / 2, -h / 2, .045)))
        loft(bm, [ring_of(at, 0, w, 0, h, g, l, .03, m=1) for g, l in ((.012, -.060), (.034, -.060), (.040, -.052), (.040, -.006), (.036, .002), (.028, .004), (.012, .004))], DARK, cap=False)
        framed(bm, at, w, h, pic, r=.03, rim=.016, high=.012, bend=2)
for (x, z, w, h) in DOORS:
    for s in (1, -1):                            # touch screen over a real button that works without it
        m = front(s * (w / 2 + .27), z + 1.42) @ Matrix.Translation((0, 0, .018))
        block(bm, m, (.205, .345, .04), PALE, .008, 3)
        framed(bm, flat_at(m @ Matrix.Translation((-.080, -.085, .0202))), .160, .230, 12, crop=(.01, .01, .335, .99), rim=.006, high=.005, bend=1)
        button(bm, m @ Matrix.Translation((0, -.130, .0195)), .017, LIT)
        for q in (-.075, .075):
            fastener(bm, m @ Matrix.Translation((q, -.130, .020)), .005)
for x in (2.05, 4.15):                           # low on the front wall, either side: air, and covers over what the room runs on
    for s in (1, -1):
        if x < 3:
            vent(bm, flat_at(front(s * x + .40, .42)), .80, .24, 7)
        else:
            plate(bm, flat_at(front(s * x + .30, .40)), .60, .50, BLUE)
finish(bm, "WallFittings")
bm = bmesh.new()                                 # breathing masks behind glass, three on either side
f = frame_at(Vector((0, 0, 0)), -X, Z)
block(bm, f @ Matrix.Translation((0, 0, .008)), (.44, .60, .016), PEARL, .006)
for sx in (-1, 1):
    block(bm, f @ Matrix.Translation((sx * .205, 0, .085)), (.030, .60, .17), PEARL, .010, 2)
    block(bm, f @ Matrix.Translation((0, sx * .285, .085)), (.44, .030, .17), PEARL, .010, 2)
framed(bm, flat_at(f @ Matrix.Translation((-.165, -.180, .164))), .33, .43, r=.03, rim=.028, high=.014, fill=TUBE, bend=1)
block(bm, f @ Matrix.Translation((0, -.2245, .166)), (.38, .060, .016), PEARL, .003)
label(bm, f @ Matrix.Translation((-.130, -.2245, .1745)), .050, "mask")
sweep(bm, fillet([f @ Vector(p) for p in ((-.055, -.2245, .172), (-.055, -.2245, .194), (.075, -.2245, .194), (.075, -.2245, .172))], .010, 4), .0065, BRONZE, 12)
g = f @ Matrix.Translation((0, .035, .035))      # the mask: a clear visor in a soft seal, a breathing cup, two cartridges, a strap
rows = []
for d, k in ((0, 1.0), (.018, 1.02), (.026, .98), (.030, .90)):
    rows.append([g @ Vector((.092 * k * math.cos(t) * (1 - .18 * (math.sin(t) < 0) * -math.sin(t)), .118 * k * math.sin(t), d)) for t in np.linspace(0, math.tau, 48, endpoint=False)])
loft(bm, rows, DARK)
visor = [[bm.verts.new(g @ Vector((.080 * r * math.cos(t), .040 + .062 * r * math.sin(t), .030 + .036 * (1 - r ** 2)))) for t in np.linspace(0, math.tau, 40, endpoint=False)] for r in (1, .8, .55, .25)]
for a, c_ in zip(visor, visor[1:]):
    for k in range(40):
        bm.faces.new((a[k], a[(k + 1) % 40], c_[(k + 1) % 40], c_[k])).material_index = GLASS
bm.faces.new(visor[-1]).material_index = GLASS
ball(bm, g @ Matrix.Translation((0, -.055, .035)), (.048, .042, .042), PALE, 24)
revolve(bm, [(.018, .06), (.020, .078), (.016, .084), (0, .084)], SHADE, g @ Matrix.Translation((0, -.055, 0)), 24, closed=False)
for sx in (-1, 1):
    revolve(bm, [(.012, 0), (.034, .006), (.037, .012), (.037, .030), (.033, .036), (0, .036)], [DARK, BLUE, BLUE, BLUE, SHADE], g @ Matrix.Translation((sx * .040, -.070, .040)) @ Matrix.Rotation(sx * .95, 4, "Y"), 28, closed=False)
    sweep(bm, smooth([g @ Vector(p) for p in ((sx * .090, .03, .010), (sx * .130, .06, .008), (sx * .120, .15, .006), (sx * .05, .185, .006), (0, .19, .006))], 5), .006, DARK, 8)
sheet(bm, flat_at(f @ Matrix.Translation((-.10, .262, .012))), .20, .010, LIT, .004, .004, .001, 0)
places = [(s * (5.42 + k * .50), -HALF_L + .002, 1.72) for s in (1, -1) for k in range(2)] + [(s * 7.18, -HALF_L + .002, 1.72) for s in (1, -1)]
mask = finish(bm, "MaskLocker_01", loc=places[0])
for k, at in enumerate(places[1:], 2):
    instance(mask, f"MaskLocker_{k:02d}", at)

bm = bmesh.new()                                 # emergency gear: lockers by the lower door, extinguishers on the frames where the work is, handles by the ways out
LOCKERS = [(s * x, k == 0) for s in (1, -1) for k, x in enumerate((2.765, 3.355))]
for x, open_ in LOCKERS:
    duty_kit.locker(bm, front(x, 0) @ Matrix.Translation((0, 0, .030)), open_)
finish(bm, "EmergencyLockers")
bm = bmesh.new()
for z0 in (.55, 5.15):
    for k in (4, 7) if z0 < 1 else (3, 6):
        for s in (1, -1):
            m = spot(on_port(FRAMES[k], up_to(z0), s), 0, 0, .340)
            block(bm, m @ Matrix.Translation((0, .26, .006)), (.200, .64, .014), SHADE, .005, 2)
            block(bm, m @ Matrix.Translation((0, .53, .014)), (.170, .070, .008), RED, .003)
            block(bm, m @ Matrix.Translation((0, -.005, .075)), (.150, .014, .140), SHADE, .004)
            duty_kit.extinguisher(bm, m @ Matrix.Translation((0, .004, .088)), .42)
for (x, z, w, h) in DOORS:
    for s in (1, -1):
        m = front(s * (w / 2 + .47), z + 1.28)
        duty_kit.grab(bm, [m @ Vector(q) for q in ((0, -.28, .002), (0, -.27, .060), (0, .27, .060), (0, .28, .002))], .0155)
for k in (1, 4, 7):                              # battery lamps on the frames of both decks, low enough to show the floor
    for z0 in (.34, DECK_Z + .34):
        for s in (1, -1):
            duty_kit.battery_lamp(bm, part(on_port(FRAMES[k] + s * .11, up_to(z0), s), 0, 0), .22, .050, .332)
finish(bm, "SafetyGear")

# ================================================================ warning lights: folded almost to nothing until they are needed
places = [(s * (port(up_to(z), .055)[0]), (FRAMES[i] + FRAMES[i + 1]) / 2, z, s) for s in (1, -1) for i in (1, 3, 5) for z in (3.05, 7.19)]
b = bmesh.new()
loft(b, [[Vector((.030 * k * math.cos(q), y, .030 * k * math.sin(q))) for q in np.linspace(0, math.tau, 20, endpoint=False)] for y, k in ((-.90, .3), (-.897, .75), (-.885, 1), (.885, 1), (.897, .75), (.90, .3))], ALARM)
lamp_ = b
h_ = bmesh.new()                                 # housing: a trough behind the lamp, caps at both ends, a light guard
loft(h_, [[Vector((x, y, z)) for x, z in ((.075, -.10), (.030, -.10), (.020, -.094), (.022, -.080), (.042, -.040), (.047, 0), (.042, .040), (.022, .080), (.020, .094), (.030, .10), (.075, .10))] for y in (-1.0, 1.0)], lambda i, k: SHADE if 3 <= k <= 6 else DARK)
for y in (-.965, .965):
    block(h_, (.010, y, 0), (.11, .07, .17), DARK, .015, 2)
for y in np.linspace(-.72, .72, 7):
    sweep(h_, fillet([Vector((x, y, z)) for x, z in ((.030, -.088), (-.045, -.050), (-.045, .050), (.030, .088))], .03, 4), .0045, SHADE, 8)
house = None
for n, (x, y, z, s) in enumerate(places, 1):
    turn = (0, 0, 0) if s > 0 else half_turn
    if n == 1:
        light_mesh, house = finish(lamp_, "Alarm_01", loc=(x, y, z)), finish(h_, "AlarmHousings", loc=(x, y, z))
        ob = light_mesh
    else:
        ob = instance(light_mesh, f"Alarm_{n:02d}", (x, y, z))
        instance(house, f"AlarmHousing_{n:02d}", (x, y, z), turn)
    clip("Core_Breach_Warning", ob, "scale", [(f, (1, v, 1)) for f, v in ((1, .02), (8, 1), (24, 1), (31, .02), (38, 1), (54, 1), (61, .02), (68, 1), (84, 1), (91, .02))])

# ================================================================ nodes and collision
empty("Entry_01", (0, -HALF_L + .6, 0), (0, 1, 0))
empty("Entry_02", (0, -HALF_L + .6, DECK_Z), (0, 1, 0))
for i, q in enumerate(STAND_UP, 1):
    empty(f"Stand_{i:02d}", q, (q - UP).normalized())
empty("Interact_01", WHEEL + Vector((0, -.95, -1.12)), (0, 1, 0))                 # the shut-off wheel
empty("Interact_02", OFF + Vector((0, .30, 0)), (0, 1, 0))
empty("Interact_03", (BX + .85, BY, 0), (-1, 0, 0))                               # workbench
empty("Interact_04", (RX + .95, RACK_Y, 0), (-1, 0, 0))                              # spare cells
empty("Interact_05", (PUMP.x - 1.1, PUMP.y, 0), (1, 0, 0))                        # coolant pump
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))       # where the ship's own origin lies, seen from this room
solid("Collision_Floor", (0, 0, -.1), (2 * WIDE, 2 * HALF_L, .2))
solid("Collision_Ceiling", (0, 0, TALL + .1), (2 * WIDE, 2 * HALF_L, .2))
for s, t in ((1, "P"), (-1, "S")):
    solid(f"Collision_Wall_{t}", (s * (WIDE + .1), 0, TALL / 2), (.4, 2 * HALF_L, TALL))
    convex(f"Collision_WallFoot_{t}", [Vector((s * x, y, z)) for y in (-HALF_L, HALF_L) for x, z in ((wall_x(.05), 0), (wall_x(2.4), 2.4), (WIDE + .1, 0), (WIDE + .1, 2.4))])
    solid(f"Collision_Walk_{t}", (s * (DECK_X + edge) / 2, (DECK_Y + AFT) / 2, DECK_Z - .11), (edge - DECK_X, AFT - DECK_Y, .22))
    solid(f"Collision_WalkRail_{t}", (s * (DECK_X + .08), (DECK_Y + AFT) / 2, DECK_Z + .55), (.08, AFT - DECK_Y, 1.1))
    solid(f"Collision_WalkEnd_{t}", (s * (DECK_X + edge) / 2, AFT - .1, DECK_Z + .55), (edge - DECK_X, .08, 1.1))
    convex(f"Collision_Stair_{t}", [Vector((s * STAIR_X + q * STAIR_W / 2, y, z)) for q in (-1, 1) for y, z in ((STAIR_Y0, 0), (DECK_Y, DECK_Z), (DECK_Y, DECK_Z - .3), (STAIR_Y0 - .5, 0))])
    for q, u in ((-1, "A"), (1, "B")):
        convex(f"Collision_StairRail_{t}{u}", [Vector((s * STAIR_X + q * (STAIR_W / 2 + .03) + w, y, z)) for w in (-.03, .03) for y, z in ((STAIR_Y0, 0), (STAIR_Y0, 1.2), (DECK_Y, DECK_Z), (DECK_Y, DECK_Z + 1.05))])
    solid(f"Collision_Post_{t}", (s * 3.4, DECK_Y - .25, DECK_Z / 2), (.4, .4, DECK_Z))
    for i, r in enumerate(RINGS, 1):
        solid(f"Collision_Cradle_{i}{t}", (s * 2.8, r, .95), (3.7, 1.2, 1.9))
solid("Collision_FrontDeck", (0, (DECK_Y - HALF_L) / 2, DECK_Z - .11), (2 * edge, HALF_L + DECK_Y, .22))
solid("Collision_FrontRail", (0, DECK_Y - .08, DECK_Z + .55), (2 * GATE, .08, 1.1))
circle = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)[:-1]]
for i, r in enumerate(RINGS, 1):
    convex(f"Collision_Ring_{i}", [Vector((5.25 * c, r + q, AXIS + 5.25 * s)) for c, s in circle for q in (-.65, .65)])
convex("Collision_Cells", [Vector((4.4 * c, q, AXIS + 4.4 * s)) for c, s in circle for q in (RINGS[0] - 3.4, HALF_L)])
convex("Collision_Nose", [Vector((r * c, RINGS[0] + q, AXIS + r * s)) for c, s in circle for r, q in ((3.4, -3.3), (1.5, -4.2), (.3, -5.3))])
solid("Collision_NoseFoot", (0, RINGS[0] - 3.3, 1.2), (1.5, 1.6, 2.4))
for n, (z0, z1, w, z, h) in enumerate(((0, DECK_Z, DOORS[0][2], 0, DOORS[0][3]), (DECK_Z, TALL, DOORS[1][2], DECK_Z, DOORS[1][3])), 1):
    for s, t in ((1, "P"), (-1, "S")):
        solid(f"Collision_Front_{n}{t}", (s * (w / 2 + WIDE) / 2, -HALF_L - .15, (z0 + z1) / 2), (WIDE - w / 2, .3, z1 - z0))
    top = z + h + .02
    solid(f"Collision_Front_{n}M", (0, -HALF_L - .15, (top + z1) / 2), (w, .3, z1 - top))
solid("Collision_Aft", (0, HALF_L + .15, TALL / 2), (2 * WIDE, .3, TALL))
for ob in [o for o in root.children if o.name.startswith("Console_")]:
    pts = [v.co for v in ob.data.vertices]
    cuts = np.linspace(min(p.x for p in pts), max(p.x for p in pts), 5)
    for k, (a, b) in enumerate(zip(cuts, cuts[1:]), 1):
        convex(f"Collision_{ob.name}_{k}", [p for p in pts if a - .12 <= p.x <= b + .12])
solid("Collision_ShutOff", WHEEL + Vector((0, -.05, -.42)), (.6, .7, 1.4))
solid("Collision_Workbench", (BX, BY, .48), (.84, BL + .05, .96))
solid("Collision_SpareCells", (RX, RACK_Y, 1.19), (.80, 3.0, 2.38))
solid("Collision_Tanks", (MAIN.x, (TANKS[0] + TANKS[-1]) / 2, 1.2), (1.28, TANKS[-1] - TANKS[0] + 1.26, 2.4))
solid("Collision_Pump", (PUMP.x, PUMP.y, .62), (1.12, .86, 1.24))
solid("Collision_Cabinet", (C0.x + .45, C0.y, 1.05), (.94, 2.42, 2.1))
solid("Collision_Crates", (7.03, -10.1, .44), (.90, 2.26, .88))
solid("Collision_CrateTop", (7.05, -10.62, 1.1), (.72, .92, .50))
solid("Collision_Cart", CART + Vector((0, -.06, .5)), (.80, 1.70, 1.0))
for n, (x, _) in enumerate(LOCKERS, 1):
    solid(f"Collision_Locker_{n}", (x, -HALF_L + .20, .80), (duty_kit.BAY, duty_kit.DEEP, 1.6))
hidden(solid("Trigger_01", (0, -HALF_L, 1.1), (2.2, 2.0, 2.2)))
hidden(solid("Trigger_02", (0, -HALF_L, DECK_Z + 1.1), (1.7, 2.0, 2.2)))
tidy(root)
solid_room.close(root, also=[(0, -HALF_L - 1.7, 1.5), (0, -HALF_L - 1.7, DECK_Z + 1.5)])
lamps, LAMP = room_lamps.Lamps(root), "Cabin light"      # strengths: fitted to the light in the pictures
glow = lambda name, mat=LAMP: room_lamps.glowing(name, mat)     # noqa: E731
WHITE = (1, .93, .84)
bay_ = lambda i, s: "CeilingBay" if (i, s) == (1, "P") else f"WallBay_Ceiling_{i}{s}"     # noqa: E731
over = {(i, s): glow(bay_(i, s)) for i in range(1, 9) for s in "PS"}
battery = dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
lamps.add("Ceiling", [room_lamps.joined([p for i in (k, k + 1) for p in over[i, s]]) for s in "PS" for k in (1, 3, 5, 7)], 1500, color=WHITE, shape="panel", sizes=(3.6, 4.5), alert="dim")
lamps.add("Cove", [room_lamps.joined([glow(bay_(i, s), "Signal light")[0] for i in range(k, k + 4)]) for s in "PS" for k in (1, 5)], 130, color=(.45, .65, 1), sizes=(.07, 11.5), alert="red")
deck_ = sorted(glow("GalleryCeiling"), key=lambda p: (round(p.middle[1]), p.middle[0]))
lamps.add("Gallery", [room_lamps.joined(deck_[k:k + 2]) for k in (0, 2, 4, 6)], 400, color=WHITE, shape="panel", sizes=(1.7, 2.0))
lamps.add("GallerySide", [glow(f"GalleryLight_{k:02d}")[0] for k in range(1, 13)], 12 * 42, color=WHITE, shape="panel", cone=130)
lamps.add("Core", room_lamps.cut(room_lamps.joined(glow("Core_Glow", "Core glow")), 6, lambda q: np.arctan2(q[:, 2] - AXIS, q[:, 0])), 2300, color=(.16, .36, 1), power_loss="dim")
lamps.add("Stairs", [room_lamps.joined(glow(n)).side(-Z) for n in ("Stairs", "Stairs_S")], 10, power_loss="same", toward=lambda p: (0, -abs(p.along[2]), -abs(p.along[1])))
lamps.add("Channel", room_lamps.joined(glow("ServiceChannel")), 24, toward=Z)
for z in (0, DECK_Z):
    lamps.add("Corridor", room_lamps.joined([p for p in glow("Corridors") if z < p.middle[2] < z + 3]), 14, alert="dim")
lamps.add("Bench", glow("Workbench")[0], 9)
lamps.add("Rack", glow("CellRack")[0].side(-Z), 20)
for name, at_ in (("Control", UP + Vector((0, 2.1, 1.6))), ("Local", OFF + Vector((0, .3, 1.5)))):
    screens = room_lamps.joined(glow("Console_" + name, "Displays"))
    lamps.add("Screens", screens, 6, color=(.50, .70, 1), shape="panel", power_loss="dim", sizes=(.25, 1.2 if name == "Local" else 2.6), toward=at_ - Vector(screens.middle))
lamps.add("Alarm", [glow(f"Alarm_{k:02d}", "Alarm light")[0] for k in range(1, 13)], 12 * 70, color=(1, .07, .03), normal="off", alert="flash", toward=lambda p: (-p.middle[0], 0, 0), sizes=(.06, 1.8))
feet = glow("EmergencyLockers", "Emergency light")
for s in (1, -1):
    lamps.add("Emergency", room_lamps.joined([p for p in feet if p.middle[0] * s > 0]), 45, toward=(0, 1, .25), sizes=(.03, 1.0), **battery)
lamps.add("Emergency", glow("SafetyGear", "Emergency light"), 12 * 55, toward=lambda p: (-p.middle[0], 0, -.5), **battery)
lamps.report()
bpy.context.view_layer.update()
export(root, os.path.join(HERE, "common_resolve_engine_room.glb"))

# ================================================================ pictures
scene.world = bpy.data.worlds.new("Studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.06, .075, .10, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = .35
camera(bloom=.22)
scene.render.engine, scene.cycles.device = "CYCLES", "GPU"           # traced, so that relief, metal and glass show as a good game would show them
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.denoiser = 32 if DRAFT else 160, True, "OPENIMAGEDENOISE"
scene.cycles.max_bounces, scene.render.use_persistent_data = 6, True
scene.cycles.transparent_max_bounces = 32        # light passes every layer of hair
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_resolve_engine_room.blend"))


LAMP_OF = lambda area: [ob for ob, _ in lamps.made if ob.name.startswith(f"Lamp_{area}_")]     # noqa: E731
if "norender" not in ARGS:
    room_lamps.as_area([ob for ob, _ in lamps.made])
    room_lamps.glow_for_the_eye()
    scene.view_settings.exposure = .30
    people = {}
    people["control"] = officer("plum", STAND_UP[1], math.degrees(math.atan2(*(STAND_UP[1] - UP).yx)) + 90, "Console")[2]
    people["floor"] = officer("plum", (-2.1, -9.6, 0), 200, "Idle")[2]
    people["walk"] = officer("plum", (-7.45, -4.6, DECK_Z), 70, "Idle")[2]

    def only(who):
        for label_, objs in people.items():
            for o in objs:
                if o.type == "MESH" and not o.name.startswith("Icosphere"):
                    o.hide_render = label_ != who
    pose("Core_Idle", .3)
    only("control")
    shot("62_engine_room", (7.7, -11.7, 6.75), (-1.7, -.5, 4.15), 17)
    only("floor")
    shot("62_engine_room_floor", (-6.6, -11.9, 1.72), (.6, -1.0, 3.6), 17)
    pose("Core_Charge")
    only("walk")
    shot("63_engine_core", (-8.3, -7.9, 6.35), (-.3, .2, 5.45), 18)
    pose("Core_Charge", 0)
    only(None)
    pose("Core_Shutdown")
    for o in LAMP_OF("Core"):
        o.hide_render = True
    shot("63_engine_core_shutdown", (-8.3, -7.9, 6.35), (-.3, .2, 5.45), 18)
    pose("Core_Shutdown", 0)
    for o in LAMP_OF("Core"):
        o.hide_render = False
    pose("Core_Breach_Warning", .9)
    for o in LAMP_OF("Alarm"):
        o.data.energy = o["full_cd"] * math.pi / room_lamps.LUMENS
    shot("63_engine_core_warning", (-8.3, -7.9, 6.35), (-.3, .2, 6.0), 17)
print("DONE")
