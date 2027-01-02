"""The reed that cleans the water of a harbor ship.  python saltreed.py

It stands in brackish water and drinks it. Each reed is one leaf rolled into a pipe with an open side, and the salt that it can't use dries along that side and at the lip: a white collar for each height at which water once stood for long. So a reed is also a record of its basin.
Somebody knocks the salt off into a bowl. What is on the table comes from here.
"""
import math

import numpy as np

import kinds
from mesh import Wood, norm
from paint import cells, fbm, mix, step
from worlds import Sheet, fold, patch, pipe, place, write


def paint():
    s = Sheet("saltreed")
    u, v = s.u, s.v
    big, mid, fine = fbm(u, v, 3, 3, 4, 3701), fbm(u, v, 10, 14, 4, 3702), fbm(u, v, 90, 90, 3, 3703)
    line = fbm(u, v, 46, 3, 3, 3704)
    for cell, lo, hi in ((0, (.085, .060, .066), (.155, .165, .120)), (4, (.170, .130, .085), (.240, .195, .135))):      # outside: violet at the foot, gray-green above; v from foot to lip
        C = mix(np.broadcast_to(np.float32(lo), (*u.shape, 3)), hi, step(.05, .65, v + .12 * mid)) * (1 + .30 * line + .14 * big)[..., None]
        C = mix(C, (.520, .490, .430), step(.90, .97, np.abs(2 * u - 1) + .05 * mid) * step(.30, .55, v + .1 * big))      # a thin crust where it stands open
        s.put(cell, C, .00020 * line, .46 + .10 * mid + .25 * (cell == 4), .04)
    for cell, c in ((1, (.215, .190, .120)), (5, (.19, .15, .10))):    # inside: pale, and wet
        s.put(cell, np.float32(c) * (1 + .22 * line + .2 * big)[..., None], .00012 * line, .30 + .1 * mid + .4 * (cell == 5), .04)
    d1, d2, g = cells(u, v, 26, 26, 3710)
    e1, e2, h = cells(u, v, 70, 70, 3711)
    grain = np.clip(d2 - d1, 0, .5) * 1.4 + .35 * np.clip(e2 - e1, 0, .6)
    C = np.float32((.600, .575, .525)) * (.62 + .46 * grain + .10 * (g - .5))[..., None]
    C = mix(C, (.430, .350, .255), .60 * step(-.1, .6, mid + .4 * big))
    s.put(2, C, .0011 * grain + .0002 * h, .34 + .25 * g, .03)
    s.put(3, mix(np.float32((.052, .046, .040)) * (1 + .5 * mid)[..., None], (.10, .09, .07), step(.2, .7, line)), .0004 * line, .6, .03)      # the foot, under water
    s.put(7, np.float32((.10, .08, .06)) * (1 + .4 * mid)[..., None], .0004 * line, .85, .03)
    s.save()


MARKS = (.135, .215, .262, .390)                                       # where the water stood for long, over the soil


def grow(name, state, far):
    q, w = kinds.SHAPES[name], Wood()
    rng = np.random.default_rng(q["seed"])
    dry, slack = state == "dead", {"thirsty": .45, "dead": .8}.get(state, 0.)
    A, B = q["size"]
    X = []
    while len(X) < q["reeds"]:                                         # in fans from creeping roots, like the fingers of a hand
        c, a = np.array((rng.uniform(-A, A) * .8, rng.uniform(-B, B) * .8)), rng.uniform(0, 6.28)
        for m in range(rng.integers(3, 8)):
            p = c + .021 * (m + .2 * rng.normal()) * np.array((math.cos(a + .1 * m), math.sin(a + .1 * m)))
            if (p[0] / A) ** 2 + (p[1] / B) ** 2 < 1 and all(np.hypot(*(p - o[0])) > .0135 for o in X):
                X.append((p, c, m, a))
    for n, (p, c, m, a) in enumerate(X[:q["reeds"]]):
        e, k = rng.normal(size=6), rng.random(6)
        young = k[0] < .16
        high = q["high"] * (.62 + .38 * (1 - (np.hypot(p[0] / A, p[1] / B)) ** 2)) * (1 + .13 * e[0]) * (.42 if young else 1)
        R = (.0062 + .0016 * k[1]) * (.72 if young else 1) * (1 - .12 * slack)
        out = np.array((p[0] / A, p[1] / B, 0)) * .10 + np.array((e[1], e[2], 0)) * .035
        broken = (dry and k[2] < .40 or state == "thirsty" and k[2] < .12 or k[2] < .03) and not young
        rows = 6 if far else 20
        t = np.r_[np.linspace(0, .9, rows - (2 if far else 5)), [.95, 1.] if far else [.93, .955, .975, .99, 1.]]
        bend = out * 1.0 + slack * .30 * norm(np.array((e[3], e[4], 0)) + 1e-9)
        D = np.array((0, 0, 1.)) + bend * (.4 + 1.6 * t[:, None] ** 1.5)
        if broken:
            over = np.clip((t - (.45 + .25 * k[3])) / .05, 0, 1)[:, None]
            D = norm(D) * (1 - over) + over * norm(np.array((e[3], e[4], -.9 - .5 * k[4])))
        D = norm(D)
        P = np.r_[[(p[0], p[1], -.012)], np.zeros((len(t) - 1, 3))]
        P[1:] = P[0] + np.cumsum((D[1:] + D[:-1]) / 2 * np.diff(t)[:, None] * (high + .012), axis=0)
        open_ = math.atan2(out[1], out[0]) + .5 * e[5]                 # the open side looks out of the clump, to the light
        f = np.array((math.cos(open_), math.sin(open_), 0)) + 0 * P
        f = norm(f - D * (f * D).sum(1, keepdims=True))
        g = np.cross(D, f)
        slit = .16 + 1.00 * np.clip((t - .30) / .70, 0, 1) ** 2 + 1.15 * np.clip((t - .90) / .10, 0, 1) ** 1.5      # half the angle that stays open
        rad = R * (.86 + .25 * np.sin(math.pi * t) - .12 * t + .75 * np.clip((t - .91) / .09, 0, 1) ** 1.6)
        K = 5 if far else 10
        b = np.linspace(0, 1, K)[None]
        an = slit[:, None] + b * (2 * math.pi - 2 * slit[:, None])
        N = np.cos(an)[..., None] * f[:, None] + np.sin(an)[..., None] * g[:, None]
        lip = np.clip((t - .955) / .045, 0, 1)[:, None] * np.sin(math.pi * b) * .026 * (high > .3)      # higher at its back, like a scoop
        V = P[:, None] + N * rad[:, None, None] + lip[..., None] * D[:, None]
        phase = (n * .13 + p[0]) % 1
        Wd = np.stack([.9 * t ** 2, .1 * t, 0 * t + phase, 0 * t], 1)[:, None]
        tint = np.ones(3) * (.74 + .26 * k[5]) * ((1, .95, .82) if state == "thirsty" else (1, 1, 1))
        vv = np.broadcast_to(t[:, None], an.shape)
        patch(w, V, N, place(4 if dry else 0, b, vv), tint, Wd)
        i0 = 2 if far else 6
        if not far:
            patch(w, (V - N * .0007)[i0:], -N[i0:], place(5 if dry else 1, b, vv[i0:]), (tint * .85), Wd[i0:])
        if young:
            continue
        s = t * (high + .012) - .012                                   # salt: collars where the water stood, a crust at both edges, and most of it at the lip
        for z0 in MARKS:
            if z0 > high * .72 or rng.random() < .22:
                continue
            z1 = z0 + .003 * rng.normal()
            tt = np.linspace(-1, 1, 3 if far else 5)
            C0 = np.stack([np.interp(z1 + tt * (.0035 + .0060 * k[2]), s, P[:, x]) for x in range(3)], 1)
            K2 = 5 if far else 9
            j = int(np.abs(s - z1).argmin())
            lo, hi = (0, 1) if rng.random() < .4 else np.sort(rng.uniform(-.25, 1.25, 2)).clip(0, 1)      # some go all the way round, and most have lost a piece
            if hi - lo < .25:
                continue
            a2 = slit[j] - .06 + np.linspace(lo, hi, K2) * (2 * math.pi - 2 * slit[j] + .12)
            slip = .0030 * np.sin(a2 * 2 + 9 * k[4]) + .0016 * rng.normal(size=K2).clip(-1.5, 1.5)
            r2 = np.interp(z1, s, rad) + .0002 + .0015 * (np.sqrt(np.clip(1 - tt ** 2, 0, 1))[:, None] * (.25 + .95 * rng.random((1, K2)))) * np.minimum(1, 4 * np.minimum(np.linspace(0, 1, K2), np.linspace(1, 0, K2)) + .15) * (1 + .3 * rng.normal(size=(len(tt), K2)).clip(-1, 1)) - .0005 * (np.abs(tt) > .9)[:, None]
            Q = np.cos(a2)[:, None] * f[j] + np.sin(a2)[:, None] * g[j]
            patch(w, C0[:, None] + Q[None] * r2[..., None] + slip[None, :, None] * D[j], Q[None] + tt[:, None, None] * D[j] * .8, place(2, fold(np.linspace(0, 1, K2)[None] * 1.3 + k[3]), fold(tt[:, None] * .35 + z0 * 9)), np.ones(3) * (.88 + .12 * k[4]), Wd[j, 0])
        for end in (0, -1):
            g = np.linspace(.90 - .14 * rng.random(), 1, 3 if far else 9)
            c0 = np.stack([np.interp(g, t, V[:, end, x]) for x in range(3)], 1)
            r3 = (.0005 + .0021 * np.linspace(0, 1, len(g)) ** 1.3) * (1 + .50 * rng.normal(size=len(g)).clip(-1.2, 1.6)) * (1.25 - .3 * slack)
            r3[0] = .0002
            pipe(w, c0, r3, 2, np.ones(3) * (.86 + .14 * k[4]), Wd[-1, 0], 3 if far else 5, long=.06)
        if not far or n % 2:
            i = np.linspace(0, K - 1, K if not far else 4).astype(int)
            pipe(w, V[-1, i], .0019 * (1 + .45 * rng.normal(size=len(i)).clip(-1, 1.5)), 2, np.ones(3) * (.90 + .10 * k[4]), Wd[-1, 0], 3 if far else 5, long=.03)
    for n in range(len(X) // (4 if far else 2)):                       # roots that show over the ground
        p, c, m, a = X[n * (4 if far else 2)]
        b = a + rng.normal() * .5
        q0 = np.array((*p, .004))
        q1 = q0 + .05 * np.array((math.cos(b), math.sin(b), -.35))
        mid_ = (q0 + q1) / 2 + (0, 0, .010)
        t = np.linspace(0, 1, 3 if far else 6)[:, None]
        pipe(w, (1 - t) ** 2 * q0 + 2 * t * (1 - t) * mid_ + t ** 2 * q1, .0045 - .0025 * t[:, 0], 7 if dry else 3, np.ones(3), np.zeros(4), 4 if far else 6)
    return w


if __name__ == "__main__":
    paint()
    write("saltreed", ["saltreed_bank", "saltreed_clump"], kinds.STATES, grow, step=(1.0, .7))
