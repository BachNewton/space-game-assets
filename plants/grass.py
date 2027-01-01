"""Grass: tufts of long blades, and turf for the ground.  python grass.py

Long blades are ribbons of their own. Turf is single blades among cards that show a few blades each; its edge is ragged, so patches join without a line.
"""
import math
import os

import numpy as np

import kinds
from mesh import Glb, Wood, clean, leaf_material, norm
from paint import HERE, fbm, mix, normal, save, srgb, step

K = kinds.KINDS["grass"]
W, H = 256, 512                                                        # one of 4 x 2 cells: above four blades in each of three states and the ears, below turf in three states
TONES = {"fresh": (K["leaf_color"], K["young_color"], K["dry_color"]), "thirsty": (np.array(K["leaf_color"]) * (1.75, 1.15, 1.5), np.array(K["young_color"]) * (1.35, 1.0, 1.2), K["dry_color"]),
         "dead": (K["dry_color"], np.array(K["dry_color"]) * 1.25, np.array(K["dry_color"]) * .6)}


def paint():
    C, A, N, O = np.zeros((2 * H, 4 * W, 3), np.float32), np.ones((2 * H, 4 * W), np.float32), np.zeros((2 * H, 4 * W, 3), np.float32), np.zeros((2 * H, 4 * W, 3), np.float32)
    s = 3
    y, x = np.mgrid[0:H * s, 0:W * s].astype(np.float32)
    u, v = (x + .5) / (W * s), 1 - (y + .5) / (H * s)
    less = lambda z: z.reshape(H, s, W, s, *z.shape[2:]).mean((1, 3))     # noqa: E731

    def put(cell, c, a, h, r, px):
        at = np.s_[cell // 4 * H:(cell // 4 + 1) * H, cell % 4 * W:(cell % 4 + 1) * W]
        C[at], A[at], N[at] = srgb(less(c)), less(a), normal(less(h), px) * .5 + .5
        O[at] = np.dstack([less(.35 + .65 * step(0, .45, v) if cell > 3 else 1 + 0 * v), np.clip(less(r), .2, 1), np.zeros((H, W))])
    for i, (col, new, dry) in enumerate(TONES.values()):
        rng = np.random.default_rng(40 + i)
        q, k = np.floor(u * 4), u * 4 % 1                              # blades: ribs along them, a dry tip
        rib = np.abs(np.sin(k * math.pi * 7 + .6))
        mid = step(.09, .02, np.abs(k - .5))
        f = fbm(u, v, 24, 6, 3, 50 + i)
        end = step(.86, .99, v + .05 * f + .05 * np.sin(q * 5 + i) - .03 + .25 * (i == 1) * (np.sin(q * 9) * .5 + .5))
        c = (np.float32(col) * (1 - v[..., None] * .5) + np.float32(new) * v[..., None] * .5) * (.80 + .28 * rib + .22 * f + .10 * np.sin(q * 3.1))[..., None]
        c = mix(c, np.float32(new) * 1.3, .45 * mid)
        c = mix(c, np.float32(dry), .85 * end)
        c = mix(c, np.float32((.20, .19, .11)), .6 * step(.10, .0, v))
        put(i, c, 1 + 0 * u, .00012 * rib - .0002 * mid, .62 + .1 * f, .0035 / 64)
        c, a, h = np.zeros((*u.shape, 3), np.float32) + np.float32(col) * .4, 0 * u, 0 * u      # a card of turf: blades of all heights, the lower the darker
        for j in rng.permutation(26):
            b, high = rng.uniform(.06, .94), rng.uniform(.38, .97)
            lean, wide, tone = rng.normal(0, .10), rng.uniform(.012, .021), rng.uniform(.72, 1.25)
            g = np.clip(v / high, 0, 1)
            d = np.abs(u - b - lean * g ** 1.8) / (wide * (1 - g ** 2.2) + 1e-6)
            on = (d < 1) & (v < high)
            old = rng.random() < (.14, .35, .6)[i]
            p = (np.float32(col) * (1 - g[..., None] * .6) + np.float32(new) * g[..., None] * .6) * (tone * (1.06 - .22 * step(.35, .0, d)))[..., None]
            p = p if not old else np.float32(dry) * tone * np.ones_like(p)
            c[on], a[on], h[on] = (p * (.40 + .60 * step(0, .55, v))[..., None])[on], 1, (.0006 * (1 - d) + j * .00004)[on]
        a[(u < .012) | (u > .988) | (v > .985)] = 0
        put(4 + i, c, a, h, .66 + 0 * u, .05 / W)
    c, a, h = np.zeros((*u.shape, 3), np.float32) + np.float32((.16, .13, .06)), 0 * u, 0 * u      # ears: left green, right dry
    rng = np.random.default_rng(90)
    for half, col in ((0, (.190, .205, .085)), (1, (.300, .235, .120))):
        for j in range(54):
            t, side = (j + .5) / 54, 1 if j % 2 else -1
            r = .11 * (1 - .72 * t) * rng.uniform(.6, 1.1)
            cx, cy = .25 + .5 * half + .010 * np.sin(t * 7) + side * r * .55, .03 + .88 * t + .03
            an = side * rng.uniform(.25, .6)
            X, Y = (u - cx) * .5, v - cy
            p, q = X * np.cos(an) - Y * np.sin(an), X * np.sin(an) + Y * np.cos(an)
            d = (p / .0095) ** 2 + (q / .032) ** 2
            on = d < 1
            c[on], a[on], h[on] = (np.float32(col) * (rng.uniform(.75, 1.2) * (1.1 - .45 * d))[..., None])[on], 1, (.0005 * (1 - d))[on]
        on = (np.abs(u - .25 - .5 * half - .010 * np.sin(v * 7)) < .010) & (v < .92)
        c[on], a[on] = np.float32(col) * .8, 1
    put(3, c, a, h, .8 + 0 * u, .02 / W)
    from scipy.ndimage import distance_transform_edt
    ins = tuple(distance_transform_edt(A < .9, return_distances=False, return_indices=True))
    save(C[ins], "grass_leaf_color.png", A), save(N, "grass_leaf_normal.jpg"), save(O, "grass_leaf_orm.jpg")


def ribbons(w, rng, at, way, length, wide, droop, steps, i, W0, tone, far, stalk=False):
    """Blades: each leaves the soil at `at` in direction `way` and bends under its own weight."""
    n = len(at)
    P, d = [at], way.copy()
    for j in range(steps):
        d = norm(d - np.array((0, 0, 1)) * (droop * (.45 + 1.1 * j / steps) / steps * (1 + .6 * np.sqrt(np.clip(1 - d[:, 2] ** 2, 0, 1))))[:, None])
        q = P[-1] + d * (length / steps)[:, None]
        q[:, 2] = np.maximum(q[:, 2], .004 + .004 * rng.random(n))
        P.append(q)
    P = np.stack(P, 1)
    T = norm(np.gradient(P, axis=1))
    side = norm(np.cross(way + .2 * rng.normal(size=(n, 3)), (0, 0, 1.)) + .35 * rng.normal(size=(n, 3)))
    S = norm(side[:, None] - T * (T * side[:, None]).sum(-1, keepdims=True))
    N = np.cross(S, T)
    N *= np.sign(N[..., 2:].mean(1, keepdims=True) + 1e-9)
    t = np.linspace(0, 1, steps + 1)
    half = wide[:, None] / 2 * np.interp(t, [0, .25, .7, 1], [.75, 1, .72, .06] if not stalk else [1, 1, 1, .8])
    for S, N in ((S, N), (N, S)) if stalk else ((S, N),):               # a stalk is two ribbons that cross, seen from every side
        strip(w, rng, P, S, N, half, t, n, steps, i, W0, tone)
    return P


def strip(w, rng, P, S, N, half, t, n, steps, i, W0, tone):
    V = np.stack([P - S * half[..., None], P + S * half[..., None]], 2)
    cell = rng.integers(0, 4, n)[:, None]
    lo, hi = (i + (cell + .06) / 4) / 4, (i + (cell + .94) / 4) / 4
    vv = np.broadcast_to((1 - (.01 + .98 * t)) / 2, (n, steps + 1))
    U = np.stack([np.stack([np.broadcast_to(lo, vv.shape), vv], -1), np.stack([np.broadcast_to(hi, vv.shape), vv], -1)], 2)
    M = norm(np.stack([N - .35 * S, N + .35 * S], 2) + (0, 0, .85))
    C = np.ones((n, steps + 1, 2, 4))
    C[..., :3] = np.clip(tone[:, None, None, None] * (.55 + .45 * np.clip(V[..., 2:] / .07, 0, 1)), 0, 1)
    Wd = np.zeros((n, steps + 1, 2, 4))
    Wd[..., 0], Wd[..., 2], Wd[..., 3] = W0 * np.clip(V[..., 2] / .4, 0, 1) ** 1.5, rng.random(n)[:, None, None], (t ** 1.5)[None, :, None]
    k = (np.arange(n)[:, None] * 2 * (steps + 1) + np.arange(steps) * 2).reshape(-1)
    F = np.concatenate([np.stack([k, k + 1, k + 3], 1), np.stack([k, k + 3, k + 2], 1)])
    V, M = V.reshape(-1, 3), M.reshape(-1, 3)
    flip = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * M[F[:, 0]]).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    w.add(V, M, U.reshape(-1, 2), C.reshape(-1, 4), Wd.reshape(-1, 4), F)


def cards(w, rng, at, way, high, wide, uv, tone):
    """Cards that stand on the ground. uv: left, top, right, bottom in the sheet."""
    n = len(at)
    side = norm(np.cross(way, (0, 0, 1.)) + 1e-6)
    N = norm(np.cross(side, way))
    N *= np.sign(N[:, 2:] + 1e-9)
    V = np.stack([at + side * s * wide[:, None] / 2 + way * h * high[:, None] for s, h in ((-1, 0), (1, 0), (1, 1), (-1, 1))], 1)
    U = np.stack([uv[:, [0, 3]], uv[:, [2, 3]], uv[:, [2, 1]], uv[:, [0, 1]]], 1)
    C = np.ones((n, 4, 4))
    C[..., :3] = tone[:, None, None]
    Wd = np.zeros((n, 4, 4))
    Wd[..., 2], Wd[:, 2:, 3] = rng.random(n)[:, None], .8
    f = np.arange(n)[:, None] * 4
    F = np.concatenate([f + (0, 1, 2), f + (0, 2, 3)])
    V, N = V.reshape(-1, 3), np.repeat(norm(N + (0, 0, .5)), 4, 0)
    flip = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F[:, 0]]).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    w.add(V, N, U.reshape(-1, 2), C.reshape(-1, 4), Wd.reshape(-1, 4), F)


def shape(name, state, far):
    q, i, w = kinds.SHAPES[name], kinds.STATES.index(state), Wood()
    rng = np.random.default_rng(q["seed"])
    bent, short = (1, 1.9, 2.6)[i], (1, .96, .84)[i]
    if q.get("turf"):
        a = q["turf"]
        an = np.linspace(0, 2 * math.pi, 73)[:-1]
        from scipy.ndimage import gaussian_filter1d
        z = gaussian_filter1d(rng.normal(size=72), 4, mode="wrap")
        rim = a / 2 * (1.06 / np.maximum(np.abs(np.cos(an)), np.abs(np.sin(an))) ** .55) * (1 + .05 * z / z.std())

        def spread(n, edge):
            t, r = rng.uniform(0, 2 * math.pi, n), np.sqrt(rng.random(n))
            thin = np.where(rng.random(n) < .12, rng.exponential(.05, n), 0)
            R = np.interp(t, np.r_[an, 2 * math.pi], np.r_[rim, rim[0]]) * (r * edge + thin)
            return np.stack([R * np.cos(t), R * np.sin(t), 0 * t], 1), np.clip(r, 0, 1)
        n = q["cards"] // (2 if far else 1)
        at, r = spread(n, 1.)
        t = rng.uniform(0, 2 * math.pi, n)
        way = norm(np.stack([.38 * np.cos(t), .38 * np.sin(t), 0 * t + 1], 1) + (0, 0, 0))
        cell = 4 + i
        uv = np.broadcast_to(np.array([cell % 4 / 4 + .002, .5 + .004, (cell % 4 + 1) / 4 - .002, .999]), (n, 4))
        cards(w, rng, at - (0, 0, .004), way, q["high"] * rng.uniform(.75, 1.15, n) * short * (1.05 - .35 * r ** 4) * (1.15 if far else 1), .052 * rng.uniform(.8, 1.3, n) * (1.6 if far else 1), uv, rng.uniform(.78, 1, n))
        if not far:
            n = q["blades"]
            at, r = spread(n, 1.03)
            t = rng.uniform(0, 2 * math.pi, n)
            ribbons(w, rng, at - (0, 0, .003), norm(np.stack([.42 * np.cos(t), .42 * np.sin(t), 0 * t + 1], 1)), q["high"] * rng.uniform(.7, 1.45, n) * short, rng.uniform(.0022, .0036, n), rng.uniform(.3, 1.1, n) * bent, 2, i, .1, rng.uniform(.8, 1, n), far)
        return clean(*w.all())
    n = q["blades"] // (3 if far else 1)
    t, r = rng.uniform(0, 2 * math.pi, n), np.sqrt(rng.random(n))
    o = np.stack([np.cos(t), np.sin(t), 0 * t], 1)
    at = o * (q["foot"] * r)[:, None] - (0, 0, .004)
    way = norm(np.array((0, 0, 1)) + o * (.10 + .55 * r * rng.uniform(.5, 1.2, n))[:, None] + .10 * rng.normal(size=(n, 3)))
    length = q["high"] * rng.uniform(.50, 1.12, n) * (1.05 - .25 * r)
    ribbons(w, rng, at, way, length, rng.uniform(.0024, .0040, n) * (1.9 if far else 1) * (1, .75, .7)[i], rng.uniform(.6, 1.5, n) * bent * length / .30, 3 if far else 9, i, 1., rng.uniform(.72, 1, n), far)
    n = q.get("ears", 0)
    if n:
        t = rng.uniform(0, 2 * math.pi, n)
        o = np.stack([np.cos(t), np.sin(t), 0 * t], 1)
        P = ribbons(w, rng, o * q["foot"] * .5 - (0, 0, .004), norm(np.array((0, 0, 1)) + .16 * o), q["high"] * rng.uniform(1.25, 1.6, n) * short, np.full(n, .0019), rng.uniform(.10, .30, n) * bent, 3 if far else 5, i, 1., np.ones(n), far, True)
        way, high = norm(P[:, -1] - P[:, -2]), rng.uniform(.055, .085, n)
        for turn in (0, 1) if not far else (0,):
            s = norm(np.cross(way, o if turn else np.cross(o, (0, 0, 1.))))
            V = np.stack([P[:, -1] - way * .004 + s * a * .010 + way * b * high[:, None] for a, b in ((-1, 0), (1, 0), (1, 1), (-1, 1))], 1)
            d = i > 0
            U = np.broadcast_to(np.array([(3 + .5 * d + .004, .498), (3 + .5 * d + .496, .498), (3 + .5 * d + .496, .002), (3 + .5 * d + .004, .002)]) / (4, 1), (n, 4, 2))
            N = norm(np.cross(s, way) + (0, 0, .6))
            f = np.arange(n)[:, None] * 4
            F = np.concatenate([f + (0, 1, 2), f + (0, 2, 3)])
            Wd = np.zeros((n, 4, 4))
            Wd[..., 0], Wd[..., 2], Wd[..., 3] = 1, rng.random(n)[:, None], 1
            V, N = V.reshape(-1, 3), np.repeat(N, 4, 0)
            flip = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F[:, 0]]).sum(1) < 0
            F[flip] = F[flip][:, ::-1]
            w.add(V, N, U.reshape(-1, 2), np.ones((4 * n, 4)), Wd.reshape(-1, 4), F)
    return clean(*w.all())


def write():
    for far in (False, True):
        g = Glb()
        g.j["materials"] = [leaf_material(g, "grass")]
        g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
        nodes = g.j["nodes"]
        nodes.append(dict(name="Grass", children=[]))
        for x, name in enumerate(s for s, q in kinds.SHAPES.items() if q["kind"] == "grass"):
            for y, state in enumerate(kinds.STATES):
                a = shape(name, state, far)
                nodes[0]["children"].append(len(nodes))
                nodes.append(dict(name=f"{name}_{state}", translation=[round(x * 1.0, 2), 0, round(y * 1.0, 2)], children=[len(nodes) + 1], extras=dict(kind="grass", state=state)))
                nodes.append(dict(name=f"{name}_{state}_Leaves", mesh=g.mesh(f"{name}_{state}_Leaves", *a, 0)))
                print(f"{name}_{state}: {len(a[5])} triangles, size {np.ptp(a[0], 0).round(3)}, up to {a[0][:, 2].max():.2f}")
        path = os.path.join(HERE, "grass", "grass_LOD1.glb" if far else "grass.glb")
        g.write(path)
        print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    paint()
    write()
