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
