"""The leaf that a twelve has kept.  python dryleaf.py

One leaf of some tree on some world, with twelve leaflets on one stalk. Somebody picked it up during a landing, and it was not on any list. Since then a leaflet has been broken off for each who went elsewhere, so that the rest is kept by those who remain. `dryleaf_kept` has five; its stalk is dark and smooth from fingers.
`dryleaf_whole` is how it lay on the ground. `dryleaf_piece` is what each of them carries.
"""
import math

import numpy as np

from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, blade, pipe, place, write

LEFT = (1, 4, 5, 8, 11)                                                # the leaflets that are still there


def paint():
    s = Sheet("dryleaf")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 4201), fbm(u, v, 12, 12, 4, 4202), fbm(u, v, 90, 90, 3, 4203)
    x = 2 * u - 1
    ax = np.abs(x)
    shape = np.sin(math.pi * np.clip(v, 0, 1) ** .78) ** .80 * .93
    d1, d2, g = cells(u, v, 34, 46, 4210)
    for cell, seed, kept, back in ((0, 0, 0, 0), (1, 1, 0, 1), (4, 2, 1, 0), (5, 3, 1, 1)):      # as it fell, and as it is after years of hands; front and back
        tooth = .030 * (((v * 17) % 1) ** 1.5) * (1 - .8 * kept)
        edge = shape * (1 - tooth) + .03 * shape * fbm(0 * u + .5, v, 1, 22, 3, 4220 + seed // 2) - .05 * kept * shape
        k = v * 9 - ax * 2.0 - .25 * ax ** 2                           # ribs to both sides, each with its branches
        rib = step(.085, .02, np.abs(((k + .06 * mid) % 1) - .5)) * step(.01, .06, edge - ax)
        net = step(.12, .0, d2 - d1)
        main = step(.045, .015, ax)
        C = mix(np.float32((.255, .160, .082)), (.165, .088, .046), step(-.3, .6, big + .5 * mid)) if not kept else mix(np.float32((.185, .112, .060)), (.120, .070, .042), step(-.3, .6, big + .5 * mid))
        C = C * (1 + .12 * fine)[..., None] * (1.18 if back else 1)
        C = mix(C, (.300, .215, .125), (.60 if back else .42) * np.maximum(np.maximum(rib, main), .40 * net))
        C = mix(C, (.070, .045, .030), .7 * step(.55, .75, fbm(u, v, 9, 9, 3, 4230 + seed // 2)) * (1 - .3 * kept))
        A = (ax < edge) & (v > .004)
        A &= ~((fbm(u, v, 7, 7, 3, 4240 + seed // 2) > (.66 if kept else .74)) & (rib + main < .3))      # holes between the ribs
        if kept:
            C = mix(C, (.045, .030, .022), .6 * step(.10, .0, edge - ax))
        s.put(cell, C, (.00016 * np.maximum(rib, 1.5 * main) + .00005 * net) * (1 if back else -1) + .00005 * mid, (.62 if not kept else .38) + .08 * mid, .05, A)
    line = fbm(u, v, 24, 5, 3, 4250)
    s.put(3, np.float32((.150, .095, .055)) * (1 + .3 * line)[..., None], .0001 * line, .6, .02)
    s.put(7, np.float32((.062, .038, .026)) * (1 + .2 * line)[..., None], .00003 * line, .28, .02)        # polished by fingers
    s.save()


def leaflet(w, foot, way, up, long, wide, kept, far, rng):
    """One leaflet: dried, and so curled along its length and across it."""
    e = rng.normal(size=5)
    n = 4 if far else 15
    t = np.linspace(0, 1, n)
    curl = (.55 + .18 * e[0]) * (.35 if kept else 1)
    an = curl * (t * 1.5 - .45) + .10 * np.sin(t * 8 + e[1]) * (1 - .5 * kept)
    side = norm(np.cross(up, way))
    d = way * np.cos(an)[:, None] + up * np.sin(an)[:, None] + side * (.10 * np.sin(t * 3 + e[2]))[:, None]
    P = np.r_[[foot], foot + np.cumsum((d[1:] + d[:-1]) / 2, 0) * long / (n - 1)]
    cup = (.30 + .10 * e[3]) * (.45 if kept else 1) * (1 + .7 * t)
    wave = .09 * np.sin(t * 9 + e[4]) * (.5 if kept else 1)
    blade(w, P, wide, side, (4, 5) if kept else (0, 1), np.ones(3) * (.88 + .12 * rng.random()), np.zeros(4), 0., cup=cup, wave=wave, cols=3 if far else 9, skins=1 if far else 2, thick=.00022)


def things(far):
    out = {}
    for name, kept in (("whole", 0), ("kept", 1)):
        w, rng = Wood(), np.random.default_rng(81)
        L, n = .150, 6 if far else 33
        t = np.linspace(0, 1, n)
        line = lambda t: np.stack([.006 * np.sin(np.asarray(t) * 3.1), L * (np.asarray(t) - .5), .0125 + .0045 * np.sin(np.asarray(t) * 4.2 + .6)], -1)     # noqa: E731
        foot = .0011 * np.exp(-t / .05)
        t, foot = np.r_[0, 0, t[1:]], np.r_[0, foot[0], foot[1:]]                # the foot is closed
        P = line(t)
        P[0] -= (P[2] - P[1]) * .02
        pipe(w, P, np.where(np.arange(len(t)) == 0, .0004, .00135 - .0007 * t + foot), 7 if kept else 3, np.ones(3), np.zeros(4), 4 if far else 8, long=.06)
        for i in range(12):                                            # eleven in pairs that are a little apart, and one at the end
            s = (-1 if i % 2 else 1) if i < 11 else 0
            z = .24 + .068 * i if i < 11 else 1.
            p = line(z)
            fwd = norm(line(z) - line(z - .02))
            way = norm(np.array((s, 0, 0)) * (1.0 - .25 * z) + fwd * (.55 + .5 * (i == 11)) + np.array((0, 0, -.10)))
            long, state = (.066 - .018 * abs(z - .55)) * (1 + .05 * math.sin(i * 2.)), rng.bit_generator.state
            a, b = p, p + way * .0045
            if kept and i not in LEFT:                                 # a torn stub
                pipe(w, [a, a + way * .0022, a + way * .0029], (.0009, .0007, .0003), 7, np.ones(3), np.zeros(4), 3 if far else 6)
            else:
                pipe(w, [a, b], (.0008, .0006), 7 if kept else 3, np.ones(3), np.zeros(4), 3 if far else 6)
                up = norm(np.array((.10 * s, 0, 1.)))
                leaflet(w, b - way * .0004, way, norm(up - way * (up @ way)), long, long * .245, kept, far, np.random.default_rng(200 + i))
        V = np.concatenate([a[:, 2] for a in w.V])
        for a in w.V:
            a[:, 2] -= V.min() - .0002
        out[f"dryleaf_{name}"] = ([("Leaf", w, 0, None)], {})
    w = Wood()
    pipe(w, [(0, -.034, .003), (0, -.030, .0032)], (.0008, .0006), 7, np.ones(3), np.zeros(4), 3 if far else 6)
    leaflet(w, np.array((0, -.0305, .0032)), np.array((0, 1., 0)), np.array((0, 0, 1.)), .062, .0150, 1, far, np.random.default_rng(208))
    z = min(a[:, 2].min() for a in w.V)
    for a in w.V:
        a[:, 2] -= z - .0002
    out["dryleaf_piece"] = ([("Leaf", w, 0, None)], {})
    return out


if __name__ == "__main__":
    paint()
    write("dryleaf", [], [], None, things, step=(.3, .3))
