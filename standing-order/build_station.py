"""Builds Central Registry, the Directorate's station: one straight wall of identical blocks with ship gates cut through it.

Run:  python ../tools/run_blender.py build_station.py [--draft] [--only 15_station_hero] [--nochecks]

Writes central_registry.blend, central_registry.glb and renders/15 to 18. Metres. The wall runs along X, ships enter
from -Y nose first towards +Y. Two starship gates and two launch bays, each numbered by lit squares.
Living space is sized for two full ships' crews in transit (1,320 people) and the families who live here.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ CAPTURE GATE")[0])
Build.fine = .16
FRAMES = 360
root = empty("CentralRegistry", size=30)

BLOCK_W, BLOCK_H, BLOCK_D = 46.0, 176.0, 44.0  # one administrative block: width along the wall, height, depth
GATE_X = (-115.0, 115.0)                       # centres of the two starship gates
GATE_W, GATE_H = 67.0, 66.0                    # half width and half height of a gate opening
COLUMNS = (-255.0, -209.0, -23.0, 23.0, 209.0, 255.0)       # block centres
BAY = (0.0, -62.0)                             # the two launch bays share the central pair of blocks
SHIP_PORT = Vector((42.0 + .7 + .5, -63.0, 0)) # face of the ship's flank collar, in the ship's own space
SHIP_YAW = math.pi                             # a berthed ship points along +Y
REST_Y = -60.0                                 # ship origin at rest: its gate frame lies inside the wall


def done(b, name, origin=(0, 0, 0), parent=root):
    return b.done(name, parent, origin, 12.0)


# ================================================================ ONE ADMINISTRATIVE BLOCK, used six times
CU, CV = 4.6, 4.0


def office_face(cols, rows, plain):
    """Recessed offices on the ship's own grid, with calm armor bands where plain(row) says so."""
    def fill(s):
        for j, (v0, v1) in enumerate(zip(rows, rows[1:])):
            for i in range(0, len(cols) - 1):
                p = s.at((cols[i] + cols[i + 1]) / 2, (v0 + v1) / 2)
                if plain(j):
                    if i % 2 == 0:
                        s.b.patch([s.at(cols[i], v0), s.at(cols[min(i + 2, len(cols) - 1)], v0), s.at(cols[min(i + 2, len(cols) - 1)], v1), s.at(cols[i], v1)], s.N, pick(p, MIX), seam=.09)
                else:
                    u0, u1 = cols[i], cols[i + 1]
                    inner = (u0 + .5, u1 - .5, v0 + .75, v1 - .75)
                    s.ring((u0, u1, v0, v1), inner, 0, 0, ARMOR)
                    s.ring(inner, inner, 0, -1.1, WORN, reveal=True)
                    lit = lit_at(p, .66)
                    s.quad(*inner, -1.1, OLIVE)
                    for t in (-1, 1):
                        c = (u0 + u1) / 2 + t * .85
                        s.quad(c - .45, c + .45, (v0 + v1) / 2 - .35, (v0 + v1) / 2 + .35, -1.05, CABIN if lit else GLASS)
    return fill


b = Build()
hw, hh, hd = BLOCK_W / 2, BLOCK_H / 2, BLOCK_D / 2
cols, rows = split(-hw + 2.2, hw - 2.2, CU), split(-hh + 10, hh - 10, CV)
plain = lambda j: j % 13 in (0, 6, 12)
b.box((-hw + 2.2, -hd, -hh + 10), (hw - 2.2, hd, hh - 10), ARMOR, faces={"-y": office_face(cols, rows, plain), "+y": office_face(cols, rows, lambda j: j % 13 in (0, 1, 6, 11, 12))}, skip=("+x", "-x", "+z", "-z"))
for s in (-1, 1):                              # tapered armored buttresses frame each block, crown and foot battered back
    pro = lambda z, k: [Vector((s * (hw - 2.4), -hd * k - 1.6, z)), Vector((s * (hw - .15), -hd * k - 1.0, z)), Vector((s * (hw - .15), hd * k + 1.0, z)), Vector((s * (hw - 2.4), hd * k + 1.6, z))]
    zs = [-hh, -hh + 10, -hh + 11, -hh + 60, 0, hh - 60, hh - 11, hh - 10, hh]
    ks = [.62, 1, 1.06, 1.06, 1.06, 1.06, 1.06, 1, .62]
    b.skin([pro(z, k) for z, k in zip(zs, ks)], cap=(ARMOR, ARMOR))
    cap = lambda z, k: [Vector((-hw + 2.4, -hd * k, z)), Vector((hw - 2.4, -hd * k, z)), Vector((hw - 2.4, hd * k, z)), Vector((-hw + 2.4, hd * k, z))]
    b.skin([cap(s * (hh - 10), 1), cap(s * (hh - 5), .84), cap(s * hh, .62)], cap=(None, OLIVE))
    for y in (-8, 0, 8):                       # heat louvres on crown and foot
        for k in range(9):
            b.box((-16 + k * 4 - .5, y - 2.6, s * hh), (-16 + k * 4 + .5, y + 2.6, s * (hh + 1.5)), PALE)
for z in (-30, 30):                            # sodium band lamps, one per eleven decks
    b.box((-hw + 3, -hd - .5, z - .35), (hw - 3, -hd - .1, z + .35), LAMP)
block = b.mesh("AdministrativeBlock", uv_size=12.0)


def around_bays(x):
    """The same block with both launch bays cut out of it, for the central pair."""
    bm = bmesh.new()
    bm.from_mesh(block)
    cuts = [(Vector((s * 20.9 - x, 0, 0)), unit(0)) for s in (-1, 1)] + [(Vector((0, 2.4, 0)), unit(1))]
    cuts += [(Vector((0, 0, z + t * 16.9)), unit(2)) for z in BAY for t in (-1, 1)]
    for co, no in cuts:
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], dist=.001, plane_co=co, plane_no=no)
    gone = []
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(c.x + x) < 20.9 and c.y < 2.4 and any(abs(c.z - z) < 16.9 for z in BAY):
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    me = block.copy()
    me.name = "AdministrativeBlockCentral"
    bm.to_mesh(me)
    bm.free()
    return me


for k, x in enumerate(COLUMNS):
    place(f"AdministrativeBlock_{k + 1:02d}", around_bays(x) if abs(x) < 30 else block, root, (x, 0, 0))

# ================================================================ THE WALL'S SPINES: transit decks over and under every gate
b = Build()
X0, X1 = COLUMNS[0] - hw, COLUMNS[-1] + hw
for s in (-1, 1):
    def beam_section(x, k=1.0):
        zc = s * 77.5
        return [Vector((x, y * k, zc + s * z * k)) for y, z in ((-19, -11.2), (-21, -7), (-21, 6), (-14, 12.5), (14, 12.5), (21, 6), (21, -7), (19, -11.2))]
    for x0, x1 in ((GATE_X[0] - GATE_W - 5, GATE_X[0] + GATE_W + 5), (GATE_X[1] - GATE_W - 5, GATE_X[1] + GATE_W + 5)):
        b.skin([beam_section(x) for x in split(x0, x1, 8.6)])
        for y, d in ((-21, -1), (21, 1)):
            for k in range(30):
                x = x0 + 6 + k * (x1 - x0 - 12) / 29
                for z in (-3.2, .8):
                    window(b, x, y, s * 77.5 + s * z, d, lit_at((x, y, z), .7))
        for x in (x0 + 5, x1 - 5):
            b.hull(beam_section(x - 1.6, 1.05), beam_section(x + 1.6, 1.05), Vector((x, 0, s * 77.5)), OLIVE)
done(b, "TransitSpines")

# ================================================================ STARSHIP GATES
b = Build()
gate_lights = []
for g, gx in enumerate(GATE_X):
    for s in (-1, 1):                          # capture lip, lit square, corner hazard bars: the ship's own gate, larger
        b.box((gx - GATE_W - 3, -26, s * (GATE_H - 1)), (gx + GATE_W + 3, -20, s * (GATE_H + 3)), OLIVE, chamfer=.6)
        b.box((gx + s * GATE_W, -26, -GATE_H), (gx + s * (GATE_W + 3), -20, GATE_H), OLIVE, chamfer=.6)
        b.box((gx - GATE_W, -26.2, s * (GATE_H + .4)), (gx + GATE_W, -25.8, s * (GATE_H + 1.4)), LAMP)
        b.box((gx + s * (GATE_W + .4), -26.2, -GATE_H), (gx + s * (GATE_W + 1.4), -25.8, GATE_H), LAMP)
        for t in (-1, 1):
            for k in range(6):
                b.box((gx + t * (GATE_W - 1.5 - k * 2.4), -26.25, s * (GATE_H + 1.8)), (gx + t * (GATE_W - 2.8 - k * 2.4), -25.9, s * (GATE_H + 2.7)), OCHRE)
        for y in (-14, 0, 14):                 # approach strips on all four reveals
            b.box((gx - 52, y - .4, s * (GATE_H - .9)), (gx + 52, y + .4, s * (GATE_H - 1.2)), LAMP)
            b.box((gx + s * (GATE_W + .9), y - .4, -50), (gx + s * (GATE_W + .6), y + .4, 50), LAMP)
        b.box((gx + s * GATE_W, -20, -GATE_H - 1), (gx + s * (GATE_W + 2.2), 20, GATE_H + 1), ARMOR, skip=("+z", "-z"))
    for k in range(g + 1):                     # gate number, counted in lit squares
        b.box((gx - 4 * g + k * 8 - 2, -21.9, 80), (gx - 4 * g + k * 8 + 2, -21.4, 84), LAMP)
for k in range(3, 5):
    for i in range(k):
        x = 0 + (i - (k - 1) / 2) * 3.2
        z = BAY[1] + 14 if k == 4 else BAY[0] + 14
        b.box((x - .9, -24.1, z - .9), (x + .9, -23.5, z + .9), LAMP)
done(b, "GateFrames")

# ---------------------------------------------------------------- berth machinery
clamps, gangways, arms = [], [], []
FLIP_SHIP = Matrix.Rotation(SHIP_YAW, 4, "Z")
rest = lambda gx: Vector((gx, REST_Y, 0))
grip_y = REST_Y - (-63.0)                      # the ship's recessed flank channel, where the clamps bite
b = Build()                                    # one clamp, built for the +X side, face at the origin, reaching inwards along -X
b.box((8.0, -4.5, -5.5), (GATE_W - 43.2 + .5, 4.5, 5.5), OLIVE, chamfer=.6)
b.box((1.4, -2.6, -3.2), (8.4, 2.6, 3.2), STEEL, chamfer=.3)
for z in (-1, 1):
    b.box((.15, -2.2, z * .5), (2.0, 2.2, z * 2.15), WORN, chamfer=.3)
    b.box((0, -2.0, z * .7), (.3, 2.0, z * 1.95), OCHRE)
for k in range(5):
    b.box((9 + k * 2.6, -4.8, -5.8), (9.8 + k * 2.6, 4.8, 5.8), STEEL)
clamp_mesh = b.mesh("BerthClamp", uv_size=6)
CLAMP_TRAVEL = 11.0
b = Build()                                    # gangway: 20 m telescope ending in the shared collar, face at the origin
section = lambda x, w, h: [Vector((x, y * w, z * h)) for y, z in ((-1, -.7), (-.7, -1), (.7, -1), (1, -.7), (1, .7), (.7, 1), (-.7, 1), (-1, .7))]
b.skin([section(x, 1.75, 1.75) for x in split(.5, 13, 2.5)], cap=(None, None))
b.port((.5, 0, 0), (-1, 0, 0))
for k in range(6):
    b.hull(section(1.2 + k * 2.2, 1.9, 1.9), section(1.6 + k * 2.2, 1.9, 1.9), Vector((1.4 + k * 2.2, 0, 0)), STEEL)
for k in range(5):
    for y in (-1, 1):
        b.box((2.1 + k * 2.2, y * 1.70, -.35), (2.9 + k * 2.2, y * 1.80, .35), CABIN)
gang_mesh = b.mesh("Gangway", uv_size=6)
GANG_TRAVEL = 11.5
b = Build()
b.skin([section(x, 2.5, 2.5) for x in split(0, 14.5, 3)], cap=(None, None))
b.hull(section(-.4, 2.8, 2.8), section(.5, 2.8, 2.8), Vector((0, 0, 0)), OCHRE, (False, False))
for k in range(4):
    for y in (-1, 1):
        b.box((2.4 + k * 3, y * 2.45, -.4), (3.5 + k * 3, y * 2.56, .4), CABIN)
b.box((12.2, -4.5, -4.5), (15.5, 4.5, 4.5), OLIVE, chamfer=.5)
sleeve_mesh = b.mesh("GangwaySleeve", uv_size=6)
b = Build()                                    # inspection arm, hinged at the origin, folded flat along +Z
b.drum((0, 0, 0), (0, 1, 0), 2.2, 2.2, 4.4, STEEL, sides=20)
b.beam((0, 0, 1), (0, 0, 24), 2.0, 2.4, PALE)
b.beam((0, 1.5, 3), (0, 1.5, 22), .4, .4, STEEL)
b.drum((0, 0, 24.5), (0, 1, 0), 1.7, 1.7, 3.6, STEEL, sides=20)
b.beam((0, 0, 24), (-2.2, 0, 12), 1.4, 1.6, PALE)
b.box((-3.6, -2.0, 9.6), (-1.0, 2.0, 12.4), OLIVE, chamfer=.3)
b.box((-3.9, -1.7, 9.9), (-3.5, 1.7, 12.1), LAMP)
for y in (-1.2, 1.2):
    b.box((-3.2, y - .3, 7.8), (-1.6, y + .3, 9.7), OCHRE)
arm_mesh = b.mesh("InspectionArm", uv_size=6)
fixed_b = Build()
for g, gx in enumerate(GATE_X):
    P = rest(gx) + FLIP_SHIP.to_3x3() @ SHIP_PORT             # ship's port-side collar, now on the -X side
    for s in (1, -1):
        turn = 0 if s > 0 else math.pi
        for z in (-17.9, 17.9):
            ob = place(f"BerthClamp_{g + 1:02d}_{'PortHand' if s > 0 else 'StarboardHand'}_{'Upper' if z > 0 else 'Lower'}", clamp_mesh, root, (gx + s * (42.0 + CLAMP_TRAVEL), grip_y, z))
            ob.rotation_euler.z = turn
            clamps.append((ob, g, s))
            fixed_b.box((gx + s * (GATE_W - .2), grip_y - 6, z - 7), (gx + s * (GATE_W + 1.2), grip_y + 6, z + 7), STEEL, chamfer=.4)
    gang = place(f"Gangway_{g + 1:02d}", gang_mesh, root, (P.x - GANG_TRAVEL, P.y, 0))
    gang.rotation_euler.z = math.pi
    gangways.append((gang, g))
    empty(f"Port_{g + 1:02d}", gang, (0, 0, 0), 3, -90)
    sl = place(f"GangwaySleeve_{g + 1:02d}", sleeve_mesh, root, (P.x - GANG_TRAVEL - 1.2, P.y, 0))
    sl.rotation_euler.z = math.pi
    for s in (1, -1):
        for z in (38, -38):
            up = 1 if z > 0 else -1
            ob = place(f"InspectionArm_{g + 1:02d}_{'A' if s > 0 else 'B'}{'Upper' if z > 0 else 'Lower'}", arm_mesh, root, (gx + s * (GATE_W - 2.6), 10, z - up * 0))
            ob.rotation_euler = (0 if up > 0 else math.pi, 0, 0 if s > 0 else math.pi)
            arms.append((ob, g, s, up))
            fixed_b.box((gx + s * (GATE_W - 1.6), 5.5, z - 5), (gx + s * (GATE_W + 1), 14.5, z + 5), OLIVE, chamfer=.5)
done(fixed_b, "BerthMountings")

# ================================================================ LAUNCH BAYS: two furnished rooms for visiting craft
BX_, BZ_, BD = 9.0, 4.6, 24.0                  # half width, half height, depth
b = Build()
b2_ = Build()
FY = -22.9
hull_face = Side(b, Vector((0, -23.4, 0)), unit(0), unit(2), FORE, (-22, 22), (-90, 90))
FIELD = field_material()
bay_doors = []
for k, zc in enumerate(BAY):
    hole = (-BX_, BX_, zc - BZ_, zc + BZ_)
    hull_face.ring((-21, 21, zc - 17, zc + 17), (-19.5, 19.5, zc - 9.5, zc + 9.5), 0, .9, OLIVE)
    hull_face.ring((-19.5, 19.5, zc - 9.5, zc + 9.5), hole, .9, .9, ARMOR)
    for t in (-1, 1):                          # frame depth, built around the opening
        b.box((-21, -23.4, zc + t * BZ_), (21, -21.5, zc + t * 17), OLIVE, skip=("-y",))
        b.box((t * BX_, -23.4, zc - BZ_), (t * 21, -21.5, zc + BZ_), OLIVE, skip=("-y",))
    hull_face.ring(hole, hole, .9, -BD, [OLIVE, ARMOR, WORN, ARMOR], reveal=True)
    yb = -23.4 + BD
    hull_face.quad(*hole, -BD, PALE)
    fl, ce = zc - BZ_, zc + BZ_
    for t in (-1, 1):                          # door rails, field frame, ribs and lights
        b.box((-19, -24.9, zc + t * (BZ_ + .35)), (19, -24.2, zc + t * (BZ_ + .9)), STEEL)
        b.box((t * BX_, FY - .4, fl), (t * (BX_ - .4), FY + .4, ce), STEEL)
        b.box((t * (BX_ - .36), FY - .08, fl + .1), (t * (BX_ - .46), FY + .08, ce - .5), LAMP)
        for j in range(6):
            y = -19.5 + j * 3.9
            b.box((t * BX_, y - .25, fl), (t * (BX_ - .4), y + .25, ce), STEEL)
            b.box((t * (BX_ - .38), y - .12, fl + 2.4), (t * (BX_ - .48), y + .12, ce - 1), LAMP)
            b.box((t * 4.4 - 1.8, y - .2, ce - .02), (t * 4.4 + 1.8, y + .2, ce - .2), CABIN)
        for j in range(6):
            b.box((t * 6.1 - .1, -22 + j * 2.6, fl - .05), (t * 6.1 + .1, -20.8 + j * 2.6, fl + .02), LAMP)
        b.box((t * 5.4 - .1, -19, fl - .05), (t * 5.4 + .1, -8, fl + .02), OCHRE)
        b.box((-5.4, (-19 if t < 0 else -8) - .1, fl - .05), (5.4, (-19 if t < 0 else -8) + .1, fl + .02), OCHRE)
        b.box((t * 8.9, -9.5, ce - 1.35), (t * 8.3, yb, ce - .95), STEEL)
        b.box((t * 3.0 - .75, yb, fl), (t * 3.0 + .75, yb - .25, fl + 2.45), OCHRE)     # crew doors
        b.box((t * 3.0 - .58, yb, fl), (t * 3.0 + .58, yb - .32, fl + 2.25), STEEL)
        for j in range(4):
            b.box((t * 8.6, -6.5 + j * 1.2, fl), (t * 7.8, -5.45 + j * 1.2, fl + 2.1), OLIVE if j % 2 else WORN)
        for j in range(2):                     # cargo waiting for its paperwork
            b.box((t * 6.8 - 1, -1.6 - j * 0, fl + j * 1.25), (t * 6.8 + 1, .3, fl + 1.2 + j * 1.25), (ARMOR, WORN)[j])
            b.box((t * 6.8 - 1.03, -.8, fl + j * 1.25), (t * 6.8 + 1.03, -.65, fl + 1.23 + j * 1.25), OCHRE)
            z = fl + j * 1.25                  # corner posts, runners, a tag and its reading lamp on every crate
            for x in (-1, 1):
                b.box((t * 6.8 + x * .94 - .08, -1.65, z), (t * 6.8 + x * .94 + .08, -1.5, z + 1.2), STEEL)
                for y in (-1.2, .05):
                    b.box((t * 6.8 + x * 1.0, y - .05, z + .12), (t * 6.8 + x * 1.045, y + .05, z + 1.08), STEEL)
            for u in (.08, 1.10):
                b.box((t * 6.8 - .86, -1.65, z + u - .05), (t * 6.8 + .86, -1.56, z + u + .05), STEEL)
            b.box((t * 6.8 - t * .62 - .16, -1.63, z + .45), (t * 6.8 - t * .62 + .16, -1.58, z + .80), PALE)
            b.box((t * 6.8 - t * .62 - .10, -1.645, z + .68), (t * 6.8 - t * .62 + .10, -1.60, z + .73), LAMP if j else OCHRE)
        for j in range(4):                     # locker doors: seam, handle, vents, number squares
            y = -6.5 + j * 1.2
            b.box((t * 7.81, y + .50, fl + .08), (t * 7.785, y + .54, fl + 2.02), SHADOW)
            for v in (.33, .72):
                b.box((t * 7.81, y + v - .03, fl + 1.0), (t * 7.76, y + v + .03, fl + 1.22), STEEL)
                for i in range(3):
                    b.box((t * 7.81, y + v - .13, fl + 1.62 + i * .09), (t * 7.785, y + v + .13, fl + 1.66 + i * .09), SHADOW)
            for i in range(j + 1):
                b.box((t * 7.81, y + .12 + i * .13, fl + 1.90), (t * 7.78, y + .20 + i * .13, fl + 1.98), LAMP)
        # hand trolley with small cases, parked clear of the landing square
        x, y = t * 6.75, -3.45
        b.box((x - .42, y - .75, fl + .16), (x + .42, y + .75, fl + .24), STEEL, chamfer=.02)
        for u in (-.33, .33):
            for v in (-.58, .58):
                b.drum((x + u, y + v, fl + .09), (1, 0, 0), .09, .09, .07, SHADOW, sides=14)
            b.box((x + u - .025, y - .73, fl + .24), (x + u + .025, y - .68, fl + 1.02), STEEL)
        b.box((x - .36, y - .74, fl + .98), (x + .36, y - .67, fl + 1.04), OCHRE)
        for u, v, w, d, h, z, m in ((-.02, -.28, .66, .56, .42, .24, OLIVE), (.03, .36, .60, .52, .34, .24, WORN), (-.05, -.24, .46, .42, .28, .66, PALE)):
            b.box((x + u - w / 2, y + v - d / 2, fl + z), (x + u + w / 2, y + v + d / 2, fl + z + h), m, chamfer=.03)
            b.box((x + u - w / 2 - .012, y + v - .04, fl + z + .02), (x + u + w / 2 + .012, y + v + .04, fl + z + h - .02), OCHRE if m != OLIVE else STEEL)
        # crew door: number squares, call panel, extinguisher
        for i in range(k + 1):
            b.box((t * 3.0 - .3 + i * .22, yb - .27, fl + 2.31), (t * 3.0 - .16 + i * .22, yb - .245, fl + 2.40), LAMP)
        b.box((t * 4.05 - .13, yb - .10, fl + 1.15), (t * 4.05 + .13, yb, fl + 1.55), SHADOW)
        b.box((t * 4.05 - .08, yb - .115, fl + 1.38), (t * 4.05 + .08, yb - .095, fl + 1.48), LAMP)
        b.drum((t * 4.75, yb - .14, fl + .95), (0, 0, 1), .10, .10, .52, OCHRE, sides=18)
        b.drum((t * 4.75, yb - .14, fl + 1.25), (0, 0, 1), .05, .03, .12, STEEL, sides=14)
        b.box((t * 4.75 - .16, yb - .05, fl + .70), (t * 4.75 + .16, yb, fl + 1.34), OLIVE)
        # wall: kick band, seams, conduits, and the hazard line in front of the cargo
        for x0, x1 in ((3.78, 8.6), (.02, 2.22)):
            b.box((t * x0, yb - .035, fl), (t * x1, yb, fl + .92), OLIVE)
            b.box((t * x0, yb - .055, fl + .92), (t * x1, yb, fl + .98), STEEL)
        for x in (1.1, 2.22, 3.78, 5.4):
            b.box((t * x - .02, yb - .03, fl + .98), (t * x + .02, yb, fl + 4.0), SHADOW)
        for i, m in enumerate((STEEL, OCHRE, STEEL)):
            b.box((t * .02, yb - .14, fl + 3.05 + i * .17), (t * 8.6, yb - .04, fl + 3.14 + i * .17), m)
        for x in (1.1, 2.6, 4.1, 5.6, 7.1):
            b.box((t * x - .05, yb - .17, fl + 2.98), (t * x + .05, yb, fl + 3.55), OLIVE)
        for i in range(7):
            b.box((t * (5.55 + i * .36), -2.02, fl - .05), (t * (5.73 + i * .36), -1.86, fl + .015), OCHRE)
    b.box((-BX_, FY - .4, ce), (BX_, FY + .4, ce - .4), STEEL)
    b.box((-.95, yb - .95, fl), (.95, yb - .30, fl + .92), OLIVE, chamfer=.04)            # registry counter between the doors, where cargo is signed for
    b.box((-1.02, yb - 1.0, fl + .92), (1.02, yb - .28, fl + .98), PALE)
    for x in (-.55, .05, .60):
        b.box((x - .20, yb - .62, fl + .98), (x + .20, yb - .55, fl + 1.30), SHADOW)
        b.box((x - .16, yb - .64, fl + 1.03), (x + .16, yb - .615, fl + 1.25), LAMP if x < .5 else CABIN)
    b.box((-8.6, -9.6, ce - 1.0), (8.6, -8.9, ce - .4), OCHRE)                             # crane
    b.box((3, -9.9, ce - 1.4), (4.6, -8.6, ce - .3), STEEL)
    b.box((-6.5, yb - 2.4, fl + 4.0), (6.5, yb, fl + 4.35), OLIVE)                         # control room over the doors
    b.box((-6.5, yb - 2.4, fl + 4.35), (6.5, yb - 2.2, fl + 5.1), ARMOR)
    b.box((-6.5, yb - 2.4, fl + 6.9), (6.5, yb, fl + 7.5), ARMOR)
    for j in range(8):
        x = -6.4 + j * 12.8 / 7
        b.box((x - .1, yb - 2.42, fl + 5.05), (x + .1, yb - 2.2, fl + 6.95), OLIVE)
        if j < 7:
            b.box((x + .3, yb - 2.0, fl + 5.0), (x + 1.4, yb - 1.7, fl + 5.15), LAMP)
            b.box((x + .3, yb - .1, fl + 5.4), (x + 1.5, yb - .02, fl + 6.4), CABIN if j % 2 else LAMP)
    xs, zs = split(-BX_ + .46, BX_ - .46, 4.5), split(fl + .04, ce - .46, 4.5)
    sheet(f"BayField_{k + 1:02d}", [[Vector((x, FY, z)) for x in xs] for z in zs], FIELD, root)
    for sx, n in ((1, "Port"), (-1, "Starboard")):
        d = Build()
        d.box((sx * .04, -24.75, fl - .2), (sx * (BX_ + .25), -24.35, ce + .2), WORN)
        for x in split(.5, 9, 1.7):
            d.box((sx * (x - .18), -24.85, fl), (sx * (x + .18), -24.3, ce), STEEL)
        for z in split(fl + .3, ce - .3, 1.7):
            d.box((sx * .3, -24.83, z - .18), (sx * 9, -24.32, z + .18), STEEL)
        d.box((sx * .04, -24.88, fl), (sx * .34, -24.3, ce), OCHRE)
        bay_doors.append((done(d, f"BayDoor_{k + 1:02d}_{n}", (sx * 4.6, -24.55, zc)), k, sx))
done(b, "LaunchBays")

# ================================================================ SENSOR TOWERS at strict intervals, all turning together
b = Build()
tb = lambda z, r, c: [Vector((p.x, p.z, z)) for p in octagon(r, r, c, 0)]
b.skin([tb(0, 6.5, 1.6), tb(10, 5.6, 1.5), tb(22, 4.6, 1.3), tb(24, 4.2, 1.2)], cap=(None, OLIVE))
b.drum((0, 0, 24.6), (0, 0, 1), 4.2, 4.2, 1.2, STEEL, sides=28)
for d in (-1, 1):
    for z in (6, 10, 14):
        window(b, 0, d * (6.5 - z * .09 - .02), z, d, True)
tower = b.mesh("SensorTower", uv_size=8)
b = Build()
side = lambda x, k: [Vector((x, y * k, 5 + (z - 5) * k)) for y, z in ((-4.2, 3.4), (-3.4, 1.4), (3.2, 1.4), (4.4, 3.6), (3.4, 7.4), (-2.6, 8.4), (-4.2, 7))]
b.drum((0, 0, .7), (0, 0, 1), 4.0, 3.6, 1.4, STEEL, sides=28)
b.skin([side(-3.4, .88), side(-2.8, 1), side(2.8, 1), side(3.4, .88)], cap=(ARMOR, ARMOR))
b.box((-2.4, -4.6, 3), (2.4, -3.8, 7.4), GLASS)
for k in range(5):
    b.box((-2.5, -4.7, 3.1 + k * 1.05), (2.5, -4.4, 3.25 + k * 1.05), STEEL)
for s in (-1, 1):
    b.drum((s * 5.2, -.2, 5), (0, -1, 0), 1.7, 2.1, 5.4, OLIVE, sides=20)
    b.drum((s * 3.6, 0, 5), (1, 0, 0), 1, 1, 1.4, STEEL, sides=14)
    b.drum((s * 5.2, -3.1, 5), (0, -1, 0), 2.4, 2.4, .9, STEEL, sides=20)
    b.drum((s * 5.2, -3.6, 5), (0, -1, 0), 2.0, 2.0, .12, LAMP, sides=20)
b.beam((0, 0, 8), (0, 0, 15), .3, .3, STEEL)
head = b.mesh("SensorHead", uv_size=8)
heads = []
n = 0
for x in COLUMNS:
    for s in (1, -1):
        n += 1
        t = place(f"SensorTower_{n:02d}", tower, root, (x, 0, s * hh))
        h = place(f"SensorHead_{n:02d}", head, root, (x, 0, s * (hh + 25.2)))
        if s < 0:
            t.rotation_euler.y = h.rotation_euler.y = math.pi
        heads.append(h)

# ================================================================ POWER, STORES AND GUNS BEHIND THE WALL
b = Build()                                    # one service module: reactor cask, coolant louvres, stores
ring8 = lambda y, r: [Vector((p.x, y, p.z)) for p in octagon(r, r, r * .32, 0)]
b.skin([ring8(22, 13), ring8(26, 15), ring8(34, 15), ring8(42, 15), ring8(50, 15), ring8(55, 12.5)], cap=(None, OLIVE))
for y in (27, 38.5, 49.5):
    b.hull(ring8(y - .8, 15.5), ring8(y + .8, 15.5), Vector((0, y, 0)), STEEL, (False, False))
for s in (-1, 1):
    for k in range(9):
        b.box((s * 14.8, 29 + k * 2.1, -8), (s * 19.5, 29.5 + k * 2.1, 8), PALE)
    b.box((s * 14.8, 28, -9), (s * 20, 48, -8), OLIVE)
    b.box((s * 14.8, 28, 8), (s * 20, 48, 9), OLIVE)
    b.box((-9, 30, s * 15), (9, 48, s * 17), OLIVE, chamfer=.4)
    for k in range(3):
        b.box((-7, 32 + k * 5.4, s * 17), (7, 35.4 + k * 5.4, s * 17.6), WORN)
b.drum((0, 56, 0), (0, 1, 0), 6, 5, 3, STEEL, sides=28)
b.drum((0, 57.6, 0), (0, 1, 0), 3.4, 3.4, .3, LAMP, sides=28)
service = b.mesh("ServiceModule", uv_size=8)
k = 0
for x in COLUMNS:
    for z in (-44, 0, 44):
        k += 1
        place(f"ServiceModule_{k:02d}", service, root, (x, 0, z))
b = Build()                                    # defence: the ship's square twin lances, one pair on each block
b.box((-4, -4, -.5), (4, 4, 1), OLIVE, chamfer=.4)
b.drum((0, 0, 1.4), (0, 0, 1), 3.4, 3.2, .9, STEEL, sides=24)
prof = lambda x, k: [Vector((x, y * k, 3.4 + (z - 3.4) * k)) for y, z in ((-3.4, 2.6), (-2.6, 1.8), (3, 1.8), (3.6, 3), (2.4, 5), (-1.2, 5))]
b.skin([prof(-3, .78), prof(-2.4, 1), prof(2.4, 1), prof(3, .78)], cap=(ARMOR, ARMOR))
for s in (-1, 1):
    b.box((s * 1.4 - .4, -10, 3.0), (s * 1.4 + .4, -3, 3.8), WORN)
    for j in range(4):
        b.box((s * 1.4 - .6, -9.4 + j * 1.3, 2.8), (s * 1.4 + .6, -8.8 + j * 1.3, 4.0), STEEL)
    b.box((s * 1.4 - .2, -10.05, 3.2), (s * 1.4 + .2, -9.9, 3.6), LAMP)
gun = b.mesh("RegistryLance", uv_size=6)
muzzles = 0
for x in COLUMNS:
    for z in (-70, 70):
        R = Matrix((unit(0), unit(2), FORE)).transposed() if z > 0 else Matrix((-unit(0), -unit(2), FORE)).transposed()
        ob = place(f"RegistryLance_{muzzles // 2 + 1:02d}", gun, root, (x, -hd - .4, z))
        ob.rotation_euler = R.to_euler()       # barrels lie along the wall at rest, clear of the gates
        for s in (-1, 1):
            muzzles += 1
            empty(f"Muzzle_{muzzles:02d}", ob, (s * 1.4, -10.1, 3.4), 3)
b = Build()                                    # escape pods in strict rows on the back of every block: 24 seats each
f = None
escape = []
for x in COLUMNS:
    f = Side(b, Vector((0, hd, 0)), unit(0), unit(2), AFT, (0, 0), (0, 0))
    for z in (-64, -22, 22, 64):
        for i in range(8):
            if abs((i - 3.5) * 4.6) < 1:
                continue
            u = x + (i - 3.5) * 4.6
            q = lambda h: (u - h, u + h, z - h, z + h)
            f.ring(q(1.9), q(1.5), .1, .45, OLIVE)
            f.ring(q(1.5), q(1.2), .3, .3, OCHRE)
            f.quad(*q(1.2), .35, PALE)
            escape.append((Vector((u, hd + .5, z)), AFT))
for s, m in ((1, RED), (-1, GREEN)):           # running lights at the two ends, white behind
    for z in (-60, 0, 60):
        b.box((s * (X1 - .1), -8.2, z - .3), (s * (X1 + .3), -7.6, z + .3), m)
        b.box((s * (X1 - 6), hd + 1.6, z - .3), (s * (X1 - 5.4), hd + 2.2, z + .3), CABIN)
done(b, "EscapeHatchesAndLights")
nozzle_marks("Escape", escape, root, 3)

# ================================================================ GAME DATA


def hb(n, a, c, parent=root):
    """Collision box given in station space, whatever way its moving parent is turned."""
    ob = helper_box("Collision_" + n, a, c, parent)
    if parent.type == "MESH":
        back = parent.rotation_euler.to_matrix().inverted()
        ob.location = back @ ob.location
        ob.rotation_euler = back.to_euler()
    return ob


for k, x in enumerate(COLUMNS):
    if abs(x) > 30:
        hb(f"Block_{k + 1:02d}", (x - hw, -hd - 1.5, -hh), (x + hw, hd + 1.5, hh + 1.5))
    hb(f"Service_{k + 1:02d}", (x - 20, hd, -62), (x + 20, 58, 62))
    for s in (-1, 1):
        hb(f"Tower_{k + 1:02d}{'U' if s > 0 else 'L'}", (x - 8, -6.5, s * hh), (x + 8, 6.5, s * (hh + 41)))
c_lo, c_hi = -46, 46                           # the central pair, open at both bays
hb("Centre_Top", (c_lo, -hd - 1.5, BAY[0] + BZ_), (c_hi, hd + 1.5, hh + 1.5))
hb("Centre_Middle", (c_lo, -hd - 1.5, BAY[1] + BZ_), (c_hi, hd + 1.5, BAY[0] - BZ_))
hb("Centre_Foot", (c_lo, -hd - 1.5, -hh - 1.5), (c_hi, hd + 1.5, BAY[1] - BZ_))
for k, zc in enumerate(BAY):
    for s, n in ((1, "Port"), (-1, "Starboard")):
        hb(f"Bay_{k + 1:02d}_{n}", (s * (BX_ - .5), -23.4, zc - BZ_), (s * 46, hd + 1.5, zc + BZ_))
        hb(f"Bay_{k + 1:02d}_Lockers_{n}", (s * 7.76, -6.5, zc - BZ_), (s * 8.6, -1.85, zc - BZ_ + 2.1))
        hb(f"Bay_{k + 1:02d}_Trolley_{n}", (s * 6.75 - .44, -4.2, zc - BZ_), (s * 6.75 + .44, -2.7, zc - BZ_ + 1.04))
    hb(f"Bay_{k + 1:02d}_Back", (-BX_, -23.4 + BD - 2.4, zc - BZ_), (BX_, hd + 1.5, zc + BZ_))
    helper_box(f"Trigger_{k + 3:02d}", (-BX_ + .6, -22, zc - BZ_), (BX_ - .6, -4, zc + BZ_ - 1), root)
for g, gx in enumerate(GATE_X):
    for s, n in ((1, "Top"), (-1, "Foot")):
        hb(f"Gate_{g + 1:02d}_{n}", (gx - GATE_W - 5, -26.3, s * (GATE_H - 1.2)), (gx + GATE_W + 5, 21, s * 90))
        hb(f"Gate_{g + 1:02d}_{'A' if s > 0 else 'B'}", (gx + s * (GATE_W - .2), -26.3, -GATE_H), (gx + s * (GATE_W + 5), 21, GATE_H))
    helper_box(f"Trigger_{g + 1:02d}", (gx - 58, -20, -58), (gx + 58, 45, 58), root)
for ob, g, s in clamps:
    p = ob.location
    hb(ob.name, (p.x, p.y - 4.8, p.z - 5.8), (p.x + s * (GATE_W - 43.2), p.y + 4.8, p.z + 5.8), ob)
for ob, g in gangways:
    p = ob.location
    hb(ob.name, (p.x, p.y - 1.9, -1.9), (p.x - 13, p.y + 1.9, 1.9), ob)
for ob, g, s, up in arms:
    p = ob.location
    hb(ob.name, (p.x + s * 2.2, p.y - 2.2, p.z - up * 2), (p.x - s * 4, p.y + 2.2, p.z + up * 26.2), ob)
for ob, k, sx in bay_doors:
    p = ob.location
    hb(ob.name, (p.x - 4.65, p.y - .35, p.z - BZ_ - .2), (p.x + 4.65, p.y + .35, p.z + BZ_ + .2), ob)
CRAFT_LOW = -3.895
berths = []
for g, gx in enumerate(GATE_X):                # starships enter nose first, so -Y of each frame points along +Y
    berths.append([rest(gx), rest(gx) + Vector((0, -190, 0)), rest(gx) + Vector((0, -420, 60))])
for zc in BAY:
    r = Vector((0, -13.5, zc - BZ_ - CRAFT_LOW + .03))
    berths.append([r, r + Vector((0, -70, .5)), r + Vector((0, -150, 14))])
for k, spots in enumerate(berths):
    for n, p in zip(("Rest", "Approach", "Hold"), spots):
        empty(f"Dock_{k + 1:02d}_{n}", root, p, 12 if k < 2 else 4, 180)

# ================================================================ CLIPS AND EXPORT
for h in heads:                                # every head keeps the same bearing at the same moment
    rest_z = h.rotation_euler.z
    s = 1 if h.location.z > 0 else -1
    key(h, "rotation_euler", 2, [(t, rest_z + s * math.radians(50) * math.sin(2 * math.pi * (t - 1) / FRAMES)) for t in range(1, FRAMES + 2, 6)])
    bake(h, "SearchlightSweep")
for ob, g, s in clamps:
    one_shot(ob, f"Berth_{g + 1:02d}_Clamps", "location", 0, -s * (CLAMP_TRAVEL + 1.17), 61)   # stops 3 cm off the flank plate
for ob, g in gangways:
    one_shot(ob, f"Berth_{g + 1:02d}_Gangway", "location", 0, GANG_TRAVEL, 91)
for ob, g, s, up in arms:                      # swings out over the ship's shoulder without touching it
    rest_y = ob.rotation_euler.y
    one_shot(ob, f"Berth_{g + 1:02d}_Arms", "rotation_euler", 1, -math.radians(38), 91)
for ob, k, sx in bay_doors:
    one_shot(ob, f"BayDoor_{k + 1:02d}_Open", "location", 0, sx * 9.4, 61)
export("central_registry.glb", root, FRAMES + 1)
station = [o for o in visible(root.children_recursive)]
solid = [o for o in station if not o.name.startswith("BayField_")]
print("BUILD station triangles", triangles(station), "materials", len({p.material_index for o in station for p in o.data.polygons}))
pts = [o.matrix_world @ v.co for o in station for v in list(o.data.vertices)[::3]]
print("size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 1) for i in range(3)])

# ================================================================ VEHICLES FOR CHECKS AND PICTURES, not exported


def bring(name):
    have = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, name + ".glb"))
    new = [o for o in bpy.data.objects if o not in have]
    for o in new:
        o.hide_render = o.name.startswith(("Collision_", "Trigger_"))
    top = next(o for o in new if o.parent is None)
    top.rotation_mode = "XYZ"
    return top


def twin(top):
    copies = {}
    for o in [top, *top.children_recursive]:
        c = o.copy()
        copies[o] = c
        bpy.context.collection.objects.link(c)
    for o, c in copies.items():
        if o.parent in copies:
            c.parent, c.matrix_parent_inverse = copies[o.parent], o.matrix_parent_inverse.copy()
    return copies[top]


ship = bring("standing_order")
craft = bring("second_notice")
meshes = lambda top: [o for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_", "BayField"))]


def put(top, p, yaw=math.pi):
    top.location, top.rotation_euler = p, (0, 0, yaw)
    bpy.context.view_layer.update()


if CHECKS:
    play(1)
    walls = tree([o for o in solid if not o.name.startswith("BayDoor")])
    solids = tree([o for o in root.children_recursive if o.name.startswith("Collision_") and "BayDoor" not in o.name])
    for k in (0, 1):
        r, a, h = berths[k]
        for i, p in enumerate([h.lerp(a, j / 3) for j in range(3)] + [a.lerp(r, j / 12) for j in range(13)]):
            put(ship, p)
            report(f"berth {k + 1} step {i}", tree(meshes(ship)), ("station", walls), ("collision meshes", solids))
        near = min(walls.find_nearest(o.matrix_world @ v.co)[3] or 99 for o in meshes(ship) for v in list(o.data.vertices)[::9])
        print("BERTH", k + 1, "smallest gap at rest with everything stowed %.1f m" % near)
    for clip in ("Clamps", "Gangway", "Arms"):
        for f in (31, 61, 91):
            play(f, f"Berth_02_{clip}")
            moving = [o for o in station if o.name.startswith({"Clamps": "BerthClamp_02", "Gangway": "Gangway_02", "Arms": "InspectionArm_02"}[clip])]
            print("  ", clip, f, "at", [round(v, 2) for v in moving[0].matrix_world.translation], [round(v, 2) for v in moving[0].rotation_euler])
            report(f"{clip} f{f}", tree(moving), ("berthed ship", tree(meshes(ship))))
            if f == 91:
                t_ = tree(meshes(ship))
                print("  ", clip, "closest to the ship %.2f m" % min(t_.find_nearest(o.matrix_world @ v.co)[3] or 99 for o in moving for v in o.data.vertices))
    play(1)
    for k in (2, 3):
        r, a, h = berths[k]
        play(61, f"BayDoor_{k - 1:02d}_Open")
        everything = tree(solid)
        for i, p in enumerate([h.lerp(a, j / 3) for j in range(3)] + [a.lerp(r, j / 16) for j in range(17)]):
            put(craft, p)
            report(f"bay {k - 1} step {i}", tree(meshes(craft)), ("station", everything), ("collision meshes", solids))
    print("CHECKS DONE")

# ================================================================ RENDERS
space_scene()
scene.camera.data.clip_end = 5000
bpy.ops.object.select_all(action="DESELECT")
for top in (ship, craft):
    for o in [top, *top.children_recursive]:
        o.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "central_registry.blend"))
for top in (ship, craft):
    for o in [top, *top.children_recursive]:
        o.hide_set(False)
ship2 = twin(ship)
put(ship, berths[0][0])
put(ship2, berths[1][0])
put(craft, berths[2][0].lerp(berths[2][1], .72))
for gx in GATE_X:
    for y, e in ((-10, 90000), (12, 90000)):
        light("Gate glow", "POINT", e, SODIUM, loc=(gx, y, 40), shadow_soft_size=16)
        light("Gate glow", "POINT", e, SODIUM, loc=(gx, y, -40), shadow_soft_size=16)
for zc in BAY:
    light("Bay glow", "POINT", 9000, (1, .86, .55), loc=(0, -14, zc + 2.5), shadow_soft_size=1.5)
views = {"15_station_hero": ((.62, -1.0, .34), 40, False), "16_station_top": ((0, -.02, 1), 55, True), "17_station_docked": ((-.50, -1.0, .22), 44, True)}
for name, (d, lens, docked) in views.items():
    if ONLY is None or name in ONLY:
        for top in (ship, ship2, craft):
            for o in top.children_recursive:
                if o.type == "MESH" and not is_helper(o):
                    o.hide_render = not docked
        play(91, "BayDoor_01_Open", *([f"Berth_{g:02d}_{c}" for g in (1, 2) for c in ("Clamps", "Gangway")] if docked else []))
        fit(d, station, lens, (0, 0, 0) if "top" in name else None)
        render(name)
if ONLY is None or "18_station_berth" in ONLY:
    for top in (ship, ship2, craft):
        for o in top.children_recursive:
            if o.type == "MESH" and not is_helper(o):
                o.hide_render = False
    put(ship2, berths[1][0].lerp(berths[1][1], .55))
    play(61, "BayDoor_01_Open")
    look((GATE_X[1] - 205, -330, 105), (GATE_X[1] - 12, -20, -6), 40)
    render("18_station_berth")
print("ALL DONE")
