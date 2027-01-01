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


def ray(k, t, u=None):
    """Half the width of a daisy's petal, 0 to 1, at t along it: nearly straight sides and a round end. With u, the end has two small, soft notches."""
    if u is not None:
        t = t + k["notches"] * sum(np.exp(-((u - c) / .15) ** 2) for c in (-.32, .32)) * step(.7, .95, t)
    w = .40 + .60 * step(-.10, .58, t) - .05 * step(.6, .9, t)
    return w * np.clip(1 - np.clip((t - .84) / .16, 0, 1) ** 2.3, 0, 1) ** .5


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
    wide = b.outline(kk, t) if m == 1 else ray(kk, t, u)
    wide = wide * (1 + (.03 if m == 1 else .012) * perlin(vn, (which + .4) / 9 % 1, 7 if m == 1 else 3, 9, seed))
    e = np.clip(np.abs(u) / np.maximum(wide, 1e-3), 0, 1.2)
    edge = np.minimum((wide - np.abs(u)) * kk["wide"] / 2, (1 - t) * (.5 if m > 1 else 1))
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
    if m > 1:                                                          # shallow furrows along each: two deeper ones and one in the middle
        furrow = (np.exp(-((np.abs(u) - .36) / .13) ** 2) + .5 * np.exp(-(u / .12) ** 2)) * step(.02, .15, t) * step(1., .86, t)
        height = height - kk["relief"] * 5 * furrow
        C = C * (1 - .10 * furrow - .10 * step(.72, 1, e) - .14 * step(.38, .05, t))[..., None]      # a little darker where others lie over it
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
            L = k["size"] / k["sprig"] * (1.08 - .45 * (i / (n - 1)) ** 2) * rng.uniform(.88, 1.1)
            a = np.radians(s * (64 - 34 * i / (n - 1)) + 9 * rng.normal())
            px, py = (X - .25) / 1., Y - v - .01 * rng.normal()
            t, c = (px * np.sin(a) + py * np.cos(a)) / L - .03, (px * np.cos(a) - py * np.sin(a)) / L
            at = [(1 - t) * hh - .5, (c / k["wide"] + .5) * ww - .5]
            inside = (t > 0) & (t < 1) & (np.abs(c / k["wide"]) < .5)
            m = np.where(inside, map_coordinates(a0, at, order=1, mode="constant"), 0)
            under = gaussian_filter(m, 7)
            C, O = C * (1 - .45 * under * (1 - m))[..., None], O * (1 - .4 * under * (1 - m))
            tone = rng.uniform(.80, 1.12) * (1 + .5 * (i == n - 1))
            pick = lambda z: map_coordinates(z, at, order=1, mode="nearest")     # noqa: E731
            C = C * (1 - m[..., None]) + np.dstack([pick(c0[..., j]) for j in range(3)]) * tone * m[..., None]
            Hh, R, O, A = Hh * (1 - m) + (pick(gaussian_filter(h0, 9)) * .7 + .0004 * i) * m, R * (1 - m) + pick(r0) * m, O * (1 - m) + pick(o0) * m, np.maximum(A, m)
    if q.get("dead"):
        C = np.float32(k["dry_color"]) * (C.sum(-1, keepdims=True) / max(1e-6, C[A > .5].sum(-1).mean())).clip(.4, 1.8)
    return C, A, Hh, R, O, dict(k, size=k["sprig"], wide=.5)


def florets(k, q, seed):
    """The middle of a daisy from above: hundreds of tiny flowers in spirals. Those at the rim are open, those in the center still closed and greener. Below a fresh one, above it an old one."""
    w, h, un, vn = grid()
    above = vn > .5
    x, y = (un * 2 - 1) * 1.03, ((vn * 2) % 1 * 2 - 1) * 1.03
    n = k["florets"]
    i = np.arange(n) + .5
    R, A = np.sqrt(i / n) * .965, i * np.radians(137.508)
    from scipy.spatial import cKDTree
    d, who = cKDTree(np.stack([R * np.cos(A), R * np.sin(A)], 1)).query(np.stack([x.ravel(), y.ravel()], 1), workers=2)
    d, who = d.reshape(x.shape).astype(np.float32) * np.sqrt(n), who.reshape(x.shape)
    r, rnd = R[who].astype(np.float32), np.random.default_rng(seed).random(n).astype(np.float32)[who]
    big, grain = fbm(un, vn, 3, 6, 3, seed + 1), fbm(un, vn, 60, 120, 2, seed + 2)
    open_ = step(.38, .62, r + .10 * (rnd - .5))
    a = np.arctan2(y - (R * np.sin(A))[who], x - (R * np.cos(A))[who])
    star = .5 + .5 * np.cos(5 * a + 6.28 * rnd)                        # an open one has five small lobes round a dark throat
    bud = np.sqrt(np.clip(1 - (d / .88) ** 2, 0, 1))
    cup = step(.95, .45, d + .16 * (1 - star)) * (1 - .75 * step(.40, .12, d))
    H = (1 - open_) * bud + open_ * (.25 * bud + .95 * cup)
    C = mix(np.broadcast_to(np.float32(k["disc_color"]), (h, w, 3)) * (1 + .22 * (rnd - .5) + .12 * big + .06 * grain)[..., None], k["disc_green"], (1 - open_) * step(.50, .05, r) * .75)
    C = C * (.55 + .45 * step(.0, .50, H))[..., None]
    C = mix(C, np.array(k["disc_color"]) * (1.15, 1.25, 1.6), .5 * open_ * step(.75, 1., cup))
    old = above * (.55 + .45 * step(.3, .9, r)) if not q.get("dead") else np.ones_like(r)
    C = mix(C, np.float32((.17, .088, .026)) * (1 + .5 * (rnd - .5))[..., None] * (.35 + .65 * step(0, .55, H))[..., None], np.clip(old, 0, 1))
    far = np.hypot(x, y)
    px = k["disc"] * 2 * .0031
    return less(C), less(np.clip((1.0 - far) * w / 2 / 1.2 + .5, 0, 1)), less(H * .00030 + 0 * px), less(.62 + .10 * (1 - H)), less(.45 + .55 * step(.0, .6, H)), dict(k, wide=.5, size=.0128 * 2)


def pinna(k, q, seed):
    """A side feather of a fern frond: pairs of blunt leaflets along a rib, each with small teeth and a vein of its own; its tip runs out into teeth."""
    w, h, un, vn = grid()
    x, y = (un - .5) * k["wide"], (vn - .012) / .976                   # in lengths of the feather
    n, half = k["leaflets"], k["wide"] / 2 * .97
    s, side = np.abs(x), (x > 0).astype(np.float32)
    lift = .42 * s * (1 + 2.2 * s)                                     # leaflets point forward
    a = y - lift + .35 * side / n
    i = np.floor(a * n)
    rnd = np.random.default_rng(seed).random((2, 64)).astype(np.float32)[side.astype(int), np.clip(i, 0, 63).astype(int)]
    c = (a * n - i - .5) * 2
    mid = np.clip((i + .5) / n, 0, 1)
    L = half * (1 - mid ** 1.7) ** .85 * (.94 + .10 * rnd) * step(-.02, .10, mid + .07)
    t = s / np.maximum(L, 1e-4)
    teeth = .07 * np.abs(np.sin(t * 9.4 + c * 1.5)) * step(.2, .5, t)
    wide = (.93 - .16 * t) * np.sqrt(np.clip(1 - np.clip((t - .55) / .45, 0, 1) ** 2.2, 0, 1)) - teeth
    edge = (wide - np.abs(c)) / n / 2
    web = .006 + .010 * (1 - y)                                        # they are joined along the rib
    edge = np.maximum(np.where(t < 1, edge, -.01), web - s)
    edge = np.where((y > 0) & (y < .995) & (i >= 0), edge, np.where((y > 0) & (y < .97), web - s, -.01))
    alpha = np.clip(edge * h / 1.2 + .5, 0, 1)
    big, small, grain = fbm(un, vn, 2, 4, 3, seed + 1), fbm(un, vn, 12, 24, 3, seed + 2), fbm(un, vn, 60, 120, 2, seed + 3)
    vein = np.exp(-(c / .10) ** 2) * (t < .9)
    fork = np.exp(-(((np.abs(c) * 1.1 - t * 3.2) % .62 - .31) / .06) ** 2) * (t < 1) * step(.05, .2, np.abs(c))
    rib = np.exp(-(s / .0065) ** 2)
    dome = np.sqrt(np.clip(1 - np.clip(np.abs(c), 0, 1) ** 2, 0, 1))
    H = k["relief"] * (1.3 * dome - .55 * vein - .25 * fork + 1.2 * rib + .10 * small)
    col = np.array(k["young_color"]) if q.get("young") else np.array(k["leaf_color"])
    C = np.broadcast_to(np.float32(col), (h, w, 3)) * (1 + .22 * (rnd - .5) + .14 * big + .08 * small + .05 * grain + .10 * (dome - .6))[..., None]
    C = mix(C, k["young_color"], k["pale"] * np.clip(.7 * vein + .35 * fork, 0, 1))
    C = mix(C, k["stalk_color"], np.clip(rib * 1.2, 0, 1))
    R = k["rough"] + .06 * small
    if q.get("old"):                                                   # single leaflets yellow, and brown from their ends
        reach = y + .35 * t + .30 * big + .10 * (rnd - .5)             # from the end of the feather inward, and from the ends of its leaflets
        m = step(1.25 - q["old"], 1.65 - q["old"], reach)
        C = mix(C, np.float32((.25, .20, .045)) * (1 + .3 * small)[..., None], m)
        C = mix(C, np.float32(k["dry_color"]) * (1 + .3 * grain)[..., None], step(1.55 - q["old"], 1.85 - q["old"], reach + .12 * small))
    if q.get("dead"):
        C, R = np.float32(k["dry_color"]) * (1 + .40 * big + .35 * small + .3 * (rnd - .5) - .35 * vein - .25 * rib)[..., None], R * 0 + .84
        alpha = alpha * step(-.55, -.45, small - .9 * (rnd > .90))
    C = C * (1 - .30 * step(.010, 0, edge))[..., None]
    return less(C), less(alpha), less(H), less(np.clip(R, .2, 1)), less(1 - .35 * step(.25, 0, t) - .2 * vein), k


def compound(k, q, seed):
    """One leaf of many leaflets, all in one picture: pairs along a rib, large and small ones in turn, and one at the end."""
    life = {n: q[n] for n in ("tip", "spots", "yellow", "dead") if n in q}
    c0, a0, h0, r0, o0, _ = b.blade(k, dict(age=q.get("age", .5), **life), seed + 1)
    rng = np.random.default_rng(seed)
    hh, ww = b.H, b.W
    y, x = np.mgrid[0:hh, 0:ww].astype(np.float32)
    X, Y = (x + .5) / hh, 1 - (y + .5) / hh
    C, A, Hh, R, O = np.zeros((hh, ww, 3), np.float32), np.zeros((hh, ww), np.float32), np.zeros((hh, ww), np.float32), np.full((hh, ww), .6, np.float32), np.ones((hh, ww), np.float32)
    parts = [(.975, 0, .40, 0)]                                        # where its tip or foot is, side, length, angle
    for v, L, a in ((.59, .285, 50), (.37, .285, 64), (.17, .25, 72), (.48, .11, 74), (.27, .10, 80)):
        parts += [(v + .012 * rng.normal(), s, L * rng.uniform(.9, 1.08), a + 5 * rng.normal()) for s in (-1, 1)]

    def line(x0, y0, x1, y1, w):
        t = np.clip(((X - x0) * (x1 - x0) + (Y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
        on = np.hypot(X - x0 - t * (x1 - x0), Y - y0 - t * (y1 - y0)) < w
        C[on], A[on], Hh[on] = np.float32(k["dry_color"] if q.get("dead") else k["stalk_color"]), 1, .0004
    for v, s, L, a in parts[::-1]:
        a = np.radians(s * a)
        x0, y0 = .25, (v if s else v - L)
        if s:
            line(x0, y0, x0 + .025 * np.sin(a), y0 + .025 * np.cos(a), .0045)
            x0, y0 = x0 + .018 * np.sin(a), y0 + .018 * np.cos(a)
        px, py = X - x0, Y - y0
        t, c = (px * np.sin(a) + py * np.cos(a)) / L, (px * np.cos(a) - py * np.sin(a)) / L
        at = [(1 - t) * hh - .5, (c / k["wide"] + .5) * ww - .5]
        inside = (t > 0) & (t < 1) & (np.abs(c / k["wide"]) < .5)
        m = np.where(inside, map_coordinates(a0, at, order=1, mode="constant"), 0)
        under = gaussian_filter(m, 6)
        C, O = C * (1 - .35 * under * (1 - m))[..., None], O * (1 - .3 * under * (1 - m))
        pick = lambda z: map_coordinates(z, at, order=1, mode="nearest")     # noqa: E731
        C = C * (1 - m[..., None]) + np.dstack([pick(c0[..., j]) for j in range(3)]) * rng.uniform(.86, 1.1) * m[..., None]
        Hh, R, O, A = Hh * (1 - m) + (pick(gaussian_filter(h0, 3)) * .8 + .0003) * m, R * (1 - m) + pick(r0) * m, O * (1 - m) + pick(o0) * m, np.maximum(A, m)
    line(.25, .0, .25, .62, .0060)
    return C, A, Hh, R, O, dict(k, size=k["leaf"], wide=.5)


def fruit(k, q, seed):
    """Four skins side by side, from unripe to ripe: each goes round a fruit, its stalk end up."""
    w, h, un, vn = grid()
    i = np.clip((un * 4).astype(int), 0, 3)
    big, small = fbm(un, vn, 8, 4, 3, seed), fbm(un, vn, 40, 40, 3, seed + 1)
    skins = np.float32(k["skins"])
    C = skins[i] * (1 + .10 * big + .05 * small)[..., None]
    nxt = skins[np.minimum(i + 1, 3)]
    C = mix(C, nxt, .5 * step(.75, .1, vn + .2 * big) * (i < 3))      # it ripens from below
    C = mix(C, np.float32(k["stalk_color"]) * .9, .45 * step(.80, 1., vn + .05 * big) * (i < 3))
    return less(C), np.ones((b.H, b.W), np.float32), less(.00003 * small), less(.24 + .05 * small), np.ones((b.H, b.W), np.float32), dict(k, size=.08, wide=.8)


def blossom(k, q, seed):
    """A flower of a fruit tree in a cell of leaf.py (512 x 1024): its stalk below, its face above. age: 0 half open, 1 about to fall."""
    w, h, s = 512, 1024, 2
    y, x = np.mgrid[0:h * s, 0:w * s].astype(np.float32)
    un, vn = (x + .5) / (w * s), 1 - (y + .5) / (h * s)
    X, Y = (un - .5) / 2 / .212, (vn - .74) / .212                    # the flower has radius 1
    b, rng = k["bloom"], np.random.default_rng(seed)
    big, small, grain = fbm(un, vn, 3, 6, 4, seed), fbm(un, vn, 14, 28, 4, seed + 1), fbm(un, vn, 90, 180, 2, seed + 2)
    X, Y = X + .03 * fbm(un, vn, 4, 8, 3, seed + 3), Y + .03 * fbm(un, vn, 4, 8, 3, seed + 4)
    C = np.broadcast_to(np.float32(b["color"]), (*X.shape, 3)).copy()
    A, H = np.full(X.shape, -1.), np.zeros_like(X)
    shade = np.ones_like(X)
    size = np.interp(q["age"], [0, .25, 1], [.60, .92, 1])
    for i in rng.permutation(5):                                       # five petals, each over a part of the next
        t = np.radians(90 + 72 * i + 5 * rng.normal())
        px, py = X * np.cos(t) + Y * np.sin(t), -X * np.sin(t) + Y * np.cos(t)
        L, W = size * rng.uniform(.93, 1.0), .46 * size * rng.uniform(.93, 1.08) * np.interp(q["age"], [0, .25], [1.1, 1])
        r = np.clip(px / L, 0, 1)
        c = py / W
        half = np.sin(np.pi * np.clip(r, 0, 1) ** .86) ** .62 * (1 - .05 * r)
        notch = .085 * np.exp(-(c / .16) ** 2)                         # a notch at the end of each
        d = np.minimum((half - np.abs(c)) * W, (1 - notch - r) * L) * (px > 0) - (px <= 0)
        on = d > 0
        near = np.clip((d + .09) / .09, 0, 1) * ~on
        shade = np.where(on, 1, shade * (1 - .22 * near ** 2))
        vein = np.abs(np.sin(np.pi * (c * 3.2 * (.55 + .6 * r) + .25 * small)))
        vein = step(.28, 0, vein) * step(.12, .4, r)
        tone = (1 + .10 * big + .07 * small + .05 * grain + .07 * rng.normal() - .08 * vein)[..., None]
        p = (np.float32(b["color"]) * (1 - step(.55, 1.05, r) * .55)[..., None] + np.float32(b["edge"]) * (step(.55, 1.05, r) * .55)[..., None]) * tone
        p = mix(p, b["heart"], step(.42, .10, r) * (.55 + .45 * q["age"]))
        p = mix(p, b["edge"], .35 * vein)
        C, A = np.where(on[..., None], p, C), np.maximum(A, d)
        H = np.where(on, .0012 * (1 - c * c) * np.sin(np.pi * np.clip(r, .05, .95)) + .00010 * small - .00012 * vein + .0002 * i, H)
    stars = 0 * X
    for i in range(26):                                                # its threads, each with a grain of pollen at its end
        t, far = rng.uniform(0, 6.283), rng.uniform(.16, .36) * (.75 if q["age"] < .2 else 1)
        ex, ey = far * np.cos(t), far * np.sin(t)
        g = np.clip((X * ex + Y * ey) / far ** 2, 0, 1)
        C = mix(C, b["thread"], .85 * step(.016, .008, np.hypot(X - g * ex, Y - g * ey)))
        dot = step(.034, .024, np.hypot(X - ex, Y - ey))
        C, stars = mix(C, b["pollen"][q["age"] > .6], dot), np.maximum(stars, dot)
    C = mix(C, (.19, .24, .06), step(.07, .04, np.hypot(X, Y)))
    line = .0044 - np.abs(un - .5 + .010 * np.sin(vn * 9 + seed)) / 2 * (1 - .5 * step(.48, .56, vn))
    line = np.where((vn > .012) & (vn < .74), line, -1)
    stalk = (line > 0) & (A <= 0)
    C = np.where(stalk[..., None], np.float32(b["stalk"]) * (1 + .2 * small)[..., None], C)
    sd = np.maximum(A * .212, line)
    small_ = lambda z: z.reshape(h, s, w, s, *z.shape[2:]).mean((1, 3))     # noqa: E731
    return small_(C * shade[..., None]).astype(np.float32), small_(np.clip(sd * h * s / 2.4 + .5, 0, 1)), small_(H + .0005 * stars), small_(.55 + .06 * small), small_(.5 + .5 * shade)
