"""Builds Ample Provision, the nursery yard: it raises the Kesh, builds their ships, and sends both out together.

Run:  python ..\\tools\\run_blender.py build_station.py   optional: --only 15_station_hero (or none)  --out DIR  --draft
Writes ample_provision.blend, .glb and renders 15 to 18. Needs foregone_conclusion.glb and settled_matter.glb: cradles and
gangways are measured against the real ship. Metres, +Z up. Four cradles hold a whole pack (Dock_01 and 02 on +X, upper and
lower; Dock_03 and 04 on -X). Ships come in from +Y and leave by -Y: nothing here ever turns round. Craft use the bays on the
-Y face (Dock_05) and the +Y face (Dock_06).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
GLASS, ENERGY = bay_glass(), field_texture()
root = empty("AmpleProvision", 20)
BX, LEVELS = 58.0, (14.0, -36.0)                                               # berth centreline, heights of the two cradles
BERTHS = [(1, 1, LEVELS[0]), (2, 1, LEVELS[1]), (3, -1, LEVELS[0]), (4, -1, LEVELS[1])]
HX, HY_ = 14.0, 30.0                                                           # half sizes of the pylon
CRAFT_REST = 1.95                                                               # the craft's origin above the deck, feet down


def bring(filename):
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


ship, ship_mesh = bring("foregone_conclusion.glb")
ship_trees = trees(ship_mesh)


def reach(x, y, up):
    d = Z if up else -Z
    hits = [h[0].z for _, t in ship_trees if (h := t.ray_cast(Vector((x, y, -200 if up else 200)), d))[0] is not None]
    return min(hits) if up else max(hits)


# ---------------------------------------------------------------- the pylon: kilns, slips and barracks, stacked
PYL = [(-90, 7, 14), (-76, HX, HY_), (38, HX, HY_), (47, 20, 25)]


def plan(z, hx, hy, c=None):
    c = c or min(hx, hy) * .42
    return [Vector((x, y, z)) for x, y in ((-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c))]


BAY_Z, BHW, BHH, BDEEP = -12.0, 7.6, 8.0, 17.0                                 # craft bay floor and half width, height, depth
bm = bmesh.new()
skin(bm, [plan(*s) for s in PYL], GRAPH)
pyl = finish(bm, "Pylon", root)
bm = bmesh.new()                                                               # hollow it where the bays are
for s in (-1, 1):
    block(bm, (-BHW - .3, BHW + .3), (s * (HY_ + 2), s * (HY_ - BDEEP - .3)), (BAY_Z - .3, BAY_Z + BHH + .3), GRAPH, 0)
cut = finish(bm, "cut", None)
md = pyl.modifiers.new("cut", "BOOLEAN")
md.object, md.operation, md.solver = cut, "DIFFERENCE", "EXACT"
bpy.context.view_layer.objects.active = pyl
pyl.select_set(True)
bpy.ops.object.modifier_apply(modifier="cut")
bpy.data.objects.remove(cut)

bm = bmesh.new()
SIDEF = lambda s: frame((s * HX, 0, 0), s * X, Z)
ENDF = lambda s: frame((0, s * HY_, 0), s * Y, Z)
su = lambda s, y: y * (1 if (SIDEF(s).to_3x3() @ X).y > 0 else -1)
for s in (-1, 1):
    f = SIDEF(s)
    for zc in LEVELS:
        for z0, z1, rows in ((zc - 13.5, zc - 9.5, 1), (zc - 1.5, zc + 6.0, 2), (zc + 21.0, zc + 24.0, 1)):
            plating(bm, f, -23, 23, z0, z1, 7, rows, .5, .45, (GRAPH, GRAPH, SLATE))
        for z in (zc + 9.0, zc + 12.6, zc + 16.2):                             # barracks for two whole crews on every level
            for y in (-15.5, 0, 15.5):
                windows(bm, f, su(s, y), z, 8, 1.75, 1.1, .7, .85)
        for i in range(12):                                                    # the twelve marks over each slip
            plate(bm, f, (i - 5.5) * 1.5, zc + 18.9, .5, 1.5, .35, PALE if i < 7 else STEEL, .1, base=0)
    e = ENDF(s)
    for z0, z1, rows in ((-74, -52, 3), (-46, -20, 4), (0, 12, 2)):
        plating(bm, e, -8, 8, z0, z1, 3, rows, .5, .45, (GRAPH, GRAPH, SLATE))
    for z in (16.5, 20.3, 24.1, 27.9, 31.7):
        windows(bm, e, 0, z, 8, 1.75, 1.1, .7, .85)
    for q in (-1, 1):                                                          # corner columns: bent ribs the whole height
        for r in (-1, 1):
            n = Vector((q, r, 0)).normalized()
            t = Vector((-n.y, n.x, 0))
            prof = []
            for z, hx, hy, w in ((-84, 10.5, 22, 1.2), (-74, HX, HY_, 2.2), (36, HX, HY_, 2.2), (49, 21, 25.5, 1.6)):
                c = min(hx, hy) * .42
                m = Vector((q * (hx - c / 2), r * (hy - c / 2), z))
                prof.append([m + t * a + n * b for a, b in ((-3, -.6), (3, -.6), (1.7, w), (-1.7, w))])
            skin(bm, prof, SLATE)
            for z in range(-66, 34, 12):
                p = Vector((q * (HX - HX * .21), r * (HY_ - HX * .21), z)) + n * 2.2
                plate(bm, frame(p, n, Z), 0, 0, 2.2, 4.2, .35, INDIGO, .2)
finish(bm, "PylonArmour", root)

# ---------------------------------------------------------------- the nursery: terraces of rooms inside two courses of shell
NZ = [46, 56, 68, 82, 96, 110, 121, 127]
NR = [22, 32, 38.5, 41, 38, 29, 17, 8]
R = lambda z: ease(z, NZ, NR)
OV = 1.12                                                                      # a little longer fore and aft


def shell_at(th, z, lift=0.0):
    r, dr = R(z), (R(z + .2) - R(z - .2)) / .4
    n = Vector((math.cos(th), math.sin(th), -dr)).normalized()
    p = Vector((r * math.cos(th), r * math.sin(th), z)) + n * lift
    return Vector((p.x, p.y * OV, p.z))


def petal(bm, t0, t1, z0, z1, lift, mat, flare, nx=9, nz=14, thick=1.1):
    """One lacquered plate: convex, its lower lip lifted clear of the plate beneath, edges rounded."""
    grids = []
    for under in (0, 1):
        g = []
        for i in range(nz + 1):
            q = i / nz
            row = []
            for j in range(nx + 1):
                k = j / nx
                e = 1 if 0 < i < nz and 0 < j < nx else .35
                point = 1 - .55 * abs(2 * k - 1) ** 2.2 * max(0, q - .55) / .45      # shoulders fall away toward the top
                th = (t0 + t1) / 2 + (k - .5) * (t1 - t0) * (1 - .16 * q)
                z = z0 + (z1 - z0) * q * point
                row.append(bm.verts.new(shell_at(th, z, lift + flare * (1 - q) ** 2 + (0 if under else thick * e))))
            g.append(row)
        grids.append(g)
    top, low = grids
    fs = []
    for i in range(nz):
        for j in range(nx):
            f = bm.faces.new((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]))
            f.material_index, f.smooth = mat if i else STEEL, True
            f2 = bm.faces.new((low[i][j], low[i + 1][j], low[i + 1][j + 1], low[i][j + 1]))
            f2.material_index = GRAPH
    for i in range(nz):
        for a, flip in ((0, False), (nx, True)):
            v = (top[i][a], top[i + 1][a], low[i + 1][a], low[i][a])
            bm.faces.new(v[::-1] if flip else v).material_index = STEEL
    for j in range(nx):
        bm.faces.new((top[0][j], low[0][j], low[0][j + 1], top[0][j + 1])).material_index = STEEL
        bm.faces.new((top[nz][j], top[nz][j + 1], low[nz][j + 1], low[nz][j])).material_index = STEEL


SEAM = math.radians(15)
bm = bmesh.new()
for k in range(6):
    a = k * math.pi / 3 + math.pi / 6
    petal(bm, a - math.pi / 6 + SEAM / 2, a + math.pi / 6 - SEAM / 2, 45, 90, .4, (SHELL, INDIGO)[k % 2], 3.0)
for k in range(6):
    a = k * math.pi / 3
    petal(bm, a - math.pi / 6 + SEAM / 2.4, a + math.pi / 6 - SEAM / 2.4, 79, 121, 2.4, (VIOLET, SHELL)[k % 2], 3.0)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
finish(bm, "NurseryShell", root)
bm = bmesh.new()
rngs = [z for z in range(48, 121, 4)]
for z in rngs:                                                                 # terraces: a deck edge and a lit band of rooms on each
    r0, r1 = R(z) - 3.6, R(z + 3.4) - 3.6
    r = max(4, min(r0, r1))
    S36 = 48
    loop = lambda rr, zz: [Vector((rr * math.cos(2 * math.pi * i / S36), rr * OV * math.sin(2 * math.pi * i / S36), zz)) for i in range(S36)]
    skin(bm, [loop(r + 1.5, z - .35), loop(r + 1.5, z + .1)], SLATE)
    skin(bm, [loop(r, z + .1), loop(r, z + 3.65)], GRAPH)
    low = z < 88
    for k in range(6):                                                         # only where a seam lets the light out
        for c, on in ((k * math.pi / 3, z < 82), (k * math.pi / 3 + math.pi / 6, z > 76)):
            if not on:
                continue
            for j in range(-2, 3):
                th = c + j * 2.0 / r
                d = Vector((math.cos(th) * OV, math.sin(th), 0)).normalized()
                f = frame((r * math.cos(th), r * OV * math.sin(th), z + 1.9), d, Z)
                plate(bm, f, 0, 0, 1.6, 2.1, .12, SOOT, .04)
                plate(bm, f, 0, 0, 1.15, 1.6, .18, WINDOW if (j * 7 + z + k) % 9 else GRAPH, .03, base=0)
                plate(bm, f, .95, 0, .28, 2.6, .5, SLATE, .06, base=-.1)
finish(bm, "NurseryTerraces", root)
bm = bmesh.new()
for k in range(12):                                                            # ribs stand in the seams, bent like the frames of the ships
    a = (k // 2) * math.pi / 3 + (0 if k % 2 == 0 else math.pi / 6)
    zs = [47, 54, 62, 70, 78, 86, 90] if k % 2 == 0 else [78, 86, 94, 102, 110, 117]
    for q in (-1, 1):
        lps = []
        for z in zs:
            th = a + q * (3.4 if k % 2 == 0 else 3.0) / R(z)
            p, o = shell_at(th, z, -2.2), shell_at(th, z, 1.0)
            t = Vector((-math.sin(th), math.cos(th), 0)) * .45
            lps.append([p - t, p + t, o + t * .6, o - t * .6])
        skin(bm, lps, SLATE)
prof = [(23, -1.5), (26.5, 0), (26.5, 1.4), (24.5, 2.4), (22, 2.4)]            # collar where pylon and nursery meet
lps = [[Vector((r * math.cos(2 * math.pi * i / 36), r * OV * math.sin(2 * math.pi * i / 36), 45 + z)) for i in range(36)] for r, z in prof]
skin(bm, lps, [SLATE, PALE, SLATE, GRAPH])
# the office of instructions: small, pale, polite, and above everything else
skin(bm, [[Vector((x * a, y * b, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, b in ((122, 8.5, 9.5), (126, 6.5, 7.5), (128, 6.0, 7.0))], SLATE)
skin(bm, [[Vector((x * a, y * b, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, a, b in ((128, 4.0, 5.0), (136, 3.4, 4.4), (137, 3.0, 4.0))], PALE)
for s in (-1, 1):
    windows(bm, frame((s * 3.72, 0, 132), (s, 0, .07), Z), 0, 0, 3, 2.2, 1.3, 2.6, 1)
    f = frame((0, s * 4.72, 132), (0, s, .07), Z)
    windows(bm, f, 0, 0, 2, 2.2, 1.3, 2.6, 1)
for r, h in ((0, 9), (1.6, 5), (-1.6, 6)):
    rod(bm, (r, 0, 137), (r, 0, 137 + h), .16, STEEL, 8)
turned(bm, frame((0, 0, 146), Z, Y), [(.35, -.4), (.7, 0), (.35, .5)], WINDOW, 12)
finish(bm, "Office", root)

# ---------------------------------------------------------------- the reactor beneath, and the heat it sheds
bm = bmesh.new()
prof, cols = [(11, -86)], []
for i in range(5):
    z, r = -90 - i * 6.4, 15.5 - i * 1.7
    prof += [(r - 2.4, z + .6), (r - 2.4, z - .6), (r, z - 1.0), (r - .4, z - 4.6), (r - 2.0, z - 5.6)]
    cols += [SLATE, CORE, SLATE, INDIGO if i % 2 else SHELL, STEEL]
prof += [(4.2, -124), (1.4, -133)]
cols += [SLATE, STEEL]
turned(bm, frame((0, 0, 0), Z, X), prof, cols, 32)
for k in range(8):
    a = math.pi / 8 + k * math.pi / 4
    d = Vector((math.cos(a), math.sin(a), 0))
    t = Vector((-d.y, d.x, 0))
    lps = []                                                                   # one heavy bent blade, thick at the root, hot only along its leading slot
    for q, z0, z1, w in ((9, -88, -108, 1.1), (17, -87.5, -112, 1.0), (24, -90, -114, .8), (28.5, -96, -113, .35)):
        lps.append([d * q + t * a + Z * z for a, z in ((-w, z0 - 1), (0, z0), (w, z0 - 1), (w, z1 + 2), (0, z1), (-w, z1 + 2))])
    skin(bm, lps, [GRAPH, SLATE, STEEL], smooth=False)
    for g in (-1, 1):
        for z in range(-109, -91, 2):                                          # cooling ribs run out along it
            rod(bm, d * 12 + t * g * 1.05 + Z * z, d * 25 + t * g * .72 + Z * (z - 1.2), .28, STEEL, 6)
    rod(bm, d * 13.5 + Z * -88.2, d * 24 + Z * -90.1, .5, CORE, 8)
finish(bm, "Reactor", root)

# ---------------------------------------------------------------- the cradles
bm = bmesh.new()                                                               # one cradle, centred under a ship at the origin, pylon toward -X
IN = -(BX - HX)
for y in (-38, 0, 38):                                                         # bent arms
    y_ = y * .70
    lps = []
    for yy, w in ((-1.9, 0), (-1.4, .5), (1.4, .5), (1.9, 0)):
        lps.append([Vector((x, (y_ if x < IN + 1 else y) + yy, z)) for x, z in ((IN - .4, -37 + w), (-26, -26 + w), (7, -23.2 + w), (12, -20.0), (9, -18.4 - w), (-20, -18.4 - w), (-32, -19.5 - w), (IN - .4, -24 - w))])
    skin(bm, lps, GRAPH)
    for x, w in ((-34, 5), (-26, 6), (-17, 6), (-8, 6)):
        for s in (-1, 1):
            yb = y + (y_ - y) * max(0, min(1, (-x - 20) / 23))
            plate(bm, frame((x, yb + s * 1.7, -23.2 if x < -22 else -21.6), s * Y, Z), 0, 0, w, 3.4 if x > -30 else 5.2, .35, INDIGO if x % 2 else VIOLET, .25)
    plate(bm, frame((-15, y, -18.2), Z, Y), 0, 0, 12, 1.0, .3, WINDOW, .1)
for x in (-7.4, 7.4):                                                          # two long beams, slotted where the light runs
    block(bm, (x - 1.7, x + 1.7), (-56, 56), (-19.4, -16.6), SLATE, .5)
    f = frame((x, 0, -16.6), Z, Y)
    plate(bm, f, 0, 0, .5, 108, .08, CORE, .03)
    for i in range(14):
        plate(bm, f, 0, -52 + i * 8, 3.0, .9, .28, GRAPH, .1)
    for i in range(9):
        plate(bm, frame((x + math.copysign(1.7, x), -48 + i * 12, -18), math.copysign(1, x) * X, Z), 0, 0, 8.5, 1.5, .3, (SHELL, INDIGO, VIOLET)[i % 3], .15)
for i in range(10):
    y = -49.5 + i * 11
    a = frame((0, y, -17.9), Z, Y)
    plate(bm, a, 0, 0, 13.4, 1.4, .7, STEEL, .2, base=-.7)
for y0 in range(-44, 45, 22):                                                  # cross bracing
    for s in (-1, 1):
        rod(bm, (-6 * s, y0 - 9, -18.6), (6 * s, y0 + 9, -18.6), .35, STEEL, 8)
for y, m in ((-56, PALE), (56, WINDOW)):                                       # the way out is marked, the way in is lit
    for x in (-7.4, 7.4):
        plate(bm, frame((x, y, -18), (0, y, 0), Z), 0, 0, 2.6, 2.0, .5, m, .2)
        rod(bm, (x, y * .985, -16.8), (x, y * .985, -14.8), .22, STEEL, 8)
        turned(bm, frame((x, y * .985, -14.8), Z, Y), [(.3, 0), (.55, .3), (.3, .8)], m, 10)
# a walkway along the inner beam, so people can reach every clamp
block(bm, (-12.2, -9.2), (-50, 50), (-17.0, -16.7), GRAPH, .03)
for q in (.55, 1.05):
    rod(bm, (-12.1, -50, -16.7 + q), (-12.1, 50, -16.7 + q), .05, PALE, 6)
for i in range(26):
    rod(bm, (-12.1, -50 + i * 4, -16.7), (-12.1, -50 + i * 4, -15.65), .05, STEEL, 6)
for i in range(3):
    y = (-38, 0, 38)[i]
    block(bm, (-14.8, -12.0), (y - 3, y + 3), (-17.6, -13.6), SLATE, .4)
    windows(bm, frame((-12.0, y, -15.0), X, Z), 0, 0, 3, 1.5, 1.0, .8, 1)
proto = finish(bm, "Cradle_00", root)
me = proto.data
bpy.data.objects.remove(proto)
for n, s, zc in BERTHS:
    o = bpy.data.objects.new(f"Cradle_{n:02d}", me)
    scene.collection.objects.link(o)
    o.parent, o.location, o.rotation_euler.z = root, (s * BX, 0, zc), 0 if s > 0 else math.pi

moving, CONTACT = [], {}
GANG, PORTS = {}, {}
bm_l = bmesh.new()
for n, s, zc in BERTHS:
    c = Vector((s * BX, 0, zc))
    for i in range(12):                                                        # lane lights, red to a ship's port and green to starboard, on the outer and inner arms
        y = -55 + i * 10
        for x, m in ((9.6, RED), (-13.4, GREEN)):
            running_light(bm_l, frame(c + Vector((x if x > 0 else -9.6, y, -18.0)), (1 if x > 0 else -1) * X, Z), 0, 0, m)
    # gangway: slides out along the ship's own collar axis
    pf = side(-s, PORT_Y, PORT_Z, .55 + COLLAR)
    face, nrm = c + pf.translation, (pf.to_3x3() @ Z).normalized()
    m = frame((0, 0, 0), -nrm, Z)
    hx = s * 25.0
    inn = face + nrm * ((face.x - s * 33.4) / -nrm.x if nrm.x else 0)
    GANG[n] = (face, nrm)
    hb = bmesh.new()
    y_at = lambda x: face.y + nrm.y * (x - face.x) / nrm.x
    zc_ = face.z
    block(hb, (s * (HX - .5), s * 31.0), (y_at(s * 24) - 3.3, y_at(s * 24) + 3.3), (zc_ - 2.6, zc_ + 3.4), SLATE, .8)
    for q in (-1, 1):
        windows(hb, frame((s * 23.5, y_at(s * 24) + q * 3.3, zc_ + .7), q * Y, Z), 0, 0, 8, 1.75, 1.1, .8, .9)
        rod(hb, (s * 30, y_at(s * 24) + q * 2.4, zc_ - 2.4), (s * (HX - .2), y_at(s * 24) + q * 2.4, zc_ - 11), .45, STEEL, 8)
    turned(hb, frame(inn - nrm * 0 + nrm * 2.0, -nrm, Z), [(2.7, -2), (2.7, 1.1), (1.75, 1.1), (1.75, -1)], [INDIGO, PALE, SOOT], 24)
    finish(hb, f"GangwayHouse_{n:02d}", root)
    hb = bmesh.new()
    L = 16.5
    docking_port(hb, m @ Matrix.Translation((0, 0, -L)), L - COLLAR, 1.7)
    for q in range(4):
        for g in (-1, 1):
            f = m @ frame((g * 1.44, 0, -3.0 - q * 2.2), g * X, Y)
            plate(hb, f, 0, 0, .6, 1.3, .14, WINDOW, .04)
    g = finish(hb, f"Gangway_{n:02d}", root)
    g.location = inn
    key(g, "location", ((1, inn), (8, inn), (80, face), (90, face)))
    to_track(g, f"Berth_{n:02d}_Gangway")
    PORTS[n] = empty(f"Port_{n:02d}", 3, g, (0, 0, 0), (-nrm).to_track_quat("-Y", "Z").to_euler())
    helper_hull(f"Collision_Gangway_{n:02d}", [[m @ Vector((x, y, z)) for x, y in ((-1.7, -1.7), (1.7, -1.7), (1.7, 1.7), (-1.7, 1.7))] for z in (-L, -.02)], g)
    moving.append(g)
    for i, (x, y) in enumerate(((-7.4, -24), (7.4, -24), (-7.4, 25), (7.4, 25))):      # clamps rise out of the beams to the keel that is really there
        z1 = min(reach(x + a, y + b, True) for a in (-1.45, -.7, 0, .7, 1.45) for b in (-2.1, -1.4, -.7, 0, .7, 1.4, 2.1))
        CONTACT[(n, i)] = z1
        hb = bmesh.new()
        block(hb, (-1.3, 1.3), (-1.9, 1.9), (-.7, 0), SOOT, .12)
        block(hb, (-1.45, 1.45), (-2.1, 2.1), (-1.5, -.6), VIOLET, .2)
        for q in (-1.1, 1.1):
            turned(hb, frame((0, q, -1.4), -Z, Y), [(.62, 0), (.62, 5.4)], STEEL, 12)
        o = finish(hb, f"Clamp_{n}_{i + 1}", root)
        lo, hi = c + Vector((x, y, -15.0)), c + Vector((x, y, z1 - (.24 if i > 1 else .06)))
        o.location = lo
        key(o, "location", ((1, lo), (1 + i * 4, lo), (50 + i * 4, hi), (70, hi)))
        to_track(o, f"Berth_{n:02d}_Clamps")
        helper_box(f"Collision_Clamp_{n}_{i + 1}", (-1.45, 1.45), (-2.1, 2.1), (-1.6, 0), o)
        moving.append(o)
    # service boom: slides out over the seam between the ship's cases
    by = 20.0 * s
    top_z = max(reach(a, by + b, False) for a in (-3, 0, 3) for b in (-2, 0, 2))
    CONTACT[(n, "boom")] = top_z
    bz = 20.5
    hb = bmesh.new()
    block(hb, (-31, 2.2), (-1.0, 1.0), (-1.0, 1.0), SLATE, .3)
    for q in range(6):
        plate(hb, frame((-26 + q * 4.6, 0, 1.0), Z, Y), 0, 0, 3.2, 1.3, .18, INDIGO if q % 2 else VIOLET, .1)
        for r in (-1, 1):
            plate(hb, frame((-26 + q * 4.6, r, 0), r * Y, Z), 0, 0, 3.2, 1.0, .14, GRAPH, .08)
    dn = bz - top_z - 1.0
    for k, mt in enumerate((VIOLET, STEEL, PALE)):
        rod(hb, ((k - 1) * 1.1, 0, -.8), ((k - 1) * 1.1, 0, -dn), .26, mt, 10)
        turned(hb, frame(((k - 1) * 1.1, 0, -dn), -Z, Y), [(.42, -.6), (.42, 0), (.28, .25)], STEEL, 10)
    block(hb, (-1.9, 1.9), (-.8, .8), (-1.9, -.9), GRAPH, .2)
    plate(hb, frame((0, 0, -1.9), -Z, Y), 0, 0, 2.4, .6, .1, WINDOW, .03, base=0)
    o = finish(hb, f"ServiceBoom_{n:02d}", root)
    o.rotation_euler.z = 0 if s > 0 else math.pi
    a, b = c + Vector((-s * 28.0, by, bz)), c + Vector((0, by, bz))
    o.location = a
    key(o, "location", ((1, a), (10, a), (75, b), (90, b)))
    to_track(o, f"Berth_{n:02d}_Service")
    helper_box(f"Collision_ServiceBoom_{n:02d}", (-31, 2.2), (-1, 1), (-dn - .3, 1), o)
    moving.append(o)
    hb = bmesh.new()
    block(hb, (s * (HX - .4), s * 21), (by - 2.4, by + 2.4), (zc + bz - 2.2, zc + bz + 2.2), SLATE, .6)
    turned(hb, frame((s * 21, by, zc + bz), s * X, Z), [(2.0, -.5), (2.0, .4), (1.55, .4), (1.55, -.2)], [PALE, PALE, SOOT], 4)
    finish(hb, f"BoomHouse_{n:02d}", root)
finish(bm_l, "LaneLights", root)
carts = []
for n, s, zc in BERTHS[::3]:                                                   # an inspection cart creeps along the walkway all day
    hb = bmesh.new()
    block(hb, (-.9, .9), (-1.6, 1.6), (.1, 1.0), STEEL, .15)
    block(hb, (-.7, .7), (-1.0, .4), (1.0, 1.7), INDIGO, .15)
    plate(hb, frame((0, -1.6, .6), -Y, Z), 0, 0, 1.0, .25, .06, WINDOW, .02)
    o = finish(hb, f"Cart_{n:02d}", root)
    a, b = Vector((s * (BX - 10.6), -44, zc - 16.7)), Vector((s * (BX - 10.6), 44, zc - 16.7))
    o.location = a
    key(o, "location", ((1, a), (31, a), (151, b), (181, b), (301, a)))
    to_track(o, "YardIdle")
    o.location = a
    carts.append(o)
    moving.append(o)

# ---------------------------------------------------------------- craft bays, one in each end: mouth at y = 0, room toward +Y
bm = bmesh.new()
W_, H_, D_ = BHW, BHH, BDEEP
FL, BK, CL = frame((0, 0, 0), Z, Y), frame((0, D_, 0), -Y, Z), frame((0, 0, H_), -Z, Y)
block(bm, (-W_, W_), (0, D_), (-.28, 0), SOOT, 0)
for i in range(6):
    for j in range(5):
        plate(bm, FL, (i - 2.5) * 2.52, 1.7 + j * 3.3, 2.46, 3.2, .015, SLATE if (i + j) % 2 else GRAPH, .008, base=-.02)
block(bm, (-W_, W_), (0, D_), (H_, H_ + .28), GRAPH, 0)
block(bm, (-W_, W_), (D_, D_ + .28), (0, H_), GRAPH, 0)
for s in (-1, 1):
    block(bm, (s * W_, s * (W_ + .28)), (0, D_), (0, H_), GRAPH, 0)
    f = frame((s * W_, 0, 0), -s * X, Z)
    sg = 1 if (f.to_3x3() @ X).y > 0 else -1
    for y in (3.0, 6.6, 10.2, 13.8):
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W_, 0), (W_ - .4, 0), (W_ - .4, H_ - 1.6), (W_ - 1.8, H_ - .05), (W_, H_ - .05))] for d in (-.2, .2)], SLATE)
    for y in (4.8, 8.4, 12):
        plate(bm, f, sg * y, 4.9, 2.4, .26, .12, WINDOW, .03)
        plate(bm, f, sg * y, 2.3, 2.8, 2.6, .10, INDIGO if s > 0 else GRAPH, .05)
    for k in range(9):                                                         # guide lights to the landing square
        plate(bm, FL, s * 4.2, 1.2 + k * 1.2, .16, .6, .035, CORE, .01, base=-.05)
    plate(bm, FL, s * 3.4, 7.8, .16, 11.6, .025, PALE, .005, base=-.05)
for y in (2.0, 13.6):
    plate(bm, FL, 0, y, 6.96, .16, .025, PALE, .005, base=-.05)
for q in (-5.4, 5.4):
    hatch(bm, BK, q, 1.32)
block(bm, (-4.4, 4.4), (D_ - 2.8, D_), (4.0, 4.3), STEEL, .04)                  # control room: a box with a thick-framed window
G = frame((0, D_ - 2.8, 0), -Y, Z)
for u_ in (-4.3, -1.45, 1.45, 4.3):
    plate(bm, G, u_, 5.75, .34, 3.2, .24, SLATE, .06, base=-.1)
for v, h in ((4.35, .7), (7.2, .6)):
    plate(bm, G, 0, v, 8.9, h, .26, SLATE, .06, base=-.1)
for u_ in (-2.87, 0, 2.87):
    plate(bm, G, u_, 5.8, 2.5, 2.3, 0, GLASS, .01, base=-.05)
    block(bm, (u_ - .9, u_ + .9), (D_ - 2.1, D_ - 1.5), (4.3, 5.2), GRAPH, .06)
    plate(bm, frame((u_, D_ - 1.8, 5.2), Z, Y), 0, 0, 1.3, .36, .05, CORE, .01, base=-.03)
for s in (-1, 1):
    block(bm, (s * 4.2, s * 4.5), (D_ - 2.8, D_), (4.3, 7.5), GRAPH, .03)
for i in range(12):                                                            # twelve harness racks: one twelve waits here, standing
    x = (i - 5.5) * .72
    plate(bm, BK, x, 1.5, .5, 1.9, .16, SLATE if i % 2 else INDIGO, .04)
    plate(bm, BK, x, 2.62, .26, .12, .20, CORE if i < 11 else PALE, .02)
for i, (y, w, h, mt, z) in enumerate(((11.6, 1.7, 1.3, VIOLET, 0), (9.6, 1.7, 1.3, SLATE, 0), (11.5, 1.4, 1.0, GRAPH, 1.3), (6.0, 1.5, 1.3, INDIGO, 0))):
    block(bm, (W_ - 1.7, W_ - .5), (y - w / 2, y + w / 2), (z, z + h), mt, .08)
    block(bm, (W_ - 1.74, W_ - .46), (y - .05, y + .05), (z, z + h + .03), PALE, 0)
for i in range(4):
    turned(bm, frame((-W_ + .85, 5.0 + i * .8, 0), Z, Y), [(.3, 0), (.3, 1.6), (.12, 1.9), (.12, 2.1)], [VIOLET if i % 2 else STEEL, SLATE, PALE], 12)
for x in (-5.4, 5.4):                                                           # travelling hoist
    block(bm, (x - .15, x + .15), (1.5, D_ - 3.2), (H_ - .55, H_ - .1), STEEL, .04)
block(bm, (-5.7, 5.7), (12.2, 12.9), (H_ - 1.0, H_ - .55), VIOLET, .08)
block(bm, (3.6, 4.6), (12.1, 13.0), (H_ - 1.6, H_ - .9), SLATE, .1)
for s in (-1, 1):
    block(bm, (s * (W_ - .32), s * W_), (.5, 1.2), (0, H_), SLATE, .05)
    block(bm, (s * (W_ - .38), s * W_), (.75, .95), (.3, H_ - .3), CORE, 0)
block(bm, (-W_, W_), (.5, 1.2), (H_ - .32, H_), SLATE, .05)
block(bm, (-W_ + .4, W_ - .4), (.75, .95), (H_ - .38, H_ - .1), CORE, 0)
o1 = finish(bm, "BayRoom_01", root)
o2 = bpy.data.objects.new("BayRoom_02", o1.data)
scene.collection.objects.link(o2)
o2.parent = root
doors = []
for k, (o, s) in enumerate(((o1, -1), (o2, 1))):                                # s: which end of the pylon
    m = Matrix.Translation((0, s * HY_, BAY_Z)) @ Matrix.Rotation(0 if s < 0 else math.pi, 4, "Z")
    o.location, o.rotation_euler.z = m.translation, 0 if s < 0 else math.pi
    bay_field(f"BayField_{k + 1:02d}", [m @ Vector(p) for p in ((-W_ + .34, .85, .04), (W_ - .34, .85, .04), (W_ - .34, .85, H_ - .34), (-W_ + .34, .85, H_ - .34))], root, ENERGY)
    b2 = bmesh.new()
    e = ENDF(s)
    for q in (-1, 1):                                                          # hood and jambs
        plate(b2, e, q * 8.7, BAY_Z + 4, 1.6, 11, 1.6, SLATE, .4, base=-.2)
        for i in range(5):
            plate(b2, e, q * 8.7, BAY_Z + i * 2, .7, .7, 1.75, CORE, .05, base=0)
    plate(b2, e, 0, BAY_Z + 9.3, 19, 2.0, 2.4, SLATE, .6, base=-.2)
    plate(b2, e, 0, BAY_Z + 9.3, 9, .7, 2.6, WINDOW, .1, base=0)
    plate(b2, e, 0, BAY_Z - .9, 19, 1.2, 2.2, STEEL, .3, base=-.2)
    finish(b2, f"BayHood_{k + 1:02d}", root)
    b2 = bmesh.new()
    f = frame((0, 0, 0), s * Y, Z)
    plate(b2, f, 0, 0, 15.6, H_ + .5, .30, GRAPH, .08, base=-.25)
    for i in range(3):
        plate(b2, f, 0, (i - 1) * 2.7, 15.0, 2.45, .62, (INDIGO, SHELL, INDIGO)[i], .3, base=0)
    for q in (-1, 1):
        plate(b2, f, q * 5.4, 0, .8, H_, .75, SLATE, .15, base=0)
    d = finish(b2, f"BayDoor_{k + 1:02d}", root)
    a = Vector((0, s * (HY_ + .4), BAY_Z + H_ / 2))
    d.location = a
    key(d, "location", ((1, a), (60, a - Z * (H_ + 1.9))))
    to_track(d, f"Bay_{k + 1:02d}_Door")
    d.location = a
    helper_box(f"Collision_BayDoor_{k + 1:02d}", (-7.8, 7.8), (-.4, .4), (-H_ / 2, H_ / 2), d)
    moving.append(d)
    m3 = m.to_3x3()
    dock_empties(5 + k, m @ Vector((0, 7.1, CRAFT_REST + .02)), m @ Vector((0, -16, 3.6)), m @ Vector((0, -62, 3.6)), math.pi if s < 0 else 0, root)
    q0, q1 = m @ Vector((-6, 1.6, 0)), m @ Vector((6, 13.6, 7))
    helper_box(f"Trigger_{5 + k:02d}", (q0.x, q1.x), (q0.y, q1.y), (q0.z, q1.z), root)
    for tag, xs, ys, zs in (("Floor", (-W_, W_), (0, D_), (-.3, 0)), ("Roof", (-W_, W_), (0, D_), (H_, H_ + .3)), ("Back", (-W_, W_), (D_, D_ + .3), (0, H_)), ("L", (-W_ - .3, -W_), (0, D_), (0, H_)), ("R", (W_, W_ + .3), (0, D_), (0, H_))):
        q0, q1 = m @ Vector((xs[0], ys[0], zs[0])), m @ Vector((xs[1], ys[1], zs[1]))
        helper_box(f"Collision_Bay{k + 1}{tag}", (q0.x, q1.x), (q0.y, q1.y), (q0.z, q1.z), root)

# ---------------------------------------------------------------- guns, thrusters, shields
bm = bmesh.new()
turned(bm, Matrix(), [(4.2, -2), (4.2, .8), (3.2, 1.4)], [SLATE, STEEL], 20)
skin(bm, [[Vector((x, y, z)) for x, y in ((-a, -b), (a, -b), (a, c_), (-a, c_))] for z, a, b, c_ in ((1.2, 3.0, 3.4, 3.2), (2.6, 3.0, 3.8, 3.4), (4.0, 1.8, 1.6, 2.6))], [INDIGO, SHELL])
for x in (-1.3, 1.3):
    turned(bm, frame((x, -3.0, 2.5), -Y, Z), [(.7, 0), (.7, 3), (.42, 3.3), (.42, 8.5), (.62, 8.7), (.62, 9.8), (.32, 9.8), (.32, 9)], [SLATE, STEEL, STEEL, STEEL, PALE, SOOT, SOOT], 12)
    for i in range(3):
        turned(bm, frame((x, -7.0 - i * 1.3, 2.5), -Y, Z), [(.5, 0), (.5, .5)], CORE, 12)
g0 = finish(bm, "Turret_00", root)
gun = g0.data
bpy.data.objects.remove(g0)
muzzles, emit = [], bmesh.new()
for i, (sx, sy, z) in enumerate(((1, -1, 44), (-1, 1, 44), (-1, -1, -79), (1, 1, -79))):
    o = bpy.data.objects.new(f"Turret_{i + 1:02d}", gun)
    scene.collection.objects.link(o)
    at = Vector((sx * 5, sy * 34.5, z))
    o.parent, o.location, o.rotation_euler = root, at, (0 if z > 0 else math.pi, 0, 0 if (sy < 0) == (z > 0) else math.pi)
    block(emit, (sx * 5 - 4.4, sx * 5 + 4.4), (sy * 22, sy * 39), (z - 4.5, z - 1) if z > 0 else (z + 1, z + 4.5), SLATE, .8)
    muzzles.append((Vector((at.x, at.y + sy * 13, z + (2.5 if z > 0 else -2.5))), Vector((0, sy, 0))))
nozzle_empties("Muzzle", muzzles, root, 4)
jets = []
for s in (-1, 1):
    for z in (-70, 32):
        for u_ in (-1, 1):
            rcs(emit, ENDF(s), u_ * 4.5, z if z < 0 else 36, 1.7, jets)
    for z in (-58, 41):
        for y in (-12, 12):
            rcs(emit, SIDEF(s) if z < 0 else frame((s * 15.9, 0, 0), (s, 0, -.6), Z), su(s, y), z if z < 0 else 41 * 1.0, 1.7, jets) if z < 0 else rcs(emit, frame((s * 15.7, y, 41), (s, 0, -.6), Z), 0, 0, 1.7, jets)
for k in range(6):
    a = k * math.pi / 3 + math.pi / 6
    p, q = shell_at(a, 66, 1.4 + .4 + 3 * (1 - 21 / 45) ** 2), shell_at(a, 66, 3)
    shield_emitter(emit, frame(p, q - shell_at(a, 66, 0), Z), 1.7)
    b = k * math.pi / 3
    p = shell_at(b, 100, 2.4 + .9 + 3 * .25)
    shield_emitter(emit, frame(p, shell_at(b, 100, 4) - shell_at(b, 100, 0), Z), 1.5)
finish(emit, "GunsAndThrusters", root)
nozzle_empties("RCS", jets, root, 3)

# ---------------------------------------------------------------- docking data, collisions, export
for n, s, zc in BERTHS:
    dock_empties(n, (s * BX, 0, zc), (s * BX, 150, zc), (s * BX, 320, zc), 0, root)
    helper_box(f"Trigger_{n:02d}", (s * (BX - 16), s * (BX + 16)), (-58, 58), (zc - 11, zc + 16), root)
    c = Vector((s * BX, 0, zc))
    for i, x in enumerate((-7.4, 7.4)):
        helper_box(f"Collision_Beam_{n}_{i + 1}", (c.x + x - 1.7, c.x + x + 1.7), (-56, 56), (zc - 19.4, zc - 16.6), root)
    helper_box(f"Collision_Walk_{n}", (s * (BX - 12.2), s * (BX - 9.1)), (-50, 50), (zc - 17, zc - 16.6), root)
    for i, y in enumerate((-38, 0, 38)):
        helper_hull(f"Collision_Arm_{n}_{i + 1}", [[c + Vector((s * x, (y * .7 if x < -40 else y) + d, z)) for x, z in ((IN, -37), (-26, -26), (12, -21), (9, -18.4), (-32, -19.4), (IN, -24))] for d in (-1.9, 1.9)], root)
    f_, n_ = GANG[n]
    helper_box(f"Collision_GangwayHouse_{n}", (s * HX, s * 33.5), (f_.y + n_.y * (s * 24 - f_.x) / n_.x - 3.3, f_.y + n_.y * (s * 24 - f_.x) / n_.x + 3.3), (f_.z - 2.6, f_.z + 3.4), root)
for i, (a, b) in enumerate((((-90, 7, 14), (-76, HX, HY_)), ((-76, HX, HY_), (BAY_Z - .3, HX, HY_)), ((BAY_Z + BHH + .3, HX, HY_), (38, HX, HY_)), ((38, HX, HY_), (47, 20, 25)))):
    helper_hull(f"Collision_Pylon_{i + 1}", [plan(*a), plan(*b)], root)
helper_box("Collision_PylonCore", (-HX, HX), (-HY_ + BDEEP + .4, HY_ - BDEEP - .4), (BAY_Z - .4, BAY_Z + BHH + .4), root)
for s in (-1, 1):
    helper_box(f"Collision_PylonSide{'A' if s < 0 else 'B'}", (s * (BHW + .3), s * HX), (-HY_ + 5, HY_ - 5), (BAY_Z - .4, BAY_Z + BHH + .4), root)
el = lambda z, lift: [Vector((p.x, p.y, p.z)) for p in (shell_at(2 * math.pi * k / 12, z, lift) for k in range(12))]
for i, (a, b) in enumerate(zip((45, 58, 82, 104), (58, 82, 104, 124))):
    helper_hull(f"Collision_Nursery_{i + 1}", [[Vector((p.x, p.y, a)) for p in el(a, 4)], [Vector((p.x, p.y, b)) for p in el(b, 4)]], root)
helper_box("Collision_Office", (-6.5, 6.5), (-7.5, 7.5), (122, 137), root)
helper_hull("Collision_Reactor", [[Vector((r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4), z)) for k in range(8)] for z, r in ((-86, 28), (-112, 28))], root)
mine = [root, *root.children_recursive]
unwrap([o for o in mine if o.type == "MESH"])
export(root, "ample_provision.glb")
bpy.context.view_layer.update()
REST = {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in moving}
solo(moving, REST, "none", 1)
shown = [o for o in mine if o.type == "MESH" and not is_helper(o)]
print("STATION TRIS", tri_count(root), "helpers", tri_count(root, True), "materials", len({m.name for o in shown for m in o.data.materials}))
co = [o.matrix_world @ Vector(c) for o in shown for c in o.bound_box]
print("DIMS", [(round(min(p[i] for p in co), 1), round(max(p[i] for p in co), 1)) for i in range(3)], "WARM WINDOWS", sum(1 for o in shown for p in o.data.polygons if o.data.materials[p.material_index].name == MATS[WINDOW].name and p.area > .4 and o.name in ("NurseryTerraces", "PylonArmour")))

# ---------------------------------------------------------------- checks against the real ship and craft
print("CONTACT", {str(k): round(v, 2) for k, v in CONTACT.items() if k[0] == 1})
pts = [o.matrix_world @ v.co for o in ship_mesh for v in o.data.vertices][::3]


def gap(points, solids):
    best = (14.0, "nothing")
    for n, t in solids:
        for p in points:
            h = t.find_nearest(p, best[0])
            if h[0] is not None and h[3] < best[0]:
                best = (h[3], n)
    return best


still = trees([o for o in shown if not o.name.startswith(("BayRoom", "BayField", "BayDoor", "Turret", "Nursery", "Office", "Reactor"))])
for n, s, zc in BERTHS:
    d, who = gap([p + Vector((s * BX, 0, zc)) for p in pts], still)
    lane = helper_box("tmp", (s * BX - 23.4, s * BX + 23.4), (-320, 320), (zc - 12.4, zc + 14.7), None)
    bpy.context.view_layer.update()
    print(f"BERTH {n} stowed: nearest {who} {d:.2f} m; straight-through lane", clashes(trees([lane]), still) or "clear")
    bpy.data.objects.remove(lane)
    solo(moving, REST, (f"Berth_{n:02d}_Clamps", f"Berth_{n:02d}_Gangway", f"Berth_{n:02d}_Service"), 91)
    print(f"  gangway offset {(PORTS[n].matrix_world.translation - GANG[n][0]).length * 1000:.1f} mm")
    sh = Matrix.Translation((s * BX, 0, zc))
    hull = [(o.name, BVHTree.FromPolygons([sh @ o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])) for o in ship_mesh]
    print("  docked clashes", clashes(trees([o for o in moving if o.name.startswith(("Clamp_", "Gangway", "ServiceBoom")) and (f"_{n}_" in o.name or o.name.endswith(f"_{n:02d}"))]), hull) or "none")
solo(moving, REST, ("Bay_01_Door", "Bay_02_Door"), 60)
craft, craft_mesh = bring("settled_matter.glb")
top = next(o for o in craft if o.parent is None)
for o in craft:                                                                # feet down
    if o.animation_data and o.name.startswith("Foot"):
        for t in o.animation_data.nla_tracks:
            if t.name == "Gear_Deploy":
                for fc in t.strips[0].action.fcurves:
                    getattr(o, fc.data_path)[fc.array_index] = fc.evaluate(1000)
bpy.context.view_layer.update()
bays = trees([o for o in shown if o.name.startswith(("BayRoom", "BayHood", "BayDoor", "Pylon"))])
for k, s in ((5, -1), (6, 1)):
    for q in (0, .15, .3, .6, 1):
        e0, e1 = bpy.data.objects[f"Dock_{k:02d}_Rest"], bpy.data.objects[f"Dock_{k:02d}_Approach"]
        m = Matrix.Translation(e0.matrix_world.translation.lerp(e1.matrix_world.translation, q)) @ e0.matrix_world.to_3x3().to_4x4()
        cp = [m @ o.matrix_world @ v.co for o in craft_mesh if not o.name.startswith("Foot") for v in o.data.vertices][::3]
        near = {"side": (30, ""), "above": (30, ""), "below": (30, "")}
        for p in cp:
            for n_, t in bays:
                h = t.find_nearest(p, 30)
                if h[0] is not None:
                    w = "side" if abs(h[0].z - p.z) < .7 * h[3] else "above" if h[0].z > p.z else "below"
                    near[w] = min(near[w], (round(h[3], 2), n_))
        print(f"BAY {k} at {q}:", near)
low = min((o.matrix_world @ v.co).z for o in craft_mesh for v in o.data.vertices)
print("CRAFT FEET", round(low, 3), "deck at", -CRAFT_REST - .02)
control_check(jets, "Ample Provision")
for i, (p, d) in enumerate(muzzles):
    print("MUZZLE", i + 1, [n for n, t in trees(shown) if t.ray_cast(p + d * .1, d, 400)[0] is not None] or "clear")

# ---------------------------------------------------------------- pictures
solo(moving, REST, "none", 1)
starfield()
sun = suns()
cam = camera_and_look()
cam.data.clip_start, cam.data.clip_end = 1, 8000
ship_top = next(o for o in ship if o.parent is None)


def twin(objects):
    link = {}
    for o in objects:
        link[o] = o.copy()
        link[o].animation_data_clear()
        scene.collection.objects.link(link[o])
        link[o].hide_render = o.hide_render
    for o, c in link.items():
        c.parent = link.get(o.parent)
    return link[next(o for o in objects if o.parent is None)], list(link.values())


base = ship_top.matrix_world.copy()
fleet = {}
for n, s, zc in BERTHS[1:]:
    fleet[n] = twin(ship)
fleet[1] = (ship_top, ship)
for n, s, zc in BERTHS:
    fleet[n][0].matrix_world = Matrix.Translation((s * BX, 0, zc)) @ base
c2, craft2 = twin(craft)
b0 = top.matrix_world.copy()
top.matrix_world = bpy.data.objects["Dock_05_Rest"].matrix_world @ b0
c2.matrix_world = bpy.data.objects["Dock_06_Rest"].matrix_world @ b0
for s in (-1, 1):
    for y, e in ((4.5, 900), (11, 900)):
        lamp("BayLamp", "AREA", e, (1, .78, .55), (0, s * (HY_ - y), BAY_Z + BHH - .7), -Z, size=5)
    lamp("RoomLamp", "POINT", 120, (1, .74, .48), (0, s * (HY_ - BDEEP + 1.2), BAY_Z + 7.4), shadow_soft_size=.4)
    for zc in LEVELS:
        for y in (-38, 0, 38):
            lamp("Flood", "SPOT", 90000, (1, .82, .60), (s * 15, y * .6, zc + 23), (s * 1, y * .008, -.62), spot_size=1.7, shadow_soft_size=2)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ample_provision.blend"), compress=True)
ALL = tuple(f"Berth_{n:02d}_{k}" for n in (1, 2, 3, 4) for k in ("Clamps", "Gangway", "Service")) + ("Bay_01_Door", "Bay_02_Door")
for name, loc, target, lens, ships, clips, key_dir in (
        ("15_station_hero", (330, -440, 110), (0, 0, 5), 34, (), "none", (-.45, .62, -.60)),
        ("16_station_top", (0, .5, 620), (0, 0, 0), 80, (), "none", (-.45, -.35, -.82)),
        ("17_station_docked", (-330, -400, 70), (0, 0, 5), 33, (1, 2, 3, 4), ALL, (.40, .66, -.58)),
        ("18_station_berth", (118, -96, 46), (46, 4, 8), 32, (1, 2), ALL, (-.45, .62, -.60)),
        ("x_bay", (13, -62, -4), (0, -26, -8), 34, (), ALL, (-.3, .8, -.5)),
        ("x_gang", (22, 48, 16), (40, 14, 8), 26, (1, 2), ALL, (-.35, -.72, -.60)),
        ("x_low", (170, 300, -190), (0, 0, -5), 32, (1, 3), ALL, (-.35, -.72, -.10)),
        ("x_nursery", (-70, -120, 84), (0, 0, 84), 45, (), "none", (.40, .66, -.58))):
    if (name not in ONLY) if ONLY else (name.startswith("x_") and "--draft" not in sys.argv):
        continue
    solo(moving, REST, clips, 91)
    for n, (_, obs) in fleet.items():
        for o in obs:
            o.hide_render = is_helper(o) or n not in ships
    for o in craft + craft2:
        o.hide_render = is_helper(o) or not (ships or name == "x_bay")
    point_along(sun, key_dir)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
