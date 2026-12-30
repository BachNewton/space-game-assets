"""Builds the Long Winter, the Rimewatch's border guardian, made for rescue under fire.

A broad keel holds the craft bay and its tractor emitters, the ship's largest space. Above it stands a cluster of
slant-cut hexagonal prisms: the core prism is all reactor and faster-than-light drive, its coil collars glowing
through two breaks in the bundle; the bridge rides ahead of it; five fixed prisms carry shelter decks, hangars,
tanks and engines; and four armored prisms slide forward on rails to shield a docking space over the bay mouth.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py
Needs kit.py beside it, and short_thaw.glb (from build_craft.py) for the launch render only.
Writes long_winter.blend, long_winter.glb and renders 1-5 and 7. Bow along -Y, port is +X, origin at the centre.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *

scene = fresh(7)
PITCH, COURSE, HOOP, RAIL_H = 10.0, 4.0, 12.0, .50    # honeycomb spacing, hull panel grid, ring frame spacing, rail height
BREAKS = ((-12, -4), (16, 28))                        # openings in the fixed modules where the coil collars sit
REACH = 70                                            # bow station of the sliding modules when the cage is formed


class Module:
    """A hexagonal prism. The bow is a plane whose tip leans toward the ship's axis."""

    def __init__(self, name, kind, ang, dist, f, bow, stern, end, slope=0.0):
        self.name, self.kind, self.ang, self.f, self.bow, self.stern, self.end = name, kind, ang, f, bow, stern, end
        self.x, self.z = dist * math.cos(math.radians(ang)), dist * math.sin(math.radians(ang))
        self.R, self.slope, self.mid = f / S3, slope, (bow + stern) / 2
        self.lean = Vector((-math.cos(math.radians(ang)), 0, -math.sin(math.radians(ang))))
        self.rails, self.shoes, self.travel = [], [], 0
        self.jets, self.guns, self.pulls, self.tubes = [], [], [], []
        self.parts = [(bow, stern)]
        if kind == "inner":
            stops = [bow, *(v for b in BREAKS for v in b), stern]
            self.parts = list(zip(stops[::2], stops[1::2]))

    def front(self, p):
        """Local y of the bow plane at a cross-section point."""
        if self.end == "bridge":                      # upright chin with the docking port, raked visor above it
            return self.bow - self.mid + .8 * max(p.z + 1, 0)
        return self.bow - self.mid + self.slope * (self.R - self.lean.dot(Vector((p.x, 0, p.z))))

    def bow_ring(self, scale, depth):
        return [Vector((p.x, self.front(p) + depth, p.z)) for p in hexring(self.f * scale, 0)]

    def cap(self):
        """Frame on the slanted bow: X level, Y up the slope, Z outward."""
        n = (-self.slope * self.lean - Vector((0, 1, 0))).normalized()
        h = Vector((0, 0, 1)).cross(n).normalized()
        return Matrix.Translation((0, self.front(Vector()), 0)) @ Matrix((h, n.cross(h), n)).transposed().to_4x4()

    def half_width(self, m, u, scale):
        best = 0
        for i in range(1, 120):
            pts = [m @ Vector((s * i * .1, u, 0)) for s in (-1, 1)]
            if any(p.x * math.cos(a) + p.z * math.sin(a) > self.f / 2 * scale for p in pts
                   for a in (math.radians(30 + 60 * j) for j in range(6))):
                break
            best = i * .1
        return best


drive = Module("FTL_DriveCore", "core", 0, 0, 9.0, -35, 43, "plain")
bridge = Module("Module_Bridge", "bridge", 0, 0, 9.6, -56, -36, "bridge")
inner = [Module(f"Module_Fixed_{n}", "inner", a, PITCH, 8.6, b, 40, e, s) for n, a, b, e, s in (
    ("UpperPort", 30, -40, "deck", .62), ("Dorsal", 90, -42, "deck", .62), ("UpperStbd", 150, -40, "deck", .62),
    ("LowerStbd", 210, -34, "hangar", 0), ("LowerPort", 330, -34, "hangar", 0))]
OUT_D = PITCH * S3 / 2 + (4.3 + 4.0 + 1.1 - PITCH / 4) / (S3 / 2)
outer = [Module(f"Module_Sliding_{n}", "outer", a, OUT_D, 8.0, b, b + 52, "deck", 1.45) for n, a, b in (
    ("Port", 0, -15), ("TopPort", 60, -31), ("TopStbd", 120, -21), ("Stbd", 180, -12))]
for o in outer:
    o.travel = o.bow + REACH
    for p in inner:
        for j in range(6):
            a = math.radians(30 + 60 * j)
            n, t = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
            d = Vector((o.x - p.x, o.z - p.z))
            clear = d.dot(n) - (p.f + o.f) / 2
            if 0 < clear < 1.3 and abs(d.dot(t)) < 6:
                off = d.dot(t) / 2
                at = (o.stern - 3, o.stern - 12)
                front, back = at[1] - o.travel - 2.0, at[0] + 2.0
                edge = p.mid + p.front(hexface(p.f, j) @ Vector((0, off, 0)))
                assert front > edge + .8 and back < p.stern, (o.name, p.name, front, edge, back)
                p.rails.append((j, off, front, back))
                o.shoes.append(((j + 3) % 6, off, at, clear))
    assert len(o.shoes) == 2, o.name


def facing(p, j):
    """How a long face sits in the bundle: 'out' (open space), 'slot' (lines an open gap) or 'in' (close to a neighbour)."""
    turn = abs((30 + 60 * j - p.ang + 180) % 360 - 180)
    if p.kind == "outer":
        return "out" if turn < 60 else "slot" if turn < 120 else "in"
    if p.kind == "inner":
        return "slot" if turn < 30 else "in"
    return "out" if p.kind == "bridge" else "in"


# ---------------------------------------------------------------- long faces
def lit_gallery(bm, m, x0, x1, half):
    """Armored wall deep in the bundle: two decks of small ports set back between heavy ribs, a few with their shutters down."""
    c, w = (x0 + x1) / 2, x1 - x0
    flat(bm, m, rect(c, 0, w, half * 2), .02, DARK)
    for t0, t1, mat in ((-half, -1.28, GREY), (-.52, .52, FROST), (1.28, half, GREY)):
        panel(bm, m, x0, x1, t0, t1, mat, .30)
    count = max(1, int(w / 1.35))
    step = w / count
    for i in range(count):
        tile(bm, m, rect(max(x0 + i * step, x0 + .14), 0, .28, half * 2), .02, .44, .06, SLATE)
    for i in range(count):
        for t in (-.90, .90):
            if random.random() < .3:
                flat(bm, m, rect(x0 + (i + .5) * step, t, step - .36, .72), .12, GREY)
            else:
                flat(bm, m, rect(x0 + (i + .5) * step, t, min(.80, step - .5), .50), .05, CABIN)


def deck_line(p, j, z):
    """Position across face j where it meets deck height z, or None."""
    a = math.radians(30 + 60 * j)
    if abs(math.cos(a)) < .1:
        return None
    t = (z - math.sin(a) * p.f / 2) / math.cos(a)
    return t if abs(t) < p.R / 2 - .75 else None


def bridge_ports(bm, m, x0, x1, half, t):
    """Deep armored ports with their shutters folded back above and below, eye line 1.6 m above the bridge deck."""
    panel(bm, m, x0, x1, -half, t - .66, FROST)
    panel(bm, m, x0, x1, t + .66, half, FROST)
    tile(bm, m, rect((x0 + x1) / 2, t, x1 - x0, 1.24), 0, .10, 0, SLATE)
    count = 2 if x1 - x0 > 3 else 1
    for k in range(count):
        x = (x0 + x1) / 2 + (k - (count - 1) / 2) * 1.85
        for b in (t + .56, t - .56):
            tile(bm, m, rect(x, b, 1.6, .14), .08, .34, .03, GREY)
        for a in (x - .78, x + .78):
            tile(bm, m, rect(a, t, .14, 1.0), .08, .30, .03, SLATE)
        tile(bm, m, rect(x, t, 1.40, .96), .09, .12, .02, CABIN)


def build_faces(bm, p):
    p.escapes, p.grabs = [], []
    half = p.R / 2 - .22 - p.R * .03
    ring = [Vector((q.x, 0, q.z)) for q in hexring(p.f, 0)]
    lo = p.mid + max(p.front(q) for q in ring)
    band = {"core": -1, "bridge": 2, "inner": 1, "outer": 1}[p.kind]
    for j in range(6):
        m = hexface(p.f, j)
        side = facing(p, j)
        armored = side == "out" and p.kind == "outer"
        rad = (p.stern - 20, p.stern - 5.5) if armored else None

        def cut(t, m=m):
            return p.front(m @ Vector((0, t, 0)))

        for n_part, (y0, y1) in enumerate(p.parts):
            start = y0 + (.9 if n_part == 0 and not p.slope else .3)
            if n_part == 0 and lo > y0 + 1:           # armor that follows the slanted bow
                start = math.ceil((lo + .5) / COURSE) * COURSE
                far = start - p.mid - .06
                k = max(0, int((far - min(cut(-half), cut(half)) - .55) / 5))
                stops = [(cut(-half) + .55, cut(half) + .55)]
                for i in range(1, k + 1):             # seams fan from the cut to the first square course
                    stops.append(tuple(v + (far - v) * i / (k + 1) for v in stops[0]))
                stops.append((far + .04, far + .04))
                for (a0, a1), (b0, b1) in zip(stops, stops[1:]):
                    if min(b0 - a0, b1 - a1) > .3:
                        tile(bm, m, [(a0, -half), (b0 - .10, -half), (b1 - .10, half), (a1, half)], 0, .18, .06, FROST)
            marks = [start] + [k * COURSE for k in range(-20, 20) if start + 1.4 < k * COURSE < y1 - 1.4] + [y1 - .3]
            for i, (a, b) in enumerate(zip(marks, marks[1:])):
                y, x0, x1 = (a + b) / 2, a - p.mid + .06, b - p.mid - .06
                tank = p.kind == "inner" and y > 28
                if p.kind == "core" and not any(b0 - 2 < y < b1 + 2 for b0, b1 in BREAKS):
                    continue                          # buried in the bundle
                if p.kind == "core":
                    panel(bm, m, x0, x1, -half, half, SLATE, .05)
                    continue
                if p.kind == "inner" and side == "slot" and not tank:       # armored, with two decks of deep windows
                    panel(bm, m, x0, x1, -half, -1.42, GREY)
                    panel(bm, m, x0, x1, -.42, .42, FROST if i % 3 else GREY)
                    panel(bm, m, x0, x1, 1.42, half, GREY)
                    for t in (-.92, .92):
                        window_run(bm, m, x0 + .1, x1 - .1, t, .8)
                    continue
                if p.kind == "inner" and not tank and side == "in" and y > -33:
                    lit_gallery(bm, m, x0, x1, half)
                    continue
                if side == "in" and p.kind == "outer":
                    if y < p.stern - 14 and i % 2 == 0:
                        lit_gallery(bm, m, x0, x1, half)
                    else:
                        panel(bm, m, x0, x1, -half, half, GREY, .10)
                    continue
                if p.kind == "outer" and side == "slot" and i == 5:         # lifeboat hatch, one on each flank
                    panel(bm, m, x0, x1, -half, half, FROST)
                    p.escapes.append(m @ Matrix.Translation(((x0 + x1) / 2, 0, .06)))
                    escape_hatch(bm, p.escapes[-1])
                    continue
                if n_part == 0 and i == band:         # one coral red marking near each bow
                    panel(bm, m, x0, x0 + .9, -half, half, FROST)
                    panel(bm, m, x0 + 1.0, x0 + 2.2, -half, half, CORAL)
                    panel(bm, m, x0 + 2.3, x1, -half, half, FROST)
                    continue
                if p.kind == "bridge" and i in (0, 1) and j in (0, 2):
                    bridge_ports(bm, m, x0, x1, half, deck_line(p, j, 1.6))
                    continue
                tone = FROST
                if rad and rad[0] < y < rad[1]:
                    panel(bm, m, x0, x1, -half, half, SLATE, .02)
                    continue
                t = deck_line(p, j, 1.5) if deck_line(p, j, 1.5) is not None else deck_line(p, j, -1.5)
                habitat = not tank and not armored and y < p.stern - 8 and t is not None and not (p.kind == "bridge" and j in (3, 5))
                if habitat and i % 5 != 4:
                    panel(bm, m, x0, x1, -half, t - .46, tone)
                    panel(bm, m, x0, x1, t + .46, half, tone)
                    window_run(bm, m, x0 + .1, x1 - .1, t)
                elif armored:                         # double-thickness plates on the faces that take the hits
                    panel(bm, m, x0, x1, -half, half, tone)
                    tile(bm, m, [(x0 + .45, -half + .5), (x1 - .45, -half + .5), (x1 - .45, half - .5), (x0 + .45, half - .5)], .17, .30, .14, tone)
                else:
                    split = 0 if t is None else t
                    if tank:                          # smooth tank jackets, one plate a course
                        panel(bm, m, x0, x1, -half, half, FROST if i % 2 else GREY)
                        continue
                    panel(bm, m, x0, x1, -half, split - .04, tone)
                    panel(bm, m, x0, x1, split + .04, half, tone)
                    if habitat and x1 - x0 > 3.5:
                        hatch(bm, m, (x0 + x1) / 2 - .2, 0)
            for k in range(-5, 5):                    # hoops: the pressure module's ring frames
                y = k * HOOP
                if p.kind != "core" and max(y0, lo) + 1 < y < y1 - 1 and not armored:
                    tile(bm, m, rect(y - p.mid, 0, .42, p.R * .98), 0, .27, .05, SLATE)
        if rad:
            radiator(bm, m, rad[0] - p.mid, rad[1] - p.mid, half)
        for rj, off, front, back in p.rails:
            if rj == j:                               # I-section rail girders; they bridge the coil breaks
                mid, length = (front + back) / 2 - p.mid, back - front
                block(bm, (mid, off, RAIL_H / 2 - .10), (length, .24, RAIL_H - .2), SLATE, m)
                block(bm, (mid, off, RAIL_H - .07), (length, .56, .14), GREY, m)
                for e in (front + .2, back - .2):
                    tile(bm, m, rect(e - p.mid, off, .3, .9), 0, RAIL_H + .12, .04, CORAL)
        for sj, off, at, clear in p.shoes:
            if sj == j:                               # bogies gripping the rail
                for s in at:
                    tile(bm, m, rect(s - p.mid, off, 3.0, 1.1), 0, clear - RAIL_H - .04, .08, SLATE)
                    for e in (-1, 1):
                        tile(bm, m, rect(s - p.mid, off + e * .46, 2.4, .16), clear - RAIL_H - .06, clear - RAIL_H + .10, .02, GREY)


# ---------------------------------------------------------------- module ends
def door_leaf(bm, c, v, h, sign, dy=0, dz=0):
    """Half of a hexagonal door (corner x, widest x, half height). Origin on its long-edge hinge."""
    at = Vector((0, dy, dz))
    pts = [Vector((-c, 0, h)), Vector((-v, 0, .03)), Vector((v, 0, .03)), Vector((c, 0, h))]
    pts = [Vector((p.x, 0, (p.z - h) * sign)) for p in pts]
    front = pts if sign > 0 else pts[::-1]            # counter-clockwise seen from the bow
    lo = [bm.verts.new(p + at) for p in front]
    hi = [bm.verts.new(p + at + Vector((0, .28, 0))) for p in front]
    bm.faces.new(lo).material_index = GREY
    bm.faces.new(hi[::-1]).material_index = SLATE
    for i in range(4):
        k = (i + 1) % 4
        bm.faces.new((lo[k], lo[i], hi[i], hi[k])).material_index = SLATE
    m = Matrix.Translation(at) @ endframe(0)
    lanes = max(1, round(c / 2.4))
    for i in range(3):                                # stiffened armor plates, the innermost row coral red
        u0 = .25 + i * (h - .45) / 3
        u1 = u0 + (h - .45) / 3 - .10
        w0, w1 = c + (v - c) * u0 / h - .18, c + (v - c) * u1 / h - .18
        for k in range(lanes):
            f0, f1 = -1 + 2 * k / lanes, -1 + 2 * (k + 1) / lanes
            g = .05 if lanes > 1 else 0
            q = [(w0 * f0 + g, -u0 * sign), (w0 * f1 - g, -u0 * sign), (w1 * f1 - g, -u1 * sign), (w1 * f0 + g, -u1 * sign)]
            tile(bm, m, q[::-1] if sign > 0 else q, 0, .12, .07, CORAL if i == 2 else FROST)
    for x in (-c * .62, c * .62):                     # hinge knuckles
        tube(bm, at + Vector((x - .45, -.06, .02 * sign)), at + Vector((x + .45, -.06, .02 * sign)), .15, SLATE, 8)


def glazed_cap(bm, p):
    """Slanted bow of a prism: shelter decks. Small thick windows sit deep between heavy armored sills."""
    m = Matrix.Translation(p.cap().col[2].to_3d() * (.02 - .75 / math.hypot(1, p.slope))) @ p.cap()
    pitch = 1.5 / m.col[1].z
    for i in range(-7, 8):
        w = p.half_width(m, abs(i * pitch) + pitch * .45, .84)
        if w < .7:
            continue
        if i % 2 == 0:
            tile(bm, m, rect(0, i * pitch, 2 * w, pitch * 1.12), 0, .52, .16, FROST)
        else:
            tile(bm, m, rect(0, i * pitch, 2 * w, pitch * .84), 0, .04, 0, DARK)
            count = max(1, round(2 * w / 1.15))
            step = 2 * w / count
            for k in range(count):
                tile(bm, m, rect(-w + (k + .5) * step, i * pitch, step - .34, pitch * .60), .03, .10, .04, CABIN)
            for k in range(count + 1):
                tile(bm, m, rect(-w + k * step, i * pitch, .16, pitch * .84), .03, .36, .03, SLATE)


def build_module(p):
    bm = bmesh.new()
    f, y0, g = p.f, p.bow - p.mid, p.f * .90
    for k, (a, b) in enumerate(p.parts):
        a, b = a - p.mid, b - p.mid
        tail = [hexring(f, b - .2), hexring(f * .97, b)]
        tail_m, cap_b = [SLATE, SLATE], GREY
        if k == len(p.parts) - 1:                     # sterns taper in to the frame or the engine mount
            tail, tail_m, cap_b = [hexring(f, b), hexring(f * .97, b + .2), hexring(f * .76, b + 1.4)], [SLATE, SLATE, GREY], SLATE
        if k:                                         # lit bulkheads face the coil breaks
            sweep(bm, [hexring(f * .97, a), hexring(f, a + .2)] + tail, [SLATE] + tail_m, (GREY, cap_b))
        elif p.end == "hangar":
            sweep(bm, [hexring(g, a + .32), hexring(g, a), hexring(f * .98, a), hexring(f, a + .35)] + tail, [DARK, SLATE, SLATE] + tail_m, (DARK, cap_b))
        elif p.end == "deck":
            sweep(bm, [p.bow_ring(.86, .75), p.bow_ring(.88, 0), p.bow_ring(.96, 0), p.bow_ring(1, .4)] + tail,
                  [DARK, FROST, FROST] + tail_m, (SLATE, cap_b))
        else:
            sweep(bm, [hexring(f * .9, a), hexring(f, a + .5)] + tail, [SLATE] + tail_m, (SLATE, cap_b))
        if p.kind == "inner":                         # glowing decks on the bulkheads around each break
            for y, stern in ((a, False), (b, True)):
                if (k == 0 and not stern) or (k == 2 and stern):
                    continue
                for u in (-2.4, 0, 2.4):
                    end, w = endframe(y, stern), 6.2 - abs(u) * .5
                    flat(bm, end, rect(0, u, w, .9), .02, DARK)
                    for b in (u - .62, u + .62):
                        tile(bm, end, rect(0, b, w + .3, .30), 0, .26, .05, FROST)
                    count = int(w / 1.3)
                    for i in range(count):
                        flat(bm, end, rect((i - (count - 1) / 2) * w / count, u, .80, .50), .05, CABIN)
                    for i in range(1, count):
                        tile(bm, end, rect((i / count - .5) * w, u, .22, .94), 0, .24, .04, SLATE)
    build_faces(bm, p)
    if p.end == "hangar":
        w = g - .06
        for s in (1, -1):
            door_leaf(bm, w / S3 / 2, w / S3, w / 2, s, y0 + .02, s * w / 2)
    elif p.end == "deck":
        glazed_cap(bm, p)
    if p.kind == "outer":                             # thrusters, beam turret, tractor and shield nodes on every sliding module
        for j in range(6):
            if facing(p, j) != "out":
                continue
            first = (30 + 60 * j - p.ang) % 360 < 180
            m = hexface(f, j) @ Matrix.Translation((-p.mid, 0, .28))      # X is now the ship's own y station
            for y, along in ((p.bow + 17.2, -1), (p.stern - 2.4, 1)):
                p.jets += thrusters(bm, m @ Matrix.Translation((y, 0, 0)), [(along, 0, .3), (0, 1, .3), (0, -1, .3), (0, 0, 1)])
            spot = m @ Matrix.Translation((p.bow + 23.2, 0, 0))
            if first == (p.ang < 90):                 # turrets on the upper faces, tractors on the lower and side ones
                p.guns += turret(bm, spot @ Matrix.Translation((1.2, 0, 0)), 1.15)
            else:
                p.pulls += tractor(bm, spot, 1.55)
            shield_node(bm, m @ Matrix.Translation((p.bow + 29.3, 0, 0)), .75)
        m = endframe(p.stern - p.mid + 1.4, True)
        docking_port(bm, m)
        for x in (-1.9, 1.9):
            tile(bm, m, rect(x, 0, .5, 1.6), 0, .12, .04, CORAL)
            running_light(bm, m @ Matrix.Translation((x, 0, .1)), WHITE)
        if p.ang in (0, 180):
            for j in (0, 5) if p.ang == 0 else (2, 3):
                running_light(bm, hexface(f, j) @ Matrix.Translation((p.bow + 20 - p.mid, 1.6 if j in (0, 3) else -1.6, .28)), RED if p.ang == 0 else GREEN)
    return finish(bm, p.name, root, (p.x, p.mid, p.z))


def visor_quad(p, k, z0, z1, i=0, c=1, trim=.55):
    """Trapezoid cell i of c between two deck heights on the raked bridge visor."""
    w = lambda z: p.R - abs(z) / S3 - trim
    return [(-w(z0) + 2 * w(z0) * i / c, z0 * k), (-w(z0) + 2 * w(z0) * (i + 1) / c, z0 * k),
            (-w(z1) + 2 * w(z1) * (i + 1) / c, z1 * k), (-w(z1) + 2 * w(z1) * i / c, z1 * k)]


def build_bridge_module(p):
    """The foremost prism: raked visor over an upright chin that carries the bow docking port."""
    bm = bmesh.new()
    R, h, xw = p.R, p.f / 2, p.R - 1 / S3

    def rim(k, depth):
        out = []
        for x, z in [(xw, -1), (R, 0), (R / 2, h), (-R / 2, h), (-R, 0), (-xw, -1), (-R / 2, -h), (R / 2, -h)]:
            q = Vector((x * k, 0, (z + 1) * k - 1))
            out.append(Vector((q.x, p.front(q) + depth, q.z)))
        return out

    back = [Vector((q.x, p.stern - p.mid, q.z)) for q in rim(1, 0)]
    rings = [[bm.verts.new(q) for q in r] for r in (rim(.95, 0), rim(1, .4), back)]
    for a, b in zip(rings, rings[1:]):
        for k in range(8):
            bm.faces.new((a[k], b[k], b[(k + 1) % 8], a[(k + 1) % 8])).material_index = SLATE
    bm.faces.new(rings[0][:6]).material_index = SLATE
    bm.faces.new([rings[0][5], rings[0][6], rings[0][7], rings[0][0]]).material_index = FROST
    bm.faces.new(rings[-1][::-1]).material_index = SLATE
    build_faces(bm, p)
    n, x = Vector((0, -1, .8)).normalized(), Vector((1, 0, 0))
    m = Matrix.Translation((0, p.front(Vector()), 0)) @ Matrix((x, n.cross(x), n)).transposed().to_4x4()
    k = 1 / m.col[1].z
    tile(bm, m, visor_quad(p, k, -.7, .30), 0, .2, .08, FROST)
    tile(bm, m, visor_quad(p, k, 3.80, 4.45), 0, .6, .16, FROST)       # brow
    tile(bm, m, visor_quad(p, k, .42, 3.6), 0, .06, 0, DARK)
    for i in range(5):                                # watch window: five armored lights, sill to brow
        a = visor_quad(p, k, .42, 3.6, i, 5)
        cx, cy = sum(v[0] for v in a) / 4, sum(v[1] for v in a) / 4
        tile(bm, m, [(cx + (v[0] - cx) * .80, cy + (v[1] - cy) * .92) for v in a], .05, .10, .02, CABIN)
    for i in range(6):                                # frames between them
        a = visor_quad(p, k, .42, 3.6, min(i, 4), 5)
        e = (a[0], a[3]) if i < 5 else (a[1], a[2])
        tube(bm, m @ Vector((*e[0], .14)), m @ Vector((*e[1], .14)), .11, SLATE, 6)
    chin = endframe(p.bow - p.mid)
    docking_port(bm, chin @ Matrix.Translation((0, -2.95, 0)))
    for s in (-1, 1):
        for z in (-2.2, -3.2):                        # approach floodlights either side of the port
            lathe(bm, chin @ Matrix.Translation((s * 2.6, z, 0)), [(0, .42), (.2, .38), (.16, .30)], [SLATE, GREY], (None, CABIN), 14)
        f = hexface(p.f, 5 if s > 0 else 3)           # twin torpedo tubes along each lower flank
        tile(bm, f, rect(-1.6, 0, 10.0, 3.1), .16, 1.25, .45, FROST)
        tile(bm, f, rect(1.4, 0, 3.0, 1.9), 1.23, 1.38, .15, CORAL)
        for t in (-.72, .72):
            a, b = f @ Vector((-6.0, t, .70)), f @ Vector((-7.6, t, .70))
            lathe(bm, pointing(a, b - a), [(0, .62), (1.45, .62), (1.6, .56), (1.6, .47), (.2, .46)], [GREY, SLATE, SLATE, DARK], (None, SIGNAL), 20)
            p.tubes.append((b, (b - a).normalized()))
        shield_node(bm, f @ Matrix.Translation((7.4, 0, .17)), .8)
    ob = finish(bm, p.name, root, (0, p.mid, 0))
    visor = empty("BridgeVisor", ob)                  # armored louvres that fold down over the watch window
    visor.matrix_local = m
    zs = [.42 + i * .815 for i in range(5)]
    for i in range(4):
        bm = bmesh.new()
        quad = [(u, v - zs[i + 1] * k) for u, v in visor_quad(p, k, zs[i] + .03, zs[i + 1], trim=.5)]
        tile(bm, Matrix(), quad, 0, .11, .03, FROST)
        tile(bm, Matrix.Rotation(math.pi, 4, "Y"), [(-u, v) for u, v in quad][::-1], 0, .02, .02, SLATE)
        tube(bm, (quad[3][0], 0, 0), (quad[2][0], 0, 0), .09, SLATE, 8)
        louvre = finish(bm, f"BridgeVisor_Louvre_{i + 1}", visor, (0, zs[i + 1] * k, .32))
        up = (math.radians(-51.3), 0, 0)                  # level when open, so they are edge-on to the watch inside
        louvre.rotation_euler = up
        down = louvre.location.copy()                     # open, they ride up and stack under the brow, clear of the view
        stack = down + Vector((0, (zs[4] - zs[i + 1]) * k, 0)) + m.to_3x3().inverted() @ Vector((0, 0, .07 * (3 - i)))
        louvre.location = stack
        t = 1 + (3 - i) * 6
        animate(louvre, "VisorShutters_Close", "rotation_euler", [(1, up), *([(t, up)] if t > 1 else []), (t + 26, (0, 0, 0))])
        animate(louvre, "VisorShutters_Close", "location", [(1, stack), (t + 16, down), (t + 26, down)])
    return ob


root = empty("LongWinter", None)
bridge.ob = build_bridge_module(bridge)
for p in (drive, *inner, *outer):
    p.ob = build_module(p)

# ---------------------------------------------------------------- keel: the craft bay and its machinery
KEEL_BOW, BAY_DEEP, DECK = -40.0, 18.0, -3.55         # mouth station, bay depth, deck height below the keel's centre
BAY = (7.25, 9.6, 4.1)                                # clear opening: corner x, widest x, half height
CRAFT_STAND = 2.25                                    # from build_craft.py: craft origin above the deck
SHAPE = [(-40, 10.2, 7.55, 4.6, -14.30), (-4, 10.2, 7.55, 4.6, -14.30), (12, 9.0, 6.5, 4.25, -13.95), (26, 6.3, 4.3, 3.65, -13.35),
         (38, 4.1, 2.6, 3.0, -12.70)]                 # station, widest x, corner x, half height, centre height


def keel_at(y):
    """Cross-section, swept smoothly from the broad bay forward to the narrow engine mount aft."""
    for a, b in zip(SHAPE, SHAPE[1:]):
        if y <= b[0]:
            i = SHAPE.index(a)
            p0, p3 = SHAPE[max(i - 1, 0)], SHAPE[min(i + 2, len(SHAPE) - 1)]
            u = max((y - a[0]) / (b[0] - a[0]), 0)
            sa = [(b[k] - p0[k]) / (b[0] - p0[0]) * (b[0] - a[0]) if i else 0 for k in range(1, 5)]
            sb = [(p3[k] - a[k]) / (p3[0] - a[0]) * (b[0] - a[0]) for k in range(1, 5)]
            h = (2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, -2 * u ** 3 + 3 * u * u, u ** 3 - u * u)
            return [h[0] * a[k] + h[1] * sa[k - 1] + h[2] * b[k] + h[3] * sb[k - 1] for k in range(1, 5)]
    return SHAPE[-1][1:]


def widehex(v, c, h, y, z, inset=.05):
    out, vs = [], [(v, 0), (c, h), (-c, h), (-v, 0), (-c, -h), (c, -h)]
    for i, p in enumerate(vs):
        for q in (vs[i - 1], vs[(i + 1) % 6]):
            out.append(Vector((p[0] + (q[0] - p[0]) * inset, y, p[1] + (q[1] - p[1]) * inset + z)))
    return out


def keel_ring(y):
    v, c, h, z = keel_at(y)
    return widehex(v, c, h, y, z)


def keel_face(j, y):
    """Frame at the middle of face j (0 upper port, 1 top, 2 upper starboard, 3 lower starboard, 4 belly, 5 lower port)."""
    ends = [(keel_ring(y + d)[(2 * j + 1) % 12] + keel_ring(y + d)[(2 * j + 2) % 12]) / 2 for d in (-.5, .5)]
    x = (ends[1] - ends[0]).normalized()
    t = (keel_ring(y)[(2 * j + 2) % 12] - keel_ring(y)[(2 * j + 1) % 12]).normalized()
    n = x.cross(t).normalized()
    return Matrix.Translation((ends[0] + ends[1]) / 2) @ Matrix((x, n.cross(x), n)).transposed().to_4x4(), \
        (keel_ring(y)[(2 * j + 2) % 12] - keel_ring(y)[(2 * j + 1) % 12]).length / 2


bm = bmesh.new()
locks = []
stops = [-39.6] + [-36 + 4 * k for k in range(19)] + [38]
rings = [widehex(BAY[1], BAY[0], BAY[2], KEEL_BOW + BAY_DEEP, -14.3), widehex(BAY[1], BAY[0], BAY[2], KEEL_BOW, -14.3),
         widehex(9.95, 7.35, 4.45, KEEL_BOW, -14.3)] + [keel_ring(y) for y in stops]
v, c, h, z = keel_at(38)
rings.append(widehex(v * .72, c * .72, h * .72, 39.4, z))
sweep(bm, rings, [GREY, CORAL, SLATE] + [SLATE] * (len(stops) - 1) + [GREY], (GREY, SLATE))
for i, (y0, y1) in enumerate(zip(stops, stops[1:])):
    if y1 - y0 < 1:
        continue
    r0, r1 = keel_ring(y0 + .06), keel_ring(y1 - .06)
    for j in range(6):
        a, b = (2 * j + 1) % 12, (2 * j + 2) % 12
        if i == 8 and j in (0, 2):                    # the hull is open here for an airlock; plate only above its porch
            ends = [keel_ring(y)[k] for y in (y0, y1) for k in (a, b)]
            doomed = [f for f in bm.faces if len(f.verts) == 4 and all(any((v.co - e).length < .02 for e in ends) for v in f.verts)]
            assert len(doomed) == 1, doomed
            bmesh.ops.delete(bm, geom=doomed, context="FACES_ONLY")
            q0, q1 = keel_ring(y0), keel_ring(y1)
            u0, u1 = (.63, 1) if j == 0 else (0, .37)
            hull = [q0[a].lerp(q0[b], u0), q1[a].lerp(q1[b], u0), q1[a].lerp(q1[b], u1), q0[a].lerp(q0[b], u1)]
            pane(bm, hull, 0, .02, SLATE)
            pane(bm, hull, .10, .18, FROST)
        cell = lambda u0, u1: [r0[a].lerp(r0[b], u0), r1[a].lerp(r1[b], u0), r1[a].lerp(r1[b], u1), r0[a].lerp(r0[b], u1)]
        flank, mid = j in (0, 2, 3, 5), (y0 + y1) / 2
        lanes = 1 if flank else 3
        if j == 1 and mid > -34:                      # under the prism cluster: plain
            pane(bm, cell(.03, .97), .0, .05, SLATE)
        elif i == 1:                                  # coral red collar round the bay mouth
            pane(bm, [p.lerp(q, .02) for p, q in zip(cell(.03, .97), cell(.97, .03))], 0, .18, CORAL)
        elif flank and -20 < mid < 12 and i % 4 != 0:
            m, half = keel_face(j, mid)               # wards and workshops: a deck of small deep windows
            t = -.55 if j in (0, 3) else .55
            pane(bm, cell(.03, .5 + t / half / 2 - .5 / half), 0, .18, FROST)
            pane(bm, cell(.5 + t / half / 2 + .5 / half, .97), 0, .18, FROST)
            window_run(bm, m, -1.85, 1.85, t)
        elif flank and mid > 14 and mid < 34:
            m, half = keel_face(j, mid)               # reactor heat goes out through armored louvres
            pane(bm, cell(.03, .97), 0, .04, HEARTH)
            for k in range(7):
                pane(bm, cell(.08 + k * .125, .08 + k * .125 + .085), 0, .17, GREY, SLATE)
        else:
            for k in range(0 if i == 8 and j in (0, 2) else lanes):
                pane(bm, cell(.03 + .94 * k / lanes + .004, .03 + .94 * (k + 1) / lanes - .004), 0, .18,
                     FROST if flank or (i + k) % 6 else GREY)
            if flank and i % 4 == 0 and 0 < i < 10:
                if i == 8 and j in (0, 2):            # crew airlocks open onto the keel's upper flanks, below the lit gaps
                    sx = 1 if j == 0 else -1
                    out = Vector((sx, 0, 0))
                    locks.append(Matrix.Translation((sx * 8.90, mid, -12.75)) @ Matrix((Vector((0, 0, 1)).cross(out), Vector((0, 0, 1)), out)).transposed().to_4x4())
                    airlock(bm, locks[-1])
                else:
                    hatch(bm, keel_face(j, mid)[0], 0, 0)
# bay interior
deck = Matrix.Translation((0, KEEL_BOW, -14.3 + DECK)) @ Matrix.Rotation(math.pi / 2, 4, "Z")     # X runs aft, Y to starboard
tile(bm, deck, rect(BAY_DEEP / 2 + .2, 0, BAY_DEEP - .5, 15.0), -.5, 0, 0, SLATE)
tile(bm, deck, rect(.62, 0, .30, 14.6), -.01, .02, 0, SIGNAL)        # floor strip of the force field frame
LANES = (3.7, -3.7)
for x in LANES:
    for s in (-1.645, 1.645):                         # coral lines where the feet go, lamps down each lane
        tile(bm, deck, rect(9, -x + s, 16.0, .12), -.01, .008, 0, CORAL)
        for k in range(8):
            tile(bm, deck, rect(1.6 + k * 2.1, -x + s * 1.35, .5, .16), -.01, .02, .01, CABIN)
    tile(bm, deck, rect(8.5, -x, .12, 1.4), -.01, .008, 0, CORAL)      # stop mark under the craft's centre
    tile(bm, deck, rect(8.5, -x, 1.4, .12), -.01, .009, 0, CORAL)
wide = widehex(BAY[1], BAY[0], BAY[2], 0, -14.3, 0)[::2]
for k in range(6):                                    # ribs and roof lamps
    y = KEEL_BOW + 1.8 + k * 3.0
    for j in (0, 1, 2):
        a, b = wide[j], wide[(j + 1) % 6]
        up = lambda y0, y1, f0, f1: [Vector((p.x, yy, p.z)) for p, yy in ((a.lerp(b, f0), y0), (a.lerp(b, f1), y0), (a.lerp(b, f1), y1), (a.lerp(b, f0), y1))]
        pane(bm, up(y - .15, y + .15, .02, .98), 0, .16, GREY, SLATE)
        if k < 5:
            for f in ((.35, .65),) if j != 1 else ((.12, .30), (.41, .59), (.70, .88)):
                pane(bm, up(y + .7, y + 2.3, *f), 0, .06, CABIN, SLATE)
wall = endframe(KEEL_BOW + BAY_DEEP) @ Matrix.Translation((0, -14.3, 0))
for x0, x1 in ((-7.0, -2.4), (-2.3, 2.3), (2.4, 7.0)):  # wall lining, washed by lamps along the cornice
    tile(bm, wall, [(x0, .75), (x1, .75), (x1, 3.9), (x0, 3.9)], 0, .06, .04, FROST)
    tile(bm, wall, rect((x0 + x1) / 2, -.62, x1 - x0, .16), 0, .10, .03, CABIN)
for x in (-6.2, 0, 6.2):                              # wide triage doors into the medical deck
    tile(bm, wall, rect(x, DECK + 1.35, 2.9, 2.7), 0, .14, .08, CORAL)
    tile(bm, wall, rect(x - .62, DECK + 1.3, 1.2, 2.4), .12, .20, .05, FROST)
    tile(bm, wall, rect(x + .62, DECK + 1.3, 1.2, 2.4), .12, .20, .05, FROST)
for x in LANES:
    tile(bm, wall, rect(x, .15, .14, 1.0), 0, .10, .02, SIGNAL)       # line-up bars for the pilot's eye
for x in (-6.6, -5.3, 5.3, 6.6):                      # the wards look out over the bay
    tile(bm, wall, rect(x, 1.9, .9, .6), 0, .10, .05, CABIN, DARK)
AFT = KEEL_BOW + BAY_DEEP
room = Matrix.Translation((0, AFT, -14.3 + 2.15))     # control room bay window over the doors, looking down both lanes
block(bm, (0, -.85, -1.02), (6.6, 1.7, .16), SLATE, room)
block(bm, (0, -.85, 1.12), (6.6, 1.7, .22), FROST, room)
tile(bm, room @ endframe(0), rect(0, 0, 6.4, 2.0), 0, .03, 0, HEARTH)
for x in (-3.2, -1.07, 1.07, 3.2):
    block(bm, (x, -1.62, .05), (.14, .14, 2.0), SLATE, room)
for x in (-3.22, 3.22):
    block(bm, (x, -.8, -.62), (.12, 1.6, .7), FROST, room)
block(bm, (0, -1.6, -.72), (6.4, .10, .5), CORAL, room)
tile(bm, room @ endframe(-1.60), rect(0, .29, 6.4, 1.5), 0, .02, 0, GLASS)
for x in (-2.1, 0, 2.1):                              # duty desks, screens and seats
    block(bm, (x, -1.15, -.55), (1.5, .5, .10), GREY, room, .03)
    block(bm, (x - .35, -1.25, -.30), (.55, .05, .34), CABIN, room)
    block(bm, (x + .35, -1.25, -.30), (.55, .05, .34), SIGNAL, room)
    block(bm, (x, -.55, -.35), (.42, .12, .75), CORAL, room, .04)
for s in (-1, 1):                                     # travelling gantry crane, parked aft and clear of the flight path
    block(bm, (s * 6.3, KEEL_BOW + 9.4, -14.3 + 3.72), (.22, 16.6, .30), SLATE)
    block(bm, (s * 6.3, AFT - 4.2, -14.3 + 3.42), (.5, 1.3, .34), CORAL, bevel=.06)
    crate = Matrix.Translation((s * 3.1, AFT - 1.3, -14.3 + DECK))     # stores between the doors, strapped down
    for dx, z, w, mat in ((-.68, 0, 1.2, FROST), (.66, 0, 1.25, GREY), (-.1, 1.02, 1.3, FROST)):
        block(bm, (dx, 0, z + .5), (w, 1.5, .98), mat, crate, .07)
        for y in (-.4, .4):
            block(bm, (dx, y, z + .5), (w + .03, .09, 1.0), CORAL if z else SLATE, crate, .02)
    for k in range(3):                                # charging and oxygen posts racked on the forward side walls
        q = Matrix.Translation((s * 8.55, KEEL_BOW + 2.0 + k * 1.1, -14.3 - 1.75)) @ Matrix.Rotation(s * math.radians(30), 4, "Y")
        block(bm, (0, 0, 0), (.24, .75, 1.7), FROST if k % 2 else GREY, q, .05)
        block(bm, (-s * .13, 0, .45), (.04, .45, .28), SIGNAL if k == 1 else CABIN, q)
block(bm, (0, AFT - 4.2, -14.3 + 3.30), (12.8, .5, .42), GREY, bevel=.05)
block(bm, (1.2, AFT - 4.2, -14.3 + 3.0), (1.1, .9, .4), CORAL, bevel=.08)
tube(bm, (1.2, AFT - 4.2, -14.3 + 2.9), (1.2, AFT - 4.2, -14.3 + 2.45), .04, SLATE)
lathe(bm, Matrix.Translation((1.2, AFT - 4.2, -14.3 + 2.25)), [(0, .08), (.1, .16), (.22, .06)], CORAL, (CORAL, CORAL), 10)
for x in (-1.0, 0, 1.0):                              # stretcher trolleys waiting by the middle door
    block(bm, (x, AFT - 1.35, -14.3 + DECK + .78), (.66, 1.9, .10), FROST, bevel=.04)
    block(bm, (x, AFT - 1.35, -14.3 + DECK + .87), (.56, 1.7, .10), CORAL, bevel=.04)
    for y in (-.75, .75):
        block(bm, (x, AFT - 1.35 + y, -14.3 + DECK + .38), (.5, .06, .74), SLATE)
sweep(bm, [widehex(BAY[1] - o, BAY[0] - o * .8, BAY[2] - o * .8, KEEL_BOW + y, -14.3) for y, o in ((.42, -.02), (.46, .10), (.58, .10), (.60, .05), (.66, .05), (.68, .10), (.80, .10), (.84, -.02))],
      [SLATE, SLATE, SIGNAL, SIGNAL, SIGNAL, SLATE, SLATE])

keel_jets, keel_guns, keel_pulls = [], [], []
for s in (1, -1):
    for z in (1, -1):                                 # four big tractor dishes frame the bay mouth, two a side
        base = Vector((s * 9.1, -36.6, -14.3 + z * 2.55))
        n = Vector((s * .5 * S3, 0, z * .5))
        tube(bm, base - n * .4, base + n * 1.5, .55, SLATE, 10)
        hub = base + n * 1.55
        lathe(bm, pointing(hub + Vector((0, 2.0, 0)), (0, -1, 0)), [(0, .5), (.5, 1.15), (2.3, 1.25), (2.5, 1.1)], [GREY, FROST, SLATE], (SLATE, SLATE), 12)
        keel_pulls += tractor(bm, pointing(hub + Vector((0, -.45, 0)), (-s * .04, -1, -z * .02)), 1.35)
    upper, lower = (0, 5) if s > 0 else (2, 3)
    for y in (-28, 12.5):
        shield_node(bm, keel_face(upper, y)[0] @ Matrix.Translation((0, 0, .17)), .8)
    m, _ = keel_face(lower, -31.0)                    # maneuvering clusters low on the keel, fore and aft
    keel_jets += thrusters(bm, m @ Matrix.Translation((0, 0, .17)), [(0, -1 if s > 0 else 1, .3), (0, 0, 1)])
    m, _ = keel_face(lower, 35.6)
    keel_jets += thrusters(bm, m @ Matrix.Translation((0, 0, .17)), [(0, -1 if s > 0 else 1, .3), (0, 0, 1)])
    running_light(bm, keel_face(upper, -33.0)[0] @ Matrix.Translation((0, 0, .17)), RED if s > 0 else GREEN)
keel_guns += turret(bm, keel_face(4, -18)[0] @ Matrix.Translation((0, 0, .17)), 1.3)
keel_guns += turret(bm, keel_face(4, 9)[0] @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((0, 0, .17)), 1.3)
grabs, walk = [], []
for j, low, u in ((0, 5, .93), (2, 3, .07)):          # one unbroken rail each side, bay mouth to keel engine
    ys = [-34 + 4 * k for k in range(18)]
    outs = [keel_face(j, y)[0].col[2].to_3d() for y in ys]
    edge = lambda y, f: keel_ring(y)[2 * j + 1].lerp(keel_ring(y)[2 * j + 2], f)
    tops = safety_rail(bm, [edge(y, u) + n * .15 for y, n in zip(ys, outs)], outs)
    grabs += list(zip(tops, outs))[1::3]
    if j == 0:                                        # boots go just below the rail
        walk = [(edge(y, u - .16) + n * .19, n) for y, n in zip(ys, outs)]
    side = keel_ring(-12)                             # and one down over the turn of the hull to the belly lance
    over = [side[2 * j + 1].lerp(side[2 * j + 2], f if j == 0 else 1 - f) for f in (.93, .5, .05)]
    under = [side[(2 * low + 2) % 12 if low == 5 else 2 * low + 1].lerp(side[2 * low + 1 if low == 5 else 2 * low + 2], f) for f in (.06, .5, .95)]
    outs = [keel_face(j, -12)[0].col[2].to_3d()] * 3 + [keel_face(low, -12)[0].col[2].to_3d()] * 3
    tops = safety_rail(bm, [p + n * .15 for p, n in zip(over + under, outs)], outs)
    grabs += [(tops[1], outs[1]), (tops[4], outs[4])]
keel = finish(bm, "Keel_CraftBay", root)
half_deck = BAY[1] + DECK * (BAY[1] - BAY[0]) / BAY[2]
FIELD = field_material()
bay_field("BayField_01", root, [Vector((x, KEEL_BOW + .63, z - 14.3)) for x, z in
          ((half_deck, DECK), (BAY[1], 0), (BAY[0], BAY[2]), (-BAY[0], BAY[2]), (-BAY[1], 0), (-half_deck, DECK))], FIELD)

bm = bmesh.new()                                      # rails on the bridge roof, for tending the watch-lamp
roof = bridge.f / 2 + .15
for x in (-2.35, 2.35):
    tops = safety_rail(bm, [Vector((x, y, roof)) for y in (-50.2, -47, -44)], [Vector((0, 0, 1))] * 3)
    grabs += [(t, Vector((0, 0, 1))) for t in tops[::2]]
finish(bm, "BridgeRoofRails", root)
for i, lock in enumerate(locks):
    nozzle_empty(f"Airlock_{i + 1:02d}", root, lock @ Vector((0, 0, 1.3)), lock.col[2].to_3d())
    bm = bmesh.new()
    airlock_door(bm)
    d = finish(bm, f"AirlockDoor_{i + 1:02d}", root)
    collider(f"Collision_AirlockDoor_{i + 1:02d}", d, box_points((0, 0, 1.33), (1.46, 2.40, .13)))
    d.matrix_basis = lock
    home = d.location.copy()
    animate(d, f"Airlock_{i + 1:02d}_Open", "location", [(1, home), (8, home), (45, home + lock.to_3x3() @ Vector((1.6, 0, 0)))])
for p in outer:                                       # a rail along the crest of each sliding module, past lance and tractor
    bm = bmesh.new()
    n = Vector((math.cos(math.radians(p.ang)), 0, math.sin(math.radians(p.ang))))
    tops = safety_rail(bm, [n * (p.f / S3 - .22) + Vector((0, p.bow + 18 + 5 * k - p.mid, 0)) for k in range(7)], [n] * 7, .62)
    finish(bm, p.name.replace("Module", "Rail"), p.ob)
    p.grabs = [(t, n) for t in tops[::3]]

# ---- trunk joining the keel to the core: lifts, power and structure
bm = bmesh.new()
sweep(bm, [hexring(4.2, -33.5, 0, -7.15), hexring(4.4, -33, 0, -7.15), hexring(4.4, 39, 0, -7.15), hexring(4.2, 39.4, 0, -7.15)], [SLATE] * 3, (SLATE, SLATE))
nose = Matrix.Translation((0, 0, -7.15)) @ endframe(-33.5)
tile(bm, nose, [(1.95 * p[0], 1.95 * p[1]) for p in hexagon(1)], 0, .16, .10, CORAL)
tile(bm, nose, [(1.72 * p[0], 1.72 * p[1]) for p in hexagon(1)], .12, .24, .08, FROST)
hatch(bm, nose, 0, 0, .22)
for y in range(-30, 40, 6):
    block(bm, (0, y, -4.75), (3.0, 1.2, .6), SLATE)
    block(bm, (0, y, -9.6), (4.6 if y < 20 else 3.0, 1.6, 1.0), GREY, bevel=.15)
finish(bm, "KeelTrunk", root)


# ---------------------------------------------------------------- faster-than-light drive
def turned(f, y, floor=False):
    """Hexagon ring rolled 30 degrees so its corners reach into the open slots; coil collars are cut flat above the keel."""
    ring = [Matrix.Rotation(math.radians(30), 3, "Y") @ q for q in hexring(f, y)]
    return [Vector((q.x, q.y, max(q.z, -9.45 * f / 22.2))) for q in ring] if floor else ring


COILS, glows = [-10, -6, 18, 22, 26], []
for i, y in enumerate(COILS):
    bm = bmesh.new()
    prof = [(9.4, -1.3), (20.4, -1.3), (22.2, -1.0), (22.2, -.42), (18.8, -.42), (18.8, .42), (22.2, .42), (22.2, 1.0), (20.4, 1.3), (9.4, 1.3)]
    sweep(bm, [turned(f, d, True) for f, d in prof], [SLATE, GREY, FROST, DARK, DARK, DARK, FROST, GREY, SLATE])
    for k in (0, 1, 2, 3):
        a, b = math.radians(60 * k), math.radians(30 + 60 * (k if k < 3 else 5))
        n, t = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
        c = Vector((math.cos(b), 0, math.sin(b)))
        for s in (-1, 1):
            up = Vector((0, s, 0))
            for u in (-3.4, -1.7, 0, 1.7, 3.4):       # coil clamps on both flanges
                m = Matrix.Translation(n * 8.2 + t * u + up * 1.28) @ Matrix((n, up.cross(n), up)).transposed().to_4x4()
                tile(bm, m, rect(0, 0, 2.6, .5), 0, .22, .06, CORAL if u == 0 else GREY)
            tube(bm, c * 5.4 + up * 1.42, c * 11.2 + up * 1.42, .16, CORAL, 8)      # power feeds from the reactor
    finish(bm, f"FTL_Collar_{i + 1:02d}", root, (0, y, 0))
    bm = bmesh.new()                                  # glow winding, sunk in its groove until the drive charges
    sweep(bm, [turned(f, d, True) for f, d in ((18.6, -.38), (22.0, -.38), (22.0, .38), (18.6, .38))], [SIGNAL] * 3)
    glows.append(finish(bm, f"FTL_CoilGlow_{i + 1:02d}", root, (0, y, 0)))
bm = bmesh.new()                                      # aft emitter: three field rings stepping down a heavy spine
m = pointing((0, 0, 0), (0, 1, 0))
RINGS = ((2.2, 5.6), (5.8, 5.0), (9.4, 4.3))
lathe(bm, m, [(0, 3.4), (.6, 3.4), (.7, 2.6), (13.0, 1.5), (13.5, .7)], [SLATE, SLATE, GREY, CORAL], (None, SIGNAL), 24)
for h, r in RINGS:
    sweep(bm, [turned(f, h + d) for f, d in ((3.6, -.9), (r * 1.75, -.9), (r * 2, -.6), (r * 2, -.3), (r * 1.72, -.3), (r * 1.72, .3),
                                              (r * 2, .3), (r * 2, .6), (r * 1.75, .9), (3.6, .9))],
          [SLATE, GREY, FROST, DARK, DARK, DARK, FROST, GREY, SLATE])
    for k in range(6):                                # cooling fins between the rings
        block(bm, (r * .62, 0, h + 1.7), (r * .55, .22, 1.7), GREY, m @ Matrix.Rotation(math.radians(60 * k), 4, "Z"))
finish(bm, "FTL_Emitter", root, (0, 44.0, 0))
for i, (h, r) in enumerate(RINGS):
    bm = bmesh.new()
    sweep(bm, [turned(f, d) for f, d in ((r * 1.7, -.27), (r * 1.98, -.27), (r * 1.98, .27), (r * 1.7, .27))], [SIGNAL] * 3)
    glows.append(finish(bm, f"FTL_EmitterGlow_{i + 1:02d}", root, (0, 44 + h, 0)))
nozzle_empty("FTL_01", root, (0, 57.5, 0), (0, 1, 0))

# ---------------------------------------------------------------- ladder frame, gangways, thrust frame, antennas
bm = bmesh.new()
for p in inner:
    j = next(j for j in range(6) if facing(p, j) == "slot")
    m = Matrix.Translation((p.x, 0, p.z)) @ hexface(p.f, j)
    for s in (-1, 1):                                 # longerons run the ship's length and bridge both coil breaks
        block(bm, (5, s * 2.05, .40), (68, .34, .80), SLATE, m)
        block(bm, (5, s * 2.05, .84), (67.6, .14, .08), GREY, m)
    for y in (-28, -18, 0, 8, 31, 39.4):
        tile(bm, m, rect(y, 0, .5, 3.8), .15, .72, .04, SLATE)
    for y in (-12, -4, 16, 28):
        block(bm, (y, 0, .45), (.4, 3.8, .5), CORAL, m)
    for s in (-1, 1):
        tube(bm, m @ Vector((29.5, -s * 1.9, .55)), m @ Vector((39, s * 1.9, .55)), .1, GREY)
        tube(bm, m @ Vector((28.4, s * .95, .38)), m @ Vector((40.4, s * .95, .38)), .17, GREY, 8)
    if p.ang == 90:
        docking_port(bm, m @ Matrix.Translation((-22.5, 0, .17)))
for k in (0, 1, 2, 3):                                # gangways between neighbouring fixed modules
    a = math.radians(60 * k)
    n, t = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
    for y in (-30, -16, 6):
        lathe(bm, pointing(n * (PITCH * S3 / 2) + Vector((0, y, 0)) - t * .72, t),
              [(0, 1.45), (.2, 1.45), (.22, 1.2), (.5, 1.2), (.52, 1.3), (.92, 1.3), (.94, 1.2), (1.22, 1.2), (1.24, 1.45), (1.44, 1.45)],
              [CORAL, SLATE, GREY, GREY, FROST, GREY, GREY, SLATE, CORAL], n=12)
for k in (0, 1, 2, 3, 5):                             # mounts tying them to the core
    for y in (-30, -16, 0, 12, 32):
        tile(bm, hexface(drive.f, k), rect(y, 0, 1.2, 3.6), 0, PITCH - 4.3 - 4.5, 0, SLATE)
finish(bm, "LadderFrame", root)
bm = bmesh.new()


def node(r, deg, y):
    return Vector((r * math.cos(math.radians(deg)), y, r * math.sin(math.radians(deg))))


for d0 in (330, 30, 90, 150, 210):
    d1 = d0 + 60
    tube(bm, node(3.2, d0, 42.6), node(7.9, d0, 42.6), .3, SLATE, 8)
    tube(bm, node(12.6, d0, 42.6), node(12.0, d0, 40.0), .26, SLATE, 8)
    tube(bm, node(12.6, d0, 45.4), node(11.6, d0, 44.0), .22, SLATE, 8)
    if d0 != 210:
        for y in (42.6, 45.4):
            tube(bm, node(12.6, d0, y), node(12.6, d1, y), .24, SLATE, 8)
    for f in (0, .5, 1) if d0 != 210 else (0,):
        a = node(12.6, d0, 42.6).lerp(node(12.6, d1, 42.6), f)
        tube(bm, a, a + Vector((0, 2.8, 0)), .16, GREY)
        if f < 1 and d0 != 210:
            tube(bm, a, node(12.6, d0, 45.4).lerp(node(12.6, d1, 45.4), f + .5), .12, GREY)
for s in (-1, 1):                                     # the ring closes through the keel's stern
    for y in (42.6, 45.4):
        tube(bm, node(12.6, 270 + 60 * s, y), (s * 2.4, 39.0 if y < 45 else 41.0, -12.3), .24, SLATE, 8)
for x in (-1, 1):                                     # antenna masts on the aft frame, clear of the sliding modules
    base = node(12.6, 90, 42.6).lerp(node(12.6, 90 - 60 * x, 42.6), .5)
    tube(bm, base, base + Vector((x * 1.2, 0, 9.5)), .14, GREY)
    tube(bm, base + Vector((0, 2.8, 0)), base + Vector((x * .7, 0, 5.2)), .09, GREY)
    for h in (6.4, 7.6, 8.8):
        c = base + Vector((x * 1.2 * h / 9.5, 0, h))
        tube(bm, c - Vector((0, 1.0, 0)), c + Vector((0, 1.0, 0)), .06, SLATE)
top = node(12.6, 90, 44)                              # steerable high-gain dish between them
tube(bm, top - Vector((0, 1.4, 0)), top + Vector((0, 1.4, 0)), .22, SLATE, 8)
tube(bm, top, top + Vector((0, 0, 5.4)), .2, GREY, 8)
dish = pointing(top + Vector((0, 0, 6.1)), (0, -.5, 1))
lathe(bm, dish, [(-.75, .35), (-.35, .5), (.45, 2.1), (.50, 2.1), (-.15, .5)], [SLATE, FROST, GREY, GREY], (SLATE, GREY), 24)
tube(bm, dish @ Vector((0, 0, -.1)), dish @ Vector((0, 0, 1.3)), .07, SLATE)
finish(bm, "ThrustFrame", root)

# ---------------------------------------------------------------- six sublight engines: five fixed modules and the keel
mounts = [(p.name.split("_")[-1], p.x, p.stern + 1.38, p.z) for p in inner] + [("Keel", 0, 39.38, SHAPE[-1][4])]
for i, (label, x, y, z) in enumerate(mounts):
    bm = bmesh.new()
    m = pointing((0, 0, 0), (0, 1, 0))
    lathe(bm, m, [(0, 2.1), (.35, 2.1), (.4, 1.75), (3.0, 1.75), (3.3, 1.35), (3.6, 1.35)], [SLATE, SLATE, GREY, SLATE, DARK], (SLATE, SLATE), 18)
    for k in range(6):                                # access covers and feed pipes round the pump housing
        r = m @ Matrix.Rotation(math.pi / 3 * k, 4, "Z")
        tile(bm, r @ Matrix.Translation((1.70, 0, 1.7)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), rect(0, 0, 1.7, .8), 0, .28, .06, FROST if k % 2 else SLATE)
        tube(bm, r @ Vector((1.6, .85, .3)), r @ Vector((1.25, .7, 4.3)), .09, GREY)
    bell = [(3.55, 1.0), (3.9, 1.05), (4.4, 1.5), (5.2, 1.95), (6.2, 2.25), (7.4, 2.4)]
    lathe(bm, m, bell + [(7.4, 2.28)] + [(h, r - .13) for h, r in bell[::-1][1:5]],
          [SLATE, GREY, SLATE, GREY, GREY, CORAL, SLATE, DARK, DARK, SIGNAL], (None, DARK), 22)
    for h, r in ((4.75, 1.72), (5.7, 2.13), (6.75, 2.34)):
        lathe(bm, m, [(h - .09, r - .06), (h - .07, r + .1), (h + .07, r + .1), (h + .09, r)], SLATE, n=18)
    finish(bm, f"Engine_{label}", root, (x, y, z))
    bm = bmesh.new()                                  # plume core, drawn back into the throat until ignition
    lathe(bm, m, [(0, .8), (.8, 1.25), (1.7, 1.45), (2.4, .9), (2.9, .3)], SIGNAL, (SIGNAL, SIGNAL), 24)
    g = finish(bm, f"Engine_{label}_Glow", root, (x, y + 4.2, z))
    g.scale = (.6, .30, .6)
    t = 1 + (i % 3) * 4
    animate(g, "Drive_Ignite", "scale", [(1, (.6, .30, .6)), (t + 12, (.85, .6, .85)), (t + 20, (.7, .45, .7)), (t + 45, (1.1, 1.05, 1.1))])
    nozzle_empty(f"Main_{i + 1:02d}", root, (x, y + 7.4, z), (0, 1, 0))

# marked points; each -Y axis runs along the exhaust, line of fire or pull line
marks = {"RCS": [], "Muzzle": [], "Tractor": [], "Launcher": []}
for p in (bridge, *outer):
    for kind, pts in (("RCS", p.jets), ("Muzzle", p.guns), ("Tractor", p.pulls), ("Launcher", p.tubes)):
        marks[kind] += [(p.ob, *q) for q in pts]
marks["RCS"] += [(keel, *q) for q in keel_jets]
marks["Muzzle"] += [(keel, *q) for q in keel_guns]
marks["Tractor"] = [(keel, *q) for q in keel_pulls] + marks["Tractor"]
for kind, pts in marks.items():
    for i, (owner, at, d) in enumerate(pts):
        nozzle_empty(f"{kind}_{i + 1:02d}", owner, at, d)
grabs += [(node(12.6, d, 45.4), node(1, d, 0)) for d in (330, 30, 90, 150, 210)]       # the thrust frame leads on to the drive
places = [(root, *g) for g in grabs] + [(p.ob, *g) for p in outer for g in p.grabs]
for i, (owner, at, out) in enumerate(places):
    nozzle_empty(f"Grab_{i + 1:02d}", owner, at, out)
for i, (at, out) in enumerate(walk):                  # magnetic-boot route along the port side of the keel
    nozzle_empty(f"Walk_01_{i + 1:02d}", root, at, out)
exits = [(p.ob, e) for p in outer for e in p.escapes]
for i, (owner, e) in enumerate(exits):
    nozzle_empty(f"Escape_{i + 1:02d}", owner, e @ Vector((0, 0, .45)), e.col[2].to_3d())
hexagon_area = lambda f: S3 / 2 * f * f
living = sum(hexagon_area(p.f - .8) * (a1 - a0) for p in inner for a0, a1 in ((p.bow + 2, -12), (-4, 16)))
wards = sum(hexagon_area(p.f - .8) * (p.stern - p.bow - 6) for p in outer)
decks = hexagon_area(bridge.f - .8) * 17 + sum(2 * (keel_at(y)[0] + keel_at(y)[1] - .8) * (keel_at(y)[2] - .4) for y in range(-21, 14))
print(f"CHECK room m3: fixed modules {living:.0f}, sliding wards {wards:.0f}, bridge and keel decks {decks:.0f}; half usable without wards "
      f"{(living + decks) / 2:.0f} = {(living + decks) / 84:.0f} each for 42; lifeboat {wards / 768:.1f} each for 96; escapes {len(exits)}, grabs {len(places)}")
print("CHECK fittings", {k: len(v) for k, v in marks.items()})

# ---------------------------------------------------------------- bay doors and docking data
c, v, h = (q - .03 for q in BAY)
for s, label in ((1, "Upper"), (-1, "Lower")):
    bm = bmesh.new()
    door_leaf(bm, c, v, h, s)
    d = finish(bm, f"BayDoor_{label}", root, (0, KEEL_BOW + .02, -14.3 + s * h))
    collider(f"Collision_BayDoor_{label}", d, [Vector((x, y, z * s)) for y in (-.12, .3) for x, z in ((-c, 0), (c, 0), (v, .05 - h), (-v, .05 - h))])
    animate(d, "BayDoor_Open", "rotation_euler", [(1, (0, 0, 0)), (70, (math.radians(-100 * s), 0, 0))])
for i, x in enumerate(LANES):                         # craft fly in nose first, so their forward is +Y here
    rest = Vector((x, KEEL_BOW + 8.5, -14.3 + DECK + CRAFT_STAND))
    empty(f"Dock_{i + 1:02d}_Rest", root, rest, 180)
    empty(f"Dock_{i + 1:02d}_Approach", root, rest + Vector((0, -32, .6)), 180)
    empty(f"Dock_{i + 1:02d}_Hold", root, rest + Vector((x * 1.2, -58, -5)), 180)
    collider(f"Trigger_{i + 1:02d}", root, box_points((x, KEEL_BOW + 8.5, -14.3), (6.6, 15, 6.6)))
empty("Port_01", root, (0, bridge.bow - COLLAR, -2.95))                 # bow collar
nozzle_empty("Port_02", root, (0, -22.5, PITCH + 4.3 + .17 + COLLAR), (0, 0, 1))        # dorsal collar, mating face up
for i, p in enumerate(outer):                         # stern collars, one to each lifeboat module
    nozzle_empty(f"Port_{i + 3:02d}", p.ob, (0, p.stern - p.mid + 1.4 + COLLAR, 0), (0, 1, 0))

# ---------------------------------------------------------------- watch-lamp, steered from the bridge below it
LAMP = Vector((0, -42.6, bridge.f / 2 + .12))
bm = bmesh.new()
lathe(bm, Matrix.Identity(4), [(0, 1.9), (.35, 1.8), (.4, 1.3), (.9, 1.25)], [SLATE, GREY, GREY], (None, SLATE), 24)
finish(bm, "WatchLampBase", root, LAMP)
pivot = empty("WatchLampPivot", root, LAMP + Vector((0, 0, .92)))
bm = bmesh.new()
lathe(bm, Matrix.Identity(4), [(0, 1.15), (.2, 1.15), (.25, 1.0)], GREY, (SLATE, GREY), 24)
for x in (-1.02, 1.02):
    tile(bm, Matrix.Translation((x, 0, .2)), rect(0, 0, .18, .8), 0, 1.35, .02, SLATE)
    tube(bm, (x * .8, 0, 1.25), (x * 1.2, 0, 1.25), .2, GREY, 10)
sweep(bm, [[Vector((r * math.cos(2 * math.pi * k / 24), y, 1.25 + r * math.sin(2 * math.pi * k / 24))) for k in range(24)]
           for y, r in ((-1.1, .66), (-1.3, .70), (-1.3, .86), (-.45, .86), (-.4, .76), (.5, .76), (.85, .5))],
      [DARK, FROST, FROST, CORAL, SLATE, GREY], (CABIN, SLATE))
finish(bm, "WatchLampHead", pivot)
empty("WatchLamp_Beam", pivot, (0, -1.3, 1.25))       # the game's searchlight goes here, shining along -Y

# ---------------------------------------------------------------- collision
collider("Collision_Bridge", bridge.ob, [Vector((q.x, y, q.z)) for q in hexring(bridge.f + .4, 0)
                                         for y in (bridge.front(q) - .3, bridge.stern - bridge.mid)])
collider("Collision_Drive", root, [v for y in (-35, 57.5) for v in hexring(drive.f + 1, y)])
for p in (*inner, *outer):
    collider("Collision_" + "_".join(p.name.split("_")[1:]), p.ob,
             [Vector((q.x, y, q.z)) for q in hexring(p.f + .5, 0) for y in (p.front(q), p.stern - p.mid + 1.4)])
for label, x, y, z in mounts:
    collider(f"Collision_Engine_{label}", root, [Vector((x + r * math.cos(math.pi / 4 * k), y + h, z + r * math.sin(math.pi / 4 * k)))
                                                 for h, r in ((0, 2.3), (7.5, 2.6)) for k in range(8)])
LOCK_FORE, LOCK_AFT = -9.7, -2.3                      # the keel is solid except for the airlock rooms and their corridors


def keel_block(name, y0, y1, *cuts):
    hull_block(name, keel, [q for y in (y0, y1) for q in keel_ring(y)], *cuts)


keel_block("Collision_KeelMid", KEEL_BOW + BAY_DEEP + .05, LOCK_FORE)
collider("Collision_KeelAft", keel, [q for y in (LOCK_AFT, 12, 26, 39) for q in keel_ring(y)])
UP, PORT = Vector((0, 0, 1)), Vector((1, 0, 0))
keel_block("Collision_LocksAbove", LOCK_FORE, LOCK_AFT, (UP * -11.45, UP))
keel_block("Collision_LocksBelow", LOCK_FORE, LOCK_AFT, (UP * -13.97, -UP))
keel_block("Collision_LocksCore", LOCK_FORE, LOCK_AFT, (UP * -11.45, -UP), (UP * -13.97, UP), (PORT * 4.5, -PORT), (PORT * -4.5, PORT))
for side, s in (("Port", 1), ("Stbd", -1)):
    for end, y0, y1 in (("Fore", LOCK_FORE, -7.72), ("Aft", -4.28, LOCK_AFT)):
        keel_block(f"Collision_Lock{side}{end}", y0, y1, (UP * -11.45, -UP), (UP * -13.97, UP), (PORT * s * 6.5, PORT * s))
for j in range(6):                                    # bay walls, with the mouth left open
    a, b = wide[j], wide[(j + 1) % 6]
    n = Vector((a.z - b.z, 0, b.x - a.x)).normalized()
    n = n if n.dot(a + b - Vector((0, 0, -28.6))) > 0 else -n
    collider(f"Collision_BayWall_{j + 1}", keel, [Vector((p.x, y, p.z)) + n * o for p in (a, b) for y in (KEEL_BOW, KEEL_BOW + BAY_DEEP) for o in (.02, .45)])
collider("Collision_BayFloor", keel, box_points((0, KEEL_BOW + BAY_DEEP / 2 + .2, -14.3 + DECK - .27), (15, BAY_DEEP - .5, .5)))

unwrap(root)
check_propulsion(root, 40)
for p in outer:                                       # a lifeboat has to fly on its own
    check_propulsion(p.ob, 15)

# ---------------------------------------------------------------- clips
animate(pivot, "WatchLamp_Sweep", "rotation_euler",
        [(1 + f, (math.radians(3) * math.sin(4 * math.pi * f / 240), 0, math.radians(48) * math.sin(2 * math.pi * f / 240)))
         for f in range(0, 241, 8)])
for i, p in enumerate(outer):                         # one module after another, port round to starboard
    home, t = p.ob.location.copy(), 1 + i * 12
    ahead = home - Vector((0, p.travel, 0))
    animate(p.ob, "ShelterCage_Extend", "location", [(1, home), *([(t, home)] if i else []), (t + 75, ahead), (120, ahead)])
for i, g in enumerate(glows):                         # charge runs bow to stern with a flutter, then holds
    rest = (.90, 1, .90)
    g.scale = rest
    t = 1 + i * 5
    animate(g, "FTL_Charge", "scale", [(1, rest), (t + 8, (.95, 1, .95)), (t + 16, (.92, 1, .92)), (t + 40, (1, 1.04, 1)), (90, (1, 1.04, 1))])
export("long_winter.glb", root)
size = corners(visible_meshes(root))
print("BUILD OK ship triangles", triangles(root), "size", [round(max(q[i] for q in size) - min(q[i] for q in size), 1) for i in range(3)])

# ---------------------------------------------------------------- renders
stage = Stage()
scene.frame_start, scene.frame_end = 1, 241
for y in (-8, 22):                                    # stand-ins for the light the glowing decks would throw
    for a in (30, 90, 150, 210, 330):
        stage.point((12.4 * math.cos(math.radians(a)), y + 2, 12.4 * math.sin(math.radians(a))), 1500, (1, .5, .2), 1.5)
for x in LANES:
    stage.point((x, KEEL_BOW + 7, -12), 900)
stage.point((0, KEEL_BOW + 15, -11.6), 500)
body = visible_meshes(root)
KEYS = ((-.25, -1.0, .85), (.5, .9, .35))
SHOTS = {
    "1_hero": (((.95, -1.0, .36), *KEYS), (), 1),
    "2_top": (((0, -.001, 1), (.8, -.4, .7), (-.9, .4, .1)), (), 1),
    "3_side": (((1, 0, .06), (.6, -.6, .8), (-.2, .9, -.3)), (), 1),
    "4_rear": (((-.80, 1.0, .36), (-.9, .25, .8), (.8, -.3, .2)), ("Drive_Ignite", "FTL_Charge"), 90),
    "5_below": (((.95, -1.0, -.40), (.3, -1.0, .1), (-.6, .3, .8)), ("ShelterCage_Extend", "BayDoor_Open"), 120),
}
for name, (view, clips, f) in SHOTS.items():
    if wanted(name):
        only(*clips)
        scene.frame_set(f)
        bpy.context.view_layer.update()
        stage.frame_up(*view, corners(body), .04, (0, 0, math.pi / 2) if name == "2_top" else None)
        stage.shoot(name)
if wanted("7_launch") and os.path.exists(os.path.join(HERE, "short_thaw.glb")):
    only("BayDoor_Open")
    scene.frame_set(70)
    ours = set(bpy.data.objects)
    for x, y, z, turn, parked in ((-1.5, -61, -13.4, 14, False), (LANES[0], KEEL_BOW + 8.5, -14.3 + DECK + CRAFT_STAND, 180, True)):
        craft = bring_in("short_thaw.glb")
        craft.location, craft.rotation_euler = (x, y, z), (0, 0, math.radians(turn))
        for ob in craft.children_recursive if parked else ():
            for tr in ob.animation_data.nla_tracks if ob.animation_data else ():
                tr.mute = not tr.name.startswith("Gear_Deploy")
    scene.frame_set(70)
    stage.look_from((17, -88, -9.0), (.2, -50, -13.4), 44)
    stage.light((.35, -1.0, .35), (-.6, .4, .8), (.4, -1, .1))
    stage.shoot("7_launch")
    for name in [o.name for o in bpy.data.objects if o not in ours]:
        bpy.data.objects.remove(bpy.data.objects[name])
only("WatchLamp_Sweep")
scene.frame_set(1)
stage.cam.data.lens = 60
stage.frame_up(*SHOTS["1_hero"][0], corners(body), .04)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "long_winter.blend"))
print("BUILD OK done")
