"""Builds the Open Horizon, a long-range exploration ship of the Concord of
Harbors: three swept hulls joined by an open lattice deck that is also the
faster-than-light drive and hides the ship's defenses.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py

Writes open_horizon.blend, open_horizon.glb and renders 1-5 (kit.py supplies
the shared helpers). Metres, bow along -Y in Blender (+Z forward in glTF), so
port is +X and starboard -X. Every mechanism clip starts closed or stowed,
which is also the rest pose.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

random.seed(7)
reset()
root = empty("OpenHorizon")
NOTCH = .60                                                          # half height of a window channel
SIDE_NAMES = ((1, "Port"), (-1, "Starboard"))


class Hull:
    """Chined hull lofted from curves, with window channels sunk into its flanks."""

    def __init__(self, name, sign, x, z, w, up, down, y0, y1, channels, seams):
        self.name, self.sign = name, sign
        self.fx, self.fz, self.fw, self.fu, self.fd = x, z, w, up, down
        self.y0, self.y1, self.channels, self.seams = y0, y1, channels, seams

    def axis(self, y):
        return Vector((self.sign * self.fx(y), y, self.fz(y)))

    def keys(self, y, k=1.0):
        w, u, d = self.fw(y) * k, self.fu(y) * k, self.fd(y) * k
        return [(.42 * w, u), (.90 * w, .56 * u), (w, 0), (.82 * w, -.60 * d), (.34 * w, -d)]

    def channel_depth(self, row, y):
        a, b = self.channels[row]
        return .42 * min(max(min((y - a) / 3, (b - y) / 3), 0), 1)

    def loop(self, y, k=1.0):
        p = [Vector(q) for q in self.keys(y, k)]
        half = [p[0], p[1]]
        for row, (a, b) in enumerate(((p[1], p[2]), (p[2], p[3]))):
            t = (b - a).normalized()
            inward = Vector((t.y, -t.x)) if t.y < 0 else Vector((-t.y, t.x))
            mid, e = (a + b) / 2, min(NOTCH, (b - a).length * .3)
            s = inward * self.channel_depth(row, y)
            half += [mid - t * e, mid - t * e * .85 + s, mid + t * e * .85 + s, mid + t * e, b]
        half.append(p[4])
        c = self.axis(y)
        return [c + Vector((q.x, 0, q.y)) for q in half] + [c + Vector((-q.x, 0, q.y)) for q in reversed(half)]

    def point(self, side, seg, u, y):
        """seg -1 is the top, 0 shoulder, 1 upper flank, 2 lower flank, 3 bilge, 4 keel."""
        k = self.keys(y)
        pts = [(-k[0][0], k[0][1])] + k + [(-k[4][0], k[4][1])]
        a, b = pts[seg + 1], pts[seg + 2]
        px, pz = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        return self.axis(y) + Vector((px * side, 0, pz))

    def frame(self, side, seg, u, y, out=0.0):
        """Surface frame: +Z outward, +Y aft."""
        p = self.point(side, seg, u, y)
        aft = (self.point(side, seg, u, y + .2) - self.point(side, seg, u, y - .2)).normalized()
        down = self.point(side, seg, u + .02, y) - self.point(side, seg, u - .02, y)
        n = down.cross(aft).normalized() * side
        m = Matrix((aft.cross(n), aft, n)).transposed().to_4x4()
        m.translation = p + n * out
        return m

    def surface(self, side, seg):
        def f(y, u):
            m = self.frame(side, seg, u, y)
            return m.translation, m.col[2].to_3d()
        return f


CENTER = Hull("Center", 1, lambda y: 0.0,
              curve([(-66, 1.2), (-45, 1.6), (0, 3.0), (30, 3.0), (58, 4.0)]),
              curve([(-66, .9), (-60, 2.5), (-48, 4.3), (-25, 6.2), (5, 7.2), (35, 6.8), (52, 6.0), (58, 5.7)]),
              curve([(-66, .5), (-60, 1.3), (-48, 2.6), (-25, 4.7), (5, 5.8), (30, 5.6), (50, 6.8), (58, 7.6)]),
              curve([(-66, .5), (-60, 1.2), (-48, 2.4), (-25, 4.4), (5, 5.8), (35, 5.6), (58, 5.2)]),
              -66, 58, ((-40, 44), (-26, 44)), [-52, -38, -22, -6, 10, 27, 44])
OUTER = dict(x=curve([(-47, 13.0), (-30, 17.0), (-8, 21.6), (15, 23.8), (52, 24.3)]),
             z=curve([(-47, -1.4), (-20, -2.4), (15, -3.2), (52, -2.8)]),
             w=curve([(-47, .6), (-41, 1.6), (-28, 2.8), (-5, 3.7), (20, 4.0), (52, 3.6)]),
             up=curve([(-47, .4), (-41, 1.0), (-28, 2.0), (-5, 3.3), (20, 3.6), (52, 4.3)]),
             down=curve([(-47, .4), (-41, 1.0), (-28, 2.0), (-5, 3.3), (20, 3.6), (52, 3.9)]),
             y0=-47, y1=52, channels=((-16, 38), (99, 99)), seams=[-32, -17, 0, 20.5, 38])
PORT, STBD = Hull("Port", 1, **OUTER), Hull("Starboard", -1, **OUTER)
HULLS = (CENTER, PORT, STBD)
PORTS = (4, 18)                                                      # docking collars on the outboard flanks
jets, mains, drive_glow, skins = [], [], [], {}


def thruster(bm, h, side, seg, y, axial, s, cant=28):
    """Faired manoeuvring cluster: two nozzles across the hull and one along it."""
    f = h.frame(side, seg, .5, y)
    a, aft, n = (f.col[i].to_3d() for i in range(3))
    p = f.translation
    shape = [(-1.5, .30, .05), (-.7, .62, .36), (.7, .62, .36), (1.5, .30, .05)]
    loft(bm, [[p + aft * v * s + a * i * w * s + n * (d * s) for i, d in ((-1, -.35), (1, -.35), (1, t * .7), (.6, t), (-.6, t), (-1, t * .7))]
              for v, w, t in shape], lambda i, k: WHITE)
    for tilt in (-1, 1):
        d = n * math.cos(rad(24)) + a * tilt * math.sin(rad(24))
        jets.append((nozzle(bm, p + n * .26 * s + a * tilt * .30 * s - aft * axial * .30 * s, d, s * .9), d))
    if not axial:
        return
    d = aft * axial * math.cos(rad(cant)) + n * math.sin(rad(cant))
    jets.append((nozzle(bm, p + n * .22 * s + aft * axial * .62 * s, d, s * .9), d))


def louvres(bm, surface, y0, y1, u0, u1, pitch=.66, deep=.46):
    """One bank of radiator fins: thick pale ribs with narrow dull grooves between them, closed at both edges by side plates.
    The broad rib tops face straight out, so the bank stays pale from every side."""
    n = max(int(round((y1 - y0) / pitch)), 2)
    pts = [(y0, .02, None)]
    for i in range(n):
        a, w = y0 + (y1 - y0) * i / n, (y1 - y0) / n
        pts += [(a + w * .20, deep, TAN), (a + w * .80, deep, WHITE), (a + w, .02, TAN)]
    rows = [[bm.verts.new(p + nn * t) for (p, nn), t in ((surface(y, u), t) for y, t, _ in pts)] for u in (u0, u1)]
    faces = []
    for i in range(len(pts) - 1):
        f = bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
        f.material_index = pts[i + 1][2]
        faces.append(f)
    out = surface((y0 + y1) / 2, (u0 + u1) / 2)[1]
    for f in faces:
        f.normal_update()
        if f.normal.dot(out) < 0:
            f.normal_flip()
    for u in (u0, u1):
        e = .035 if u == u0 else -.035
        skin_patch(bm, surface, y0 - .05, y1 + .05, u - e, u, 1, 1, -.05, deep + .03, WHITE)


def open_ends(bm):
    """Drops the end faces of plain struts, which are always buried in a joint."""
    seen, gone = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        stack, isl = [f], [f]
        seen.add(f)
        while stack:
            for e in stack.pop().edges:
                for q in e.link_faces:
                    if q not in seen:
                        seen.add(q)
                        stack.append(q)
                        isl.append(q)
        if len(isl) == 6:
            isl.sort(key=lambda q: q.calc_area())
            if isl[1].calc_area() < .34 * isl[2].calc_area():
                gone += isl[:2]
    bmesh.ops.delete(bm, geom=gone, context="FACES_ONLY")


# ---------------------------------------------------------------- hull skins
def build_hull(h):
    center = h is CENTER
    bm = bmesh.new()
    n = int((h.y1 - h.y0) / 3.4)
    ys = [h.y0 + (h.y1 - h.y0) * i / n for i in range(n + 1)]
    ys = sorted([y for y in ys if all(abs(y - s) > .45 for s in h.seams)] + [s + d for s in h.seams for d in (-.12, -.07, .07, .12)])
    sunk = {s + d for s in h.seams for d in (-.07, .07)}
    loops = [h.loop(y, .985 if y in sunk else 1) for y in ys]
    loops += [h.loop(h.y1, .93), [p - Vector((0, 1.5, 0)) for p in h.loop(h.y1, .90)]]     # engine well in the stern
    shade = {}
    zone = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 6, 7: 6, 8: 6, 9: 6, 10: 6}

    def pick(i, k):
        if i is None or i >= len(ys):
            return DARK
        m = 26 if k == 25 else k if k <= 12 else 24 - k
        if i == len(ys) - 1:
            return SHELL
        if ys[i] in sunk and ys[i + 1] in sunk:
            return DARK
        row = 0 if m in (2, 3, 4) else 1 if m in (7, 8, 9) else None
        if row is not None and h.channel_depth(row, ys[i]) + h.channel_depth(row, ys[i + 1]) > 0:
            return TAN if m in (3, 8) else DARK
        if m in (11, 12) or ys[i] > h.y1 - 3.2:
            return TAN
        return shade.setdefault((sum(ys[i] > s for s in h.seams), zone.get(m, m)), TAN if random.random() < .07 else WHITE)

    loft(bm, loops, pick)
    skins[h.name] = soften(finish(bm, f"Hull_{h.name}", root), 24)
    bm = bmesh.new()
    # armour belts: thick plates over bow, reactor and machinery, stepped into the hull
    belts = [(0, -42.5, -33.5), (3, -50, -37), (3, 26, 42), (0, 33, 43)] if center else [(0, -41, -30), (3, -36, -18), (3, 28, 43)]
    for seg, a, b in belts:
        for s in (-1, 1):
            skin_patch(bm, h.surface(s, seg), a, b, .14, .86, 5, 1, -.05, .16, WHITE)
            skin_patch(bm, h.surface(s, seg), a + .7, b - .7, .24, .76, 5, 1, .1, .24, TAN if seg == 3 else WHITE)
    # heat radiators: banks of deep pale louvres, packed so close that no bed shows, fed by coolant pipes along both edges
    for seg, a, b in ([] if center else [(0, -8, 9), (0, 13, 36), (3, 0, 22)]):
        banks = max(int(round((b - a) / 4.6)), 1)
        for s in (-1, 1):
            for q in range(banks):
                y0 = a + (b - a) * q / banks + .32
                louvres(bm, h.surface(s, seg), y0, a + (b - a) * (q + 1) / banks - .32, .20, .80)
            for v in (.10, .90):
                for q in range(banks):
                    y0, y1 = (a + (b - a) * (q + e) / banks for e in (0, 1))
                    beam(bm, h.frame(s, seg, v, y0, .16) .translation, h.frame(s, seg, v, y1, .16).translation, .24, .24, SHELL if q % 2 else GOLD)
    for s in (-1, 1):                                                # one marigold line along the shoulder chine
        a, b = (-62, 40) if center else (-44, 34)
        skin_patch(bm, h.surface(s, 1), a, b, .03, .03 + (.055 if center else .07), 26, 1, -.05, .045, GOLD)
    if center:                                                       # survey arrays: the bow is one big instrument
        for s in (-1, 1):
            skin_patch(bm, h.surface(s, 1), -62.5, -45.5, .16, .94, 6, 1, -.05, .07, TAN)
            for i in range(7):                                       # round listening apertures, growing aft with the hull
                f = h.frame(s, 1, .55, -61 + i * 2.35)
                w = (.34, .46, .56, .66, .75, .82, .88)[i]
                p, n = f.translation, f.col[2].to_3d()
                ring(bm, p, n, ((0, w), (.20, w * .97), (.20, w * .80), (0, w * .74)), (WHITE, GOLD if i == 6 else WHITE, DARK, DARK), 12)
                turned(bm, p, p + n * .13, ((0, w * .78), (1, w * .45)), DARK, 12)
    size = 1.15 if center else .95
    for s in (-1, 1):
        if center:                                                   # ahead of the bridge glass, and clear of every window
            thruster(bm, h, s, 0, -61.6, 0, .62)
            thruster(bm, h, s, 3, -34, 1, size)
            thruster(bm, h, s, 0, h.y1 - 5.6, -1, size)
            thruster(bm, h, s, 3, h.y1 - 4.4, -1, size, 42)
        elif s == h.sign:                                            # outer hulls carry theirs on the outboard side only
            thruster(bm, h, s, 0, -26.5, 1, size)
            thruster(bm, h, s, 3, -39, 1, size)
            thruster(bm, h, s, 0, h.y1 - 7.2, -1, size)
            thruster(bm, h, s, 3, h.y1 - 7.2, -1, size)
    if not center:                                                   # running lights
        m = RED if h.sign > 0 else GREEN
        for y in (-43, 41):
            f = h.frame(h.sign, 1, .75, y)
            running_light(bm, f.translation, f.col[2].to_3d(), m)
    else:
        for seg, y in ((-1, 56.5), (4, 56.5)):
            f = h.frame(1, seg, .5, y)
            running_light(bm, f.translation, f.col[2].to_3d(), STERN)
    soften(finish(bm, f"HullFittings_{h.name}", root), 24)

    bm = bmesh.new()                                                 # small thick windows on the floor of the channels
    for row, (a, b) in enumerate(h.channels):
        for s in (-1, 1):
            y, left, lit = a + 3.6, 0, True
            while y < b - 3.4:
                if left == 0:
                    lit, left = random.random() < .74, random.randint(5, 12)
                left -= 1
                blocked = any(abs(y - q) < .5 for q in h.seams) or (not center and s == h.sign and any(abs(y - q) < 2.6 for q in PORTS))
                if lit and not blocked:
                    f = h.frame(s, 1 + row, .5, y, -.42)
                    box(bm, f @ T((0, 0, .06)), (.86, .50, .12), CABIN if random.random() < .82 else DARK, False)
                y += 1.05
    finish(bm, f"Windows_{h.name}", root)

    # sublight engines: an ion emitter grid that fills the stern of every hull
    bm, glow = bmesh.new(), bmesh.new()
    k = h.keys(h.y1, .85)
    poly = k + [(-a, b) for a, b in reversed(k)]
    inside = lambda px, pz: all((bx - ax) * (pz - az) - (bz - az) * (px - ax) <= 0
                                for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]))
    axis = h.axis(h.y1)
    pitch, face = 1.02, R(-90, "X")                                  # local +Z points aft
    cells = [(i * pitch, (j + .5) * pitch) for i in range(-6, 7) for j in range(-8, 8)
             if all(inside(i * pitch + a * .46, (j + .5) * pitch + b * .46) for a in (-1, 1) for b in (-1, 1))]
    for px, pz in cells:
        box(bm, T(axis + Vector((px, -.85, pz))), (.90, 1.2, .90), SHELL)
        box(bm, T(axis + Vector((px, -.25, pz))) @ face, (.70, .70, .06), BRONZE, False)
        q = [axis + Vector((px + a * .17, -.205, pz + b * .17)) for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
        f = bm.faces.new([bm.verts.new(v) for v in q])                # pilot emitter: a faint amber square in each cell when the drive is off
        f.normal_update()
        if f.normal.y < 0:
            f.normal_flip()
        f.material_index = DRIVE
        box(glow, T((px, 0, pz)) @ face, (.70, .70, .12), DRIVE, False)
    finish(bm, f"MainEngine_{h.name}", root)
    # the lit emitter faces wait inside the housings and slide out when the drive ignites
    mid = sum((Vector((a, 0, b)) for a, b in cells), Vector()) / len(cells)
    drive_glow.append(finish(glow, f"MainEngineGlow_{h.name}", root, loc=axis + Vector((0, -.60, 0))))
    mains.append((axis + mid + Vector((0, .1, 0)), len(cells)))


for hull in HULLS:
    build_hull(hull)

# ---------------------------------------------------------------- dorsal line: bridge, conservatory, survey spine
DR = BRIDGE_DR


def dorsal_axis(y):
    return CENTER.fz(y) + CENTER.fu(y) - 1.0


def dorsal(y, deg):
    """Point and normal on the dorsal arch; 0 degrees is the crown."""
    def at(yy, d):
        return Vector((DR(yy) * math.sin(rad(d)), yy, dorsal_axis(yy) + DR(yy) * math.cos(rad(d))))
    n = (at(y + .1, deg) - at(y - .1, deg)).cross(at(y, deg + 1) - at(y, deg - 1)).normalized()
    p = at(y, deg)
    if n.dot(p - Vector((0, y, dorsal_axis(y)))) < 0:
        n.negate()
    return p, n


def arch_shell(bm, ys, pick, steps=20, reach=115):
    loft(bm, [[dorsal(y, -reach + 2 * reach * k / steps)[0] for k in range(steps + 1)] for y in ys], pick)


F0, F1, BAYS = -36.0, 10.0, 7
FY = [F0 + (F1 - F0) * i / BAYS for i in range(BAYS + 1)]
bm = bmesh.new()
arch_shell(bm, [-56.8 + 1.3 * i for i in range(17)], lambda i, k: WHITE)            # bridge fairing
soften(finish(bm, "BridgeFairing", root), 28)
bm = bmesh.new()
arch_shell(bm, [F1 + 38 * i / 22 for i in range(23)], lambda i, k: TAN if i in (6, 13) else WHITE)        # survey spine
skins["Spine"] = soften(finish(bm, "DorsalSpine", root), 28)
bm = bmesh.new()
for y0, y1 in ((12, 17.2), (29, 34)):                                # ribbed heat exchangers on the spine
    for s in (-1, 1):
        skin_patch(bm, dorsal, y0, y1, s * 36, s * 62, 3, 2, -.05, .06, TAN)
        for i in range(7):
            y = y0 + .35 + i * (y1 - y0 - .7) / 6
            skin_patch(bm, dorsal, y - .1, y + .1, s * 37, s * 61, 1, 2, 0, .30, WHITE)
finish(bm, "SpineFins", root)

BW0, BW1, PANES = -56.6, -44.6, 8                                    # bridge windows: thick panes sunk in heavy frames
bm = bmesh.new()
for s in (-1, 1):
    skin_patch(bm, dorsal, BW0 - .3, BW1 + .3, s * 30, s * 72, 14, 4, -.05, .07, SHELL)
    for i in range(PANES):
        a, w = BW0 + i * (BW1 - BW0) / PANES, (BW1 - BW0) / PANES
        skin_patch(bm, dorsal, a + .10, a + w - .10, s * 33, s * 68, 1, 3, .02, .08, DARK)     # dark room behind the glass, with a few lamps
        skin_patch(bm, dorsal, a + .16, a + w - .16, s * 61, s * 65, 1, 1, .07, .11, TAN)
        skin_patch(bm, dorsal, a + .20, a + w - .20, s * 66, s * 66.8, 1, 1, .07, .10, DRIVE)
        for d, e in ((41, .30), (57, .62))[i % 2:] if i % 3 else ((47, .5),):
            skin_patch(bm, dorsal, a + w * e - .09, a + w * e + .09, s * d, s * (d + 2.2), 1, 1, .07, .10, CABIN)
        skin_patch(bm, dorsal, a + .08, a + w - .08, s * 32, s * 69, 1, 3, .225, .24, GLASS)
        skin_patch(bm, dorsal, a - .11, a + .11, s * 31, s * 70, 1, 3, .02, .30, WHITE)
    skin_patch(bm, dorsal, BW1 - .11, BW1 + .11, s * 31, s * 70, 1, 3, .02, .30, WHITE)
    for d in (30.5, 70.5):
        skin_patch(bm, dorsal, BW0 - .2, BW1 + .2, s * (d - 1.8), s * (d + 1.8), 14, 1, 0, .32, WHITE)
room_at = T((0, -BRIDGE_Y, dorsal_axis(-BRIDGE_Y)))                   # raked windscreen over the bow, as the room behind has it
windscreen(bm, bm, DR(-56.8) - .10, dorsal_axis(-56.8) - dorsal_axis(-BRIDGE_Y), BRIDGE_Y - 56.8, GLASS, room_at)
back = [room_at @ Vector((DR(-56.8) * .97 * math.cos(math.pi * k / 12), BRIDGE_Y - 56.84, max((DR(-56.8) - .1 + dorsal_axis(-56.8) - dorsal_axis(-BRIDGE_Y)) * math.sin(math.pi * k / 12), 0) + .05)) for k in range(13)]
loft(bm, [[p + Vector((0, d, 0)) for p in back] for d in (0, -.03)], lambda i, k: DARK)
for x in (-.75, .62):
    box(bm, room_at @ T((x, BRIDGE_Y - 56.89, .62)), (.16, .04, .05), CABIN)
block(bm, -1.5, 1.5, -56.93, -56.88, room_at.translation.z + .24, room_at.translation.z + .28, DRIVE)
foot = DR(-56.8) * .94
loft(bm, [[room_at @ Vector((x, q, z)) for x, z in ((-foot, BRIDGE_SILL - .06), (foot, BRIDGE_SILL - .06), (foot * 1.05, -1.3), (-foot * 1.05, -1.3))]
          for q in (BRIDGE_Y - 57.40, BRIDGE_Y - 56.7)], lambda i, k: WHITE)
finish(bm, "BridgeWindows", root)

COLS, ROWS = 3, ((24, 45), (51, 71))                                 # small deep-set panes: three by two on each side of a bay
bm = bmesh.new()                                                     # garden: an armoured shell between thick ribs
for y in FY:
    skin_patch(bm, dorsal, y - .62, y + .62, -100, 100, 1, 12, -.35, .50, WHITE)
    skin_patch(bm, dorsal, y - .20, y + .20, -76, 76, 1, 10, .4, .60, TAN)
for d0, d1, n in ((-24, 24, 4), (45, 51, 1), (71, 100, 2), (-51, -45, 1), (-100, -71, 2)):
    skin_patch(bm, dorsal, F0, F1, d0, d1, 14, n, -.35, .05, WHITE)
skin_patch(bm, dorsal, F0 + .8, F1 - .8, -11, 11, 14, 2, 0, .20, WHITE)     # keel plate along the crown
GY = []                                                              # pane columns, as (y0, y1)
for i in range(BAYS):
    a, b = FY[i] + .62, FY[i + 1] - .62
    w = (b - a - .42 * (COLS + 1)) / COLS
    ys = [a + .42 + k * (w + .42) for k in range(COLS)]
    GY += [(y, y + w) for y in ys]
    for s in (-1, 1):
        for y0, y1 in [(a - .1, ys[0])] + [(y + w, y + w + .42) for y in ys[:-1]] + [(ys[-1] + w, b + .1)]:
            for d0, d1 in ROWS:
                skin_patch(bm, dorsal, y0, y1, s * d0, s * d1, 1, 2, -.35, .05, WHITE)
for s in (-1, 1):                                                    # coaming that the shutters roll down into
    skin_patch(bm, dorsal, F0 - .3, F1 + .3, s * 80, s * 112, 14, 2, .30, .66, WHITE)
    skin_patch(bm, dorsal, F0 - .3, F1 + .3, s * 79, s * 81.5, 14, 1, .28, .72, GOLD)
soften(finish(bm, "GardenArmor", root), 30)
bm = bmesh.new()
for s in (-1, 1):
    for d0, d1 in ROWS:
        for i in range(BAYS):
            skin_patch(bm, dorsal, FY[i] + .7, FY[i + 1] - .7, s * (d0 - 1), s * (d1 + 1), 1, 1, -.24, -.17, GLASS)
soften(finish(bm, "GardenGlass", root), 40)

bm = bmesh.new()                                                     # terraces: the ship's farm and its commons
for y in range(int(F0) + 2, int(F1) - 1, 3):
    r, z = DR(y), dorsal_axis(y)
    block(bm, -r * .93, r * .93, y - 1.5, y + 1.5, z - .8, z + .15, TAN)
    for s in (-1, 1):
        block(bm, s * r * .30, s * r * .88, y - 1.35, y + 1.35, z + .1, z + .65, WHITE)
        for t in (.45, .74):
            blob(bm, (s * r * t, y + random.uniform(-.4, .4), z + .85), random.uniform(.60, .85), 1, .85)
        if y % 2 == 0:
            tree(bm, s * r * .5, y, z + .4, r * random.uniform(.60, .70))
    if y % 2:
        block(bm, -.6, .6, y - .1, y + .1, z + .9 * r - .3, z + .9 * r - .1, CABIN)
finish(bm, "Garden", root)

shutters = []
for i in range(BAYS):                                                # each armoured shutter turns about the arch axis
    ya, yb = FY[i] + .66, FY[i + 1] - .66
    c0, c1 = Vector((0, ya, dorsal_axis(ya))), Vector((0, yb, dorsal_axis(yb)))
    d = (c1 - c0).normalized()
    m = Matrix((Vector((1, 0, 0)), d, Vector((1, 0, 0)).cross(d))).transposed().to_4x4()
    hinge = empty(f"ShutterAxis_{i + 1}", root, (c0 + c1) / 2, m)
    half = (c1 - c0).length / 2

    def shell(y, deg):
        r = DR(ya) + (DR(yb) - DR(ya)) * (y + half) / (2 * half) + .10
        n = Vector((math.sin(rad(deg)), 0, math.cos(rad(deg))))
        return Vector((0, y, 0)) + n * r, n
    for s, side in SIDE_NAMES:
        bm = bmesh.new()
        skin_patch(bm, shell, -half, half, s * 22, s * 74, 1, 6, 0, .09, TAN)
        for q in (27, 37, 47, 57, 67):                               # stiffening ribs, and a lip that shows when stowed
            skin_patch(bm, shell, -half + .1, half - .1, s * (q - 1.6), s * (q + 1.6), 1, 1, .05, .19, WHITE)
        skin_patch(bm, shell, -half, half, s * 21, s * 23, 1, 1, 0, .22, GOLD)
        shutters.append((soften(finish(bm, f"GardenShutter_{side}_{i + 1}", hinge), 30), s * rad(51)))

# ---------------------------------------------------------------- lattice deck between the hulls
NU, NY, HALF = 3, 10, 1.3


def deck_y(u, j):
    a, b = -30 + 15 * u ** 1.25, 45 - 9 * u ** 1.25
    return a + (b - a) * j / NY


def node(s, i, j, lift=0.0):
    """Lattice joint on side s, i columns out from the center hull and j rows aft."""
    u = i / NU
    y = deck_y(u, j)
    a = CENTER.axis(y) + Vector((s * .97 * CENTER.fw(y), 0, 0))
    b = PORT.axis(y)
    b.x = s * (b.x - .97 * PORT.fw(y))
    return a.lerp(b, u) + Vector((0, 0, lift - .5 * math.sin(math.pi * u)))


def deck_point(s, u, j):
    i = min(int(u), NU - 1)
    return node(s, i, j).lerp(node(s, i + 1, j), u - i)


CROSSINGS = (2, 7)
WELLS = ((1, 0), (1, 5))                                             # cells that hold the defense lances
CELLS = [(s, i, j) for s in (1, -1) for i in range(NU) for j in range(NY) if j not in CROSSINGS and (i, j) not in WELLS]
bm = bmesh.new()
for s in (-1, 1):
    for lift in (-HALF, HALF):
        for j in range(1, NY):
            for i in range(NU):
                beam(bm, node(s, i, j, lift), node(s, i + 1, j, lift), .34, .30, WHITE)
        for i in range(1, NU):
            for j in range(NY):
                beam(bm, node(s, i, j, lift), node(s, i, j + 1, lift), .34, .30, WHITE)
        for i in range(1, NU):
            for j in range(NY + 1):
                turned(bm, node(s, i, j, lift - .30), node(s, i, j, lift + .30), ((0, .50), (1, .50)), WHITE, 6)
    for i in range(NU + 1):
        for j in range(NY + 1):
            rod(bm, node(s, i, j, -HALF), node(s, i, j, HALF), .16, SHELL, 4)
            up = 1 if (i + j) % 2 else -1
            if i < NU and 0 < j < NY:
                rod(bm, node(s, i, j, -HALF * up), node(s, i + 1, j, HALF * up), .12, TAN, 4)
            if j < NY and j not in CROSSINGS and 0 < i < NU:
                rod(bm, node(s, i, j, HALF * up), node(s, i, j + 1, -HALF * up), .12, TAN, 4)
    for j, chord in ((0, -2.6), (NY, 1.9)):                          # armoured leading and trailing spars
        loops = []
        for q in range(13):
            p = deck_point(s, q / 12 * NU, j)
            t = 1.75 if q in (0, 12) else 1.55
            loops.append([p + Vector((0, a, b * t)) for a, b in ((chord, 0), (chord * .45, .72), (-chord * .12, 1), (-chord * .25, .8),
                                                                 (-chord * .25, -.8), (-chord * .12, -1), (chord * .45, -.72))])
        loft(bm, loops, lambda i, k: TAN if k == 3 else WHITE)
open_ends(bm)
soften(finish(bm, "LatticeDeck", root), 30)

bm = bmesh.new()                                                     # pressurised crossings between the hulls
for s in (-1, 1):
    for c in CROSSINGS:
        mids = [(node(s, i, c) + node(s, i, c + 1)) / 2 for i in range(NU + 1)]
        mids[0].x -= s * 1.0
        mids[-1].x += s * 1.0

        def tube_ring(p, r):
            return [p + Vector((0, r * 1.12 * math.cos(math.pi * k / 4 + .39), r * math.sin(math.pi * k / 4 + .39))) for k in range(8)]

        loft(bm, [tube_ring(p, 1.05) for p in mids], lambda i, k: WHITE)
        for a, b in zip(mids, mids[1:]):
            loft(bm, [tube_ring(a.lerp(b, .44), 1.10), tube_ring(a.lerp(b, .46), 1.2), tube_ring(a.lerp(b, .54), 1.2), tube_ring(a.lerp(b, .56), 1.10)],
                 lambda i, k: TAN)
            m = axis_frame(a, b)[0].to_3x3().to_4x4()
            for u in (.2, .32, .68, .8):
                for e in (-1, 1):
                    box(bm, T(a.lerp(b, u)) @ m @ T((e * 1.17, 0, .05)), (.12, .46, .76), CABIN)
soften(finish(bm, "Crossings", root), 32)

# ---------------------------------------------------------------- faster-than-light drive: field coil lattice
coil_glow = []
bm = bmesh.new()


def coil_loop(s, i, j, inset, lift, per=2, soft=.22):
    """Rounded square following a lattice cell, pulled toward the cell's middle."""
    q = [node(s, a, b, lift) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
    c = sum(q, Vector()) / 4
    q = [c + (p - c) * inset for p in q]
    out = []
    for k in range(4):
        p, a, b = q[k], q[k - 1], q[(k + 1) % 4]
        for e in range(per + 1):
            u = e / per
            out.append(p.lerp(a, soft) * (1 - u) ** 2 + p * 2 * u * (1 - u) + p.lerp(b, soft) * u * u)
    return out, c


def coil_ring(bm, loops, mats):
    vs = [[bm.verts.new(p) for p in lp] for lp in loops]
    n, faces = len(vs[0]), []
    for i in range(len(vs)):
        j = (i + 1) % len(vs)
        for k in range(n):
            f = bm.faces.new((vs[i][k], vs[i][(k + 1) % n], vs[j][(k + 1) % n], vs[j][k]))
            f.material_index = mats[i]
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


for s, i, j in CELLS:
    prof = ((.79, -.62), (.83, 0), (.79, .62), (.58, .62), (.58, -.62))
    coil_ring(bm, [coil_loop(s, i, j, a, b)[0] for a, b in prof], (TAN, TAN, WHITE, DARK, WHITE))
    c = coil_loop(s, i, j, 1, 0)[1]
    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):    # corner mounts carry each coil to the joints
        p = node(s, a, b)
        beam(bm, c.lerp(p, .74), p, .30, .55, TAN)
    # light band: sits inside the coil at rest and swells out through its faces and bore when charged
    g = bmesh.new()
    loops = [[p - c for p in coil_loop(s, i, j, a, b)[0]] for a, b in ((.735, -.70), (.735, .70), (.565, .60), (.565, -.60))]
    coil_ring(g, loops, (DRIVE,) * 4)
    coil_glow.append((finish(g, f"FieldCoilGlow_{len(coil_glow) + 1:02d}", root, loc=c), i, j))
for s in (-1, 1):                                                    # power feeds from the reactor in the center hull
    for i in (1, 2):
        for j in range(NY):
            rod(bm, node(s, i, j), node(s, i, j + 1), .17, SHELL, 4)
    for c in CROSSINGS:
        for i in range(NU):
            rod(bm, node(s, i, c), node(s, i + 1, c), .17, SHELL, 4)
open_ends(bm)
soften(finish(bm, "FieldCoils", root), 30)

# ---------------------------------------------------------------- defenses housed in the deck: lances and launchers
lances, launchers = [], []
bm = bmesh.new()
number = 0
for s, side in SIDE_NAMES:
    for i, j in WELLS:
        c = coil_loop(s, i, j, 1, 0)[1]
        coil_ring(bm, [coil_loop(s, i, j, a, b)[0] for a, b in ((.84, -1.0), (.84, 1.0), (.62, 1.0), (.62, -1.0))], (WHITE, TAN, DARK, TAN))
        for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
            p = node(s, a, b)
            beam(bm, c.lerp(p, .80), p, .34, .9, TAN)
        for up, dy in ((1, -1.05), (-1, 1.05)):                      # one lance rises above the deck, one drops below
            at = c + Vector((0, dy, 0))
            tall = 2.5 if j == 0 else 3.6
            rod(bm, at - Vector((0, 0, up * (tall - .3))), at + Vector((0, 0, up * .9)), .42, WHITE, 12)      # lance trunk
            for e in (-1, 1):
                beam(bm, at + Vector((e * .35, 0, 0)), at + Vector((e * 2.1, 0, 0)), .30, .5, SHELL)
            number += 1
            g = bmesh.new()
            rod(g, (0, 0, -up * (tall - .1)), (0, 0, up * .1), .26, SHELL, 12)
            turned(g, (0, 1.2, up * .35), (0, -1.9, up * .35), ((0, .20), (.14, .44), (.45, .52), (.72, .40), (.80, .28), (1, .24)), WHITE, 14, DARK)
            for e in (-1, 1):
                block(g, e * .30, e * .54, -.7, .6, up * .35 - .16, up * .35 + .16, SHELL)
            rod(g, (0, -1.78, up * .35), (0, -1.95, up * .35), .15, DRIVE, 10)
            ob = soften(finish(g, f"HarborLance_{number:02d}", root, loc=at + Vector((0, 0, -up * .35))), 35)
            aim_marker(f"Muzzle_{number:02d}", ob, (0, -1.95, up * .35), (0, -1, 0))
            lances.append((ob, up * tall))
    # herald tubes run through the leading spar beside the center hull
    p = deck_point(s, .52, 0)
    front = Vector((p.x, p.y - 4.4, p.z))
    ring(bm, front, (0, -1, 0), ((-7.2, .55), (-6.0, 1.05), (-1.4, 1.05), (-.2, .82), (0, .74), (0, .56), (-4.8, .56), (-4.9, .2)), (TAN, WHITE, WHITE, GOLD, SHELL, DARK, DARK, TAN), 20)
    launchers.append(front)
soften(finish(bm, "DeckDefenses", root), 32)

# ---------------------------------------------------------------- docking collars, shield nodes
ports = []
bm = bmesh.new()
for h in (PORT, STBD):
    for y in PORTS:
        p = h.axis(y) + Vector((h.sign * h.fw(y), 0, 0))
        out = lambda d: p + Vector((h.sign * d, 0, 0))
        turned(bm, out(-1.2), out(.42), ((0, 2.3), (.74, 2.15), (.9, 1.75), (1, 1.32)), WHITE, 12)     # fairing around the collar
        for a in range(3):                                           # guide petals
            e = rad(90 + 120 * a)
            q = Vector((0, 1.62 * math.cos(e), 1.62 * math.sin(e)))
            box(bm, T(out(.42) + q), (.5, .34, .34), TAN)
        docking_collar(bm, out(.85), (h.sign, 0, 0))
        ports.append(out(.85))
for h in HULLS:                                                      # shield nodes: lens studs around every hull
    for y in ((-40, -12, 22, 47) if h is CENTER else (-31, 6.5, 47.5)):
        for s in (-1, 1):
            f = h.frame(s, 2 if h is not CENTER or y < 0 or y > 40 else 1, .97 if h is not CENTER else .9, y)
            turned(bm, f @ Vector((0, 0, -.1)), f @ Vector((0, 0, .30)), ((0, .75), (.6, .70), (1, .45)), TAN, 8)
            turned(bm, f @ Vector((0, 0, .2)), f @ Vector((0, 0, .38)), ((0, .36), (1, .22)), DRIVE, 6)
for y in (F0 - 1.6, F1 + 1.4):
    f, n = dorsal(y, 0)
    turned(bm, f - n * .1, f + n * .30, ((0, .75), (.6, .70), (1, .45)), TAN, 8)
    turned(bm, f + n * .2, f + n * .38, ((0, .36), (1, .22)), DRIVE, 6)
soften(finish(bm, "CollarsAndShieldNodes", root), 35)

# ---------------------------------------------------------------- survey heads (turning parts) and antennas
heads = []


def survey_head(name, at, scale, down=False):
    d = -1 if down else 1
    x, y, z = at
    bm = bmesh.new()
    turned(bm, (x, y, z - .8 * d), (x, y, z + .7 * d), ((0, 1.7 * scale), (.55, 1.5 * scale), (1, .7 * scale)), WHITE, 20)
    soften(finish(bm, f"SurveyBearing_{name}", root), 35)
    bm = bmesh.new()
    turned(bm, (0, 0, 0), (0, 0, d * 1.7 * scale), ((0, .60 * scale), (.3, .42 * scale), (.75, .42 * scale), (1, .2 * scale)), WHITE, 12)
    for i in range(3):                                               # three swept instrument arms
        r = R(120 * i, "Z")
        arm = [(.3, .32, .30, 1.0), (1.6, .30, .26, 1.05), (3.0, .26, .20, 1.18), (4.0, .20, .12, 1.35)]
        loft(bm, [[r @ Vector((a * scale, b * w * scale, d * (zz + c * t) * scale)) for b, c in ((-1, 0), (0, 1), (1, 0), (0, -1))]
                  for a, w, t, zz in arm], lambda i, k: WHITE)
        for a, zz in ((2.2, 1.1), (3.4, 1.25)):
            p = r @ Vector((a * scale, 0, d * zz * scale))
            q = r @ Vector((a * scale, 0, d * (zz + .55) * scale))
            turned(bm, p, q, ((0, .22 * scale), (.6, .30 * scale), (1, .30 * scale)), TAN, 8, DARK)
    turned(bm, (0, 0, d * 1.6 * scale), (0, 0, d * 2.0 * scale), ((0, .2 * scale), (1, .1 * scale)), DRIVE, 10)
    heads.append(soften(finish(bm, f"SurveyHead_{name}", root, loc=(x, y, z + .7 * d)), 35))


survey_head("Dorsal", dorsal(23.5, 0)[0], 1.25)
survey_head("Ventral", CENTER.axis(-40) - Vector((0, 0, CENTER.fd(-40))), .85, down=True)
bm = bmesh.new()
for s in (-1, 1):
    p = dorsal(43, s * 40)[0]
    rod(bm, p - Vector((0, 0, .5)), p + Vector((s * .7, .8, 4.2)), .07, WHITE, 6)
    q = CENTER.frame(s, 0, .5, 29.5).translation
    turned(bm, q - Vector((0, 0, .5)), q + Vector((s * .5, 0, .8)), ((0, .9), (1, .5)), WHITE, 10)
    dish(bm, q + Vector((s * .5, 0, .75)), (s * .8, .1, .6), 1.5)
finish(bm, "Antennas", root)

# ---------------------------------------------------------------- crew airlocks, handrail routes, escape pods
airlock_doors, airlocks, grabs, escapes = [], [], [], []
AY, AX, AF, IX, RW = 22.5, 6.12, 7.9, 3.2, 1.45                      # centre, outboard face, floor, inner wall, half width
inner_doors = []
bm, rooms = bmesh.new(), bmesh.new()


def rack_suit(bm, at):
    """The crew's EVA suit (see build_eva_suit.py) in light form, standing in its alcove and facing the room."""
    p = lambda x, y, z: at + Vector((x, y, z))

    def bellows(a, b, r, n, sides):
        turned(bm, a, b, [((k + .001) / (2 * n) * .998, r * (1.0 if k % 2 else .86)) for k in range(2 * n + 1)], TAN, sides)
    turned(bm, p(0, 0, .74), p(0, 0, .86), ((0, .15), (.4, .195), (1, .195)), WHITE, 10)                                   # hips, waist, chest
    bellows(p(0, 0, .85), p(0, 0, .99), .200, 2, 10)
    turned(bm, p(0, 0, .97), p(0, 0, 1.45), ((0, .215), (.5, .228), (.85, .19), (1, .13)), WHITE, 10)
    turned(bm, p(0, 0, .975), p(0, 0, 1.005), ((0, .228), (1, .228)), GOLD, 10)
    turned(bm, p(0, 0, 1.44), p(0, 0, 1.50), ((0, .172), (1, .172)), GOLD, 10)
    dome = [(k / 4, .182 * math.sin(math.pi / 2 * (.12 + .88 * k / 4))) for k in range(5)]
    turned(bm, p(0, -.165, 1.68), p(0, .03, 1.68), dome, WHITE, 14, TAN)                 # helmet shell, padded inside, open to the front
    turned(bm, p(0, .185, 1.68), p(0, .03, 1.68), dome, GLASS, 14, GLASS)                # clear visor
    ring(bm, p(0, .03, 1.68), (0, 1, 0), ((-.018, .178), (-.018, .196), (.018, .196), (.018, .178)), GOLD, 14)
    ball = lambda az, el: (p(.196 * math.sin(rad(az)) * math.cos(rad(el)), .02 + .196 * math.cos(rad(az)) * math.cos(rad(el)), 1.68 + .196 * math.sin(rad(el))),
                           Vector((math.sin(rad(az)) * math.cos(rad(el)), math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el)))))
    skin_patch(bm, ball, -84, 84, 36, 80, 6, 2, 0, .014, GOLD)                           # sun shield, raised
    block(bm, at.x - .11, at.x + .11, at.y + .19, at.y + .245, at.z + 1.17, at.z + 1.31, TAN)
    block(bm, at.x - .08, at.x + .08, at.y + .24, at.y + .252, at.z + 1.25, at.z + 1.285, CABIN)
    block(bm, at.x - .17, at.x + .17, at.y - .29, at.y - .15, at.z + .97, at.z + 1.47, WHITE)
    for e in (-1, 1):
        rod(bm, p(e * .17, .02, 1.70), p(e * .235, .02, 1.70), .045, TAN, 8)
        turned(bm, p(e * .11, 0, .78), p(e * .115, 0, .54), ((0, .10), (1, .088)), WHITE, 8)                               # leg
        bellows(p(e * .115, 0, .57), p(e * .118, 0, .39), .094, 2, 8)
        turned(bm, p(e * .117, .05, .475), p(e * .117, .112, .475), ((0, .072), (.6, .066), (1, .035)), WHITE, 8)
        turned(bm, p(e * .118, 0, .41), p(e * .12, 0, .14), ((0, .082), (.5, .088), (1, .076)), WHITE, 8)
        x = e * .12
        loft(bm, [[p(x + w * a, y, .025 + h * b) for a, b in ((-1, 0), (1, 0), (1, .55), (.55, 1), (-.55, 1), (-1, .55))]
                  for y, w, h in ((-.09, .055, .12), (-.03, .072, .16), (.08, .076, .12), (.17, .066, .085), (.20, .040, .05))], lambda i, k: WHITE)
        block(bm, at.x + x - .078, at.x + x + .078, at.y - .095, at.y + .205, at.z, at.z + .026, DARK)
        a, b, c, d, g = p(e * .19, 0, 1.40), p(e * .265, .01, 1.23), p(e * .30, .02, 1.12), p(e * .33, .05, 1.00), p(e * .345, .08, .86)
        turned(bm, a, b, ((0, .085), (.6, .088), (1, .074)), TAN, 8)                                                       # arm
        turned(bm, b, c, ((0, .074), (1, .068)), WHITE, 8)
        bellows(c, d, .072, 2, 8)
        turned(bm, d, g, ((0, .062), (1, .056)), WHITE, 8)
        turned(bm, g, p(e * .348, .085, .835), ((0, .066), (1, .066)), GOLD, 8)
        turned(bm, p(e * .348, .085, .84), p(e * .350, .100, .735), ((0, .036), (.45, .046), (1, .038)), TAN, 8)       # glove: palm, fingers, thumb
        for q in (-1, 0, 1):
            turned(bm, p(e * .350, .100 + q * .026, .75), p(e * .338, .112 + q * .030, .655), ((0, .0165), (1, .010)), TAN, 5)
        turned(bm, p(e * .345, .125, .80), p(e * .325, .172, .735), ((0, .0175), (1, .010)), TAN, 5)


for s, side in SIDE_NAMES:
    def house(y, face, top, low):                                    # section of the faired housing along the shoulder
        return [Vector((s * x, y, z)) for x, z in ((face, low), (face, top - .5), (face - .5, top), (3.0, top + .15), (3.0, low))]
    for ys in ((-5.4, 5.0, 8.5, 6.4), (-3.4, 5.85, 9.9, 6.0), (-RW - .15, AX, 10.6, 5.9)), ((RW + .15, AX, 10.6, 5.9), (2.9, AX, 10.5, 5.9), (5.4, 5.1, 8.6, 6.4)):
        loft(bm, [house(AY + y, a, b, c) for y, a, b, c in ys], lambda i, k: WHITE)
    x = lambda a, b: (s * a, s * b)
    e = RW + .16
    loft(bm, [[Vector((s * a, y, z)) for a, z in ((AX, AF + 2.36), (AX - .5, 10.6), (3.0, 10.75), (3.0, AF + 2.36))] for y in (AY - e, AY + e)], lambda i, k: WHITE)    # roof
    block(bm, *x(IX, AX), AY - e, AY + e, 5.9, AF - .1, WHITE)
    block(bm, *x(AX - .1, AX + .75), AY - .75, AY + .75, AF - .16, AF, TAN)            # porch
    for y0, y1 in ((-e, -.72), (.72, e)):                            # outboard wall on both sides of the doorway
        block(bm, *x(AX - .16, AX), AY + y0, AY + y1, AF - .1, AF + 2.40, WHITE)
    for z in (AF - .02, 10.24):                                      # door rails
        block(bm, *x(AX - .02, AX + .17), AY - .78, AY + 2.3, z - .05, z + .05, SHELL)
    for y in (-.80, .80):                                            # frame marks
        block(bm, *x(AX - .02, AX + .05), AY + y - .07, AY + y + .07, AF + .1, 10.12, GOLD)
    block(bm, *x(AX - .02, AX + .06), AY - 1.25, AY - .95, AF + 1.2, AF + 1.6, DRIVE)
    for i in range(2):
        block(bm, *x(AX - .1, AX + .35 + .2 * i), AY - .45, AY + .45, AF - .75 - .55 * i, AF - .65 - .55 * i, SHELL)

    # the room: 2.7 m deep, 2.9 m wide, 2.3 m high
    fr, HI = rooms, AF + 2.32
    block(fr, *x(IX, AX - .1), AY - RW, AY + RW, AF - .1, AF, SHELL)
    for i in range(9):                                               # grip strips across the floor
        block(fr, *x(IX + .22 + i * .30, IX + .30 + i * .30), AY - RW + .55, AY + RW - .50, AF - .01, AF + .015, DARK if i % 4 else GOLD)
    block(fr, *x(IX, AX - .1), AY - RW, AY + RW, HI, HI + .08, WHITE)
    for y in (-1, 1):
        block(fr, *x(IX, AX - .1), AY + y * RW, AY + y * (RW + .1), AF, HI, WHITE)
        block(fr, *x(IX + .2, AX - .35), AY + y * .82, AY + y * .94, HI - .05, HI + .01, CABIN)
    # suit racks on the forward wall: two alcoves, each holding a suit
    for i in range(2):
        c = IX + .78 + i * 1.18
        for q in (-.54, .54):
            block(fr, *x(c + q - .04, c + q + .04), AY - RW, AY - RW + .50, AF, AF + 2.12, TAN)
        block(fr, *x(c - .54, c + .54), AY - RW, AY - RW + .50, AF + 2.10, AF + 2.18, TAN)
        block(fr, *x(c - .40, c + .40), AY - RW + .44, AY - RW + .50, AF + 2.11, AF + 2.17, CABIN)
        rod(fr, (s * (c - .5), AY - RW + .16, AF + 1.55), (s * (c + .5), AY - RW + .16, AF + 1.55), .03, SHELL, 6)
        if i:                                                        # the other suit is out with its owner: boots' step and hook only
            rack_suit(fr, Vector((s * c, AY - RW + .30, AF)))
        else:
            block(fr, *x(c - .22, c + .22), AY - RW + .10, AY - RW + .42, AF, AF + .12, SHELL)
            rod(fr, (s * c, AY - RW + .02, AF + 1.45), (s * c, AY - RW + .22, AF + 1.50), .03, GOLD, 6)
    # bench on the aft wall with lockers over it
    block(fr, *x(IX + .25, AX - .55), AY + RW - .46, AY + RW, AF + .40, AF + .47, TAN)
    for q in (IX + .4, AX - .75):
        block(fr, *x(q, q + .08), AY + RW - .42, AY + RW, AF, AF + .41, SHELL)
    for i in range(3):
        a = IX + .28 + i * .68
        block(fr, *x(a, a + .62), AY + RW - .34, AY + RW, AF + 1.45, AF + 2.05, WHITE)
        block(fr, *x(a + .24, a + .38), AY + RW - .37, AY + RW - .33, AF + 1.52, AF + 1.56, GOLD)
    # pressure panel, gauge and paired status lamps by the outer door
    block(fr, *x(AX - .24, AX - .15), AY - 1.30, AY - .86, AF + 1.05, AF + 1.70, SHELL)
    block(fr, *x(AX - .26, AX - .23), AY - 1.24, AY - .92, AF + 1.42, AF + 1.64, CABIN)
    for i in range(3):
        block(fr, *x(AX - .27, AX - .23), AY - 1.24 + i * .115, AY - 1.15 + i * .115, AF + 1.14, AF + 1.24, GOLD if i else DRIVE)
    for y in (-.90, .90):                                            # handholds beside the doorway
        rod(fr, (s * (AX - .24), AY + y * .92, AF + .75), (s * (AX - .24), AY + y * .92, AF + 1.0), .025, GOLD, 5)
        rod(fr, (s * 3.55, AY + y * 1.1, AF + .8), (s * 3.55, AY + y * 1.1, AF + 1.6), .025, GOLD, 5)
    # wall and frame of the inner door
    for y0, y1 in ((-RW, -.62), (.62, RW)):
        block(fr, *x(IX - .12, IX + .02), AY + y0, AY + y1, AF, HI, WHITE)
        block(fr, *x(IX - .16, IX + .06), AY + math.copysign(.60, y0 + y1), AY + math.copysign(.69, y0 + y1), AF, AF + 2.12, GOLD)
    block(fr, *x(IX - .12, IX + .02), AY - .62, AY + .62, AF + 2.10, HI, WHITE)
    g = bmesh.new()
    block(g, -.04, .04, -.64, .64, -1.05, 1.05, WHITE)
    block(g, -.055, .055, -.5, .5, -.92, -.10, TAN)
    block(g, -.055, .055, -.20, .20, .28, .78, CABIN)
    k = len(airlocks) + 1
    ob = finish(g, f"AirlockInner_{k:02d}", root, loc=(s * (IX - .19), AY, AF + 1.05))
    collision(f"Collision_AirlockInner_{k:02d}", ob, -.07, .07, -.64, .64, -1.05, 1.05)
    inner_doors.append(ob)
    block(fr, *x(AX - .20, AX - .15), AY + .82, AY + 1.10, AF + 1.42, AF + 1.92, SHELL)
    for label, mat, z in (("Safe", GREEN, 1.79), ("Unsafe", DARK, 1.55)):              # one lit, one dark; the game swaps their materials
        ring(fr, (s * (AX - .20), AY + .96, AF + z), (-s, 0, 0), ((-.01, .095), (.035, .095), (.035, .075), (-.01, .075)), GOLD, 10)
        g = bmesh.new()
        turned(g, (0, 0, 0), (-s * .05, 0, 0), ((0, .075), (.5, .068), (1, .03)), mat, 14)
        finish(g, f"Airlock_{k:02d}_Light_{label}", root, loc=(s * (AX - .20), AY + .96, AF + z))
    g = bmesh.new()
    block(g, -.05, .05, -.70, .70, -1.16, 1.16, TAN)
    block(g, s * .04, s * .08, -.55, .55, -1.0, 1.0, WHITE)
    block(g, s * .06, s * .10, -.2, .2, .35, .85, CABIN)
    block(g, -s * .04, -s * .07, -.55, .55, -1.0, 1.0, WHITE)
    block(g, -s * .06, -s * .09, -.2, .2, .35, .85, CABIN)
    n = len(airlocks) + 1
    at = Vector((s * (AX + .07), AY, AF + 1.14))
    ob = finish(g, f"AirlockDoor_{n:02d}", root, loc=at)
    collision(f"Collision_AirlockDoor_{n:02d}", ob, -.08, .08, -.70, .70, -1.16, 1.16)
    airlock_doors.append(ob)
    airlocks.append((Vector((s * AX, AY, AF)), Vector((s, 0, 0))))

    # rails: along the shoulder from bridge to drive, over both crossings, down the outer hull
    up = Vector((0, 0, 1))
    shoulder = lambda y: CENTER.point(s, 0, .93, y)
    handrail(bm, [shoulder(y) for y in (-31, -20, -8, 4, 16.5)], up, 1.0, 4.2)
    handrail(bm, [shoulder(y) for y in (28.5, 36, 44, 49)], up)
    h = PORT if s > 0 else STBD
    handrail(bm, [h.point(s, -1, .5 - s * .38 * h.sign, y) for y in (-24, -14, -4, 8, 20, 32, 42)], up, 1.0, 4.5)
    for c in CROSSINGS:
        a, b = [(node(s, i, c) + node(s, i, c + 1)) / 2 + Vector((0, .75, .85)) for i in (0, NU)]
        handrail(bm, [a, b], up, 1.35, 2.6)
    # escape pods: hatches along the outboard flank, clear of collars and radiators
    for y in (9, 13, 25, 29.5, 34):
        f = h.frame(s, 2, .5, y)
        p, n = f.translation, f.col[2].to_3d()
        ring(bm, p, n, ((-.2, 1.06), (.14, 1.06), (.20, .96), (.20, .84), (-.2, .84)), (TAN, GOLD, GOLD, DARK, DARK), 8)
        turned(bm, p - n * .2, p + n * .16, ((0, .80), (.8, .80), (1, .60)), WHITE, 8)
        rod(bm, p + n * .1, p + n * .20, .16, DRIVE, 6)
        escapes.append((p + n * .2, n))
    # holds at the places worth a visit: lances, drive, radiators, bow arrays, tractor and bay
    for p, n, a in ((node(s, 1, 0, HALF) + Vector((0, -.6, .35)), (0, 0, 1), (1, 0, 0)), (node(s, 2, 5, HALF) + Vector((0, 0, .3)), (0, 0, 1), (1, 0, 0)),
                    (h.point(s, -1, .5, 49.5), (0, 0, 1), (1, 0, 0)), (CENTER.point(s, -1, .8, 55), (0, 0, 1), (1, 0, 0)),
                    (h.point(s, 0, .04, 14), (0, 0, 1), (0, 1, 0)), (CENTER.point(s, 0, .5, -49), CENTER.frame(s, 0, .5, -49).col[2].to_3d(), (0, 1, 0)),
                    (Vector((s * 7.6, 22.2, -5.25)), (s, 0, .3), (0, 1, 0)), (Vector((s * 2.3, 23.05, -3.7)), (0, 1, 0), (0, 0, 1))):
        grab_handle(bm, p, n, a)
        grabs.append((p + Vector(n).normalized() * .18, Vector(n)))
    grabs.append((Vector((s * (AX + .1), AY - .87, AF + 1.1)), Vector((s, 0, 0))))
    rod(bm, (s * (AX + .16), AY - .87, AF + .7), (s * (AX + .16), AY - .87, AF + 1.6), .04, GOLD, 4)
    for z in (AF + .72, AF + 1.58):
        rod(bm, (s * (AX - .05), AY - .87, z), (s * (AX + .16), AY - .87, z), .04, GOLD, 4)
finish(bm, "SpacewalkFittings", root)
fr = rooms                                                           # the cross corridor through the spine joins both airlocks
W2, HI = .95, AF + 2.30
block(fr, -IX, IX, AY - W2, AY + W2, AF - .1, AF, TAN)
block(fr, -IX, IX, AY - .32, AY + .32, AF - .01, AF + .012, SHELL)
block(fr, -IX, IX, AY - W2, AY + W2, HI, HI + .06, WHITE)
for y in (-1, 1):
    block(fr, -IX, IX, AY + y * W2, AY + y * (W2 + .1), AF, HI, WHITE)
    block(fr, -2.7, 2.7, AY + y * (W2 - .10), AY + y * (W2 - .02), HI - .16, HI - .04, CABIN)
    block(fr, -IX, IX, AY + y * (W2 - .03), AY + y * (W2 + .02), AF + .12, AF + .30, GOLD)
    for x in (-1.9, 1.9):                                            # frames
        block(fr, x - .08, x + .08, AY + y * (W2 - .12), AY + y * W2, AF, HI, TAN)
        block(fr, x - .08, x + .08, AY - W2, AY + W2, HI - .10, HI, TAN)
    for e in (-1, 1):
        rod(fr, (e * .66, AY + y * (W2 - .10), AF + 1.0), (e * 1.75, AY + y * (W2 - .10), AF + 1.0), .025, GOLD, 6)
    block(fr, -.52, .52, AY + y * (W2 - .06), AY + y * (W2 + .01), AF, AF + 2.05, SHELL)       # doors fore and aft into the ship
    block(fr, -.44, .44, AY + y * (W2 - .09), AY + y * W2, AF + .05, AF + 1.98, WHITE)
    block(fr, -.16, .16, AY + y * (W2 - .11), AY + y * W2, AF + 1.3, AF + 1.68, CABIN)
soften(finish(fr, "AirlockRooms", root), 48)
for ob in (skins["Center"], skins["Spine"]):                         # open the hull where the rooms and corridor pass through it
    g = bmesh.new()
    for x0, x1, w in ((-5.9, 5.9, RW + .12), ):
        block(g, x0, x1, AY - w, AY + w, AF - .12, AF + 2.44, 0)
    tool = finish(g, "Cutter", None)
    m = ob.modifiers.new("Airlock opening", "BOOLEAN")
    m.object, m.solver, m.operation = tool, "EXACT", "DIFFERENCE"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool)

# ---------------------------------------------------------------- craft bay in a faired ventral hull, open aft
BY0, BY1, BW, BZ0, BZ1 = 6.0, 23.0, 7.15, -13.0, -5.7                # clear opening 14.3 by 7.3 m
CRAFT_AT = Vector((0, 14.6, BZ0 + 3.245))                             # standing on its deployed legs
KW = curve([(-30, .6), (-22, 2.4), (-10, 5.4), (3, 8.3), (23, 8.4)])
KB = curve([(-30, -2.2), (-22, -5.0), (-10, -9.8), (4, -13.3), (23, -13.7)])


def keel_loop(y):
    w, lo = KW(y), KB(y)
    hi = CENTER.fz(y) - .6 * CENTER.fd(y) + .1
    hx = min(w * .9, .74 * CENTER.fw(y))
    m = lo + .62 * (hi - lo)
    return [Vector((a, y, b)) for a, b in ((hx, hi), (w, m), (w * .985, lo + .10 * (hi - lo)), (w * .90, lo), (-w * .90, lo),
                                           (-w * .985, lo + .10 * (hi - lo)), (-w, m), (-hx, hi))]


def bay_loop(y, grow=0.0):
    w, lo, hi, c = BW + grow, BZ0 - grow, BZ1 + grow, .6
    return [Vector((a, y, b)) for a, b in ((w - c, hi), (w, hi - c), (w, lo + c), (w - c, lo), (c - w, lo), (-w, lo + c), (-w, hi - c), (c - w, hi))]


bm = bmesh.new()
ys = [-30 + 53 * i / 19 for i in range(20)]
loft(bm, [keel_loop(y) for y in ys] + [bay_loop(BY1, .12), bay_loop(BY1 - .25), bay_loop(BY0)],
     lambda i, k: TAN if i is None or i >= 21 else SHELL if i >= 19 else TAN if k in (2, 3, 4) else WHITE)
for s in (-1, 1):
    for z in (BZ0 + 1.3, BZ1 - 1.3):                                 # wall light lines
        block(bm, s * (BW - .1), s * (BW + .02), BY0 + .4, BY1 - .6, z - .09, z + .09, CABIN)
    for y in (9, 12.2, 15.4, 18.6):
        block(bm, s * (BW - .16), s * (BW + .05), y - .14, y + .14, BZ0 + .6, BZ1 - .6, SHELL)
    block(bm, s * 1.7, s * 2.1, BY0 + 2.5, BY1 - .3, BZ0 - .02, BZ0 + .10, SHELL)    # cradle rails
    block(bm, s * 1.66, s * 2.14, BY1 - .8, BY1 - .3, BZ0 - .01, BZ0 + .095, GOLD)
    for x in (2.6, 5.4):
        block(bm, s * x, s * (x + .3), BY0 + .5, BY1 - .6, BZ1 - .14, BZ1 + .02, CABIN)
    for i in range(5):                                               # guide lights up both sides of the opening
        z = BZ0 + 1.2 + i * 1.22
        block(bm, s * (BW + .22), s * (BW + .5), BY1 - .02, BY1 + .07, z - .12, z + .12, DRIVE)
block(bm, -.12, .12, BY0 + .3, BY1 - .3, BZ0 - .02, BZ0 + .02, GOLD)  # painted centre line
block(bm, -.12, .12, BY0 - .02, BY0 + .06, BZ0 + 2.6, BZ1 - .3, GOLD)
block(bm, -.75, .75, BY0 - .02, BY0 + .12, BZ0 + .1, BZ0 + 2.3, SHELL)
block(bm, -.55, .55, BY0 + .05, BY0 + .2, BZ0 + .2, BZ0 + 2.1, WHITE)
block(bm, -.2, .2, BY0 + .1, BY0 + .25, BZ0 + 1.3, BZ0 + 1.7, CABIN)
# tractor projector: three nested lens rings over the bay doors, facing aft
TR = Vector((0, BY1 - .1, -3.75))
for r, d in ((1.50, .55), (1.02, .80), (.56, 1.05)):
    ring(bm, TR, (0, 1, 0), ((-.3, r), (d - .1, r), (d, r - .06), (d, r - .20), (d - .1, r - .26), (-.3, r - .26)), (WHITE, WHITE, SHELL, SHELL, DARK, DARK), 18)
    ring(bm, TR, (0, 1, 0), ((-.1, r - .27), (d - .28, r - .27), (d - .28, r - .36), (-.1, r - .36)), DRIVE, 18)
turned(bm, TR - Vector((0, .2, 0)), TR + Vector((0, 1.1, 0)), ((0, .2), (1, .12)), BRONZE, 12)
soften(finish(bm, "CraftBay", root), 28)

# bay interior: control room, crane, stores and markings, all clear of the flight path
bm = bmesh.new()
zf, zt = -9.7, BZ1 + .05
q = lambda x, y, z: Vector((x, y, z))
for s in (-1, 1):                                                    # control room set into the forward wall
    block(bm, s * 3.9, s * 4.2, BY0 - .1, BY0 + 1.5, zf - .2, zt, WHITE)
    for x in (.65, 1.95, 3.2):
        beam(bm, (s * x, BY0 + 1.42, zf + .75), (s * x, BY0 + 1.0, zt - .8), .12, .16, SHELL, (1, 0, 0))
block(bm, -4.2, 4.2, BY0 - .1, BY0 + 1.7, zf - .35, zf, WHITE)
block(bm, -4.2, 4.2, BY0 + 1.65, BY0 + 1.74, zf - .30, zf - .12, GOLD)
block(bm, -4.0, 4.0, BY0 + 1.3, BY0 + 1.55, zf - .1, zf + .75, WHITE)
block(bm, -4.0, 4.0, BY0 + .75, BY0 + 1.15, zt - .85, zt, WHITE)
block(bm, -3.9, 3.9, BY0 + .05, BY0 + .12, zf, zt - .3, TAN)
for i in range(4):                                                   # consoles, displays and ceiling light
    x = -2.85 + i * 1.9
    block(bm, x - .75, x + .75, BY0 + .75, BY0 + 1.25, zf, zf + .70, SHELL)
    block(bm, x - .55, x + .55, BY0 + .11, BY0 + .16, zf + 1.1, zf + 2.0, CABIN if i % 2 else DRIVE)
block(bm, -3.5, 3.5, BY0 + .35, BY0 + .55, zt - .42, zt - .32, CABIN)
glass = [q(x, y, z) for x, y, z in ((-3.9, BY0 + 1.42, zf + .75), (3.9, BY0 + 1.42, zf + .75), (3.9, BY0 + 1.0, zt - .85), (-3.9, BY0 + 1.0, zt - .85))]
loft(bm, [glass, [p + Vector((0, -.05, 0)) for p in glass]], lambda i, k: GLASS)
for s in (-1, 1):
    block(bm, s * 5.95, s * 6.25, BY0 + .3, BY1 - .9, BZ1 - .55, BZ1 - .25, SHELL)     # crane runway
    for y in (8, 12.2, 16.4, 20.6):
        block(bm, s * 6.0, s * 6.2, y - .12, y + .12, BZ1 - .3, BZ1 + .02, SHELL)
    for y0, y1, h0 in ((7.0, 8.6, 1.5), (17.6, 19.3, 1.6), (19.6, 21.0, 1.1)):           # cargo in lashed stacks
        c, w = (y0 + y1) / 2, y1 - y0
        block(bm, s * 5.45, s * 6.85, y0, y1, BZ0, BZ0 + h0, WHITE if h0 > 1.2 else TAN)
        for d in (-.28, .28):
            block(bm, s * 5.40, s * 6.90, c + d * w - .07, c + d * w + .07, BZ0, BZ0 + h0 + .05, SHELL)
        if h0 > 1.4:
            block(bm, s * 5.65, s * 6.8, y0 + .15, y1 - .3, BZ0 + h0, BZ0 + h0 + .85, TAN)
            block(bm, s * 5.62, s * 5.66, c - .35, c + .15, BZ0 + h0 + .25, BZ0 + h0 + .6, GOLD)
    block(bm, s * (BW - .14), s * (BW + .02), 9.6, 10.9, BZ0 + .05, BZ0 + 2.25, SHELL)   # side crew doors
    block(bm, s * (BW - .20), s * (BW + .02), 9.78, 10.72, BZ0 + .1, BZ0 + 2.1, WHITE)
    block(bm, s * (BW - .24), s * (BW - .1), 10.05, 10.45, BZ0 + 1.35, BZ0 + 1.75, CABIN)
    ring(bm, (s * (BW - .1), 16.9, -9.7), (-s, 0, 0), ((0, .62), (.34, .62), (.34, .40), (0, .40)), TAN, 14)        # service hose reel
    ring(bm, (s * (BW - .1), 16.9, -9.7), (-s, 0, 0), ((-.05, .74), (.05, .74), (.05, .2), (-.05, .2)), SHELL, 14)
    for y0, y1 in ((9.1, 20.6),):                                    # landing outline on the floor
        block(bm, s * 3.45, s * 3.62, y0, y1, BZ0 - .02, BZ0 + .015, GOLD)
        for i in range(8):
            y = y0 + .4 + i * 1.5
            block(bm, s * 3.75, s * 3.95, y, y + .3, BZ0 - .02, BZ0 + .03, DRIVE)
for y in (9.1, 20.45):
    block(bm, -3.62, 3.62, y, y + .16, BZ0 - .02, BZ0 + .014, GOLD)
for i in range(-6, 7):                                               # threshold hatching at the doors
    block(bm, i * 1.05 - .28, i * 1.05 + .28, BY1 - 1.5, BY1 - .85, BZ0 - .02, BZ0 + .012, GOLD if i % 2 else DARK)
block(bm, -5.95, 5.95, 8.0, 8.5, BZ1 - .52, BZ1 - .18, WHITE)        # crane bridge and hoist, parked forward
block(bm, -5.0, -4.2, 7.9, 8.6, BZ1 - .95, BZ1 - .3, TAN)
rod(bm, (-4.6, 8.25, BZ1 - 1.6), (-4.6, 8.25, BZ1 - .9), .05, DARK, 6)
box(bm, T((-4.6, 8.25, BZ1 - 1.7)), (.35, .35, .3), GOLD)
for y in (BY1 - .55, BY1 - .20):                                     # emitter frame around the force field
    a, b = bay_loop(y, .02), bay_loop(y, -.16)
    c, d = [p + Vector((0, .12, 0)) for p in b], [p + Vector((0, .12, 0)) for p in a]
    coil_ring(bm, [a, b, c, d], (BRONZE, BRONZE, BRONZE, BRONZE))
coil_ring(bm, [bay_loop(BY1 - .40, .02), bay_loop(BY1 - .40, -.07), bay_loop(BY1 - .20, -.07), bay_loop(BY1 - .20, .02)], (DRIVE,) * 4)
finish(bm, "BayInterior", root)
bay_field("BayField_01", root, bay_loop(BY1 - .31, -.05))

doors, clamps = [], []
REACH = 3.91
bm = bmesh.new()
for s in (-1, 1):                                                    # clamp brackets and door hinges
    for y in (CRAFT_AT.y - 1.9, CRAFT_AT.y + .05):
        for z in (-.42, .42):
            zz = CRAFT_AT.z + 1.65 + z
            block(bm, s * 6.35, s * (BW + .05), y - .22, y + .22, zz - .07, zz + .07, SHELL)
    for z in (BZ0 + 1.1, (BZ0 + BZ1) / 2, BZ1 - 1.1):
        rod(bm, (s * (BW + .36), BY1 + .16, z - .3), (s * (BW + .36), BY1 + .16, z + .3), .16, TAN, 10)
finish(bm, "BayFittings", root)
for s, side in SIDE_NAMES:
    x = BW + .36
    H = BZ1 - BZ0 + .1
    bm = bmesh.new()                                                 # curved armoured leaf, hinged at the bay's side

    def leaf(a, z):
        return Vector((-s * a, .10 + .55 * math.sin(math.pi / 2 * a / (x - .03)), z)), Vector((0, 1, 0))
    skin_patch(bm, leaf, .12, x - .03, -H / 2, H / 2, 10, 1, -.06, .12, WHITE)
    for z in (-2.3, 0, 2.3):
        skin_patch(bm, leaf, .6, x - .6, z - .9, z + .9, 8, 1, .1, .19, TAN if z == 0 else WHITE)
    skin_patch(bm, leaf, x - .33, x - .03, -H / 2, H / 2, 2, 1, .1, .20, GOLD)
    ob = soften(finish(bm, f"BayDoor_{side}", root, loc=(s * x, BY1 + .16, (BZ0 + BZ1) / 2)), 30)
    convex(f"Collision_BayDoor_{side}", ob, [Vector((-s * a, y, z)) for a, y in ((0, 0), (0, .25), (x - .03, .55), (x - .03, .9)) for z in (-H / 2, H / 2)])
    doors.append((ob, s * rad(-104)))
    for y, end, turn in ((CRAFT_AT.y - 1.9, "Fore", 1), (CRAFT_AT.y + .05, "Aft", -1)):   # arms fold away from each other
        bm = bmesh.new()
        rod(bm, (0, 0, -.35), (0, 0, .35), .2, TAN)
        block(bm, 0, -s * (REACH - .36), -.11, .11, -.13, .13, WHITE)
        block(bm, -s * (REACH - .42), -s * REACH, -.2, .2, -.24, .24, GOLD)
        ob = finish(bm, f"BayClamp_{side}_{end}", root, loc=(s * 6.6, y, CRAFT_AT.z + 1.65))
        collision(f"Collision_BayClamp_{side}_{end}", ob, 0, -s * REACH, -.2, .2, -.24, .24)
        clamps.append((ob, s * turn * rad(86)))

# ---------------------------------------------------------------- docking data, markers, collision
empty("Dock_01_Rest", root, CRAFT_AT)
empty("Dock_01_Approach", root, CRAFT_AT + Vector((0, 36, 0)))
empty("Dock_01_Hold", root, CRAFT_AT + Vector((0, 68, -14)))
collision("Trigger_01", root, -BW, BW, BY0, BY1 + 6, BZ0, BZ1)
for i, p in enumerate(ports, 1):                                     # collars in the ship's own axes: 1-2 port, 3-4 starboard
    empty(f"Port_{i:02d}", root, p, R(90 if i < 3 else -90, "Z"))
for i, (p, d) in enumerate(jets, 1):
    aim_marker(f"RCS_{i:02d}", root, p, d)
for i, (p, _) in enumerate(mains, 1):
    aim_marker(f"Main_{i:02d}", root, p, (0, 1, 0))
for i, (ob, _, _) in enumerate(coil_glow, 1):                        # field axis of each coil
    aim_marker(f"FTL_{i:02d}", root, ob.location, (0, 0, -1))
for i, p in enumerate(launchers, 1):
    aim_marker(f"Launcher_{i:02d}", root, p, (0, -1, 0))
aim_marker("Tractor_01", root, TR + Vector((0, 1.1, 0)), (0, 1, -.12))

for i, (p, d) in enumerate(airlocks, 1):
    aim_marker(f"Airlock_{i:02d}", root, p, d)
    for q, (a, b) in enumerate(((-5.4, -RW), (RW, 5.4)), 1):
        s = d.x
        convex(f"Collision_Airlock_{i:02d}_{q}", root, [Vector((s * x, AY + y, z)) for x, y, z in (
            (3, a, 6), (3, b, 6), (3, a, 8.6 if q == 1 else 10.6), (3, b, 10.6 if q == 1 else 8.6), (AX, a if q == 2 else b, 6), (AX, a if q == 2 else b, 10.1),
            (5, a, 6.4), (5, b, 6.4), (5, a, 8), (5, b, 8))])
    collision(f"Collision_AirlockFloor_{i:02d}", root, d.x * IX, d.x * (AX + .75), AY - RW, AY + RW, 6, AF)
    for q, (y0, y1) in enumerate(((-RW, -.72), (.72, RW)), 1):       # walls beside each doorway
        collision(f"Collision_AirlockWall_{i:02d}_{q}", root, d.x * (AX - .16), d.x * AX, AY + y0, AY + y1, AF, 10.3)
        collision(f"Collision_AirlockWall_{i:02d}_{q + 2}", root, d.x * (IX - .12), d.x * IX, AY + y0, AY + y1, AF, 10.2)
for i, (p, d) in enumerate(escapes, 1):
    aim_marker(f"Escape_{i:02d}", root, p, d)
for i, (p, d) in enumerate(grabs, 1):
    aim_marker(f"Grab_{i:02d}", root, p, d)

collision("Collision_Corridor", root, -IX, IX, AY - .95, AY + .95, 6, AF)
for h in HULLS:
    gap = [AY - RW - .1, AY + RW + .1] if h is CENTER else []            # the airlock corridor stays open
    ys = sorted([h.y0] + h.seams[1::2] + [h.y1] + gap)
    for i, (a, b) in enumerate(zip(ys, ys[1:]), 1):
        pts = h.loop(a)[::2] + h.loop((a + b) / 2)[::2] + h.loop(b)[::2]
        if gap and a == gap[0]:
            pts = [Vector((p.x, p.y, min(p.z, AF - .1))) for p in pts]
        convex(f"Collision_Hull_{h.name}_{i}", root, pts)
for i, (a, b) in enumerate(((-57.2, -48), (-48, F0), (F0, -13), (-13, F1), (F1, AY - RW - .1), (AY - RW - .1, AY + RW + .1), (AY + RW + .1, 34), (34, 48)), 1):
    pts = [dorsal(y, d)[0] for y in (a, (a + b) / 2, b) for d in range(-90, 91, 30)]
    if i == 6:
        pts = [Vector((p.x, p.y, max(p.z, AF + 2.4))) for p in pts]
    convex(f"Collision_Dorsal_{i}", root, pts)
for s, side in SIDE_NAMES:
    for i in range(NU):
        for q, (j0, j1) in enumerate(((0, 5), (5, NY)), 1):
            convex(f"Collision_Deck_{side}_{i + 1}_{q}", root, [node(s, i + a, j, lf) for a in (0, 1) for j in (j0, j1) for lf in (-1.6, 1.6)])
    collision(f"Collision_BayWall_{side}", root, s * BW, s * 7.9, BY0, BY1, BZ0 - .6, BZ1 + .6)
collision("Collision_BayFloor", root, -BW, BW, BY0, BY1, BZ0 - .6, BZ0)
collision("Collision_BayRoof", root, -BW, BW, BY0, BY1, BZ1, BZ1 + .6)
convex("Collision_Keel", root, keel_loop(-30) + keel_loop(-10) + keel_loop(BY0))

unwrap(root.children_recursive)

# ---------------------------------------------------------------- clips
for i, ob in enumerate(heads):                                       # one arm spacing per loop, so it is seamless
    clip(ob, "Survey_Idle", "rotation_euler", 2, [(0, 0), (10, rad(120) * (-1 if i else 1))], "LINEAR")
for n, (ob, a) in enumerate(shutters):                               # shutters roll up out of the coaming, bow to stern
    begin = (n // 2) * .15
    clip(ob, "Garden_Shutters_Close", "rotation_euler", 1, [(0, a), (begin, a), (begin + 1.6, 0)] if begin else [(0, a), (1.6, 0)])
for ob, a in doors:
    clip(ob, "BayDoor_Open", "rotation_euler", 2, [(0, 0), (2.5, a)])
for ob, a in clamps:
    clip(ob, "Clamps_Close", "rotation_euler", 2, [(0, a), (1.2, 0)])
for i, ob in enumerate(airlock_doors, 1):                            # outer doors slide aft along the housing
    y = ob.location.y
    clip(ob, f"Airlock_{i:02d}_Open", "location", 1, [(0, y), (1.4, y + 1.42)])
for i, ob in enumerate(inner_doors, 1):
    y = ob.location.y
    clip(ob, f"Airlock_{i:02d}_Inner_Open", "location", 1, [(0, y), (1.2, y - 1.24)])
for ob, up in lances:
    z = ob.location.z
    clip(ob, "Weapons_Deploy", "location", 2, [(0, z), (1.5, z + up)])
for ob, i, j in coil_glow:                                           # the charge runs outward and aft across the lattice
    begin = .1 + i * .35 + j * .17
    low = (.99, .99, .30)
    clip(ob, "FTL_Charge", "scale", -1, [(0, low), (begin, low), (begin + .5, (1, 1, .95)), (begin + .8, (1, 1, .6)), (4, (1, 1, 1.02))])
for ob in drive_glow:
    y = ob.location.y
    clip(ob, "Drive_Ignite", "location", 1, [(0, y), (1.5, y + .52)])
export("open_horizon", root)

# ---------------------------------------------------------------- renders
st = Stage()
st.space_light()
for i in range(BAYS):
    y = (FY[i] + FY[i + 1]) / 2
    st.lamp("POINT", 380, (1, .82, .56), (0, y, dorsal_axis(y) + DR(y) * .72))
for y in (8.5, 14, 20):
    for x in (-5, 5):
        st.lamp("POINT", 170, (1, .82, .56), (x, y, BZ1 - .8), .3)
if __name__ == "__main__":
    pose("FTL_Charge", "Drive_Ignite")
    st.shoot("1_hero", (104, -152, 66), (3, -3, 0), 54)
    st.shoot("2_top", (0, -4, 238), None, top=True)
    st.shoot("3_side", (222, -18, 24), (0, -4, 0))
    st.shoot("4_rear", (-92, 158, 66), (2, -2, 0), 54)
    st.shoot("5_below", (96, 140, -92), (2, 8, 1), 44)
    lamps = [st.lamp("POINT", e, (1, .84, .62), (x, AY + y, AF + 1.9), .25) for x, y, e in ((4.6, .3, 60), (2.0, 0, 16), (5.2, -.2, 26))]
    pose("Airlock_01_Inner_Open")
    st.shoot("28_airlock_inside", (2.35, AY + .30, AF + 1.62), (5.4, AY - .34, AF + 1.05), 18)
    if "close" in OPT:                                        # inspection views while iterating
        pose("BayDoor_Open", "Weapons_Deploy", "Airlock_01_Open")
        st.shoot("c1_bay", (3, 43, -8.6), (0, 6, -9.4), 30)
        st.shoot("c6_radiator", (44, -14, 14), (24, 4, -1), 40)
        st.shoot("c8_aft", (-44, 62, 26), (-24, 24, 0), 45)
        st.shoot("c7_suit", (3.35, AY + .55, AF + 1.5), (5.0, AY - 1.1, AF + 1.05), 22)
        st.shoot("c2_airlock", (24, 34, 17), (6, 21, 8), 50)
        st.shoot("c0_garden", (34, -44, 26), (2, -14, 8), 45)
        st.shoot("c3_bridge", (16, -78, 20), (0, -50, 7), 50)
        st.shoot("c4_pods", (62, 30, 2), (26, 18, -4), 45)
        st.shoot("c5_lance", (22, -44, 16), (12, -18, 1), 45)
    pose()
    save("open_horizon")
    report(root, "open_horizon")
