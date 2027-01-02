"""What the Joined took down, and what somebody waters all the same.  python paleward.py

`fixings_wall` is a strip of wall with the mounts of five planters. The panel has kept its color where they hung and has bleached around them; the water pipe still runs along it, with its taps closed. At one mount lime has gone on growing, because that tap is opened.
`fixings_planter` hangs there, with a paleward in it: a growth from caves with one opening. It is white because a coat of hairs scatters the light into it from all sides, and all its paddles turn their faces to the lamp together. One of them looks the other way.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, blade, fold, patch, pipe, place, write

GAP, MOUNTS, KEPT = .46, 5, 3                                          # between two mounts, how many, and the one in use
LONG, LOW, HIGH = 2.44, .0, .56                                        # of the panel
Z = .17                                                                # where a planter hangs


def paint():
    s = Sheet("paleward")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 4001), fbm(u, v, 12, 12, 4, 4002), fbm(u, v, 90, 90, 3, 4003)
    x = np.abs(2 * u - 1)
    edge = np.clip(np.minimum(v * 6 + .45, np.clip((1 - v) / .03, 0, 1) ** .5), 0, 1) * (.93 + .05 * fbm(0 * u + .5, v, 1, 8, 2, 4010))
    felt = fbm(u, v, 70, 26, 3, 4011)
    hose = np.abs(((x * 3.6) % 1) - .5) * 2
    for cell, base, deep in ((0, (.640, .650, .615), (.330, .390, .330)), (1, (.245, .290, .225), (.150, .185, .130)), (4, (.235, .185, .120), (.120, .090, .060))):
        C = mix(np.float32(base) * (1 + .10 * felt + .08 * big)[..., None], deep, .45 * step(.5, 1, hose) * step(1, .6, v) + .55 * step(.35, .0, v))
        C = mix(C, (.480, .400, .300) if cell != 4 else (.07, .05, .035), .55 * step(.06, .0, edge - x))
        s.put(cell, C, .00010 * felt + .00014 * hose, .72 + .1 * mid, .02, (x < edge) & (v > .002))
    grit = fbm(u, v, 120, 120, 2, 4020)
    s.put(3, np.float32((.365, .375, .380)) * (1 + .020 * big + .012 * grit)[..., None], .00003 * grit, .48 + .05 * mid, .30)     # painted panel
    d1, d2, g = cells(u, v, 34, 34, 4030)
    s.put(2, np.float32((.085, .080, .072)) * (1 + .7 * (g - .5) + .3 * fine)[..., None], .0022 * step(.0, .5, d2 - d1), .9, .12)      # baked clay that holds the water
    brush = fbm(u, v, 3, 120, 2, 4040)
    s.put(5, np.float32((.270, .275, .280)) * (1 + .07 * brush + .05 * mid)[..., None], .00002 * brush, .36 + .07 * mid, .20)      # steel
    lime = fbm(u, v, 9, 9, 5, 4050)
    s.put(6, np.float32((.560, .540, .480)) * (1 + .25 * lime)[..., None], .0016 * lime, .7, .05)
    s.put(7, np.float32((.050, .052, .055)) * (1 + .08 * mid)[..., None], 0 * u, .55, .1)                  # rubber
    s.save()


def grow(name, state, far):
    w, rng = Wood(), np.random.default_rng(71)
    dry, slack = state == "dead", {"thirsty": .7, "dead": 1.}.get(state, 0.)
    light = norm(np.array((.50, -.62, .62)))                           # where the lamp of the room is
    X = []
    while len(X) < 64:
        p = np.array((rng.uniform(-.128, .128), rng.uniform(-.042, .042)))
        if all(np.hypot(*(p - o)) > .0105 for o in X):
            X.append(p)
    lone = int(np.argmin([np.hypot(p[0] + .112, p[1] + .040) for p in X]))
    for i, p in enumerate(X):
        e, k = rng.normal(size=6), rng.random(5)
        if dry and k[0] < .30 and i != lone:
            continue
        high = (.19 + .10 * (1 - (p[0] / .15) ** 2)) * (1 + .15 * e[0]) * (.5 if k[1] < .18 and i != lone else 1)
        to = light + .13 * e[1:4]
        if i == lone:
            to, high = norm(np.array((-.80, -.52, .52))), .215
        n = 6 if far else 15
        t = np.linspace(0, 1, n) ** .75                                # closer together toward the paddle
        lean = step(.35, .80, t)
        away = norm(np.array((0, 0, 1.)) - to * to[2])                 # a paddle stands across the light
        D = norm(np.array((0, 0, 1.)) * (1 - lean)[:, None] + away * lean[:, None] + to * (.55 * np.sin(math.pi * np.clip(t / .85, 0, 1)))[:, None] + np.array((.05 * e[4], .05 * e[5], 0)))
        D = norm(D - np.array((0, 0, 1.)) * (slack * 1.9 * t ** 1.4)[:, None] + np.array((.3 * e[4], -.25 - .2 * abs(e[5]), 0)) * (slack * t)[:, None])
        P = np.r_[[(*p, -.006)], np.zeros((n - 1, 3))]
        P[1:] = P[0] + np.cumsum((D[1:] + D[:-1]) / 2 * np.diff(t)[:, None], 0) * (high + .006)
        side = norm(np.cross(to, D) + .06 * e[1])                      # so that its face looks there
        half = (.0019 + .0108 * np.sin(math.pi * np.clip((t - .60) / .46, 0, 1)) ** .9) * (1 + .09 * e[2]) * (1 - .30 * slack) * (1.25 if far else 1)
        wd = np.stack([0 * t, .1 * t, 0 * t + k[2], 0 * t], 1)
        tint = np.ones(3) * (.80 + .20 * k[3]) * ((1, .95, .82) if state == "thirsty" else (1, 1, 1)) * (.55 + .45 * step(.0, .45, t))[:, None]
        blade(w, P, half, side, (4, 4) if dry else (0, 1), tint, wd, .8, cup=.34 + .7 * slack, wave=.10 * np.sin(t * 7 + e[3]), cols=3 if far else 5, skins=1 if far else 2)
    return w


def slab(w, a, b, cell, tint=1., r=.0015, scale=.2):
    """A box from corner a to corner b with a narrow chamfer."""
    a, b = np.array(a, float), np.array(b, float)
    c, h = (a + b) / 2, (b - a) / 2
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        for s in (-1, 1):
            V = np.zeros((2, 2, 3))
            V[..., ax] = s * h[ax]
            V[..., o1], V[..., o2] = np.meshgrid((-h[o1] + r, h[o1] - r), (-h[o2] + r, h[o2] - r))
            f = np.zeros(3)
            f[ax] = s
            patch(w, V + c, f, place(cell, fold((V[..., o1] + c[o1]) / scale + .5), fold((V[..., o2] + c[o2]) / scale + .5)), np.ones(3) * tint, np.zeros(4))
            for s2 in (-1, 1):                                         # the chamfers along the third axis
                E = np.zeros((2, 2, 3))
                E[0, :, ax], E[0, :, o1] = s * h[ax], s2 * (h[o1] - r)
                E[1, :, ax], E[1, :, o1] = s * (h[ax] - r), s2 * h[o1]
                E[:, :, o2] = (-h[o2] + r, h[o2] - r)
                f = np.zeros(3)
                f[ax], f[o1] = s, s2
                patch(w, E + c, f, place(cell, .5, fold(E[..., o2] / scale)), np.ones(3) * tint, np.zeros(4))


def mount_x(i):
    return (i - (MOUNTS - 1) / 2) * GAP


def things(far):
    """A strip of wall 2.4 m long. Its back lies at z 0."""
    w, m = Wood(), Wood()
    nx, nz = (62, 15) if far else (245, 57)
    X, Q = np.meshgrid(np.linspace(-LONG / 2 + .004, LONG / 2 - .004, nx), np.linspace(.004, HIGH - .004, nz))
    shade = np.full(X.shape, .99)
    noise = .006 * np.sin(Q * 70) * np.sin(X * 50)
    for i in range(MOUNTS):                                            # a darker rectangle where a planter kept the light off, and lime under it
        d = np.maximum(np.abs(X - mount_x(i)) - .170, np.abs(Q - (Z + .066)) - .074)
        shade -= .24 * step(.006, -.006, d)
        run = np.exp(-((X - mount_x(i) - .09 * math.sin(i * 2.1) - .004 * np.sin(Q * 60 + i)) / (.011 + .004 * (i % 2))) ** 2) * step(Z - .006, Z - .03, Q) * step(-.05 + .03 * (i % 3), .16, Q + noise)
        shade -= .22 * run
    tint = np.stack([shade * (1 + 0 * X), shade, shade * .992], -1)
    y = -.016
    patch(w, np.stack([X, 0 * X + y, Q], -1), np.array((0, -1, 0)), place(3, fold(X / .6 + .5), fold(Q / .6)), tint, np.zeros(4))
    for a, b, f in (((-LONG / 2, .0), (LONG / 2, .0), (0, 0, -1)), ((-LONG / 2, HIGH), (LONG / 2, HIGH), (0, 0, 1)), ((-LONG / 2, .0), (-LONG / 2, HIGH), (-1, 0, 0)), ((LONG / 2, .0), (LONG / 2, HIGH), (1, 0, 0))):
        f = np.array(f, float)
        for (o0, y0), (o1, y1) in (((-.004, y), (0, y + .004)), ((0, y + .004), (0, .0))):
            V = np.array([[(a[0], y0, a[1]), (b[0], y0, b[1])], [(a[0], y1, a[1]), (b[0], y1, b[1])]], float)
            V[0] += f * o0
            V[1] += f * o1
            V[:, 0] -= 0
            patch(w, V, f + np.array((0, -.3, 0)), place(3, fold(V[..., 0] / .6 + .5), fold(V[..., 2] / .6)), np.ones(3), np.zeros(4))
    sides = 5 if far else 12
    pz, py = Z + .215, y - .030                                        # the pipe, and a tap over each mount
    pipe(m, [(-LONG / 2 + .05, y + .002, pz), (-LONG / 2 + .05, py + .010, pz), (-LONG / 2 + .058, py + .002, pz), (-LONG / 2 + .070, py, pz), (LONG / 2 - .07, py, pz), (LONG / 2 - .058, py + .002, pz), (LONG / 2 - .05, py + .010, pz), (LONG / 2 - .05, y + .002, pz)], .0065, 5, np.ones(3), np.zeros(4), sides, long=.2)
    for i in range(MOUNTS):
        x = mount_x(i)
        for s in (-1, 1):                                              # two brackets: a plate with screws, an arm, an upturned end
            bx = x + s * .115
            slab(m, (bx - .014, y - .0035, Z - .045), (bx + .014, y - .0002, Z + .045), 5)
            bent = i == 1 and s > 0                                    # one was levered off and is bent
            arm = [(bx, y - .002, Z), (bx, y - .070, Z - .012 * bent), (bx, y - .128, Z - .040 * bent), (bx, y - .136, Z + .004 - .040 * bent), (bx, y - .138, Z + .022 - .038 * bent)]
            pipe(m, arm, .0042, 5, np.ones(3), np.zeros(4), sides, long=.2)
            if not far:
                for z in (-.032, .032):
                    t, h = np.arange(11) / 10 * 2 * math.pi, np.linspace(0, 1, 3)[:, None]
                    V = np.stack([bx + .0042 * np.sin(h * 1.57) * np.cos(t), y - .0034 - .0020 * np.cos(h * 1.57) + 0 * t, Z + z + .0042 * np.sin(h * 1.57) * np.sin(t)], -1)
                    patch(m, V, V - np.array((bx, y, Z + z)), place(5, .5, .5) + 0 * V[..., :2], np.ones(3) * .8, np.zeros(4))
        pipe(m, [(x, py, pz - .004), (x, py, pz - .030), (x, py, pz - .031), (x, py, pz - .046), (x, py, pz - .0465)], (.0045, .0045, .0075, .0075, .0005), 5, np.ones(3), np.zeros(4), sides, long=.2)
        c, turn = np.array((x, py - .016, pz - .020)), (0 if i != KEPT else 1.1)
        pipe(m, [(x, py - .003, pz - .020), (x, py - .016, pz - .020)], .0028, 5, np.ones(3), np.zeros(4), 4 if far else 7)
        d = np.array((math.cos(turn), 0, math.sin(turn))) * .017       # its handle: shut across, open along
        pipe(m, [c - d, c - d * .9, c + d * .9, c + d], (.001, .0042, .0042, .001), 7, np.ones(3), np.zeros(4), 4 if far else 8)
        if i != KEPT:                                                  # a cap
            pipe(m, [(x, py, pz - .046), (x, py, pz - .060), (x, py, pz - .0605)], (.0088, .0088, .0005), 7, np.ones(3), np.zeros(4), sides)
        elif not far:                                                  # lime on the one in use
            rng = np.random.default_rng(3)
            for _ in range(7):
                a, h = rng.uniform(0, 6.28), rng.uniform(.030, .050)
                p = np.array((x + .0068 * math.cos(a), py + .0068 * math.sin(a), pz - h))
                pipe(m, [p + (0, 0, .004), p, p - (0, 0, .004 + .006 * rng.random())], (.0008, .0026 + .0016 * rng.random(), .0006), 6, np.ones(3), np.zeros(4), 6)
    b, soil = Wood(), Wood()                                           # the planter: folded steel, older than the wall looks
    hx, hy, top, t = .165, .058, .115, .0022
    for sx, sy, a in ((0, -1, hx), (0, 1, hx), (-1, 0, hy), (1, 0, hy)):
        o, q = np.array((sx, sy, 0.)), np.array((-sy, sx, 0.))
        reach = hy if sy else hx
        for off, z0, z1, f in ((reach, 0, top, 1), (reach - t, .070, top, -1)):
            g = np.linspace(-1, 1, 3)
            V = np.array([[o * off + q * (a - (t if f < 0 else 0)) * k + (0, 0, z) for k in g] for z in (z0, z1)])
            patch(b, V, o * f, place(5, fold((V @ q) / .4 + .5), fold(V[..., 2] / .4)), np.ones(3) * (.96 if f > 0 else .7), np.zeros(4))
        for (r1, z1), (r2, z2) in (((reach - t, top), (reach + .006, top + .0015)), ((reach + .006, top + .0015), (reach + .0075, top)), ((reach + .0075, top), (reach + .0075, top - .009)), ((reach + .0075, top - .009), (reach + .0062, top - .009)), ((reach + .0062, top - .009), (reach, top - .004))):      # its rim is folded over
            V = np.array([[o * r + q * (a + r - reach) * k + (0, 0, z) for k in (-1, 1)] for r, z in ((r1, z1), (r2, z2))])
            patch(b, V, o * (z1 - z2 + 1e-5) + np.array((0, 0, 1)) * (r2 - r1), place(5, fold((V @ q) / .4 + .5), .5), np.ones(3), np.zeros(4))
    V = np.array([[(x, y, 0) for x in (-hx, hx)] for y in (-hy, hy)], float)
    patch(b, V, np.array((0, 0, -1)), place(5, V[..., 0] + .5, V[..., 1] + .5), np.ones(3) * .7, np.zeros(4))
    nx, ny = (9, 5) if far else (41, 17)
    X, Y = np.meshgrid(np.linspace(-hx + t + .0006, hx - t - .0006, nx), np.linspace(-hy + t + .0006, hy - t - .0006, ny))
    H = .100 + .0020 * np.sin(X * 190 + Y * 90) * np.sin(Y * 230 - X * 60) + .0012 * np.sin(X * 410) * np.cos(Y * 380)
    patch(soil, np.stack([X, Y, H], -1), np.array((0, 0, 1)), place(2, fold(X / .12 + .5), fold(Y / .12 + .5)), np.ones(3), np.zeros(4))
    at = mount_x(KEPT)
    return {"fixings_wall": ([("Panel", w, 0, None), ("Metal", m, 0, None)], {"Stand_fixings_wall": (at, y - .068, Z + .0045)}), "fixings_planter": ([("Body", b, 0, None), ("Clay", soil, 0, None)], {"Soil_fixings_planter": .100})}


if __name__ == "__main__":
    paint()
    write("paleward", ["paleward_row"], kinds.STATES, grow, things, step=(1.6, .5))
