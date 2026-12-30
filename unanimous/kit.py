"""Shared build kit of the Assent: materials, a numpy mesh builder, docking data, clips, export and render staging.

Imported by every build_*.py here. Units are metres; the bow points along -Y in Blender (+Z forward in glTF).
"""
import math
import os
import random
import sys

sys.dont_write_bytecode = True
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FLEET = os.path.dirname(HERE)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FINAL = "final" in ARGS                               # full size and 48 samples; otherwise quick drafts
PICK = [a for a in ARGS if a != "final"]              # render numbers or part names; none given means everything
V = Vector
MATS = []
PORCELAIN, SHADE, BLACK, METAL, ROSE, EMBER, CABIN, TAKEN, RED, GREEN, WHITE, DIM = range(12)
SKIN_RGB = (.74, .725, .715)                          # porcelain; taken hulls fade to exactly this


def material(name, color, metallic=0.0, rough=0.5, glow=0.0, emit=None, alpha=1.0, both=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*(emit or color), 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = not both
    return m


def painted(name, metallic=.25, rough=.42):
    """Material whose color comes from the mesh's vertex colors."""
    m = material(name, (1, 1, 1), metallic, rough)
    n = m.node_tree.nodes.new("ShaderNodeVertexColor")
    n.layer_name = "Color"
    m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def fresh(seed=7):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    random.seed(seed)
    np.random.seed(seed)
    MATS.clear()
    MATS.extend([
        material("Porcelain", SKIN_RGB, .22, .36),
        material("Porcelain shade", (.40, .385, .385), .28, .45),
        material("Wet black", (.012, .011, .013), .35, .12),
        material("Pale metal", (.50, .47, .47), .95, .28),
        material("Rose light", (1, .60, .66), 0, .4, 3.0, (1, .30, .40)),
        material("Radiator glow", (.55, .20, .22), 0, .5, 1.1, (1, .24, .28)),
        material("Cabin light", (1, .72, .42), 0, .5, 2.0, (1, .62, .30)),
        painted("Taken hulls"),
        material("Port light", (1, .06, .03), 0, .5, 3.0),
        material("Starboard light", (.03, 1, .12), 0, .5, 3.0),
        material("Stern light", (1, 1, 1), 0, .5, 3.0),
        material("Unlit lamp", (.10, .085, .088), .2, .3)])


def add_mat(m):
    MATS.append(m)
    return len(MATS) - 1


# ---------------------------------------------------------------- mesh builder
class Geo:
    """Collects vertices and faces as arrays. Closed shapes turn their faces outward by themselves."""

    def __init__(self):
        self.v, self.f, self.m, self.c, self.n = [], [], [], [], 0

    def add(self, v, f, mat, inward=False, orient=True, color=None):
        """v: (n, 3). f: list of index tuples or an (m, k) array. mat: one index or one per face."""
        v = np.asarray(v, float).reshape(-1, 3)
        f = [tuple(q) for q in (f.tolist() if hasattr(f, "tolist") else f)]
        if orient:
            w, vol = v - v.mean(0), 0.0
            for q in f:
                a = w[q[0]]
                for i in range(1, len(q) - 1):
                    b, d = w[q[i]], w[q[i + 1]]
                    vol += a[0] * (b[1] * d[2] - b[2] * d[1]) - a[1] * (b[0] * d[2] - b[2] * d[0]) + a[2] * (b[0] * d[1] - b[1] * d[0])
            if (vol < 0) != inward:
                f = [q[::-1] for q in f]
        self.v.append(v)
        self.f += [tuple(i + self.n for i in q) for q in f]
        self.m += [mat] * len(f) if np.isscalar(mat) else list(mat)
        self.c.append(np.tile(SKIN_RGB, (len(v), 1)) if color is None else np.broadcast_to(np.asarray(color, float), (len(v), 3)))
        self.n += len(v)

    # ---- shapes
    def grid(self, P, mat, wrap_u=False, wrap_v=False, caps=(False, False), **kw):
        """P[i][k] points; joins neighbours. mat: one, a list with one per strip of k, or a tuple with one per strip of i."""
        P = np.asarray(P, float)
        n, r = P.shape[:2]
        i, k = np.meshgrid(np.arange(n if wrap_u else n - 1), np.arange(r if wrap_v else r - 1), indexing="ij")
        i, k = i.ravel(), k.ravel()
        a, b = (i + 1) % n, (k + 1) % r
        f = np.stack([i * r + k, i * r + b, a * r + b, a * r + k], 1).tolist()
        m = [mat] * len(f) if np.isscalar(mat) else [mat[q] for q in (i if isinstance(mat, tuple) else k)]
        cap = mat if np.isscalar(mat) else mat[0]
        if caps[0] is not False:
            f.append(tuple(range(r))[::-1])
            m.append(cap if caps[0] is True else caps[0])
        if caps[1] is not False:
            f.append(tuple((n - 1) * r + q for q in range(r)))
            m.append(cap if caps[1] is True else caps[1])
        self.add(P.reshape(-1, 3), f, m, **kw)

    def rings(self, rings, mat, caps=(True, True), **kw):
        """Closed loops of points joined into a solid. mat: one, or one per step between loops."""
        P = np.asarray([[tuple(p) for p in r] for r in rings], float)
        n, r = P.shape[:2]
        f, m = [], []
        for i in range(n - 1):
            for k in range(r):
                f.append((i * r + k, i * r + (k + 1) % r, (i + 1) * r + (k + 1) % r, (i + 1) * r + k))
                m.append(mat if np.isscalar(mat) else mat[i])
        first, last = (mat, mat) if np.isscalar(mat) else (mat[0], mat[-1])
        if caps[0] is not False and caps[0] is not None:
            f.append(tuple(range(r))[::-1])
            m.append(first if caps[0] is True else caps[0])
        if caps[1] is not False and caps[1] is not None:
            f.append(tuple((n - 1) * r + q for q in range(r)))
            m.append(last if caps[1] is True else caps[1])
        self.add(P.reshape(-1, 3), f, m, **kw)

    def lathe(self, M, prof, mat, caps=(True, True), n=16, sx=1.0, sy=1.0, **kw):
        """Revolves (height, radius) pairs about local Z of frame M."""
        a = 2 * np.pi * np.arange(n) / n
        self.rings([at(M, np.stack([r * sx * np.cos(a), r * sy * np.sin(a), np.full(n, h)], 1)) for h, r in prof], mat, caps, **kw)

    def box(self, M, size, mat, bevel=0.0, center=(0, 0, 0), **kw):
        x, y, z = (s / 2 for s in size)
        b = min(bevel, x * .9, y * .9, z * .9)
        c = np.array(center)
        if b:
            ring = lambda e, h: [(x - e, -y + b, h), (x - e, y - b, h), (x - b, y - e, h), (-x + b, y - e, h),
                                 (-x + e, y - b, h), (-x + e, -y + b, h), (-x + b, -y + e, h), (x - b, -y + e, h)]
            rows = [ring(b * .8, -z), ring(0, -z + b), ring(0, z - b), ring(b * .8, z)]
        else:
            rows = [[(x, -y, h), (x, y, h), (-x, y, h), (-x, -y, h)] for h in (-z, z)]
        self.rings([at(M, np.array(r) + c) for r in rows], mat, **kw)

    def tube(self, a, b, r, mat, n=6, r2=None):
        a, b = V(a), V(b)
        self.lathe(aim(a, b - a), [(0, r), ((b - a).length, r if r2 is None else r2)], mat, n=n)

    def wire(self, pts, r, mat, n=6, closed=False):
        """Round bar along a list of points."""
        P = np.asarray([tuple(p) for p in pts], float)
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
        u = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < .9 else (1, 0, 0))
        rows, a = [], 2 * np.pi * np.arange(n) / n
        rr = np.broadcast_to(r, len(P))
        for p, t, q in zip(P, T, rr):
            u = u - t * u.dot(t)
            u /= np.linalg.norm(u)
            w = np.cross(t, u)
            rows.append(p + q * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
        self.grid(rows, mat, wrap_u=closed, wrap_v=True, caps=(False, False) if closed else (True, True))

    def slab(self, M, pts, h0, h1, mat, inset=0.0, side=None, bottom=True):
        """Flat plate: outline in local XY, from height h0 to h1, its top drawn in by `inset`."""
        p = np.asarray(pts, float)
        c = p.mean(0)
        d = p - c
        top = c + d * (1 - inset / np.maximum(np.linalg.norm(d, axis=1), 1e-6))[:, None]
        lift = lambda q, h: at(M, np.column_stack([q, np.full(len(q), h)]))
        s = mat if side is None else side
        self.rings([lift(p, h0), lift(top, h1)], [s], (s if bottom else None, mat))

    def quad(self, pts, mat, **kw):
        kw.setdefault("orient", False)
        self.add([tuple(p) for p in pts], [tuple(range(len(pts)))], mat, **kw)

    def torus(self, M, R, r, mat, n=32, k=8, sx=1.0, a0=0.0, a1=2 * math.pi, squash=1.0):
        full = abs(a1 - a0 - 2 * math.pi) < 1e-6
        t = a0 + (a1 - a0) * np.arange(n if full else n + 1) / n
        s = 2 * np.pi * np.arange(k) / k
        P = np.stack([(R + r * np.cos(s))[None] * np.cos(t)[:, None] * sx, (R + r * np.cos(s))[None] * np.sin(t)[:, None],
                      np.tile(r * squash * np.sin(s), (len(t), 1))], -1)
        self.grid(at(M, P.reshape(-1, 3)).reshape(P.shape), mat, wrap_u=full, wrap_v=True, caps=(False, False) if full else (True, True))

    def ball(self, M, size, mat, n=16, m=10, **kw):
        t = np.linspace(0, np.pi, m + 1)[1:-1]
        a = 2 * np.pi * np.arange(n) / n
        sx, sy, sz = (size,) * 3 if np.isscalar(size) else size
        rows = [np.stack([sx * np.sin(q) * np.cos(a), sy * np.sin(q) * np.sin(a), np.full(n, sz * np.cos(q))], 1) for q in t]
        v = np.vstack([*rows, [[0, 0, sz]], [[0, 0, -sz]]])
        L = len(t)
        f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(L - 1) for k in range(n)]
        N, S, e = L * n, L * n + 1, (L - 1) * n
        f += [((k + 1) % n, k, N) for k in range(n)] + [(e + k, e + (k + 1) % n, S) for k in range(n)]
        self.add(at(M, v), f, mat, **kw)

    def paste(self, other, M=None):
        """Adds another Geo, moved by M."""
        for v, c in zip(other.v, other.c):
            self.v.append(at(M, v) if M is not None else v)
            self.c.append(c)
        self.f += [tuple(i + self.n for i in q) for q in other.f]
        self.m += other.m
        self.n += other.n

    def look(self, start, point, toward=True):
        """Turns the open surfaces added since face `start` to face toward a point, or away from it."""
        v, c = np.vstack(self.v), np.array(tuple(point), float)
        for i in range(start, len(self.f)):
            q = self.f[i]
            p = v[list(q)]
            n = sum(np.cross(p[j] - p[0], p[j + 1] - p[0]) for j in range(1, len(q) - 1))
            if (n @ (c - p.mean(0)) > 0) != toward:
                self.f[i] = q[::-1]

    def sheet(self, P, mat, point, toward=True, **kw):
        """Open surface seen from one side only."""
        k = len(self.f)
        self.grid(P, mat, orient=False, **kw)
        self.look(k, point, toward)

    # ---- result
    def mesh(self, name, angle=35):
        co = np.vstack(self.v)
        me = bpy.data.meshes.new(name)
        me.from_pydata(co.tolist(), [], self.f)
        used = sorted(set(self.m))
        table = {u: i for i, u in enumerate(used)}
        for u in used:
            me.materials.append(MATS[u])
        me.polygons.foreach_set("material_index", np.array([table[q] for q in self.m], np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(self.f), bool))
        me.update()
        me.set_sharp_from_angle(angle=math.radians(angle))
        if TAKEN in used:
            layer = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
            col = np.vstack(self.c)
            layer.data.foreach_set("color", np.column_stack([col, np.ones(len(col))]).astype(np.float32).ravel())
        box_uv(me)
        return me

    def tris(self):
        return sum(len(q) - 2 for q in self.f)

    def obj(self, name, parent=None, location=(0, 0, 0), angle=35):
        return link(bpy.data.objects.new(name, self.mesh(name, angle)), parent, location)


def box_uv(me, scale=.1):
    """Each face is unwrapped along its main direction, in tenths of a metre, so textures keep an even size."""
    n = len(me.loops)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    vi = np.empty(n, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    nor = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("normal", nor)
    total = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", total)
    ax = np.repeat(np.abs(nor.reshape(-1, 3)).argmax(1), total)
    p = co[vi]
    uv = np.where((ax == 0)[:, None], p[:, [1, 2]], np.where((ax == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])) * scale
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())


def at(M, pts):
    """Moves an (n, 3) array by a Matrix."""
    pts = np.asarray(pts, float)
    if M is None:
        return pts
    a = np.array(M)
    return pts @ a[:3, :3].T + a[:3, 3]


def aim(loc, direction, up=None):
    """Frame at a point with local Z along a direction; with `up`, local Y leans toward it."""
    z = V(direction).normalized()
    if up is None:
        return Matrix.Translation(V(loc)) @ z.to_track_quat("Z", "Y").to_matrix().to_4x4()
    x = V(up).cross(z).normalized()
    return frame(loc, x, z.cross(x), z)


def frame(loc, x, y, z):
    m = Matrix((V(x), V(y), V(z))).transposed().to_4x4()
    m.translation = V(loc)
    return m


def T(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def R(deg, axis):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def rect(x, y, lx, ly):
    return [(x - lx / 2, y - ly / 2), (x + lx / 2, y - ly / 2), (x + lx / 2, y + ly / 2), (x - lx / 2, y + ly / 2)]


def oval(lx, ly, p=2.6, n=32, x=0.0, y=0.0):
    """Superellipse outline: p of 2 is an ellipse, higher is squarer."""
    a = 2 * np.pi * np.arange(n) / n
    c, s = np.cos(a), np.sin(a)
    return np.column_stack([x + lx / 2 * np.sign(c) * np.abs(c) ** (2 / p), y + ly / 2 * np.sign(s) * np.abs(s) ** (2 / p)])


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- fittings every asset shares
def docking_collar(g, M, plinth=1.55):
    """The fleet's common collar: 2.4 m across, 1.6 m clear, 12 bolts. Its mating face lies at local z = 0."""
    g.lathe(M, [(-.70, plinth + .45), (-.52, plinth), (-.34, 1.10), (-.20, 1.10), (-.18, 1.2), (0, 1.2), (0, .80), (-.30, .80)],
            [PORCELAIN, PORCELAIN, BLACK, METAL, METAL, METAL, BLACK], (None, None), 28)
    g.lathe(M @ T(0, 0, -.32), [(0, .80), (.04, .76), (.05, .2)], [SHADE, PORCELAIN], (None, PORCELAIN), 24)
    for i in range(12):
        a = 2 * math.pi * (i + .5) / 12
        g.lathe(M @ T(math.cos(a), math.sin(a), 0), [(-.03, .055), (.03, .05)], BLACK, n=6)
    g.torus(M @ T(0, 0, -.27), .66, .025, ROSE, 24, 4)


def running_light(g, M, mat, k=1.0):
    g.lathe(M, [(0, .30 * k), (.10 * k, .26 * k), (.12 * k, .16 * k), (.26 * k, .10 * k)], [PORCELAIN, BLACK, mat], (None, mat), 12)


def shield_node(g, M, r=1.0):
    """Flush shield emitter: a porcelain bead ringed with rose, set in a black seat."""
    g.lathe(M, [(-.1 * r, 1.55 * r), (.10 * r, 1.45 * r), (.10 * r, 1.12 * r), (.02 * r, 1.08 * r), (.10 * r, .95 * r), (.34 * r, .62 * r), (.42 * r, .15 * r)],
            [PORCELAIN, BLACK, BLACK, ROSE, PORCELAIN, PORCELAIN], (None, PORCELAIN), 20)


def handrail(g, pts, ups, h=.32, r=.035):
    """Continuous spacewalk rail through surface points, a stanchion at each."""
    tops = [V(p) + V(n) * h for p, n in zip(pts, ups)]
    for p, q in zip(pts, tops):
        g.tube(p, q, r, METAL, 4)
    g.wire(tops, r * 1.15, PORCELAIN, 5)
    return tops


def window_row(g, M, x0, x1, y, lit=.8, z=.05, step=1.6, backing=True):
    """One deck line of half-metre by nine-tenths windows, sunk between black sills. Local Y is up on the wall."""
    if backing:
        g.slab(M, rect((x0 + x1) / 2, y, x1 - x0, .95), 0, z * .6, BLACK, .03, bottom=False)
    count = int((x1 - x0) / step)
    for i in range(count):
        if random.random() < lit:
            x = (x0 + x1) / 2 + (i - (count - 1) / 2) * step
            g.quad([M @ V((*p, z)) for p in rect(x, y, .90, .50)], CABIN)


# ---------------------------------------------------------------- energy
def drift(h, w, seed, folds=5, warp=.12):
    """Seamless slow currents, 0 to 1: long smooth strands that wander and never cross."""
    rng = np.random.default_rng(seed)
    x, y = np.arange(w) / w, np.arange(h)[:, None] / h
    bend = sum(warp / f * np.sin(2 * np.pi * (f * x + g * y + rng.random())) for f, g in ((1, 1), (2, -1), (3, 1), (1, 2)))
    out = np.zeros((h, w))
    for k in range(1, 4):
        s = np.sin(2 * np.pi * (folds * k * y + k * bend * folds + rng.random()))
        out += np.clip(s, 0, 1) ** (10 / k) / k
    fade = .55 + .45 * np.sin(2 * np.pi * (x * 2 + y + rng.random())) * np.sin(2 * np.pi * (y - x + rng.random()))
    return np.clip(out * fade, 0, 1)


def energy_material(name, alpha, glow, low=(.96, .62, .66), high=(1.0, .84, .86)):
    """Rose light whose color and opacity follow an h by w array, packed as a PNG so it travels in the glTF."""
    a = np.clip(alpha, 0, 1)
    px = np.empty((*a.shape, 4), np.float32)
    for c in range(3):
        px[..., c] = low[c] + (high[c] - low[c]) * a ** 1.4
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), glow=glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return add_mat(m)


def field_material():
    v = np.linspace(0, 1, 256)[:, None]
    return energy_material("Bay force field", .02 + .10 * drift(256, 256, 21) * (1 - v * .5) + .6 * np.exp(-v / .02) + .18 * np.exp(-v / .10), 1.5)


def bay_field(name, parent, M, outline, mat):
    """Nearly clear sheet over an opening, V running from the bright rim to the middle."""
    p = np.asarray(outline, float)
    n, c, levels = len(p), p.mean(0), (0, .05, .15, .4, 1)
    me = bpy.data.meshes.new(name)
    rows = [at(M, np.column_stack([p + (c - p) * v * .995, np.zeros(n)])) for v in levels]
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(4) for k in range(n)]
    me.from_pydata(np.vstack(rows).tolist(), [], f)
    me.materials.append(MATS[mat])
    uv = [(u / n * 6, levels[i + d]) for i in range(4) for k in range(n) for u, d in ((k, 0), (k + 1, 0), (k + 1, 1), (k, 1))]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uv, np.float32).ravel())
    return link(bpy.data.objects.new(name, me), parent)


# ---------------------------------------------------------------- objects and nodes
def link(ob, parent=None, location=None):
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    if location is not None:
        ob.location = location
    return ob


def inst(name, mesh, parent, M=None):
    ob = link(bpy.data.objects.new(name, mesh), parent)
    if M is not None:
        ob.matrix_basis = M
    return ob


def empty(name, parent, M=None, size=.5):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size, ob.empty_display_type = size, "ARROWS"
    link(ob, parent)
    if M is not None:
        ob.matrix_basis = M if isinstance(M, Matrix) else Matrix.Translation(V(M))
    return ob


def facing(name, parent, loc, forward, up=(0, 0, 1), size=.5):
    """Marker whose -Y axis points along `forward` and whose +Z leans toward `up`."""
    f, u = V(forward).normalized(), V(up)
    if abs(f.dot(u.normalized())) > .98:
        u = V((0, 1, 0)) if abs(f.y) < .9 else V((1, 0, 0))
    x = (-f).cross(u).normalized()
    return empty(name, parent, frame(loc, x, -f, x.cross(-f)), size)


def collider(name, parent, points, M=None):
    """Convex hull for physics. Hidden in renders, exported with everything else."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(tuple(p))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    box_uv(me)
    ob = link(bpy.data.objects.new(name, me), parent)
    if M is not None:
        ob.matrix_basis = M
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def box_points(center, size, M=None):
    M = M or Matrix()
    return [M @ (V(center) + V((a * size[0] / 2, b * size[1] / 2, c * size[2] / 2))) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]


def is_helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def visible_meshes(root):
    return [o for o in root.children_recursive if o.type == "MESH" and not is_helper(o)]


def triangles(root):
    total = 0
    for ob in visible_meshes(root):
        n = np.empty(len(ob.data.polygons), np.int32)
        ob.data.polygons.foreach_get("loop_total", n)
        total += int((n - 2).sum())
    return total


def corners(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    return [o.evaluated_get(deps).matrix_world @ V(v) for o in objects for v in o.bound_box]


# ---------------------------------------------------------------- propulsion proof
def nnls(A, b):
    n = A.shape[1]
    x, used = np.zeros(n), np.zeros(n, bool)
    for _ in range(8 * n):
        w = A.T @ (b - A @ x)
        w[used] = -1
        if used.all() or w.max() < 1e-9:
            break
        used[w.argmax()] = True
        while True:
            z = np.zeros(n)
            z[used] = np.linalg.lstsq(A[:, used], b, rcond=None)[0]
            if z[used].min() > 0:
                break
            bad = used & (z <= 0)
            x = x + min(x[bad] / (x[bad] - z[bad] + 1e-15)) * (z - x)
            used &= x > 1e-10
            if not used.any():
                break
        x = z if used.any() else np.zeros(n)
    return float(np.linalg.norm(A @ x - b)), x


def check_propulsion(root, arm, center=(0, 0, 0)):
    """The marked nozzles must push and turn the vessel both ways on every axis, pure in each case."""
    bpy.context.view_layer.update()
    cols = {"RCS": [], "Main": []}
    for ob in root.children_recursive:
        kind = ob.name.split("_")[0]
        if ob.type == "EMPTY" and kind in cols:
            push = ob.matrix_world.to_3x3().normalized() @ V((0, 1, 0))
            cols[kind].append([*push, *((ob.matrix_world.translation - V(center)).cross(push) / arm)])
    A = np.array(cols["RCS"]).T
    worst = max(nnls(A, s * np.eye(6)[i])[0] for i in range(6) for s in (1, -1))
    print(f"CHECK propulsion RCS: {A.shape[1]} nozzles, worst residual {worst:.1e}", "OK" if worst < 1e-6 else "FAIL")
    if cols["Main"]:
        A = np.array(cols["Main"]).T
        res = nnls(A, np.array([0, -1, 0, 0, 0, 0.]))[0]
        print(f"CHECK propulsion Main: {A.shape[1]} engines, straight push with no turning, residual {res:.1e}", "OK" if res < 1e-6 else "off center (trimmed by RCS)")


# ---------------------------------------------------------------- clips
def animate(ob, clip, path, keys, smooth=True):
    """Keys one channel and stores it on an NLA track; same-named tracks export as one clip."""
    if path == "rotation_quaternion":
        ob.rotation_mode = "QUATERNION"
    home = getattr(ob, path).copy()
    for f, v in keys:
        setattr(ob, path, v)
        ob.keyframe_insert(path, frame=f)
    setattr(ob, path, home)
    ad = ob.animation_data
    act = ad.action
    act.name = f"{clip}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER" if smooth else "LINEAR"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = clip
    st = track.strips.new(clip, int(keys[0][0]), act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
    track.mute = True


def only(*clips):
    """Leaves just the named clips playing in renders; a trailing * matches any ending."""
    for ob in bpy.data.objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = not any(tr.name == c or (c.endswith("*") and tr.name.startswith(c[:-1])) for c in clips)


def export(path, root, extra=()):
    scene = bpy.context.scene
    scene.frame_set(1)
    for ob in bpy.data.objects:
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [root, *root.children_recursive, *extra]:
        ob.hide_set(False)
        ob.select_set(True)
    full = os.path.join(HERE, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=full, export_format="GLB", use_selection=True, export_apply=False, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_vertex_color="MATERIAL")
    only()
    print("EXPORT", path, f"{os.path.getsize(full) / 1e6:.1f} MB, {triangles(root):,} triangles")


def bring_in(path, base=None):
    """Imports a .glb for a render or fit check and returns its root."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(base or HERE, path))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if is_helper(o) or o.name.startswith("Icosphere"):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for tr in o.animation_data.nla_tracks:
                tr.mute = True
    bpy.context.view_layer.update()
    root = next(o for o in new if o.parent is None and not o.name.startswith("Icosphere"))
    root.rotation_mode = "XYZ"
    return root


def discard(*roots):
    for r in roots:
        for ob in [*r.children_recursive, r]:
            bpy.data.objects.remove(ob)


# ---------------------------------------------------------------- render staging, never exported
class Stage:
    def __init__(self, lens=55, bloom=.28, small=(800, 450), key=3.4):
        s = self.scene = bpy.context.scene
        world = bpy.data.worlds.new("Space")
        s.world = world
        world.use_nodes = True
        nt = world.node_tree
        coord, vor, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB"))
        vor.inputs["Scale"].default_value = 130
        a, b = ramp.color_ramp.elements
        a.position, a.color = .022, (.9, .88, .88, 1)
        b.position, b.color = .06, (.005, .008, .018, 1)
        nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
        nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
        self.key = self.sun("Key", key, (1, .95, .89))
        self.rim = self.sun("Rim", 2.0, (.74, .84, 1))
        self.fill = self.sun("Fill", .38, (.94, .92, 1), 40)
        s.use_nodes = True
        ct = s.node_tree
        layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
        comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
        glare = ct.nodes.new("CompositorNodeGlare")
        glare.glare_type = "BLOOM"
        for k, val in (("Threshold", 1.2), ("Strength", bloom), ("Size", .4)):
            if k in glare.inputs:
                glare.inputs[k].default_value = val
        ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
        ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
        self.cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        self.cam.data.lens, self.cam.data.clip_end = lens, 60000
        s.collection.objects.link(self.cam)
        s.camera = self.cam
        s.render.engine = "BLENDER_EEVEE_NEXT"
        s.eevee.taa_render_samples = 48 if FINAL else 16
        s.eevee.use_raytracing = True
        s.view_settings.view_transform = "AgX"
        s.view_settings.look = "AgX - Medium High Contrast"
        self.size(1600, 900, small)
        os.makedirs(os.path.join(HERE, "renders"), exist_ok=True)

    def size(self, w, h, small=None):
        self.scene.render.resolution_x, self.scene.render.resolution_y = (w, h) if FINAL else (small or (w // 2, h // 2))

    def plain(self, color=(.20, .20, .205), strength=1.0):
        nt = self.scene.world.node_tree
        bg = nt.nodes["Background"]
        for l in list(bg.inputs["Color"].links):
            nt.links.remove(l)
        bg.inputs["Color"].default_value = (*color, 1)
        bg.inputs["Strength"].default_value = strength

    def studio(self, portrait=True):
        """Plain mid-gray sweep for people and their equipment."""
        self.size(*((900, 1200) if portrait else (1600, 900)))
        self.plain()
        prof = [(-14, 0)] + [(5 + 4 * math.sin(a), 4 - 4 * math.cos(a)) for a in (math.pi / 24 * i for i in range(13))] + [(9, 16)]
        g = Geo()
        g.grid([[(x, y, z) for x in (-30, 30)] for y, z in prof], add_mat(material("Studio gray", (.21, .21, .215), 0, .9, both=True)), orient=False)
        self.floor = g.obj("StudioFloor")
        self.fill.data.energy = 1.0
        return self

    def person(self, view, key, rim, points, fill=.87):
        """Whole figure at about 85% of the picture height, floor swept round behind it."""
        self.floor.rotation_euler.z = math.atan2(view[1], view[0]) + math.pi / 2
        self.frame_up(view, key, rim, points, 0)
        c = sum(points, V()) / len(points)
        self.cam.location = c + (self.cam.location - c) / fill

    def sun(self, name, energy, color, angle=2):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.color, d.angle = energy, color, math.radians(angle)
        return link(bpy.data.objects.new(name, d))

    def point(self, loc, energy, color=(1, .62, .36), size=1.0):
        d = bpy.data.lights.new("Glow", "POINT")
        d.energy, d.color, d.shadow_soft_size = energy, color, size
        return link(bpy.data.objects.new("Glow", d), None, loc)

    def area(self, loc, target, energy, size, color=(1, .95, .92)):
        d = bpy.data.lights.new("Panel", "AREA")
        d.energy, d.color, d.shape = energy, color, "RECTANGLE"
        d.size, d.size_y = size if hasattr(size, "__len__") else (size, size)
        ob = link(bpy.data.objects.new("Panel", d), None, loc)
        ob.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    def light(self, key, rim, fill):
        for lamp, d in ((self.key, key), (self.rim, rim), (self.fill, fill)):
            lamp.rotation_euler = (-V(d)).to_track_quat("-Z", "Y").to_euler()

    def frame_up(self, view, key, rim, points, margin=.05):
        self.cam.rotation_euler = (-V(view)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        loc, _ = self.cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for v in points for c in v])
        back = self.cam.matrix_world.to_3x3() @ V((0, 0, 1))
        self.cam.location = loc + back * (loc - sum(points, V()) / len(points)).length * margin
        self.light(key, rim, view)

    def look_from(self, loc, target, lens=None, up=None):
        loc, d = V(loc), (V(target) - V(loc)).normalized()
        if up is None:
            self.cam.matrix_world = Matrix.Translation(loc) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
        else:
            x = d.cross(V(up)).normalized()
            self.cam.matrix_world = frame(loc, x, x.cross(d), -d)
        if lens:
            self.cam.data.lens = lens

    def shoot(self, name):
        self.scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
        bpy.ops.render.render(write_still=True)


def wanted(name):
    """Script arguments such as  1 7 final  limit which renders or parts are made."""
    return not PICK or name.split("_")[0] in PICK or name in PICK
