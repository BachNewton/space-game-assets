"""Builds the medical bay of the Borrowed Fortune: the quietest room aboard, behind the bow airlock.

Run:  python run_blender.py build_medical_bay.py      (SHOTS=64 or 65 renders one picture, DRAFT=1 draws it small)

Writes borrowed_fortune_medical_bay.blend/.glb and renders/64 and 65. It fills the lower deck of the port hull between
the airlock corridor and the bay's control room. Its origin, on the floor, is (8.75, -9.85, -3.5) in the ship's layout.
The Loose Tide's idea of care: never leave anyone alone, keep their hands busy, and let them see something green.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_kit import *                           # noqa: E402,F403

scene = start(181)
room = new_root("BorrowedFortune_MedicalBay")
QUILT, MOSS, CLEAR = len(MATS), len(MATS) + 1, len(MATS) + 2
MATS += [material("Washed linen", (.68, .63, .52), 0, .9), material("Slackwater moss", (.10, .26, .075), 0, .95), material("Screen glass", (.50, .78, .76), 0, .12)]
MATS[CLEAR].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .16
MATS[CLEAR].surface_render_method = "BLENDED"
OUTLINE = [(-3.35, 0), (2.95, 0), (3.30, .9), (3.30, 2.55), (-3.35, 2.55)]
Y0, Y1, H = -2.2, 2.2, 2.55
paints = random.Random(9)
shell(room, OUTLINE, Y0, Y1, [(1, -2.45, 0), (-1, -1.20, 0)], lambda z: TURQ if z < .9 else PALE if paints.random() < .8 else QUILT, lambda: PALE if paints.random() < .75 else METAL, tile=(1.1, .85))
doorway(room, 1, 1, -2.45, Y1, 0, MUST)
doorway(room, 2, -1, -1.20, Y0, 0, TURQ, slide=-1.0)


def quilt(bm, M, w, L, seed):
    """Patchwork cover, 5 squares across, tucked over the edges."""
    pick = random.Random(seed)
    n, m = 5, max(3, round(L / (w / 5)))
    for i in range(n):
        for k in range(m):
            cbox(bm, M @ T(-w / 2 + (i + .5) * w / n, (k + .5) * L / m, .012), (w / n - .004, L / m - .004, .030), pick.choice((TURQ, CORAL, MUST, QUILT, QUILT, TURQ)), .010)
    for s in (-1, 1):
        cbox(bm, M @ T(s * (w / 2 + .008), L / 2, -.055), (.022, L, .15), pick.choice((TURQ, CORAL)), .008)


def bed(name, M, colour, seed, w=.78, L=1.72, h=.46):
    """Bunk with drawers below, rails and a quilt. Origin at the middle of the foot end; the head lies along +Y."""
    bm = bmesh.new()
    cbox(bm, M @ T(0, L / 2, h / 2 - .06), (w, L, h - .16), colour, .025)
    cbox(bm, M @ T(0, L / 2, .03), (w - .10, L - .10, .06), DARK, .01)
    for k in (.27, .73):
        for s in (-1, 1):
            cbox(bm, M @ T(s * w / 2, L * k, h / 2 - .06), (.03, L * .40, .20), PALE, .01)
            box(bm, M @ T(s * (w / 2 + .02), L * k, h / 2 - .02), (.02, .16, .025), METAL)
    cbox(bm, M @ T(0, L / 2, h - .06), (w - .02, L - .02, .16), QUILT, .045)
    cbox(bm, M @ T(0, L - .20, h + .045), (w * .66, .28, .10), PALE, .042)
    quilt(bm, M @ T(0, .02, h + .02), w - .03, L * .62, seed)
    for s in (-1, 1):
        x = s * (w / 2 + .01)
        tube(bm, [M @ V((x, L * .56, h - .12)), M @ V((x, L * .56, h + .16)), M @ V((x, L * .92, h + .16)), M @ V((x, L * .92, h - .12))], .014, MUST, 7, .06)
    finish(bm, name, room)
    collider("Collision_" + name, room, [M @ V(p) for p in corners((-w / 2, 0, 0), (w / 2, L, h + .10))])


BED1, BED2 = T(2.52, -.36) @ Matrix.Rotation(math.pi, 4, "Z"), T(-.36, -1.76) @ Matrix.Rotation(-math.pi / 2, 4, "Z")
bed("Bed_01", BED1, TURQ, 1)
bed("Bed_02", BED2, CORAL, 2)
bm = bmesh.new()                                                     # reading lamps, and a mobile of polished scrap over bed 1
for M, sx in ((BED1, -1), (BED2, 1)):
    p, q = M @ V((sx * .30, 1.80, 1.12)), M @ V((0, 1.42, 1.05))
    bar(bm, p, p.lerp(q, .55), .020, METAL)
    lathe(bm, facing(p.lerp(q, .60), (0, 0, -1), (0, 1, 0)), [(-.05, .025), (.05, .075), (.045, .06)], [MUST, WARM, WARM], 14)
for k, (a, m) in enumerate(((0, CORAL), (1.25, MUST), (2.5, TURQ), (3.8, QUILT), (5.0, CORAL))):
    c = V((2.35, -1.15, 2.05))
    p = c + V((.24 * math.cos(a), .24 * math.sin(a), 0))
    z = p.z - .16 - .07 * (k % 3)
    bar(bm, c, p, .008, METAL)
    bar(bm, p, (p.x, p.y, z), .004, DARK)
    lathe(bm, T(p.x, p.y, z - .035), [(-.035, .006), (0, .034), (.035, .006)], [m], 8)
bar(bm, (2.35, -1.15, 2.05), (2.35, -1.15, H), .006, DARK)
finish(bm, "Bedside_Things", room)

# ---------------------------------------------------------------- a wide couch for visitors of other shapes
VB = T(-2.66, -2.12)
bm = bmesh.new()
cbox(bm, VB @ T(0, 1.0, .10), (.80, 1.7, .14), METAL, .02)
for y in (.45, 1.55):                                                # scissor lift
    for s in (-1, 1):
        bar(bm, VB @ V((s * .30, y - .22, .16)), VB @ V((s * .30, y + .22, .40)), .035, MUST)
        bar(bm, VB @ V((s * .27, y + .22, .16)), VB @ V((s * .27, y - .22, .40)), .035, METAL)
for y0, L, lift, t in ((.02, .62, .53, -.10), (.66, .62, .47, 0), (1.29, .74, .545, .20)):          # three cushions, each on its own hinge
    F = VB @ T(0, y0 + L / 2, lift - .04) @ Matrix.Rotation(t, 4, "X")
    cbox(bm, F @ T(0, 0, -.045), (1.02, L - .02, .05), METAL, .012)
    cbox(bm, F @ T(0, 0, .035), (1.00, L - .03, .12), MUST if t > 0 else TURQ, .045)
for s in (-1, 1):                                                    # wings that fold out for wider guests
    cbox(bm, VB @ T(s * .58, .98, .46), (.13, .9, .06), CORAL, .02)
finish(bm, "Visitor_Couch", room)
collider("Collision_VisitorCouch", room, [VB @ V(p) for p in corners((-.65, 0, 0), (.65, 2.05, .72))])

# ---------------------------------------------------------------- treatment bed and scanner
TB = T(-.25, -.55)                                                   # foot end; the head lies towards the after wall
bm = bmesh.new()
lathe(bm, TB @ T(0, .86, 0), [(0, .34), (.05, .34), (.09, .20), (.44, .16), (.48, .30)], [DARK, METAL, PALE, METAL], 24)
cbox(bm, TB @ T(0, .86, .52), (.66, 1.72, .08), METAL, .02)
cbox(bm, TB @ T(0, .86, .60), (.64, 1.68, .10), TURQ, .04)
cbox(bm, TB @ T(0, 1.52, .675), (.40, .26, .07), QUILT, .03)
for s in (-1, 1):
    cbox(bm, TB @ T(s * .40, .86, .50), (.07, 1.86, .09), METAL, .015)                              # scanner rails
    box(bm, TB @ T(s * .40, .86, .55), (.02, 1.80, .02), CYAN)
finish(bm, "Treatment_Bed", room)
collider("Collision_TreatmentBed", room, [TB @ V(p) for p in corners((-.44, -.06, 0), (.44, 1.80, .66))])
bm = bmesh.new()                                                     # an open hoop that rides the rails, wide enough not to feel shut in
c = V((0, .04, .52))
arch = [c + V((.50 * math.cos(a), 0, .68 * math.sin(a))) for a in np.linspace(0, math.pi, 17)]
for off, r, m in ((0, .055, PALE), (.05, .022, MUST)):
    tube(bm, [TB @ (p + V((0, off, 0))) for p in arch], r, m, 10, .02)
for p, q in zip(arch[1:-2], arch[2:-1]):
    bar(bm, TB @ (c + (p - c) * .885), TB @ (c + (q - c) * .885), .022, CYAN)
for s in (-1, 1):
    cbox(bm, TB @ T(s * .47, .04, .50), (.13, .20, .14), METAL, .02)
cbox(bm, TB @ T(0, .04, 1.235), (.26, .16, .11), CORAL, .03)
scanner = finish(bm, "Scanner_Hoop", room, tuple(TB @ c))
bm = bmesh.new()
box(bm, TB @ T(0, .04, .668), (.60, .025, .006), CYAN)
line = finish(bm, "Scanner_Line", scanner, tuple(TB @ V((0, .04, .668))))
bm = bmesh.new()                                                     # the patient's pulse on a jointed arm, and a soft ring lamp
bar(bm, (-1.02, 1.55, H), (-1.02, 1.55, 1.90), .05, METAL)
bar(bm, (-1.02, 1.55, 1.90), (-.86, 1.20, 1.72), .04, METAL)
display(bm, facing((-.84, 1.16, 1.56), (.35, -1, -.10)), .52, .34, "wave")
lathe(bm, facing((-.25, .35, H - .02), (0, 0, -1), (0, 1, 0)), [(0, .34), (.07, .36), (.09, .32), (.085, .28)], [METAL, METAL, METAL, WARM], 28)
finish(bm, "Scanner_Display", room)

# ---------------------------------------------------------------- isolation and surgery room, aft port corner
IX, IY = 1.12, .22
bm, gl = bmesh.new(), bmesh.new()
for (x0, y0), (x1, y1) in (((IX, IY), (3.28, IY)), ((IX, IY), (IX, .64)), ((IX, 1.62), (IX, Y1))):
    a, b = V((x0, y0, 0)), V((x1, y1, 0))
    n = (b - a).normalized().cross(UP)
    for z0, z1, m, g in ((0, .92, TURQ, bm), (.96, 2.02, CLEAR, gl), (2.06, H, PALE, bm)):
        quadset(g, [p + n * o + UP * z for z in (z0, z1) for p, o in ((a, -.03), (b, -.03), (b, .03), (a, .03))], BOXF, m)
    for p in (a, b):
        bar(bm, p, p + UP * H, .09, METAL)
    for z in (.94, 2.04):
        bar(bm, a + UP * z, b + UP * z, .08, METAL, .05)
span(bm, (IX - .03, .64, 2.02), (IX + .03, 1.62, H), PALE, 0)
box(bm, T(IX - .05, 1.13, 2.10), (.03, .4, .05), CYAN)
finish(bm, "Isolation_Walls", room)
finish(gl, "Isolation_Glass", room)
bm = bmesh.new()
D = facing((IX - .075, 1.13, 1.0), (-1, 0, 0))
for x in (-.45, .45):
    cbox(bm, D @ T(x, 0, 0), (.08, 1.98, .05), METAL, .012)
for y, h, m in ((-.76, .46, CORAL), (.95, .08, METAL)):
    cbox(bm, D @ T(0, y, 0), (.90, h, .05), m, .012)
box(bm, D @ T(0, .19, 0), (.84, 1.42, .018), CLEAR)
bar(bm, D @ V((.34, -.05, .05)), D @ V((.34, .30, .05)), .026, MUST)
iso = finish(bm, "Door_03", room, tuple(D.translation))
collider("Collision_Door_03", iso, [D @ V(p) for p in corners((-.49, -.98, -.03), (.49, .98, .03))])
h = V(iso.location)
clip(iso, "Door_03_Open", "location", [(1, h), (26, h + V((0, -.96, 0)))])
bm = bmesh.new()                                                     # surgery table, jointed lamp, gentle instrument arms
ST = T(2.22, .42)
lathe(bm, ST @ T(0, .85, 0), [(0, .28), (.05, .28), (.08, .14), (.52, .12), (.55, .24)], [DARK, METAL, PALE, METAL], 20)
cbox(bm, ST @ T(0, .85, .60), (.62, 1.62, .10), PALE, .02)
cbox(bm, ST @ T(0, .85, .67), (.58, 1.56, .07), CORAL, .03)
cbox(bm, ST @ T(0, 1.46, .72), (.34, .22, .06), QUILT, .025)
lathe(bm, facing((2.22, 1.15, 1.98), (0, 0, -1), (0, 1, 0)), [(-.05, .10), (0, .30), (.05, .31), (.06, .27), (.05, .10)], [PALE, METAL, METAL, WARM, METAL], 26)
bar(bm, (2.22, 1.15, 2.0), (2.22, 1.15, H), .06, METAL)
for s, m in ((-1, TURQ), (1, MUST)):
    tube(bm, [(2.22 + s * .42, 1.75, H), (2.22 + s * .42, 1.75, 2.06), (2.22 + s * .60, 1.35, 1.80), (2.22 + s * .36, 1.02, 1.42)], .035, m, 9, .10)
    lathe(bm, T(2.22 + s * .60, 1.35, 1.80), [(-.05, .055), (.05, .055)], [METAL], 12)
    lathe(bm, facing((2.22 + s * .36, 1.02, 1.42), (-s * .4, 0, -1), (0, 1, 0)), [(0, .045), (.07, .040), (.10, .014)], [METAL, DARK], 12)
cbox(bm, T(3.02, 1.55, .98), (.40, 1.05, .05), METAL, .012)          # clean tray shelf on the hull side
for y, m in ((1.20, QUILT), (1.48, TURQ), (1.76, QUILT)):
    cbox(bm, T(3.02, y, 1.03), (.24, .20, .05), m, .015)
finish(bm, "Surgery", room)
collider("Collision_Surgery", room, [ST @ V(p) for p in corners((-.31, .04, 0), (.31, 1.66, .74))])
collider("Collision_Isolation_Fore", room, ((IX - .03, IY - .04, 0), (3.30, IY + .04, H)))
collider("Collision_Isolation_Side_1", room, ((IX - .04, IY, 0), (IX + .04, .64, H)))
collider("Collision_Isolation_Side_2", room, ((IX - .04, 1.62, 0), (IX + .04, Y1, H)))

# ---------------------------------------------------------------- medic's station, supplies, a seat for a friend
bm = bmesh.new()
W = facing((-1.05, Y1 - .03, 0), (0, -1, 0))                         # against the after wall, between the door and the basin
cbox(bm, W @ T(0, .70, .20), (1.30, .05, .40), MUST, .015)
for s in (-1, 1):
    cbox(bm, W @ T(s * .62, .35, .20), (.05, .70, .38), METAL, .012)
cbox(bm, W @ T(.42, .36, .20), (.34, .58, .36), TURQ, .015)
display(bm, W @ T(-.26, 1.08, .10), .46, .32, "bars")
display(bm, W @ T(.30, 1.08, .10), .40, .32, "sweep")
TOP = W @ facing((-.10, .725, .27), (0, 1, 0), (0, 0, -1))
cbox(bm, TOP @ T(0, 0, .008), (.52, .16, .016), DARK, .005)
keys(bm, TOP @ T(0, 0, .016), .48, .13, 9, 4)
lathe(bm, W @ facing((.50, .725, .26), (0, 1, 0), (0, 0, -1)), [(0, .032), (.075, .036), (.075, .029), (.01, .026)], [TURQ, TURQ, DARK], 12)           # the medic's mug
cbox(bm, W @ T(0, 1.72, .13), (1.30, .50, .26), PALE, .02)           # cupboard with soft-coloured fronts
for k, m in enumerate((TURQ, CORAL, TURQ, MUST)):
    cbox(bm, W @ T(-.48 + k * .32, 1.72, .265), (.30, .44, .03), m, .01)
    box(bm, W @ T(-.38 + k * .32, 1.72, .285), (.02, .10, .015), METAL)
finish(bm, "Medic_Station", room)
collider("Collision_MedicStation", room, [W @ V(p) for p in corners((-.66, 0, 0), (.66, .75, .42))])
bm = bmesh.new()                                                     # stool on casters
P = T(-1.05, 1.44)
lathe(bm, P, [(.03, .16), (.06, .16), (.07, .03), (.34, .03), (.35, .16), (.39, .165), (.40, .14)], [METAL, DARK, METAL, CORAL, CORAL, CORAL], 20)
for k in range(5):
    a = 2 * math.pi * k / 5
    lathe(bm, P @ T(.15 * math.cos(a), .15 * math.sin(a), 0), [(0, .02), (.03, .02)], [DARK], 8)
stool = finish(bm, "Stool", room, (-1.05, 1.44, 0))
marker("Seat_01", stool, (-1.05, 1.44, 0), (0, 1, 0), size=.3)
bm = bmesh.new()                                                     # open shelves on the starboard wall
SH = facing((-3.32, .72, 0), (1, 0, 0))
for x in (-.62, .62):
    cbox(bm, SH @ T(x, 1.10, .14), (.04, 2.2, .28), METAL, .01)
goods = random.Random(3)
for z in (.10, .55, 1.0, 1.45, 1.90):
    cbox(bm, SH @ T(0, z, .14), (1.24, .03, .28), PALE, .008)
    bar(bm, SH @ V((-.6, z + .12, .28)), SH @ V((.6, z + .12, .28)), .012, MUST)
    x = -.55
    while x < .38:
        w, t = goods.uniform(.10, .20), goods.uniform(.14, .30)
        if goods.random() < .35:
            lathe(bm, SH @ facing((x + w / 2, z + .015, .14), (0, 1, 0), (0, 0, 1)), [(0, w * .42), (t * .8, w * .42), (t * .85, w * .25), (t, w * .25)], [goods.choice((TURQ, QUILT, PALE)), METAL, MUST], 12)
        else:
            cbox(bm, SH @ T(x + w / 2, z + .015 + t / 2, .14), (w - .015, t, .20), goods.choice((QUILT, TURQ, CORAL, MUST, PALE)), .012)
        x += w + .015
finish(bm, "Supply_Shelves", room)
collider("Collision_Shelves", room, [SH @ V(p) for p in corners((-.64, 0, 0), (.64, 2.2, .30))])
FR = T(1.55, -.74) @ Matrix.Rotation(math.radians(70), 4, "Z")       # a low rocker beside bed 1, turned to face whoever lies there
bm = bmesh.new()
for s in (-1, 1):
    tube(bm, [FR @ V((s * .24, y, .025 + .20 * y * y)) for y in np.linspace(-.38, .42, 9)], .018, MUST, 8, .04)
    for y in (-.20, .20):
        bar(bm, FR @ V((s * .24, y, .04)), FR @ V((s * .24, y * 1.02, .36)), .028, MUST)
    bar(bm, FR @ V((s * .24, .20, .36)), FR @ V((s * .22, .36, .92)), .030, MUST)
    cbox(bm, FR @ T(s * .27, -.01, .58), (.05, .42, .025), METAL, .008)
    bar(bm, FR @ V((s * .26, -.18, .36)), FR @ V((s * .27, -.18, .57)), .022, MUST)
cbox(bm, FR @ T(0, 0, .365), (.46, .44, .07), CORAL, .03)
cbox(bm, FR @ T(0, .285, .64) @ Matrix.Rotation(-.27, 4, "X"), (.42, .06, .46), TURQ, .028)
finish(bm, "Friends_Rocker", room)
collider("Collision_Rocker", room, [FR @ V(p) for p in corners((-.29, -.34, 0), (.29, .42, .92))])
marker("Seat_02", room, FR.translation, FR.to_3x3() @ V((0, -1, 0)), size=.3)

# ---------------------------------------------------------------- something green, and the hills of home
bm = bmesh.new()
HL = facing((-3.31, -1.05, 1.02), (1, 0, 0))                         # layered hills cut from scrap plate, above the visitor's couch
cbox(bm, HL @ T(0, .56, .02), (1.9, 1.12, .04), QUILT, .01)
for k, (base, amp, ph, m) in enumerate(((.74, .10, .4, TURQ), (.52, .12, 2.1, MOSS), (.30, .10, 4.0, TURQ), (.14, .06, 1.2, MOSS))):
    z = .045 + k * .018
    top = [(x, base + amp * math.sin(x * 2.6 + ph) + amp * .4 * math.sin(x * 5.1 + ph * 2)) for x in np.linspace(-.90, .90, 25)]
    for (xa, ya), (xb, yb) in zip(top, top[1:]):
        quadset(bm, [HL @ V(p) for p in ((xa, .05, z), (xb, .05, z), (xb, yb, z), (xa, ya, z), (xa, .05, z + .016), (xb, .05, z + .016), (xb, yb, z + .016), (xa, ya, z + .016))], BOXF, m)
lathe(bm, HL @ T(.48, .96, .045), [(0, .085), (.02, .085)], [MUST], 22)
for s in (-1, 1):
    cbox(bm, HL @ T(s * .96, .56, .04), (.05, 1.18, .08), METAL, .012)
    cbox(bm, HL @ T(0, .56 + s * .57, .04), (1.96, .05, .08), METAL, .012)
leaf = random.Random(8)
for x, y, L, tin in ((3.08, -.20, .30, CORAL), (3.10, -1.95, .26, MUST)):                             # ferns in old ration tins
    cbox(bm, T(3.13, y, 1.0), (.30, .34, .03), METAL, .008)
    lathe(bm, T(x, y, 1.015), [(0, .085), (.14, .095), (.14, .08), (.12, .075)], [tin, METAL, DARK, MOSS], 16)
    for k in range(14):
        a, t = leaf.uniform(0, 2 * math.pi), leaf.uniform(.5, 1)
        d = V((math.cos(a) * .55, math.sin(a), 0))
        p = [V((x, y, 1.12)) + d * L * t * u * .8 + UP * (L * 1.1 * t * (u - .55 * u * u)) for u in (0, .35, .7, 1)]
        for i, (q, r) in enumerate(zip(p, p[1:])):
            bar(bm, q, r, .034 * (1, .85, .45)[i], MOSS, .006)
finish(bm, "Green_Things", room)
bm = bmesh.new()                                                     # lamps, grab rail, washbasin
for x, y in ((-2.2, -.9), (-2.2, 1.0), (.9, -1.1), (2.3, 1.2)):
    cbox(bm, T(x, y, H - .03), (.9, .30, .06), METAL, .015)
    box(bm, T(x, y, H - .066), (.78, .20, .012), WARM)
tube(bm, [(-1.9, -.12, 2.30), (.95, -.12, 2.30)], .016, MUST, 8)
for x in (-1.85, -.45, .9):
    bar(bm, (x, -.12, 2.30), (x, -.12, H), .022, METAL)
WB = facing((.62, Y1 - .03, .80), (0, -1, 0))
cbox(bm, WB @ T(0, 0, .16), (.44, .20, .32), PALE, .04)
cbox(bm, WB @ T(0, .09, .17), (.32, .03, .20), METAL, .01)
tube(bm, [WB @ V((0, .08, .04)), WB @ V((0, .28, .04)), WB @ V((0, .28, .18)), WB @ V((0, .22, .18))], .014, METAL, 8, .04)
cbox(bm, WB @ T(0, .58, .02), (.40, .34, .03), METAL, .02)
finish(bm, "Lamps_And_Basin", room)
collider("Collision_Basin", room, [WB @ V(p) for p in corners((-.22, -.80, 0), (.22, .10, .33))])
marker("Interact_01", room, (-1.05, 1.36, 0), (0, 1, 0), size=.3)    # medic's station
marker("Interact_02", room, TB @ V((-.80, .86, 0)), (1, 0, 0), size=.3)                      # treatment bed and scanner
marker("Interact_03", room, SH @ V((0, 0, .72)), (-1, 0, 0), size=.3)                        # supplies
marker("Interact_04", room, (1.62, 1.12, 0), (1, 0, 0), size=.3)     # surgery
for n, (M, z) in enumerate(((BED1, .50), (BED2, .50), (VB, .56), (TB, .65), (ST, .71))):
    marker(f"Lie_{n + 1:02d}", room, M @ V((0, .10, z)), M.to_3x3() @ V((0, -1, 0)), size=.3)
unwrap(room)

h = V(scanner.location)
clip(scanner, "Scanner_Sweep", "location", [(1, h), (15, h), (85, h + V((0, 1.62, 0))), (100, h + V((0, 1.62, 0))), (165, h), (180, h)])
clip(line, "Scanner_Sweep", "scale", [(1, (.02, 1, 1)), (12, (1, 1, 1)), (168, (1, 1, 1)), (180, (.02, 1, 1))])
scene.frame_set(1)
export("borrowed_fortune_medical_bay", room)
tally("medical bay", room)

# ---------------------------------------------------------------- pictures
cam = space(scene, .42)
arm = crew()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "borrowed_fortune_medical_bay.blend"))
for p, e, size in (((-2.2, -.9, 2.42), 42, 1.0), ((-2.2, 1.0, 2.42), 38, 1.0), ((.9, -1.1, 2.42), 42, 1.0), ((2.3, 1.2, 2.42), 34, .8), ((-.25, .35, 2.40), 26, .6)):
    light("Lamp", "AREA", e * 1.8, (1, .90, .78), p, (0, 0, -1), size=size)
LIE = {**pair(upper_arm=[(Y, 40)], forearm=[(ELBOW, 6)], fingers=[(Y, 14)], fingertips=[(Y, 14)]), "head": [(X, 8)]}
cast(arm, TB @ T(0, .13, .75) @ Matrix.Rotation(-math.pi / 2, 4, "X"), LIE)                          # on the back, head towards +Y
cast(arm, TB @ T(-.80, 1.10) @ Matrix.Rotation(math.radians(98), 4, "Z"), {**WORK, "chest": [(X, 6)], "head": [(X, 14)]})
friend = {**seated(2, -4, 0), **pair(upper_arm=[(Y, 35), (X, -14)], forearm=[(TWIST, 40), (ELBOW, 40)], hand=[(TWIST, 30)], fingers=[(Y, 14)], fingertips=[(Y, 14)])}
cast(arm, FR, friend, SIT)
for o in room.children_recursive:                                    # the camera stands where the forward wall is
    if o.name.startswith(("Wall_Fore", "Door_02")):
        o.hide_render = True
play("Scanner_Sweep")
if wanted("64_medical_bay"):
    scene.frame_set(38)
    look(cam, (-.80, -3.75, 1.72), (.10, .4, 1.00), 16)
    render("64_medical_bay")
if wanted("65_medical_bed"):
    scene.frame_set(46)
    look(cam, (1.05, -1.75, 1.62), (-.42, .55, .82), 24)
    render("65_medical_bed")
