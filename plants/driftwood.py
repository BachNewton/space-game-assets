"""Wood that water has carried: gray, worn round, without bark.  python driftwood.py

Each piece is a few bent rods that grow into each other, hollowed and broken off at their ends. Its surface is found as the place where a distance is zero, so arms and trunk are one skin.
"""
import math
import os

import numpy as np

from mesh import Glb, Wood, norm
from paint import HERE, fbm, mix, normal, perlin, save, srgb, step
import stones

SHEET, WIDE, ACROSS, LONG = 1024, 704, .22, .40                       # pixels of the sheet, how much of its width is grain, and how many meters that shows
# rods: points, then the radius at each. cell: size of the mesh. down: how deep it sits in the soil
PIECES = {
    "driftwood_a": dict(seed=3, cell=.0135, down=.018, rods=[
        (((-.56, .05, .05), (-.33, -.03, .065), (-.05, .01, .075), (.22, .07, .07), (.45, .04, .10), (.60, -.05, .15)), (.046, .060, .066, .055, .040, .026)),
        (((-.10, .01, .08), (-.02, -.08, .17), (.07, -.13, .27), (.10, -.14, .35)), (.050, .034, .024, .017)),
        (((.20, .07, .07), (.27, .18, .085), (.40, .25, .06)), (.040, .024, .015)),
        (((-.38, -.02, .06), (-.44, -.11, .09), (-.47, -.16, .10)), (.042, .026, .020))]),
    "driftwood_b": dict(seed=9, cell=.0075, down=.006, rods=[
        (((-.24, .02, .022), (-.10, -.02, .030), (.06, .0, .038), (.19, .05, .034), (.29, .06, .05)), (.017, .024, .025, .018, .010)),
        (((.02, .0, .035), (.09, -.07, .06), (.18, -.10, .10)), (.020, .012, .007))]),
    "driftwood_c": dict(seed=15, cell=.011, down=.03, rods=[
        (((.0, .0, -.05), (.02, .0, .10), (-.03, .02, .28), (.01, -.02, .46), (.07, -.05, .60)), (.070, .058, .046, .032, .016)),
        (((-.01, .01, .20), (-.10, .05, .33), (-.13, .05, .43)), (.040, .022, .012)),
        (((.0, .0, .02), (.12, -.06, .015), (.21, -.13, -.02)), (.045, .030, .018)),
        (((.0, .0, .02), (-.10, -.08, .015), (-.15, -.17, -.02)), (.042, .027, .016))]),
}


def curve(P, R, n=40):
    """A smooth line through these points, with a radius."""
    P, t = np.array(P), np.arange(len(P))
    from scipy.interpolate import CubicSpline
    at = np.linspace(0, len(P) - 1, n)
    return CubicSpline(t, P)(at), CubicSpline(t, R)(at).clip(min(R) * .8)


def near(X, line):
    """Nearest place on a line: how far along it in meters, how far from it, its radius there, and the angle around it."""
    P, R = line
    A, D = P[:-1], np.diff(P, axis=0)
    L2 = (D ** 2).sum(1)
    far = np.r_[0, np.cumsum(np.sqrt(L2))]
    best, out = np.full(len(X), 9.), np.zeros((len(X), 2))
    raw = np.zeros(len(X))
    for i in range(len(A)):
        t = ((X - A[i]) @ D[i]) / L2[i]
        c = t.clip(0, 1)
        d = np.linalg.norm(X - A[i] - c[:, None] * D[i], axis=1)
        m = d < best
        best[m], out[m, 0], out[m, 1] = d[m], far[i] + c[m] * (far[i + 1] - far[i]), R[i] + c[m] * (R[i + 1] - R[i])
        raw[m] = np.where(t[m] < 0, t[m], np.where(t[m] > 1, t[m] - 1, 0)) * math.sqrt(L2[i]) * ((i == 0) | (i == len(A) - 1))
    k = np.clip(np.searchsorted(far, out[:, 0]) - 1, 0, len(A) - 1)
    T = norm(D)[k]
    a = norm(np.cross(T, (.21, .33, .92)))
    b = np.cross(T, a)
    Y = X - (A[k] + ((out[:, 0] - far[k]) / np.sqrt(L2[k]))[:, None] * D[k])
    return out[:, 0], best, out[:, 1], np.arctan2((Y * b).sum(1), (Y * a).sum(1)), raw, far[-1]


def field(X, lines, seed):
    d = []
    for i, line in enumerate(lines):
        s, r, R, a, raw, L = near(X, line)
        turn = a + s * 2.5
        W = np.stack([np.cos(turn) * 2.1, np.sin(turn) * 2.1, s * 4.5 + 9 * i], -1)
        groove = .16 * stones.noise(W, seed + i) + .09 * stones.noise(W * (2.3, 2.3, 1.3), seed + 20 + i)
        q = r - R * (1 + groove)
        # broken ends: a rough cut across the rod, hollowed by what rotted first
        rough = .30 * stones.noise(np.stack([np.cos(a) * r / R, np.sin(a) * r / R, 0 * a + i], -1) * 2.2 + 5, seed + 40)
        q = np.maximum(q, np.abs(raw) - R * (.25 + rough) + .5 * np.maximum(0, .8 * R - r) * (i == 0) * (R > .024))
        d.append(q)
    out = d[0]
    for i, q in enumerate(d[1:], 1):
        k = .9 * float(lines[i][1][0])
        h = np.clip(.5 + .5 * (out - q) / k, 0, 1)
        out = out * (1 - h) + q * h - k * h * (1 - h)
    return out + .0025 * stones.noise(X * 38, seed + 60)


def skin(f, lo, hi, h):
    """Surface nets: one point in each cell that the surface crosses, a quad over each edge it crosses."""
    n = np.ceil((hi - lo) / h).astype(int) + 1
    G = np.stack(np.meshgrid(*[lo[i] + h * np.arange(n[i]) for i in range(3)], indexing="ij"), -1)
    D = f(G.reshape(-1, 3)).reshape(n)
    S = D < 0
    at, count = np.zeros((*(n - 1), 3)), np.zeros(n - 1)
    lows = [np.s_[:-1], np.s_[1:]]
    for a in range(3):
        b, c = [x for x in range(3) if x != a]
        for p in (0, 1):
            for q in (0, 1):
                s0, s1 = [None] * 3, [None] * 3
                s0[a], s1[a], s0[b], s1[b], s0[c], s1[c] = lows[0], lows[1], lows[p], lows[p], lows[q], lows[q]
                d0, d1 = D[tuple(s0)], D[tuple(s1)]
                x = (d0 < 0) != (d1 < 0)
                t = np.where(x, d0 / np.where(x, d0 - d1, 1), 0)
                e = np.zeros((*x.shape, 3))
                e[..., a], e[..., b], e[..., c] = t, p, q
                at += e * x[..., None]
                count += x
    on = count > 0
    who = np.full(on.shape, -1)
    who[on] = np.arange(on.sum())
    V = lo + h * (np.argwhere(on) + at[on] / count[on][:, None])
    F = []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        x = np.argwhere(np.diff(S.astype(np.int8), axis=a) != 0)
        x = x[(x[:, b] > 0) & (x[:, c] > 0) & (x[:, b] < n[b] - 1) & (x[:, c] < n[c] - 1)]
        eb, ec = np.eye(3, dtype=int)[b], np.eye(3, dtype=int)[c]
        q = np.stack([who[tuple((x - o).T)] for o in (eb + ec, ec, 0 * eb, eb)], 1)
        out = S[tuple(x.T)]
        q[~out] = q[~out][:, ::-1]
        F.append(q)
    return V, np.concatenate(F)


def paint():
    w, h = WIDE, SHEET
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (x + .5) / w, 1 - (y + .5) / h
    big = fbm(u, v, 2, 3, 3, 2100)
    k = u + .030 * fbm(u, v, 2, 3, 3, 2101)                            # the fibers swing round what was a knot
    for cu, cv, r in ((.3, .22, .05), (.72, .63, .07), (.12, .8, .035)):
        dx, dy = (u - cu) * ACROSS / LONG, (v - cv + .5) % 1 - .5
        e = np.exp(-(dx ** 2 + (dy / 2.2) ** 2) / r ** 2)
        k = k + .55 * r * np.sign(dx) * e * np.exp(-np.abs(dx) / r)
    fiber = fbm(k % 1, v, 90, 5, 3, 2110, .7)
    coarse = fbm(k % 1, v, 22, 2, 3, 2111)
    check = np.abs(perlin(k % 1, v, 13, 2, 2112) + .30 * perlin(k % 1, v, 47, 3, 2115) + .25 * coarse)                      # it split as it dried
    split = step(.050, .010, check) * step(.02, .30, fbm(u, v, 5, 4, 2, 2113))
    H = .00060 * coarse + .00042 * fiber - .0019 * split
    C = np.broadcast_to(np.float32((.175, .160, .140)), (h, w, 3)).copy()
    C = C * (1 + .40 * coarse + .50 * fiber + .22 * big)[..., None]
    C = mix(C, (.120, .078, .046), .55 * step(.10, .5, big + .35 * coarse))      # where it was worn last, the wood still shows brown
    C = mix(C, (.045, .036, .028), .85 * split)
    r = np.random.default_rng(6)
    for _ in range(46):                                                # holes of worms, in groups
        cu, cv = (.35 + .16 * r.normal()) % 1, (.55 + .13 * r.normal()) % 1
        d = np.hypot((u - cu) * ACROSS, (v - cv) * LONG) / r.uniform(.0008, .0016)
        m = step(1.15, .75, d)
        C, H = mix(C, (.030, .024, .018), m), H - .0015 * m
    R = np.clip(.84 + .05 * fiber + .08 * split, .5, 1)
    A = [np.zeros((SHEET, SHEET, 3), np.float32) for _ in range(3)]
    shade = np.clip(1 - .75 * split + .12 * coarse, .2, 1)
    for a, b in zip(A, (srgb(C), normal(H, ACROSS / w) * (1, ACROSS / w * h / LONG * 1., 1), np.dstack([shade, R, 0 * R]))):
        a[:, :w] = b
    A[1][:, :w] = norm(A[1][:, :w]) * .5 + .5
    n = SHEET - w                                                      # a broken end: short splinters and the last rings
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (x + .5) / n, (y + .5) / n
    d = np.hypot(u - .47, v - .52)
    ring = np.sin(150 * (d + .03 * fbm(u, v, 4, 4, 3, 2120)))
    ray = np.abs(fbm((np.arctan2(v - .52, u - .47) / 6.2832) % 1, d, 17, 2, 2, 2121))
    rough = fbm(u, v, 24, 24, 3, 2122)
    crack = step(.07, .0, ray) * step(.03, .2, d)
    C = np.float32((.140, .115, .088)) * (1 + .16 * ring + .30 * rough)[..., None]
    C = mix(C, (.040, .032, .025), np.maximum(.8 * crack, .5 * step(.16, .02, d)))
    H = .0006 * rough + .00015 * ring - .0012 * crack
    for a, b in zip(A, (srgb(C), normal(H, .09 / n) * .5 + .5, np.dstack([1 - .6 * crack, .9 + 0 * d, 0 * d]))):
        for j in range(SHEET // n + 1):
            part = a[j * n:(j + 1) * n, w:]
            part[:] = b[:len(part)]
    save(A[0], "driftwood_color.jpg"), save(A[1], "driftwood_normal.jpg"), save(A[2], "driftwood_orm.jpg")


def cut(T, V, N, shade, s, a, raw):
    """Cuts the triangles where the grain is mirrored, so that no fiber has to turn back inside one."""
    k = np.sin(a)
    k[np.abs(k) < .02] = 0
    new, made, out = [], {}, []

    def at(i, j):
        key = (min(i, j), max(i, j))
        if key not in made:
            made[key] = len(V) + len(new)
            f = k[key[0]] / (k[key[0]] - k[key[1]])
            new.append((*key, f))
        return made[key]
    sign = np.sign(k[T])
    both = (sign.min(1) < 0) & (sign.max(1) > 0)
    for t in T[both]:
        g = np.sign(k[t])
        if (g == 0).any():
            z = int(np.argmin(np.abs(g)))
            o, p, q = t[z], t[(z + 1) % 3], t[(z + 2) % 3]
            m = at(p, q)
            out += [(o, p, m), (o, m, q)]
        else:
            z = int(np.argmax(g != np.sign(g.sum())))
            o, p, q = t[z], t[(z + 1) % 3], t[(z + 2) % 3]
            m, n = at(o, p), at(q, o)
            out += [(o, m, n), (m, p, q), (m, q, n)]
    flat = np.where(k == 0, np.where(np.cos(a) > 0, 0, math.pi), np.abs(a))
    if new:
        i, j, f = (np.array(x) for x in zip(*new))
        f = f[:, None]
        V, N = np.r_[V, V[i] * (1 - f) + V[j] * f], np.r_[N, norm(N[i] * (1 - f) + N[j] * f)]
        f = f[:, 0]
        shade, s, raw = (np.r_[x, x[i] * (1 - f) + x[j] * f] for x in (shade, s, raw))
        flat = np.r_[flat, np.where(np.cos(a[i]) + np.cos(a[j]) > 0, 0, math.pi)]
    return np.r_[T[~both], np.array(out, int).reshape(-1, 3)], V, N, shade, s, flat, raw


def part(F, V, N, k):
    """Cuts every triangle along the line where k, a number at each corner, changes its sign."""
    k = np.where(np.abs(k) < 1e-5, 0, k)
    g = np.sign(k[F])
    both = (g.min(1) < 0) & (g.max(1) > 0)
    new, made, out = [], {}, []

    def at(i, j):
        i, j = min(i, j), max(i, j)
        if (i, j) not in made:
            made[i, j] = len(V) + len(new)
            f = k[i] / (k[i] - k[j])
            new.append((V[i] * (1 - f) + V[j] * f, norm(N[i] * (1 - f) + N[j] * f)))
        return made[i, j]
    for t, e in zip(F[both], g[both]):
        z = int(np.argmin(np.abs(e))) if (e == 0).any() else int(np.argmax(e == -np.sign(e.sum())))
        o, p, q = t[z], t[(z + 1) % 3], t[(z + 2) % 3]
        if e[z] == 0:
            m = at(p, q)
            out += [(o, p, m), (o, m, q)]
        else:
            m, n = at(o, p), at(q, o)
            out += [(o, m, n), (m, p, q), (m, q, n)]
    if not new:
        return F, V, N
    return np.r_[F[~both], np.array(out, int)], np.r_[V, [x for x, _ in new]], np.r_[N, [x for _, x in new]]


def build(name):
    q = PIECES[name]
    lines = [curve(*r) for r in q["rods"]]
    f = lambda X: field(X, lines, q["seed"])     # noqa: E731
    P = np.concatenate([p for p, _ in lines])
    V, Q = skin(f, P.min(0) - .10, P.max(0) + .10, q["cell"])
    e = .003
    for _ in range(3):                                                 # onto the surface, and on with a little smoothing
        g = np.stack([f(V + np.eye(3)[i] * e) - f(V - np.eye(3)[i] * e) for i in range(3)], -1) / (2 * e)
        V = V - g * (f(V) / np.maximum((g * g).sum(1), .3)).clip(-.5 * q["cell"], .5 * q["cell"])[:, None]
    F = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    N = norm(g)
    if (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]))
    N = norm(N)
    space = lambda: np.stack([(lambda a: a[1] - a[2])(near(V, l)) for l in lines], 1)     # noqa: E731
    for i in range(len(lines)):                                        # the grain changes at the collar of a branch, along a clean line
        for j in range(i):
            gap = space()
            other = np.delete(gap, (i, j), 1).min(1) if len(lines) > 2 else np.full(len(V), 9.)
            on = (np.minimum(gap[:, i], gap[:, j]) < other + .01)[F].any(1)
            T, V, N = part(F[on], V, N, gap[:, i] - gap[:, j])
            F = np.r_[F[~on], T]
    at = [near(V, l) for l in lines]
    gap = np.stack([a[1] - a[2] for a in at], 1)
    who = gap[F].mean(1).argmin(1)
    w = Wood()
    shade = np.clip(.62 + .38 * step(-.01, .05, V[:, 2] + .02 * N[:, 2]) * (.72 + .28 * (N[:, 2] * .5 + .5)), 0, 1)
    if len(lines) > 1:                                                 # wood folds and splits there, and dirt stays in it
        two = np.sort(gap, 1)
        shade = shade * (1 - .55 * np.exp(-((two[:, 1] - two[:, 0]) / .005) ** 2))
    V0, N0, shade0, hulls = V, N, shade, []
    for i, (s, r, R, a, raw, L) in enumerate(at):
        hulls.append(V0[np.unique(F[who == i])] - (0, 0, q["down"]))
        T, V, N, shade, s, a, raw = cut(F[who == i], V0, N0, shade0, s, a, raw)
        end = np.abs(raw[T]).min(1) > .12 * lines[i][1].min()
        r0 = float(lines[i][1].max())
        wide = min(.97, math.pi * r0 / ACROSS)
        grain = np.stack([(.012 + wide * a / math.pi) * WIDE / SHEET, -(s + .37 * i) / LONG], 1)
        p, d = lines[i][0], lines[i][0][-1] - lines[i][0][-2]
        n0 = 1 - WIDE / SHEET
        ends = []
        for o, d in ((p[0], p[1] - p[0]), (p[-1], p[-1] - p[-2])):
            b = norm(np.cross(d, (.2, .3, .9)))
            c = norm(np.cross(d, b))
            ends.append(np.stack([WIDE / SHEET + n0 * (.5 + ((V - o) @ b / r0 * .36).clip(-.48, .48)), n0 * (.5 + ((V - o) @ c / r0 * .36).clip(-.48, .48))], 1))
        for m, U in ((~end, grain), (end & (s[T].mean(1) < L / 2), ends[0]), (end & (s[T].mean(1) >= L / 2), ends[1])):
            if m.any():
                used, t = np.unique(T[m], return_inverse=True)
                w.add(V[used] - (0, 0, q["down"]), N[used], U[used], np.c_[np.repeat(shade[used, None], 3, 1), np.ones(len(used))], np.zeros((len(used), 4)), t.reshape(-1, 3))
    return w.all(), hulls


def main():
    paint()
    g = Glb()
    tex = lambda part: dict(index=g.image(os.path.join(HERE, "textures", f"driftwood_{part}.jpg")))     # noqa: E731
    o = tex("orm")
    g.j["materials"] = [dict(name="Driftwood", pbrMetallicRoughness=dict(baseColorTexture=tex("color"), metallicRoughnessTexture=o), normalTexture=tex("normal"), occlusionTexture=o)]
    nodes = g.j["nodes"]
    nodes.append(dict(name="Driftwood", children=[]))
    for i, name in enumerate(PIECES):
        a, hulls = build(name)
        nodes[0]["children"].append(len(nodes))
        nodes.append(dict(name=name, translation=[round(i * 1.4, 2), 0, 0], children=[len(nodes) + 1]))
        nodes.append(dict(name=name + "_Wood", mesh=g.mesh(name + "_Wood", *a, 0)))
        for j, P in enumerate(hulls):
            nodes[-2 - j]["children"].append(len(nodes))
            nodes.append(dict(name=f"Collision_{name}_{j + 1:02}", mesh=stones.hull(g, f"Collision_{name}_{j + 1:02}", P)))
        print(f"{name}: {len(a[5])} triangles, size {np.ptp(a[0], 0).round(3)}, z {a[0][:, 2].min():.3f} to {a[0][:, 2].max():.3f}")
    path = os.path.join(HERE, "driftwood", "driftwood.glb")
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
