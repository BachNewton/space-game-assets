"""Builds the Common Resolve: a sphere of homes behind six armor petals, with the fuel and the drive far behind it.

    python tools/run_blender.py common-resolve/build_ship_heart.py <root folder> [whole] [shield] [check]

Writes into <root folder>/common-resolve, which is laid out like this repo:
    whole      common_resolve.glb
    shield     effects/shield.glb
    check      measures views, paths, fields of fire and sizes
build_ship_sections.py takes the same geometry and cuts it where it was built, with insides and hurt states: damage/common_resolve_sections.glb and .json.
Run hull_pictures.py first: it makes the pictures that this script uses, and they belong beside it.

Meters, bow -Y, port +X, up +Z. Parts are built with the petals closed; in the files the petals rest open, because that is how the ship lives.

One line carries the load through the whole ship: petal, rib, spine rail, corner of the engineering block, drive rail, six times at
30, 90, 150 ... degrees round the axis. Everything that needs open sky sits between those lines, at 0, 60, 120 ...
Rooms come from floor-plans/common-resolve.json; cabins are laid out deck by deck in cabins(), and only they make windows.
"""
import json
import math
import os
import random
import struct
import sys
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
PLAN = json.load(open(f"{ROOT}/floor-plans/common-resolve.json", encoding="utf8"))
T, rad, cos, sin = math.tau, math.radians, math.cos, math.sin
rnd = random.Random(11)

# ---------------------------------------------------------------- the ship in numbers
CY = -73.8                                       # middle of the sphere, on the axis
C = Vector((0, CY, 0))
R = 33.0                                         # the sphere's skin
DECKS = [-29.8, -26.6, -23.4, -20.2, -17.0, -13.8, -10.6, -7.4, -4.2, -1.0, 2.6, 5.8, 9.0, 12.2, 15.4, 18.6, 21.8, 25.0, 28.2]
CORE_LOW, CORE_HIGH = -13.8, 12.2                # the bulkhead decks: everything between them never breaks away
CROWN_R, CROWN_Y = 14.0, -112.3                  # the round bow that the petals close against
NOSE = -120.2                                    # the front of its dome
PET_OUT, PET_IN = 39.7, 37.3                     # petal armor, outside and inside, measured from C
TH0, TH1 = 22.9, 114.0                           # petal from tip to base, degrees from the bow
HINGE = (18.0, 38.5)                             # aft of C, and out from the axis
HEEL = (3.1, 3.0)                                # the lever behind the hinge that the ram pulls
RAM = (33.6, 19.8)                               # where the ram stands on the rib
OPEN, SPREAD = 20.0, 52.0                       # degrees: how the petals rest, a guard round the homes, and how wide they can open
RIBS = [30 + 60 * k for k in range(6)]
BAYS = [60 * k for k in range(6)]
RAIL = 8.2                                       # spine rails, out from the axis
WALK_R = 3.05                                    # the tube round the long walk
LOOKOUTS = [(-34.9, -30.5), (7.9, 12.3)]         # where the long walk widens to windows on both sides, as in build_hallways.py
LOOK_X, PANE = 4.82, 1.42                        # the skin in front of them, and from one pane to the next
TANK_Y, TANK_R, TANK_AT, TANK_L = -11.0, 9.0, 19.6, 34.0
APO = 22.0                                       # engineering block, from the axis to a flat side
COIL0, COIL1 = 77.6, 116.6
PORT_Z, PORT_FACE, REACH = 9.4, -117.4, 7.0

# ---------------------------------------------------------------- materials
# picture set, color, metal, roughness, glow, alpha. "hull" is the plate tile; its cells are fitted to each plate
MATS = {
    "Armor pearl": ("hull", (.56, .58, .60), 0, .44), "Armor pale": ("hull", (.68, .69, .69), 0, .48), "Armor shade": ("hull", (.34, .37, .41), 0, .46),
    "Deep blue": ("hull", (.016, .045, .115), 0, .38), "Dark machinery": ("cast", (.030, .034, .042), 0, .5), "Bronze fittings": ("cast", (.30, .185, .095), .95, .36),
    "Window glass": (None, (.015, .03, .05), 0, .06), "Room light": (None, (1, .89, .74), 0, .5, 1.7), "Field light": (None, (.015, .085, 1), 0, .5, 3.0),
    "Engine light": (None, (.10, .30, 1), 0, .5, 3.2), "Heat panels": ("cast", (.20, .020, .008), 0, .6, .45), "Warm composite": ("composite", (.42, .29, .19), 0, .6),
    "Port light": (None, (1, .02, .01), 0, .5, 6), "Starboard light": (None, (.01, 1, .12), 0, .5, 6), "Stern light": (None, (1, 1, 1), 0, .5, 6),
    "Force field": ("force_field", (1, 1, 1), 0, .5, 1.6, 1), "Painted rooms": ("cabins", (1, 1, 1), 0, .7, 1.0), "Clear glass": (None, (.03, .05, .07), 0, .04, 0, .16),
    "Painted rooms dark": ("cabins", (.10, .10, .12), 0, .7), "Pearl parts": ("coat", (.56, .58, .60), 0, .44), "Pale parts": ("coat", (.68, .69, .69), 0, .48),
    "Shade parts": ("coat", (.34, .37, .41), 0, .46), "Blue parts": ("coat", (.016, .045, .115), 0, .38), "Wall panels": ("wall_panel", (.62, .63, .62), 0, .5),
    "Status air": (None, (.05, 1, .25), 0, .5, 3), "Status vacuum": (None, (1, .05, .03), 0, .5, 3), "Torn metal": ("brushed", (.40, .40, .41), 1, .42),
    "Ember": (None, (1, .16, .02), 0, .6, 1.6), "Gunmetal": ("brushed", (.155, .165, .18), .9, .40), "Stencil white": (None, (.62, .63, .63), 0, .6), "Stencil dark": (None, (.018, .03, .055), 0, .6), "Stencil amber": (None, (.52, .27, .035), 0, .6),
    "Engine core": (None, (.42, .62, 1), 0, .5, 3.6), "Engine rim": (None, (.02, .09, .55), 0, .5, 1.6)}
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, FIELD, ENGINE, HEAT, WARM, RED, GREEN, WHITE, FORCE, CABIN, CLEAR, \
    UNLIT, PEARL_P, PALE_P, SHADE_P, BLUE_P, PANEL, AIR, VACUUM, TORN, EMBER, GUN, WHITE_INK, INK, HAZARD, CORE_LIGHT, RIM_LIGHT = range(34)
MATNAMES = list(MATS)
PART = {PEARL: PEARL_P, PALE: PALE_P, SHADE: SHADE_P, BLUE: BLUE_P}             # plates have fitted joints, everything else has plain paint
GLOWS = {LIT, FIELD, ENGINE, RED, GREEN, WHITE, CABIN, AIR, VACUUM, EMBER, CORE_LIGHT, RIM_LIGHT}      # these go into parts of their own, so that they can go dark
CELL = 1.2

# ---------------------------------------------------------------- sections
QUAD = ("TopPort", "TopStarboard", "BottomStarboard", "BottomPort")
PETAL_NAMES = ("UpperPort", "Top", "UpperStarboard", "LowerStarboard", "Bottom", "LowerPort")
TANK_NAMES = ("Port", "TopPort", "TopStarboard", "Starboard", "BottomStarboard", "BottomPort")
SECTIONS = ["Heart"] + ["Petal_" + n for n in PETAL_NAMES] + [f"Homes_{q}{e}" for q in QUAD for e in ("Fore", "Aft")] + ["Tank_" + n for n in TANK_NAMES] \
    + ["Works_" + q for q in QUAD] + ["Engine_" + q for q in QUAD] + ["Hangar_Starboard"] + [f"Coil_{k}" for k in (1, 2, 3, 4)]
ID = {s: f"Section_{i + 1:02d}_{s}" for i, s in enumerate(SECTIONS)}
JOIN = {}                                        # after a speed test: {"Coil_2": "Coil_1"} builds the two as one section
CORE = "Heart"

GEO = defaultdict(lambda: ([], [], [], [], []))  # (section, node) -> points, faces, materials, picture places of each face, tone of each point
NODES = {}                                       # movable node -> section, pivot, parent, and how it rests
MARKS = []                                       # name, place, direction, section, parent node
TELLS = {}                                       # what a marker or part tells a game besides its place
LAMPS = []                                       # name, place, section, watts, width, length, and what carries it: the lamps of the rooms that are part of the ship


def add(key, V, F, M, UV=None, tone=1.0):
    key = (key, "") if isinstance(key, str) else key
    v, f, m, uv, t = GEO[(JOIN.get(key[0], key[0]), key[1])]
    n = len(v)
    v += [tuple(p) for p in V]
    f += [[i + n for i in q] for q in F]
    M = M if isinstance(M, list) else [M] * len(F)
    uv += UV or [None] * len(F)
    m += [a if UV and UV[i] else PART.get(a, a) for i, a in enumerate(M)]
    t += tone if isinstance(tone, list) else [tone] * len(V)


def mark(name, at, out, sec, parent=None):
    MARKS.append((name, Vector(at), Vector(out).normalized(), sec, parent))


def mover(name, sec, pivot, parent=None, rest=None):
    """A part that clips move. rest: (place, turn) when it doesn't rest as it was built."""
    NODES[name] = dict(sec=sec, pivot=Vector(pivot), parent=parent, rest=rest or (Vector(pivot), Quaternion()))
    return sec, name


def solid(key, loops, mats, cap=True):
    """A closed body through loops of equal length. mats: one, or one for each band. cap="top": without its first end, which is sunk in something."""
    n, V, F, M = len(loops[0]), [p for l in loops for p in l], [], []
    for k in range(len(loops) - 1):
        for i in range(n):
            j = (i + 1) % n
            F.append([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i])
            M.append(mats[k] if isinstance(mats, (list, tuple)) else mats)
    if cap:
        F += [list(range(n))[::-1], [len(V) - n + i for i in range(n)]]
        M += [mats[0], mats[-1]] if isinstance(mats, (list, tuple)) else [mats] * 2
    o = Vector(V[0])
    vol = sum((Vector(V[q[0]]) - o).dot((Vector(V[q[i]]) - o).cross(Vector(V[q[i + 1]]) - o)) for q in F for i in range(1, len(q) - 1))
    if cap == "top":
        F.pop(-2), M.pop(-2)
    add(key, V, F if vol > 0 else [q[::-1] for q in F], M)


def frame(at, z, x=(0, -1, 0)):
    """Axes at a point: Z along z, X as near to x as it can be."""
    z = Vector(z).normalized()
    x = Vector(x) - z * z.dot(Vector(x))
    if x.length < 1e-3:
        x = z.orthogonal()
    x.normalize()
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    m.translation = Vector(at)
    return m


LOOSE = 1                                        # how many times coarser round parts may be: more than 1 for a ship that breaks up
coarse = lambda key: LOOSE > 1 and not isinstance(key, str) and key[1].startswith("Near_")     # noqa: E731   and handrails and the like get no bevels


def rev(key, prof, M, mats, seg=32, part=(0, 1)):
    """Turns (radius, height) round the Z axis of M. The profile runs up the outside and in over the top."""
    full = part == (0, 1)
    wide = max(r for r, _ in prof) * M.to_scale().x
    if coarse(key) and wide < 1:
        seg = 6
    elif seg < 0:                                # exactly so many corners
        seg = -seg
    elif wide < 4 and full:                      # round enough that nobody sees a corner from half a meter: never more than 1 mm off the circle
        seg = min(112, max(seg if LOOSE == 1 else 6, math.ceil(math.pi / math.acos(1 - min((.001 if wide < .5 else .0015) * LOOSE / max(wide, .002), .9)))))
    n = seg if full else seg + 1
    V = [M @ Vector((r * cos(a), r * sin(a), h)) for a in (T * (part[0] + (part[1] - part[0]) * s / seg) for s in range(n)) for r, h in prof]
    k, F, Q = len(prof), [], []
    for s in range(seg):
        for i in range(k - 1):
            a, b = s * k, (s + 1) % n * k
            q = [a + i, b + i, b + i + 1, a + i + 1]
            if prof[i][0] < 1e-6:
                q.remove(b + i)
            elif prof[i + 1][0] < 1e-6:
                q.remove(b + i + 1)
            F.append(q)
            Q.append(mats[i] if isinstance(mats, (list, tuple)) else mats)
    add(key, V, F, Q)


def rod(key, a, b, r, mat, seg=16, end=None):
    a, b = Vector(a), Vector(b)
    L, r1, c = (b - a).length, r if end is None else end, min(r * .18, .12)
    if coarse(key):
        return rev(key, [(r, 0), (r1, L), (0, L)], frame(a, b - a), mat, -6)
    rev(key, [(0, 0), (r - c, 0), (r, c), (r1, L - c), (r1 - c, L), (0, L)], frame(a, b - a), mat, seg)


def block(key, M, w, d, h, mat, c=.08, r=.3):
    """A rounded box standing on the XY plane of M, w by d, h tall, with bevels c and corners r."""
    k = min(10, max(2, math.ceil(math.pi / 4 / math.acos(1 - min(.9, .001 * LOOSE / max(r, .01))))))

    def loop(i, z):
        W, D, q = w / 2 - i, d / 2 - i, max(r - i, min(.02, r))
        return [M @ Vector((sx * (W - q) + q * cos(a), sy * (D - q) + q * sin(a), z))
                for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in (T / 4 * (a0 + t / k) for t in range(k + 1))]
    if coarse(key):
        return solid(key, [[M @ Vector((x * w / 2, y * d / 2, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (0, h)], mat, "top")
    if h < .05 and not isinstance(key, str) and key[1].startswith("Near_"):      # a plate on the hull: nobody sees its underside
        return solid(key, [loop(0, 0), loop(0, h - c), loop(c, h)], mat, "top")
    solid(key, [loop(c, 0), loop(0, c), loop(0, h - c), loop(c, h)], mat)


def tri(ang, a, r, t=0.0):
    """A point at ang degrees round the axis: a aft of C, r out from the axis, t sideways."""
    c, s = cos(rad(ang)), sin(rad(ang))
    return Vector((r * c - t * s, CY + a, r * s + t * c))


def cut(key, ang, pts, t0, t1, mat, c=.12):
    """A flat part cut from a drawing in the plane through the axis: (aft, out) points, t0 to t1 sideways, edges beveled."""
    mid = sum((Vector(p) for p in pts), Vector((0, 0))) / len(pts)
    small = [Vector(p) + (mid - Vector(p)).normalized() * c for p in pts]
    solid(key, [[tri(ang, *p, t) for p in q] for q, t in ((small, t0), (pts, t0 + c), (pts, t1 - c), (small, t1))], mat)


def disc2(a, r, q, n=20, t0=0.0, t1=T):
    return [(a + q * cos(t0 + (t1 - t0) * i / (n - 1)), r + q * sin(t0 + (t1 - t0) * i / (n - 1))) for i in range(n)]


ARMOR = defaultdict(int)                         # plates counted on each petal


def plate(key, P, us, vs, mat, ref, holes=(), gap=.05, deep=.30, step=1.5, flange=True, trim=None, edge=.07, lay=0.0, skip=None, tone=None):
    """One hull plate on the surface P(u, v), with a beveled edge, its own sides and a dark strip under the joint to the next one.

    holes: (u0, u1, v0, v1, kind): a window ("open" with clear glass, "dark") or "bare". The plate has a real opening there.
    """
    um, vm, e = (us[0] + us[1]) / 2, (vs[0] + vs[1]) / 2, 1e-4
    eu, ev = (us[1] - us[0]) * e, (vs[1] - vs[0]) * e
    lu, lv = (P(um + eu, vm) - P(um - eu, vm)).length / (2 * eu), (P(um, vm + ev) - P(um, vm - ev)).length / (2 * ev)
    side_ = [1]
    step = step if isinstance(step, tuple) else (step, step)
    pick = random.Random(f"{us[0]:.2f} {vs[0]:.2f} {vm:.1f}")
    tone = (.90 + .10 * pick.random() ** .6) if tone is None else tone
    cu, cv = max(1, round((us[1] - us[0]) * lu / CELL)), max(1, round((vs[1] - vs[0]) * lv / CELL))
    ou, ov = pick.randrange(4), pick.randrange(4)
    place = lambda u, v: ((ou + cu * (u - us[0]) / (us[1] - us[0])) / 4, (ov + cv * (v - vs[0]) / (vs[1] - vs[0])) / 4)     # noqa: E731

    def N(u, v):
        n = (P(u + eu, v) - P(u - eu, v)).cross(P(u, v + ev) - P(u, v - ev))
        return n.normalized() * side_[0]
    if N(um, vm).dot(P(um, vm) - Vector(ref)) < 0:
        side_[0] = -1

    def lines(a, b, l, marks, st):
        g, c = gap / l, edge / l
        n = max(1, math.ceil((b - a) * l / st))
        inner = [a + g + c + (b - a - 2 * g - 2 * c) * i / n for i in range(n + 1)]
        keep = [x for x in inner[1:-1] if all(abs(x - m) * l > .12 for m in marks)]
        return [a + g] + sorted([inner[0], inner[-1], *keep, *marks]) + [b - g]
    U = lines(*us, lu, sorted({x for h in holes for x in h[:2]}), step[0])
    W = lines(*vs, lv, sorted({x for h in holes for x in h[2:4]}), step[1])
    nu, nv = len(U), len(W)
    V = [P(u, v) + N(u, v) * (lay - (edge * .7 if i in (0, nu - 1) or j in (0, nv - 1) else 0)) for i, u in enumerate(U) for j, v in enumerate(W)]
    at = [place(u, v) for u in U for v in W]
    tones = [tone * (.80 if i in (0, nu - 1) or j in (0, nv - 1) else 1) for i in range(nu) for j in range(nv)]
    F, M, Q = [], [], []

    def quad(a, b, c, d, m, uv=None):
        F.append([a, b, c, d] if side_[0] > 0 else [d, c, b, a])
        M.append(m)
        Q.append(uv and (uv if side_[0] > 0 else uv[::-1]))
    for i in range(nu - 1):
        for j in range(nv - 1):
            u, v = (U[i] + U[i + 1]) / 2, (W[j] + W[j + 1]) / 2
            if not any(h[0] < u < h[1] and h[2] < v < h[3] for h in holes) and not (skip and skip(P(u, v))):
                k = (i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1)
                quad(*k, mat, [at[x] for x in k])
    rim = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
    b0 = len(V)
    for i, j in rim:
        V.append(P(U[i], W[j]) + N(U[i], W[j]) * (lay - deep))
    b1 = len(V)
    if flange:                                   # each strip stops halfway, where the next plate's strip begins
        for i, j in rim:
            u = U[i] + (-gap * .96 / lu if i == 0 else gap * .96 / lu if i == nu - 1 else 0)
            v = W[j] + (-gap * .96 / lv if j == 0 else gap * .96 / lv if j == nv - 1 else 0)
            V.append(P(u, v) + N(U[i], W[j]) * (lay - deep))
    for k, (i, j) in enumerate(rim):
        q = (k + 1) % len(rim)
        if skip and skip(P(U[i], W[j])):
            continue
        quad(b0 + k, b0 + q, rim[q][0] * nv + rim[q][1], i * nv + j, DARK)
        if flange:
            quad(b1 + k, b1 + q, b0 + q, b0 + k, DARK)
    for u0, u1, v0, v1, kind in holes:
        frame_mat, w, proud = trim or (SHADE, .07, .035)
        edge_at = lambda o, h: [P(u, v) + N(u, v) * (lay + h) for u, v in ((u0 - o / lu, v0 - o / lv), (u1 + o / lu, v0 - o / lv), (u1 + o / lu, v1 + o / lv), (u0 - o / lu, v1 + o / lv))]   # noqa: E731,B023
        levels = [(w, -.03), (w, proud), (0, proud), (0, -.34)]
        for (o0, h0), (o1, h1) in zip(levels, levels[1:]):
            n = len(V)
            V += edge_at(o0, h0) + edge_at(o1, h1)
            for k in range(4):
                quad(n + k, n + (k + 1) % 4, n + 4 + (k + 1) % 4, n + 4 + k, frame_mat)
        if kind != "bare":
            q = .07                              # rounded corners: a piece in each, from the frame down to the glass
            p3 = lambda a, b, h: P(a, b) + N(a, b) * (lay + h)                  # noqa: E731
            for cu_, cv_, su, sv in ((u0, v0, 1, 1), (u1, v0, -1, 1), (u1, v1, -1, -1), (u0, v1, 1, -1)):
                arc = [(cu_ + su * q * (1 - cos(t)) / lu, cv_ + sv * q * (1 - sin(t)) / lv) for t in (T / 4 * i / 5 for i in range(6))]
                n = len(V)
                V += [p3(cu_, cv_, proud)] + [p3(a, b, proud) for a, b in arc] + [p3(a, b, -.17) for a, b in arc]
                for i in range(5):
                    for face in ([n, n + 2 + i, n + 1 + i], [n + 1 + i, n + 2 + i, n + 8 + i, n + 7 + i]):
                        F.append(face if su * sv * side_[0] > 0 else face[::-1])
                        M.append(frame_mat)
                        Q.append(None)
            out = N((u0 + u1) / 2, (v0 + v1) / 2)
            for a, b in ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5)):
                a_, b_ = u0 - w / 2 / lu + a * (u1 - u0 + w / lu), v0 - w / 2 / lv + b * (v1 - v0 + w / lv)
                screw(small(key), frame(p3(a_, b_, proud), out), .011)
            n = len(V)
            V += edge_at(0, -.16)
            quad(n, n + 1, n + 2, n + 3, {"dark": GLASS, "open": CLEAR}[kind])
    def spot(a, b):
        """Where something flat stands on this plate: in the middle of one of its flat faces. On a seam between two it would sink in."""
        i, j = max((i for i in range(nu - 1) if U[i] <= a), default=0), max((j for j in range(nv - 1) if W[j] <= b), default=0)
        i, j = min(max(i, 1), nu - 3), min(max(j, 1), nv - 3)
        p, q, r, s_ = (V[x] for x in (i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1))
        flat_, mid_ = (r - p).cross(s_ - q).normalized(), (p + q + r + s_) / 4
        flat_ = flat_ if flat_.dot(N(a, b)) > 0 else -flat_
        return frame(mid_ + flat_ * max(abs((x - mid_).dot(flat_)) for x in (p, q, r, s_)) * .5, flat_, q - p)
    on_petal = not isinstance(key, str) and key[1].startswith("Petal_")
    g = small(key)
    armor = on_petal and lay >= 0 and N(um, vm).dot(P(um, vm) - C) > 0
    busy = armor and (ARMOR[key] + 1) % 6 in (0, 2, 3, 4)                       # a number or a hook stands there
    if not busy and mat in (PEARL, PALE) and not holes and not skip and (flange or on_petal) and lu * (us[1] - us[0]) > 3 and lv * (vs[1] - vs[0]) > 2.2 and pick.random() < .6:
        box = spot(us[0] + (us[1] - us[0]) * pick.uniform(.25, .75), vs[0] + (vs[1] - vs[0]) * pick.uniform(.3, .7))                               # a cover over a valve or a test point
        wide, long_ = pick.uniform(.26, .44), pick.uniform(.20, .30)
        block(g, box @ Matrix.Translation((0, 0, -.03)), wide, long_, .042, mat, .005, .03)
        block(g, box @ Matrix.Translation((0, 0, .004)), .09, .035, .017, GUN, .002, .01)
        for x in (-1, 1):
            for y in (-1, 1):
                screw(g, box @ Matrix.Translation((x * (wide / 2 - .03), y * (long_ / 2 - .03), .012)), .009)
    if armor:              # out on the armor there is no rail: every sixth plate has a point to hook on to, and every second says which it is
        ARMOR[key] += 1
        M_ = spot(us[0] + (us[1] - us[0]) * .3, vs[0] + (vs[1] - vs[0]) * .3)
        if ARMOR[key] % 6 == 3:
            at, out_, along = M_.translation, M_.to_3x3() @ Vector((0, 0, 1)), M_.to_3x3() @ Vector((1, 0, 0))
            block(g, M_ @ Matrix.Translation((0, 0, -.03)), .17, .17, .042, GUN, .005, .02)
            ring(g, at + out_ * .012, out_, along)
        elif ARMOR[key] % 2 == 0:
            sign(g, M_ @ Matrix.Translation((0, 0, .010)), f"{key[1][-1]}-{ARMOR[key]:02d}", .07, screws=False)
    add(key, V, F, M, Q, tones + [1.0] * (len(V) - len(tones)))


# ---------------------------------------------------------------- what a gloved hand finds: bolts, grips, signs, rails
NEAR_M = 100                                     # meters. From farther away these things are thinner than a pixel, and a game leaves them out


def small(key):
    """Where small things go: a part of their own, Near_<section or moving part>, that a game shows only to whoever is near."""
    sec, name = (key, "") if isinstance(key, str) else key
    return sec, "Near_" + name


def tube(key, a, b, r, mat, seg=12):
    """A bar whose ends are inside something else, so it needs none."""
    a, b = Vector(a), Vector(b)
    rev(key, [(r, 0), (r, (b - a).length)], frame(a, b - a), mat, -seg)


def head(key, M, r, h, mat, low=-.004):
    """A six-sided head without what nobody sees: its underside."""
    if coarse(key):
        return
    V = [M @ Vector((r * cos(T / 6 * i), r * sin(T / 6 * i), z)) for z in (low, h) for i in range(6)]
    add(key, V, [[i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)] + [list(range(6, 12))], mat)


def bolt(key, M, r=.02, mat=GUN):
    """A hexagon bolt. r: half as wide as its head. From 2 cm up on a washer and with a recess for the driver."""
    if coarse(key):
        return rev(key, [(r, 0), (r, r), (0, r)], M, mat)
    if r < .02:
        return head(key, M, r, max(.7 * r, .0076), mat)
    rev(key, [(1.6 * r, -.004), (1.6 * r, .0076), (.85 * r, .0076)], M, mat, -16)
    rev(key, [(r, .004), (r, .9 * r), (.9 * r, r), (.5 * r, r), (.44 * r, .6 * r), (0, .6 * r)], M, mat, -6)


def screw(key, M, r=.011, mat=GUN):
    head(key, M, r, .0076, mat)


def grip(key, p, q, out, h=.10, r=.019, mat=HAZARD):
    """A bar to hold on to, on two posts with bolted feet. p, q: its ends on the surface, h clear of it: room for a glove."""
    p, q, out = Vector(p), Vector(q), Vector(out).normalized()
    along = (q - p).normalized()
    up = out * h
    rod(key, p + up - along * .035, q + up + along * .035, r, mat, 16)
    for e in (p, q):
        tube(key, e, e + up, r * .8, GUN)
        rev(key, [(.045, -.004), (.045, .009), (.040, .014), (r * .7, .014)], frame(e, out, along), GUN, -20)
        for s in (-1, 1):
            screw(key, frame(e + out * .014 + along.cross(out) * s * .032, out, along), .008)


def ring(key, at, out, along, mat=BRONZE):
    """A tether point: a steel ring that stands in a foot, wide enough for a suit's hook."""
    at, out, along = Vector(at), Vector(out).normalized(), Vector(along).normalized()
    M, n, k, R_, r = frame(at + out * .062, along.cross(out), out), 10, 5, .040, .0075
    if coarse(key):
        n, k = 5, 3
    else:
        rev(key, [(.034, -.004), (.018, .034), (0, .034)], frame(at, out, along), GUN, -8)
    V = [M @ Vector(((R_ + r * cos(T * i / k)) * cos(a), (R_ + r * cos(T * i / k)) * sin(a), r * sin(T * i / k))) for a in (rad(215 * (2 * q / n - 1) * .72) for q in range(n + 1)) for i in range(k)]
    add(key, V, [[q * k + i, (q + 1) * k + i, (q + 1) * k + (i + 1) % k, q * k + (i + 1) % k] for q in range(n) for i in range(k)], mat)         # open where the foot hides it


def torus(key, M, R_, r, mat, seg=32, n=10):
    n = 4 if coarse(key) else n
    rev(key, [(R_ + r * cos(T * i / n), r * sin(T * i / n)) for i in range(n + 1)], M, mat, seg)


def sign(key, M, text, size=.05, mat=BLUE, ink=WHITE_INK, w=None, screws=True):
    """A small plate with raised rim and four screws. M: Z out of the surface, X the way one reads. text may have several lines."""
    lines = text.split("|")
    w = w or .62 * size * max(len(t) for t in lines) + size * 1.4
    h = size * (1.45 * len(lines) + .75)
    block(key, M @ Matrix.Translation((0, 0, -.012)), w, h, .020, mat, .003, .02)
    for i, t in enumerate(lines):
        y = ((len(lines) - 1) / 2 - i) * 1.45 * size
        letters(key, t, lambda x, z, y=y: (M @ Vector((x, z + y, .008)), M.to_3x3() @ Vector((0, 0, 1))), size, ink, .0076)
    for x in (-1, 1):
        for y in (-1, 1):
            if screws:
                screw(key, M @ Matrix.Translation((x * (w / 2 - .016), y * (h / 2 - .016), .008)), .006, BRONZE)


def upright(p, out):
    """Axes on a surface for something to read: X to the right, Y up, as somebody sees it who stands in front."""
    out = Vector(out).normalized()
    right = Vector((0, 0, 1)).cross(out)
    return frame(p, out, right if right.length > .1 else Vector((1, 0, 0)))


RAILS, GRABS, POSTS, BARS = [], [], [], []        # POSTS: where a bar is held, and its section. BARS: from post to post


def rail(sec, pts, home=None):
    RAILS.append((sec, [(Vector(p), Vector(d).normalized()) for p, d in pts], home))


def skin():
    """All that stands still outside, to shoot rays at: the tree, and the section and material of each face."""
    V, F, W = [], [], []
    for (sec, node), (v, f, m, *_) in GEO.items():
        if node:
            continue
        n = len(V)
        V += v
        F += [[i + n for i in q] for q in f]
        W += [(sec, a) for a in m]
    return BVHTree.FromPolygons(V, F), W


def route(home, rays, spread=(0,)):
    """A handrail laid over the hull by rays. rays(shift): a list of (from, way). Of several shifts the one is taken whose posts all stand on
    plain plate, and whose bars nothing crosses. A post that finds no plate is left out."""
    RAILS.append((None, rays, home, spread))


def lay_rails():
    """Posts about 1.4 m apart, each with a tether ring: on any rail the next one is within reach before the last is let go.
    Every fifth has an amber sleeve and a plate with the way back to the airlock."""
    tree, W = skin()
    plates = {PEARL, PALE, SHADE, BLUE}

    def stand(a, d):
        p, nrm, i, _ = tree.ray_cast(a, d, 80)
        if p is None or W[i][1] not in plates or nrm.dot(-d) < .45:
            return None
        for x in (nrm.orthogonal().normalized(), nrm.cross(nrm.orthogonal()).normalized()):                     # the whole foot on one plate
            for s in (-.10, .10):
                q = tree.ray_cast(p + nrm * .3 + x * s, -nrm, .6)
                if q[0] is None or abs((q[0] - p).dot(nrm)) > .012 or W[q[2]][1] not in plates:
                    return None
        return p, nrm, W[i][0]

    def free(a, b):
        d = b - a
        return tree.ray_cast(a, d.normalized(), d.length)[0] is None and tree.ray_cast(b, -d.normalized(), d.length)[0] is None
    def post(p, d, sec, on):
        key, top, on = small(sec), p + d * .30, (on - d * on.dot(d)).normalized()
        tube(key, p, top, .019, GUN, 10)
        rev(key, [(.075, -.006), (.075, .011), (.069, .017), (.016, .017)], frame(p, d, on), GUN, -12)
        for t in range(3):
            a = T / 3 * (t + .5)
            screw(key, frame(p, d, on) @ Matrix.Translation((.054 * cos(a), .054 * sin(a), .017)), .010)
        rev(key, [(.021, 0), (.030, .003), (.030, .087), (.021, .09)], frame(top - on * .045, on), GUN, -10)
        ring(key, p + on * .17, d, on)
        POSTS.append((p, d, sec))
        return top, on

    def way(a, b):
        """The points that a bar goes through from post to post: straight, or an arch over what stands between, or past it."""
        u, v = a[0] + a[1] * .30, b[0] + b[1] * .30
        if free(u, v):
            return [u, v]
        side = (v - u).cross(a[1] + b[1]).normalized()
        for h in (.3, .6, 1.0, 1.5):
            for x, y in ((a[1], b[1]), (side, side), (-side, -side)):
                m = [u, u.lerp(v, .18) + x * h, u.lerp(v, .82) + y * h, v]
                if all(free(*q) for q in zip(m, m[1:])):
                    return m

    first = {}                                                                  # the way that the first bar leaves each post

    def bar(a, b):
        m = way(a, b)
        if m:
            for e, u, v in ((a, m[0], m[1]), (b, m[-1], m[-2])):
                first.setdefault(tuple(round(x, 3) for x in e[0]), v - u)
        for u, v in zip(m or [], (m or [])[1:]):
            (tube if len(m) == 2 else rod)(small(b[2]), u, v, .0215, BRONZE, 14)
        if m:
            BARS.append((a[0] + a[1] * .30, b[0] + b[1] * .30))
        return bool(m)
    sleeves = []
    for spec in RAILS:
        if spec[0] is None:
            best = None
            for shift in spec[3]:
                posts = [stand(a, d) for a, d in spec[1](shift)]
                good = [q for q in posts if q]
                bad = 3 * (len(posts) - len(good)) + sum(not free(a[0] + a[1] * .30, b[0] + b[1] * .30) for a, b in zip(good, good[1:]))
                if best is None or bad < best[0]:
                    best = bad, good, len(posts), shift
            posts, home = best[1], spec[2]
            print("RAIL", home, f"{len(posts)} of {best[2]} posts, shift {best[3]}", flush=True)
        else:
            posts, home = [(p, d, spec[0]) for p, d in spec[1]], spec[2]
        last = None
        for i, (p, d, sec) in enumerate(posts):
            on = posts[i + 1][0] - p if i + 1 < len(posts) else p - posts[i - 1][0]
            top, on = post(p, d, sec, on)
            key = small(sec)
            if last and (last[0] + last[1] * .30 - top).length < 5.6:
                bar(last, (p, d, sec))
            last = p, d, sec
            if i % 5 == 0:
                GRABS.append(0)
                mark(f"Grab_{len(GRABS):02d}", top, d, sec)
                sleeves.append((key, p, top))
                if home:
                    M = upright(p, d)
                    x = M.to_3x3() @ Vector((1, 0, 0))
                    flat = abs(on.dot(x)) > .6                                  # a plate reads along a level rail, and lies across an upright one
                    back = (-on).dot(x) if flat else 0
                    text = f"< AIRLOCK {home}" if flat and back < 0 else f"AIRLOCK {home} >" if flat else f"AIRLOCK {home}"
                    side = (d.cross(on) if flat else on.cross(d)).normalized()
                    if flat and side.dot(M.to_3x3() @ Vector((0, 1, 0))) > 0:
                        side = -side
                    at = p + side * (.17 if flat else .36) + on * (.34 if flat else 0)
                    q = tree.ray_cast(at + d * .25, -d, .5)
                    if q[0] is not None and W[q[2]][1] in plates and q[1].dot(d) > .97:
                        M = upright(q[0], q[1])
                        sign(key, M, text, .045)
                        if not flat:                                            # the arrow of an upright rail
                            z = 1 if (-on).z > 0 else -1
                            solid(key, [[M @ Vector((x_, .095 * z + y_ * z, h)) for x_, y_ in ((-.05, 0), (.05, 0), (0, .06))] for h in (-.01, .008)], HAZARD)
    # every rail leads to the next one: what ends near another is joined to it, over new posts where it is too far for one bar
    tops = [p + d * .30 for p, d, _ in POSTS]
    group = list(range(len(tops)))

    def root(i):
        while group[i] != i:
            i = group[i]
        return i
    at = {tuple(round(x, 3) for x in t): i for i, t in enumerate(tops)}
    for a, b in BARS:
        group[root(at[tuple(round(x, 3) for x in a)])] = root(at[tuple(round(x, 3) for x in b)])
    near = sorted((((tops[i] - tops[j]).length, i, j) for i in range(len(tops)) for j in range(i) if (tops[i] - tops[j]).length < 34))
    tried = defaultdict(int)
    for L, i, j in near:
        if L < .01:
            continue
        pair = tuple(sorted((root(i), root(j))))
        if pair[0] == pair[1] or tried[pair] > 500:
            continue
        tried[pair] += 1
        a, b = POSTS[i], POSTS[j]
        n = math.ceil(L / 1.7)
        chain = [a]
        for k in range(1, n):
            d = a[1].lerp(b[1], k / n).normalized()
            q = stand(a[0].lerp(b[0], k / n) + d * 7, -d)
            if q:
                chain.append(q)
        chain.append(b)
        good = lambda c: all((u[0] - v[0]).length < 5.6 and way(u, v) for u, v in zip(c, c[1:]))                # noqa: E731
        if not good(chain):
            chain = [a, b]
        if good(chain):
            for q in chain[1:-1]:
                post(*q, b[0] - a[0])
            for u, v in zip(chain, chain[1:]):
                bar(u, v)
            group[root(i)] = root(j)
    for key, p, top in sleeves:
        v = first.get(tuple(round(x, 3) for x in p))
        if v:
            L = min(.30, v.length - .15)
            rev(key, [(.021, 0), (.0295, .003), (.0295, L - .003), (.021, L)], frame(top + v.normalized() * .06, v), HAZARD, -16)
    parts = defaultdict(list)
    for i in range(len(tops)):
        parts[root(i)].append(i)
    print("RAILS", len(POSTS), "posts,", len(BARS), "bars, joined in", sorted(map(len, parts.values())), [[round(x) for x in tops[q[0]]] for q in parts.values()], flush=True)


def reach():
    """How far it is from the nearest handrail to what a spacewalk goes to."""
    out = {}
    for name, at, *_ in MARKS:
        if name.startswith(("Port_", "Muzzle_", "Launcher_", "Interact_Airlock", "Dock_", "Tractor_", "Main_", "RCS_")) and not name.startswith("Port_") or name in ("Port_01", "Port_02"):
            out[name] = round(min((at - a - (b - a) * max(0, min(1, (at - a).dot(b - a) / (b - a).length_squared))).length for a, b in BARS), 1)
    return out


def shade_of(*k):
    """The same plate always gets the same tone: mostly pearl, now and then one a shade off."""
    return PEARL if random.Random(str(k)).random() < .86 else PALE


# ---------------------------------------------------------------- what people need outside: hatches, valves, vents, lines, rails
def gear(sec, M, kind, length=4.0):
    """Service gear standing on a surface. M: Z out of the hull, X the way it lies."""
    def box(x, y, w, d, h, m, z=-.03, r=.06):
        block(sec, M @ Matrix.Translation((x, y, z)), w, d, h, m, .025, r)
    if kind == "hatch":                          # a way in for a suited person, 1.1 m across
        rev(sec, [(.82, -.05), (.82, .10), (.74, .16), (.62, .16), (.60, .08)], M, [BRONZE, BRONZE, BRONZE, DARK], 28)
        rev(sec, [(.59, .06), (.56, .15), (.2, .19), (0, .19)], M, PALE, 28)
        rod(sec, M @ Vector((-.3, 0, .26)), M @ Vector((.3, 0, .26)), .03, BRONZE, 8)
        for s in (-1, 1):
            rod(sec, M @ Vector((s * .27, 0, .15)), M @ Vector((s * .27, 0, .27)), .025, BRONZE, 8)
            rod(sec, M @ Vector((s * .5, -1.15, .14)), M @ Vector((s * .5, 1.15, .14)), .025, BRONZE, 6)         # a grip on each side
            for e in (-1, 1):
                rod(sec, M @ Vector((s * .5, e * 1.1, -.03)), M @ Vector((s * .5, e * 1.1, .15)), .025, BRONZE, 6)
    elif kind == "vent":                         # lets air out of the stores behind it, never toward a window
        box(0, 0, 1.7, 1.1, .34, SHADE)
        for k in range(6):
            block(sec, M @ Matrix.Translation((-.62 + .25 * k, 0, .28)) @ Matrix.Rotation(.5, 4, "Y"), .22, .92, .05, PALE, .01, .02)
    elif kind == "locker":                       # tools and spare lines for whoever works out here
        box(0, 0, 1.3, .7, .55, PALE)
        box(0, 0, 1.0, .12, .50, BLUE, .10)
    elif kind == "valves":                       # a valve block, its three handwheels and the line through it
        box(0, 0, 1.5, .7, .30, SHADE)
        for x in (-.48, 0, .48):
            rod(sec, M @ Vector((x, 0, .2)), M @ Vector((x, 0, .48)), .045, DARK, 12)
            torus(small(sec), M @ Matrix.Translation((x, 0, .49)), .16, .019, BRONZE, -40, 8)
            rev(small(sec), [(.055, .44), (.055, .50), (.045, .515), (0, .515)], M @ Matrix.Translation((x, 0, 0)), BRONZE, 20)
            for k in range(3):
                e = Vector((cos(T / 3 * k), sin(T / 3 * k), 0))
                rod(small(sec), M @ (Vector((x, 0, .48)) + e * .03), M @ (Vector((x, 0, .49)) + e * .155), .012, BRONZE, 12)
    elif kind == "lines":                        # three service lines on saddles
        for y, r in ((-.24, .09), (0, .06), (.2, .075)):
            rod(sec, M @ Vector((-length / 2, y, .22)), M @ Vector((length / 2, y, .22)), r, PALE if r > .08 else BRONZE if r < .07 else SHADE, 10)
        n = max(2, round(length / 1.6))
        for k in range(n):
            box(-length / 2 + .2 + (length - .4) * k / (n - 1), 0, .14, .72, .20, SHADE)
    elif kind == "davit":                        # a small crane: everything heavy that comes aboard by hand comes through here
        rev(sec, [(.5, -.05), (.5, .12), (.3, .2), (.2, .2), (.17, 1.5), (.24, 1.55), (.24, 1.75), (0, 1.8)], M, [BRONZE, BRONZE, BRONZE, PALE, BRONZE, BRONZE, BRONZE], 20)
        rod(sec, M @ Vector((0, 0, 1.62)), M @ Vector((1.9, 0, 1.45)), .09, PALE, 10, .06)
        rod(sec, M @ Vector((1.8, 0, 1.46)), M @ Vector((1.8, 0, .9)), .018, DARK, 6)
        box(1.8, 0, .16, .16, .2, BRONZE, .72)
    elif kind == "dish":
        rev(sec, [(.6, -.05), (.6, .1), (.25, .2), (.16, .25), (.16, .7), (0, .7)], M, SHADE, 20)
        rev(sec, [(.1, .68), (.55, .8), (.95, 1.1), (.9, 1.12), (.5, .86), (0, .8)], M @ Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(.0, 4, "X"), [PALE, PALE, BRONZE, PEARL, PEARL], 28)
        rod(sec, M @ Vector((0, 0, .8)), M @ Vector((0, 0, 1.35)), .03, BRONZE, 6)
    elif kind == "flood":                        # lights the work, shaded away from the windows
        rod(sec, M @ Vector((0, 0, -.03)), M @ Vector((0, 0, .5)), .05, SHADE, 8)
        block(sec, M @ Matrix.Translation((0, 0, .45)) @ Matrix.Rotation(1.9, 4, "Y"), .3, .42, .22, SHADE, .03, .05)
        block(sec, M @ Matrix.Translation((0, 0, .45)) @ Matrix.Rotation(1.9, 4, "Y") @ Matrix.Translation((0, 0, .2)), .22, .34, .04, LIT, .01, .03)
    elif kind == "bitt":                         # where a tender ties up
        for x in (-.35, .35):
            rev(sec, [(.2, -.05), (.14, .05), (.12, .3), (.2, .34), (.2, .42), (0, .45)], M @ Matrix.Translation((x, 0, 0)), BRONZE, 14)


# ---------------------------------------------------------------- the sphere: decks, cabins, windows
def on_ball(psi, el, r=R):
    """psi: degrees from the bow, + to port. el: degrees above the middle deck."""
    a, b = rad(psi), rad(el)
    return C + Vector((r * cos(b) * sin(a), -r * cos(b) * cos(a), r * sin(b)))


def level(z, r=R):
    return math.degrees(math.asin(max(-1, min(1, z / r))))


def ball_frame(psi, z, lie="up"):
    p = on_ball(psi, level(z))
    up = Vector((0, 0, 1))
    d = (p - C).normalized()
    return frame(p, d, up if lie == "up" else up.cross(d))


def homes(psi, z):
    """Which section a place on the sphere belongs to."""
    if CORE_LOW <= z <= CORE_HIGH:
        return CORE
    top, port = z > 0, psi > 0
    return f"Homes_{'Top' if top else 'Bottom'}{'Port' if port else 'Starboard'}{'Fore' if abs(psi) < 90 else 'Aft'}"


def arc(room):
    """The stretch of hull, in degrees from the bow, that a room of the layout reaches."""
    a = [math.degrees(math.atan2(x, -(y - CY))) for x, y in room["outline"] if math.hypot(x, y - CY) > 29.5 or room["kind"] == "crew_quarters" and math.hypot(x, y - CY) > 28]
    return (min(a), max(a)) if a else None


ROOMS = {r["id"]: r for r in PLAN["rooms"]}
FLOOR = {d["id"]: d["floor"] for d in PLAN["decks"]}
ARCS = {FLOOR[r["deck"]]: [] for r in PLAN["rooms"]}
for r_ in PLAN["rooms"]:
    if r_["id"] in ("Room_Science_Lab", "Room_Officer_Quarters", "Room_Crew_Quarters"):
        ARCS[FLOOR[r_["deck"]]].append((r_["id"], *arc(r_)))


def stand_in(room):
    """The painted view of a room that players can enter. It is a part of its own, View_<room>, to hide once the real room is loaded."""
    name = "View_" + room
    return (CORE, name) if name in NODES else mover(name, CORE, (0, 0, 0))


def taken(p0, p1, f, r0, r1):
    """Whether a room or hallway of the layout already fills this part of a deck."""
    for r in PLAN["rooms"] + PLAN["connectors"]:
        low = r.get("floor", FLOOR.get(r.get("deck"), 99))
        if not low - 2.5 < f < low + r.get("height", 0) - .1:
            continue
        O = r["outline"]
        for i in range(13):
            for q in range(7):
                a, d = rad(p0 + (p1 - p0) * i / 12), r0 + (r1 - r0) * q / 6
                x, y, odd = d * sin(a), CY - d * cos(a), False
                for (ax, ay), (bx, by) in zip(O, O[1:] + O[:1]):
                    if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                        odd = not odd
                if odd:
                    return True
    return False


MODULE = 8.4                                     # meters of hull for one family home, or for two cabins
LAYOUT = []                                      # every module: deck, psi0, psi1, kind, windows [(psi, half width)], lit
LOCK_PSI = math.degrees(math.atan2(31.5, 64 - 73.8))          # airlocks 3 and 4


def cabins(view):
    """Lays out each deck behind the skin. A room gets windows only if they look at open sky with the petals open."""
    for d, (f, top) in enumerate(zip(DECKS, DECKS[1:])):
        zc = f + 1.5
        ring = math.sqrt(R * R - zc * zc)
        n = max(2, round(ring * T / 4 / MODULE))
        for q in range(4):
            for k in range(n):
                p0 = -180 + 90 * q + 90 * k / n
                p1, mid = p0 + 90 / n, p0 + 45 / n
                per = math.degrees(1 / ring)
                kind, at, half = "stores", [], .25
                here = [i for i, a, b in ARCS.get(f, []) if a - 1 < mid < b + 1]
                if f in (2.6, 5.8) and abs(abs(mid) - 90) < 15.5:
                    kind, half = "commons", .92
                    at = [mid + o * per for o in (-3.18, -1.06, 1.06, 3.18)]
                elif abs(zc) > 21 or abs(mid) > 112 and not (f == -1.0 and p0 < abs(LOCK_PSI) < p1):
                    pass
                elif here:
                    kind, at, half = here[0], [mid + o * per for o in (-3.2, -1.6, 0, 1.6, 3.2)], .55             # wide windows; the finished rooms build their frames round these
                    if "Quarters" in kind:
                        at = [mid + math.copysign(1, mid) * o for o in (-5.0, -1.5, 2.0, 5.5)]
                elif f == -1.0 and abs(mid) > 98:
                    kind = "airlock"
                else:
                    kind = ("family", "pair", "family", "stores", "pair")[(2 * d + k) % 5]
                    at = [mid + o * per for o in {"family": (-2.9, .7, 1.7, 2.7), "pair": (-2.6, -1.6, 1.6, 2.6), "stores": ()}[kind]]
                    if mid < 0:
                        at = [2 * mid - a for a in at][::-1]
                if at and kind in ("family", "pair") and taken(p0, p1, f, ring - 6.1, ring - .6):
                    kind, at = "stores", []
                if at and kind != "commons":
                    good = [a for a in at if view(on_ball(a, level(zc)))]
                    kind, at = (kind, good) if 2 * len(good) >= len(at) else ("stores", [])
                lit = [rnd.random() < (.95 if kind == "commons" else .70) for _ in range(2)]
                if kind != "pair":
                    lit[1] = lit[0]
                LAYOUT.append(dict(f=f, top=top, p=(p0, p1), kind=kind, at=at, half=half, lit=lit))


def hidden(p):
    """Places on the sphere that the crown or the spine's collar covers: no skin there."""
    r = math.hypot(p.x, p.z)
    return r < (13.3 if p.y < CY else 9.3)


def sphere():
    for m in LAYOUT:
        f, top, (p0, p1) = m["f"], m["top"], m["p"]
        mid = (p0 + p1) / 2
        sec = homes(mid, (f + top) / 2)
        e0, e1 = level(f), level(top)
        hl = .45 / R * 57.2958
        if m["kind"] == "commons":
            a, b = (level(3.15), level(5.35)) if f < 4 else (level(6.05), level(8.25))
        else:
            a, b = (level(f + 1.0), level(f + 2.2)) if m["half"] > .5 else (level(f + 1.5) - hl, level(f + 1.5) + hl)
        holes = []
        for i, w in enumerate(m["at"]):
            h = m["half"] / (R * cos(rad(level(f + 1.5)))) * 57.2958
            holes.append((w - h, w + h, a, b, "open"))
        if m["kind"] == "airlock" and p0 < abs(LOCK_PSI) < p1 or m["kind"] == "airlock" and p0 < -abs(LOCK_PSI) < p1:
            h, c = .80 / R * 57.2958, math.copysign(LOCK_PSI, mid)
            holes = [(c - h, c + h, level(-.97), level(1.28), "bare")]
        if all(hidden(on_ball(p, e)) for p in (p0, mid, p1) for e in (e0, (e0 + e1) / 2, e1)):
            continue
        # a home is one plate, two cabins are two, and a store has its loading hatch between narrow plates
        cuts = {"pair": (p0, mid, p1), "stores": (p0, p0 + (p1 - p0) * .32, p0 + (p1 - p0) * .68, p1)}.get(m["kind"], (p0, p1))
        for i, (c0, c1) in enumerate(zip(cuts, cuts[1:])):
            door = m["kind"] == "stores" and i == 1 and abs(mid) > 100 and abs(f) < 20
            plate(sec, on_ball_, (c0, c1), (e0, e1), SHADE if door else shade_of("ball", f, round(c0)), C, [h for h in holes if c0 < (h[0] + h[1]) / 2 < c1],
                  trim=(BRONZE, .16, .10) if m["kind"] in ("commons", "airlock") else None, step=1.5, skip=hidden, lay=-.06 if door else 0)
    on = lambda sec, us, vs, mat, lay=.16, step=1.5: plate(sec, on_ball_, us, vs, mat, C, lay=lay, deep=lay - .03, flange=False, step=step, gap=.02, skip=hidden)     # noqa: E731
    for z in (CORE_LOW, CORE_HIGH):              # dark belts show where a quarter of homes can tear away from the core
        for k in range(24):
            on(homes(-172 + 15 * k, z * 1.02), (-180 + 15 * k, -165 + 15 * k), (level(z + (.06 if z > 0 else -.60)), level(z + (.60 if z > 0 else -.06))), GUN, .18)
    def free(psi, z):                            # the nearest place where service gear stands in nobody's window
        for o in (0, 2, -2, 4, -4, 6, -6, 9, -9, 12, -12, 15, -15, 18):
            if not any(abs(z - m["f"] - 1.5) < 1.9 and any(abs(w - psi - o) * cos(rad(level(z))) * R / 57.3 < 2.6 + (m["kind"] == "commons") for w in m["at"]) for m in LAYOUT):
                return psi + o
    for top in (1, -1):
        for psi in (0, 90, 180, -90):
            for s in (-1, 1):
                a = [(z, z + top * 3.2) for z in (DECKS[14:18] if top > 0 else DECKS[4:0:-1])]
                for z0, z1 in a:
                    zm = (z0 + z1) / 2
                    w = .55 / math.sqrt(R * R - zm * zm) * 57.2958
                    p = psi + s * w / 2 + s * .06
                    on(homes((p + 180) % 360 - 180, zm), sorted((psi + s * .08, psi + s * w)), sorted((level(z0 + top * .1), level(z1 - top * .1))), SHADE, .12)
        z = DECKS[-1] if top > 0 else DECKS[0]   # the two poles: a ring of eight plates and a round service platform
        for q in range(8):
            a, b = sorted((level(z), top * 74))
            plate(homes(-157.5 + 45 * q, z * 1.01), on_ball_, (-180 + 45 * q, -135 + 45 * q), (a, b), PALE if q % 2 else PEARL, C, step=(.5, 1.4))
        for q in range(4):
            a, b = sorted((top * 74, top * 89.7))
            plate(homes(-135 + 90 * q, z * 1.01), on_ball_, (-180 + 90 * q, -90 + 90 * q), (a, b), SHADE, C, step=(.45, 1.2), lay=.10, deep=.3)
            mid = -135 + 90 * q
            sec = homes(mid, top * 30)
            up = lambda p, el: frame(on_ball(p, top * el, R + .08), on_ball(p, top * el) - C, on_ball(p, top * 89.9) - on_ball(p, top * el))     # noqa: E731,B023
            gear(sec, up(mid, 81), "hatch")
            gear(sec, up(mid + 24, 78), "locker")
            gear(sec, up(mid - 24, 78), "bitt")
            gear(sec, up(mid + 10, 68), ("davit", "dish", "davit", "dish")[q])
            gear(sec, up(mid - 24, 66), "vent")
            gear(sec, up(mid + 33, 66), "valves")
            rail(sec, [(on_ball(mid - 40 + 8 * i, top * 72.2), on_ball(mid - 40 + 8 * i, top * 72.2) - C) for i in range(11)])
            for z1, z2, off in ((27.8, 22.2, 33), (21.6, 18.8, 33)):             # air and water for the decks below come from tanks under the platform
                if z1 > 25:
                    gear(sec, ball_frame(mid + off, top * (z1 + z2) / 2), "lines", 5.0)
            for off, z_, kind in ((-20, 23.4, "vent"), (8, 23.4, "hatch"), (-4, 20.2, "flood"), (20, 20.2, "locker")):
                if free(mid + off, top * z_) is not None:
                    gear(sec, ball_frame(free(mid + off, top * z_), top * z_), kind)


on_ball_ = lambda u, v: on_ball(u, v)            # noqa: E731


# ---------------------------------------------------------------- the rooms behind the windows: cabins.jpg, which window_views.py takes from the finished rooms
def cell_uv(k, x, y, w, h):
    """A rectangle of cell k in cabins.jpg, in pixels from its upper left: the UVs of its corners, lower left first, against the clock."""
    x, y = k % 4 * 1024 + x + 1.5, k // 4 * 1024 + y + 1.5
    a, b, c, d = x / 4096, (x + w - 3) / 4096, 1 - (y + h - 3) / 4096, 1 - y / 4096
    return (a, c), (b, c), (b, d), (a, d)


def wall_uv(k, a=0.0, b=1.0):
    """Plain bulkhead, 5 m of it."""
    return cell_uv(15, 1024 * a, 0, 1024 * (b - a), 400)


def tone_uv(k, lo=.08, hi=.92):
    return cell_uv(15, k % 8 * 128 + 40, 400 + k // 8 * 192 + 192 * (1 - hi), 48, 192 * (hi - lo))


def sheet(key, pts, uv, mat):
    add(key, pts, [[0, 1, 2, 3]], mat, [list(uv)])


def piece(key, M, w, d, h, tone, mat):
    """A plain box of furniture, shaded from top to bottom."""
    lo = [M @ Vector((x * w / 2, y * d / 2, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [M @ Vector((x * w / 2, y * d / 2, h)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        j = (i + 1) % 4
        sheet(key, [lo[i], lo[j], hi[j], hi[i]], tone_uv(tone, .05, .6), mat)
    sheet(key, hi, tone_uv(tone, .8, .95), mat)


def rooms():
    """One room behind every window: its walls, a bed or a couch, a table, a lamp, and sometimes a blind half down."""
    wide, narrow = 0, 0
    for i, m in enumerate(LAYOUT):
        if not m["at"] or m["kind"] == "commons":
            continue
        f, top, (p0, p1) = m["f"], m["top"], m["p"]
        sec, h = homes((p0 + p1) / 2, (f + top) / 2), top - .30
        if m["kind"] in ROOMS:
            sec = stand_in(m["kind"])
        back = math.sqrt(R * R - (f + 1.5) ** 2) - 5.6
        per = 57.2958 / (back + 5)
        skin = lambda z: math.sqrt(R * R - z * z) - .36          # noqa: E731
        at = lambda p, r, z: C + Vector((r * sin(rad(p)), -r * cos(rad(p)), z))  # noqa: E731
        mid = (p0 + p1) / 2
        two = m["kind"] in ("pair", "Room_Officer_Quarters")                    # two cabins, or the officer's bedroom and living room
        units = ((p0, mid, m["lit"][0]), (mid, p1, m["lit"][1])) if two else ((p0, p1, m["lit"][0]),)
        for j, (a, b, lit) in enumerate(units):
            r = random.Random(f"{f:.1f} {a:.1f}")
            real = {"Room_Crew_Quarters": 0, "Room_Officer_Quarters": 1, "Room_Science_Lab": 14}.get(m["kind"])
            a, b = a + .10 * per, b - .10 * per
            mat = CABIN if lit or real is not None else UNLIT
            if real is not None:
                k, half = real, j
            elif two:
                narrow += 1
                k, half = 9 + narrow * 3 % 10 // 2, narrow * 3 % 10 % 2
            else:
                wide += 1
                k, half = 2 + wide * 3 % 7, 0
            turn = real is None and r.random() < .5                              # mirrored, so that neighbors differ
            lo, hi = f + .01, h
            x0, w = (512 * half, 512) if two else (0, 1024)

            def face(name, s0=0.0, s1=1.0, v0=0.0, v1=1.0):
                X, Y, W_, H_ = {"back": (0, 0, 1, 352), "floor": (0, 352, 1, 224), "ceiling": (0, 576, 1, 160), "left": (0, 736, .5, 288), "right": (.5, 736, .5, 288)}[name]
                q = cell_uv(k, x0 + w * (X + W_ * s0), Y + H_ * v0, w * W_ * (s1 - s0), H_ * (v1 - v0))
                return q
            flip = lambda q: (q[1], q[0], q[3], q[2]) if turn else q            # noqa: E731
            sheet(sec, [at(a, back, lo), at(b, back, lo), at(b, back, hi), at(a, back, hi)], flip(face("back")), mat)
            for n in range(4):                                                  # in strips, because the floor is wider at the window
                for name, z in (("floor", lo), ("ceiling", hi)):
                    far, near_ = (back + (skin(z) - back) * q / 4 for q in (n, n + 1))
                    sheet(sec, [at(a, near_, z), at(b, near_, z), at(b, far, z), at(a, far, z)], flip(face(name, 0, 1, n / 4, (n + 1) / 4)), mat)
            for e, name in ((a, "left"), (b, "right")):
                q = face(name if not turn else {"left": "right", "right": "left"}[name])
                inner_first = (name == "right") != turn                         # where the back wall lies in this picture
                lo_in, lo_out, hi_out, hi_in = (q[0], q[1], q[2], q[3]) if inner_first else (q[1], q[0], q[3], q[2])
                sheet(sec, [at(e, skin(lo), lo), at(e, back, lo), at(e, back, hi), at(e, skin(hi), hi)], (lo_out, lo_in, hi_in, hi_out), mat)
            for c in m["at"]:                                                   # a curtain, drawn as people like it
                if a < c < b and m["kind"] not in ROOMS and r.random() < (.30 if lit else .6):
                    q, part, side = .32 * per, r.choice((.35, .55, 1, 1)), r.choice((-1, 1))
                    c0, c1 = sorted((c + side * q, c + side * q * (1 - 2 * part)))
                    rr = lambda z: skin(z) - .05                 # noqa: E731
                    z0, z1 = f + .95, f + 2.06
                    sheet(sec, [at(c0, rr(z0), z0), at(c1, rr(z0), z0), at(c1, rr(z1), z1), at(c0, rr(z1), z1)], cell_uv(15, 256 * r.choice((0, 1, 2, 2, 3)), 784, 256 * part, 240), mat)
    sec = stand_in("Room_Commons")               # the commons: one hall with lamps along the ceiling and trees down the middle
    for y in (-82.0, -65.6):
        for k in range(8):
            x0, x1 = -28.3 + 56.6 * k / 8, -28.3 + 56.6 * (k + 1) / 8
            sheet(sec, [(x0, y, 2.62), (x1, y, 2.62), (x1, y, 5.6), (x0, y, 5.6)], wall_uv((5 * k + (y > -70)) % 16), CABIN)
            sheet(sec, [(x0, y, 5.6), (x1, y, 5.6), (x1, y, 8.7), (x0, y, 8.7)], tone_uv(0), CABIN)
    x = 31.5
    sheet(sec, [(-x, -82, 2.64), (x, -82, 2.64), (x, -65.6, 2.64), (-x, -65.6, 2.64)], tone_uv(1, .3, .8), CABIN)
    x = 30.9
    sheet(sec, [(-x, -82, 8.71), (x, -82, 8.71), (x, -65.6, 8.71), (-x, -65.6, 8.71)], tone_uv(10, .5, .9), CABIN)
    for k in range(-5, 6):
        for y in (-78.5, -69.1):
            block(sec, frame((k * 5, y, 8.58), (0, 0, 1)), .5, 3.2, .08, LIT, .02, .1)
        if k:
            rev(sec, [(0, 0), (1.3, 0), (1.3, .5), (1.1, .55), (0, .5)], frame((k * 5.3, CY, 2.62), (0, 0, 1)), PALE, 24)
            leaf = random.Random(k)
            for _ in range(70):                                                 # tall reeds: a screen between the tables
                t, l, w_ = leaf.uniform(0, T), leaf.uniform(.9, 2.5), leaf.uniform(.025, .05)
                p, d, o = Vector((k * 5.3, CY, 3.05)) + Vector((cos(t), sin(t), 0)) * leaf.uniform(.1, .95), Vector((cos(t), sin(t), 0)), Vector((-sin(t), cos(t), 0))
                q = [p + d * l * x + Vector((0, 0, l * y)) for x, y in ((0, 0), (.06, .5), (.22, .9), (.42, 1.02))]
                for (u, v), (w0, w1) in zip(zip(q, q[1:]), ((w_ * .7, w_), (w_, w_ * .7), (w_ * .7, .002))):
                    face_ = [u - o * w0, u + o * w0, v + o * w1, v - o * w1]
                    for order in (face_, face_[::-1]):
                        sheet(sec, order, tone_uv(leaf.choice((6, 7)), .3, .9), CABIN)
        for s in (-1, 1):
            if k % 2:
                piece(sec, frame((k * 5.3, CY + s * 4.2, 2.62), (0, 0, 1)), 2.6, 1.0, .75, 1, CABIN)
                for t in (-.8, .8):
                    piece(sec, frame((k * 5.3 + t, CY + s * 5.1, 2.62), (0, 0, 1)), .5, .5, .9, 8 if t > 0 else 4, CABIN)


# ---------------------------------------------------------------- the crown: bridge, ports, sensors, all in one round dome
LOW, HIGH = -1.25, 2.80                          # the open band across the dome, where it meets the dome's surface


def dome(r):
    return CROWN_Y - (CROWN_Y - NOSE) * math.sqrt(max(0, 1 - (r / CROWN_R) ** 2))


def normal(p):
    """Straight out of the dome."""
    return Vector((p.x / CROWN_R ** 2, (p.y - CROWN_Y) / (CROWN_Y - NOSE) ** 2, p.z / CROWN_R ** 2)).normalized()


def outline(grow):
    """The bridge's own wall line, moved out by grow, from the port side round the bow to starboard."""
    pts = sorted([Vector(p) for p in ROOMS["Room_Bridge"]["outline"] if p[1] < -110.5], key=lambda p: -math.atan2(p.x, -(p.y + 110)))
    for _ in range(4):                                                          # round the drawing's corners
        pts = [pts[0]] + [q for a, b in zip(pts, pts[1:]) for q in (a.lerp(b, .25), a.lerp(b, .75))] + [pts[-1]]
    out = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = Vector((d.y, -d.x))
        out.append(p + n * (grow if n.dot(p - Vector((0, -110))) > 0 else -grow))
    return out


TRENCH = 1.25                                    # half as wide as the four sensor trenches
BAY = {60: 13.9, 120: 13.9, 240: 9.4, 300: 13.9}    # each is armored over from the middle out to here; its instruments sit by the rim, where they see past the petals


def crown():
    """Six wedges of thick armor, one for each petal, and six trenches between them. The bridge looks out of the level pair, which runs on round the sides as a belt.
    The other four are armored over; one opens by the rim for the instruments. The docking ports lie behind sliding armor in the top and bottom wedge."""
    sec = CORE
    Y = lambda a, r, y: Vector((r * cos(rad(a)), y, r * sin(rad(a))))           # noqa: E731
    side = {0: (HIGH, -LOW), 180: (-LOW, HIGH)}                                 # how far each trench reaches to its left and right, going round
    lean = lambda h, r: math.degrees(math.asin(min(1, h / r)))                  # noqa: E731
    for k in range(6):
        b0, b1 = 60 * k, 60 * k + 60
        h0, h1 = side.get(b0, (TRENCH, TRENCH))[0], side.get(b1 % 360, (TRENCH, TRENCH))[1]
        lo, hi = (lambda r, b=b0, h=h0: b + lean(h, r)), (lambda r, b=b1, h=h1: b - lean(h, r))                 # noqa: E731
        r0 = next(r / 50 for r in range(50, 700) if hi(r / 50) - lo(r / 50) > 9)
        c = (0, PORT_Z * (1 if k == 1 else -1)) if k in (1, 4) else None
        skip = (lambda p, c=c: math.hypot(p.x - c[0], p.z - c[1]) < 3.05 + .2) if c else None

        def P(u, t):
            r = r0 + (13.985 - r0) * sin(t * math.pi / 2)                       # finer toward the rim, where the dome turns fastest
            return Y(lo(r) + (hi(r) - lo(r)) * u, r, dome(r))
        fine = (.40, .40) if c else (.8, .6)
        for t0, t1, m, lay in ((0, .46, PEARL, .42), (.46, 1, PEARL, .20)):
            for u0, u1 in ((0, 1),) if t0 == 0 or c else ((0, .5), (.5, 1)):
                plate(sec, P, (u0, u1), (t0, t1), m, (0, -105, 0), step=fine, skip=skip, gap=.05, lay=lay, deep=1.0 + lay, edge=.14, tone=.97)
        if c:
            well(sec, *c, 3.05, 3.74, PORT_FACE + 3.2)
            port(sec, 2 if k == 1 else 1, Vector((c[0], PORT_FACE + .9, c[1])))
            for side_, u in (("Left", (0, .5) if k == 1 else (.5, 1)), ("Right", (.5, 1) if k == 1 else (0, .5))):      # two leaves of armor that swing aside round the bow's axis
                leaf = mover(f"PortCover_{2 if k == 1 else 1:02d}_{side_}", sec, (0, dome(PORT_Z), 0))

                def cover(u, t):
                    r = 5.0 + 7.85 * t
                    return Y(lo(r) + (hi(r) - lo(r)) * u, r, dome(r))           # noqa: B023
                for t0, t1 in ((0, .38), (.38, 1)):
                    plate(leaf, cover, u, (t0, t1), PEARL, (0, -105, 0), step=.4, gap=.04, lay=1.12, deep=.50, edge=.16, flange=False, tone=.95)
                for i in (.25, .75):                                            # the shoes that carry it along the rail
                    a = lo(12.9) + (hi(12.9) - lo(12.9)) * (u[0] + .5 * i)
                    p = Y(a, 13.2, dome(13.2))
                    block(leaf, frame(p + normal(p) * .62, normal(p), Y(a + 90, 1, 0)), .9, .5, .46, GUN, .04, .08)
            rail_ = [Y(b0 + 30 + a, 13.4, dome(13.4)) for a in range(-46, 47, 2)]
            for p, q in zip(rail_, rail_[1:]):
                rod(sec, p + normal(p) * .50, q + normal(q) * .50, .10, GUN, 8)
        elif k in (0, 3):                                                       # the two bow turrets stand on opposite wedges, so that together they see all round
            a = 60 * k + 33
            p = Y(a, 11.7, dome(11.7))
            n = normal(p)
            emitter(sec, 1 if k == 0 else 2, p + n * .62, n, (p.x, 0, p.z), .92, 2.6, .35, PEARL)
        else:                                                                   # the other two carry the hailing array: flat panels that speak for the ship
            for r_, t in ((10.2, -1), (10.2, 1), (12.1, 0)):
                p = Y(60 * k + 27 + t * 5.6, r_, dome(r_))
                n = normal(p)
                p += n * (.40 if r_ < 11 else .18)
                block(sec, frame(p + n * .0, n, Y(60 * k + 27, 1, 0)), 1.5, 1.6, .20, SHADE, .05, .2)
                block(sec, frame(p + n * .16, n, Y(60 * k + 27, 1, 0)), 1.15, 1.25, .10, PALE, .02, .1)
    plate(sec, lambda u, v: Vector(((.5 + 1.5 * (1 - v)) * u, dome(1.4 + 2.2 * v), LOW - .12 - 1.9 * v)), (-1, 1), (0, 1), SHADE, (0, -105, 0), step=.6, gap=.02, lay=.08, deep=.6)      # the keystone below the band
    plate(sec, lambda u, v: Vector(((.5 + 2.7 * (1 - v)) * u, dome(math.hypot((.5 + 2.7 * (1 - v)) * u, HIGH + .12 + 2.7 * v)), HIGH + .12 + 2.7 * v)), (-1, 1), (0, 1), SHADE, (0, -105, 0), step=.5, gap=.02, lay=.06, deep=.6)      # and the one above it
    for b in (60, 120, 240, 300):                                               # armor over four of the trenches; only the lower starboard one opens, a dark bed with its instruments in a row
        d, t = Y(b, 1, 0), Y(b + 90, 1, 0)
        s0, s1 = BAY[b], ((HIGH if b < 180 else -LOW) + .14 + TRENCH / 2) / sin(rad(60))
        mid = s1 + (s0 - s1) * (.46 if b in (60, 240) else .58)
        for v in ((s1, mid), (mid, s0)):
            plate(sec, lambda s, w: d * s + t * w + Vector((0, dome(math.hypot(s, w)), 0)), v, (-TRENCH, TRENCH), PEARL, (0, -105, 0), step=.6, gap=.05, lay=.42, deep=1.0, edge=.14, tone=.97)     # noqa: B023
        if s0 > 13.8:
            continue
        rr = [s0 + (13.9 - s0) * sin(i / 24 * math.pi / 2) for i in range(25)]
        bed = lambda s, w, up=0.0: d * s + t * w + Vector((0, dome(min(s, 13.9)) + 1.15 - up, 0))                 # noqa: E731,B023
        add(sec, [bed(s, w) for s in rr for w in (-TRENCH - .3, TRENCH + .3)], [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(24)], GUN)
        for i, s in enumerate((9.7, 10.7, 11.7, 12.9)):
            if s < s0 + .55:
                continue
            e = .01
            n = ((bed(s + e, 0) - bed(s - e, 0)).cross(t)).normalized()
            n = n if n.y < 0 else -n
            M = frame(bed(s, 0), n, t)
            if i == 2:                                             # one telescope; the rest are flat arrays
                rev(sec, [(.95, -.2), (.95, .30), (.86, .40), (.70, .40), (.66, .22), (.4, .12), (0, .08)], M, [SHADE, SHADE, GUN, GUN, DARK, GLASS], 36)
            else:
                block(sec, M, 2.0, .8, .26, SHADE, .04, .1)
                block(sec, M @ Matrix.Translation((0, 0, .2)), 1.7, .5, .12, GLASS, .02, .08)
        for s in (9.2, 10.2, 11.2, 12.3, 13.4):                                 # ribs across, which tie one wedge to the next
            if s < s0 + .2:
                continue
            p = bed(s, 0, .12)
            rod(sec, p - t * (TRENCH + .2), p + t * (TRENCH + .2), .10, SHADE, 8)
    top_, low_ = lean(HIGH, 14), lean(-LOW, 14)
    for k in range(24):
        a0, a1 = {0: (top_, 15), 11: (165, 180 - top_), 12: (180 + low_, 195), 23: (345, 360 - low_)}.get(k, (15 * k, 15 * k + 15))
        plate(sec, lambda a, y: Y(a, 14, y), (a0, a1), (-112.1, -109.2), SHADE if k % 4 == 3 else PEARL, (0, -108, 0), step=(.5, 2))
        plate(sec, lambda a, y: Y(a, 14, y), (a0, a1), (-109.2, -102.2), SHADE, (0, -105, 0), step=(.5, 3))
        if k in (0, 11, 12, 23):
            continue
        block(sec, frame(Y(15 * k + 7.5, 13.98, -110.6), Y(15 * k + 7.5, 1, 0), (0, 1, 0)), 1.1, 1.7, .16, SHADE, .04, .2)         # a belt of sensors looking out sideways
        block(sec, frame(Y(15 * k + 7.5, 14.06, -110.6), Y(15 * k + 7.5, 1, 0), (0, 1, 0)), .7, 1.25, .13, GLASS, .03, .15)
    for a0, a1 in ((-low_, top_), (180 - top_, 180 + low_)):                    # the belt: the bridge's band goes on aft as glazed sensor bays that watch the sides
        n, ys = 8, (-112.2, -102.2)
        arc_ = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
        add(sec, [Y(a, 13.45, y) for a in arc_ for y in ys], [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n)], GUN)
        for a, s in ((a0, 1), (a1, -1)):
            add(sec, [Y(a, r, y) for r in (13.45, 13.97) for y in ys], [[0, 1, 3, 2]], SHADE)
        for y0, y1 in ((-111.9, -110.5), (-110.3, -109.0), (-108.1, -106.3), (-106.1, -104.3), (-104.1, -102.4)):
            in_ = [a0 + .9 + (a1 - a0 - 1.8) * i / n for i in range(n + 1)]
            for r, e, m in ((13.58, 0, SHADE), (13.68, .14, GLASS)):
                q = [Y(a0 + .9 + (a - a0 - .9) * (1 - e / 2) + e * .45, r, y) for a in in_ for y in (y0 + e, y1 - e)]
                w = [Y(a0 + .9 + (a - a0 - .9) * (1 - e / 2) + e * .45, 13.45, y) for a in in_ for y in (y0 + e, y1 - e)]
                m_ = len(q)
                F = [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n)]
                F += [[2 * i, m_ + 2 * i, m_ + 2 * i + 2, 2 * i + 2] for i in range(n)] + [[2 * i + 1, 2 * i + 3, m_ + 2 * i + 3, m_ + 2 * i + 1] for i in range(n)]
                F += [[0, 1, m_ + 1, m_], [m_ - 2, 2 * m_ - 2, 2 * m_ - 1, m_ - 1]]
                add(sec, q + w, F, m)
    rev(sec, [(13.9, -.55), (14.42, -.4), (14.42, .4), (13.9, .55)], frame((0, -108.6, 0), (0, 1, 0)), GUN, 144)      # the seat that the petal tips close onto
    rev(sec, [(13.8, -.2), (14.14, -.16), (14.14, .14), (13.8, .2)], frame((0, -112.2, 0), (0, 1, 0)), GUN, 144)
    # the band: a sill and a ceiling that run from the bridge's wall out to the dome, round both sides of the bow
    th = [-88 + 176 * i / 72 for i in range(73)]
    line = lambda g, t: hit(outline_at(g), t)                                   # noqa: E731
    rims = []
    for z0, z1, g, up in ((-.97, LOW, 1.62, 1), (2.42, HIGH, .5, -1)):
        inner, flat = [line(.25, t) for t in th], [line(g, t) for t in th]
        rim = []
        for t in th:
            rr = math.sqrt(13.93 ** 2 - z1 * z1)
            s = 0.0
            while True:                                                         # walk out from the middle until the dome is reached
                x, y = s * sin(rad(t)), -111.7 - s * cos(rad(t))
                if abs(x) >= rr or y < dome(math.hypot(x, z1)) + .05:
                    break
                s += .02
            rim.append(Vector((x, y)))
        n = len(th)
        V = [Vector((*p, z)) for z, q in ((z0, inner), (z0, flat), (z1, rim)) for p in q]
        F = [[r * n + i, r * n + i + 1, (r + 1) * n + i + 1, (r + 1) * n + i][::up] for r in (0, 1) for i in range(n - 1)]
        add(sec, V, F, [GUN] * (2 * n - 2))                                     # dark, so that no glare reaches the crew
        for i in range(0, n, 9):                                                # frames of the dome, showing where it was opened
            p, q = Vector((*flat[i], z0 - up * .03)), Vector((*rim[i], z1 - up * .03))
            rod(sec, p, p.lerp(q, .97), .11, GUN, 8)
        V = [Vector((p.x, p.y, z1 + z)) + Vector((p.x, p.y + 108, 0)).normalized() * o for z, o in ((-.14, -.05), (-.14, .30), (.14, .30), (.14, -.05)) for p in rim]      # the armored lip
        add(sec, V, [[r * n + i, r * n + i + 1, (r + 1) * n + i + 1, (r + 1) * n + i] for r in range(3) for i in range(n - 1)], SHADE)
        rims.append(rim)
    for e in (12, 32, 52, 71):                                                  # the crown's frames run on through the band, each in line with a post of the glass as the crew sees it
        for s in (-1, 1):
            i = min(range(len(th)), key=lambda i: abs(th[i] - s * e))
            d = Vector((sin(rad(th[i])), -cos(rad(th[i])), 0))
            w = Vector((-d.y, d.x, 0))
            a, b = (Vector((*r[i], z)) for r, z in zip(rims, (LOW, HIGH)))
            deep = 1.0 + .5 * (e > 40)
            F = [a + d * .36, b + d * .36, b - d * deep + Vector((0, 0, -.30)), a - d * deep + Vector((0, 0, .22))]
            V = [p + w * o * (1 if q in (0, 1) else .5) for o in (-.17, .17) for q, p in enumerate(F)]
            add(sec, V, [[0, 1, 2, 3], [7, 6, 5, 4], [3, 7, 4, 0], [5, 6, 2, 1], [0, 4, 5, 1], [2, 6, 7, 3]], GUN)
    for i in (0, -1):                                                           # the band's two ends
        a, b = line(.25, th[i]), math.sqrt(13.93 ** 2 - HIGH ** 2)
        x = math.copysign(b, a.x)
        add(sec, [(a.x, a.y, -.97), (x, a.y, LOW), (x, a.y, HIGH), (a.x, a.y, 2.42)], [[0, 1, 2, 3]], GUN)
    slot = [[Vector((*line(g, t), z)) for t in th[4:-4]] for g, z in ((.95, -.95), (1.5, -.95))]                        # the shutters wait in this slot
    add(sec, slot[0] + slot[1], [[i, i + 1, len(slot[0]) + i + 1, len(slot[0]) + i] for i in range(len(slot[0]) - 1)], DARK)
    windows(sec, line, th)
    for a, m in ((19, RED), (161, GREEN)):
        lamp(sec, Y(a, 14, -107.6), Y(a, 1, 0), m)
    mark("Bridge", (0, -111.6, -1.16), (0, -1, 0), sec)


_lines = {}


def outline_at(g):
    if g not in _lines:
        _lines[g] = outline(g)
    return _lines[g]


def hit(pts, t):
    """Where a line of sight from the middle of the bridge, t degrees from the bow, crosses an outline."""
    o, d = Vector((0, -111.7)), Vector((sin(rad(t)), -cos(rad(t))))
    best = None
    for a, b in zip(pts, pts[1:]):
        e = b - a
        det = d.x * -e.y + e.x * d.y
        if abs(det) < 1e-12:
            continue
        w = a - o
        s, u = (w.x * -e.y + e.x * w.y) / det, (d.x * w.y - d.y * w.x) / det
        if -1e-6 <= u <= 1 + 1e-6 and s > 0 and (best is None or s < best):
            best = s
    if best is None:
        q = min((pts[0], pts[-1]), key=lambda p: (p - o).normalized().dot(d) * -1)
        return Vector((q.x, o.y - abs((q - o).length) * cos(rad(t))))
    return o + d * best


def windows(sec, line, th):
    """The bridge's own nine panes. The finished bridge brings its frames and glass, so the ship's stand in a part that can be hidden."""
    key = (mover("Bridge_Windows", sec, (0, -111.6, -1.16)))
    edge = []
    for x in (7.13, 6.42, 5.17, 3.42, 1.29):
        lo, hi = 0, 88
        for _ in range(40):
            m = (lo + hi) / 2
            lo, hi = (lo, m) if line(.16, m).x > x else (m, hi)
        edge.append(lo)
    edge[0] = min(edge[0], 80)
    E = [-e for e in edge] + edge[::-1]
    for e in E:
        p, q = line(.10, e), line(.42, e)
        d = (line(.2, e + .5) - line(.2, e - .5)).normalized()
        block(key, frame((*((p + q) / 2), -.96), (0, 0, 1), (*d, 0)), .24, .34, 3.37, SHADE, .04, .1)
    for a, b in zip(E, E[1:]):
        n = 6
        pts = [line(.20, a + (b - a) * i / n) for i in range(n + 1)]
        add(key, [Vector((*p, z)) for p in pts for z in (-.95, 2.41)], [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n)], GLASS)
    for s in (-1, 1):                                                           # the wall beside the last pane
        t = [s * (edge[0] + (88 - edge[0]) * i / 4) for i in range(5)]
        V = [Vector((*line(.27, q), z)) for q in t for z in (-.97, 2.42)]
        add(sec, V, [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(4)], PEARL)


def well(sec, x, z, r0, r1, back):
    """A round opening in the dome: a bronze ring that follows its surface, and a bore behind it. Its floor is a ring too: the tubes and the way to the ship run through."""
    n = 72
    V, F, M = [], [], []
    rings = [(r0, None), (r0, .50), (r0 + .08, .58), (r1 - .08, .58), (r1, .50), (r1 - .03, -.2)]
    for q, lift in rings:
        for i in range(n):
            a = T * i / n
            px, pz = x + q * cos(a), z + q * sin(a)
            V.append((px, back if lift is None else dome(math.hypot(px, pz)) - lift, pz))
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            F.append([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i])
            M.append(DARK if k == 0 else GUN)
    V += [(x + 2.9 * cos(T * i / n), back, z + 2.9 * sin(T * i / n)) for i in range(n)]
    F += [[len(rings) * n + i, len(rings) * n + (i + 1) % n, (i + 1) % n, i] for i in range(n)]
    add(sec, V, F, M + [SHADE] * n)


def port(sec, n, at):
    """A medium collar whose door carries the small one, on two nested tubes that reach out to a visitor."""
    M = frame(at, (0, -1, 0), (0, 0, 1))
    rev(sec, [(2.95, -2.2), (2.95, -1.2), (2.8, -1.05), (2.62, -1.05), (2.62, -4.15), (.84, -4.15)], M, [SHADE, BRONZE, BRONZE, DARK, DARK], 48)
    S = mover(f"PortSleeve_{n:02d}", sec, at)
    rev(S, [(2.44, -4.1), (2.58, -4.1), (2.58, .16), (2.50, .28), (2.44, .28), (2.44, -4.1)], M, [SHADE, SHADE, BRONZE, BRONZE, SHADE], 48)
    K = mover(f"PortReach_{n:02d}", sec, at)
    rev(K, [(2.15, -4.1), (2.36, -4.1), (2.36, .40), (2.5, .5), (2.5, .85), (2.42, .92), (2.05, .92), (2.0, .85), (2.0, .6)], M, [SHADE, PALE, BRONZE, BRONZE, BRONZE, SHADE, DARK, DARK], 64)
    rev(K, [(2.0, .6), (1.3, .6), (1.2, .68), (1.2, .85), (1.15, .9), (.82, .9), (.8, .85), (.8, .56), (1.0, .56), (1.0, -4.1)], M, [PALE, BRONZE, BRONZE, BRONZE, SHADE, DARK, DARK, GUN, GUN], 64)
    rev(K, [(2.15, -4.1), (1.0, -4.1)], M, SHADE, 48)
    H = mover(f"PortHatch_{n:02d}", sec, M @ Vector((0, 0, .7)), K[1])                             # the small port's own door, which a game opens once two ships are joined
    rev(H, [(0, .50), (.56, .50), (.60, .46), (.70, .46), (.74, .50), (.79, .52), (.79, .74), (.66, .80), (0, .80)], M, [PALE, GUN, GUN, GUN, SHADE, GUN, GUN, PALE], 48)
    out = M.to_3x3() @ Vector((0, 0, 1))
    for s in (-1, 1):
        grip(H, M @ Vector((-.25, s * .24, .80)), M @ Vector((.25, s * .24, .80)), out, .085)
        grip(H, M @ Vector((-.2, s * .42, .50)), M @ Vector((.2, s * .42, .50)), -out, .09)                            # inside: a bar on either side to hold on to
    d_ = small(H)
    right = Vector((0, 0, 1)).cross(out)
    face = lambda up, side, h: frame(M @ Vector((up, 0, h)) + right * side, out, right)                        # noqa: E731
    sign(d_, face(.44, 0, .80), f"PORT {n}", .055)
    sign(d_, face(-.44, 0, .80), "CHECK PRESSURE|BEFORE OPENING", .030)
    for k in range(16):
        a = T / 16 * (k + .5)
        bolt(d_, M @ Matrix.Translation((.585 * cos(a), .585 * sin(a), .80)), .013)
    for k in range(8):                                                          # the bolts that the wheel draws back
        a = T / 8 * (k + .5)
        d = Vector((cos(a), sin(a), 0))
        rod(H, M @ (d * .54 + Vector((0, 0, .475))), M @ (d * .76 + Vector((0, 0, .475))), .030, BRONZE, 12)
    rev(H, [(.175, .36), (.195, .34), (.215, .36), (.195, .38), (.175, .36)], M, HAZARD, 40)                             # the wheel
    rev(H, [(0, .345), (.045, .345), (.055, .36), (.055, .51)], M, GUN, 20)
    for k in range(3):
        a = T / 3 * k
        rod(H, M @ Vector((.04 * cos(a), .04 * sin(a), .36)), M @ Vector((.19 * cos(a), .19 * sin(a), .36)), .013, HAZARD, 8)
    A = M @ Matrix.Translation((.44, 0, 0))                                     # the pressure lamp above the wheel
    rev(H, [(.055, .46), (.055, .44), (.085, .44), (.095, .455), (.095, .51)], A, GUN, 28)
    for tag, m in (("Safe", AIR), ("Unsafe", VACUUM)):                          # green: there is air on the other side. Red: there is none. One of the two shows
        rev(mover(f"Port_{n:02d}_Light_{tag}", sec, A @ Vector((0, 0, .46)), H[1]), [(0, .445), (.035, .450), (.055, .468)], A, m, 24)
    letters(H, "PRESSURE", lambda x, y: (M @ Vector((.31 + y, 0, .50)) - Vector((x, 0, 0)), Vector((0, 1, 0))), .058, INK, .0076)
    foot = M @ Vector((0, 0, -4.15))
    G = mover(f"PortGangway_{n:02d}", sec, foot)                               # the pleated way from the ship to the door stretches with the tubes
    L = 4.71
    rev(G, [(.84 + .05 * (i % 2), -4.15 + L * i / 46) for i in range(47)], M, [SHADE if i % 6 in (0, 5) else PALE for i in range(46)], 48)
    for i in range(12):
        block(G, frame(foot + Vector((0, -L * (i + .5) / 12, -.735)), (0, 0, 1), (0, 1, 0)), L / 12 - .03, 1.02, .05, GUN, .008, .02)
    for k in range(3):                                                          # they spread out with the way
        LAMPS.append((f"Lamp_Port_{n:02d}_{k + 1:02d}", foot + Vector((0, -L * (k + .5) / 3, .74)), sec, 5, .06, L / 3, G[1]))
    block(G, frame(foot + Vector((0, -L / 2, .815)), (0, 0, -1), (0, 1, 0)), L - .1, .06, .03, LIT, .005, .01)
    for s in (-1, 1):
        block(G, frame(foot + Vector((s * .56, -L / 2, -.62)), (0, 0, 1), (0, 1, 0)), L - .1, .015, .015, LIT, .005, .01)
    for q, r, s in ((24, 2.235, .042), (18, .99, .028)):
        for k in range(q):
            a = T / q * (k + .5)
            bolt(small(K), M @ Matrix.Translation((r * cos(a), r * sin(a), .90 if r < 2 else .92)), s, BRONZE)
    for k in range(4):                                                          # marks that two ships line up, and a grip beside each
        a = T / 4 * (k + .5)
        B = M @ Matrix.Rotation(a, 4, "Z")
        block(small(K), B @ Matrix.Translation((1.84, 0, .59)), .24, .07, .018, HAZARD, .003, .01)
        grip(small(K), B @ Vector((1.55, -.24, .6)), B @ Vector((1.55, .24, .6)), out, .09)
        ring(small(K), B @ Vector((1.55, .40, .6)), out, B.to_3x3() @ Vector((0, 1, 0)))
    sign(small(K), face(1.68, 0, .6), f"DOCKING PORT {n}", .075)
    sign(small(K), face(-1.68, 0, .6), "STAND CLEAR WHILE THE PORT MOVES", .045)
    mark(f"Port_{n:02d}", M @ Vector((0, 0, .9)), (0, -1, 0), sec, K[1])
    mark(f"PortMedium_{n:02d}", M @ Vector((0, 0, .92)), (0, -1, 0), sec, K[1])


def emitter(sec, n, at, out, aim, z=1.0, reach=3.0, sink=.45, ring=GUN):
    """A beam turret with two emitters. Stowed it lies low in its ring; Weapons_Deploy raises it."""
    M = frame(at, out, aim) @ Matrix.Scale(z, 4)
    rev(sec, [(2.05, -.35), (2.05, .0), (1.85, .14), (1.55, .14), (1.55, -1.3), (0, -1.3)], M, [ring, ring, GUN, DARK, DARK], 48)
    for k in range(24):
        t = T / 24 * k
        bolt(small(sec), M @ Matrix.Translation((1.70 * cos(t), 1.70 * sin(t), .14)), .034, DARK)
    up = Vector(out).normalized()
    K = mover(f"Turret_{n:02d}", sec, at, rest=(Vector(at) - up * sink * z, Quaternion()))
    NODES[K[1]]["up"] = up
    rev(K, [(0, -.7), (1.5, -.7), (1.5, .42), (0, .42)], M, [DARK, GUN, GUN], 48)
    for s in (-1, 1):                            # two armored cheeks with the guns between them
        solid(K, [[M @ Vector((x, s * y + o, h)) for x, h in ((-1.25, .40), (1.05, .40), (1.15, .75), (.55, 1.42), (-.75, 1.42), (-1.25, 1.0))] for y, o in ((1.16, 0), (.80, 0))], PEARL)
    solid(K, [[M @ Vector((x, y, h)) for x, h in ((-1.15, .43), (-.45, .43), (-.45, 1.30), (-.75, 1.30), (-1.15, .95))] for y in (-.82, .82)], SHADE)
    block(K, M @ Matrix.Translation((-.25, .98, 1.40)), .5, .22, .16, GUN, .03, .05)                                        # the gun's own sight
    d_ = small(K)
    for s in (-1, 1):
        side = (M.to_3x3() @ Vector((0, s, 0))).normalized()
        for x, h in ((-1.15, .50), (-.45, .50), (.3, .50), (.95, .50), (1.0, .74), (.5, 1.30), (-.68, 1.30), (-1.15, .96)):
            bolt(d_, frame(M @ Vector((x, s * 1.16, h)), side), .020)
        F = frame(M @ Vector((-.12, s * 1.16, .98)), side, M.to_3x3() @ Vector((s * -1, 0, 0)))
        sign(d_, F, "BEAM EMITTER|KEEP CLEAR OF THE MUZZLE", .042)
        grip(d_, M @ Vector((-.55, s * 1.16, .68)), M @ Vector((.25, s * 1.16, .68)), side)
    G = mover(f"Turret_{n:02d}_Gun", sec, M @ Vector((.1, 0, .88)), K[1])
    rod(G, M @ Vector((.1, -.80, .88)), M @ Vector((.1, .80, .88)), .345 * z, GUN, 20)
    for s in (-1, 1):
        a = M @ Vector((-.2, s * .40, .88))
        d = (M.to_3x3() @ Vector((1, 0, 0))).normalized()
        A = frame(a, d) @ Matrix.Scale(z, 4)
        rev(G, [(0, -.1), (.26, -.1), (.30, 0), (.30, .9), (.24, 1.0), (.17, 1.05), (.17, reach - .35), (.25, reach - .30), (.25, reach), (.19, reach + .04), (.13, reach), (.13, reach - .12), (0, reach - .12)], A,
            [GUN, GUN, SHADE, GUN, GUN, DARK, BRONZE, BRONZE, BRONZE, DARK, DARK, FIELD], 24)
        for h in np.arange(1.25, reach - .45, .28):
            rev(G, [(.16, h), (.235, h + .03), (.235, h + .11), (.16, h + .14)], A, GUN, 20)                                 # cooling rings
    mark(f"Muzzle_{n:02d}", M @ Vector((reach, 0, .88)), M.to_3x3() @ Vector((1, 0, 0)), sec, G[1])


def letters(key, text, P, size, mat, lift=.012):
    """Stencilled paint, laid over a surface. P(x, y) gives a point and the way out of the hull there, in meters from the middle of the text."""
    c = bpy.data.curves.new("T", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.resolution_u = text, size, "CENTER", "CENTER", 4 if size > .2 else 2
    o = bpy.data.objects.new("T", c)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.update()
    import bmesh
    bm = bmesh.new()
    me = o.to_mesh()
    bm.from_mesh(me)
    for axis in (0, 1):                          # cut small enough to follow the curve
        for g in np.arange(-40, 40, .25):
            n = Vector((axis == 0, axis == 1, 0))
            if min((v.co[axis] for v in bm.verts), default=0) < g < max((v.co[axis] for v in bm.verts), default=0):
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * g, plane_no=n)
    bm.verts.index_update()
    V = []
    for v in bm.verts:
        p, d = P(v.co.x, v.co.y)
        V.append(p + d * lift)
    F = [[v.index for v in f.verts] for f in bm.faces]
    if F:
        p, d = P(0, 0)
        q = F[0]
        if (V[q[1]] - V[q[0]]).cross(V[q[2]] - V[q[1]]).dot(d) < 0:
            F = [f[::-1] for f in F]
        add(key, V, F, mat)
    bm.free()
    bpy.data.objects.remove(o)


def lamp(sec, at, out, mat, rhythm=None):
    """A running light, and a marker in it that tells a game what to draw where the lamp itself is smaller than a pixel."""
    M, name = frame(at, out), f"RunningLight_{sum(m[0].startswith('RunningLight') for m in MARKS) + 1:02d}"
    mark(name, M @ Vector((0, 0, .36)), out, sec)
    TELLS[name] = dict(color={RED: [1, .03, .02], GREEN: [.02, 1, .12], WHITE: [1, .95, .85]}[mat], candela=5000 if rhythm else 1000, **(dict(seconds_on=rhythm[0], seconds_off=rhythm[1]) if rhythm else {}))
    rev(sec, [(.42, -.05), (.42, .1), (.3, .16)], M, SHADE, 20)
    rev(sec, [(.3, .1), (.28, .25), (.16, .36), (0, .4)], M, mat, 20)


def node_light(sec, at, out):
    """A shield emitter."""
    M = frame(at, out)
    rev(sec, [(.95, -.15), (.95, .18), (.8, .32), (.62, .32), (.55, .2)], M, [SHADE, BRONZE, BRONZE, DARK], 32)
    rev(sec, [(.55, .15), (.5, .3), (.3, .42), (0, .46)], M, FIELD, 32)


def half_width(th):
    """Half a petal's width in degrees round the axis. Side by side they close; toward the hinge each one narrows, as petals do."""
    s = sin(rad(th))
    full = 30 - math.degrees(.09 / (PET_OUT * s))
    t = max(0, min(1, (th - 92) / (TH1 - 92)))
    return full * (1 - .50 * t ** 1.8)


def petal(k):
    ang = RIBS[k]
    sec = "Petal_" + PETAL_NAMES[k]
    node, n = f"Petal_{k + 1:02d}", k + 1
    key = (sec, node)

    def surf(r, thin=0.0):
        def P(u, th):
            a = rad(ang + u * half_width(th))
            q = r - thin * abs(u) ** 3
            s = sin(rad(th))
            return C + Vector((q * s * cos(a), -q * cos(rad(th)), q * s * sin(a)))
        return P
    out, inn = surf(PET_OUT, .5), surf(PET_IN)
    rows = [TH0, 31, 42, 53, 64, 75, 86, 97, 106, TH1]
    cols = [-1, -.56, -.17, .17, .56, 1]
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for j, (c, d) in enumerate(zip(cols, cols[1:])):
            keel = j == 2
            m = BLUE if i == 0 or keel and i < 3 else SHADE if keel else shade_of("petal", i, j, k)
            thick = not keel and j in (1, 3) and i > 0                           # the slabs that take the blow are bolted on over the first layer
            if thick:
                plate(key, out, (c, d), (a, b), SHADE, C, step=2.2, gap=.07, deep=.34, lay=-.12, flange=True)
                for a2, b2 in ((a, a + (b - a) * .5), (a + (b - a) * .5, b)):
                    plate(key, out, (c + .02, d - .02), (a2 + .25, b2 - .25), m, C, step=2.2, gap=.09, lay=.42, deep=.60, edge=.16, flange=False)
            else:
                plate(key, out, (c, d), (a, b), m, C, step=2.2, gap=.08, lay=.22 if keel else 0, deep=.54 if keel else .36, edge=.10)
        for c, d in ((-.965, -.5), (-.5, 0), (0, .5), (.5, .965)):             # a pale lining, so that it never looks like a solar panel
            plate(key, inn, (c, d), (a + (.6 if i == 0 else 0), b), SHADE if i % 3 == 0 else PALE, 2 * inn(0, (a + b) / 2) - C, step=2.6, deep=.12, gap=.05)
    def at(th0, u0, lay):                                                       # where a mark goes, read with the bow to its left
        def P(x, y):
            th, e = th0 + math.degrees(x / PET_OUT), u0
            u = e + math.degrees(y / (PET_OUT * sin(rad(th)))) / half_width(th)
            p = out(u, th)
            return p + (p - C).normalized() * lay, (p - C).normalized()
        return P
    flip = (lambda P: lambda x, y: P(-x, -y)) if cos(rad(ang)) < -.1 else (lambda P: P)
    letters(key, f"P{n}", flip(at(103, -.36, .42)), 2.2, INK)
    if k in (0, 2, 3, 5):
        name, tile = flip(at(66.75, .365 if k in (0, 5) else -.365, .42)), rad(5.5) * PET_OUT
        for q, c in enumerate("COMMON RESOLVE"):                                # two letters on each slab, clear of the joints
            if c != " ":
                letters(key, c, lambda x, y, q=q: name(.9 * x + (q // 2 - 3) * tile + (q % 2 * 2 - 1) * .74, y), 2.05, INK)          # noqa: B023
    for q, (th, u) in enumerate(((36.5, .8), (58.5, -.8), (80.5, .8))):
        letters(key, f"{n}-{q + 1:02d}", flip(at(th, u, 0)), .55, INK)
    for i in range(14):                                                         # the moving edge by the hinge is striped: keep clear
        u = -.55 + 1.1 * i / 13
        V = [out(u + o, t) + (out(u, t) - C).normalized() * (.234 if abs(u) < .16 else .012) for o, t in ((0, 112.2), (.045, 112.2), (.075, 113.3), (.03, 113.3))]
        if .2 < abs(u) < .5:
            add(key, V, [[0, 1, 2, 3]], HAZARD)
    for th, u in ((48, 0), (70, 0), (91.5, 0)):                                 # lifting points and access along the keel
        p = out(u, th)
        M = frame(p + (p - C).normalized() * .22, p - C, out(u, th + 1) - p)
        gear(key, M, "hatch" if th == 70 else "bitt")
    # the edge: one seal all the way round, so that closed petals press against each other
    rim = [(u / 8, TH0) for u in range(-8, 9)] + [(1, TH0 + (TH1 - TH0) * i / 40) for i in range(1, 41)] + [(u / 8, TH1) for u in range(7, -9, -1)] + [(-1, TH1 - (TH1 - TH0) * i / 40) for i in range(1, 40)]
    lips = [(PET_OUT - .68, .985, 0), (PET_IN + 1.1, 1, 0), (PET_IN + .15, 1, 0), (PET_IN - .12, .985, .1), (PET_IN - .12, .94, .5), (PET_IN + .1, .94, .5)]
    mid = (TH0 + TH1) / 2
    V = [surf(r)(u * s, th + (o if th < mid else -o) * (1 if abs(th - mid) > 45 else 0)) for r, s, o in lips for u, th in rim]
    F, M, q = [], [], len(rim)
    for l in range(len(lips) - 1):
        for i in range(q):
            F.append([l * q + i, l * q + (i + 1) % q, (l + 1) * q + (i + 1) % q, (l + 1) * q + i])
            M.append(GUN if l == 0 else DARK if l == 1 else GUN)
    f0 = F[q // 4]                                # which way round
    a, b, c = (V[f0[i]] for i in (0, 1, 2))
    want = (V[f0[0]] - surf(PET_OUT)(0, rim[q // 4][1]))
    if (b - a).cross(c - b).dot(want) < 0:
        F = [f[::-1] for f in F]
    add(key, V, F, M)
    # the frame inside: a keel from the hinge to the tip and ribs across, seen when the flower is open
    def bar(path, w, h, across, mat, top=None):
        loops = []
        for i, (u, th) in enumerate(path):
            p, nrm = inn(u, th), (C - inn(u, th)).normalized()
            t = (inn(*path[min(i + 1, len(path) - 1)]) - inn(*path[max(i - 1, 0)])).normalized()
            s = t.cross(nrm).normalized()
            W, H = (w(i) if callable(w) else w) / 2, h(i) if callable(h) else h
            loops.append([p - nrm * .1 + s * W, p + nrm * (H - .15) + s * W * .9, p + nrm * H + s * W * .7, p + nrm * H - s * W * .7, p + nrm * (H - .15) - s * W * .9, p - nrm * .1 - s * W])
        solid(key, loops, mat)
    bar([(0, TH0 + 1.5 + (TH1 - TH0 - 1.5) * i / 30) for i in range(31)], lambda i: 1.0 + .9 * i / 30, lambda i: .55 + .75 * i / 30, False, GUN)
    for th in (110, 98, 85, 72, 59, 46):                                        # ribs branch from the keel toward the tip, the way the load runs
        for sd in (-1, 1):
            bar([(sd * .945 * i / 12, th - 11 * (i / 12) ** .8) for i in range(13)], lambda i: .62 - .026 * i, lambda i: .58 - .032 * i, True, GUN)
        p, q = inn(0, th - 5), (C - inn(0, th - 5)).normalized()                # work lights along the keel, lit when the petals are open
        rev(key, [(.34, .6), (.34, 1.25 + .2), (.24, 1.55)], frame(p, q), GUN, 16)
        rev(key, [(.24, 1.45), (.2, 1.62), (0, 1.68)], frame(p, q), LIT, 16)
    # what people see from their windows when a petal stands before them: lamps along the ribs, the lines that feed them, and where it is
    low = lambda u, th, h: inn(u, th) + (C - inn(u, th)).normalized() * h       # noqa: E731
    on_rib = lambda f, th: th - 11 * f ** .8                                    # noqa: E731
    for r_, th in enumerate((110, 98, 85, 72, 59, 46)):
        for sd in (-1, 1):
            for f in (.30, .55, .80):
                a_, b_ = (low(sd * .945 * g, on_rib(g, th), .58 - .384 * f) for g in (f - .035, f + .035))
                M = frame((a_ + b_) / 2, C - a_, b_ - a_)
                solid(key, [[M @ Vector((x * W, y * w, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for W, w, z in ((.62, .11, -.06), (.62, .11, .05), (.60, .09, .07))], GUN, "top")
                solid(key, [[M @ Vector((x * .56, y * .055, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z in (.05, .10)], LIT, "top")
            if r_:
                M = frame(low(sd * .16, th - 7.2, 0), C - low(sd * .16, th - 7.2, 0), low(sd * .16, th - 8.2, 0) - low(sd * .16, th - 7.2, 0))
                block(key, M, 1.1, .7, .28, (PALE, SHADE)[r_ % 2], .03, .03)     # a valve chest at the foot of each rib
                if sd > 0 and ang % 180:
                    o_ = low(.42, th - 8.6, .07)                                # which petal and which rib this is, for whoever reports damage from a window
                    sign(small(key), frame(o_, C - o_, low(.42, th - 9.6, .07) - o_), f"{n}-{r_}", .8, screws=False)
        if r_ < 5:
            for u in (-.075, .075):                                              # two lines along the keel, held at each rib
                ways = [low(u, th - 13.05 * g / 3, .34) for g in range(4)]
                for a_, b_ in zip(ways, ways[1:]):
                    tube(key, a_, b_ + (b_ - a_) * .02, .075, (BRONZE, SHADE)[u > 0], 8)
    # hinge: the petal's lug turns between the two cheeks of the rib
    a, r = HINGE
    t = rad(TH1)
    base = lambda R_, d=0: (-R_ * cos(t - d), R_ * sin(t - d))                  # noqa: E731
    h2 = (a + HEEL[0], r + HEEL[1])
    top = [base(PET_OUT + h_, d_) for h_, d_ in ((.55, .03), (.62, .09), (.60, .16), (.52, .23), (.36, .29), (.10, .33))]
    lug = [base(PET_OUT - .5, .33), base(PET_OUT - .6, .16), base(PET_OUT - .9, .02), (a - .5, r - 1.55), (a + 1.2, r - .8), (h2[0] + .65, h2[1] - .55), (h2[0] + .8, h2[1] + .2), (h2[0] + .2, h2[1] + .8), (h2[0] - .6, h2[1] + .6), (a - .4, r + 1.85)] + top
    for s in (-1, 1):
        cut(key, ang, lug, s * .95 - .38, s * .95 + .38, GUN, .1)
    rod(key, tri(ang, a, r, -2.5), tri(ang, a, r, 2.5), .62, SHADE, 28)
    for s in (-1, 1):
        rod(key, tri(ang, a, r, s * 2.45), tri(ang, a, r, s * 2.75), .85, BRONZE, 28)
    rod(key, tri(ang, *h2, -1.45), tri(ang, *h2, 1.45), .34, SHADE, 20)
    at = tri(ang, a, r)
    axis = Vector((-sin(rad(ang)), 0, cos(rad(ang))))
    turn = Quaternion(axis, rad(OPEN))
    mover(node, sec, at, rest=(at, turn))
    # the ram between rib and lever: a cylinder that swings and a rod that slides out of it
    A, B0 = tri(ang, *RAM), tri(ang, *h2)
    B1 = at + turn @ (B0 - at)
    d0, d1 = (B0 - A), (B1 - A)
    swing = d0.rotation_difference(d1)
    L = min((at + Quaternion(axis, rad(t)) @ (B0 - at) - A).length for t in (0, OPEN, SPREAD)) - 1.6
    kc, kr = (sec, f"PetalRam_{n:02d}"), (sec, f"PetalRod_{n:02d}")
    u = d0.normalized()
    rod(kc, A + u * .5, A + u * L, .62, PALE, 24)
    for s in (1.0, L * .5, L - .5):
        rev(kc, [(.6, -.25), (.78, -.2), (.78, .2), (.6, .25)], frame(A + u * s, u), BRONZE, 24)
    rod(kc, A - axis * .55, A + axis * .55, .75, BRONZE, 24)
    rod(kr, B0 - u * (d0.length - L + 3.2), B0 - u * .2, .36, PALE, 20)
    rod(kr, B0 - axis * .5, B0 + axis * .5, .58, BRONZE, 20)
    mover(kc[1], sec, A, rest=(A, swing))
    mover(kr[1], sec, B0, rest=(B1, swing))
    # the rib: a deep beam from the spine's collar round the back of the sphere to the hinge. No homes carry the armor's weight
    loops, end = [], 125.5
    for i in range(37):
        th = 169.5 + (end - 169.5) * i / 36
        f = i / 36
        lo, hi, w = 35.2, 38.9 + .35 * sin(f * math.pi), 1.75 - .35 * f
        c, s = -cos(rad(th)), sin(rad(th))
        q = [(lo, -w * .8), (lo + .25, -w), (hi - .5, -w), (hi, -w * .62), (hi, w * .62), (hi - .5, w), (lo + .25, w), (lo, w * .8)]
        loops.append([tri(ang, R_ * c, R_ * s, t) for R_, t in q])
    solid(sec, loops, PEARL)
    for i0, i1, mt in ((1, 7, BLUE), (9, 21, SHADE), (23, 33, SHADE)):           # plates on both flanks of the beam
        for sd in (-1, 1):
            def flank(x, y, sd=sd, i0=i0, i1=i1):
                th = 169.5 + (end - 169.5) * (i0 + (i1 - i0) * x) / 36
                f = (169.5 - th) / (169.5 - end)
                hi = 38.9 + .35 * sin(f * math.pi)
                R_ = 35.75 + (hi - .95 - 35.75) * y
                return tri(ang, -R_ * cos(rad(th)), R_ * sin(rad(th)), sd * (1.75 - .35 * f + .09))
            plate(sec, flank, (0, 1), (0, 1), mt, tri(ang, 26, 27), step=2.5, flange=False, deep=.12, gap=0)
    R0 = lambda R_, th: (-R_ * cos(rad(th)), R_ * sin(rad(th)))                 # noqa: E731
    way = math.degrees(math.atan2(28.4 - r, 24.6 - a))
    cheek = [R0(35.7, 133.5), *disc2(a, r, 1.75, 11, rad(way + 262), rad(way + 98))[::1], R0(38.9, 133.5)]
    for s in (-1, 1):
        cut(sec, ang, cheek, s * 1.72 - .3, s * 1.72 + .3, SHADE, .1)
        for th in (126.5, 129, 131.5):
            for R_ in (36.35, 38.1):
                p = tri(ang, *R0(R_, th), s * 1.98)
                rod(sec, p, p + axis * s * .14, .17, BRONZE, 10)
    for s in (-1, 1):                                                          # the ram's foot
        cut(sec, ang, [(RAM[0] - 2.1, RAM[1] + 1.0), (RAM[0] - .5, RAM[1] + .9), (RAM[0] + .5, RAM[1] + .7), (RAM[0] + .6, RAM[1] - .3), (RAM[0] + .9, RAM[1] - 2.6), (RAM[0] - 1.9, RAM[1] - 1.4)][::1], s * .95 - .2, s * .95 + .2, GUN, .08)
    node_light(sec, tri(ang, 24.45, 30.6), tri(ang, .62, .78) - tri(ang, 0, 0))
    if k in (0, 2, 3, 5):                                                       # bow thrusters, on the head of the rib outside the petals
        side = 1 if cos(rad(ang)) * sin(rad(ang)) > 0 else -1
        out_, flat = (tri(ang, 0, 1) - C).normalized(), axis * side
        M = frame(tri(ang, *R0(37.1, 141), side * 1.45), flat, (0, 1, 0))
        block(sec, M, 3.2, 2.6, 1.9, PEARL, .15, .5)
        i0 = {0: 1, 2: 3, 3: 5, 5: 7}[k]
        for j, d in enumerate((out_, flat)):
            thruster(sec, i0 + j, M @ Vector((0, 0, 1.0)) + d * (1.35 if j == 0 else .95) + Vector((0, (-.7, .7)[j], 0)), d)


def thruster(sec, n, at, d):
    rev(sec, [(.30, -.3), (.42, .1), (.62, .75), (.56, .75), (.34, .1), (0, .05)], frame(at, d), [DARK, BRONZE, BRONZE, DARK, DARK], 24)
    mark(f"RCS_{n:02d}", at + d * .75, d, sec)


# ---------------------------------------------------------------- spine and tanks
def spine():
    sec = CORE
    ax = frame((0, 0, 0), (0, 1, 0))
    # the sphere gathers into the spine: a flared collar that the six ribs are bolted to
    prof = [(9.0, -42.9), (8.7, -41.6), (7.6, -40.0), (6.3, -38.4), (5.2, -37.2), (4.2, -36.1), (3.2, -35.2)]
    for k in range(12):
        for j, (p, q) in enumerate(((0, 3), (3, 6))):
            def P(a, t):
                i = min(int(t), len(prof) - 2)
                (r0, y0), (r1, y1) = prof[i], prof[i + 1]
                r, y = r0 + (r1 - r0) * (t - i), y0 + (y1 - y0) * (t - i)
                return Vector((r * cos(rad(a)), y, r * sin(rad(a))))
            plate(sec, P, (30 * k + 15, 30 * k + 45), (p, q), PEARL if j else SHADE, (0, prof[p][1] + 1, 0), step=(.6, .8))
    rev(sec, [(9.5, -43.2), (10.1, -42.9), (10.1, -42.2), (9.6, -41.8), (8.5, -41.8)], ax, GUN, 96)
    rev(sec, [(6.3, -38.3), (9.3, -38.1), (9.6, -37.8), (9.6, -36.3), (9.3, -36.0), (3.6, -35.8)], ax, GUN, 96)
    # the long walk runs in a narrow armored tube. It widens twice, to lookouts beside the tanks: one sees the petals and the tanks, one the tanks and the drive
    ys = [-35.4, -30.05, -23.0, -15.9, -8.8, -1.7, 6.0, 7.6, 12.7, 13.2]
    for y0, y1 in zip(ys, ys[1:]):
        for k in range(6):
            wide = any(y0 < (a + b) / 2 < y1 for a, b in LOOKOUTS)            # above a lookout, the tube ends over its ceiling
            if k in (0, 3) and wide:
                continue
            plate(sec, lambda a, y: Vector((WALK_R * cos(rad(a)), y, WALK_R * sin(rad(a)))), (60 * k - 30 + 7 * (wide and k == 1), 60 * k + 30 - 7 * (wide and k == 2)), (y0, y1), PEARL if k in (0, 3) else shade_of("spine", y0, k),
                  (0, (y0 + y1) / 2, 0), step=(.35, 2))
        if y1 - y0 < 2:
            continue
        for a in (90, 270):                      # the lines between the tanks and the drive run on the tube's back and belly
            M = frame((0, (y0 + y1) / 2, WALK_R * (1 if a == 90 else -1)), (0, 0, 1 if a == 90 else -1), (0, 1, 0))
            gear(sec, M, "lines", y1 - y0 - .5)
    view = stand_in("Hallway_02")
    for a, b in LOOKOUTS:
        y0, y1, mid = a - .32, b + .32, (a + b) / 2
        for x in (1, -1):
            face = lambda u, v, x=x: Vector((x * LOOK_X, u, v))                 # noqa: E731
            holes = [(mid + k * PANE - .52, mid + k * PANE + .52, -.20, 1.05, "open") for k in (-1, 0, 1)]
            plate(sec, face, (y0, y1), (-.95, 1.62), PEARL, (0, mid, .3), holes, step=(2, 2), trim=(GUN, .10, .07), gap=.02, deep=.16)
            for (x0, z0), (x1, z1), m in (((LOOK_X, 1.62), (4.25, 2.05), SHADE), ((4.25, 2.05), (2.1, 2.45), PEARL), ((LOOK_X, -.95), (4.25, -1.45), SHADE), ((4.25, -1.45), (2.3, -1.95), PEARL)):
                plate(sec, lambda u, v, x=x, p=(x0, z0), q=(x1, z1): Vector((x * (p[0] + (q[0] - p[0]) * v), u, p[1] + (q[1] - p[1]) * v)), (y0, y1), (0, 1), m, (0, mid, .3), step=(2, 2), gap=.02, deep=.14)
            for y in (y0 + .05, y1 - .17):
                solid(sec, [[(x * px, y + o, pz) for px, pz in ((2.0, -1.79), (4.18, -1.25), (4.69, -.87), (4.69, 1.53), (4.18, 1.85), (2.0, 2.24))] for o in (0, .12)], SHADE)
            for y in (a - .10, b + .10):                                        # ribs that carry the housing
                beamed = [(2.6, 2.52), (4.28, 2.16), (4.96, 1.66), (4.96, -.98), (4.28, -1.55), (2.6, -2.05)]
                for p, q in zip(beamed, beamed[1:]):
                    rod(sec, (x * p[0], y, p[1]), (x * q[0], y, q[1]), .09, GUN, 10)
            r = [(1.38, a), (1.38, b), (4.15, b), (4.15, a)]                    # what stands in for the lookout until the hallway is loaded: dark, for the stars
            for z, tone in ((-1.0, 11), (1.6, 11)):
                sheet(view, [(x * p[0], p[1], z) for p in r], tone_uv(tone, .2, .6), UNLIT)
            sheet(view, [(x * 1.38, a, -1.0), (x * 1.38, b, -1.0), (x * 1.38, b, 1.6), (x * 1.38, a, 1.6)], wall_uv(2, .3, .95), UNLIT)
            for y in (a, b):
                sheet(view, [(x * 1.38, y, -1.0), (x * 4.15, y, -1.0), (x * 4.15, y, 1.6), (x * 1.38, y, 1.6)], tone_uv(11, .2, .6), UNLIT)
            block(view, frame((x * 1.44, mid, -.93), (0, 0, 1)), .06, b - a - .8, .03, LIT, .005, .01)                  # a guide light along the floor
    for a in RIBS:                                                              # six rails, each the continuation of a rib
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        rod(sec, d * RAIL + Vector((0, -37, 0)), d * RAIL + Vector((0, 14.5, 0)), .62, GUN, 24)
    for y in (-29.2, -21, -1, 6.8):                                             # frames: a six-sided ring, tied to the walk inside
        big = y in (-21, -1)
        for k in range(6):
            p, q = (Vector((RAIL * cos(rad(a)), y, RAIL * sin(rad(a)))) for a in (RIBS[k], RIBS[k] + 60))
            e = .42 if big else .3
            rod(sec, p, q, e, SHADE, 16)
            rod(sec, p, Vector((p.x * .355, y, p.z * .355)), e, SHADE, 16)
            rev(sec, [(.6, -.9), (.95, -.8), (.95, .8), (.6, .9)], frame(p, (0, 1, 0)), SHADE, 24)
            rev(sec, [(e * .9, -.1), (e + .35, 0), (e + .35, .15), (e * .9, .5)], frame(Vector((p.x * .374, y, p.z * .374)), p), GUN, 16)
    for y0, y1, o in ((-29.2, -21, 0), (-21, -1, 1), (-1, 6.8, 0)):             # braces, so that the cage can't twist
        for k in range(6):
            a, b = RIBS[k] + (0 if o else 60), RIBS[k] + (60 if o else 0)
            if (k + o) % 2 or not o:
                rod(sec, (RAIL * cos(rad(a)), y0, RAIL * sin(rad(a))), (RAIL * cos(rad(b)), y1, RAIL * sin(rad(b))), .18, SHADE, 12)


def tank(k):
    sec, a = "Tank_" + TANK_NAMES[k], BAYS[k]
    d = Vector((cos(rad(a)), 0, sin(rad(a))))
    mid = d * TANK_AT + Vector((0, TANK_Y, 0))
    half = TANK_L / 2 - TANK_R * .62

    def surf(u, v):
        y, r = v, TANK_R
        if abs(v) > half:
            t = min((abs(v) - half) / (TANK_R * 1.22), 1) * math.pi / 2
            y, r = math.copysign(half + TANK_R * .62 * sin(t), v), TANK_R * cos(t)
        b = rad(u)
        return mid + Vector((r * cos(b), y, r * sin(b)))
    end = half + TANK_R * 1.22
    # a tank is built from gores at the ends, short rings that carry the straps, and long staves between them
    rows = [(-end + .15, -half - 5.6, 6, SHADE), (-half - 5.6, -half, 12, PEARL), (-half, -8.9, 6, SHADE), (-8.9, 8.9, 10, PALE), (8.9, half, 6, SHADE), (half, half + 5.6, 12, PEARL), (half + 5.6, end - .15, 6, SHADE)]
    for i, (v0, v1, n, m) in enumerate(rows):
        for j in range(n):
            u0 = a + 180 / n + 360 * j / n
            plate(sec, surf, (u0, u0 + 360 / n), (v0, v1), m, mid, step=(.8, 1.3 if i in (0, 1, 5, 6) else 4))
    ax = lambda y: frame(mid + Vector((0, y, 0)), (0, 1, 0))                     # noqa: E731
    out = lambda u, v=0.0: surf(a + u, 0) - mid                                  # noqa: E731
    for u in (-38, 0, 38):                                                      # shields of armor on the side that faces the sky
        for v0, v1 in ((-8.3, -2.9), (-2.7, 2.7), (2.9, 8.3)):
            plate(sec, surf, (a + u - 16, a + u + 16), (v0, v1), BLUE if u == 0 and v0 == -2.7 else PEARL, mid, step=(.8, 4), gap=.02, lay=.38, deep=.34, edge=.12, flange=False)
    flip = -1 if cos(rad(a)) < -.1 else 1                                       # upright for whoever sees the ship from that side
    letters(sec, f"T{k + 1}", lambda x, y: (surf(a + flip * math.degrees(y / TANK_R), flip * x) + out(flip * math.degrees(y / TANK_R)).normalized() * .38, out(flip * math.degrees(y / TANK_R)).normalized()), 2.4, WHITE_INK)
    for s in (-1, 1):
        rev(sec, [(0, -.3), (1.0, -.3), (1.35, 0), (1.2, .45), (.6, .6), (0, .6)] if s > 0 else [(0, -.6), (.6, -.6), (1.2, -.45), (1.35, 0), (1.0, .3), (0, .3)], ax(s * (half + TANK_R * .62)), GUN, 40)
    for y in (-10, 10):                                                         # two straps, each on a pair of struts from the spine's frames
        rev(sec, [(8.9, -.75), (9.3, -.7), (9.42, -.5), (9.42, .5), (9.3, .7), (8.9, .75)], ax(y), GUN, 96)
        for s in (-1, 1):
            p = Vector((RAIL * cos(rad(a + s * 30)), TANK_Y + y, RAIL * sin(rad(a + s * 30))))
            b = rad(a + 180 - s * 40)
            q = mid + Vector((9.2 * cos(b), y, 9.2 * sin(b)))
            rod(sec, p, q, .36, SHADE, 16)
            rev(sec, [(.3, -.3), (.75, -.1), (.75, .25), (.4, .5)], frame(q, p - q), GUN, 20)
        for q in range(12):                                                     # the bolts that tighten the strap
            b = rad(a + 15 + 30 * q)
            c = Vector((cos(b), 0, sin(b)))
            block(sec, frame(mid + c * 9.38 + Vector((0, y, 0)), c, (0, 1, 0)), .8, .5, .22, SHADE, .03, .08)
    for y in (-3, 3):                                                           # feed and return, straight into the spine
        rod(sec, d * (WALK_R - .15) + Vector((0, TANK_Y + y, 0)), d * (TANK_AT - TANK_R + .3) + Vector((0, TANK_Y + y, 0)), .34, PALE, 20)
        for r in (4.4, 7.8):
            rev(sec, [(.34, -.25), (.6, -.2), (.6, .2), (.34, .25)], frame(d * r + Vector((0, TANK_Y + y, 0)), d), GUN, 20)
    if k in (0, 3):
        lamp(sec, mid + d * 9.35 + Vector((0, 10.0, 0)), d, {0: RED, 3: GREEN}[k])

    def on(u, v):
        p = surf(a + u, v)
        return frame(p, out(u) if abs(v) <= half else out(u).normalized() * .75 + Vector((0, math.copysign(.66, v), 0)), (0, 1, 0))
    gear(sec, on(62, 0), "lines", 16)                                           # outside, where a person can reach it: level lines, relief valves, a way in
    gear(sec, on(70, -6.6), "valves")
    gear(sec, on(70, 6.6), "valves")
    gear(sec, on(-64, 5.6), "hatch")
    gear(sec, on(-64, -5.8), "locker")
    gear(sec, on(-64, 0), "flood")
    rail(sec, [(surf(a - 57.5, -8.4 + 1.5 * i), out(-57.5)) for i in range(12)])
    rail(sec, [(surf(a - 57.5 - 9 * i, -3.0), out(-57.5 - 9 * i)) for i in range(1, 11)])        # and round to the side of the spine
    for s in (-1, 1):
        gear(sec, on(0, s * (half + 2.2)), "bitt")
        gear(sec, on(130, s * (half + 2.2)), "vent")


# ---------------------------------------------------------------- engineering block
def hexa(a, r=1.0):
    """How far out a rounded hexagon reaches at a degrees; flat sides at 0, 60, 120 ..."""
    return r * sum(max(0, cos(rad(a - b))) ** 14 for b in BAYS) ** (-1 / 14)


BLOCK = [(13.0, .30), (13.6, .52), (20.4, 1), (67.4, 1), (74.6, .70), (76.4, .62)]


def on_block(a, y, lift=0.0):
    i = next((i for i in range(len(BLOCK) - 1) if y <= BLOCK[i + 1][0]), len(BLOCK) - 2)
    (y0, s0), (y1, s1) = BLOCK[i], BLOCK[i + 1]
    s = s0 + (s1 - s0) * (y - y0) / (y1 - y0)
    r = hexa(a, APO) * s + lift
    return Vector((r * cos(rad(a)), y, r * sin(rad(a))))


DOOR_A = math.degrees(math.atan(3.8 / APO))      # the hangar mouth: 16 m along the ship, 7.6 m high
DOOR_Y = (22.4, 38.4)


def block_part(a, y):
    a %= 360
    if a < 21 or a > 339:
        return CORE
    if 159 < a < 201:
        return "Hangar_Starboard" if y < 41.6 else CORE
    return "Works_" + QUAD[int(a // 90)]


def engineering():
    rows = [13.6, 20.4, 22.4, 30.4, 38.4, 41.6, 47.4, 53, 60, 67.4]
    for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
        for side in range(6):
            b = BAYS[side]
            cols = [-21, -DOOR_A, DOOR_A, 21, 39]
            for j, (c0, c1) in enumerate(zip(cols, cols[1:])):
                a0, a1 = b + c0, b + c1
                halves = [(a0, a1)]
                if j == 3 and side in (1, 4):
                    halves = [(a0, b + 30), (b + 30, a1)]                       # the joint along the top and the bottom
                flank = side in (0, 3)
                mouth = DOOR_Y[0] - .1 < y0 and y1 < DOOR_Y[1] + .1
                if flank and j == 1 and mouth:
                    continue
                if not flank and j in (0, 1, 2) and 22 < y0 < 53:
                    continue                                                    # radiators take the place of plates
                for h0, h1 in halves:
                    holes = []
                    if flank and j == 1 and y0 == 41.6:                        # the airlock's outer door
                        zl, zh = (math.degrees(math.atan(z / APO)) for z in (-.97, 1.28))
                        holes = [(b + (zl if side == 0 else -zh), b + (zh if side == 0 else -zl), 44.6, 46.2, "bare")]
                    corner = j == 3
                    m = BLUE if corner or y0 == 20.4 else shade_of("block", i, side, j)
                    plate(block_part((h0 + h1) / 2, (y0 + y1) / 2), on_block, (h0, h1), (y0, y1), m, (0, (y0 + y1) / 2, 0), holes, step=2.4, trim=(BRONZE, .14, .08) if holes else None, lay=.35 if corner else 0, deep=.6 if corner else .3)
    for side in range(6):                                                       # aft shoulder, where the engines stand
        for c0, c1 in ((-21, 21), (21, 39)):
            hs = [(c0, c1)] if c0 < 0 or side not in (1, 4) else [(21, 30), (30, 39)]
            for h0, h1 in hs:
                for y0, y1 in ((67.4, 74.6), (74.6, 76.4)):
                    flat = c0 < 0
                    plate(block_part(BAYS[side] + (h0 + h1) / 2, 70), on_block, (BAYS[side] + h0, BAYS[side] + h1), (y0, y1), SHADE if flat else BLUE, (0, 50, 0), step=2.2, lay=0 if flat else .35, deep=.3 if flat else .6)
    hx = lambda s, y: [Vector((hexa(5 * i, APO * s) * cos(rad(5 * i)), y, hexa(5 * i, APO * s) * sin(rad(5 * i)))) for i in range(72)]   # noqa: E731
    solid(CORE, [hx(.62, 75.2), hx(.60, 76.3)], SHADE)                          # the end bulkheads
    o5 = lambda y: [Vector(((WALK_R + .15) * cos(rad(5 * i)), y, (WALK_R + .15) * sin(rad(5 * i)))) for i in range(72)]   # noqa: E731
    solid(CORE, [hx(.52, 13.75), hx(.56, 14.2), o5(14.2), o5(13.75), hx(.52, 13.75)], SHADE, cap=False)
    ax = frame((0, 0, 0), (0, 1, 0))
    rev(CORE, [(WALK_R - .05, 12.9), (11.3, 12.9), (11.7, 13.2), (11.7, 13.9), (11.0, 14.3)], ax, GUN, 96)
    for a in RIBS:                                                              # each rail lands on a corner of the block
        rod(CORE, tri(a, 86.0, RAIL), tri(a, 88.6, RAIL + 1.9), 1.15, GUN, 20, .9)
    for a, sec in ((0, CORE), (180, "Hangar_Starboard")):
        hangar(a, sec)
    radiators()
    service()
    for q, a in enumerate((60, 120, 240, 300)):
        sec = "Engine_" + QUAD[q]
        nozzle(sec, q + 1, a)
    for q, a in enumerate((30, 150, 210, 330)):
        works = "Works_" + QUAD[q]
        p = on_block(a, 57.5)
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        # a flat seat on the rounded corner, then the turret, aft of it the thrusters and forward a shield emitter
        block(works, frame(p - d * .5, d, (0, 1, 0)), 6.4, 5.8, .9, SHADE, .15, .8)
        emitter(works, q + 3, p + d * .45, d, Vector((0, -1, 0)), 1.25)
        node_light(works, on_block(a, 25.5), d)
        sx, sz = (1 if d.x > 0 else -1), (1 if d.z > 0 else -1)
        M = frame(on_block(a, 64.3) - d * .8, d, (0, 1, 0))
        block(works, M, 3.0, 3.0, 2.0, PEARL, .15, .5)
        for j, v in enumerate((Vector((sx, 0, 0)), Vector((0, 0, sz)))):
            thruster(works, 9 + 2 * q + j, M @ Vector((0, 0, 1.0)) + v * 1.2, v)
    # torpedo tubes ride the top and bottom edges, as far from the homes as the ship allows. They fire out and turn on their own
    for n, a, y, fore in ((1, 82.5, 31.0, -1), (2, 97.5, 46.0, 1), (3, 262.5, 46.0, 1), (4, 277.5, 31.0, -1)):
        works = "Works_" + QUAD[int(a // 90)]
        d = Vector((cos(rad(a)) * 1.3, fore * .95, sin(rad(a)))).normalized()
        p = on_block(a, y)
        b0, b1 = p - d * 2.6, p + d * 2.1
        rev(works, [(1.45, 0), (1.45, 3.9), (1.5, 4.0), (1.5, 4.55), (1.38, 4.7), (1.02, 4.7), (.95, 4.6), (.95, 3.2), (0, 3.2)], frame(b0, d), [PEARL, BRONZE, BRONZE, BRONZE, BRONZE, DARK, DARK, BLUE], 36)
        M = frame(p, Vector((cos(rad(a)), 0, sin(rad(a)))), (0, 1, 0))
        block(works, M @ Matrix.Translation((-fore * .5, 0, -.45)), 6.4, 4.0, .8, SHADE, .2, 1.2)
        mark(f"Launcher_{n:02d}", b1, d, works)
        del b1


def service():
    """What keeps the block running, outside where it can be reached: coolant lines, pumps, hatches, lockers, a crane over each hangar."""
    flat = lambda a, y: frame(on_block(a, y), Vector((cos(rad(60 * round(a / 60))), 0, sin(rad(60 * round(a / 60))))), (0, 1, 0))     # noqa: E731
    for b in (60, 120, 240, 300):
        s = block_part(b, 50)
        for o in (-9, 9):                        # coolant comes out of the engine room and goes into the radiators
            gear(s, flat(b + o, 60.2), "lines", 13.0)
            rev(s, [(.75, -.05), (.75, .9), (.6, 1.05), (.25, 1.1), (0, 1.1)], flat(b + o * 1.85, 56.6), [SHADE, SHADE, PALE, GUN], 24)                # a pump and its motor
            rod(s, flat(b + o, 56.6) @ Vector((0, 0, .2)), flat(b + o * 1.85, 56.6) @ Vector((0, 0, .5)), .14, PALE, 10)
        gear(s, flat(b, 57.0), "hatch")
        gear(s, flat(b, 62.5), "valves")
        gear(s, flat(b - 3, 65.5), "flood")
        gear(s, flat(b + 15, 21.4), "vent")
        gear(s, flat(b - 15, 21.4), "vent")
    for a, s in ((0, 1), (180, -1)):
        sec = CORE if s > 0 else "Hangar_Starboard"
        for o in (-17.5, 17.5):
            gear(sec, flat(a + o, 20.5), "davit" if o * s > 0 else "locker")
            gear(CORE, flat(a + o * .5, 51), ("locker", "valves")[o > 0])
            gear(CORE, flat(a + o, 56), ("vent", "hatch")[o > 0])
            gear(CORE, flat(a + o * .6, 64), "bitt")
        gear(CORE, flat(a + 8, 57), "lines", 7)
        letters(CORE, f"AIRLOCK {1 if s > 0 else 2}", lambda x, z, s=s: (Vector((s * APO, 45.4 + s * x, 2.0 + z)), Vector((s, 0, 0))), .40, INK)


WALL = PANEL
DECK = SHADE
COLL = []                                        # name, section, parent node, points: every one is a convex body


def body(name, sec, pts, parent=None):
    COLL.append((name, sec, parent, [Vector(p) for p in pts]))


def crate(name, sec, lo, hi, parent=None):
    body(name, sec, [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], parent)


def quad(key, a, b, c, d, mat, inside=None):
    pts = [Vector(p) for p in (a, b, c, d)]
    if inside is not None and (pts[1] - pts[0]).cross(pts[2] - pts[1]).dot(Vector(inside) - pts[0]) < 0:
        pts = pts[::-1]
    add(key, pts, [[0, 1, 2, 3]], mat)


def hangar(a, sec):
    s = 1 if a == 0 else -1
    n = 1 if s > 0 else 2
    y0, y1 = DOOR_Y
    x1, z1 = APO, 3.8

    def prof(g, r):
        return [(y, z) for cy, cz, t in ((y1 + g - r, z1 + g - r, 0), (y0 - g + r, z1 + g - r, 1), (y0 - g + r, -z1 - g + r, 2), (y1 + g - r, -z1 - g + r, 3))
                for y, z in ((cy + r * cos(T / 4 * (t + i / 5)), cz + r * sin(T / 4 * (t + i / 5))) for i in range(6))]
    lv = [(0, .9, x1 - .7), (.0, .9, x1 + .12), (.16, 1.0, x1 + .3), (.62, 1.3, x1 + .3), (.8, 1.4, x1 + .12), (.8, 1.4, x1 - .4)]
    V = [Vector((s * x, y, z)) for g, r, x in lv for y, z in prof(g, r)]
    F = [[k * 24 + i, k * 24 + (i + 1) % 24, (k + 1) * 24 + (i + 1) % 24, (k + 1) * 24 + i] for k in range(5) for i in range(24)]
    add(sec, V, F if s < 0 else [f[::-1] for f in F], [SHADE] * 24 + [GUN] * 96)
    fld = mover(f"BayField_{n:02d}", sec, (s * (x1 - .62), 30.4, 0))
    pts = [Vector((s * (x1 - .62), y, z)) for y, z in prof(0, .9)]
    add(fld, pts, [list(range(24))[::s]], FORCE, [[((p.y - y0) / (y1 - y0), (p.z + z1) / (2 * z1)) for p in pts][::s]])
    for z_, half in (("Upper", 1), ("Lower", -1)):                              # two leaves, out past the frame and then apart along the hull
        K = mover(f"BayDoor_{n:02d}_{z_}", sec, (s * x1, 30.4, half * 1.9))
        for i in range(4):
            w = (y1 - y0 - .12) / 4
            M = frame((s * (x1 - .48), y0 + .06 + w * (i + .5), half * 1.89), (s, 0, 0), (0, 1, 0))
            block(K, M, w - .04, 3.70, .34, PEARL, .05, .06)
            for e in (-1, 1):
                block(K, M @ Matrix.Translation((e * w * .28, 0, .30)), .22, 3.2, .12, GUN, .03, .05)           # ribs: these doors stop more than air
            block(K, M @ Matrix.Translation((0, 0, -.10)), .3, 3.5, .16, SHADE, .03, .05)
        for i in range(20):                                                     # the edge where the leaves meet is striped
            y = y0 + .6 + (y1 - y0 - 1.2) * i / 20
            quad(K, *[(s * (x1 - .128), y + dy, half * z) for dy, z in ((0, .10), (.38, .10), (.58, .34), (.20, .34))], HAZARD, (s * (x1 + 9), y, 0))
        crate(f"Collision_BayDoor_{n:02d}_{z_}", sec, (min(s * (x1 - .5), s * (x1 - .1)), y0, min(half * .02, half * 3.8)), (max(s * (x1 - .5), s * (x1 - .1)), y1, max(half * .02, half * 3.8)), K[1])
    K = I = mover("View_Room_Cargo" + ("" if n == 1 else "_02"), sec, (0, 0, 0))      # the room itself is a part of its own, to hide once the finished one is loaded
    f, h = -4.3, 4.1
    o = [Vector(p) for p in ROOMS["Room_Cargo"]["outline"]]
    mid = (s * 11.5, 29, 0)

    def wall(p, q, z0, z1_, m=WALL):
        quad(K, (s * p[0], p[1], z0), (s * q[0], q[1], z0), (s * q[0], q[1], z1_), (s * p[0], p[1], z1_), m, mid)
    for i in range(6):                                                          # the floor in plates, so that its joints show the size of things
        ya, yb = 17 + 4 * i, 21 + 4 * i
        for z, m in ((f, DECK), (h, WALL)):
            quad(K, (s * 1.7, ya, z), (s * (15.4 if i == 0 else 21.3), ya, z), (s * 21.3, yb, z), (s * 1.7, yb, z), m, mid)
    wall(o[0], o[1], f, h), wall(o[1], o[2], f, h), wall(o[3], o[4], f, h)
    door = (37.3, 38.7)                                                         # Door_21 and Door_19, at gallery level
    wall((1.7, 17), (1.7, door[0]), f, h), wall((1.7, door[1]), (1.7, 41), f, h)
    wall((1.7, door[0]), (1.7, door[1]), f, -1.0), wall((1.7, door[0]), (1.7, door[1]), 1.2, h)
    wall((21.3, 21.0), (21.3, y0), f, h), wall((21.3, y1), (21.3, 41), f, h), wall((21.3, y0), (21.3, y1), f, -3.8), wall((21.3, y0), (21.3, y1), 3.8, h)
    for y in (19.5, 24.2, 28.9, 33.6, 38.3):                                    # roof frames with the lamps between them
        block(K, frame((s * 11.3, y, h), (0, 0, -1)), .5, 18.6 if y > 20 else 12, .45, SHADE, .05, .05)
        rod(K, (s * 1.9, y, f + .05), (s * 1.9, y, h - .1), .16, SHADE, 10)
    for y in (21.8, 26.5, 31.2, 35.9):
        for x in (6.5, 13.5):
            block(K, frame((s * x, y, h - .02), (0, 0, -1)), .5, 4.5, .12, LIT, .02, .1)
            LAMPS.append((f"Lamp_Bay_{n:02d}_{sum(l[0].startswith(f'Lamp_Bay_{n:02d}') for l in LAMPS) + 1:02d}", Vector((s * x, y, h - .2)), sec, 75, .5, 4.5, I[1]))
    block(K, frame((s * 3.0, 29, -1.25), (0, 0, 1)), 24, 2.5, .25, SHADE, .04, .05)     # the gallery at street level
    for z in (0.0, -.5):
        rod(K, (s * 4.15, 17.3, z), (s * 4.15, 35.4, z), .03, HAZARD, 8)
    for k in range(12):
        y = 17.4 + k * 1.63
        rod(K, (s * 4.15, y, -1.0), (s * 4.15, y, 0), .03, GUN, 8)
    for k in range(13):                                                         # stairs from the gallery down to the floor
        block(K, frame((s * (4.45 + .28 * k), 36.3, -1.27 - .254 * k), (0, 0, 1)), 1.5, .30, .06, SHADE, .01, .02)
    for y in (35.5, 37.1):
        rod(K, (s * 4.2, y, -1.15), (s * 8.0, y, -4.25), .09, SHADE, 8)
        rod(K, (s * 4.2, y, -.1), (s * 8.0, y, -3.3), .03, HAZARD, 8)
    for y in (22, 25.2, 28.4):                                                  # the control room looks out over the whole bay
        block(K, frame((s * 1.72, y, .45), (s, 0, 0), (0, 0, 1)), 1.45, 2.9, .14, SHADE, .03, .1)
        sheet(K, [(s * 1.88, y - 1.3, -.15), (s * 1.88, y + 1.3, -.15), (s * 1.88, y + 1.3, 1.05), (s * 1.88, y - 1.3, 1.05)], wall_uv(2, .3, .95), CABIN)
    for y in (18.35, 37.6):                                                     # landing guides: two lit lines that lead in from the mouth
        for k in range(8):
            block(K, frame((s * (6.5 + 1.9 * k), y if k < 5 or y > 30 else 21.6, f - .07), (0, 0, 1)), .18, .9, .135, FIELD, .01, .05)
    for dy in (-1, 1):
        block(K, frame((s * 12.6, 30.4 + dy * 5.2, f), (0, 0, 1)), .30, 11, .03, HAZARD, .005, .05)
        for x in (9.6, 15.6):                                                      # clamps that hold the craft's gear
            block(K, frame((s * x, 30.4 + dy * 1.6, f), (0, 0, 1)), .55, .8, .22, SHADE, .04, .08)
            block(K, frame((s * x, 30.4 + dy * 1.6, f + .2), (0, 0, 1)), .2, .5, .14, GUN, .02, .05)
    rod(K, (s * 5.5, 20.2, 3.3), (s * 20.6, 21.1, 3.3), .14, GUN, 10)           # a crane on a beam over the crates
    block(K, frame((s * 9, 20.4, 3.2), (0, 0, -1)), .7, .7, .5, HAZARD, .05, .1)
    rod(K, (s * 9, 20.4, 2.7), (s * 9, 20.4, -.2), .025, DARK, 6)
    for i, (x, y, w, z, m) in enumerate(((7, 18.6, 1.6, 0, BLUE), (9, 18.4, 1.3, 0, PALE), (10.8, 18.6, 1.6, 0, SHADE), (10.8, 18.6, 1.3, 1.6, PALE), (12.8, 18.4, 1.3, 0, BLUE), (10.2, 39.6, 1.6, 0, SHADE), (12.0, 39.8, 1.2, 0, PALE),
                                         (12.0, 39.8, 1.0, 1.2, BLUE), (16.9, 39.7, 1.6, 0, PALE))):
        M = frame((s * x, y, f + z), (0, 0, 1))
        block(K, M @ Matrix.Translation((0, 0, .03)), w, w, w - .03, m, .05, .08)
        for e in (-1, 1):
            block(K, M @ Matrix.Translation((e * w * .36, 0, 0)), .12, w + .05, w + .03, GUN, .015, .03)
        crate(f"Collision_Bay_{n:02d}_Crate_{i + 1:02d}", sec, (s * x - w / 2, y - w / 2, f + z), (s * x + w / 2, y + w / 2, f + z + w), I[1])
    block(K, frame((s * 14.5, 40.55, f), (0, 0, 1)), .7, 2.4, .9, PALE, .03, .05)                     # workbench, tools on the wall
    block(K, frame((s * 14.5, 40.95, -2.9), (0, -1, 0), (0, 0, 1)), 1.1, 2.2, .06, BLUE, .01, .05)
    for k in range(7):
        rod(K, (s * (13.7 + .26 * k), 40.86, -2.5), (s * (13.7 + .26 * k), 40.86, -2.9 - .07 * (k % 3)), .025, GUN if k % 2 else PALE, 6)
    rev(K, [(.5, 0), (.5, .1), (.32, .2), (.32, 1.5), (.2, 1.6), (0, 1.6)], frame((s * 19.6, 40.0, f), (0, 0, 1)), [GUN, BLUE, BLUE, GUN, GUN], 20)     # the post that fuels and charges the craft
    block(K, frame((s * 19.6, 39.67, f + 1.15), (0, -1, 0), (0, 0, 1)), .3, .36, .04, FIELD, .01, .04)
    for t, x, z in (("Rest", 12.6, f + 2.55), ("Approach", 62, 4.5), ("Hold", 130, 13.4)):         # it glides in on a slope, so its belly and legs clear the sill of the mouth
        mark(f"Dock_{n:02d}_{t}", (s * x, 30.4, z), (-s, 0, 0), sec)
    M = frame(on_block(a + 23.5, 30.4), Vector((s, 0, 0)))                        # the tractor beam looks out over the mouth, clear of the open door
    if s < 0:
        M = frame(on_block(180 - 23.5, 30.4), Vector((s, 0, 0)))
    rev(sec, [(1.5, -.9), (1.5, .3), (1.3, .5), (1.1, .5), (.75, .15), (.3, .05), (0, .05)], M, [SHADE, SHADE, GUN, SHADE, SHADE, FIELD], 40)
    K2 = mover(f"TractorVanes_{n:02d}", sec, M @ Vector((0, 0, .7)))
    NODES[K2[1]]["axis"] = Vector((s, 0, 0))
    for j in range(6):
        t = T / 6 * j
        rod(K2, M @ Vector((1.02 * cos(t), 1.02 * sin(t), .62)), M @ Vector((.38 * cos(t + .5), .38 * sin(t + .5), .95)), .08, GUN, 10)
    rev(K2, [(.32, .85), (.42, .9), (.42, 1.02), (.32, 1.05), (.32, .85)], M, GUN, 24)
    mark(f"Tractor_{n:02d}", M @ Vector((0, 0, 1.2)), (s, 0, 0), sec)
    lamp(sec, (s * APO, DOOR_Y[0] - 1.5, 5.9), (s, 0, 0), RED if s > 0 else GREEN)
    X = lambda a_, b_: (min(s * a_, s * b_), max(s * a_, s * b_))               # noqa: E731
    B = f"Collision_Bay_{n:02d}_"
    for name, xs, ys, zs in (("Floor", (1.4, 21.9), (16.7, 41.3), (f - .4, f)), ("Roof", (1.4, 21.9), (16.7, 41.3), (h, h + .4)), ("Gallery", (1.7, 4.2), (17, 41), (-1.25, -1.0)), ("Back_a", (1.3, 1.7), (16.7, door[0]), (f, h)),
                             ("Back_b", (1.3, 1.7), (door[1], 41.3), (f, h)), ("Back_c", (1.3, 1.7), door, (f, -1.0)), ("Back_d", (1.3, 1.7), door, (1.2, h)), ("Side_b", (1.4, 21.9), (41, 41.4), (f, h)),
                             ("Front_a", (21.3, 21.9), (20.8, y0), (f, h)), ("Front_b", (21.3, 21.9), (y1, 41.3), (f, h)), ("Front_c", (21.3, 21.9), (y0, y1), (f, -3.8)), ("Front_d", (21.3, 21.9), (y0, y1), (3.8, h))):
        (xa, xb) = X(*xs)
        crate(B + name, sec, (xa, ys[0], zs[0]), (xb, ys[1], zs[1]), I[1])
    body(B + "Side_a", sec, [(s * x, y, z) for x, y in ((1.4, 16.6), (15.5, 16.6), (1.4, 17), (15.4, 17)) for z in (f, h)], I[1])
    body(B + "Side_c", sec, [(s * x, y, z) for x, y in ((15.4, 17), (15.6, 16.6), (21.3, 21), (21.9, 20.9)) for z in (f, h)], I[1])
    body(B + "Stairs", sec, [(s * x, y, z) for y in (35.5, 37.1) for x, z in ((4.2, -1.02), (8.0, f), (4.2, f))], I[1])
    xa, xb = X(8, 21)
    crate(f"Trigger_{n:02d}", sec, (xa, 23, f + .1), (xb, 37.8, 3.6))


def airlock(n, sec, hull, room, out):
    """An airlock that two suited people use together. hull: P(side, up) on the ship's skin. room: its outer end in the middle of the floor. out: the way out."""
    O, d = Vector(room), Vector(out).normalized()
    up = Vector((0, 0, 1))
    w = Vector((0, 1, 0))                                                       # along the ship, the way that the doors slide
    at = lambda o, s, z: O + d * o + w * s + up * z                             # noqa: E731
    L, H, W, D, h0, h1 = 4.0, 2.5, 1.4, .8, .03, 2.28
    mid = at(-L / 2, 0, 1.2)
    nrm = (hull(.4, 1) - hull(-.4, 1)).cross(hull(0, 1.5) - hull(0, .5))
    nrm = nrm.normalized() * (1 if nrm.dot(d) > 0 else -1)
    I = mover(f"View_Airlock_{n:02d}", sec, (0, 0, 0))                          # the room itself is a part of its own, to hide once the finished one is loaded
    q = lambda *p, m=PANEL: quad(I, *p, m, mid)                               # noqa: E731
    q(at(0, -W, 0), at(0, W, 0), at(-L, W, 0), at(-L, -W, 0), m=SHADE)
    q(at(0, -W, H), at(0, W, H), at(-L, W, H), at(-L, -W, H))
    for s in (-1, 1):
        q(at(0, s * W, 0), at(-L, s * W, 0), at(-L, s * W, H), at(0, s * W, H))
    for o, half in ((0, D), (-L, .6)):                                          # the two end walls, each with a doorway
        for s in (-1, 1):
            q(at(o, s * half, 0), at(o, s * W, 0), at(o, s * W, H), at(o, s * half, H))
        q(at(o, -half, h1), at(o, half, h1), at(o, half, H), at(o, -half, H))
    for s0, z0, s1, z1 in ((-D, h0, D, h0), (D, h0, D, h1), (D, h1, -D, h1), (-D, h1, -D, h0)):         # from the room through the hull
        a, b = (hull(e * .985, h + (.012 if h == h0 else -.012)) - nrm * .30 for e, h in ((s0, z0), (s1, z1)))
        quad(sec, at(0, s0, 0 if z0 == h0 else z0), at(0, s1, 0 if z1 == h0 else z1), b, a, SHADE, at(.3, 0, 1.1))
    for s in (-1, 1):                                                           # grips within reach all along
        rod(I, at(-.5, s * (W - .1), 1.05), at(-L + .5, s * (W - .1), 1.05) if s > 0 else at(-.9, s * (W - .1), 1.05), .025, HAZARD, 8)
        p = hull(s * (D + .28), .35), hull(s * (D + .28), 2.0)
        grip(small(sec), *p, nrm, .16, .021)
        ring(small(sec), hull(s * (D + .28), .18), nrm, up)
        ring(small(sec), hull(s * (D + .28), 2.17), nrm, up)
        GRABS.append(0)
        mark(f"Grab_{len(GRABS):02d}", (p[0] + p[1]) / 2 + nrm * .16, nrm, sec)
    block(I, frame(at(-L / 2, 0, H - .01), -up, d), 2.6, .35, .05, LIT, .01, .05)
    LAMPS.append((f"Lamp_Airlock_{n:02d}", at(-L / 2, 0, H - .12), sec, 14, .35, 2.6, I[1]))
    block(I, frame(at(-2.2, W - .28, 0), up, d), 1.7, .42, .46, SHADE, .03, .06)                      # a bench to pull boots on
    hinge = hull(0, 1.15)
    K = mover(f"AirlockDoor_{n:02d}", sec, hinge)
    NODES[K[1]].update(out=nrm, along=(w - nrm * w.dot(nrm)).normalized())
    M = frame(hinge - nrm * .26, nrm, up)
    block(K, M, 2.22, 1.56, .24, PALE, .04, .22)
    block(K, M @ Matrix.Translation((0, 0, .20)), 1.96, 1.30, .058, PALE, .008, .14)                       # the pressed field that stiffens it
    block(K, M @ Matrix.Translation((.45, 0, .22)), .56, .56, .055, GUN, .008, .13)
    block(K, M @ Matrix.Translation((.45, 0, .23)), .42, .42, .060, GLASS, .010, .10)
    block(K, M @ Matrix.Translation((-.80, 0, .22)), .16, 1.1, .052, HAZARD, .004, .03)
    d_ = small(K)
    face = lambda x, y, h: M @ Matrix.Translation((x, y, h))                    # noqa: E731
    for k in range(12):
        a = T / 12 * (k + .5)
        e = max(abs(cos(a)), abs(sin(a)))
        r_ = .245 / e if e > .90 else .300
        screw(d_, face(.45 + r_ * cos(a), r_ * sin(a), .275), .010)
    for x in (-1.04, -.52, 0, .52, 1.04):
        for y in (-.715, .715):
            bolt(d_, face(x, y, .24), .014)
    for a, b in (((-1.085, -.70), (-1.085, .70)), ((1.085, -.70), (1.085, .70)), ((-1.0, -.765), (1.0, -.765)), ((-1.0, .765), (1.0, .765))):
        rod(d_, face(*a, .238).translation, face(*b, .238).translation, .012, DARK, 12)                     # the seal
    grip(d_, face(-.22, -.34, .258).translation, face(-.22, .34, .258).translation, nrm, .085)
    L_ = frame(face(-.50, 0, .258).translation, nrm, up.cross(nrm))
    sign(d_, L_, "PULL, THEN SLIDE AFT", .042)
    low = .04 if n > 2 else .08                                                 # the frame stands this far out of the hull
    across = (hull(1, 1) - hull(-1, 1)).normalized()
    for k in range(7):
        for s in (-1, 1):
            bolt(small(sec), frame(hull(s * (D + .075), .10 + .345 * k) + nrm * low, nrm, across), .020, GUN)
    for k in range(5):
        for z in (-.05, 2.355):
            bolt(small(sec), frame(hull(-.6 + .3 * k, z) + nrm * low, nrm, across), .020, GUN)
    right = up.cross(nrm)
    lot = lambda side, z: frame(hull(side * (1 if right.dot(across) > 0 else -1), z), nrm, right)                # noqa: E731
    sign(small(sec), lot(1.62, 1.72), f"AIRLOCK {n}|TWO PEOPLE", .060)
    sign(small(sec), lot(1.62, 1.44), "HOOK ON BEFORE|YOU LET GO", .036)
    E = lot(1.62, 1.02)                                                         # the handle that opens it from outside when nothing else does
    block(small(sec), E @ Matrix.Translation((0, 0, -.02)), .34, .40, .045, GUN, .008, .04)
    block(small(sec), E @ Matrix.Translation((0, 0, .01)), .29, .35, .022, HAZARD, .003, .03)
    grip(small(sec), E @ Vector((-.07, .04, .032)), E @ Vector((.07, .04, .032)), nrm, .07, .014, GUN)
    sign(small(sec), E @ Matrix.Translation((0, -.115, .032)), "RESCUE|PULL AND TURN", .026)
    V_ = lot(1.62, .55)                                                         # air, power and voice for a suit that waits
    block(small(sec), V_ @ Matrix.Translation((0, 0, -.02)), .36, .20, .06, SHADE, .008, .03)
    for x in (-.09, .09):
        rev(small(sec), [(.062, .03), (.062, .058), (.052, .070), (.045, .070), (.045, .050), (0, .050)], V_ @ Matrix.Translation((x, .02, 0)), [BRONZE, BRONZE, BRONZE, DARK, DARK], 24)
    sign(small(sec), V_ @ Matrix.Translation((0, -.068, .040)), "AIR    POWER", .022)
    body(f"Collision_AirlockDoor_{n:02d}", sec, [M @ Vector((x, y, z)) for x in (-1.1, 1.1) for y in (-.78, .78) for z in (0, .25)], K[1])
    K = mover(f"AirlockInnerDoor_{n:02d}", sec, at(-L - .12, 0, 1.15), I[1])
    NODES[K[1]].update(along=w)
    M = frame(at(-L - .20, 0, 1.13), d, up)
    block(K, M, 2.24, 1.34, .12, PALE, .02, .05)
    block(K, M @ Matrix.Translation((.45, 0, -.012)), .5, .34, .144, GLASS, .01, .08)
    body(f"Collision_AirlockInnerDoor_{n:02d}", sec, [M @ Vector((x, y, z)) for x in (-1.12, 1.12) for y in (-.67, .67) for z in (0, .12)], K[1])
    for k, (tag, m) in enumerate((("Safe", AIR), ("Unsafe", VACUUM))):          # green: the air is good. Red: it is not. One of the two shows
        K = mover(f"Airlock_{n:02d}_Light_{tag}", sec, at(-L / 2, 0, H))
        e = (-.35, .35)[k]
        for M in (frame(at(-.01, e, 2.39), -d, up), frame(at(-L + .01, e, 2.39), d, up), frame(hull((-1 if right.dot(across) > 0 else 1) * (D + .52), 1.45 + .22 * k) - nrm * .02, nrm, up)):
            block(K, M, .11, .34, .07, m, .015, .04)
    for k in range(2):
        r = at(-1.5 - 1.2 * k, -W + .42, .04)
        M = frame(at(-1.5 - 1.2 * k, -W, 0), w, up)
        block(I, M @ Matrix.Translation((1.1, 0, 0)), 2.1, .9, .06, SHADE, .01, .05)
        for z in (.5, 1.62):
            rod(I, M @ Vector((z, -.38, .05)), M @ Vector((z, .38, .05)), .03, GUN, 8)
        mark(f"SuitRack_{2 * n - 1 + k:02d}", r, w, sec, I[1])
    mark(f"Airlock_{n:02d}", hull(0, 1.1), nrm, sec)
    mark(f"Interact_Airlock_{n:02d}", at(-.4, W, 1.4), -w, sec, I[1])
    block(I, frame(at(-.4, W, 1.4), -w, up), .34, .26, .05, SHADE, .01, .03)
    block(I, frame(at(-.4, W - .045, 1.43), -w, up), .16, .18, .012, FIELD, .002, .02)
    B = f"Collision_Airlock_{n:02d}_"
    bx = lambda name, o0, o1, s0, s1, z0, z1: body(B + name, sec, [at(o, s, z) for o in (o0, o1) for s in (s0, s1) for z in (z0, z1)])     # noqa: E731
    bx("Floor", -L, .7, -W, W, -.3, 0), bx("Roof", -L, 0, -W, W, H, H + .3)
    bx("Wall_a", -L, 0, -W - .2, -W, 0, H), bx("Wall_b", -L, 0, W, W + .2, 0, H)
    bx("Back_a", -L - .2, -L, -W, -.6, 0, H), bx("Back_b", -L - .2, -L, .6, W, 0, H), bx("Back_c", -L - .2, -L, -.6, .6, h1, H)
    bx("Front_a", 0, .6, -W, -D, 0, H), bx("Front_b", 0, .6, D, W, 0, H), bx("Front_c", 0, .6, -D, D, h1, H)


def radiators():
    """Pale fins standing in a recess, with the drive's heat glowing between them."""
    for a in (60, 120, 240, 300):
        sec = "Works_" + QUAD[int(a // 90)]
        d, t = Vector((cos(rad(a)), 0, sin(rad(a)))), Vector((-sin(rad(a)), 0, cos(rad(a))))
        w = APO * math.tan(rad(21)) - .06
        M = frame(d * (APO - .9), d, (0, 1, 0))
        y0, y1 = 22.45, 52.95
        for lo, hi in ((y0, 37.4), (38.0, y1)):
            m = M @ Matrix.Translation(((lo + hi) / 2, 0, 0))
            block(sec, m @ Matrix.Translation((0, 0, .06)), hi - lo - .16, 2 * w - .16, .14, HEAT, .03, .1)   # its edges end inside the frame
            n = round((hi - lo) / .78)
            for i in range(n + 1):
                y = lo + .1 + (hi - lo - .2) * i / n
                solid(sec, [[d * (APO - .8 + h) + t * s * (w - .15 - c) + Vector((0, y + q, 0)) for s, q in ((-1, -b), (1, -b), (1, b), (-1, b))] for h, b, c in ((0, .11, 0), (.72, .08, 0), (.8, .05, .15))], PALE)
            for s in (-1, 1):
                block(sec, m @ Matrix.Translation((0, s * (w - .12), 0)), hi - lo, .24, 1.02, SHADE, .05, .05)
            for q in (lo, hi):
                block(sec, M @ Matrix.Translation((q, 0, 0)), .24, 2 * w, 1.02, SHADE, .05, .05)
        rod(sec, d * (APO - .35) + t * (w - .4) + Vector((0, 37.7, 0)), d * (APO - .35) - t * (w - .4) + Vector((0, 37.7, 0)), .2, BRONZE, 14)


def nozzle(sec, n, a):
    """A sublight engine on its own thrust frame, far enough out that it clears the coil."""
    d = Vector((cos(rad(a)), 0, sin(rad(a))))
    M = frame(d * 17.6 + Vector((0, 70.6, 0)), (0, 1, 0), d)
    rev(sec, [(3.0, -1.0), (3.3, 1.6), (3.3, 3.4), (2.9, 3.7), (2.6, 4.1)], M, [SHADE, SHADE, SHADE, BRONZE], 48)
    rev(sec, [(2.5, 3.8), (2.9, 5.2), (3.45, 7.4), (3.7, 9.0), (3.62, 9.12), (3.45, 9.0), (3.1, 7.2), (2.5, 5.2), (2.2, 5.0)], M, [PEARL, PEARL, PEARL, BRONZE, BRONZE, DARK, DARK, DARK], 48)
    # the thruster itself: four ring channels, one in the other, at the bottom of a dark well. The light stands in the channels, brightest in the middle
    rev(sec, [(2.2, 5.05), (2.2, 3.95), (0, 3.95)], M, [DARK, GUN], -112)
    for ro, ri, h in ((.60, .46, 4.86), (1.12, .98, 4.78), (1.62, 1.48, 4.70), (2.17, 1.98, 4.62)):
        rev(sec, [(ro, 3.9), (ro, h - .03), (ro - .03, h), (ri + .03, h), (ri, h - .03), (ri, 3.9)], M, [SHADE, BRONZE, BRONZE, BRONZE, SHADE], -112)
    for k in range(12):                                                        # what holds the rings also feeds them
        R_ = M @ Matrix.Rotation(T / 12 * k, 4, "Z")
        solid(sec, [[R_ @ Vector((r, y * w, z)) for y, z in ((-1, 4.30), (1, 4.30), (1, 4.48), (.6, 4.52), (-.6, 4.52), (-1, 4.48))] for r, w in ((.5, .022), (2.1, .045))], GUN)
    L_ = mover(f"EngineLight_{n:02d}", sec, M @ Vector((0, 0, 3.98)))
    rev(L_, [(.40, 3.98), (.40, 4.16), (.30, 4.24), (0, 4.28)], M, CORE_LIGHT, -48)
    for ro, ri, h, m in ((.94, .64, 4.20, ENGINE), (1.44, 1.16, 4.15, FIELD), (1.94, 1.66, 4.10, RIM_LIGHT)):
        rev(L_, [(ro, 3.98), (ro, h - .05), (ro - .05, h), (ri + .05, h), (ri, h - .05), (ri, 3.98)], M, m, -112)
    for k in range(12):
        t = T / 12 * k
        solid(sec, [[M @ (Matrix.Rotation(t, 4, "Z") @ Vector((r, y, h))) for r, h in ((2.75, 4.3), (3.3, 4.3), (3.6, 7.0), (3.4, 7.3), (2.95, 5.4))] for y in (-.09, .09)], BRONZE)
    for k in range(72):                                                        # the channels that cool the bell stand out as ribs inside it
        R_ = M @ Matrix.Rotation(T / 72 * k, 4, "Z")
        solid(sec, [[R_ @ Vector((r - q, y, h)) for y, q in ((-.035, -.02), (-.020, .030), (.020, .030), (.035, -.02))] for r, h in ((2.56, 5.38), (3.1, 7.2), (3.40, 8.72))], GUN)
    torus(sec, M @ Matrix.Translation((0, 0, 6.3)), 3.25, .05, GUN, 96, 8)                            # the line that cools the bell, held by clamps
    rev(sec, [(3.60, 8.45), (3.80, 8.45), (3.80, 8.60), (3.60, 8.60), (3.60, 8.45)], M, GUN, 96)
    d_ = small(sec)
    for k in range(36):
        t = Matrix.Rotation(T / 36 * (k + .5), 4, "Z")
        bolt(d_, M @ t @ Matrix.Translation((3.735, 0, 8.60)), .024)
        if k % 3 == 0:
            block(d_, M @ t @ Matrix.Translation((3.20, 0, 6.3)) @ Matrix.Rotation(rad(90), 4, "Y"), .16, .10, .13, SHADE, .008, .02)
    for k in range(3):
        o = (M.to_3x3() @ (Matrix.Rotation(T / 3 * k, 3, "Z") @ Vector((1, 0, 0)))).normalized()
        sign(d_, frame(M @ Vector((0, 0, 2.5)) + o * 3.3, o, upright(Vector(), o).to_3x3() @ Vector((1, 0, 0)) if abs(o.z) < .9 else (0, 1, 0)), "HOT SURFACE|DO NOT TOUCH", .085)
    mark(f"Main_{n:02d}", M @ Vector((0, 0, 9.1)), (0, 1, 0), sec)


def coil():
    """The drive that this ship has always had: a lit column held by bronze hoops, on six rails."""
    ax = frame((0, 0, 0), (0, 1, 0))
    n = 8
    pitch = (COIL1 - COIL0) / n
    rev(CORE, [(13.6, 76.0), (13.9, 76.4), (13.9, 77.3), (13.4, 77.6), (6.0, 77.6)], ax, [SHADE, BRONZE, BRONZE, SHADE], 72)
    for k in range(n):
        y = COIL0 + pitch * (k + .5)
        sec = f"Coil_{k // 2 + 1}"
        y0, y1 = COIL0 + pitch * k + .03, COIL0 + pitch * (k + 1) - .03
        rev(mover(f"FTLCore_{k + 1:02d}", sec, (0, y, 0)), [(0, y0), (5.6, y0), (5.6, y1), (0, y1)], ax, [DARK, FIELD, DARK], 48)
        rev(sec, [(8.0, y - 1.3), (8.4, y - 1.55), (11.5, y - 1.55), (12.1, y - 1.25), (12.2, y - .55), (11.7, y - .4), (11.7, y + .4), (12.2, y + .55), (12.1, y + 1.25), (11.5, y + 1.55), (8.4, y + 1.55), (8.0, y + 1.3), (7.6, y + .9), (7.6, y - .9), (8.0, y - 1.3)], ax,
            [BRONZE] * 4 + [DARK, DARK, DARK] + [BRONZE] * 5 + [DARK, BRONZE], 72)
        for a in RIBS:
            d, t = Vector((cos(rad(a)), 0, sin(rad(a)))), Vector((-sin(rad(a)), 0, cos(rad(a))))
            solid(sec, [[d * r + t * w + Vector((0, yy, 0)) for r, w in ((11.9, -.8), (12.9, -.8), (13.3, -.45), (13.3, .45), (12.9, .8), (11.9, .8))] for yy in (y0, y1)], PEARL)
            rod(sec, d * 5.4 + Vector((0, y, 0)), d * 7.9 + Vector((0, y, 0)), .3, PALE, 12)         # holds the hoop on the column
            block(sec, frame(d * 13.25 + Vector((0, y, 0)), d, (0, 1, 0)), 1.9, 1.3, .25, SHADE, .06, .15)
    end = "Coil_4"
    y = COIL1
    rev(end, [(5.4, y), (13.5, y), (13.9, y + .4), (13.9, y + 1.5), (13.3, y + 2.1), (10.4, y + 2.1), (9.9, y + 1.7), (9.9, y + .6), (5.4, y + .6)], ax, [SHADE, SHADE, BRONZE, SHADE, PEARL, SHADE, DARK, DARK], 72)
    rev(end, [(5.6, y + .5), (5.6, y + 1.6), (5.0, y + 2.2), (3.6, y + 2.5), (3.4, y + 2.5), (3.2, y + 1.9), (0, y + 1.7)], ax, [PEARL, PEARL, PEARL, BRONZE, DARK, FIELD], 48)
    for a in RIBS:
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        rod(end, d * 5.2 + Vector((0, y + 1.3, 0)), d * 10.2 + Vector((0, y + 1.3, 0)), .5, BRONZE, 16)
    for a in (90, 270):
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        node_light(end, d * 13.7 + Vector((0, y + .95, 0)), d)
    for a in (0, 180):
        lamp(end, Vector((11.9 * cos(rad(a)), y + 2.1, 0)), (0, 1, 0), WHITE)
    for a in (80, 260):                                                         # two that flash, above and below: here is a ship
        p, q, r = (on_block(a + i, 66 + j) for i, j in ((0, 0), (1, 0), (0, 1)))
        out = (q - p).cross(r - p).normalized()
        lamp(block_part(a, 66), p, out if out.dot(p - Vector((0, 66, 0))) > 0 else -out, WHITE, (.15, 1.35))
    mark("FTL_01", (0, COIL1 + 2.6, 0), (0, 1, 0), end)


# ---------------------------------------------------------------- the sphere's fittings
def boats():
    """Lifeboats: 24 behind the sphere, between the ribs, where no petal ever covers them, and 4 for the watch aft."""
    n = 0
    spots = []
    for a in BAYS:
        for th, ds in ((129, (-11.5, 11.5)), (139.5, (-10.5, 10.5))):
            spots += [(a + x, th) for x in ds]
    for a, th in spots:
        d = Vector((sin(rad(th)) * cos(rad(a)), -cos(rad(th)), sin(rad(th)) * sin(rad(a))))
        p = C + d * R
        n += 1
        hatch(homes(math.degrees(math.atan2(p.x, -(p.y - CY))), p.z), n, p, d)
    for s in (1, -1):
        for y in (50.5, 56.5):
            n += 1
            hatch(CORE, n, Vector((s * APO, y, 0)), Vector((s, 0, 0)))


def hatch(sec, n, p, d):
    M = frame(p, d, (0, 1, 0))
    rev(sec, [(1.85, -.2), (1.85, .1), (1.7, .2), (1.5, .2), (1.46, .08)], M, [BRONZE, BRONZE, BRONZE, DARK], 36)
    rev(sec, [(1.46, .02), (1.4, .16), (.9, .24), (0, .27)], M, [PALE, PALE, PALE], 36)
    block(sec, M @ Matrix.Translation((0, 0, .15)), 2.0, .34, .14, BLUE, .03, .1)
    mark(f"Escape_{n:02d}", M @ Vector((0, 0, .4)), d, sec)


def locks():
    """Four airlocks: two beside the engine room, two beside the petal hinges."""
    for n, s in ((1, 1), (2, -1)):
        airlock(n, CORE, lambda side, z, s=s: Vector((s * APO, 45.4 + side, z - 1.0)), (s * 21.2, 45.4, -1.0), (s, 0, 0))
    for n, s in ((3, 1), (4, -1)):
        a = s * LOCK_PSI
        airlock(n, CORE, lambda side, z, a=a, s=s: on_ball(a + s * side / R * 57.2958, level(z - 1.0)), (s * 30.85, -64.0, -1.0), (s, 0, 0))
    for s in (1, -1):
        n = 1 if s > 0 else 2
        flank = lambda y, z, s=s: (Vector((s * APO, y, z)), (s, 0, 0))          # noqa: E731
        sph = lambda p, z, s=s: (on_ball(s * p, level(z)), on_ball(s * p, level(z)) - C)         # noqa: E731
        rail(CORE, [flank(43.05, -1.4 + 1.3 * i) for i in range(6)] + [flank(43.05 - 1.3 * i, 5.2) for i in range(1, 3)], n)                    # to the hangar's crane
        rail(CORE, [flank(48.6 + 1.5 * i, 2.9) for i in range(13)], n)                                                                       # aft, past the lifeboats
        rail(CORE, [(on_block((0 if s > 0 else 180), 67.9 + 1.4 * i), (s * .8, .6, 0)) for i in range(5)], n)                                 # down the shoulder to the drive
        rail(CORE, [sph(104.2, -1.6 + 1.46 * i) for i in range(10)], n + 2)                                                                    # up to the roof of the core
        rail(CORE, [sph(104.2 - 2.9 * i, 11.55) for i in range(1, 25)], n + 2)                                                                 # forward to the crown
        rail(CORE, [sph(111 + 2.6 * i, -2.0) for i in range(18)], n + 2)                                                                      # back to the spine


def routes():
    """The rails that tie it together: from every airlock to the docking ports, hangars, weapons, launchers and antennas. Laid by rays, so they follow
    whatever lies there and keep off glass and machinery."""
    def round_axis(path, s, move):
        """Rays toward the ship's axis. path: (angle, y) corners, the angle counted from the flank upward; a post every 1.4 m."""
        def rays(shift):
            out = []
            for (a0, y0), (a1, y1) in zip(path, path[1:]):
                a0, a1, y0, y1 = (a0 + shift, a1 + shift, y0, y1) if move == "a" else (a0, a1, y0 + shift, y1 + shift)
                far = 24 if y0 > 0 else 31
                n = max(1, round(math.hypot(rad(a1 - a0) * far, y1 - y0) / 1.4))
                for i in range(n + (path[-1] == (a1 - (shift if move == "a" else 0), y1 - (0 if move == "a" else shift)))):
                    a, y = a0 + (a1 - a0) * i / n, y0 + (y1 - y0) * i / n
                    d = Vector((s * cos(rad(a)), 0, sin(rad(a))))
                    out.append((d * 60 + Vector((0, y, 0)), -d))
            return out
        return rays

    def bow(path):
        """Rays from ahead onto the round bow. path: (x, z) corners."""
        def rays(shift):
            out = []
            for (x0, z0), (x1, z1) in zip(path, path[1:]):
                n = max(1, round(math.hypot(x1 - x0, z1 - z0) / 1.3))
                for i in range(n + ((x1, z1) == path[-1])):
                    out.append((Vector((x0 + (x1 - x0) * i / n, -160, z0 + (z1 - z0) * i / n + shift)), Vector((0, 1, 0))))
            return out
        return rays

    def pole(a):
        """Rays onto the back of the sphere, down to where it gathers into the spine."""
        return lambda q: [(C + d * 60, -d) for t in np.arange(66, 23, -2.45) for d in (Vector((math.sin(rad(t)) * cos(rad(a + q)), cos(rad(t)), math.sin(rad(t)) * sin(rad(a + q)))),)]
    ring_ = [Vector((cos(rad(a + 7.5)), 0, sin(rad(a + 7.5)))) for a in range(0, 360, 15)]
    for k in range(6):                                                          # round the collar behind the sphere, from rib to rib
        rail(CORE, [(d * 9.59 + Vector((0, -37.05, 0)), d) for d in (ring_[4 * k - 1], ring_[4 * k])])
    for d in (ring_[0], ring_[11]):
        rail(CORE, [(d * 9.84 + Vector((0, -42.0, 0)), d * .62 + Vector((0, .78, 0))), (d * 9.59 + Vector((0, -37.45, 0)), d)])
    for a in RIBS:                                                              # along the rails of the spine, clear of the frames' sleeves
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        rail(CORE, [(d * (RAIL + .612) + Vector((0, y, 0)), d)
                    for y in (-34, -32.6, -31.2, -27.9, -26.5, -25.1, -23.7, -22.5, *(-19.5 + 1.43 * i for i in range(13)), .5, 1.9, 3.3, 4.7, 9.0, 10.4)])
    near, wide = [0, .3, -.3, .6, -.6, .9, -.9, 1.2, -1.2], [q / 2 for k in range(0, 13) for q in (k, -k)]
    for s in (1, -1):
        n = 1 if s > 0 else 2
        route(n + 2, pole(8 if s > 0 else 172), wide)
        route(n, round_axis([(20, 13.5), (20, 21.5)], s, "a"), wide)
        for up in (1, -1):                       # round the block: past the beam turret at the corner, then to the launcher above or below
            route(n, round_axis([(up * (9 if up > 0 else 3), 53.4), (up * 84, 53.4)], s, "y"), near)
            route(n, round_axis([(up * 84, 52), (up * 84, 24)], s, "a"), wide)
            route(n, round_axis([(up * 15, 42), (up * 22, 42), (up * 22, 20)], s, "y"), near)                  # along the hangar mouth
        for up in (1, -1):
            psi = lambda p: -73.8 - 31 * cos(rad(p))                            # noqa: E731
            if up < 0:                           # down from the airlock, then forward under the sphere
                route(n + 2, lambda q, s=s: [(C + (on_ball(s * (104.2 + q), level(-2 - 1.42 * i)) - C) * 2, C - on_ball(s * (104.2 + q), level(-2 - 1.42 * i))) for i in range(7)], wide)
                route(n + 2, lambda q, s=s: [(C + (on_ball(s * (104.2 - 2.6 * i), level(-10.75 + q)) - C) * 2, C - on_ball(s * (104.2 - 2.6 * i), level(-10.75 + q))) for i in range(28)], near)
            route(n + 2, lambda q, s=s, up=up: [(C + (on_ball(s * (34 - 2.6 * i), level(up * 11.55 + q)) - C) * 2, C - on_ball(s * (34 - 2.6 * i), level(up * 11.55 + q))) for i in range(5)], near)
            del psi
            route(n + 2, round_axis([(up * 52, -103.5), (up * 52, -111.5)], s, "a"), wide)                    # over the crown's wall
            route(n + 2, bow([(s * 8.3, up * 9.8), (s * 3.5, up * 11.8)]), near)                               # to the docking port
            route(n + 2, bow([(s * 8.6, up * 9.6), (s * 12.2, up * 3.6)]), near)                               # past the bow turret to the instruments
            route(n + 2, lambda q, s=s, up=up: [(C + (on_ball(s * (80 + q), up * e) - C) * 2, C - on_ball(s * (80 + q), up * e)) for e in np.arange(22, 71, 2.45)], wide)          # to the antennas and cranes on the crown of the sphere


# ---------------------------------------------------------------- everything as one thing to shoot rays at
def place(node, is_open=True):
    """Where a moving part is: with the petals as they rest, or closed as they were built."""
    o = NODES[node]
    at, q = o["rest"] if is_open else (o["pivot"], Quaternion())
    M = Matrix.Translation(at) @ q.to_matrix().to_4x4() @ Matrix.Translation(-o["pivot"])
    return place(o["parent"], is_open) @ M if o["parent"] else M


def tree(is_open, skip=()):
    V, F = [], []
    for (sec, node), g in GEO.items():
        if node in skip or node.startswith(("BayField", "Inside")):
            continue
        n, v = len(V), g[0]
        if node in NODES:
            M = place(node, is_open)
            v = [M @ Vector(p) for p in v]
        V += v
        F += [[i + n for i in q] for q in g[1]]
    return BVHTree.FromPolygons([tuple(p) for p in V], F)


def cone(axis, half, n):
    M = frame((0, 0, 0), axis).to_3x3()
    out = []
    for i in range(n):
        z = 1 - (1 - cos(rad(half))) * (i + .5) / n
        r = math.sqrt(1 - z * z)
        out.append(M @ Vector((r * cos(i * 2.399963), r * sin(i * 2.399963), z)))
    return out


def petals_at(deg):
    """Sets where the petals and their rams rest."""
    for k in range(6):
        P, K, D = (f"{n}_{k + 1:02d}" for n in ("Petal", "PetalRam", "PetalRod"))
        at, A, B0 = NODES[P]["pivot"], NODES[K]["pivot"], NODES[D]["pivot"]
        turn = Quaternion((-sin(rad(RIBS[k])), 0, cos(rad(RIBS[k]))), rad(deg))
        B1 = at + turn @ (B0 - at)
        swing = (B0 - A).rotation_difference(B1 - A)
        NODES[P]["rest"], NODES[K]["rest"], NODES[D]["rest"] = (at, turn), (A, swing), (B1, swing)


def build():
    for k in range(6):
        petal(k)
    crown()
    spine()
    for k in range(6):
        tank(k)
    engineering()
    coil()
    petals_at(SPREAD)
    sky, shut = tree(True), tree(False)
    petals_at(OPEN)

    def view(p):                                 # open sky ahead while the petals are spread, and armor in front once they close
        d = (p - C).normalized()
        h = sky.ray_cast(p + d * .1, d, 400)
        near = 999 if h[0] is None else h[3]
        return near > 12 and shut.ray_cast(p + d * .1, d, 90)[0] is not None and sum(sky.ray_cast(p + d * .1, v, 400)[0] is None for v in cone(d, 55, 24)) / 24 >= .5
    cabins(view)
    sphere()
    rooms()
    boats()
    locks()
    routes()
    lay_rails()
    paint()
    bodies()


def paint():
    """Paint lies only where there is metal: a letter that crosses a joint breaks off at its edge."""
    for key, (v, f, m, uv, t) in GEO.items():
        ink = {i for i, a in enumerate(m) if a in (INK, WHITE_INK)}
        if not ink:
            continue
        rest = BVHTree.FromPolygons(v, [q for i, q in enumerate(f) if i not in ink])
        gone = set()
        for i in ink:
            p = [Vector(v[k]) for k in f[i]]
            mid, n = sum(p, Vector()) / len(p), (p[1] - p[0]).cross(p[2] - p[0])
            if n.length > 1e-9 and rest.ray_cast(mid + n.normalized() * .002, -n.normalized(), .09)[0] is None:
                gone.add(i)
        for a in (f, m, uv):
            a[:] = [x for i, x in enumerate(a) if i not in gone]


# ---------------------------------------------------------------- collision: convex bodies, grouped by section
def bodies():
    count = defaultdict(int)

    def put(sec, pts, parent=None):
        n = count[sec]
        count[sec] += 1
        body(f"Collision_{ID[sec][:10]}_{'z' * (n // 26) + chr(97 + n % 26)}", sec, pts, parent)
    ring = lambda r, y, n=20: [Vector((r * cos(T * i / n), y, r * sin(T * i / n))) for i in range(n)]       # noqa: E731

    def disc(z, keep=lambda p: True):
        r = math.sqrt(R * R - z * z)
        return [p for p in (C + Vector((r * cos(T * i / 32), r * sin(T * i / 32), z)) for i in range(32)) if keep(p)]
    put(CORE, disc(-13.8) + disc(-7.5) + disc(-1.3))
    put(CORE, disc(1.8) + disc(7) + disc(12.2))
    for s in (-1, 1):                            # the middle of the sphere, around the two airlocks
        edge = -62.3 if s > 0 else -65.7
        x = math.sqrt(R * R - (edge - CY) ** 2) - .1
        put(CORE, [p for z in (-1.3, 1.8) for p in disc(z, lambda p: (p.y - edge) * s > 0) + [Vector((x, edge, z)), Vector((-x, edge, z))]])
    put(CORE, [(x, y, z) for x in (-26.5, 26.5) for y in (-65.7, -62.3) for z in (-1.3, 1.8)])
    def bow(x0, x1, z0, z1, back, front=None):                                  # a piece of the crown between these limits, out to the dome or to a flat front
        P = []
        for x in np.linspace(x0, x1, 7):
            for z in np.linspace(z0, z1, 7):
                k = min(1, 13.99 / max(math.hypot(x, z), 1e-6))
                if min(x0, x1) - .01 <= x * k <= max(x0, x1) + .01 and min(z0, z1) - .01 <= z * k <= max(z0, z1) + .01:
                    P += [(x * k, y, z * k) for y in (back, front or dome(math.hypot(x, z) * k))]
        put(CORE, P)
    for z0, a, b in ((HIGH, PORT_Z - 1.03, PORT_Z + 1.03), (LOW, -PORT_Z + 1.03, -PORT_Z - 1.03)):        # round the two ways in to the ports, their lobbies and the bridge
        e = math.copysign(14, z0)
        for s in (-1, 1):
            bow(s * 1.03, s * 14, z0, e, -111.5), bow(s * 3.1, s * 14, z0, e, -102.2, -111.5)
        bow(-1.03, 1.03, z0, a, -111.5), bow(-1.03, 1.03, b, e, -111.5)
        low_, high_ = (8.1, 10.9) if z0 > 0 else (-7.9, -10.7)                   # the lobby's floor and ceiling
        bow(-3.1, 3.1, z0, low_, -102.2, -111.5), bow(-3.1, 3.1, high_, e, -102.2, -111.5)
    for s in (-1, 1):
        bow(s * 7.6, s * 14, LOW, HIGH, -102.2, -111.5)
    L = [Vector((*hit(outline_at(g), t), z)) for t in range(-85, 86, 17) for g in (.05, .30) for z in (LOW, HIGH)]          # the bridge's glass
    for i in range(0, len(L) - 4, 4):
        put(CORE, L[i:i + 8])
    put(CORE, ring(10.1, -43) + ring(9.6, -36))
    put(CORE, ring(WALK_R + .3, -36) + ring(WALK_R + .3, 13.4))
    for a, b in LOOKOUTS:
        put(CORE, [(x, y, z) for x in (-LOOK_X, LOOK_X) for y in (a - .35, b + .35) for z in (-1.3, 1.9)])
    for a in RIBS:
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        put(CORE, [d * RAIL + Vector((x, y, z)) for x in (-.55, .55) for z in (-.55, .55) for y in (-36, 14)])
    box = lambda sec, x0, x1, y0, y1, z0, z1: put(sec, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])      # noqa: E731
    Z = APO * math.tan(rad(21))
    box(CORE, -1.3, 1.3, 14, 41.4, -Z, Z)
    for s, sec in ((1, CORE), (-1, "Hangar_Starboard")):
        for z0, z1 in ((4.5, Z), (-Z, -4.7)):
            put(sec, [(s * x, y, z) for x, y in ((1.3, 20.4), (APO, 20.4), (1.3, 41.5), (APO, 41.5)) for z in (z0, z1)])
        put(sec, [(s * x, y, z) for x, y, h in ((1.3, 14, 4.4), (11, 14, 4.4), (1.3, 16.6, 6.5), (15.5, 16.6, 6.5), (21.6, 20.6, Z), (21.9, 20.9, Z)) for z in (-h, h)])
    box(CORE, -APO, APO, 41.5, 43.7, -Z, Z), box(CORE, -APO, APO, 47.1, 67.4, -Z, Z)
    box(CORE, -APO, APO, 43.7, 47.1, -Z, -1.3), box(CORE, -APO, APO, 43.7, 47.1, 1.8, Z), box(CORE, -16.9, 16.9, 43.7, 47.1, -1.3, 1.8)
    put(CORE, [on_block(a, y) for y in (67.4, 76.4) for a in (-21, 0, 21, 159, 180, 201)])
    for q, sec in enumerate("Works_" + x for x in QUAD):
        for y0, y1 in ((13.6, 20.4), (20.4, 67.4), (67.4, 76.4)):
            a = [90 * q + t for t in ((21, 30, 39, 50, 60, 70, 81, 90) if q in (0, 2) else (0, 9, 20, 30, 40, 51, 60, 69))]
            P = [on_block(t, y) for y in (y0, y1) for t in a]
            put(sec, P + [Vector((0, y, min((abs(p.z) for p in P if abs(p.y - y) < .01)) * (1 if q < 2 else -1))) for y in (y0, y1)])
    for q, a in enumerate((60, 120, 240, 300)):
        d = Vector((cos(rad(a)) * 17.6, 0, sin(rad(a)) * 17.6))
        put("Engine_" + QUAD[q], [p + d for r, y in ((3.3, 69.6), (3.3, 74.5), (3.7, 79.7)) for p in ring(r, y, 14)])
    pitch = (COIL1 - COIL0) / 4
    for k in range(4):
        put(f"Coil_{k + 1}", ring(13.4, COIL0 + pitch * k, 24) + ring(13.4, COIL0 + pitch * (k + 1) + (2.1 if k == 3 else 0), 24))
    for k in range(6):
        d = Vector((cos(rad(BAYS[k])), 0, sin(rad(BAYS[k])))) * TANK_AT
        h = TANK_L / 2
        put("Tank_" + TANK_NAMES[k], [p + d for r, y in ((1.2, -h), (5.8, -h + 2), (9.4, -h + 6), (9.4, h - 6), (5.8, h - 2), (1.2, h)) for p in ring(r, TANK_Y + y, 16)])
        sec, ang = "Petal_" + PETAL_NAMES[k], RIBS[k]
        for t0, t1 in zip((TH0, 46, 70, 92), (46, 70, 92, TH1)):                # the armor in twelve pieces, close to its curve
            for u0, u1 in ((-1, -.34), (-.34, .34), (.34, 1)):
                P = []
                for r in (PET_IN - .2, PET_OUT + .3):
                    for u in (u0, (u0 + u1) / 2, u1):
                        for th in (t0, (t0 + t1) / 2, t1):
                            b = rad(ang + u * half_width(th))
                            P.append(C + Vector((r * sin(rad(th)) * cos(b), -r * cos(rad(th)), r * sin(rad(th)) * sin(b))))
                put(sec, P, f"Petal_{k + 1:02d}")
        for t0, t1 in ((125.5, 140), (140, 155), (155, 169.5)):
            put(sec, [tri(ang, -r * cos(rad(th)), r * sin(rad(th)), t) for th in (t0, (t0 + t1) / 2, t1) for r in (35.2, 39.2) for t in (-1.7, 1.7)])
    for q in range(4):
        for e in (0, 1):
            sec = f"Homes_{QUAD[q]}{('Fore', 'Aft')[e]}"
            sz, sx, sy = (1 if q < 2 else -1), (1 if q in (0, 3) else -1), (1 if e else -1)
            P = []
            for z in ((12.2, 19, 25.5, 30.5) if sz > 0 else (13.8, 19, 25.5, 30.5)):
                r = math.sqrt(R * R - z * z)
                P += [C + Vector((sx * r * sin(T / 4 * i / 5), sy * r * cos(T / 4 * i / 5), sz * z)) for i in range(6)] + [C + Vector((0, 0, sz * z))]
            put(sec, P + [C + Vector((0, 0, sz * R))])
    for n, z in ((1, -PORT_Z), (2, PORT_Z)):
        ring_ = lambda r, i, y: (r * cos(T * i / 16), y, z + r * sin(T * i / 16))           # noqa: E731,B023
        for q, letter in enumerate("abcdefgh"):                                 # round an opening that people walk through
            body(f"Collision_PortReach_{n:02d}_{letter}", CORE, [ring_(r, 2 * q + i, y) for r in (.98, 2.5) for i in (0, 1, 2) for y in (PORT_FACE, PORT_FACE + 4.4)], f"PortReach_{n:02d}")
            if letter != "g":
                body(f"Collision_PortGangway_{n:02d}_{letter}", CORE, [ring_(r, 2 * q + i, y) for r in (.84, 1.0) for i in (0, 1, 2) for y in (PORT_FACE + .4, PORT_FACE + 5.05)], f"PortGangway_{n:02d}")
        body(f"Collision_PortGangway_{n:02d}_Floor", CORE, [(x, y, z - h) for x in (-.56, .56) for h in (.71, .9) for y in (PORT_FACE + .4, PORT_FACE + 5.05)], f"PortGangway_{n:02d}")
        for part, h in (("Floor", (-.95, -.74)), ("Roof", (.76, .95))):          # the narrow ring of the small port, over whose lip people step
            body(f"Collision_PortReach_{n:02d}_{part}", CORE, [(x, y, z + h_) for x in (-.5, .5) for h_ in h for y in (PORT_FACE, PORT_FACE + .5)], f"PortReach_{n:02d}")
        for side, s in (("Left", 1), ("Right", -1)):
            out_ = 1 if z > 0 else -1
            P = []
            for r in (5.0, 9.3, 12.85):
                for a in (0, 11, 21):
                    p = Vector((s * r * sin(rad(a)), dome(r), out_ * r * cos(rad(a))))
                    P += [p + normal(p) * h for h in (.62, 1.15)]
            body(f"Collision_PortCover_{n:02d}_{side}", CORE, P, f"PortCover_{n:02d}_{side}")
        body(f"Collision_PortHatch_{n:02d}", CORE, [(x, y, z + h) for x in (-.55, .55) for h in (-.55, .55) for y in (PORT_FACE + .1, PORT_FACE + .32)], f"PortHatch_{n:02d}")


# ---------------------------------------------------------------- materials, from tools/materials.py and hull_pictures.py
def field_picture():
    """The force field across a hangar: nearly clear, brighter toward the frame that carries it."""
    h, w = 256, 512
    gy, gx = np.meshgrid(np.linspace(0, 1, h), np.linspace(0, 1, w), indexing="ij")
    edge = np.minimum(np.minimum(gx, 1 - gx) * 18, np.minimum(gy, 1 - gy) * 9)
    veil, wisps = currents(h, w, 11, 7, 1)
    return energy("force_field", .012 + .018 * veil + .05 * wisps + .55 * np.exp(-edge / .13))


def energy(name, alpha):
    a = np.clip(alpha, 0, 1)
    px = np.empty((*a.shape, 4), np.float32)
    for c, (low, high) in enumerate(((.04, .62), (.24, .86), (.95, 1.0))):
        px[..., c] = low + (high - low) * a ** 1.4
    px[..., 3] = a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    return img


def noise(h, w, scale, seed, stretch=1.0):
    """Seamless noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy * stretch, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.25, 0)
    n = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w)))).real
    return (n - n.mean()) / n.std()


def currents(h, w, seed, scale, stretch):
    """Drifting veils with fine bright filaments, seamless in both directions."""
    wy, wx = noise(h, w, 3, seed), noise(h, w, 3, seed + 1)
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    iy, ix = (iy + wy * h * .025).astype(int) % h, (ix + wx * w * .025).astype(int) % w
    a, b = noise(h, w, scale, seed + 2, stretch)[iy, ix], noise(h, w, scale * 2.2, seed + 3, stretch)[iy, ix]
    veil = np.clip(noise(h, w, 4, seed + 4, stretch) * .5 + .45, 0, 1)
    return veil, np.exp(-(a / .10) ** 2) * veil + .5 * np.exp(-(b / .10) ** 2) * veil ** 2


TILE = {}


def glowing(m, img, strength, alpha):
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    if alpha:
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
        m.surface_render_method = "BLENDED"


def materials(out):
    """The paint. Its pictures lie beside this script (hull_pictures.py, window_views.py), or already in the folder that the ship goes to."""
    import materials as sets
    pictures = out if os.path.exists(f"{out}/cabins.jpg") else os.path.dirname(os.path.abspath(__file__))
    out = []
    for name, (pic, color, metal, rough, *more) in MATS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        new, link = nt.nodes.new, nt.links.new
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
        glow = more[0] if more else 0
        if glow and pic is None:
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
            b.inputs["Base Color"].default_value = (*[c * .2 for c in color], 1)
        if len(more) > 1 and pic is None:
            b.inputs["Alpha"].default_value = more[1]
            m.surface_render_method = "BLENDED"
        if pic == "force_field":
            glowing(m, field_picture(), glow, True)
        elif pic == "cabins":
            img = bpy.data.images.load(f"{pictures}/cabins.jpg", check_existing=True)
            if glow:
                glowing(m, img, glow, False)
                b.inputs["Base Color"].default_value = (0, 0, 0, 1)
                nt.links.remove(b.inputs["Base Color"].links[0])
            else:
                t, x = new("ShaderNodeTexImage"), new("ShaderNodeMix")
                t.image, x.data_type, x.blend_type = img, "RGBA", "MULTIPLY"
                x.inputs["Factor"].default_value, x.inputs[7].default_value = 1, (*color, 1)
                link(t.outputs["Color"], x.inputs[6]), link(x.outputs[2], b.inputs["Base Color"])
        elif pic in ("hull", "coat"):                                           # one fine tile for a cell of plate, and one for paint without joints
            def picture(kind, space, times=1):
                t = new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(f"{pictures}/{kind}.jpg", check_existing=True)
                t.image.colorspace_settings.name = space
                if times != 1:
                    at, by = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
                    at.uv_map, by.vector_type = "UVMap", "POINT"
                    by.inputs["Scale"].default_value = (times, times, times)
                    link(at.outputs["UV"], by.inputs["Vector"]), link(by.outputs["Vector"], t.inputs["Vector"])
                return t.outputs["Color"]
            times = 4 if pic == "hull" else 1
            if pic == "hull":
                x = new("ShaderNodeMix")
                x.data_type, x.blend_type = "RGBA", "MULTIPLY"
                x.inputs["Factor"].default_value, x.inputs[7].default_value = 1, (*color, 1)
                link(picture("hull_color", "sRGB"), x.inputs[6])
                link(x.outputs[2], b.inputs["Base Color"])
            else:
                TILE[MATNAMES.index(name)] = .6
            s, k = new("ShaderNodeSeparateColor"), new("ShaderNodeMath")
            k.operation = "MULTIPLY"
            k.inputs[1].default_value = min(1, rough / .48)
            link(picture(f"{pic}_fine_orm", "Non-Color", times), s.inputs[0])
            link(s.outputs["Green"], k.inputs[0])
            link(k.outputs[0], b.inputs["Roughness"])
            n = new("ShaderNodeNormalMap")
            link(picture(f"{pic}_fine_normal", "Non-Color", times), n.inputs["Color"])
            link(n.outputs["Normal"], b.inputs["Normal"])
        elif pic:
            sets.dress(m, pic, color, rough, metal)
            TILE[MATNAMES.index(name)] = sets.tile(pic)
        if pic not in (None, "force_field") and not glow or pic is None and name.startswith("Stencil"):
            a, x = new("ShaderNodeVertexColor"), new("ShaderNodeMix")           # each plate's own tone, and soot where the ship was hit
            a.layer_name = "Tone"
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            x.inputs["Factor"].default_value = 1
            link(a.outputs["Color"], x.inputs[7])
            old = b.inputs["Base Color"].links
            if old:
                link(old[0].from_socket, x.inputs[6])
            else:
                x.inputs[6].default_value = (*color, 1)
            link(x.outputs[2], b.inputs["Base Color"])
        m["glow"] = bool(glow)
        out.append(m)
    return out


# ---------------------------------------------------------------- Blender objects
def mesh_of(name, parts, mats, origin=Vector(), sharp=32):
    """One mesh out of (points, faces, materials, picture places, tones), with a picture place for every corner."""
    V, F, M, UV, TO = [], [], [], [], []
    for v, f, m, uv, t in parts:
        n = len(V)
        V += v
        F += [[i + n for i in q] for q in f]
        M += m
        UV += uv
        TO += t
    me = bpy.data.meshes.new(name)
    P = np.array(V, float).reshape(-1, 3)
    me.from_pydata((P - np.array(origin)).tolist(), [], F)
    used = sorted(set(M))
    for i in used:
        me.materials.append(mats[i])
    M = np.array(M)
    me.polygons.foreach_set("material_index", np.searchsorted(used, M).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.update()
    size = np.array([len(q) for q in F])
    loops = np.array([i for q in F for i in q])
    face = np.repeat(np.arange(len(F)), size)
    N = np.zeros(len(F) * 3)
    me.polygons.foreach_get("normal", N)
    ax = np.abs(N.reshape(-1, 3)).argmax(1)[face]
    p = P[loops]
    u = np.where(ax == 0, p[:, 1], p[:, 0])
    w = np.where(ax == 2, p[:, 1], p[:, 2])
    scale = np.array([TILE.get(i, 1.0) for i in range(len(MATS))])[M][face]
    uv = np.stack([u, w], 1) / scale[:, None]
    have = np.array([q is not None for q in UV])[face]
    if have.any():
        uv[have] = np.array([c for q in UV if q is not None for c in q], float)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    tone = np.array(TO, np.float32)
    col = me.color_attributes.new("Tone", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", np.stack([tone, tone, tone, np.ones_like(tone)], 1).ravel())
    me.color_attributes.active_color_index = me.color_attributes.render_color_index = 0
    me.set_sharp_from_angle(angle=rad(sharp))
    return me


def split(g):
    """A part's own surfaces, and apart from them the ones that shine, so that they can go dark."""
    v, f, m, uv, t = g
    out = []
    for glow in (False, True):
        k = [i for i, a in enumerate(m) if (a in GLOWS) == glow]
        if not k:
            out.append(None)
            continue
        use = sorted({i for q in k for i in f[q]})
        new = dict(zip(use, range(len(use))))
        out.append(([v[i] for i in use], [[new[i] for i in f[q]] for q in k], [m[q] for q in k], [uv[q] for q in k], [t[i] for i in use]))
    return out


def node(name, parent, at=(0, 0, 0), data=None):
    e = bpy.data.objects.new(name, data)
    if data is None:
        e.empty_display_size = .3
    e.parent, e.location = parent, at
    bpy.context.collection.objects.link(e)
    return e


WHOLE = ("BayField", "FTLCore", "EngineLight", "Airlock_", "View_")                      # these parts are lights themselves


def near(name, parent, g, mats, origin=Vector()):
    """What only somebody near can see: Near_<name>. The game reads from it how near."""
    e = node("Near_" + name, parent, data=mesh_of("Near_" + name, [g], mats, origin, 55))          # a bar has few sides, and looks round
    e["visible_within_m"] = NEAR_M
    return e


def moving(mats, home, sub):
    """Every moving part below its section's node. home(section): that node and where it stands. sub: the same for markers and collision."""
    made = {}

    def make(name):
        if name in made:
            return made[name]
        o = NODES[name]
        up, base = (make(o["parent"]), NODES[o["parent"]]["pivot"]) if o["parent"] else home(o["sec"])
        g = GEO.get((JOIN.get(o["sec"], o["sec"]), name))
        both = name.startswith(WHOLE)
        a, b = (g, None) if both or not g else split(g)
        ob = node(name, up, o["rest"][0] - base, mesh_of(name, [a], mats, o["pivot"]) if a else None)
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = o["rest"][1]
        fine = GEO.get((JOIN.get(o["sec"], o["sec"]), "Near_" + name))
        if fine:
            near(name, ob, fine, mats, o["pivot"])
        if b:
            node(name + "_Lights", ob, (0, 0, 0), mesh_of(name + "_Lights", [b], mats, o["pivot"]))
        made[name] = ob
        return ob
    for name in NODES:
        make(name)
    for name, at, d, sec, parent in MARKS:
        up, base = (made[parent], NODES[parent]["pivot"]) if parent else sub(sec)
        e = node(name, up, at - base)
        e.rotation_mode = "QUATERNION"
        e.rotation_quaternion = d.to_track_quat("-Y", "Z")
        for k, v in TELLS.get(name, {}).items():
            e[k] = v
    for n in range(1, 5):                        # the drive is seen from far behind
        made[f"EngineLight_{n:02d}"]["color"], made[f"EngineLight_{n:02d}"]["candela"] = [.35, .55, 1.0], 400000
    for name, at, sec, power, w, l, *parent in LAMPS:                                    # real lights for the hangars, airlocks and ports, straight down
        up, base = (made[parent[0]], NODES[parent[0]]["pivot"]) if parent else sub(sec)
        d = bpy.data.lights.new(name, "SPOT")
        d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = power, (1, .93, .84), rad(165), .6, w / 2
        d.use_custom_distance, d.cutoff_distance = True, 16
        e = node(name, up, at - base, d)
        e["shape"], e["width_m"], e["length_m"], e["length_axis"] = "panel", w, l, "X"
    import bmesh
    for name, sec, parent, pts in COLL:
        up, base = (made[parent], NODES[parent]["pivot"]) if parent else sub(sec)
        bm = bmesh.new()
        mid = sum(pts, Vector()) / len(pts)
        for p in pts:
            bm.verts.new(p - mid)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.001)
        r = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = node(name, up, mid - base, me)
        ob.display_type, ob.hide_render = "WIRE", True
    suits(sub)
    return made


def suits(sub):
    """One lighter suit with its arms down, shared by every rack."""
    import bmesh
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{HERE}/human_eva.glb")
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    rig.animation_data_clear()
    for tag, sgn in (("L", 1), ("R", -1)):
        pb = rig.pose.bones[f"upper_arm_{tag}"]
        rest = pb.bone.matrix_local.to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = rest.inverted() @ Quaternion((0, 1, 0), rad(24 * sgn)) @ rest
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    b, slots = bmesh.new(), []
    for o in new:
        if o.type == "MESH" and o.name.startswith("EvaSuit") and o.find_armature():
            ev = o.evaluated_get(graph)
            me = ev.to_mesh()
            me.transform(o.matrix_world)
            keep, n = [f.material_index for f in me.polygons], len(b.faces)
            b.from_mesh(me)
            b.faces.ensure_lookup_table()
            for k, f in enumerate(b.faces[n:]):
                m = o.data.materials[keep[k]]
                if m not in slots:
                    slots.append(m)
                f.material_index = slots.index(m)
            ev.to_mesh_clear()
    gone = [f for f in b.faces if slots[f.material_index].name.startswith(("Skin", "Hair")) or (f.calc_center_median() - Vector((0, 0, 1.672))).length < .148]
    bmesh.ops.delete(b, geom=gone, context="FACES")
    b.normal_update()
    for word, by in (("light", .031), ("blue", .008)):                          # lamps and stripes stand clear of what they lie on
        for v, n in [(v, v.normal.copy()) for v in {v for f in b.faces if word in slots[f.material_index].name for v in f.verts}]:
            v.co += n * by
    me = bpy.data.meshes.new("SuitOnRack")
    b.to_mesh(me)
    b.free()
    for m in slots:
        if not m.name.startswith(("Suit", "Joint")):
            m.name = "Suit " + m.name.split(".")[0].split()[0].lower()
        me.materials.append(m)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    ob = node("Suit", None, data=me)
    mod = ob.modifiers.new("Reduce", "DECIMATE")
    mod.ratio = 10000 / max(sum(len(p.vertices) - 2 for p in me.polygons), 10000)
    bpy.context.view_layer.update()
    low = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    low.name = "SuitOnRack"
    for name, at, d, sec, parent in [m for m in MARKS if m[0].startswith("SuitRack")]:
        up, base = sub(sec)
        node("SuitOnRack" + name[-3:], up, at - base, low).rotation_euler.z = math.atan2(d.x, -d.y)


def hang(near_):
    """The suits on their racks belong to what only somebody near can see."""
    for name, _, _, sec, _ in [m for m in MARKS if m[0].startswith("SuitRack")]:
        if near_.get(sec):
            bpy.data.objects["SuitOnRack" + name[-3:]].parent = near_[sec]


def whole(mats):
    root = node("CommonResolve", None)
    hull, shine = [], []
    for (sec, name), g in GEO.items():
        if name == "":
            a, b = split(g)
            hull += [a] if a else []
            shine += [b] if b else []
    node("Hull", root, data=mesh_of("Hull", hull, mats))
    for sec in SECTIONS:
        if (sec, "Near_") in GEO:
            near(ID[sec][:10], root, GEO[(sec, "Near_")], mats)
    node("Lights", root, data=mesh_of("Lights", shine, mats))
    zero = lambda sec: (root, Vector())                                         # noqa: E731
    made = moving(mats, zero, zero)
    hang({sec: bpy.data.objects.get("Near_" + ID[sec][:10]) for sec in SECTIONS})
    return root, made


# ---------------------------------------------------------------- clips
DOOR_OUT = .50                                   # an airlock's door lifts this far off the hull before it slides


def clips(made):
    sc = bpy.context.scene
    sc.render.fps = 24
    tracks = []

    def track(ob, name, keys, how="BEZIER"):
        for t, loc, q, size in keys:
            if loc is not None:
                ob.location = loc
                ob.keyframe_insert("location", frame=t)
            if q is not None:
                ob.rotation_mode = "QUATERNION"
                ob.rotation_quaternion = q
                ob.keyframe_insert("rotation_quaternion", frame=t)
            if size is not None:
                ob.scale = size
                ob.keyframe_insert("scale", frame=t)
        ad = ob.animation_data
        act, slot = ad.action, ad.action_slot
        act.name = f"{name}_{ob.name}"
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = how
        tr = ad.nla_tracks.new()
        tr.name = name
        st = tr.strips.new(name, 1, act)
        if st.action_slot is None:
            st.action_slot = slot
        ad.action = None
        tracks.append((ob, tr, keys[0]))
    base = lambda ob: ob.location.copy()                                        # noqa: E731
    for k in range(1, 7):                        # the petals rest half closed. Each closes or spreads by itself, and played backward it comes back
        P, K, D = (f"{n}_{k:02d}" for n in ("Petal", "PetalRam", "PetalRod"))
        at, A, B0 = NODES[P]["pivot"], NODES[K]["pivot"], NODES[D]["pivot"]
        a = rad(RIBS[k - 1])
        axis = Vector((-sin(a), 0, cos(a)))
        shift = {n: made[n].location - NODES[n]["rest"][0] for n in (P, K, D)}
        for clip, goal, step in (("Close", 0, 2), ("Spread", SPREAD, 4)):       # closing is for danger: 2 seconds. Spreading takes its time: 4
            keys = {P: [], K: [], D: []}
            for i in range(25):
                t = i / 24
                turn = Quaternion(axis, rad(OPEN + (goal - OPEN) * t * t * (3 - 2 * t)))
                B1 = at + turn @ (B0 - at)
                swing = (B0 - A).rotation_difference(B1 - A)
                f = 1 + step * i
                keys[P].append((f, at + shift[P], turn, None))
                keys[K].append((f, A + shift[K], swing, None))
                keys[D].append((f, B1 + shift[D], swing, None))
            for n in (P, K, D):
                track(made[n], f"Petal_{k:02d}_{clip}", keys[n], "LINEAR")
    for n in (1, 2):
        for part, far in (("Reach", REACH), ("Sleeve", 2.85)):
            ob = made[f"Port{part}_{n:02d}"]
            b = base(ob)
            track(ob, f"Port_{n:02d}_Extend", [(1, b, None, None), (36, b, None, None), (108, b + Vector((0, -far, 0)), None, None)])
        track(made[f"PortGangway_{n:02d}"], f"Port_{n:02d}_Extend", [(1, None, None, (1, 1, 1)), (36, None, None, (1, 1, 1)), (108, None, None, (1, 1 + REACH / 4.71, 1))])
        for side, s in (("Left", 1), ("Right", -1)):                        # first the armor lifts off and swings aside
            ob = made[f"PortCover_{n:02d}_{side}"]
            b, q = base(ob), Quaternion((0, 1, 0), rad(22.5) * s * (1 if n == 2 else -1))
            track(ob, f"Port_{n:02d}_Extend", [(1, b, Quaternion(), None), (9, b + Vector((0, -.35, 0)), Quaternion(), None), (36, b + Vector((0, -.35, 0)), q, None)])
        for part, s in (("Upper", 1), ("Lower", -1)):
            ob = made[f"BayDoor_{n:02d}_{part}"]
            b = base(ob)
            out = Vector((.98 * (1 if n == 1 else -1), 0, 0))
            track(ob, f"BayDoor_{n:02d}_Open", [(1, b, None, None), (14, b + out, None, None), (54, b + out + Vector((0, 0, 3.9 * s)), None, None)])
        ob, ax = made[f"TractorVanes_{n:02d}"], NODES[f"TractorVanes_{n:02d}"]["axis"]
        track(ob, "Idle", [(1 + 15 * i, None, Quaternion(ax, math.pi * i / 4), None) for i in range(5)], "LINEAR")      # six vanes, so half a turn loops
    for n in (1, 2, 3, 4):
        ob, o = made[f"AirlockDoor_{n:02d}"], NODES[f"AirlockDoor_{n:02d}"]
        b = base(ob)
        track(ob, f"Airlock_{n:02d}_Open", [(1, b, None, None), (10, b + o["out"] * DOOR_OUT, None, None), (32, b + o["out"] * DOOR_OUT + o["along"] * 2.0, None, None)])
        ob = made[f"AirlockInnerDoor_{n:02d}"]
        b = base(ob)
        track(ob, f"Airlock_{n:02d}_Inner_Open", [(1, b, None, None), (26, b + NODES[ob.name]["along"] * 1.28, None, None)])
        track(made[f"EngineLight_{n:02d}"], "Drive_Ignite", [(t, None, None, (1, v, 1)) for t, v in ((1, .05), (18, 1.25), (34, 1.0))])
    for n in range(1, 7):
        ob, o = made[f"Turret_{n:02d}"], NODES[f"Turret_{n:02d}"]
        b = base(ob)
        track(ob, "Weapons_Deploy", [(1, b, None, None), (40, b + o["pivot"] - o["rest"][0], None, None)])
    for k in range(1, 9):
        track(made[f"FTLCore_{k:02d}"], "FTL_Charge", [(t, None, None, (v, 1, v)) for t, v in ((1, .8), (2 + k * 5, .8), (10 + k * 5, 1.15), (22 + k * 5, .9), (86, .9), (100, 1.2), (130, 1.2))])
    for ob, tr, (t, loc, q, size) in tracks:     # back to rest
        if size is not None:
            ob.scale = (1, 1, 1)
        if loc is not None:
            ob.location = loc
        if q is not None:
            ob.rotation_quaternion = q


def small_colors(path):
    """Stores the shading of each corner as bytes. Blender writes it as decimals, which takes four times the room and looks the same."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
    from check_set import load, values
    j, blob = load(path)
    was = {p["attributes"]["COLOR_0"] for m in j.get("meshes", []) for p in m["primitives"] if "COLOR_0" in p["attributes"]}
    new = {}
    for i in was:
        a = j["accessors"][i]
        if a["componentType"] == 5126:
            v = values(j, blob, i)
            rgba = np.ones((len(v), 4))
            rgba[:, :v.shape[1]] = v
            new[a["bufferView"]] = np.round(np.clip(rgba, 0, 1) * 255).astype("u1").tobytes()
            a.update(componentType=5121, normalized=True, type="VEC4", byteOffset=0)
            a.pop("min", None), a.pop("max", None)
    out = bytearray()
    for i, v in enumerate(j["bufferViews"]):
        data = new.get(i) or blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        out += b"\0" * (-len(out) % 4)
        v["byteOffset"], v["byteLength"] = len(out), len(data)
        if i in new:
            v.pop("byteStride", None)
        out += data
    j["buffers"][0]["byteLength"] = len(out)
    text = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
    text += b" " * (-len(text) % 4)
    out += b"\0" * (-len(out) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<IIIII", 0x46546C67, 2, 28 + len(text) + len(out), len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out)


def export(path, root):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root, *root.children_recursive]:
        o.hide_set(False)
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_vertex_color="MATERIAL", export_all_vertex_colors=False, export_image_format="AUTO", export_extras=True, export_lights=True, export_import_convert_lighting_mode="SPEC")
    small_colors(path)
    print("WROTE", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)


# ---------------------------------------------------------------- what the shape has to do, measured
def check():
    both = {"at rest": tree(True), "closed": tree(False)}
    petals_at(SPREAD)
    both["spread"] = tree(True)
    petals_at(OPEN)
    out = {}
    W = [(m, a) for m in LAYOUT for a in m["at"]]
    for name, t in both.items():
        free, near, bare = 0, 999, []
        for m, a in W:
            p = on_ball(a, level(m["f"] + 1.5))
            d = (p - C).normalized()
            free += sum(t.ray_cast(p + d * .3, v, 400)[0] is None for v in cone(d, 55, 48)) / 48
            h = t.ray_cast(p + d * .3, d, 90)
            if h[0] is None:
                bare.append(f"deck {m['f']:.1f} at {a:.0f} degrees")
            else:
                near = min(near, h[3])
                if h[3] < 9:
                    bare.append(f"{h[3]:.1f} m: deck {m['f']:.1f} at {a:.0f} degrees")
        out[f"windows, petals {name}"] = f"{len(W)} windows, {100 * free / len(W):.0f}% of the 110 degree view is open sky on average, {len(W) - sum('m:' not in b for b in bare)} have armor straight ahead, the nearest {near:.0f} m away"
        if name == "spread":
            out["windows blocked, petals spread"] = [b for b in bare if "m:" in b]
        if name == "closed":
            out["windows without armor ahead, closed"] = [b for b in bare if "m:" not in b]
    kinds = defaultdict(int)
    for m in LAYOUT:
        kinds[m["kind"]] += 2 if m["kind"] == "pair" else 1
    out["middles of the windows of rooms"] = {m["kind"]: [round(a, 3) for a in m["at"]] for m in LAYOUT if m["kind"] in ROOMS}
    out["rooms on the hull"], out["berths"] = dict(kinds), kinds["family"] * 4 + kinds["pair"] * 2
    out["rooms lit"] = f"{sum(m['lit'][0] + (m['kind'] == 'pair') * m['lit'][1] for m in LAYOUT if m['at'])} of {sum(1 + (m['kind'] == 'pair') for m in LAYOUT if m['at'])}"
    dirs = cone((0, 0, 1), 180, 3000)
    for name, t in both.items():
        seen = [0] * 3000
        for n, at, d, sec, parent in MARKS:
            if n.startswith("Muzzle"):
                base = NODES[f"Turret_{n[-2:]}"]["pivot"]
                up = NODES[f"Turret_{n[-2:]}"]["up"]
                for i, v in enumerate(dirs):
                    if v.dot(up) > -.10 and t.ray_cast(base + up * 1.3 + v * 3.9, v, 900)[0] is None:
                        seen[i] += 1
        out[f"beams, petals {name}"] = f"{100 * sum(s > 0 for s in seen) / 3000:.1f}% of all directions covered, {100 * sum(s > 1 for s in seen) / 3000:.0f}% by two or more"
        bad = []
        for n, at, d, sec, parent in MARKS:
            k = n.split("_")[0]
            if k in ("Launcher", "Escape", "RCS", "Main", "Tractor", "Airlock", "Port", "PortMedium"):
                r = {"Launcher": .9, "Escape": 1.6, "Main": 3.0, "PortMedium": 2.4, "Airlock": .7}.get(k, .5)
                at = at + (Vector((0, -REACH, 0)) if k.startswith("Port") else Vector())
                s = d.orthogonal().normalized()
                for off in [Vector()] + [Quaternion(d, T / 8 * i) @ s * r for i in range(8)]:
                    h = t.ray_cast(at + d * .6 + off, d, 900)
                    if h[0] is not None:
                        bad.append(f"{n} ({h[3]:.0f} m)")
                        break
        out[f"paths blocked, petals {name}"] = bad or "none"
    zs = [p for g in GEO.values() for p in g[0]]
    out["size closed"] = [[round(min(p[i] for p in zs), 1), round(max(p[i] for p in zs), 1)] for i in range(3)]
    out["triangles"] = sum(len(q) - 2 for g in GEO.values() for q in g[1])
    out["meters from a handrail"] = reach()
    for n in range(1, 5):                        # an airlock's door slides over grips, rails and signs
        o = NODES[f"AirlockDoor_{n:02d}"]
        M = frame(o["pivot"] + o["out"] * (DOOR_OUT - .26), o["out"], Vector((0, 0, 1))).inverted()
        y = (M.to_3x3() @ o["along"]).y
        low = [(q.z, k[1]) for k, g in GEO.items() if "AirlockDoor" not in k[1] and not k[1].startswith("View_") for p in g[0] if abs((q := M @ Vector(p)).x) < 1.11 and -.78 < q.y * y < 2.8 and -.35 < q.z < .5]
        out[f"airlock {n}, room behind the sliding door"] = "%.3f m, %s" % (-max(low)[0], max(low)[1]) if low else "free"
    out["sections"], out["lifeboats"], out["handholds"] = len({s for s, n in GEO}), sum(m[0].startswith("Escape") for m in MARKS), len(GRABS)
    return out


# ---------------------------------------------------------------- the shield
def shield(path):
    """A skin of energy drawn taut round the ship as it rests, petals half closed, never closer than about 3 m. The shape key Petals_Closed draws it in around the closed bud, Petals_Spread widens it round the spread petals."""
    ROWS, AROUND, Y0, Y1 = 84, 120, -128.5, 127.0
    ys = [Y0 + (Y1 - Y0) * (i / ROWS - .125 * sin(T * i / ROWS)) for i in range(ROWS + 1)]            # closer together at the two round ends
    grids, gaps = [], []
    for is_open in (True, False, "spread"):
        petals_at(SPREAD if is_open == "spread" else OPEN)
        P = []
        for (sec, name), g in GEO.items():
            if name.startswith("Inside"):
                continue
            M = np.array(place(name, is_open)) if name in NODES else np.eye(4)
            P.append(np.array(g[0]) @ M[:3, :3].T + M[:3, 3])
        P = np.concatenate(P)
        r, a = np.hypot(P[:, 0], P[:, 2]), np.arctan2(P[:, 2], P[:, 0])
        need = np.zeros((ROWS + 1, AROUND))
        i0, k0 = np.interp(P[:, 1], ys, range(ROWS + 1)), a / T * AROUND
        for di in range(-1, 3):
            for dk in range(-2, 4):
                np.maximum.at(need, (np.clip(np.floor(i0).astype(int) + di, 0, ROWS), (np.floor(k0).astype(int) + dk) % AROUND), r)
        need += 3.4
        ends = np.array([math.sqrt(max(0, 1 - max(0, (-117 - y) / 11.5, (y - 119) / 8.0) ** 2)) for y in ys])
        g = need + 2.5
        for _ in range(150):                     # smooth like a soap film, and never closer than it may come
            g = np.maximum(need + 2.5, .25 * np.roll(g, 1, 1) + .25 * np.roll(g, -1, 1) + .25 * np.concatenate([g[:1], g[:-1]]) + .25 * np.concatenate([g[1:], g[-1:]]))
        for _ in range(110):
            g = .2 * g + .2 * np.roll(g, 1, 1) + .2 * np.roll(g, -1, 1) + .2 * np.concatenate([g[:1], g[:-1]]) + .2 * np.concatenate([g[1:], g[-1:]])
        for _ in range(4):                       # where that came too close, a wide soft swelling instead of a step
            d = np.maximum(need - g, 0)
            for s in (1, 2, 3):
                d = np.maximum.reduce([d, np.roll(d, s, 1), np.roll(d, -s, 1), np.concatenate([d[:s], d[:-s]]), np.concatenate([d[s:], d[-s:]])])
            for _ in range(12):
                d = .2 * d + .2 * np.roll(d, 1, 1) + .2 * np.roll(d, -1, 1) + .2 * np.concatenate([d[:1], d[:-1]]) + .2 * np.concatenate([d[1:], d[-1:]])
            g = g + d
        g = g * ends[:, None]
        grids.append(g)
        ok = np.interp(P[:, 1], ys, ends)
        gi = np.clip(np.round(i0).astype(int), 0, ROWS)
        gaps.append((g[gi, np.round(k0).astype(int) % AROUND] - r)[ok > .5])
    bpy.ops.object.select_all(action="DESELECT")
    top = node("shield", None)
    veil, wisps = currents(1024, 1024, 41, 9, .55)
    yy = np.meshgrid(np.linspace(-1, 1, 64), np.linspace(0, 1, 256), indexing="ij")[0]
    for name, img, glow in (("ShieldFlow", energy("shield_flow", .015 + .10 * veil + .34 * wisps), 1.5), ("ShieldEdge", energy("shield_edge", .60 * np.exp(-(np.abs(yy) / .20) ** 1.2) * np.clip((1 - np.abs(yy)) * 4, 0, 1)), 1.6)):
        m = bpy.data.materials.new("Shield flow" if name == "ShieldFlow" else "Shield edge")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
        glowing(m, img, glow, True)
        shapes = []
        for g in grids:
            pt = lambda i, k, o=0.0: ((g[i, k % AROUND] + o) * cos(T * k / AROUND), ys[i], (g[i, k % AROUND] + o) * sin(T * k / AROUND))    # noqa: E731,B023
            V, F, U = [], [], []
            if name == "ShieldFlow":
                V = [pt(i, k) for i in range(ROWS + 1) for k in range(AROUND + 1)]
                for i in range(ROWS):
                    for k in range(AROUND):
                        q = [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)]
                        F.append([x * (AROUND + 1) + y for x, y in q])
                        U += [(3 * y / AROUND, 2.5 * x / ROWS) for x, y in q]
            else:                                # six bright seams, one between each pair of petals
                for b in range(6):
                    c, n0 = b * AROUND // 6, len(V)
                    V += [pt(i, c + j, .05) for i in range(ROWS + 1) for j in (-2, -1, 0, 1, 2)]
                    for i in range(ROWS):
                        for j in range(4):
                            q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                            F.append([n0 + x * 5 + y for x, y in q])
                            U += [(8 * x / ROWS, y / 4) for x, y in q]
            shapes.append(V)
        me = bpy.data.meshes.new(name)
        me.from_pydata(shapes[0], [], F)
        me.materials.append(m)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(U, np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(F))
        ob = node(name, top, data=me)
        ob.shape_key_add(name="Basis")
        for name_, V in zip(("Petals_Closed", "Petals_Spread"), shapes[1:]):
            k = ob.shape_key_add(name=name_)
            k.data.foreach_set("co", np.array(V, np.float32).ravel())
            k.value = 0
    export(path, top)
    for n, g in zip(("at rest", "closed", "spread"), gaps):
        print(f"SHIELD petals {n}: nearest {g.min():.1f} m, middle {np.median(g):.1f} m", flush=True)


def start():
    A = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(A[0]) + "/common-resolve"
    sys.path.insert(0, f"{ROOT}/tools")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    return out, A[1:] or ["whole", "check"]


if __name__ == "__main__":
    out, what = start()
    if "check" in what:
        for k, v in check().items():
            print("CHECK", k, v, flush=True)
    if "whole" in what:
        root, made = whole(materials(out))
        clips(made)
        export(f"{out}/common_resolve.glb", root)
    if "shield" in what:
        shield(f"{out}/effects/shield.glb")
