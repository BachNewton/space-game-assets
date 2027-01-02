"""The lichen that lives on warm stone.  python hearthlichen.py

On a world of ice nothing grows for the light alone. This keeps warm air: each of its cells is a small cup with walls, open toward the fire and low toward the cold, and a crust of them is as good as a blanket.
It spreads from a few places by a cell's width in a year, so its middle is the oldest, and there it is gray and crumbles. It dies within weeks on a stone that has gone cold: the crust here covers a stone from a door frame, whose iron pin still stands.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, fold, patch, pipe, place, rooms, scatter, write

HX, HY, TOP, ROUND = .185, .115, .215, .024                             # half its width and depth, its height, its worn edges
AGED = ((-.075, .135, .125), (.055, .215, .098), (-.010, .060, .070), (.118, .105, .052))      # where the crust began: across, up the face and over it, how far it has come


def wave(P, f, p):
    x, y, z = P[..., 0] * f, P[..., 1] * f, P[..., 2] * f
    return np.sin(x + 1.7 * np.sin(y * .8 + p)) * np.sin(y + 1.5 * np.sin(z * .9 + p * 2)) + np.sin(z + 1.3 * np.sin(x * 1.1 + p * 3)) * .6


def worn(P):
    """The stone: from any place near a box to the surface that years of hands and weather left."""
    lo, hi = np.array((-HX, -HY, 0)) + ROUND, np.array((HX, HY, TOP)) - ROUND
    Q = np.clip(P, lo, hi)
    D = P - Q
    n = D / np.maximum(np.linalg.norm(D, axis=-1, keepdims=True), 1e-9)
    hit = .0016 * wave(P, 34, 1.) + .0011 * wave(P, 90, 2.) + .0005 * wave(P, 230, 3.)
    chip = .030 * np.exp(-(np.linalg.norm(P - np.array((HX, -HY, TOP * .30)), axis=-1) / .050) ** 2) + .020 * np.exp(-(np.linalg.norm(P - np.array((-HX, -HY, TOP)), axis=-1) / .035) ** 2)
    return Q + n * (ROUND + hit - chip)[..., None], n


def face(a, b):
    """The side toward the fire, and on over the top: a across, b along the way up."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    up = TOP - ROUND
    t = np.clip((b - up) / ROUND, 0, math.pi / 2)
    y = np.where(b < up, -HY, -HY + ROUND - ROUND * np.cos(t) * 1.)
    y = -HY + ROUND - ROUND * np.cos(t) + np.maximum(0, b - up - ROUND * math.pi / 2)
    z = np.where(b < up, b, up + ROUND * np.sin(t))
    x = a
    s = np.clip((np.abs(a) - (HX - ROUND)) / ROUND, 0, 1)              # round its ends too
    n = np.stack([np.sign(a) * s, -np.cos(t) * np.sqrt(1 - .9 * s ** 2), np.sin(t) * np.sqrt(1 - .9 * s ** 2)], -1)
    P = np.stack([x, y, z], -1)
    return worn(P + .004 * n)


def paint():
    s = Sheet("hearthlichen")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3401), fbm(u, v, 12, 12, 4, 3402), fbm(u, v, 80, 80, 3, 3403)
    for cell, k in ((0, 0), (1, 1), (4, 2)):                           # a cell from its foot outside (v 0) over its rim (.5) down to its floor (1): young, old, dead
        rim = np.exp(-((v - .50 - .02 * mid) / .060) ** 2)
        C = mix(np.broadcast_to(np.float32([(.100, .080, .054), (.105, .098, .084), (.110, .100, .088)][k]), (*u.shape, 3)), [(.185, .142, .076), (.175, .158, .124), (.16, .145, .125)][k], step(.05, .42, v))
        C = mix(C, [(.330, .250, .115), (.265, .232, .165), (.215, .195, .17)][k], .9 * rim)
        C = mix(C, [(.085, .026, .016), (.080, .040, .030), (.055, .048, .042)][k], step(.58, .86, v))
        s.put(cell, C * (1 + .30 * mid + .38 * fine + .25 * fbm(u, v, 30, 30, 3, 3405))[..., None], .00016 * fine + .00016 * mid, .85 + .05 * mid, .016)
    d1, d2, g = cells(u, v, 9, 9, 3410)
    grain = fbm(u, v, 200, 200, 2, 3411)
    C = np.float32((.098, .092, .088)) * (1 + .25 * big + .22 * mid + .35 * grain)[..., None]
    C = mix(C, (.030, .029, .030), .6 * step(.35, .65, fbm(u, v, 110, 110, 2, 3412)))       # dark grains
    C = mix(C, (.170, .165, .155), .5 * step(.40, .7, fbm(u, v, 90, 90, 2, 3413)))
    pick = np.exp(-(np.abs(((u * 9 + v * 2.2 + .35 * mid) % 1) - .5) / .10) ** 2) * step(-.1, .3, fbm(u, v, 9, 4, 2, 3414))      # the strokes of the chisel
    s.put(5, mix(C, (.15, .145, .14), .25 * pick), .0008 * mid + .00030 * fine - .0010 * pick + .00018 * grain, .80 + .08 * mid, .20)
    rust = step(-.2, .5, fbm(u, v, 9, 9, 4, 3420))
    s.put(3, mix(np.float32((.040, .036, .034)) * (1 + .3 * mid)[..., None], (.115, .045, .020), .8 * rust) * (1 + .3 * fine)[..., None], .0004 * rust + .0002 * fine, .62 + .25 * rust, .06)
    for c in (2, 6, 7):
        s.put(c, (.08, .075, .07), 0 * u, .8, .1)
    s.save()


def grow(name, state, far):
    rng, w = np.random.default_rng(8), Wood()
    dry, slack = state == "dead", {"thirsty": .42, "dead": .60}.get(state, 0.)
    C = np.array(AGED)

    def age(X):                                                        # 0 at the edge of the crust, 1 where it began
        an = np.arctan2(X[:, None, 1] - C[:, 1], X[:, None, 0] - C[:, 0])
        d = np.hypot(X[:, None, 0] - C[:, 0], X[:, None, 1] - C[:, 1])
        return (1 - d / (C[:, 2] * (1 + .13 * np.sin(3 * an + C[:, 0] * 50) + .07 * np.sin(7 * an + C[:, 1] * 60)))).max(1)
    size = lambda X: np.where((age(X) > 0) & (X[:, 1] > .012) & (np.abs(X[:, 0]) < HX - .006), (.0036 + .0056 * np.clip(age(X) * 2.2, 0, 1) * (1 - .45 * np.clip(age(X) - .55, 0, 1))) * (1.7 if far else 1) * (.82 + .36 * ((X[:, 0] * 9173) % 1)), 0)     # noqa: E731
    X, r = scatter(rng, 9000 if far else 60000, (-HX, HX, 0, .36), size)
    g = age(X)
    K = 5 if far else 11
    an, reach = rooms(X, .0085 * (1.7 if far else 1), .0003, K, .0008)
    for i, x in enumerate(X):
        e, z = rng.normal(size=4), rng.random(4)
        old = step(.62, .88, np.float64(g[i] + .06 * e[0]))
        if old > .55 and z[0] < .80 * old or dry and z[1] < (.04 if far else .20):       # where it began it has crumbled away, and the stone shows again
            continue
        R = reach[i] * (1 - .20 * slack)
        m = float(R.mean())
        high = (.0013 + .0092 * np.clip(g[i] * 2.4, 0, 1) ** .8) * (1 + .22 * e[1]) * (1 - .60 * old) * (1 - .55 * slack)
        ring = np.stack([x[0] + R * np.cos(an), x[1] + R * np.sin(an)], 1)
        foot, n = face(ring[:, 0], ring[:, 1])
        mid, nm = face(x[0], x[1])
        nm = nm / np.linalg.norm(nm)
        way = norm(nm + np.array((0, -.55, -.12)) * (1 - max(0, -nm[1])) + .10 * np.array((e[2], 0, e[3])))      # they turn their mouths to the fire
        tall = high * (1 + .13 * np.sin(an * 2 + z[2] * 6) + .08 * np.sin(an * 3 + z[3] * 6) - .35 * (dry * rng.random(K)))[:, None]
        rim = mid + (foot - mid) * .97 + way * tall
        inn = mid + (foot - mid) * (.97 - min(.34, .0009 / m)) + way * tall * .985
        low = mid + (foot - mid) * .46 + way * min(high * .30, .003) + nm * .0004
        rows = [foot - n * .0012, rim, inn, low] if not far else [foot - n * .0012, rim, low]
        vs = [.02, .47, .56, .88] if not far else [.02, .5, .88]
        V = np.array(rows + [np.repeat((mid + nm * (.0006 + min(high * .22, .002)))[None], K, 0)])
        V = np.concatenate([V, V[:, :1]], 1)
        c, t = V.mean(1, keepdims=True), np.array(vs + [.99])
        N0 = len(w.V)
        cell = 4 if dry else 1 if g[i] + .10 * e[1] > .42 else 0
        tint = np.ones(3) * (.74 + .26 * z[2]) * (1 if state != "thirsty" else .92)
        look = np.concatenate([norm(V[:1] - c[:1]), norm(V[1:2] - c[1:2]) * .8 + way, *([(c[2:3] - V[2:3]) / m * .6 + way] if not far else []), (c[-2:-1] - V[-2:-1]) / m * .3 + way, 0 * V[-1:] + way])
        patch(w, V, look, place(cell, fold(np.arange(K + 1) / K * 2 + z[3]), t[:, None]), tint, np.zeros(4))
        w.N[N0] = np.float32(norm(look)).reshape(-1, 3)
    return w


def things(far):
    w = Wood()
    n = 15 if far else 46
    for axis in range(3):                                              # the six sides of a box, each bent to the worn surface
        for s in (-1, 1):
            if axis == 2 and s < 0:
                continue
            i, j = [k for k in range(3) if k != axis]
            a, b = np.meshgrid(np.sin(np.linspace(-1, 1, n) * math.pi / 2), np.sin(np.linspace(-1, 1, n) * math.pi / 2))
            P = np.zeros((n, n, 3))
            half = np.array((HX, HY, TOP / 2))
            P[..., axis], P[..., i], P[..., j] = s * half[axis], a * half[i], b * half[j]
            P[..., 2] += TOP / 2
            V, N = worn(P)
            V[..., 2] = np.maximum(V[..., 2], 0)
            patch(w, V, N, place(5, fold(P[..., i] / .20 + .3), fold(P[..., j] / .20 + .2)), (.72 + .28 * step(0, .05, V[..., 2]))[..., None] * np.ones(3), np.zeros(4))
    bottom = np.stack(np.meshgrid(np.linspace(-HX + .030, HX - .030, 2), np.linspace(-HY + .030, HY - .030, 2)), -1)
    patch(w, np.concatenate([bottom, np.zeros((2, 2, 1)) + .0004], -1), np.array((0, 0, -1)), place(5, fold(bottom[..., 0] / .2 + .5), fold(bottom[..., 1] / .2 + .5)), np.ones(3), np.zeros(4))
    iron = Wood()                                                      # the pin that the door hung on
    t = np.linspace(0, math.pi / 2, 3 if far else 7)
    P = np.r_[[(HX - .03, .030, .128)], np.stack([HX + .020 + .016 * np.sin(t), 0 * t + .030, .128 + .016 - .016 * np.cos(t)], 1), [(HX + .036, .030, .186), (HX + .036, .030, .190), (HX + .036, .030, .1915)]]
    pipe(iron, P, [.0105] * (len(P) - 3) + [.0100, .0085, .0001], 3, np.ones(3), np.zeros(4), 6 if far else 14)
    return {"hearthlichen_stone": ([("Body", w, 0, None), ("Iron", iron, 0, None)], {})}


if __name__ == "__main__":
    paint()
    write("hearthlichen", ["hearthlichen_crust"], kinds.STATES, grow, things, step=(.6, .5))
