"""Builds Unanimous, the great ship of the Assent, from nothing but hull.py and taken_library.npz.

    python ../tools/run_blender.py build_ship.py                     model, both lighter versions, all draft pictures
    python ../tools/run_blender.py build_ship.py glb                 model only (writes unanimous.glb and unanimous.blend)
    python ../tools/run_blender.py build_ship.py lod1  |  lod2       one lighter version
    python ../tools/run_blender.py build_ship.py 1 4 final           named pictures from the saved .blend, full size

One surface and one edge. What it takes in enters at the broad front, is carried round the loop, and has no color, outline or
inside of its own left by the time it comes back to where it started, two trips later.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hull
from hull import FULL, half_speed, half_thick, half_width
from kit import *

LIB = np.load(os.path.join(HERE, "taken_library.npz"))
START = 2.95                                          # where the newest arrivals lie
SEAM, DEPTH = 11.0, 8.0                               # half width and depth of the black channel that is also the drive's coil
BAYS = [("Intake", 3.13, 84, 190, 62, 48), ("Intake", 3.61, 92, 150, 54, 46), ("Intake", 4.00, 88, 112, 46, 42)]      # U, v, length, width, depth
ENVOY = (2.72, 62, 40, 15, 30)                        # the envoy's bay: U, v, width, height, depth
QUORUM = (1.50, 46)                                   # the chamber where the ship thinks
QUORUM_SIZE = (34.0, 17.0, 9.0)
LOCKS = [(1.36, 58), (2.86, 40)]
PORTS = [(1.64, 60), (2.60, 78), (2.52, -58), (4.45, -92), (8.9, 118), (12.1, 34)]
progress = lambda U: ((U - START) % FULL) / FULL
M4 = lambda a: Matrix(a.tolist())


def frame_at(U, v=0.0, h=0.0, yaw=0.0):
    return M4(hull.place(U, v, h, yaw))


def upright(U, v, h=0.0):
    """Frame on the skin with Z out, Y as near as possible to the ship's up, X level."""
    m = hull.place(U, v, h)
    z = V(m[:3, 2])
    y = V((0, 0, 1)) - z * z.z
    y.normalize()
    return frame(m[:3, 3], y.cross(z), y, z)


# ---------------------------------------------------------------- skin
def skin(steps, fine=True):
    """The whole porcelain surface as one closed mesh: each ring runs up one side of the band and back along the other."""
    q = [-1, -.985, -.945, -.875, -.78, -.66, -.52, -.38] if fine else [-1, -.93, -.75, -.45]
    u = np.linspace(0, 2 * np.pi, steps, endpoint=False)
    hw = half_width(u)[:, None]

    def side(U):
        """Rows of (metres across, height) for one face; the channel keeps its width while the band changes."""
        left = np.array(q)[None] * hw
        line = [-.62 * hw - 1.6, -.62 * hw + 1.6] if fine else []
        cols = [left, *line]
        cols = np.concatenate([left, *line], 1) if fine else left
        cols = np.sort(cols, 1)
        mid = np.tile([[-SEAM - 9, -SEAM - 1.5, -SEAM, SEAM, SEAM + 1.5, SEAM + 9]] if fine else [[-SEAM, -SEAM, SEAM, SEAM]], (len(u), 1))
        drop = np.array([0, .9, -DEPTH, -DEPTH, .9, 0] if fine else [0, -DEPTH, -DEPTH, 0.])
        v = np.concatenate([cols, mid, -cols[:, ::-1]], 1)
        h = np.concatenate([np.zeros(cols.shape[1]), drop, np.zeros(cols.shape[1])])
        return v, h

    v, h = side(u)
    n = v.shape[1]
    a = hull.surface(u[:, None], v, h[None])
    b = hull.surface(u[:, None] + 2 * np.pi, v, h[None])
    ring = np.concatenate([a[:, :-1], b[:, :-1]], 1)     # the last point of one side is the first of the other
    r = ring.shape[1]
    half = r // 2
    mats = np.full(half, PORCELAIN)
    c = int(np.flatnonzero(h < 0)[0])
    mats[c - 1:c + 2] = BLACK
    if fine:
        k = int(np.argmin(np.abs(v[0] + .62 * hw[0] + 1.6)))
        mats[k] = BLACK
        mats[half - 1 - k] = BLACK
    f, m = [], []
    for i in range(steps):
        j, shift = (i + 1) % steps, half if i == steps - 1 else 0
        for k in range(r):
            l = (k + 1) % r
            f.append((i * r + k, i * r + l, j * r + (l + shift) % r, j * r + (k + shift) % r))
            m.append(int(mats[k % half]))
    g = Geo()
    g.add(ring.reshape(-1, 3), f, m)
    return g


def carve(ob, cutters):
    """Cuts real openings; the walls inside keep the cutter's own material."""
    for c in cutters:
        mod = ob.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object, mod.material_mode = "DIFFERENCE", "EXACT", c, "TRANSFER"
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    for l in list(me.uv_layers):
        me.uv_layers.remove(l)
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)
    me.name = ob.name
    me.set_sharp_from_angle(angle=math.radians(32))
    box_uv(me)
    for c in cutters:
        bpy.data.objects.remove(c)


# ---------------------------------------------------------------- what has been taken in
def outline(pts, n=30, grow=0.0):
    """Even points round the convex outline of a flat cloud."""
    p = sorted(map(tuple, np.round(pts, 2)))
    def chain(it):
        out = []
        for q in it:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    h = np.array(chain(p) + chain(p[::-1]))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.roll(h, -1, 0) - h, axis=1))]
    t = np.linspace(0, d[-1], n, endpoint=False)
    c = np.vstack([h, h[:1]])
    p = np.stack([np.interp(t, d, c[:, i]) for i in (0, 1)], 1)
    for _ in range(3):
        p = (np.roll(p, 1, 0) + 2 * p + np.roll(p, -1, 0)) / 4
    c = p.mean(0)
    return p + (p - c) / np.linalg.norm(p - c, axis=1)[:, None] * grow


def taken(name, tag, fade, bend=None, windows=True):
    """One absorbed ship or building. fade 0 keeps its paint, 1 is porcelain; its foot is always porcelain already.
    bend maps local points onto the hull, for pieces too long to lie flat."""
    v, f, c = LIB[f"{name}_{tag}_v"].astype(float), LIB[f"{name}_{tag}_f"], LIB[f"{name}_{tag}_c"].astype(float)
    lum = c.mean(1, keepdims=True)
    c = np.clip(c * 1.15 + (lum - c) * .10, 0, 1)
    g = Geo()
    P = v[f].reshape(-1, 3)                           # split, so each facet keeps its own paint
    k = (smoothstep(3, 15, P[:, 2]) * (1 - fade))[:, None]
    col = np.repeat(c, 3, 0) * k + np.array(SKIN_RGB) * (1 - k)
    ring = outline(v[np.abs(v[:, 2]) < 7][:, :2], 26 if tag == "a" else 20)
    mid = ring.mean(0)
    d = (ring - mid) / np.linalg.norm(ring - mid, axis=1)[:, None]
    lip = [np.column_stack([ring + d * o, np.full(len(ring), h)]) for o, h in ((18, -4), (9, .4), (3.5, 2.6), (0, 3.4), (-4, -3))]
    panes = []
    if windows and f"{name}_w" in LIB:
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
        for w in LIB[f"{name}_w"][:22 if tag == "a" else 9].astype(float):
            hit = tree.ray_cast(V(w[:3] + w[3:] * 7), V(-w[3:]))
            if hit[0] is None or hit[0].z < 5:
                continue
            m = aim(hit[0] + hit[1] * .12, hit[1], (0, 0, 1) if abs(hit[1].z) < .8 else (0, 1, 0))
            for x in (-1.6, 0, 1.6):
                panes.append([m @ V((*p, 0)) for p in rect(x, 0, 1.0, .6)])
    go = (lambda q: bend(np.asarray(q, float))) if bend else (lambda q: q)
    w, inv = np.unique(np.round(np.column_stack([P, col]), 3), axis=0, return_inverse=True)
    g.add(go(w[:, :3]), inv.reshape(-1, 3), TAKEN, orient=False, color=w[:, 3:])
    g.grid(go(np.array(lip).reshape(-1, 3)).reshape(5, -1, 3), PORCELAIN, wrap_v=True, orient=False)
    for p in panes:
        g.quad(go(np.array([tuple(q) for q in p])), CABIN)
    return g


def ghost(name, k):
    """Only a soft swelling is left of it."""
    H, s = LIB[f"{name}_h"].astype(float) * k, LIB[f"{name}_s"]
    U, W = H.shape
    pick_u, pick_w = np.linspace(0, U - 1, 13).round().astype(int), np.linspace(0, W - 1, 8).round().astype(int)
    H = H[np.ix_(pick_u, pick_w)]
    x, y = np.linspace(-.62, .62, len(pick_u)) * s[0], np.linspace(-.72, .72, len(pick_w)) * s[1]
    P = np.stack([*np.meshgrid(x, y, indexing="ij"), np.minimum(H, 13) + .25], -1)
    P[[0, -1], :, 2] = -5
    P[:, [0, -1], 2] = -4
    g = Geo()
    g.grid(P, PORCELAIN, orient=False)
    if g_normal(P) < 0:
        g.f = [q[::-1] for q in g.f]
    return g


def g_normal(P):
    a, b = P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]
    return np.cross(b, a)[2]


class Cargo:
    """Finds room on the skin for each piece and remembers what is already lying there."""

    def __init__(self):
        self.p, self.r = np.zeros((0, 3)), np.zeros(0)

    def block(self, U, v, length, width, yaw=0.0, gap=6.0, test=True):
        n = max(1, int(np.ceil(length / max(width, 1) * 1.6)))
        m = hull.place(U, v, 0, yaw)
        t = (np.arange(n) - (n - 1) / 2) / max(n, 1) * length
        s = half_speed(U)
        du, dv = t * math.cos(math.radians(yaw)) / s, t * math.sin(math.radians(yaw))
        r = width * .5 + gap
        us, vs = U + du, v + dv
        if test:
            if (np.abs(vs) < SEAM + 2 + width * .5).any() or (np.abs(vs) + width * .46 > half_width(us) * .97).any():
                return False
        P = hull.surface(us, vs)
        if test and len(self.p):
            d = np.linalg.norm(self.p[:, None] - P[None], axis=2)
            if (d < self.r[:, None] + r).any():
                return False
        self.p, self.r = np.vstack([self.p, P]), np.r_[self.r, np.full(n, r)]
        return True


def furnish(root, level):
    """Lays the taken ships along the current, newest first."""
    rng = random.Random(41)
    room, count = Cargo(), 0
    for _, U, v, L, W, _ in BAYS:
        room.block(U, v, L, W, gap=12, test=False)
    room.block(ENVOY[0], ENVOY[1], ENVOY[2], ENVOY[2], gap=10, test=False)
    room.block(*QUORUM, 60, 60, gap=14, test=False)
    for U, v in LOCKS + PORTS:
        room.block(U, v, 8, 8, gap=9, test=False)
    for U, v, *_ in ENGINES:
        room.block(U, v, 78, 78, gap=6, test=False)
    for U, v in EMITTERS + TRACTORS + NODES + TUBES:
        room.block(U, v, 16, 16, gap=4, test=False)
    cache = {}
    far = level > 0
    fixed = [("exchange", 3.50, -108, 4, .70), ("resolve", 4.12, -100, -8), ("proof", 2.98, -118, 6), ("resolve", 5.05, 74, 174), ("stacks", 4.62, -88, 8),
             ("proof", 9.55, 96, 0), ("exchange", 10.15, -106, 180, .70), ("stacks", 9.0, -90, 3)]
    for name, U, v, yaw, *small in fixed:                     # great pieces, bent to the hull as they sink into it
        p, s = progress(U), LIB[f"{name}_s"]
        size = small[0] if small else 1.0
        s = s * size
        if not room.block(U, v, s[0] * .92, s[1] * .86, yaw, 3, test=False):
            continue
        k, c, q = half_speed(U), math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

        def bend(P, U=U, v=v, k=k, c=c, q=q, size=size):
            P = P * size
            return hull.surface(U + (P[:, 0] * c - P[:, 1] * q) / k, np.clip(v + P[:, 0] * q + P[:, 1] * c, -.985 * half_width(U), .985 * half_width(U)), P[:, 2])
        tag = "a" if p < .3 and not far else "b"
        g = taken(name, tag, min(p / .26, 1), bend, not far)
        count += 1
        g.obj(f"Taken_{count:03d}_{name}", root)
    names = ["horizon", "winter", "fortune", "anvil", "order", "lamp", "answer", "memory", "interest", "reckoning"]
    tiers = [(0, .055, 13, "a"), (.055, .13, 9, "a"), (.13, .22, 9, "a"), (.22, .36, 26, "b"), (.36, .56, 34, "b"), (.52, .88, 60, "g")]
    for t, (p0, p1, want, tag) in enumerate(tiers):
        tries = got = 0
        order = names[:]
        rng.shuffle(order)
        while got < want and tries < want * 60:
            tries += 1
            name = order[(got + tries // 40) % len(order)]
            L, W, _ = LIB[f"{name}_s"]
            U = START + (p0 + (p1 - p0) * rng.random()) * FULL
            v = rng.uniform(-.95, .95) * half_width(U)
            yaw = rng.gauss(0, 14) + (180 if rng.random() < .3 else 0)
            if not room.block(U, v, L, W, yaw, 1.5 if tag != "g" else 0):
                continue
            got += 1
            count += 1
            use = {"a": "b", "b": "g", "g": None}[tag] if far else tag
            if use is None and (level == 2 or got % 2):
                continue
            use = use or "g"
            if level == 2 and use == "g":
                continue
            key = (name, t if use != "g" else round(1.1 - (p0 + p1) / 2, 1), use)
            if key not in cache:
                fade = min(((p0 + p1) / 2) / .26, 1)
                g = ghost(name, .8 if t == 5 else 1.0) if use == "g" else taken(name, use, fade, windows=not far)
                cache[key] = g.mesh(f"{name}_{use}{t}", 28 if use != "g" else 60)
            inst(f"Taken_{count:03d}_{name}", cache[key], root, frame_at(U, v, 0, yaw))
    print("CHECK taken in:", count, "ships and stations,", len(cache), "shared shapes")


# ---------------------------------------------------------------- places on the hull that must stay clear
ENGINES = [(1.30 + 2 * math.pi, 0, 34), (2.20 + 2 * math.pi, 66, 30), (2.95 + 2 * math.pi, 0, 38), (4.15 + 2 * math.pi, 0, 38),
           (5.62, None, 30), (.22, None, 30)]
ENGINES = [(u, 0 if v is None else v, r, v is None) for u, v, r in ENGINES]
EMITTERS = [(1.15, -48), (2.25, -88), (2.55, 100), (4.36, 96), (5.6, 52), (6.9, -46), (7.75, 60), (9.35, -132), (10.9, 104), (12.35, -60)]
TUBES = [(2.42, 20 + 24), (2.36, 44), (4.72, 44), (4.78, 44)]
TRACTORS = [(3.13, 32), (3.61, 34), (4.00, 34), (2.86, 90)]
NODES = [(.35 + k * FULL / 30, (34 if k % 2 else -34) * (1 + .5 * (k % 3))) for k in range(30)]


def engine(r):
    """Sublight engine: a porcelain housing round a black well, with nested emitter rings and seven throats."""
    g = Geo()
    g.lathe(None, [(-34, r * 1.24), (-6, r * 1.18), (8, r * 1.10), (13, r * 1.02), (13, r * .93), (5, r * .90), (-10, r * .84)],
            [PORCELAIN, PORCELAIN, PORCELAIN, BLACK, BLACK, BLACK], (None, BLACK), 36)
    for i in range(12):                               # thrust struts between housing and core
        g.box(R(30 * i, "Z") @ T(r * .70, 0, -3), (r * .30, 1.6, 9), METAL)
    for k, h in ((.80, 4), (.60, 3)):
        g.lathe(None, [(-9, r * k), (h, r * k), (h, r * (k - .055)), (-9, r * (k - .055))], [METAL, METAL, BLACK], (None, None), 32)
    for i in range(6):
        g.lathe(R(60 * i + 30, "Z") @ T(r * .40, 0, 0), [(-9, r * .10), (6, r * .165), (6, r * .145), (-3, r * .09)], [METAL, METAL, BLACK], (None, None), 12)
    g.lathe(None, [(-9, r * .13), (8, r * .20), (8, r * .175), (-3, r * .10)], [METAL, METAL, BLACK], (None, None), 20)
    return g


def engine_glow(r):
    g = Geo()
    a = 2 * np.pi * np.arange(40) / 40
    ring = lambda q, h: np.stack([r * q * np.cos(a), r * q * np.sin(a), np.full(40, h)], 1)
    g.grid([ring(.70, 0), ring(.655, .8), ring(.61, 0)], ROSE, wrap_v=True, orient=False)
    if True:
        g.f = [q[::-1] if _faces_down(g, q) else q for q in g.f]
    for i in range(6):
        g.lathe(R(60 * i + 30, "Z") @ T(r * .40, 0, -2.6), [(0, r * .088), (.6, r * .07)], ROSE, n=14)
    g.lathe(T(0, 0, -2.6), [(0, r * .10), (.8, r * .07)], ROSE, n=16)
    return g


def _faces_down(g, q):
    v = np.vstack(g.v)
    a, b, c = v[q[0]], v[q[1]], v[q[2]]
    return np.cross(b - a, c - a)[2] < 0


def emitter():
    """Beam weapon: a black lens lying in the skin, a rose ring and one bright bead that does the work."""
    g = Geo()
    g.lathe(None, [(-3, 11), (.4, 10), (1.6, 8.4), (1.6, 7.4), (.5, 6.9)], [PORCELAIN, PORCELAIN, METAL, BLACK], (None, None), 24)
    g.ball(T(0, 0, -.6), (7.0, 7.0, 3.0), BLACK, 20, 6)
    g.torus(T(0, 0, 1.35), 4.6, .28, ROSE, 24, 4)
    g.lathe(None, [(1.8, 1.9), (3.6, 1.3), (5.2, 1.1), (5.2, .7), (4.4, .6)], [PORCELAIN, PORCELAIN, METAL, BLACK], (None, ROSE), 12)
    return g


def tractor():
    """The Invitation: a wide shallow dish of nested petals, nothing like a weapon."""
    g = Geo()
    g.lathe(None, [(-3, 13), (.6, 12.4), (2.4, 11.2), (2.4, 10.6), (.4, 7.5), (-.4, 3.0)], [PORCELAIN, PORCELAIN, PORCELAIN, SHADE, SHADE], (None, SHADE), 30)
    for i in range(9):
        m = R(40 * i, "Z") @ T(7.4, 0, 1.4) @ R(-24, "Y")
        g.slab(m, oval(5.6, 2.6, 2, 10), -.2, .35, PORCELAIN, .4)
        g.slab(m, oval(3.6, .9, 2, 8), .34, .5, ROSE, .1, bottom=False)
    g.lathe(None, [(-.6, 2.6), (2.0, 2.0), (3.4, .9)], [METAL, ROSE], (None, ROSE), 18)
    return g


def tube_hatch():
    g = Geo()
    g.lathe(None, [(-2, 5.2), (.5, 4.8), (1.5, 3.8), (1.5, 2.5), (-9, 2.5)], [PORCELAIN, PORCELAIN, METAL, BLACK], (None, BLACK), 26)
    g.torus(T(0, 0, 1.45), 3.1, .16, ROSE, 26, 5)
    for i in range(4):
        g.box(R(90 * i, "Z") @ T(2.35, 0, -3.5), (.3, .5, 8), METAL)
    return g


def rib():
    """One field coil: an arch across the channel, lit from within. Y runs across."""
    g = Geo()
    s = np.linspace(-1, 1, 6)
    P = [[(x, (SEAM + 2.6) * t, z + 3.6 * (1 - t * t) - .6) for x, z in ((-1.7, 0), (1.7, 0), (1.2, 1.8), (-1.2, 1.8))] for t in s]
    g.grid(P, PORCELAIN, wrap_v=True, caps=(True, True))
    g.box(T(0, 0, -5.5), (2.4, 2 * SEAM - 2, 3.0), METAL)
    return g


def rcs():
    """Attitude thrusters on the rim: X along the edge, Z outward, Y the band's own two faces."""
    g = Geo()
    out = []
    g.box(T(0, 0, 3), (12, 10, 12), PORCELAIN, 3)
    g.box(T(0, 0, 9.4), (8, 7, 1.4), BLACK)
    for x in (-3, 3):
        for d in ((0, 1, 0), (0, -1, 0), (0, 0, 1)):
            d = V(d)
            base = V((x, d.y * 4.6, 5.5 if d.z == 0 else 9.4))
            g.lathe(aim(base, d), [(0, .9), (2.6, 1.7), (2.6, 1.45), (.8, .7)], [METAL, METAL, BLACK], (None, BLACK), 10)
            if x > 0:
                out.append((V((0, d.y * 7.2, 5.5 if d.z == 0 else 12)), d))
    return g, out


def seed_hatch():
    """A Seed: forty of the joined at rest and everything the whole knows, ready to begin again somewhere else."""
    g = Geo()
    g.slab(None, oval(5.4, 7.4, 2.4, 22), -.6, .7, PORCELAIN, .8, bottom=False)
    g.slab(None, oval(3.4, 5.2, 2.2, 20), .69, .85, BLACK, .15, bottom=False)
    g.slab(None, oval(2.6, 4.2, 2.2, 20), .84, 1.25, PORCELAIN, .4, bottom=False)
    g.slab(None, oval(.5, 1.6, 2, 10), 1.24, 1.32, ROSE, .1, bottom=False)
    return g


# ---------------------------------------------------------------- bays
def cutter(M, pts, deep, mat, name="cut"):
    g = Geo()
    g.rings([at(M, np.column_stack([pts, np.full(len(pts), h)])) for h in (30, -deep)], mat)
    return g.obj(name)


def intake(root, i, U, v, L, W, D, field):
    """A bay that takes in whole ships: lip, force field, two doors that fold inward, ribbed walls and cradles that close softly."""
    M = frame_at(U, v)
    pts, tag = oval(L, W, 3.4, 56), f"{i:02d}"
    g = Geo()
    ring = lambda k, h: at(M, np.column_stack([oval(L + k, W + k, 3.4, 56), np.full(56, h)]))
    g.grid([ring(26, -6), ring(15, .6), ring(7, 3.4), ring(2, 3.8), ring(-1.4, 2.0), ring(-1.4, -2)], PORCELAIN, wrap_v=True, orient=False)
    g.grid([ring(-1.3, -1.0), ring(-3.2, -1.2), ring(-3.2, -2.6), ring(-1.3, -2.8)], BLACK, wrap_v=True, orient=False)
    g.grid([ring(-3.1, -1.5), ring(-3.7, -1.9), ring(-3.1, -2.3)], ROSE, wrap_v=True, orient=False)
    _outward(g, M)
    n = int(L / 13)
    for k in range(n):                                # wall ribs, and the light that takes the color out of things
        x = (k - (n - 1) / 2) * 13
        half = W / 2 * (1 - abs(2 * x / L) ** 3.4) ** (1 / 3.4)
        if half < W * .32:
            continue
        for s in (-1, 1):
            g.box(M @ T(x, s * (half - 1.6), -D * .56), (2.6, 3.4, D * .80), PORCELAIN, .9)
            g.box(M @ T(x + 6.5, s * (half - .8), -D * .60), (.8, .9, D * .56), ROSE)
        if k % 2 == 0 and abs(x) < L * .38:           # cradle: two curved arms rising from the floor
            for s in (-1, 1):
                a = np.linspace(0, 1, 6)
                P = [M @ V((x, s * (2 + half * .60 * math.sin(q * 1.5)), -D + 1 + (D * .34) * (1 - math.cos(q * 1.6)))) for q in a]
                g.wire(P, np.linspace(1.9, .7, 6), PORCELAIN, 6)
                g.ball(M @ T(*(M.inverted() @ P[-1])), 1.0, BLACK, 6, 4)
    g.slab(M @ T(0, 0, -D), oval(L * .8, 5, 4, 24), .1, .9, BLACK, .4, bottom=False)
    g.slab(M @ T(0, 0, -D), oval(L * .78, 1.2, 4, 24), .8, 1.1, ROSE, .1, bottom=False)
    e = M @ T(-L / 2 + 1.6, 0, 0) @ frame((0, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 0))      # end wall: X across, Y out, Z into the bay
    g.box(e @ T(0, -10, 2), (22, 6, 5), PORCELAIN, 1.4)                                     # control room
    window_row(g, e @ T(0, -10, 4.5), -8, 8, .2, 1, .06, 2.0)
    g.box(e @ T(0, -D + 6.2, 3.4), (26, .5, 6.5), SHADE, .1)                                # gallery with crew doors behind it
    for x in (-7, 7):
        g.box(e @ T(x, -D + 8.1, 1.0), (2.6, 3.4, 1.2), BLACK, .3)
        g.box(e @ T(x, -D + 8.1, 1.55), (.2, 2.4, .3), ROSE)
    rail = [e @ V((x, -D + 7.6, 6.4)) for x in np.linspace(-12.6, 12.6, 8)]
    g.wire(rail, .09, METAL, 5)
    for p in rail:
        g.tube(p, p - (e.to_3x3() @ V((0, 1.2, 0))), .07, METAL, 4)
    for x in (-9, -4.5, 9.5, 4.2):
        g.box(e @ T(x, -D + 7.3, 4.6), (2.2, 1.7, 2.0), PORCELAIN if x < 0 else BLACK, .3)
    for s in (-1, 1):                                 # approach lights along the lip
        for x in np.linspace(-.36, .36, 7) * L:
            g.lathe(M @ T(x, s * (W / 2 + 4.6), 2.6), [(0, .8), (.7, .6)], ROSE if abs(x) > 1 else WHITE, n=8)
    g.obj(f"Intake_{tag}", root)
    bay_field(f"BayField_{tag}", root, M @ T(0, 0, -2.0), oval(L - 3.6, W - 3.6, 3.4, 56), field)
    for s in (-1, 1):                                 # doors, drawn shut
        hinge = M @ T(0, s * (W / 2 - 3.6), -6.5)
        piv = empty(f"BayDoorHinge_{tag}_{'A' if s > 0 else 'B'}", root, hinge, 3)
        half = oval(L - 9, W - 9, 3.4, 72)
        half = np.array([p for p in half if p[1] * s > .2])
        half = half[np.argsort(half[:, 0])]
        pts2 = np.vstack([[half[0, 0], .15 * s], half, [half[-1, 0], .15 * s]]) - [0, s * (W / 2 - 3.6)]
        d = Geo()
        d.rings([np.column_stack([pts2, np.full(len(pts2), h)]) for h in (-1.4, 1.2)], [SHADE], (SHADE, PORCELAIN))
        for x in np.linspace(-.34, .34, 5) * L:
            d.box(T(x, -s * W * .22, -2.0), (1.6, W * .30, 1.4), METAL, .3)
            d.lathe(aim((x - 2, 0, -.6), (1, 0, 0)), [(0, 1.0), (4, 1.0)], METAL, n=10)
        d.obj(f"BayDoor_{tag}_{'A' if s > 0 else 'B'}", piv)
        base = hinge.to_quaternion()
        shut, open_ = base, base @ Matrix.Rotation(math.radians(s * 84), 3, "X").to_quaternion()
        animate(piv, f"BayDoor_{tag}_Open", "rotation_quaternion", [(1, shut), (110, open_)])
        collider(f"Collision_BayDoor_{tag}_{'A' if s > 0 else 'B'}", piv, [(*p, h) for p in pts2 for h in (-1.4, 1.2)])
    out = M.to_3x3() @ V((0, 0, 1))
    along = M.to_3x3() @ V((1, 0, 0))
    dock = lambda name, h: empty(name, root, frame(M @ V((0, 0, h)), M.to_3x3() @ V((0, 1, 0)), -along, out), 8)
    dock(f"Dock_{tag}_Rest", -D * .52), dock(f"Dock_{tag}_Approach", 220), dock(f"Dock_{tag}_Hold", 480)
    collider(f"Trigger_{tag}", root, box_points((0, 0, 70), (L, W, 140)), M)


def _outward(g, M):
    """Turns the strips of a lip so they face away from the wall they stand on: up and outward from its own middle line."""
    v = np.vstack(g.v)
    c = np.array(M.translation)
    z = np.array(M.col[2])[:3]
    a, b = g.f[56 * 2 + 5], None
    n = np.cross(v[a[1]] - v[a[0]], v[a[2]] - v[a[1]])
    if n @ z < 0:
        g.f = [q[::-1] for q in g.f]


def envoy_bay(root, field):
    """The envoy's own bay: level floor, control room, gallery, stores, and a wide unhurried way in."""
    U, v, W, H, D = ENVOY
    M = upright(U, v)
    g = Geo()
    n = 40
    o = lambda k: oval(W + k, H + k, 4.5, n)
    ring = lambda k, h: at(M, np.column_stack([o(k), np.full(n, h)]))
    g.grid([ring(13, -4), ring(8, .5), ring(3.4, 2.2), ring(1, 2.4), ring(-.7, 1.2), ring(-.7, -1)], PORCELAIN, wrap_v=True, orient=False)
    g.grid([ring(-.6, -.6), ring(-1.3, -.7), ring(-1.3, -1.7), ring(-.6, -1.8)], BLACK, wrap_v=True, orient=False)
    g.grid([ring(-1.25, -.9), ring(-1.6, -1.2), ring(-1.25, -1.5)], ROSE, wrap_v=True, orient=False)
    v_, a = np.vstack(g.v), g.f[n * 2 + 3]
    if np.cross(v_[a[1]] - v_[a[0]], v_[a[2]] - v_[a[1]]) @ np.array(M.col[2])[:3] < 0:
        g.f = [q[::-1] for q in g.f]
    y0 = -H / 2 + 1.0
    g.box(M @ T(0, y0 - .5, -D / 2 - 1), (W - 5, 1.0, D - 3), SHADE, .1)                     # floor
    for x in (-7, 7):
        g.box(M @ T(x, y0 + .02, -D / 2 - 2), (.35, .06, D - 7), ROSE)
    g.box(M @ T(0, y0 + .02, -D * .55), (6.5, .06, .35), BLACK)
    g.box(M @ T(0, H / 2 - 1.3, -D + 3.5), (17, 3.2, 5), PORCELAIN, .7)                      # control room over the back wall
    window_row(g, M @ T(0, H / 2 - 1.5, -D + 6.0), -7, 7, 0, 1, .06, 1.4)
    for x in (-13, 13):                               # crew doors, stores, reaching arms
        g.box(M @ T(x, y0 + 1.3, -D + .8), (2.0, 2.6, .7), BLACK, .2)
        g.box(M @ T(x, y0 + 1.3, -D + 1.2), (.12, 1.8, .1), ROSE)
        s = 1 if x > 0 else -1
        for k in range(3):
            g.box(M @ T(s * 15.3, y0 + .9, -D + 7 + 3.2 * k), (1.8, 1.8, 2.4), PORCELAIN if k % 2 else BLACK, .35)
        P = [M @ V(q) for q in ((s * 15.6, y0 + 7.5, -14), (s * 13, y0 + 9.6, -14), (s * 9, y0 + 9.4, -14), (s * 6.8, y0 + 7.0, -14))]
        g.wire(P, [.5, .42, .34, .24], PORCELAIN, 8)
        g.ball(Matrix.Translation(P[-1]), .4, BLACK, 10, 6)
        for k in range(4):
            g.box(M @ T(s * 17.0, 0, -4 - 6.4 * k), (.9, H * .72, 1.0), PORCELAIN, .3)
    for x in (-9, 0, 9):
        g.box(M @ T(x, H / 2 - .5, -13), (.5, .3, 15), CABIN, .05)
    rail = [M @ V((x, y0 + 1.05, -D + 4.6)) for x in np.linspace(-6, 6, 7)]
    g.wire(rail, .05, METAL, 5)
    for p in rail:
        g.tube(p, p - (M.to_3x3() @ V((0, 1.0, 0))), .04, METAL, 4)
    g.obj("EnvoyBay", root)
    bay_field("BayField_04", root, M @ T(0, 0, -1.2), o(-1.5), field)
    for s in (-1, 1):                                 # shutters slide up and down behind the lip
        piv = empty(f"BayDoorSlide_04_{'A' if s > 0 else 'B'}", root, M @ T(0, 0, -3.6), 2)
        half = o(1.5)
        half = half[half[:, 1] * s > 0]
        half = half[np.argsort(half[:, 0])]
        p = np.vstack([[half[0, 0], .03 * s], half, [half[-1, 0], .03 * s]])
        d = Geo()
        d.rings([np.column_stack([p, np.full(len(p), h)]) for h in (-.4, .4)], [SHADE], (SHADE, PORCELAIN))
        d.box(T(0, s * .5, .42), (W * .7, .18, .12), ROSE)
        d.obj(f"BayDoor_04_{'A' if s > 0 else 'B'}", piv)
        shift = M.to_3x3() @ V((0, s * (H / 2 + .8), 0))
        animate(piv, "BayDoor_04_Open", "location", [(1, piv.location.copy()), (60, piv.location + shift)])
        collider(f"Collision_BayDoor_04_{'A' if s > 0 else 'B'}", piv, [(*q, h) for q in p for h in (-.4, .4)])
    out, up = M.to_3x3() @ V((0, 0, 1)), M.to_3x3() @ V((0, 1, 0))
    for name, h in (("Rest", -D * .55), ("Approach", 60), ("Hold", 130)):
        facing(f"Dock_04_{name}", root, M @ V((0, y0 + 2.0, h)), -out, up, 4)
    collider("Trigger_04", root, box_points((0, 0, 20), (W, H, 80)), M)
    for name, c, s in (("Floor", (0, y0 - .5, -D / 2), (W, 1, D)), ("Back", (0, 0, -D - .5), (W, H, 1)), ("Roof", (0, H / 2 + .5, -D / 2), (W, 1, D)),
                       ("SideA", (W / 2 + .5, 0, -D / 2), (1, H, D)), ("SideB", (-W / 2 - .5, 0, -D / 2), (1, H, D))):
        collider(f"Collision_EnvoyBay_{name}", root, box_points(c, s), M)
    return M


def quorum_frame():
    """The Quorum keeps the ship's own axes, so its floor is level and its windows look dead ahead."""
    p = hull.place(*QUORUM)[:3, 3]
    return Matrix.Translation(V((p[0], p[1] + 2.5, p[2] - 4.0)))


def quorum_outside(root):
    """The long window seen from outside: a porcelain brow, black armored ribs and glass between, lit from within."""
    M = quorum_frame()
    g = Geo()
    X, Y, H = QUORUM_SIZE
    a = np.linspace(-180, 180, 49)
    def loop(rx, ry, z):
        return [M @ V((rx * math.sin(math.radians(q)), -ry * math.cos(math.radians(q)), z)) for q in a]
    rx, ry = X / 2, 10.5
    sect = [(rx + 7, ry + 1.0, -9), (rx + 3.4, ry + 2.2, -4.0), (rx + 1.4, ry + 1.6, -1.0), (rx + .5, ry + .7, -.3)]
    top = [(rx + .5, ry + .7, H - 1.2), (rx + 1.8, ry + 2.0, H - .4), (rx + 2.8, ry + 2.5, H + 1.2), (rx + 3.4, ry + 1.6, H + 3.4), (rx + 3.6, ry - .8, H + 6.2), (rx + 3.0, ry - 4.4, H + 9.0), (rx - 1.0, ry - 9.5, H + 11.5)]
    g.grid([loop(*s) for s in sect], PORCELAIN, orient=False)
    g.grid([loop(*s) for s in top], PORCELAIN, orient=False)
    c = M @ V((0, 0, H / 2))
    v = np.vstack(g.v)
    g.f = [q if np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[1]]) @ (v[list(q)].mean(0) - np.array(c)) > 0 else q[::-1] for q in g.f]
    # lit glass, drawn from outside only: from the room itself it isn't there
    pane = add_mat(material("Quorum glass", (1, .80, .66), 0, .15, 1.5, (1, .78, .62), .5))
    g.sheet([loop(rx + .9, ry + .9, -.4), loop(rx + .9, ry + .9, H - 1.1)], pane, c, False)
    for q in RIBS:
        s, t = math.sin(math.radians(q)), math.cos(math.radians(q))
        P = [M @ V((s * (rx + d), -t * (ry + d), z)) for d, z in ((1.0, -.8), (1.5, 1.5), (1.6, H / 2), (1.5, H - 2.5), (1.0, H - .7))]
        g.wire(P, .42, BLACK, 8)
    for q in [(a + b) / 2 for a, b in zip(RIBS[:-1], RIBS[1:]) if a + b]:
        s, t = math.sin(math.radians(q)), math.cos(math.radians(q))
        g.wire([M @ V((s * (rx + 1.0), -t * (ry + 1.0), z)) for z in (-.5, H - 1.0)], .11, BLACK, 5)
    g.obj("Quorum_Window", root)


RIBS = [-90, -64, -38, -12.5, 12.5, 38, 64, 90]


# ---------------------------------------------------------------- the ship
def build(level=0):
    fresh(11)
    root = empty("Unanimous", None, size=60)
    far = level > 0
    steps = {0: 232, 1: 150, 2: 72}[level]
    body = skin(steps, level < 2).obj("Hull", root, angle=32)
    field = None if far else field_material()
    if not far:
        cuts = [cutter(frame_at(U, v), oval(L, W, 3.4, 56), D, SHADE) for _, U, v, L, W, D in BAYS]
        U, v, W, H, D = ENVOY
        cuts.append(cutter(upright(U, v), oval(W, H, 4.5, 40), D, PORCELAIN))
        for U, v in LOCKS:
            cuts.append(cutter(upright(U, v), rect(0, -.05, 4.4, 3.5), 11, SHADE))
        room = np.array([(17.9 * math.sin(t), -(11.4 if math.cos(t) > 0 else 8.9) * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)])
        g = Geo()
        g.rings([at(quorum_frame(), np.column_stack([room, np.full(40, h)])) for h in (-.6, 11.0)], SHADE)
        cuts.append(g.obj("cut"))                     # space for the Quorum itself
        carve(body, cuts)
        for i, (_, U, v, L, W, D) in enumerate(BAYS):
            intake(root, i + 1, U, v, L, W, D, field)
        envoy_bay(root, field)
        quorum_outside(root)
    else:
        g = Geo()
        for _, U, v, L, W, D in BAYS:
            M = frame_at(U, v)
            g.slab(M, oval(L + 14, W + 14, 3.4, 24), -8, 2.6, PORCELAIN, 5, bottom=False)
            g.slab(M, oval(L, W, 3.4, 24), 2.5, 2.8, BLACK, 0, bottom=False)
            g.slab(M, oval(L * .92, 6, 3.4, 16), 2.8, 3.1, ROSE, 0, bottom=False)
        M = quorum_frame()
        g.box(M @ T(0, -4, 4), (36, 16, 11), PORCELAIN, 3)
        g.box(M @ T(0, -11.8, 4), (30, 1, 5), CABIN)
        g.obj("Hull_Openings", root)
    furnish(root, level)

    # ------------------------------------------------ the Seam: drive coil, conduit and nervous system in one channel
    g = Geo()
    gap = {0: 30, 1: 60, 2: 0}[level]
    k = 0
    if gap:
        r, total = rib(), int(2 * hull.LENGTH / gap)
        s = np.linspace(0, FULL, 4000)
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hull.surface(s, 0), axis=0), axis=1))]
        mesh = r.mesh("FieldCoil")
        for i in range(total):
            U = float(np.interp(d[-1] * i / total, d, s))
            inst(f"FieldCoil_{i + 1:03d}", mesh, root, frame_at(U))
    U = np.linspace(0, FULL, 420 if not far else 140)
    P = np.stack([hull.surface(U, np.full(len(U), v), -DEPTH + h) for v, h in ((-1.3, .5), (0, 1.0), (1.3, .5))], 1)
    g.grid(P, ROSE, orient=False)
    n0 = np.cross(P[0, 1] - P[0, 0], P[1, 0] - P[0, 0])
    if n0 @ hull.place(0)[:3, 2] < 0:
        g.f = [q[::-1] for q in g.f]
    v0 = np.vstack(g.v)
    q = g.f[0]
    if np.cross(v0[q[1]] - v0[q[0]], v0[q[2]] - v0[q[1]]) @ hull.place(0)[:3, 2] < 0:
        g.f = [q[::-1] for q in g.f]
    g.obj("Seam_Light", root, angle=80)
    if not far:
        c = Geo()
        c.lathe(aim((-10, 0, 0), (1, 0, 0)), [(0, .6), (2, 1.9), (18, 1.9), (20, .6)], ROSE, n=8)
        cell = c.mesh("FTLCell")
        N = 60
        for i in range(N):                            # charge gathers at one place and runs round until it meets itself
            U = float(np.interp(d[-1] * (i + .5) / N, d, s))
            ob = inst(f"FTLCell_{i + 1:02d}", cell, root, frame_at(U, 0, -4.4))
            lo, hi = (.25, .25, .25), (1.5, 1.7, 1.7)
            ob.scale = lo
            f0 = 1 + i * 1.6
            animate(ob, "FTL_Charge", "scale", [(1, lo), (max(f0, 2), lo), (f0 + 14, hi), (f0 + 26, (1, 1, 1)), (130, hi), (150, hi)])
        for i, U in enumerate((0, FULL / 4, FULL / 2, FULL * .75)):
            m = frame_at(U, 0, 3)
            facing(f"FTL_{i + 1:02d}", root, m.translation, m.to_3x3() @ V((0, 0, 1)), m.to_3x3() @ V((1, 0, 0)), 6)
        c = Geo()
        c.ball(None, (7, 1.6, 1.0), ROSE, 8, 4)
        pod = c.mesh("Thought")
        for i in range(24):                           # Idle: thoughts passing along the Seam, one place to the next, without end
            U0, U1 = (float(np.interp(d[-1] * (i + e) / 24, d, s)) for e in (0, 1))
            keys, rots = [], []
            for j in range(7):
                m = frame_at(U0 + (U1 - U0) * j / 6, 0, 1.2 - DEPTH * .3)
                keys.append((1 + 40 * j, m.translation.copy()))
                q = m.to_quaternion()
                if rots and q.dot(rots[-1][1]) < 0:
                    q.negate()
                rots.append((1 + 40 * j, q))
            ob = inst(f"Thought_{i + 1:02d}", pod, root, Matrix.Translation(keys[0][1]) @ rots[0][1].to_matrix().to_4x4())
            ob.rotation_mode = "QUATERNION"
            animate(ob, "Idle", "location", keys, False)
            animate(ob, "Idle", "rotation_quaternion", rots, False)

    # ------------------------------------------------ engines, facing exactly aft wherever the skin does
    meshes = {}
    for i, (U, v, r, rim) in enumerate(ENGINES):
        if rim:                                       # on the limbs that stand edge-on, the engine rides the rim
            _, _, w, _ = hull.spine(U)
            side = 1 if w[1] > 0 else -1
            p = V(hull.surface(U, side * half_width(U) * .93))
            p = V((p.x, p.y - 2, p.z))
        else:
            m = hull.place(U, v)
            p = V(m[:3, 3]) + V((0, 6, 0))
        if r not in meshes:
            g = Geo()
            if level == 2:
                g.lathe(None, [(-30, r * 1.2), (12, r)], PORCELAIN, (None, BLACK), 14)
            else:
                g = engine(r) if not far else g
                if far:
                    g.lathe(None, [(-34, r * 1.24), (8, r * 1.1), (13, r), (0, r * .85)], [PORCELAIN, PORCELAIN, BLACK], (None, BLACK), 22)
            e = Geo()
            if far:
                e.lathe(T(0, 0, 12.2 if level == 2 else .2), [(0, r * .6), (.5, r * .5)], ROSE, n=16)
            else:
                e = engine_glow(r)
            meshes[r] = g.mesh(f"Engine_{r}"), e.mesh(f"EngineGlow_{r}")
        E = aim(p, (0, 1, 0), (0, 0, 1))
        inst(f"Engine_{i + 1:02d}", meshes[r][0], root, E)
        glow = inst(f"EngineGlow_{i + 1:02d}", meshes[r][1], root, E)
        if not far:
            glow.scale = (1, 1, .4)
            animate(glow, "Drive_Ignite", "scale", [(1, (.35, .35, .3)), (14, (.7, .7, .6)), (40, (1.0, 1.0, 5.0)), (55, (1.0, 1.0, 3.6))])
            glow.scale = (.98, .98, 1)
            facing(f"Main_{i + 1:02d}", root, p + V((0, 13, 0)), (0, 1, 0), size=12)
            collider(f"Collision_Engine_{i + 1:02d}", root, [(r * 1.24 * math.cos(a), r * 1.24 * math.sin(a), h) for a in np.arange(0, 6.2, .52) for h in (-34, 13)], E)

    # ------------------------------------------------ radiators: tall fins along the one edge, glowing at the root
    spans = [(.45, 1.05), (5.0, 5.42), (7.35, 8.15), (10.55, 11.35), (12.9, 13.6)]
    g = Geo()
    for a, b in spans:
        n = int((b - a) * 430 / {0: 8.5, 1: 26, 2: 60}[level])
        for i in range(n):
            U = a + (b - a) * i / n
            c, t, w, nn = hull.spine(U)
            root_p = c + w * half_width(U)
            f = frame(root_p, V(t), V(nn), V(t).cross(V(nn)))
            if (f.to_3x3() @ V((0, 0, 1))).dot(V(w)) < 0:
                f = frame(root_p, -V(t), V(nn), (-V(t)).cross(V(nn)))
            e = min(1, 4 * min(i + 1, n - i) / n + .25)
            tall, reach = half_thick(U) * .62, 26 * e
            th = 1.1 if level == 0 else 2.2
            g.rings([[f @ V((x * th * k, y * tall * q, z)) for x, y in ((1, -1), (1, 1), (-1, 1), (-1, -1))] for z, k, q in ((-10, 1, 1.0), (reach * .7, .9, .92), (reach, .5, .62))],
                    [SHADE, PORCELAIN], (None, PORCELAIN))
        U = np.linspace(a, b, max(4, n // 3))
        c, t, w, nn = hull.spine(U)
        ht = (half_thick(U) * .42)[:, None]
        o = c + w * (half_width(U) + 1.0)[:, None]
        P = np.stack([o - nn * ht, o + w * 2.4, o + nn * ht], 1)
        g.grid(P, EMBER, orient=False)
        v0, q = np.vstack(g.v), g.f[-1]
        if np.cross(v0[q[1]] - v0[q[0]], v0[q[2]] - v0[q[1]]) @ w[-1] < 0:
            k = (len(U) - 1) * 2
            g.f[-k:] = [q[::-1] for q in g.f[-k:]]
    g.obj("Radiators", root)
    if far:
        return root

    # ------------------------------------------------ weapons, tractors, shield nodes, thrusters
    em, tr, th, sn = emitter().mesh("StillLance"), tractor().mesh("Invitation"), tube_hatch().mesh("ReminderTube"), Geo()
    shield_node(sn, None, 4.2)
    sn = sn.mesh("ShieldNode")
    out = lambda m: m.to_3x3() @ V((0, 0, 1))
    for i, (U, v) in enumerate(EMITTERS):
        m = frame_at(U, v)
        inst(f"StillLance_{i + 1:02d}", em, root, m)
        facing(f"Muzzle_{i + 1:02d}", root, m @ V((0, 0, 5.4)), out(m), size=6)
    for i, (U, v) in enumerate(TUBES):
        m = frame_at(U, v)
        inst(f"ReminderTube_{i + 1:02d}", th, root, m)
        facing(f"Launcher_{i + 1:02d}", root, m @ V((0, 0, 1.6)), out(m), size=6)
    for i, (U, v) in enumerate(TRACTORS):
        m = frame_at(U, v)
        inst(f"InvitationDish_{i + 1:02d}", tr, root, m)
        bay = BAYS[i] if i < 3 else (0, ENVOY[0], ENVOY[1])
        goal = V(hull.surface(bay[1], bay[2], 300))
        facing(f"Tractor_{i + 1:02d}", root, m @ V((0, 0, 3.6)), goal - m @ V((0, 0, 3.6)), size=6)
    for i, (U, v) in enumerate(NODES):
        inst(f"ShieldNode_{i + 1:02d}", sn, root, frame_at(U, v))
    g, jets = rcs()
    mesh, k = g.mesh("RimThrusters"), 0
    for i, U in enumerate(np.arange(14) * FULL / 14 + .2):
        if any(a - .08 < U < b + .08 for a, b in spans):
            U += .5
        c, t, w, nn = hull.spine(U)
        m = frame(c + w * (half_width(U) - 1), V(nn).cross(V(w)), V(nn), V(w))
        inst(f"RimThrusters_{i + 1:02d}", mesh, root, m)
        for p, d in jets:
            k += 1
            facing(f"RCS_{k:02d}", root, m @ p, m.to_3x3() @ d, size=5)

    # ------------------------------------------------ Seeds, collars, airlocks, running lights, windows
    sh = seed_hatch().mesh("SeedHatch")
    for i in range(16):
        U = 2.05 + (i % 8) * .075 if i < 8 else 7.0 + (i % 8) * .075
        m = upright(U, -34 if i % 2 else -48)
        inst(f"Seed_{i + 1:02d}", sh, root, m)
        facing(f"Escape_{i + 1:02d}", root, m @ V((0, 0, 1.3)), out(m), size=2)
    g = Geo()
    for i, (U, v) in enumerate(PORTS):
        m = upright(U, v, 3.2)
        g.lathe(m, [(-5, 6.5), (-2.6, 4.2), (-.7, 2.1)], PORCELAIN, (None, BLACK), 28)
        docking_collar(g, m)
        facing(f"Port_{i + 1:02d}", root, m.translation, out(m), m.to_3x3() @ V((0, 1, 0)), 2)
    ext = [hull.surface(np.linspace(0, FULL, 2000), s * half_width(np.linspace(0, FULL, 2000))) for s in (1,)][0]
    for mat, d in ((RED, (1, 0, 0)), (GREEN, (-1, 0, 0)), (WHITE, (0, 1, 0)), (RED, (.7, -.7, 0)), (GREEN, (-.7, -.7, 0)), (WHITE, (0, .8, .6))):
        d = V(d).normalized()
        p = V(ext[np.argmax(ext @ np.array(d))])
        g.lathe(aim(p, d), [(-3, 2.2), (1.2, 1.6), (1.6, 1.2), (2.4, .7)], [PORCELAIN, BLACK, mat], (None, mat), 12)
    rng = random.Random(3)
    for a, b, v0, v1, n in ((.95, 2.0, -70, 70, 40), (2.0, 2.65, -100, -40, 22), (2.9, 4.3, 24, 48, 26), (2.9, 4.3, 128, 160, 16), (5.4, 6.9, -60, 60, 16), (12.6, 13.4, -60, 60, 18)):
        for _ in range(n):                            # lit deck lines, few and far apart: most of those aboard need no window
            U, v = rng.uniform(a, b), rng.uniform(v0, v1)
            if abs(v) < 20 or abs(U - QUORUM[0]) < .09 and abs(v - QUORUM[1]) < 40:
                continue
            m = upright(U, v)
            random.seed(rng.random())
            window_row(g, m, -9, 9, 0, .75, .22, 1.7)
    g.obj("Fittings", root)
    for i, (U, v) in enumerate(LOCKS):
        airlock_outside(root, i + 1, U, v)
    walkway(root)
    colliders(root)
    return root


def airlock_outside(root, i, U, v):
    """Raised porch round a real opening. The room behind it is unanimous_airlock.glb, placed on Airlock_nn."""
    m = upright(U, v)
    tag = f"{i:02d}"
    g = Geo()
    outer = lambda k, h: at(m, np.column_stack([oval(6.4 + k, 5.6 + k, 3.5, 32), np.full(32, h)]))
    door = lambda h: at(m, np.column_stack([oval(1.5, 2.5, 6, 32), np.full(32, h)]))
    g.grid([outer(5, -2), outer(1.5, .6), outer(-.6, 1.5), door(1.5), door(-.2)], [PORCELAIN] * 32, wrap_v=True, orient=False)
    v_, q = np.vstack(g.v), g.f[32 * 2 + 3]
    if np.cross(v_[q[1]] - v_[q[0]], v_[q[2]] - v_[q[1]]) @ np.array(m.col[2])[:3] < 0:
        g.f = [q[::-1] for q in g.f]
    for s in (-1, 1):
        g.wire([m @ V((s * 1.25, y, 1.72)) for y in (-1.1, 0, 1.1)], .04, METAL, 6)
        for y in (-1.1, 1.1):
            g.tube(m @ V((s * 1.25, y, 1.45)), m @ V((s * 1.25, y, 1.72)), .035, METAL, 5)
    g.box(m @ T(0, 1.62, 1.5), (1.4, .12, .10), ROSE)
    g.obj(f"AirlockPorch_{tag}", root)
    slide = empty(f"AirlockSlide_{tag}", root, m @ T(0, 0, 1.0), .5)
    d = Geo()
    d.slab(None, oval(1.62, 2.62, 6, 28), -.09, .09, PORCELAIN, .04)
    d.slab(None, oval(.5, .7, 2.5, 18, 0, .55), .085, .11, BLACK, .02, bottom=False)
    d.box(T(0, -.3, .10), (.9, .06, .04), ROSE)
    d.obj(f"AirlockDoor_{tag}", slide)
    collider(f"Collision_AirlockDoor_{tag}", slide, box_points((0, 0, 0), (1.5, 2.5, .18)))
    animate(slide, f"Airlock_{tag}_Open", "location", [(1, slide.location.copy()), (12, slide.location - out3(m) * .35), (40, slide.location - out3(m) * .35 + m.to_3x3() @ V((1.75, 0, 0)))])
    facing(f"Airlock_{tag}", root, m @ V((0, -1.2, 1.5)), out3(m), m.to_3x3() @ V((0, 1, 0)), 1.5)


out3 = lambda m: m.to_3x3() @ V((0, 0, 1))
WALK = []


def walkway(root):
    """A boot route from the first airlock past the Quorum's window to the nearest lance, railed on one side."""
    g, k = Geo(), 0
    runs = [[(1.36 - .0030 * j, 58 - 5.2 * j) for j in range(1, 20) if abs(58 - 5.2 * j) > 14], [(2.86 + .004 * j, 40 + 2.2 * j) for j in range(1, 14)]]
    for i, run in enumerate(runs):
        for part in ([p for p in run if p[1] > 0], [p for p in run if p[1] < 0]):
            if len(part) < 2:
                continue
            ms = [frame_at(U, v) for U, v in part]
            handrail(g, [m.translation for m in ms], [out3(m) for m in ms], 1.0, .05)
            for m in ms[::2]:
                k += 1
                facing(f"Grab_{k:02d}", root, m @ V((0, 0, 1.0)), out3(m), size=.6)
        for j, (U, v) in enumerate(run):
            m = frame_at(U + 1.6 / half_speed(U), v)
            g.slab(m, rect(0, 0, 1.6, 3.4), 0, .10, SHADE, .15, bottom=False)
            empty(f"Walk_{i + 1:02d}_{j + 1:02d}", root, m, .6)
    g.obj("BootRoute", root)


def colliders(root):
    """Convex blocks from the middle of the band to the skin, leaving the bays, and the airlock rooms, truly open."""
    holes = [(U - (L / 2 + 1) / half_speed(U), U + (L / 2 + 1) / half_speed(U), v - W / 2 - 1, v + W / 2 + 1, D) for _, U, v, L, W, D in BAYS]
    U, v, W, H, D = ENVOY
    holes.append((U - 12 / half_speed(U), U + 12 / half_speed(U), v - 23, v + 23, D))
    holes += [(U - 3 / half_speed(U), U + 3 / half_speed(U), v - 3, v + 3, 11) for U, v in LOCKS]
    k = 0

    def block(u0, u1, a0, a1, deep):
        nonlocal k
        if u1 - u0 < .004 or a1 - a0 < .5:
            return
        pts = []
        for u in (u0, (u0 + u1) / 2, u1):
            for v in (a0, a1):
                top = hull.surface(u, v)
                n = hull.spine(u)[3]
                pts += [top, top - n * (half_thick(u) * hull.profile(v / half_width(u)) + 2 - (deep or 0))] if not deep else [top - n * deep, top - n * (half_thick(u) + 14)]
        k += 1
        collider(f"Collision_Hull_{k:03d}", root, pts)

    def cut(u0, u1, a0, a1, todo):
        for j, (h0, h1, b0, b1, D) in enumerate(todo):
            if u0 < h1 and u1 > h0 and a0 < b1 and a1 > b0:
                rest = todo[j + 1:]
                m0, m1 = max(u0, h0), min(u1, h1)
                cut(u0, m0, a0, a1, rest), cut(m1, u1, a0, a1, rest)
                cut(m0, m1, a0, max(a0, b0), rest), cut(m0, m1, min(a1, b1), a1, rest)
                block(m0, m1, max(a0, b0), min(a1, b1), D)
                return
        block(u0, u1, a0, a1, 0)

    N = 44
    for i in range(N):
        u0, u1 = FULL * i / N, FULL * (i + 1) / N
        w = half_width((u0 + u1) / 2)
        for a, b in ((-1, -.72), (-.72, 0), (0, .72), (.72, 1)):
            cut(u0, u1, a * w, b * w, holes)


# ---------------------------------------------------------------- run
if __name__ == "__main__":
    pictures = [n for n in ("1_hero", "2_top", "3_side", "4_rear", "5_below", "7_launch", "close") if wanted(n) and (PICK or n != "close")]
    if not PICK or "glb" in PICK:
        root = build(0)
        n = triangles(root)
        print(f"BUILD triangles {n:,}", "OK" if n <= 180000 else "OVER")
        check_propulsion(root, 500)
        box = np.array([tuple(p) for p in corners(visible_meshes(root))])
        print("CHECK size", np.ptp(box, axis=0).round())
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "unanimous.blend"))
        export("unanimous.glb", root)
    for lod in (1, 2):
        if not PICK or f"lod{lod}" in PICK:
            r = build(lod)
            print(f"BUILD LOD{lod} triangles {triangles(r):,}")
            export(f"unanimous_LOD{lod}.glb", r)
    if pictures:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "unanimous.blend"))
        root = bpy.data.objects["Unanimous"]
        st = Stage(lens=50)
        only("BayDoor*")
        bpy.context.scene.frame_set(110)
        pts = [V(p) for p in hull.surface(np.linspace(0, FULL, 160)[:, None], (np.linspace(-1, 1, 5) * half_width(np.linspace(0, FULL, 160))[:, None]), 45).reshape(-1, 3)]
        views = {"1_hero": ((-.62, -1, .36), (-.9, -.75, .85), (.9, .8, .1)), "2_top": ((0, -.02, 1), (-.7, -.5, .8), (.8, .8, .2)),
                 "3_side": ((1, 0, .02), (.75, -.6, .8), (-.4, 1, .2)), "4_rear": ((.60, 1, .30), (.9, .75, .8), (-.8, -.7, .1)),
                 "5_below": ((-.45, -.75, -.8), (-.8, -.9, .1), (.7, .6, -.6))}
        for n in pictures:
            if n in views:
                st.frame_up(*views[n], pts, .06)
                st.shoot(n)
        if "close" in pictures:
            m = frame_at(3.5, -60, 120)
            st.light((-.9, -.75, .85), (.9, .8, .1), (-1, -1, .3))
            st.look_from(V(hull.surface(3.95, -40, 260)), V(hull.surface(3.45, -10, 0)), 35, (0, 0, 1))
            st.shoot("close_a")
            st.look_from(V(hull.surface(1.62, 60, 120)), V(hull.surface(1.47, 30, 0)), 40, (0, 0, 1))
            st.shoot("close_b")
            st.look_from(V(hull.surface(3.0, 84, 170)), V(hull.surface(3.2, 84, -20)), 35, (0, 0, 1))
            st.shoot("close_c")
