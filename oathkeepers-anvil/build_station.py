"""Builds Common Hearth, the armoured shipyard where the Hearth-Oath Clans live and Oathkeeper's Anvil is built and mended.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_station.py
      optional, after `--`: --only 15_station_hero, --out DIR, --draft

Writes common_hearth.blend, .glb and renders 15 to 18. Needs oathkeepers_anvil.glb and first_spark.glb: clamps and service
masts are measured against the real ship. Metres, origin at the middle of the block, +Z up. Starships come in from +Y, bow to -Y,
between the jaws of either drydock (Dock_01 on +X, Dock_02 on -X). Small craft fly into the boathouse on the -Y face (Dock_03, Dock_04).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
MATS[EMBER] = MATS[CORE] = material("Hearth ember", (1.0, .085, .005), 0, .5, 1.6)
GLASS, ENERGY = bay_glass(), field_texture()
root = empty("CommonHearth", 20)
BERTH, PORT_X, PORT_Y, FOOT = 105.0, 22.25, -17.4, 2.76                        # ship centreline distance, the ship's collar, the craft's standing height
RIBS = (-52, -26, 0, 26, 52)


def bring(filename):
    """Imports a vehicle at rest and returns (its objects, its visible meshes)."""
    had = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, filename))
    new = [o for o in scene.objects if o not in had]
    for o in new:
        o.hide_render = is_helper(o)
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
    bpy.context.view_layer.update()
    return new, [o for o in new if o.type == "MESH" and not is_helper(o)]


ship, ship_mesh = bring("oathkeepers_anvil.glb")
ship_trees = trees(ship_mesh)


def reach(x, y, up):
    """Height of the ship's skin over (x, y), seen from below (up) or above."""
    d = Z if up else -Z
    hits = [h[0].z for _, t in ship_trees if (h := t.ray_cast(Vector((x, y, -200 if up else 200)), d))[0] is not None]
    return min(hits) if up else max(hits)


# ---------------------------------------------------------------- the block: foundry below, homes and barracks above
SECT = [(-66, 26, 34), (-52, 46, 62), (-24, 58, 72), (28, 58, 72), (52, 48, 62), (62, 40, 54)]


def plan(z, hx, hy):
    c = min(hx, hy) * .27
    return [Vector((x, y, z)) for x, y in ((-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c))]


def wall(side, tier):
    """Frame at the middle of one face of one tier, with that face's width and slope length."""
    (z0, x0, y0), (z1, x1, y1) = SECT[tier], SECT[tier + 1]
    k = 0 if side in "EW" else 1
    s = 1 if side in "EN" else -1
    out, h0, h1 = (X if k == 0 else Y) * s, (x0, y0)[k], (x1, y1)[k]
    up = (Z * (z1 - z0) + out * (h1 - h0)).normalized()
    across = Z.cross(out)
    w = 2 * min((y0, x0)[k] - .27 * min(x0, y0), (y1, x1)[k] - .27 * min(x1, y1))
    return frame(out * (h0 + h1) / 2 + Z * (z0 + z1) / 2, across.cross(up), up), w, math.hypot(z1 - z0, h1 - h0)


def lodging(bm, fr, u, v, count):
    """Armoured window band: thick shutter boxes round lit rooms."""
    plate(bm, fr, u, v, count * 2.3 + 2.4, 3.6, .95, SCORCH, .25)
    windows(bm, fr @ Matrix.Translation((0, 0, .95)), u, v, count, 2.3, 1.5, 1.0, .82)


bm = bmesh.new()
skin(bm, [plan(*s) for s in SECT], IRON)
for side in "EWNS":
    for tier in range(5):
        fr, w, h = wall(side, tier)
        plating(bm, fr, -w / 2 + 1.5, w / 2 - 1.5, -h / 2 + .8, h / 2 - .8, max(4, round(w / 13)), max(1, round(h / 8.5)), .5, .5)
    fr, w, h = wall(side, 2)
    for v in ((-15, 14, 21) if side in "EW" else (22,)):
        for u in ((-34, 34) if side in "EW" else (-24, 0, 24)):
            lodging(bm, fr, u, v, 9 if side in "EW" else 8)
    fr, w, h = wall(side, 3)
    for v in (-6, 1, 8):
        for u in ((-26, 0, 26) if side in "EW" else (-17, 17)):
            lodging(bm, fr, u, v, 8)
    fr, w, h = wall(side, 1)
    for u in (-.33, 0, .33):
        vent(bm, fr, u * w, 0, w * .22, 13, True)
for sx in (-1, 1):                                                             # corner buttresses run the height of the block, like the corners of an anvil
    for sy in (-1, 1):
        prof = []
        for z, hx, hy in SECT[1:5]:
            c = min(hx, hy) * .27
            mid = Vector((sx * (hx - c / 2), sy * (hy - c / 2), z))
            n, t = Vector((sx * 1, sy * 1, 0)).normalized(), Vector((-sy, sx, 0)).normalized()
            prof.append([mid + t * a + n * b for a, b in ((-6, -3), (6, -3), (4.2, 3.4), (-4.2, 3.4))])
        skin(bm, prof, SCORCH)
        for i in range(3):
            for q in (.25, .75):
                p = (prof[i][2] + prof[i][3]) / 2 * (1 - q) + (prof[i + 1][2] + prof[i + 1][3]) / 2 * q
                plate(bm, frame(p, Vector((sx, sy, 0)), Z), 0, 0, 5.4, 2.6, .8, OX if q < .5 else BRASS, .3)
hall = wall("N", 2)[0]                                                         # the casting hall, open to the yard: the hearth mark over live heat
plate(bm, hall, 0, -6, 62, 36, 1.0, SOOT, .2)
for i in range(9):
    plate(bm, hall, 0, -20.5 + i * 3.4, 52, .9 + .12 * (8 - i), 1.5, CORE, .2, base=.5)
for u in (-31, 31):
    plate(bm, hall, u, -6, 6, 42, 7, SCORCH, 1.6)
    plate(bm, hall, u, -6, 2.4, 34, 7.8, OX, .5, base=5)
for v in (-26, 14):
    plate(bm, hall, 0, v, 68, 5, 7, SCORCH, 1.6)
for i in range(7):
    plate(bm, hall, (i - 3) * 8, -6, 1.3, 36, 2.6, IRON, .4)
for u, v, w, h in ((0, -17, 30, 4.4), (-12.8, -4, 4.4, 26), (12.8, -4, 4.4, 26), (0, -2.5, 4.8, 17)):
    plate(bm, hall, u, v, w, h, 5.4, BRASS, .7, base=2.0)
# traffic control looks up the approach lane over the hall
block(bm, (-13, 13), (60, 79), (30, 39), SCORCH, 1.4, (2, 0, 2))
tc = frame((0, 79, 34), Y, Z)
windows(bm, tc, 0, .8, 9, 2.4, 1.9, 1.5, 1)
for x in (-9, 0, 9):
    rod(bm, (x, 70, 39), (x, 70, 47 + abs(x) * .3), .22, ASH, 8)
    turned(bm, frame((x, 70, 46), Z, Y), [(.9, 0), (.9, .5), (.4, .9)], BRASS, 10)
# reactor keel: the fire everything else is lit from
KEEL = frame((0, 0, -64), -Z, Y)
prof, cols = [(27, -3), (27, 3)], [SCORCH]
for i in range(6):
    r = 24 - i * 2.4
    z = 3 + i * 5.2
    prof += [(r - 2.6, z + .2), (r - 2.6, z + 1.9), (r, z + 2.1), (r - .8, z + 5.2)]
    cols += [SCORCH, CORE, IRON, IRON if i % 2 else SCORCH]
prof += [(9, 36), (6, 44)]
cols += [BRASS, OX]
turned(bm, KEEL, prof, cols, 16, caps=(IRON, IRON))
for a in range(8):
    d = Vector((math.cos(a * math.pi / 4 + .39), math.sin(a * math.pi / 4 + .39), 0))
    strut(bm, d * 30 + Z * -60, d * 13 + Z * -93, .9, 8)
for x, y, u in ((0, 0, -108),):
    shield_emitter(bm, frame((x, y, u), -Z, Y), 4)
for side in "EWNS":
    fr, w, h = wall(side, 4)
    for u in (-.3, .3):
        shield_emitter(bm, fr @ Matrix.Translation((u * w, 0, .4)), 2.4)
finish(bm, "FoundryBlock", root)

# twelve stacks, one for each hearth: finned radiators that carry the foundry's heat away
stacks = {}
for tall in (6, 8, 10):
    bm = bmesh.new()
    prof, cols = [(8.6, -3), (8.6, 2.2)], [SCORCH]
    for i in range(tall):
        z, r = 2.2 + i * 2.5, 7.4 - .16 * i
        prof += [(r - 1.5, z + .1), (r - 1.5, z + .95), (r, z + 1.05), (r - .1, z + 2.4)]
        cols += [IRON, CORE, IRON, IRON if i % 3 else SCORCH]
    z = 2.2 + tall * 2.5
    prof += [(6.8, z + .4), (6.4, z + 3.4), (4.8, z + 3.6), (4.6, z + 1.8)]
    cols += [IRON, BRASS, OX, SOOT]
    turned(bm, Matrix.Rotation(math.pi / 8, 4, "Z"), prof, cols, 8, caps=(IRON, CORE))
    ob = finish(bm, f"HearthStack_{tall}", root)
    stacks[tall] = ob.data
    bpy.data.objects.remove(ob)
n = 0
for j, y in enumerate((-39, -13, 13, 39)):
    for i, x in enumerate((-26, 0, 26)):
        n += 1
        ob = bpy.data.objects.new(f"HearthStack_{n:02d}", stacks[(10 if i == 1 else 8) if j in (1, 2) else (8 if i == 1 else 6)])
        scene.collection.objects.link(ob)
        ob.parent, ob.location = root, (x, y, 61.5)

# ---------------------------------------------------------------- the drydocks: five pairs of forge tongs to a side
TOP = [(40, 44), (40, 64), (82, 63), (138, 59), (153, 47), (153, 15), (147.5, 9), (142.5, 14), (142.5, 42), (138, 46.5)]
LOW = [(40, -29), (40, -51), (82, -50), (138, -46), (153, -36), (153, -17), (147.5, -11), (142.5, -16), (142.5, -27), (138, -30.5)]
bm = bmesh.new()
for poly, sgn in ((TOP, 1), (LOW, -1)):
    skin(bm, [[Vector((x, y, z)) for x, z in poly] for y in (-2.4, 2.4)], SCORCH)
    zc = 53.5 if sgn > 0 else -39.5
    for s in (-1, 1):
        f = frame((0, s * 2.4, 0), s * Y, Z)
        sg = 1 if (f.to_3x3() @ X).x > 0 else -1
        for i in range(6):                                                     # lightening pockets, crossed by braces
            x = 62 + i * 13.4
            plate(bm, f, sg * x, zc, 10.6, 9, .16, SOOT, .05)
            plate(bm, f, sg * x, zc, 13, 1.3, .55, IRON, .2, rot=.62 if i % 2 else -.62)
        plate(bm, f, sg * 147.8, 28 if sgn > 0 else -25, 5.4, 22 if sgn > 0 else 10, .5, OX, .2)
        for z in ((18, 24, 30, 36) if sgn > 0 else (-21, -25, -29)):
            turned(bm, f @ Matrix.Translation((sg * 147.8, z, .5)), [(1.0, -.1), (1.0, .3), (.6, .5)], BRASS, 8)
    f = frame((142.5, 0, 0), -X, Z)                                            # padded jaw face with a work light
    plate(bm, f, 0, 27 if sgn > 0 else -21.5, 3.4, 22 if sgn > 0 else 7, .7, OX, .3)
    plate(bm, f, 0, 40 if sgn > 0 else -26, 3.0, 1.0, .5, WINDOW, .1)
    f = frame((0, 0, 45.3 if sgn > 0 else -29.8), -sgn * Z, Y)
    sg = 1 if (f.to_3x3() @ X).x > 0 else -1
    for x in (84, 105, 126):
        plate(bm, f, sg * x, 0, 7, 1.2, .8, WINDOW, .1, base=-1.6)
ob = finish(bm, "Tongs", root)
tongs = ob.data
bpy.data.objects.remove(ob)
for s in (1, -1):
    for i, y in enumerate(RIBS):
        ob = bpy.data.objects.new(f"Tongs_{1 if s > 0 else 2}_{i + 1}", tongs)
        scene.collection.objects.link(ob)
        ob.parent, ob.location, ob.rotation_euler.z = root, (0, y, 0), 0 if s > 0 else math.pi

moving, gangways = [], []
CONTACT = {}
for s in (1, -1):
    nn = 1 if s > 0 else 2
    bm = bmesh.new()
    for x, z, w, h in ((100, 60.5, 5, 4), (150, 40, 4, 4), (150, -26, 4, 4), (100, -47.5, 5, 4)):           # long beams tie the tongs together
        block(bm, (s * (x - w / 2), s * (x + w / 2)), (-60, 60), (z - h / 2, z + h / 2), IRON, .5)
    for x in (72, 139):                                                        # crane rails
        block(bm, (s * (x - .9), s * (x + .9)), (-58, 58), (44.2, 46.6), ASH, .2)
    for a, b in zip(RIBS, RIBS[1:]):                                           # cross bracing, top and bottom
        for z in (60, -47.5):
            strut(bm, (s * 78, a, z), (s * 122, b, z), .8, 8)
            strut(bm, (s * 122, a, z), (s * 78, b, z), .8, 8)
    for y in range(-56, 57, 8):                                                # lane lights: red to a ship's port, green to starboard
        for x, z, inward in ((151, 12.4 + 25, -1), (151, -23.6, -1)):
            running_light(bm, frame((s * 148, y, z), -s * X, Z), 0, 0, RED if s > 0 else GREEN)
    for y in (-60, 60):
        for x, z in ((100, 60.5), (150, 40), (150, -26), (100, -47.5)):
            plate(bm, frame((s * x, y, z), (0, y, 0), Z), 0, 0, 3.0, 2.4, .6, WINDOW if y > 0 else BRASS, .3)
    block(bm, (s * 57, s * 67.5), (PORT_Y - 4, PORT_Y + 4), (-4.2, 4.2), SCORCH, 1.2)                      # gangway house
    for y in (-3.2, 3.2):
        strut(bm, (s * 57, PORT_Y + y, -14), (s * 66, PORT_Y + y, -3.6), .5, 8)
    turned(bm, frame((s * 67, PORT_Y, 0), s * X, Z), [(3.1, -1), (3.1, 1.2), (2.2, 1.2), (2.2, .2)], [OX, BRASS, SOOT], 20)
    lodging(bm, frame((s * 62.2, PORT_Y - 4, 0), -Y, Z), 0, 0, 2)
    lodging(bm, frame((s * 62.2, PORT_Y + 4, 0), Y, Z), 0, 0, 2)
    for y in (-26, 26):                                                        # clamp wells and mast collars
        for x in (-1, 1):
            turned(bm, frame((s * BERTH + x * 7, y, -31), Z, Y), [(2.7, -21), (2.7, 1.6), (1.9, 1.6)], [IRON, OX], 12)
        turned(bm, frame((s * BERTH, y, 45), Z, Y), [(2.6, -1.4), (2.6, 20), (1.6, 20)], [IRON, BRASS], 12)
    finish(bm, f"Drydock_{nn}", root)

    bm = bmesh.new()                                                           # telescoping gangway: origin at the mating face
    m = frame((0, 0, 0), s * X, Z)
    docking_port(bm, m @ Matrix.Translation((0, 0, -15.9)), 15.9 - COLLAR, 1.75)
    for q in range(5):
        for a in (0, math.pi):
            f = m @ Matrix.Translation((0, 0, -3.2 - q * 2.3)) @ Matrix.Rotation(a, 4, "Z")
            plate(bm, frame(f @ Vector((1.44, 0, 0)), f.to_3x3() @ X, Z), 0, 0, 1.3, .7, .16, WINDOW, .04)
    gang = finish(bm, f"Gangway_{nn:02d}", root)
    out_, in_ = Vector((s * (BERTH - PORT_X), PORT_Y, 0)), Vector((s * 69.2, PORT_Y, 0))
    gang.location = in_
    key(gang, "location", ((1, in_), (8, in_), (81, out_), (91, out_)))
    to_track(gang, f"Berth_{nn:02d}_Gangway")
    empty(f"Port_{nn:02d}", 3, gang, (0, 0, 0), (0, 0, math.radians(90 * s)))
    helper_box(f"Collision_Gangway_{nn:02d}", (0, -s * 15.5), (-1.7, 1.7), (-1.7, 1.7), gang)
    moving.append(gang)
    gangways.append(gang)

    for i, (x, y) in enumerate(((-7, -26), (7, -26), (-7, 26), (7, 26))):      # clamps rise to the hull that is really there
        z1 = min(reach(x + a, y + b, True) for a in (-1.5, 0, 1.5) for b in (-1.5, 0, 1.5))
        CONTACT[(nn, "clamp", i)] = z1
        bm = bmesh.new()
        L = z1 + 28.4 + 5
        turned(bm, frame((0, 0, 0), -Z, Y), [(1.3, .6), (1.3, L)], ASH, 12)
        for q in range(3):
            turned(bm, frame((0, 0, -3 - q * 3.2), -Z, Y), [(1.7, 0), (1.7, .7)], BRASS, 12)
        block(bm, (-2.1, 2.1), (-2.1, 2.1), (-1.5, -.35), OX, .2)
        block(bm, (-1.8, 1.8), (-1.8, 1.8), (-.5, 0), SOOT, .12)
        ob = finish(bm, f"Clamp_{nn}_{i + 1}", root)
        lo, hi = Vector((s * BERTH + x, y, -28.4)), Vector((s * BERTH + x, y, z1 - .02))
        ob.location = lo
        key(ob, "location", ((1, lo), (1 + i * 4, lo), (55 + i * 4, hi), (76, hi)))
        to_track(ob, f"Berth_{nn:02d}_Clamps")
        helper_box(f"Collision_Clamp_{nn}_{i + 1}", (-2.1, 2.1), (-2.1, 2.1), (-L, 0), ob)
        moving.append(ob)
    for i, y in enumerate((-26, 26)):                                          # service masts: fuel, air, power and a caged platform
        z1 = max(reach(a, y + b, False) for a in (-3, -1.5, 0, 1.5, 3) for b in (-3, 0, 3)) + .9
        CONTACT[(nn, "mast", i)] = z1
        bm = bmesh.new()
        L = 42 - z1 + 24
        turned(bm, frame((0, 0, 1), Z, Y), [(1.15, 0), (1.15, L)], ASH, 12)
        block(bm, (-3, 3), (-2.4, 2.4), (.5, 1.2), SCORCH, .15)
        for x in (-2.8, 2.8):
            for q in (-2.2, 2.2):
                rod(bm, (x, q, 1.1), (x, q, 2.4), .08, BRASS, 6)
            rod(bm, (x, -2.2, 2.4), (x, 2.2, 2.4), .08, BRASS, 6)
        for q in (-2.2, 2.2):
            rod(bm, (-2.8, q, 2.4), (2.8, q, 2.4), .08, BRASS, 6)
        for k, mt in enumerate((OX, SOOT, BRASS)):
            turned(bm, frame(((k - 1) * 1.8, 0, .6), -Z, Y), [(.42, 0), (.42, .3), (.28, .5)], mt, 10)
            rod(bm, ((k - 1) * 1.8, 1.4, 1), ((k - 1) * .5, 1.35, 12), .18, mt, 6)
        ob = finish(bm, f"ServiceMast_{nn}_{i + 1}", root)
        hi, lo = Vector((s * BERTH, y, 41.8)), Vector((s * BERTH, y, z1))
        ob.location = hi
        key(ob, "location", ((1, hi), (1 + i * 8, hi), (68 + i * 8, lo), (91, lo)))
        to_track(ob, f"Berth_{nn:02d}_Service")
        helper_box(f"Collision_ServiceMast_{nn}_{i + 1}", (-3, 3), (-2.4, 2.4), (0, 4), ob)
        moving.append(ob)

    bm = bmesh.new()                                                           # gantry crane, hook stowed high
    for q in (-1.6, 1.6):
        block(bm, (-34.2, 34.2), (q - .55, q + .55), (-1.2, .9), OX, .2)
    for x in (-33.5, 33.5):
        block(bm, (x - 1.4, x + 1.4), (-3.2, 3.2), (-.4, 1.3), ASH, .2)
    block(bm, (8, 14), (-2.9, 2.9), (-1.0, 1.35), SCORCH, .3)
    windows(bm, frame((11, -2.9, 0), -Y, Z), 0, .1, 3, 1.6, 1.1, .8, 1)
    crane = finish(bm, f"Crane_{nn}", root)
    a, b = Vector((s * 105.5, -17 * s, 43)), Vector((s * 105.5, 17 * s, 43))
    crane.location = a
    key(crane, "location", ((1, a), (31, a), (141, b), (181, b), (291, a), (301, a)))
    to_track(crane, "YardIdle")
    moving.append(crane)

# ---------------------------------------------------------------- the boathouse: two furnished bays on the -Y face, mouth toward -Y
HW, HH, DEEP, BX, BY, BZ = 7.5, 8.2, 18.0, 11.5, -91.0, -14.0
bm = bmesh.new()
FL, BK, CL = frame((0, 0, 0), Z, Y), frame((0, DEEP, 0), -Y, Z), frame((0, 0, HH), -Z, Y)
for i in range(7):
    block(bm, (-HW, HW), (.7 + i * 2.47, .7 + (i + 1) * 2.47 - .06), (-.4, 0), SCORCH if i % 2 else IRON, 0)
for q in (-1, 1):                                                              # lead-in lines, deck lamps and the landing square
    plate(bm, FL, q * 3.9, 7.4, .28, 11, .02, OX, .005, base=-.05)
    for i in range(7):
        plate(bm, FL, q * 4.7, 2 + i * 1.75, .18, .5, .05, WINDOW, .01, base=-.05)
for y in (4.6, 11.6):
    plate(bm, FL, 0, y, 5.2, .28, .02, OX, .005, base=-.05)
hatch(bm, BK, -5.4, 1.32)
hatch(bm, BK, 5.4, 1.32)
plate(bm, BK, 0, 2.0, 7.6, 3.6, .3, SCORCH, .1)
plate(bm, BK, 0, 2.2, .3, 3.2, .4, WINDOW, .03)
block(bm, (-HW, HW), (14.3, DEEP), (4.15, 4.45), ASH, .04)                       # control room floor, glazed front, consoles
G = frame((0, 14.4, 0), -Y, Z)
for u in (-7.2, -3.6, 0, 3.6, 7.2):
    plate(bm, G, u, 6.2, .34, 3.6, .30, SCORCH, .08, base=-.2)
for v, h in ((4.6, .7), (7.75, .8)):
    plate(bm, G, 0, v, 15, h, .34, OX, .08, base=-.2)
for u in (-5.4, -1.8, 1.8, 5.4):
    plate(bm, G, u, 6.2, 3.3, 2.6, .0, GLASS, .01, base=-.06)
    block(bm, (u - 1.2, u + 1.2), (15.0, 15.8), (4.45, 5.35), SCORCH, .08)
    plate(bm, frame((u, 15.4, 5.35), Z, Y), 0, 0, 1.9, .5, .06, CORE, .01, base=-.05)
    plate(bm, BK, u, 6.4, 2.3, 1.0, .12, CORE if u < 0 else WINDOW, .03)
plate(bm, CL, 0, 16.2, 12, .4, .1, WINDOW, .02)
for v in range(9):                                                             # ladder up to it
    rod(bm, (-HW + .35, 13.2, .5 + v * .44), (-HW + .35, 14.0, .5 + v * .44), .045, BRASS, 6)
for s in (-1, 1):
    f = frame((s * HW, 0, 0), -s * X, Z)
    sg = 1 if (f.to_3x3() @ X).y > 0 else -1
    for y in (3.2, 6.6, 10, 13.6):
        plate(bm, f, sg * y, 4, .45, 8, .35, SCORCH, .1)
    for y in (4.9, 8.3, 11.8):
        plate(bm, f, sg * y, 5.6, 2.3, .30, .14, WINDOW, .03)
        plate(bm, f, sg * y, 2.7, 2.4, 3.2, .12, IRON, .05)
    block(bm, (s * 5.7, s * 6.1), (1.4, 14.2), (7.3, 7.7), ASH, .05)              # crane rail
for i, (y, w, h, mt, z) in enumerate(((11.5, 1.7, 1.5, OX, 0), (9.5, 1.7, 1.3, SCORCH, 0), (11.4, 1.4, 1.1, IRON, 1.5), (7.4, 1.6, 1.6, SCORCH, 0))):
    block(bm, (HW - 1.6, HW - .4), (y - w / 2, y + w / 2), (z, z + h), mt, .08)
    for q in (-.3, .3):
        block(bm, (HW - 1.65, HW - .38), (y + q * w - .06, y + q * w + .06), (z, z + h + .04), BRASS, 0)
for i in range(4):
    turned(bm, frame((-HW + .75, 5 + i * .8, 0), Z, Y), [(.3, 0), (.3, 1.7), (.12, 2), (.12, 2.2)], [OX if i % 2 else BRASS, ASH, BRASS], 10)
block(bm, (-HW + .4, -HW + 1.4), (8.6, 12.4), (.85, 1.0), ASH, .03)
for y in (9.1, 11.9):
    block(bm, (-HW + .45, -HW + 1.3), (y - .4, y + .4), (0, .86), OX, .05)
block(bm, (-6.1, 6.1), (13.5, 14.1), (6.95, 7.45), OX, .08)                       # bridge crane parked over the back of the bay
block(bm, (4.2, 5.4), (13.4, 14.1), (6.4, 7.0), SCORCH, .1)
for s in (-1, 1):                                                              # emitter frame for the force field
    block(bm, (s * (HW - .34), s * HW), (1.0, 1.7), (0, HH), SCORCH, .05)
    block(bm, (s * (HW - .40), s * HW), (1.25, 1.45), (.3, HH - .3), CORE, 0)
block(bm, (-HW, HW), (1.0, 1.7), (HH - .34, HH), SCORCH, .05)
block(bm, (-HW + .4, HW - .4), (1.25, 1.45), (HH - .40, HH - .1), CORE, 0)
plate(bm, FL, 0, 1.35, 14.2, .2, .03, CORE, .005, base=-.05)
inside = finish(bm, "SmallBay_01", root)
for i, s in enumerate((-1, 1)):
    ob = inside if i == 0 else bpy.data.objects.new("SmallBay_02", inside.data)
    if i:
        scene.collection.objects.link(ob)
    ob.parent, ob.location = root, (s * BX, BY, BZ)
    bay_field(f"BayField_{i + 1:02d}", [Vector((s * BX + x, BY + 1.35, BZ + z)) for x, z in ((-HW + .36, .04), (HW - .36, .04), (HW - .36, HH - .36), (-HW + .36, HH - .36))], root, ENERGY)
bm = bmesh.new()                                                               # the thick shell round both bays
x1 = BX + HW + 4
block(bm, (-x1, x1), (BY, -70), (BZ - 6, BZ - .4), SCORCH, 1.0)
block(bm, (-x1, x1), (BY + 1.2, -70), (BZ + HH, BZ + 19), SCORCH, 1.6)
block(bm, (-x1 + 2, x1 - 2), (BY + DEEP, -70), (BZ - 1, BZ + HH + 1), IRON, 0)
for a, b in ((-x1, -BX - HW), (-BX + HW, BX - HW), (BX + HW, x1)):
    block(bm, (a, b), (BY, -70), (BZ - 1, BZ + HH + .5), SCORCH, 0)
for a, b in ((-x1, -BX - HW - .25), (-BX + HW + .25, BX - HW - .25), (BX + HW + .25, x1)):        # door guides
    block(bm, (a, b), (BY - 1.1, BY + 1.4), (BZ - 4.5, BZ + 18), IRON, 1.0, (.5, .7, 0))
F = frame((0, BY - 1.1, BZ), -Y, Z)
sg = 1 if (F.to_3x3() @ X).x > 0 else -1
for x in (0, -BX - HW - 2.1, BX + HW + 2.1):
    for v in (1, 4, 7, 10, 13):
        plate(bm, F, sg * x, v, 2.4, 1.8, .4, OX if v % 2 else BRASS, .15)
    plate(bm, F, sg * x, 15.8, 1.6, 1.0, .5, WINDOW, .1)
F = frame((0, BY, BZ), -Y, Z)
for s in (-1, 1):
    for i in range(7):
        plate(bm, F, s * BX + (i - 3) * 2.05, -2.6, 1.5, 1.8, .4, OX if i % 2 else SCORCH, .12)
finish(bm, "Boathouse", root)
doors = []
for i, s in enumerate((-1, 1)):                                                # rising slab doors
    bm = bmesh.new()
    f = frame((0, 0, 0), -Y, Z)
    plate(bm, f, 0, 0, 15.3, HH + .2, .35, IRON, .06, base=-.25)
    for v in (-3.6, 3.6):
        plate(bm, f, 0, v, 15.2, 1.0, .64, SCORCH, .15, base=0)
    for q in (-1, 1):                                                          # broad chevrons carry a blow out to the frame
        plate(bm, f, q * 7.0, 0, 1.2, HH, .64, SCORCH, .15, base=0)
        plate(bm, f, q * 3.3, .55, 7.6, 1.5, .58, OX, .2, base=0, rot=-q * .42)
        plate(bm, f, q * 3.3, -1.55, 7.2, .7, .50, SCORCH, .15, base=0, rot=-q * .42)
    plate(bm, f, 0, 1.6, 2.2, 2.2, .72, BRASS, .3, base=0, rot=math.pi / 4)
    ob = finish(bm, f"BayDoor_{i + 1:02d}", root)
    a = Vector((s * BX, BY + .3, BZ + HH / 2))
    ob.location = a
    key(ob, "location", ((1, a), (61, a + Vector((0, 0, HH + .3)))))
    to_track(ob, f"Bay_{i + 1:02d}_Door")
    helper_box(f"Collision_BayDoor_{i + 1:02d}", (-7.6, 7.6), (-.6, .25), (-HH / 2, HH / 2), ob)
    doors.append(ob)
    moving.append(ob)

# spare armour, stacked where a ship can be re-plated in a day: one colour pattern to a hearth
bm = bmesh.new()
for x in (-3, 3):
    for y in (-3, 3):
        block(bm, (x - .25, x + .25), (y - .25, y + .25), (0, 6.6), ASH, .05)
for k in range(5):
    block(bm, (-2.6, 2.6), (-2.6, 2.6), (.4 + k * 1.2, 1.2 + k * 1.2), (IRON, OX, SCORCH, IRON, OX)[k], .2)
    for q in (-1, 1):
        block(bm, (-2.75, 2.75), (q * 1.5 - .3, q * 1.5 + .3), (.32 + k * 1.2, .52 + k * 1.2), BRASS, 0)
ob = finish(bm, "ArmourStack", root)
pile = ob.data
bpy.data.objects.remove(ob)
bm = bmesh.new()
for s in (-1, 1):                                                              # storage shelves either side of the casting hall
    block(bm, (s * 41, s * 57), (62, 88), (-27, -24), SCORCH, .6)
    for x in (43, 55):
        strut(bm, (s * x, 86, -26), (s * (x - 4), 66, -40), .7, 8)
finish(bm, "ArmourShelves", root)
spots = [(-20, -80, BZ + 19), (-10, -80, BZ + 19), (0, -80, BZ + 19), (10, -80, BZ + 19), (20, -80, BZ + 19)] + [(s * x, y, -24) for s in (-1, 1) for x, y in ((45, 75), (53, 75), (45, 83), (53, 83))]
for i, p in enumerate(spots):
    ob = bpy.data.objects.new(f"ArmourStack_{i + 1:02d}", pile)
    scene.collection.objects.link(ob)
    ob.parent, ob.location, ob.rotation_euler.z = root, p, math.pi / 2 * (i % 2)

# defence turrets at the shoulders, station-keeping thrusters, two spare collars
bm = bmesh.new()
turned(bm, Matrix(), [(5, -2), (5, 1), (4, 1.6)], [IRON, BRASS], 16)
block(bm, (-3.6, 3.6), (-4.4, 4), (1.4, 4.6), SCORCH, .7, (.6, .8, .3))
for x in (-1.5, 1.5):
    turned(bm, frame((x, -3.5, 3.1), -Y, Z), [(.9, 0), (.9, 4), (.55, 4.2), (.55, 11), (.8, 11.2), (.8, 12.4), (.4, 12.4), (.4, 11.6)], [IRON, IRON, ASH, ASH, OX, SOOT, SOOT], 10)
plate(bm, frame((0, 0, 4.4), Z, Y), 0, 0, 3, 3, .6, OX, .2)
ob = finish(bm, "Turret", root)
gun = ob.data
bpy.data.objects.remove(ob)
muzzles = []
for i, (sx, sy) in enumerate(((1, -1), (-1, -1), (1, 1), (-1, 1))):
    ob = bpy.data.objects.new(f"Turret_{i + 1:02d}", gun)
    scene.collection.objects.link(ob)
    ob.parent, ob.location, ob.rotation_euler.z = root, (sx * 33, sy * 47.5, 62.5), 0 if sy < 0 else math.pi
    muzzles.append((Vector((sx * 33, sy * 63.6, 65.6)), Vector((0, sy, 0))))
nozzle_empties("Muzzle", muzzles, root, 4)
bm, jets = bmesh.new(), []
for side in "NS":
    fr, w, h = wall(side, 0)
    for u in (-14, 14):
        rcs(bm, fr @ Matrix.Translation((u, 0, .4)), 0, 0, 2.2, jets)
    fr, w, h = wall(side, 4)
    rcs(bm, fr @ Matrix.Translation((0, 0, .4)), 0, 0, 2.0, jets)
for side in "EW":
    fr, w, h = wall(side, 0)
    for u in (-20, 20):
        rcs(bm, fr @ Matrix.Translation((u, 0, .4)), 0, 0, 2.2, jets)
for i, x in enumerate((-37, 37)):
    docking_port(bm, frame((x, -72, 6), -Y, Z), 5, 2.4)
    empty(f"Port_{i + 3:02d}", 3, root, (x, -77 - COLLAR, 6))
finish(bm, "ThrustersAndCollars", root)
nozzle_empties("RCS", jets, root, 3)

# ---------------------------------------------------------------- docking data, collisions, export
for nn, s in ((1, 1), (2, -1)):
    dock_empties(nn, (s * BERTH, 0, 0), (s * BERTH, 140, 0), (s * BERTH, 300, 0), 0, root)
    helper_box(f"Trigger_{nn:02d}", (s * 72, s * 140), (-66, 66), (-27, 41), root)
for nn, s in ((3, -1), (4, 1)):
    dock_empties(nn, (s * BX, BY + 7.6, BZ + FOOT + .02), (s * BX, BY - 14, BZ + 4.0), (s * BX, BY - 60, BZ + 4.0), math.pi, root)
    helper_box(f"Trigger_{nn:02d}", (s * BX - 6, s * BX + 6), (BY + 1.8, BY + 14), (BZ, BZ + 7), root)
for i in range(5):
    helper_hull(f"Collision_Block_{i + 1}", [plan(*SECT[i]), plan(*SECT[i + 1])], root)
helper_hull("Collision_Keel", [[Vector((r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4), z)) for a in range(8)] for r, z in ((27, -62), (8, -108))], root)
helper_box("Collision_Stacks", (-34, 34), (-47, 47), (62, 92), root)
helper_box("Collision_Hall", (-35, 35), (72, 80), (-31, 19), root)
for s in (1, -1):
    k = 1 if s > 0 else 2
    for i, y in enumerate(RIBS):
        for tag, pts in (("Top", ((40, 44), (40, 64), (138, 60), (142, 45.5))), ("TopJaw", ((142, 12), (142, 59), (153, 47), (153, 12))), ("Low", ((40, -29), (40, -51), (138, -46), (142, -30))), ("LowJaw", ((142, -14), (142, -46), (153, -36), (153, -14)))):
            helper_hull(f"Collision_{tag}_{k}_{i + 1}", [[Vector((s * x, y + d, z)) for x, z in pts] for d in (-2.5, 2.5)], root)
    helper_box(f"Collision_GangwayHouse_{k}", (s * 57, s * 68.3), (PORT_Y - 4, PORT_Y + 4), (-4.2, 4.2), root)
    for tag, x, z in (("A", 100, 60.5), ("B", 150, 40), ("C", 150, -26), ("D", 100, -47.5)):
        helper_box(f"Collision_Beam{tag}_{k}", (s * (x - 2.5), s * (x + 2.5)), (-60, 60), (z - 2, z + 2), root)
helper_box("Collision_BoathouseFloor", (-x1, x1), (BY, -70), (BZ - 6, BZ), root)
helper_box("Collision_BoathouseRoof", (-x1, x1), (BY, -70), (BZ + HH, BZ + 19), root)
helper_box("Collision_BoathouseBack", (-x1, x1), (BY + DEEP, -70), (BZ, BZ + HH), root)
for i, (a, b) in enumerate(((-x1, -BX - HW), (-BX + HW, BX - HW), (BX + HW, x1))):
    helper_box(f"Collision_BoathouseWall_{i + 1}", (a, b), (BY - 1.1, -70), (BZ, BZ + HH), root)
mine = [root, *root.children_recursive]
unwrap([o for o in mine if o.type == "MESH"])
export(root, "common_hearth.glb")
bpy.context.view_layer.update()
REST = {ob: (ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy()) for ob in moving}
solo(moving, REST, "none", 1)
shown = [o for o in mine if o.type == "MESH" and not is_helper(o)]
print("BUILD OK triangles", tri_count(root), "helpers", tri_count(root, True), "materials", len({m.name for o in shown for m in o.data.materials}))
co = [o.matrix_world @ Vector(c) for o in shown for c in o.bound_box]
print("BUILD DIMS", [(round(min(p[i] for p in co), 1), round(max(p[i] for p in co), 1)) for i in range(3)])

# ---------------------------------------------------------------- checks against the real ship and craft
print("CONTACT CHECK clamp and mast heights", {f"{k[1]}{k[2] + 1}": round(v, 2) for k, v in CONTACT.items() if k[0] == 1})
pts = [o.matrix_world @ v.co for o in ship_mesh for v in o.data.vertices][::3]


def gap(points, solids):
    """Smallest distance from the points to any of the solids, looking no further than 14 m."""
    best = (14.0, "nothing")
    for n, t in solids:
        for p in points:
            h = t.find_nearest(p, best[0])
            if h[0] is not None and h[3] < best[0]:
                best = (h[3], n)
    return best


for s in (1, -1):
    near = trees([o for o in shown if not o.name.startswith(("HearthStack", "SmallBay", "BayField", "BayDoor", "Boathouse", "ArmourStack", "Turret"))])
    d, who = gap([p + Vector((s * BERTH, 0, 0)) for p in pts], near)
    print(f"CLEARANCE CHECK berth {1 if s > 0 else 2} open: nearest part {who} at {d:.2f} m", "PASS" if d >= 10 else "FAIL")
    lane = helper_box("tmp", (s * (BERTH - 25.5), s * (BERTH + 25.5)), (-61, 320), (-17.4, 31.4), None)
    bpy.context.view_layer.update()
    print("LANE CHECK", clashes(trees([lane]), near) or "clear")
    bpy.data.objects.remove(lane)
for nn, s in ((1, 1), (2, -1)):                                                # everything extended: only the clamps, collars and masts may come near
    solo(moving, REST, (f"Berth_{nn:02d}_Clamps", f"Berth_{nn:02d}_Gangway", f"Berth_{nn:02d}_Service"), 91)
    tip = gangways[nn - 1].matrix_world.translation
    want = Vector((s * (BERTH - PORT_X), PORT_Y, 0))
    print(f"GANGWAY CHECK berth {nn} collar offset {(tip - want).length * 1000:.1f} mm")
    parts = trees([o for o in moving if o.name.startswith(("Clamp", "ServiceMast", "Gangway"))])
    shift = Matrix.Translation((s * BERTH, 0, 0))
    hull = [(o.name, BVHTree.FromPolygons([shift @ o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])) for o in ship_mesh]
    print("DOCKED CLASH CHECK", clashes(parts, hull) or "none")
solo(moving, REST, "none", 1)
craft, craft_mesh = bring("first_spark.glb")
top = next(o for o in craft if o.parent is None)
spin = Matrix.Rotation(math.pi, 4, "Z")
solo(moving, REST, ("Bay_01_Door", "Bay_02_Door"), 61)
for nn, s in ((3, -1), (4, 1)):
    m = Matrix.Translation((s * BX, BY + 7.6, BZ + FOOT + .02)) @ spin
    cp = [p for o in craft_mesh for v in o.data.vertices if (p := m @ o.matrix_world @ v.co).z > BZ + 1.7]                       # above the landing gear, so the floor is not the nearest thing
    d, who = gap(cp, trees([o for o in shown if o.name.startswith(("SmallBay", "Boathouse", "BayDoor"))]))
    print(f"BAY CHECK dock {nn} nearest {who} {d:.2f} m", "PASS" if d >= 1.5 else "FAIL", "craft y", round(min(p.y for p in cp) - BY, 1), round(max(p.y for p in cp) - BY, 1), "top", round(max(p.z for p in cp) - BZ, 1))
control_check(jets, "Common Hearth")

# ---------------------------------------------------------------- pictures
solo(moving, REST, "none", 1)
starfield()
sun = suns()
cam = camera_and_look()
cam.data.clip_start, cam.data.clip_end = 1, 8000
ship_top = next(o for o in ship if o.parent is None)


def twin(objects, name):
    """A second vehicle sharing every mesh with the first."""
    link = {}
    for o in objects:
        link[o] = o.copy()
        link[o].animation_data_clear()
        scene.collection.objects.link(link[o])
        link[o].hide_render = o.hide_render
    for o, c in link.items():
        c.parent = link.get(o.parent)
    return link[next(o for o in objects if o.parent is None)], list(link.values())


ship_two, ship_b = twin(ship, "two")
craft_two, craft_b = twin(craft, "two")
base_ship, base_craft = ship_top.matrix_world.copy(), top.matrix_world.copy()
ship_top.matrix_world = Matrix.Translation((BERTH, 0, 0)) @ base_ship
ship_two.matrix_world = Matrix.Translation((-BERTH, 0, 0)) @ base_ship
top.matrix_world = Matrix.Translation((-BX, BY + 7.6, BZ + FOOT + .02)) @ spin @ base_craft
craft_two.matrix_world = Matrix.Translation((BX, BY + 7.6, BZ + FOOT + .02)) @ spin @ base_craft
for s in (-1, 1):
    lamp("BayLamp", "POINT", 2600, (1, .72, .45), (s * BX, BY + 8, BZ + 7.4), shadow_soft_size=.8)
    lamp("RoomLamp", "POINT", 260, (1, .72, .45), (s * BX, BY + 16.4, BZ + 7.2), shadow_soft_size=.5)
    for y in (-39, 0, 39):                                                     # yard floodlights
        lamp("Flood", "SPOT", 260000, (1, .80, .58), (s * 141, y, 40), (-s * 1, 0, -.75), spot_size=1.9, shadow_soft_size=2)
        lamp("FloodLow", "SPOT", 120000, (1, .70, .45), (s * 72, y, -28), (s * .7, 0, .8), spot_size=1.9, shadow_soft_size=2)
lamp("HallGlow", "AREA", 90000, (1, .30, .08), (0, 90, -6), (0, -1, 0), size=40)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "common_hearth.blend"), compress=True)
ALL = ("Berth_01_Clamps", "Berth_01_Gangway", "Berth_01_Service", "Berth_02_Clamps", "Berth_02_Gangway", "Berth_02_Service", "Bay_01_Door", "Bay_02_Door")
for name, loc, target, lens, ships, clips, f, key_dir in (
        ("15_station_hero", (330, 360, 150), (4, 0, -6), 44, False, "none", 1, (-.62, -.55, -.56)),
        ("16_station_top", (0, .5, 640), (0, 0, 0), 60, False, "none", 1, (-.45, -.35, -.82)),
        ("17_station_docked", (-235, 330, 120), (6, 0, -8), 38, True, ALL, 91, (-.35, -.72, -.60)),
        ("18_station_berth", (128, 158, 26), (97, -10, 4), 30, True, ALL, 91, (-.35, -.72, -.60)),
        ("x_bays", (24, -128, -2), (-1, -84, -8), 34, True, ALL, 61, (-.45, .70, -.55)),
        ("x_front", (-250, -330, 60), (0, 0, -8), 42, True, ALL, 91, (.40, .72, -.56)),
        ("x_gang", (70, 40, 14), (84, -17, 0), 28, True, ALL, 91, (-.35, -.72, -.60)),
        ("x_gang2", (-70, 40, 14), (-84, -17, 0), 28, True, ALL, 91, (.35, -.72, -.60))):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    solo(moving, REST, clips, f)
    for o in ship + ship_b + craft + craft_b:
        o.hide_render = is_helper(o) or not ships
    point_along(sun, key_dir)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
