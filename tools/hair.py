"""Longer hair for a person of person.py: thin strips of strands that grow from the scalp, follow the way it is combed and lie on the head.

A person file asks for it with "style": {"kind": "short" | "parted" | "bob" | "bun" | "swept" | "curls" | "bald", ...}; without a style, hair is cropped (the layers in person.py).
    top, side       for short hair: meters on top of the head, and where the top meets the clipped sides; those are as long as hair_length
    parted: soft hair combed over from a parting, longer on top; the sides are clipped and grow longer toward the top. top, side, back, lift, fall (strands on the forehead)
    bald: a wreath of short hair from temple to temple, side long
    length, lift    meters along the head and away from it          cards     how many strips
    wave, turns     how far each strip swings, and how often        part      where the parting is, from -1 (right) to 1 (left)
    back            0 combs forward and down, 1 combs straight back
    end             for a bob: how far below the eyes it ends, in meters; its front lies behind the cheeks      wisps     loose single hairs at ears and nape
    fringe          for a bob: hair combed down over the forehead, and how far above the eyes it ends, in meters
    uneven, sweep   for a fringe: how much its locks differ in length, and how far it is combed to a side (positive: to his left)
    fall            for a bun: short hairs that slipped out in front; for a parted cut: strands on the forehead
    ragged          for a bob: how much its locks differ in length, in meters. A short cut with an uneven edge has .02
    choppy          for a bob: cut without a good mirror, its locks uneven by this many meters and the left side that much shorter
    bushy           how wide the tail is, 1 for smooth hair and up to 2 for curls        stray     long strands that came out of the tie, at the temples and ears
    young           1 for the round hairline of a child
    single          for a bun: fine single hairs along the hairline in front
    knot            for a bun: [back, up, size] in meters from the middle of the head      tail      hangs down this long from there instead of a knot, in "locks" strips
The strands themselves are painted by skin.py: eight strips side by side, from full to a few loose hairs, with the root at the top.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

STRIPS = 8
FULL, MIDDLE, LOOSE = (0, 1), (2, 3, 4, 5), (6, 7)
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


class Cards:
    def __init__(self):
        self.V, self.N, self.F, self.U, self.root = [], [], [], [], []
        self.n = 0

    def strip(self, path, side, up, width, tex, root, flat=.75, start=0, across=None):
        """One strip along `path`: its sides bend down a little, and it is lit like the head under it. start: how
        far down the picture it begins, so that short hair is as fine as long hair and still ends in tips."""
        k = len(path)
        s = np.linspace(0, 1, k)
        across = across or ((-1, 1) if np.max(width) < .0078 else (-1, 0, 1))          # a narrow strip needs no middle line: many fine ones instead of a few broad straps
        w = (width * (1 - .45 * s ** 2) if np.isscalar(width) else width)[:, None] if not np.isscalar(width) else (width * (1 - .45 * s ** 2))[:, None]
        for j, e in enumerate(across):
            self.V.append(path + side * w * .5 * e - up * w * (.07 * abs(e)))
            self.N.append(unit(up * flat + unit(up + side * e * .6) * (1 - flat)))
        u0, u1 = (tex + .03) / STRIPS, (tex + .97) / STRIPS
        at = lambda i, j: self.n + j * k + i
        way = np.cross(side, np.gradient(path, axis=0))          # the face looks out like its lighting does, or it turns black
        turned = 1 if (way * up).sum() > 0 else -1
        for i in range(k - 1):
            for j in range(len(across) - 1):
                self.F.append((at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j))[::turned])
                v0, v1 = 1 - start - (1 - start) * s[i], 1 - start - (1 - start) * s[i + 1]
                ua, ub = (u0 + (u1 - u0) * (across[q] + 1) / 2 for q in (j, j + 1))
                self.U.append(np.array([[ua, v0], [ub, v0], [ub, v1], [ua, v1]])[::turned])
        self.root += [root] * (len(across) * k)
        self.n += len(across) * k

    def hair(self, path, side, up, width, root):
        """One single hair, as a sliver that ends in a point. Its color comes from the thickest strip, where that is closed."""
        k = len(path)
        u, v = .5 / STRIPS, np.linspace(.90, .70, k)
        for i in range(k):
            for e in (-1, 1) if i < k - 1 else (0,):
                self.V.append((path[i] + side[i] * width * .5 * e)[None])
                self.N.append(up[i][None])
        way = np.cross(side[0], path[-1] - path[0]) @ up[0] > 0
        for i in range(k - 1):
            a = self.n + 2 * i
            f = (a, a + 1, a + 2) if i == k - 2 else (a, a + 1, a + 3, a + 2)
            self.F.append(f if way else f[::-1])
            self.U.append(np.array([[u + .0006 * (q % 2), v[i + (q - a) // 2]] for q in self.F[-1]]))
        self.root += [root] * (2 * k - 1)
        self.n += 2 * k - 1

    def done(self):
        return np.concatenate(self.V), np.concatenate(self.N), self.F, self.U, np.array(self.root)


def short(out, style, rng, roots, ground, c, part):
    """A short cut: it stands up where it grows and turns over the way it is combed, longer on top and close at the sides. Neighbors lean together in locks."""
    top, side = style.get("top", .045), style.get("side", .014)
    above = lambda p: smooth(.30, .78, unit(p - c)[2] + .10 * max(0, -unit(p - c)[1]))
    n = style.get("cards", 2600)
    everyone = [q for q in roots(n, .55) if above(q[0]) > rng.uniform(.18, .42)]          # the sides, the nape and the hairline are the clipped layers of person.py
    edge = [q for q in roots(style.get("fine", 900), .30, .80) if above(q[0]) > rng.uniform(.18, .42)]
    P = np.array([p for p, _, _ in everyone])
    locks = P[rng.permutation(len(P))[:max(1, len(P) // 7)]]     # where locks grow
    lean = rng.normal(0, 1, (len(locks), 3)) * [1, 1, .5]

    def way(p):
        """The direction hair is combed, how much it stands up at the root, and how long it is."""
        r = unit(p - c)
        up = smooth(.30, .78, r[2] + .10 * max(0, -r[1]))
        front = smooth(-.25, -.80, r[1])
        over = np.tanh((p[0] - part) / .018)
        d = np.array([over * (.75 - .25 * front) + .10, .55 + .30 * front, .0]) * up + np.array([r[0] * .10, .45 + .25 * r[1], -1.0]) * (1 - up)
        low = smooth(-.55, .25, r[2])                # clipped shorter the lower it grows
        L = top * up * (1 + .18 * front) + side * (.45 + .55 * low) * (1 - up)
        return unit(d), .18 + .30 * up + .22 * up * front, L
    for number, (p, near, t) in enumerate(everyone + edge):
        fine = number >= len(everyone)
        level = rng.random()
        deep = not fine and number % 5 < 2
        d, stand, L = way(p)
        k_ = int(np.argmin(((locks - p) ** 2).sum(1)))
        L = L * rng.uniform(.78, 1.08) * (.60 + .40 * t) * (.80 if deep else 1) * (.55 if fine else 1)
        L = max(L, .007)
        q, n = ground(p)
        k = 6 if L > .02 else 3
        step = L / (k - 1)
        d = unit(d + lean[k_] * .16 + rng.normal(0, .07, 3))
        h, pos, path, ups, sides = 0.0, q + n * .0002, [], [], []
        rise = stand * (.45 if deep else .75 + .45 * level) + (.1 if fine else 0)
        for i in range(k):
            s = i / (k - 1)
            g, n = ground(pos)
            along = unit(d - n * (d @ n))
            a = rise * (1 - s) ** 1.3 * 1.5 - .10 * s
            go = unit(along * np.cos(a) + n * np.sin(a) + np.array([0, 0, -.10 * s]))
            path.append(pos)
            ups.append(n)
            sides.append(unit(np.cross(n, along)))
            pos = pos + go * step
            if i:                                # locks close toward their tips
                tip = locks[k_] - p
                pos = pos + (tip - n * (tip @ n)) * .10 * s
            g, n2 = ground(pos)
            least = .0008 + (.0005 if deep else .0012 + .0030 * level * min(1, L / .03)) * min(1, (i + 1) / 2)
            h = (pos - g) @ n2
            if h < least:
                pos = g + n2 * least
        path, ups, sides = np.array(path), unit(np.array(ups)), unit(np.array(sides))
        wide = style.get("width", .0095) * (.55 + .45 * min(1, L / .03)) * rng.uniform(.75, 1.2) * (.55 if fine else 1)
        out.strip(path, sides, ups, wide, int(rng.choice(LOOSE if fine else FULL if deep else MIDDLE + (LOOSE if level > .7 else ()))), near, flat=.62, start=0 if fine else .80 * max(0, 1 - L / (top * .8)))


def laid(out, everyone, rng, ground, c, way, length, rise, width, tex, lean=.14, stop=None, k_most=9, single=False):
    """Narrow strips that lie on the head and follow way(place, direction from the middle, root), each `length` long, `rise` above the skin at its highest."""
    P = np.array([q[0] for q in everyone])
    locks = P[rng.permutation(len(P))[:max(1, len(P) // 12)]]          # neighbors lean together
    swing = rng.normal(0, 1, (len(locks), 3))
    for p, near, t in everyone:
        lock = int(np.argmin(((locks - p) ** 2).sum(1)))
        level, r = rng.random(), unit(p - c)
        L = max(.004, length(p, r, t) * rng.uniform(.74, 1.10))
        k = int(np.clip(L / .008 + 2, 3, k_most))
        pos, n = ground(p)
        path, ups, d, step = [], [], None, L / (k - 1)
        high = rise(p, r, t) * (.35 + .65 * level) * (1 + .22 * swing[lock, 2])
        for i in range(k):
            s = i / (k - 1)
            w = way(pos, unit(pos - c), p) + swing[lock] * lean * (.4 + s) + rng.normal(0, .035, 3)
            w = unit(w - n * (w @ n))
            d = w if d is None else unit(d * .45 + w * .55)
            d = unit(d - n * (d @ n))
            path.append(pos + n * (.0010 + max(0, high) * math.sin(min(1, s * 1.5) * math.pi / 2) * (1 - .40 * s)))
            ups.append(n)
            if stop is not None and path[-1][2] < stop:
                break
            pos, n = ground(pos + d * step)
        if len(path) < 3:
            continue
        path, ups, k = np.array(path), np.array(ups), len(path)
        for a in (path, ups):
            for _ in range(2):
                a[1:-1] = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4
        go = unit(np.gradient(path, axis=0))
        ups = unit(ups - go * (ups * go).sum(1, keepdims=True))
        if single:                               # one hair at a time: width is that of the hair
            out.hair(path, unit(np.cross(ups, go)), ups, width * rng.uniform(.7, 1.2), near)
            continue
        s = np.linspace(0, 1, k)
        wide = width * rng.uniform(.7, 1.3) * (.22 + .78 * smooth(0, .25, s)) * (1 - .5 * s ** 2) * (.45 + .55 * min(1, t * 1.3))
        out.strip(path, unit(np.cross(ups, go)), ups, wide, int(rng.choice(tex(level, t, r))), near, flat=.6, start=max(0, .55 - L / .06))


def parted(out, style, rng, roots, ground, c, part, eyes):
    """Soft hair, parted at the side and combed over; it falls a little over the forehead, and the sides are short."""
    top, side, lift = style.get("top", .070), style.get("side", .010), style.get("lift", .015)
    up = lambda r: smooth(.30, .74, r[2] + .12 * max(0, -r[1]))

    def way(p, r, root):
        over = math.tanh((root[0] - part) / .017)
        front = smooth(.05, -.65, r[1])
        u = max(smooth(.25, .80, r[2] + .15 * max(0, -r[1])), smooth(-.25, -.55, r[1]) * smooth(.0, .28, r[2]))          # in front it is combed to the side as low as the hairline
        return np.array([over * .95, .40 - .55 * front, .10 * front]) * u + np.array([r[0] * .25, .28 * smooth(-.7, .3, r[1]) + .10, -1.0]) * (1 - u)
    length = lambda p, r, t: top * up(r) * (1 + .15 * smooth(-.3, -.8, r[1])) * (.62 + .38 * min(1, t)) + (side + .024 * smooth(-.25, .50, r[2])) * (1 - up(r))
    rise = lambda p, r, t: .0012 + lift * up(r) * (.45 + .55 * min(1, t)) + .0022 * smooth(-.2, .5, r[2])
    some = lambda q: rng.random() < .25 + 1.1 * q[2]
    body = [q for q in roots(style.get("cards", 2600), .18) if some(q)]
    crest = [q for q in roots(style.get("cards", 2600), .30) if abs(q[0][0] - part) < .012 and unit(q[0] - c)[2] > .4]
    edge = [q for q in roots(style.get("cards", 2600), .10, .60) if unit(q[0] - c)[1] < -.15]          # fine hairs along the hairline
    laid(out, [q for q in body + crest if abs(q[0][0] - part) > .0009 or unit(q[0] - c)[1] > .3], rng, ground, c, way, length, rise, style.get("width", .0060), lambda level, t, r: LOOSE if t < .45 or r[2] < -.25 and t < .8 else FULL if level < .35 and t > .8 and r[2] > .2 else MIDDLE if level < .85 and t > .7 else MIDDLE[2:] + LOOSE, lean=.13)
    laid(out, edge, rng, ground, c, way, lambda p, r, t: length(p, r, t) * rng.uniform(.35, .9), lambda p, r, t: rise(p, r, t) * .6, .0034, lambda level, t, r: LOOSE, lean=.20)
    over = -1.0 if part > 0 else 1.0
    fall = [q for q in roots(2400, .15, .85) if unit(q[0] - c)[1] < -.45 and -.062 < (q[0][0] - part) * -over < .014 and unit(q[0] - c)[2] > .2]
    groups = [(rng.uniform(-.042, part + .008), 0) for _ in range(9)]
    fall = [q for q in fall if min(abs(q[0][0] - g[0]) for g in groups) < .006][:style.get("fall", 130)]
    if fall:
        laid(out, fall, rng, ground, c, lambda p, r, root: np.array([over * (.55 + .5 * smooth(.05, -.01, p[2] - eyes[2] - .045)), -.5, -.95]), lambda p, r, t: rng.uniform(.026, .050), lambda p, r, t: .0075, .0036, lambda level, t, r: MIDDLE[2:] + LOOSE, lean=.22, stop=eyes[2] + .033)


def wreath(out, style, rng, roots, ground, c):
    """What is left round a bald head: short hair from temple to temple, which gets thinner toward the crown."""
    side = style.get("side", .016)
    way = lambda p, r, root: np.array([r[0] * .15, .62 * smooth(.35, -.35, r[1]) + .12, -1.0])
    everyone = [q for q in roots(style.get("cards", 3600), .03) if rng.random() < .10 + 1.15 * q[2]]
    laid(out, everyone, rng, ground, c, way, lambda p, r, t: side * (.45 + .55 * min(1, t * 1.2)), lambda p, r, t: .0010 + .0042 * min(1, t), style.get("width", .0042), lambda level, t, r: LOOSE if t < .45 else MIDDLE, lean=.20, k_most=4)


def bob(out, style, rng, roots, ground, c, part, eyes):
    """Hair to the jaw, parted at the side: it follows the head as far as that goes outward, then hangs, in locks, and turns in a little at the end."""
    end, lift = eyes[2] - style.get("end", .115), style.get("lift", .013)
    crest = [q for q in roots(style.get("cards", 900) * 3, .40) if abs(q[0][0] - part) < .020 and unit(q[0] - c)[2] > .45]          # closer beside the parting, where nothing falls over the roots from above
    edge = [q for q in roots(style.get("cards", 900) * 3, .03, .55) if unit(q[0] - c)[1] < -.35 and unit(q[0] - c)[2] > .1]           # many narrow locks along the hairline, so that it has no steps
    over_brow = style.get("fringe")
    over_ear = lambda g: .0050 * smooth(.064, .070, abs(g[0])) * smooth(.085, .065, abs(g[2] - eyes[2]))          # hair lies thicker over the ears, or they look out of it
    meet = [q for q in roots(style.get("cards", 900) * 3 // 2, .40) if abs(q[0][0]) < .085 and -.32 < unit(q[0] - c)[1] < .22 and unit(q[0] - c)[2] > .2] if over_brow else []          # where the fringe parts from the hair behind it, both grow through each other
    everyone = [q + (False,) for q in roots(style.get("cards", 900), .40) + crest + edge + meet] + [q + (True,) for q in roots(style.get("fine", 260), .15, .75)]
    P = np.array([q[0] for q in everyone])
    locks = P[rng.permutation(len(P))[:max(1, len(P) // 9)]]
    swing = rng.normal(0, 1, (len(locks), 2))
    for p, near, t, fine in everyone:
        r = unit(p - c)
        if over_brow and abs(p[0]) < .063 + .018 * smooth(-.30, -.05, r[1]) * rng.random() and r[1] < -.12 + .30 * rng.random() ** 2 and r[2] > .2:            # combed down over the forehead
            level, lock = rng.random(), int(np.argmin(((locks - p) ** 2).sum(1)))
            pos, n = ground(p)
            stop = eyes[2] + over_brow - .013 * (abs(p[0]) / .06) ** 3 + rng.uniform(-.0035, .0045) + swing[lock, 0] * .0008 + style.get("ragged", 0) * (.5 * swing[lock, 1] + .35 * rng.normal()) * .5 + style.get("uneven", 0) * (.45 * swing[lock, 1] + .30 * rng.normal())
            path, ups = [], []
            for i in range(60):
                g, n = ground(pos)
                path.append(g + n * (.0012 + (.0018 + .0062 * level) * smooth(0, .035, i * .006)))
                ups.append(n)
                want = np.array([p[0] * 3.0 + swing[lock, 1] * .09 + style.get("sweep", 0) * (.6 + .5 * swing[lock, 0]), -.8, -.75])
                pos = g + unit(want - n * (want @ n)) * .006
                if path[-1][2] < stop:
                    break
            if len(path) < 3:
                continue
            path, ups, k = np.array(path), np.array(ups), 9 if len(path) > 9 else 6
            at, s = np.linspace(0, len(path) - 1, k), np.linspace(0, 1, k)
            path, ups = (np.stack([np.interp(at, np.arange(len(a)), a[:, j]) for j in range(3)], 1) for a in (path, ups))
            go = unit(np.gradient(path, axis=0))
            ups = unit(ups - go * (ups * go).sum(1, keepdims=True))
            wide = style.get("width", .013) * rng.uniform(.55, .95) * (.6 if fine else 1) * (.15 + .85 * smooth(0, .25, s)) * (1 - .45 * s ** 2)
            out.strip(path, unit(np.cross(ups, go)), ups, wide, int(rng.choice(LOOSE if fine or level > .6 or t < .8 else MIDDLE)), near, flat=.5)
            continue
        if abs(p[0] - part) < .0014 and r[2] > .3 and r[1] < .5:          # the parting
            continue
        top_ = r[2]
        level = rng.random() * smooth(-.35, .45, r[2])          # what grows low lies under what comes down from the top
        lock = int(np.argmin(((locks - p) ** 2).sum(1)))
        over = 1.0 if p[0] > part else -1.0
        front = smooth(-.15, -.75, r[1])
        last = end + rng.uniform(-.004, .011) + swing[lock, 0] * .003 + .012 * smooth(.3, .9, r[1]) + (.030 * rng.random() if fine else 0) + .018 * (1 - level) * (rng.random() < .25) + style.get("choppy", 0) * (.5 * swing[lock, 1] + 1.2 * smooth(-.02, .06, p[0]) + .5 * rng.random()) + style.get("ragged", 0) * (.5 * swing[lock, 1] + .6 * rng.random())
        q, n = ground(p)
        pos, d = q + n * .0021, None
        path, ups = [], []
        for i in range(60):
            g, n = ground(pos)
            rr = unit(pos - c)
            top = smooth(.35, .85, rr[2])
            if not over_brow:                    # without a fringe the front is combed to the side too, and none of it falls over the brow
                top = max(top, smooth(-.30, -.60, rr[1]) * smooth(.0, .25, rr[2]))
            crown = smooth(-.10, .30, rr[1])     # behind the parting it runs out from the crown to all sides
            side_ = over * (1 - crown) + np.clip(rr[0] * 2.2, -1, 1) * crown
            behind = smooth(.30, -.35, rr[1])    # in front of the ears it is combed back over them
            hangs = (pos - g) @ n > .020
            flow = np.array([side_, .25 + .85 * front * (1 - crown) + .55 * crown, 0]) * top + np.array([0, 0 if hangs else 1.15 * behind * smooth(-.55, -.05, rr[2]), -1.0]) * (1 - top)
            flow = flow + np.array([swing[lock, 1] * .05, swing[lock, 0] * .05, 0])
            low = smooth(last + .045, last, pos[2])
            inward = np.array([-rr[0], -rr[1] * (1 if rr[1] > 0 else 0), 0])
            want = unit(flow) + inward * (.60 * low + (.16 if hangs else 0))
            if not hangs:             # along the head while it is near
                into = want @ n
                want = want - n * min(0, into)
                want = want - n * max(0, into) * top
            d = unit(want) if d is None else unit(d * (.45 if top > .3 else .30) + unit(want) * (.55 if top > .3 else .70))
            path.append(pos)
            ups.append(unit(n * .6 + unit(rr * [1, 1, .6]) * .4))
            pos = pos + d * .0075
            if pos[2] < eyes[2] + .050 and pos[1] < eyes[1] + .050:       # it never falls into the face
                pos[1] = min(eyes[1] + .050, pos[1] + .010)
            s = min(1, len(path) * .0075 / .05)
            least = .0016 + (lift * (.25 + .75 * level) * (.55 + .45 * np.sin(lock * 2.4)) if not fine else lift * (.22 + .9 * (lock % 3 == 0) * rng.random())) * s * (1 - .55 * low) * (1 - .65 * top) * (1 - .5 * front)
            g, n = ground(pos)
            least += over_ear(g)
            h = (pos - g) @ n
            if h < least and np.linalg.norm(pos - g) < .05:
                pos = pos + n * (least - h)
            elif (top > .1 or fine and rr[2] > -.15) and h > least + .002:          # on top it lies on the head, and single hairs do so down to the ears
                pos = pos - n * (h - least - .002)
            if pos[2] < last or style.get("ragged") and pos[2] < eyes[2] + .026 and over_ear(g) > .002:          # a short cut ends above the ears
                break
        if len(path) < 4:
            continue
        path, ups = np.array(path), np.array(ups)
        if ((path[:, 2] < eyes[2] + .040) & (path[:, 1] < eyes[1] + .012)).any():          # a lock across the eyes
            continue
        k = int(np.clip(len(path) // 2 + 2, 5, 10 if level > .30 and not fine else 7 if front > .3 or fine else 5))          # what lies deep needs fewer points
        for a in (path, ups):
            for _ in range(6):
                a[1:-1] = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        at = np.linspace(0, along[-1], k)
        path, ups = (np.stack([np.interp(at, along, a[:, j]) for j in range(3)], 1) for a in (path, ups))
        for i in range(1, k):                    # the smoothed strip still lies outside the skin, and flat on it
            g, n = ground(path[i])
            h = (path[i] - g) @ n
            if np.linalg.norm(path[i] - g) < .012:
                path[i] += n * max(0, .0031 + over_ear(g) - h)
                ups[i] = n
        go = unit(np.gradient(path, axis=0))
        ups = unit(ups - go * (ups * go).sum(1, keepdims=True))
        sides = unit(np.cross(ups, go))
        tex = LOOSE if fine else MIDDLE[2:] + LOOSE if front > .2 and t < .90 else FULL if level < .35 and top_ < .5 else MIDDLE if level < .5 else MIDDLE + (LOOSE if .5 < level < .62 else ())          # what lies outermost is full: loose hairs there stand off like wires
        wide = style.get("width", .013) * rng.uniform(.75, 1.25) * (.36 if fine else 1 - .55 * front * (t < .6))
        s = np.linspace(0, 1, k)
        wide = wide * (1 - .45 * s ** 2) * (.12 + .88 * smooth(0, .022 + (0 if over_brow else .012 * front), s * along[-1]))          # a lock gathers at its root
        out.strip(path, sides, ups, wide, int(rng.choice(tex)), near, flat=.5)


def wisps(out, n, rng, roots, ground, c):
    """Short loose hairs at temples, ears and nape, which no comb holds."""
    for p, near, t in [q for q in roots(n * 6, .06, .60) if abs(unit(q[0] - c)[0]) > .55 and unit(q[0] - c)[1] > .05 and unit(q[0] - c)[2] < .30 or unit(q[0] - c)[1] > .3 and q[0][2] < c[2] - .03][:n]:
        L, side_ = rng.uniform(.012, .038), rng.normal(0, .5)
        r = unit(p - c)
        pos, n_ = ground(p)
        d = unit(np.array([r[0] * .15, .35 + side_ * .5, -.85]) + n_ * .35)
        path, ups, sides = [], [], []
        for i in range(6):
            g, n_ = ground(pos)
            path.append(pos)
            ups.append(n_)
            sides.append(unit(np.cross(n_, d)))
            d = unit(d + np.array([0, side_ * .10, -.10]) + n_ * .04 * (3 - i))
            pos = pos + d * L / 5
            g, n_ = ground(pos)
            if (pos - g) @ n_ < .0010:
                pos = g + n_ * .0010
        out.strip(np.array(path), np.array(sides), unit(np.array(ups)), rng.uniform(.0035, .0075), int(rng.choice(LOOSE)), near, flat=.62, start=.55)


def stray(out, n, rng, roots, ground, c, wave):
    """Strands that slipped out of the tie and hang beside the face, in front of the ears."""
    able = [q for q in roots(n * 80, .05, .9) if -.62 < unit(q[0] - c)[1] < -.12 and -.50 < unit(q[0] - c)[2] < .30 and abs(unit(q[0] - c)[0]) > .6]
    for p, near, t in able[:n]:
        L, k, phase = rng.uniform(.045, .09), 22, rng.random() * 6.28
        pos, m = ground(p)
        d = unit(m * .75 + np.array([0, -.10, -.55]))
        path = []
        for i in range(k):
            swing = wave * 1.1 * smooth(.05, .5, i / (k - 1))
            path.append(pos + swing * np.array([math.cos(phase + i * .48), math.sin(phase + i * .48), 0]))
            d = unit(d * .74 + np.array([rng.normal(0, .06), -.03, -1.0]) * .26)
            pos = pos + d * L / (k - 1)
            g, m = ground(pos)
            if (pos - g) @ m < .0035:
                pos = g + m * .0035
        path = np.array(path)
        go = unit(np.gradient(path, axis=0))
        ups = unit(path - np.stack([np.zeros(k), np.full(k, c[1]), path[:, 2]], 1))
        side = unit(np.cross(ups, go))
        out.strip(path, side, unit(np.cross(go, side)), np.linspace(1, .5, k) * rng.uniform(.005, .009), int(rng.choice(MIDDLE + LOOSE)), near, flat=.5)


def grow(P, faces, scalp, thick, eyes, style, seed=4):
    """P and faces: the head and neck. scalp: which faces grow hair. thick: how much, for each point. eyes: the point between the eyes."""
    rng = np.random.default_rng(seed)
    kind = style["kind"]
    tris = [(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]
    tree = BVHTree.FromPolygons([tuple(v) for v in P], tris)
    c = np.array([0, eyes[1] + .088, eyes[2] + .045])          # the middle of the skull
    T = np.array([(f[0], f[i], f[i + 1]) for f in scalp for i in range(1, len(f) - 1)])
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    area = np.linalg.norm(np.cross(B - A, C - A), axis=1)

    def ground(p):
        q, n, _, _ = tree.find_nearest(Vector(p))
        q, n = np.array(q), np.array(n)
        return q, (n if n @ (q - c) > 0 or q[2] < c[2] - .10 else -n)

    def roots(n, lo=.45, hi=2):
        """Points spread evenly over the scalp, where the hair is this thick."""
        i = rng.choice(len(T), n * 6, p=area / area.sum())
        a, b = rng.random((2, n * 6))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        pts = A[i] + (B[i] - A[i]) * a[:, None] + (C[i] - A[i]) * b[:, None]
        t3 = thick[T[i]]
        t = t3[:, 0] * (1 - a - b) + t3[:, 1] * a + t3[:, 2] * b + rng.normal(0, .05, len(a))             # at the very point, a little uneven: no hairline follows the mesh
        keep, cell = [], math.sqrt(area.sum() / 2 / n) * .72
        got = {}
        for k in np.argsort(-t + rng.random(len(t)) * 2):
            if not lo <= t[k] < hi or pts[k][2] < c[2] - .20:                # none at the base of the neck
                continue
            g = tuple((pts[k] / cell).astype(int))
            if any(np.linalg.norm(pts[k] - pts[m]) < cell for d in np.ndindex(3, 3, 3) for m in got.get((g[0] + d[0] - 1, g[1] + d[1] - 1, g[2] + d[2] - 1), ())):
                continue
            got.setdefault(g, []).append(k)
            keep.append(k)
            if len(keep) == n:
                break
        return [(pts[k], int(T[i[k]][0]), t[k]) for k in keep]

    knot = style.get("knot", [.118, .035, .036])
    K = c + np.array([0, knot[0], knot[1]])
    part = style.get("part", .35) * .055
    back = style.get("back", 0)

    def comb(p):
        """Which way hair lies here."""
        r = unit(p - c)
        if kind == "bun":                        # back to the knot, and near a parting first away from it
            d = unit(K - p)
            if "part" in style:
                d = d + np.array([math.copysign(1.0, p[0] - part), 0, 0]) * 1.1 * smooth(.35, .75, r[2]) * smooth(.25, -.35, r[1]) * math.exp(-(p[0] - part) ** 2 / .035 ** 2)
            return unit(d)
        top, front = smooth(.45, .85, r[2]), smooth(.1, -.7, r[1])
        away = np.tanh((p[0] - part) / .012)
        d = np.array([away * .9, -.55 * front + .5 * (1 - front), 0]) * top + np.array([r[0] * .25, .15 + .55 * smooth(-.6, .5, r[1]), -1.0]) * (1 - top)
        return unit(d * (1 - back) + np.array([r[0] * .25, 1.0, .25 * top - .75 * (1 - top)]) * back)

    grow.sway = None
    out, wide = Cards(), np.abs(P[np.unique(T)][:, 0]).max() + .006
    length, lift, wave, turns = style.get("length", .06), style.get("lift", .010), style.get("wave", 0), style.get("turns", 2)
    everyone = [] if kind in ("short", "bob", "parted", "bald") else roots(style.get("cards", 700))
    fringe = [] if kind in ("short", "bob", "parted", "bald") else roots(style.get("fine", 1700), .22, .75)     # fine hairs that soften the hairline
    single = [q for q in roots(style.get("single", 900), .10, .62) if unit(q[0] - c)[1] < (-.20 if unit(q[0] - c)[2] > .25 else .15) and unit(q[0] - c)[2] > -.35] if kind == "bun" else []          # single hairs in front and at the temples, each as long as it likes
    more = [q for q in roots(style.get("fine", 1700) * 2, .30, .95) if unit(q[0] - c)[1] < -.25 and unit(q[0] - c)[2] > .25] if kind == "bun" else []
    for number, (p, near, t) in enumerate(everyone + fringe + more + single):
        edge, alone = number >= len(everyone), number >= len(everyone) + len(fringe) + len(more)
        level = 0 if edge else rng.random()      # some strips lie deep, some on top
        L = np.linalg.norm(K - p) * 1.12 if kind == "bun" else length * rng.uniform(.72, 1.1) * (.55 + .45 * t)
        if edge:
            L = min(L, .075) if not alone else rng.uniform(.010, .040)
        k = 4 if alone else (6 if edge else 12) if kind == "bun" else 8 if not wave else 6 + int(4.5 * turns)
        step, phase = L / (k - 1), rng.random() * 6.28
        r_ = unit(p - c)
        if edge and t < .5 and r_[1] < 0 and abs(r_[0]) > .5:          # at the temples the skin picture thins the hair out: a strip there would stand alone
            continue
        q, n = ground(p)
        if kind == "bun" and "part" in style and abs(p[0] - part) < .0016 and p[2] > c[2] + .04 and p[1] < c[1]:
            continue
        ridge = .5 + .5 * math.sin(7.0 * math.atan2(*(unit(p - K) @ np.array([[1, 0], [0, 0], [0, 1]]))) + 2.0 * math.sin(3.1 * p[0] / .05)) if kind == "bun" else 1          # combed hair lies in locks: higher, then lower
        path, ups, sides, along = [], [], [], []
        d = comb(q)
        for i in range(k):
            s = i / (k - 1)
            want = comb(q)
            d = unit(d * .45 + want * .55)
            d = unit(d - n * (d @ n))
            side = unit(np.cross(n, d))
            if kind == "bun":
                h = .0012 + .0012 * smooth(0, .1, s) + (.0008 if edge else lift * (.25 + .40 * level + .45 * ridge) * smooth(0, .25, s))
            else:
                h = .0008 + .0014 * smooth(0, .1, s) + lift * (.30 + .70 * level) * smooth(0, .55, s) * (1 - .35 * smooth(.6, 1, s))
            swing = wave * smooth(0, .35, s) * (.3 if kind == "bun" and style.get("tail") else 1)         # a tie pulls curls flat
            a = phase + s * turns * 6.283
            path.append(q + n * (h + swing * (1 + math.cos(a)) * .5) + side * swing * math.sin(a))
            ups.append(n)
            sides.append(side)
            along.append(q[1])
            if kind == "bun" and np.linalg.norm(q - K) < knot[2] * 1.1:
                d = unit(K - q)
            q, n = ground(q + d * step)
        path, ups, sides = np.array(path), np.array(ups), np.array(sides)
        if kind == "bun" and np.abs(path[:, 0]).max() > wide:      # it would climb over the ear
            continue
        if back > .9 and min(along) < along[0] - .010:     # combed back, nothing falls over the forehead
            continue
        for a in (path, ups, sides):
            for _ in range(2):
                a[1:-1] = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4
        ups, sides = unit(ups), unit(sides)
        if wave:                                 # a curl turns its face as it winds
            go = unit(np.gradient(path, axis=0))
            sides = unit(sides - go * (sides * go).sum(1, keepdims=True))
            ups = unit(ups * .6 + unit(np.cross(go, sides)) * np.sign((np.cross(go, sides) * ups).sum(1, keepdims=True)) * .4)
        tex = rng.choice(LOOSE if number % 3 or t < .4 else MIDDLE) if edge else rng.choice(FULL) if level < .45 else rng.choice(MIDDLE)
        broad = style.get("width", .013) * rng.uniform(.8, 1.25) * (.8 if edge else 1)
        if kind == "bun":                        # a lock gathers at its root, so the hairline shows no square ends
            s = np.linspace(0, 1, k)
            front = smooth(-.20, -.45, r_[1]) * smooth(.70, .50, abs(r_[0])) * (1 if edge else smooth(.95, .75, t))          # in front it begins hair by hair: a lock that gathers there would be a tooth
            gather = .12 + .88 * smooth(0, .022, s * L)
            broad = broad * (gather + (.75 - gather) * front) * (1 - .45 * s ** 2)
            if alone or edge and front > .15:
                go = unit(np.gradient(path, axis=0))
                for _ in range(1 if alone else 3):
                    at = (rng.normal(0, .0014) * (1 - .5 * s))[:, None]
                    out.hair(path + sides * at, sides, ups, rng.uniform(.00018, .00028), near)
                continue
            elif edge:                           # fine hairs, each bundle gathered where it grows, or its root would be a blunt end
                broad = rng.uniform(.0022, .0044) * (.08 + .92 * smooth(0, .012, s * L)) * (1 - .45 * s ** 2)
            elif front > .5:
                tex = rng.choice(LOOSE) if t < .70 else rng.choice(MIDDLE[2:] + LOOSE)
        out.strip(path, sides, ups, broad, int(tex), near)
    if kind == "parted":
        parted(out, style, rng, roots, ground, c, part, eyes)
    if kind == "bald":
        wreath(out, style, rng, roots, ground, c)
    if kind == "short":
        short(out, style, rng, roots, ground, c, part)
    if kind == "bob":
        bob(out, style, rng, roots, ground, c, part, eyes)
    if style.get("wisps"):
        wisps(out, style["wisps"], rng, roots, ground, c)
    if kind == "bun" and style.get("fall"):      # short hairs that slipped out in front and droop over the forehead
        able = [q for q in roots(2400, .10, .75) if unit(q[0] - c)[1] < -.42 and unit(q[0] - c)[2] > .15]
        laid(out, able[:style["fall"]], rng, ground, c, lambda p, r, root: np.array([math.copysign(.35, root[0]) + 4 * root[0], -.45, -.75]), lambda p, r, t: rng.uniform(.010, .030), lambda p, r, t: .0050, .00022, None, lean=.40, stop=eyes[2] + .028, single=True)
    if style.get("stray"):
        stray(out, style["stray"], rng, roots, ground, c, wave)
    if kind == "bun":
        q, n = ground(K)
        m = q + n * knot[2] * .62
        near = everyone[int(np.argmin([np.linalg.norm(p - q) for p, _, _ in everyone]))][1]
        e1 = unit(np.cross(n, [0, 0, 1.0]))
        e2 = np.cross(n, e1)
        tail, first, hang, lines = style.get("tail", 0), out.n, [], []
        for i in range(style.get("locks", 130) if tail else 0):                  # a tail instead of a knot: tied once, then it falls free down the back
            a0, out_, deep = rng.random() * 6.283, math.sqrt(rng.random()), i < 40
            L, k_ = tail * (rng.uniform(.86, 1.04) if rng.random() < .7 else rng.uniform(.55, .9)), 12 + int(5 * turns)
            d, pos, path, phase = unit(n + np.array([0, 0, .25 if tail >= .08 else -2.5])), q + n * .004 + (math.cos(a0) * e1 + math.sin(a0) * e2) * .010 * out_, [], rng.random() * 6.28
            spread_, step = (math.cos(a0) * e1 + math.sin(a0) * e2) * out_, L / (k_ - 1)
            for j in range(k_):
                s = j / (k_ - 1)
                full = math.sin(math.pi * min(1, .10 + s * 1.05)) ** .7 if s < .85 else .6                       # narrow at the tie, full in the middle, thinner at the end
                turn = phase + s * turns * 6.283
                swing = wave * smooth(.05, .35, s)
                path.append(pos + spread_ * (.006 + .024 * tail / .2 * style.get("bushy", 1) * full) + swing * (math.cos(turn) * e1 + math.sin(turn) * n))
                d = unit(d * .72 + np.array([0, .05, -1.0]) * .28)
                pos = pos + d * step
                g, gn = ground(pos)
                away = .030 if tail >= .08 else .004 + .008 * out_       # short ends lie on the nape
                if (pos - g) @ gn < away:
                    pos = g + gn * away
            path = np.array(path)
            lines.append(path)
            hang += [np.tile(np.linspace(0, L / tail, k_), 3)]
            go = unit(np.gradient(path, axis=0))
            side = unit(np.cross(go, unit(spread_ + n * .4)))
            s = np.linspace(0, 1, k_)
            out.strip(path, side, unit(np.cross(side, go)), style.get("width", .013) * rng.uniform(.8, 1.2) * (.45 + .55 * smooth(0, .15, s)) * (1 - .55 * s ** 2), int(rng.choice(FULL if deep else MIDDLE if i % 3 else LOOSE)), near, flat=.5)
        if tail:                                 # for person.py, which hangs the tail on bones: its middle line, and how far down each point lies, from 0 to 1
            long_ = [l for l, h in zip(lines, hang) if h[-1] > .85]
            way = np.mean([np.stack([np.interp(np.linspace(0, 1, 9), np.linspace(0, 1, len(l)), l[:, q]) for q in range(3)], 1) for l in long_], 0)
            grow.sway = None if tail < .08 else (way, first, np.clip(np.concatenate(hang), 0, 1))      # what is short needs no bones
        for i in range(style.get("wraps", 24) if tail else 0):                   # the tie, wound of the hair itself
            a = rng.random() * 6.283 + np.linspace(0, 4.2, 12)
            radial = np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2
            path = q + n * rng.uniform(.004, .013) + radial * .0135
            out.strip(path, np.repeat(n[None], 12, 0), radial, .006, int(rng.choice(FULL)), near, flat=.5)
        for i in range(0 if tail else style.get("wraps", 150)):  # the knot: strands wound round and round, tucked in at the middle
            deep = i < 50
            a0, span = rng.random() * 6.283, rng.uniform(2.2, 3.6)
            lat0 = rng.uniform(-1.15, 1.25)
            lat1 = np.clip(lat0 + rng.normal(0, .55), -1.2, 1.45)
            a = a0 + np.linspace(0, span, 12)
            lat = lat0 + (lat1 - lat0) * np.linspace(0, 1, 12)
            R = knot[2] * (.90 if deep else rng.uniform(.95, 1.05)) * (1 + .05 * np.sin(a * 2 + lat * 3))
            radial = np.cos(lat)[:, None] * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2) + np.sin(lat)[:, None] * n
            path = m + radial * R[:, None] * (1 - np.abs(radial @ n) * .26)[:, None]
            go = unit(np.gradient(path, axis=0))
            out.strip(path, unit(np.cross(radial, go)), radial, .020 if deep else .012 * rng.uniform(.8, 1.3), int(rng.choice(FULL if deep or i % 3 else MIDDLE)), near, flat=.5)
    return out.done()


def beard(P, faces, weight, spec, plain=None):
    """A beard, hair by hair. weight: how thickly it grows at each point, from skin_places.beard(). plain: the same points on the plain head.
    "beard": {length (meters; .002 is about three days), strips (how many hairs), uneven (0 to 1), roots (skin.py), kind ("mustache" for the upper lip only)}."""
    rng = np.random.default_rng(23)
    out = Cards()
    lip = spec.get("kind") == "mustache"
    tri = np.array([t for f in faces for t in ([(f[0], f[1], f[2])] + ([(f[0], f[2], f[3])] if len(f) == 4 else [])) if min(weight[list(t)]) > .02 or max(weight[list(t)]) > .3])
    a, b, c = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1)
    n = unit(n)
    n *= np.sign((n * (a - P.mean(0))).sum(1, keepdims=True))
    pick = rng.choice(len(tri), spec.get("strips", 9000), p=area / area.sum())
    spots = P[tri[rng.integers(0, len(tri), 40), 0]]
    grows = rng.normal(0, 1, 40)                 # it grows in patches, some faster
    size = np.ptp(P[:, 2]) / np.ptp(plain[:, 1]) if lip else 1
    for i in pick:
        u, v = rng.random(2)
        if u + v > 1:
            u, v = 1 - u, 1 - v
        mix = lambda q: q[tri[i, 0]] * (1 - u - v) + q[tri[i, 1]] * u + q[tri[i, 2]] * v
        w, p, m = mix(weight), mix(P), n[i]
        patch = grows[int(np.argmin(((spots - a[i]) ** 2).sum(1)))]
        if rng.random() > w * (1 + .25 * spec.get("uneven", .5) * patch):
            continue
        if lip:                                  # combed down and outward, and trimmed above the mouth: that gives it its lower edge
            q = mix(plain)
            d = np.array([np.sign(q[0]) * min(1.1, .10 + 30 * abs(q[0])) + rng.normal(0, .14), 0, -1.0])
            stop = np.interp(abs(q[0]), (0, .010, .020, .028, .036), (.6742, .6738, .6712, .6655, .6610)) + rng.normal(0, .0007)
            L = float(np.clip((q[1] - stop) * size * np.hypot(1, d[0]), .0025, spec.get("length", .011)))
            k, high, wide = 4, .0012 + .0022 * rng.random(), rng.uniform(.0007, .0016)
        else:
            L = spec.get("length", .002) * (.55 + .45 * w) * float(np.clip(1 + spec.get("uneven", .5) * (.28 * patch + .35 * rng.normal()), .35, 1.7))
            d = np.array([np.sign(p[0]) * .25 + rng.normal(0, .34), -.10, -1.0])
            k, high, wide = (2, .45 * L, .00020) if L < .004 else (3, .40 * L, .00022)
        d = unit(d - m * (d @ m))
        s = np.linspace(0, 1, k)[:, None]
        path = p + d * L * s * .92 + m * (high * np.sin(s * (1.9 if lip else 1.3)) - .0002)
        go = unit(np.gradient(path, axis=0))
        side = unit(np.cross(m[None], go))
        up = np.cross(go, side)
        up = unit(up * np.sign(up @ m)[:, None])
        if lip:
            out.strip(path, side, up, wide * np.linspace(1, .55, k), int(rng.choice(MIDDLE)), int(tri[i, 0]), flat=.5, start=rng.uniform(.25, .45), across=(-1, 1))
        else:
            out.hair(path, side, up, wide * rng.uniform(.8, 1.3), int(tri[i, 0]))
    return out.done()
