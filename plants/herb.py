"""Grows kinds without wood and writes them as one model file.  python herb.py <kind>

A clump sends up its leaves one after another from the soil: the newest stand upright in the middle, older ones are longer and lean out. A vine makes a leaf at each node of its stems, on one side and then the
other, each turned to the light. Every stalk and blade is a curve that bends under its own weight. Less water means less stiffness, so a thirsty plant is the same plant with the same leaves, hanging.
Each shape comes in three states, fresh, thirsty and dead, as nodes <shape>_<state>. All are one mesh with one material.

Axes while growing: x to the right, y to the wall, z up; origin where the plant leaves the soil.
"""
import json
import math
import os
import sys

import numpy as np

import kinds
from mesh import Glb, Wood, clean, leaf_material, norm
from paint import HERE

UP = np.array((0, 0, 1.0))
SOIL = .004
POT = .010, .0135                                                     # the rim of a pot is this much wider than its soil, and stands this far above it
FRONT, RIM = .19, .05                                                  # a planter's front stands this far before the plant, and its rim this far above the soil


def turn(v, axis, a):
    return v * math.cos(a) + np.cross(axis, v) * math.sin(a) + axis * (axis @ v) * (1 - math.cos(a))


def unit(v):
    return v / max(1e-9, math.sqrt(v @ v))


class Herb:
    def __init__(s, shape, state):
        s.q, s.k, s.state = kinds.SHAPES[shape], kinds.of(shape), state
        s.rng = np.random.default_rng(s.q["seed"])                     # the same plant in every state
        s.luck = np.random.default_rng(s.q["seed"] + 500)              # and what happens to it
        s.light = unit(np.array(s.q["light"], float))
        sheet = json.load(open(os.path.join(HERE, "textures", s.k.get("sheet", s.q["kind"]) + "_leaf.json")))
        s.edge, s.wide, s.w = sheet["edge"], np.array(sheet["wide"]), Wood()
        s.size, s.wall, s.free = s.q.get("scale", 1.0), s.q.get("wall", 9), s.q.get("free", (-9, 9))
        s.boxed = s.k["form"] == "clump" and not s.q.get("pot") and not s.k.get("bed")
        if s.far and "lod" in s.k:
            s.k = dict(s.k, rows=s.k["lod"])
        getattr(s, s.k["form"])()

    # ------------------------------------------------------------ parts
    def bend(s, p, d, length, n, give, tip=0.):
        """A curve of n steps that starts at p in direction d and gives way to its weight; give: how much, tip: how much more toward its end."""
        P, D, h = [p], [d], length / max(1, n)
        for i in range(n):
            g = give * (1 + tip * i / n) / n
            d = unit(d - UP * g * (1 - .5 * max(0, -d[2])))
            q = p + d * h
            low = s.low(q[0], q[1]) + .004
            if q[2] < low and p[2] > -.01:                             # it comes to lie on the soil, or on the rim of its pot
                d = unit(np.array((d[0], d[1], max(d[2], (low - p[2]) / h))) + 1e-6)
                q = p + d * h
            if q[1] > s.wall - .012:
                d = unit(np.array((d[0] * 1.2, min(0, (s.wall - .012 - p[1]) / h), d[2])) + 1e-6)
                q = p + d * h
            if s.boxed and q[1] < .012 - FRONT and q[2] < RIM:         # the front of the planter holds it back
                d = unit(np.array((d[0] * 1.2, max(0, (.012 - FRONT - p[1]) / h), d[2])) + 1e-6)
                q = p + d * h
            p = q
            P.append(p), D.append(d)
        return np.array(P), np.array(D)

    def low(s, x, y):
        """How low a part may hang here: on the soil, over the rim of a pot, and free beyond it."""
        pot, far = s.q.get("pot"), np.hypot(x, y)
        if not s.ground:
            return np.full(np.shape(x), -9.)
        return np.full(np.shape(x), SOIL) if not pot else np.where(far < pot * .94, SOIL, np.where(far < pot + POT[0], POT[1], -9))

    def tube(s, P, r0, r1, strip, tint, far, sides=5, flutter=(0, .15)):
        if "thin" in s.k and not s.far and len(P) < 12:
            i = np.unique(np.linspace(0, len(P) - 1, min(len(P), s.k["thin"])).round().astype(int))
            P, far, sides = P[i], far[i] if np.ndim(far) == 2 else far, 4
        if s.far and "lod" in s.k:
            i = np.unique(np.linspace(0, len(P) - 1, min(len(P), 4)).round().astype(int))
            P, far, sides = P[i], far[i] if np.ndim(far) == 2 else far, 3
        D = norm(np.gradient(P, axis=0))
        a = np.cross(D[0], (.3, 1, .2))
        A = [unit(a)]
        for d in D[1:]:
            A.append(unit(A[-1] - d * (d @ A[-1])))
        A = np.array(A)
        B = np.cross(D, A)
        n, m = len(P), sides + 1
        th = np.arange(m) / sides * 2 * math.pi
        N = np.cos(th)[None, :, None] * A[:, None] + np.sin(th)[None, :, None] * B[:, None]
        t = np.linspace(0, 1, n)
        R = r0 + (r1 - r0) * t
        V = P[:, None] + N * R[:, None, None]
        u = (3 + (strip + .06 + .88 * np.arange(m) / sides) / 4) / 4
        U = np.stack([np.broadcast_to(u, (n, m)), np.broadcast_to((.505 + .49 * (1 - t))[:, None], (n, m))], -1)
        i = (np.arange(n - 1)[:, None] * m + np.arange(sides)).reshape(-1)
        F = np.concatenate([np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)])
        s.add(V, N, U, tint, far + (flutter[0] + (flutter[1] - flutter[0]) * t)[:, None] * np.array((0, 0, 0, 1.)), F)

    def add(s, V, N, U, tint, W, F):
        n = V.shape[0] * V.shape[1]
        V = V.reshape(-1, 3).copy()
        if s.ground:
            low = np.maximum(np.where((V[:, 2] > -.03) | bool(s.k.get("bed")), s.low(V[:, 0], V[:, 1]), -9), -.12 if s.q.get("pot") else -9)
            V[:, 2] = np.where(V[:, 2] < low, low + .15 * (V[:, 2] - low).clip(-.01, 0), V[:, 2])
            if s.boxed:
                V[:, 1] = np.where(V[:, 2] < RIM, np.maximum(V[:, 1], .004 - FRONT), V[:, 1])
        V[:, 1] = np.minimum(V[:, 1], s.wall - .004)
        V[:, 0] = np.clip(V[:, 0], *s.free)
        W = np.broadcast_to(W[:, None] if W.ndim == 2 else W, (*U.shape[:2], 4)).reshape(-1, 4).copy()
        W[:, 0] = np.clip(V[:, 2] / max(.3, s.tall), 0, 1) ** 2 * .1
        s.w.add(V, N.reshape(-1, 3), U.reshape(-1, 2), np.broadcast_to(np.r_[np.clip(tint, 0, 1), 1], (n, 4)), W, F)

    ground, tall = True, .6
    far = False                                                        # the lighter version: thinner meshes along the same curves

    def blade(s, p, d, roll, size, cell, give, cup, twist, ripple, tint, far, phase, tip=1.5, wide=1.0, face=None, crease=None):
        """A leaf from its foot p on, in direction d, its upper side to the light as far as it can turn, or to `face`. crease: (where, how far) it has been bent over."""
        k, rows = s.k, s.k["rows"]
        notch = 0 if cell == 6 else k.get("notch", 0)
        p = p - d * notch * size
        t = np.linspace(0, 1, rows + 1) ** .92
        P, D = s.bend(p, d, size, rows, give, tip)
        if crease:
            i, a = int(crease[0] * rows), crease[1]
            ax = unit(np.cross(UP, D[i]) + 1e-6)
            for q in range(i, rows + 1):                               # two steps long: a fold, and not a cut
                b = a * min(1, (q - i + 1) / 2)
                D[q] = turn(D[q], ax, b)
                if q > i:
                    P[q] = P[q - 1] + D[q] * size / rows
        flat = np.cross(UP, d) if face is None else np.cross(face, d)
        side = unit(flat) if flat @ flat > 1e-4 else unit(np.cross((0, 1, 0.1), d))
        ext = np.stack([np.interp(t, np.linspace(0, 1, 33), s.wide[cell][:, j]) for j in (0, 1)], 1)
        cols = np.array((-1, -.5, 0, .5, 1.0) if rows > 3 else (-1, 0, 1.0))
        m = len(cols)
        half = (k["own"]["wide"] if cell == 6 and "own" in k and "wide" in k["own"] else k["wide"]) * size / 2 * wide
        V, N, U = [], [], []
        old = side
        for i in range(rows + 1):
            side = unit(old - D[i] * (D[i] @ old))
            old = side
            up = np.cross(D[i], side)
            a = roll + twist * t[i]
            sd, n = side * math.cos(a) + up * math.sin(a), up * math.cos(a) - side * math.sin(a)
            u = np.where(cols < 0, -cols * ext[i, 0], cols * ext[i, 1])
            x = u * half
            c = cup * (1 - .35 * t[i])
            lift = np.abs(x) * np.sin(c * (.6 + .4 * np.abs(cols))) + ripple * size * np.sin(2 * math.pi * (t[i] * k.get("waves", 2.3) + phase + .31 * (cols > 0))) * cols ** 2 * min(1, 4 * t[i] * (1.2 - t[i]))
            V.append(P[i] + sd * (x * np.cos(c * (.6 + .4 * np.abs(cols))))[:, None] + n * lift[:, None])
            U.append(np.stack([(cell % 4 + .5 + u / 2 * 1.0) / 4, np.full(m, (cell // 4 + 1 - (s.edge + t[i] * (1 - 2 * s.edge))) / 2)], 1))
        V, U = np.array(V), np.array(U)
        du, dv = np.gradient(V, axis=1), np.gradient(V, axis=0)
        N = norm(np.cross(du, dv))
        i = (np.arange(rows)[:, None] * m + np.arange(m - 1)).reshape(-1)
        F = np.concatenate([np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)])
        s.add(V, N, U, tint, far + np.stack([0 * t, .03 * t, 0 * t, .15 + .85 * t], 1), F)
        return P, D

    def look(s, age):
        """Cell, tint and how stiff a leaf of this age is in this state (1: as grown)."""
        r, z = s.luck, s.luck.random(4)
        tone = 1 - .18 * z[0] + .05 * r.normal(size=3) * (1, .4, 1) - .10 * (1 - age)
        if s.state == "fresh" and age > .45 and z[3] < s.k.get("neglect", 0):      # nobody picks off what has dried
            return 5, tone * (.75 + .5 * z[2]), 1.2 + z[2]
        if s.state == "fresh":
            cell = 4 if age < .10 else 3 if age > .90 and z[1] < .35 else 2 if age > .72 and z[1] < .40 else 1 if z[1] < .22 else 0
            return cell, tone, 0.
        if s.state == "thirsty":
            cell = 5 if age > .70 and z[1] < .45 else 3 if age > .5 and z[1] < .55 else 2 if z[1] < .5 else 4 if age < .08 else 0
            return cell, tone * (.98, .86, .80), .45 + .75 * z[2] * (.5 + age)
        return 5, tone * (.72 + .5 * z[3]), 1.3 + .9 * z[2]

    def leaf(s, p, d, stalk, size, age, hinge, give, flower=False):
        """A stalk with its blade. d: where the stalk sets out."""
        k, r = s.k, s.luck
        cell, tint, slack = s.look(age)
        rolls = s.rng.normal(size=4)
        phase, dead = s.rng.random(), s.state == "dead"
        loose = 1 + k["slack"] * slack
        size = size * (1 if not dead else .80) * (.55 if cell == 4 else 1)
        W0 = np.array((0, .10 * (stalk + size), s.rng.random(), 0))
        if flower:
            cell, tint = 6, np.ones(3) if s.state == "fresh" else np.array((.86, .80, .52)) if not dead else np.array((.30, .19, .095))
        if dead:
            d = unit(d + .5 * r.normal(size=3) * (1, 1, .2))
        P, D = s.bend(p, d, stalk, 9, give[0] * loose * (1 if not dead else 1.3))
        brown = 2 if dead or cell == 5 else 1 if cell in (2, 3) or s.state == "thirsty" and r.random() < .5 else 0
        r0 = k["stalk_r"] * (.55 + .45 * s.size) * (1 if brown < 2 else .7)
        s.tube(P, r0, r0 * .62, brown, np.clip(.9 + .1 * tint, 0, 1) if not flower else np.ones(3), W0)
        d = D[-1]
        out = np.array((d[0], d[1], 0)) + .02 * s.light * (1, 1, 0)
        out = unit(out)
        d = unit(turn(d, unit(np.cross(d, out - UP * .2) + 1e-6), math.radians(hinge * (1 + .5 * slack)))) if hinge else d
        side = unit(np.cross(UP, d) + 1e-6)
        up = np.cross(d, side)
        roll = max(-.9, min(.9, .55 * math.atan2(-(s.light @ side), max(.15, s.light @ up)))) + .18 * rolls[0]
        cup = k["cup"] * (1 + .25 * rolls[1]) * (1 + .7 * min(1, slack)) + (.55 * r.random() if dead else 0)
        fold = (.35 + .35 * (phase * 31 % 1), math.radians(35 + 50 * (phase * 57 % 1))) if phase * 7.3 % 1 < .09 and .1 < age and not flower else None
        face = None
        if flower:                                                     # the white leaf stands behind its spike, which looks to the light
            cup, roll = .60, .2 * rolls[0]
            face = unit(s.light * (1, 1, 0) + .30 * rolls[1] * np.array((1., 0, 0)))
            stem_, d = d, unit(d - .30 * face)
        Q, E = s.blade(P[-1], d, roll, size, cell, (give[1] if not flower else .25) * (1 + .6 * k["slack"] * slack * (.5 if flower else 1)), cup, .25 * rolls[2] + (1.6 * r.normal() if dead else .5 * slack * rolls[3]),
                       k["ripple"] * (1 + 1.4 * slack), tint, W0 + np.array((0, 0, 0, .15)), phase, face=face, crease=fold)
        if flower:                                                     # the spike that carries its tiny flowers
            e, L = unit(stem_ + .16 * face), .44 * size
            s.tube(np.array([P[-1] + e * .05 * size * x for x in (0, .5, 1)]), r0 * .62, r0 * .7, brown, np.ones(3), W0)      # on a short stalk of its own
            C = np.array([P[-1] + e * (.045 * size + L * x) for x in np.linspace(0, 1, 8)])
            s.tube(C, .0050 * s.size ** .5, .0032 * s.size ** .5, 3 if not dead else 2, np.ones(3), W0 + np.array((0, 0, 0, .15)), 9)
            s.tube(C[-1] + e * np.array([0, .0015, .0026])[:, None] * 1., .0032 * s.size ** .5, .0004, 3 if not dead else 2, np.ones(3), W0 + np.array((0, 0, 0, .15)), 9)
        return P, Q

    # ------------------------------------------------------------ clump
    def clump(s):
        k, rng, n = s.k, s.rng, s.q["leaves"]
        s.tall = s.size * (k["stalk"] + k["size"])
        face = math.atan2(s.light[1], s.light[0])
        full = n + (s.q.get("flowers", 0) if "own" in k else 0)
        for i in range(full):
            flower = i >= n
            age = (i + .5) / n if not flower else .3 + .5 * (i - n) / max(1, full - n)
            a = i * 2.39996 + rng.normal(0, .25)
            a += .30 * math.sin(face - a)                              # they crowd toward the light
            out = np.array((math.cos(a), math.sin(a), 0))
            spread = rng.normal(size=2)
            if k["spread"] == "row":                                   # a rootstock that creeps along under the soil
                p = np.array((k["crown"][0] * np.clip(spread[0], -1.7, 1.7), k["crown"][1] * np.clip(spread[1], -1.5, 1.5), 0)) * s.size
                out = unit(out + .6 * np.array((np.sign(p[0]) * abs(p[0]) / (.1 * s.size), 0, 0)))
            else:
                p = out * k["crown"][0] * (.25 + .75 * age ** .5) * s.size
            p[1] = min(p[1], s.wall - .02)
            p[2] = k.get("heart", -.008) * (1 - .6 * age)
            lean = math.radians(k["hold"][0] + (k["hold"][1] - k["hold"][0]) * age ** 1.2 + 5 * rng.normal())
            if out[1] > .2 and s.wall < 1:                             # what leans to the wall has less room
                lean *= np.clip(s.wall / (.30 * s.size), .25, 1)
            d = UP * math.cos(lean) + out * math.sin(lean)
            grow = (.50 + .50 * min(1, age * 2.6)) * rng.uniform(.80, 1.06) * (1 - .22 * max(0, age - .7) / .3)
            stalk = k["stalk"] * s.size * grow * rng.uniform(.80, 1.12)
            keep = s.luck.random()
            if s.state == "dead" and keep < .42 and not flower:
                continue
            give = (k["bend"][0] * (.5 + age), k["bend"][1] * (.35 + .9 * age))
            if flower:
                s.leaf(p, unit(UP * 1.0 + .20 * out + .14 * s.light), stalk * 1.15 + .05 * s.size, k["size"] * s.size * .62 * rng.uniform(.85, 1.1), .5, 0, (.16, .2), True)
            else:
                s.leaf(p, d, stalk, k["size"] * s.size * grow, age, k["hinge"] * (.4 + .9 * age), give)

    # ------------------------------------------------------------ vine
    def vine(s):
        k, rng = s.k, s.rng
        s.tall, s.ground = max(h for h, _ in s.q["stems"]) if s.q["wire"] else .6, bool(s.q["wire"])
        sun = unit(s.light * (1, 1, .25))
        for c, (high, a) in enumerate(s.q["stems"]):
            at = rng.uniform(-.018, .018, 3) * (1, 1, 0) - UP * .006
            turns = rng.uniform(0, 6.28)
            if s.q["wire"] and not a:                                  # up the wire, round and round
                wx, wy = s.q["wire"]
                z = np.arange(0, high, .01)
                join_ = np.clip(z / .16, 0, 1)
                join_ = join_ * join_ * (3 - 2 * join_)
                ph = turns + z / rng.uniform(.17, .24) * 2 * math.pi * (1 if c % 2 else -1)
                r = .0055 + .004 * np.abs(np.sin(z * 31 + c)) + .03 * np.clip((z - high + .12) / .12, 0, 1) ** 2
                P = np.stack([at[0] * (1 - join_) + join_ * (wx + r * np.cos(ph)), at[1] * (1 - join_) + join_ * (wy - .006 + r * np.sin(ph) * .6), z - .006], 1)
                P += s.light * (np.clip((z - high + .14) / .14, 0, 1) ** 2 * .07)[:, None]
            else:                                                      # out over the edge and down, or a shoot that looks for something to hold
                out = unit(np.array((math.sin(a), -math.cos(a), 0)))
                length = abs(high)
                if high > 0:
                    P, _ = s.bend(at, unit(UP * 1.0 + out * .35), length, int(length / .01), 1.9 * (1 + .5 * (s.state != "fresh")), 1.2)
                else:
                    P, _ = s.bend(at, unit(UP * .55 + out), length, int(length / .01), 9. * length / .6, 0)
            n = len(P)
            wob = np.cumsum(rng.normal(size=(n, 3)), 0)
            wob -= np.linspace(0, 1, n)[:, None] * wob[-1]
            P = P + .0007 * wob * (1, 1, .3)
            P[:, 1] = np.minimum(P[:, 1], s.wall - .01)
            s.stem(P, c, sun)

    def sprawl(s):
        """Years of growth without a knife: up a wall and over itself, or round and round a pipe and down from it."""
        q, rng = s.q, s.rng
        s.ground, s.tall = "wall" in q, q.get("high", 1.)
        sun = unit(s.light * (1, 1, .25))
        h, paths = .015, []
        if s.ground:
            n = q["stems"]
            for c in range(n):
                side = (c + .5) / n * 2 - 1 + rng.normal() * .12
                length = q["high"] * rng.uniform(.55, 1.15) * (1 + .15 * abs(side))
                p, a, da = np.array((side * .30 + rng.normal() * .03, rng.uniform(-.05, .05), -.006)), side * rng.uniform(.3, 1.0), 0.
                aim, P, deep = side * rng.uniform(.25, 1.25), [p], rng.uniform(.012, .05)
                for i in range(int(length / h)):
                    f = i * h / length
                    da = .93 * da + .030 * rng.normal()
                    a += da * .35 + .020 * (aim * (1.0 - .5 * f) - a)
                    if p[2] > q["high"] - .10:                         # no more wall: on along its edge
                        a += .09 * (1 if a > 0 else -1) * (abs(a) < 1.65)
                    if abs(p[0]) > q["wide"] / 2 - .1 and a * p[0] > 0:
                        a -= .06 * np.sign(a)
                    y = s.wall - deep - .012 * math.sin(i * .11 + c)
                    p = np.array((p[0] + h * math.sin(a), p[1] + (y - p[1]) * .09, p[2] + h * math.cos(a)))
                    P.append(p)
                if c % 3 == 0:                                         # the end has let go and hangs forward
                    T, _ = s.bend(P[-1], unit(np.array((math.sin(a), -1.1, math.cos(a)))), rng.uniform(.25, .55), 30, 3.4, 0)
                    P += list(T[1:])
                paths.append((np.array(P), rng.uniform(.55, 1.15), rng.uniform(.10, .45)))
        else:
            R, wide = q["pipe"], q["wide"]
            for c in range(q["stems"]):
                x0 = -wide / 2 + wide * .55 * (c / q["stems"]) + rng.uniform(0, .2)
                x = np.arange(0, wide / 2 - x0 - rng.uniform(0, .5), .008)
                ph = rng.uniform(0, 6.3) + np.cumsum(.008 / rng.uniform(.045, .10) * (1 + .6 * np.sin(x * 5 + c))) * (1 if c % 3 else -1) * .5
                r = R + .006 + .012 * np.abs(np.sin(x * 9 + c)) + .010 * (c % 2)
                paths.append((np.stack([x0 + x, r * np.cos(ph), r * np.sin(ph)], 1), rng.uniform(.6, 1.1), .25))
            for c in range(q["hang"]):
                x, ph = rng.uniform(-wide / 2, wide / 2 - .15), rng.uniform(-.5, 1.2) * (1 if rng.random() < .3 else -1) + math.pi * (rng.random() < .7)
                p = np.array((x, (R + .01) * math.cos(ph), (R + .01) * math.sin(ph)))
                length = min(1.25, .22 + rng.exponential(.38))
                P, _ = s.bend(p, unit(np.array((rng.normal() * .6, math.cos(ph), .5))), length, int(length / .015), 9. * length / .6, 0)
                far = np.arange(len(P)) * .015
                P = P + np.stack([np.sin(far * 7 + c) - math.sin(c), .7 * (np.sin(far * 5.3 + 2 * c) - math.sin(2 * c)), 0 * far], 1) * (.030 * np.clip(far / .5, 0, 1))[:, None]
                paths.append((P, .45, .12))
        for c, (P, thick, old) in enumerate(paths):
            wob = np.cumsum(rng.normal(size=P.shape), 0)
            wob -= np.linspace(0, 1, len(P))[:, None] * wob[-1]
            s.stem(P + .0008 * wob * (1, .5, .5), c, sun, thick, old)

    def stem(s, P, c, sun, thick=1., old=0.):
        """A stem with its leaves. old: how far from its foot it has lost them."""
        k, rng = s.k, s.rng
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        total = far[-1]
        pick = np.r_[np.arange(0, len(P) - 1, k.get("pick", 2)), len(P) - 1]
        W = np.array((0, .05, rng.random(), 0))
        s.tube(P[pick], k["stem_r"] * thick, k["stem_r"] * .5 * thick ** .3, 2 if s.state == "dead" or old and thick > .62 else 1 if old else 0, np.array((.92, .95, .9)), W, 6, (0, .1))
        x, hand = .035, 1
        while x < total:
            f = x / total
            p = np.array([np.interp(x, far, P[:, j]) for j in range(3)])
            e = unit(np.array([np.interp(x + .01, far, P[:, j]) - np.interp(x - .01, far, P[:, j]) for j in range(3)]))
            side = np.cross(e, sun)
            side = unit(side if side @ side > .01 else np.cross(e, (.2, 0, 1)))
            hand = -1. if hand > 0 else 1.
            mid = (s.free[0] + s.free[1]) / 2
            if p[0] + .09 * hand * side[0] > s.free[1] - .01 or p[0] + .09 * hand * side[0] < s.free[0] + .01:
                hand = (1 if (mid - p[0]) * side[0] > 0 else -1) * (.25 if rng.random() < .6 else 1.)      # no room on this side: it reaches forward
            age = 1 - f
            d = unit(rng.uniform(.35, .95) * hand * side + rng.uniform(.35, .75) * sun + rng.uniform(.25, .95) * UP * (e[2] > -.3) + .22 * rng.normal(size=3))
            grow = min(1, .38 + (total - x) / .22) * rng.uniform(.72, 1.10) * (.85 + .2 * math.sin(3 * f))
            lost = s.luck.random()
            bare = .10 * age if s.state == "fresh" else .28 * age + .05 if s.state == "thirsty" else .55
            x += k["internode"] * rng.uniform(.75, 1.25) * (.6 + .4 * min(1, (total - x) / .15))
            args = p, d, k["stalk"] * rng.uniform(.35, 1.15) * (.5 + .5 * grow), k["size"] * grow
            if lost < bare + .9 * max(0, 1 - f / old if old else 0):
                rng.normal(size=4), rng.random(), rng.random()
                continue
            # the blade hangs from the end of its stalk, its face to the light
            s.leaf(*args, age * .95 if grow > .6 else .05, 62 + 14 * rng.normal(), (k["bend"][0], k["bend"][1] * .5))


def write(kind, path, far=False):
    g, k, form = Glb(), kinds.KINDS[kind], Herb
    form.far = far
    if "cells" in k:
        from flower import Flower as form
        form.far = far
    g.j["materials"] = [leaf_material(g, kind)]
    g.j["extensionsUsed"] = ["KHR_materials_specular", "KHR_materials_diffuse_transmission"]
    nodes = g.j["nodes"]
    nodes.append(dict(name=kind.title(), children=[]))
    for x, shape in enumerate(s for s, q in kinds.SHAPES.items() if q["kind"] == kind):
        for y, state in enumerate(kinds.STATES):
            a = clean(*form(shape, state).w.all())
            name = f"{shape}_{state}"
            nodes[0]["children"].append(len(nodes))
            nodes.append(dict(name=name, translation=[round(x * 1.2, 2), 0, round(y * 1.2, 2)], children=[len(nodes) + 1], extras=dict(kind=kind, state=state, wind="COLOR_1: r stem, g branch, b time offset, a leaf")))
            nodes.append(dict(name=name + "_Leaves", mesh=g.mesh(name + "_Leaves", *a, 0)))
            lo, hi = a[0].min(0), a[0].max(0)
            print(f"{name}: {len(a[5])} triangles, {len(a[0])} points, x {lo[0]:.2f} to {hi[0]:.2f}, y {lo[1]:.2f} to {hi[1]:.2f}, z {lo[2]:.2f} to {hi[2]:.2f}", flush=True)
    g.write(path)
    print(f"{path}: {os.path.getsize(path) / 1e6:.1f} MB; {k['name']}")


if __name__ == "__main__":
    out = os.path.join(HERE, sys.argv[1], sys.argv[1])
    write(sys.argv[1], out + ".glb")
    if kinds.KINDS[sys.argv[1]]["form"] == "cover" or "lod" in kinds.KINDS[sys.argv[1]]:
        write(sys.argv[1], out + "_LOD1.glb", True)
