"""Paints what blade.py can't: petals, small flowers seen from above, and sprigs of many leaves. blade.py calls it for the cells of a kind that name one of these in `cells`.

Each gives what blade.blade gives: color, cover, height, roughness, light from around, and its numbers. A petal shows the side that faces the middle of its flower.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

import blade as b
from paint import cells, fbm, mix, perlin, step


def grid():
    w, h = b.W * b.S, b.H * b.S
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return w, h, (x + .5) / w, 1 - (y + .5) / h


def less(z):
    return z.reshape(b.H, b.S, b.W, b.S, *z.shape[2:]).mean((1, 3))


def petal(k, q, seed):
    """One petal, or `strips` narrow ones side by side. old: 0 to 1, from the first day to the last; dead: dry as paper."""
    kk = dict(k, **k["petal"])
    w, h, un, vn = grid()
    m = kk.get("strips", 1)
    which = np.minimum(np.floor(un * m), m - 1)
    u = (un * m - which) * 2 - 1
    u = u / (1 - 2 * b.EDGE * (1 if m == 1 else 2))
    vary = np.random.default_rng(seed).random((3, m)).astype(np.float32)[:, which.astype(int)]
    t = (vn - b.EDGE) / (1 - 2 * b.EDGE) / (1 - .10 * vary[0] * (m > 1))
    U = (un + .37) % 1
    old, dead = q.get("old", 0), bool(q.get("dead"))
    wide = b.outline(kk, t) * (1 + .03 * perlin(vn, (which + .4) / 9 % 1, 7, 9, seed))
    if kk.get("teeth"):                                                # the blunt end of a daisy's petal has two or three small teeth
        t = t + kk["teeth"] * (.5 - .5 * np.cos(u * 3 * np.pi)) * step(.8, 1, t)
        wide = np.where(t > 1, 0, wide)
    e = np.clip(np.abs(u) / np.maximum(wide, 1e-3), 0, 1.2)
    edge = np.minimum((wide - np.abs(u)) * kk["wide"] / 2, (1 - t) * (.5 if kk.get("teeth") else 1))
    n = kk["veins"]
    f = np.sign(u) * e * n * (1 - .25 * t) + .22 * perlin(U, vn, 3, 4, seed + 2)
    line = np.abs(np.sin(np.pi * f))                                   # veins that fan out from the foot
    vein = step(.35, .0, line) * step(1.0, .8, e) * np.clip(.45 + 1.3 * fbm(U, vn, 7, 5, 3, seed + 3), 0, 1)
    big, small = fbm(U, vn, 2, 4, 4, seed + 5), fbm(U, vn, 8, 16, 4, seed + 6)
    silk = fbm(U, vn, 60, 5, 3, seed + 8)                              # cells in long rows: what makes a petal shine like cloth
    mid = np.exp(-(u / .16) ** 2) * step(1.0, .55, t)
    C = np.broadcast_to(np.float32(kk["color"]), (h, w, 3)) * (1 + .16 * big + .10 * small + .12 * silk - .14 * vein + .12 * (vary[1] - .5) * (m > 1))[..., None]
    C = mix(C, kk["edge_color"], kk["edge"] * step(.45, 1.0, e + .25 * silk + .15 * big) * step(.1, .5, t))
    C = mix(C, kk["flame"], kk["flames"] * mid * (1 + .5 * silk))
    C = mix(C, kk["foot"], step(kk["foot_to"], kk["foot_to"] * .35, t + .06 * silk + .03 * e))
    R = kk["rough"] + .05 * silk + .05 * small
    height = kk["relief"] * (.45 * silk - .55 * vein + 1.2 * small - 1.1 * mid * (m == 1))
    if m > 1:                                                          # two shallow furrows along each
        height = height - kk["relief"] * 2.2 * np.exp(-((np.abs(u) - .36) / .10) ** 2)
    if old:                                                            # color drains, veins show, the rim dries
        C = mix(C, np.array(kk["color"]) * .55 + np.array(kk["faded"]) * .6, np.clip(old * (.45 + .6 * big + .35 * (t - .4)), 0, .85))
        C = C * (1 - .38 * old * vein)[..., None]
        dry = step(.055, .0, edge + .035 * small + .02 * big) * old
        C, R = mix(C, kk["dry_color"], .8 * dry), R + .2 * dry
        a, _, g = cells(un, vn, 7, 14, seed + 11)
        C = mix(C, np.array(kk["dry_color"]) * 1.1, .5 * old * step(.3, .15, a + .15 * small) * (g < .12))
        edge = edge - .010 * old * np.clip(small + .2, 0, 1)
    if dead:
        C = np.float32(kk["dry_color"]) * (1 + .5 * big + .3 * silk - .35 * vein)[..., None]
        R, height = R * 0 + .8, height + kk["relief"] * 5 * small
        edge = edge - .016 * np.clip(.2 + small, 0, 1)
    C = C * (1 - .12 * step(.006, 0, edge))[..., None]
    alpha = np.clip(edge / (1.2 / h) + .5, 0, 1)
    alpha[(t < 0) | (t > 1)] = 0
    return less(C), less(alpha), less(height), less(np.clip(R, .2, 1)), less(1 - .35 * step(.25, 0, t)), kk


def lobes(k, x, y, grow):
    """For each place of a flower: how far inside its lobe it is, which lobe lies on top there, and the place along and across that lobe."""
    best = np.full(x.shape, -9., np.float32)
    along, across, shade = np.zeros_like(best), np.zeros_like(best), np.ones_like(best)
    for i in (0, 2, 4, 1, 3):                                          # the last lie on top
        a = np.radians(90 + 72 * i) + k.get("turn", 0)
        s = (k["upper"] if i in (2, 3) else 1.) * grow
        r, c = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        c = c + k.get("skew", 0) * r * r
        half = k["lobe"] * s * np.clip(r / (.62 * s), 0, 1) ** .55 * np.sqrt(np.clip(1 - np.clip((r / s - .62) / .38, 0, 1) ** k["blunt"], 0, 1))
        d = np.minimum(half - np.abs(c), (s - r))
        d = np.where(r < 0, -1, d)
        on = d > 0
        shade = np.where(on, 1, np.where(best > 0, shade * (1 - .35 * np.exp(-np.clip(-d, 0, 1) / .03)), shade))
        new = on | (d > best) & (best <= 0)
        best, along, across = np.where(new, d, best), np.where(new, r / s, along), np.where(new, c / np.maximum(half, .02), across)
    return best, along, across, shade


def corolla(k, q, seed):
    """Two whole flowers from above: below one that has just opened, above it one that fades. dead: both dry."""
    kk = dict(k, **k["flower"])
    w, h, un, vn = grid()
    above = vn > .5
    x, y = (un * 2 - 1) * 1.03, ((vn * 2) % 1 * 2 - 1) * 1.03
    wob = .035 * fbm(un, vn, 4, 8, 3, seed + 1)
    d, r, c, shade = lobes(kk, x + wob, y - wob, .985)
    far = np.hypot(x, y)
    big, small = fbm(un, vn, 3, 6, 4, seed + 5), fbm(un, vn, 12, 24, 4, seed + 6)
    fan = np.abs(np.sin(np.pi * (c * 3.5 * (.6 + .6 * r) + .15 * small)))
    vein, sparkle = step(.3, 0, fan) * step(.25, .5, r), fbm(un, vn, 70, 140, 2, seed + 8)
    C = np.broadcast_to(np.float32(kk["color"]), (h, w, 3)) * (1 + .20 * big + .12 * small + .16 * sparkle - .18 * vein + .45 * (r - .6))[..., None]
    C = mix(C, kk["edge_color"], kk["edge"] * step(.12, .0, d))
    C = mix(C, kk["heart"], step(kk["heart_to"] * 1.15, kk["heart_to"] * .85, far + .05 * small + kk.get("star", 0) * np.abs(c)))
    C = mix(C, np.float32(kk["throat"]), step(.13, .08, far))
    fade = above * 1.
    C = mix(C, np.array(kk["color"]) * .5 + np.array(kk["faded"]) * .5, .8 * fade * np.clip(.5 + big, 0, 1))
    dry = fade * step(.10, .0, d + .10 * small)
    C = mix(C, kk["dry_color"], .8 * dry)
    if q.get("dead"):
        C = np.float32(kk["dry_color"]) * (1 + .5 * big + .3 * small - .3 * vein)[..., None]
        d = d - .05 * np.clip(.3 + small, 0, 1)
    C = C * shade[..., None]
    height = kk["relief"] * (2.0 * np.sqrt(np.clip(1 - c * c, 0, 1)) * step(.15, .5, r) - .6 * vein + 1.2 * small + .1 * sparkle)
    alpha = np.clip(d * w / 2 / 1.2 + .5, 0, 1)
    kk["wide"], kk["size"] = .5, kk["across"] * 2                       # the cell is two flowers high
    return less(C), less(alpha), less(height), less(np.clip(kk["rough"] + .08 * small, .2, 1)), less(.55 + .45 * shade), kk


def sprig(k, q, seed):
    """A shoot with pairs of leaves, all in one picture: the lower layer of a ground cover."""
    c0, a0, h0, r0, o0, _ = b.blade(k, dict(age=.5), seed + 1)
    rng = np.random.default_rng(seed)
    hh, ww = b.H, b.W
    y, x = np.mgrid[0:hh, 0:ww].astype(np.float32)
    X, Y = (x + .5) / hh, 1 - (y + .5) / hh                            # in heights of the cell: .5 wide, 1 high
    C, A, Hh, R, O = np.zeros((hh, ww, 3), np.float32), np.zeros((hh, ww), np.float32), np.zeros((hh, ww), np.float32), np.full((hh, ww), .5, np.float32), np.ones((hh, ww), np.float32)
    stem = np.abs(X - .25 - .012 * np.sin(Y * 9)) < .0055
    on = stem & (Y > .01) & (Y < .88)
    C[on], A[on] = k["stalk_color"], 1
    n = q["pairs"]
    for i in range(n):
        v = .05 + .80 * i / (n - 1)
        for s in (-1, 1):
            L = k["size"] / k["sprig"] * (1 - .45 * (i / (n - 1)) ** 2) * rng.uniform(.85, 1.1)
            a = np.radians(s * (62 - 34 * i / (n - 1)) + 9 * rng.normal())
            px, py = X - .25, Y - v - .01 * rng.normal()
            t, c = (px * np.sin(a) + py * np.cos(a)) / L - .03, (px * np.cos(a) - py * np.sin(a)) / L
            at = [(1 - t) * hh - .5, (c / k["wide"] + .5) * ww - .5]
            inside = (t > 0) & (t < 1) & (np.abs(c / k["wide"]) < .5)
            m = np.where(inside, map_coordinates(a0, at, order=1, mode="constant"), 0)
            under = gaussian_filter(m, 7)
            C, O = C * (1 - .45 * under * (1 - m))[..., None], O * (1 - .4 * under * (1 - m))
            tone = rng.uniform(.80, 1.12) * (1 + .5 * (i == n - 1))
            pick = lambda z: map_coordinates(z, at, order=1, mode="nearest")     # noqa: E731
            C = C * (1 - m[..., None]) + np.dstack([pick(c0[..., j]) for j in range(3)]) * tone * m[..., None]
            Hh, R, O, A = Hh * (1 - m) + (pick(gaussian_filter(h0, 3)) * .6 + .0006 * i) * m, R * (1 - m) + pick(r0) * m, O * (1 - m) + pick(o0) * m, np.maximum(A, m)
    if q.get("dead"):
        C = np.float32(k["dry_color"]) * (C.sum(-1, keepdims=True) / max(1e-6, C[A > .5].sum(-1).mean())).clip(.4, 1.8)
    return C, A, Hh, R, O, dict(k, size=k["sprig"], wide=.5)
