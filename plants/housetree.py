"""The perfect tree of a trading house.  python housetree.py

Its leaves lie on each other like the tiles of a roof, in domes one above the other, and carry every drop outward. Under the rim hang the flowers, and each of them lets a clear drop swell and fall all day long. It needs many times the water of other trees, and that is what it is for: it shows what the House can afford to waste.
`housetree_hall` is the one that visitors see. `housetree_retired` is its twin from the month before, which waits at the service lift: the same boughs, a few turned leaves, a few flowers less. Nothing is wrong with it.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, blade, bow, patch, pipe, place, write

TIERS = ((1.42, .98, 9), (1.98, .80, 8), (2.45, .59, 7), (2.83, .36, 5))    # height of the rim, radius, boughs
RISE = .30                                                             # how high a dome is, as a share of its radius


def paint():
    s = Sheet("housetree")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3801), fbm(u, v, 12, 12, 4, 3802), fbm(u, v, 90, 90, 3, 3803)
    x = np.abs(2 * u - 1)
    edge = np.clip(np.minimum(np.clip(v * 7, 0, 1) ** .5, np.clip((1 - v) / .42, 0, 1) ** .62), 0, 1) * .97
    comb = np.abs(((v * 15 - x * 3.2) % 1) - .5) * 2                   # veins lead outward and down, each to a notch at the edge
    for cell, top, line, rim in ((0, (.022, .038, .036), (.060, .080, .062), (.170, .110, .045)), (1, (.235, .165, .075), (.330, .245, .125), (.28, .17, .07)), (4, (.200, .120, .040), (.105, .060, .028), (.12, .07, .03)), (5, (.300, .190, .055), (.19, .115, .045), (.20, .10, .04))):
        C = np.float32(top) * (1 + .16 * big + .12 * mid)[..., None]
        vein = step(.16, .02, (1 - comb) * .5)
        C = mix(mix(C, line, .55 * vein), line, step(.07, .03, x))
        C = mix(C, rim, .85 * step(.085, .03, edge - x))
        if cell == 5:
            C = mix(C, (.060, .070, .040), .75 * step(.1, .7, .5 - x + .5 * mid))       # a leaf that turns: still dark along its middle
        s.put(cell, C, -.00012 * vein - .0005 * step(.06, .0, x) * (1 if cell != 1 else -1) + .00003 * mid, (.20 if cell == 0 else .42) + .08 * mid, .05, (x < edge) & (v > .004))
    ray = np.abs(np.sin(u * 3 * math.pi))                              # a flower: three long lips, closed, v from its stalk to its point
    C = mix(np.broadcast_to(np.float32((.300, .150, .060)), (*u.shape, 3)), (.700, .600, .470), step(.05, .60, v))
    C = mix(C, (.560, .165, .130), .60 * step(.82, 1, v) + .55 * step(.10, .0, ray) * step(.1, .4, v))
    s.put(2, C * (1 + .07 * mid)[..., None], .00022 * ray, .34 + .06 * mid, .05)
    d1, d2, g = cells(u, v, 4, 34, 3810)
    C = np.float32((.330, .245, .165)) * (1 + .12 * big + .10 * mid + .05 * fine)[..., None]
    C = mix(C, (.180, .120, .075), .65 * step(.07, .0, np.abs(((v * 9 + .04 * mid) % 1) - .5) * .5))      # rings where older boughs were taken off, polished since
    s.put(3, C, .00015 * mid, .30 + .10 * mid, .16)
    s.put(6, np.float32((.55, .56, .55)) + 0 * u[..., None], 0 * u, .05 + 0 * u, .01)        # a drop
    s.put(7, mix(C * .55, (.16, .13, .10), .6 + 0 * u), .0005 * mid, .8, .16)
    s.save()


def grow(name, state, far):
    old, dry, slack = name.endswith("retired"), state == "dead", {"thirsty": .6, "dead": .9}.get(state, 0.)
    rng, w, luck = np.random.default_rng(41), Wood(), np.random.default_rng(42)
    wood = 7 if dry else 3
    top = TIERS[-1][0] + TIERS[-1][1] * RISE + .05
    K, n = (7, 8) if far else (29, 40)                                 # the stem: seven flutes that wind once round it
    z = np.linspace(-.03, top, n)
    an = np.arange(K) / (K - 1) * 2 * math.pi
    R = .058 * (1 - z / (top + .55)) + .050 * np.exp(-np.maximum(z, 0) / .075)
    for zt, rt, _ in TIERS:                                            # it swells where boughs leave it
        R = R + .022 * rt * np.exp(-((z - zt + .36 * rt) / .065) ** 2)
    flute = 1 + (.10 + .10 * np.exp(-np.maximum(z, 0) / .15))[:, None] * np.cos(7 * (an[None] + z[:, None] * 2.1)) * (0 if far else 1)
    Q = np.stack([np.cos(an), np.sin(an), 0 * an], -1)[None] * (R[:, None] * flute)[..., None] + np.stack([0 * z, 0 * z, z], -1)[:, None]
    wind = np.stack([.25 * (z / top).clip(0) ** 2, 0 * z, 0 * z, 0 * z], 1)
    patch(w, Q, Q - np.stack([0 * z, 0 * z, z], -1)[:, None], place(wood, an[None] / (2 * math.pi), z[:, None] / top * .97 + .02), np.ones(3), wind[:, None])
    litter = []
    for T, (zt, rt, boughs) in enumerate(TIERS):
        rise = RISE * rt
        sink = lambda a, T=T: .10 * np.exp(-((a - 2.2 - 1.9 * T + math.pi) % (2 * math.pi) - math.pi) ** 2 / .22) * (T in (0, 2)) * old      # one bough of the twin has given way a little     # noqa: E731
        dome = lambda r, a, T=T, rise=rise, rt=rt, zt=zt: zt + rise * (1 - np.clip(r / rt, 0, 1.2) ** 2.3) - (sink(a) + slack * .16) * (r / rt) ** 2     # noqa: E731
        for b in range(boughs):                                        # boughs: up and out under the leaves, each dividing once
            a = (b + .5 * (T % 2)) / boughs * 2 * math.pi
            o = np.array((math.cos(a), math.sin(a), 0))
            r0 = rt * .46
            A = o * .02 + (0, 0, zt - .34 * rt)
            M = o * r0 + (0, 0, dome(r0, a) - .040 - .085 * slack)
            m = 4 if far else 9
            P = bow(A, M, o * r0 * .62 + (0, 0, zt + rise * .50 - .10 * slack), m)
            g = np.linspace(0, 1, m)
            wd = np.array((.25 * (zt / top) ** 2, .15, b / boughs, 0))
            pipe(w, P, rt * (.0215 - .0085 * g) + .002, wood, np.ones(3), wd, 4 if far else 8, long=.3)
            for s in (-1, 1):
                a2 = a + s * math.pi / boughs * .52
                o2 = np.array((math.cos(a2), math.sin(a2), 0))
                E = o2 * rt * .93 + (0, 0, dome(rt * .93, a2) - .020 - .085 * slack)
                m2 = 3 if far else 8
                pipe(w, bow(M, E, M + (o * .6 + o2 * .4) * rt * .24 + (0, 0, .018), m2), rt * np.linspace(.0125, .0035, m2) + .0012, wood, np.ones(3), wd, 3 if far else 6, long=.3)
        long, gap = (.128, .060) if not far else (.185, .100)
        wide = .0262 if not far else .046
        ring = 0
        r = rt
        while r > .035:                                                # leaves: each ring covers the feet of the one below it
            count = max(5, round(2 * math.pi * r / (wide * 1.42)))
            for i in range(count):
                k, e = luck.random(5), rng.normal(size=5)
                a = (i + .5 * (ring % 2) + .05 * e[0]) / count * 2 * math.pi
                o, q = np.array((math.cos(a), math.sin(a), 0)), np.array((-math.sin(a), math.cos(a), 0))
                lost = k[0] < (.55 if dry else .05 if state == "thirsty" else 0) + old * .035
                turned = old and k[1] < .05 + .45 * np.exp(-((a - 2.2 - 1.9 * T + math.pi) % (2 * math.pi) - math.pi) ** 2 / .05) * (T in (0, 2))
                if lost:
                    if not far or k[2] < .5:
                        litter.append((k, e, turned or dry))
                    continue
                r0 = max(r - long * .80, .012)
                lift = .010 + .0025 * (i % 3)
                m = 3 if far else 4
                g = np.linspace(0, 1, m)
                rr = r0 + g * long
                zz = np.array([dome(x, a) for x in rr]) + lift * (.3 + 1.0 * g) + .010 * np.sin(math.pi * g)
                P = o * rr[:, None] + np.stack([0 * g, 0 * g, zz], 1)
                if slack:                                              # they fold down against the boughs
                    P = P - np.array((0, 0, 1)) * (long * (.55 + .5 * k[3]) * slack * g ** 1.6)[:, None] - o * (long * .35 * slack * g ** 2)[:, None]
                P = P + q * (.004 * e[1] * g[:, None])
                c = (4, 4) if dry else (5, 5) if turned else (0, 1)
                wd = np.array((.25 * (zt / top) ** 2, .22 * r / rt, (a / 6.28 + .3 * T) % 1, 0))
                blade(w, P, wide * (1 - .35 * slack), q + .10 * e[2] * np.array((0, 0, 1.)), c, np.ones(3) * (.80 + .20 * k[4]) * ((1, .92, .76) if state == "thirsty" else (1, 1, 1)), wd, .6, cup=-.16 + .8 * slack, cols=3, skins=1 if far else 2)
            r -= gap
            ring += 1
        bells = round(2 * math.pi * rt * .93 / .088)
        for i in range(bells):                                         # flowers, at even distances below the rim
            k, e = luck.random(4), rng.normal(size=4)
            if k[0] < (.8 if dry else .25 if state == "thirsty" else 0) + .30 * old:
                continue
            a = i / bells * 2 * math.pi + .012 * e[0]
            o = np.array((math.cos(a), math.sin(a), 0))
            A = o * rt * .915 + (0, 0, dome(rt * .915, a) - .014 - .085 * slack)
            drop = (.055, .135, .090, .170)[i % 4] * (1 + .03 * e[1])
            B = A - np.array((0, 0, drop)) + o * .010
            wd = np.array((.25 * (zt / top) ** 2, .45, (a / 6.28 + .3 * T) % 1, 0))
            pipe(w, bow(A, B, A + o * .016 - (0, 0, drop * .4), 3 if far else 5), .0013, wood, np.ones(3), wd, 3)
            g = np.linspace(0, 1, 4 if far else 8)
            K2 = 4 if far else 10
            t = np.arange(K2) / (K2 - 1) * 2 * math.pi
            size = .070 * (1 - .35 * slack) * (1 + .03 * e[2])
            fat = size * np.interp(g, [0, .10, .30, .55, .80, .94, 1], [.03, .075, .125, .150, .095, .045, .035])
            V = B + (fat[:, None] * (1 + .16 * np.cos(3 * t)[None] * np.sin(math.pi * g)[:, None]))[..., None] * np.stack([np.cos(t), np.sin(t), 0 * t], -1)[None] - (g * size)[:, None, None] * np.array((0, 0, 1.))
            tint = np.ones(3) * ((.62, .46, .34) if slack or old and k[1] < .35 else (1, 1, 1))
            wd = wd + (0, .2, 0, 0)
            N = V - V[:, :-1].mean(1, keepdims=True)
            patch(w, V, N + 1e-9, place(2, t[None] / (2 * math.pi), g[:, None]), tint, wd, .2)
            if not far:
                if not slack and i % 2:                                # the drop that it lets fall
                    c, rad = B - np.array((0, 0, size * 1.05)), .0036 + .0020 * k[2]
                    h = np.linspace(0, math.pi, 5)
                    t = np.arange(8) / 7 * 2 * math.pi
                    V = c + rad * np.stack([np.sin(h)[:, None] * np.cos(t), np.sin(h)[:, None] * np.sin(t), np.cos(h)[:, None] * (1 + .5 * (h < 1.2))[:, None] + 0 * t[None]], -1)
                    patch(w, V, V - c, place(6, t[None] / 6.3, h[:, None] / 3.15), np.ones(3), wd)
    for n, (k, e, brown) in enumerate(litter):                         # what has fallen, and nobody has swept up here
        if n % (4 if dry else 1) or not (old or dry):
            continue
        r, a, t = .16 + .95 * k[2] ** .6, k[3] * 6.28, k[4] * 6.28
        c, d = np.array((r * math.cos(a), r * math.sin(a), .0035 + .0016 * (n % 5))), np.array((math.cos(t), math.sin(t), 0))
        g = np.linspace(-.5, .5, 3 if far else 4)
        blade(w, c + d * g[:, None] * .112 + np.stack([0 * g, 0 * g, .030 * (.3 + k[0]) * g ** 2 * 4], 1), .0215, np.array((-d[1], d[0], .06 * e[1])), ((5, 5) if not dry and n % 3 else (4, 4)) if brown or n % 2 else (0, 1), np.ones(3) * .9, np.zeros(4), 0., cup=.22, cols=3, skins=1 if far else 2)
    return w


if __name__ == "__main__":
    paint()
    write("housetree", ["housetree_hall", "housetree_retired"], kinds.STATES, grow, step=(2.6, 2.6), stems={k: [(0, 0, .085, 0, 1.3)] for k in ("housetree_hall", "housetree_retired")})
