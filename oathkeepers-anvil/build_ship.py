"""Builds the Oathkeeper's Anvil, an original armoured breaching ship, and its landing craft First Spark.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py
      optional, after `--`: --only 1_hero,7_launch   (render a subset, or none)
                            --out DIR                (write renders elsewhere)
                            --draft                  (small, quick renders)
                            --quick                  (skip the clearance checks)

Writes oathkeepers_anvil.blend, oathkeepers_anvil.glb, first_spark.glb, effects/ and renders/ next to this script.
Units are metres. The bow points along -Y in Blender, which is +Z forward in glTF; port is +X.

The big idea is a charge that can't be stopped: overlapping armour shells sweep back from a chisel ram, and every
upright is raked forward by RAKE. Parts are modelled square and sheared when finished, so decks stay level.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
SIDE = {1: "Port", -1: "Stbd"}


def rake(p, k=RAKE):
    return Vector((p[0], p[1] - k * p[2], p[2]))


def fin(bm, name, parent, k=RAKE):
    """finish() for parts modelled square: applies the forward rake."""
    for v in bm.verts:
        v.co.y -= k * v.co.z
    return finish(bm, name, parent)


def shifted(fr, k=RAKE):
    """Moves a frame to its raked position without distorting it, for round fittings."""
    m = fr.copy()
    m.translation = rake(m.translation, k)
    return m


def catmull(rows, y):
    """Smooth interpolation of (y, a, b, ...) rows at y."""
    i = 0
    while i < len(rows) - 2 and y > rows[i + 1][0]:
        i += 1
    ext = lambda k: rows[min(max(k, 0), len(rows) - 1)]
    u = min(max((y - rows[i][0]) / (rows[i + 1][0] - rows[i][0]), 0), 1)
    return [.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
            for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))][1:]


def extent(objects):
    vs = [o.matrix_world @ v.co for o in objects if o.type == "MESH" and not is_helper(o) for v in o.data.vertices]
    return [(round(min(v[i] for v in vs), 1), round(max(v[i] for v in vs), 1)) for i in range(3)]


# ================================================================ FIRST SPARK, the landing craft
CK = .24
craft = empty("FirstSpark", 3)
bm, true_bm, craft_rcs, craft_guns = bmesh.new(), bmesh.new(), [], []


def section(hw, z0, z1, cut, y):
    return octagon(0, hw, z0, z1, cut, y)


# stepped front: impact bumper, sensor step, then the crew cabin; the tail draws in to one engine
skin(bm, [section(1.75, -1.10, -.35, .3, -5.05), section(2.15, -1.35, -.15, .4, -4.75), section(2.40, -1.50, -.02, .45, -4.2), section(2.45, -1.50, -.02, .45, -3.5)], IRON)
skin(bm, [section(2.10, -1.45, .35, .4, -4.15), section(2.50, -1.58, .72, .5, -3.65), section(2.62, -1.60, .82, .5, -2.6)], SCORCH)
skin(bm, [section(2.30, -1.60, 1.20, .5, -3.10), section(2.55, -1.65, 1.75, .6, -2.35), section(2.70, -1.65, 1.95, .7, -1.4),
          section(2.72, -1.65, 1.97, .7, .2), section(2.68, -1.62, 1.92, .7, 1.70), section(2.40, -1.50, 1.75, .7, 2.6), section(1.95, -1.30, 1.45, .7, 3.30)], IRON)
fin(bm, "CraftHull", craft, CK)

eng = frame((0, 3.2, .05), Y, Z)
turned(true_bm, eng, [(1.55, -.4), (1.62, .25), (1.86, .40), (1.90, .9), (1.84, 1.2), (1.70, 1.45), (1.60, 1.75), (1.36, 1.75), (1.24, 1.2), (1.05, .7)],
       [IRON, ASH, OX, OX, IRON, IRON, BRASS, SOOT, EMBER], 32, caps=(IRON, CORE))
for k in range(-2, 3):                                                         # emitter grid
    half = math.sqrt(1.12 ** 2 - (k * .42) ** 2)
    plate(true_bm, eng, k * .42, 0, .09, 2 * half, .92, IRON, .02, base=.6)
    plate(true_bm, eng, 0, k * .42, 2 * half, .09, .96, IRON, .02, base=.6)
for k in range(8):                                                             # mount bolts and coolant stubs
    m = eng @ Matrix.Rotation(math.pi / 8 + k * math.pi / 4, 4, "Z") @ frame((1.86, 0, .78), X, Z)
    plate(true_bm, m, 0, 0, .42, .5, .16, ASH, .05)
    turned(true_bm, m, [(.10, 0), (.10, .24)], BRASS, 8)

bm = bmesh.new()
vis = frame((0, -2.725, 1.475), Vector((0, -.55, .75)), Vector((0, .75, .55)))  # visor slot across the cabin front
plate(bm, vis, 0, 0, 3.4, .74, .08, SOOT, .03)
for i in range(5):
    plate(bm, vis, (i - 2) * .64, 0, .50, .32, .11, WINDOW, .02, base=0)
for i in range(6):
    plate(bm, vis, (i - 2.5) * .64, 0, .14, .5, .24, ASH, .04, base=0)
plate(bm, vis, 0, .36, 3.7, .30, .42, OX, .1)
plate(bm, vis, 0, -.33, 3.5, .18, .22, ASH, .05)
for i in (-1, 0, 1):
    plate(bm, frame((0, -5.05, -.72), -Y, Z), i * 1.05, 0, .95, .5, .12, ASH, .08)
stp = frame((0, -4.15, .10), -Y, Z)
for s in (-1, 1):                                                              # landing lamps on step two
    for q in (.95, 1.45):
        turned(bm, stp @ Matrix.Translation((s * q, 0, 0)), [(.21, -.2), (.21, .16), (.15, .16), (.13, .08)], [ASH, BRASS, SOOT], 16, caps=(IRON, WINDOW))
    m = shifted(frame((s * .42, -4.1, .10), -Y, Z), CK)                         # twin beam guns in the sensor step
    turned(true_bm, m, [(.17, -.3), (.17, .25), (.10, .3), (.10, .75), (.13, .75), (.13, .92), (.07, .92), (.07, .7)], [IRON, IRON, ASH, ASH, BRASS, SOOT, SOOT], 12, caps=(IRON, CORE))
    craft_guns.append((m @ Vector((0, 0, .92)), -Y))
for i in (-1, 0, 1):
    plate(bm, frame((0, -3.2, .80), Z, Y), i * 1.35, -.05, 1.2, .42, .07, IRON, .04)
for s in (-1, 1):                                                              # cabin sides
    sd = frame((s * 2.70, 0, 0), s * X, Z)                                     # local u runs aft on port, forward on starboard
    plate(bm, sd, s * -.85, -.72, 1.9, .9, .06, SCORCH, .04)
    plate(bm, sd, s * -.85, .32, 1.9, .9, .06, OX, .04)
    q = frame((s * 2.36, 0, 1.61), Vector((s, 0, 1)), Y)
    rail(bm, q, 0, .95, 1.0, True)
    for y in (-1.05, -.35):
        plate(bm, q, 0, y, .56, .60, .14, ASH, .05)
        plate(bm, q, 0, y, .38, .42, .145, SOOT, .005, base=0)
        plate(bm, q, 0, y, .32, .36, .155, WINDOW, .005, base=0)
    vent(bm, frame((s * 2.52, 2.2, .1), Vector((s * .9, .30, 0)), Z), 0, -.1, .95, 1.35)
    rcs(true_bm, shifted(frame((s * 1.80, 2.72, 1.33), Vector((s * .8, .2, 1)), Y), CK), 0, 0, .38, craft_rcs)
    rcs(true_bm, shifted(frame((s * 2.42, -3.95, -.76), s * X, Z), CK), 0, 0, .36, craft_rcs)
    rcs(true_bm, shifted(frame((s * 1.85, 2.80, -1.10), Vector((s * .8, .2, -1)), Y), CK), 0, 0, .34, craft_rcs)
    pl = frame((s * 3.08, -1.95, -.05), Vector((s, -.03, .10)), Z)             # side armour stands off the cabin on brackets
    for v, h, m in ((-.86, 1.05, SCORCH), (.42, 1.40, OX)):
        plate(bm, pl, 0, v, 3.7, h, .30, m, .16, base=.02)
        for u in (-1.2, 0, 1.2):
            plate(bm, pl, u, v, 1.0, h - .42, .36, m, .05, base=.2)
    plate(bm, pl, 0, -.22, 3.5, .16, .22, ASH, .03, base=.02)
    running_light(bm, pl, s * -1.62, .42, RED if s > 0 else GREEN)
    for u in (-1.6, -.62, .62, 1.6):
        for v in (-1.2, .95):
            turned(bm, pl @ Matrix.Translation((u, v, .28)), [(.09, 0), (.09, .09)], BRASS, 8)
    for y in (-3.05, -.95):
        for z in (-.75, .42):
            rod(bm, (s * 2.35, y, z), (s * 3.16, y, z - .05), .13, BRASS, 10)
            turned(bm, frame((s * 2.62, y, z), s * X, Z), [(.24, -.05), (.24, .14)], ASH, 10)
rf = frame((0, 0, 1.95), Z, Y)                                                 # roof: collar, radiators, antennas, rails
docking_port(true_bm, shifted(frame((0, .2, 1.95), Z, Y), CK), flare=1.32)
for s in (-1, 1):
    vent(bm, rf, s * 1.68, .9, .56, 1.9, True)
    rail(bm, rf, s * 1.68, -.5, .6, True)
    rod(bm, (s * 1.95, -1.25, 1.75), (s * 1.95, -1.05, 2.75 - .2 * s), .035, ASH, 8)
running_light(bm, frame((0, 2.62, 1.72), Vector((0, .35, 1)), Y), 0, 0, WINDOW)
bl = frame((0, 0, -1.65), -Z, -Y)                                              # belly: keel beam, propellant tank, foot brackets
plate(bm, bl, 0, .2, 1.3, 3.6, .22, SCORCH, .08)
for y in (-1.0, .2, 1.4):
    plate(bm, bl, 0, y, .9, .8, .28, IRON, .05, base=0)
turned(bm, frame((-1.25, 1.95, -1.45), X, Z), [(.25, 0), (.48, .18), (.48, 2.32), (.25, 2.5)], ASH, 20)
for q in (-.7, 0, .7):
    turned(bm, frame((q - .07, 1.95, -1.45), X, Z), [(.53, 0), (.53, .14)], BRASS, 20)
FEET = [(sx * 1.85, y) for y in (-2.35, .95) for sx in (-1, 1)]
for fx, fy in FEET:
    for q in (-.17, .17):
        block(true_bm, (fx + q - .05, fx + q + .05), (fy - .16, fy + .16), (-2.06, -1.50), ASH, .03)
HY, HZ = .88, -.42                                                             # airlock vestibule closed by the drop hatch
lock = frame((2.70, HY, HZ), X, Z)
for u, v, w, h in ((-.62, 0, .16, 2.24), (.62, 0, .16, 2.24), (0, 1.06, 1.08, .16), (0, -1.06, 1.08, .16)):
    plate(bm, lock, u, v, w, h, .46, ASH, .03)
plate(bm, lock, 0, 0, 1.06, 1.94, .04, SOOT, .01)
plate(bm, lock, 0, -.05, .80, 1.7, .10, SCORCH, .04, base=0)
plate(bm, lock, 0, .42, .40, .34, .13, WINDOW, .03, base=0)
plate(bm, lock, 0, .90, .8, .07, .16, WINDOW, .01, base=0)
rail(bm, lock, .86, .0, 1.0, True)
fin(bm, "CraftDetail", craft, CK)
finish(true_bm, "CraftMachinery", craft)

bm = bmesh.new()                                                               # hatch, hinged at its sill
dr = frame((0, 0, 0), X, Z)
plate(bm, dr, 0, 1.0, 1.20, 2.06, .14, OX, .05, base=.01)
plate(bm, dr, 0, 1.0, .92, 1.70, .19, SCORCH, .05, base=.05)
plate(bm, dr, 0, 1.5, .36, .30, .23, WINDOW, .03, base=.05)
for v in (.35, .65, .95, 1.25, 1.55):
    plate(bm, dr, 0, v, .7, .07, .03, ASH, .01, base=-.05)                     # treads on the inside
for u in (-.4, .4):
    turned(bm, frame((.07, u - .12, -.03), Y, Z), [(.07, 0), (.07, .24)], BRASS, 10)
hatch_ob = fin(bm, "CraftHatch", craft, CK)
hatch_ob.location = rake((2.70 + .52, HY, HZ - 1.03), CK)

STOW = math.radians(90)                                                        # feet fold flat along the belly
legs = []
for fx, fy in FEET:
    bm = bmesh.new()
    turned(bm, frame((-.11, 0, 0), X, Z), [(.13, 0), (.13, .22)], BRASS, 12)
    rod(bm, (0, 0, 0), (0, 0, -.42), .10, SCORCH, 12)
    rod(bm, (0, 0, -.38), (0, 0, -.70), .065, ASH, 12)
    block(bm, (-.32, .32), (-.27, .27), (-.80, -.68), IRON, .04)
    ob = finish(bm, f"CraftFoot_{'Fore' if fy < 0 else 'Aft'}_{SIDE[1 if fx > 0 else -1]}", craft)
    ob.location = (fx, fy, -1.96)
    legs.append(ob)
FOOT = 1.96 + .80                                                              # origin height when standing
bm = bmesh.new()                                                               # burn front that grows out of the emitter grid
turned(bm, frame((0, 0, 0), Y, Z), [(1.0, 0), (.95, .3), (.6, .65), (.2, .8)], CORE, 24)
craft_glow = finish(bm, "CraftDriveGlow", craft)
craft_glow.location = (0, 4.17, .05)

for name, lps in (("Nose", [section(1.9, -1.30, .60, .3, -5.1), section(2.65, -1.65, .85, .3, -2.6)]),
                  ("Cabin", [section(2.4, -1.70, 1.25, .3, -3.1), section(2.75, -2.05, 2.3, .4, -1.5), section(2.75, -2.05, 2.3, .4, 1.7),
                             section(2.1, -1.95, 1.6, .4, 3.2)])):
    helper_hull("Collision_Craft_" + name, [[rake(p, CK) for p in lp] for lp in lps], craft)
helper_hull("Collision_Craft_Engine", [section(1.9, -1.85, 1.95, .8, 3.0), section(1.7, -1.65, 1.75, .8, 4.95)], craft)
for s, t in SIDE.items():
    helper_box(f"Collision_Craft_Armour_{t}", (s * 2.75, s * 3.55), (-4.15, .30), (-1.5, 1.15), craft)
empty("Gear_Contact", 1, craft, (0, 0, -FOOT))                                      # landing gear contact plane, fore-and-aft
empty("Port_01", 1, craft, rake((0, .2, 1.95), CK) + Vector((0, 0, COLLAR)), (math.radians(-90), 0, 0))    # roof collar, -Y out of it
craft_main = [(Vector((0, 4.95, .05)), Y)]
nozzle_empties("RCS", craft_rcs, craft, .5)
nozzle_empties("Main", craft_main, craft, 1)
nozzle_empties("Muzzle", craft_guns, craft, 1)
control_check(craft_rcs + craft_main, "First Spark")
unwrap(craft.children_recursive)
CRAFT_TRIS = tri_count(craft)

key(hatch_ob, "rotation_euler", ((1, (0, 0, 0)), (46, (0, math.radians(124), 0))))
to_track(hatch_ob, "Hatch_Open")
for ob in legs:
    key(ob, "rotation_euler", ((1, (STOW, 0, 0)), (41, (0, 0, 0))))
    to_track(ob, "Gear_Deploy")
key(craft_glow, "scale", ((1, (.05, .05, .05)), (10, (1, .25, 1)), (22, (1, 1.15, 1)), (31, (1, 1, 1))))
to_track(craft_glow, "Drive_Ignite")
scene.frame_start, scene.frame_end = 1, 50
scene.frame_set(1)
export(craft, "first_spark.glb")
bpy.context.view_layer.update()
print("CRAFT dims", extent(craft.children), "triangles", CRAFT_TRIS)
for ob in craft.children_recursive:                                            # free the shared marker names for the ship's own file
    if ob.type == "EMPTY":
        ob.name = "Craft_" + ob.name
# ==== SHIP ====

# ================================================================ OATHKEEPER'S ANVIL
root = empty("OathkeepersAnvil", 10)
true_bm, ship_rcs, guns, tubes, tractors = bmesh.new(), [], [], [], []         # true_bm holds round fittings, kept undistorted

# ---- the armour form: y, half width, top, bottom
FORE = [(-56.5, 11.5, 1.0, -6.0), (-54.2, 15.6, 5.0, -8.4), (-50.5, 19.6, 9.6, -10.8), (-45, 23.0, 14.0, -13.0), (-37.5, 24.4, 16.0, -14.0),
        (-29, 23.4, 15.6, -13.9), (-21, 21.2, 14.6, -13.5), (-14, 19.9, 14.0, -13.1), (-9.2, 19.4, 13.8, -12.9)]
STERN = [(42.6, 20.0, 14.6, -15.0), (44.2, 20.9, 15.2, -15.6), (46.4, 20.6, 14.6, -15.2), (49.0, 18.9, 12.4, -13.2)]
SQUARE, ZC, PANELS = 3.3, .5, 12
RING = []                                                                      # (angle, groove) round the section, with a groove at each panel joint
for p in range(PANELS):
    a0, w = 360 / PANELS * p, 360 / PANELS
    RING += [(a0 - .45, 1), (a0 + .45, 1), (a0 + 1.0, 0), (a0 + w * .34, 0), (a0 + w * .67, 0), (a0 + w - 1.0, 0)]


def form(rows, y, deg, out=0.0):
    w, top, bot = catmull(rows, y)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    e = 2 / SQUARE
    return Vector((math.copysign(abs(c) ** e, c) * (w + out), y, ZC + abs(s) ** e * ((top - ZC + out) if s > 0 else -(ZC - bot + out))))


def form_frame(rows, y, deg, out=0.0):
    """Surface frame on the armour form; local Y runs up the flank, or toward the bow on top."""
    p = form(rows, y, deg, out)
    along = form(rows, y + .05, deg, out) - form(rows, y - .05, deg, out)
    around = form(rows, y, deg + .2, out) - form(rows, y, deg - .2, out)
    n = around.cross(along)
    if n.dot(p - Vector((0, y, ZC))) < 0:
        n.negate()
    return frame(p, n, -along if abs(n.normalized().z) > .8 else Z)


def shell(bm, rows, y0, y1, lift0, lift1, mats, trim, lip=.55, steps=8):
    """One armour course: a closed band of the form that rides higher toward its aft edge."""
    ys = [y0 + (y1 - lip - y0) * i / steps for i in range(steps + 1)] + [y1 - lip + .02, y1 - .15, y1]
    lps = []
    for i, y in enumerate(ys):
        lift = lift0 + (lift1 - lift0) * (y - y0) / (y1 - y0) + (.16 if steps < i <= steps + 2 else 0) - (.1 if i == steps + 3 else 0)
        lps.append([form(rows, y, a, lift - (.17 if g and i <= steps else 0)) for a, g in RING])
    faces = skin(bm, lps, SOOT, smooth=True)
    n = len(RING)
    for i in range(len(lps) - 1):
        for k in range(n):
            g = RING[k][1] or RING[(k + 1) % n][1]
            faces[i * n + k].material_index = trim if i >= steps else SOOT if g else mats[(k // 6) % len(mats)]


# panels run anticlockwise from the port waterline: 0-2 upper port, 3-5 upper starboard, 6-8 lower starboard, 9-11 lower port
SHELLS = [(-56.5, -44.8, -.2, .5, (IRON,), ASH), (-46.6, -33.6, -.6, .7, (OX, OX, IRON, IRON, OX, OX, OX, IRON, SCORCH, SCORCH, IRON, OX), BRASS),
          (-35.4, -20.8, -.6, .6, (IRON,), ASH), (-22.6, -9.2, -.6, .4, (SCORCH, IRON, IRON, IRON, IRON, SCORCH, SCORCH, IRON, IRON, IRON, IRON, SCORCH), BRASS)]
bm = bmesh.new()
for y0, y1, l0, l1, mats, trim in SHELLS:
    shell(bm, FORE, y0, y1, l0, l1, mats, trim)
# the ram: a solid chisel of bare metal keyed over the nose, with splitter ridges running back from it
flat = [a for a, g in RING if not g]
base = {a: form(FORE, -56.5, a) for a in flat}
skin(bm, [[Vector((base[a].x * q, y, ZC - 3.6 + (base[a].z - ZC + 3.6) * qz)) for a in flat] for y, q, qz in ((-61.0, .80, .16), (-60.4, .95, .34), (-56.5, 1.05, 1.05))]
     + [[form(FORE, y, a, o) for a in flat] for y, o in ((-55.6, .55), (-54.2, .5), (-54.0, -.3))], [ASH, ASH, ASH, ASH, SOOT], smooth=True)
for deg in (20, 47, 70, 110, 133, 160, 200, 227, 313, 340):                    # splitter ribs, broad at the root, that shoulder debris aside
    lp = []
    for i in range(9):
        t = i / 8
        f = form_frame(FORE, -55.6 + t * 10.3, deg)
        h, w = .55 + 1.55 * math.sin(math.pi * min(.10 + t * .82, 1)) ** .8, .75 + .65 * t
        wide = [(-w, -.5), (w, -.5), (w * .34, h), (-w * .34, h)]
        lp.append([f @ (Vector((q, 0, z)) if abs(math.sin(math.radians(deg))) > .8 else Vector((0, q, z))) for q, z in wide])
    skin(bm, lp, (SCORCH, ASH, SCORCH, SCORCH, SCORCH, SCORCH, SCORCH, SCORCH))
fin(bm, "RamAndShells", root)
bm = bmesh.new()
shell(bm, STERN, 42.6, 49.0, .1, .1, (OX, IRON, IRON, IRON, IRON, OX), BRASS)
fin(bm, "SternShell", root)

# ---- pressure hull inside the shells, with a real chamber for small craft in the port flank
BAY_X, BAY_Y, BAY_Z = (1.5, 17.0), (-8.2, 5.8), (-7.6, .2)
(bx0, bx1), (by0, by1), (bz0, bz1) = BAY_X, BAY_Y, BAY_Z
bcy, bcz = sum(BAY_Y) / 2, sum(BAY_Z) / 2
HULL = {"Fore": ((-17, 17), (-24, by0), (-11, 10)), "Aft": ((-17, 17), (by1, 46), (-11, 10)), "Inboard": ((-17, -2.6), BAY_Y, (-11, 10)),
        "RoomUnder": ((-2.6, bx0), BAY_Y, (-11, -3.1)), "RoomOver": ((-2.6, bx0), BAY_Y, (-.2, 10)), "RoomFore": ((-2.6, bx0), (by0, -5.6), (-3.1, -.2)),
        "RoomAft": ((-2.6, bx0), (3.2, by1), (-3.1, -.2)),
        "Floor": (BAY_X, BAY_Y, (-11, bz0)), "Ceiling": ((bx0, 15.9), BAY_Y, (bz1, 10)), "Lintel": ((16.85, bx1), BAY_Y, (bz1, 10))}
bm = bmesh.new()                                                               # between ceiling and lintel is the pocket the door lifts into
for xs, ys, zs in HULL.values():
    block(bm, xs, ys, zs, IRON, 0)


def carapace(z0, rise, deg):
    """Curved deck over (or under) the pressure hull."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return Vector((math.copysign(abs(c) ** .72, c) * 17.3, 0, z0 + rise * abs(s) ** .72))


for z0, rise in ((9.7, 3.7), (-10.7, -3.9)):
    ys = [-12, -4, -3.7, 6, 6.3, 16, 16.3, 26, 26.3, 36, 36.3, 44]
    skin(bm, [[carapace(z0, rise, 180 * k / 18) + Vector((0, y, 0)) for k in range(19)] for y in ys], [IRON, SOOT] * 5 + [IRON], smooth=True)
for s in (-1, 1):
    block(bm, (s * 16.0, s * 18.2), (-12, 43.4), (9.8, 10.9), ASH, .3)                  # longerons over and under the modules
    block(bm, (s * 16.0, s * 18.6), (-12, 43.4), (-12.0, -10.8), ASH, .3)

# ---- citadel: one swept form carrying the crew decks, with the bridge leaning out over the prow
#          z     half width  front   back
CITADEL = [(12.0, 13.6, -29.0, 3.2), (15.0, 12.4, -28.0, 2.6), (18.0, 11.0, -27.0, 1.4), (21.0, 9.4, -26.0, -.6), (23.6, 7.9, -25.0, -3.4), (25.2, 6.6, -23.8, -5.6),
           (25.9, 5.2, -22.4, -7.4)]


def citadel(z, deg, out=0.0):
    hw, y0, y1 = catmull(CITADEL, z)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return Vector((math.copysign(abs(c) ** .62, c) * (hw + out), (y0 + y1) / 2 + math.copysign(abs(s) ** .62, s) * ((y1 - y0) / 2 + out), z))


def citadel_frame(z, deg):
    up = citadel(z + .05, deg) - citadel(z - .05, deg)
    return frame(citadel(z, deg), (citadel(z, deg + .3) - citadel(z, deg - .3)).cross(up), Z)


def citadel_angle(z, y):
    """Port-side angle at which the citadel wall crosses station y."""
    lo, hi = -89.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if citadel(z, m).y < y else (lo, m)
    return lo


zs = [12, 13.2, 14.6, 16.05, 16.15, 16.3, 16.4, 17.8, 19.05, 19.15, 19.3, 19.4, 20.8, 22.05, 22.15, 22.3, 22.4, 23.6, 24.6, 25.2, 25.6, 25.9]
groove = (16.15, 16.3, 19.15, 19.3, 22.15, 22.3)
skin(bm, [[citadel(z, 360 * k / 56, -.22 if z in groove else 0) for k in range(56)] for z in zs],
     [SOOT if a in groove or b in groove else ASH if a >= 25.2 else SCORCH if a < 16 else IRON for a, b in zip(zs, zs[1:])], smooth=True)
BRIDGE_Y = -26.6                                                                # outer face of the window band, before the rake
LOCK_Y, LOCK_Z, LOCK_X = -8.8, 13.5, 14.2                                      # airlock door centre (after the rake), sill height, outer face
for co, no in (((0, LOCK_Y - 1.95, 0), (0, 1, -RAKE)), ((0, LOCK_Y + 1.95, 0), (0, 1, -RAKE)), ((0, 0, 13.3), (0, 0, 1)), ((0, 0, 16.2), (0, 0, 1))):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
gone = [f for f in bm.faces if abs((c_ := f.calc_center_median()).y - RAKE * c_.z - LOCK_Y) < 1.95 and 13.3 < c_.z < 16.2 and abs(c_.x) > 7]
bmesh.ops.delete(bm, geom=gone, context="FACES")                               # doorways through the citadel wall for the two airlocks
skin(bm, [[Vector((s * (x - q), BRIDGE_Y + y + (q if y < 5 else 0), z)) for s, x, y in ((-1, 6.5, 7), (-1, HEAD_SIDE, HEAD_BACK), (-1, HEAD_TURN, 0), (1, HEAD_TURN, 0), (1, HEAD_SIDE, HEAD_BACK), (1, 6.5, 7))]
          for z, q in ((21.0, .9), (21.7, 0), (25.1, 0), (25.75, .8))], SCORCH)
fin(bm, "CitadelHull", root)

bm = bmesh.new()
for z, ys_, count in ((14.5, (-21.5, -14.5), 3), (17.6, (-21.0, -14.0, -7.0), 4), (20.6, (-19.5, -12.5, -6.4), 3)):
    for y in ys_:
        d = citadel_angle(z, y)
        for deg in (d, 180 - d):
            windows(bm, citadel_frame(z, deg), 0, 0, count)
for deg in (62, 118):
    hatch(bm, citadel_frame(14.6, deg), 0, 0)
for c_, n_, w_ in bridge_ports():                                               # seven tall ports, deep framed; build_bridge.py cuts the same ones from inside
    fr = frame(Vector((c_.x, BRIDGE_Y + c_.y, BRIDGE_Z)), n_, Z)
    mid_, tall = (PORT_Z0 + PORT_Z1) / 2, PORT_Z1 - PORT_Z0
    plate(bm, fr, 0, mid_, w_ + .10, tall + .10, .06, SOOT, .02)
    plate(bm, fr, 0, mid_, w_, tall, .10, WINDOW, .02, base=0)
    for u in (-1, 1):
        plate(bm, fr, u * (w_ / 2 + .11), mid_, .20, tall + .30, .42, ASH, .06, base=0)
    for u in (-1, 1):
        turned(bm, fr @ Matrix.Translation((u * (w_ / 2 + .11), mid_, .42)), [(.07, -.02), (.07, .03), (.04, .05)], BRASS, 8)
head_band(bm, BRIDGE_Y, BRIDGE_Z + PORT_Z1 + .06, BRIDGE_Z + 3.16, -.05, .78, OX, .16)            # brow and chin hold the two leaves of every shutter
head_band(bm, BRIDGE_Y, BRIDGE_Z - .74, BRIDGE_Z + PORT_Z0 - .06, -.05, .62, ASH, .14)
for s in (0, 180):                                                             # troop deck windows, clear of thrusters and guns
    for y, lift in ((-29.0, -.08), (-24.6, .27)):
        for z in (-3.0, 3.6):
            windows(bm, form_frame(FORE, y, s, lift), 0, z, 2)
for s in (-1, 1):                                                              # flat antenna arrays and masts
    m = frame((s * 2.6, -15.5, 26.0), Vector((s * .5, -.35, 1)), Y)
    plate(bm, m, 0, 0, 2.4, 3.6, .62, ASH, .1, base=-.8)
    plate(bm, m, 0, 0, 2.0, 3.2, .68, SOOT, .04, base=.3)
    rod(bm, (s * 3.1, -11.0, 25.4), (s * 3.1, -11.0, 30.4 + s * .7), .12, ASH, 8)
    for q in (1.6, 2.8, 3.8):
        rod(bm, (s * 3.1 - .8, -11.0, 25.4 + q), (s * 3.1 + .8, -11.0, 25.4 + q), .07, BRASS, 6)
turned(true_bm, shifted(frame((0, -11.4, 25.8), Z, Y)), [(1.5, -.4), (1.5, .4), (1.3, .9), (.95, 1.4), (.4, 1.65)], [ASH, ASH, IRON, IRON], 20)

# ---- weapons, always on show
for s in (1, -1):                                                              # Oathbreaker cannon: two breaching beams bedded in the shoulders
    m = shifted(frame((s * 13.6, -45.2, 13.2), -Y, Z))
    turned(true_bm, m, [(2.1, -6.0), (2.1, 1.0), (1.7, 1.3), (1.7, 2.4), (1.15, 2.8), (1.15, 6.4), (1.55, 6.5), (1.55, 8.6), (1.3, 8.9), (.85, 8.9), (.85, 6.0)],
           [SCORCH, SCORCH, BRASS, SCORCH, ASH, ASH, IRON, IRON, BRASS, SOOT], 24, caps=(IRON, CORE))
    for q in (3.4, 4.4, 5.4):
        turned(true_bm, m, [(1.32, q), (1.32, q + .4)], BRASS, 24)
    guns.append((m @ Vector((0, 0, 8.9)), -Y))


def turret(p, up, k, ahead=1):
    """Twin beam mount on a deck or belly, able to turn all the way round."""
    p = rake(p)
    m = frame(p, up * Z, ahead * Y)
    turned(true_bm, m, [(1.45 * k, -1.2), (1.45 * k, .25 * k), (1.2 * k, .45 * k)], ASH, 20)
    lps = [[m @ Vector((x * q * k, y * q * k, z * k)) for x, y in ((-1.1, -.9), (1.1, -.9), (1.1, .5), (.7, 1.2), (-.7, 1.2), (-1.1, .5))] for z, q in ((.4, 1), (1.05, 1), (1.45, .7))]
    skin(true_bm, lps, IRON)
    for q in (-.5, .5):
        d = -Y * ahead
        a = p + Vector((q * k, 0, up * .95 * k)) + d * .6 * k
        for r0, r1, r, mat in ((0, 2.7, .15, ASH), (.3, 1.0, .24, BRASS), (2.2, 2.9, .22, IRON)):
            rod(true_bm, a + d * r0 * k, a + d * r1 * k, r * k, mat, 10)
        guns.append((a + d * 2.9 * k, d))


for s in (1, -1):
    turret((s * 14.5, -31.5, form(FORE, -31.5, 62).z + .1), 1, 1.7)
    turret((s * 12.5, 45.4, 14.6), 1, 1.5, -1)
    turret((s * 11.5, -28.0, -13.9), -1, 1.5)
for s in (1, -1):                                                              # torpedo tubes under the shoulders, two a side
    for x in (10.6, 14.4):
        m = shifted(frame((s * x, -43.5, -12.3 + (.5 if x > 12 else 0)), -Y, Z))
        turned(true_bm, m, [(1.75, -5.0), (1.75, 5.0), (1.55, 5.4), (1.05, 5.4), (1.05, 1.0)], [SCORCH, SCORCH, BRASS, SOOT], 20, caps=(IRON, EMBER))
        turned(true_bm, m, [(1.9, 2.6), (1.9, 3.3)], ASH, 20)
        tubes.append((m @ Vector((0, 0, 5.4)), -Y))
for s, y in ((1, -14.4), (-1, -14.4)):                                         # tractor emitters: square field frames, nothing like a gun
    f = form_frame(FORE, y, 0 if s > 0 else 180, .1)
    f.translation.z = -5.2
    m = shifted(frame(f.translation, Vector((s, .34 if s > 0 else 0, 0)), Z))
    for w, t0, t1, mat in ((3.8, -1.2, .35, SCORCH), (3.1, 0, .55, BRASS), (2.5, 0, .60, SOOT), (1.9, 0, .72, ASH), (1.4, 0, .80, EMBER)):
        plate(true_bm, m, 0, 0, w, w, t1, mat, .12, base=t0)
    for a in range(4):
        r = m @ Matrix.Rotation(math.pi / 4 + a * math.pi / 2, 4, "Z")
        plate(true_bm, r, 2.15, 0, 1.3, .42, 1.15, ASH, .1, base=0)
    tractors.append((m @ Vector((0, 0, 1.0)), (m.to_3x3() @ Z).normalized()))
for s in (0, 180):                                                             # ten shield nodes, eight here and two on the drive crown
    for y, rows, lift in ((-38.8, FORE, .15), (-51.0, FORE, .1), (45.8, STERN, .1)):
        shield_emitter(true_bm, shifted(form_frame(rows, y, s, lift)), 1.35)
for y, deg in ((-40.8, 90), (-38, 270)):
    shield_emitter(true_bm, shifted(form_frame(FORE, y, deg, .1)), 1.5)

# ---- manoeuvring thrusters: flanks, top and bottom, at both ends
for s in (1, -1):
    for rows, y, lift in ((FORE, -42.4, -.25), (STERN, 45.8, .1)):
        for z in (6.8, -6.2):
            f = form_frame(rows, y, 0 if s > 0 else 180, lift)
            f.translation = Vector((f.translation.x - s * .35, y, z))
            rcs(true_bm, shifted(f), 0, 0, 1.25, ship_rcs)
    for rows, y, x in ((FORE, -38.0, 6.5), (STERN, 46.0, 7.4)):
        for up in (1, -1):
            f = form_frame(rows, y, 90 * up, .15)
            f.translation = Vector((s * x, y, f.translation.z - up * .1))
            rcs(true_bm, shifted(f), 0, 0, 1.25, ship_rcs)
PORT_Y, PORT_X = -17.4, 21.8 + COLLAR
for s in (1, -1):
    docking_port(true_bm, frame((s * 20.0, PORT_Y, 0), s * X, Z), 1.8)
    running_light(true_bm, shifted(form_frame(FORE, -35.4, 0 if s > 0 else 180, .55)), 0, 0, RED if s > 0 else GREEN)
docking_port(true_bm, shifted(frame((0, -32.0, 16.1), Z, Y)))
docking_port(true_bm, shifted(frame((0, -5.0, -14.6), -Z, -Y)))

# ---- faster-than-light block drive on the dorsal spine: a glowing core between four square field rams
RAMS = [(s, y) for y in (12.0, 26.0) for s in (1, -1)]
STROKE = 2.2
block(bm, (-14.0, 14.0), (3.8, 34.2), (11.8, 14.4), SCORCH, .6)                # bedplate
block(bm, (-4.2, 4.2), (5.0, 33.0), (14.2, 26.5), IRON, .8)
block(bm, (-6.2, 6.2), (5.2, 32.8), (25.6, 28.0), IRON, .3, (2.2, 2.0, 2.0))    # crown
for y in (4.6, 19.0, 33.4):                                                    # yoke frames that carry the ram load round the core
    for s in (-1, 1):                                                          # each side is one bent beam, tapering toward the crown
        prof = [(15.2, 12.0), (15.6, 17.0), (15.0, 23.5), (12.2, 27.6), (6.0, 29.3), (0, 29.5), (0, 27.7), (5.4, 27.4), (10.6, 25.8), (12.0, 23.0), (12.0, 12.0)]
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in prof] for d in (-1.25, 1.25)], IRON)
        for x, z in ((15.5, 16.6), (15.2, 22.4)):
            plate(bm, frame((s * x, y, z), s * X, Z), 0, 0, 1.6, 2.2, .3, BRASS, .1)
for s, y in RAMS:
    block(bm, (s * 12.0, s * 14.4), (y - 6.0, y + 6.0), (15.6, 26.0), IRON, .5)  # ram backstop between the yokes
    fr = frame((s * 14.4, y, 20.8), s * X, Z)
    plate(bm, fr, 0, 0, 10.0, 9.0, .35, SCORCH, .2)
    vent(bm, fr, 0, 2.7, 8.4, 2.6)
    vent(bm, fr, 0, -2.7, 8.4, 2.6)
    for q in (-1, 1):                                                          # actuator housings
        turned(bm, fr @ Matrix.Translation((q * 2.6, 0, .2)), [(.95, 0), (.95, .7), (.7, .95)], BRASS, 14)
    fr = frame((s * 4.2, y, 21.0), s * X, Z)                                    # emitter face on the core
    plate(bm, fr, 0, 0, 9.4, 8.6, .30, BRASS, .15)
    plate(bm, fr, 0, 0, 8.6, 7.8, .36, CORE, .05, base=0)
    for i in range(-3, 4):
        plate(bm, fr, i * 1.2, 0, .26, 7.8, .50, SOOT, .05, base=.1)
top = frame((0, 0, 28.0), Z, Y)
for y in (9.0, 14.6, 23.4, 29.0):                                              # crown cooling banks
    vent(bm, top, 0, y, 6.6, 3.4)
for y in (4.6, 33.4):
    shield_emitter(true_bm, shifted(frame((0, y, 29.5), Z, Y)), .85)
for s in (-1, 1):                                                              # power feeds from the engine plant
    for q in (0, 1):
        x = s * (2.0 + 1.9 * q)
        rod(bm, (x, 32.5, 17.4), (x, 44.0, 13.6), .72, BRASS, 12)
        for t in (.3, .6):
            turned(bm, frame(Vector((x, 32.5 + 11.5 * t, 17.4 - 3.8 * t)), Vector((0, 11.5, -3.8)), X), [(.95, -.3), (.95, .3)], ASH, 12)
    vent(bm, frame((s * 9.6, 38.6, 13.1), Vector((s * .10, 0, 1)), Y), 0, 0, 6.6, 5.6, True)

# ---- flanks: the radiator wall the hinged armour protects
COLS, ROWS, PITCH, ROWH, COL0, ROW0 = 7, 3, 7.0, 6.3, -3.6, 9.35
TILT, LEAN, SWING = 0.0, math.radians(3), math.radians(50)


def over_bay(s, c, r):
    return s > 0 and c < 2 and r > 0


def hinge_frame(s, c, r):
    return Matrix.Translation((s * 17.62, COL0 + c * PITCH, ROW0 - r * ROWH)) @ Matrix.Rotation(-TILT if s > 0 else math.pi + TILT, 4, "Z")


for s in (-1, 1):
    wall = frame((s * 17, 0, 0), s * X, Z)
    for c in range(COLS):
        for r in range(ROWS):
            if over_bay(s, c, r):
                continue
            u, top_z = s * (COL0 + c * PITCH), ROW0 - r * ROWH
            plate(bm, wall, u, top_z - 3.5, 6.0, 4.3, .07, EMBER, .02)
            for i in range(6):
                plate(bm, wall, u + (i - 2.5) * 1.05, top_z - 3.5, .50, 4.5, .12, IRON, .03, base=0)
            hf = hinge_frame(s, c, r) @ frame((0, 0, 0), X, Z)
            for q in (-2.6, 2.6):                                              # hinge lugs either side of each knuckle
                for d in (-.62, .62):
                    plate(bm, hf, q + d, .05, .24, .8, .52, ASH, .06, base=-.75)

# ---- belly: armoured tank covers, keel plates, flush radiators
cen = frame((0, 0, -14.6), -Z, -Y)
for y in (4.0, 14.0, 24.0, 34.0):
    for s in (-1, 1):
        f = frame((s * 7.6, y, -14.35), Vector((s * .10, 0, -1)), -Y)
        if y > 30:
            vent(bm, f, 0, 0, 7.2, 7.6)
        else:
            plate(bm, f, 0, 0, 8.0, 8.4, .45, OX if y == 14 else SCORCH, .5)
            plate(bm, f, 0, 0, 5.4, 5.8, .60, IRON, .2, base=0)
            for a in (-1, 1):
                for b in (-1, 1):
                    turned(bm, f @ Matrix.Translation((a * 3.3, b * 3.5, .4)), [(.26, 0), (.26, .2)], ASH, 6)
    for w, h, t, m in ((4.4, 8.2, .3, SCORCH), (1.9, 1.9, .42, ASH), (1.4, 1.4, .50, IRON)):
        plate(bm, cen, 0, -y, w, h, t, m, .12, base=-.1 if w > 4 else 0)

# ---- eight lifeboats of 21 places, launched down and outward through the chines
escape = []
for s in (1, -1):
    for y in (0.5, 11.0, 21.5, 32.0):
        a = 318 if s > 0 else 222
        p = carapace(-10.7, -3.9, a) + Vector((0, y, 0))
        t_ = carapace(-10.7, -3.9, a + 1) - carapace(-10.7, -3.9, a - 1)
        n_ = t_.cross(Y)
        m = frame(p, n_ if n_.z < 0 else -n_, Y)
        turned(bm, m, [(2.05, -.5), (2.05, .22), (1.85, .34), (1.62, .34)], ASH, 16)
        turned(bm, m, [(1.62, -.4), (1.62, .24), (1.45, .34)], [SCORCH, OX], 16, caps=(IRON, OX))
        turned(bm, m, [(.50, .2), (.50, .46), (.40, .52)], BRASS, 12)
        for k in range(6):                                                     # explosive latches
            r_ = m @ Matrix.Rotation(k * math.pi / 3, 4, "Z")
            plate(bm, r_, 1.75, 0, .5, .34, .48, BRASS, .05)
        for q in (-1, 1):
            plate(bm, m, q * 2.35, 0, .16, 1.3, .16, WINDOW, .03)
        escape.append((rake(m @ Vector((0, 0, .5))), (m.to_3x3() @ Z)))

# ---- two crew airlocks beside the citadel, opening onto the armoured walkway along each shoulder.
# People stand upright, so these rooms do too: they skip the hull's rake. build_airlock.py furnishes them to the same numbers.
b_lock = bmesh.new()
for s in (1, -1):
    x_in, x_out = s * 10.0, s * LOCK_X
    y = LOCK_Y
    for ya, yb in ((-2.05, -1.75), (1.75, 2.05)):                              # side walls, floor, roof
        block(b_lock, (s * 9.6, s * 13.85), (y + ya, y + yb), (LOCK_Z - .4, LOCK_Z + 2.7), SCORCH, .05)
    block(b_lock, (s * 9.6, s * 13.85), (y - 2.05, y + 2.05), (LOCK_Z - 1.3, LOCK_Z), IRON, .04)
    block(b_lock, (s * 9.6, x_out), (y - 2.05, y + 2.05), (LOCK_Z + 2.5, LOCK_Z + 2.95), IRON, .18)
    b_plug = bmesh.new()                                                       # plain back wall: hide it when airlock_interior.glb is loaded
    block(b_plug, (s * 9.62, x_in), (y - 1.74, y + 1.74), (LOCK_Z + .01, LOCK_Z + 2.49), IRON, 0)
    finish(b_plug, f"AirlockPlug_{1 if s > 0 else 2:02d}", root)
    block(b_lock, (s * 13.45, x_out), (y - 2.05, y - .62), (LOCK_Z - 1.3, LOCK_Z + 2.6), SCORCH, .16)
    block(b_lock, (s * 13.45, s * 13.72), (y + .62, y + 2.05), (LOCK_Z - 1.3, LOCK_Z + 2.6), SCORCH, 0)
    block(b_lock, (s * 14.02, x_out), (y + .62, y + 2.05), (LOCK_Z - 1.3, LOCK_Z + 2.6), SCORCH, .05)   # skin over the door pocket
    block(b_lock, (s * 13.45, x_out), (y - .7, y + .7), (LOCK_Z + 2.2, LOCK_Z + 2.6), SCORCH, 0)
    block(b_lock, (s * 13.45, x_out), (y - .7, y + .7), (LOCK_Z - 1.3, LOCK_Z), ASH, 0)
    w_ = frame((x_out, y, LOCK_Z), s * X, Z)
    for u, wd, v, ht in ((-.72, .16, 1.12, 2.5), (.72, .16, 1.12, 2.5), (0, 1.6, 2.36, .18)):
        plate(b_lock, w_, u, v, wd, ht, .10, OX, .03)
    plate(b_lock, w_, 0, 2.72, 1.4, .14, .14, WINDOW, .03)
    for q in (-1, 1):
        rail(b_lock, w_, q * 1.0, 1.2, 1.8, True)
    for i in range(3):                                                         # steps down to the walkway
        block(b_lock, (s * (LOCK_X + i * .55), s * (LOCK_X + .6 + i * .55)), (y - .8, y + .8), (11.8, LOCK_Z - .30 * (i + 1)), ASH, .03)

# ---- handrails and holds: airlock to bay, guns, drive and sensors
GRABS = []


def rung(m, w=.7):
    """D-shaped hold standing clear of the plating."""
    bar = lambda a, b, z0, z1: skin(bm, [[m @ Vector((x, y, z)) for x, y in ((a, -.035), (b, -.035), (b, .035), (a, .035))] for z in (z0, z1)], BRASS)
    bar(-w / 2, w / 2, .23, .30)
    bar(-w / 2, -w / 2 + .07, -.1, .23)
    bar(w / 2 - .07, w / 2, -.1, .23)


def hold(m):
    p = rake(m @ Vector((0, 0, .27)))
    GRABS.append((p, m.to_3x3() @ Z))


for s in (1, -1):
    deck_ = frame((s * 16.35, 0, 10.9), Z, Y)                                  # walkway rail, the length of each longeron
    side_ = 1 if (deck_.to_3x3() @ X).x > 0 else -1
    for i in range(12):
        y = -9.4 + i * 4.6
        if i == 1:                                                             # gap where the airlock steps come down
            continue
        for q in (-2.0, 0):
            rod(bm, (s * 16.3, y + q, 10.8), (s * 16.3, y + q, 11.95), .04, BRASS, 6)
        rod(bm, (s * 16.3, y - 2.1, 11.95), (s * 16.3, y + 2.1, 11.95), .045, BRASS, 6)
        plate(bm, deck_, side_ * s * .85, y, 1.2, 4.2, .05, SCORCH, .01)        # magnetic tread
        if i % 3 == 0:
            GRABS.append((rake((s * 16.3, y, 11.95)), s * X))
    for i in range(12):                                                        # forward over the armour to the breaching gun
        y = -13.6 - i * 2.35
        m = form_frame(FORE, y, 52 if s > 0 else 128, .62)
        rung(m)
        if i in (0, 6, 11):
            hold(m)
    m0 = citadel_angle(17, -3.4)
    for i in range(20):                                                        # up the citadel to the antenna deck
        z = 16.6 + i * .42
        m = citadel_frame(z, m0 if s > 0 else 180 - m0)
        rung(m, .55)
        if i in (0, 19):
            hold(m)
    for i in range(3):                                                         # aft to the drive's ram housings
        m = frame((s * 15.45, 4.6 + i * 14.4, 14.0), s * X, Z)
        for q in range(4):
            rung(m @ Matrix.Translation((0, q * .5 - .6, 0)), .6)
        hold(m)
wall = frame((17, -8.75, 0), X, Z)
for i in range(18):                                                            # down the port side to the bay
    m = wall @ Matrix.Translation((0, 10.0 - i * .46, 0))
    rung(m, .36)
    if i in (0, 17):
        hold(m)
fin(bm, "HullDetail", root)

rams, coils = [], []
for i, (s, y) in enumerate(RAMS):
    bm = bmesh.new()                                                           # square ram: head, stem and glowing pole face
    block(bm, (s * -1.3, s * 1.5), (-4.7, 4.7), (-4.3, 4.3), OX, .55)
    block(bm, (s * 1.3, s * 5.6), (-2.9, 2.9), (-2.7, 2.7), ASH, .3)
    for q in (1.9, 2.8):
        block(bm, (s * q, s * (q + .45)), (-3.15, 3.15), (-2.95, 2.95), BRASS, .12)
    fr, outer = frame((-s * 1.3, 0, 0), -s * X, Z), frame((s * 1.5, 0, 0), s * X, Z)
    plate(bm, fr, 0, 0, 8.0, 7.2, .16, SOOT, .08)
    for a in (-1, 1):
        for b in (-1, 1):
            plate(bm, fr, a * 2.0, b * 1.8, 3.5, 3.1, .30, CORE, .1, base=0)
            plate(bm, outer, a * 3.8, b * 3.5, 1.0, .9, .3, BRASS, .1)
    ob = fin(bm, f"FieldRam_{i + 1}", root)
    ob.location = rake((s * 8.4, y, 21.0))
    rams.append((ob, s, i))
    bm = bmesh.new()                                                           # charge coil that grows in the gap
    for z in (-2.8, -1.4, 0, 1.4, 2.8):
        block(bm, (-.07, .07), (-4.0, 4.0), (z - .28, z + .28), CORE, .04)
    ob = fin(bm, f"ChargeCoil_{i + 1}", root)
    ob.location = rake((s * 4.76, y, 21.0))
    coils.append((ob, i))
# ==== ENGINES ====

# ---- three main engines, bedded in the stern shell
#          name    centre x, half width, floor, crown, mouth y
ENGINES = [("Stbd", -12.3, 5.2, -8.4, 7.0, 53.0), ("Centre", 0.0, 6.7, -10.2, 9.0, 55.6), ("Port", 12.3, 5.2, -8.4, 7.0, 53.0)]
CUT, LIP = 2.8, 1.15
bm = bmesh.new()
for name, cx, w, z0, z1, ym in ENGINES:
    rings = [(.7, 46, SOOT), (.7, 49.1, ASH), (.2, 49.5, SCORCH), (0, 50.2, SCORCH), (.05, ym - 2.3, ASH), (-.25, ym - 2.1, ASH), (-.25, ym - 1.3, IRON), (.15, ym - 1.0, IRON),
             (LIP - .45, ym, BRASS), (LIP, ym - .3, EMBER), (LIP, ym - 3.6, EMBER), (LIP + .9, ym - 5.6, CORE)]
    skin(bm, [octagon(cx, w - d, z0 + d, z1 - d, CUT - d * .45, y) for d, y, _ in rings], [m for _, _, m in rings[:-1]], (IRON, CORE))
    em = frame((cx, ym - 5.6, (z0 + z1) / 2), Y, Z)                            # accelerator grid over the core
    wi, hi = w - LIP - 1.0, (z1 - z0) / 2 - LIP - 1.0
    nx, nz = round(wi / .9), round(hi / .9)
    for i in range(-nx + 1, nx):
        plate(bm, em, i * wi / nx, 0, .20, 2 * hi, .5, SOOT, .04, base=.05)
    for i in range(-nz + 1, nz):
        plate(bm, em, 0, i * hi / nz, 2 * wi, .20, .6, SOOT, .04, base=.05)
    y0, y1 = 50.0, ym - 2.4
    for n_, z in ((1, z1), (-1, z0)):                                           # coolant lines and service covers, top and bottom
        f = frame((cx, (y0 + y1) / 2, z), n_ * Z, n_ * Y)
        if y1 - y0 > 1.5:
            for q in (-1, 1):
                plate(bm, f, q * 2.0, 0, 1.6, y1 - y0 - .5, .25, IRON, .08)
        for q in (-.35, .35):
            rod(bm, (cx + q, 48.6, z + n_ * .15), (cx + q, ym - 1.9, z + n_ * .15), .17, BRASS, 8)
fin(bm, "MainEngines", root)
running_light(true_bm, shifted(frame((0, 47.6, form(STERN, 47.6, 90, .1).z), Z, Y)), 0, 0, WINDOW)

vanes, glows, MAIN = [], [], []
for idx, (name, cx, w, z0, z1, ym) in enumerate(ENGINES):
    lo, hi, zm = z0 + LIP, z1 - LIP, (z0 + z1) / 2
    n = 7 if name == "Centre" else 5
    p = (hi - lo) / n
    half_at = lambda z: (w - LIP) - max(0, CUT - LIP * .45 - min(z - lo, hi - z))
    for i in range(n):
        zc = lo + (i + .5) * p
        half = min(half_at(zc - p * .44), half_at(zc + p * .44)) - .10
        ch = p * .485
        bm = bmesh.new()
        prof = [(-.10, -ch), (.10, -ch), (.30, -ch * .3), (.30, ch * .3), (.10, ch), (-.10, ch), (-.26, 0)]
        skin(bm, [[Vector((x, a, b)) for a, b in prof] for x in (-half, half)], SCORCH)
        for q in (-1, 1):
            plate(bm, frame((0, .28, 0), Y, Z), q * half * .5, 0, half * .8, ch * .40, .12, IRON, .05)
            turned(bm, frame((q * (half - .15), 0, 0), q * X, Z), [(.2, 0), (.2, .55)], BRASS, 10)
        ob = finish(bm, f"ThrottleVane_{name}_{i + 1}", root)
        ob.location = rake((cx, ym - 1.8, zc))
        vanes.append((ob, idx, i))
    bm = bmesh.new()                                                           # burn front that swells aft of the grid on ignition
    a, b = w - LIP - 1.2, (z1 - z0) / 2 - LIP - 1.2
    skin(bm, [octagon(0, a * q, -b * q, b * q, 1.2 * q, y) for q, y in ((1, 0), (.96, .7), (.75, 1.4), (.4, 1.8))], CORE)
    ob = fin(bm, f"DriveGlow_{name}", root)
    ob.location = rake((cx, ym - 4.95, zm))
    glows.append((ob, idx))
    MAIN.append((rake((cx, ym, zm)), Y))


# ---- armour modules, no two built the same day
def armour_module(name, s, w, h, field, rim_mat, kind, seed, arms):
    """Hinge pin at the origin, outer face toward +X, hanging down -Z."""
    r = random.Random(seed)
    bm = bmesh.new()
    fr = frame((0, 0, -h / 2 - .42), X, Z)
    cuts = [r.choice((.35, .35, .6, .9)) for _ in range(4)]

    def outline(d, z):
        a, b = w / 2 - d, h / 2 - d
        c = [max(q - d * .59, .12) for q in cuts]
        pts = [(-a + c[0], -b), (a - c[1], -b), (a, -b + c[1]), (a, b - c[2]), (a - c[2], b), (-a + c[3], b), (-a, b - c[3]), (-a, -b + c[0])]
        return [fr @ Vector((x, y, z)) for x, y in pts]

    rw = r.uniform(.30, .45)
    skin(bm, [outline(0, 0), outline(0, .46), outline(.1, .56), outline(rw, .56), outline(rw + .07, .40)], [rim_mat, rim_mat, rim_mat, SOOT], (IRON, field))
    P = lambda u, v, a, b, t, m, rot=0: plate(bm, fr, u, v, a, b, t, m, .08, .3, rot)
    iw, ih = w - 2 * rw - .4, h - 2 * rw - .4
    other = SCORCH if field in (IRON, OX) else IRON
    if kind in (0, 5, 6):                                     # single casting; some carry a field repair or an access cover
        P(0, 0, iw * .94, ih * .94, .50, field)
        if kind == 0:
            for u in (-1, 1):
                for v in (-1, 1):
                    P(u * iw * .32, v * ih * .32, .8, .34, .72, ASH)
        elif kind == 5:
            P(r.uniform(-.8, .8), r.uniform(-.7, .5), 2.6, 2.0, .60, other, r.uniform(-.12, .12))
        else:
            turned(bm, fr, [(1.35, .3), (1.35, .60), (1.2, .66)], other, 16)
            turned(bm, fr, [(.35, .5), (.35, .78)], ASH, 8)
    elif kind == 1:                                           # cross-braced plate round a heavy boss
        for a in (-1, 1):
            P(0, 0, math.hypot(iw, ih) * .80, .52, .62, ASH if a > 0 else other, a * math.atan2(ih, iw))
        turned(bm, fr, [(.85, .3), (.85, .66), (.6, .76)], field, 10)
    elif kind == 7:                                           # chevron deflector bars
        for v in (-1.15, 0, 1.15):
            for q in (-1, 1):
                P(q * iw * .235, v, iw * .52, .62, .62, field if v else other, -q * .38)
    elif kind == 2:                                           # horizontal stiffeners
        for v in (-.36, -.12, .12, .36):
            P(0, v * ih, iw * .95, ih * .12, .62, field)
    elif kind == 3:                                           # vertical stiffeners
        for u in (-.375, -.125, .125, .375):
            P(u * iw, 0, iw * .13, ih * .95, .62, field)
    elif kind == 4:                                           # two-piece plate with a bolted seam
        for q in (-1, 1):
            P(q * iw / 4, 0, iw * .46, ih * .94, .52, field)
        for v in (-.36, -.12, .12, .36):
            P(0, v * ih, .5, .5, .66, ASH)
    else:                                                     # painted band between two plates
        for q in (-1, 1):
            P(0, q * ih * .31, iw * .94, ih * .32, .54, field)
        P(0, 0, iw * .94, ih * .22, .50, OX if field != OX else IRON)
    for u in (-2.6, 2.6):                                     # hinge knuckles and straps
        turned(bm, frame((.20, u - .40, 0), Y, Z), [(.27, 0), (.27, .80)], BRASS, 10)
        plate(bm, fr, u, h / 2 - .15, .62, 1.3, .70, ASH, .06, .1)
    if arms:                                                  # sector arms drawn back into the hull by the actuator
        for u in (-1.6, 1.6):
            lp = []
            for k in range(8):
                a = k / 7 * math.radians(56) - .02
                lp.append([Vector((-q * math.sin(a), u + e, -q * math.cos(a))) for q, e in ((4.2, -.18), (4.6, -.18), (4.6, .18), (4.2, .18))])
            skin(bm, lp, ASH)
    return fin(bm, name, root, s * RAKE)                      # starboard modules face the other way, so they shear the other way


modules = []
for s in (-1, 1):
    last = {}
    for c in range(COLS):
        for r in range(ROWS):
            if over_bay(s, c, r):
                continue
            while True:
                field = rng.choices((OX, IRON, SCORCH), (24, 48, 28))[0]
                kind = rng.randrange(9)
                near = [last.get((c - 1, r)), last.get((c, r - 1))]
                if all(q is None or (q[1] != kind and not (q[0] == field == OX)) for q in near):
                    break
            last[(c, r)] = (field, kind)
            ob = armour_module(f"ArmourModule_{SIDE[s]}_R{r + 1}_{c + 1}", s, 6.74 + rng.uniform(-.10, .06), 5.12 + rng.uniform(-.10, .04),
                               field, IRON if field == SCORCH else SCORCH, kind, rng.random(), not (s > 0 and c < 2))
            ob.location = rake(hinge_frame(s, c, r).translation)
            ob.rotation_euler = (0, -LEAN, -TILT if s > 0 else math.pi + TILT)
            modules.append((ob, c))

# ---- small-craft bay, port side: craft fly in nose first and stop on the marked pad
FLOOR = bz0 + .12
REST = rake((8.6, bcy, FLOOR + FOOT + .02))
pad = REST.y + RAKE * bz0                                                      # pad centreline before the rake is applied
bm = bmesh.new()
for ya, yb in ((by0 - .85, by0), (by1, by1 + .7)):                             # armoured door frame
    block(bm, (16.9, 19.0), (ya, yb), (bz0 - 1.7, bz1 + 1.6), SCORCH, .2)
block(bm, (16.9, 19.0), (by0, by1), (bz1, bz1 + 1.6), SCORCH, .2)
block(bm, (16.9, 19.4), (by0, by1), (bz0 - 1.7, bz0), SCORCH, .2)
fr = frame((19.0, bcy, 0), X, Z)
for i in range(7):
    plate(bm, fr, (i - 3) * 1.95, bz1 + .8, 1.5, .8, .12, OX if i % 2 == 0 else IRON, .06)
for u in (-7.42, 7.35):                                                       # approach lights either side of the opening
    for v in (-6.6, -5.0, -3.4, -1.8, -.2):
        plate(bm, fr, u, v, .5, .9, .14, IRON, .04)
        plate(bm, fr, u, v, .3, .6, .20, WINDOW, .04, base=0)
mid = (bx0 + 15.7) / 2
fl = frame((0, 0, bz0), Z, Y)
for i in range(6):                                                            # deck plates
    plate(bm, fl, 2.95 + i * 2.33, bcy, 2.25, by1 - by0 - .3, .12, SCORCH if i % 2 else IRON, .03)
for q in (-1, 1):                                                             # painted lead-in lines and lamps
    plate(bm, fl, 10.6, pad + q * 3.75, 9.8, .28, .135, OX, .01, base=.05)
    for i in range(8):
        plate(bm, fl, 3.0 + i * 1.75, pad + q * 4.6, .5, .18, .16, WINDOW, .02, base=.05)
for u, w in ((14.2, 2.4), (11.9, 1.6)):
    plate(bm, fl, u, pad, w, .28, .135, OX, .01, base=.05)
bk = frame((bx0, bcy, bz0), X, Z)
hatch(bm, bk, -5.0, 1.40)
plating(bm, bk, -3.4, 6.6, .4, 3.7, 3, 2, .14, mats=(SCORCH, IRON))
GLASS, ENERGY = bay_glass(), field_texture()
room = frame((bx0, -1.2, bz0), X, Z)                                           # control room: glazed front, consoles and lit back wall
for u in (-4.4, -1.47, 1.47, 4.4):
    plate(bm, room, u, 5.95, .34, 3.0, .30, SCORCH, .08, base=-.35)
for v, h in ((4.72, .50), (7.22, .42)):
    plate(bm, room, 0, v, 9.4, h, .34, ASH, .08, base=-.35)
for u in (-2.93, 0, 2.93):
    plate(bm, room, u, 5.95, 2.65, 2.15, -.12, GLASS, .01, base=-.18)
    plate(bm, room, u, 5.02, 2.2, .75, -.9, SCORCH, .2, base=-1.7)              # console bodies and lit desks
    plate(bm, room, u, 5.42, 1.9, .10, -1.0, EMBER, .02, base=-1.6)
    plate(bm, room, u, 6.35, 1.9, .9, -3.85, EMBER if u else WINDOW, .04, base=-4.05)
plate(bm, room, 0, 7.25, 8.0, .12, -1.6, WINDOW, .02, base=-2.2)
plate(bm, bk, 0, 7.55, 13.2, .14, .16, WINDOW, .02)
for v in range(6):                                                             # ladder from the deck to the control room door
    rod(bm, (bx0 + .28, -7.35, bz0 + 2.9 + v * .42), (bx0 + .28, -6.55, bz0 + 2.9 + v * .42), .045, BRASS, 6)
plate(true_bm, frame((bx0, REST.y, bz0), X, Z), 0, 2.5, .3, 4.0, .3, WINDOW, .03)    # centreline light bar to steer by
for y, n in ((by0, Y), (by1, -Y)):
    fr = frame((mid, y, bz0), n, Z)
    for u in (-6.4, -3.2, 0, 3.2, 6.4):
        plate(bm, fr, u, 3.7, .4, 7.2, .30, SCORCH, .08)
    for u in (-4.8, -1.6, 1.6, 4.8):
        plate(bm, fr, u, 5.4, 2.2, .30, .14, WINDOW, .03)
        plate(bm, fr, u, 2.4, 2.4, 3.4, .12, IRON, .05)
# working gear stands within 1.6 m of the side walls, clear of the flight path
for i, (x, w, h, m) in enumerate(((3.4, 1.7, 1.5, SCORCH), (5.4, 1.7, 1.5, OX), (3.5, 1.5, 1.1, IRON), (7.5, 1.9, 1.2, SCORCH), (9.6, 1.6, 1.6, IRON))):
    z = bz0 + .10 + (1.5 if i == 2 else 0)
    block(bm, (x - w / 2, x + w / 2), (by1 - 1.55, by1 - .35), (z, z + h), m, .09)       # cargo, banded and stacked
    for q in (-.3, .3):
        block(bm, (x + q * w - .07, x + q * w + .07), (by1 - 1.60, by1 - .33), (z - .02, z + h + .05), ASH, 0)
rack = frame((12.4, by1 - .30, bz0), -Y, Z)                                    # spare torpedo-size gas bottles in a wall rack
for i in range(4):
    turned(bm, frame((11.2 + i * .75, by1 - .75, bz0 + .2), Z, Y), [(.30, 0), (.30, 1.7), (.12, 2.0), (.12, 2.2)], [OX if i % 2 else BRASS, ASH, BRASS], 12)
for v in (.8, 1.7):
    plate(bm, rack, 0, v, 3.2, .14, .85, ASH, .03)
bench = frame((0, by0 + .30, bz0), Y, Z)
block(bm, (3.2, 7.6), (by0 + .3, by0 + 1.35), (bz0 + .85, bz0 + 1.02), ASH, .03)          # work bench with drawers and tools
for x in (3.7, 7.1):
    block(bm, (x - .45, x + .45), (by0 + .35, by0 + 1.25), (bz0 + .05, bz0 + .86), OX, .05)
for i in range(5):
    plate(bm, bench, -(3.7 + i * .8), 1.75, .16 + .08 * (i % 3), .7, .12, BRASS if i % 2 else ASH, .02)
hatch(bm, bench, -9.3, 1.40)
for z in (1.0, 2.1):                                                           # fuel hose reels by the door
    turned(bm, frame((12.4, by0 + .3, bz0 + z), Y, Z), [(.50, 0), (.50, .1), (.34, .1), (.34, .6), (.50, .6), (.50, .7)], [OX, OX, SOOT, OX, OX], 16)
for y in (by0 + 1.5, by1 - 1.5):                                               # crane rails, bridge beam and a hoist parked by the back wall
    block(bm, (bx0, 15.0), (y - .16, y + .16), (bz1 - .75, bz1 - .35), ASH, .04)
block(bm, (2.1, 2.9), (by0 + 1.3, by1 - 1.3), (bz1 - 1.15, bz1 - .72), OX, .08)
block(bm, (1.95, 3.05), (3.2, 4.5), (bz1 - 1.75, bz1 - 1.1), SCORCH, .1)
rod(bm, (2.5, 3.85, bz1 - 3.0), (2.5, 3.85, bz1 - 1.7), .06, ASH, 6)
block(bm, (2.25, 2.75), (3.6, 4.1), (bz1 - 3.45, bz1 - 2.95), BRASS, .1)
FIELD_X = 15.35                                                                # emitter frame, just inside the door
for ya, yb in ((by0, by0 + .34), (by1 - .34, by1)):
    block(bm, (FIELD_X - .32, FIELD_X + .32), (ya, yb), (bz0, bz1), SCORCH, .06)
    block(bm, (FIELD_X - .10, FIELD_X + .10), (ya - .02, yb + .05), (bz0 + .3, bz1 - .3), CORE, 0)
block(bm, (FIELD_X - .32, FIELD_X + .32), (by0, by1), (bz1 - .34, bz1), SCORCH, .06)
block(bm, (FIELD_X - .10, FIELD_X + .10), (by0 + .4, by1 - .4), (bz1 - .39, bz1 - .1), CORE, 0)
block(bm, (FIELD_X - .32, FIELD_X + .32), (by0, by1), (bz0, bz0 + .125), SCORCH, .01)
block(bm, (FIELD_X - .10, FIELD_X + .10), (by0 + .4, by1 - .4), (bz0, bz0 + .135), CORE, 0)
bay_field("BayField_01", [rake((FIELD_X, y, z)) for y, z in ((by0 + .3, bz0 + .1), (by1 - .3, bz0 + .1), (by1 - .3, bz1 - .3), (by0 + .3, bz1 - .3))], root, ENERGY)
cl = frame((mid, bcy, bz1), -Z, Y)
for u in (-4, 4):
    plate(bm, cl, u, 0, .5, 12.6, .16, WINDOW, .04)
fin(bm, "LaunchBay", root)

bm = bmesh.new()                                                               # lifting door: slab with deep cross-ribs
hh, ww = bz1 - bz0 - .14, by1 - by0 - .10
door_fr = frame((0, 0, 0), X, Z)
plate(bm, door_fr, 0, 0, ww, hh, .32, IRON, .05, base=-.25)
for i in range(5):
    for j in range(3):
        plate(bm, door_fr, (i - 2) * ww / 5, (j - 1) * hh / 3, ww / 5 - .7, hh / 3 - .7, .38, OX if j == 0 else IRON, .1, base=0)
for i in range(6):
    plate(bm, door_fr, (i - 2.5) * (ww - .5) / 5, 0, .46, hh, .52, SCORCH, .08, base=0)
for j in range(4):
    plate(bm, door_fr, 0, (j - 1.5) * (hh - .5) / 3, ww, .46, .54, SCORCH, .08, base=0)
door = fin(bm, "BayDoor", root)
SHUT, RAISED = rake((16.2, bcy, bcz)), rake((16.2, bcy, bcz + 7.9))
door.location = SHUT
finish(true_bm, "Fittings", root)
finish(b_lock, "CrewAirlocks", root)
locks = []
for s, t in SIDE.items():
    bm = bmesh.new()
    m = frame((0, 0, 0), s * X, Z)
    plate(bm, m, 0, 0, 1.34, 2.26, .09, IRON, .03, base=-.09)
    plate(bm, m, 0, .5, .34, .34, .13, WINDOW, .03, base=0)
    plate(bm, m, 0, -.35, .7, .8, .12, OX, .03, base=0)
    ob = finish(bm, f"AirlockDoor_{t}", root)
    ob.location = (s * 13.87, LOCK_Y, LOCK_Z + 1.1)
    locks.append((ob, t))


# ---- docking data and collision
def solid(name, loops, parent=root):
    return helper_hull("Collision_" + name, [[rake(p) for p in lp] for lp in loops], parent)


def solid_box(name, xs, ys, zs, parent=root):
    (x0, x1), (y0, y1) = sorted(xs), sorted(ys)
    return solid(name, [[Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))] for z in sorted(zs)], parent)


YAW = math.radians(-90)                                                       # craft bow points inboard, toward -X
APPROACH, HOLD = REST + Vector((26, 0, 1.2)), REST + Vector((62, 0, 4))
solid_box("BayDoor", (-.25, .54), (-ww / 2, ww / 2), (-hh / 2, hh / 2), door)
dock_empties(1, REST, APPROACH, HOLD, YAW, root)
trig = solid_box("tmp", (bx0 + .5, 15.8), (by0 + .4, by1 - .4), (bz0 + .2, bz1 - .3))
trig.name = trig.data.name = "Trigger_01"
empty("Port_01", 3, root, (PORT_X, PORT_Y, 0), (0, 0, math.radians(90)))       # collars: -Y points out of each one
empty("Port_02", 3, root, (-PORT_X, PORT_Y, 0), (0, 0, math.radians(-90)))
empty("Port_03", 3, root, rake((0, -32.0, 16.1)) + Vector((0, 0, COLLAR)), (math.radians(-90), 0, 0))
empty("Port_04", 3, root, rake((0, -5.0, -14.6)) - Vector((0, 0, COLLAR)), (math.radians(90), 0, 0))
ring16 = [i * 22.5 for i in range(16)]
solid("Ram", [[form(FORE, y, a, .4) + Vector((0, d, 0)) for a in ring16] for y, d in ((-56.5, -2), (-50.5, 0), (-45, 0))])
solid("Shoulders", [[form(FORE, y, a, .8) for a in ring16] for y in (-45, -37.5, -29)])
solid("Shell_Aft", [[form(FORE, y, a, .6) for a in ring16] for y in (-29, -9.2)])
solid("Stern", [[form(STERN, y, a, .4) for a in ring16] for y in (42.6, 44.6, 49.1)])
for name, (xs, ys, zs) in HULL.items():
    solid_box(f"Hull_{name}", xs, ys, zs)
for name, z0, rise in (("Deck", 9.7, 3.7), ("Keel", -10.7, -4.5)):
    solid(name, [[carapace(z0, rise, a) + Vector((0, y, 0)) for a in range(0, 181, 30)] for y in (-12, 44)])
solid_box("Flank_Stbd", (-19.8, -17), (-9.2, 43), (-12, 10.9))
solid_box("Flank_Port_Aft", (17, 19.8), (by1 + .05, 43), (-12, 10.9))
solid_box("Flank_Port_Over", (17, 19.8), (by0, by1 + .05), (bz1 + .02, 10.9))
solid_box("Flank_Port_Fore", (17, 19.8), (-9.2, by0 - .02), (-12, 10.9))
solid_box("Flank_Port_Sill", (17, 19.4), (by0, by1 + .05), (-12, bz0))
solid("Citadel", [[citadel(z, a, .3) for a in ring16] for z in (LOCK_Z + 2.52, 18, 23.6, 25.9)])
solid("Citadel_Foot", [[citadel(z, a, .3) for a in ring16] for z in (12, LOCK_Z - .05)])
wall = [[rake(citadel(z, a, .3)) for a in ring16] for z in (LOCK_Z - .05, LOCK_Z + 2.52)]       # airlock level: solid only fore, aft and inboard of the two rooms
for nm, keep in (("Fore", lambda y: min(y, LOCK_Y - 2.05)), ("Aft", lambda y: max(y, LOCK_Y + 2.05))):
    helper_hull(f"Collision_Citadel_{nm}", [[Vector((p.x, keep(p.y), p.z)) for p in lp] for lp in wall], root)
helper_box("Collision_Citadel_Core", (-4.4, 4.4), (LOCK_Y - 2.05, LOCK_Y + 2.05), (LOCK_Z - .05, LOCK_Z + 2.52), root)
for s, t in SIDE.items():
    for nm, xs, ys, zs in (("Inner", (9.6, 10.0), (-2.05, 2.05), (0, 2.6)), ("Floor", (9.6, 14.2), (-2.05, 2.05), (-1.3, 0)), ("Roof", (9.6, 14.2), (-2.05, 2.05), (2.5, 2.95)),
                           ("WallFore", (9.6, 14.2), (-2.05, -1.75), (0, 2.6)), ("WallAft", (9.6, 14.2), (1.75, 2.05), (0, 2.6)),
                           ("JambFore", (13.45, 14.2), (-1.8, -.64), (0, 2.6)), ("JambAft", (13.45, 14.2), (.64, 1.8), (0, 2.6))):
        helper_box(f"Collision_Airlock{nm}_{t}", [s * x for x in xs], [LOCK_Y + y for y in ys], [LOCK_Z + z for z in zs],
                   bpy.data.objects[f"AirlockPlug_{1 if s > 0 else 2:02d}"] if nm == "Inner" else root)     # goes away with the plug
solid("Bridge", [[Vector((s * x, BRIDGE_Y + y, z)) for s, x, y in ((-1, 6.6, 7), (-1, 6.9, 1.9), (-1, 4.4, -.8), (1, 4.4, -.8), (1, 6.9, 1.9), (1, 6.6, 7))] for z in (21.0, 25.75)])
solid("BlockDrive", [[Vector((s * x, y, z)) for s, x, z in ((-1, 15.6, 12), (1, 15.6, 12), (1, 15.3, 23.5), (1, 6, 29.5), (-1, 6, 29.5), (-1, 15.3, 23.5))] for y in (3.3, 34.7)])
for name, cx, w, z0, z1, ym in ENGINES:
    solid(f"Engine_{name}", [octagon(cx, w + .3, z0 - .3, z1 + .3, CUT, y) for y in (47, ym)])
for s, t in SIDE.items():
    helper_box(f"Collision_Port_{t}", (s * 19, s * PORT_X), (PORT_Y - 1.7, PORT_Y + 1.7), (-1.7, 1.7), root)
nozzle_empties("RCS", ship_rcs, root, 2)
nozzle_empties("Main", MAIN, root, 6)
nozzle_empties("Muzzle", guns, root, 4)
nozzle_empties("Launcher", tubes, root, 4)
nozzle_empties("Tractor", tractors, root, 4)
nozzle_empties("Escape", escape, root, 3)
nozzle_empties("Grab", GRABS, root, .5)
nozzle_empties("Airlock", [(Vector((s * LOCK_X, LOCK_Y, LOCK_Z)), s * X) for s in (1, -1)], root, 2)
nozzle_empties("FTL", [(rake((s * 4.7, y, 21.0)), Y) for s, y in RAMS], root, 6)
control_check(ship_rcs + MAIN, "Oathkeeper's Anvil")
unwrap(root.children_recursive)

# ---------------------------------------------------------------- animation
WAVE, DOOR, CHARGE, BURN = 181, 61, 151, 46
for ob, idx, i in vanes:                                      # idle: engines breathe through their vanes, centre leading
    frames = []
    for f in range(0, 121, 6):
        k = .5 - .5 * math.cos(2 * math.pi * (f / 120 - (0 if idx == 1 else .10) - i * .012) + .9)
        frames.append((f + 1, (-math.radians(18 + 50 * k), 0, 0)))
    key(ob, "rotation_euler", frames)
    to_track(ob, "ThrottleIdle", "LINEAR")
    first, wide = frames[0][1], (math.radians(-86), 0, 0)
    key(ob, "rotation_euler", ((1, first), (4 + i, first), (24 + i, wide), (BURN, wide)))
    to_track(ob, "Drive_Ignite")
for ob, idx in glows:
    q = 0 if idx == 1 else 6
    key(ob, "scale", ((1, (.05, .05, .05)), (6 + q, (.05, .05, .05)), (16 + q, (1, .3, 1)), (28 + q, (1.02, 1.12, 1.02)), (BURN, (1, 1, 1))))
    to_track(ob, "Drive_Ignite")
for ob, s, i in rams:                                         # one ram after another slams home, then all four seat together
    home, t = ob.location.copy(), 10 + i * 24
    at = lambda d: home - Vector((s * d, 0, 0))
    key(ob, "location", ((1, at(0)), (t, at(0)), (t + 5, at(-.35)), (t + 15, at(STROKE * .8)), (t + 20, at(STROKE * .72)), (116, at(STROKE * .72)),
                         (126, at(STROKE * .9)), (CHARGE, at(STROKE * .9))))
    to_track(ob, "FTL_Charge")
for ob, i in coils:
    t = 10 + i * 24
    key(ob, "scale", ((1, (.05, .05, .05)), (t + 11, (.05, .05, .05)), (t + 20, (1, .9, .9)), (116, (1, .9, .9)), (126, (.45, 1.05, 1.05)), (CHARGE, (.38, 1.02, 1.02))))
    to_track(ob, "FTL_Charge")
for ob, c in modules:                                         # a wave that opens from the bow and closes from the stern
    rz = ob.rotation_euler.z
    a0, back = 7 + c * 8, 105 + (COLS - 1 - c) * 7
    key(ob, "rotation_euler", [(f, (0, -LEAN - a, rz)) for f, a in
                               ((1, 0), (a0, 0), (a0 + 14, SWING * 1.05), (a0 + 20, SWING), (back, SWING), (back + 20, 0), (WAVE, 0))])
    to_track(ob, "ArmourWave")
for ob, t in locks:
    c0 = ob.location.copy()
    key(ob, "location", ((1, c0), (36, c0 + Vector((0, 1.36, 0)))))
    to_track(ob, f"Airlock_{1 if t == 'Port' else 2:02d}_Open")
key(door, "location", ((1, SHUT), (DOOR, RAISED)))
to_track(door, "BayDoor_Open", "LINEAR")

moving = [root, *root.children_recursive, craft, *craft.children_recursive]
scene.frame_end = WAVE
solo(moving, {}, "ThrottleIdle", 1)
for ob, *_ in glows + coils:
    ob.scale = (.05, .05, .05)
bpy.context.view_layer.update()
POSE = {ob: (ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy()) for ob in moving}
for ob in moving:
    if ob.animation_data:
        for tr in ob.animation_data.nla_tracks:
            tr.mute = False
export(root, "oathkeepers_anvil.glb")
# ==== CHECKS ====

# ---------------------------------------------------------------- effect models
def veil(name, color, glow, alpha):
    m = material(name, color, 0, .5, glow)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


HOT = veil("Beam core", (1.0, .30, .06), 4.0, 1.0)
HAZE = veil("Beam sheath", (1.0, .15, .015), 2.0, .28)
PULL = veil("Tractor field", (1.0, .22, .04), 1.2, .10)
PULL_EDGE = veil("Tractor frame", (1.0, .30, .06), 2.0, .45)
os.makedirs(os.path.join(HERE, "effects"), exist_ok=True)
fx = {}


def effect(name, bm):
    top_ob = empty(name, 1)
    ob = finish(bm, name + "Mesh", top_ob)
    unwrap([ob])
    fx[name] = top_ob
    return top_ob


back = frame((0, 0, 0), -Y, Z)
bm = bmesh.new()                                                               # Oathbreaker beam: square-cut core inside a rough sheath
turned(bm, back, [(.30, 0), (.30, 1)], HOT, 4)
turned(bm, back @ Matrix.Rotation(math.pi / 4, 4, "Z"), [(.30, 0), (.30, 1)], HOT, 4)
turned(bm, back, [(.62, 0), (.62, 1)], HAZE, 12, smooth=True)
effect("Beam", bm)

bm = bmesh.new()                                                               # Hammerfall torpedo: 5.4 m, blunt penetrator, thrust ring, four fins
turned(bm, back, [(.42, -2.55), (.60, -2.35), (.60, -1.3), (.68, -1.2), (.68, 1.1), (.60, 1.25), (.60, 1.9), (.46, 2.35), (.20, 2.7)],
       [SCORCH, SCORCH, BRASS, IRON, BRASS, OX, ASH, ASH], 20, caps=(CORE, ASH))
turned(bm, back, [(.46, -2.62), (.46, -2.4)], ASH, 20, caps=(CORE, None))
for k in range(4):
    r = back @ Matrix.Rotation(k * math.pi / 2 + math.pi / 4, 4, "Z") @ frame((.60, 0, 0), X, Z)
    plate(bm, r, 0, -1.85, .10, 1.0, .30, SCORCH, .03)
    plate(bm, r, 0, .0, .34, 1.5, .14, SCORCH, .04)
    plate(bm, r, 0, 1.55, .2, .3, .06, CORE, .02)
for z in (-.5, .5):
    turned(bm, back, [(.70, z - .06), (.70, z + .06)], ASH, 20)
turned(bm, back, [(.40, -2.66), (.50, -3.3), (.30, -5.2), (.03, -7.4)], HAZE, 14, smooth=True)                      # its burning tail
turned(bm, back, [(.26, -2.64), (.28, -3.2), (.03, -5.4)], HOT, 12, smooth=True)
torp = effect("Torpedo", bm)
empty("Exhaust", 1, torp, (0, 2.62, 0), (0, 0, math.pi))

bm = bmesh.new()                                                               # draw field: a flaring square shaft with frames, to match the emitter
sq = lambda w, d: [back @ Vector((a * w, b * w, d)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
skin(bm, [sq(.45, 0), sq(1.5, 1)], PULL)
for i in range(6):
    d = i / 5.5
    w = .45 + 1.05 * d
    for a in range(4):
        r = back @ Matrix.Rotation(a * math.pi / 2, 4, "Z") @ Matrix.Translation((w, 0, d))
        skin(bm, [[r @ Vector((p, q * w, t)) for p, t in ((0, 0), (.03, 0), (.03, .02), (0, .02))] for q in (-1, 1)], PULL_EDGE)
effect("TractorBeam", bm)

# shield: heat boiling off the hull. The skin is measured from the ship itself, so it hugs every shoulder of it.
AROUND, ALONG, OFF, HUB_Z, HALF, CAP = 36, 28, 4.4, 4.0, 59.0, 20.0


def ray(i, k):
    """Hub point and outward direction for a node of the skin; the ends round over like a capsule."""
    t = -1 + 2 * i / ALONG
    e = max(0, (abs(t) - .62) / .38)
    a, tip = 2 * math.pi * k / AROUND, math.copysign(e * math.pi / 2, t)
    hub_ = Vector((0, max(-1, min(1, t / .62)) * (HALF - CAP), HUB_Z))
    return hub_, Vector((math.cos(tip) * math.cos(a), math.sin(tip), math.cos(tip) * math.sin(a)))


lean = Matrix(((1, 0, 0), (0, 1, RAKE), (0, 0, 1)))                            # undoes the ship's rake
reach_ = np.zeros((ALONG + 1, AROUND))
for clip, f in (("none", 1), ("ArmourWave", 61), ("ArmourWave", 85)):
    solo(moving, POSE, clip, f)
    vs_, fs_ = [], []
    for o in root.children_recursive:
        if o.type == "MESH" and not is_helper(o):
            base_ = len(vs_)
            vs_ += [lean @ (o.matrix_world @ v.co) for v in o.data.vertices]
            fs_ += [[base_ + j for j in q.vertices] for q in o.data.polygons]
    tree_ = BVHTree.FromPolygons(vs_, fs_)
    for i in range(ALONG + 1):
        for k in range(AROUND):
            h, d = ray(i, k)
            hit = tree_.ray_cast(h + d * 120, -d)
            if hit[0] is not None:
                reach_[i, k] = max(reach_[i, k], 120 - hit[3])
solo(moving, POSE, "none", 1)
near = np.max([np.roll(np.pad(reach_, ((1, 1), (0, 0)), mode="edge")[1 + di:ALONG + 2 + di], dk, 1) for di in (-1, 0, 1) for dk in (-1, 0, 1)], axis=0)
for _ in range(5):                                                             # soften, never dipping below the hull
    pad_ = np.pad(near, ((1, 1), (0, 0)), mode="edge")
    near = np.maximum((pad_[:-2] + pad_[2:] + np.roll(near, 1, 1) + np.roll(near, -1, 1) + 2 * near) / 6, reach_ + 1.6)
near[0], near[-1] = near[0].max(), near[-1].max()
SKIN = [[(lambda h, d: rake(h + d * (near[i, k % AROUND] + OFF)))(*ray(i, k)) for k in range(AROUND + 1)] for i in range(ALONG + 1)]

boil = heat(1024, 1024, 5, 7, .07)
FLOW = energy("Shield flow", .004 + .09 * boil, 1.5)
gy, gx = np.meshgrid(np.linspace(0, 1, 512), np.linspace(0, 1, 1024), indexing="ij")
PROW = energy("Shield prow heat", (.03 + .60 * heat(512, 1024, 31, 6, .09)) * (1 - gy) ** 1.7, 1.8)
soft = np.exp(-((np.linspace(-1, 1, 64)[:, None] / .33) ** 2)) * (1 - np.abs(np.linspace(-1, 1, 64))[:, None])
EDGE = energy("Shield edge", soft * (.22 + .5 * heat(64, 512, 50, 9, .05)), 1.7)
b_flow, b_edge = bmesh.new(), bmesh.new()
u_flow, u_edge = b_flow.loops.layers.uv.new("UVMap"), b_edge.loops.layers.uv.new("UVMap")


def patch(bm, layer, grid, uv, mat):
    vs_ = [[bm.verts.new(p) for p in r] for r in grid]
    for i in range(len(vs_) - 1):
        for k in range(len(vs_[0]) - 1):
            if (grid[i][k] - grid[i][k + 1]).length < 1e-4 and (grid[i + 1][k] - grid[i + 1][k + 1]).length < 1e-4:
                continue
            f = bm.faces.new((vs_[i][k], vs_[i][k + 1], vs_[i + 1][k + 1], vs_[i + 1][k]))
            f.material_index, f.smooth = mat, True
            for loop, (a, c) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                loop[layer].uv = uv(a, c)


patch(b_flow, u_flow, SKIN, lambda i, k: (2 * k / AROUND, 2 * i / ALONG), FLOW)
HEAD = 7                                                                       # the prow cap thins to nothing by the shoulders
grown = [[p + (p - Vector((0, 0, HUB_Z))).normalized() * .15 for p in r[::2]] for r in SKIN[:HEAD + 1]]
patch(b_edge, u_edge, grown, lambda i, k: (4 * k / AROUND, .02 + .96 * i / HEAD), PROW)
for c in (0, AROUND // 4, AROUND // 2):                                       # soft currents along the crown and both flanks
    strip = [[SKIN[i][(c + j) % AROUND] + (SKIN[i][(c + j) % AROUND] - Vector((0, SKIN[i][0].y, HUB_Z))).normalized() * .1 for j in (-2, -1, 0, 1, 2)] for i in range(2, ALONG - 1)]
    patch(b_edge, u_edge, strip, lambda i, k: (3 * i / ALONG, k / 4), EDGE)
for bm in (b_flow, b_edge):
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if (v.co - SKIN[0][0]).length < .5 or (v.co - SKIN[-1][0]).length < .5], dist=.001)
shield_top = empty("Shield", 1)
finish(b_flow, "ShieldFlow", shield_top)
finish(b_edge, "ShieldEdge", shield_top)
fx["Shield"] = shield_top
SKIN_TREE = BVHTree.FromPolygons([p for r in SKIN for p in r], [(i * (AROUND + 1) + k, i * (AROUND + 1) + k + 1, (i + 1) * (AROUND + 1) + k + 1, (i + 1) * (AROUND + 1) + k)
                                                              for i in range(ALONG) for k in range(AROUND)])


def shield_gap(p):
    """Distance from a point to the skin; negative when the point has broken through it."""
    q = lean @ p
    h = Vector((0, max(-HALF + CAP, min(HALF - CAP, q.y)), HUB_Z))
    h_ = rake(h)
    d = p - h_
    out_ = SKIN_TREE.ray_cast(h_, d.normalized())
    gap = SKIN_TREE.find_nearest(p)[3]
    return gap if out_[0] is None or out_[3] > d.length else -gap


for name, file in (("Beam", "beam"), ("Torpedo", "torpedo"), ("TractorBeam", "tractor_beam"), ("Shield", "shield")):
    export(fx[name], f"effects/{file}.glb")
print("EFFECT CHECK triangles", {k: tri_count(v) for k, v in fx.items()})

# ---------------------------------------------------------------- clearance checks
ship_parts = [o for o in root.children_recursive if o.type == "MESH"]
craft_parts = [o for o in craft.children_recursive if o.type == "MESH"]


def place(p, yaw=YAW):
    craft.location, craft.rotation_euler = p, (0, 0, yaw)
    bpy.context.view_layer.update()


if "--quick" not in sys.argv:
    solo(moving, POSE, ("BayDoor_Open", "Gear_Deploy"), DOOR)
    solids, ghosts = trees([o for o in ship_parts if not is_helper(o) and not o.name.startswith("BayField")]), trees([o for o in ship_parts if o.name.startswith("Collision_")])
    report = {}
    for tag, p in [("Hold", HOLD), *[(f"{k}%", APPROACH.lerp(REST, k / 100)) for k in range(0, 101, 5)]]:
        place(p)
        hit = clashes(trees([o for o in craft_parts if not is_helper(o)]), solids) + clashes(trees([o for o in craft_parts if is_helper(o)]), ghosts)
        if hit:
            report[tag] = hit
    print("DOCK 1 CLASHES:", report or "none")
    place(REST)
    lo = [min(v) for v in zip(*[(o.matrix_world @ v.co)[:] for o in craft_parts if not is_helper(o) for v in o.data.vertices])]
    hi = [max(v) for v in zip(*[(o.matrix_world @ v.co)[:] for o in craft_parts if not is_helper(o) for v in o.data.vertices])]
    print("BAY CHECK nose to back wall", round(lo[0] - bx0, 2), "tail to door", round(15.95 - hi[0], 2), "headroom", round(bz1 - hi[2], 2),
          "sides at mid height", round(lo[1] - (by0 - RAKE * REST.z), 2), round(by1 - RAKE * REST.z - hi[1], 2))
    solo(moving, POSE, "none", 1)                             # nothing may sit in front of a gun, a tube or a thruster
    every = trees([o for o in ship_parts if not is_helper(o)])
    blocked = [(kind, i + 1, n) for kind, marks, reach in (("RCS", ship_rcs, 25), ("Muzzle", guns, 200), ("Launcher", tubes, 200), ("Escape", escape, 200), ("Tractor", tractors, 60), ("Main", MAIN, 200))
               for i, (p, d) in enumerate(marks) for n, t in every if t.ray_cast(p + d * .3, d, reach)[0] is not None]
    print("EXHAUST AND FIRING LINE CLASHES:", blocked or "none")
    side = Vector((0, 0, .75)), Vector((.75, 0, 0)), Vector((0, 0, -.75)), Vector((-.75, 0, 0))
    print("TORPEDO PATH CLASHES:", [(i + 1, n) for i, (p, d) in enumerate(tubes) for off in side for n, t in every if t.ray_cast(p + off + d * .3, d, 200)[0] is not None] or "none")
    worst = (99, "")
    for clip, span in (("none", 1), ("ArmourWave", WAVE), ("FTL_Charge", CHARGE), ("BayDoor_Open", DOOR)):
        for f in range(1, span + 1, 30):
            solo(moving, POSE, clip, f)
            for o in ship_parts:
                if not is_helper(o):
                    worst = min(worst, min((shield_gap(o.matrix_world @ v.co), o.name) for v in o.data.vertices))
    print("SHIELD CHECK smallest gap", round(worst[0], 2), "m at", worst[1], "PASS" if worst[0] > .3 else "FAIL")
    solo(moving, POSE, "none", 1)
    typical = sorted(shield_gap(o.matrix_world @ v.co) for o in ship_parts if o.name in ("RamAndShells", "SternShell", "CitadelHull") for v in o.data.vertices)
    print("SHIELD CHECK gap over the shells: median", round(typical[len(typical) // 2], 1), "largest", round(typical[-1], 1))
    report = {}
    for f in range(1, WAVE + 1, 12):
        solo(moving, POSE, "ArmourWave", f)
        mods = trees([o for o, _ in modules])
        hit = [p for p in clashes(mods, mods) if p[0] < p[1]] + clashes(mods, trees([o for o in ship_parts if o.name in ("LaunchBay", "RamAndShells", "SternShell", "BayDoor", "Fittings")]))
        if hit:
            report[f] = len(hit), hit[:4]
    print("ARMOUR CLASHES:", report or "none")
    report = {}
    for f in range(1, CHARGE + 1, 10):
        solo(moving, POSE, "FTL_Charge", f)
        hit = clashes(trees([o for o, *_ in rams]), trees([o for o, _ in coils] + [o for o in ship_parts if o.name in ("CitadelHull", "SternShell", "Fittings")]))
        if hit:
            report[f] = hit
    print("FTL RAM CLASHES:", report or "none")

# ---------------------------------------------------------------- renders
starfield()
sun = suns()
for name, cx, w, z0, z1, ym in ENGINES:
    lamp("EngineSpill_" + name, "POINT", 9000, (1, .25, .04), (cx, ym + 5, (z0 + z1) / 2), shadow_soft_size=3)
for i, (s, y) in enumerate(RAMS):
    lamp(f"DriveSpill_{i}", "POINT", 2500, (1, .25, .04), rake((s * 5.8, y, 23)), shadow_soft_size=1.5)
bay_lamps = [lamp(f"BayLamp_{x}", "POINT", 1500, (1, .72, .45), rake((x, bcy + 3, bz1 - .9)), shadow_soft_size=.8) for x in (5, 12.5)] + [lamp("RoomLamp", "POINT", 260, (1, .72, .45), rake((-.6, -1.2, -.8)), shadow_soft_size=.4)]
cam = camera_and_look()
FRONT_LIGHT = (-.25, .78, -.57)                                                # from the upper left of the hero view

SHOTS = [("1_hero", (124, -172, 66), (3, -2, 3), "ThrottleIdle", 1, FRONT_LIGHT),
         ("2_top", (0, 0, 215), None, "FTL_Charge", 1, (-.6, .35, -.72)),
         ("3_side", (212, 0, 14), (0, 0, 6), "ThrottleIdle", 1, (-.75, .42, -.55)),
         ("4_rear", (112, 172, 58), (0, 2, 4), ("ArmourWave", "Drive_Ignite"), 61, (-.8, -.35, -.5)),
         ("5_below", (137, -190, -93), (0, 0, 5), "ThrottleIdle", 1, (-.7, .45, .5)),
         ("6_craft", (17.0, -18.1, 6.0), (.5, .1, -.2), ("Gear_Deploy", "Hatch_Open", "Drive_Ignite"), 46, (-.6, .65, -.55)),
         ("7_launch", (62, -32, 12), (22, -1, -2.4), ("BayDoor_Open", "Gear_Deploy"), DOOR, (-.75, .30, -.6)),
         ("21_combat", (172, -232, 82), (6, -26, 5), ("ThrottleIdle",), 1, FRONT_LIGHT),
         ("x_bay", (34, -5, -1.2), (6, -.4, -3.6), "BayDoor_Open", DOOR, (-.75, .30, -.6)),
         ("x_lock", (27, -15, 20.5), (12.5, -8.8, 14.0), "Airlock_01_Open", 36, (-.75, .30, -.6)),
         ("x_keel", (70, -30, -78), (4, 6, -8), "ThrottleIdle", 1, (-.7, .45, .5)),
         ("x_bridge", (34, -78, 34), (0, -30, 17), "ThrottleIdle", 1, FRONT_LIGHT),          # check shots, only on request
         ("x_front", (0, -210, 12), (0, 0, 6), "ThrottleIdle", 1, FRONT_LIGHT),
         ("x_drive", (70, 8, 58), (0, 18, 20), "FTL_Charge", 110, FRONT_LIGHT),
         ("x_stern", (52, 96, 34), (4, 44, 4), "Drive_Ignite", BURN, (-.8, -.35, -.5))]
for ob in fx.values():
    ob.location = (0, 0, 200)
solo(moving, POSE, "ThrottleIdle", 1)
place(Vector((60, -20, 0)), 0)
aim(cam, SHOTS[0][1], SHOTS[0][2])
point_along(sun, FRONT_LIGHT)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "oathkeepers_anvil.blend"), compress=True)


def copy_fx(name, m, scale=(1, 1, 1), part=0):
    ob = sorted((c for c in fx[name].children if c.type == "MESH"), key=lambda c: c.name)[part].copy()
    ob.parent = None
    scene.collection.objects.link(ob)
    ob.matrix_world = m @ Matrix.Diagonal((*scale, 1))
    ob.hide_render = True
    return ob


at_marks = {o.name: o for o in root.children}
combat = [copy_fx("Beam", at_marks["Muzzle_01"].matrix_world, (1, 150, 1)), copy_fx("Beam", at_marks["Muzzle_02"].matrix_world, (1, 150, 1)),
          copy_fx("Torpedo", at_marks["Launcher_02"].matrix_world @ Matrix.Translation((0, -24, 0))),
          copy_fx("Torpedo", at_marks["Launcher_01"].matrix_world @ Matrix.Translation((0, -52, 0))), copy_fx("Shield", Matrix()), copy_fx("Shield", Matrix(), part=1)]
for ob in fx.values():
    for c in ob.children_recursive:
        c.hide_render = True
for name, loc, target, clip, f, light in SHOTS:
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    solo(moving, POSE, clip, f)
    alone = name == "6_craft"
    for ob in moving:
        mine = ob is craft or ob in craft.children_recursive
        ob.hide_render = is_helper(ob) or (mine != alone and name not in ("7_launch", "x_bay"))
    for ob in bay_lamps:
        ob.hide_render = alone
    for ob in combat:
        ob.hide_render = name != "21_combat"
    place(Vector((0, 0, 0)) if alone else REST if name == "x_bay" else REST.lerp(APPROACH, .78), 0 if alone else YAW)
    point_along(sun, light)
    aim(cam, loc, target or (0, 0, 0))
    if target is None:
        cam.rotation_euler = (0, 0, math.pi / 2)
    shoot(OUT, name)
solo(moving, POSE, "ThrottleIdle", 1)
print("SHIP dims", extent(ship_parts))
print("BUILD OK triangles: ship", tri_count(root), "craft", CRAFT_TRIS, "ship helpers", tri_count(root, True))
