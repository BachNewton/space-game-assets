"""Builds the two broken states of Unanimous from the finished model (unanimous.blend).

    python ../tools/run_blender.py build_damage.py damaged | wreck          one model
    python ../tools/run_blender.py build_damage.py 31 32 [final]            pictures

damage/unanimous_damaged.glb   three wounds in the loop. Threads and a clean new skin are already closing them from one side.
damage/unanimous_wreck.glb     the loop in six pieces, Piece_01 to Piece_06, each with its own pivot and collision
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship as S
import hull
from hull import FULL, half_speed, half_thick, half_width
from kit import *

WOUNDS = [(2.30, 18, 78, 1), (4.62, 104, 46, 2), (9.35, -74, 62, 3)]        # U, v, radius, seed. The first one cuts the Seam


def reload():
    """Opens the finished ship and finds the shared materials again."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "unanimous.blend"))
    del MATS[len(FRESH_NAMES):]
    for i, m in enumerate(FRESH_NAMES):
        MATS[i] = bpy.data.materials.get(m) or material(m, (.10, .085, .088), .2, .3)      # only the unlit lamp isn't used on the whole ship
    return bpy.data.objects["Unanimous"]


def soot_material():
    h, w = 128, 512
    v, u = np.linspace(0, 1, h)[:, None], np.linspace(0, 1, w)[None]
    streak = drift(h, w, 31, 9, .10)
    a = np.clip((1 - v) ** 1.7 * (.95 - .55 * streak * (.3 + v)), 0, .92) * (1 - smoothstep(.82, 1, v))
    a = a * smoothstep(.0, .10, u) * smoothstep(1.0, .90, u)
    px = np.zeros((h, w, 4), np.float32)
    px[..., :3], px[..., 3] = (.012, .010, .011), a
    img = bpy.data.images.new("Soot", w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material("Soot", (.012, .010, .011), 0, .95)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    return add_mat(m)


class Wound:
    """Polar coordinates on the skin round a hole."""

    def __init__(self, U, v, R_, seed):
        self.U, self.v, self.R, self.k = U, v, R_, half_speed(U)
        q = np.random.default_rng(seed)
        self.a, self.p = q.uniform(.02, .07, 7) / np.arange(1, 8) ** .5, q.uniform(0, 6.28, 7)
        self.turn = q.uniform(0, 6.28)

    def r(self, t):
        t = np.asarray(t, float)
        return self.R * (1 + sum(a * np.sin((i + 2) * t + p) for i, (a, p) in enumerate(zip(self.a, self.p))))

    def at(self, t, k, h):
        t, k, h = np.broadcast_arrays(*(np.asarray(x, float) for x in (t, k, h)))
        r = self.r(t) * k
        return hull.surface(self.U + r * np.cos(t) / self.k, self.v + r * np.sin(t), h)


def wound(root, body, i, w, SOOT):
    tag = f"{i:02d}"
    n, D = 72, 36.0
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    g = Geo()
    g.rings([w.at(t, k, h) for k, h in ((1.02, 25), (1, 0), (.95, -9), (.90, -20), (.80, -D))], [SHADE, SHADE, SHADE, SHADE], (SHADE, SHADE))
    S.carve(body, [g.obj("cut")])
    rng = np.random.default_rng(50 + i)
    mid = V(w.at(0, 0, 60))
    g = Geo()
    # inside: decks seen edge-on, ribs, columns, conduits and torn coils
    for j, h in enumerate((-7.5, -15.5, -23.5)):
        inner = .60 + .06 * j + .17 * np.interp(t, np.linspace(0, 2 * np.pi, 25), rng.random(25))
        inner = np.minimum(inner, .92)
        wall = (.955, .925, .885)[j]
        k0 = len(g.f)
        g.grid([w.at(t, wall, h), w.at(t, inner, h), w.at(t, inner, h - 1.1), w.at(t, wall, h - 1.1)], (SHADE, METAL, BLACK), wrap_v=True, orient=False)
        P = np.vstack(g.v)
        q = g.f[k0]
        if np.cross(P[q[1]] - P[q[0]], P[q[2]] - P[q[1]]) @ (np.array(mid) - P[q[0]]) < 0:
            g.f[k0:] = [x[::-1] for x in g.f[k0:]]
        for a in np.arange(0, 2 * np.pi, 2 * np.pi / 22) + .1 * j:         # beams under each deck, some bent past its edge
            e = float(np.interp(a, t, inner)) - rng.uniform(-.02, .07)
            g.wire([tuple(w.at(a, x, h - 1.7 - y)) for x, y in ((wall, 0), ((wall + e) / 2, 0), (e, rng.uniform(0, 3)))], [.7, .6, .4], METAL, 5)
            if rng.random() < .7:
                x = (wall + e) / 2
                g.tube(w.at(a, x, h - 1.1), w.at(a, x, h - 8), .45, PORCELAIN, 6)
        for a in rng.uniform(0, 6.28, 7):             # rooms with their lights still on, just behind the edge of the deck
            m = frame_facing(w.at(a, wall - .012, h - 4.2), w.at(a, 0, h - 4.2), w.at(a, wall, h))
            window_row(g, m, -5, 5, 0, .6, .1, 1.8)
    for a in np.arange(0, 2 * np.pi, 2 * np.pi / 26):
        g.wire([tuple(w.at(a, k, h)) for k, h in ((.985, -.8), (.94, -9), (.89, -20), (.795, -D + .5))], 1.0, PORCELAIN, 5)
    for c in range(16):
        a, h, long = rng.uniform(0, 6.28), rng.choice([-5, -12.5, -20.5, -28]), rng.uniform(.16, .42)
        P = [w.at(a + .10 * x * rng.uniform(-1, 1), .97 - long * x, h - 5 * x * x * rng.random()) for x in np.linspace(0, 1, 5)]
        r = rng.uniform(.5, 1.3)
        g.wire([tuple(p) for p in P], r, BLACK if c % 3 else METAL, 7)
        d = V(P[-1]) - V(P[-2])
        g.lathe(aim(P[-1], d), [(-.2, r * .72), (.25, r * .55)], ROSE if c % 4 == 0 else METAL, n=8)
    for c in range(9):                                # floor of the hole: what lay deepest
        a, k = rng.uniform(0, 6.28), rng.uniform(.1, .62)
        g.ball(Matrix.Translation(V(w.at(a, k, -D + 1))) @ R(rng.uniform(0, 90), "X"), rng.uniform(3, 8, 3), BLACK if c % 2 else METAL, 10, 6)
    k0 = len(g.f)                                     # torn, curled skin round the part that hasn't begun to close
    T_ = t[(np.cos(t - w.turn) < .35)]
    T_ = np.sort((T_ - w.turn) % (2 * np.pi)) + w.turn
    curl = np.interp(T_, np.linspace(T_[0], T_[-1], 40), rng.random(40))
    g.grid([w.at(T_, 1.03, .1), w.at(T_, .985, .9 + 2.5 * curl), w.at(T_, .955 - .05 * curl, 1.0 + 7 * curl), w.at(T_, .985, -.6 + 2.0 * curl)], (PORCELAIN, SHADE, METAL), orient=False)
    g.look(k0, w.at(0, 0, 200))
    g.obj(f"Wound_{tag}_Inside", root, angle=32)
    # soot, thickest at the hole and gone well before two radii
    span = np.linspace(w.turn + 1.0, w.turn + 2 * math.pi - 1.0, 60)
    s = np.array([1.0, 1.10, 1.25, 1.5, 1.85])
    me = bpy.data.meshes.new(f"Soot_{tag}")
    P = np.array([w.at(span, k, .55) for k in s])
    f = [(a * 60 + b, a * 60 + b + 1, (a + 1) * 60 + b + 1, (a + 1) * 60 + b) for a in range(4) for b in range(59)]
    if np.cross(P[0, 1] - P[0, 0], P[1, 1] - P[0, 1]) @ (np.array(mid) - P[0, 0]) < 0:
        f = [q[::-1] for q in f]
    me.from_pydata(P.reshape(-1, 3).tolist(), [], f)
    me.materials.append(MATS[SOOT])
    vs = (s - 1) / (s[-1] - 1)
    uv = [((q % 60) / 59, vs[q // 60]) for face in f for q in face]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uv, np.float32).ravel())
    link(bpy.data.objects.new(f"Soot_{tag}", me), root)
    # healing: a clean new skin grows from one side in soft lobes, and threads reach across ahead of it
    g = Geo()
    H = np.linspace(w.turn - 1.45, w.turn + 1.45, 46)
    x = (H - w.turn) / 1.45
    reach = (1 - x ** 4) * (.50 + .13 * np.sin(5.2 * H + i) + .06 * np.sin(11 * H))
    rows = [w.at(H, 1.05 - (.05 + reach) * u - .0, 1.0 + 3.0 * math.sin(math.pi * min(u * 1.05, 1)) - .6 * u) for u in np.linspace(0, 1, 9)]
    rows.append(w.at(H, 1.05 - (.05 + reach) * .97, -1.6))
    k0 = len(g.f)
    g.grid(rows, PORCELAIN, orient=False)
    g.look(k0, w.at(0, 0, 300))
    g.wire([tuple(p) for p in w.at(H[1:-1], 1.0 - reach[1:-1], .3)], 1.5, PORCELAIN, 8)
    g.wire([tuple(p) for p in w.at(H[2:-2], 1.0 - reach[2:-2], 1.7)], .32, ROSE, 5)
    for a in np.linspace(-1.25, 1.25, 17):
        a0 = w.turn + a
        k = 1 - float(np.interp(a0, H, reach))
        b0 = w.turn + math.pi - a * 1.05 + rng.uniform(-.2, .2)
        p, q = V(w.at(a0, k, .3)), V(w.at(b0, .99, -.3 - 8 * (rng.random() < .3)))
        n_ = (mid - V(w.at(0, 0, 0))).normalized()
        full = rng.random() < .55
        L = np.linspace(0, 1 if full else rng.uniform(.35, .7), 9)
        P = [p.lerp(q, u) - n_ * 14 * math.sin(math.pi * u) * rng.uniform(.8, 1.2) * .7 for u in L]
        g.wire(P, np.interp(L, [0, .5, 1], [1.7, .55, 1.3]) if full else np.linspace(1.7, .25, 9), PORCELAIN, 7)
        g.ball(Matrix.Translation(P[4]), (1.1, 1.1, 1.1), ROSE, 8, 6)
    g.obj(f"Wound_{tag}_Healing", root, angle=60)


def frame_facing(p, toward, up_to):
    p, z = V(p), (V(toward) - V(p)).normalized()
    u = V(up_to) - p
    return aim(p, z, u)


def damaged():
    root = reload()
    SOOT = soot_material()
    body = bpy.data.objects["Hull"]
    ws = [Wound(*w) for w in WOUNDS]
    centers = [np.array(w.at(0, 0, 0)) for w in ws]
    gone = 0
    for ob in list(root.children_recursive):
        if ob.name in bpy.data.objects and ob.type == "MESH" and ob.name.startswith(("Taken", "FieldCoil", "FTLCell", "Thought", "ShieldNode", "StillLance", "Seed_", "RimThr", "ReminderT", "InvitationD", "Engine")):
            c = np.array(ob.matrix_world.translation)
            for w, q in zip(ws, centers):
                if np.linalg.norm(c - q) < w.R * (1.18 if not ob.name.startswith("Taken") else 1.5):
                    if ob.name.startswith("Engine") and np.linalg.norm(c - q) > w.R:
                        continue
                    bpy.data.objects.remove(ob)
                    gone += 1
                    break
    light = bpy.data.objects["Seam_Light"]            # the current stops short of the cut and is dark for a long way each side
    me = light.data
    me.materials.append(MATS[DIM])
    dark = len(me.materials) - 1
    drop = []
    for p in me.polygons:
        q = np.array(p.center)
        d = np.linalg.norm(q - centers[0])
        if d < ws[0].R * 1.05:
            drop.append(p.index)
        elif d < 520 and p.normal @ V(hull.place(WOUNDS[0][0])[:3, 2]) > -.2:
            p.material_index = dark
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[k] for k in drop], context="FACES")
    bm.to_mesh(me)
    bm.free()
    for n in ("EngineGlow_02", "EngineGlow_05"):      # two engines out
        ob = bpy.data.objects.get(n)
        if ob:
            ob.data = ob.data.copy()
            ob.data.materials.clear()
            ob.data.materials.append(MATS[DIM])
    for i, w in enumerate(ws):
        wound(root, body, i + 1, w, SOOT)
    print("CHECK lost", gone, "parts")
    print(f"BUILD damaged triangles {triangles(root):,}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "damage", "unanimous_damaged.blend"))
    export("damage/unanimous_damaged.glb", root)


# ---------------------------------------------------------------- wreck
CUTS = [.55, 1.72, 2.62, 3.86, 4.92, 5.72]            # where the loop has parted, once round
GAP = .055


def section(u, q, s):
    """Point inside the band: q across, s from one skin (-1) to the other (1)."""
    c, t, w, n = hull.spine(u)
    q, s = np.broadcast_arrays(np.asarray(q, float), np.asarray(s, float))
    return c + w * (half_width(u) * q)[..., None] + n * (half_thick(u) * hull.profile(q) * s)[..., None]


def broken_end(g, u0, d, seed):
    """What shows where the loop has parted. d is +1 when the missing part lies toward higher u."""
    rng = np.random.default_rng(seed)
    m = lambda x: u0 + d * x / 535                    # metres past the break
    q = np.linspace(-.93, .93, 19)
    tear = lambda: np.interp(q, np.linspace(-1, 1, 11), rng.uniform(-24, 15, 11))
    mid = section(m(200), 0, 0)
    for s in (-.72, -.36, 0, .36, .72):               # decks, each torn at a different length
        e = tear()
        rows = [np.array([section(m(x if x < -1 else e[i]), q[i], s) for i in range(19)]) for x in (-58, -30, 0)]
        nrm = hull.spine(u0)[3]
        k0 = len(g.f)
        g.grid([*rows, *(r - nrm * .9 for r in rows[::-1])], (SHADE, SHADE, METAL, BLACK, BLACK, SHADE), orient=True, wrap_u=True)
        for i in range(1, 18, 3):
            g.wire([tuple(section(m(x), q[i], s - .045)) for x in (-56, -25, e[i] + rng.uniform(-4, 6))], [.8, .7, .4], METAL, 5)
            if s < .7:
                g.wire([tuple(section(m(e[i] * .5 - 16), q[i], z)) for z in (s, s + .33)], .7, PORCELAIN, 6)
        for i in rng.choice(np.arange(2, 17), 3, False):
            a = section(m(e[i] - 9), q[i], s + .17)
            window_row(g, aim(a, mid - a, nrm), -5, 5, 0, .35, .1, 1.8)
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    ringq, rings_ = np.sin(a) * .985, np.sign(np.cos(a)) * np.minimum(1, np.abs(np.cos(a)) * 4)
    for x in (-4, -21, -38, -55):                     # hull frames
        P = [tuple(section(m(x + rng.uniform(-1.5, 1.5)), b * .985, c * .93)) for b, c in zip(ringq, rings_)]
        g.wire(P, 1.5, PORCELAIN, 6, closed=True)
    P = np.array([section(m(-58), b, c * .97) for b, c in zip(ringq, rings_)])      # bulkhead at the back, ribbed, so nothing is hollow
    c = section(m(-58), 0, 0)
    k0 = len(g.f)
    g.grid([P, c + (P - c) * .5, c + (P - c) * .02], SHADE, wrap_v=True, orient=False)
    g.look(k0, mid)
    for k in range(10):                               # conduits hanging out of the break
        b, s, long = rng.uniform(-.85, .85), rng.uniform(-.8, .8), rng.uniform(4, 34)
        bend = rng.uniform(-.10, .10, 2)
        P = [tuple(section(m(x), b + bend[0] * y * y, s + bend[1] * y * y)) for x, y in ((-54, 0), (-20, 0), (long * .4, .6), (long, 1.4))]
        r = rng.uniform(.7, 1.8)
        g.wire(P, [r, r, r * .9, r * .7], BLACK if k % 2 else METAL, 7)
    for f in (0, 2 * math.pi):                        # the Seam's own conductor, bare
        P = [tuple(hull.surface(m(x) + f, y, -5.5)) for x, y in ((-60, 0), (-18, 0), (14, 1.5), (30, 6))]
        g.wire(P, [2.2, 2.2, 1.8, .7], BLACK, 9)


def wreck():
    root = reload()
    from mathutils import noise
    body = bpy.data.objects["Hull"]
    su = np.linspace(0, 2 * np.pi, 900, endpoint=False)
    C, _, _, _ = hull.spine(su)
    near = lambda P: su[np.argmin(((P[:, None, :] - C[None]) ** 2).sum(2), 1)]
    N = len(CUTS)

    def piece_of(u, margin):
        u = np.asarray(u) % (2 * np.pi)
        out = np.full(u.shape, -1)
        for i in range(N):
            a, b = CUTS[i] + margin, CUTS[(i + 1) % N] - margin
            if i == N - 1:
                b += 2 * np.pi
            x = np.where(u < a - .5, u + 2 * np.pi, u) if i == N - 1 else u
            out = np.where((x > a) & (x < b), i, out)
        return out

    me = body.data
    nf = len(me.polygons)
    cen = np.empty(nf * 3)
    me.polygons.foreach_get("center", cen)
    cen = cen.reshape(-1, 3)
    u = np.concatenate([near(cen[i:i + 3000]) for i in range(0, nf, 3000)])
    jag = np.array([noise.noise(V(p * .021)) for p in cen]) * .035
    face_piece = piece_of(u + jag, GAP * .55)
    pieces, drift_ = [], [((-150, -120, 90), (9, -14, 6)), ((-60, -260, 190), (-16, 8, 12)), ((-300, -80, 40), (6, 18, -14)), ((-170, 150, -190), (14, -10, 9)), ((190, -130, -220), (-12, 15, 16)), ((260, 160, 30), (10, 9, -18))]
    import bmesh
    objs = [o for o in root.children_recursive if o.type == "MESH" and o is not body]
    keep = {}
    for ob in objs:
        if ob.name.startswith(("Collision", "Trigger", "Thought", "FTLCell", "EngineGlow", "BayField")):
            continue
        me2 = ob.data
        c = np.array(ob.matrix_world @ (sum((V(b) for b in ob.bound_box), V()) / 8))[None]
        size = max(ob.dimensions)
        if ob.name in ("Seam_Light", "Radiators", "Fittings", "BootRoute"):
            keep[ob] = "split"
        else:
            k = int(piece_of(near(c), GAP + size * .42 / 535)[0])
            if k >= 0:
                keep[ob] = k
    for i in range(N):
        a, b = CUTS[i], CUTS[(i + 1) % N] + (2 * np.pi if i == N - 1 else 0)
        pivot = V(hull.spine((a + b) / 2)[0])
        P = empty(f"Piece_{i + 1:02d}", root, Matrix.Translation(pivot), 40)
        pieces.append(P)

        def cut_out(src, name, fp):
            bm = bmesh.new()
            bm.from_mesh(src.data)
            bm.transform(Matrix.Translation(-pivot) @ src.matrix_world)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, fp) if k != i], context="FACES")
            if not bm.faces:
                bm.free()
                return
            m2 = bpy.data.meshes.new(name)
            bm.to_mesh(m2)
            bm.free()
            for s in src.material_slots:
                m2.materials.append(MATS[DIM] if s.material == MATS[ROSE] and i not in (1, 3) else s.material)
            link(bpy.data.objects.new(name, m2), P)
        cut_out(body, f"Hull_{i + 1}", face_piece)
        for ob, k in keep.items():
            if k == "split":
                mw = ob.matrix_world
                q = np.array([tuple(mw @ p.center) for p in ob.data.polygons])
                uu = np.concatenate([near(q[j:j + 3000]) for j in range(0, len(q), 3000)])
                cut_out(ob, f"{ob.name}_{i + 1}", piece_of(uu, GAP * 1.1))
        g = Geo()
        broken_end(g, a + GAP, -1, 10 * i + 1)
        broken_end(g, b - GAP, 1, 10 * i + 2)
        g.v = [np.asarray(v) - np.array(pivot) for v in g.v]
        g.obj(f"Inside_{i + 1}", P, angle=32)
        n = 5
        for j in range(n):
            x0, x1 = a + GAP + (b - a - 2 * GAP) * j / n, a + GAP + (b - a - 2 * GAP) * (j + 1) / n
            for h, (q0, q1) in enumerate(((-1, 0), (0, 1))):
                collider(f"Collision_Piece_{i + 1:02d}_{j * 2 + h + 1:02d}", P, [tuple(section(x, q, s) - np.array(pivot)) for x in (x0, x1) for q in (q0, (q0 + q1) / 2, q1) for s in (-1, 1)])
    for ob, k in keep.items():
        if k != "split":
            mw = ob.matrix_world.copy()
            ob.parent = pieces[k]
            ob.matrix_parent_inverse = Matrix()
            ob.matrix_basis = pieces[k].matrix_basis.inverted() @ mw
            for nla in (list(ob.animation_data.nla_tracks) if ob.animation_data else []):
                ob.animation_data.nla_tracks.remove(nla)
    kept = set(pieces) | {o for P in pieces for o in P.children_recursive}
    for ob in list(root.children_recursive):
        if ob not in kept:
            bpy.data.objects.remove(ob)
    for ob in bpy.data.objects:
        ob.animation_data_clear()
    for P, (move, turn) in zip(pieces, drift_):
        P.location += V(move)
        P.rotation_euler = [math.radians(x) for x in turn]
    bpy.context.view_layer.update()
    g = Geo()                                         # threads that still reach for each other across the gaps
    rng = np.random.default_rng(4)
    for i in range(N):
        A, B = pieces[i], pieces[(i + 1) % N]
        u = CUTS[(i + 1) % N]
        for k in range(5 if i in (0, 2, 3) else 2):
            q = rng.uniform(-.8, .8)
            loc = lambda P, x: P.matrix_world @ (V(section(x, q, rng.uniform(-.6, .6))) - V(hull.spine(pivot_u(pieces.index(P)))[0]))
            p0, p1 = loc(A, u - GAP * 1.4), loc(B, u + GAP * 1.4)
            for a_, b_ in ((p0, p1), (p1, p0)):
                L = np.linspace(0, rng.uniform(.25, .46), 8)
                g.wire([a_.lerp(b_, float(x)) + V((0, 0, -26 * math.sin(math.pi * float(x)))) for x in L], np.linspace(2.4, .3, 8), PORCELAIN, 6)
    ob = g.obj("Threads", pieces[1], angle=60)
    ob.matrix_basis = pieces[1].matrix_world.inverted()
    bpy.context.view_layer.update()
    root.name = "Unanimous_Wreck"
    print(f"BUILD wreck triangles {triangles(root):,}, pieces {len(pieces)}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "damage", "unanimous_wreck.blend"))
    export("damage/unanimous_wreck.glb", root)


def pivot_u(i):
    a, b = CUTS[i], CUTS[(i + 1) % len(CUTS)] + (2 * math.pi if i == len(CUTS) - 1 else 0)
    return (a + b) / 2


FRESH_NAMES = []
if __name__ == "__main__":
    fresh()
    FRESH_NAMES = [m.name for m in MATS]
    os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
    if "damaged" in PICK or not PICK:
        damaged()
    if "wreck" in PICK or not PICK:
        wreck()
    for name, file in (("31_damaged", "damage/unanimous_damaged.glb"), ("32_wreck", "damage/unanimous_wreck.glb"), ("close31", "damage/unanimous_damaged.glb"), ("close32", "damage/unanimous_wreck.glb")):
        if not (PICK and wanted(name)):
            continue
        fresh()
        root = bring_in(file)
        only()
        st = Stage(lens=50)
        if name == "31_damaged":
            st.frame_up((-.62, -1, .36), (-.9, -.75, .85), (.9, .8, .1), corners(visible_meshes(root)), .0)
        elif name == "32_wreck":
            st.frame_up((-.62, -1, .36), (-.9, -.75, .85), (.9, .8, .1), [ob.matrix_world @ V(c) for ob in visible_meshes(root) if ob.name.startswith("Hull") for c in ob.bound_box], .0)
        elif name == "close31":
            w = Wound(*WOUNDS[0])
            p = V(w.at(0, 0, 0))
            n = (V(w.at(0, 0, 10)) - p).normalized()
            st.light(tuple(n + V((-.4, .1, .6))), (.9, .8, .1), tuple(n))
            st.look_from(p + n * 190 + V((-60, 0, 60)), p, 35, (0, 0, 1))
        else:
            P = bpy.data.objects["Piece_03"]
            e = P.matrix_world @ (V(section(CUTS[2] + GAP, 0, 0)) - V(hull.spine(pivot_u(2))[0]))
            c = P.matrix_world.translation
            d = (e - c).normalized()
            st.look_from(e + d * 330 + V((-160, -160, 60)), e, 35, (0, 0, 1))
        st.shoot(name)
