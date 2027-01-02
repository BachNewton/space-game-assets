"""The uniform of the Common Resolve on a body of species.py. species_clothes.py calls it for whoever "wears" make="uniform".

Cut, folds, button band, cords and colors are the officers'. Cloth, belt, buckle, emblem and rank bars are laid on as tools/person.py lays them on a human, measured on this
person's own hung cloth and joints. Then come the things of one person, listed under "also": each is a function here that returns parts like those of species_clothes.py.
"""
import math

import numpy as np
from scipy.spatial import cKDTree

from species_clothes import band, grid_faces, grid_uv, resampled, smooth, unit

METAL = dict(color=(.62, .42, .22), rough=.30, metal=1.0)


class Rays:
    """Where a line meets a mesh of quads."""

    def __init__(self, V, F):
        T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
        self.a, self.e, self.f = V[T[:, 0]], V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
        self.mid = V[T].mean(1)

    def hit(self, o, d, far=.3):
        on = np.linalg.norm(np.cross(self.mid - o, d), axis=1) < .03
        a, e, f = self.a[on], self.e[on], self.f[on]
        h = np.cross(d, f)
        k = (e * h).sum(1)
        k = np.where(np.abs(k) < 1e-14, 1e-14, k)
        s = o - a
        u = (s * h).sum(1) / k
        q = np.cross(s, e)
        v, t = (q @ d) / k, (f * q).sum(1) / k
        ok = (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < far)
        return o + d * t[ok].min() if ok.any() else None


def laid(c, V, F, uv, soft=.006, hung=None):
    W, moves = hung or c.like(V, soft=soft)
    N = np.zeros_like(V)
    d = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    for k in range(4):
        np.add.at(N, F[:, k], d)
    return dict(V=V, N=unit(N), F=F, uv=uv, W=W, moves=moves)


def turned_out(q, c):
    """The same part with its front outside. A closed thing has its inside within itself, an open one lies on the cloth."""
    V, F = q["V"], q["F"]
    if q.get("made"):                                                      # the sewn cloth itself is right as it is
        return q
    d = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    _, n = c.surface(V[F].mean(1), k=14, soft=.02)
    mid = V[F].mean(1)
    at, inv = np.unique(np.round(V * 1e6).astype(np.int64), axis=0, return_inverse=True)
    e = np.sort(np.stack([inv.ravel()[F], np.roll(inv.ravel()[F], -1, 1)], -1).reshape(-1, 2), 1)
    e = e[e[:, 0] != e[:, 1]]
    shut = (np.unique(e, axis=0, return_counts=True)[1] == 2).mean() > .97
    way = ((mid - V.mean(0)) * d).sum() if shut else (n * d).sum()
    return q if way > 0 else {**q, "F": F[:, ::-1], "uv": q["uv"][:, ::-1], "N": -q["N"]}


def crisp(q):
    """The same part with an edge wherever it turns sharply: every side has its own points."""
    V, F = q["V"][q["F"]].reshape(-1, 3), np.arange(q["F"].size).reshape(-1, 4)
    d = unit(np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]]))
    at = q["F"].ravel()
    near = np.zeros_like(V)
    for i in range(4):                                                     # sides that lie nearly level share their shading
        np.add.at(near, F[:, i], d)
    N = np.repeat(d, 4, 0)
    tree = {}
    for k, v in enumerate(at):
        tree.setdefault(int(v), []).append(k)
    for ks in tree.values():
        n = N[ks]
        N[ks] = unit((n[:, None] * ((n @ n.T) > .6)[..., None]).sum(0))
    return dict(V=V, N=N, F=F, uv=q["uv"], W=q["W"][at], moves={n: m[at] for n, m in q["moves"].items()})


def join(qs):
    """Several parts as one."""
    at = np.cumsum([0] + [len(q["V"]) for q in qs])
    cat = lambda k: np.concatenate([q[k] for q in qs])
    return dict(V=cat("V"), N=cat("N"), F=np.concatenate([q["F"] + a for q, a in zip(qs, at)]), uv=cat("uv"), W=cat("W"), moves={n: np.concatenate([q["moves"][n] for q in qs]) for n in qs[0]["moves"]})


def bevelled(outline, height, project, edge=.0008):
    """A flat outline with rounded edges laid on cloth by project(point, lift). The outline runs out on one side and back on the other, so that a ladder fills it."""
    o = np.array(outline, float)
    d = np.roll(o, -1, 0) - np.roll(o, 1, 0)
    n = unit(np.stack([d[:, 1], -d[:, 0]], 1))
    if (o[:, 0] * np.roll(o, -1, 0)[:, 1] - o[:, 1] * np.roll(o, -1, 0)[:, 0]).sum() < 0:
        n = -n
    rows = [(0, -.001), (0, height - edge), (edge * .35, height - edge * .3), (edge, height)]
    V = np.array([project(q, lift) for inset, lift in rows for q in o - n * inset])
    k = len(o)
    F = [(r * k + i, r * k + (i + 1) % k, (r + 1) * k + (i + 1) % k, (r + 1) * k + i) for r in range(3) for i in range(k)]
    i, j = 0, k - 1
    while j - i > 1:
        F.append((3 * k + i, 3 * k + i + 1, 3 * k + j - 1, 3 * k + j))
        i, j = i + 1, j - 1
    F = np.array(F)
    return V, F, np.stack([V[F][..., 0] * 8, V[F][..., 2] * 8], -1)


def rrect(w, h, r, n=6):
    q = [(sx * (w / 2 - r) + r * math.cos(t), sy * (h / 2 - r) + r * math.sin(t)) for sx, sy, t0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for t in np.radians(np.linspace(t0, t0 + 90, n))]
    return q[-n // 2:] + q[:-n // 2]                                       # begins in the middle of the right side, or the ladder leans


def bar(w, h, r):
    top = [(x, h / 2) for x in np.linspace(w / 2 - r, r - w / 2, 11)]
    cap = [(-w / 2 + r + r * math.cos(t) * 1.0, r * math.sin(t) * (h / 2 / r)) for t in np.radians(np.linspace(108, 180, 4))]
    left = top + cap
    right = [(-x, z) for x, z in cap[::-1]]
    upper = right + left                                                   # from the right tip over the top to the left tip
    return upper + [(x, -z) for x, z in upper[::-1]][1:-1]


def arch(r0, r1, drop=0.0):
    t = np.linspace(0, np.pi, 25)
    return [(r1 * math.cos(a), r1 * math.sin(a) + drop) for a in t] + [(r0 * math.cos(a), r0 * math.sin(a) + drop) for a in t[::-1]]


def flat_on(rays, o, n, across, up, high=100):
    """A badge curved a little as the cloth under it is. It lies on the highest points, never in the folds."""
    n = unit(n)
    hits = []
    for a in np.linspace(-1, 1, 15):
        for b in np.linspace(-1, 1, 9):
            p = rays.hit(o + across * a + up * b + n * .12, -n)
            if p is not None:
                hits.append((a, b, (p - o) @ n))
    H = np.array(hits)
    form = lambda a, b: np.stack([a, b, np.ones_like(a), a * a, a * b, b * b], -1)
    tilt = np.linalg.lstsq(form(H[:, 0], H[:, 1]), H[:, 2], rcond=None)[0]
    rise = np.percentile(H[:, 2] - form(H[:, 0], H[:, 1]) @ tilt, high) + .0004
    la, lu = np.linalg.norm(across), np.linalg.norm(up)
    return lambda q, lift: o + across * q[0] / la + up * q[1] / lu + n * (form(np.float64(q[0] / la), np.float64(q[1] / lu)) @ tilt + rise + lift)


class Waist:
    """The belt's path: snug round the hung cloth at the waist."""

    def __init__(self, c, arms):
        V, self.m = c.V, 128
        self.z = float(c.cut["waist"])
        ring = V[(np.abs(V[:, 2] - self.z) < .024) & (c.W[:, arms].sum(1) < .2)]
        self.c = (ring[:, :2].max(0) + ring[:, :2].min(0)) / 2
        self.ang = ang = np.linspace(0, 2 * np.pi, self.m, endpoint=False)
        a, rr = np.arctan2(ring[:, 1] - self.c[1], ring[:, 0] - self.c[0]) % (2 * np.pi), np.linalg.norm(ring[:, :2] - self.c, axis=1)
        close = np.abs((a[None] - ang[:, None] + np.pi) % (2 * np.pi) - np.pi) < .07
        rims = []
        for h in (-.021, 0, .021):
            on = np.abs(ring[:, 2] - self.z - h) < .009
            r = np.array([np.percentile(rr[k & on] if (k & on).any() else rr[k], 85) for k in close]) + .0008
            for _ in range(8):
                r = np.maximum(r - .0004, (np.roll(r, 1) + np.roll(r, -1)) / 2 * .6 + r * .4)
            rims.append(r)
        lean = np.clip((rims[2] - rims[0]) / .042, -.35, .35)
        for _ in range(6):
            lean = (np.roll(lean, 1) + 2 * lean + np.roll(lean, -1)) / 4
        self.lean, self.rad = lean, np.max([rims[i] - lean * h for i, h in enumerate((-.021, 0, .021))], axis=0)
        self.sag = -.0035 * np.clip(-np.sin(ang), 0, 1) ** 2               # the buckle's weight
        P = np.stack([self.c[0] + self.rad * np.cos(ang), self.c[1] + self.rad * np.sin(ang), np.full(self.m, self.z)], 1)
        near = cKDTree(c.V).query(P, 10)[1]
        w = c.W[near].mean(1)
        for _ in range(4):
            w = (np.roll(w, 1, 0) + w * 2 + np.roll(w, -1, 0)) / 4
        self.W = w

    def at(self, g, lift, h):
        f = lambda q: np.interp(g, np.r_[self.ang, 2 * np.pi], np.r_[q, q[0]], period=2 * np.pi)
        r = f(self.rad) + lift + f(self.lean) * h
        return np.stack([self.c[0] + r * np.cos(g), self.c[1] + r * np.sin(g), self.z + f(self.sag) + h], -1)

    def strap(self, gs, prof, close=False, uv0=0.0):
        prof = np.array(prof)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
        run /= run[-1]
        n, k = len(gs), len(prof)
        V = self.at(gs[:, None], prof[None, :, 0], prof[None, :, 1]).reshape(-1, 3)
        F, uv = grid_faces(n, k, close), []
        i = np.arange(n if close else n - 1)
        corner = [(0, 0), (1, 0), (1, 1), (0, 1)]
        F, uv = [], []
        for a in i:
            for b in range(k - 1):
                F.append([((a + x) % n) * k + b + y for x, y in corner])
                uv.append([[.90 + .09 * run[b + y], uv0 + (a + x) / self.m * 2] for x, y in corner])
        if not close:
            for a, way in ((0, 1), (n - 1, -1)):
                i_, j_ = 0, k - 1
                while j_ - i_ > 1:
                    F.append([a * k + q for q in (i_, i_ + 1, j_ - 1, j_)][::-way])
                    uv.append([[.945, .5]] * 4)
                    i_, j_ = i_ + 1, j_ - 1
        W = self.W[np.round((gs % (2 * np.pi)) / (2 * np.pi) * self.m).astype(int) % self.m]
        return V, np.array(F), np.array(uv, float), np.repeat(W, k, 0)


def uniform(c, legs, J, bones, w):
    """Lists of parts by mesh: {"Tunic": [(material, part), ...], "Belt": ...}."""
    full = dict(zip(c.names, c.moves))
    piece = lambda on: dict(V=c.V, N=c.N, F=c.F[on], uv=c.uv[on], W=c.W, moves=full, made=True)
    out = {"Tunic": [("Tunic", piece(c.kind == 0)), ("Trim", piece(c.kind == 1))]}
    arms = [i for i, b in enumerate(bones) if b.startswith(("upper_arm", "forearm", "hand"))]
    belt = Waist(c, arms)
    flat = lambda lo, hi, half: [(lo, -half), (hi - .0016, -half), (hi - .0004, -half + .0013), (hi, -half + .0042), (hi, half - .0042), (hi - .0004, half - .0013), (hi - .0016, half), (lo, half)]
    gf = 1.5 * np.pi
    none = lambda V: {n: np.zeros_like(V) for n in c.names}
    strap = lambda *a, **k: (lambda V, F, uv, W: turned_out(crisp(laid(c, V, F, uv, hung=(W, none(V)))), c))(*belt.strap(*a, **k))
    covered = "apron" in w.get("also", {})                                 # under an apron, buckle and loose end would only press through
    out["Belt"] = [("Leather", join([strap(belt.ang, flat(-.004, .0042, .0205), close=True)] + ([] if covered else [strap(np.linspace(gf + .15, gf + .86, 20), flat(.0035, .0074, .0200), uv0=.31),
                                     strap(np.linspace(gf + .40, gf + .475, 4), flat(.0035, .0096, .0235), uv0=.77)])))]
    front = belt.W[int(belt.m * .75)]
    plate = lambda q, lift: np.array([belt.c[0] + q[0], belt.c[1] - belt.rad[int(belt.m * .75)] - .0056 - lift + (q[0] / .05) ** 2 * .002, belt.z + belt.sag[int(belt.m * .75)] + q[1]])
    still = lambda shape: turned_out(crisp(laid(c, *shape, hung=(np.tile(front, (len(shape[0]), 1)), none(shape[0])))), c)
    buckle = [still(bevelled(rrect(.058, .048, .007), .0064, plate, .0012)), still(bevelled(arch(.0085, .0115, -.002), .0080, plate, .0006)),
              still(bevelled([(x, z - .0075) for x, z in rrect(.036, .003, .0014)], .0080, plate, .0006))]
    if not covered:
        out["Buckle"] = [("Insignia", join(buckle))]
    rays = Rays(c.V, c.F)
    sits = lambda shape: turned_out(crisp(laid(c, *shape, soft=.008)), c)
    ez = J["upper_arm_L"][2] - .085
    on = flat_on(rays, np.array([w.get("emblem", .56) * J["upper_arm_L"][0], -.1, ez]), np.array([.22, -1, .12]), np.array([.026, 0, 0]), np.array([0, 0, .016]), 85)
    out["Emblem"] = [("Insignia", join([sits(bevelled(arch(.0118, .0158), .0034, on)), sits(bevelled([(x, z - .0062) for x, z in bar(.052, .0040, .0019)], .0034, on))]))]
    for n in range(1, w.get("rank", 1) + 1):
        bars = []
        for s, side in (("L", 1), ("R", -1)):
            e, h = J["forearm_" + s], J["hand_" + s]
            ax = unit(h - e)
            th = J["index_01_" + s] - J["little_01_" + s]
            th = unit(th - ax * (th @ ax))
            o = np.cross(th, ax) * side
            o = -o if o[0] * side < 0 else o
            end = e + (h - e) * w["cut"].get("sleeve", 1)                  # a shorter sleeve carries them at its own end
            bars.append(sits(bevelled(bar(.030, .0052, .0024), .0018, flat_on(rays, end - ax * (.0015 + .0088 * n), o, th * .015, ax * .0040), .0007)))
        out[f"RankBar_{n}"] = [("Insignia", join(bars))]
    for name, more in w.get("also", {}).items():
        for mesh, parts in globals()[name](c, legs, J, bones, belt, **more).items():
            out.setdefault(mesh, []).extend(parts)
    return out


# ---------------------------------------------------------------- what single people wear with it

def both_sides(P, W, moves, thick, tile, c, fold=None):
    """A sheet of cloth with a back: P is a grid of points (rows, columns, 3), outward to the front. Its edges are turned."""
    n, m = P.shape[:2]
    du, dv = np.gradient(P, axis=1), np.gradient(P, axis=0)
    N = unit(np.cross(du, dv))
    if N[n // 3, m // 2, 1] > 0:
        N = -N
    inset = [(0, 0), (1, 1), (1, 1)]
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    edge = np.minimum(np.minimum(i, n - 1 - i), np.minimum(j, m - 1 - j))
    hem = .0011 * np.exp(-((edge - 2.5) / .9) ** 2) * (edge < 6)           # the stitched hem
    half = thick / 2 * np.where(edge == 0, .45, 1)
    A, B = P + N * (half + hem)[..., None], P - N * half[..., None]
    V = np.concatenate([A.reshape(-1, 3), B.reshape(-1, 3)])
    Fa = grid_faces(n, m)
    uva = grid_uv(np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, m // 2], axis=0), axis=1))] / tile, np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))] / tile)
    k = n * m
    ring = np.r_[np.arange(m), np.arange(1, n) * m + m - 1, (n - 1) * m + np.arange(m - 2, -1, -1), np.arange(n - 2, 0, -1) * m]
    Fr = np.stack([ring, np.roll(ring, -1), np.roll(ring, -1) + k, ring + k], 1)
    flat = np.stack([j, i], -1).reshape(-1, 2) * .01 / tile
    F = np.concatenate([Fa, Fa[:, ::-1] + k, Fr])
    uv = np.concatenate([uva, uva[:, ::-1], np.repeat(flat[ring][:, None], 4, 1) + np.array([[0, 0], [.01, 0], [.01, .01], [0, .01]])])
    both = lambda a: np.concatenate([a, a])
    return turned_out(laid(c, V, F, uv, hung=(both(W), {q: both(d) for q, d in moves.items()})), c)


def spanned(c, G, way, gap, laps=8, near=.010):
    """A grid of points G lying on the cloth c as a second cloth does: on the highest folds under it, with the rest spanned between them. way: outward at each point."""
    G = G.copy()
    for lap in range(laps):
        q = G.reshape(-1, 3)
        d, i = c.tree.query(q, 40, distance_upper_bound=.022)
        has = np.isfinite(d)
        off = np.where(has[..., None], c.V[np.where(has, i, 0)] - q[:, None], 0)
        up = (off * way.reshape(-1, 1, 3)).sum(2)
        aside = np.sqrt(np.maximum((off ** 2).sum(2) - up ** 2, 0))
        need = np.maximum(0, np.where(has & (aside < near), up, -1).max(1) + gap).reshape(G.shape[:2])
        if lap < laps - 1:
            for _ in range(3):
                wide = np.pad(need, 1, mode="edge")
                need = np.maximum(need, .5 * need + .125 * (wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]))
        G = G + way * need[..., None]
        if lap < laps - 1:
            G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
            G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4
    return G


def apron(c, legs, J, bones, belt, cloth="Apron", low=.36, bib=.100, wide=.215, top=.150, tile=.06):
    """A long apron of thick cloth, tied round the waist, its strings hanging at the back. low: height of its hem above the ground against the knee's; bib, wide: half its width at the chest and below."""
    knee, chest = (J["shin_L"][2] + J["shin_R"][2]) / 2, J["upper_arm_L"][2] - top
    hem_ = knee * (1 - low) + .02
    z = np.r_[np.linspace(chest, belt.z, 26)[:-1], np.linspace(belt.z, hem_, 46)]
    m = 41
    t = np.linspace(-1, 1, m)
    half = np.where(z > belt.z + .03, bib + (wide - bib) * smooth(belt.z + .16, belt.z + .03, z) ** 1.5, wide)
    skirt = float(c.V[c.W[:, [i for i, b in enumerate(bones) if b.startswith(("upper_arm", "forearm", "hand"))]].sum(1) < .2][:, 2].min())
    V = np.concatenate([c.V, legs.V])
    arm = np.r_[c.W, legs.W][:, [i for i, b in enumerate(bones) if b.startswith(("upper_arm", "forearm", "hand"))]].sum(1) > .1
    V = V[~arm]
    P = np.zeros((len(z), m, 3))
    for i, h in enumerate(z):
        on = V[np.abs(V[:, 2] - h) < .014]
        ang = np.linspace(-1.25, 1.25, 51)
        mid = np.array([0, on[:, 1].mean()])
        a = np.arctan2(on[:, 0] - mid[0], -(on[:, 1] - mid[1]))
        r = np.linalg.norm(on[:, :2] - mid, axis=1)
        far = np.array([r[np.abs(a - q) < .08].max() if (np.abs(a - q) < .08).any() else 0 for q in ang])
        x, y = mid[0] + far * np.sin(ang), mid[1] - far * np.cos(ang)
        # stretched from the highest point to the next one, as cloth is: the hull of the front
        o = np.argsort(x)
        hull = []
        for k in o:
            while len(hull) > 1 and (x[hull[-1]] - x[hull[-2]]) * (y[k] - y[hull[-2]]) - (y[hull[-1]] - y[hull[-2]]) * (x[k] - x[hull[-2]]) <= 0:
                hull.pop()
            hull.append(k)
        line = np.stack([x[hull], y[hull]], 1)
        line = np.stack([np.interp(np.linspace(0, 1, 400), np.linspace(0, 1, len(line)), line[:, k]) for k in (0, 1)], 1)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        run -= np.interp(0, line[:, 0], run)
        P[i] = np.stack([np.interp(t * half[i], run, line[:, 0]), np.interp(t * half[i], run, line[:, 1]), np.full(m, h)], 1)
    down = smooth(belt.z - .03, hem_, z)[:, None]
    for i in range(1, len(z)):                                             # below the belt it hangs and never goes back in
        if z[i] < belt.z - .05:
            P[i, :, 1] = np.minimum(P[i, :, 1], P[i - 1, :, 1] + .0004)
    for _ in range(6):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N = -N if N[10, m // 2, 1] > 0 else N
    wave = .0060 * down * (np.sin(t * 7.3 + .6) + .6 * np.sin(t * 12.1 + 2)) * (1 - .3 * np.abs(t))
    P = P + N * (.0052 + .0040 * np.exp(-((z - belt.z) / .03) ** 2)[:, None] + np.maximum(wave, 0) + .002 * down)[..., None]
    flat = P.reshape(-1, 3)
    Wt, mt = c.like(flat, soft=.012)
    Wl, _ = legs.like(flat, soft=.05)
    s = smooth(skirt + .10, skirt - .03, flat[:, 2])[:, None]
    hips = np.zeros(len(bones))
    hips[bones.index("hips")] = 1
    Wl = Wl.reshape(len(z), m, -1)
    for _ in range(14):
        Wl[:, 1:-1] = (Wl[:, :-2] + 2 * Wl[:, 1:-1] + Wl[:, 2:]) / 4       # between the legs it follows half of each
    shin = [i for i, b in enumerate(bones) if b.startswith(("shin", "foot", "toe"))]
    for i in shin:                                                         # it hangs from the thighs and doesn't bend with the knee
        up = bones.index(("thigh_" + bones[i][-1]))
        Wl[..., up] += Wl[..., i]
        Wl[..., i] = 0
    Wl = Wl.reshape(len(flat), -1) * .9 + hips * .1
    W = Wt * (1 - s) + Wl * s
    moves = {n: q * (1 - s) for n, q in mt.items()}
    parts = [both_sides(P, W, moves, .0022, tile, c)]
    strap = []
    gs = np.linspace(1.5 * np.pi + .75, 3.5 * np.pi - .75, 70)             # its strings round the waist, over the belt
    V_, F_, uv_, W_ = belt.strap(gs, [(.0025, .0270), (.0052, .0285), (.0056, .0380), (.0052, .0475), (.0025, .0490)])
    strap.append(turned_out(laid(c, V_, F_, uv_ * 8, hung=(W_, {n: np.zeros_like(V_) for n in c.names})), c))
    back = belt.at(np.array([.5 * np.pi]), .010, .038)[0]
    for s_, long, lean in ((1, .26, .16), (-1, .21, -.10)):                # and their ends
        u = np.linspace(0, 1, 16)
        q = np.stack([back[0] + s_ * .008 + lean * .2 * u + .004 * np.sin(u * 9), np.full(16, back[1]) + .004, back[2] - long * u], 1)
        q = q + np.array([0, 1, 0]) * np.maximum(0, c.surface(q)[0][:, 1:2] + .008 - q[:, 1:2])
        x = np.array([-.0105, 0, .0105])
        G = q[:, None] + np.array([1, 0, 0]) * x[None, :, None]
        g = G.reshape(-1, 3)
        Wg, mg = c.like(g, soft=.02)
        strap.append(both_sides(G, Wg, mg, .0016, tile, c))
    knot = band_knot(back + np.array([0, .004, 0]), .013)
    strap.append(turned_out(laid(c, *knot, soft=.02), c))
    # round the neck
    a = np.array([P[0, 2], P[0, -3]])
    path = []
    for p_, sg in zip(a, np.sign(a[:, 0])):
        nape = np.array([0, J["neck"][1] + .075, J["neck"][2] + .01])
        u = np.linspace(0, 1, 30)[:, None]
        q = p_ * (1 - u) ** 2 + 2 * u * (1 - u) * np.array([sg * .105, J["neck"][1] - .01, J["neck"][2] + .055]) + nape * u ** 2
        path.append(q)
    line = np.concatenate([path[0], path[1][::-1][1:]])
    on, n_ = c.surface(line)
    line = np.where((((line - on) * n_).sum(1) < .0050)[:, None], on + n_ * .0050, line)
    for _ in range(10):
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    on, n_ = c.surface(line)
    side = unit(np.cross(unit(np.gradient(line, axis=0)), n_))
    G = line[:, None] + side[:, None] * np.array([-.011, 0, .011])[None, :, None]
    G = spanned(c, G, np.repeat(unit(n_)[:, None], 3, 1), .0026)
    strap.append(both_sides(G, *c.like(G.reshape(-1, 3), soft=.02), .0018, tile, c))
    return {"Apron": [(cloth, join(parts + strap))]}


def band_knot(at, r):
    """A small flat knot."""
    n, m = 9, 12
    a, b = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, m, endpoint=False), indexing="ij")
    V = at + np.stack([r * np.sin(a) * np.cos(b), .62 * r * np.sin(a) * np.sin(b), .8 * r * np.cos(a)], -1).reshape(-1, 3)
    return V, grid_faces(n, m, True), grid_uv(np.arange(n) * .02, np.arange(m + 1) * .02, True)


def shoulder_cloth(c, legs, J, bones, belt, cloth="Towel", side=-1, wide=.120, front=.170, back=.20, tile=.06):
    """A kitchen cloth folded once over the shoulder."""
    x0 = side * abs(J["upper_arm_L"][0]) * .47
    top = J["upper_arm_L"][2] + .05
    u = np.linspace(-1, 1, 54)
    path = np.stack([np.full(54, x0) + side * .012 * np.abs(u), J["upper_arm_L"][1] + np.where(u < 0, u * .13, u * .12), np.where(u < 0, top - (-u) ** 1.6 * front, top - u ** 1.6 * back)], 1)
    for _ in range(3):
        on, n = c.surface(path, k=14, soft=.014)
        path = on + n * .0045
        path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
    path, _ = resampled(path, .0095)
    k = 17
    across = np.linspace(-1, 1, k)
    G = path[:, None] + np.array([1., 0, 0]) * (across * wide / 2)[None, :, None]
    on, n = c.surface(G.reshape(-1, 3), k=14, soft=.012)
    bump = (.0025 + .0035 * np.clip(np.sin(across * 6.1 + .7), 0, 1))[None, :, None]
    G = on.reshape(G.shape) + n.reshape(G.shape) * (.0050 + bump)
    way = unit(n).reshape(G.shape)
    G = spanned(c, G, way, .0048)
    return {"Cloth": [(cloth, both_sides(G, *c.like(G.reshape(-1, 3), soft=.014), .0042, tile, c))]}


def sleeve_rolls(c, legs, J, bones, belt, at=.50, cloth="Tunic", turns=2):
    """Sleeves turned up below the elbow: a soft thick roll where each one ends."""
    parts = []
    for s in "LR":
        ids = np.c_[c.cut[f"id_sleeve_{s}"], c.cut[f"id_sleeve_{s}"][:, :1]]
        n = ids.shape[0]
        m = 49
        col = np.linspace(0, ids.shape[1] - 1.01, m)
        rows = []
        prof = [(3.2, -.001), (3.4, .0040), (2.6, .0072), (1.2, .0085), (-.2, .0082), (-.9, .0100), (-2.2, .0112), (-3.2, .0085), (-3.3, .0035), (-2.5, -.001)]
        for r, lift in prof:
            p, nn = c.on(ids, np.full(m, n - 5.0 + r), col)
            rows.append(p + nn * lift * (1 + .10 * np.sin(col * .31 + r))[:, None])
        V = np.array(rows).reshape(-1, 3)
        F = grid_faces(len(prof), m)
        uv = grid_uv(np.linspace(.1, .16, len(prof)), np.linspace(.1, .5, m))
        W, moves = c.carried(ids, np.repeat([n - 5.0 + r for r, _ in prof], m), np.tile(col, len(prof)))
        parts.append((cloth, turned_out(laid(c, V, F, uv, hung=(W, moves)), c)))
    return {"Tunic": parts}


# ---------------------------------------------------------------- dressed for a fight

def over(c, V):
    """The garment c as it is once it has its thickness: what is worn over it lies on V."""
    import copy
    o = copy.copy(c)
    o.V = V
    o.N = o.normals()
    o.tree = cKDTree(V[:o.n])
    return o


def strip(c, line, wide, thick=.0032, tile=.06, gap=.0024, soft=.012, rows=4, step=.008, hung=None):
    """A strap along a line, lying on the highest folds under it."""
    line = resampled(np.asarray(line, float), step)[0]
    on, n = c.surface(line, k=14, soft=.02)
    for _ in range(8):
        n[1:-1] = unit(n[:-2] + 2 * n[1:-1] + n[2:])
    side = unit(np.cross(unit(np.gradient(line, axis=0)), n))
    G = on[:, None] + side[:, None] * (np.linspace(-.5, .5, rows) * wide)[None, :, None]
    G = spanned(c, G, np.repeat(n[:, None], rows, 1), gap, near=.008)
    W, moves = hung(G.reshape(-1, 3)) if hung else c.like(G.reshape(-1, 3), soft=soft)
    return both_sides(G, W, moves, thick, tile, c), G, n, side


def ring_buckle(c, at, go, n, wide, r=.0021):
    """A frame of round wire over a strap, and its tongue."""
    side = unit(np.cross(go, n))
    a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    box = np.clip(np.stack([np.cos(a), np.sin(a)], 1) * 1.32, -1, 1) * [.011, wide / 2 + .0045]
    P = at + go * box[:, :1] + side * box[:, 1:] + n * (.0062 + .002 * (box[:, :1] / .011) ** 2)
    P = np.concatenate([P, P[:1]])
    from species_clothes import tube
    out = [tube(P, r, k=7, ends=False), tube(at + go * np.linspace(-.011, .013, 6)[:, None] + n * np.array([.0068, .0085, .0088, .0086, .0082, .0070])[:, None], r * .7, k=6)]
    return [turned_out(laid(c, *q, soft=.02), c) for q in out]


def harness(c, legs, J, bones, belt, hide="Hide", iron="Iron", x=.088, wide=.034, cross=.30):
    """Two straps over the shoulders from belt to belt, one across the chest, and a handle between the shoulder blades by which somebody can be pulled out."""
    rays = Rays(c.V, c.F)
    sh = J["upper_arm_L"]
    top, yc = sh[2], float(J["chest"][1])
    parts, metal, fronts = [], [], []
    for sg in (1, -1):
        line = []
        C_ = np.array([sg * x, yc, top - .11])
        for z in np.linspace(belt.z + .012, C_[2], 22):
            line.append(rays.hit(np.array([sg * x * (1 + .12 * (z - belt.z)), -1., z]), np.array([0, 1., 0]), 2))
        for t in np.radians(np.linspace(8, 172, 22)):
            d = np.array([0, -np.cos(t), np.sin(t)])
            line.append(rays.hit(C_ * [.86 + .14 * abs(np.cos(t)), 1, 1] + d * .5, -d, 1))
        for z in np.linspace(C_[2], belt.z + .012, 22):
            line.append(rays.hit(np.array([sg * x * (.72 + .28 * (z - C_[2]) ** 2 * 9), 1., z]), np.array([0, -1., 0]), 2))
        line = np.array([q for q in line if q is not None])
        for _ in range(4):
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        q, G, n, _ = strip(c, line, wide)
        parts.append(q)
        mid = G.mean(1)
        i = int(np.argmin(np.abs(mid[: len(mid) // 2, 2] - (belt.z + .62 * (top - belt.z)))))
        fronts.append((mid, n))
        metal += ring_buckle(c, mid[i], unit(mid[i + 1] - mid[i - 1]), n[i], wide)
        j = int(np.argmin(np.abs(mid[: len(mid) // 2, 2] - (belt.z + .22 * (top - belt.z)))))
        metal += ring_buckle(c, mid[j], unit(mid[j + 1] - mid[j - 1]), n[j], wide)
    z = belt.z + .44 * (top - belt.z)                                      # across the chest
    line = np.array([rays.hit(np.array([a, -1., z]), np.array([0, 1., 0]), 2) for a in np.linspace(-x, x, 24)])
    parts.append(strip(c, line, wide * .8, gap=.0020)[0])
    zb = top - .075                                                        # and the handle at the back
    line = np.array([rays.hit(np.array([a, 1., zb]), np.array([0, -1., 0]), 2) for a in np.linspace(-x * .74, x * .74, 20)])
    u = np.linspace(-1, 1, 20)
    line = line + np.array([0, 1, 0]) * (.030 * np.clip(1 - u ** 4, 0, 1))[:, None]
    from species_clothes import tube
    parts.append(turned_out(laid(c, *tube(line, .0095, tile=.06, k=10), soft=.04), c))
    return {"Harness": [(hide, join(parts)), (iron, join(metal))]}


def hearth_mark(c, legs, J, bones, belt, metal="Brass", size=1.0, x=.60, drop=.100):
    """The open gate with a fire in it, in brass: the mark of the clans."""
    rays = Rays(c.V, c.F)
    o = np.array([x * J["upper_arm_L"][0], -.1, J["upper_arm_L"][2] - drop])
    on = flat_on(rays, o, np.array([.22, -1, .10]), np.array([.022, 0, 0]), np.array([0, 0, .020]), 90)
    w, h, t = .019 * size, .019 * size, .0026 * size
    box = lambda x0, x1, z0, z1: rrect(x1 - x0, z1 - z0, .0009, 4)
    put = lambda x0, x1, z0, z1: [(a + (x0 + x1) / 2, b + (z0 + z1) / 2) for a, b in box(x0, x1, z0, z1)]
    bars = [put(-w, -w + 2 * t, -h, h), put(w - 2 * t, w, -h, h), put(-w + 1.6 * t, w - 1.6 * t, -h, -h + 2 * t), put(-t, t, -h * .30, h * 1.15)]
    return {"Mark": [(metal, join([turned_out(crisp(laid(c, *bevelled(q, .0032, on, .0006), soft=.02)), c) for q in bars]))]}


def leg_rays(legs, J, s, zs, ang, lift, squeeze=1.0):
    """Rings round one leg, standing on the outermost cloth."""
    sg = 1 if s == "L" else -1
    V = legs.V[legs.V[:, 0] * sg > .004]
    K, A = J["shin_" + s], J["foot_" + s]
    G = np.zeros((len(zs), len(ang), 3))
    for i, z in enumerate(zs):
        on = V[np.abs(V[:, 2] - z) < .012]
        m = (on[:, :2].max(0) + on[:, :2].min(0)) / 2
        a, r = np.arctan2(on[:, 0] - m[0], -(on[:, 1] - m[1])), np.linalg.norm(on[:, :2] - m, axis=1)
        far = np.array([r[np.abs((a - q + np.pi) % (2 * np.pi) - np.pi) < .16].max(initial=np.median(r)) for q in ang])
        G[i, :, 0], G[i, :, 1], G[i, :, 2] = m[0] + (far * squeeze + lift) * np.sin(ang), m[1] - (far * squeeze + lift) * np.cos(ang), z
    for _ in range(5):
        G[1:-1] = (G[:-2] + 2 * G[1:-1] + G[2:]) / 4
        G = (np.roll(G, 1, 1) + 2 * G + np.roll(G, -1, 1)) / 4 if np.ptp(ang) > 6 else G
    return G


def knee_guards(c, legs, J, bones, belt, hide="Hide"):
    """Thick leather on both knees, quilted, sewn on."""
    parts = []
    for s in "LR":
        K = J["shin_" + s]
        a, b = np.linspace(-1, 1, 27), np.linspace(-1, 1, 25)
        zs = K[2] + .012 - a * .088
        G = leg_rays(legs, J, s, zs, b * .98, .0016)
        A, B = np.meshgrid(a, b, indexing="ij")
        e = np.maximum(np.abs(A), np.abs(B))                               # round corners: the outer rows are drawn in
        mid = G[:, 12:13]
        G = mid + (G - mid) * (1 - .30 * np.clip(np.abs(A) - .55, 0, 1) ** 2 * 2.4)[..., None]
        N = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)))
        N = N * np.sign((N * (G - G.mean((0, 1)) - [0, .05, 0])).sum(2, keepdims=True).mean())
        puff = .0060 * np.abs(np.cos(A * np.pi * 2)) ** .5 * smooth(1, .72, e)
        G = G + N * puff[..., None]
        parts.append(both_sides(G, *legs.like(G.reshape(-1, 3), soft=.014), .0030, .06, c))
    return {"Guards": [(hide, _out(join(parts), legs))]}


def shin_guards(c, legs, J, bones, belt, hide="Hide", iron="Iron", plate=True):
    """Gaiters of thick leather over shoe and trouser, each closed by three straps, with a plate down the front."""
    parts, metal = [], []
    for s in "LR":
        K, A = J["shin_" + s], J["foot_" + s]
        low = float(max(legs.V[legs.V[:, 0] * (1 if s == "L" else -1) > .004][:, 2].min() - .012, .055))
        high = A[2] + (K[2] - A[2]) * .70
        ang = np.linspace(-np.pi, np.pi, 41)
        zs = np.linspace(high, low, 24)
        G = leg_rays(legs, J, s, zs, ang[:-1], .0045)
        G = np.concatenate([G, G[:, :1]], 1)
        mid = G[:, :-1].mean(1, keepdims=True)
        G = G + (G - mid) * (.05 * smooth(.85, 1, np.linspace(0, 1, 24)) + .025 * smooth(.08, 0, np.linspace(0, 1, 24)))[:, None, None]
        calf = lambda P: _shin(P, bones, s, legs)                          # noqa: B023, E731
        parts.append(both_sides(G, *calf(G.reshape(-1, 3)), .0034, .06, c))
        out = unit((G - mid) * [1, 1, 0])
        for row in (3, 11, 19):
            g = np.stack([G[row] + np.array([0, 0, h]) + out[row] * .0042 for h in (.009, 0, -.009)])
            parts.append(both_sides(g, *calf(g.reshape(-1, 3)), .0026, .06, c))
            k = 20 + (9 if s == "L" else -9)
            metal += [dict(q, **dict(zip(("W", "moves"), calf(q["V"])))) for q in ring_buckle(legs, G[row, k] + out[row, k] * .0030, unit(G[row, k + 1] - G[row, k - 1]), out[row, k], .018)]
        if plate:
            k = slice(14, 27)
            b = np.linspace(-1, 1, 13)
            g = G[1:22, k] + out[1:22, k] * (.0085 + .0060 * (1 - b ** 2))[None, :, None]
            a = np.linspace(-1, 1, 21)[:, None]
            c_ = g[:, 6:7]
            g = c_ + (g - c_) * (1 - .35 * np.clip(np.abs(a) - .7, 0, 1) * 2)[..., None]
            metal.append(crisp(both_sides(g, *calf(g.reshape(-1, 3)), .0032, .25, c)))
    return {"Guards": [(hide, _out(join(parts), legs)), (iron, _out(join(metal), legs))]}


def _shin(P, bones, s, legs):
    """What is strapped to the shin moves with it alone; at the ankle a little with the foot."""
    W = np.zeros((len(P), len(bones)))
    W[:, bones.index("shin_" + s)] = 1
    return W, {n: np.zeros_like(P) for n in legs.names}


def _out(q, legs):
    return q


def belt_gear(c, legs, J, bones, belt, hide="Hide", iron="Iron", hammer="L", pouches=(.95, 2.3), roll=None):
    """What hangs at the belt: a loop for the short hammer and pouches. hammer: the hip it hangs on. pouches: angles round the belt in radians from his left, over the back."""
    hips = np.zeros((1, len(bones)))
    hips[0, bones.index("hips")] = 1
    stays = lambda P: (np.repeat(hips, len(P), 0), {n: np.zeros_like(P) for n in c.names})  # noqa: E731
    parts, metal, rolls = [], [], []

    def frame(g):
        at, n = belt.at(np.array([g]), .012, 0.)[0], np.array([np.cos(g), np.sin(g), 0])
        on, _ = c.surface(at[None], k=14, soft=.02)
        at = at + n * max(0, ((on[0] - at) @ n) + .006)
        return at, n, np.array([-np.sin(g), np.cos(g), 0])

    def box(at, n, side, w, h, d, flap=True):
        m = 32
        a = np.linspace(0, 2 * np.pi, m, endpoint=False)
        cs, sn = np.cos(a), np.sin(a)
        sq = lambda e: np.stack([np.sign(cs) * np.abs(cs) ** e, np.sign(sn) * np.abs(sn) ** e], 1)  # noqa: E731
        rows = []
        for t, k in ((-1, .0), (-1, .55), (-.97, .88), (-.86, 1.0), (-.4, 1.05), (.2, 1.06), (.7, 1.0), (.95, .92), (1, .6), (1, .0)):
            q = sq(.45) * k
            rows.append(at + side * (q[:, :1] * w / 2) + n * (d / 2 + q[:, 1:] * d / 2 * (1 + .12 * (t < .3))) + np.array([0, 0, 1]) * (t * h / 2))
        V = np.array(rows).reshape(-1, 3)
        uv = grid_uv(np.linspace(0, h / .06, len(rows)), np.linspace(0, 2 * (w + d) / .06, m + 1), True)
        parts.append(turned_out(laid(c, V, grid_faces(len(rows), m, True), uv, hung=stays(V)), c))
        if flap:
            b = np.linspace(-1, 1, 15)
            pf = [(.004, h / 2 - .004), (d * .5, h / 2 + .0032), (d * .94, h / 2 + .0016), (d + .0062, h / 2 - .010), (d + .0078, h * .18), (d + .0080, -h * .06)]
            G = np.array([[at + side * (x * w / 2 * (1.06 - .16 * max(0, (i - 3) / 2) ** 2 * abs(x))) + n * o_ + np.array([0, 0, z_ + (.010 * x * x if i == 5 else 0)]) for x in b] for i, (o_, z_) in enumerate(pf)])
            G = np.array([[np.interp(np.linspace(0, 5, 16), np.arange(6), G[:, j, k]) for k in range(3)] for j in range(15)]).transpose(2, 0, 1)
            parts.append(both_sides(G, *stays(G.reshape(-1, 3)), .0026, .06, c))
            from species_clothes import tube
            stud = at + n * (d + .0092) + np.array([0, 0, -h * .005])
            q = tube(stud + n * np.array([-.002, .001, .0028, .0034])[:, None], np.array([.0058, .0060, .0045, .0006]), k=14, ends=False)
            metal.append(dict(turned_out(laid(c, *q), c), **dict(zip(("W", "moves"), stays(q[0])))))

    for g in pouches:
        at, n, side = frame(g)
        box(at + np.array([0, 0, -.022]), n, side, .078, .088, .036)
    if hammer:
        g = .10 if hammer == "L" else np.pi - .10
        at, n, side = frame(g)
        for z0 in (-.030,):                                                # a back of leather and the ring that the handle hangs in
            b = np.linspace(-1, 1, 9)
            G = np.array([[at + side * x * .026 * (1 - .25 * smooth(.7, 1, t)) + n * .003 + np.array([0, 0, .026 - .125 * t]) for x in b] for t in np.linspace(0, 1, 18)])
            parts.append(both_sides(G, *stays(G.reshape(-1, 3)), .0040, .06, c))
            from species_clothes import tube
            a = np.linspace(0, 2 * np.pi, 33)
            q = tube(at + n * .030 + np.array([0, 0, z0]) + side * (np.cos(a) * .0235)[:, None] + n * (np.sin(a) * .0235)[:, None], .0031, k=9, ends=False)
            metal.append(dict(turned_out(laid(c, *q), c), **dict(zip(("W", "moves"), stays(q[0])))))
        c.marks = {**getattr(c, "marks", {}), "Stow_Hip_" + hammer: ("hips", at + n * .030 + np.array([0, 0, -.145]), np.array([0, 0, 1.]), np.array([0, -1., 0]))}
    if roll is not None:                                                   # bandages, rolled
        from species_clothes import tube
        at, n, side = frame(roll)
        for k in (0, 1):
            q = tube(at + n * .030 + np.array([0, 0, -.018 + .045 * k]) + side * np.linspace(-.045, .045, 9)[:, None], np.array([.012, .0225, .0235, .0235, .0235, .0235, .0235, .0225, .012]), tile=.06, k=22, ends=False)
            rolls.append(dict(turned_out(laid(c, *q), c), **dict(zip(("W", "moves"), stays(q[0])))))
    out = [(hide, join(parts)), (iron, join(metal))]
    return {"Gear": out + ([("Linen", join(rolls))] if rolls else [])}


def stow_back(c, legs, J, bones, belt, lean=.55, low=-.16):
    """Where a long weapon hangs on the back: along a slanting line, its head over the left shoulder."""
    rays = Rays(c.V, c.F)
    top = J["upper_arm_L"][2]
    at = rays.hit(np.array([0, 1., top - .10]), np.array([0, -1., 0]), 2)
    up = unit(np.array([math.sin(lean), 0, math.cos(lean)]))
    c.marks = {**getattr(c, "marks", {}), "Stow_Back": ("chest", at + np.array([0, .055, 0]) + up * low, up, np.array([math.cos(lean), 0, -math.sin(lean)]))}
    return {}
