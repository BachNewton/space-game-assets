"""Longer hair for a person of person.py: thin strips of strands that grow from the scalp, follow the way it is combed and lie on the head.

A person file asks for it with "style": {"kind": "bun" | "swept" | "curls", ...}; without a style, hair is cropped (the layers in person.py).
    length, lift    meters along the head and away from it          cards     how many strips
    wave, turns     how far each strip swings, and how often        part      where the parting is, from -1 (right) to 1 (left)
    back            0 combs forward and down, 1 combs straight back
    knot            for a bun: [back, up, size] in meters from the middle of the head
The strands themselves are painted by skin.py: eight strips side by side, from full to a few loose hairs, with the root at the top.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

STRIPS = 8
FULL, MIDDLE, LOOSE = (0, 1), (2, 3, 4, 5), (6, 7)
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


class Cards:
    def __init__(self):
        self.V, self.N, self.F, self.U, self.root = [], [], [], [], []
        self.n = 0

    def strip(self, path, side, up, width, tex, root, flat=.75):
        """One strip along `path`: its sides bend down a little, and it is lit like the head under it."""
        k = len(path)
        s = np.linspace(0, 1, k)
        w = (width * (1 - .45 * s ** 2) if np.isscalar(width) else width)[:, None] if not np.isscalar(width) else (width * (1 - .45 * s ** 2))[:, None]
        for j, e in enumerate((-1, 0, 1)):
            self.V.append(path + side * w * .5 * e - up * w * (.07 * abs(e)))
            self.N.append(unit(up * flat + unit(up + side * e * .6) * (1 - flat)))
        u0, u1 = (tex + .03) / STRIPS, (tex + .97) / STRIPS
        at = lambda i, j: self.n + j * k + i
        way = np.cross(side, np.gradient(path, axis=0))          # the face looks out like its lighting does, or it turns black
        turned = 1 if (way * up).sum() > 0 else -1
        for i in range(k - 1):
            for j in range(2):
                self.F.append((at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j))[::turned])
                ua, ub = u0 + (u1 - u0) * j / 2, u0 + (u1 - u0) * (j + 1) / 2
                self.U.append(np.array([[ua, 1 - s[i]], [ub, 1 - s[i]], [ub, 1 - s[i + 1]], [ua, 1 - s[i + 1]]])[::turned])
        self.root += [root] * (3 * k)
        self.n += 3 * k

    def done(self):
        return np.concatenate(self.V), np.concatenate(self.N), self.F, self.U, np.array(self.root)


def grow(P, faces, scalp, thick, eyes, style, seed=4):
    """P and faces: the head and neck. scalp: which faces grow hair. thick: how much, for each point. eyes: the point between the eyes."""
    rng = np.random.default_rng(seed)
    kind = style["kind"]
    tris = [(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]
    tree = BVHTree.FromPolygons([tuple(v) for v in P], tris)
    c = np.array([0, eyes[1] + .088, eyes[2] + .045])          # the middle of the skull
    T = np.array([(f[0], f[i], f[i + 1]) for f in scalp for i in range(1, len(f) - 1)])
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    area = np.linalg.norm(np.cross(B - A, C - A), axis=1)

    def ground(p):
        q, n, _, _ = tree.find_nearest(Vector(p))
        q, n = np.array(q), np.array(n)
        return q, (n if n @ (q - c) > 0 or q[2] < c[2] - .10 else -n)

    def roots(n, lo=.45, hi=2):
        """Points spread evenly over the scalp, where the hair is this thick."""
        i = rng.choice(len(T), n * 6, p=area / area.sum())
        a, b = rng.random((2, n * 6))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        pts = A[i] + (B[i] - A[i]) * a[:, None] + (C[i] - A[i]) * b[:, None]
        t = thick[T[i]].mean(1)
        keep, cell = [], math.sqrt(area.sum() / 2 / n) * .72
        got = {}
        for k in np.argsort(-t + rng.random(len(t)) * 2):
            if not lo <= t[k] < hi:
                continue
            g = tuple((pts[k] / cell).astype(int))
            if any(np.linalg.norm(pts[k] - pts[m]) < cell for d in np.ndindex(3, 3, 3) for m in got.get((g[0] + d[0] - 1, g[1] + d[1] - 1, g[2] + d[2] - 1), ())):
                continue
            got.setdefault(g, []).append(k)
            keep.append(k)
            if len(keep) == n:
                break
        return [(pts[k], int(T[i[k]][0]), t[k]) for k in keep]

    knot = style.get("knot", [.118, .035, .036])
    K = c + np.array([0, knot[0], knot[1]])
    part = style.get("part", .35) * .055
    back = style.get("back", 0)

    def comb(p):
        """Which way hair lies here."""
        r = unit(p - c)
        if kind == "bun":
            return unit(K - p)
        top, front = smooth(.45, .85, r[2]), smooth(.1, -.7, r[1])
        away = np.tanh((p[0] - part) / .012)
        d = np.array([away * .9, -.55 * front + .5 * (1 - front), 0]) * top + np.array([r[0] * .25, .15 + .55 * smooth(-.6, .5, r[1]), -1.0]) * (1 - top)
        return unit(d * (1 - back) + np.array([r[0] * .25, 1.0, .25 * top - .75 * (1 - top)]) * back)

    out, wide = Cards(), np.abs(P[np.unique(T)][:, 0]).max() + .006
    length, lift, wave, turns = style.get("length", .06), style.get("lift", .010), style.get("wave", 0), style.get("turns", 2)
    everyone = roots(style.get("cards", 700))
    fringe = roots(style.get("fine", 1700), .22, .75)    # fine hairs that soften the hairline
    for number, (p, near, t) in enumerate(everyone + fringe):
        edge = number >= len(everyone)
        level = 0 if edge else rng.random()      # some strips lie deep, some on top
        L = np.linalg.norm(K - p) * 1.12 if kind == "bun" else length * rng.uniform(.72, 1.1) * (.55 + .45 * t)
        if edge:
            L = min(L, .075)
        k = (7 if edge else 13) if kind == "bun" else 8 if not wave else 7 + int(6 * turns)
        step, phase = L / (k - 1), rng.random() * 6.28
        q, n = ground(p)
        path, ups, sides, along = [], [], [], []
        d = comb(q)
        for i in range(k):
            s = i / (k - 1)
            want = comb(q)
            d = unit(d * .45 + want * .55)
            d = unit(d - n * (d @ n))
            side = unit(np.cross(n, d))
            if kind == "bun":
                h = .0012 + .0012 * smooth(0, .1, s) + (.0008 if edge else lift * (.35 + .65 * level) * smooth(0, .25, s))
            else:
                h = .0008 + .0014 * smooth(0, .1, s) + lift * (.30 + .70 * level) * smooth(0, .55, s) * (1 - .35 * smooth(.6, 1, s))
            swing = wave * smooth(0, .35, s)
            a = phase + s * turns * 6.283
            path.append(q + n * (h + swing * (1 + math.cos(a)) * .5) + side * swing * math.sin(a))
            ups.append(n)
            sides.append(side)
            along.append(q[1])
            if kind == "bun" and np.linalg.norm(q - K) < knot[2] * 1.1:
                d = unit(K - q)
            q, n = ground(q + d * step)
        path, ups, sides = np.array(path), np.array(ups), np.array(sides)
        if kind == "bun" and np.abs(path[:, 0]).max() > wide:      # it would climb over the ear
            continue
        if back > .9 and min(along) < along[0] - .010:     # combed back, nothing falls over the forehead
            continue
        for a in (path, ups, sides):
            for _ in range(2):
                a[1:-1] = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4
        ups, sides = unit(ups), unit(sides)
        if wave:                                 # a curl turns its face as it winds
            go = unit(np.gradient(path, axis=0))
            sides = unit(sides - go * (sides * go).sum(1, keepdims=True))
            ups = unit(ups * .6 + unit(np.cross(go, sides)) * np.sign((np.cross(go, sides) * ups).sum(1, keepdims=True)) * .4)
        tex = rng.choice(LOOSE if number % 3 == 0 else MIDDLE) if edge else rng.choice(FULL) if level < .45 else rng.choice(MIDDLE)
        out.strip(path, sides, ups, style.get("width", .013) * rng.uniform(.8, 1.25) * (.8 if edge else 1), int(tex), near)
    if kind == "bun":
        q, n = ground(K)
        m = q + n * knot[2] * .62
        near = everyone[int(np.argmin([np.linalg.norm(p - q) for p, _, _ in everyone]))][1]
        e1 = unit(np.cross(n, [0, 0, 1.0]))
        e2 = np.cross(n, e1)
        for i in range(style.get("wraps", 150)):  # the knot: strands wound round and round, tucked in at the middle
            deep = i < 50
            a0, span = rng.random() * 6.283, rng.uniform(2.2, 3.6)
            lat0 = rng.uniform(-1.15, 1.25)
            lat1 = np.clip(lat0 + rng.normal(0, .55), -1.2, 1.45)
            a = a0 + np.linspace(0, span, 12)
            lat = lat0 + (lat1 - lat0) * np.linspace(0, 1, 12)
            R = knot[2] * (.90 if deep else rng.uniform(.95, 1.05)) * (1 + .05 * np.sin(a * 2 + lat * 3))
            radial = np.cos(lat)[:, None] * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2) + np.sin(lat)[:, None] * n
            path = m + radial * R[:, None] * (1 - np.abs(radial @ n) * .26)[:, None]
            go = unit(np.gradient(path, axis=0))
            out.strip(path, unit(np.cross(radial, go)), radial, .020 if deep else .012 * rng.uniform(.8, 1.3), int(rng.choice(FULL if deep or i % 3 else MIDDLE)), near, flat=.5)
    return out.done()
