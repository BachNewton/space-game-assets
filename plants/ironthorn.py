"""The thorn that draws iron, and the beam that carries twelve oaths.  python ironthorn.py

Iron thorn grows on slag and black sand. Its leaves are blades that stand with their edges to the sun, and the iron that the roots can't keep out ends up in them. So they are hard enough to be driven into wood, and they rust like a tool. Without water the blades close against the stem.
The Brannoc take nothing living into space. What they bring is a bough that has died at home, held in a ring, and a beam from an old hall. Each hearth that swore drove one thorn into it. Eleven stand close together. Further along there is a twelfth hole, bored and never used, and its rim is worn smooth by fingers.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, blade, fold, patch, pipe, place, write


def paint():
    s = Sheet("ironthorn")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3901), fbm(u, v, 12, 12, 4, 3902), fbm(u, v, 90, 90, 3, 3903)
    x = np.abs(2 * u - 1)
    edge = np.clip(np.minimum((v * 5 + .25), (1 - v) * 1.25) + .0, 0, 1) ** .85 * (.93 + .035 * fbm(0 * u + .5, v, 1, 30, 2, 3910)) * step(1.0, .985, v)
    nerve = np.abs(((x * 4.5 + .08 * mid) % 1) - .5) * 2
    for cell, rust in ((0, .0), (4, 1.)):                              # a blade: blue-black and hard, rusting from its foot and its edges
        r = np.clip(step(.30, .0, v + .15 * mid) * .8 + step(.11, .0, edge - x + .05 * mid) * .75 + rust * step(-.5, .5, mid + big) + rust * .4, 0, 1)
        C = mix(np.float32((.048, .054, .058)) * (1 + .25 * big + .2 * mid)[..., None], np.float32((.135, .052, .024)) * (1 + .45 * mid + .35 * fine)[..., None], r)
        C = mix(C, (.150, .158, .160), .55 * step(.06, .0, edge - x) * (1 - r))
        s.put(cell, C, .00022 * step(.5, 1, nerve) * (1 - r) + .00016 * fine * r, .36 + .42 * r + .06 * mid, .03, (x < edge) & (v > .003))
    d1, d2, g = cells(u, v, 9, 20, 3920)
    plate = step(.02, .20, d2 - d1)
    C = mix((.018, .015, .014), np.float32((.062, .055, .052)) * (1 + .5 * (g - .5) + .3 * fine)[..., None], plate)
    s.put(1, mix(C, (.150, .058, .026), .6 * step(.30, .75, mid) * plate), .0011 * plate + .00014 * fine, .74 + .1 * mid, .08)
    grain = fbm(u, v, 3, 64, 4, 3930)                                  # timber: u along the beam
    long = fbm(u, v, 1, 12, 4, 3931)
    check = step(.045, .0, np.abs(fbm(u, v, 1, 13, 3, 3932) + .015 * grain)) * step(.05, .35, fbm(u, v, 3, 7, 2, 3933))
    C = np.float32((.118, .078, .050)) * (1 + .42 * grain + .35 * long + .12 * fine)[..., None]
    C = mix(C, (.205, .175, .140), .35 * step(.1, .7, big + .4 * grain))
    s.put(2, mix(C, (.012, .010, .009), .92 * check), .00045 * grain + .0006 * long - .0042 * check, .62 + .12 * grain + .2 * check, .50)
    r0 = np.hypot(u - .42, v - .55)                                    # its end: rings, and cracks from the heart
    ring = np.sin(r0 * 150 + 3 * mid)
    an = np.arctan2(v - .55, u - .42)
    star = step(.05, .0, np.abs(np.sin(an * 2.5 + .8 * mid)) * r0 * 3) * step(.48, .1, r0)
    C = np.float32((.085, .060, .042)) * (1 + .25 * ring + .3 * big)[..., None]
    s.put(3, mix(C, (.010, .009, .008), .9 * star), .0003 * ring - .004 * star, .8, .26)
    pit = step(.25, .8, mid + .5 * fine)
    C = mix(np.float32((.060, .058, .058)) * (1 + .3 * big)[..., None], np.float32((.170, .070, .032)) * (1 + .4 * fine)[..., None], .75 * step(.15, .7, big + .6 * mid))
    s.put(5, C, -.0004 * pit + .0006 * fbm(u, v, 6, 6, 2, 3940), .46 + .22 * pit, .12)
    s.put(6, np.float32((.150, .100, .064)) * (1 + .15 * grain)[..., None], .00008 * grain, .30 + 0 * u, .05)      # wood that hands have polished
    s.put(7, np.float32((.078, .070, .064)) * (1 + .35 * mid + .2 * fine)[..., None], .0006 * mid, .88, .08)        # bark without life
    s.save()


def thorn(w, foot, way, side, long, state, far, tint, wind, rust=0., wide=.125):
    """One blade."""
    n = 3 if far else 5
    t = np.linspace(0, 1, n)[:, None]
    P = foot + way * long * t + np.cross(side, way) * .07 * long * t ** 2
    c = 4 if rust > .5 else 0
    blade(w, P, long * wide, side, (c, c), tint, wind, .0, cup=.16, cols=3, skins=1 if far else 2, thick=long * .012)


def bush(w, q, state, far, rng, luck):
    dry, shut = state == "dead", {"thirsty": .82, "dead": .35}.get(state, 0.)
    bark = 7 if dry else 1
    todo = [(np.array((.030 * math.cos(a), .030 * math.sin(a), -.03)), norm(np.array((math.cos(a) * s, math.sin(a) * s, 1.))), q["high"] * l, .017 * l ** .6, 0, a) for a, s, l in q["stems"]]
    fallen = 0
    while todo:
        p, d, long, r, depth, twist = todo.pop(0)
        joint = .062 * (1 - .12 * depth)
        n = max(3, int(long / joint))
        P, Rr, Dd = [p], [r], [d]
        bend = rng.normal(0, 1, 3) * .05
        for j in range(n):                                             # each joint turns a little against the last: wood that has to carry iron grows in angles
            s = np.array((math.cos(twist + j * 2.4), math.sin(twist + j * 2.4), 0))
            d = norm(d + .24 * s * (1 if j % 2 else -1) + bend + np.array((0, 0, .07)))
            if q.get("cut"):                                          # it hangs on a wall: nothing grows into that
                d = norm(np.array((d[0], min(d[1], (.03 - P[-1][1]) * 4), d[2])))
            P.append(P[-1] + d * joint * (1 + .2 * rng.normal()))
            Rr.append(r * (1 - .78 * (j + 1) / n))
            Dd.append(d)
        P, Rr = np.array(P), np.array(Rr)
        phase = luck.random()
        high = np.clip(P[:, 2] / q["high"], 0, 1)
        if not far:                                                    # a knuckle at each joint
            t = np.linspace(0, len(P) - 1, (len(P) - 1) * 4 + 1)
            Q = np.stack([np.interp(t, np.arange(len(P)), P[:, x]) for x in range(3)], 1)
            R = np.interp(t, np.arange(len(P)), Rr) * (1 + .34 * np.cos(t * 2 * math.pi) ** 4) + .0008
            Q[1:-1] = (Q[:-2] + 4 * Q[1:-1] + Q[2:]) / 6
        else:
            Q, R = P, Rr + .001
        zz = np.clip(Q[:, 2] / q["high"], 0, 1)
        pipe(w, Q, R, bark, np.ones(3), np.stack([.25 * zz ** 2, .05 * zz, 0 * zz + phase, 0 * zz], 1), 4 if far else 8, long=.16)
        for j in range(1, len(P)):
            e, k = rng.normal(size=5), luck.random(6)
            d = Dd[j]
            if depth < 2 and j > 1 and j < len(P) - 1 and k[0] < (.62 if depth == 0 else .30) and high[j] > .12:
                a = twist + j * 2.4 + .5 * e[0]
                o = norm(np.array((math.cos(a), math.sin(a), 0)) + .55 * d)
                if q.get("cut"):
                    o = norm(np.array((o[0], min(o[1], .1), o[2])))
                todo.append((P[j], o, long * (1 - j / len(P)) * (.75 + .2 * k[1]) + .10, Rr[j] * .72, depth + 1, a + 1))
            for s in (-1, 1):
                if k[1 + (s > 0)] > .25 + .9 * high[j] + .25 * depth or dry and k[3] < .38:
                    fallen += dry
                    continue
                a = twist + j * 2.4 + (0 if s > 0 else math.pi) + .25 * e[1]
                o = np.array((math.cos(a), math.sin(a), 0))
                o = norm(o - d * (o @ d))
                way = norm(o * (1 - shut) + d * (.55 + .75 * shut) + np.array((0, 0, .45 * (1 - shut))))
                if q.get("cut"):
                    way = norm(np.array((way[0], min(way[1], .15), way[2])))
                side = norm(np.cross(way, np.cross(way, (0, 0, 1.)) + 1e-6))         # edge up: the sun at noon finds no face to burn
                size = (.060 + .055 * k[4]) * (1 - .22 * (j / len(P)))
                thorn(w, P[j] + way * Rr[j] * .6, way, side, size, state, far, np.ones(3) * (.75 + .25 * k[5]), np.array((.25 * high[j] ** 2, .10, phase, 0)), rust=dry or k[5] < .07 + .12 * (state == "thirsty"))
        e = rng.normal(size=3)
        thorn(w, P[-1] - Dd[-1] * .004, Dd[-1], norm(np.cross(Dd[-1], (e[0], e[1], .3))), .085, state, far, np.ones(3), np.array((.25 * high[-1] ** 2, .1, phase, 0)), rust=dry)
    for i in range(0 if q.get("cut") else min(fallen, 60) // (2 if far else 1)):
        k = luck.random(5)
        r, a, t = .05 + .34 * k[0] ** .7, 6.28 * k[1], 6.28 * k[2]
        thorn(w, np.array((r * math.cos(a), r * math.sin(a), .004 + .002 * (i % 4))), np.array((math.cos(t), math.sin(t), .03)), np.array((-math.sin(t), math.cos(t), .2 * k[3])), .07 + .04 * k[4], state, far, np.ones(3) * .9, np.zeros(4), rust=1)


def grow(name, state, far):
    w = Wood()
    bush(w, kinds.SHAPES[name], state, far, np.random.default_rng(51), np.random.default_rng(52))
    return w


L, DEEP, HIGH = 2.30, .22, .25                                          # the beam: origin in the middle of its lower face, its front toward +Z
OATHS = [(-.72 + .068 * i + .010 * math.sin(i * 2.3), .157 + .030 * (1 if i % 2 else -1) + .010 * math.sin(i * 1.7)) for i in range(11)]
HOLE = (.585, .140)


def hewn(x, a):
    """How far an ax left the face low or high."""
    out = 0 * x
    for f, g, p in ((9.3, 2.1, .3), (15.7, 3.3, 1.9), (26., 5., 4.)):
        out = out + np.abs(np.sin(x * f + 1.3 * np.sin(a * g + p) + p)) * np.cos(a * g * 1.4 + x * 2 + p) / f
    return out * .030


def things(far):
    wood, iron, thorns = Wood(), Wood(), Wood()
    hx, hz = HOLE
    near = np.linspace(-.016, .016, 21)
    xs = np.unique(np.r_[np.linspace(-L / 2, L / 2, 20 if far else 150), () if far else hx + near].round(5))
    zs = np.unique(np.r_[np.linspace(.020, HIGH - .020, 4 if far else 24), () if far else hz + near].round(5))
    faces = {"front": zs, "back": np.linspace(.020, HIGH - .020, 4 if far else 8), "under": np.linspace(-DEEP / 2 + .018, DEEP / 2 - .018, 4 if far else 9), "top": np.linspace(-DEEP / 2 + .018, DEEP / 2 - .018, 4 if far else 9)}
    border = {}
    for n, (face, b) in enumerate(faces.items()):
        X, B = np.meshgrid(xs, b)
        h = hewn(X + 3.1 * n, B * 6 + n)
        tint = np.ones((*X.shape, 3)) * np.clip(1 - .45 * step(.14, .0, L / 2 - np.abs(X)), 0, 1)[..., None]       # darker at both ends, where it lay in stone
        if face == "front":
            d = np.hypot(X - hx, B - hz)
            if not far:
                h = h * step(.012, .03, d) - .032 * step(.0098, .0078, d) - .0012 * np.exp(-((d - .010) / .004) ** 2)
                tint = tint * (1 - .90 * step(.0100, .0080, d))[..., None]
            for ox, oz in OATHS:                                       # rust has run down from each thorn
                run = np.exp(-((X - ox - .003 * np.sin(B * 90 + ox * 50)) / .0052) ** 2) * step(oz + .012, oz - .004, B) * step(-.02, .10, B)
                tint = tint * (1 - run[..., None] * np.array((.25, .62, .78)))
            V = np.stack([X, -DEEP / 2 - h, B], -1)
            f = (0, -1., 0)
        elif face == "back":
            V, f = np.stack([X, DEEP / 2 + h, B], -1), (0, 1., 0)
        else:
            s = 1 if face == "top" else -1
            V, f = np.stack([X, B, (HIGH if s > 0 else 0) + s * h], -1), (0, 0, 1. * s)
        patch(wood, V, np.array(f), place(2, fold(X / .9 + .31 * n + .5), fold(B / .5 + .23 * n)), tint, np.zeros(4))
        border[face] = V[0], V[-1], tint[0], tint[-1]
    for a, b in ((("front", 0), ("under", 0)), (("under", 1), ("back", 0)), (("back", 1), ("top", 1)), (("top", 0), ("front", 1))):      # the worn edges between the faces
        A, B = border[a[0]][a[1]], border[b[0]][b[1]]
        g = np.linspace(0, 1, 2 if far else 4)[:, None, None]
        c = np.array((0, 0, HIGH / 2))
        mid_ = (A + B) / 2 + norm(((A + B) / 2 - c) * (0, 1, 1)) * (.0065 + .003 * np.sin(A[:, 0] * 23))[:, None]
        V = (1 - g) ** 2 * A + 2 * g * (1 - g) * mid_ + g ** 2 * B
        patch(wood, V, (V - c) * (0, 1, 1), place(2, fold(V[..., 0] / .9 + .17), .5 + .05 * g[..., 0]), (border[a[0]][2 + a[1]] * (1 - g) + border[b[0]][2 + b[1]] * g), np.zeros(4))
    for s in (-1, 1):                                                  # both ends
        e = 0 if s < 0 else -1
        ring = np.concatenate([border["front"][0][e:][:1], _edge(faces["front"], "front", s), border["front"][1][e:][:1], _edge(faces["top"], "top", s), border["back"][1][e:][:1], _edge(faces["back"][::-1], "back", s), border["back"][0][e:][:1], _edge(faces["under"][::-1], "under", s)])
        an = np.arctan2(ring[:, 2] - HIGH / 2, ring[:, 1])
        ring = ring[np.argsort(an)]
        ring = np.r_[ring, ring[:1]]
        c = np.array((s * (L / 2 - .003), 0, HIGH / 2))
        V = np.stack([c + (ring - c) * k for k in (0, .5, 1)])
        patch(wood, V, np.array((s, 0, 0.)), place(3, (V[..., 1] / .26 + .5).clip(0, 1), (V[..., 2] / .26).clip(0, 1)), np.ones(3) * .8, np.zeros(4))
    for x0 in (-.93, .93):                                             # two bands of iron, and the nails in them
        a, b, o = DEEP / 2 + .010, HIGH / 2 + .010, .024
        t = np.linspace(0, math.pi / 2, 2 if far else 4)
        loop = np.concatenate([np.stack([sy * (a - o) + o * np.cos(t + q), sz * (b - o) + o * np.sin(t + q)], 1) for sy, sz, q in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi))])
        loop = np.r_[loop, loop[:1]]
        far_ = np.r_[0, np.cumsum(np.hypot(*np.diff(loop, axis=0).T))]
        out = norm(loop - loop.clip((-a + o, -b + o), (a - o, b - o)))
        prof = ((-.028, -.008), (-.028, .0005), (-.026, .003), (.026, .003), (.028, .0005), (.028, -.008))
        for (x1, r1), (x2, r2) in zip(prof, prof[1:]):
            V = np.stack([np.c_[np.full(len(loop), x0 + x), loop + out * r + (0, HIGH / 2)] for x, r in ((x1, r1), (x2, r2))])
            patch(iron, V, np.c_[np.full(len(loop), -(r2 - r1)), out * (x2 - x1)][None], place(5, fold((V[..., 0]) / .2), fold(far_[None] / .2)), np.ones(3), np.zeros(4))
        for z in (.055, .195):
            t, h = np.arange(7 if far else 11) / (6 if far else 10) * 2 * math.pi, np.linspace(0, 1, 3)[:, None]
            V = np.stack([x0 + .009 * np.sin(h * 1.57) * np.cos(t) + .002, -a - .0022 - .006 * np.cos(h * 1.57) + 0 * t, z + .009 * np.sin(h * 1.57) * np.sin(t)], -1)
            patch(iron, V, V - np.array((x0, -a + .01, z)), place(5, .5 + .1 * np.cos(t)[None] * h, .5 + .1 * np.sin(t)[None] * h), np.ones(3) * .85, np.zeros(4))
    luck = np.random.default_rng(57)
    for i, (x, z) in enumerate(OATHS):                                 # each was driven in by another hand
        k, e = luck.random(3), luck.normal(size=3)
        way = norm(np.array((.42 + .22 * e[0], -1, .18 + .14 * e[1])))
        side = norm(np.array((1., 0, .95 + .30 * e[2])))               # aslant to the grain, so that it doesn't split the wood
        foot = np.array((x, -DEEP / 2, z)) + way / way[1] * .052            # its widest part is in the wood
        thorn(thorns, foot, way, side, .180 + .045 * k[0], "dead", far, np.ones(3) * (.55 + .4 * k[1]), np.zeros(4), rust=1, wide=.066)
    if not far:                                                        # the rim of the twelfth hole
        t, h = np.arange(25) / 24 * 2 * math.pi, np.linspace(0, 1, 6)[:, None]
        r = .0092 + .0088 * h
        V = np.stack([hx + r * np.cos(t), -DEEP / 2 - .0008 - .0006 * np.sin(h * math.pi) ** .7 + .0045 * (1 - h) ** 3 + 0 * t, hz + r * np.sin(t)], -1)
        V[-1, :, 1] = -DEEP / 2 - hewn(V[-1, :, 0], V[-1, :, 2] * 6) * step(.012, .03, np.full(25, .018)) + .0006
        patch(wood, V, np.array((0, -1, 0)) + 0 * V, place(6, (V[..., 0] - hx) / .05 + .5, (V[..., 2] - hz) / .05 + .5), np.ones(3), np.zeros(4))
    bough, ring = Wood(), Wood()                                       # a dead bough through an iron ring on the wall
    q = dict(cut=True, high=.62, stems=((.4, .28, 1.0),))
    bush(bough, q, "dead", far, np.random.default_rng(61), np.random.default_rng(64))
    t = np.arange(9 if far else 25) / (8 if far else 24) * 2 * math.pi
    for z, r in ((.030, .036), (.150, .062)):
        pipe(ring, np.stack([.014 + .016 * z / .15 + r * np.cos(t), .004 + r * np.sin(t), z + 0 * t], 1), .0042, 5, np.ones(3), np.zeros(4), 4 if far else 8, long=.1)
        pipe(ring, [(.014, r + .002, z), (.014, .088, z)], (.0048, .0048), 5, np.ones(3), np.zeros(4), 4 if far else 8, long=.1)
    X, Z = np.linspace(-.021, .021, 2), np.linspace(-.010, .190, 2)
    c = np.array((.014, .091, 0))
    V = lambda y: np.stack([*(np.meshgrid(X, Z)[:1]), np.full((2, 2), y), np.meshgrid(X, Z)[1]], -1) + c * (1, 1, 0)     # noqa: E731
    F, B_ = V(-.005), V(.0)
    patch(ring, F, np.array((0, -1, 0)), place(5, F[..., 0] / .2 + .5, F[..., 2] / .25 + .1), np.ones(3), np.zeros(4))
    for i in (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0)), ((1, 0), (0, 0))):
        V2 = np.array([[F[i[0]], F[i[1]]], [B_[i[0]], B_[i[1]]]])
        patch(ring, V2, V2.mean((0, 1)) - (c + (0, 0, .09)), place(5, V2[..., 0] / .2 + .5, V2[..., 2] / .25 + .1), np.ones(3), np.zeros(4))
    return {"oathbeam": ([("Wood", wood, 0, None), ("Iron", iron, 0, None), ("Thorns", thorns, 0, None)], {}), "ironthorn_bough": ([("Wood", bough, 0, None), ("Ring", ring, 0, None)], {})}


def _edge(b, face, s):
    """The end of a face as points."""
    n = ("front", "back", "under", "top").index(face)
    x = np.full(len(b), s * L / 2)
    h = hewn(x + 3.1 * n, b * 6 + n)
    return np.stack({"front": (x, -DEEP / 2 - h, b), "back": (x, DEEP / 2 + h, b), "under": (x, b, -h), "top": (x, b, HIGH + h)}[face], 1)[1:-1]


if __name__ == "__main__":
    paint()
    write("ironthorn", ["ironthorn_bush"], kinds.STATES, grow, things, step=(1.9, 1.4))
