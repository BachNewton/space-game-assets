"""Moss: cushions and patches for stones, bowls and the ground under trees.  python moss.py

Thousands of small shoots stand side by side. Seen from above each is a star of tiny leaves; from the side, a soft brush. So the surface carries a picture of the stars, and over it stand tufts cut from a second
picture, densest where the cushion curves away, which give it its soft outline. States as of other plants: fresh, thirsty (pale, its leaves folded against the shoots), dead (brown).
"""
import os

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

import kinds
from mesh import Glb, clean, leaf_material, norm
from paint import HERE, fbm, mix, normal, save, srgb, step

K = kinds.KINDS["moss"]


def stars(n, state, seed):
    """A square of moss from above that repeats: color, height, light that reaches it."""
    S = 2
    w = n * S
    y, x = np.mgrid[0:w, 0:w].astype(np.float32)
    u, v = (x + .5) / w, (y + .5) / w
    rng = np.random.default_rng(seed)
    H, tone, who = np.zeros((w, w), np.float32), np.zeros((w, w), np.float32), np.zeros((w, w), np.float32)
    big = fbm(u, v, 3, 3, 3, seed + 1)
    for i in range(4200 if not state else 7000):                                              # one shoot after another, and the higher one is seen
        cx, cy, r, high, turn = rng.random(), rng.random(), rng.uniform(.018, .030) * (.66 if state else 1), rng.uniform(.3, 1), rng.uniform(0, 6.28)
        m = int(r * w) + 2
        ix, iy = int(cx * w), int(cy * w)
        q = np.arange(-m, m + 1) / w / r
        X, Y = np.meshgrid(q, q)
        d, a = np.hypot(X, Y), np.arctan2(Y, X) + turn
        h = np.full_like(d, -1)
        for ring, (k, out) in enumerate(((7, 1.), (6, .68), (5, .40))):   # leaves in three rings, the inner ones higher and shorter
            f = (a + ring * .5 + .15 * np.sin(5 * a + i)) * k / 2 / np.pi
            c = (f - np.round(f)) * 2 * np.pi / k * d                  # across the leaf
            t = d / out
            wide = .17 * out ** .5 * np.clip(1 - t, 0, 1) ** .7
            on = (np.abs(c) < wide) & (t < 1)
            h = np.maximum(h, np.where(on, high + .30 * ring - .55 * t ** 1.6 + .10 * np.exp(-(c / .03) ** 2), -1))
        at = np.ix_(np.arange(iy - m, iy + m + 1) % w, np.arange(ix - m, ix + m + 1) % w)
        on = h > H[at]
        H[at] = np.where(on, h, H[at])
        tone[at] = np.where(on, rng.uniform(.72, 1.25) * (1 + .25 * np.clip(.5 - d, -.5, .5)), tone[at])
        who[at] = np.where(on, np.clip(1 - d * 1.6, 0, 1) * (rng.random() < .55), who[at])
    col = [K["leaf_color"], np.array(K["leaf_color"]) * (1.9, 1.35, 1.7), K["dry_color"]][state]
    new = [K["young_color"], np.array(K["young_color"]) * (1.35, 1.1, 1.3), np.array(K["dry_color"]) * 1.5][state]
    C = mix(np.broadcast_to(np.float32(K["deep_color"]), (w, w, 3)), np.float32(col), step(-.3, .9, H)) * (.5 + .5 * np.maximum(tone, .6) * (.80 + .25 * step(-.3, .4, fbm(u, v, 2, 2, 2, seed + 7))) * (1 + .25 * big))[..., None]
    C = mix(C, np.float32(new) * np.maximum(tone, .5)[..., None], .75 * who)
    less = lambda z: z.reshape(n, S, n, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    return less(C), less(H), less(.40 + .60 * step(-.1, 1.1, H))


def tuft(w, h, seed, state):
    """A tuft of seven or eight shoots from the side: feathery, a little paler at the tips."""
    S = 3
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h * S, 0:w * S].astype(np.float32)
    X, Y = (x + .5) / (w * S), 1 - (y + .5) / (h * S)
    C, A, H = np.broadcast_to(np.float32(K["leaf_color"]), X.shape + (3,)).copy() * .6, np.zeros_like(X), np.zeros_like(X)
    col = np.float32([K["leaf_color"], np.array(K["leaf_color"]) * (1.9, 1.35, 1.7), K["dry_color"]][state])
    new = np.float32([K["young_color"], np.array(K["young_color"]) * (1.35, 1.1, 1.3), np.array(K["dry_color"]) * 1.5][state])

    def stroke(x0, y0, x1, y1, r0, tone, t0, t1):
        lo, hi = (np.clip(int((g(y0, y1) + e) * h * S), 0, h * S) for g, e in ((min, -.03), (max, .03)))
        at = np.s_[h * S - hi:h * S - lo]
        dx, dy = x1 - x0, y1 - y0
        t = np.clip(((X[at] - x0) * dx + (Y[at] - y0) * dy) / (dx * dx + dy * dy), 0, 1)
        d = np.hypot(X[at] - x0 - t * dx, Y[at] - y0 - t * dy)
        r = r0 * (1 - t) ** .6 * np.minimum(1, .5 + 3 * t)
        on = d < r
        C[at][on] = ((col + (new - col) * (t0 + (t1 - t0) * t[on])[:, None]) * tone * (.35 + .65 * step(0, .45, Y[at][on]))[:, None])
        A[at][on] = 1
        H[at][on] = (r - d)[on] + .02 * tone
    for i in rng.permutation(8):
        bx = .12 + .76 * (i + .5) / 8 + .03 * rng.normal()
        high, lean, tone = rng.uniform(.62, .98), .10 * rng.normal(), rng.uniform(.75, 1.2)
        fold = .55 if state else 1
        for t in np.linspace(.04, 1, 15):
            px, py = bx + lean * t * t, high * t * .92
            for s in (-1, 1):
                L = (.155 - .055 * t) * rng.uniform(.8, 1.1)
                a = np.radians((62 - 34 * t) * fold + 7 * rng.normal())
                stroke(px, py, px + s * L * np.sin(a), py + L * np.cos(a) * 1.0, .017, tone * rng.uniform(.8, 1.15), t ** 3 * .6, t ** 2)
    A[(X < .01) | (X > .99) | (Y > .99)] = 0
    less = lambda z: z.reshape(h, S, w, S, *z.shape[2:]).mean((1, 3))     # noqa: E731
    return less(C), less(A), less(H)


def paint():
    """One picture for all states: three squares of stars side by side above, three times two tufts below."""
    n = K["sheet"]
    q = n // 2
    C, A, N, O = np.zeros((n, 3 * q, 3), np.float32), np.ones((n, 3 * q), np.float32), np.zeros((n, 3 * q, 3), np.float32), np.zeros((n, 3 * q, 3), np.float32)
    from scipy.ndimage import distance_transform_edt
    for i in range(3):
        c, h, o = stars(q, i, 1200 + i)
        at = np.s_[:q, i * q:(i + 1) * q]
        C[at], N[at], O[at] = c, normal(h * .0016, K["tile"] / q) * .5 + .5, np.dstack([o, .72 + 0 * h, 0 * h])
        for j in range(2):
            c, a, h = tuft(q // 2, q, 1210 + 2 * i + j, i)
            ins = tuple(distance_transform_edt(a < .9, return_distances=False, return_indices=True))
            at = np.s_[q:, i * q + j * q // 2:i * q + (j + 1) * q // 2]
            C[at], A[at], N[at], O[at] = c[ins], a, normal(gaussian_filter(h[ins], .7) * .010, .010 / q) * .5 + .5, np.dstack([.45 + .55 * np.clip(1.6 * (1 - np.mgrid[0:q, 0:q // 2][0] / q), 0, 1), .72 + 0 * a, 0 * a])
    save(srgb(C), "moss_leaf_color.png", A), save(N, "moss_leaf_normal.jpg"), save(O, "moss_leaf_orm.jpg")


def shape(name, state):
    q = kinds.SHAPES[name]
    i = kinds.STATES.index(state)
    rng = np.random.default_rng(q["seed"])
    a, b = np.array(q["size"]) / 2
    small = 1 - .18 * (i > 0)                                          # dry moss shrinks
    n = q["lumps"]
    if n < 10:                                                         # one cushion: lumps grown together
        P = np.c_[a * .48 * np.sqrt((np.arange(n) + .2) / n) * np.cos(np.arange(n) * 2.4), b * .48 * np.sqrt((np.arange(n) + .2) / n) * np.sin(np.arange(n) * 2.4)]
        R, Z = a * rng.uniform(.50, .62, n), q["high"] * rng.uniform(.80, 1.02, n)
    else:                                                              # a patch: cushions of all sizes side by side, lower at its edge
        t = np.sqrt((np.arange(n) + .5) / n)
        w = 1 + .10 * np.sin(3 * np.arange(n) * 2.4 + q["seed"])
        P = np.c_[a * .80 * t * np.cos(np.arange(n) * 2.4) * w, b * .80 * t * np.sin(np.arange(n) * 2.4) * w] + .012 * rng.normal(size=(n, 2))
        R, Z = np.sqrt(a * b / n) * rng.uniform(1.15, 1.9, n), q["high"] * rng.uniform(.45, 1., n) * (1 - .35 * t ** 2)

    def height(x, y):                                                  # a smooth union of domes, so that creases stay between them
        d = ((x[..., None] - P[:, 0]) ** 2 + (y[..., None] - P[:, 1]) ** 2) / R ** 2
        e = np.exp(14 * (Z * np.sqrt(np.clip(1 - d, 0, 1)) + .004 * np.minimum(0, 1 - d)) / q["high"])
        return np.log(e.mean(-1)) * q["high"] / 14 * small
    A = np.linspace(0, 2 * np.pi, 49 if n < 10 else 145)
    rim = np.array([max(np.max(np.where((det := (P @ (c, s)) ** 2 - ((P ** 2).sum(1) - R ** 2)) > 0, P @ (c, s) + np.sqrt(np.maximum(det, 0)), 0)), .01) for c, s in zip(np.cos(A), np.sin(A))])
    rim = np.r_[gaussian_filter(rim[:-1], 1.0, mode="wrap"), 0]
    rim[-1] = rim[0]
    if n >= 10:                                                        # the edge of a patch is ragged
        for wide, much in ((5, .07), (1.6, .045), (.5, .025)):
            rough = gaussian_filter(rng.normal(size=len(rim) - 1), wide, mode="wrap")
            rim = rim * (1 + much * np.r_[rough, rough[0]] / rough.std())
    t = np.linspace(0, 1, 15 if n < 10 else 13) ** .85
    X, Y = t[:, None] * rim * np.cos(A), t[:, None] * rim * np.sin(A)
    H = height(X, Y)
    if n >= 10:                                                        # and thins out toward it
        H = H * (.12 + .88 * (1 - np.exp(-(1 - t[:, None]) * rim / .022)))
    lo = np.minimum(H[-1], 0)
    H = np.where(t[:, None] > .985, -.006, np.maximum(H, .002 * (1 - t[:, None])))
    V = np.stack([X, Y, H], -1)
    N = -norm(np.cross(np.gradient(V, axis=1), np.gradient(V, axis=0)) + 1e-12)
    N[0], N[-1] = (0, 0, 1), norm(np.stack([np.cos(A), np.sin(A), .2 + 0 * A], -1))
    N = norm(N * np.sign(N[..., 2:] + 1e-9))
    # the picture of the surface: laid out from above and stretched down the sides, always inside its own square
    far = np.r_[np.zeros((1, len(A))), np.cumsum(np.linalg.norm(np.diff(V, axis=0), axis=-1), 0)]
    UV = np.stack([far * np.cos(A), far * np.sin(A)], -1) / K["tile"]
    fold = lambda z: .004 + .992 * np.abs((z / 2 + .25) % 1 * 2 - 1)     # there and back, so that it never leaves its square     # noqa: E731
    F, m = [], len(A)
    # triangles end where the picture turns back: cut the mesh fine enough and give each cell the turn of its middle
    VV, NN, UU, CC = [], [], [], []
    tone = lambda p, z: np.clip(.60 + .40 * z / q["high"] + .0, .45, 1)     # noqa: E731
    for r in range(len(t) - 1):
        for c in range(m - 1):
            id_ = [(r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c)]
            uv = np.array([UV[g] for g in id_])
            base = np.floor(uv.mean(0))
            uv = uv - base
            uv = np.clip(uv, -.0, 1.)
            k = len(VV)
            VV += [V[g] for g in id_]
            NN += [N[g] for g in id_]
            CC += [tone(0, V[g][2]) for g in id_]
            UU += [((i + .003 + .994 * p[0]) / 3, (.003 + .994 * p[1]) / 2) for p in uv]
            F += [(k, k + 2, k + 1), (k, k + 3, k + 2)]
    VV, NN, UU, F = np.array(VV), np.array(NN), np.array(UU), np.array(F)
    up = np.cross(VV[F[:, 1]] - VV[F[:, 0]], VV[F[:, 2]] - VV[F[:, 0]])
    flip = (up * NN[F[:, 0]]).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    col = np.array(CC)[:, None] * np.ones((1, 3))
    # tufts: places over the surface by area, more where it is steep
    area = np.linalg.norm(up, axis=1) * (1 + 2.2 * (1 - NN[F[:, 0], 2]))
    area[VV[F].min(1)[:, 2] < 0] *= .6
    pick = rng.choice(len(F), q["tufts"], p=area / area.sum())
    w = rng.dirichlet((1, 1, 1), len(pick))
    at = np.einsum("nk,nkd->nd", w, VV[F[pick]])
    nn = norm(np.einsum("nk,nkd->nd", w, NN[F[pick]]))
    at = np.maximum(at, (-9, -9, -.001))
    if n >= 10:                                                        # beyond the edge stand single tufts and small groups of them, fewer with every centimeter
        m = q["loose"]
        a_ = rng.uniform(0, 2 * np.pi, m)
        group = rng.uniform(0, 2 * np.pi, m // 14)
        far_ = np.r_[np.abs(rng.normal(0, .010, m // 2)) - .004, rng.exponential(.018, m - m // 2)]
        of = rng.integers(0, len(group), m // 4)
        a_[-len(of):], far_[-len(of):] = group[of] + .022 * rng.normal(size=len(of)), .012 + .035 * (of / len(group)) + .006 * rng.normal(size=len(of))
        r_ = np.interp(a_ % (2 * np.pi), A, rim) + far_ - .004
        at = np.r_[at, np.stack([r_ * np.cos(a_), r_ * np.sin(a_), 0 * a_], 1)]
        nn = np.r_[nn, norm(np.stack([.35 * np.cos(a_), .35 * np.sin(a_), 0 * a_ + 1], 1))]
        pick = np.r_[pick, np.zeros(m, int)]
    L = K["high"] * rng.uniform(.65, 1.15, len(pick)) * small * (.75 if n < 10 else 1)
    if n >= 10:                                                        # low and spread out, so that no side shows the backs of its tufts
        nn = norm(nn * (1, 1, .6) * .35 + (0, 0, 1))
    way = norm(np.cross(nn, rng.normal(size=nn.shape)))                # they lean like grass that was stroked, each its own way, so that a viewer sees their upper side
    if n >= 10:
        L[-m:] *= np.clip(1.05 - 9 * far_, .45, 1)
    lean = rng.uniform(.5, 1.1, len(pick)) if n < 10 else rng.uniform(1.3, 2.4, len(pick))
    if n >= 10:                                                        # alone on the soil they lie flatter
        lean[-m:] = rng.uniform(1.9, 3.4, m)
    d = norm(nn + lean[:, None] * way + .2 * np.array((0, 0, 1)))
    side = norm(np.cross(nn, way))
    j = rng.integers(0, 2, len(pick))
    TV = np.stack([at - d * .0025 * 1. + side * s * L[:, None] * .5 + d * h * L[:, None] for s, h in ((-1, 0), (1, 0), (1, 1), (-1, 1))], 1)
    u0 = (i + j * .5) / 3
    TU = np.stack([np.stack([u0 + (.003 if s < 0 else .497) / 3, np.full(len(pick), .999 if h == 0 else .502)], 1) for s, h in ((-1, 0), (1, 0), (1, 1), (-1, 1))], 1)
    TC = np.clip(.66 + .38 * at[:, 2] / q["high"] * rng.uniform(.8, 1.1, len(pick)), .4, 1)
    if n >= 10:
        TC[-m:] = rng.uniform(.75, 1, m)
    k = np.arange(len(pick))[:, None] * 4 + len(VV)
    f0 = np.concatenate([k + (0, 1, 2), k + (0, 2, 3)])
    X = np.r_[VV, TV.reshape(-1, 3)]
    bad = (np.cross(X[f0[:, 1]] - X[f0[:, 0]], X[f0[:, 2]] - X[f0[:, 0]]) * np.r_[nn, nn]).sum(1) < 0
    f0[bad] = f0[bad][:, ::-1]
    F = np.concatenate([F, f0])
    TW = np.tile((0, 0, 0, 1.), (len(pick), 1)) * .12
    TW = np.stack([TW * 0, TW * 0, TW, TW], 1)
    return clean(np.r_[VV, TV.reshape(-1, 3)], np.r_[NN, np.repeat(norm(nn + .25 * d), 4, 0)], np.r_[UU, TU.reshape(-1, 2)], np.c_[np.r_[col, np.repeat(TC, 4)[:, None] * np.ones((1, 3))], np.ones(len(VV) + 4 * len(pick))],
                 np.r_[np.zeros((len(VV), 4)), TW.reshape(-1, 4)], F)


def write():
    g = Glb()
    g.j["materials"] = [leaf_material(g, "moss")]
    g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
    nodes = g.j["nodes"]
    nodes.append(dict(name="Moss", children=[]))
    for x, name in enumerate(s for s, q in kinds.SHAPES.items() if q["kind"] == "moss"):
        for y, state in enumerate(kinds.STATES):
            a = shape(name, state)
            nodes[0]["children"].append(len(nodes))
            nodes.append(dict(name=f"{name}_{state}", translation=[round(x * .7, 2), 0, round(y * .6, 2)], children=[len(nodes) + 1], extras=dict(kind="moss", state=state)))
            nodes.append(dict(name=f"{name}_{state}_Leaves", mesh=g.mesh(f"{name}_{state}_Leaves", *a, 0)))
            print(f"{name}_{state}: {len(a[5])} triangles, size {(a[0].max(0) - a[0].min(0)).round(3)}")
    path = os.path.join(HERE, "moss", "moss.glb")
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    paint()
    write()
