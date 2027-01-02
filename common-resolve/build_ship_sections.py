"""Cuts the Common Resolve where it was built, so that a game can break it:

    python tools/run_blender.py common-resolve/build_ship_sections.py <root folder>

Writes damage/common_resolve_sections.glb and .json below <root folder>/common-resolve. The outside is the same as that of the whole ship, which
build_ship_heart.py makes, only with coarser round parts and plainer handrails (S.LOOSE), so swapping the two can't be seen from 20 m on. Afterwards run
part_sections.py with the same folder, then tools/pack_sections.py with the .glb. Each Section_nn_<what> holds:
    Section_nn_Hull            its outside. Below it Section_nn_Inside_Intact: what lies behind the plates and goes with them when they are hit
    Near_Section_nn            handrails, bolts, grips and signs, for whoever is near: visible_within_m says how near. Below Section_nn_Hull, _Intact: those that a hit tears away
    Section_nn_Lights          all that shines on it, painted rooms and drive light included
    Section_nn_Inside          decks, frames, pipes and torn edges. Show it when a neighbor is gone, and with Hurt
    Section_nn_Hurt            scorched, dented, holed, with Section_nn_Hurt_Lights below it: embers, and the lamps that still burn
One rule: show or hide a node with everything below it. Whole: Hull and Lights. Hurt: Hurt and Inside in place of them. Near belongs to both.
The petals swing, so each has a Petal_nn_Hull, _Lights, _Inside and _Hurt and a Near_Petal_nn below the same nodes, and its clip moves them together.
Moving parts, markers and collision hang below their section, with the same names as in the whole ship.
"""
import json
import math
import os
import random
import sys
from collections import defaultdict

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ship_heart as S  # noqa: E402
from build_ship_heart import BLUE, BRONZE, C, CORE, CY, DARK, GUN, ID, PALE, PANEL, R, RIBS, SHADE, TORN, T, WARM, frame, solid  # noqa: E402

rad, cos, sin = math.radians, math.cos, math.sin
HAZARD, FIELD, EMBER, LIT, CABIN, UNLIT = S.HAZARD, S.FIELD, S.EMBER, S.LIT, S.CABIN, S.UNLIT


# ---------------------------------------------------------------- what a break lays bare
def teeth(key, pts, out, rnd, long=.9):
    """Metal torn along a line: shreds of uneven width and length that hang together in places and are missing in others, bent by chance."""
    V, F, M, tone = [], [], [], []
    pts = [Vector(p) for p in pts]
    way = [0.0]
    for a, b in zip(pts, pts[1:]):
        way.append(way[-1] + (b - a).length)

    def at(s):
        i = next((i for i in range(len(pts) - 1) if s <= way[i + 1]), len(pts) - 2)
        return pts[i].lerp(pts[i + 1], min(1, (s - way[i]) / max(way[i + 1] - way[i], 1e-6)))
    s = 0.0
    scale = min(1, long / .9)
    while s < way[-1] - .05:
        w = min(way[-1] - s, scale * .22 * math.exp(rnd.gauss(0, .75)))
        if rnd.random() < .42:                                                  # broken off clean
            s += w * rnd.uniform(.6, 3)
            continue
        p, q = at(s), at(s + w)
        o = (out(p) if callable(out) else Vector(out)).normalized()
        along = (q - p).normalized()
        side = o.cross(along).normalized()
        L = min(long, .10 + long * .22 * rnd.expovariate(1))
        bend, lean = side * rnd.gauss(0, .55), along * rnd.gauss(0, .35)
        n = 2 if L < .25 else 4
        edge = []
        for k in range(n + 1):                                                  # it narrows and curls unevenly to a blunt, slanted end
            t = k / n
            c = p.lerp(q, .5) + o * L * t + (bend + lean) * L * t * t
            h = w * .5 * (1 - t * rnd.uniform(.35, .85))
            edge.append((c - along * h * rnd.uniform(.7, 1.1), c + along * h * rnd.uniform(.5, 1.1) + o * L * t * rnd.uniform(-.15, .15)))
        k0 = len(V)
        V += [e for pair in edge for e in pair]
        c = rnd.uniform(.3, .8)
        tone += [c * (1 - .5 * (i // 2) / n) for i in range(2 * n + 2)]
        for k in range(n):
            F.append([k0 + 2 * k, k0 + 2 * k + 1, k0 + 2 * k + 3, k0 + 2 * k + 2])
            M.append(TORN if rnd.random() < .6 else DARK)
        s += w
    if F:
        S.add(key, V, F, M, tone=tone)


def ragged(pts, back, rnd, deep=1.1, step=.45):
    """A line from the first point to the last, eaten away toward back: where a deck or wall gave way."""
    out = [Vector(pts[0])]
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / step))
        for i in range(n):
            wide = .5 + .5 * math.sin(a.x * .7 + a.z * 1.3 + (i * step) * .9) * math.sin(i * step * .37 + a.z)
            out.append(a.lerp(b, (i + rnd.uniform(.2, .8)) / n) + Vector(back).normalized() * deep * wide * rnd.uniform(.15, 1))
    return out + [Vector(pts[-1])]


def rack(key, M, rnd, w=2.6, d=.9, h=2.3):
    """Storage built to be thrown about: a frame, shelves, and what is strapped to them."""
    for x in (-w / 2, 0, w / 2):
        for y in (-d / 2, d / 2):
            box(key, M @ Matrix.Translation((x, y, 0)), .06, .06, h, GUN)
    for z in (.12, .82, 1.52):
        box(key, M @ Matrix.Translation((0, 0, z)), w, d, .05, SHADE)
        x = -w / 2 + .1
        while x < w / 2 - .3:
            b = rnd.choice((.35, .5, .8))
            if x + b < w / 2 and rnd.random() < .8:
                box(key, M @ Matrix.Translation((x + b / 2, rnd.uniform(-.06, .06), z + .05)), b - .05, d - .22, rnd.choice((.3, .42, .55)), rnd.choice((PALE, SHADE, GUN, GUN, BLUE)))
            x += b
    for z in (.5, 1.2, 1.9):
        box(key, M @ Matrix.Translation((0, -d / 2 - .03, z)), w, .05, .05, HAZARD)


def rev(key, prof, M, mats, seg=20):
    """S.rev with few corners: nobody lives in here, and it is seen for as long as a wreck drifts by."""
    S.rev(key, prof, M, mats, -min(seg, 18))


def rod(key, a, b, r, mat, seg=12):
    """A pipe or wire, closed where it ends: its start is always sunk in something."""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    S.rev(key, [(r, 0), (r, L), (0, L)], frame(a, b - a), mat, -(4 if r < .05 else 6 if r < .12 else 8))


def block(key, M, w, d, h, mat, c=0, r=0):
    """S.block with square edges."""
    box(key, M, w, d, h, mat)


def broken(key, p, d, r, mat, rnd, back=2.4):
    """A pipe or conduit that ends where it was torn: its stump, a jagged rim, and sometimes wires hanging out."""
    p, d = Vector(p), Vector(d).normalized()
    L = rnd.uniform(.1, 1.1)
    e = p + d * L
    rod(key, p - d * back, e, r, mat, 12)
    f = frame(e, d)
    teeth(key, [f @ Vector((r * .95 * cos(T * i / 8), r * .95 * sin(T * i / 8), -.02)) for i in range(9)], d, rnd, r * 1.6)
    for _ in range(rnd.choice((0, 0, 2, 3))):
        a = e
        v = d * .3 + Vector([rnd.uniform(-.2, .2) for _ in range(3)])
        for _ in range(4):
            b = a + v * rnd.uniform(.5, .9)
            rod(key, a, b, .018, rnd.choice((DARK, HAZARD, BLUE)), 5)
            a, v = b, v * .8 + Vector([rnd.uniform(-.13, .13) for _ in range(3)])


def beam(key, a, b, w, h, mat=GUN, side=(0, 0, 1)):
    """An I-beam from a to b."""
    a, b = Vector(a), Vector(b)
    M = frame(a, b - a, side)
    t, e = h * .12, w * .12
    line = [(-h / 2, -w / 2), (-h / 2 + t, -w / 2), (-h / 2 + t, -e), (h / 2 - t, -e), (h / 2 - t, -w / 2), (h / 2, -w / 2)]
    line += [(x, -y) for x, y in line[::-1]]
    solid(key, [[M @ Vector((x, y, z)) for x, y in line] for z in (0, (b - a).length)], mat)


def box(key, M, w, d, h, mat):
    """A plain box for what stands deep inside: square edges."""
    solid(key, [[M @ Vector((x * w / 2, y * d / 2, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (0, h)], mat)


def insides():
    rnd = random.Random(5)
    homes(rnd), core(rnd), outer(rnd), works(rnd), drive(rnd)


def homes(rnd):
    for q, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for end, sy in (("Fore", -1), ("Aft", 1)):
            sec = f"Homes_{S.QUAD[q]}{end}"
            key = (sec, "Inside")
            at = lambda r, t, z, sx=sx, sy=sy: C + Vector((sx * r * sin(t), sy * r * cos(t), z))         # noqa: E731
            decks = [z for z in S.DECKS if (z >= S.CORE_HIGH if sz > 0 else z < S.CORE_LOW)]
            tops = {a: b for a, b in zip(S.DECKS, S.DECKS[1:])}
            for f in decks:
                top = tops.get(f, 31.5)
                rim = min(math.sqrt(R * R - f * f), math.sqrt(max(R * R - top * top, 9))) - .55
                skin = math.sqrt(R * R - f * f) - .55
                e = .16 / max(skin, 1)
                arcs = [e + (T / 4 - 2 * e) * i / 20 for i in range(21)]
                thick = .42 if f in (S.CORE_HIGH, S.DECKS[0]) else .24
                one = ragged([at(skin, arcs[-1], f), at(.6, T / 8, f)], (sx, 0, 0), rnd)
                two = ragged([at(.6, T / 8, f), at(skin, arcs[0], f)], (0, sy, 0), rnd)
                line = [at(skin, t, f) for t in arcs] + one[1:-1] + two[:-1]
                solid(key, [[p + Vector((0, 0, h)) for p in line] for h in (-.06, .012 - thick)], SHADE)
                for t, d, edge in ((e, Vector((-sx, 0, 0)), two), (T / 4 - e, Vector((0, -sy, 0)), one)):       # both cut faces: torn decks, frames, pipes
                    teeth(key, [p + Vector((0, 0, -.16)) for p in edge], d, rnd, 1.1)
                    inward = -d * .35
                    for r in np.arange(4.5, rim - .8, 6.2):
                        beam(key, at(r, t, f - .035) + inward, at(r, t, top - .26) + inward, .30, .30, GUN, d)
                    for r in np.arange(2.5, rim - 1.6, 3.1):
                        broken(key, at(r + rnd.uniform(-.8, .8), t, top - rnd.uniform(.42, .62)), d, rnd.choice((.06, .09, .13, .17)), rnd.choice((PALE, SHADE, BRONZE, WARM)), rnd)
                if top - f < 3 or rim < 8:
                    continue
                for depth, m in ((5.75, PANEL), (8.0, PANEL)):                  # the corridor behind the homes, with a door to each
                    r = math.sqrt(R * R - (f + 1.5) ** 2) - depth
                    if r < 4:
                        continue
                    for a, b in zip(arcs, arcs[1:]):
                        S.quad(key, at(r, a, f - .035), at(r, b, f - .035), at(r, b, top - .25), at(r, a, top - .25), m, at(r + (1 if depth > 7 else -1), (a + b) / 2, f + 1))
                    for i in range(1, 20, 3):
                        d = at(1, arcs[i], 0) - at(0, arcs[i], 0)
                        p = at(r - (.05 if depth < 7 else -.05), arcs[i], f - .035)
                        M = frame(p, d * (1 if depth > 7 else -1), (0, 0, 1))
                        block(key, M @ Matrix.Translation((1.05, 0, 0)), 2.15, 1.05, .06, PALE, .01, .03)
                        block(key, M @ Matrix.Translation((1.75, 0, .05)), .10, 1.05, .03, HAZARD, .005, .01)
                r = math.sqrt(R * R - (f + 1.5) ** 2) - 6.9
                if r > 4:
                    step = max(2, math.ceil(1.75 / (r * T / 80)))               # lamps never touch, nor reach across the cut
                    for i in range(1, 19, step):
                        if r * (i + .5) * T / 80 < .9 or r * (19.5 - i) * T / 80 < .9:
                            continue
                        p = at(r, (arcs[i] + arcs[i + 1]) / 2, top - .33)
                        block(key, frame(p, (0, 0, -1), at(r, arcs[i], 0) - at(r, arcs[i + 1], 0)), 1.4, .22, .05, DARK if rnd.random() < .6 else LIT, .01, .03)
                for i in range(1, 8):                                           # walls of the inner rooms, and the stores' racks and tanks
                    t, r1 = T / 4 * i / 8, math.sqrt(R * R - (f + 1.5) ** 2) - 8.1
                    if r1 > 5:
                        S.quad(key, at(2.5, t, f - .035), at(r1, t, f - .035), at(r1, t, top - .25), at(2.5, t, top - .25), PANEL)
                        for r in np.arange(6, r1 - 2, 4.2):
                            if r * (T / 4 - t) - 1.1 < 1.7:                     # too near the next quarter
                                continue
                            M = frame(at(r, t + 1.1 / r, f - .035), (0, 0, 1), at(r + 1, t, 0) - at(r, t, 0))
                            if rnd.random() < .28:                              # an air or water tank on its cradle, piped to the deck above
                                rev(key, [(0, .2), (.5, .2), (.62, .4), (.62, .62), (.66, .62), (.66, .72), (.62, .72), (.62, 1.5), (.66, 1.5), (.66, 1.6), (.62, 1.6), (.5, 1.95), (0, 2.0)], M, [PALE, PALE, PALE, GUN, GUN, GUN, PALE, GUN, GUN, GUN, PALE, PALE], 20)
                                block(key, M, 1.0, 1.0, .25, GUN, .02, .05)
                                rod(key, M @ Vector((0, 0, 1.9)), M @ Vector((0, 0, top - f - .3)), .07, BRONZE, 8)
                            else:
                                rack(key, M, rnd)
                for d, m in ((7.3, PALE), (7.55, BRONZE), (6.25, GUN)):        # pipes that run on along the corridor
                    r = math.sqrt(R * R - (f + 1.5) ** 2) - d
                    if r > 4:
                        for a, b in zip(arcs, arcs[1:]):
                            rod(key, at(r, a, top - .42), at(r, b, top - .42), .07, m, 8)
            for t in np.linspace(.12, T / 4 - .12, 6):                          # what came up from the core, or hung down to it
                z = S.CORE_HIGH if sz > 0 else S.CORE_LOW
                for r in (6, 14, 22, 28):
                    broken(key, at(r + rnd.uniform(-1, 1), t, z - sz * .3), (0, 0, -sz), rnd.choice((.10, .16, .24)), rnd.choice((PALE, BRONZE, SHADE)), rnd, 1.2)


def core(rnd):
    key = (CORE, "Inside")
    for z, s in ((S.CORE_HIGH, 1), (S.CORE_LOW, -1)):                           # the bulkheads above and below the core: pressure doors, girders, torn trunks
        r = math.sqrt(R * R - z * z) - .6
        ring = [(r * cos(T * i / 64), CY + r * sin(T * i / 64)) for i in range(64)]
        solid(key, [[(x, y, z - s * h) for x, y in ring] for h in (.10, .62)], SHADE)
        for o in np.arange(-24, 25, 6.0):
            w = math.sqrt(max(r * r - o * o, 1)) - .6
            for a, b in (((-w, CY + o), (w, CY + o)), ((o, CY - w), (o, CY + w))):
                n = max(1, round(2 * w / 7))
                for i in range(n):
                    p, q = Vector((*a, 0)).lerp(Vector((*b, 0)), i / n), Vector((*a, 0)).lerp(Vector((*b, 0)), (i + 1) / n)
                    beam(key, p + Vector((0, 0, z)), q + Vector((0, 0, z)), .36, .30)
        for x in np.arange(-31.5, 32, 3.0):                                     # its plates, scuffed and scorched, with stringers between the girders
            for y in np.arange(-31.5, 32, 3.0):
                if math.hypot(abs(x) + 1.5, abs(y) + 1.5) < r - .3:
                    t = rnd.uniform(.80, 1.0) * (.55 + .45 * math.sin(x * .21 + s) * math.cos(y * .17 + 1)) 
                    v = [(x + i * 1.44, CY + y + j * 1.44, z - s * .06) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    S.add(key, v, [[0, 1, 2, 3][::s]], [SHADE], tone=[max(.16, t * rnd.uniform(.85, 1.1)) for _ in v])
                    if rnd.random() < .5:
                        beam(key, (x - .5, CY + y - 1.4, z - s * .02), (x - .5, CY + y + 1.4, z - s * .02), .14, .14)
                    if rnd.random() < .10:
                        block(key, frame((x + .4, CY + y, z - s * .05), (0, 0, s)), 1.1, .9, rnd.uniform(.2, .5), rnd.choice((GUN, SHADE)), .03, .08)
        for i in range(30):
            a, q = T * i / 30 + .1, rnd.uniform(6, r - 4)
            M = frame((q * cos(a), CY + q * sin(a), z - s * .1), (0, 0, s))
            if i % 3 == 0:                                                      # a stair or lift trunk, sealed the moment the homes went
                rev(key, [(1.5, 0), (1.5, .8), (1.35, .8), (1.35, .15), (0, .15)], M, [PALE, TORN, DARK, GUN], 28)
                block(key, M @ Matrix.Translation((0, 0, .16)), 1.5, .16, .05, HAZARD, .01, .04)          # the bar of the hatch that closed below it
                teeth(key, [M @ Vector((1.42 * cos(T * k / 20), 1.42 * sin(T * k / 20), .78)) for k in range(21)], (0, 0, s), rnd, .7)
            else:
                broken(key, M.translation, (0, 0, s), rnd.choice((.12, .2, .3)), rnd.choice((PALE, BRONZE, SHADE)), rnd, .5)
        teeth(key, [(x, y, z - s * .05) for x, y in ring + ring[:1]], lambda p, s=s: (p - C).normalized() * .5 + Vector((0, 0, s)), rnd, 1.1)
    Z = S.APO * math.tan(rad(21)) - .5
    for s in (-1, 1):                                                           # the deck plates between the core and the works above and below
        solid(key, [[(x, y, s * z) for x, y in ((-20.6, 16.6), (20.6, 16.6), (20.6, 67), (-20.6, 67))] for z in (Z - .35, Z)], SHADE)
        for y in np.arange(18, 67, 6.0):
            beam(key, (-20, y, s * (Z + .17)), (20, y, s * (Z + .17)), .4, .3)
        for i in range(26):
            broken(key, (rnd.uniform(-19, 19), rnd.uniform(18, 66), s * Z), (0, 0, s), rnd.choice((.1, .16, .24, .34)), rnd.choice((PALE, BRONZE, SHADE)), rnd, .3)
    solid(key, [[(x, y, z) for y, z in ((16.8, -7.8), (41.3, -7.8), (41.3, 7.8), (16.8, 7.8))] for x in (-1.55, -1.36)], PALE)      # behind the starboard hangar
    block(key, frame((-1.56, 38, .15), (-1, 0, 0), (0, 0, 1)), 2.3, 1.5, .10, HAZARD, .02, .04)            # its door, which sealed
    for y in np.arange(18, 41, 4.4):
        beam(key, (-1.72, y, -7.6), (-1.72, y, 7.6), .3, .3, GUN, (1, 0, 0))
        for z in (-6.2, 5.4, 6.6):
            broken(key, (-1.6, y + 1.5, z), (-1, 0, 0), rnd.choice((.1, .2, .28)), rnd.choice((PALE, BRONZE)), rnd, .1)
    y = S.COIL0
    for a in RIBS:                                                              # where the coil was
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        teeth(key, [d * 12.4 + Vector((.8 * cos(T * i / 12), y, .8 * sin(T * i / 12))) for i in range(13)], (0, 1, 0), rnd, 1.0)
        for r in (7.4, 9.2, 10.8):
            broken(key, d * r + Vector((0, y, 0)), (0, 1, 0), .18, rnd.choice((BRONZE, PALE)), rnd, .8)
        d2 = Vector((cos(rad(a)) * 9.0, -40.6, sin(rad(a)) * 9.0))              # where a rib was bolted on
        broken(key, d2, (d2.x, 6, d2.z), .35, BRONZE, rnd, .8)


def outer(rnd):
    for k in range(6):
        sec, a = "Petal_" + S.PETAL_NAMES[k], RIBS[k]
        key = (sec, "Inside")
        p = [S.tri(a, -r * cos(rad(169.5)), r * sin(rad(169.5)), t) for r, t in ((35.3, -1.3), (38.8, -1.5), (38.8, 1.5), (35.3, 1.3), (35.3, -1.3))]
        d = S.tri(a, -cos(rad(172)), sin(rad(172))) - S.tri(a, -cos(rad(169.5)), sin(rad(169.5)))
        solid(key, [[q - d.normalized() * o for q in p[:4]] for o in (.1, .25)], DARK)
        teeth(key, p, d, rnd, 1.3)
        for r in (36.1, 37.0, 37.9):
            broken(key, S.tri(a, -r * cos(rad(169.5)), r * sin(rad(169.5)), rnd.uniform(-.7, .7)), d, .2, rnd.choice((BRONZE, PALE)), rnd, .2)
        key = (sec, f"Petal_{k + 1:02d}_Inside")                                # between the petal's two skins: ribs of its own, and the lines that feed the ram
        for th in range(30, 112, 6):
            pts = [C + S.Vector(q) for q in [(0, 0, 0)]][:0]
            for u in np.linspace(-.9, .9, 9):
                b = rad(a + u * S.half_width(th))
                r = 38.45
                pts.append(C + Vector((r * sin(rad(th)) * cos(b), -r * cos(rad(th)), r * sin(rad(th)) * sin(b))))
            for p, q in zip(pts, pts[1:]):
                beam(key, p, q, .14, 1.1, GUN, (p - C))
        for u in (-.6, -.25, .25, .6):
            pts = []
            for th in range(28, 113, 7):
                b = rad(a + u * S.half_width(th))
                pts.append(C + Vector((38.1 * sin(rad(th)) * cos(b), -38.1 * cos(rad(th)), 38.1 * sin(rad(th)) * sin(b))))
            for p, q in zip(pts, pts[1:]):
                rod(key, p, q, .12, rnd.choice((PALE, BRONZE)), 8)
        sec, b = "Tank_" + S.TANK_NAMES[k], rad(S.BAYS[k])
        key, d = (sec, "Inside"), Vector((cos(b), 0, sin(b)))
        mid = d * S.TANK_AT + Vector((0, S.TANK_Y, 0))
        h = S.TANK_L / 2
        rev(key, [(0, -h + 1.1), (4.4, -h + 1.9), (7.4, -h + 4.2), (8.1, -h + 6.4), (8.1, h - 6.4), (7.4, h - 4.2), (4.4, h - 1.9), (0, h - 1.1)], frame(mid, (0, 1, 0)), PALE, 40)         # the inner tank
        for y in np.arange(-10.5, 10.6, 3.0):                                   # hoops between the two walls
            rev(key, [(8.12, y - .15), (8.62, y - .15), (8.62, y + .15), (8.12, y + .15)], frame(mid, (0, 1, 0)), GUN, 40)
        for y in (-3, 3):
            broken(key, d * 4.0 + Vector((0, S.TANK_Y + y, 0)), -d, .30, PALE, rnd, .5)
        for y in (-10, 10):
            for s in (-1, 1):
                t = rad(S.BAYS[k] + s * 30)
                p = Vector((S.RAIL * cos(t), S.TANK_Y + y, S.RAIL * sin(t)))
                q = mid + Vector((9.2 * cos(b + math.pi - s * rad(40)), y, 9.2 * sin(b + math.pi - s * rad(40))))
                M = frame(p.lerp(q, .2), p - q)
                teeth(key, [M @ Vector((.33 * cos(T * i / 8), .33 * sin(T * i / 8), 0)) for i in range(9)], p - q, rnd, .7)


def works(rnd):
    Z = S.APO * math.tan(rad(21)) + .25
    for q, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        key = ("Works_" + S.QUAD[q], "Inside")
        wide = lambda z: min(19.6, 19.6 - (abs(z) - 9) * .577 * 1.75) if abs(z) > 9 else 19.6             # noqa: E731
        for i, z in enumerate((Z, Z + 3.6, Z + 7.0)):                           # three machinery decks, open where they were torn
            w = max(6, wide(z + 2.0))
            solid(key, [[(sx * x, y, sz * h) for x, y in ((.25, 21.2), (w, 21.2), (w, 66.6), (.25, 66.6))] for h in (z, z + .22)], SHADE)
            teeth(key, [(sx * .25, y, sz * (z + .1)) for y in np.linspace(21.2, 66.6, 24)], (-sx, 0, 0), rnd)
            teeth(key, [(sx * x, 21.2, sz * (z + .1)) for x in np.linspace(.3, w, 10)], (0, -1, 0), rnd)
            if i == 2:
                continue
            top = z + (3.6, 3.4)[i]
            for y in np.arange(22, 67, 5.5):
                beam(key, (sx * .45, y, sz * (z + .2)), (sx * .45, y, sz * top), .3, .3, GUN, (1, 0, 0))
                broken(key, (sx * .5, y + rnd.uniform(1, 4), sz * (top - .5)), (-sx, 0, 0), rnd.choice((.1, .17, .28)), rnd.choice((PALE, BRONZE, SHADE)), rnd)
                broken(key, (sx * .5, y + rnd.uniform(1, 4), sz * (top - .95)), (-sx, 0, 0), rnd.choice((.08, .12)), rnd.choice((PALE, BRONZE)), rnd)
                for x in np.arange(3.5, w - 2, 5.0):                            # pumps, coolers and switch gear
                    M = frame((sx * x, y + 2.2, sz * (z + .2)), (0, 0, sz))
                    if rnd.random() < .45:
                        rev(key, [(0, 0), (1.1, 0), (1.1, .3), (.9, .4), (.9, 2.0), (.6, 2.4), (0, 2.5)], M, [GUN, GUN, GUN, rnd.choice((PALE, BLUE)), GUN, GUN], 20)
                    else:
                        block(key, M, 2.6, 1.5, rnd.uniform(1.4, 2.6), rnd.choice((PALE, SHADE)), .05, .1)
        for i in range(4):                                                      # the torpedo magazine
            for j in range(3):
                rev(key, [(0, 0), (.28, 0), (.42, .5), (.42, 3.9), (.3, 4.4), (0, 4.5)], frame((sx * (2.2 + j * 1.05), 30.0 if sx * sz > 0 else 41.0, sz * (Z + .8 + i * .0 + 3.6 * (i > 1) + (i % 2) * 1.05)), (0, 1, 0)), [BLUE, BLUE, PALE, GUN, GUN], 14)
    key = ("Hangar_Starboard", "Inside")
    for z in (-7.6, 7.6):
        solid(key, [[(x, y, z + o) for x, y in ((-1.9, 16.8), (-15.5, 16.8), (-21.2, 21), (-21.2, 41.2), (-1.9, 41.2))] for o in (-.12, .12)], SHADE)
        teeth(key, [(-1.9, y, z) for y in np.linspace(16.8, 41.2, 24)], (1, 0, 0), rnd)
        teeth(key, [(x, 41.2, z) for x in np.linspace(-1.9, -21, 20)], (0, 1, 0), rnd)
        for y in np.arange(18, 41, 4.4):
            beam(key, (-2.2, y, z), (-21, y, z), .3, .5)
            broken(key, (-2.0, y + 2, z * .78), (1, 0, 0), rnd.choice((.12, .2, .3)), rnd.choice((PALE, BRONZE)), rnd)
        for x in np.arange(-4, -21, -3.3):
            broken(key, (x, 41.3, z * .78), (0, 1, 0), rnd.choice((.12, .2, .3)), rnd.choice((PALE, BRONZE)), rnd)


def drive(rnd):
    for q, a in enumerate((60, 120, 240, 300)):
        key = ("Engine_" + S.QUAD[q], "Inside")
        M = frame((cos(rad(a)) * 17.6, 70.6, sin(rad(a)) * 17.6), (0, 1, 0), (cos(rad(a)), 0, sin(rad(a))))
        rev(key, [(0, -.8), (2.9, -.8), (2.9, -.95)], M, [SHADE, GUN], 32)
        teeth(key, [M @ Vector((2.95 * cos(T * i / 24), 2.95 * sin(T * i / 24), -1.0)) for i in range(25)], (0, -1, 0), rnd, 1.1)
        for i in range(9):
            t = T * i / 9
            broken(key, M @ Vector((1.9 * cos(t), 1.9 * sin(t), -.8)), (0, -1, 0), rnd.choice((.14, .22, .3)), rnd.choice((PALE, BRONZE, SHADE)), rnd, .1)
        beam(key, M @ Vector((-2.4, 0, -1.2)), M @ Vector((2.4, 0, -1.2)), .5, .5)
    pitch = (S.COIL1 - S.COIL0) / 4
    for k in range(4):
        key = (f"Coil_{k + 1}", "Inside")
        for y, s in ((S.COIL0 + pitch * k + .03, -1), (S.COIL0 + pitch * (k + 1) - .03, 1)):
            if k == 3 and s > 0:
                continue
            rev(key, [(3.0, y - s * .5), (5.2, y - s * .5), (5.2, y - s * .1), (3.0, y - s * .1)], frame((0, 0, 0), (0, 1, 0)), [GUN, DARK, GUN], 36)
            for a in RIBS:
                d, t = Vector((cos(rad(a)), 0, sin(rad(a)))), Vector((-sin(rad(a)), 0, cos(rad(a))))
                teeth(key, [d * r + t * w + Vector((0, y, 0)) for r, w in ((11.9, -.8), (12.9, -.8), (13.3, 0), (12.9, .8), (11.9, .8), (11.9, -.8))], (0, s, 0), rnd, 1.2)
                broken(key, d * 12.5 + t * .35 + Vector((0, y, 0)), (0, s, 0), .2, BRONZE, rnd, .3)
                broken(key, d * 12.5 - t * .35 + Vector((0, y, 0)), (0, s, 0), .14, PALE, rnd, .3)


# ---------------------------------------------------------------- hurt: holes, dents, soot, dark windows
WOUNDS = [((36, -7.4), 6.6), ((-62, -8), 6.0), ((-118, -8), 5.2)]                                          # around the core, on decks where nobody walks


def wound(rnd):
    """What the holes in the core show: cabin decks that gave way, the corridor wall behind them, pipes and hanging cables. Only part of the Hurt state."""
    key = (CORE, "Wound")
    for (psi, z0), q in WOUNDS:
        w = math.degrees((q + 3.5) / R)
        decks = [d for d in S.DECKS if z0 - q - 3.2 < d < z0 + q + .5 and d >= S.CORE_LOW]
        for f in decks:
            top = min([d for d in S.DECKS if d > f])
            skin = math.sqrt(R * R - f * f) - .7
            at = lambda a, r, z: C + Vector((r * sin(rad(a)), -r * cos(rad(a)), z))                         # noqa: E731
            arc = list(np.linspace(psi - w, psi + w, 15))
            eat = max(0, 1 - abs(f - z0) / q) * 4.2                             # the blast reached deepest in the middle
            edge = ragged([at(a, skin - eat * max(0, cos(rad((a - psi) / w * 90))) ** .6, f) for a in arc], Vector((-sin(rad(psi)), cos(rad(psi)), 0)), rnd, 1.3)
            back = [at(a, skin - 11.5, f) for a in arc[::-1]]
            solid(key, [[p + Vector((0, 0, h)) for p in edge + back] for h in (-.02, -.26)], SHADE)
            out = Vector((sin(rad(psi)), -cos(rad(psi)), -.35))
            teeth(key, [p + Vector((0, 0, -.12)) for p in edge], out, rnd, 1.5)
            for r, m in ((skin - 5.6, PANEL), (skin - 7.6, PANEL), (skin - 11.4, PANEL)):
                for i, (a, b) in enumerate(zip(arc, arc[1:])):
                    if r > skin - 7 and abs(a - psi) < w * .55 * (1 - abs(f - z0) / (q + 2)) + 1:
                        continue                                                # blown in
                    S.quad(key, at(a, r, f), at(b, r, f), at(b, r, top - .26), at(a, r, top - .26), m, at(psi, skin + 9, f + 1))
            for a in arc[2:-1:3]:
                beam(key, at(a, skin - 4.9, f), at(a, skin - 4.9, top - .26), .26, .26, GUN, at(a, 1, 0) - at(a, 0, 0))
            for a in arc[1:-1:2]:                                               # walls between cabins, bent
                p, r0 = at(a, skin - 5.6, f), rnd.uniform(1.2, 4.0)
                e = at(a + rnd.uniform(-1, 1), skin - r0, f)
                line = ragged([e, e + Vector((rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), top - f - .26))], p - e, rnd, .9)
                solid(key, [[v + (at(a + 90, 1, 0) - at(a + 90, 0, 0)) * o for v in [p] + line + [p + Vector((0, 0, top - f - .26))]] for o in (-.05, .05)], PALE)
            for i in range(7):
                a = rnd.uniform(psi - w * .8, psi + w * .8)
                broken(key, at(a, skin - rnd.uniform(3.2, 5.6), top - rnd.uniform(.4, .7)), out, rnd.choice((.06, .09, .14)), rnd.choice((PALE, BRONZE, SHADE)), rnd, 4)
            for i in range(6):                                                  # cables that came down
                a = rnd.uniform(psi - w * .7, psi + w * .7)
                p = at(a, skin - rnd.uniform(1.5, 5), top - .28)
                v = Vector((0, 0, -1)) * rnd.uniform(.3, .6)
                for _ in range(rnd.randint(3, 6)):
                    n = p + v
                    rod(key, p, n, .022, rnd.choice((DARK, DARK, HAZARD, BLUE)), 5)
                    p, v = n, v + Vector([rnd.uniform(-.16, .16) for _ in range(3)])


def hits():
    """Where each section was hit: place, radius, and how far through."""
    out = defaultdict(list)
    ball = lambda psi, z: S.on_ball(psi, S.level(z))                               # noqa: E731
    out[CORE] = [(ball(*a), q, 9) for a, q in WOUNDS] + [(Vector((6.5, S.dome(10) + .2, 7.5)), 4.2, 5), (Vector((-7.2, S.dome(8) + .2, -1.5)), 4.0, 6),
                 (Vector((2.6, -14, .6)), 2.3, 6), (Vector((22, 53, 3)), 5.0, 6), (Vector((21, 62, -5)), 3.5, 6), (Vector((-22, 56, -2)), 4.5, 6), (Vector((-8, 20, 21)), .01, 1)]
    for k in range(6):
        for th, u, r in ((52 + 5 * (k % 3), .35 - .25 * (k % 3), 5.2), (86 - 4 * (k % 2), -.45, 3.6), (36, -.55 + .3 * (k % 3), 2.8)):
            a = rad(RIBS[k] + u * S.half_width(th))
            out[f"Petal_{k + 1:02d}"].append((C + Vector((38.5 * sin(rad(th)) * cos(a), -38.5 * cos(rad(th)), 38.5 * sin(rad(th)) * sin(a))), r, 99))
        out["Petal_" + S.PETAL_NAMES[k]].append((S.tri(RIBS[k], -37.5 * cos(rad(150)), 37.5 * sin(rad(150)), 1.5 * (-1) ** k), 1.9, 2))
        b = rad(S.BAYS[k])
        d = Vector((cos(b), 0, sin(b)))
        t = Vector((-sin(b), 0, cos(b)))
        mid = d * S.TANK_AT + Vector((0, S.TANK_Y, 0))
        out["Tank_" + S.TANK_NAMES[k]] = [(mid + (d * .8 + t * .6 * (-1) ** k).normalized() * 9 + Vector((0, -4 + 3 * (k % 3), 0)), 4.6, 99), (mid + (d * .3 - t * .95 * (-1) ** k).normalized() * 9 + Vector((0, 7, 0)), 2.8, 4)]
    for q, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        out[f"Homes_{S.QUAD[q]}Fore"] = [(ball(sx * 42, sz * 18.5), 6.2, 9), (ball(sx * 74, sz * 23), 3.6, 7)]
        out[f"Homes_{S.QUAD[q]}Aft"] = [(ball(sx * 128, sz * 18), 5.6, 9), (ball(sx * 100, sz * 25), 3.4, 7)]
        a = rad((60, 120, 240, 300)[q])
        d = Vector((cos(a), 0, sin(a)))
        out["Works_" + S.QUAD[q]] = [(d * 22 + Vector((0, 46 - 10 * (q % 2), 0)), 5.4, 8), (S.on_block((40, 140, 220, 320)[q], 61), 3.4, 6)]
        out["Engine_" + S.QUAD[q]] = [(d * 21 + Vector((0, 77, 0)), 2.2, 9), (d * 20.6 + Vector((2 * sx, 73, 0)), 1.5, 2)]
    out["Hangar_Starboard"] = [(Vector((-22, 35, 6.2)), 4.8, 6), (Vector((-18, 18, -3)), 3.6, 6)]
    for k in range(4):
        a = rad(50 + 97 * k)
        out[f"Coil_{k + 1}"] = [(Vector((12.3 * cos(a), S.COIL0 + 9.75 * k + 5, 12.3 * sin(a))), 3.8, 5), (Vector((-12 * cos(a), S.COIL0 + 9.75 * k + 3, -12 * sin(a))), 2.2, 4)]
    return {k: [h for h in v if h[1] > .1] for k, v in out.items()}


def pick(g, keep):
    """Some faces of a geometry list."""
    k = [i for i in range(len(g[1])) if keep(Vector(g[0][g[1][i][0]]), g[2][i])] if g else []
    use = sorted({i for q in k for i in g[1][q]})
    new = dict(zip(use, range(len(use))))
    return ([g[0][i] for i in use], [[new[i] for i in g[1][q]] for q in k], [g[2][q] for q in k], [g[3][q] for q in k], [g[4][i] for i in use]) if k else None


def part(inside, holes):
    """An inside in two: what a hit leaves alone, and what it tears or puts out."""
    hit = lambda p, m: m in S.GLOWS or any((p - h[0]).length < h[1] * 1.9 + 2 for h in holes)                # noqa: E731
    return pick(inside, lambda p, m: not hit(p, m)), pick(inside, hit)


def shines(p, holes):
    """A third of the lights that no hit came near stay on."""
    return all((p - h[0]).length > h[1] * 2.2 for h in holes) and hash(tuple(round(c / 7) for c in p)) % 3 == 0


def hurt(parts, holes, name, mats, origin, rnd, center, dead):
    """The same surfaces after the hits. parts: geometry lists as in S.GEO, the outside first, then what stands behind it."""
    bm = bmesh.new()

    def take(g, keep):
        m = [g[2][k] for k in keep]
        m = [UNLIT if a == CABIN else DARK if a in (LIT, FIELD, S.ENGINE, S.RED, S.GREEN, S.WHITE, S.CORE_LIGHT, S.RIM_LIGHT) else a for a in m]
        me = S.mesh_of("tmp", [(g[0], [g[1][k] for k in keep], m, [g[3][k] for k in keep], g[4])], ALL)
        seen, old = sorted(set(m)), set(bm.faces)                               # mesh_of numbers only the materials it uses: back to the full list
        bm.from_mesh(me)
        for f in bm.faces:
            if f not in old:
                f.material_index = seen[f.material_index]
        bpy.data.meshes.remove(me)
    take(parts[0], range(len(parts[0][1])))
    if parts[1]:
        take(parts[1], range(len(parts[1][1])))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for step in range(4):                                                       # finer where it will bend and tear
        edges = [e for e in bm.edges if e.calc_length() > (1.6, 1.0, .75, .48)[step] and any(min((v.co - h[0]).length for v in e.verts) < h[1] * (1.45 if step < 3 else 1.12) + e.calc_length() * .5 and (step < 3 or (e.verts[0].co - h[0]).length > h[1] * .6) for h in holes)]
        if edges:
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=False)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    wave = [[(rnd.uniform(0, T), rnd.randint(2, 7), rnd.uniform(.05, .17)) for _ in range(4)] for _ in holes]
    col = bm.verts.layers.float_color["Tone"]
    gone = set()
    frames = []
    for (p, r, deep), w in zip(holes, wave):
        ax = (center - p).normalized()
        frames.append((p, r, deep, ax, ax.orthogonal().normalized(), w))

    def reach(co, f):                                                           # 1 at the ragged edge of the hole
        p, r, deep, ax, x, w = f
        v = co - p
        h = v.dot(ax)
        flat = v - ax * h
        a = math.atan2(flat.dot(ax.cross(x)), flat.dot(x))
        edge = r * (1 + sum(k * math.sin(n * a + o) for o, n, k in w))
        side = flat.length / edge
        return side if -r * 1.2 < h < deep else max(side, abs(h) / r), h
    for f in bm.faces:
        c = f.calc_center_median()
        if any(reach(c, q)[0] < .78 and -q[1] < reach(c, q)[1] < q[2] * (.55 if q[2] < 90 else 1) for q in frames):
            gone.add(f)
    before = {e for e in bm.edges if len(e.link_faces) == 1}
    for v in bm.verts:
        soot = 1.0
        for q in frames:
            d = (v.co - q[0]).length / q[1]
            k, h = reach(v.co, q)
            if d < 2.3:
                t = max(0, min(1, (d - .75) / 1.55))
                soot = min(soot, .05 + .95 * t ** .9 * (.9 + .1 * math.sin(v.co.x * 2.1 + v.co.y * 1.7 + v.co.z * 2.6)))
            if d < 1.5:                                                         # the plates around it are pushed in
                v.co += q[3] * (1.5 - d) ** 2 * .55 * min(q[1] / 4, 1.2) * (1 + .5 * math.sin(v.co.x * 3 + v.co.z * 4))
        c = v[col]
        v[col] = (c[0] * soot, c[1] * soot, c[2] * soot, 1)
    bmesh.ops.delete(bm, geom=list(gone), context="FACES")
    lip, ember = [], []
    for e in bm.edges:                                                          # torn metal curls out of every new edge
        if len(e.link_faces) == 1 and e not in before and e.calc_length() > .12:
            mid = (e.verts[0].co + e.verts[1].co) / 2
            q = min(frames, key=lambda q: (mid - q[0]).length / q[1])
            n = e.link_faces[0].normal
            o = mid - e.link_faces[0].calc_center_median()
            o = (o - n * o.dot(n)).normalized()
            if rnd.random() < .6:
                L = min(1.3, .12 + .28 * rnd.expovariate(1)) * min(1.3, q[1] / 3.5)
                lip.append((e.verts[0].co.copy(), e.verts[1].co.copy(), mid + o * L * .8 + n * rnd.uniform(-.5, .7) * L))
            elif not dead and rnd.random() < .5:
                ember.append((e.verts[0].co.copy(), e.verts[1].co.copy(), mid + o * .10))
    if len(parts) > 2 and parts[2]:                                             # what the hole shows was made torn
        g = parts[2]
        take((g[0], g[1], g[2], g[3], [t * .6 for t in g[4]]), range(len(g[1])))
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return trim(name, me, lip, mats, origin), ember


ALL = []


def joined(parts):
    """Several geometry lists as one."""
    V, F, M, U, N = [], [], [], [], []
    for v, f, m, uv, t in parts:
        n = len(V)
        V, F, M, U, N = V + list(v), F + [[i + n for i in q] for q in f], M + list(m), U + list(uv), N + list(t)
    return V, F, M, U, N


def trim(name, me, lip, mats, origin):
    """Adds the torn lips, moves the mesh to its section's origin and keeps only the materials that it uses."""
    bm = bmesh.new()
    bm.from_mesh(me)
    uv, col = bm.loops.layers.uv["UVMap"], bm.verts.layers.float_color["Tone"]
    for a, b, c in lip:
        vs = [bm.verts.new(p) for p in (a, b, c)]
        for v, t in zip(vs, (.10, .10, .42)):
            v[col] = (t, t, t, 1)
        f = bm.faces.new(vs)
        f.material_index = TORN
        for l, p in zip(f.loops, ((0, 0), ((b - a).length * 2, 0), ((b - a).length, (c - a).length * 2))):
            l[uv].uv = p
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    bpy.data.meshes.remove(me)
    for i in used:
        out.materials.append(mats[i])
    out.polygons.foreach_set("use_smooth", [True] * len(out.polygons))
    out.set_sharp_from_angle(angle=rad(32))
    out.color_attributes.active_color_index = out.color_attributes.render_color_index = out.color_attributes.find("Tone")
    return out


# ---------------------------------------------------------------- weight, joins, states
SOLID = dict(Heart=.16, Petal=.55, Homes=.13, Tank=.22, Works=.32, Engine=.75, Hangar=.15, Coil=.6)                # tonnes in a cubic meter of its collision bodies
STRONG = dict(Heart=1.0, Petal=.9, Homes=.45, Tank=.35, Works=.6, Engine=.55, Hangar=.5, Coil=.4)


def weigh():
    """Volume and center of mass of each section, from its convex collision bodies."""
    out = {}
    for s in S.SECTIONS:
        V, M = 0.0, Vector()
        for name, sec, parent, pts in S.COLL:
            if sec == s and name.startswith("Collision_Section"):
                T_ = S.place(parent) if parent else Matrix()
                bm = bmesh.new()
                for p in pts:
                    bm.verts.new(T_ @ p)
                bmesh.ops.convex_hull(bm, input=bm.verts)
                bm.normal_update()
                o = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
                for f in bm.faces:
                    vs = [v.co for v in f.verts]
                    for i in range(1, len(vs) - 1):
                        v = abs((vs[0] - o).dot((vs[i] - o).cross(vs[i + 1] - o))) / 6
                        V += v
                        M += v * (o + vs[0] + vs[i] + vs[i + 1]) / 4
                bm.free()
        out[s] = (V, M / V)
    return out


def joins():
    J = []
    add = lambda a, b, at, d, area: J.append((a, b, Vector(at), Vector(d).normalized(), area))              # noqa: E731
    for k in range(6):
        a, b = RIBS[k], S.BAYS[k]
        p = S.tri(a, -37 * cos(rad(169.5)), 37 * sin(rad(169.5)))
        add(CORE, "Petal_" + S.PETAL_NAMES[k], p, (cos(rad(a)), 0, sin(rad(a))), 12)
        add(CORE, "Tank_" + S.TANK_NAMES[k], (S.RAIL * cos(rad(b)), S.TANK_Y, S.RAIL * sin(rad(b))), (cos(rad(b)), 0, sin(rad(b))), 3)
    for q, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        z = S.CORE_HIGH if sz > 0 else S.CORE_LOW
        r = math.sqrt(R * R - z * z)
        half = .5 * (R * R * math.acos(abs(z) / R) - abs(z) * r)                # the cut face between two neighbors, a quarter of it each
        for e, sy in (("Fore", -1), ("Aft", 1)):
            add(CORE, f"Homes_{S.QUAD[q]}{e}", (sx * r * .42, CY + sy * r * .42, z), (0, 0, sz), round(math.pi * r * r / 4))
            if sx > 0:
                add(f"Homes_{S.QUAD[q]}{e}", f"Homes_{S.QUAD[{0: 1, 3: 2}[q]]}{e}", (0, CY + sy * r * .4, z + sz * 8), (-1, 0, 0), round(half))
        add(f"Homes_{S.QUAD[q]}Fore", f"Homes_{S.QUAD[q]}Aft", (sx * r * .4, CY, z + sz * 8), (0, 1, 0), round(half))
        add(CORE, "Works_" + S.QUAD[q], (sx * 10, 44, sz * 8.6), (0, 0, sz), 880)
        a = rad((60, 120, 240, 300)[q])
        add("Works_" + S.QUAD[q], "Engine_" + S.QUAD[q], (cos(a) * 17.6, 69.6, sin(a) * 17.6), (0, 1, 0), 28)
    add("Works_TopPort", "Works_TopStarboard", (0, 44, 15), (-1, 0, 0), 560)
    add("Works_BottomPort", "Works_BottomStarboard", (0, 44, -15), (-1, 0, 0), 560)
    add(CORE, "Hangar_Starboard", (-1.5, 30, 0), (-1, 0, 0), 370)
    add("Works_TopStarboard", "Hangar_Starboard", (-11, 30, 8.6), (0, 0, -1), 400)
    add("Works_BottomStarboard", "Hangar_Starboard", (-11, 30, -8.6), (0, 0, 1), 400)
    for k in range(4):
        add(CORE if not k else f"Coil_{k}", f"Coil_{k + 1}", (0, S.COIL0 + 9.75 * k, 0), (0, 1, 0), 15)
    return J


def states(mass):
    """Three looks that were judged by eye. Loose: where a section drifts, in meters from its place, and how it has turned."""
    rnd = random.Random(21)

    def loose(s, by, turn, axis=None):
        q = Quaternion(Vector(axis) if axis else Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized(), rad(turn))
        return s, mass[s][1] + Vector(by), q
    damaged = dict(hurt=["Petal_UpperPort", "Petal_LowerPort", "Homes_TopPortFore", "Tank_Port", "Works_TopPort"], gone=["Tank_TopPort"], loose=[])
    heavy = dict(hurt=["Petal_Top", "Petal_UpperStarboard", "Petal_LowerPort", "Petal_Bottom", "Homes_TopStarboardFore", "Homes_TopPortAft", "Homes_BottomPortFore", "Tank_Port", "Tank_BottomPort", "Works_TopPort", "Works_BottomPort",
                       "Engine_TopPort", "Hangar_Starboard", "Coil_1", "Coil_2", "Coil_3"],
                 gone=["Tank_TopPort", "Coil_4"], loose=[loose("Petal_UpperPort", (30, -12, 26), 38, (.3, 1, .2)), loose("Homes_TopPortFore", (19, -15, 24), 24, (1, .3, .4)), loose("Engine_BottomPort", (16, 22, -19), 50)])
    wreck = []
    for s in S.SECTIONS[1:]:
        p = mass[s][1]
        out = Vector((p.x, 0, p.z)).normalized() if math.hypot(p.x, p.z) > 2 else Vector()
        k = s.split("_")[0]
        far = {"Petal": 19, "Homes": 13, "Tank": 15, "Works": 12, "Engine": 20, "Hangar": 20, "Coil": 7}[k] * rnd.uniform(.75, 1.35)
        by = out * far + Vector((rnd.uniform(-4, 4), {"Petal": -6, "Homes": -9 if "Fore" in s else 7, "Tank": rnd.uniform(-7, 7), "Works": rnd.uniform(0, 8), "Engine": 20, "Hangar": -4, "Coil": 8 + 6.5 * int(s[-1]) if k == "Coil" else 0}[k], rnd.uniform(-4, 4)))
        wreck.append(loose(s, by, {"Petal": 34, "Homes": 20, "Tank": 42, "Works": 22, "Engine": 75, "Hangar": 32, "Coil": 24}[k] * rnd.uniform(.6, 1.35)))
    return dict(damaged=damaged, heavily_damaged=heavy, destroyed=dict(hurt=list(S.SECTIONS), gone=[], loose=wreck))


def follow(ob, name, parent, data=None):
    """Something that moves exactly as a moving part does, in all of its clips, but hangs below another node."""
    e = S.node(name, parent, ob.location, data)
    e.rotation_mode, e.rotation_quaternion, e.scale = "QUATERNION", ob.rotation_quaternion, ob.scale
    if ob.animation_data:
        ad = e.animation_data_create()
        for t in ob.animation_data.nla_tracks:
            new = ad.nla_tracks.new()
            new.name = t.name
            for q in t.strips:
                k = new.strips.new(q.name, int(q.frame_start), q.action)
                k.action_slot = q.action_slot
    return e


def main():
    S.LOOSE = 8                                                                # round parts 8 mm off the circle: from where one sees a ship break, nobody can tell
    out, _ = S.start()
    insides()
    wound(random.Random(17))
    mats = S.materials(out)
    ALL[:] = mats
    mass = weigh()
    root = S.node("CommonResolveSections", None)
    heads = {}
    for s in S.SECTIONS:
        heads[s] = S.node(ID[s], root, mass[s][1])
    home = lambda sec: (heads[sec], mass[sec][1])                               # noqa: E731
    petals = {f"Petal_{i + 1:02d}": "Petal_" + n for i, n in enumerate(S.PETAL_NAMES)}
    plates = {n: S.GEO.pop((s, n)) for n, s in petals.items()}                  # Petal_nn itself stays as the bare node that markers and collision move with
    fine = {n: S.GEO.pop((s, "Near_" + n), None) for n, s in petals.items()}
    made = S.moving(mats, home, home)
    S.clips(made)
    for n, s in petals.items():
        S.GEO[(s, n)] = plates[n]
    rnd, where = random.Random(3), hits()
    for s in S.SECTIONS:
        pre, o = ID[s][:10], mass[s][1]
        g, inside = S.GEO[(s, "")], S.GEO.get((s, "Inside"))
        seen = [S.GEO[k] for k in S.GEO if k[0] == s and k[1].startswith(("View_", "AirlockInnerDoor"))]                          # in the Hurt state the painted rooms are part of it, dark
        put = lambda name, up, q, at=o: S.node(name, up, data=S.mesh_of(name, [q], mats, at) if q else None)                 # noqa: B023,E731
        a, b = S.split(g)
        spared, torn = part(inside, where[s])
        hull, lights, deep = put(pre + "_Hull", heads[s], a), put(pre + "_Lights", heads[s], b), put(pre + "_Inside", heads[s], spared)
        if torn:
            put(pre + "_Inside_Intact", hull, torn)
        small, lost = part(S.GEO.get((s, "Near_")), where[s])
        fit = S.near(pre, heads[s], small, mats, o) if small else heads[s]
        if lost:
            S.near(pre + "_Intact", hull, lost, mats, o)
        dull = pick(g, lambda p, m: s == CORE or m not in S.GLOWS or not shines(p, where[s]))                # the rest still shines, and glow() makes it
        if s.startswith("Homes"):                                               # where the real decks show, no painted floor lies on them
            floor = lambda q: dull[2][q] in (CABIN, UNLIT) and any(all(abs(dull[0][i][2] - f - .01) < .02 for i in dull[1][q]) for f in S.DECKS)          # noqa: B023,E731
            k = [q for q in range(len(dull[1])) if not floor(q)]
            dull = (dull[0], *([x[q] for q in k] for x in dull[1:4]), dull[4])
        me, ember = hurt([joined([dull] + seen), torn, S.GEO.get((s, "Wound"))], where[s], pre + "_Hurt", mats, o, rnd, CENTER(s), s == CORE)
        bad = S.node(pre + "_Hurt", heads[s], data=me)
        glow(pre + "_Hurt_Lights", bad, b, ember, where[s], mats, o, rnd, s == CORE)
        for n, q in S.NODES.items():                                            # what shines in place of a surface goes dark with the lights
            if q["sec"] == s and not q["parent"]:
                if n.startswith(S.WHOLE) and not n.startswith("Airlock_") or "_Light_" in n:
                    made[n].parent = lights
                for c in [c for c in made[n].children if c.name == n + "_Lights"]:
                    me, name = c.data, c.name
                    bpy.data.objects.remove(c)
                    follow(made[n], name, lights, me)
        for n in [n for n in petals if petals[n] == s]:
            piv = S.NODES[n]["pivot"]
            a, b = S.split(S.GEO[(s, n)])
            spared, torn = part(S.GEO[(s, n + "_Inside")], where[n])
            over = follow(made[n], n + "_Hull", hull, S.mesh_of(n + "_Hull", [a], mats, piv))
            if b:
                follow(made[n], n + "_Lights", lights, S.mesh_of(n + "_Lights", [b], mats, piv))
            if spared:
                follow(made[n], n + "_Inside", deep, S.mesh_of(n + "_Inside", [spared], mats, piv))
            if torn:
                put(n + "_Inside_Intact", over, torn, piv)
            small, lost = part(fine[n], where[n])
            if small:
                follow(made[n], "Near_" + n, fit, S.mesh_of("Near_" + n, [small], mats, piv, 55))["visible_within_m"] = S.NEAR_M
            if lost:
                S.near(n + "_Intact", over, lost, mats, piv)
            me, ember = hurt([S.GEO[(s, n)], torn], where[n], n + "_Hurt", mats, piv, rnd, CENTER(s), False)
            glow(n + "_Hurt_Lights", follow(made[n], n + "_Hurt", bad, me), None, ember, where[n], mats, piv, rnd, False)
        print("SECTION", ID[s], f"{mass[s][0]:.0f} m3", flush=True)
    S.hang({s: bpy.data.objects.get("Near_" + ID[s][:10]) for s in S.SECTIONS})
    S.export(f"{out}/damage/common_resolve_sections.glb", root)
    write(f"{out}/damage/common_resolve_sections.json", mass)


def CENTER(s):
    """What a shot that hits this section flies toward."""
    k = s.split("_")[0]
    return Vector((0, 50, 0)) if k in ("Works", "Hangar") else Vector((0, 80, 0)) if k in ("Engine", "Coil") else Vector((0, -11, 0)) if k == "Tank" else C


def glow(name, parent, lit, ember, holes, mats, o, rnd, dead):
    """What still shines: a third of the lights that no hit came near, and metal that hasn't cooled."""
    parts = []
    if lit and not dead:
        parts += [q for q in [pick(lit, lambda p, m: shines(p, holes))] if q]
    if ember:
        V = [p for e in ember for p in e]
        parts.append((V, [[3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(ember))], [EMBER] * len(ember), [None] * len(ember), [1.0] * len(V)))
    if parts:
        me = S.mesh_of(name, parts, mats, o)
        S.node(name, parent, data=me).hide_render = True


def counts_as(s):
    """The part of the ship's strength, values.hull.sections in the catalog, that a section counts toward."""
    k = s.split("_")[0]
    if s == CORE:
        return "core"
    if k in ("Engine", "Coil"):
        return "stern"
    if s.endswith(("Petal_Top", "Petal_Bottom")) or k == "Homes" and s.endswith("Fore"):
        return "bow"
    return "starboard" if "Starboard" in s else "port"


def write(path, mass):
    g = lambda v: [round(v[0], 3), round(v[2], 3), round(-v[1], 3)]             # noqa: E731
    gq = lambda q: [round(c, 5) for c in (q.x, q.z, -q.y, q.w)]                 # noqa: E731
    clips = defaultdict(list)
    for k in range(6):
        clips["Petal_" + S.PETAL_NAMES[k]].extend(f"Petal_{k + 1:02d}_{w}" for w in ("Close", "Spread"))
    clips[CORE] = ["BayDoor_01_Open", "Port_01_Extend", "Port_02_Extend"] + [f"Airlock_{n:02d}_{w}" for n in range(1, 5) for w in ("Open", "Inner_Open")]
    clips["Hangar_Starboard"] = ["BayDoor_02_Open"]
    rooms = defaultdict(list)
    for r in S.PLAN["rooms"] + S.PLAN["connectors"]:
        rooms["Hangar_Starboard" if r["id"] == "Room_Cargo_02" else CORE].append(r["id"])
    st = {}
    for name, v in states(mass).items():
        st[name] = dict(hurt=[ID[s] for s in v["hurt"]], gone=[ID[s] for s in v["gone"]], loose=[dict(section=ID[s], position=g(p), turn=gq(q)) for s, p, q in v["loose"]])
    sec = {}
    for s in S.SECTIONS:
        k = s.split("_")[0]
        stops = sorted({m[0] for m in S.MARKS if m[3] == s and not m[0].startswith("Grab")} | {n for n, o in S.NODES.items() if o["sec"] == s}) + clips[s]
        sec[ID[s]] = dict(mass_kg=round(mass[s][0] * SOLID[k] * 1000, -3), strength=STRONG[k], core=s == CORE, hull=counts_as(s), rooms=rooms[s], stops=stops)
    J = [dict(between=[ID[a], ID[b]], at=g(p), direction=g(d), area_m2=q) for a, b, p, d, q in joins()]
    json.dump(dict(version=1, joins=J, sections=sec, states=st), open(path, "w", encoding="utf8"), indent=1)
    print("WROTE", os.path.basename(path), len(sec), "sections", len(J), "joins", f"{sum(v['mass_kg'] for v in sec.values()) / 1e6:.0f} thousand tonnes", flush=True)


if __name__ == "__main__":
    main()
