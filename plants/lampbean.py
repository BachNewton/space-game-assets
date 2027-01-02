"""The bean that is raised under lamps.  python lampbean.py

It comes from a world of ice, and has known nothing but lamps for longer than anybody can say. Each leaf grows until it touches the next, so that a bed closes into one level roof and no light falls past it; the beans hang in the shade below.
No lamp, no roof: within days new stalks grow long and pale and each leans its own way. `_unlit` is such a bed. So everybody who walks along the shelves sees whose lamp was turned off first.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, fold, lid, patch, pipe, place, rooms, trough, write

STATES = ("fresh", "unlit", "thirsty", "dead")
SOIL, HIGH, DEEP = .088, .105, .21                                      # of the tray: its soil, its rim, its depth


def paint():
    s = Sheet("lampbean")
    u, v = s.u, s.v                                                    # of a leaf: u round its stalk, v from there to its edge
    big, mid, fine = fbm(u, v, 3, 3, 4, 3501), fbm(u, v, 12, 12, 4, 3502), fbm(u, v, 90, 90, 3, 3503)
    main = np.abs(((u * 7 + .10 * mid * v) % 1) - .5) * 2              # seven veins that fork
    fork = np.abs(((u * 7 + (.25 + .0 * u) * np.clip(v - .35, 0, 1) * np.sign(((u * 7) % 1) - .5) * 1.1) % 1) - .5) * 2
    vein = np.maximum(step(.07, .01, (1 - main) * (.25 + v)), .8 * step(.10, .02, np.abs(fork - .55) * (.3 + v)) * step(.3, .45, v))
    d1, d2, g = cells(u, v, 60, 16, 3510)
    net = step(.10, .0, d2 - d1)
    for cell, base, vc, edge in ((0, (.030, .056, .026), (.120, .135, .070), (.085, .032, .030)), (1, (.085, .048, .058), (.150, .105, .095), (.115, .050, .05)), (4, (.155, .105, .055), (.10, .065, .035), (.085, .05, .03)), (6, (.300, .290, .130), (.40, .37, .22), (.34, .26, .15))):
        C = np.float32(base) * (1 + .22 * big + .22 * mid + .30 * (g - .5))[..., None]
        C = mix(C, vc, np.maximum(.75 * vein, .22 * net))
        C = mix(C, edge, .75 * step(.93, .99, v + .015 * mid))
        if cell == 4:
            C = mix(C, (.06, .04, .025), .6 * step(.1, .6, mid + .4 * big))
        s.put(cell, C, -.00030 * vein * (1 if cell != 1 else -1.6) - .00010 * net + .00008 * mid, .40 + .12 * mid + .25 * (cell in (1, 4)), .05)
    C = mix(np.broadcast_to(np.float32((.330, .300, .185)), (*u.shape, 3)), (.160, .045, .040), .80 * step(.1, .5, fbm(u, v, 9, 15, 3, 3520) + .25 * np.cos(u * 2 * math.pi)))
    s.put(2, C * (1 + .14 * mid + .1 * fine)[..., None], .00012 * mid, .42 + .1 * mid, .04)
    line = fbm(u, v, 24, 4, 3, 3530)
    s.put(3, mix(np.float32((.130, .135, .075)) * (1 + .25 * line)[..., None], (.120, .045, .040), .55 * step(-.1, .6, mid)), .00015 * line, .48, .03)
    crumb = fbm(u, v, 40, 40, 4, 3540)
    s.put(5, np.float32((.034, .028, .024)) * (1 + .7 * crumb + .4 * fine)[..., None], .0030 * crumb + .0006 * fine, .95, .20)
    worn = step(.35, .75, fbm(u, v, 7, 7, 4, 3550))
    s.put(7, mix(np.float32((.105, .108, .105)) * (1 + .10 * mid)[..., None], (.19, .185, .175), .6 * worn), -.00008 * worn + .00002 * fine, .55 - .12 * worn, .20)
    s.save()


def grow(name, state, far):
    q, w = kinds.SHAPES[name], Wood()
    rng, luck = np.random.default_rng(31), np.random.default_rng(32)
    dark, dry, slack = state == "unlit", state == "dead", {"thirsty": .55, "dead": 1.}.get(state, 0.)
    L, D = q["long"] / 2 - .012, DEEP / 2 + .012
    d = .047                                                           # the roof: leaves in rough rows, set between each other
    X = np.array([((i + .5 * (j % 2)) * d, j * d * .87) for i in range(-9, 10) for j in range(-3, 4)]) + rng.normal(0, .0062, (133, 2))
    X = X[(np.abs(X[:, 0]) < L) & (np.abs(X[:, 1]) < D)]
    K = 9 if far else 24
    an, reach = rooms(X, .033, .0006, K, .0032)
    home = np.array([x for x, _ in q["plants"]])
    for x0 in home:                                                    # a swollen foot, half out of the soil
        t = np.linspace(0, 1, 4 if far else 9)
        P = np.stack([x0 + .004 * np.sin(t * 5), .003 * np.sin(t * 4 + x0 * 30), -.012 + .052 * t], 1)
        pipe(w, P, (.0115 - .0065 * t ** .8 + .0035 * np.exp(-((t - .35) / .18) ** 2)) * (1 - .15 * slack), 4 if dry else 3, np.ones(3) * .85, np.zeros(4), 5 if far else 10)
    hang = []
    for i, x in enumerate(X):
        e, z = rng.normal(size=5), luck.random(6)
        if dry and z[0] < .42 or dark and z[0] < .30:
            continue
        k = int(np.abs(home - x[0]).argmin())
        x0 = home[k]
        r2 = (x[0] / (L + .02)) ** 2 * .35 + (x[1] / D) ** 2
        top = np.array((x[0], x[1], .172 - .016 * r2 + .0016 * e[0]))
        R = reach[i] * (1 + .006 * np.sin(an * 9 + i)) * np.cos(0)
        if dark:                                                       # no light: long, pale, small, and each its own way
            out = np.array((x[0] - x0, x[1], 0)) * .9 + np.array((e[1], e[2], 0)) * .030
            top, R = np.array((x0, 0, 0)) + out + (0, 0, .225 + .030 * e[3]), R * (.42 + .22 * z[1])
        top = top - np.array((0, 0, .050 * slack + .060 * slack * z[1])) + np.array((top[0] - x0, top[1], 0)) * (-.10 * slack)
        foot = np.array((x0 + .004 * e[3], .004 * e[4], .032))
        t = np.linspace(0, 1, 5 if far else 10)[:, None]
        a = foot + (top - foot) * (.30, .30, .55) if not dark else foot + (top - foot) * (.15, .15, .70)      # first up, then out: the stalks leave room for the beans
        P = (1 - t) ** 2 * foot + 2 * t * (1 - t) * a + t ** 2 * top
        if slack:
            P[:, 2] += .030 * slack * np.sin(math.pi * t[:, 0]) ** 2
        phase = (k * .37 + i * .013) % 1
        W = np.c_[.35 * t[:, 0] ** 2, .25 * t[:, 0], 0 * t[:, 0] + phase, 0 * t[:, 0]]
        pipe(w, P, (.0021 - .0009 * t[:, 0]) * (.72 if dark else 1), 4 if dry else 3, np.ones(3) * ((1, 1, 1) if not dark else (1, 1, .9)) * (.9 if not dark else 1), W, 3 if far else 6)
        tilt = np.array((.035 * e[1] + .10 * x[0] / L, .035 * e[2] + .10 * x[1] / D, 1.)) if not dark else np.array((.45 * e[1], .45 * e[2], 1.))
        if slack:                                                      # a thirsty leaf hangs from its stalk like a cloth
            o = np.array((top[0] - x0, top[1] + .004, 0))
            tilt = tilt + o / (np.linalg.norm(o) + 1e-9) * 1.1 * slack * (.6 + .8 * z[2])
        n = norm(tilt)
        sx = norm(np.cross((0, 1., 0), n))
        sy = np.cross(n, sx)
        rows = np.array([0, .6, 1]) if far else np.array([0, .28, .58, .84, 1])
        fall = (.10 + .04 * e[0]) * (rows ** 1.5) * (1 if not dark else -.5) - slack * 1.15 * rows ** 1.6
        rr = rows * (1 - .28 * slack * rows)
        ruf = .035 * np.sin(an * 3 + z[3] * 6) * rows[:, None] ** 2 + slack * .22 * np.sin(an * 4 + z[4] * 6) * rows[:, None] ** 2
        V = top + ((rr[:, None] * R) * np.cos(an))[..., None] * sx + ((rr[:, None] * R) * np.sin(an))[..., None] * sy + ((fall[:, None] + ruf) * R.mean() + .0024 * (1 - rows[:, None]) ** 3 * -1)[..., None] * n
        V = np.concatenate([V, V[:, :1]], 1)
        u, v = (np.arange(K + 1) / K)[None] * 1. + 0 * rows[:, None], rows[:, None] * .97 + .015
        tint = np.ones(3) * (.76 + .24 * z[5]) * ((1, .95, .80) if state == "thirsty" else (1, 1, 1))
        N = patch(w, V, n, place(4 if dry else 6 if dark else 0, u, v), tint, W[-1] * (1, 1, 1, 0), rows[:, None] * .8)
        if not far:
            m0 = len(w.N)
            patch(w, V - n * (.00045 * np.sin(math.pi * (.15 + .8 * rows)))[:, None, None], -n, place(4 if dry else 6 if dark else 1, u, v), tint * .9, W[-1] * (1, 1, 1, 0), rows[:, None] * .8)
            if dark:                                                   # so thin that the light of the room comes through
                w.N[m0] = norm(w.N[m0] * .35 + np.float32((0, -.35, .8)))
        hang.append((P, k, phase, i))
    per = {k: n for k, (_, n) in enumerate(q["plants"])}
    for P, k, phase, i in sorted(hang, key=lambda h: (h[0][-1][1], h[3])):      # beans: they hang below the roof, most of them where a hand reaches them
        if per[k] <= 0 or i % 3 == 1 and not far:
            continue
        per[k] -= 1
        e, z = luck.normal(size=4), luck.random(3)
        if dark and z[0] < .5 or dry and z[0] < .35:
            continue
        j = len(P) * 3 // 5
        a = P[j]
        long = (.078 + .016 * e[0]) * (.55 if dark else 1)
        t = np.linspace(0, 1, 7 if far else 42)
        out = norm(np.array((.35 * e[1], a[1] + .020 * np.sign(a[1] + 1e-6), 0)) + 1e-9)
        Q = a + np.stack([out[0] * .016 * np.sin(t * 1.7) + .0035 * np.sin(t * 7 + e[2]) * t, out[1] * .016 * np.sin(t * 1.7) + .0035 * np.cos(t * 7 + e[2]) * t, .004 * np.sin(t * 8) * (t < .2) - long * t ** 1.15], 1)
        beans = 5
        body = np.clip((t - .14) / .10, 0, 1) * np.clip((1 - t) / .08, 0, 1) ** .6
        R = .0011 + body * (.0047 + .0010 * np.cos((t - .20) / .74 * beans * 2 * math.pi + math.pi) * (1 - .0 * t)) * (.62 if dark or dry else 1)
        R[-1] = .0003
        pipe(w, Q, R, 4 if dry else 2, np.ones(3) * (.82 + .18 * z[1]), np.array((.15, .25, phase, .2)), 4 if far else 9, long=.05)
    return w


def things(far):
    w, s = Wood(), Wood()
    ring = trough(w, .58, DEEP, .014, [(-.010, 0), (-.0085, .0015), (-.002, HIGH - .012), (.0035, HIGH - .011), (.0042, HIGH - .009), (.0042, HIGH - .001), (.0032, HIGH), (-.0040, HIGH), (-.0046, HIGH - .001), (-.0056, SOIL - .006)], 7)
    lid(w, ring, .0, 7, grow=-.010, up=-1)
    nx, ny = (13, 6) if far else (59, 23)
    X, Y = np.meshgrid(np.linspace(-1, 1, nx) * (.29 - .0058), np.linspace(-1, 1, ny) * (DEEP / 2 - .0058))
    X, Y = np.where(np.abs(X) > .283, np.sign(X) * .2842, X), Y
    Z = SOIL + .0022 * np.sin(X * 61 + 2 * np.sin(Y * 50)) * np.cos(Y * 70 + X * 20) + .0012 * np.sin(X * 210) * np.sin(Y * 190) - .003 * np.clip((np.abs(Y) - .085) / .015, 0, 1)
    for x0, _ in kinds.SHAPES["lampbean_row"]["plants"]:
        Z = Z + .006 * np.exp(-((X - x0) ** 2 + Y ** 2) / .028 ** 2)
    patch(s, np.stack([X, Y, Z], -1), np.array((0, 0, 1)), place(5, fold(X / .2 + .5), fold(Y / .2 + .5)), np.ones(3), np.zeros(4))
    return {"lampbean_tray": ([("Body", w, 0, None), ("Earth", s, 0, None)], {"Soil_lampbean_tray": SOIL})}


if __name__ == "__main__":
    paint()
    write("lampbean", ["lampbean_row", "lampbean_single"], STATES, grow, things, step=(.8, .4))
