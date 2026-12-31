"""Builds Common Harbor: a long open quay swept in an S, with a sheltered starship berth in each curve, a market hall and
harbor light at its middle, and a small-craft bay in each tip.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_station.py [-- options, see kit.py]

Metres, +Z up. The south wing is the north wing turned half round, so every module mesh is shared. Clamp reach is measured
on the real open_horizon.glb. Ships fly straight in along their own -Y; their bows end 28 m short of the leading lights.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: F403

SHIP_AT = Vector((36, 66, 0))                                        # berthed ship's origin in the wing's frame


def measure():
    """Where the clamp pads and hoses meet the ship, in the wing's frame."""
    top, parts = bring("open_horizon", SHIP_AT)
    tree_, _ = solid(parts.values())
    side = lambda y, z: tree_.ray_cast(Vector((-5, SHIP_AT.y + y, z)), Vector((1, 0, 0)))[0]
    above = lambda x, y: tree_.ray_cast(Vector((SHIP_AT.x + x, SHIP_AT.y + y, 9)), Vector((0, 0, -1)))[0]
    out = dict(clamps=[side(y, z) for y, z in ((-14, -3.6), (40, -3.6))], hose=above(-25.5, 33),
               ports=[parts[f"Port_{i:02d}"].matrix_world.translation.copy() for i in (3, 4)])
    print("CHECK contact points", {k: [tuple(round(c, 2) for c in v) for v in (vs if isinstance(vs, list) else [vs])] for k, vs in out.items()})
    return out


reset()
CONTACT = measure()
reset()
root = empty("CommonHarbor")
XC = curve([(-6, 0), (0, 0), (22, -8), (48, -15), (78, -17), (104, -16), (132, -16)])
TU, TW = 6.1, 4.9                                                    # truss half width and half height
END = 130


def frame(t):
    d = Vector((XC(t + .5) - XC(t - .5), 1, 0)).normalized()
    return Vector((XC(t), t, 0)), Vector((d.y, -d.x, 0))


def at(t, u, w):
    c, n = frame(t)
    return c + n * u + Vector((0, 0, w))


wing = empty("Wing_North", root)

# ---------------------------------------------------------------- open truss
bm = bmesh.new()
stations = list(range(16, 105, 8))
for u, w in ((TU, TW), (-TU, TW), (TU, -TW), (-TU, -TW)):
    ts = [12 + 4 * i for i in range(24)]
    for a, b in zip(ts, ts[1:]):
        beam(bm, at(a, u, w), at(b, u, w), .55, .55, WHITE)
for i, t in enumerate(stations):
    c = [at(t, *q) for q in ((TU, TW), (TU, -TW), (-TU, -TW), (-TU, TW))]
    for a, b in zip(c, c[1:] + c[:1]):
        rod(bm, a, b, .20, SHELL, 6)
    for q in c:
        box(bm, T(q) @ R(-math.degrees(math.atan2(*frame(t)[1].yx)) * -1, "Z"), (.95, 1.3, .95), TAN)
    if i + 1 < len(stations):
        t2 = stations[i + 1]
        for u in (-TU, TU):
            a, b = ((TW, -TW), (-TW, TW))[i % 2]
            rod(bm, at(t, u, a), at(t2, u, b), .15, SHELL, 6)
        for w in (-TW, TW):
            a, b = ((TU, -TU), (-TU, TU))[i % 2]
            rod(bm, at(t, a, w), at(t2, b, w), .15, SHELL, 6)
    for u in (-TU, TU):                                              # harbor lamps along both edges
        p = at(t, u, TW)
        rod(bm, p, p + Vector((0, 0, 2.0)), .10, SHELL, 6)
        turned(bm, p + Vector((0, 0, 1.9)), p + Vector((0, 0, 2.7)), ((0, .14), (.3, .34), (.7, .34), (1, .1)), DRIVE, 10)
soften(finish(bm, "QuayTruss", wing), 35)
bm = bmesh.new()                                                     # warm light line under every longeron, both edges
for u in (-TU, TU):
    ts = [13 + 4 * i for i in range(23)]
    for a, b in zip(ts, ts[1:]):
        beam(bm, at(a, u * 1.052, -TW), at(b, u * 1.052, -TW), .10, .26, DRIVE)
        beam(bm, at(a, u * 1.052, TW), at(b, u * 1.052, TW), .10, .16, DRIVE)
finish(bm, "QuayLights", wing)
bm = bmesh.new()                                                     # transit tube joining the modules
turned_path = [at(8 + 4 * i, 0, 0) for i in range(25)]
loft(bm, [[p + frame(p.y)[1] * 1.7 * math.cos(a) + Vector((0, 0, 1.7 * math.sin(a))) for a in [2 * math.pi * k / 14 for k in range(14)]] for p in turned_path], lambda i, k: TAN)
soften(finish(bm, "TransitTube", wing), 40)

# ---------------------------------------------------------------- pressurized modules
SECTION = [(math.copysign(abs(math.cos(a)) ** .62, math.cos(a)), math.copysign(abs(math.sin(a)) ** .62, math.sin(a))) for a in [2 * math.pi * (k + .5) / 28 for k in range(28)]]
MODULES = (("MarketModule", 21, 43, 5.0, 3.9), ("QuartersModule", 48, 77, 5.2, 4.05), ("WorkshopModule", 81, 99, 5.0, 3.9))


def fit(t, z, hu, hw):
    """Half width of a module section at height z."""
    return hu * (1 - min(abs(z) / hw, 1) ** (1 / .31)) ** .31


for name, t0, t1, hu, hw in MODULES:
    bm = bmesh.new()
    n = int((t1 - t0) / 2)
    rows = [(t0 - 1.7, .45), (t0 - 1.0, .78), (t0 - .1, .94), (t0 + .9, 1.0)] + [(t0 + .9 + (t1 - t0 - 1.8) * i / n, 1.0) for i in range(1, n + 1)] + [(t1 + .1, .94), (t1 + 1.0, .78), (t1 + 1.7, .45)]
    loft(bm, [[at(t, hu * k * x, hw * k * y) for x, y in SECTION] for t, k in rows], lambda i, k: SHELL if i is None else TAN if (i < 3 or i >= len(rows) - 4) else WHITE)
    for t in (t0 + .9, (t0 + t1) / 2, t1 - .9):                      # frames
        loops = [[at(t + d, hu * g * x, hw * g * y) for x, y in SECTION] for d, g in ((-.42, .99), (-.36, 1.035), (.36, 1.035), (.42, .99))]
        loft(bm, loops, lambda i, k: TAN)
    soften(finish(bm, name, wing), 35)
    bm = bmesh.new()
    random.seed(len(name))
    for s in (-1, 1):
        for z in (-1.55, 1.45):                                      # two decks of deep-set panes behind a continuous frame
            y = t0 + 2.0
            while y < t1 - 2.0:
                y1 = min(y + 1.6, t1 - 1.6)
                w = fit(y, z, hu, hw)
                for h in (-.62, .62):
                    beam(bm, at(y, s * (w + .02), z + h), at(y1, s * (w + .02), z + h), .30, .16, SHELL)
                for q in (.4, 1.2):
                    if abs(y + q - (t0 + t1) / 2) > .7:
                        c, nn = frame(y + q)
                        m = Matrix((nn * s, Vector((-nn.y, nn.x, 0)) * s, Vector((0, 0, 1)))).transposed().to_4x4()
                        m.translation = at(y + q, s * (w - .01), z)
                        box(bm, m, (.16, .5, .9), CABIN if random.random() < .72 else DARK)
                y += 1.6
    finish(bm, name + "Windows", wing)
bm = bmesh.new()                                                     # market awnings: curved marigold ribs over the hall end
for t in range(23, 43, 3):
    loft(bm, [[at(t + d, 5.0 * g * x, 3.9 * g * y) for x, y in SECTION[2:12]] + [at(t + d, 5.0 * .97 * x, 3.9 * .97 * y) for x, y in reversed(SECTION[2:12])] for d, g in ((-.16, 1.03), (.16, 1.03))], lambda i, k: GOLD)
finish(bm, "MarketRibs", wing)

bm = bmesh.new()                                                     # cargo racks on the seaward deck, crane rail and hoist
for t in range(50, 98, 4):
    if t in (74, 78):
        continue
    for lane, u in ((0, -4.2), (1, -1.5)):
        if random.random() < .22:
            continue
        c, nn = frame(t)
        a = math.degrees(math.atan2(nn.y, nn.x))
        m = T(at(t, u, TW + 1.45)) @ R(a, "Z")
        h = random.choice((1.9, 2.2))
        box(bm, m, (2.3, 3.4, h), random.choice((WHITE, TAN, TAN, GOLD)))
        for d in (-1.15, 1.15):
            box(bm, m @ T((0, d, 0)), (2.42, .16, h + .12), SHELL)
for u in (-5.8, .2):
    ts = [48 + 4 * i for i in range(14)]
    for a, b in zip(ts, ts[1:]):
        beam(bm, at(a, u, TW + .3), at(b, u, TW + .3), .28, .25, SHELL)
t = 75
for u in (-5.8, .2):
    rod(bm, at(t - 1, u, TW + .3), at(t, u, TW + 5.2), .20, WHITE, 8)
    rod(bm, at(t + 1, u, TW + .3), at(t, u, TW + 5.2), .20, WHITE, 8)
beam(bm, at(t, -6.6, TW + 5.3), at(t, 1.0, TW + 5.3), .7, .8, WHITE)
box(bm, T(at(t, -2.4, TW + 4.7)), (1.1, 1.3, .7), GOLD)
rod(bm, at(t, -2.4, TW + 2.4), at(t, -2.4, TW + 4.6), .06, DARK, 6)
finish(bm, "CargoDeck", wing, .05)

# ---------------------------------------------------------------- starship berth: piers, gangways, clamps, service arm
rig = {}
bm = bmesh.new()
for p in CONTACT["ports"]:                                           # gangway housings
    turned(bm, (-15, p.y, p.z), (-3.2, p.y, p.z), ((0, 1.75), (.88, 1.75), (.90, 1.95), (.985, 1.95), (1, 1.72)), WHITE, 24, DARK)
    ring(bm, (-3.55, p.y, p.z), (1, 0, 0), ((-.12, 1.94), (.12, 1.94), (.12, 2.02), (-.12, 2.02)), DRIVE, 24)
    for a in (-1, 1):
        beam(bm, (-4.6, p.y + a * 1.2, p.z + 1.0), at(p.y + a * 3, TU, TW), .28, .28, SHELL)
for q in CONTACT["clamps"]:                                          # clamp turrets
    x = -4.6
    turned(bm, (x, q.y, q.z - 1.5), (x, q.y, q.z + 1.5), ((0, .7), (.08, 1.0), (.3, 1.0), (.34, .8), (.66, .8), (.70, 1.0), (.92, 1.0), (1, .7)), TAN, 18)
    beam(bm, (x, q.y, q.z + 1.1), (XC(q.y) + 3, q.y, q.z + 1.1), 1.1, .5, WHITE)
    beam(bm, (x, q.y, q.z - 1.1), (XC(q.y) + 3, q.y, q.z - 1.1), 1.1, .5, WHITE)
h = CONTACT["hose"]
turned(bm, (-6.2, h.y, 3.5), (-6.2, h.y, 9.2), ((0, 1.1), (.1, .9), (.8, .55), (.82, .85), (1, .85)), TAN, 16)
beam(bm, (-6.2, h.y, 4.2), (XC(h.y) + 3, h.y, 3.6), 1.4, .8, WHITE)
soften(finish(bm, "BerthPiers", wing), 35)
for i, p in enumerate(CONTACT["ports"], 1):
    bm = bmesh.new()                                                 # telescoping gangway with the shared collar at its end
    turned(bm, (-11.6, 0, 0), (-.4, 0, 0), ((0, 1.35), (1, 1.35)), WHITE, 24)
    for x in (-10, -7.5, -5, -2.5):
        ring(bm, (x, 0, 0), (1, 0, 0), ((-.12, 1.34), (.12, 1.34), (.12, 1.45), (-.12, 1.45)), TAN, 24)
    for a in (-1, 1):
        beam(bm, (-10.5, a * 1.38, 0), (-1.2, a * 1.38, 0), .08, .22, CABIN)
    docking_collar(bm, (0, 0, 0), (1, 0, 0))
    ob = soften(finish(bm, f"Gangway_{i}", wing, loc=(-3.15, p.y, p.z)), 35)
    convex(f"Collision_Gangway_{i}", ob, [Vector((x, 1.4 * math.cos(a), 1.4 * math.sin(a))) for x in (-11.6, 0) for a in [k * math.pi / 4 for k in range(8)]])
    rig.setdefault("Gangway", []).append((ob, "location", 0, -3.15, p.x - .06, 4))
    empty(f"Port_{i:02d}", ob, (0, 0, 0), R(90, "Z"))
for i, q in enumerate(CONTACT["clamps"], 1):
    reach = q.x + 4.6 - .02
    bm = bmesh.new()
    rod(bm, (0, 0, -.45), (0, 0, .45), .78, GOLD, 18)
    for w in (-.32, .32):
        beam(bm, (.5, 0, w), (reach - 1.3, 0, w * .8), .5, .26, WHITE)
    for k in range(4):
        x0, dx = 1.0, (reach - 2.6) / 4
        rod(bm, (x0 + k * dx, 0, -.3 if k % 2 else .3), (x0 + (k + 1) * dx, 0, .3 if k % 2 else -.3), .09, SHELL, 6)
    turned(bm, (reach - 1.5, 0, 0), (reach - .35, 0, 0), ((0, .5), (.7, .5), (1, .3)), TAN, 14)
    block(bm, reach - .40, reach - .12, -1.1, 1.1, -.55, .55, GOLD)
    block(bm, reach - .12, reach, -1.0, 1.0, -.45, .45, DARK)
    ob = soften(finish(bm, f"MooringClamp_{i}", wing, loc=(-4.6, q.y, q.z)), 35)
    collision(f"Collision_MooringClamp_{i}", ob, .5, reach, -1.0, 1.0, -.6, .6)
    rig.setdefault("Clamps", []).append((ob, "rotation_euler", 2, rad(88 if i == 2 else -88), 0, 3))
bm = bmesh.new()                                                     # service boom with fuel and data hoses
L_ = h.x + 6.2
rod(bm, (0, 0, -.5), (0, 0, .6), .62, GOLD, 16)
beam(bm, (0, 0, .2), (L_, 0, .2), .55, .5, WHITE)
rod(bm, (0, 0, 2.0), (L_ * .72, 0, .4), .07, SHELL, 6)
rod(bm, (0, 0, .4), (0, 0, 2.1), .18, SHELL, 8)
drop = h.z + .25 - 9.6
for k, y in enumerate((-.34, .34)):
    pts = [Vector((.4 + (L_ - .4) * j / 10, y, -.12 - .5 * abs(math.sin(math.pi * j / 5)))) for j in range(11)]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, .10, DARK if k else TAN, 6)
    rod(bm, (L_, y, -.1), (L_, y, drop + .5), .12, DARK if k else TAN, 8)
    turned(bm, (L_, y, drop + .7), (L_, y, drop), ((0, .14), (.3, .24), (.85, .24), (1, .18)), GOLD, 12)
box(bm, T((L_, 0, drop + .9)), (.5, 1.1, .3), SHELL)
ob = soften(finish(bm, "ServiceBoom", wing, loc=(-6.2, h.y, 9.6)), 35)
collision("Collision_ServiceBoom", ob, 0, L_ + .3, -.6, .6, drop, .5)
rig["Service"] = [(ob, "rotation_euler", 2, rad(-90), 0, 4)]

bm = bmesh.new()                                                     # leading lights: a lit cross the pilot lines up on, on its own boom
base = Vector((-XC(26) + 3, -26, 0))
tipx = SHIP_AT.x
for z in (-1.4, 1.4):
    beam(bm, base + Vector((0, 0, z)), (tipx, -26, z * .4), .5, .5, WHITE)
for k in range(5):
    a, b = k / 5, (k + 1) / 5
    p = lambda f, s: Vector((base.x + (tipx - base.x) * f, -26, s * (1.4 - .84 * f)))
    rod(bm, p(a, 1 if k % 2 else -1), p(b, -1 if k % 2 else 1), .12, SHELL, 6)
ring(bm, (tipx, -26, 0), (0, 1, 0), ((-.3, 3.6), (.3, 3.6), (.3, 3.2), (-.3, 3.2)), WHITE, 32)
ring(bm, (tipx, -25.6, 0), (0, 1, 0), ((-.1, 3.5), (.1, 3.5), (.1, 3.3), (-.1, 3.3)), DRIVE, 32)
for v in ((1, 0, 0), (0, 0, 1)):
    v = Vector(v)
    beam(bm, Vector((tipx, -26, 0)) - v * 3.3, Vector((tipx, -26, 0)) + v * 3.3, .35, .35, SHELL, (0, 1, 0))
    beam(bm, Vector((tipx, -25.75, 0)) - v * 2.9, Vector((tipx, -25.75, 0)) + v * 2.9, .16, .16, DRIVE, (0, 1, 0))
soften(finish(bm, "LeadingLights", wing), 35)

# ---------------------------------------------------------------- small-craft bay in the tip, open to the north
BX, BW, BY0, BY1, BZ0, BZ1 = XC(120), 7.2, 109.0, 127.0, -3.9, 3.5
DOCK = Vector((BX, 118, BZ0 + 3.245))


def mouth(y, grow, c=.7):
    w, lo, hi = BW + grow, BZ0 - grow, BZ1 + grow
    return [Vector((BX + a, y, b)) for a, b in ((w - c, hi), (w, hi - c), (w, lo + c), (w - c, lo), (c - w, lo), (-w, lo + c), (-w, hi - c), (c - w, hi))]


bm = bmesh.new()
shell = [(101, .62), (103, .82), (106, 1.0), (112, 1.10), (120, 1.13), (126, 1.10), (128.2, 1.03)]
hull = [[Vector((BX + (BW + .5) * k * x, y, -.2 + 4.75 * k * z)) for x, z in SECTION] for y, k in shell]
loft(bm, hull, lambda i, k: TAN if i is None or i in (0, 5) else WHITE)
soften(finish(bm, "CraftBayShell", wing), 35)
cut = bmesh.new()                                                    # open the shell: real room, real mouth
loft(cut, [mouth(BY0, .02), mouth(BY1 + 6, .02)], lambda i, k: TAN)
cutter = finish(cut, "Cutter", wing)
shell_ob = bpy.data.objects["CraftBayShell"]
for m_ in list(shell_ob.modifiers):
    shell_ob.modifiers.remove(m_)
mod = shell_ob.modifiers.new("Room", "BOOLEAN")
mod.object, mod.solver, mod.operation = cutter, "EXACT", "DIFFERENCE"
bpy.context.view_layer.update()
me = bpy.data.meshes.new_from_object(shell_ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
shell_ob.modifiers.clear()
shell_ob.data = me
bpy.data.objects.remove(cutter)
soften(shell_ob, 35)
used = [m.name for m in me.materials]

q = lambda x, y, z: Vector((BX + x, y, z))
bx = lambda x0, x1, y0, y1, z0, z1, mat: block(bm, BX + x0, BX + x1, y0, y1, z0, z1, mat)
bm = bmesh.new()
bx(-BW, BW, BY0, BY1, BZ0 - .01, BZ0 + .01, SHELL)                   # deck plates
for s in (-1, 1):
    for y in (111, 114.6, 118.2, 121.8, 125.2):
        bx(s * (BW - .20), s * (BW + .02), y - .15, y + .15, BZ0 + .1, BZ1 - .5, SHELL)
    for z in (BZ0 + 1.2, BZ1 - 1.1):
        bx(s * (BW - .1), s * (BW + .02), BY0 + .4, BY1 - .9, z - .08, z + .08, CABIN)
    for x in (2.4, 5.2):
        bx(s * x, s * (x + .35), BY0 + 1.8, BY1 - 1, BZ1 - .12, BZ1 + .02, CABIN)
    bx(s * 3.45, s * 3.62, 112.5, 124, BZ0, BZ0 + .025, GOLD)
    for i in range(8):
        bx(s * 3.75, s * 3.95, 112.8 + i * 1.5, 113.1 + i * 1.5, BZ0, BZ0 + .04, DRIVE)
    bx(s * (BW - .14), s * (BW + .02), 112.2, 113.5, BZ0 + .05, BZ0 + 2.25, SHELL)     # crew doors
    bx(s * (BW - .20), s * (BW + .02), 112.38, 113.32, BZ0 + .1, BZ0 + 2.1, WHITE)
    bx(s * (BW - .24), s * (BW - .1), 112.65, 113.05, BZ0 + 1.35, BZ0 + 1.75, CABIN)
    for y0, y1, hh in ((109.6, 111.4, 1.7), (121.6, 123.2, 1.5), (123.5, 124.8, 1.1)):  # lashed cargo
        bx(s * 5.35, s * 6.75, y0, y1, BZ0, BZ0 + hh, WHITE if hh > 1.2 else TAN)
        bx(s * 5.30, s * 6.80, (y0 + y1) / 2 - .07, (y0 + y1) / 2 + .07, BZ0, BZ0 + hh + .05, SHELL)
        if hh > 1.6:
            bx(s * 5.5, s * 6.7, y0 + .2, y1 - .3, BZ0 + hh, BZ0 + hh + .8, GOLD)
    bx(s * 5.95, s * 6.25, BY0 + .3, BY1 - 1.1, BZ1 - .55, BZ1 - .25, SHELL)            # crane runway
    block(bm, BX + s * (BW + .35), BX + s * (BW + .65), BY1 + 1.1, BY1 + 1.32, BZ0 + .6, BZ1 - .6, DRIVE)      # guide lights beside the mouth
for y in (112.4, 124):
    bx(-3.62, 3.62, y, y + .16, BZ0, BZ0 + .025, GOLD)
bx(-.10, .10, 112.5, BY1 - .4, BZ0, BZ0 + .02, GOLD)
for i in range(-6, 7):
    bx(i * 1.05 - .28, i * 1.05 + .28, BY1 - 1.6, BY1 - 1.0, BZ0, BZ0 + .02, GOLD if i % 2 else DARK)
bx(-5.95, 5.95, 110.9, 111.4, BZ1 - .52, BZ1 - .18, WHITE)           # crane bridge, parked
bx(3.6, 4.5, 110.8, 111.5, BZ1 - .95, BZ1 - .3, TAN)
rod(bm, q(4.05, 111.15, BZ1 - 1.7), q(4.05, 111.15, BZ1 - .9), .05, DARK, 6)
zf, zt = BZ0 + 3.4, BZ1 - .02                                        # control room above the forward end
bx(-4.4, 4.4, BY0, BY0 + 1.75, zf - .3, zf, WHITE)
bx(-4.4, 4.4, BY0 + 1.70, BY0 + 1.79, zf - .26, zf - .08, GOLD)
bx(-4.2, 4.2, BY0 + 1.35, BY0 + 1.6, zf, zf + .8, WHITE)
bx(-4.2, 4.2, BY0 + 1.0, BY0 + 1.5, zt - .7, zt, WHITE)
bx(-4.2, 4.2, BY0 + .02, BY0 + .08, zf, zt, TAN)
for s in (-1, 1):
    bx(s * 4.15, s * 4.4, BY0, BY0 + 1.6, zf, zt, WHITE)
    for x in (.8, 2.4):
        bx(s * (x - .09), s * (x + .09), BY0 + 1.40, BY0 + 1.56, zf + .75, zt - .65, SHELL)
for i in range(4):
    bx(-3.6 + i * 1.9, -2.1 + i * 1.9, BY0 + .8, BY0 + 1.3, zf, zf + .72, SHELL)
    bx(-3.4 + i * 1.9, -2.3 + i * 1.9, BY0 + .07, BY0 + .12, zf + 1.1, zf + 2.0, CABIN if i % 2 else DRIVE)
bx(-3.5, 3.5, BY0 + .4, BY0 + .6, zt - .12, zt - .02, CABIN)
bx(-4.15, 4.15, BY0 + 1.46, BY0 + 1.50, zf + .78, zt - .68, GLASS)
bx(-1.1, 1.1, BY0, BY0 + .14, BZ0 + .05, BZ0 + 2.4, SHELL)           # wide door to the quay
bx(-.95, .95, BY0, BY0 + .20, BZ0 + .08, BZ0 + 2.25, WHITE)
bx(-.02, .02, BY0, BY0 + .22, BZ0 + .1, BZ0 + 2.25, DARK)
bx(.3, .6, BY0, BY0 + .24, BZ0 + 1.4, BZ0 + 1.8, CABIN)
for y in (BY1 - .45, BY1 - .10):                                     # emitter frame
    a, b = mouth(y, .05), mouth(y, -.16)
    c, d = [p + Vector((0, .12, 0)) for p in b], [p + Vector((0, .12, 0)) for p in a]
    vs = [[bm.verts.new(p) for p in loop] for loop in (a, b, c, d)]
    faces = []
    for i in range(4):
        for k in range(8):
            f = bm.faces.new((vs[i][k], vs[i][(k + 1) % 8], vs[(i + 1) % 4][(k + 1) % 8], vs[(i + 1) % 4][k]))
            f.material_index = SHELL
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
rim = mouth(BY1 - .24, -.03)
for a, b in zip(rim, rim[1:] + rim[:1]):
    beam(bm, a, b, .08, .16, DRIVE, (0, 1, 0))
finish(bm, "CraftBayInterior", wing)
bay_field("BayField", wing, mouth(BY1 - .21, -.05))
for s, side in ((1, "Port"), (-1, "Starboard")):                     # craft clamps
    for y, end, turn in ((DOCK.y - 1.9, "Fore", 1), (DOCK.y + .3, "Aft", -1)):
        bm = bmesh.new()
        rod(bm, (0, 0, -.35), (0, 0, .35), .2, TAN)
        block(bm, 0, -s * 3.62, -.11, .11, -.13, .13, WHITE)
        block(bm, -s * 3.56, -s * 3.98, -.2, .2, -.24, .24, GOLD)
        ob = finish(bm, f"CraftClamp_{side}_{end}", wing, loc=(BX + s * 6.6, y, DOCK.z + 1.65))
        collision(f"Collision_CraftClamp_{side}_{end}", ob, 0, -s * 3.98, -.2, .2, -.24, .24)
        rig.setdefault("CraftClamps", []).append((ob, "rotation_euler", 2, s * turn * rad(86), 0, 1.2))
        bm2 = bmesh.new()
        for z in (-.42, .42):
            block(bm2, s * -.25, s * .65, -.22, .22, z - .07, z + .07, SHELL)
        finish(bm2, f"CraftClampBracket_{side}_{end}", wing, loc=(BX + s * 6.6, y, DOCK.z + 1.65))

# approach lights: pairs of lamps on slim spars either side of the bay, stepping out along the flight path
bm = bmesh.new()
for s in (-1, 1):
    a = Vector((BX + s * 8.3, 126, -4.6))
    for i in range(1, 5):
        b = Vector((BX + s * (8.3 + .5 * i), 126 + i * 5, -4.6 - .8 * i))
        rod(bm, a, b, .16, SHELL, 8)
        turned(bm, b - Vector((0, 0, .1)), b + Vector((0, 0, .7)), ((0, .14), (.3, .32), (.7, .32), (1, .1)), DRIVE, 10)
        a = b
soften(finish(bm, "ApproachLights", wing), 35)

# ---------------------------------------------------------------- docking data and collision for one wing
data = [("Ship", SHIP_AT, Vector((0, 170, 0)), Vector((0, 330, 0))), ("Craft", DOCK, Vector((0, 45, 0)), Vector((30, 95, 22)))]
for i in range(8):
    t0, t1 = 12 + i * 11.5, 12 + (i + 1) * 11.5
    convex(f"Collision_Quay_{i + 1}", wing, [at(t, u, w) for t in (t0, t1) for u in (-6.5, 6.5) for w in (-5.2, 5.2)])
for i, p in enumerate(CONTACT["ports"], 1):
    collision(f"Collision_GangwayPier_{i}", wing, -11, -3.2, p.y - 2, p.y + 2, p.z - 2, p.z + 2)
for i, p in enumerate(CONTACT["clamps"], 1):
    collision(f"Collision_ClampPier_{i}", wing, -11, -3.6, p.y - 1, p.y + 1, p.z - 1.5, p.z + 1.5)
collision("Collision_ServicePier", wing, -11, -5.2, h.y - 1, h.y + 1, 3.4, 9.3)
collision("Collision_LeadingLights", wing, base.x, tipx + 3.6, -26.4, -25.5, -3.6, 3.6)
W2 = (BW + .5) * 1.13
for s, side in ((1, "Port"), (-1, "Starboard")):
    collision(f"Collision_BayWall_{side}", wing, BX + s * BW, BX + s * W2, BY0, 128.2, -5.4, 5.0)
collision("Collision_BayFloor", wing, BX - BW, BX + BW, BY0, 128.2, -5.5, BZ0)
collision("Collision_BayRoof", wing, BX - BW, BX + BW, BY0, 128.2, BZ1, 5.1)
collision("Collision_BayBack", wing, BX - W2, BX + W2, 101, BY0, -5.4, 5.0)
collision("Collision_BayControl", wing, BX - 4.4, BX + 4.4, BY0, BY0 + 1.8, zf - .3, BZ1)
collision("Trigger_Ship", wing, SHIP_AT.x - 32, SHIP_AT.x + 32, SHIP_AT.y - 66, SHIP_AT.y + 90, -20, 20)
collision("Trigger_Craft", wing, BX - BW, BX + BW, BY0 + 1.8, BY1 + 8, BZ0, BZ1)

# ---------------------------------------------------------------- second wing: same meshes, turned half round
south = empty("Wing_South", root, rot=R(180, "Z"))
twins = {}


def twin(ob, parent):
    new = ob.copy()                                                  # shares the mesh
    bpy.context.collection.objects.link(new)
    new.parent = parent
    twins[ob] = new
    for c in ob.children:
        twin(c, new)


first = list(wing.children)
for ob in first:
    twin(ob, south)
for ob, new in twins.items():
    base_name = ob.name
    if base_name.startswith("Port_"):                                # collars count on: 1-2 north, 3-4 south
        new.name = f"Port_{int(base_name[5:7]) + 2:02d}"
        continue
    ob.name = base_name + "_N"
    new.name = base_name + "_S"
special = {"BayField": "BayField_{:02d}", "Trigger_Ship": "Trigger_{:02d}", "Trigger_Craft": "Trigger_{:02d}"}
for ob, new in list(twins.items()):
    for o, n in ((ob, 1), (new, 2)):
        stem = o.name[:-2]
        if stem in special:
            o.name = special[stem].format(n + (2 if stem == "Trigger_Craft" else 0))
for n, w in ((1, wing), (2, south)):
    for (kind, rest, near, hold), add in zip(data, (0, 2)):
        for label, p in (("Rest", rest), ("Approach", rest + near), ("Hold", rest + hold)):
            empty(f"Dock_{n + add:02d}_{label}", w, p)

# ---------------------------------------------------------------- market hall, harbor light and reactor keel
bm = bmesh.new()
turned(bm, (0, 0, -10), (0, 0, 10), ((0, 5), (.06, 9), (.16, 14.5), (.26, 17.4), (.33, 18.4), (.67, 18.4), (.74, 17.4), (.84, 14.0), (.93, 8.0), (1, 5)), WHITE, 72)
for i in range(12):                                                  # ribs sweep over the hall like an upturned hull
    e = R(i * 30 + 15, "Z")
    prof = [(5.2, 9.9), (8.3, 8.8), (14.4, 6.95), (17.8, 4.95), (18.9, 3.5), (18.9, -3.5), (17.8, -4.95), (14.9, -6.95), (9.3, -8.9), (5.3, -9.9)]
    for (a, b), (c, d) in zip(prof, prof[1:]):
        beam(bm, e @ Vector((a, 0, b)), e @ Vector((c, 0, d)), .75, .8, TAN, e.to_3x3() @ Vector((0, 1, 0)))
for z in (3.5, .15, -3.5):
    ring(bm, (0, 0, z), (0, 0, 1), ((-.22, 18.3), (.22, 18.3), (.22, 18.75), (-.22, 18.75)), GOLD if z == .15 else SHELL, 72)
soften(finish(bm, "MarketHall", root), 32)
bm = bmesh.new()
random.seed(3)
for z in (-1.75, 1.85):
    for k in range(120):
        a = k * 3 + 1.5
        if (a - 15) % 30 < 2.4 or (a - 15) % 30 > 27.6 or min(abs(a - 90), abs(a - 270)) < 9:
            continue
        m = R(a, "Z") @ T((18.42, 0, z))
        box(bm, m, (.16, .52, .95), CABIN if random.random() < .75 else DARK)
    for d in (-.68, .68):
        ring(bm, (0, 0, z + d), (0, 0, 1), ((-.09, 18.3), (.09, 18.3), (.09, 18.62), (-.09, 18.62)), SHELL, 72)
finish(bm, "HallWindows", root)

bm = bmesh.new()                                                     # the tower: slim, waisted, with the harbor watch near its top
turned(bm, (0, 0, 9), (0, 0, 52), ((0, 5.4), (.05, 4.5), (.15, 3.4), (.35, 2.55), (.60, 2.25), (.74, 2.5), (.79, 3.6), (.82, 5.0), (.835, 5.5), (.86, 5.5)), WHITE, 32, TAN)
turned(bm, (0, 0, 48.6), (0, 0, 53.6), ((0, 5.7), (.07, 6.0), (.16, 5.9), (.45, 4.0), (.75, 2.6), (1, 2.3)), WHITE, 32)
for i in range(16):
    e = R(i * 22.5, "Z")
    beam(bm, e @ Vector((5.3, 0, 45.9)), e @ Vector((5.75, 0, 48.7)), .42, .5, TAN, e.to_3x3() @ Vector((0, 1, 0)))
rod(bm, (0, 0, 45.8), (0, 0, 48.8), 1.5, TAN, 16)                    # core of the watch room, with consoles around it
ring(bm, (0, 0, 46.0), (0, 0, 1), ((0, 4.3), (.75, 4.3), (.75, 4.9), (0, 4.9)), SHELL, 32)
ring(bm, (0, 0, 46.8), (0, 0, 1), ((-.03, 4.35), (.03, 4.35), (.03, 4.8), (-.03, 4.8)), DRIVE, 32)
ring(bm, (0, 0, 48.45), (0, 0, 1), ((0, 2.6), (.1, 2.6), (.1, 3.0), (0, 3.0)), CABIN, 32)
ring(bm, (0, 0, 45.6), (0, 0, 1), ((0, 5.4), (.35, 5.4), (.35, 6.5), (0, 6.5)), SHELL, 32)
ring(bm, (0, 0, 46.9), (0, 0, 1), ((-.05, 6.35), (.05, 6.35), (.05, 6.45), (-.05, 6.45)), GOLD, 32)
for i in range(16):
    e = R(i * 22.5 + 11, "Z")
    rod(bm, e @ Vector((6.4, 0, 45.8)), e @ Vector((6.4, 0, 46.9)), .05, GOLD, 5)
for z in (14, 19, 24, 29, 34, 38):                                   # tower windows
    for k in range(4):
        e = R(k * 90 + 45, "Z")
        rr = {14: 3.75, 19: 2.95, 24: 2.55, 29: 2.38, 34: 2.27, 38: 2.27}[z]
        box(bm, e @ T((rr, 0, z)), (.5, 1.0, 1.5), SHELL)
        box(bm, e @ T((rr + .2, 0, z)), (.2, .5, .9), CABIN)
for a in (30, 210):
    e = R(a, "Z").to_3x3()
    rod(bm, e @ Vector((2.2, 0, 41)), e @ Vector((7.0, 0, 42)), .22, SHELL, 8)
    dish(bm, e @ Vector((7.0, 0, 42)), e @ Vector((1, .2, .35)), 2.2)
soften(finish(bm, "HarborTower", root), 32)
bm = bmesh.new()
loops = [[Vector((r * math.cos(2 * math.pi * (k + .5) / 16), r * math.sin(2 * math.pi * (k + .5) / 16), z)) for k in range(16)] for r, z in ((5.42, 46.1), (5.70, 48.6), (5.62, 48.6), (5.34, 46.1))]
vs = [[bm.verts.new(p) for p in l] for l in loops]
for i in range(4):
    for k in range(16):
        bm.faces.new((vs[i][k], vs[i][(k + 1) % 16], vs[(i + 1) % 4][(k + 1) % 16], vs[(i + 1) % 4][k])).material_index = GLASS
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
finish(bm, "WatchGlass", root)
bm = bmesh.new()                                                     # the light itself: lamp, turning shades and cap
turned(bm, (0, 0, 53.4), (0, 0, 59.4), ((0, 1.5), (.15, 1.9), (.5, 2.1), (.85, 1.9), (1, 1.4)), DRIVE, 24)
turned(bm, (0, 0, 59.2), (0, 0, 63.5), ((0, 2.9), (.08, 3.0), (.25, 2.2), (.45, .7), (.7, .25), (1, .08)), WHITE, 24)
ring(bm, (0, 0, 53.4), (0, 0, 1), ((0, 2.2), (.5, 2.2), (.5, 2.9), (0, 2.9)), GOLD, 24)
soften(finish(bm, "HarborLight", root), 35)
bm = bmesh.new()
for i in range(8):
    e = R(i * 45, "Z")
    pts = [e @ Vector((2.55 + .25 * math.sin(math.pi * k / 6), 0, 53.9 + k * .88)) for k in range(7)]
    for a, b in zip(pts, pts[1:]):
        beam(bm, a, b, .14, .85, SHELL if i % 4 else GOLD, e.to_3x3() @ Vector((0, 1, 0)))
shades = finish(bm, "LanternShades", root)

bm = bmesh.new()                                                     # reactor keel
turned(bm, (0, 0, -9), (0, 0, -52), ((0, 5.4), (.05, 4.2), (.18, 2.9), (.70, 2.5), (.74, 3.6), (.80, 5.9), (.88, 6.6), (.95, 5.6), (1, 3.2)), WHITE, 32, SHELL)
for z, r in ((-43.6, 6.15), (-46.9, 6.75), (-49.9, 5.75)):
    ring(bm, (0, 0, z), (0, 0, 1), ((-.4, r - .5), (.4, r - .5), (.35, r), (-.35, r)), TAN, 32)
ring(bm, (0, 0, -45.2), (0, 0, 1), ((-.12, 6.2), (.12, 6.2), (.12, 6.62), (-.12, 6.62)), DRIVE, 32)
rod(bm, (0, 0, -51.5), (0, 0, -62), .25, SHELL, 8)
dish(bm, (0, 0, -55), (.5, -.75, -.45), 2.6)
soften(finish(bm, "ReactorKeel", root), 32)
bm = bmesh.new()                                                     # one swept radiator: ribbed slats between two curved spars
edge = curve([(-40, 7.0), (-34, 12.2), (-26, 15.0), (-19, 14.2), (-14, 11.0)])
zs = [-40 + i * 26 / 14 for i in range(15)]
for a, b in zip(zs, zs[1:]):
    beam(bm, (edge(a), 0, a), (edge(b), 0, b), .32, .42, WHITE, (0, 1, 0))
    beam(bm, (3.7, 0, a), (3.7, 0, b), .30, .40, WHITE, (0, 1, 0))
    beam(bm, (4.05, 0, a), (4.05, 0, b), .34, .14, DRIVE, (0, 1, 0))
z = -39.6
while z < -14.2:
    beam(bm, (3.7, 0, z), (edge(z), 0, z), .42, .09, SHELL, R(28, "X").to_3x3() @ Vector((0, 0, 1)))
    z += .62
for z in (-37, -28, -18):
    rod(bm, (2.2, 0, z), (3.8, 0, z), .3, TAN, 8)
fin = soften(finish(bm, "Radiator_01", root), 35)
fins = [fin]
for i in range(1, 8):
    ob = link(bpy.data.objects.new(f"Radiator_{i + 1:02d}", fin.data), root)
    ob.modifiers.new("Edge split", "EDGE_SPLIT").split_angle = rad(35)
    fins.append(ob)
for i, ob in enumerate(fins):
    ob.rotation_euler = (0, 0, rad(22.5 + 45 * i))

bm = bmesh.new()                                                     # stays: the quay hangs from tower and keel like a ship's rigging
for s in (1, -1):
    for t in (32, 48, 64, 80, 96):
        for u in (-TU, TU):
            p = at(t, u, TW) * 1
            a = Vector((s * p.x, s * p.y, p.z))
            rod(bm, a, (s * u * .3, s * 2.2, 26 + t * .15), .13, SHELL, 6)
            rod(bm, Vector((a.x, a.y, -a.z)), (s * u * .3, s * 2.4, -38 - t * .02), .13, SHELL, 6)
finish(bm, "Stays", root)
bm = bmesh.new()                                                     # necks joining the hall to each wing
for s in (1, -1):
    m = Matrix() if s > 0 else R(180, "Z")
    loft(bm, [[m @ at(t, hu * x, hw * y) for x, y in SECTION] for t, hu, hw in ((11, 6.4, 5.2), (16.5, 6.4, 5.2), (18, 6.0, 4.8), (19.6, 4.4, 3.5), (22, 4.2, 3.3))], lambda i, k: TAN if i is None or i >= 1 else WHITE)
soften(finish(bm, "WingNecks", root), 35)

circle = lambda r, z, n=16: [Vector((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
convex("Collision_Hall", root, circle(8, -10) + circle(19, -4) + circle(19, 4) + circle(8, 10))
convex("Collision_Tower", root, circle(5, 9) + circle(3, 40))
convex("Collision_Watch", root, circle(3, 40) + circle(6.5, 45.5) + circle(6, 49.5) + circle(3, 55) + circle(3, 60) + circle(.3, 63.5))
convex("Collision_Keel", root, circle(4, -10) + circle(3, -40))
convex("Collision_Reactor", root, circle(3, -40) + circle(6.8, -47) + circle(3, -53))
for i in range(8):
    convex(f"Collision_Radiator_{i + 1:02d}", root, [R(22.5 + 45 * i, "Z") @ Vector((x, y, z)) for x, z in ((3.5, -40), (7.2, -40), (12.4, -34), (15.2, -26), (14.4, -19), (11.2, -14), (3.5, -14)) for y in (-.3, .3)])

unwrap(root.children_recursive)
for label, n0 in (("Gangway", "Berth_{:02d}_Gangway"), ("Clamps", "Berth_{:02d}_Clamps"), ("Service", "Berth_{:02d}_Service"), ("CraftClamps", "Bay_{:02d}_Clamps")):
    for ob, path, index, stowed, out_, seconds in rig[label]:
        for o, n in ((ob, 1), (twins[ob], 2)):
            clip(o, n0.format(n), path, index, [(0, stowed), (seconds, out_)])
clip(shades, "Harbor_Idle", "rotation_euler", 2, [(0, 0), (4, rad(120)), (8, rad(240)), (12, rad(360))], "LINEAR")
export("common_harbor", root)
report(root, "common_harbor")
deps = bpy.context.evaluated_depsgraph_get()
pts = [o.matrix_world @ Vector(c) for o in root.children_recursive if o.type == "MESH" and not is_helper(o) for c in o.bound_box]
print("CHECK size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)], "materials", len({m.name for o in root.children_recursive if o.type == "MESH" and not is_helper(o) for m in o.data.materials}))

WORK = [f"Berth_{n:02d}_{k}" for n in (1, 2) for k in ("Gangway", "Clamps", "Service")] + ["Bay_01_Clamps", "Bay_02_Clamps"]


def overlap(a, objs):
    b, _ = solid(objs)
    return len(a.overlap(b))


def fit_check(ships, crafts):
    """Flies every vehicle from Hold to Rest against the stowed station, then closes the clamps and gangways on it."""
    own = [o for o in root.children_recursive if o.type == "MESH" and not is_helper(o) and not o.name.startswith("BayField")]
    for n, (top, parts) in [(1, ships[0]), (2, ships[1]), (3, crafts[0]), (4, crafts[1])]:
        pose()
        base_, _ = solid(own)
        d = {k: bpy.data.objects[f"Dock_{n:02d}_{k}"].matrix_world.copy() for k in ("Hold", "Approach", "Rest")}
        legs = [d["Hold"].lerp(d["Approach"], k / 6) for k in range(6)] + [d["Approach"].lerp(d["Rest"], k / 14) for k in range(15)]
        bad, near = [], 1e9
        for i, m in enumerate(legs):
            top.matrix_world = m
            bpy.context.view_layer.update()
            tree_, ps = solid(parts.values())
            if base_.overlap(tree_):
                bad.append(i)
            if n > 2 and i < len(legs) - 1:
                continue
            near = min(near, min(base_.find_nearest(p)[3] for p in ps[::7]))
        pose(*WORK)
        tree_, ps = solid(parts.values())
        moving = [o for o in own if any(s in o.name for s in ("Gangway_", "MooringClamp", "ServiceBoom", "CraftClamp_"))]
        gaps = {}
        for o in moving:
            t_, pp = solid([o])
            g = min(tree_.find_nearest(p)[3] for p in pp)
            if g < 5:
                gaps[o.name] = (round(g, 3), len(t_.overlap(tree_)))
        print(f"CHECK dock {n:02d}: path overlaps at steps {bad}, least clearance {near:.2f} m, contact gaps (m, overlapping faces) {gaps}")
    pose()


if __name__ == "__main__":
    ships = [bring("open_horizon"), bring("open_horizon")]
    crafts = [bring("day_trip", held=("Gear_Deploy",)), bring("day_trip", held=("Gear_Deploy",))]
    if "draft" not in OPT or "check" in OPT:
        fit_check(ships, crafts)
    for n, (top, parts) in enumerate(ships + crafts, 1):
        top.matrix_world = bpy.data.objects[f"Dock_{n:02d}_Rest"].matrix_world
    st = Stage()
    st.space_light()
    turn = R(180, "Z")
    for m in (Matrix(), turn):
        for y, e in ((113, 700), (121, 800)):
            st.lamp("POINT", e, (1, .84, .62), m @ Vector((BX, y, BZ1 - .8)), .5)
        for t in range(24, 100, 16):
            st.lamp("POINT", 900, (1, .50, .14), m @ at(t, 0, -TW - 2.5), 1.5)
    st.lamp("POINT", 160, (1, .84, .62), (0, 0, 48.2), .5)
    st.lamp("POINT", 5000, (1, .50, .14), (0, 0, 57), 2.6)

    def vehicles(show_):
        for _, parts in ships + crafts:
            for o in parts.values():
                o.hide_render = is_helper(o) or not show_
    vehicles(False)
    st.shoot("15_station_hero", (-215, -262, 128), (4, 2, -3), 50)
    st.shoot("16_station_top", (0, 0, 420), (0, 0, 0), 50, True)
    vehicles(True)
    pose(*WORK)
    st.shoot("17_station_docked", (232, 205, 92), (4, 12, 0), 41)
    pose("Berth_01_Gangway", "Berth_01_Clamps")
    st.shoot("18_station_berth", (31, 168, 27), (-2, 72, -2), 38)
    if "close" in OPT:
        pose("Bay_01_Clamps")
        st.shoot("c20_bay", (-13, 143, 1.5), (BX, 112, -1), 30)
        st.shoot("c21_tower", (34, -46, 58), (0, 0, 46), 50)
        st.shoot("c22_market", (-52, 62, 16), (-14, 46, 0), 40)
        vehicles(False)
        st.shoot("c23_berth", (40, 40, 14), (-10, 78, 0), 32)
    for _, parts in ships + crafts:
        for o in parts.values():
            bpy.data.objects.remove(o)
    pose()
    save("common_harbor")
