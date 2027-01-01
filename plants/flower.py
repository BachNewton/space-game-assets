"""The forms of kinds with flowers. herb.py calls them; numbers are in kinds.py, petals are painted by petal.py.

A petal is a curve that leaves the flower's middle, turns up and, as the flower opens, lets go outward; across, it is part of a round wall. Each lies with one edge over its neighbor and the other under it.
Cut flowers stand in their vase (pots.py): their origin is the middle of the vase's foot. `thirsty` means days later for them: wide open, pale, petals on the table.
"""
import math

import numpy as np

from herb import SOIL, UP, Herb, turn, unit
from mesh import norm
from petal import ray

ONE = np.ones(3)


def step_(a, b, x):
    return min(1, max(0, (x - a) / (b - a)))


class Flower(Herb):
    far = False                                                        # the lighter version of a ground cover: only its sprigs and flowers

    def look(s, age):
        r, z = s.luck, s.luck.random(4)
        tone = 1 - .18 * z[0] + .05 * r.normal(size=3) * (1, .4, 1)
        if s.state == "fresh":
            return 3 * ("paint" not in s.k["cells"][3]) if age < .12 else 1 if age > .88 and z[1] < .35 else 0, tone, 0.
        if s.state == "thirsty":
            return 2 if age > .8 and z[1] < .3 else 1 if age > .5 and z[1] < .6 else 0, tone * (.98, .88, .82), .45 + .75 * z[2] * (.5 + age)
        return 2, tone * (.72 + .5 * z[3]), 1.3 + .9 * z[2]

    def grid(s, V, U, tint, W, flip=False):
        m = V.shape[1]
        n = norm(np.cross(np.gradient(V, axis=1), np.gradient(V, axis=0)))
        i = (np.arange(len(V) - 1)[:, None] * m + np.arange(m - 1)).reshape(-1)
        s.add(V, n, U, tint, W, np.concatenate([np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]))

    def petal(s, at, axis, az, cell, theta, W0, size=1., r0=.002, roll=0., ripple=.0, strip=None, shape=(7, 9), tint=ONE, tight=1., phase=0.):
        """theta: degrees from the axis of the flower at five places along the petal, 0 along it, 90 straight out."""
        k = s.k["petal"]
        cols, rows = shape
        L, half = k["size"] * size, k["size"] * size * k["wide"] / 2 / k.get("strips", 1)
        b = unit(np.cross(axis, (.31, .95, .05)))
        c = np.cross(axis, b)
        r = b * math.cos(az) + c * math.sin(az)
        q = np.cross(axis, r)
        t = np.linspace(0, 1, rows + 1)
        if strip is not None:                                          # most points where its end turns round
            t = np.array({5: (0, .30, .62, .86, .96, 1), 8: (0, .14, .32, .52, .72, .85, .92, .97, 1)}[rows])
        fine = np.linspace(0, 1, 65)
        th = np.radians(np.interp(fine, np.linspace(0, 1, 5), theta))
        th = np.convolve(np.pad(th, 6, mode="edge"), np.ones(13) / 13, "valid")
        D = np.sin(th)[:, None] * r + np.cos(th)[:, None] * axis
        P = at + r0 * r + np.r_[np.zeros((1, 3)), np.cumsum((D[1:] + D[:-1]) / 2, 0)] * L / 64
        P, D = (np.stack([np.interp(t, fine, a[:, j]) for j in range(3)], 1) for a in (P, D))
        D = norm(D)
        x = np.linspace(-1, 1, cols)
        if strip is None:
            wide = np.stack([np.interp(t, np.linspace(0, 1, 33), s.wide[cell][:, j]) for j in (0, 1)], 1)
            u = np.where(x < 0, -x * wide[:, :1], x * wide[:, 1:])
            uu = (cell % 4 + .5 + u / 2) / 4
        else:
            u = np.minimum(ray(k, np.minimum(t, .985)) + .04, 1)[:, None] * x
            uu = (cell % 4 + (strip + .5 + u / 2) / k["strips"]) / 4
        far = (P - at) @ r                                             # how far from the axis: a petal near it is curved more
        rho = np.maximum(far * tight + .15 * half, half * .62)
        V = []
        for i in range(rows + 1):
            n = np.cross(q, D[i])
            n = n if n @ r < 0 or abs(D[i] @ axis) < .2 and n @ axis > 0 else -n                                     # the side toward the middle
            a = roll * min(1, 3 * t[i])
            e, n = q * math.cos(a) + n * math.sin(a), n * math.cos(a) - q * math.sin(a)
            y = u[i] * half
            f = y / rho[i]
            wave = ripple * L * np.sin(2 * math.pi * (1.7 * t[i] + phase + .3 * (x > 0))) * x ** 2 * min(1, 3 * t[i])
            V.append(P[i] + e * (rho[i] * np.sin(f))[:, None] + n * (rho[i] * (1 - np.cos(f)) + wave)[:, None])
        v = (cell // 4 + 1 - (s.edge + t * (1 - 2 * s.edge))) / 2
        s.grid(np.array(V), np.stack([uu, np.broadcast_to(v[:, None], uu.shape)], -1), tint, W0 + np.stack([0 * t, .01 * t, 0 * t, .2 + .5 * t], 1))

    def knob(s, at, axis, r, high, strip, W0, n=9, rings=4, tint=ONE):
        """A small dome: the middle of a daisy, a calyx, a seed vessel."""
        b = unit(np.cross(axis, (.31, .95, .05)))
        c = np.cross(axis, b)
        a = np.arange(n + 1) / n * 2 * math.pi
        t = np.linspace(0, 1, rings + 1)
        R, Z = r * np.cos(t * math.pi / 2) ** .8, high * np.sin(t * math.pi / 2)
        V = at + (b * np.cos(a)[:, None] + c * np.sin(a)[:, None])[None] * R[:, None, None] + axis * Z[:, None, None]
        u = (3 + (strip + .06 + .88 * np.arange(n + 1) / n) / 4) / 4
        U = np.stack([np.broadcast_to(u, V.shape[:2]), np.broadcast_to(.55 + .4 * t[:, None] * r * 12, V.shape[:2])], -1)
        m, i = n + 1, (np.arange(rings)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
        N = norm(V - (at - axis * max(0, r - high)))
        s.add(V, N, U, tint, W0, np.concatenate([np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]))

    def disc(s, at, axis, turn_, cell, upper, across, cup, wave, W0, tint=ONE, n=15, rings=(0., .16, .58, 1.0)):
        """A small flower of five lobes from one picture."""
        b = unit(UP - axis * (axis @ UP) + 1e-6)
        c = np.cross(b, axis)
        b, c = b * math.cos(turn_) + c * math.sin(turn_), c * math.cos(turn_) - b * math.sin(turn_)
        a = np.arange(n + 1) / n * 2 * math.pi + math.pi / 2
        rr = np.array(rings)[:, None] * (1 + .0 * a)
        x, y = rr * np.cos(a), rr * np.sin(a)
        fold = np.cos(5 * (a - math.pi / 2))
        lift = cup * (rr ** 1.5) - .05 * (rr == 0) + wave * rr ** 2 * (.5 * fold + .5 * np.sin(2 * a + turn_ * 9))
        V = at + across / 2 * (x[..., None] * c + y[..., None] * b + lift[..., None] * axis)
        U = np.stack([(cell % 4 + .5 + x / 2 / 1.03) / 4, (cell // 4 + 1 - (.5 * upper + .25 + y / 4 / 1.03)) / 2], -1)
        s.grid(V[:, ::-1], U[:, ::-1], tint, W0 + np.stack([0 * rr[:, 0], .01 * rr[:, 0], 0 * rr[:, 0], .2 + .5 * rr[:, 0]], 1))

    # ------------------------------------------------------------ tulips in a vase
    def bloom(s, at, axis, open_, W0, lost=0, turn_=0.):
        """open_: 0 a bud, .3 as in the first days, 1 flat."""
        r, dead = s.rng, s.state == "dead"
        cell = 4 if s.state == "fresh" else 6 if dead else 5
        o = open_
        for ring in (1, 0):
            for i in range(3):
                z = r.normal(size=5)
                if ring * 3 + i < lost:
                    continue
                p = o + .05 * z[0]
                up = np.array((78, 40 + 26 * p, 2 + 50 * p, -9 + 62 * p, -24 + 92 * p)) - (0, 7, 8, 7, 5) * np.array(1 - ring)
                if dead:
                    up = up + np.array((0, 10, 30, 45, 75)) * abs(z[1]) * .8
                s.petal(at, axis, turn_ + (i + ring * .5) * 2 * math.pi / 3 + .05 * z[2], cell, up, W0, size=(1.0 if ring else .95) * (1 + .03 * z[3]) * (.8 if dead else 1), r0=.0016 + .0022 * ring, roll=(.10 if ring else .02) + .02 * z[4],
                        ripple=.012 + .02 * o + .05 * dead, tint=np.clip(ONE * (1 - .07 * abs(z[0])), 0, 1), tight=1.05 + .9 * o, phase=abs(z[1]) % 1)
        brown = 2 if dead else 0
        s.knob(at - axis * .001, axis, .0036, .004, brown, W0, 7, 2)
        if open_ > .25 or lost:
            s.tube(at + axis * np.array((.0, .010, .019, .0225))[:, None], .0030, .0032, brown, ONE, W0, 6)
            for i in range(3):                                         # what is left of its three seams spreads on top
                a = i * 2.094 + turn_
                b = unit(np.cross(axis, (.31, .95, .05)))
                e = b * math.cos(a) + np.cross(axis, b) * math.sin(a)
                s.tube(at + axis * .0215 + np.array([e * .0005, e * .0032 + axis * .0008, e * .0048 - axis * .0006]), .0016, .0008, 1 if not dead else 2, ONE, W0, 4)
            for i in range(6):
                a = i * 1.047 + turn_ + .3
                b = unit(np.cross(axis, (.31, .95, .05)))
                e = b * math.cos(a) + np.cross(axis, b) * math.sin(a)
                q = at + e * .0042 + (e * .22 + axis) * .011
                s.tube(np.array([at + e * .003, q]), .0007, .0005, 2 if dead else 3, ONE, W0, 3)
                g = unit(axis + e * (.15 + .5 * r.random()))
                s.tube(np.array([q - g * .001, q + g * .003, q + g * .0085, q + g * .0100]), .0013, .0008, 2 if dead else 3, ONE, W0, 4)

    def tulips(s):
        k, r, q = s.k, s.rng, s.q
        s.ground, s.tall = False, .45
        neck, mouth = q["neck"], q["mouth"]
        n = q["stems"]
        for i in range(n):
            a = i * 2.39996 + .35 * r.normal() + .4
            e = np.array((math.cos(a), math.sin(a), 0)) * math.sqrt((i + .35) / n)
            z = r.normal(size=6)
            old = s.state != "fresh"
            p = np.array((0, 0, neck)) + e * mouth * .72
            d = unit(UP + e * (.50 + .07 * z[0]) + .10 * s.light * (1, 1, 0))
            L = q["long"] * (1 - .10 * np.linalg.norm(e)) * (1 + .09 * z[1])
            back = p - d * .07                                         # into the vase, where the water is
            back[:2] *= .7
            weak = dict(fresh=.32, thirsty=1.25 + .5 * abs(z[2]), dead=2.6)[s.state]
            P, D = s.bend(p, d, L, 12, weak * (.5 + .9 * np.linalg.norm(e)), 1.3)
            for j in range(len(P)):                                    # cut tulips go on growing toward the light
                f = j / 12
                P[j] += s.light * (1, 1, .3) * L * .10 * f ** 2 * (1.5 if s.state == "thirsty" else 1)
            D = norm(np.gradient(P, axis=0))
            phase = r.random()
            W0 = np.array((0, .03, phase, 0))
            W = np.stack([np.zeros(13), .12 * np.linspace(0, 1, 13), np.full(13, phase), np.zeros(13)], 1)
            brown = 2 if s.state == "dead" else 0
            s.tube(np.r_[[back], P], k["stalk_r"], k["stalk_r"] * .80, brown, ONE * (1 - .06 * abs(z[3])), np.r_[W[:1], W] * 1., 7, (0, .05))
            bud = i in q.get("buds", ())
            open_ = dict(fresh=.20 + .10 * z[4] * .5 - (.24 if bud else 0), thirsty=.80 + .12 * z[4] - (.38 if bud else 0), dead=.95)[s.state]
            lost = dict(fresh=0, thirsty=(0, 3, 0, 1, 5, 0, 0, 2)[i % 8], dead=(4, 6, 2, 5, 6, 3, 6, 4)[i % 8])[s.state]
            s.bloom(P[-1], D[-1], open_, W0 + (0, .12, 0, .05), lost, 6.28 * phase)
            for c in range(1 if i % 3 else 2):                         # leaves clasp the stem low down and turn away from it
                f = (.02, .20)[c]
                at = np.array([np.interp(f * 12, np.arange(13), P[:, j]) for j in range(3)])
                b = a + 1.6 * (c * 2 - 1) + .8 * r.normal()
                o = np.array((math.cos(b), math.sin(b), 0))
                age = (.75, .35)[c] if old else .5
                cell, tint, slack = s.look(age)
                hang = 1 + k["slack"] * slack
                s.blade(at - D[1] * .012, unit(UP * 1.0 + o * .42 + e * .25), .25 * r.normal(), k["size"] * (1.0, .72)[c] * r.uniform(.85, 1.08), cell, .55 * hang, k["cup"], .5 * r.normal() + .4 * slack, k["ripple"] * (1 + slack), tint,
                        W0, r.random(), 1.6)
        for i in range(q.get("fallen", 0) if s.state != "fresh" else 0):      # on the table round the vase
            r = s.luck
            a, far = 6.28 * r.random(), r.uniform(.065, .155)
            at = np.array((math.cos(a) * far, math.sin(a) * far, .0035))
            lie = 30 + 30 * r.random()
            s.petal(at, UP, a - math.atan2(.31, -.95) + r.uniform(-1.2, 1.2), 5 if s.state == "thirsty" else 6, (90 + lie * .0, 88, 82 - lie * .5, 74 - lie, 60 - lie), W0 * 0, size=.92, r0=0, ripple=.03, tint=ONE * r.uniform(.85, 1), tight=3., shape=(7, 8), phase=r.random())

    # ------------------------------------------------------------ violets
    def violet(s):
        k, rng = s.k, s.rng
        s.clump()
        dead = s.state == "dead"
        for i in range(s.q["flowers"]):
            z = rng.normal(size=6)
            a = i * 2.39996 + .5 * z[0]
            e = np.array((math.cos(a), math.sin(a), 0))
            f = math.sqrt((i + .5) / s.q["flowers"])
            d = unit(UP + e * (.50 * f) + .22 * s.light * (1, 1, 0))
            lie = dict(fresh=.35, thirsty=2.2, dead=3.4)[s.state] * (1 + .3 * z[1] * (s.state != "fresh"))
            p = e * .008 + UP * .012
            P, D = s.bend(p, d, (.070 + .012 * z[2]) * s.size / .9 * (1.12 - .2 * f), 7, max(.1, lie), .8)
            W0 = np.array((0, .05, rng.random(), 0))
            s.tube(P, .0012, .0009, 2 if dead else 0, ONE, W0, 5)
            for j in range(2 if i % 2 else 1):                         # one or two flowers on each stalk, and a bud
                at = P[-1]
                ax = unit(D[-1] * .5 + s.light * .55 + e * .55 + .35 * rng.normal(size=3) + (0, 0, -.9 if s.state != "fresh" else 0))
                b = unit(D[-1] + e * (.4 + .7 * j) + .5 * rng.normal(size=3))
                q = at + b * (.012 + .010 * j)
                s.tube(np.array([at - D[-1] * .001, at + b * .005, q]), .0008, .0007, 2 if dead else 0, ONE, W0, 4)
                u = rng.random()
                if u < .12:
                    s.knob(q - b * .001, b, .0026, .0055, 2 if dead else 0, W0, 8, 3, ONE * .9)
                    continue
                up = int(s.state != "fresh" or u > .88)
                s.disc(q + ax * .001, ax, .5 * rng.normal(), 6 if dead else 4, up, k["flower"]["across"] * rng.uniform(.82, 1.08) * (.72 if dead else .9 if up else 1), dict(fresh=.16, thirsty=.55, dead=1.1)[s.state] + .1 * rng.random(), .10 + .15 * up, W0)
                if not dead:
                    c = unit(np.cross(ax, UP) + 1e-4)
                    for h in (-1, 1):                                  # two fat yellow bags of pollen
                        o = q + ax * .0012 + c * h * .0011
                        s.tube(np.array([o, o + ax * .0011, o + ax * .0022]), .0011, .0006, 3, ONE, W0, 4)

    # ------------------------------------------------------------ daisies
    def head(s, at, axis, W0, size=1., open_=1., fine=False):
        k, rng, dead, old = s.k, s.rng, s.state == "dead", s.state == "thirsty"
        n, r = 23, k["disc"] * size
        shape = (7, 8) if fine else (4, 5)
        for i in range(n):
            z = rng.normal(size=5)
            if dead and z[0] > .1 or old and z[0] > 1.5:
                continue
            out = 80 + 3.5 * z[1] - 58 * (1 - open_) + (24 + 12 * z[2] if old else 50 + 30 * abs(z[2]) if dead else 0)
            fall = 13 + 5 * abs(z[4])                                  # they rise a little from the middle and bend down toward the end
            s.petal(at + axis * .0004, axis, i * 2 * math.pi / n + .035 * z[3], 6 if dead else 5 if old or z[0] > 2.3 else 4, (out - 12, out - 3, out + .4 * fall, out + fall, out + 1.7 * fall), W0, size=size * (1 + .035 * z[2]),
                    r0=r * .55, roll=.20 + .02 * z[0], ripple=.006 * z[3] if fine else 0, strip=int(z[1] > 0), shape=shape, tight=9., tint=np.clip(ONE * (1 - .05 * abs(z[3])), 0, 1), phase=abs(z[4]) % 1)
        a, b = (28, 7) if fine else (14, 4)                            # the middle: a low dome that is flat, and a little sunk, in the center
        t = np.linspace(0, 1, b + 1)
        q = unit(np.cross(axis, (.31, .95, .05)))
        c = np.cross(axis, q)
        th = np.arange(a + 1) / a * 2 * math.pi
        R, Z = t ** .85, np.sqrt(np.clip(1 - t ** 3.2, 0, 1)) - .22 * np.exp(-(t / .34) ** 2)
        x, y = R[:, None] * np.cos(th), R[:, None] * np.sin(th)
        V = at + r * (x[..., None] * q + y[..., None] * c) + axis * (Z[:, None, None] * .0030 * size + .0004)
        U = np.stack([(3.5 + x / 2 / 1.06) / 4, (1 - (.5 * (old or dead) + .25 + y / 4 / 1.06)) / 2], -1)
        s.grid(V, U, ONE if not dead else ONE * .7, W0 + (0, 0, 0, .1))
        s.knob(at + axis * .0004, -axis, r * .96, .0044 * size, 2 if dead else 0, W0, 16 if fine else 9, 4 if fine else 2)      # the green cup that holds it from below

    def daisy(s):
        k, rng, q = s.k, s.rng, s.q
        cut = q.get("cut")
        if cut:
            s.ground, s.tall = False, .25
        else:
            s.clump()
        for i in range(q["flowers"]):
            z = rng.normal(size=8)
            a = i * 2.39996 + .5 * z[0]
            e = np.array((math.cos(a), math.sin(a), 0))
            f = math.sqrt((i + .5) / q["flowers"])
            L = q["high"] * (1.06 - .30 * f + .10 * z[1])
            if cut:
                p, top = UP * cut, UP * (cut + L) + .010 * s.light * (1, 1, 0)
                way, side = unit(UP + .22 * e), .007 * np.cross(UP, e)
            else:                                                      # each rises from a rosette of its own, leans out and turns up again
                p = e * (.010 + .034 * f) * s.size + .006 * np.array((z[2], z[3], 0)) - UP * .004
                top = p + UP * L + e * L * (.10 + .30 * f) + .05 * L * np.array((z[4], z[5], 0)) + .10 * L * s.light * (1, 1, 0)
                way, side = unit(UP * .9 + e * (.35 + .35 * f) + .16 * np.array((z[5], z[6], 0))), .09 * L * z[7] * np.cross(UP, e)
            g = np.linspace(0, 1, 11)[:, None]
            P = (1 - g) ** 3 * p + 3 * (1 - g) ** 2 * g * (p + way * L * .38) + 3 * (1 - g) * g ** 2 * (top - UP * L * .30 + side) + g ** 3 * top
            D = norm(np.gradient(P, axis=0))
            if s.state != "fresh":                                     # the neck gives way first
                h = dict(thirsty=.30, dead=.12)[s.state]
                m = int(h * 10)
                Q, E = s.bend(P[m], D[m], L * (1 - h), 10 - m, dict(thirsty=1.7, dead=2.6)[s.state] * (.6 if cut else 1) * (1 + .25 * z[2]), 1.6)
                P[m:], D[m:] = Q, E
            ph = rng.random()
            W0 = np.array((0, .03, ph, 0))
            sway = np.stack([np.zeros(11), .14 * np.linspace(0, 1, 11) ** 1.5, np.full(11, ph), np.zeros(11)], 1)
            s.tube(P, .0015, .0010, 2 if s.state == "dead" else 0, ONE, sway, 9 if cut else 5)
            ax = unit(D[-1] + ((1.1 if cut else .55) * s.light * (1, 1, .6) if s.state == "fresh" else 0))
            s.head(P[-1], ax, W0 + (0, .14, 0, .05), 1 + .06 * z[3], 1 if i % 7 != 6 else .35, bool(cut))
            for j in range(3):                                         # the leaves on a stalk are smaller and clasp it
                g = (.14 + .22 * j + .03 * rng.normal()) if not cut else .22 + .20 * j
                at = np.array([np.interp(g * 10, np.arange(11), P[:, c]) for c in range(3)])
                b = a + j * 2.4
                o = np.array((math.cos(b), math.sin(b), 0))
                cell, tint, slack = s.look(.8 - .6 * g)
                s.blade(at, unit(UP * .8 + o), .2 * rng.normal(), k["size"] * (.58 - .46 * g) * (.8 if cut else 1), cell, .6 * (1 + k["slack"] * slack), .5, .3 * rng.normal(), k["ripple"], tint, W0, rng.random(), 1.4, 1.)

    # ------------------------------------------------------------ a fern
    def fern(s):
        """Fronds in a ring that lean out like the sides of a funnel. Each is a rib with pairs of feathers, longest a third of the way up."""
        k, rng, n = s.k, s.rng, s.q["fronds"]
        s.tall = .6 * s.size
        dead, old = s.state == "dead", s.state == "thirsty"
        for i in range(n):
            z, luck = rng.normal(size=8), s.luck.random(3)
            age = (i + .5) / n
            a = i * 2.39996 + .22 * z[0]
            a += .25 * math.sin(math.atan2(s.light[1], s.light[0]) - a) * math.hypot(*s.light[:2])
            o = np.array((math.cos(a), math.sin(a), 0))
            lean = math.radians(k["hold"][0] + (k["hold"][1] - k["hold"][0]) * age ** .8 + 6 * z[1])
            L = k["frond"] * s.size * (.72 + .36 * math.sin(math.pi * min(1, .25 + .8 * age))) * (1 + .07 * z[2])
            slack = 0 if s.state == "fresh" else 1.3 + 1.2 * luck[0] if old else 3. + 1.5 * luck[0]
            p = o * .020 * s.size * (.4 + .6 * age) + UP * (.012 * s.size * (1 - age))
            rows = 16
            P, D = s.bend(p, unit(UP * math.cos(lean) + o * math.sin(lean)), L, rows, k["give"] * (.75 + .6 * age) * (1 + k["slack"] * slack), 1.3)
            sway = .05 * L * np.cumsum(np.r_[0, np.full(rows, 1 / rows)]) ** 2 * z[3]
            P = P + np.cross(UP, o) * sway[:, None]
            D = norm(np.gradient(P, axis=0))
            t = np.linspace(0, 1, rows + 1)
            brown = 2 if dead else 0
            W0 = np.array((0, .0, rng.random(), 0))
            W = W0 + np.stack([0 * t, .22 * L * t ** 1.5, 0 * t, .1 * t], 1)
            s.tube(P[::2], k["stalk_r"] * s.size ** .5 * 1.1, .0004, brown, ONE, W[::2], 4)
            if s.size > .6:
                s.tube(P[:3] + .0002 * o, k["stalk_r"] * s.size ** .5 * 1.45, k["stalk_r"] * s.size ** .5 * 1.0, 3, ONE * (1 if not dead else .7), W[:3], 5)      # brown scales at its foot
            m = k["pairs"] if s.size > .6 else k["pairs"] - 5
            tone = (1 - .30 * luck[1]) * (1 - .12 * (1 - age))
            for j in range(m):
                f = k["stalk"] + (1 - k["stalk"]) * (1 - (1 - (j + .3) / m) ** 1.12)
                g = (f - k["stalk"]) / (1 - k["stalk"])
                long = (.52 + .48 * min(1, g / .30)) if g < .30 else (1 - ((g - .30) / .70) ** 1.55) * .97 + .03
                size = k["size"] * L / k["frond"] * long * 1.22
                d = unit(np.array([np.interp(f, t, D[:, c]) for c in range(3)]))
                at = np.array([np.interp(f, t, P[:, c]) for c in range(3)])
                across = unit(np.cross(d, UP) + 1e-6)
                up = np.cross(across, d)
                up = up if up @ UP >= 0 else -up
                for h in (-1, 1):
                    q = rng.normal(size=4)
                    u = s.luck.random(2)
                    if dead and u[0] < .12 or size < .006:
                        continue
                    cell = (0, 4)[(j + (h > 0)) % 2]
                    if age < .18:
                        cell = 3
                    if dead:
                        cell = 2
                    elif old:
                        dry = g + .45 * luck[2] + .22 * age - .62 + .16 * (u[0] - .5) + .10 * h * (luck[1] - .5)      # from the tip inward, each frond in its own time, one side ahead of the other
                        cell = 2 if dry > .40 else 5 if dry > .20 else 1 if dry > .06 else cell
                    elif age > .86:
                        cell = 5 if u[0] < .30 + .5 * (1 - g) else 1
                    elif u[0] < .008:
                        cell = 1
                    ang = math.radians(80 - 32 * g ** 1.5 + 4 * q[0])
                    e = unit(across * h * math.sin(ang) + d * math.cos(ang) + up * (.16 - .10 * g + .05 * q[1] - .42 * min(1.5, slack)))
                    s.feather(at + d * .003 * h * s.size, e, up, h, size * (1 + .04 * q[2]) * (.9 if dead else 1), cell, ONE * np.clip(tone + .05 * q[3], .3, 1), W0 + np.array((0, .22 * L * f ** 1.5, 0, .1 * f)), .28 + .4 * min(2, slack), .22 + .05 * q[1] + .3 * min(2.5, slack), d)
            # the last feather points ahead
        for i in range(s.q["rolled"]):                                 # young fronds still rolled up like the head of a violin
            if s.state != "fresh":
                break
            z = rng.normal(size=4)
            a = i * 2.2 + .5 + .3 * z[0]
            o = np.array((math.cos(a), math.sin(a), 0))
            high, r = (.16 - .05 * i) * s.size, .012 * s.size
            g = np.linspace(0, 1, 9)[:, None]
            stem = o * .010 * s.size + UP * high * g - o * .012 * s.size * np.sin(g * 2.5)
            th = np.linspace(0, 3.6 * math.pi, 22)[1:]
            R = r * np.exp(-th / 7.0)
            c = stem[-1] - (-o) * r * 0
            roll = np.array([c - o * (r - x * math.cos(y)) * 1. + UP * x * math.sin(y) for x, y in zip(R, th)])
            line = np.r_[stem, roll]
            W0 = np.array((0, .02, rng.random(), 0))
            s.tube(line, .0030 * s.size ** .5, .0016 * s.size ** .5, 0, ONE, W0, 6)
            s.tube(stem[:6] - o * .0003, .0036 * s.size ** .5, .0034 * s.size ** .5, 3, ONE, W0, 6)

    def feather(s, p, d, up, hand, size, cell, tint, W0, give, fold, ahead, rows=None, wide=None):
        """One feather: a card of two halves that meet in a shallow groove and bend down toward the tip."""
        k = s.k
        rows = rows or (2 if size > .05 * s.size and not s.far else 1)
        P, D = s.bend(p, d, size, rows, give, .8)
        side = unit(ahead - d * (ahead @ d))
        n = np.cross(side, d)
        n = n if n @ up > 0 else -n
        cols = np.array((-1, 0, 1.)) * (1 if np.cross(D[0], n) @ side > 0 else -1)
        half = (wide or k["wide"]) / 2 * size
        V = P[:, None] + side * (cols[:, None] * half * math.cos(fold)) + n * (np.abs(cols)[:, None] * half * math.sin(fold))
        t = np.linspace(.002, .998, rows + 1)
        U = np.stack([np.broadcast_to((cell % 4 + .5 + .498 * np.array((-1, 0, 1.))) / 4, (rows + 1, 3)), np.broadcast_to(((cell // 4 + 1 - t) / 2)[:, None], (rows + 1, 3))], -1)
        s.grid(V, U, tint, W0 + np.stack([0 * t, .3 * size * t, 0 * t, .15 + .6 * t], 1))

    # ------------------------------------------------------------ a herb with many stems, and a tomato
    def bush(s):
        """Stems with pairs of leaves, each pair across the one below; shoots grow from where the lower leaves sit."""
        k, rng, q = s.k, s.rng, s.q
        s.tall = q["high"]
        slack = dict(fresh=0, thirsty=1.3, dead=2.2)[s.state]

        def shoot(p, d, L, nodes, turn_, W0, main, size):
            P, D = s.bend(p, d, L, 8, .25 * (1 + k["slack"] * slack) * (1 + .6 * rng.random()), .8)
            n = nodes
            s.tube(P[::2], k["stalk_r"] * (1 if main else .6) * (.6 + .4 * s.size), k["stalk_r"] * .45, 2 if s.state == "dead" else 0, ONE, W0 + np.stack([np.zeros(5), .2 * L * np.linspace(0, 1, 5), np.zeros(5), np.zeros(5)], 1), 5 if main else 4)
            for j in range(n):
                f = ((j + 1.) / n) ** .88 if main else .35 + .65 * (j + 1) / n
                at = np.array([np.interp(f * 8, np.arange(9), P[:, c]) for c in range(3)])
                e = unit(np.array([np.interp(f * 8, np.arange(9), D[:, c]) for c in range(3)]))
                a = turn_ + j * math.pi / 2 + .2 * rng.normal()
                b = unit(np.cross(e, (math.cos(a), math.sin(a), .01)))
                grow = (.55 + .6 * math.sin(math.pi * min(1, .2 + .75 * f))) * (1 if f < .95 else .55)
                for h in (-1, 1):
                    z = rng.normal(size=3)
                    cell, tint, loose = s.look((1 - f) * (.95 if main else .6))
                    if s.luck.random() < dict(fresh=.0, thirsty=.06, dead=.35)[s.state]:
                        continue
                    out = unit(b * h + e * (.35 + .5 * f) + .15 * s.light + .15 * z - UP * .25 * slack)
                    s.blade(at, out, .25 * z[0], k["size"] * s.size * size * grow * (1 + .08 * z[1]), cell, k["bend"][1] * (1 + k["slack"] * loose), k["cup"] * (1 + .6 * loose), .2 * z[2], k["ripple"], tint * (.82 + .18 * f), W0 + (0, .2 * L * f, 0, .1), rng.random())
                    if main and j < n * .62 and L > .10 and q.get("bushy", 1) > rng.random():
                        shoot(at, unit(e + .75 * b * h + .1 * rng.normal(size=3)), L * (1 - f) * .62 + .03, 2, a + .8, W0, False, size * .72)

        for i in range(q["stems"]):
            a = i * 2.4 + .4 * rng.normal()
            o = np.array((math.cos(a), math.sin(a), 0))
            r = .032 * s.size * math.sqrt(i / max(1, q["stems"]))
            shoot(o * r, unit(UP + o * (.10 + .32 * (i > 0)) + .06 * s.light * (1, 1, 0)), q["high"] * rng.uniform(.82, 1.05), q["nodes"], rng.uniform(0, 3), np.array((0, .0, rng.random(), 0)), True, 1)

    def ball(s, at, r, strip, W0):
        """A fruit: a little flat, hanging."""
        n, m = (5, 3) if s.far else (9, 6)
        t, a = np.linspace(0, math.pi, m + 1), np.arange(n + 1) / n * 2 * math.pi
        R, Z = np.sin(t) * (1 - .0 * t), -np.cos(t) * .86 - .10 * np.exp(-((math.pi - t) / .35) ** 2)
        N = np.stack([R[:, None] * np.cos(a), R[:, None] * np.sin(a), np.broadcast_to(Z[:, None], (m + 1, n + 1))], -1)
        U = np.stack([np.broadcast_to((2 + (strip + .06 + .88 * np.arange(n + 1) / n) / 4) / 4, (m + 1, n + 1)), np.broadcast_to((.99 - .48 * np.linspace(0, 1, m + 1))[:, None], (m + 1, n + 1))], -1)
        i = (np.arange(m)[:, None] * (n + 1) + np.arange(n)).reshape(-1)
        s.add(at + r * N, norm(N), U, ONE, W0, np.concatenate([np.stack([i, i + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + n + 1], 1)]))

    def tomato(s):
        """One stem led up a string, its side shoots pinched off; leaves of many leaflets, and trusses that ripen from below."""
        k, rng, q = s.k, s.rng, s.q
        high, dead, old = q["high"], s.state == "dead", s.state == "thirsty"
        s.tall, young = high, high < .5
        g = np.linspace(0, 1, max(8, int(high / .05)))
        ph = rng.uniform(0, 6.28)
        wob = .012 * min(1, high)
        P = np.stack([wob * np.sin(g * high * 9 + ph) * np.minimum(1, g * 6), wob * np.cos(g * high * 7 + ph) * np.minimum(1, g * 6), g * high - .005], 1)
        P[:, :2] += s.light[:2] * (.05 * np.clip((g - .85) / .15, 0, 1) ** 2)[:, None]
        if dead or old:                                                # its head hangs
            m = int(len(P) * .88)
            Q, _ = s.bend(P[m], unit(UP + .3 * s.light), (1 - g[m]) * high, len(P) - 1 - m, 2.4 if old else 3.2, .5)
            P[m:] = Q
        n = len(P)
        sway = np.stack([0 * g, .25 * high * g ** 1.5, np.full(n, ph / 6.28), 0 * g], 1)
        s.tube(P, .0064 * min(1, .55 + high * .35), .0026, 2 if dead else 0, ONE, sway, 6)
        if q.get("stake"):                                             # a stick in the soil behind it, and soft ties
            at = np.array((-.024 * s.light[0] / max(.05, math.hypot(*s.light[:2])), -.024 * s.light[1] / max(.05, math.hypot(*s.light[:2])), 0))
            s.tube(np.array([at + UP * z for z in (-.03, q["stake"])]), .0052, .0046, 3, ONE, np.zeros(4), 5 if s.far else 7)
            s.tube(np.array([at + UP * q["stake"], at + UP * (q["stake"] + .0005)]), .0046, .0001, 3, ONE, np.zeros(4), 5 if s.far else 7)
            for z in np.arange(.22, min(high, q["stake"]) - .05, .27):
                c = np.array([np.interp(z, P[:, 2], P[:, a]) for a in (0, 1)] + [z])
                d = c - at - UP * z
                f = math.hypot(d[0], d[1])
                d = d / f
                w = np.linspace(0, 2 * math.pi, 5 if s.far else 13)
                ring = at + UP * (z + .004 * np.sin(w))[:, None] + np.outer(f / 2 + (f / 2 + .0075) * np.cos(w), d) + np.outer(.0085 * np.sin(w), np.cross(UP, d))
                s.tube(ring, .0016, .0016, 3, ONE * .55, np.array((0, .25 * high * (z / high) ** 1.5 * .5, ph / 6.28, 0)), 3 if s.far else 4)
        x, i, first = (.20 if high > 1.2 else .05 if not young else .03), 0, high > 1.2
        while x < high * .985:
            f = x / high
            at = np.array([np.interp(f, g, P[:, c]) for c in range(3)])
            e = unit(np.array([np.interp(min(1, f + .03), g, P[:, c]) - np.interp(max(0, f - .03), g, P[:, c]) for c in range(3)]))
            a = ph + i * 2.39996 + .3 * rng.normal()
            o = np.array((math.cos(a), math.sin(a), 0))
            z, luck = rng.normal(size=5), s.luck.random(3)
            W0 = np.array((0, .25 * high * f ** 1.5 + .02, (ph / 6.28 + .1 * i) % 1, 0))
            grow = min(1, .30 + (high - x) / (.45 if not young else .16)) * (1 if not young else .62) * (1 - .15 * (1 - f) * first)
            slack = 0 if not (old or dead) else .7 + .8 * luck[0] if old else 1.8
            cell = 2 if dead or old and luck[1] < .15 else 1 if f < .22 and luck[1] < .6 and high > .6 or old and luck[1] < .6 else 3 if grow < .5 else 0
            d = unit(o + UP * (.55 + .5 * f - .35 * slack) * 1. + .25 * s.light * (1, 1, 0) + .25 * z[3] * np.array((-o[1], o[0], 0)))
            size = k["leaf"] * grow * (1 + .16 * z[0]) * (.85 if dead else 1)
            if not (dead and luck[2] < .2):
                up = unit(UP - d * d[2] + .2 * s.light + 1e-6)
                s.feather(at + o * .003, d, up, 1, size, cell, ONE * np.clip(.90 - .18 * (1 - f) + .06 * z[1], .4, 1), W0, 1.1 + .9 * slack, .30 + .10 * z[2] + .4 * slack, np.cross(UP, d) + .15 * z[3] * UP, rows=2 if s.far else 5, wide=.5)
            if not young and i % 4 == 2 and x > .25 and f < .95:       # a truss opposite the leaf
                o2 = -o + .5 * np.array((-o[1], o[0], 0)) * (1 if z[4] > 0 else -1)
                ripe = f
                if ripe > .78:
                    T, _ = s.bend(at, unit(o2 + UP * .5), .07, 4, .8, 0)
                    s.tube(T, .0016, .0009, 2 if dead else 0, ONE, W0, 4)
                    for j in range(5 if not dead else 0):
                        p = T[2 + j % 3] + .012 * rng.normal(size=3)
                        s.disc(p, unit(o2 + .6 * rng.normal(size=3) - .2 * UP), rng.uniform(0, 6.28), 4, int(old), k["flower"]["across"], -.25, .05, W0, ONE, *((5, (0., 1.)) if s.far else (10, (0., .5, 1.))))
                else:
                    T, _ = s.bend(at, unit(o2 + UP * .15), .125, 6, 2.0, 0)
                    s.tube(T, .0022, .0014, 2 if dead else 0, ONE, W0, 4)
                    for j in range(5):
                        b = np.cross(unit(T[min(6, j + 2)] - T[j + 1]), UP)
                        r = k["fruit"] * rng.uniform(.82, 1.1) * (1.05 - .09 * j) * (.75 if dead else 1) * (1 - .45 * step_(.55, .78, ripe))
                        hang = T[j + 2] + (r * .95 * (1 if j % 2 else -1)) * unit(b + 1e-6) - UP * r * .75
                        strip = 3 if ripe * 1.0 + .05 * j + .05 * rng.normal() < .40 else 2 if ripe + .05 * j < .48 else 1 if ripe + .05 * j < .55 else 0
                        if dead and luck[j % 3] < .4:
                            continue
                        s.ball(hang, r, strip, W0 + (0, 0, 0, .05))
                        s.tube(np.array([T[j + 2], hang + UP * r * .80]), .0011, .0013, 2 if dead else 0, ONE, W0, 3)
                        if not s.far:
                            for h in range(5):                         # the green star on top of it
                                w = h * 1.257 + j
                                u = np.array((math.cos(w), math.sin(w), 0))
                                s.tube(np.array([hang + UP * r * .79, hang + UP * r * .84 + u * r * .35, hang + UP * r * .80 + u * r * .75]), .0016, .0003, 2 if dead else 0, ONE, W0, 3)
            x += (.050 if not young else .034) * rng.uniform(.85, 1.15) * (.6 + .4 * grow)
            i += 1

    # ------------------------------------------------------------ a cover for the ground
    def cover(s):
        """Shoots that creep over the soil in all directions, each a sprig in one picture, and between them upright ones with single leaves."""
        k, rng, q = s.k, s.rng, s.q
        s.tall, R, dead = .12, q["reach"], s.state == "dead"
        cols = np.array((-1, 0, 1.))
        more = q["shoots"] * 2 if s.far else 0                         # flat sprigs in the place of upright shoots
        for i in range(q["sprigs"] + more):
            z = rng.normal(size=4)
            j, n = (i, q["sprigs"]) if i < q["sprigs"] else (i - q["sprigs"] + .4, more)
            a, far = j * 2.39996, R * .92 * math.sqrt((j + .3) / n) * (1 + .08 * z[0])
            b = a + 1.2 * z[1]
            o = np.array((math.cos(b), math.sin(b), 0))
            p = np.array((math.cos(a) * far, math.sin(a) * far, .006 + .020 * rng.random())) - o * .07
            L = k["sprig"] * (1 + .10 * z[2])
            rows = 2 if s.far else 4
            P, D = s.bend(p, unit(o + UP * (.25 + .15 * z[3])), L, 3, .35 * (1 if s.state == "fresh" else 2), 0)
            side = unit(np.cross(UP, o) + .22 * rng.normal(size=3))
            cell = 2 if dead or s.state == "thirsty" and rng.random() < .22 else (3, 6)[i % 2]
            P = P[[0, 3]] if s.far else P
            V = P[:, None] + side * cols[:, None] * L / 4 * .98 + UP * (.10 * L * np.abs(cols))[None, :, None]
            t = np.linspace(.01, .99, rows)
            U = np.stack([np.broadcast_to((cell % 4 + .5 + .49 * cols) / 4, (rows, 3)), np.broadcast_to(((cell // 4 + 1 - t) / 2)[:, None], (rows, 3))], -1)
            s.grid(V, U, ONE * rng.uniform(.52, .75), np.array((0, .03, rng.random(), .1)))
        for i in range(0 if s.far else q["litter"]):                                   # dry leaves that fell from above and lie on the soil
            a, far = rng.uniform(0, 6.28), R * .9 * math.sqrt(rng.random())
            o = np.array((math.cos(a * 7), math.sin(a * 7), 0))
            s.blade(np.array((math.cos(a) * far, math.sin(a) * far, .009 + .002 * i)), unit(o + .05 * UP), .3 * rng.normal(), .058 * rng.uniform(.8, 1.15), 1, .1, .5 + .4 * rng.random(), .8 * rng.normal(), 0., np.array((.62, .34, .24)) * rng.uniform(.6, 1.), 0 * np.ones(4), 0, 1., 1.)
        for i in range(0 if s.far else q["shoots"]):                                   # short shoots stand up between them, with three pairs of leaves each
            z = rng.normal(size=5)
            a, far = i * 2.39996 + 1, R * .88 * math.sqrt((i + .4) / q["shoots"]) * (1 + .08 * z[0])
            e = np.array((math.cos(a), math.sin(a), 0))
            high = (.082 + .016 * z[1]) * (1 - .40 * (far / R) ** 2)
            P, D = s.bend(e * far + UP * .004, unit(UP + .45 * e * far / R + .25 * z[2] * np.array((-e[1], e[0], 0)) + .2 * e * z[3]), high, 4, dict(fresh=.5, thirsty=1.6, dead=2.6)[s.state], .5)
            W0 = np.array((0, .03, rng.random(), 0))
            s.tube(P[::2], k["stalk_r"], k["stalk_r"] * .7, 2 if dead else 0, ONE * .85, W0, 3)
            b = rng.uniform(0, 6.28)
            for c, g in enumerate((1.9, 3.0, 4.0)):
                at = np.array([np.interp(g, np.arange(5), P[:, x]) for x in range(3)])
                turn_ = b + c * 1.57 + .2 * rng.normal()               # each pair stands across the one below
                for h in (-1, 1):
                    o = np.array((math.cos(turn_), math.sin(turn_), 0)) * h
                    cell, tint = 0, ONE * (.72 + .09 * c + .14 * rng.random())
                    if dead:
                        cell, tint = 1, np.array((.55, .36, .30))
                    elif c == 2:
                        cell, tint = (5, tint * .62) if i % 3 == 0 else (0, tint)
                    elif rng.random() < (.05 if s.state == "fresh" else .5):
                        cell = 1
                    s.blade(at, unit(o + UP * (.25 + .30 * c + .15 * rng.normal() - (0 if s.state == "fresh" else .8))), .3 * rng.normal(), k["size"] * (1.05, 1., .70)[c] * rng.uniform(.88, 1.1), cell, .7, k["cup"], .2 * rng.normal(), .0, tint, W0, 0, 1., 1.)
        rng = np.random.default_rng(q["seed"] + 77)
        for i in range(q["flowers"] if not dead else 0):
            a, far = i * 2.39996 * 1.7 + .9, R * .75 * math.sqrt((i + .6) / q["flowers"])
            p = np.array((math.cos(a) * far, math.sin(a) * far, .03))
            ax = unit(UP * .8 + .6 * rng.normal(size=3) * (1, 1, .2) + .3 * s.light)
            P = np.array([p, p + UP * .025, p + UP * .046 + ax * .006])
            W0 = np.array((0, .04, rng.random(), 0))
            if not s.far:
                s.tube(P, .0009, .0008, 0, ONE, W0, 3)
            s.disc(P[-1], ax, rng.uniform(0, 6.28), 4, int(s.state != "fresh"), k["flower"]["across"] * rng.uniform(.9, 1.1), .10, .08, W0, ONE, *((5, (0., 1.)) if s.far else (10, (0., .5, 1.))))
