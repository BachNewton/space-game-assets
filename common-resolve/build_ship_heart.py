"""Builds the Common Resolve: a sphere of homes behind six armor petals, with the fuel and the drive far behind it.

    python tools/run_blender.py common-resolve/build_ship_heart.py <out folder> [what ...]

what: whole (one light .glb), sections (one node a section), check (views, paths and fields of fire),
or pictures: front_open rear_open front_closed rear_closed side upside_down cabins cutaway exploded, or any of these with a
number for the samples, such as side:32. Labels for cutaway and exploded go to <view>.json.

Stage 1: layout and shape. Meters, bow -Y, port +X, up +Z. Every part is built into the section it belongs to, in the closed position.

One line carries the load through the whole ship: petal, rib, spine rail, corner of the engineering block, drive rail, six times at
30, 90, 150 ... degrees round the axis. Everything that needs open sky sits between those lines, at 0, 60, 120 ...
Rooms come from floor-plans/common-resolve.json; cabins are laid out deck by deck in cabins(), and only they make windows.
"""
import json
import math
import os
import random
import sys
from collections import defaultdict

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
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
PET_OUT, PET_IN = 39.7, 37.3                     # petal armor, outside and inside, measured from C
TH0, TH1 = 22.9, 114.0                           # petal from tip to base, degrees from the bow
HINGE = (18.0, 38.5)                             # aft of C, and out from the axis
HEEL = (3.1, 3.0)                                # the lever behind the hinge that the ram pulls
RAM = (33.6, 19.8)                               # where the ram stands on the rib
OPEN = 52.0                                      # degrees
RIBS = [30 + 60 * k for k in range(6)]
BAYS = [60 * k for k in range(6)]
RAIL = 8.2                                       # spine rails, out from the axis
TANK_Y, TANK_R, TANK_AT, TANK_L = -11.0, 9.0, 19.6, 34.0
APO = 22.0                                       # engineering block, from the axis to a flat side
COIL0, COIL1 = 77.6, 116.6
BRIDGE_AT = Vector((0, -56.6, -11.36))           # from the old ship's place, which the finished rooms still use
ENGINE_AT, MEDICAL_AT = Vector((0, 93.1, 0)), Vector((-11.3, -25.15, -1.0))
PORT_Z = 9.4

# ---------------------------------------------------------------- materials
MATS = {
    "Armor pearl": ((.56, .58, .60), 0, .44), "Armor pale": ((.68, .69, .69), 0, .48), "Armor shade": ((.34, .37, .41), 0, .46),
    "Deep blue": ((.020, .066, .175), 0, .36), "Dark machinery": ((.030, .034, .042), 0, .5), "Bronze fittings": ((.46, .27, .13), .95, .32),
    "Window glass": ((.015, .03, .05), 0, .08), "Cabin light": ((1, .72, .42), 0, .5, 2.2), "Field light": ((.015, .085, 1), 0, .5, 3.0),
    "Engine light": ((.10, .30, 1), 0, .5, 3.2), "Heat panels": ((.20, .020, .008), 0, .6, .45), "Warm composite": ((.42, .29, .19), 0, .6),
    "Port light": ((1, .02, .01), 0, .5, 6), "Starboard light": ((.01, 1, .12), 0, .5, 6), "Stern light": ((1, 1, 1), 0, .5, 6),
    "Force field": ((.05, .2, 1), 0, .3, .35), "Cabin wall": ((1, .70, .42), 0, .6, .55), "Clear glass": ((.03, .05, .07), 0, .04)}
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, FIELD, ENGINE, HEAT, WARM, RED, GREEN, WHITE, FORCE, GLOW, CLEAR = range(18)
NAMES = list(MATS)


def materials():
    out = []
    for name, (color, metal, rough, *glow) in MATS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
        if glow:
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow[0]
        else:                                    # the coat varies a little, as paint and metal do
            n, r = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMapRange")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = .35, 6
            r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = rough - .07, rough + .09
            nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], n.inputs["Vector"])
            nt.links.new(n.outputs["Fac"], r.inputs["Value"])
            nt.links.new(r.outputs["Result"], b.inputs["Roughness"])
        if name in ("Force field", "Clear glass"):
            b.inputs["Alpha"].default_value = .10 if name == "Force field" else .22
            m.surface_render_method = "BLENDED"
        out.append(m)
    return out


# ---------------------------------------------------------------- sections
QUAD = ("TopPort", "TopStarboard", "BottomStarboard", "BottomPort")
PETAL_NAMES = ("UpperPort", "Top", "UpperStarboard", "LowerStarboard", "Bottom", "LowerPort")
TANK_NAMES = ("Port", "TopPort", "TopStarboard", "Starboard", "BottomStarboard", "BottomPort")
SECTIONS = ["Heart"] + ["Petal_" + n for n in PETAL_NAMES] + [f"Homes_{q}{e}" for q in QUAD for e in ("Fore", "Aft")] + ["Tank_" + n for n in TANK_NAMES] \
    + ["Works_" + q for q in QUAD] + ["Engine_" + q for q in QUAD] + ["Hangar_Starboard"] + [f"Coil_{k}" for k in (1, 2, 3, 4)]
ID = {s: f"Section_{i + 1:02d}_{s}" for i, s in enumerate(SECTIONS)}
JOIN = {}                                        # after a speed test: {"Coil_2": "Coil_1"} builds the two as one section
CORE = "Heart"

GEO = defaultdict(lambda: ([], [], []))          # (section, node) -> points, faces, materials
NODES = {}                                       # movable node -> section, pivot, and its place and turn when the petals are open
MARKS = []                                       # name, place, direction, section


def add(key, V, F, M):
    key = (key, "") if isinstance(key, str) else key
    v, f, m = GEO[(JOIN.get(key[0], key[0]), key[1])]
    n = len(v)
    v += [tuple(p) for p in V]
    f += [[i + n for i in q] for q in F]
    m += M if isinstance(M, list) else [M] * len(F)


def mark(name, at, out, sec):
    MARKS.append((name, Vector(at), Vector(out).normalized(), sec))


def solid(key, loops, mats, cap=True):
    """A closed body through loops of equal length. mats: one, or one for each band."""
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


def rev(key, prof, M, mats, seg=32, part=(0, 1)):
    """Turns (radius, height) round the Z axis of M. The profile runs up the outside and in over the top."""
    full = part == (0, 1)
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
    rev(key, [(0, 0), (r - c, 0), (r, c), (r1, L - c), (r1 - c, L), (0, L)], frame(a, b - a), mat, seg)


def block(key, M, w, d, h, mat, c=.08, r=.3):
    """A rounded box standing on the XY plane of M, w by d, h tall, with bevels c and corners r."""
    def loop(i, z):
        W, D, q = w / 2 - i, d / 2 - i, max(r - i, .02)
        return [M @ Vector((sx * (W - q) + q * cos(a), sy * (D - q) + q * sin(a), z))
                for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in (T / 4 * (a0 + t / 4) for t in range(5))]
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


def plate(key, P, us, vs, mat, ref, holes=(), gap=.05, deep=.30, step=1.5, flange=True, trim=None, edge=.07, lay=0.0, skip=None):
    """One hull plate on the surface P(u, v), with a beveled edge, its own sides and a dark strip under the joint to the next one.

    holes: (u0, u1, v0, v1, kind): a window ("lit", "dark", "open") or "bare". The plate has a real opening there.
    """
    um, vm, e = (us[0] + us[1]) / 2, (vs[0] + vs[1]) / 2, 1e-4
    eu, ev = (us[1] - us[0]) * e, (vs[1] - vs[0]) * e
    lu, lv = (P(um + eu, vm) - P(um - eu, vm)).length / (2 * eu), (P(um, vm + ev) - P(um, vm - ev)).length / (2 * ev)
    sign = [1]

    def N(u, v):
        n = (P(u + eu, v) - P(u - eu, v)).cross(P(u, v + ev) - P(u, v - ev))
        return n.normalized() * sign[0]
    if N(um, vm).dot(P(um, vm) - Vector(ref)) < 0:
        sign[0] = -1

    def lines(a, b, l, marks):
        g, c = gap / l, edge / l
        n = max(1, math.ceil((b - a) * l / step))
        inner = [a + g + c + (b - a - 2 * g - 2 * c) * i / n for i in range(n + 1)]
        keep = [x for x in inner[1:-1] if all(abs(x - m) * l > .12 for m in marks)]
        return [a + g] + sorted([inner[0], inner[-1], *keep, *marks]) + [b - g]
    U = lines(*us, lu, sorted({x for h in holes for x in h[:2]}))
    W = lines(*vs, lv, sorted({x for h in holes for x in h[2:4]}))
    nu, nv = len(U), len(W)
    V = [P(u, v) + N(u, v) * (lay - (edge * .7 if i in (0, nu - 1) or j in (0, nv - 1) else 0)) for i, u in enumerate(U) for j, v in enumerate(W)]
    F, M = [], []

    def quad(a, b, c, d, m):
        F.append([a, b, c, d] if sign[0] > 0 else [d, c, b, a])
        M.append(m)
    for i in range(nu - 1):
        for j in range(nv - 1):
            u, v = (U[i] + U[i + 1]) / 2, (W[j] + W[j + 1]) / 2
            if not any(h[0] < u < h[1] and h[2] < v < h[3] for h in holes) and not (skip and skip(P(u, v))):
                quad(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1, mat)
    rim = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)] + [(0, j) for j in range(nv - 2, 0, -1)]
    b0 = len(V)
    for i, j in rim:
        V.append(P(U[i], W[j]) + N(U[i], W[j]) * (lay - deep))
    b1 = len(V)
    if flange:
        for i, j in rim:
            u = U[i] + (-2 * gap / lu if i == 0 else 2 * gap / lu if i == nu - 1 else 0)
            v = W[j] + (-2 * gap / lv if j == 0 else 2 * gap / lv if j == nv - 1 else 0)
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
        ring = lambda o, h: [P(u, v) + N(u, v) * (lay + h) for u, v in ((u0 - o / lu, v0 - o / lv), (u1 + o / lu, v0 - o / lv), (u1 + o / lu, v1 + o / lv), (u0 - o / lu, v1 + o / lv))]   # noqa: E731,B023
        levels = [(w, -.03), (w, proud), (0, proud), (0, -.34)]
        for (o0, h0), (o1, h1) in zip(levels, levels[1:]):
            n = len(V)
            V += ring(o0, h0) + ring(o1, h1)
            for k in range(4):
                quad(n + k, n + (k + 1) % 4, n + 4 + (k + 1) % 4, n + 4 + k, frame_mat)
        if kind != "bare":
            n = len(V)
            V += ring(0, -.16)
            quad(n, n + 1, n + 2, n + 3, {"lit": LIT, "dark": GLASS, "open": CLEAR}[kind])
    add(key, V, F, M)


def shade_of(*k):
    """The same plate always gets the same tone: mostly pearl, now and then one a shade off."""
    x = random.Random(str(k)).random()
    return PEARL if x < .86 else PALE


# ---------------------------------------------------------------- the sphere: decks, cabins, windows
def on_ball(psi, el, r=R):
    """psi: degrees from the bow, + to port. el: degrees above the middle deck."""
    a, b = rad(psi), rad(el)
    return C + Vector((r * cos(b) * sin(a), -r * cos(b) * cos(a), r * sin(b)))


def level(z, r=R):
    return math.degrees(math.asin(max(-1, min(1, z / r))))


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
MODULE = 8.4                                     # meters of hull for one family home, or for two cabins
LAYOUT = []                                      # every module: deck, psi0, psi1, kind, windows [(psi, half width)], lit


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
                here = [i for i, a, b in ARCS.get(f, []) if a - 2 < mid < b + 2]
                if f in (2.6, 5.8) and abs(abs(mid) - 90) < 15.5:
                    kind, half = "commons", .92
                    at = [mid + o * per for o in (-3.18, -1.06, 1.06, 3.18)]
                elif abs(zc) > 21 or abs(mid) > 112:
                    pass
                elif here:
                    kind, at = here[0], [mid + o * per for o in ((-3.2, -1.6, 0, 1.6, 3.2) if "Lab" in here[0] else (-2.9, -1.7, .5, 1.7, 2.9))]
                elif f == -1.0 and abs(mid) > 98:
                    kind = "airlock"
                else:
                    kind = ("family", "pair", "family", "stores", "pair")[(2 * d + k + (q in (1, 2)) * 0) % 5] if k < n else "stores"
                    at = [mid + o * per for o in {"family": (-2.9, .7, 1.7, 2.7), "pair": (-2.6, -1.6, 1.6, 2.6), "stores": ()}[kind]]
                    if mid < 0:
                        at = [2 * mid - a for a in at][::-1]
                if at and kind != "commons":
                    good = [a for a in at if view(on_ball(a, level(zc)))]
                    kind, at = (kind, good) if 2 * len(good) >= len(at) else ("stores", [])
                lit = [rnd.random() < (.95 if kind == "commons" else .72) for _ in range(2)]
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
        zc = f + 1.5
        hl = .45 / R * 57.2958
        holes = []
        if m["kind"] == "commons":
            a, b = (level(3.15), level(5.35)) if f < 4 else (level(6.05), level(8.25))
        else:
            a, b = level(zc) - hl, level(zc) + hl
        for i, w in enumerate(m["at"]):
            h = m["half"] / (R * cos(rad(level(zc)))) * 57.2958
            holes.append((w - h, w + h, a, b, GLASSES(m["lit"][w > mid])))
        corners = [on_ball(p, e) for p in (p0, mid, p1) for e in (e0, (e0 + e1) / 2, e1)]
        if all(hidden(p) for p in corners):
            continue
        plate(sec, on_ball_, (p0, p1), (e0, e1), shade_of("ball", f, round(mid)), C, holes, trim=(BRONZE, .16, .10) if m["kind"] == "commons" else None, step=1.9, skip=hidden)
    for s in (1, -1):                            # the two poles above and below the last deck
        z = DECKS[-1] if s > 0 else DECKS[0]
        for q in range(4):
            a, b = sorted((level(z), s * 89.6))
            plate(homes(-135 + 90 * q, z * 1.01), on_ball_, (-180 + 90 * q, -90 + 90 * q), (a, b), PALE, C, step=1.9)


on_ball_ = lambda u, v: on_ball(u, v)            # noqa: E731
GLASSES = lambda lit: "open" if lit and INSIDE else "lit" if lit else "dark"   # noqa: E731
INSIDE = True


def insides():
    """What the windows look into and what a lost section lays bare: decks, walls between the homes, lamps, furniture."""
    for i, f in enumerate(DECKS[1:], 1):
        r = math.sqrt(R * R - max(abs(f), abs(f - .3)) ** 2) - .42
        for q in range(4):
            a0 = -180 + 90 * q
            sec = homes(a0 + 45, f + (.1 if f > 0 else -.1))
            arcs = [a0 + 90 * k / 24 for k in range(25)]
            hall = f == 5.8                      # the commons is two decks high
            pts = [(r * sin(rad(a)), -r * cos(rad(a))) for a in arcs]
            edge = [(x, y) for x, y in pts if not hall or abs(y) > 8.4]
            if hall:
                s, t = (1 if a0 + 45 > 0 else -1), (-1 if abs(a0 + 45) < 90 else 1)
                x = math.sqrt(r * r - 8.4 ** 2)
                poly = edge + [(s * x, t * 8.4), (0, t * 8.4)] if (a0 in (0, -180)) else [(s * x, t * 8.4)] + edge + [(0, t * 8.4)]
            else:
                poly = edge + [(0, 0)]
            solid((sec, "Inside"), [[C + Vector((x, y, z)) for x, y in poly] for z in (f - .28, f)], SHADE)
    for m in LAYOUT:
        f, top, (p0, p1) = m["f"], m["top"], m["p"]
        if abs(f) > 24 or m["kind"] in ("commons", "airlock") or all(hidden(on_ball(p, level(f + 1.5))) for p in (p0, p1)):
            continue
        sec, h = (homes((p0 + p1) / 2, (f + top) / 2), "Inside"), top - .28
        skin = lambda z: math.sqrt(R * R - z * z) - .40          # noqa: E731
        back = math.sqrt(R * R - (f + 1.5) ** 2) - 5.6

        def at(p, r, z):
            return C + Vector((r * sin(rad(p)), -r * cos(rad(p)), z))
        mid = (p0 + p1) / 2
        per = 57.2958 / (back + 5)
        for p in (p0, mid) if m["kind"] == "pair" else (p0,):
            solid(sec, [[at(p + o, skin(f + .01), f), at(p + o, back, f), at(p + o, back, h), at(p + o, min(skin(h), skin(f + .01)) if abs(h) > abs(f) else skin(h), h)] for o in (.07 * per, -.07 * per)], PALE)
        for a, b in zip((p0, mid), (mid, p1)):
            solid(sec, [[at(a, back - o, f), at(b, back - o, f), at(b, back - o, h), at(a, back - o, h)] for o in (0, .14)], PALE if not m["at"] else GLOW if m["lit"][0 if a == p0 else 1] else WARM)
        if m["at"]:
            units = ((p0, mid, m["lit"][0]), (mid, p1, m["lit"][1])) if m["kind"] == "pair" else ((p0, p1, m["lit"][0]),)
            for a, b, lit in units:
                c, w = (a + b) / 2, (b - a) / per
                F0 = frame(at(c, back + 2.6, h - .07), (0, 0, 1), at(c, 1, 0) - at(c, 0, 0))
                block(sec, F0, 3.2, w * .8, .06, LIT if lit else DARK, .02, .1)
                side = at(a + 1.1 * per, back + 1.25, f)
                B = frame(side, (0, 0, 1), at(a, 1, 0) - at(a, 0, 0))
                block(sec, B, 2.1, 1.5, .45, BLUE if int(a) % 2 else WARM, .08, .2)                 # a bed or a couch
                block(sec, frame(at(b - 1.3 * per, back + 3.4, f), (0, 0, 1), at(b, 1, 0) - at(b, 0, 0)), 1.5, .8, .74, WARM, .03, .1)   # a table
                block(sec, frame(at(b - .5 * per, back + .9, f), (0, 0, 1), at(b, 1, 0) - at(b, 0, 0)), 1.6, .5, 2.0, PALE, .03, .05)     # cupboards
    hall = ROOMS["Room_Commons"]                 # the commons: walls fore and aft, lamps along the ceiling, trees down the middle
    sec = (CORE, "Inside")
    for y in (-82.0, -65.6):
        solid(sec, [[Vector((x, yy, z)) for x, z in ((-28.3, 2.6), (28.3, 2.6), (28.3, 8.7), (-28.3, 8.7))] for yy in (y - .1, y + .1)], WARM)
    for k in range(-5, 6):
        for y in (-78.5, -69.1):
            block(sec, frame((k * 5, y, 8.58), (0, 0, 1)), .5, 3.2, .08, LIT, .02, .1)
    for k in range(-4, 5):
        if k:
            rev(sec, [(0, 0), (1.3, 0), (1.3, .5), (1.1, .55), (0, .5)], frame((k * 5.6, CY, 2.6), (0, 0, 1)), PALE, 24)
            rod(sec, (k * 5.6, CY, 3), (k * 5.6, CY, 5.2), .1, WARM, 8)
            rev(sec, [(0, 0), (.9, .3), (1.2, 1.0), (.8, 1.9), (0, 2.3)], frame((k * 5.6, CY, 4.7), (0, 0, 1)), TREE, 12)
    assert hall["height"] == 6.0


TREE = SHADE


# ---------------------------------------------------------------- the crown: bridge, ports, sensors
def outline(grow):
    """The bridge's own wall line, moved out by grow, from the port side round the bow to starboard."""
    pts = [Vector(p) for p in ROOMS["Room_Bridge"]["outline"] if p[1] < -109.5]
    pts.sort(key=lambda p: math.atan2(p.y + 109, p.x) if p.y > -900 else 0)
    pts = [Vector((7.2, -109.5))] + sorted([p for p in pts], key=lambda p: -p.x if abs(p.x) < 7.19 else -p.x - (p.y + 120) * .001) + [Vector((-7.2, -109.5))]
    for _ in range(2):                                                          # round the drawing's corners
        pts = [pts[0]] + [q for a, b in zip(pts, pts[1:]) for q in (a.lerp(b, .25), a.lerp(b, .75))] + [pts[-1]]
    out = []
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        d = (b - a).normalized()
        out.append(p + Vector((d.y, -d.x)) * -grow if Vector((d.y, -d.x)).dot(p - Vector((0, -110))) < 0 else p + Vector((d.y, -d.x)) * grow)
    return out


def crown():
    sec = CORE
    Y = lambda a, r, y: Vector((r * cos(rad(a)), y, r * sin(rad(a))))           # noqa: E731
    for k in range(12):
        a0, a1 = 30 * k + 15, 30 * k + 45
        if 30 <= (a0 + 15) % 180 <= 150:                                        # above and below the bridge, never across it
            z0 = 3.5
            plate(sec, lambda a, t: Y(a, 8 - max(.02, 8 - z0 / abs(sin(rad(a)))) * t, CROWN_Y), (a0, a1), (0, 1), SHADE, (0, 0, 0), step=2)
        plate(sec, lambda a, r: Y(a, r, CROWN_Y), (a0, a1), (8.0, 13.1), PEARL if k % 2 else BLUE, (0, 0, 0), step=2)
        plate(sec, lambda a, t: Y(a, 13.1 + .9 * t, CROWN_Y + .9 * t), (a0, a1), (0, 1), BRONZE, (0, -60, 0), step=2)
        plate(sec, lambda a, y: Y(a, 14, y), (a0, a1), (-111.4, -107.2), PEARL, (0, -108, 0), step=2)
        plate(sec, lambda a, y: Y(a, 14, y), (a0, a1), (-107.2, -102.2), SHADE, (0, -105, 0), step=2)
    back = frame((0, -110.5, 0), (0, 1, 0))                                     # the seat that the petal tips close onto
    rev(sec, [(13.9, -.6), (14.45, -.4), (14.45, .4), (13.9, .6)], back, BRONZE, 96)
    # the bridge's housing: sill and brow thick enough to hide the shutters, the windows between them
    for zs, mat in (((-4.9, -1.2), (-4.55, .6), (-3.9, 1.45), (-1.25, 1.62), (-.92, 1.5), (-.84, .9), (-.84, .3), (-4.5, .3)), PEARL), (((3.7, .3), (2.30, .3), (2.30, .9), (2.38, 1.42), (2.7, 1.5), (3.3, 1.3), (3.9, .3), (4.2, -1.4)), PEARL):
        loops = []
        for z, g in zs:
            o = outline(g)
            loops.append([Vector((p.x, p.y, min(z, -1.3) if z < 0 and p.y > -111 else max(z, 2.6) if z > 0 and p.y > -111 else z)) for p in o])
        solid(sec, loops, mat)
    o = outline(.45)
    for g, z, h in ((1.66, -1.62, .16), (1.53, 2.62, .16)):                     # a bronze line along sill and brow
        q = outline(g)
        solid(sec, [[Vector((p.x, p.y, z)) + Vector((0, 0, dz)) for p in outline(g + dg)[2:-2]] + [Vector((p.x, p.y, z + dz)) for p in outline(g - .3)[2:-2][::-1]] for dz, dg in ((0, 0), (h * .3, .07), (h * .7, .07), (h, 0))], BRONZE)
        del q
    L = [0]
    for a, b in zip(o, o[1:]):
        L.append(L[-1] + (b - a).length)

    def along(s):
        s = max(0, min(s, L[-1]))
        i = next(i for i in range(len(L) - 1) if s <= L[i + 1] + 1e-9)
        p = o[i].lerp(o[i + 1], (s - L[i]) / max(L[i + 1] - L[i], 1e-9))
        return p
    edges = [7.13, 6.42, 5.17, 3.42, 1.29]                                      # the finished bridge's nine panes, by their edges
    half = L[-1] / 2
    S = []
    for x in edges:
        lo, hi = 0, half
        for _ in range(40):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if along(m).x > x + .02 else (lo, m)
        S.append(lo)
    S[0] = next(s / 100 for s in range(0, int(half * 100)) if along(s / 100).y < -112.95)
    S += [2 * half - s for s in reversed(S)]
    for s in (0, 1):                                                            # the ends, where the windows stop
        q = [(p, g) for p, g in zip(outline(1.5), outline(.3)) if p.y > -112.95]
        q = [(p, g) for p, g in q if (p.x > 0) == (s == 0)]
        solid(sec, [[Vector((p.x, p.y, z)) for p, g in q] + [Vector((g.x, g.y, z)) for p, g in q[::-1]] for z in (-.95, 2.45)], PEARL)
    if not INSIDE:                                                              # otherwise the finished bridge brings its own frames and glass
        for i, s in enumerate(S):
            p, d = along(s), (along(min(s + .1, 2 * half)) - along(max(s - .1, 0))).normalized()
            block(sec, frame((p.x, p.y, -.9), (0, 0, 1), (d.x, d.y, 0)), .30, .62, 3.25, SHADE, .05, .12)
    for s0, s1 in zip(S, S[1:]):
        a, b = along(s0), along(s1)
        n = 4
        pts = [along(s0 + (s1 - s0) * i / n) for i in range(n + 1)]
        V = [Vector((p.x, p.y, z)) for p in pts for z in (-.84, 2.30)]
        if not INSIDE:
            add((sec, "Windows_Bridge"), V, [[2 * i + 1, 2 * i + 3, 2 * i + 2, 2 * i] for i in range(n)][::1], GLASS)
    # two docking ports side by side with the bridge: whoever decides, and whoever comes to visit, share the open face
    for k, z in ((1, -PORT_Z), (2, PORT_Z)):
        port(sec, k, Vector((0, CROWN_Y, z)))
    for k in range(24):                                                         # sensors: a ring of them, looking out past the rim
        a = 15 * k + 7.5
        if all(abs((a - b + 180) % 360 - 180) > 6 for b in (30, 150, 210, 330)) and abs(abs(a - 180) - 90) > 11 and abs(abs(abs(a - 180) - 90) - 90) > 9:
            M = frame(Y(a, 12.35, CROWN_Y - .02), (0, -1, 0), Y(a, 1, 0))
            block(sec, M, .95, 1.5, .22, SHADE, .05, .2)
            block(sec, M @ Matrix.Translation((0, 0, .1)), .6, 1.15, .17, GLASS, .03, .15)
    for n, a in ((1, 0), (2, 180)):
        emitter(sec, n, Y(a, 11.6, CROWN_Y), (0, -1, 0), Y(a, 1, 0), .8)
    for a, m in ((0, RED), (180, GREEN)):
        lamp(sec, Y(a, 14, -109), Y(a, 1, 0), m)


def port(sec, n, at):
    """A medium collar whose door carries the small one, on a stub that reaches out."""
    M = frame(at, (0, -1, 0), (0, 0, 1))
    rev(sec, [(2.95, -.1), (2.95, .25), (2.75, .4), (2.6, .4)], M, SHADE, 48)
    K = (sec, f"PortReach_{n:02d}")
    rev(K, [(2.35, -.3), (2.35, .45), (2.5, .5), (2.5, .85), (2.42, .92), (2.05, .92), (2.0, .85), (2.0, .6)], M, [PALE, BRONZE, BRONZE, BRONZE, SHADE, DARK, DARK], 48)
    rev(K, [(2.0, .6), (1.3, .6), (1.2, .68), (1.2, .85), (1.15, .9), (.82, .9), (.8, .85), (.8, .7), (0, .7)], M, [PALE, BRONZE, BRONZE, BRONZE, SHADE, DARK, DARK, BLUE], 48)
    for q, r, s in ((12, 2.235, .075), (12, .99, .045)):
        for k in range(q):
            a = T / q * k
            p = Vector((r * cos(a), r * sin(a), .9))
            rod(K, M @ p, M @ (p + Vector((0, 0, .06))), s, BRONZE, 8)
    NODES[K[1]] = dict(sec=sec, pivot=at, open=(at, None))
    mark(f"Port_{n:02d}", M @ Vector((0, 0, .9)), (0, -1, 0), sec)
    mark(f"PortMedium_{n:02d}", M @ Vector((0, 0, .92)), (0, -1, 0), sec)


def emitter(sec, n, at, out, aim, z=1.0):
    """A beam emitter: a low turret, no bigger than it has to be."""
    M = frame(at, out, aim) @ Matrix.Scale(z, 4)
    rev(sec, [(1.75, -.3), (1.75, .2), (1.6, .35), (1.35, .35)], M, SHADE, 40)
    K = (sec, f"Turret_{n:02d}")
    rev(K, [(1.35, .2), (1.35, .6), (1.28, .95), (1.02, 1.28), (.6, 1.48), (0, 1.55)], M, [BRONZE, PEARL, PEARL, PEARL, PEARL], 40)
    a, d = M @ Vector((.5, 0, .85)), (M.to_3x3() @ Vector((1, 0, .25))).normalized()
    rod(K, a, a + d * 1.15 * z, .42 * z, DARK, 20, .34 * z)
    rev(K, [(.36, 0), (.46, .05), (.46, .22), (.36, .27), (.26, .2), (0, .2)], frame(a + d * 1.1 * z, d) @ Matrix.Scale(z, 4), [BRONZE, BRONZE, BRONZE, BRONZE, FIELD], 24)
    down = Vector(at) - Vector(out).normalized() * 1.12 * z                     # stowed, only a low dome shows. Weapons_Deploy raises it
    NODES[K[1]] = dict(sec=sec, pivot=Vector(at), open=(down, None), shut=down)
    mark(f"Muzzle_{n:02d}", a + d * 1.5 * z, d, sec)


def lamp(sec, at, out, mat):
    M = frame(at, out)
    rev(sec, [(.42, -.05), (.42, .1), (.3, .16)], M, SHADE, 20)
    rev(sec, [(.3, .1), (.28, .25), (.16, .36), (0, .4)], M, mat, 20)


def node_light(sec, at, out):
    """A shield emitter."""
    M = frame(at, out)
    rev(sec, [(.95, -.15), (.95, .18), (.8, .32), (.62, .32), (.55, .2)], M, [SHADE, BRONZE, BRONZE, DARK], 32)
    rev(sec, [(.55, .15), (.5, .3), (.3, .42), (0, .46)], M, FIELD, 32)


# ---------------------------------------------------------------- petals, ribs and what moves them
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
            m = BLUE if i == 0 or keel else shade_of("petal", i, j, k)
            plate(key, out, (c, d), (a, b), m, C, step=2.2, lay=.16 if keel else 0, deep=.46 if keel else .30)
        for c, d in ((-.965, -.5), (-.5, 0), (0, .5), (.5, .965)):             # a pale lining, so that it never looks like a solar panel
            plate(key, inn, (c, d), (a + (.6 if i == 0 else 0), b), BLUE if i == 0 else PALE, 2 * inn(0, (a + b) / 2) - C, step=2.6, deep=.12, gap=.04)
    # the edge: one seal all the way round, so that closed petals press against each other
    rim = [(u / 8, TH0) for u in range(-8, 9)] + [(1, TH0 + (TH1 - TH0) * i / 40) for i in range(1, 41)] + [(u / 8, TH1) for u in range(7, -9, -1)] + [(-1, TH1 - (TH1 - TH0) * i / 40) for i in range(1, 40)]
    lips = [(PET_OUT - .68, .985, 0), (PET_IN + 1.1, 1, 0), (PET_IN + .15, 1, 0), (PET_IN - .12, .985, .1), (PET_IN - .12, .94, .5), (PET_IN + .1, .94, .5)]
    mid = (TH0 + TH1) / 2
    V = [surf(r)(u * s, th + (o if th < mid else -o) * (1 if abs(th - mid) > 45 else 0)) for r, s, o in lips for u, th in rim]
    F, M, q = [], [], len(rim)
    for l in range(len(lips) - 1):
        for i in range(q):
            F.append([l * q + i, l * q + (i + 1) % q, (l + 1) * q + (i + 1) % q, (l + 1) * q + i])
            M.append(SHADE if l == 0 else DARK if l == 1 else BRONZE)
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
    bar([(0, TH0 + 1.5 + (TH1 - TH0 - 1.5) * i / 30) for i in range(31)], lambda i: 1.0 + .9 * i / 30, lambda i: .55 + .75 * i / 30, False, BRONZE)
    for th in (110, 98, 85, 72, 59, 46):                                        # ribs branch from the keel toward the tip, the way the load runs
        for sd in (-1, 1):
            bar([(sd * .945 * i / 12, th - 11 * (i / 12) ** .8) for i in range(13)], lambda i: .62 - .026 * i, lambda i: .58 - .032 * i, True, BRONZE)
        p, q = inn(0, th - 5), (C - inn(0, th - 5)).normalized()                # welcome lights along the keel, lit when the flower is open
        rev(key, [(.34, .6), (.34, 1.25 + .2), (.24, 1.55)], frame(p, q), BRONZE, 16)
        rev(key, [(.24, 1.45), (.2, 1.62), (0, 1.68)], frame(p, q), LIT, 16)
    # hinge: the petal's lug turns between the two cheeks of the rib
    a, r = HINGE
    t = rad(TH1)
    base = lambda R_, d=0: (-R_ * cos(t - d), R_ * sin(t - d))                  # noqa: E731
    h2 = (a + HEEL[0], r + HEEL[1])
    top = [base(PET_OUT + h_, d_) for h_, d_ in ((.55, .03), (.62, .09), (.60, .16), (.52, .23), (.36, .29), (.10, .33))]
    lug = [base(PET_OUT - .5, .33), base(PET_OUT - .6, .16), base(PET_OUT - .9, .02), (a - .5, r - 1.55), (a + 1.2, r - .8), (h2[0] + .65, h2[1] - .55), (h2[0] + .8, h2[1] + .2), (h2[0] + .2, h2[1] + .8), (h2[0] - .6, h2[1] + .6), (a - .4, r + 1.85)] + top
    for s in (-1, 1):
        cut(key, ang, lug, s * .95 - .38, s * .95 + .38, BRONZE, .1)
    rod(key, tri(ang, a, r, -2.5), tri(ang, a, r, 2.5), .62, SHADE, 28)
    for s in (-1, 1):
        rod(key, tri(ang, a, r, s * 2.45), tri(ang, a, r, s * 2.75), .85, BRONZE, 28)
    rod(key, tri(ang, *h2, -1.45), tri(ang, *h2, 1.45), .34, SHADE, 20)
    at = tri(ang, a, r)
    axis = Vector((-sin(rad(ang)), 0, cos(rad(ang))))
    turn = Quaternion(axis, rad(OPEN))
    NODES[node] = dict(sec=sec, pivot=at, open=(at, turn))
    # the ram between rib and lever: a cylinder that swings and a rod that slides out of it
    A, B0 = tri(ang, *RAM), tri(ang, *h2)
    B1 = at + turn @ (B0 - at)
    d0, d1 = (B0 - A), (B1 - A)
    swing = d0.rotation_difference(d1)
    L = d1.length - 1.6
    kc, kr = (sec, f"PetalRam_{n:02d}"), (sec, f"PetalRod_{n:02d}")
    u = d0.normalized()
    rod(kc, A + u * .5, A + u * L, .62, PALE, 24)
    for s in (1.0, L * .5, L - .5):
        rev(kc, [(.6, -.25), (.78, -.2), (.78, .2), (.6, .25)], frame(A + u * s, u), BRONZE, 24)
    rod(kc, A - axis * .55, A + axis * .55, .75, BRONZE, 24)
    rod(kr, B0 - u * (d0.length - L + 3.2), B0 - u * .2, .36, PALE, 20)
    rod(kr, B0 - axis * .5, B0 + axis * .5, .58, BRONZE, 20)
    NODES[kc[1]] = dict(sec=sec, pivot=A, open=(A, swing))
    NODES[kr[1]] = dict(sec=sec, pivot=B0, open=(B1, swing))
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
            g = [Vector(loops[i][1 if sd < 0 else 6]) for i in (i0, i1)], [Vector(loops[i][2 if sd < 0 else 5]) for i in (i0, i1)]
            del g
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
        cut(sec, ang, [(RAM[0] - 2.1, RAM[1] + 1.0), (RAM[0] - .5, RAM[1] + .9), (RAM[0] + .5, RAM[1] + .7), (RAM[0] + .6, RAM[1] - .3), (RAM[0] + .9, RAM[1] - 2.6), (RAM[0] - 1.9, RAM[1] - 1.4)][::1], s * .95 - .2, s * .95 + .2, BRONZE, .08)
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
    prof = [(9.0, -42.9), (8.7, -41.6), (7.6, -40.0), (6.3, -38.4), (5.6, -36.9), (5.3, -35.0), (5.3, -33.6)]
    for k in range(12):
        for j, (p, q) in enumerate(((0, 3), (3, 6))):
            def P(a, t, p=p):
                i = min(int(t), len(prof) - 2)
                r0, y0 = prof[i]
                r1, y1 = prof[i + 1]
                r, y = r0 + (r1 - r0) * (t - i), y0 + (y1 - y0) * (t - i)
                return Vector((r * cos(rad(a)), y, r * sin(rad(a))))
            plate(sec, P, (30 * k + 15, 30 * k + 45), (p, q), PEARL if j else SHADE, (0, prof[p][1] + 1, 0), step=1.2)
    rev(sec, [(9.5, -43.2), (10.1, -42.9), (10.1, -42.2), (9.6, -41.8), (8.5, -41.8)], ax, BRONZE, 72)
    rev(sec, [(6.3, -38.3), (9.3, -38.1), (9.6, -37.8), (9.6, -36.3), (9.3, -36.0), (5.2, -35.8)], ax, BRONZE, 72)
    ys = [-35.4, -28.5, -21, -11, -1, 6, 13.2]
    for y0, y1 in zip(ys, ys[1:]):
        for k in range(6):
            plate(sec, lambda a, y: Vector((4.9 * cos(rad(a)), y, 4.9 * sin(rad(a)))), (60 * k, 60 * k + 60), (y0, y1), shade_of("spine", y0, k), (0, (y0 + y1) / 2, 0), step=1.3)
    for a in RIBS:                                                              # six rails, each the continuation of a rib
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        rod(sec, d * RAIL + Vector((0, -37, 0)), d * RAIL + Vector((0, 14.5, 0)), .62, BRONZE, 20)
    for y in (-29.5, -21, -1, 7.5):                                             # frames: a six-sided ring, tied to the walk inside
        big = y in (-21, -1)
        for k in range(6):
            p, q = (Vector((RAIL * cos(rad(a)), y, RAIL * sin(rad(a)))) for a in (RIBS[k], RIBS[k] + 60))
            rod(sec, p, q, .42 if big else .3, SHADE, 14)
            rod(sec, p * 1, Vector((p.x * .58, y, p.z * .58)), .42 if big else .3, SHADE, 14)
            rev(sec, [(.6, -.9), (.95, -.8), (.95, .8), (.6, .9)], frame(p, (0, 1, 0)), SHADE, 20)
    for y0, y1, o in ((-29.5, -21, 0), (-21, -1, 1), (-1, 7.5, 0)):             # braces, so that the cage can't twist
        for k in range(6):
            a, b = RIBS[k] + (0 if o else 60), RIBS[k] + (60 if o else 0)
            if (k + o) % 2 or not o:
                rod(sec, (RAIL * cos(rad(a)), y0, RAIL * sin(rad(a))), (RAIL * cos(rad(b)), y1, RAIL * sin(rad(b))), .18, SHADE, 10)


def tank(k):
    sec, a = "Tank_" + TANK_NAMES[k], BAYS[k]
    d = Vector((cos(rad(a)), 0, sin(rad(a))))
    mid = d * TANK_AT + Vector((0, TANK_Y, 0))
    half = TANK_L / 2 - TANK_R * .62

    def surf(u, v):                                                             # v: -1..1 dome, 1..2 wall ... laid out as meters along
        y, r = v, TANK_R
        if abs(v) > half:
            t = min((abs(v) - half) / (TANK_R * 1.22), 1) * math.pi / 2
            y, r = math.copysign(half + TANK_R * .62 * sin(t), v), TANK_R * cos(t)
        b = rad(u)
        return mid + Vector((r * cos(b), y, r * sin(b)))
    end = half + TANK_R * 1.22
    rows = [(-end + .15, -half - 5.4), (-half - 5.4, -half), (-half, -3.9), (-3.9, 3.9), (3.9, half), (half, half + 5.4), (half + 5.4, end - .15)]
    for i, (v0, v1) in enumerate(rows):
        n = 8 if 0 < i < 6 else 4
        for j in range(n):
            u0 = a + 22.5 + 360 * j / n
            plate(sec, surf, (u0, u0 + 360 / n), (v0, v1), BLUE if i == 3 and j in (7, 0, 6, 1) and False else PALE if 1 < i < 5 else PEARL, mid, step=1.1)
    ax = lambda y: frame(mid + Vector((0, y, 0)), (0, 1, 0))                     # noqa: E731
    for s in (-1, 1):
        rev(sec, [(0, -.3), (1.0, -.3), (1.35, 0), (1.2, .45), (.6, .6), (0, .6)] if s > 0 else [(0, -.6), (.6, -.6), (1.2, -.45), (1.35, 0), (1.0, .3), (0, .3)], ax(s * (half + TANK_R * .62)), BRONZE, 32)
    for y in (-10, 10):                                                         # two straps, each on a pair of struts from the spine's frames
        rev(sec, [(8.9, -.75), (9.3, -.7), (9.42, -.5), (9.42, .5), (9.3, .7), (8.9, .75)], ax(y), BRONZE, 64)
        for s in (-1, 1):
            p = Vector((RAIL * cos(rad(a + s * 30)), TANK_Y + y, RAIL * sin(rad(a + s * 30))))
            b = rad(a + 180 - s * 40)
            q = mid + Vector((9.2 * cos(b), y, 9.2 * sin(b)))
            rod(sec, p, q, .36, SHADE, 14)
            rev(sec, [(.3, -.3), (.75, -.1), (.75, .25), (.4, .5)], frame(q, p - q), BRONZE, 20)
    for y in (-3, 3):                                                           # feed and return, straight into the spine
        rod(sec, d * 4.6 + Vector((0, TANK_Y + y, 0)), d * (TANK_AT - TANK_R + .3) + Vector((0, TANK_Y + y, 0)), .34, PALE, 16)
        rev(sec, [(.34, -.25), (.6, -.2), (.6, .2), (.34, .25)], frame(d * 7.8 + Vector((0, TANK_Y + y, 0)), d), BRONZE, 20)
    lamp(sec, mid + d * 9.35 + Vector((0, 10, 0)), d, {0: RED, 3: GREEN}.get(k, WHITE)) if k in (0, 3) else None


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
                        zl, zh = (math.degrees(math.atan(z / APO)) for z in (-.95, 1.15))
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
    o5 = lambda y: [Vector((5.1 * cos(rad(5 * i)), y, 5.1 * sin(rad(5 * i)))) for i in range(72)]   # noqa: E731
    solid(CORE, [hx(.52, 13.75), hx(.56, 14.2), o5(14.2), o5(13.75), hx(.52, 13.75)], SHADE, cap=False)
    ax = frame((0, 0, 0), (0, 1, 0))
    rev(CORE, [(5.0, 12.9), (11.3, 12.9), (11.7, 13.2), (11.7, 13.9), (11.0, 14.3)], ax, BRONZE, 72)
    for a in RIBS:                                                              # each rail lands on a corner of the block
        rod(CORE, tri(a, 86.0, RAIL), tri(a, 88.6, RAIL + 1.9), 1.15, BRONZE, 20, .9)
    # doors of the airlocks, set back in their frames
    for n, s in ((1, 1), (2, -1)):
        block(CORE, frame((s * (APO - .75), 45.4, .1), (s, 0, 0), (0, 0, 1)), 2.3, 1.75, .35, PALE, .05, .25)
        block(CORE, frame((s * (APO - .5), 45.4, .55), (s, 0, 0), (0, 0, 1)), .5, .5, .14, GLASS, .03, .2)
        mark(f"Airlock_{n:02d}", (s * APO, 45.4, .1), (s, 0, 0), CORE)
        for z in (-1.3,):
            rod(CORE, (s * (APO + .25), 43.8, z), (s * (APO + .25), 47.0, z), .05, BRONZE, 8)
    for a, sec in ((0, CORE), (180, "Hangar_Starboard")):
        hangar(a, sec)
    radiators()
    for q, a in enumerate((60, 120, 240, 300)):
        sec = "Engine_" + QUAD[q]
        nozzle(sec, q + 1, a)
    for q, a in enumerate((30, 150, 210, 330)):
        works = "Works_" + QUAD[q]
        p = on_block(a, 57.5)
        d = Vector((cos(rad(a)), 0, sin(rad(a))))
        # a flat seat on the rounded corner, then the turret, aft of it the thrusters and forward a shield emitter
        block(works, frame(p - d * .5, d, (0, 1, 0)), 5.0, 4.6, .9, SHADE, .15, .8)
        emitter(works, q + 3, p + d * .4, d, d + Vector((0, .9, 0)))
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


def hangar(a, sec):
    s = 1 if a == 0 else -1
    y0, y1 = DOOR_Y
    x1, z1 = APO, 3.8
    # frame that carries the force field, standing just proud of the hull
    prof = lambda g, r: [(y, z) for cy, cz, t in ((y1 + g - r, z1 + g - r, 0), (y0 - g + r, z1 + g - r, 1), (y0 - g + r, -z1 - g + r, 2), (y1 + g - r, -z1 - g + r, 3)) for y, z in ((cy + r * cos(T / 4 * (t + i / 5)), cz + r * sin(T / 4 * (t + i / 5))) for i in range(6))]   # noqa: E731
    lv = [(0, .9, x1 - .7), (.0, .9, x1 + .12), (.16, 1.0, x1 + .3), (.62, 1.3, x1 + .3), (.8, 1.4, x1 + .12), (.8, 1.4, x1 - .4)]
    V = [Vector((s * x, y, z)) for g, r, x in lv for y, z in prof(g, r)]
    F = [[k * 24 + i, k * 24 + (i + 1) % 24, (k + 1) * 24 + (i + 1) % 24, (k + 1) * 24 + i] for k in range(5) for i in range(24)]
    add(sec, V, F if s < 0 else [f[::-1] for f in F], [SHADE] * 24 + [BRONZE] * 96)
    add((sec, f"BayField_{1 if s > 0 else 2:02d}"), [Vector((s * (x1 - .25), y, z)) for y, z in prof(0, .9)], [list(range(24))[::s]], FORCE)
    K = (sec, "Hangar_Inside")
    o = [Vector(p) for p in ROOMS["Room_Cargo"]["outline"]]
    f, h = -4.3, 4.1

    def wall(p, q, z0, z1, m):
        add(K, [Vector((s * p[0], p[1], z0)), Vector((s * q[0], q[1], z0)), Vector((s * q[0], q[1], z1)), Vector((s * p[0], p[1], z1))], [[0, 1, 2, 3][::-s]], m)
    add(K, [Vector((s * p.x, p.y, f)) for p in o], [list(range(5))[::s]], SHADE)
    add(K, [Vector((s * p.x, p.y, h)) for p in o], [list(range(5))[::-s]], PEARL)
    for p, q in ((o[0], o[1]), (o[1], o[2]), (o[3], o[4]), (o[4], o[0])):
        wall(p, q, f, h, PALE)
    wall((21.3, 21.0), (21.3, y0), f, h, PALE)
    wall((21.3, y1), (21.3, 41), f, h, PALE)
    wall((21.3, y0), (21.3, y1), f, -3.8, SHADE)
    wall((21.3, y0), (21.3, y1), 3.8, h, SHADE)
    for y in (22, 26, 30, 34, 38):
        block(K, frame((s * 11.5, y, h - .12), (0, 0, 1)), 1.1, 14, .1, STAGE, .02, .1)
    block(K, frame((s * 3.0, 29, -1.25), (0, 0, 1)), 24, 2.4, .25, SHADE, .04, .1)      # the gallery at street level
    rod(K, (s * 4.15, 17.3, 0), (s * 4.15, 40.7, 0), .05, BRONZE, 8)
    for k in range(12):
        rod(K, (s * 4.15, 17.6 + k * 2.1, -1.0), (s * 4.15, 17.6 + k * 2.1, 0), .04, BRONZE, 8)
    for y in (25, 30.4, 35.8):
        block(K, frame((s * 1.75, y, .1), (s, 0, 0), (0, 0, 1)), 1.3, 3.2, .1, GLOW, .02, .15)   # the control room's windows
    for dy in (-1, 1):                                                          # landing marks
        block(K, frame((s * 13, 30.4 + dy * 5.2, f), (0, 0, 1)), .35, 11, .02, BRONZE, .005, .1)
    for i, (x, y, w) in enumerate(((7, 18.6, 1.6), (9, 18.4, 1.3), (6.2, 39.4, 1.6), (8.2, 39.6, 1.2), (8.0, 39.5, .9))):
        block(K, frame((s * x, y, f + (1.2 if i == 4 else 0)), (0, 0, 1)), w, w, 1.2, (BLUE, PALE, WARM, BLUE, PALE)[i], .06, .12)
    n = 1 if s > 0 else 2
    for t, x in (("Rest", 13), ("Approach", 62), ("Hold", 130)):
        mark(f"Dock_{n:02d}_{t}", (s * x, 30.4, f + 2.3), (-s, 0, 0), sec)
    p = Vector((s * APO, 30.4, 6.35))                                           # the tractor beam looks out over the mouth
    M = frame(p, (s, 0, 0))
    rev(sec, [(1.5, -.3), (1.5, .3), (1.3, .5), (1.1, .5), (.75, .15), (.3, .05), (0, .05)], M, [SHADE, SHADE, BRONZE, SHADE, SHADE, FIELD], 40)
    for j in range(4):
        t = T / 4 * j + T / 8
        rod(sec, M @ Vector((1.15 * cos(t), 1.15 * sin(t), .4)), M @ Vector((.5 * cos(t), .5 * sin(t), 1.0)), .09, BRONZE, 10)
    mark(f"Tractor_{n:02d}", M @ Vector((0, 0, 1.1)), (s, 0, 0), sec)
    lamp(sec, (s * APO, DOOR_Y[0] - 1.3, 5.9), (s, 0, 0), RED if s > 0 else GREEN)


STAGE = LIT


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
    rev(sec, [(2.25, 5.0), (1.6, 5.2), (.5, 5.6), (0, 5.7)], M, ENGINE, 48)
    for k in range(12):
        t = T / 12 * k
        solid(sec, [[M @ (Matrix.Rotation(t, 4, "Z") @ Vector((r, y, h))) for r, h in ((2.75, 4.3), (3.3, 4.3), (3.6, 7.0), (3.4, 7.3), (2.95, 5.4))] for y in (-.09, .09)], BRONZE)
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
        rev((sec, f"FTLCore_{k + 1:02d}"), [(0, y0), (5.6, y0), (5.6, y1), (0, y1)], ax, [DARK, FIELD, DARK], 48)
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
        psi = math.degrees(math.atan2(p.x, -(p.y - CY)))
        hatch(homes(psi, p.z), n, p, d)
    for s in (1, -1):
        for y in (50.5, 56.5):
            n += 1
            hatch(CORE, n, Vector((s * APO, y, 0)), Vector((s, 0, 0)))
    for n, s in ((3, 1), (4, -1)):                                              # two airlocks beside the petal hinges
        psi = s * math.degrees(math.atan2(31.5, 64 - 73.8))
        p = on_ball(psi, level(.1))
        d = (p - C).normalized()
        M = frame(p, d, (0, 0, 1))
        block(CORE, M @ Matrix.Translation((0, 0, -.2)), 2.9, 2.4, .36, BRONZE, .08, .45)
        block(CORE, M @ Matrix.Translation((0, 0, .02)), 2.2, 1.65, .2, PALE, .05, .25)
        block(CORE, M @ Matrix.Translation((.5, 0, .15)), .5, .5, .1, GLASS, .03, .2)
        mark(f"Airlock_{n:02d}", p + d * .2, d, CORE)


def hatch(sec, n, p, d):
    M = frame(p, d, (0, 1, 0))
    rev(sec, [(1.85, -.2), (1.85, .1), (1.7, .2), (1.5, .2), (1.46, .08)], M, [BRONZE, BRONZE, BRONZE, DARK], 36)
    rev(sec, [(1.46, .02), (1.4, .16), (.9, .24), (0, .27)], M, [PALE, PALE, PALE], 36)
    block(sec, M @ Matrix.Translation((0, 0, .17)), 2.0, .34, .12, BLUE, .03, .1)
    mark(f"Escape_{n:02d}", M @ Vector((0, 0, .4)), d, sec)


# ---------------------------------------------------------------- putting it together
def tree(nodes_open, skip=()):
    """Everything built so far, as one thing to shoot rays at."""
    V, F = [], []
    for (sec, node), (v, f, m) in GEO.items():
        if node in skip or node.startswith("BayField"):
            continue
        n = len(V)
        if node in NODES and nodes_open and "shut" not in NODES[node]:
            o = NODES[node]
            at, q = o["open"]
            v = [at + (q @ (Vector(p) - o["pivot"]) if q else Vector(p) - o["pivot"]) for p in v]
        V += v
        F += [[i + n for i in q] for q in f]
    return BVHTree.FromPolygons([tuple(p) for p in V], F)


def cone(axis, half, n):
    M = frame((0, 0, 0), axis).to_3x3()
    out = []
    for i in range(n):
        z = 1 - (1 - cos(rad(half))) * (i + .5) / n
        r = math.sqrt(1 - z * z)
        out.append(M @ Vector((r * cos(i * 2.399963), r * sin(i * 2.399963), z)))
    return out


def build():
    for k in range(6):
        petal(k)
    crown()
    spine()
    for k in range(6):
        tank(k)
    engineering()
    coil()
    sky = tree(True)

    def view(p):
        d = (p - C).normalized()
        rays = cone(d, 55, 24)
        h = sky.ray_cast(p + d * .1, d, 400)
        near = 999 if h[0] is None else h[3]
        return near > 12 and sum(sky.ray_cast(p + d * .1, v, 400)[0] is None for v in rays) / 24 >= .5
    cabins(view)
    sphere()
    if INSIDE:
        insides()
    boats()


def objects(mats, pose=True):
    """Blender objects: an empty for each section, its hull, its moving parts and its inside."""
    root = bpy.data.objects.new("CommonResolve", None)
    bpy.context.collection.objects.link(root)
    sec_ob, made = {}, {}
    for (sec, node), (v, f, m) in GEO.items():
        if sec not in sec_ob:
            e = bpy.data.objects.new(ID[sec], None)
            e.empty_display_size = .1
            e.parent = root
            bpy.context.collection.objects.link(e)
            sec_ob[sec] = e
        pivot = NODES[node]["pivot"] if node in NODES else Vector()
        name = f"{ID[sec]}_{node or 'Hull'}" if node in ("", "Inside", "Hangar_Inside") else node
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(Vector(p) - pivot) for p in v], [], f)
        used = sorted(set(m))
        for i in used:
            me.materials.append(mats[i])
        me.polygons.foreach_set("material_index", [used.index(i) for i in m])
        me.polygons.foreach_set("use_smooth", [True] * len(f))
        me.set_sharp_from_angle(angle=rad(32))
        me.update()
        ob = bpy.data.objects.new(name, me)
        ob.parent = sec_ob[sec]
        ob.location = pivot
        if node in NODES and pose:
            at, q = NODES[node]["open"]
            ob.rotation_mode = "QUATERNION"
            ob["open"] = (*at, *(q or Quaternion()))
        bpy.context.collection.objects.link(ob)
        made[(sec, node)] = ob
    for name, at, d, sec in MARKS:
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = .3
        e.location, e.parent = at, sec_ob[sec]
        e.rotation_euler = d.to_track_quat("-Y", "Z").to_euler()
        bpy.context.collection.objects.link(e)
    return root, sec_ob, made


def pose(made, is_open):
    for (sec, node), ob in made.items():
        if node in NODES:
            at, q = NODES[node]["open"]
            p = NODES[node].get("shut", NODES[node]["pivot"])
            ob.location = at if is_open else p
            ob.rotation_quaternion = (q or Quaternion()) if is_open else Quaternion()


# ---------------------------------------------------------------- what the shape has to do, measured
def check():
    both = {"open": tree(True), "closed": tree(False)}
    out = {}
    W = [(m, a) for m in LAYOUT for a in m["at"]]
    for name, t in both.items():
        free, shut, near = 0, 0, 999
        for m, a in W:
            p = on_ball(a, level(m["f"] + 1.5))
            d = (p - C).normalized()
            hit = [t.ray_cast(p + d * .3, v, 400) for v in cone(d, 55, 48)]
            clear = sum(h[0] is None for h in hit) / 48
            free += clear
            h = t.ray_cast(p + d * .3, d, 90)
            shut += h[0] is not None
            near = min(near, 999 if h[0] is None else h[3])
        out[f"windows, petals {name}"] = f"{len(W)} windows, {100 * free / len(W):.0f}% of the 110 degree view is open sky on average, {shut} have armor straight ahead, the nearest {near:.0f} m away"
    kinds = defaultdict(int)
    for m in LAYOUT:
        kinds[m["kind"]] += 2 if m["kind"] == "pair" else 1
    out["rooms on the hull"] = dict(kinds)
    out["berths"] = kinds["family"] * 4 + kinds["pair"] * 2
    dirs = cone((0, 0, 1), 180, 3000)
    for name, t in both.items():
        seen = [0] * 3000
        for n, at, d, sec in MARKS:
            if n.startswith("Muzzle"):
                base = NODES[f"Turret_{n[-2:]}"]["pivot"]
                up = Vector((0, -1, 0)) if n[-2:] in ("01", "02") else Vector((base.x, 0, base.z)).normalized()
                for i, v in enumerate(dirs):
                    if v.dot(up) > -.10 and t.ray_cast(base + up * 1.1 + v * 2.2, v, 900)[0] is None:
                        seen[i] += 1
        out[f"beams, petals {name}"] = f"{100 * sum(s > 0 for s in seen) / 3000:.1f}% of all directions covered, {100 * sum(s > 1 for s in seen) / 3000:.0f}% by two or more"
        bad = []
        for n, at, d, sec in MARKS:
            if n.startswith(("Launcher", "Escape", "RCS", "Main", "Tractor", "Dock", "Airlock", "Port_")):
                r = {"Launcher": 1.0, "Escape": 1.6, "Main": 3.0, "Dock": 0}.get(n.split("_")[0], .5)
                if n.startswith("Dock"):
                    continue
                s = d.orthogonal().normalized()
                for off in [Vector()] + [Quaternion(d, T / 8 * i) @ s * r for i in range(8)]:
                    h = t.ray_cast(at + d * .6 + off, d, 900)
                    if h[0] is not None:
                        bad.append(f"{n} ({h[3]:.0f} m)")
                        break
        out[f"paths blocked, petals {name}"] = bad or "none"
    zs = [p for v, f, m in GEO.values() for p in v]
    out["size closed"] = [[round(min(p[i] for p in zs), 1), round(max(p[i] for p in zs), 1)] for i in range(3)]
    out["triangles"] = {("insides" if "Inside" in k else "hull"): 0 for k in ("", "Inside")}
    for (s, n), (v, f, m) in GEO.items():
        out["triangles"]["insides" if "Inside" in n else "hull"] += sum(len(q) - 2 for q in f)
    surf = defaultdict(set)
    for (s, n), (v, f, m) in GEO.items():
        surf[(s, n)] |= set(m)
    out["sections"], out["surfaces"] = len({s for s, n in GEO}), sum(len(m) for m in surf.values())
    out["surfaces without insides"] = sum(len(m) for (s, n), m in surf.items() if "Inside" not in n)
    out["lifeboats"] = sum(n.startswith("Escape") for n, *_ in MARKS)
    return out


# ---------------------------------------------------------------- pictures
def stage(samples):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg, co, vo, ra = nt.nodes["Background"], nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vo.inputs["Scale"].default_value = 210
    e = ra.color_ramp.elements
    e[0].color, e[1].position, e[1].color = (1, 1, 1, 1), .05, (.0035, .005, .010, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
    nt.links.new(vo.outputs["Distance"], ra.inputs[0])
    nt.links.new(ra.outputs[0], bg.inputs[0])
    sc.render.engine, sc.cycles.device = "CYCLES", "GPU"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.use_nodes = True
    ct = sc.node_tree
    g = ct.nodes.new("CompositorNodeGlare")
    g.glare_type = "BLOOM"
    g.inputs["Strength"].default_value, g.inputs["Threshold"].default_value, g.inputs["Size"].default_value = .25, 1.2, .4
    ct.links.new(ct.nodes["Render Layers"].outputs["Image"], g.inputs["Image"])
    ct.links.new(g.outputs["Image"], ct.nodes["Composite"].inputs["Image"])


def suns(cam_dir, flip=1, fill=.35):
    """Warm key from the upper left of the picture, cool rim from behind."""
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    d = Vector(cam_dir).normalized()
    up = Vector((0, 0, 1))
    right = (-d).cross(up).normalized()                                         # picture right
    up = right.cross(-d)
    for v, e, c in ((d * .75 - right * .75 + up * .75, 4.4, (1, .95, .88)), (-d * .8 + right * .8 + up * .1, 2.6, (.45, .6, 1)), (d * .5 + right * .7 - up * .7, fill, (.6, .7, 1))):
        l = bpy.data.lights.new("Sun", "SUN")
        l.energy, l.color, l.angle = e, c, .01
        o = bpy.data.objects.new("Sun", l)
        o.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)


def camera(d, lens=60, pts=None, back=1.04, at=None, eye=None):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        bpy.context.collection.objects.link(cam)
        sc.camera = cam
    cam.data.clip_end, cam.data.clip_start, cam.data.lens = 5000, .05, lens
    d = Vector(d).normalized()
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if eye is not None:
        cam.location = Vector(eye)
        bpy.context.view_layer.update()
        return cam
    cam.location = d * 300
    bpy.context.view_layer.update()
    pts = pts or [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [x for p in pts for x in p])
    mid = sum(pts, Vector()) / len(pts)
    cam.location = mid + (loc - mid) * back
    bpy.context.view_layer.update()
    return cam


def shoot(out, name):
    bpy.context.scene.render.filepath = f"{out}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("PICTURE", name, flush=True)


def put(path, at, turn=0, keep=None):
    """A finished model as a prop."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        if o.type == "MESH" and (o.name.lower().startswith(("collision", "trigger")) or keep and not keep(o.name)):
            o.hide_render = True
    top = [o for o in new if o.parent is None]
    for o in top:
        o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ o.matrix_world
    bpy.context.view_layer.update()
    return new


def bridge_prop():
    new = put(f"{HERE}/common_resolve_bridge.glb", (0, 0, 0), keep=lambda n: not n.startswith(("Corridor", "Shutter")))
    so = next(o for o in new if o.name.startswith("Ship_Origin"))
    M = Matrix.Translation(BRIDGE_AT) @ so.matrix_world.inverted()
    for o in new:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    for s in (1, -1):
        put(f"{HERE}/good_errand.glb", (s * 13, 30.4, -4.3 + 2.26), s * math.pi / 2)
    return new


def label_points(rows):
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    out = []
    for text, p in rows:
        q = world_to_camera_view(sc, sc.camera, Vector(p))
        out.append([text, round(q.x * 1600), round((1 - q.y) * 900)])
    return out


VIEWS = {"front_open": ((.80, -.95, .42), True), "rear_open": ((.90, .80, .36), True), "front_closed": ((.80, -.95, .42), False), "rear_closed": ((.90, .80, .36), False),
         "side": ((1, 0, 0), True), "side_closed": ((1, 0, 0), False), "upside_down": ((.80, -.95, .42), True), "bow": ((.10, -1, .06), True), "bow_closed": ((.10, -1, .06), False)}


CLOSE = {"hinge": ((52, -38, 46), (30, -56, 19), 45, True), "hinge_closed": ((52, -38, 46), (30, -56, 19), 45, False), "crown": ((16, -150, 9), (0, -112, 0), 50, True), "spine": ((52, 34, 30), (4, -22, 0), 40, True),
         "petal": ((34, -150, 40), (20, -92, 22), 50, True), "bay": ((58, 18, 8), (18, 32, 0), 40, True), "stern": ((40, 140, 24), (0, 84, 0), 42, True), "aft_sphere": ((52, -8, 6), (18, -56, 0), 38, False)}


def picture(name, out, root, secs, made):
    import bmesh
    if name in CLOSE:
        eye, look, lens, is_open = CLOSE[name]
        pose(made, is_open)
        bpy.context.view_layer.update()
        d = Vector(eye) - Vector(look)
        suns(d, fill=.9)
        camera(d, lens, eye=eye)
        shoot(out, name)
        return
    if name in VIEWS:
        d, is_open = VIEWS[name]
        pose(made, is_open)
        root.rotation_euler = (0, math.pi, 0) if name == "upside_down" else (0, 0, 0)
        bpy.context.view_layer.update()
        suns(d)
        pts = [ob.matrix_world @ Vector(v.co) for (s, n), ob in made.items() if "Inside" not in n for v in list(ob.data.vertices)[::40]]
        camera(d, 85 if name.startswith("side") else 60, pts, 1.05)
        shoot(out, name)
        root.rotation_euler = (0, 0, 0)
    elif name == "cabins":
        pose(made, True)
        old = set(bpy.data.objects)
        p = on_ball(52, level(5.9 + .0))
        d = (p - C).normalized()
        side = Vector((0, 0, 1)).cross(d).normalized()
        ground = on_ball(52.0, level(-4.2 + .25)) + d * .55
        new = put(f"{HERE}/human_eva.glb", ground, math.atan2(d.x, -d.y) + math.pi)
        del new, old, side
        eye = on_ball(40, level(-3.4), R + 9.5)
        look = on_ball(57.5, level(-2.0), R + .8)
        suns(eye - look, fill=1.2)
        camera(eye - look, 30, eye=eye)
        shoot(out, name)
    elif name == "cutaway":
        whole, plans = [], []
        pose(made, True)
        for (s, n), ob in made.items():
            if s in ("Petal_UpperPort", "Petal_LowerPort", "Tank_Port", "Tank_TopPort", "Tank_BottomPort") or n.startswith("BayField"):
                ob.hide_render = True
                continue
            if s.startswith("Petal") or s.startswith("Tank"):
                continue
            whole.append((ob, ob.data))
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            ob.data = ob.data.copy()
            M = ob.matrix_world
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=M.inverted() @ Vector((0, 0, 0)), plane_no=M.inverted().to_3x3() @ Vector((1, 0, 0)), clear_outer=True)
            bm.to_mesh(ob.data)
            bm.free()
        color = dict(bridge=(.10, .25, .55), briefing=(.25, .45, .7), engine=(.8, .30, .04), medical=(.08, .45, .30), commons=(.75, .48, .06), crew_quarters=(.30, .20, .55), officer_quarters=(.50, .35, .75), cargo=(.35, .24, .15),
                     airlock=(.12, .50, .65), security=(.55, .09, .07), science_lab=(.18, .50, .10), transporter=(.70, .20, .42), hallway=(.75, .76, .78), lift=(.12, .14, .18), ladder=(.3, .33, .38))
        rows = []
        for r in PLAN["rooms"] + PLAN["connectors"]:
            z = [FLOOR[i] for i in r["stops"]] if "stops" in r else [r.get("floor", FLOOR.get(r.get("deck")))]
            lo, hi = min(z), max(z) + r["height"]
            o = [Vector(p) for p in r["outline"]]
            me = bpy.data.meshes.new(r["id"])
            n = len(o)
            F = [list(range(n)), [n + i for i in range(n)]] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
            me.from_pydata([(*p, h) for h in (lo + .02, hi - .05) for p in o], [], F)
            m = bpy.data.materials.new(r["id"])
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            c = color[r["kind"]]
            b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*c, 1)
            b.inputs["Emission Strength"].default_value = .25
            me.materials.append(m)
            ob = bpy.data.objects.new("Plan_" + r["id"], me)
            bpy.context.collection.objects.link(ob)
            plans.append(ob)
            if r["id"].startswith("Room_"):
                xs, ys = [p.x for p in o], [p.y for p in o]
                rows.append((r["id"][5:].replace("_", " "), (max(xs), (min(ys) + max(ys)) / 2, (lo + hi) / 2)))
        d = Vector((1, -.10, .16))
        suns((1, -.5, .5), fill=1.5)
        pts = [Vector((0, y, z)) for y in (-120, 120) for z in (-62, 62)]
        camera(d, 90, pts, 1.02)
        json.dump(label_points(rows), open(f"{out}/{name}.json", "w"))
        shoot(out, name)
        for ob, me in whole:
            ob.data = me
        for ob in plans:
            bpy.data.objects.remove(ob)
        for ob in made.values():
            ob.hide_render = False
    elif name == "exploded":
        pose(made, False)
        rows = []
        for s, e in secs.items():
            o = Vector()
            if s.startswith("Petal"):
                a = rad(RIBS[PETAL_NAMES.index(s[6:])])
                o = Vector((cos(a) * 40, -92, sin(a) * 40))
            elif s.startswith("Homes"):
                o = Vector((17 if "Port" in s else -17, -15 if "Fore" in s else 15, 24 if "Top" in s else -24))
            elif s.startswith("Tank"):
                a = rad(BAYS[TANK_NAMES.index(s[5:])])
                o = Vector((cos(a) * 34, 0, sin(a) * 40))
            elif s.startswith("Works"):
                a = rad((60, 120, 240, 300)[QUAD.index(s[6:])])
                o = Vector((cos(a) * 30, 0, sin(a) * 30))
            elif s.startswith("Engine"):
                a = rad((60, 120, 240, 300)[QUAD.index(s[7:])])
                o = Vector((cos(a) * 44, 44, sin(a) * 44))
            elif s == "Hangar_Starboard":
                o = Vector((-52, 0, 0))
            elif s.startswith("Coil"):
                o = Vector((0, 14 + 14 * int(s[-1]), 0))
            e.location = o
            P = [o + Vector(v) for (q, n), (V, f, m) in GEO.items() if q == s and "Inside" not in n for v in V[::30]]
            lo, hi = (Vector([g(p[i] for p in P) for i in range(3)]) for g in (min, max))
            rows.append((ID[s], (lo + hi) / 2))
        d = Vector((1, -.40, .34))
        suns(d, fill=1.6)
        bpy.context.view_layer.update()
        pts = [ob.matrix_world @ Vector(v.co) for (s, n), ob in made.items() if "Inside" not in n for v in list(ob.data.vertices)[::60]]
        camera(d, 70, pts, 1.04)
        json.dump(label_points(rows), open(f"{out}/{name}.json", "w"))
        shoot(out, name)
        for e in secs.values():
            e.location = (0, 0, 0)


def main():
    global INSIDE
    A = sys.argv[sys.argv.index("--") + 1:]
    out, what = os.path.abspath(A[0]), A[1:] or ["check"]
    os.makedirs(out, exist_ok=True)
    INSIDE = what != ["whole"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    root, secs, made = objects(materials())
    if "check" in what:
        res = check()
        json.dump(res, open(f"{out}/check.json", "w"), indent=1)
        for k, v in res.items():
            print("CHECK", k, v)
    if what == ["whole"] or "sections" in what:
        bpy.ops.export_scene.gltf(filepath=f"{out}/common_resolve{'_sections' if 'sections' in what else ''}.glb", export_apply=True, export_yup=True)
    pictures = [w for w in what if w.split(":")[0] in VIEWS or w.split(":")[0] in CLOSE or w.split(":")[0] in ("cabins", "cutaway", "exploded")]
    if pictures:
        stage(int((pictures[0].split(":") + ["96"])[1]))
        bridge_prop()
        for w in pictures:
            picture(w.split(":")[0], out, root, secs, made)


main()
