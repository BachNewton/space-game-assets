"""Builds the medical bay of Oathkeeper's Anvil: a warm ward round a low hearth lamp, where every bed has a place for a friend.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_medical_bay.py
      optional, after `--`: --only 64_medical_bay, --out DIR, --draft

Writes oathkeepers_anvil_medical_bay.glb and renders 64 and 65. Origin at the middle of the floor, forward is -Y, metres.
That point is (0, -18.4, 13.5) in the ship's own coordinates, between the inner ends of the two crew airlocks; Ship_Origin marks
where the ship's origin lies. Four ward beds, one longer bed for visitors of other shapes, a treatment bed with a sliding
scanner arch, and an isolation room for surgery behind its own door.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rooms import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
GLASS = bay_glass()
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .15


def paint(name, *a):
    MATS.append(material(name, *a))
    return len(MATS) - 1


CLAY = paint("Pale clay enamel", (.52, .435, .355), 0, .55)
LINEN = paint("Woven blanket", (.235, .060, .038), 0, .92)
SHEET = paint("Bed linen", (.66, .585, .49), 0, .88)
TILE = paint("Fired floor tile", (.215, .150, .115), 0, .62)
CALM = paint("Scanner light", (1.0, .62, .30), 0, .5, 3.0)
root = empty("OathkeepersAnvilMedicalBay", 2)
W, D, H = 5.6, 4.9, 2.70
FL, CE = frame((0, 0, 0), Z, Y), frame((0, 0, H), -Z, Y)
IX, IY = 2.35, -1.15                                                           # isolation room: its inner corner
DX = -.2                                                                       # ward door, aft

# ---------------------------------------------------------------- shell
bm = bmesh.new()
block(bm, (-W, W), (-D, D), (-.25, -.02), SOOT, 0)
for i in range(10):
    for j in range(9):
        plate(bm, FL, (i - 4.5) * 1.12, (j - 4) * 1.088, 1.09, 1.06, .012, TILE, .010, base=-.02)
for s in (-1, 1):
    f = frame((s * W, 0, 0), -s * X, Z)
    block(bm, (s * W, s * (W + .15)), (-D, D), (0, H), IRON, 0)
    for k in range(4):                                                         # soft panels: iron to knee height, clay above, a brass line between
        y = (k - 1.5) * 2.45
        plate(bm, f, y, .42, 2.36, .80, .05, SCORCH, .02, base=0)
        plate(bm, f, y, 1.68, 2.36, 1.58, .05, CLAY, .03, base=0)
    plate(bm, f, 0, .86, 2 * D, .04, .07, BRASS, .008, base=0)
    for y in (-D + .1, -2.45, 0, 2.45, D - .1):
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W, 0), (W - .13, 0), (W - .13, 1.95), (W - .60, H - .13), (W - .60, H), (W, H))] for d in (-.075, .075)], SCORCH)
for s in (-1, 1):
    n = -s * Y
    f = frame((0, s * D, 0), n, Z)
    if s < 0:
        block(bm, (-W, W), (-D - .15, -D), (0, H), IRON, 0)
        spans = [(-W, -2.8), (-2.8, 0), (0, IX), (IX, W)]
    else:
        block(bm, (-W, DX - .78), (D, D + .15), (0, H), IRON, 0)
        block(bm, (DX + .78, W), (D, D + .15), (0, H), IRON, 0)
        block(bm, (DX - .8, DX + .8), (D, D + .42), (2.24, H), IRON, 0)
        block(bm, (DX - .8, DX + .8), (D - .02, D + .44), (-.05, .012), BRASS, 0)
        for a, b in ((DX - .95, DX - .78), (DX + .78, DX + 2.5)):
            block(bm, (a, b), (D + .30, D + .42), (0, H), IRON, 0)
        spans = [(-W, DX - .98), (DX + .98, 3.3), (3.3, W)]
    for a, b in spans:
        u = (f.inverted() @ Vector(((a + b) / 2, s * D, 0))).x
        plate(bm, f, u, .42, b - a - .08, .80, .05, SCORCH, .02, base=0)
        plate(bm, f, u, 1.68, b - a - .08, 1.58, .05, CLAY, .03, base=0)
        plate(bm, f, u, .86, b - a - .02, .04, .07, BRASS, .008, base=0)
    if s > 0:
        u = (f.inverted() @ Vector((DX, D, 0))).x
        for q, w, v, h in ((-.86, .18, 1.14, 2.36), (.86, .18, 1.14, 2.36), (0, 1.9, 2.36, .20)):
            plate(bm, f, u + q, v, w, h, .09, OX, .03, base=0)
block(bm, (-W, W), (-D, D), (H, H + .12), IRON, 0)
for i in range(5):                                                             # ceiling: clay coffers between iron ribs, light washing out from behind them
    y = (i - 2) * 1.96
    plate(bm, CE, 0, y, 2 * W - 1.3, 1.66, .05, CLAY, .03, base=0)
    if i < 4:
        block(bm, (-W + .5, W - .5), (y + .98 - .10, y + .98 + .10), (H - .15, H), SCORCH, .02)
        for x in (-3.3, 0, 3.3):
            plate(bm, CE, x, y + .98, 1.9, .10, .175, WINDOW, .01, base=.1)
finish(bm, "MedicalRoom", root)

# ---------------------------------------------------------------- isolation and surgery, behind its own door
bm = bmesh.new()
IDY = -3.0                                                                     # its door, in the wall that faces the ward


def screen_wall(p, q, skip=()):
    """Clay to waist height, armoured glass above, iron posts. skip lists spans left open, as distances along the wall."""
    p, q = Vector(p), Vector(q)
    run = (q - p).normalized()
    L = (q - p).length
    side = run.cross(Z)
    cuts = [0, *[v for span in skip for v in span], L]
    box_ = lambda a, b, z0, z1, t, mat: skin(bm, [[p + run * c + side * d + Vector((0, 0, z)) for c, d in ((a, -t), (b, -t), (b, t), (a, t))] for z in (z0, z1)], mat)
    for a, b in zip(cuts[::2], cuts[1::2]):
        box_(a, b, 0, .95, .05, CLAY)
        box_(a, b, .95, 1.0, .06, BRASS)
        box_(a, b, 1.0, 2.2, .018, GLASS)
        n = max(1, round((b - a) / 1.0))
        for i in range(n + 1):
            c = min(max(a + (b - a) * i / n, a + .04), b - .04)
            box_(c - .04, c + .04, 0, 2.24, .07, IRON)
    box_(0, L, 2.2, H, .06, SCORCH)


screen_wall((IX, IY, 0), (W, IY, 0))
screen_wall((IX, -D, 0), (IX, IY, 0), [(D + IDY - .60, D + IDY + .60)])
f = frame((IX - .06, IDY, 0), -X, Z)
for q in (-.66, .66):
    plate(bm, f, q, 1.10, .10, 2.20, .06, OX, .02, base=0)
plate(bm, f, 0, 2.40, .70, .10, .05, GREEN, .02, base=0)
finish(bm, "IsolationWalls", root)
bm = bmesh.new()
m = frame((0, 0, 0), -X, Z)
for fr in (m, m @ Matrix.Rotation(math.pi, 4, "Y")):
    for u, v, w, h in ((0, -.62, 1.22, .92), (0, 1.02, 1.22, .12), (-.56, .40, .10, 1.14), (.56, .40, .10, 1.14)):
        plate(bm, fr, u, v, w, h, .035, SCORCH if v != -.62 else CLAY, .01, base=0)
    plate(bm, fr, 0, -.14, 1.22, .05, .045, BRASS, .008, base=0)
    plate(bm, fr, .44, .0, .05, .40, .08, BRASS, .012, base=0)
skin(bm, [[Vector((d, y, z)) for y, z in ((-.52, -.12), (.52, -.12), (.52, .97), (-.52, .97))] for d in (-.012, .012)], GLASS)
iso = finish(bm, "IsolationDoor", root)
helper_box("Collision_IsolationDoor", (-.06, .06), (-.61, .61), (-1.08, 1.08), iso)
shut_ = Vector((IX - .16, IDY, 1.09))
key(iso, "location", ((1, shut_), (31, shut_ + Vector((0, 1.24, 0)))))
to_track(iso, "IsolationDoor_Open")
iso.location = shut_

# ---------------------------------------------------------------- beds
bm = bmesh.new()


def bed(m, L=1.90, w=.98, h=.52, blanket=True, plain=False):
    """Low, wide and solid. Local +Y runs from foot to head; m places the middle of the bed on the floor."""
    at = lambda x, y, z: m @ Vector((x, y, z))
    slab = lambda x0, x1, y0, y1, z0, z1, mat, c=0.0: skin(bm, [[at(x0, y0, z0), at(x1, y0, z0), at(x1, y1, z0), at(x0, y1, z0)], [at(x0, y0, z1 - c), at(x1, y0, z1 - c), at(x1, y1, z1 - c), at(x0, y1, z1 - c)],
                                                            [at(x0 + c, y0 + c, z1), at(x1 - c, y0 + c, z1), at(x1 - c, y1 - c, z1), at(x0 + c, y1 - c, z1)]], mat)
    slab(-w * .34, w * .34, -L * .36, L * .36, 0, .10, IRON, .02)
    slab(-w * .20, w * .20, -L * .26, L * .26, .08, h - .16, ASH, .01)
    slab(-w / 2, w / 2, -L / 2, L / 2, h - .18, h - .06, SCORCH, .03)
    slab(-w / 2 + .03, w / 2 - .03, -L / 2 + .03, L / 2 - .03, h - .07, h + .05, SHEET, .045)
    slab(-w * .30, w * .30, L / 2 - .40, L / 2 - .08, h + .03, h + .12, SHEET, .045)
    if blanket:
        slab(-w / 2 - .005, w / 2 + .005, -L / 2 + .02, -L * .02, h - .04, h + .075, LINEN, .04)
        slab(-w / 2 - .008, w / 2 + .008, -L * .06, -L * .02, h - .04, h + .082, BRASS, .035)
    if not plain:
        slab(-w / 2 - .03, w / 2 + .03, L / 2, L / 2 + .07, .10, h + .42, IRON, .03)
        slab(-w / 2 + .10, w / 2 - .10, L / 2 - .02, L / 2 + .02, h + .14, h + .36, OX, .02)
    for s in (-1, 1):
        rod(bm, at(s * (w / 2 + .035), -L * .22, h + .10), at(s * (w / 2 + .035), L * .22, h + .10), .018, BRASS, 8)
        for y in (-.20, .20):
            rod(bm, at(s * (w / 2 + .035), L * y, h - .12), at(s * (w / 2 + .035), L * y, h + .10), .014, BRASS, 6)


def stool(x, y, r=.20):
    turned(bm, frame((x, y, 0), Z, Y), [(r * .9, 0), (r * .9, .03), (.05, .06), (.05, .20), (r * .8, .23), (r, .26), (r, .31), (r * .85, .335)], [ASH, ASH, ASH, IRON, OX, OX, OX], 14)


def monitor(p, n, seed, w=.52, h=.30):
    fr = frame(p, n, Z)
    readout(bm, fr, 0, 0, w, h, seed, a=EMBER, b=WINDOW)


BEDS = [-3.35, -1.15, 1.05, 3.25]
for i, y in enumerate(BEDS):                                                   # four ward beds, heads to the starboard wall
    m = Matrix.Translation((-W + 1.18, y, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")
    bed(m)
    stool(-W + 1.42, y + .83)
    f = frame((-W + .055, y, 0), X, Z)
    monitor((-W + .06, y, 1.55), X, i + 3)
    plate(bm, f, 0, 1.86, .70, .06, .10, WINDOW, .02, base=0)                  # reading lamp
    plate(bm, f, .55, 1.40, .22, .34, .10, IRON, .02, base=0)
    for q in (-.05, .05):
        turned(bm, f @ Matrix.Translation((.55 + q, 1.42, .10)), [(.03, 0), (.03, .03), (.015, .05)], BRASS, 8)
    for z in (1.04,):
        plate(bm, f, -.62, z, .40, .035, .24, ASH, .008, base=0)
        turned(bm, frame((-W + .19, y + (.62), z + .02), Z, Y), [(.035, 0), (.045, .10), (.04, .10), (.03, .02)], CLAY, 10)      # a cup within reach
for y in (-2.25, -.05, 2.15):                                                  # woven half-screens between the beds
    block(bm, (-W + .15, -W + 1.85), (y - .02, y + .02), (.35, 1.45), LINEN, 0)
    for x in (-W + .15, -W + 1.0, -W + 1.85):
        rod(bm, (x, y, 0), (x, y, 1.50), .022, IRON, 8)
    rod(bm, (-W + .13, y, 1.48), (-W + 1.87, y, 1.48), .022, BRASS, 8)
    for z in (.55, 1.25):
        block(bm, (-W + .16, -W + 1.84), (y - .026, y + .026), (z - .02, z + .02), BRASS, 0)
VISIT = Matrix.Translation((W - 1.55, 1.05, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z")                        # visitor bed: longer, wider, in three sections with leaves that fold out
bed(VISIT, 2.50, 1.20, .60, False)
for s in (-1, 1):
    for y in (-.62, .62):
        a = VISIT @ Vector((s * .72, y, .58))
        b = VISIT @ Vector((s * .72, y, .20))
        block(bm, (a.x - .50, a.x + .50), (a.y - .02, a.y + .02), (.22, .56), CLAY, .008)
stool(W - 1.5, 2.05, .24)
monitor((W - .06, 1.05, 1.62), -X, 9, .8, .36)
ISO = Matrix.Translation((4.15, -3.0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Z")
bed(ISO, 2.0, .90, .74, False, True)
finish(bm, "MedicalBeds", root)

# ---------------------------------------------------------------- treatment bed with its scanner
TX, TY = -.45, -2.75
bm = bmesh.new()
bed(Matrix.Translation((TX, TY, 0)), 2.10, .92, .72, False, True)
for s in (-1, 1):                                                              # rails the arch runs on
    block(bm, (TX + s * .74 - .05, TX + s * .74 + .05), (TY - 1.25, TY + 1.25), (0, .10), IRON, .015)
    block(bm, (TX + s * .74 - .018, TX + s * .74 + .018), (TY - 1.22, TY + 1.22), (.10, .125), BRASS, 0)
plate(bm, CE, TX, TY, 1.0, 1.9, .12, IRON, .05, base=0)
plate(bm, CE, TX, TY, .8, 1.7, .14, WINDOW, .03, base=0)
stool(TX - 1.15, TY + .55)
for s in (-1, 1):                                                              # folding instrument shelf on a post
    if s > 0:
        rod(bm, (TX + 1.12, TY + .1, 0), (TX + 1.12, TY + .1, 1.02), .03, ASH, 10)
        turned(bm, frame((TX + 1.12, TY + .1, 0), Z, Y), [(.22, 0), (.22, .03), (.06, .06)], IRON, 14)
        block(bm, (TX + .92, TX + 1.42), (TY - .25, TY + .45), (1.0, 1.03), ASH, .01)
        for k in range(4):
            block(bm, (TX + 1.0 + k * .10, TX + 1.05 + k * .10), (TY - .12, TY + .22), (1.03, 1.05), BRASS if k % 2 else CLAY, .005)
finish(bm, "TreatmentBed", root)
bm = bmesh.new()
arch = [(.74, .13), (.74, 1.15), (.52, 1.52), (.20, 1.66)]
pts = [Vector((-x, 0, z)) for x, z in arch] + [Vector((x, 0, z)) for x, z in arch[::-1]]
inner = [Vector((p.x * .86, 0, p.z if p.z < .2 else p.z - .09)) for p in pts]
for a, b, c, d in zip(pts, pts[1:], inner, inner[1:]):
    skin(bm, [[p + Vector((0, y, 0)) for p in (a, b, d, c)] for y in (-.13, .13)], CLAY)
for a, b in zip(inner[1:-1], inner[2:-1]):                                     # the light it reads by
    n_ = Vector((-(a + b).x, 0, 1.0 - (a.z + b.z) / 2)).normalized()
    skin(bm, [[p + n_ * t + Vector((0, y, 0)) for p, y in ((a, -.03), (b, -.03), (b, .03), (a, .03))] for t in (-.01, .012)], CALM)
for s in (-1, 1):
    block(bm, (s * .66, s * .82), (-.17, .17), (.125, .26), IRON, .02)
    for y in (-.12, .12):
        plate(bm, frame((s * .745, y * 1.12, .75), Y if y > 0 else -Y, Z), 0, 0, .05, .6, .02, BRASS, .008, base=0)
fr = frame((.80, 0, 1.0), X, Z)
readout(bm, fr, 0, 0, .20, .28, 1)
scan = finish(bm, "ScannerArch", root)
bm = bmesh.new()
block(bm, (-.42, .42), (-.012, .012), (-.004, .004), CALM, 0)                  # line of light that crosses the bed with it
line = finish(bm, "ScannerLine", root)
HOME = Vector((TX, TY + 1.08, .006))
LINE = HOME + Vector((0, 0, .860))
for ob, p, thin in ((scan, HOME, False), (line, LINE, True)):
    far = Vector((0, -2.16, 0))
    key(ob, "location", ((1, p), (10, p), (70, p + far), (80, p + far), (140, p), (150, p)))
    if thin:
        key(ob, "scale", ((1, Vector((.02, 1, 1))), (10, Vector((1, 1, 1))), (140, Vector((1, 1, 1))), (150, Vector((.02, 1, 1)))))
    to_track(ob, "Scanner_Sweep")
    ob.location = p
line.scale = (.02, 1, 1)

# ---------------------------------------------------------------- hearth lamp, medic's station, surgery, supplies
bm = bmesh.new()
HX, HY = -.25, 1.10
for k in range(8):                                                             # low ring bench round the hearth: friends wait here, and so do the mending
    a, b = 2 * math.pi * (k + .04) / 8, 2 * math.pi * (k + .96) / 8
    if k in (1, 5):
        continue
    ring = lambda t: [Vector((HX + r * math.cos(t), HY + r * math.sin(t), z)) for r, z in ((.88, 0), (.84, .30), (.80, .42), (1.22, .42), (1.18, .30), (1.14, 0))]
    skin(bm, [ring(a), ring(b)], SCORCH)
    pad = lambda t: [Vector((HX + r * math.cos(t), HY + r * math.sin(t), z)) for r, z in ((.82, .42), (.84, .47), (1.18, .47), (1.20, .42))]
    skin(bm, [pad(a), pad(b)], LINEN if k % 2 else OX)
c = frame((HX, HY, 0), Z, Y)
turned(bm, c, [(.40, 0), (.44, .06), (.36, .12), (.40, .34), (.46, .38), (.46, .43), (.30, .43), (.27, .36)], [IRON, IRON, SCORCH, BRASS, BRASS, BRASS, SOOT], 8, caps=(IRON, EMBER))
for k in range(4):                                                             # four ember tiles, as in the drive, small enough to sit beside
    t = math.pi / 4 + k * math.pi / 2
    block(bm, (HX + .13 * math.cos(t) - .07, HX + .13 * math.cos(t) + .07), (HY + .13 * math.sin(t) - .07, HY + .13 * math.sin(t) + .07), (.36, .44), CALM, .015)
finish(bm, "HearthLamp", root)

bm = bmesh.new()
MX, MY = 3.45, 3.55                                                            # medic's station: sees every bed from one chair
prof = [(-.62, 0), (-.30, 0), (-.30, .66), (-.10, .72), (-.10, .77), (-.72, .80), (-.72, .70)]
skin(bm, [[Vector((MX + y, MY + x, z)) for y, z in prof] for x in (-.95, .95)], CLAY)
t = frame((MX - .42, MY, .79), Z, X)
for v in (-.55, .05, .62):
    readout(bm, t, v, 0, .48, .30, 4 + round(v * 3))
stool(MX + .28, MY - .05, .22)
f = frame((MX + .3, D, 0), -Y, Z)
for a, b, z in ((-1.1, 1.0, 1.35), (-1.1, 1.0, 1.75), (-1.1, 1.0, 2.15)):      # jars and folded linen behind the medic
    plate(bm, f, (a + b) / 2, z, b - a, .035, .32, ASH, .008, base=.03)
    for k in range(7):
        u = a + .16 + k * .29
        if (k + round(z * 10)) % 3:
            turned(bm, frame(f @ Vector((u, z + .02, .18)), Z, X), [(.07, 0), (.075, .03), (.075, .16), (.05, .19), (.05, .22)], [CLAY, CLAY if k % 2 else OX, BRASS, BRASS], 10)
        else:
            p = f @ Vector((u, z + .02, .18))
            for q in range(3):
                block(bm, (p.x - .10, p.x + .10), (p.y - .11, p.y + .11), (p.z + q * .055, p.z + q * .055 + .05), SHEET if q % 2 else LINEN, .015)
f = frame((0, -D, 0), Y, Z)                                                    # supply wall behind the treatment bed
for k in range(5):
    x = -4.75 + k * .92
    u = (f.inverted() @ Vector((x, -D, 0))).x
    plate(bm, f, u, 1.12, .86, 1.95, .34, CLAY, .03, base=0)
    for v in (.42, .86, 1.30, 1.74):
        plate(bm, f, u, v, .76, .38, .365, CLAY if (k + round(v * 5)) % 4 else OX, .02, base=.2)
        plate(bm, f, u, v + .12, .26, .03, .39, BRASS, .008, base=.3)
# surgery: two folding arms and a cluster lamp over the bed, a basin, a cabinet
lampc = frame((4.0, -3.0, 2.12), -Z, Y)
turned(bm, lampc, [(.10, -.55), (.10, -.10), (.44, -.04), (.46, .04), (.40, .07)], [ASH, IRON, CLAY, CLAY], 18)
for k in range(6):
    p = lampc @ Vector((.27 * math.cos(k * math.pi / 3), .27 * math.sin(k * math.pi / 3), .07))
    turned(bm, frame(p, -Z, Y), [(.085, 0), (.075, .015)], WINDOW, 12)
for s in (-1, 1):
    joints = [(4.0 + s * .6, -4.35, H - .08), (4.0 + s * .6, -4.35, 1.95), (4.0 + s * .50, -3.75, 1.70), (4.0 + s * .30, -3.45, 1.35)]
    for a, b in zip(joints, joints[1:]):
        rod(bm, a, b, .045, CLAY, 10)
    for p in joints[1:]:
        turned(bm, frame(p, X, Z), [(.075, -.07), (.075, .07)], BRASS, 12)
    rod(bm, joints[-1], Vector(joints[-1]) + Vector((0, .05, -.18)), .018, ASH, 8)
block(bm, (2.75, 5.45), (-D + .05, -D + .50), (0, .88), CLAY, .03)
for k in range(3):
    plate(bm, frame((3.2 + k * .9, -D + .50, .44), Y, Z), 0, 0, .80, .72, .02, CLAY if k != 1 else OX, .01, base=0)
    plate(bm, frame((3.2 + k * .9, -D + .50, .70), Y, Z), 0, 0, .26, .03, .05, BRASS, .008, base=0)
turned(bm, frame((5.0, -D + .28, .88), Z, Y), [(.17, 0), (.18, .05), (.14, .05), (.10, .01)], ASH, 16)
monitor((3.7, -D + .06, 1.62), Y, 6, .9, .42)
hm = frame((2.05, D, 1.72), -Y, Z)                                             # the clans' open hearth, by the door
for u, v, w, h in ((0, -.22, .50, .075), (-.215, .015, .075, .44), (.215, .015, .075, .44), (0, .05, .085, .33)):
    plate(bm, hm, u, v, w, h, .085, BRASS, .012, base=.03)
finish(bm, "MedicalFittings", root)
door = sliding_door("MedicalBayDoor", root, (DX, D + .22, 0), (1.58, 0, 0), "MedicalBayDoor_Open", mats=(SCORCH, CLAY))

# ---------------------------------------------------------------- collision and markers
C = helper_box
for nm, xs, ys, zs in (("Floor", (-W, W), (-D, D + .4), (-.25, 0)), ("Ceiling", (-W, W), (-D, D), (H - .15, H + .2)), ("WallStbd", (-W - .2, -W + .13), (-D, D), (0, H)), ("WallPort", (W - .13, W + .2), (-D, D), (0, H)),
                       ("Fore", (-W, W), (-D - .2, -D + .05), (0, H)), ("Supplies", (-5.2, -.6), (-D, -D + .4), (0, 2.1)), ("AftA", (-W, DX - .78), (D - .05, D + .42), (0, H)), ("AftB", (DX + .78, W), (D - .05, D + .42), (0, H)), ("AftC", (DX - .78, DX + .78), (D, D + .42), (2.24, H)),
                       ("IsoA", (IX, W), (IY - .07, IY + .07), (0, H)), ("IsoB", (IX - .07, IX + .07), (-D, IDY - .60), (0, H)), ("IsoC", (IX - .07, IX + .07), (IDY + .60, IY), (0, H)), ("IsoD", (IX - .07, IX + .07), (IDY - .6, IDY + .6), (2.2, H)),
                       ("Treatment", (TX - .47, TX + .47), (TY - 1.05, TY + 1.05), (0, .78)), ("Visitor", (W - 2.80, W - .25), (.40, 1.70), (0, .7)), ("IsoBed", (3.15, 5.15), (-3.46, -2.54), (0, .8)), ("IsoBench", (2.7, 5.5), (-D, -D + .5), (0, .9)),
                       ("Desk", (MX - .72, MX - .10), (MY - .95, MY + .95), (0, .8)), ("Hearth", (HX - .46, HX + .46), (HY - .46, HY + .46), (0, .45))):
    C("Collision_" + nm, xs, ys, zs, root)
for i, y in enumerate(BEDS):
    C(f"Collision_Bed_{i + 1:02d}", (-W + .1, -W + 2.15), (y - .50, y + .50), (0, .6), root)
for i, y in enumerate((-2.25, -.05, 2.15)):
    C(f"Collision_Screen_{i + 1:02d}", (-W + .1, -W + 1.88), (y - .04, y + .04), (0, 1.5), root)
for k in (0, 2, 3, 4, 6, 7):
    t0, t1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
    helper_hull(f"Collision_Ring_{k}", [[Vector((HX + r * math.cos(t), HY + r * math.sin(t), z)) for r, t in ((.82, t0), (1.2, t0), (1.2, t1), (.82, t1))] for z in (0, .47)], root)
C("Collision_Scanner", (-.82, .82), (-.17, .17), (.95, 1.7), scan)
empty("Entry_01", 1, root, (DX, D - .5, 0))
for i, (p, yaw) in enumerate((((TX - .95, TY + .1, 0), math.pi / 2), ((MX + .32, MY, 0), -math.pi / 2), ((IX + .45, IDY + .95, 0), math.pi / 2), ((-2.4, -D + .8, 0), 0), ((HX + .0, HY - 1.6, 0), math.pi))):
    empty(f"Interact_{i + 1:02d}", .4, root, p, (0, 0, yaw))                   # treatment bed, medic's station, isolation, supplies, hearth
for i, y in enumerate(BEDS):
    empty(f"Bed_{i + 1:02d}", .4, root, (-W + 1.18, y, .57), (0, 0, math.radians(90)))
empty("Bed_05", .4, root, (W - 1.55, 1.05, .65), (0, 0, math.radians(-90)))
empty("Bed_Treatment", .4, root, (TX, TY, .77))
empty("Bed_Isolation", .4, root, (4.15, -3.0, .79), (0, 0, math.radians(-90)))
empty("Ship_Origin", 1, root, (0, 18.4, -13.5))
unwrap([o for o in root.children_recursive if o.type == "MESH"])
export(root, "oathkeepers_anvil_medical_bay.glb")

# ---------------------------------------------------------------- checks
moving = [root, *root.children_recursive]
POSE = {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in moving}
solids = [o for o in root.children_recursive if o.type == "MESH" and not is_helper(o)]
body = lambda x, y: ((x - .27, x + .27), (y - .27, y + .27), (.03, 1.72))
solo(moving, POSE, ("MedicalBayDoor_Open", "IsolationDoor_Open"), 31)
fits("through both doors", [((DX - .30, DX + .30), (D - .9, D + .9), (.03, 1.80)), ((IX - .9, IX + .75), (IDY - .30, IDY + .30), (.03, 1.80))], solids)
solo(moving, POSE, "none", 1)
fits("round the ward", [body(x, y) for x, y in ((DX, 3.8), (-1.75, 3.2), (-1.95, 1.1), (-1.95, -.9), (-1.65, -3.9), (-2.4, -2.3), (1.72, -2.9), (1.4, -.5), (1.45, 1.1), (1.5, 2.8), (2.1, 4.2), (3.2, 2.2), (4.5, 3.9))], solids)
fits("round the isolation bed", [body(x, y) for x, y in ((2.8, -2.0), (4.1, -1.9), (2.75, -3.0), (4.1, -3.95))], [o for o in solids if o.name != "IsolationDoor"])
hits = set()
for f_ in range(1, 151, 8):
    solo(moving, POSE, "Scanner_Sweep", f_)
    if clashes(trees([scan, line]), trees([o for o in solids if o not in (scan, line)])):
        hits.add(f_)
print("SCANNER CHECK frames that touch something:", sorted(hits) or "none")
solo(moving, POSE, "none", 1)
print("BUILD OK triangles", tri_count(root), "helpers", tri_count(root, True), "materials", len({m.name for o in solids for m in o.data.materials}))

# ---------------------------------------------------------------- pictures
crew = Crew()
cast = [crew.put("Console", 40, (TX - .92, TY - .15, 0), math.radians(90)), crew.put("Idle", 30, (TX, TY - .82, .80), 0, True), crew.put("Idle", 30, (-W + 1.98, BEDS[2], .60), math.radians(90), True, tone="iron"),
        crew.put("Talk", 60, (1.55, .55, 0), math.radians(215)), crew.put("Talk", 20, (1.05, -.30, 0), math.radians(20)), crew.put("Console", 10, (MX + .30, MY, 0), math.radians(-90))]
visitor = Crew("civilians/brannoc_resident.glb")                               # someone from Common Hearth, sitting with a hearth-mate while the ship is docked
guest = visitor.put("Sit", 200, (0, 0, 0), math.radians(-90), tone="ochre")      # turned toward the patient's face
bpy.context.view_layer.update()
hips_ = guest.matrix_world @ guest.pose.bones["hips"].head
guest.location = (-W + 1.42 - hips_.x, BEDS[2] + .83 - hips_.y, 0)
bpy.context.view_layer.update()
dg_ = bpy.context.evaluated_depsgraph_get()
for o in guest.children:                                                       # the visitor may touch the stool, nothing else
    if o.type == "MESH":
        e_ = o.evaluated_get(dg_)
        me_ = e_.to_mesh()
        t_ = BVHTree.FromPolygons([o.matrix_world @ v.co for v in me_.vertices], [p.vertices[:] for p in me_.polygons])
        hit = [(n, len({a for a, b in t.overlap(t_)})) for n, t in trees(solids) if t.overlap(t_)]
        print("CHECK visitor touches", o.name, hit or "nothing")
print("CHECK visitor hips", [round(q, 2) for q in guest.matrix_world @ guest.pose.bones["hips"].head], "head", [round(q, 2) for q in guest.matrix_world @ guest.pose.bones["head"].head])
guests = [guest, *guest.children, lamp("Visit", "AREA", 26, (1, .84, .66), (-W + .5, BEDS[2] - .2, 2.3), (.45, .75, -1), size=.8)]
for x in (-3.3, 0, 3.3):
    for y in (-2.9, -1.0, 1.0, 2.9):
        lamp("Cove", "AREA", 34, (1, .80, .60), (x, y, H - .24), -Z, size=1.2)
lamp("Hearth", "POINT", 55, (1, .52, .22), (HX, HY, .75), shadow_soft_size=.25)
lamp("Treat", "AREA", 70, (1, .86, .70), (TX, TY, H - .20), -Z, size=1.2)
lamp("Surgery", "AREA", 45, (1, .90, .78), (4.0, -3.0, 2.0), -Z, size=.6)
for y in BEDS:
    lamp("Bed", "AREA", 10, (1, .74, .48), (-W + .30, y, 1.80), (.6, 0, -1), size=.5)
world = bpy.data.worlds.new("Room")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (.10, .080, .066, 1)
cam = camera_and_look()
cam.data.clip_start = .05
for name, loc, target, lens, clip, f in (("64_medical_bay", (2.35, 4.55, 2.15), (-1.45, -1.6, .72), 17, "none", 1), ("65_medical_bed", (1.50, -1.15, 1.44), (-.64, -2.95, .98), 23, "Scanner_Sweep", 34),
                                         ("61_civilians_home", (-W + .30, BEDS[2] - .98, 1.95), (-W + 1.22, BEDS[2] + .36, .66), 18, "none", 1),
                                         ("x_iso", (-1.2, -.6, 1.9), (4.0, -3.2, 1.1), 20, "none", 1), ("x_visitor", (-2.0, -.9, 1.9), (4.2, 2.6, .8), 19, "none", 1)):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    for o in guests:
        o.hide_render = not name.startswith("61")
    solo(moving, POSE, clip, f)
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
