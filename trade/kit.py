"""Shapes for trade goods, containers and mining gear, built in Blender. make.py starts it and bake.py then paints the surfaces.

Meters, Z up, front along -Y, origin on the floor below the middle (hand tools: at the grip). Every part is a mesh of its own, so clips can move it.
A material here is a recipe of bake.py, such as mat("paint", (.4, .4, .42), chip=2). It says what the surface is; the textures follow from it.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import noise  # noqa: E402

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
TAU = math.tau
RAW = os.environ.get("TRADE_TMP") or os.path.join(os.environ.get("TEMP", "."), "trade_raw")
BUILT = []
S = None                                                               # the asset in the making
T = lambda *v: Matrix.Translation(v)                                   # noqa: E731
R = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)      # noqa: E731


def along(a, b, up=None):
    """A frame at a whose Z runs to b."""
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = a
    return m


class Asset:
    def __init__(self, name, out, px=2048, wear=.3, dirt=.3, seed=1, density=1.0):
        global S
        S = self
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        self.name, self.out, self.px = name, out, px
        self.look = dict(wear=wear, dirt=dirt, seed=seed)
        self.specs, self.mats, self.parts, self.decals, self.clips, self.hulls = [], [], [], [], {}, 0
        self.by, self.rng = {}, random.Random(seed)
        self.root = bpy.data.objects.new("".join(w[:1].upper() + w[1:] for w in name.split("_")), None)
        bpy.context.collection.objects.link(self.root)


def mat(kind, color=(.5, .5, .5), **more):
    """A recipe with its settings. The same call gives the same material."""
    key = json.dumps([kind, color, more], sort_keys=True)
    if key not in S.by:
        S.by[key] = len(S.mats)
        name = f"r{len(S.mats):02d}"
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        S.mats.append(m)
        S.specs.append(dict(kind=kind, color=list(color), name=name, **more))
        if kind in ("glass", "light", "screen", "flame"):             # these stay materials of their own
            m.name = S.specs[-1]["name"] = more.get("label") or {"glass": "Glass", "light": "Light", "screen": "Screen", "flame": "Flame"}[kind] + f"_{len(S.mats):02d}"
            b = m.node_tree.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*color, 1)
            b.inputs["Roughness"].default_value = more.get("rough", .05 if kind == "glass" else .35)
            b.inputs["Metallic"].default_value = more.get("metal", 0)
            if kind in ("light", "flame") or more.get("glow"):
                b.inputs["Emission Color"].default_value = (*more.get("glow_color", color), 1)
                b.inputs["Emission Strength"].default_value = more.get("glow", 3)
            if kind in ("glass", "flame"):
                b.inputs["Alpha"].default_value = more.get("alpha", .22)
                m.surface_render_method = "BLENDED"
                m.use_backface_culling = not more.get("both", False)
    return S.by[key]


def outward(bm):
    """Turns closed bodies whose volume came out negative. Blender guesses the side from one outlying face, and guesses wrong on flat cushions."""
    seen = set()
    for first in bm.faces:
        if first in seen:
            continue
        seen.add(first)
        todo, isle, closed = [first], [first], True
        while todo:
            for e in todo.pop().edges:
                closed &= len(e.link_faces) == 2
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        todo.append(g)
                        isle.append(g)
        if closed:
            mid = first.verts[0].co.copy()
            if sum((f.calc_center_median() - mid).dot(f.normal) * f.calc_area() for f in isle) < 0:
                bmesh.ops.reverse_faces(bm, faces=isle)


class Part:
    """One mesh, drawn in its own axes: origin at `at`, turned by `rot` (degrees)."""
    def __init__(self, name, parent=None, at=(0, 0, 0), rot=(0, 0, 0), dens=1.0, sharp=38):
        self.name, self.bm, self.dens, self.sharp = name, bmesh.new(), dens, sharp
        self.scale = self.bm.faces.layers.float.new("dens")
        self.ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        bpy.context.collection.objects.link(self.ob)
        self.ob.parent = parent.ob if isinstance(parent, Part) else parent or S.root
        self.ob.location, self.ob.rotation_euler = at, [math.radians(a) for a in rot]
        self.m = Matrix()                                             # moves what is drawn next
        S.parts.append(self)

    # ---------------------------------------------------------------- pieces
    def _put(self, geo, mat_, dens):
        out = {f for v in geo for f in v.link_faces}
        for f in out:
            f.material_index, f[self.scale] = mat_, dens or self.dens
        return out

    def faces(self, verts, faces, mat_, at=Matrix(), dens=None, uv=None):
        at = self.m @ (at if isinstance(at, Matrix) else T(*at))
        vs = [self.bm.verts.new(at @ Vector(v)) for v in verts]
        for n, f in enumerate(faces):
            try:
                g = self.bm.faces.new([vs[i] for i in f])
            except ValueError:
                continue
            g.material_index, g[self.scale] = (mat_[n] if isinstance(mat_, (list, tuple, np.ndarray)) else mat_), dens or self.dens
        return vs

    def box(self, size, at, mat_, bevel=.002, seg=None, dens=None, edges=None):
        """`at` is the middle: a point or a frame. edges: 'z' rounds only the upright edges."""
        at = self.m @ (at if isinstance(at, Matrix) else T(*at))
        geo = bmesh.ops.create_cube(self.bm, size=1, matrix=at @ Matrix.Diagonal((*size, 1)))["verts"]
        if bevel:
            e = list({e for v in geo for e in v.link_edges})
            if edges:
                ax = (at.to_3x3() @ {"x": X, "y": Y, "z": Z}[edges]).normalized()
                e = [q for q in e if abs((q.verts[0].co - q.verts[1].co).normalized().dot(ax)) > .9]
            r = bmesh.ops.bevel(self.bm, geom=e, offset=min(bevel, min(size) * .49), segments=seg or (2 if bevel < .004 else 3), profile=.5, affect="EDGES")
            geo = list({v for f in r["faces"] for v in f.verts} | {v for v in geo if v.is_valid})
            seen, todo = set(geo), list(geo)
            while todo:
                for q in todo.pop().link_edges:
                    for v in q.verts:
                        if v not in seen:
                            seen.add(v)
                            todo.append(v)
            geo = list(seen)
        return self._put(geo, mat_, dens)

    def lathe(self, profile, mat_, at=Matrix(), seg=40, arc=360, dens=None, scale=(1, 1), cap=True):
        """profile: (radius, height) from bottom to top, or a closed loop if the first and last point are the same. mat_: one, or one for each step."""
        at = self.m @ (at if isinstance(at, Matrix) else T(*at))
        loop = profile[0] == profile[-1]
        pts = profile[:-1] if loop else profile
        full = arc == 360
        n = seg if full else seg + 1
        rings = []
        for r, h in pts:
            if r < 1e-7:
                rings.append([self.bm.verts.new(at @ Vector((0, 0, h)))] * n)
            else:
                rings.append([self.bm.verts.new(at @ Vector((r * scale[0] * math.cos(math.radians(arc) * k / seg), r * scale[1] * math.sin(math.radians(arc) * k / seg), h))) for k in range(n)])
        steps = len(pts) if loop else len(pts) - 1
        for i in range(steps):
            a, b = rings[i], rings[(i + 1) % len(pts)]
            for k in range(seg):
                q = []
                for v in (a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]):
                    if v not in q:
                        q.append(v)
                if len(q) > 2:
                    f = self.bm.faces.new(q)
                    f.material_index, f[self.scale] = (mat_[i] if isinstance(mat_, (list, tuple)) else mat_), dens or self.dens
        if not loop and cap:
            for ring, k in ((rings[0], 0), (rings[-1], -1)):
                if len(set(ring)) > 2 and full:
                    f = self.bm.faces.new(ring[::-1] if k == 0 else ring)
                    f.material_index, f[self.scale] = (mat_[k] if isinstance(mat_, (list, tuple)) else mat_), dens or self.dens
        if not full:
            for k in (0, -1):
                vs = [r[k] for r in rings]
                if len(set(vs)) > 2:
                    f = self.bm.faces.new(vs if k else vs[::-1])
                    f.material_index, f[self.scale] = (mat_[0] if isinstance(mat_, (list, tuple)) else mat_), dens or self.dens

    def cyl(self, a, b, r, mat_, r2=None, seg=None, bevel=.0015, dens=None, hole=0):
        """A rod from a to b with rounded rims; with `hole`, a tube of that inner radius."""
        r2 = r if r2 is None else r2
        h = (Vector(b) - Vector(a)).length
        e = min(bevel, h * .45, min(r, r2) * .45)
        seg = seg or max(12, min(64, int(10 + 260 * max(r, r2) ** .6)))
        c = e * .29
        if hole:
            e = min(e, (min(r, r2) - hole) * .45)
            c = e * .29
            p = [(hole, e), (hole + c, c), (hole + e, 0), (r - e, 0), (r - c, c), (r, e), (r2, h - e), (r2 - c, h - c), (r2 - e, h), (hole + e, h), (hole + c, h - c), (hole, h - e), (hole, e)]
        else:
            p = [(r - e, 0), (r - c, c), (r, e), (r2, h - e), (r2 - c, h - c), (r2 - e, h)] if e else [(r, 0), (r2, h)]
        self.lathe(p, mat_, along(a, b), seg, dens=dens)

    def loft(self, loops, mat_, closed=True, cap=True, at=Matrix(), dens=None):
        n, m = len(loops[0]), len(loops)
        V = [p for l in loops for p in l]
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n if closed else n - 1)]
        if cap and closed:
            F += [tuple(range(n))[::-1], tuple((m - 1) * n + k for k in range(n))]
        return self.faces(V, F, mat_, at, dens)

    def tube(self, path, r, mat_, seg=10, closed=False, dens=None, flat=1.0, at=Matrix()):
        """A round (or, with flat < 1, flattened) rope, pipe or strap along points. r: one radius, or a function of 0 to 1."""
        path = [Vector(p) for p in path]
        up, loops, n = None, [], len(path)
        for i, p in enumerate(path):
            t = (path[(i + 1) % n if closed else min(i + 1, n - 1)] - path[(i - 1) % n if closed else max(i - 1, 0)]).normalized()
            up = (up - t * up.dot(t)).normalized() if up and (up - t * up.dot(t)).length > 1e-4 else t.orthogonal().normalized()
            w, q = t.cross(up), r(i / (n - 1)) if callable(r) else r
            loops.append([p + up * (q * math.cos(TAU * k / seg)) + w * (q * flat * math.sin(TAU * k / seg)) for k in range(seg)])
        if closed:
            twist = min(range(seg), key=lambda s: sum((loops[0][(k + s) % seg] - loops[-1][k]).length for k in range(seg)))
            loops.append([loops[0][(k + twist) % seg] for k in range(seg)])
        return self.loft(loops, mat_, cap=not closed, at=at, dens=dens)

    def prism(self, outline, h, mat_, at=Matrix(), bevel=.0015, seg=2, dens=None):
        """A plate: an outline in X and Y, from Z 0 to h, its rims rounded."""
        at = self.m @ (at if isinstance(at, Matrix) else T(*at))
        vs = [self.bm.verts.new(at @ Vector((x, y, 0))) for x, y in outline]
        f = self.bm.faces.new(vs)
        new = bmesh.ops.extrude_face_region(self.bm, geom=[f])["geom"]
        top = [v for v in new if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.translate(self.bm, verts=top, vec=at.to_3x3() @ Vector((0, 0, h)))
        geo = vs + top
        if bevel:
            rim = [e for e in {e for v in geo for e in v.link_edges} if (e.verts[0] in vs) == (e.verts[1] in vs)]
            r = bmesh.ops.bevel(self.bm, geom=rim, offset=min(bevel, h * .45), segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
            geo = list({v for g in r["faces"] for v in g.verts} | {v for v in geo if v.is_valid})
        return self._put(geo, mat_, dens)

    def slab(self, outline, holes, h, mat_, deep=None, floor=True, at=Matrix(), dens=None):
        """A block from Z 0 to h whose top has holes of `deep`, with or without a floor in them. Outlines run counterclockwise."""
        at = self.m @ (at if isinstance(at, Matrix) else T(*at))
        deep = deep or h
        rings = []
        for o in [outline, *holes]:
            vs = [self.bm.verts.new(at @ Vector((x, y, h))) for x, y in o]
            rings.append((vs, [self.bm.edges.new((a, b)) for a, b in zip(vs, vs[1:] + vs[:1])]))
        top = bmesh.ops.triangle_fill(self.bm, use_beauty=True, use_dissolve=False, edges=[e for r in rings for e in r[1]])["geom"]
        faces = [f for f in top if isinstance(f, bmesh.types.BMFace)]
        faces = [f for f in faces if not any(_inside(o, at.inverted() @ f.calc_center_median()) for o in holes)] if holes else faces
        for f in [f for f in top if isinstance(f, bmesh.types.BMFace) and f not in faces]:
            self.bm.faces.remove(f)
        for k, (vs, _) in enumerate(rings):
            low = [self.bm.verts.new(v.co - at.to_3x3() @ Vector((0, 0, h if k == 0 else deep))) for v in vs]
            for i in range(len(vs)):
                n = (i + 1) % len(vs)
                faces.append(self.bm.faces.new((vs[i], low[i], low[n], vs[n]) if k == 0 else (vs[i], vs[n], low[n], low[i])))
            if k == 0 or (floor and deep < h):
                faces.append(self.bm.faces.new(low))
        for f in faces:
            f.material_index, f[self.scale] = mat_, dens or self.dens

    def shape(self, fn):
        """Moves every corner drawn so far: fn(points) gives the new points."""
        P = np.array([v.co for v in self.bm.verts])
        for v, q in zip(self.bm.verts, fn(P)):
            v.co = q

    def sheet(self, fn, nu, nv, mat_, thick=.002, at=Matrix(), closed_u=False, dens=None, back=None):
        """A sheet with thickness over fn(u, v), both 0 to 1, which gives a point."""
        mu = nu if closed_u else nu + 1
        P = np.array([[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(mu)], float)
        du = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed_u else np.gradient(P, axis=0)
        n = np.cross(du, np.gradient(P, axis=1))
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
        V = np.concatenate([(P + n * thick / 2).reshape(-1, 3), (P - n * thick / 2).reshape(-1, 3)])
        N, F, I = mu * (nv + 1), [], lambda i, j: (i % mu) * (nv + 1) + j
        for i in range(nu):
            for j in range(nv):
                F += [(I(i, j), I(i + 1, j), I(i + 1, j + 1), I(i, j + 1)), (N + I(i, j + 1), N + I(i + 1, j + 1), N + I(i + 1, j), N + I(i, j))]
            F += [(I(i, 0), N + I(i, 0), N + I(i + 1, 0), I(i + 1, 0)), (I(i + 1, nv), N + I(i + 1, nv), N + I(i, nv), I(i, nv))]
        if not closed_u:
            for j in range(nv):
                F += [(I(0, j + 1), N + I(0, j + 1), N + I(0, j), I(0, j)), (I(nu, j), N + I(nu, j), N + I(nu, j + 1), I(nu, j + 1))]
        return self.faces(V, F, mat_, at, dens)

    def solid(self, fn, lo, hi, cell, mat_, at=Matrix(), keep=None, dens=None, which=None):
        """The surface where fn(points) is 0 (negative inside). keep: thin out to this share of the triangles. which(points) picks a material for each face."""
        V, F = surface(fn, lo, hi, cell)
        if keep:
            me = bpy.data.meshes.new("t")
            me.from_pydata(V, [], F.tolist())
            ob = bpy.data.objects.new("t", me)
            bpy.context.collection.objects.link(ob)
            d = ob.modifiers.new("d", "DECIMATE")
            d.ratio = keep
            me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            V = np.array([v.co for v in me2.vertices])
            F = [tuple(p.vertices) for p in me2.polygons]
            bpy.data.objects.remove(ob)
        if which is not None:
            mat_ = [int(k) for k in which(np.array([V[list(f)].mean(0) for f in F]))]
        return self.faces(V, F, mat_, at, dens)

    # ---------------------------------------------------------------- small hardware
    def bolt(self, at, out, r, mat_, kind="hex", h=None):
        """A bolt head on a surface at `at`, looking along `out`."""
        h = h or r * .7
        m = along(at, Vector(at) + Vector(out))
        if kind == "hex":
            self.lathe([(r * 1.35, 0), (r * 1.35, h * .22), (r * 1.25, h * .3)], mat_, m, 20)
            self.lathe([(r, h * .25), (r, h * .85), (r * .86, h), (0, h)], mat_, m, 6)
        elif kind == "rivet":
            self.lathe([(r, 0), (r * .93, h * .4), (r * .7, h * .8), (r * .35, h), (0, h * 1.03)], mat_, m, 14)
        else:                                                           # round head with a socket
            self.lathe([(r, 0), (r, h * .75), (r * .88, h), (r * .5, h), (r * .5, h * .4), (0, h * .4)], mat_, m, 18)

    def handle(self, a, b, lift, r, mat_, foot=None, up=(0, 0, 1)):
        """A grab handle from a to b that stands `lift` off the surface along up."""
        a, b, up = Vector(a), Vector(b), Vector(up).normalized()
        c = min(lift * .6, (b - a).length * .2)
        d = (b - a).normalized()
        p = [a] + curve([a + up * (lift - c), a + up * (lift - c * .3) + d * c * .3, a + up * lift + d * c], 4) + curve([b + up * lift - d * c, b + up * (lift - c * .3) - d * c * .3, b + up * (lift - c)], 4) + [b]
        self.tube(p, r, mat_, 12)
        if foot is not None:
            for q in (a, b):
                self.cyl(q, q + up * r * .7, r * 1.9, foot, seg=18)

    # ---------------------------------------------------------------- finish
    def done(self):
        bm = self.bm
        bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        outward(bm)
        me = self.ob.data
        bm.to_mesh(me)
        bm.free()
        for m in S.mats:
            me.materials.append(m)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(self.sharp))
        w = self.ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        w.keep_sharp, w.weight = True, 60


# ================================================================ geometry helpers
def _inside(o, p):
    hit = False
    for (x0, y0), (x1, y1) in zip(o, o[1:] + o[:1]):
        if (y0 > p.y) != (y1 > p.y) and p.x < (x1 - x0) * (p.y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def dents(P, spots):
    """Pushes points in: spots are (point, radius, how deep, direction)."""
    P = P.copy()
    for at, r, deep, way in spots:
        d = np.linalg.norm(P - np.array(at), axis=1) / r
        P += np.array(Vector(way).normalized())[None] * (deep * np.maximum(1 - d * d, 0) ** 1.5)[:, None]
    return P


def curve(points, per=6, closed=False):
    """A smooth line through points."""
    P, n, out = [np.array(p, float) for p in points], len(points), []
    at = (lambda i: P[i % n]) if closed else (lambda i: P[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for j in range(per):
            u = j / per
            out.append(Vector(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)))
    return out + ([] if closed else [Vector(P[-1])])


def rounded(w, h, r, n=5):
    """Outline of a rectangle with rounded corners, around the middle."""
    r, out = min(r, w / 2 - 1e-6, h / 2 - 1e-6), []
    for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        out += [(sx * (w / 2 - r) + r * math.cos(math.radians(a + 90 * k / n)), sy * (h / 2 - r) + r * math.sin(math.radians(a + 90 * k / n))) for k in range(n + 1)]
    return out


def ngon(n, r, turn=0.0):
    return [(r * math.cos(TAU * k / n + turn), r * math.sin(TAU * k / n + turn)) for k in range(n)]


def super_(w, h, power=4, n=48):
    """Outline between an ellipse and a rectangle."""
    f = lambda t: math.copysign(abs(t) ** (2 / power), t)              # noqa: E731
    return [(w / 2 * f(math.cos(TAU * k / n)), h / 2 * f(math.sin(TAU * k / n))) for k in range(n)]


def surface(fn, lo, hi, cell):
    """Surface nets: one corner in each cell that the surface passes, at the average of its crossings. fn: a function of points, or its values on the grid."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    n = np.maximum(np.ceil((hi - lo) / cell).astype(int) + 1, 4)
    g = [lo[k] + np.arange(n[k]) * cell for k in range(3)]
    D = np.array(fn, np.float32) if isinstance(fn, np.ndarray) else np.empty(tuple(n), np.float32)
    for i in range(0, 0 if isinstance(fn, np.ndarray) else n[0], 24):  # in slabs, to spare memory
        P = np.stack(np.meshgrid(g[0][i:i + 24], g[1], g[2], indexing="ij"), -1)
        D[i:i + 24] = fn(P.reshape(-1, 3)).reshape(P.shape[:3])
    D[[0, -1]], D[:, [0, -1]], D[:, :, [0, -1]] = np.maximum(D[[0, -1]], cell * .1), np.maximum(D[:, [0, -1]], cell * .1), np.maximum(D[:, :, [0, -1]], cell * .1)
    inside = D < 0
    at, hits = np.zeros((*(n - 1), 3), np.float32), np.zeros(tuple(n - 1), np.int32)
    cut = lambda ax: [slice(None)] * 3                                 # noqa: E731
    quads = []
    for ax in range(3):
        a, b = cut(ax), cut(ax)
        a[ax], b[ax] = slice(0, -1), slice(1, None)
        x = inside[tuple(a)] != inside[tuple(b)]
        I = np.argwhere(x)
        da, db = D[tuple(a)][x], D[tuple(b)][x]
        t = da / (da - db)
        p = I.astype(np.float32)
        p[:, ax] += t
        u, v = (ax + 1) % 3, (ax + 2) % 3
        four = []
        for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
            c = I.copy()
            c[:, u] -= du
            c[:, v] -= dv
            ok = ((c >= 0) & (c < n - 1)).all(1)
            np.add.at(at, tuple(c[ok].T), p[ok])
            np.add.at(hits, tuple(c[ok].T), 1)
            four.append((c, ok))
        ok = np.all([q[1] for q in four], 0)
        ids = np.stack([np.ravel_multi_index(tuple(np.where(ok[:, None], q[0], 0).T), tuple(n - 1)) for q in four], 1)[ok]
        flip = inside[tuple(a)][x][ok]
        quads.append(np.where(flip[:, None], ids, ids[:, ::-1]))
    used = hits.ravel() > 0
    index = np.cumsum(used) - 1
    V = at.reshape(-1, 3)[used] / hits.ravel()[used][:, None] * cell + lo
    return V.astype(float), index[np.concatenate(quads)]


smin = lambda a, b, k: np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)     # noqa: E731


def capsule(p, a, b, r, r2=None):
    a, b, r2 = np.array(a, float), np.array(b, float), r if r2 is None else r2
    t = np.clip(((p - a) @ (b - a)) / max((b - a) @ (b - a), 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) - (r + (r2 - r) * t)


def brick(p, size, r=0.0, at=(0, 0, 0)):
    q = np.abs(p - np.array(at, float)) - np.array(size, float) / 2 + r
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


# ================================================================ markers, prints, collision, clips
def mark(name, at, forward=(0, -1, 0), up=(0, 0, 1), parent=None):
    """An empty whose -Y looks along `forward` and whose Z is as near to `up` as it can be."""
    y, z = -Vector(forward).normalized(), Vector(up)
    z = (z - y * z.dot(y)).normalized()
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = .05
    ob.parent = parent.ob if isinstance(parent, Part) else parent or S.root
    ob.matrix_local = T(*at) @ Matrix((y.cross(z), y, z)).transposed().to_4x4()
    bpy.context.collection.objects.link(ob)
    return ob


def grip(name, at, knuckles, thumb, parent=None):
    """Hand marker, one frame for items and hands alike: Z towards the thumb, -Y out past the knuckles."""
    return mark(name, at, knuckles, thumb, parent)


def decal(part, art, at, out, up, w, h, depth=.01, **more):
    """A print on a part: `art` names a drawing of art.py. Centered at `at`, seen along `out`, its top towards `up`. more: what the ink is (see bake.py)."""
    o, u = Vector(out).normalized(), Vector(up)
    u = (u - o * u.dot(o)).normalized()
    S.decals.append(dict(part=part.name, art=art, at=list(at), right=list(u.cross(o)), up=list(u), out=list(o), w=w, h=h, depth=depth, **more))


def hull_all(parent=None, parts=None):
    """One convex shape around everything drawn so far that stands still."""
    bpy.context.view_layer.update()
    hull([p.ob.matrix_world @ v.co for p in parts or S.parts for v in p.bm.verts], parent)


def collide(size, at=(0, 0, 0), parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=(at if isinstance(at, Matrix) else T(*at)) @ Matrix.Diagonal((*size, 1)))
    _hull(bm, parent)


def hull(points, parent=None):
    """A convex shape around points, at most about 60 corners."""
    bm = bmesh.new()
    P = np.array(points, float)
    if len(P) > 60:                                                    # the farthest points in many directions
        d = np.random.default_rng(1).normal(size=(60, 3))
        P = P[np.unique((P @ d.T).argmax(0))]
    for p in P:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
    _hull(bm, parent)


def _hull(bm, parent):
    S.hulls += 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"Collision_{S.hulls:02d}")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(f"Collision_{S.hulls:02d}", me)
    ob.parent = parent.ob if isinstance(parent, Part) else parent or S.root
    bpy.context.collection.objects.link(ob)


def clip(name, part, prop, keys, linear=False):
    """keys: (seconds, value). Rotations in degrees."""
    ob = part.ob if isinstance(part, Part) else part
    ob.animation_data_create()
    act = bpy.data.actions.new(f"{name}_{ob.name}_{prop}")
    ob.animation_data.action = act
    for t, v in keys:
        setattr(ob, prop, [math.radians(a) for a in v] if prop == "rotation_euler" else v)
        ob.keyframe_insert(prop, frame=1 + t * 30)
    for c in act.fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR" if linear else "BEZIER"
            k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    ob.animation_data.action = None
    tr = ob.animation_data.nla_tracks.new()
    tr.name = name
    st = tr.strips.new(name, 1, act)
    if hasattr(st, "action_slot") and st.action_slot is None and act.slots:
        st.action_slot = act.slots[0]
    S.clips.setdefault(name, []).append((ob, prop, keys))
    k0 = keys[0][1]
    setattr(ob, prop, [math.radians(a) for a in k0] if prop == "rotation_euler" else k0)


# ================================================================ texture layout and export
def unwrap(angle=52, margin=5):
    obs = [p.ob for p in S.parts]
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
        o.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0, scale_to_bounds=False, correct_aspect=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    keep = [k for k, s in enumerate(S.specs) if s["kind"] in ("glass", "light", "screen", "flame")]
    for o in obs:                                                      # less texture for what is hardly seen
        me = o.data
        n = len(me.loops)
        uv, d, m, total = np.empty(n * 2, np.float32), np.empty(len(me.polygons), np.float32), np.empty(len(me.polygons), int), np.empty(len(me.polygons), int)
        me.uv_layers[0].data.foreach_get("uv", uv)
        me.attributes["dens"].data.foreach_get("value", d)
        me.polygons.foreach_get("material_index", m)
        me.polygons.foreach_get("loop_total", total)
        d = np.where(np.isin(m, keep), .02, d)                         # not painted
        uv = uv.reshape(-1, 2) * np.repeat(d, total)[:, None]
        me.uv_layers[0].data.foreach_set("uv", uv.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin / S.px, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def screen_uv(part, name):
    """A picture surface gets the whole square: its faces are laid out flat, X right and Z (or Y) up, 0 to 1."""
    me = part.ob.data
    k = next(i for i, s in enumerate(S.specs) if s["name"] == name)
    f = [p for p in me.polygons if p.material_index == k]
    co = np.array([me.vertices[v].co for p in f for v in p.vertices])
    n = np.abs(np.array(f[0].normal))
    u, v = [i for i in range(3) if i != int(n.argmax())]
    lo, hi = co.min(0), co.max(0)
    for p in f:
        for l, vi in zip(p.loop_indices, p.vertices):
            c = np.array(me.vertices[vi].co)
            me.uv_layers[0].data[l].uv = ((c[u] - lo[u]) / (hi[u] - lo[u]), (c[v] - lo[v]) / (hi[v] - lo[v]))


def finish(screens=()):
    """Writes the unpainted model and the recipes for bake.py."""
    for p in S.parts:
        p.done()
    unwrap()
    for part, name in screens:
        screen_uv(part, name)
    os.makedirs(RAW, exist_ok=True)
    for c in S.clips:
        for ob, prop, keys in S.clips[c]:
            setattr(ob, prop, [math.radians(a) for a in keys[0][1]] if prop == "rotation_euler" else keys[0][1])
    bpy.ops.object.select_all(action="SELECT")
    path = os.path.join(RAW, S.name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=bool(S.clips), export_animation_mode="NLA_TRACKS",
                              export_attributes=False, export_image_format="NONE", export_force_sampling=True, export_optimize_animation_size=False)
    tris = sum(len(p.ob.data.polygons) for p in S.parts)
    json.dump(dict(name=S.name, out=S.out, px=S.px, **S.look, mats=S.specs, decals=S.decals), open(path[:-4] + ".json", "w"))
    open(path[:-4] + ".todo", "w").close()                             # bake.py paints whatever has one of these
    BUILT.append(S.name)
    print("BUILT", S.name, "faces", tris, flush=True)


def build(names, make):
    """Builds each name with make(name). One that fails is reported, and the others go on. Painting is not done here: this run holds a place in the queue."""
    import traceback
    bad = 0
    for n in names:
        try:
            make(n)
        except Exception:
            bad += 1
            print("Error in", n, flush=True)
            traceback.print_exc()
    sys.exit(bad > 0)
