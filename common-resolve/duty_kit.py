"""What every duty room of the Common Resolve has for hard days: handles, armored console ends, emergency lockers, jump seats, battery lamps.

In a room's build script, once its own helpers, materials and turned() exist:
    import duty_kit
    duty_kit.use(globals())
A frame m always has X to the right of whoever faces the thing, Y up and Z out towards them.
"""
import math

import numpy as np
from mathutils import Matrix, Vector

Z = Vector((0, 0, 1))
NEEDS = ("box", "sweep", "smooth", "revolve", "loft", "framed", "flat_at", "soften", "fastener", "plate", "ring_of", "turned",
         "PEARL", "PALE", "SHADE", "BLUE", "DARK", "BRONZE", "FIELD", "CLOTH", "EDGE", "RED", "TINT", "EMERGENCY")


def use(room):
    """Takes the helpers and material numbers of the script that builds the room."""
    globals().update({k: room[k] for k in NEEDS})


def grab(bm, points, r=.0135, mat=None):
    """A handle to hold on to when the ship is hit: a bent bar between two bolted feet. points: from foot to foot."""
    sweep(bm, smooth(points, 6), r, EDGE if mat is None else mat, 18)
    for a, b in ((points[0], points[1]), (points[-1], points[-2])):
        m = Matrix.Translation(a) @ (b - a).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        revolve(bm, [(r * 2.1, -.004), (r * 2.1, .005), (r * 1.8, .008), (r * 1.25, .008), (r * 1.15, .016), (r * .9, .016)], [SHADE, SHADE, SHADE, BRONZE, BRONZE], m, 32, closed=False)


CHEEK = [(-.040, .700), (-.046, .735), (-.040, .772), (-.015, .790), (.29, .806), (.345, .840), (.585, 1.020), (.640, 1.040), (.700, 1.036), (.738, 1.005), (.742, .955), (.728, .055), (.715, .010), (.400, .010), (.375, .040), (.330, .520), (.250, .610), (.02, .668)]


def rounded(poly, r, n=4):
    """The closed outline with each corner drawn as an arc of radius r, or as large as its sides allow."""
    out, q = [], [Vector(p) for p in poly]
    for i, p in enumerate(q):
        a, b = q[i - 1] - p, q[(i + 1) % len(q)] - p
        half = a.angle(b) / 2
        if half > math.pi / 2 - .01:
            out.append(p)
            continue
        d = min(r / math.tan(half), a.length * .49, b.length * .49)
        mid = p + (a.normalized() + b.normalized()).normalized() * d / math.cos(half)
        s, e = p + a.normalized() * d - mid, p + b.normalized() * d - mid
        turn = s.angle_signed(e)
        out += [mid + Matrix.Rotation(-turn * k / n, 2) @ s for k in range(n + 1)]
    return out


def inset(poly, d):
    """The closed outline, d further in all round."""
    n = len(poly)
    way = 1 if sum(poly[i - 1].x * poly[i].y - poly[i].x * poly[i - 1].y for i in range(n)) > 0 else -1
    out = []
    for i, p in enumerate(poly):
        a, b = (p - poly[i - 1]).normalized(), (poly[(i + 1) % n] - p).normalized()
        t = (a + b).normalized()
        out.append(p + Vector((-t.y, t.x)) * way * d / max(t.dot(a), .5))
    return out


def armour(bm, K, R, face, a0, a1, lift=0.0, squeeze=1.0, thick=.058):
    """What a console keeps its crew behind: a heavy cheek at either end with a light that tells how the station is, and a rail to hold on to
    along the outside."""
    up = lambda z: z + (lift if z > .2 else 0)     # noqa: E731
    soften(bm, 0)
    for a, s in ((a0, -1), (a1, 1)):
        t = math.radians(face + a)
        out, side = Vector((math.cos(t), math.sin(t), 0)), Vector((-math.sin(t), math.cos(t), 0)) * s
        at = lambda d, z, o: turned(K, R, face, a, d, up(z), 0, squeeze) + side * o     # noqa: E731
        shape, r, bend = rounded([(d * squeeze, z) for d, z in CHEEK], .022), .0085 if thick < .04 else .012, [math.radians(30 * k) for k in range(4)]
        rows = [(-.004 + r * (1 - math.sin(q)), r * (1 - math.cos(q))) for q in bend[::-1]] + [(thick - r * (1 - math.sin(q)), r * (1 - math.cos(q))) for q in bend]      # one plain piece with a round edge
        loft(bm, [[at(p.x / squeeze, p.y, o) for p in inset(shape, in_)] for o, in_ in rows], EDGE)
        soften(bm, 0)
        m = Matrix.Translation(at(.53, .47, thick)) @ Matrix((side.cross(Z) * -1, Z, side)).transposed().to_4x4()
        if m.to_3x3().determinant() < 0:
            m = m @ Matrix.Diagonal((-1, 1, 1, 1))
        if squeeze == 1:
            plate(bm, flat_at(m @ Matrix.Translation((-.13, -.30, 0))), .26, .34, BLUE)
            box(bm, m @ Matrix.Translation((0, .165 + lift * .8, 0)), (.215, .050, .012), DARK, .004)      # all is well, needs care, out of order: one of three is lit
            for k, mat in enumerate((FIELD, SHADE, SHADE)):
                box(bm, m @ Matrix.Translation((-.068 + .068 * k, .165 + lift * .8, .0065)), (.050, .020, .005), mat, .0015)
        soften(bm, 0)
    if squeeze == 1:
        rail = [turned(K, R, face, a, .795, .925 + lift) for a in np.linspace(a0 + 5, a1 - 5, 33)]
        ends_ = [turned(K, R, face, a, .705, .925 + lift) for a in (a0 + 5, a1 - 5)]
        grab(bm, [ends_[0], ends_[0].lerp(rail[0], .7), *rail[1:-1], ends_[1].lerp(rail[-1], .7), ends_[1]], .016)
        for a in (a0 + (a1 - a0) * k / 3 for k in (1, 2)):
            p, q = turned(K, R, face, a, .705, .895 + lift), turned(K, R, face, a, .795, .925 + lift)
            sweep(bm, smooth([p, p.lerp(q, .6) - Z * .010, q - Z * .004], 6), .0095, BRONZE, 14)
    soften(bm, 0)


def extinguisher(bm, m, high=.46, r=.068):
    """m: Y up from its foot, Z towards whoever takes it."""
    turn = m @ Matrix.Rotation(-math.pi / 2, 4, "X")
    dome = [(r * math.cos(q), high - r * .8 + r * .8 * math.sin(q)) for q in np.linspace(0, 1.25, 10)]
    revolve(bm, [(0, .002), (r - .010, .002), (r - .002, .008), (r, .018), (r, high * .58), (r, high * .66)] + dome + [(.020, high + .004), (.020, high + .030), (0, high + .030)], [RED] * 4 + [PEARL] + [RED] * 10 + [BRONZE] * 3, turn, 48, closed=False)
    box(bm, m @ Matrix.Translation((0, high + .045, .006)), (.030, .034, .060), SHADE, .005)
    sweep(bm, smooth([m @ Vector(q) for q in ((0, high + .058, -.030), (0, high + .072, .010), (0, high + .070, .055), (0, high + .052, .080))], 6), .0075, DARK, 14)
    sweep(bm, smooth([m @ Vector(q) for q in ((.014, high + .040, .020), (.060, high + .030, .040), (.082, high - .06, .040), (.080, high * .45, .036), (.076, high * .25, .030))], 7), .009, DARK, 14)
    revolve(bm, [(.009, 0), (.011, .01), (.019, .075), (.016, .075), (.008, .02)], DARK, m @ Matrix.Translation((.076, high * .27, .030)) @ Matrix.Rotation(math.pi / 2, 4, "X"), 24, closed=False)
    for y in (high * .30, high * .74):           # quick straps
        revolve(bm, [(r + .0015, -.013), (r + .0045, -.012), (r + .0045, .012), (r + .0015, .013)], DARK, turn @ Matrix.Translation((0, 0, y)), 48, closed=False)
        box(bm, m @ Matrix.Translation((0, y, r + .007)), (.040, .034, .010), BRONZE, .003)


BAY, DEEP, TALL = .575, .34, 1.50                # one locker: width, depth, height without its foot


def locker(bm, m, open_=False):
    """An emergency locker, known in smoke by its red head and white bar. m: at its foot. open_: fire gear, which nobody should look for a handle to reach."""
    box(bm, m @ Matrix.Translation((0, .045, DEEP / 2 - .020)), (BAY - .02, .09, DEEP - .04), DARK, .004)        # plinth, back from the toes
    for dx in (-1, 1):
        box(bm, m @ Matrix.Translation((dx * (BAY / 2 - .014), .09 + TALL / 2, DEEP / 2)), (.028, TALL, DEEP), PALE, .006)
    for y in (.09 + .014, .09 + TALL - .014):
        box(bm, m @ Matrix.Translation((0, y, DEEP / 2)), (BAY - .057, .028, DEEP - .004), PALE, .003)
    box(bm, m @ Matrix.Translation((0, .09 + TALL / 2, .012)), (BAY - .057, TALL - .057, .020), DARK)
    box(bm, m @ Matrix.Translation((0, .09 + TALL - .075, DEEP - .016)), (BAY - .058, .090, .028), RED, .004)        # red head, white bar: found in smoke
    box(bm, m @ Matrix.Translation((0, .09 + TALL - .075, DEEP + .001)), (BAY - .20, .030, .010), PEARL, .002)
    box(bm, m @ Matrix.Translation((BAY / 2 - .060, .09 + TALL - .075, DEEP + .0005)), (.030, .030, .010), FIELD, .003)      # sealed and complete
    if open_:                               # open: nobody looks for a key in a fire
        for dx in (-.125, .085):
            extinguisher(bm, m @ Matrix.Translation((dx, .62, .17)))
        box(bm, m @ Matrix.Translation((0, .605, DEEP / 2)), (BAY - .057, .026, DEEP - .03), SHADE, .004)
        box(bm, m @ Matrix.Translation((0, .335, DEEP / 2 + .02)), (BAY - .10, .36, DEEP - .10), EDGE, .012)         # fire blankets in a drawer
        box(bm, m @ Matrix.Translation((0, .43, DEEP - .028)), (BAY - .16, .050, .010), RED, .004)
        grab(bm, [m @ Vector(q) for q in ((-.10, .33, DEEP - .030), (-.095, .33, DEEP + .010), (.095, .33, DEEP + .010), (.10, .33, DEEP - .030))], .009)
    else:
        lo, hi = .125, .09 + TALL - .130
        box(bm, m @ Matrix.Translation((0, (lo + hi) / 2, DEEP - .012)), (BAY - .066, hi - lo, .030), PALE, .006)
        soften(bm, 0)
        face = m @ Matrix.Translation((0, 0, DEEP + .003))
        framed(bm, flat_at(face @ Matrix.Translation((-.155, .90, 0))), .31, .42, r=.035, rim=.018, high=.010, fill=TINT, bend=1)
        for y in (.24, .36, .48, .60):       # pressed ribs
            box(bm, face @ Matrix.Translation((-.045, y, .0005)), (.33, .014, .007), SHADE, .002)
        box(bm, face @ Matrix.Translation((.185, .62, 0)), (.066, .25, .010), DARK, .006)           # one pull opens it, also with a glove
        grab(bm, [face @ Vector(q) for q in ((.185, .53, .004), (.185, .535, .046), (.185, .705, .046), (.185, .71, .004))], .0105, RED)
        for y in (.20, .78, 1.38):
            box(bm, face @ Matrix.Translation((-BAY / 2 + .043, y, .002)), (.022, .075, .014), BRONZE, .004)
        for dx in (-.215, .215):
            for y in (.155, 1.425):
                fastener(bm, face @ Matrix.Translation((dx, y, .0002)), .008)
    box(bm, m @ Matrix.Translation((0, .052, DEEP - .034)), (.36, .024, .016), EMERGENCY, .004)     # battery lamp at the feet


def jump_seat(bm, m):
    """A seat that folds down from the wall, with a five-point harness. m: on the wall, at the floor."""
    box(bm, m @ Matrix.Translation((0, .62, .012)), (.46, .90, .030), SHADE, .008)
    for d_, y_, w_, h_, t_, tilt in ((.255, .440, .42, .40, .075, 90 - 5), (.072, .745, .41, .50, .070, 4), (.066, 1.075, .30, .125, .065, 4)):     # pan, back, head
        f_ = m @ Matrix.Translation((0, y_, d_)) @ Matrix.Rotation(math.radians(-tilt), 4, "X")
        box(bm, f_ @ Matrix.Translation((0, 0, -t_ * .22)), (w_ + .02, h_ + .02, t_ * .45), EDGE, .012)
        box(bm, f_ @ Matrix.Translation((0, 0, t_ * .20)), (w_ - .02, h_ - .02, t_ * .75), CLOTH, .024)
        if h_ > .3:
            for dx in (-1, 1):               # bolsters
                box(bm, f_ @ Matrix.Translation((dx * (w_ / 2 - .035), 0, t_ * .52)), (.066, h_ - .05, .050), CLOTH, .020)
    for dx in (-.19, .19):                   # the pan folds up against the wall on these
        sweep(bm, [m @ Vector((dx * 1.16, .20, .030)), m @ Vector((dx * 1.16, .405, .385))], .011, BRONZE, 16)
        box(bm, m @ Matrix.Translation((dx * 1.16, .20, .030)), (.030, .060, .034), SHADE, .005)
        box(bm, m @ Matrix.Translation((dx * 1.16, .405, .385)), (.026, .036, .040), SHADE, .005)
    for dx in (-1, 1):                       # harness, hung up ready
        path_ = smooth([m @ Vector(q) for q in ((dx * .085, 1.010, .050), (dx * .088, .985, .108), (dx * .092, .90, .118), (dx * .098, .76, .126), (dx * .105, .64, .134))], 5)
        o = m.to_3x3()
        loft(bm, [[p + o @ Vector((ax, 0, az)) for ax, az in ((-.019, 0), (.019, 0), (.019, .0035), (-.019, .0035))] for p in path_], DARK)
        box(bm, Matrix.Translation(path_[-1]) @ o.to_4x4() @ Matrix.Translation((0, -.010, .003)), (.046, .038, .011), BRONZE, .003)
        loft(bm, [[m @ Vector((dx * a_, y, z + az)) for y, az in ((.500, 0), (.540, 0), (.540, .0035), (.500, .0035))] for a_, z in ((.215, .090), (.17, .140), (.10, .142), (.045, .142))], DARK)
    revolve(bm, [(.036, 0), (.036, .012), (.032, .016), (.022, .017), (.020, .014), (0, .015)], [SHADE, SHADE, SHADE, BRONZE, RED], m @ Matrix.Translation((0, .520, .138)), 36, closed=False)


def battery_lamp(bm, at, w=.46, h=.060, lift=0.0):
    """A lamp that waits for a power loss. at(u, v, lift): the surface it is let into, lift meters above it."""
    loft(bm, [ring_of(at, 0, w, 0, h, g, l, .012, m=8) for g, l in ((0, lift - .02), (0, lift + .020), (-.003, lift + .024), (-.010, lift + .024), (-.013, lift + .016), (-.014, lift + .004))], SHADE, cap=False)
    loft(bm, [[at(x, y, lift + .010) for y in (.013, h - .013)] for x in np.linspace(.013, w - .013, 9)], EMERGENCY, closed=False, cap=False)
