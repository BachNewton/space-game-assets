"""Stones for gardens, bowls and hearths.  python stones.py

Each is a block whose corners water has worn round, painted on its own surface: the picture of a stone is a square folded round it like paper round a ball, so nothing repeats and no seam shows.
Origins are at the height of the soil; a part of each stone is below it.
"""
import os

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import ConvexHull

from mesh import Glb, Wood, norm
from paint import HERE, save, srgb, step

SHEET, RIM = 2048, 5
# Where each picture lies (left, top, size), how large the stone is (x, y, z), how deep it sits, what it is made of, rows of its mesh, and how sharp its edges still are
STONES = {
    "stone_a": dict(at=(0, 0, 1024), size=(.47, .36, .29), deep=.10, of="granite", rows=32, worn=11, seed=4),
    "stone_b": dict(at=(1024, 0, 1024), size=(.26, .22, .38), deep=.06, of="banded", rows=32, worn=13, seed=8),
    "stone_lichen": dict(at=(0, 1024, 1024), size=(.33, .25, .21), deep=.065, of="granite", rows=32, worn=12, seed=13, lichen=34),
    "stone_c": dict(at=(1024, 1024, 512), size=(.24, .17, .085), deep=.015, of="banded", rows=22, worn=7, seed=21),
    "stone_d": dict(at=(1536, 1024, 512), size=(.15, .12, .085), deep=.015, of="granite", rows=20, worn=6, seed=27),
    "stone_e": dict(at=(1024, 1536, 512), size=(.18, .14, .11), deep=.035, of="dark", rows=20, worn=9, seed=33),
}
PEBBLES = dict(at=(1536, 1536, 512), count=16, across=.20)


def noise(P, seed):
    """Gradient noise in space, about -1 to 1, one feature to a unit."""
    r = np.random.default_rng(seed)
    G, H = norm(r.normal(size=(256, 3))).astype(np.float32), r.permutation(256)
    i = np.floor(P).astype(np.int32)
    f = (P - i).astype(np.float32)
    w = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0
    for a in range(8):
        c = np.array((a & 1, a >> 1 & 1, a >> 2 & 1))
        j = i + c
        g = G[H[(H[(H[j[..., 0] & 255] + j[..., 1]) & 255] + j[..., 2]) & 255]]
        out = out + np.prod(np.where(c, w, 1 - w), -1) * (g * (f - c)).sum(-1)
    return out * 1.6


def fbm(P, octaves, seed, gain=.5):
    out, a, full = 0, 1., 0
    for o in range(octaves):
        out, full, a = out + a * noise(P * 2 ** o, seed + o), full + a, a * gain
    return out / full


def cells(P, seed):
    """Distance to the nearest and second nearest of points scattered in space, and a number of the nearest."""
    r = np.random.default_rng(seed)
    J, H = r.random((256, 4)).astype(np.float32), r.permutation(256)
    i = np.floor(P).astype(np.int32)
    d1, d2, who = np.full(P.shape[:-1], 9., np.float32), np.full(P.shape[:-1], 9., np.float32), np.zeros(P.shape[:-1], np.float32)
    for c in np.ndindex(3, 3, 3):
        j = i + np.array(c) - 1
        q = J[H[(H[(H[j[..., 0] & 255] + j[..., 1]) & 255] + j[..., 2]) & 255]]
        d = ((j + q[..., :3] - P) ** 2).sum(-1).astype(np.float32)
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        who, d1 = np.where(near, q[..., 3], who), np.where(near, d, d1)
    return np.sqrt(d1), np.sqrt(d2), who


def fold(u, v):
    """From a place in the square, -1 to 1, to a direction; a little beyond its rim lies what is on the other side of the fold."""
    for a, b in ((0, 1), (1, 0)):
        q = [u, v]
        over = np.abs(q[a]) > 1
        q[a], q[b] = np.where(over, np.sign(q[a]) * 2 - q[a], q[a]), np.where(over, -q[b], q[b])
        u, v = q
    z = 1 - np.abs(u) - np.abs(v)
    t = np.maximum(-z, 0)
    return norm(np.stack([u - np.where(u >= 0, t, -t), v - np.where(v >= 0, t, -t), z], -1))


def normals(put, D, e):
    """Of the surface in the directions D, from points e to each side of them."""
    a = norm(np.cross(D, np.where(np.abs(D[..., 2:]) < .8, (0, 0, 1.), (1., 0, 0))))
    b = np.cross(D, a)
    return norm(np.cross(put(norm(D + e * a)) - put(norm(D - e * a)), put(norm(D + e * b)) - put(norm(D - e * b))))


def along(V, N, U, F):
    """Tangents for a folded square. Where its rim is folded onto itself one of the two directions cancels out, so both are used."""
    d1, d2 = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    a, b = U[F[:, 1]] - U[F[:, 0]], U[F[:, 2]] - U[F[:, 0]]
    s = np.sign(a[:, :1] * b[:, 1:] - b[:, :1] * a[:, 1:])
    T, B = np.zeros_like(V), np.zeros_like(V)
    for i in range(3):
        np.add.at(T, F[:, i], (d1 * b[:, 1:] - d2 * a[:, 1:]) * s)
        np.add.at(B, F[:, i], -(d2 * a[:, :1] - d1 * b[:, :1]) * s)
    way = 1. if (np.cross(N, T) * B).sum() > 0 else -1.
    T = T + np.cross(B, N) * way
    return np.c_[norm(T - N * (T * N).sum(1, keepdims=True) + 1e-20), np.full(len(V), way)]


def block(D, q):
    """A block with flat sides whose edges water has worn, and what is a little uneven on it."""
    r = np.random.default_rng(q["seed"])
    n = np.r_[norm(r.normal(size=(15, 3))), [(0, 0, 1), (0, 0, -1)]]
    far = np.r_[r.uniform(.78, 1.05, 15), .92, .85]
    P = D * ((np.maximum(0, D @ n.T / far) ** q["worn"]).sum(-1) ** (-1 / q["worn"]))[..., None]
    return P * (1 + .10 * noise(P * 1.3 + 7, q["seed"] + 50) + .035 * noise(P * 3.1, q["seed"] + 51))[..., None]


def fit(q):
    """Scale and shift, so that the stone has the size it should have and its origin is where it leaves the soil."""
    m = np.linspace(-1, 1, 65)
    P = block(fold(*np.meshgrid(m, m)), q).reshape(-1, 3)
    lo, hi = P.min(0), P.max(0)
    s = np.array(q["size"]) / (hi - lo)
    return s, np.array((0, 0, -q["deep"])) - np.array(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])) * s


def paint(P, q):
    """Height over the worn surface in meters, color and roughness, at points of the stone."""
    s, small = q["seed"], min(1, q["size"][0] / .2)
    big, mid, fine = fbm(P * 9 + 3, 3, s + 100), fbm(P * 38, 3, s + 110), fbm(P * 260, 2, s + 120)
    if q["of"] == "granite":                                           # pale feldspar, gray quartz, black mica
        W = P + .0011 * np.stack([noise(P * 420, s + 130 + i) for i in range(3)], -1)
        d1, d2, who = cells(W * 230, s + 1)
        _, _, flake = cells(W * 480, s + 2)
        C = np.where((who < .55)[..., None], np.float32((.255, .232, .205)), np.float32((.160, .158, .153)))
        C = np.where((who < .14)[..., None], np.float32((.310, .248, .205)), C) * (1 + .22 * (who * 7 % 1 - .5))[..., None]
        C = np.where((flake > .90)[..., None], np.float32((.050, .048, .046)), C)
        h = .00022 * step(0, .35, d2 - d1) - .00030 * (flake > .90) + .0006 * mid + .00018 * fine
        rough = .78 - .16 * ((who > .55) & (flake < .90)) + .06 * fine
    elif q["of"] == "banded":                                          # pressed in layers: light and dark bands that bend
        t = P @ norm(np.array((.35, .25, 1.0))) + .016 * fbm(P * 7, 2, s + 140) + .0022 * mid
        line = lambda k, a, i: noise(np.stack([t * k + a, 0 * t + .37, 0 * t + .61], -1), s + i)     # noqa: E731
        light = step(-.18, .22, .5 * line(75, 0, 3) + .5 * line(210, .3, 4))
        _, _, who = cells(P * 480, s + 5)
        C = (np.float32((.066, .068, .068)) * (1 - light[..., None]) + np.float32((.215, .205, .188)) * light[..., None]) * (1 + .45 * (who - .5))[..., None]
        h = .0011 * light + .0006 * mid + .00022 * fine
        rough = .74 + .08 * (1 - light) + .05 * fine
    else:                                                              # a lava, even and dark, with small holes
        d1, _, who = cells(P * 110, s + 1)
        hole = step(.34, .20, d1) * (who > .62) * step(-.25, .2, big + .3 * mid)
        C = np.float32((.066, .066, .068)) * (1 + .25 * mid + .25 * fine + .2 * big)[..., None] * (1 - .5 * hole)[..., None]
        h = .0007 * mid + .00022 * fine - .0016 * hole
        rough = .80 + .06 * fine
    crack = np.abs(fbm(P * 11 + 5, 4, s + 150))                        # old cracks, worn open
    line = step(.022, .0, crack) * step(.10, .30, fbm(P * 5, 2, s + 160))
    h = h - .0016 * line * small
    C = C * (1 + .16 * big + .10 * mid)[..., None] * (1 - .55 * line)[..., None]
    wet = .55 * step(.035, -.005, P[..., 2] + .018 * mid + .012 * big)     # soil that splashed up, and green where it stays damp
    C = C * (1 - wet)[..., None] + np.float32((.045, .034, .022)) * wet[..., None]
    damp = step(.05, .45, big * .6 + mid * .7) * step(.16, .02, P[..., 2]) * .5
    C = C * (1 - damp)[..., None] + np.float32((.075, .090, .040)) * damp[..., None]
    if q.get("lichen"):                                                # crusts that grow outward a millimeter a year, each in its own color
        r = np.random.default_rng(s + 7)
        up = P[P[..., 2] > .01]
        w = np.clip(up[:, 2], .01, .2).astype(float)
        at = up[r.choice(len(up), q["lichen"], p=w / w.sum())]
        edge = .007 * fbm(P * 170, 3, s + 170, .7) + .007 * mid
        wide = np.sort(r.lognormal(np.log(.017), .55, len(at)))[::-1].clip(.004, .055)
        kind = np.where((r.random(len(at)) < .35) & (wide < .017), 2, np.where(r.random(len(at)) < .35, 1, 0))
        d = np.stack([np.linalg.norm(P - a, axis=-1) - R for a, R in zip(at, wide)]) + edge
        m, near = d.argmin(0), d.min(0)
        on = step(.0008, -.0008, near)
        e1, e2, who = cells(P * 420, s + 6)                            # cracked into islands toward the middle, smooth and lobed at the rim
        cut, rim = step(.16, .04, e2 - e1) * step(.0, -.008, near), step(-.005, -.0015, near)
        fruit = step(.30, .22, cells(P * 260, s + 9)[0]) * (kind[m] == 0) * step(-.004, -.010, near)
        L = np.float32([(.300, .335, .255), (.120, .130, .105), (.360, .200, .040)])[kind[m]]
        L = L * ((1 + .30 * rim + .30 * (who - .5) + .25 * fine) * (1 - .55 * cut) * (1 - .75 * fruit))[..., None]
        C, rough = C * (1 - on)[..., None] + L * on[..., None], rough * (1 - on) + .93 * on
        h = h * (1 - .5 * on) + on * (.0007 + .0003 * (1 - cut) + .0005 * fruit - .0003 * cut)
    return h, C, np.clip(rough, .3, 1)


def stone(q, n, rows):
    """Pictures of n x n pixels, and the mesh with its places in them, 0 to 1."""
    s, shift = fit(q)
    put = lambda D: block(D, q) * s + shift     # noqa: E731
    rim = RIM if n > 200 else 3
    half = n / (n - 2 * rim)
    px = ((np.arange(n) + .5) / n * 2 - 1) * half
    P = put(fold(*np.meshgrid(px, px)))

    def over(Q, like):
        N = np.cross(np.gradient(Q, axis=1), np.gradient(Q, axis=0))
        return norm(N * np.sign((N * like).sum(-1, keepdims=True) + 1e-30) + 1e-30)
    N0 = over(P, P - shift)
    h, C, rough = paint(P, q)
    fine = over(P + N0 * h[..., None], N0)
    g = np.linspace(-1, 1, rows + 1)
    D = fold(*np.meshgrid(g, g))
    V, N = put(D), normals(put, D, 1 / rows).reshape(-1, 3)
    U = ((np.stack(np.meshgrid(g, g), -1) / half + 1) / 2).reshape(-1, 2)
    V = V.reshape(-1, 3)
    j, i = np.mgrid[0:rows, 0:rows].reshape(2, -1)
    w = rows + 1
    k = j * w + i
    same = ((i < rows // 2) == (j < rows // 2))[:, None, None]         # cut along the folds
    tri = lambda *a: np.stack([np.stack(t, 1) for t in a], 1)     # noqa: E731
    F = np.where(same, tri((k, k + 1, k + w), (k + 1, k + w + 1, k + w)), tri((k, k + 1, k + w + 1), (k, k + w + 1, k + w))).reshape(-1, 3)
    if (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    T = along(V, N, U, F)                                           # the relief, against the normals that the mesh itself has there
    x = np.clip((px + 1) / 2 * rows, 0, rows)
    at = np.meshgrid(x, x, indexing="ij")
    grid = lambda A: np.dstack([map_coordinates(A[:, c].reshape(w, w), at, order=1) for c in range(A.shape[1])])     # noqa: E731
    n_, t_ = norm(grid(N)), grid(T[:, :3])
    t_ = norm(t_ - n_ * (t_ * n_).sum(-1, keepdims=True) + 1e-20)
    b_ = np.cross(n_, t_) * T[0, 3]
    nm = np.dstack([(fine * a).sum(-1) for a in (t_, b_, n_)])
    nm[..., 2] = np.maximum(nm[..., 2], .2)
    shade = np.clip(1 - np.maximum(0, gaussian_filter(h, 3) - h) / .0012, .35, 1) * (.55 + .45 * step(-.02, .05, P[..., 2]))
    return (srgb(C), norm(nm) * .5 + .5, np.dstack([shade, rough, 0 * rough])), (V, N, U, F, T)


def hull(g, name, V):
    """A plain convex shape round the points V, as a mesh without a material. Returns its number."""
    V = V[np.unique((V @ norm(np.random.default_rng(1).normal(size=(40, 3))).T).argmax(0))]
    h = ConvexHull(V)
    F = h.simplices.copy()
    inside = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * h.equations[:, :3]).sum(1) < 0
    F[inside] = F[inside][:, ::-1]
    at = dict(POSITION=g.array(np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1).astype(np.float32), "VEC3", box=True))
    g.j["meshes"].append(dict(name=name, primitives=[dict(attributes=at, indices=g.array(F.astype(np.uint32).reshape(-1), "SCALAR", 34963))]))
    return len(g.j["meshes"]) - 1


def main():
    pics = [np.zeros((SHEET, SHEET, 3), np.float32) for _ in range(3)]
    shapes = {}

    def lay(w, q, x, y, n, rows, turn=np.eye(3), to=(0, 0, 0)):
        made, (V, N, U, F, T) = stone(q, n, rows)
        for a, b in zip(pics, made):
            a[y:y + n, x:x + n] = b
        w.add(V @ turn.T + to, N @ turn.T, (U * n + (x, y)) / SHEET, np.ones((len(V), 4)), np.zeros((len(V), 4)), F)
        w.T = getattr(w, "T", []) + [np.c_[T[:, :3] @ turn.T, T[:, 3]]]
    for name, q in STONES.items():
        shapes[name] = Wood()
        lay(shapes[name], q, *q["at"], q["rows"])
    r, w = np.random.default_rng(5), Wood()
    x, y, n = PEBBLES["at"]
    put, n = [], n // 4
    for i in range(PEBBLES["count"]):                                  # side by side, without touching
        a = r.uniform(.014, .026) * (1 if i else 1.4)
        size = np.array((a * 2, a * 2 * r.uniform(.65, .95), a * 2 * r.uniform(.45, .7)))
        q = dict(size=size, deep=size[2] * .12, of=("granite", "banded", "dark")[r.choice(3, p=(.45, .35, .2))], worn=4.5, seed=300 + 20 * i)
        free = [p for p in r.normal(size=(500, 2)) * PEBBLES["across"] * .24 if np.hypot(*p) < PEBBLES["across"] / 2 and all(np.hypot(*(p - o)) > a + b + .001 for o, b in put)]
        if not free:
            continue
        put.append((free[0], a))
        t = r.uniform(0, 6.28)
        lay(w, q, x + i % 4 * n, y + i // 4 * n, n, 8, np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]]), (*free[0], 0))
    shapes["pebbles"] = w
    for a, part in zip(pics, ("color", "normal", "orm")):
        save(a, f"stones_{part}.jpg")
    g = Glb()
    tex = lambda part: dict(index=g.image(os.path.join(HERE, "textures", f"stones_{part}.jpg")))     # noqa: E731
    o = tex("orm")
    g.j["materials"] = [dict(name="Stones", pbrMetallicRoughness=dict(baseColorTexture=tex("color"), metallicRoughnessTexture=o), normalTexture=tex("normal"), occlusionTexture=o)]
    nodes = g.j["nodes"]
    nodes.append(dict(name="Stones", children=[]))
    for i, (name, w) in enumerate(shapes.items()):
        a = w.all()
        nodes[0]["children"].append(len(nodes))
        nodes.append(dict(name=name, translation=[round(i * .6, 2), 0, 0], children=[]))
        kids = nodes[-1]["children"]
        kids.append(len(nodes)), nodes.append(dict(name=name + "_Stone", mesh=g.mesh(name + "_Stone", *a, 0, np.concatenate(w.T))))
        if STONES.get(name, {}).get("size", (0,))[0] > .2:             # low enough to step over are the others
            m = hull(g, f"Collision_{name}_01", a[0])
            kids.append(len(nodes)), nodes.append(dict(name=f"Collision_{name}_01", mesh=m))
        print(f"{name}: {len(a[5])} triangles, size {np.ptp(a[0], 0).round(3)}, {a[0][:, 2].max():.3f} above the soil")
    path = os.path.join(HERE, "stones", "stones.glb")
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
