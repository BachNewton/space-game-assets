"""The stowaway of the free crews.  python stowburr.py

Its burrs hook into nets, sleeves and sacks, and so it travels. It needs no soil: a tendril winds round whatever is cold, and drinks the water that settles there. What it has drunk stands in beads, and the fullest hang where the pipe drips. When the pipe runs warm they shrink within days.
Nobody brought it. Each hill of Slackwater has its own burrs, with more or fewer hooks, so whoever knows them can tell where a cargo has lain.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, bow, fold, patch, pipe, place, write

PIPE = .055                                                            # the radius of what it grows on; the pipe is not in the file


def paint():
    s = Sheet("stowburr")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 4101), fbm(u, v, 12, 12, 4, 4102), fbm(u, v, 90, 90, 3, 4103)
    line = fbm(u, v, 26, 4, 4, 4104)
    for cell, c, d in ((0, (.098, .060, .046), (.150, .135, .070)), (7, (.120, .090, .062), (.175, .145, .105))):      # tendrils
        s.put(cell, mix(np.float32(c) * (1 + .35 * line)[..., None], d, .6 * step(.0, .6, mid)), .0003 * line, .55 + .1 * mid, .03)
    ring = np.abs(((v * 5 + .05 * mid) % 1) - .5) * 2
    for cell, lo, hi, shine in ((1, (.145, .155, .060), (.240, .085, .050), .16), (4, (.170, .110, .055), (.110, .065, .035), .6)):      # a bead: v from its stalk down, with windows that let light in
        C = mix(np.broadcast_to(np.float32(lo), (*u.shape, 3)), hi, step(.30, .95, v + .12 * mid))
        C = mix(C, C * 1.55, .55 * step(.25, .75, fbm(u, v, 14, 9, 2, 4110)) * step(.95, .6, v))
        s.put(cell, C * (1 + .12 * big)[..., None], .00012 * mid - .0006 * (cell == 4) * step(.3, 1, np.abs(np.sin(u * 7 * math.pi))), shine + .08 * mid, .03)
    hook = step(.0, 1., v)
    s.put(2, mix(np.float32((.110, .070, .042)) * (1 + .2 * line)[..., None], (.330, .250, .150), hook), 0 * u, .40, .004)      # a hook, pale at its point
    felt = fbm(u, v, 60, 22, 4, 4120)
    s.put(3, np.float32((.150, .118, .085)) * (1 + .55 * felt)[..., None], .0008 * felt, .92, .04)       # the felt with which it drinks
    d1, d2, g = cells(u, v, 9, 9, 4130)
    s.put(5, np.float32((.082, .052, .035)) * (1 + .6 * (g - .5) + .2 * fine)[..., None] * (.5 + .5 * step(.0, .2, d2 - d1))[..., None], .0005 * step(.0, .2, d2 - d1), .6, .02)
    s.save()


def burr(w, c, r, axis, seed, far, wind, old=0.):
    """A seed in a ball of hooks. Each hook bends back at its point."""
    rng = np.random.default_rng(seed)
    axis = norm(np.asarray(axis, float))
    a1 = norm(np.cross(axis, (.3, .8, .5)))
    M = np.stack([a1, np.cross(axis, a1), axis])
    n, m = (4, 6) if far else (7, 11)
    h, t = np.linspace(0, math.pi, n)[:, None], np.arange(m) / (m - 1) * 2 * math.pi
    V = c + (np.stack([np.sin(h) * np.cos(t), np.sin(h) * np.sin(t), 1.25 * np.cos(h) + 0 * t], -1) * r * .50) @ M
    patch(w, V, V - c, place(5, t[None] / 6.3, h / 3.15), np.ones(3) * (1 - .2 * old), wind)
    k = 12 if far else 38
    i = np.arange(k) + .5
    z, a = 1 - 2 * i / k, i * 2.399963
    D = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1) @ M + rng.normal(0, .07, (k, 3))
    for j, d in enumerate(norm(D)):
        q = norm(np.cross(d, rng.normal(size=3)))
        l = r * (1 + .10 * rng.normal())
        g = np.linspace(0, 1, 3) if far else np.array([0, .55, .80, .92, 1.])
        out = np.interp(g, [0, .55, .80, .92, 1], [.42, .78, .98, 1.02, .93])
        go = np.interp(g, [0, .55, .80, .92, 1], [0, .0, .05, .15, .24])
        pipe(w, c + d * out[:, None] * l + q * go[:, None] * l, r * (.075 if not far else .12) * np.interp(g, [0, .6, .92, 1], [1, .55, .42, .08]), 2, np.ones(3) * (1 - .25 * old), wind, 3, long=r * 1.2)


def grow(name, state, far):
    q, w = kinds.SHAPES[name], Wood()
    rng, luck = np.random.default_rng(q["seed"]), np.random.default_rng(q["seed"] + 1)
    dry, slack = state == "dead", {"thirsty": .6, "dead": 1.}.get(state, 0.)
    L, wood = q["long"], 7 if dry else 0
    around = lambda x, a, r: np.stack(np.broadcast_arrays(x, -r * np.cos(a), r * np.sin(a)), -1)      # a 0: toward the room, a half turn of pi / 2: above     # noqa: E731
    low = -math.pi / 2
    hold = []
    for n in range(q["coils"]):                                        # tendrils that wind along the pipe, now tight, now in long strides
        x0 = -L / 2 + L * (n + .5 * rng.random()) / q["coils"] * .55
        x1 = min(L / 2, x0 + L * rng.uniform(.45, .62))
        turns, s = (x1 - x0) / rng.uniform(.085, .15), (1 if n % 3 else -1)
        m = int(turns * (7 if far else 18)) + 4
        t = np.linspace(0, 1, m)
        x = x0 + (x1 - x0) * (t + .05 * np.sin(t * 9 + n) * np.sin(math.pi * t))
        a = rng.uniform(0, 6.28) + s * (turns * 2 * math.pi * t + .6 * np.sin(t * 7 + n))
        thick = (.0058 - .0036 * t) * (1 - .15 * slack) * np.clip(t / .04, .08, 1) ** .6
        r = PIPE + thick * .75 + .0012 * (n % 4) + .0010 * np.sin(t * 30 + n) + .012 * np.clip((t - .93) / .07, 0, 1) ** 2      # it feels ahead with its tip
        P = around(x, a, r)
        phase = n * .21 % 1
        hold.append(P[:int(m * .9)])
        pipe(w, P, thick, wood, np.ones(3) * .95, np.stack([0 * t, .02 * t, 0 * t + phase, 0 * t], 1), 4 if far else 7, long=.10)
        for j in range(0, m, 3 if far else 4):                         # short roots that hold it to the metal
            if far or rng.random() < .35:
                continue
            e = rng.normal(size=3)
            b = P[j]
            c = around(x[j] + .010 * e[0], a[j] + .22 * np.sign(e[1]) + .05 * e[2], PIPE + .0008)
            pipe(w, [b, (b + c) / 2 * (1, 1.02, 1.02), c], (.0017, .0013, .0005), 3, np.ones(3), np.zeros(4), 3, long=.03)
        every = .0125 if not far else .026
        long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        for d in np.arange(.03, long[-1], every):                      # beads, in pairs; the lower side of the pipe is the wet one
            i = int(np.searchsorted(long, d).clip(1, m - 1))
            e, k = rng.normal(size=4), luck.random(4)
            under = .5 - .5 * math.sin(a[i])                           # 1 below, 0 above
            if k[0] > .16 + .84 * under ** .8 or dry and k[1] < .45:
                continue
            size = (.0060 + .0105 * under * (.5 + .5 * k[2])) * (1 - .45 * slack * (.6 + .6 * k[3])) * (.6 + .4 * min(1, (1 - t[i]) * 5)) * (1.35 if far else 1)
            o = around(0, a[i], 1.)
            away = norm(o + np.array((.55 * e[0], 0, 0)) + .3 * e[1] * np.cross(o, (1, 0, 0)))
            A = P[i] + o * thick[i] * .5
            B = A + away * size * .9
            hang = norm(away * .55 + np.array((0, 0, -1.)) * (.9 if o[2] < .3 else .1))
            wd = np.array((0, .06, (phase + d) % 1, 0))
            pipe(w, [A, (A + B) / 2 + (0, 0, .0004), B], (.0013, .0010, .0011), wood, np.ones(3), wd, 3)
            n2, m2 = (4, 6) if far else (7, 10)
            h, tt = np.linspace(0, math.pi, n2)[:, None], np.arange(m2) / (m2 - 1) * 2 * math.pi
            r1 = norm(np.cross(hang, (.3, .9, .2)))
            r2 = np.cross(hang, r1)
            fat = np.sin(h) * (1 - .22 * np.cos(h)) * size * .56 * (1 + slack * .22 * np.cos(3 * tt + e[2])) * (1 - .25 * slack)
            c = B + hang * size * .80
            V = c - hang * (np.cos(h) * size * .86)[..., None] + (fat * np.cos(tt))[..., None] * r1 + (fat * np.sin(tt))[..., None] * r2
            far_in = np.hypot(V[..., 1], V[..., 2])                    # none grows into the pipe
            if (far_in < PIPE + .0006).any():
                V = V + o * (PIPE + .0006 - far_in.min())
            patch(w, V, V - V.mean((0, 1)), place(4 if dry else 1, tt[None] / 6.3, h / 3.15), np.ones(3) * (.76 + .24 * k[3]) * ((1, .9, .7) if state == "thirsty" else (1, 1, 1)), wd, .1)
    for n in range(q["burrs"]):                                        # burrs on stiff stalks, where somebody passes
        e, k = luck.normal(size=6), luck.random(5)
        x = (-.5 + (n + .5 + .3 * e[0]) / q["burrs"]) * L * .88
        a = (.1 + .75 * e[1]) if k[0] < .75 else low + .3 * e[1]
        o = around(0, a, 1.)
        near = np.concatenate(hold)
        foot = near[np.linalg.norm(near - around(x, a, PIPE + .004), axis=1).argmin()]      # from the nearest tendril
        o = norm(foot * (0, 1, 1))
        high = (.055 + .075 * k[1]) * (1 - .10 * slack)
        way = norm(o + np.array((.45 * e[2], 0, .30 - .9 * slack * k[2])))
        tip = foot + way * high - np.array((0, 0, .030 * slack + .012))
        wd = np.array((0, .35, k[3], 0))
        m = 4 if far else 9
        g = np.linspace(0, 1, m)
        P = bow(foot, tip, foot + o * high * .6 + (0, 0, .020), m)
        pipe(w, P, .0019 - .0008 * g, wood, np.ones(3), np.stack([0 * g, .35 * g, 0 * g + k[3], 0 * g], 1), 3 if far else 6, long=.08)
        if dry and k[4] < .5:
            continue
        r = .0105 + .0040 * k[4]
        burr(w, tip + norm(P[-1] - P[-2]) * r * .55, r, P[-1] - P[-2], 100 + n, far, wd, old=.0 if n % 3 else .6)
    return w


def things(far):
    """Burrs that have come off: on a floor, a sleeve or a sack."""
    w = Wood()
    for i, (x, y, r) in enumerate(((0, 0, .0135), (.034, .012, .0115), (.018, -.027, .0125))):
        burr(w, np.array((x, y, r * .93)), r, (math.sin(i * 2.), math.cos(i * 2.), .5), 300 + i, far, np.zeros(4), old=.3 * (i == 1))
    return {"stowburr_loose": ([("Burrs", w, 0, None)], {})}


if __name__ == "__main__":
    paint()
    write("stowburr", ["stowburr_pipe", "stowburr_young"], kinds.STATES, grow, things, step=(1.2, .5))
