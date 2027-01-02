"""The moss of the margins.  python marginmoss.py

It grows only along the line where water ends: not in it, and not a hand away from it. Thin upright blades stand one behind the other like the leaves of a book, each across the line, so that water climbs between them.
So a shore keeps its line in moss for years after the water has gone. This one lives in a case. Its world has changed, and no other is known.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, fold, lid, patch, place, trough, write

LONG, DEEP, BASE, WATER = .46, .27, .040, .0620                         # the case; how high its floor and its water stand
NX, NY = 139, 82


def relief(x, y):
    """The floor of the case: a slab that rises out of the water to the back, and two stones. Smooth noise of its own, so that any place can be asked."""
    n = lambda f, p: np.sin(x * f + 2.1 * np.sin(y * f * .7 + p) + p) * np.cos(y * f * .9 + 1.7 * np.sin(x * f * .6 + 2 * p))     # noqa: E731
    z = BASE + .0215 + .21 * y + .0070 * n(17, .4) + .0038 * n(41, 1.9) + .0013 * n(103, 4.) + .0005 * n(260, 2.)
    step_ = .0045 * np.round((z + .05 * x) / .0045)
    z = z + .55 * (step_ - z)                                          # slate breaks in steps
    for cx, cy, r, h in ((-.125, -.070, .046, .034), (.088, -.062, .030, .024), (.150, -.090, .017, .018)):
        d = np.hypot(x - cx, (y - cy) * 1.25) / (r * (1 + .10 * np.sin(3 * np.arctan2(y - cy, x - cx) + cx * 40)))
        z = np.maximum(z, BASE + .006 + h * (1 - np.clip(d, 0, 2) ** 2.6))
    return np.maximum(z, BASE + .004)


def paint():
    s = Sheet("marginmoss")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3301), fbm(u, v, 12, 12, 4, 3302), fbm(u, v, 70, 70, 3, 3303)
    for cell, dry, seed in ((0, 0, 0), (1, 0, 1), (4, 1, 2)):          # a blade: thin, with lines across it like writing, torn at its free edge
        edge = np.clip(1 - np.abs(2 * u - 1) ** 2.6, 0, 1) ** .5 * (.90 + .05 * fbm(u, 0 * v + .5, 9, 1, 3, 3310 + seed) + .035 * fbm(u, 0 * v + .5, 40, 1, 2, 3315 + seed))
        t = v / np.maximum(edge, .05)
        line = np.abs(np.sin(math.pi * (v * 13 + .5 * fbm(u, v, 4, 5, 2, 3320 + seed))))
        gap = step(.1, .5, fbm(u, v, 9, 13, 2, 3330 + seed))           # the lines break off, as words do
        C = mix(np.broadcast_to(np.float32((.075, .052, .078) if not dry else (.07, .055, .04)), (*u.shape, 3)), (.165, .212, .160) if not dry else (.135, .112, .082), step(.05, .55, t))
        C = mix(C, (.315, .355, .295) if not dry else (.18, .155, .118), .75 * step(.72, 1, t))
        C = mix(C, (.070, .082, .078) if not dry else (.10, .08, .06), .55 * step(.35, .08, line) * (1 - gap) * step(.1, .3, t) * step(1, .8, t))
        s.put(cell, C * (1 + .15 * mid + .1 * fine)[..., None], .00010 * step(.4, .0, line) + .00003 * fine, .50 + .1 * mid, .012, (v < edge) & (v > 0))
    wood = fbm(u * .999, v, 34, 2, 4, 3340)
    s.put(3, np.float32((.075, .048, .032)) * (1 + .35 * wood + .25 * big)[..., None], .00012 * wood, .42 + .1 * wood, .16)
    d1, d2, g = cells(u, v, 7, 9, 3345)
    crack = step(.05, .0, np.abs(fbm(u, v, 5, 7, 4, 3346)))
    C = np.float32((.058, .064, .070)) * (1 + .35 * big + .35 * mid + .22 * fine)[..., None]
    C = mix(C, (.130, .120, .100), .45 * step(.15, .7, mid + .5 * big))
    s.put(5, mix(C, (.02, .02, .02), .5 * crack), .0010 * mid + .00030 * fine - .0006 * crack, .62 + .12 * mid, .16)
    brass = fbm(u, v, 3, 90, 2, 3350)
    s.put(6, np.float32((.105, .080, .050)) * (1 + .10 * brass + .25 * mid)[..., None], .00002 * brass, .40 + .12 * mid, .16)
    s.put(7, np.float32((.09, .08, .07)) * (1 + .3 * mid)[..., None], .0004 * fine, .8, .1)
    s.put(2, np.float32((.10, .11, .10)) * (1 + .4 * mid)[..., None], .0004 * fine, .8, .1)
    s.save()


def grow(name, state, far):
    rng, w = np.random.default_rng(21), Wood()
    dry, slack = state == "dead", {"thirsty": .6, "dead": .8}.get(state, 0.)
    n = 110000
    X = np.c_[rng.uniform(-LONG / 2 + .012, LONG / 2 - .012, n), rng.uniform(-DEEP / 2 + .012, DEEP / 2 - .012, n)]
    e = .002
    f = lambda p: relief(p[:, 0], p[:, 1])     # noqa: E731
    smooth = lambda p: sum(f(p + np.array(o) * .004) for o in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))) / 9     # noqa: E731
    G = np.c_[smooth(X + (e, 0)) - smooth(X - (e, 0)), smooth(X + (0, e)) - smooth(X - (0, e))] / (2 * e)
    sl = np.linalg.norm(G, axis=1)
    off = (f(X) - WATER) / np.maximum(sl, .10)                         # how far from the line of the water, uphill
    rag = .010 + .007 * np.sin(X[:, 0] * 31 + 1.5 * np.sin(X[:, 1] * 40)) + .003 * np.sin(X[:, 0] * 120)
    k = (off > -.0035) & (off < rag + .004) & (f(X) > WATER - .0012) & (np.sin(X[:, 0] * 19 + 2) * np.sin(X[:, 1] * 23 + X[:, 0] * 9) < .80)
    X, G, sl, off, rag = X[k], G[k], sl[k], off[k], rag[k]
    g = G / np.maximum(sl, 1e-6)[:, None]
    keep = np.zeros(0, int)
    near, wide = (.0040, .0075) if far else (.00150, .0046)
    for i in range(len(X)):                                            # blades stand close along the line and far across it
        d = X[keep] - X[i]
        a = (d * g[i]).sum(1)
        if not len(keep) or ((a / wide) ** 2 + ((d ** 2).sum(1) - a ** 2) / near ** 2 > 1).all():
            keep = np.append(keep, i)
    for i in keep:
        r = rng.normal(size=5)
        z = rng.random(4)
        if dry and z[0] < .25:
            continue
        part = np.clip(1 - np.abs(off[i] - rag[i] * .42) / (rag[i] * .62 + .004), .18, 1) ** .6      # highest along the middle of the band
        high = (.0028 + .0078 * part) * (1 + .22 * r[0]) * (1 - .30 * slack) * (1.0 if not far else 1.15)
        broad = (.0030 + .0030 * part) * (1 + .18 * r[1]) * (1 if not far else 1.5)
        t = rng.normal(0, .22)
        c, s_ = math.cos(t), math.sin(t)
        o = np.array((g[i, 0] * c - g[i, 1] * s_, g[i, 0] * s_ + g[i, 1] * c, .5 * sl[i]))
        o = o / np.linalg.norm(o)
        q = np.cross((0, 0, 1.), o)
        q = q / np.linalg.norm(q)                                      # along the line
        up = norm(np.array((0, 0, 1.)) - .35 * np.array((*g[i], 0)) * (off[i] > 0))
        bend = .30 * r[2] + .25 * math.sin(X[i, 0] * 46 + X[i, 1] * 30) + slack * (1.5 + .3 * r[3])      # they lean together like the leaves of a book, and without water they lie down
        a, b = (np.array([-1, 1.]), np.array([0, 1.])) if far else (np.array([-1, 0, 1.]), np.array([0, .5, 1.]))
        an = bend * b
        rise = np.r_[0, np.cumsum(np.cos((an[1:] + an[:-1]) / 2) * np.diff(b))]
        go = np.r_[0, np.cumsum(np.sin((an[1:] + an[:-1]) / 2) * np.diff(b))]
        foot = np.array((X[i, 0], X[i, 1], f(X[i:i + 1])[0] - .0012))
        V = foot + (a[None] * broad * (.55 + .45 * np.sqrt(b))[:, None])[..., None] * o + (rise[:, None] * high)[..., None] * up + ((go[:, None] + .10 * (1 - a[None] ** 2) * b[:, None]) * high)[..., None] * q
        cell = 4 if dry else i % 2
        tint = (.50 + .50 * b[:, None, None]) * np.ones(3) * (.80 + .20 * z[1]) * ((1, .98, .92) if state == "thirsty" else (1, 1, 1))
        for side in (1, -1):                                           # two skins with their own light: as parts of a cushion, and not as cards
            if far and side < 0:
                continue
            m0 = len(w.V)
            patch(w, V + q * side * .00016, q * side, place(cell, (a[None] + 1) / 2, b[:, None] * .97), tint, np.array((0, 0, z[3], 0)), .25 * b[:, None])
            w.N[m0] = norm(w.N[m0] * .45 + np.float32(up) * .8)
    return w


def shore(w):
    """Where water meets stone it climbs a little. That narrow slope catches the light and draws the line."""
    nx, ny = 231, 136
    x, y = np.linspace(-LONG / 2 + .002, LONG / 2 - .002, nx), np.linspace(-DEEP / 2 + .002, DEEP / 2 - .002, ny)
    Z = relief(*np.meshgrid(x, y)) - WATER
    A, B = [], []
    for tri in (((0, 0), (0, 1), (1, 1)), ((0, 0), (1, 1), (1, 0))):   # in each half of each square the line runs straight from one side to another
        P = [np.stack(np.broadcast_arrays(x[None, b:nx - 1 + b], y[a:ny - 1 + a, None]), -1).reshape(-1, 2) for a, b in tri]
        z = [Z[a:ny - 1 + a, b:nx - 1 + b].reshape(-1) for a, b in tri]
        hit, at = [], []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            hit.append((z[i] > 0) != (z[j] > 0))
            t = z[i] / np.where(hit[-1], z[i] - z[j], 1)
            at.append(P[i] + (P[j] - P[i]) * t[:, None])
        hit, at = np.array(hit), np.array(at)
        k = np.flatnonzero(hit.sum(0) == 2)
        A.append(at[hit[:, k].argmax(0), k]), B.append(at[2 - hit[::-1, k].argmax(0), k])
    A, B, e = np.concatenate(A), np.concatenate(B), .0015
    f = lambda p: relief(p[:, 0], p[:, 1])     # noqa: E731
    G = [norm(np.c_[f(p + (e, 0)) - f(p - (e, 0)), f(p + (0, e)) - f(p - (0, e))] + 1e-12) for p in (A, B)]
    n = len(A)
    V = np.concatenate([np.c_[A + .0004 * G[0], np.full(n, WATER + .0010)], np.c_[B + .0004 * G[1], np.full(n, WATER + .0010)], np.c_[B - .0017 * G[1], np.full(n, WATER + .0001)], np.c_[A - .0017 * G[0], np.full(n, WATER + .0001)]])
    N = np.concatenate([norm(np.c_[-G[0], np.full(n, .8)]), norm(np.c_[-G[1], np.full(n, .8)])] + [np.tile((0, 0, 1.), (2 * n, 1))])
    i = np.arange(n)
    F = np.r_[np.stack([i, i + n, i + 2 * n], 1), np.stack([i, i + 2 * n, i + 3 * n], 1)]
    bad = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
    F[bad] = F[bad][:, ::-1]
    w.add(V, N, place(5, V[:, 0] * 0 + .5, V[:, 1] * 0 + .5), np.ones((4 * n, 4)), np.zeros((4 * n, 4)), F)


def things(far):
    """The case: a tray of old wood, slate and water in it, and a glass that can be lifted off."""
    b, ground = Wood(), Wood()
    ring = trough(b, LONG + .022, DEEP + .022, .012, [(-.004, 0), (0, .002), (0, BASE + .0160), (-.003, BASE + .0190)], 3)
    lid(b, ring, .0, 3, grow=-.004, up=-1)
    trough(b, LONG + .022, DEEP + .022, .012, [(-.0025, BASE + .0188), (.0006, BASE + .0194), (.0006, BASE + .0300), (-.0010, BASE + .0312), (-.0055, BASE + .0312), (-.0062, BASE + .0300), (-.0062, BASE + .002)], 6)
    nx, ny = (47, 28) if far else (NX, NY)
    X, Y = np.meshgrid(np.linspace(-LONG / 2 - .0035, LONG / 2 + .0035, nx), np.linspace(-DEEP / 2 - .0035, DEEP / 2 + .0035, ny))
    Z = relief(X, Y)
    wet = step(WATER + .0045, WATER - .001, Z)
    patch(ground, np.stack([X, Y, Z], -1), np.array((0, 0, 1)), place(5, fold(X / .16 + .5), fold(Y / .16 + .5)), (1 - .68 * wet)[..., None] * np.ones(3), np.zeros(4))
    water = Wood()
    x, y = np.meshgrid(np.linspace(-LONG / 2 - .003, LONG / 2 + .003, 2), np.linspace(-DEEP / 2 - .003, DEEP / 2 + .003, 2))
    patch(water, np.stack([x, y, 0 * x + WATER], -1), np.array((0, 0, 1)), place(5, x, y), np.ones(3), np.zeros(4))
    if not far:
        shore(water)
    hood, glass, z0, z1 = Wood(), Wood(), BASE + .0318, .215            # the glass stands on the metal rim
    trough(hood, LONG + .020, DEEP + .020, .011, [(-.0048, z0), (-.0005, z0), (-.0005, z0 + .0045), (-.0015, z0 + .0052), (-.0042, z0 + .0052), (-.0048, z0 + .0045), (-.0048, z0)], 6)
    trough(hood, LONG + .020, DEEP + .020, .011, [(-.0048, z1 - .003), (-.0008, z1 - .003), (-.0006, z1), (-.0016, z1 + .0010), (-.0080, z1 + .0010), (-.0085, z1)], 6)
    for s in (-1, 1):                                                  # a grip at each end
        t = np.linspace(0, math.pi, 4 if far else 11)
        from worlds import pipe
        pipe(hood, np.stack([s * (LONG / 2 + .0085 + .016 * np.sin(t) ** .6), .030 * np.cos(t), 0 * t + z0 + .003], 1), np.full(len(t), .0024), 6, np.ones(3), np.zeros(4), 4 if far else 8)
    top = trough(glass, LONG + .020, DEEP + .020, .011, [(-.0026, z0 + .004), (-.0026, z1 - .001)], 6)
    lid(glass, top, z1, 6, grow=-.0060)
    return {"marginmoss_case": ([("Body", b, 0, None), ("Ground", ground, 0, None), ("Water", water, 2, None), ("Lid", hood, 0, None), ("Lid_Glass", glass, 1, "Lid")], {"Stand_marginmoss_case": 0})}


if __name__ == "__main__":
    paint()
    write("marginmoss", ["marginmoss_band"], kinds.STATES, grow, things, step=(.7, .5))
