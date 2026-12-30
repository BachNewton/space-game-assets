"""Builds the engine room of the Borrowed Fortune: the Follower, a small field coil that the big drum's coils obey.

Run:  python run_blender.py build_engine_room.py      (SHOTS=62 or 63 renders one picture, DRAFT=1 draws it small)

Writes borrowed_fortune_engine_room.blend/.glb and renders/62 and 63. The room fills the port hull between the stores
room and the courier drive, beside the drum's aft end. Its origin, on the lower deck, is (8.75, 14.1, -3.5) in the
ship's layout. The Follower turns about the same axis direction as the drum, with the same sixteen cells.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from room_kit import *                           # noqa: E402,F403

scene = start(481)
room = new_root("BorrowedFortune_EngineRoom")
OUTLINE = [(-3.45, 0), (2.95, 0), (3.45, 1.2), (3.45, 5.3), (2.75, 6.4), (2.2, 7.0), (-3.3, 7.0), (-3.45, 6.8)]
Y0, Y1, DECK = -2.8, 2.8, 3.0
C, R = V((0, .20, 3.72)), 1.92                   # middle and radius of the Follower
AX = aft_frame(*C)                               # local Z runs aft, like the drum
paints = random.Random(5)
shell(room, OUTLINE, Y0, Y1, [(-1, -2.55, 0)], lambda z: paints.choice((TURQ, TURQ, TURQ, METAL) if z < 1.1 else (PALE, PALE, PALE, METAL, TURQ) if z < 5.6 else (METAL, DARK)),
      lambda: paints.choice((METAL, METAL, DARK, PALE)))
door = doorway(room, 1, -1, -2.55, Y0, 0, CORAL)

# ---------------------------------------------------------------- the Follower
bm = bmesh.new()                                 # cradle, hoops and straps: the drum's frame in small
for y in (-.92, .92):
    lathe(bm, AX @ T(0, 0, y), [(-.10, R + .02), (-.10, R + .20), (.10, R + .20), (.10, R + .02), (-.10, R + .02)], [METAL], 48)
    lathe(bm, AX @ T(0, 0, y), [(-.06, R + .19), (-.06, R + .235), (.06, R + .235), (.06, R + .19), (-.06, R + .19)], [MUST], 48)
    for deg in (20, 160, 270 - 48, 270 + 48):                        # turnbuckles on the straps
        a = -math.radians(deg)
        F = AX @ T(0, 0, y) @ Matrix.Rotation(a, 4, "Z") @ T(R + .26, 0, 0)
        cbox(bm, F, (.12, .34, .20), DARK, .02)
        for e in (-1, 1):
            box(bm, F @ T(.02, e * .23, 0), (.08, .10, .15), METAL)
    for s in (-1, 1):                                                # splayed legs onto the deck
        bar(bm, (s * 1.35, C.y + y, C.z - 1.66), (s * 1.75, C.y + y, .10), .20, METAL, .24)
        bar(bm, (s * .55, C.y + y, C.z - R - .12), (s * 1.70, C.y + y, .16), .13, DARK, .15)
        cbox(bm, T(s * 1.75, C.y + y, .06), (.46, .42, .12), DARK, .02)
        bar(bm, (s * (R + .16), C.y + y, C.z + .3), (s * (R + .16) - s * .55, C.y + y, 6.95), .11, METAL, .13)
for s in (-1, 1):
    bar(bm, (s * 1.75, C.y - .92, .28), (s * 1.75, C.y + .92, .28), .13, METAL, .16)
for deg in (38, 142):
    c, d = math.cos(math.radians(deg)) * (R + .16), -math.sin(math.radians(deg)) * (R + .16)
    bar(bm, AX @ V((c, d, -.92)), AX @ V((c, d, .92)), .11, METAL)
cbox(bm, T(0, C.y, .34), (2.3, 1.5, .68), TURQ, .05)                 # sump and pump casing under the wheel
cbox(bm, T(0, C.y, .72), (1.7, 1.2, .10), METAL, .02)
for x in (-.75, -.25, .25, .75):
    radiator(bm, facing((x, C.y - .76, .36), (0, -1, 0)), .40, .42, PALE)
finish(bm, "Follower_Frame", room)

bm = bmesh.new()                                 # hub and spider that the wheel turns on
lathe(bm, AX, [(-1.10, .30), (-1.10, .46), (-.98, .52), (.98, .52), (1.10, .46), (1.10, .30)], [METAL, CORAL, DARK, CORAL, METAL], 28)
for y in (-1.06, 1.06):
    for k in range(3):
        a = 2 * math.pi * (k + .25) / 3
        bar(bm, AX @ V((.42 * math.cos(a), .42 * math.sin(a), y)), AX @ V(((R + .1) * math.cos(a), (R + .1) * math.sin(a), y * .92)), .13, METAL, .11)
finish(bm, "Follower_Hub", room)

SCHEMES = ((TURQ, {1: MUST, 6: METAL, 7: METAL, 12: CORAL}), (METAL, {5: TURQ, 9: MUST, 10: MUST, 14: CORAL, 2: PALE}))
wheels, cells = [], []
for n, (z0, z1, (base, odd)) in enumerate(((-.78, -.05, SCHEMES[0]), (.05, .78, SCHEMES[1]))):       # two turning halves, segments from the same yards as the drum's
    bm = bmesh.new()
    F = AX @ T(0, 0, (z0 + z1) / 2)
    h = (z1 - z0) / 2
    for k in range(16):
        a0, a1 = 2 * math.pi * (k + .11) / 16, 2 * math.pi * (k + .89) / 16
        m = odd.get(k, base)
        sector(bm, F, 1.36, R - .03, a0, a1, -h + .03, h - .03, m, 2, .06)
        sector(bm, F, R - .06, R - .005, a0 + .03, a1 - .03, -.05, .05, METAL if m != METAL else DARK, 1)
        for r in (1.50, 1.86):                                       # clamp bolts on the open face
            lathe(bm, F @ T(r * math.cos((a0 + a1) / 2), r * math.sin((a0 + a1) / 2), (-h + .03) if n == 0 else h - .03) @ Matrix.Rotation(math.pi if n == 0 else 0, 4, "X"), [(-.01, .04), (.03, .035)], [DARK], 6)
    for r0, r1 in ((1.24, 1.36), (.56, .66)):
        sector(bm, F, r0, r1, 0, 2 * math.pi, -h + .05, h - .05, DARK, 48)
    wheel = finish(bm, f"Follower_Wheel_{n + 1}", room, tuple(F.translation))
    bm = bmesh.new()
    for k in range(16):                                              # the same cyan cells as between the drum's segments
        sector(bm, F, 1.38, R - .09, 2 * math.pi * (k - .085) / 16, 2 * math.pi * (k + .085) / 16, -h + .05, h - .05, CYAN, 1)
    cells.append((finish(bm, f"Core_Cells_{n + 1}", wheel, tuple(F.translation)), 1))
    bm = bmesh.new()
    e = -1 if n == 0 else 1
    for k in range(16):                                              # emitter grid of the end face
        a = 2 * math.pi * k / 16
        c, d = math.cos(a), math.sin(a)
        bar(bm, F @ V((c * .68, d * .68, e * (h - .16))), F @ V((c * 1.22, d * 1.22, e * (h - .16))), .075, CYAN, .06)
    cells.append((finish(bm, f"Core_Grid_{n + 1}", wheel, tuple(F.translation)), 1))
    wheels.append(wheel)
bm = bmesh.new()                                 # the lamp in the hub that crews watch
for e in (-1, 1):
    lathe(bm, AX @ T(0, 0, e * 1.10) @ Matrix.Rotation(0 if e > 0 else math.pi, 4, "X"), [(0, .27), (.05, .25), (.10, .14)], [CYAN], 24)
eye = finish(bm, "Core_Eye", room, tuple(C))

brakes = []
for s in (-1, 1):                                # brake shoes that close on the wheel when the drive is thrown out
    bm = bmesh.new()
    F = AX @ Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z")
    sector(bm, F, R + .26, R + .35, -.17, .17, -.62, .62, CORAL, 4)
    sector(bm, F, R + .23, R + .27, -.15, .15, -.58, .58, DARK, 4)
    bar(bm, F @ V((R + .33, 0, -.3)), F @ V((R + .33, 0, .3)), .08, METAL)
    ob = finish(bm, "Brake_Port" if s > 0 else "Brake_Stbd", room, tuple(F @ V((R + .35, 0, 0))))
    brakes.append((ob, V((-s * .23, 0, 0))))

# ---------------------------------------------------------------- where power, heat and coolant go
bm = bmesh.new()
for i, (y, z, r, m) in enumerate(((-.42, 6.08, .15, CORAL), (-.05, 6.22, .15, DARK), (.32, 6.08, .10, MUST), (.66, 6.20, .12, CORAL))):      # feeds from the big drum, same colours as outside
    tube(bm, [(-3.42, y, z), (-1.55, y, z), (-.75 + i * .12, y, C.z + R + .10)], r, m, 10, .5)
    lathe(bm, facing((-3.40, y, z), (1, 0, 0)), [(0, r + .10), (.08, r + .10), (.10, r + .05), (.22, r + .04)], [METAL], 14)
cbox(bm, T(-.45, C.y, C.z + R + .24), (1.35, 1.35, .30), METAL, .05)
for x, m, z in ((-1.9, CORAL, 5.6), (0, PALE, 6.1), (1.75, TURQ, 5.6)):                               # out to the three mismatched drives, one colour each
    tube(bm, [(x * .35, C.y + .45, C.z + R + .32), (x * .35, C.y + .45, 6.62), (x, C.y + 1.3, 6.62), (x, Y1 - .35, 6.62), (x, Y1 - .18, z), (x, Y1 - .18, 4.95)], .11, m, 10, .35)
    F = facing((x, Y1 - .03, 4.62), (0, -1, 0))
    cbox(bm, F @ T(0, 0, .10), (.62, .74, .22), m, .04)
    lathe(bm, F @ T(0, -.06, .21), [(0, .20), (.03, .20), (.03, .15), (.02, .14)], [METAL, METAL, CYAN], 20)
    bar(bm, F @ V((0, -.06, .24)), F @ V((.09, .04, .24)), .018, CORAL)
finish(bm, "Power_Lines", room)
bm = bmesh.new()
for k, (z, m) in enumerate(((.30, PALE), (.52, CORAL))):             # coolant: pale goes out cold, coral comes back hot
    y = C.y - .3 + k * .6
    tube(bm, [(1.1, y, z), (2.02, y, z), (2.02, y, z + 1.0 + k * .2), (3.25, y, z + 1.0 + k * .2), (3.25, y, 4.35 + k * .1)], .095, m, 10, .22)
    lathe(bm, T(2.02, y, z + .55), [(-.10, .15), (.10, .15)], [METAL], 12)
W = facing((3.42, .2, 4.72), (-1, 0, 0))
radiator(bm, W, 4.6, .95, PALE)                                      # exchanger behind the hull radiator, glowing with waste heat
for k in range(9):
    box(bm, W @ T(-1.95 + k * .49, 0, .055), (.09, .80, .03), WARM)
lathe(bm, facing((3.12, -1.9, 1.55), (-1, 0, 0)), [(0, .16), (.05, .16), (.05, .05), (.14, .05)], [METAL], 14)
for k in range(10):
    a, b = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
    F = facing((2.98, -1.9, 1.55), (-1, 0, 0))
    bar(bm, F @ V((.20 * math.cos(a), .20 * math.sin(a), 0)), F @ V((.20 * math.cos(b), .20 * math.sin(b), 0)), .035, MUST)
    if k % 2 == 0:
        bar(bm, F @ V((0, 0, 0)), F @ V((.20 * math.cos(a), .20 * math.sin(a), 0)), .022, METAL)
tube(bm, [(3.25, -1.9, 1.55), (3.25, -1.9, 4.2)], .07, METAL, 8)
finish(bm, "Coolant_Loop", room)
vents = []
for k, x in enumerate((-1.0, 1.0)):                                  # ceiling dampers that spring open in an emergency
    F = facing((x, -1.95, 6.96), (0, 0, -1), (0, 1, 0))
    bm = bmesh.new()
    box(bm, F, (1.0, .74, .04), DARK)
    for s in (-1, 1):
        cbox(bm, F @ T(s * .52, 0, .04), (.07, .84, .10), METAL, .012)
        cbox(bm, F @ T(0, s * .40, .04), (1.0, .07, .10), METAL, .012)
    finish(bm, f"Vent_{k + 1}_Frame", room)
    bm = bmesh.new()
    cbox(bm, F @ T(0, 0, .055), (.94, .70, .035), MUST, .01)
    for q in (-.22, 0, .22):
        box(bm, F @ T(0, q, .078), (.80, .06, .015), DARK)
    vents.append(finish(bm, f"Vent_{k + 1}_Flap", room, tuple(F @ V((0, .35, .055)))))

# ---------------------------------------------------------------- upper deck, stair and rails
bm = bmesh.new()
GAL = (((-3.42, Y0 + .02), (-2.42, 1.50)), ((-3.42, 1.50), (3.42, Y1 - .02)))
for (x0, y0), (x1, y1) in GAL:
    nx, ny = max(1, round((x1 - x0) / .95)), max(1, round((y1 - y0) / .95))
    for i in range(nx):
        for k in range(ny):
            w, h = (x1 - x0) / nx, (y1 - y0) / ny
            cbox(bm, T(x0 + (i + .5) * w, y0 + (k + .5) * h, DECK - .02), (w - .015, h - .015, .04), paints.choice((METAL, METAL, DARK)), .006)
    span(bm, (x0, y0, DECK - .16), (x1, y1, DECK - .045), DARK, 0)
for p, q in (((-2.42, Y0 + .02), (-2.42, 1.50)), ((-2.42, 1.50), (3.42, 1.50))):
    bar(bm, (*p, DECK - .10), (*q, DECK - .10), .06, MUST, .19)
bar(bm, (-3.42, -1.0, 2.15), (-2.44, -1.0, DECK - .15), .09, METAL)      # bracket off the wall: no post in the way of the door
for x, y in ((-1.95, 1.5), (1.9, 1.5)):
    bar(bm, (x, y, 0), (x, y, DECK - .15), .11, METAL)
for k in range(5):                                                   # lamps under the deck
    box(bm, T(-2.6 + k * 1.2, 2.15, DECK - .17), (.7, .16, .03), WARM)
box(bm, T(-2.95, -1.0, DECK - .17), (.16, 1.4, .03), WARM)
SX, S0, S1, N = 2.62, -1.95, 1.50, 14                                # stair up the port side
for i in range(N):
    y, z = S0 + (i + .5) * (S1 - S0) / N, (i + 1) * DECK / N
    cbox(bm, T(SX, y, z - .02), (.62, (S1 - S0) / N + .04, .04), METAL, .008)
    box(bm, T(SX, y - (S1 - S0) / N / 2 + .01, z + .002), (.62, .03, .012), MUST)
for s in (-1, 1):
    bar(bm, (SX + s * .32, S0 - .05, .02), (SX + s * .32, S1, DECK - .04), .05, DARK, .20)
    for t in (.06, .36, .66, .96):
        p = V((SX + s * .32, S0, .1)).lerp(V((SX + s * .32, S1, DECK)), t)
        bar(bm, p, p + UP * .84, .03, METAL)
    tube(bm, [(SX + s * .32, S0, .94), (SX + s * .32, S1, DECK + .84)], .018, MUST, 7)
railing(bm, room, "Side", [(-2.42, Y0 + .05), (-2.42, 1.50), (SX - .34, 1.50)], DECK)
finish(bm, "Upper_Deck", room)

# ---------------------------------------------------------------- control desk, hand shut-off, warning lamps
DESK = T(.85, -1.86) @ Matrix.Rotation(math.pi, 4, "Z")              # the drive-minder faces aft, looking up at the wheel
bm = bmesh.new()
desk(bm, DESK, 1.55, PALE, CORAL, ((-.50, .38, "bars"), (0, .42, "sweep"), (.50, .38, "wave")), True)
finish(bm, "Control_Desk", room)
DUMP = facing((-1.05, Y0 + .03, 1.22), (0, 1, 0))
bm = bmesh.new()
cbox(bm, DUMP @ T(0, 0, .06), (1.05, .86, .12), MUST, .03)           # striped backboard round the throw handle
for k in range(-2, 3):
    box(bm, DUMP @ T(k * .21, .36, .125) @ Matrix.Rotation(.5, 4, "Z"), (.07, .10, .012), DARK)
    box(bm, DUMP @ T(k * .21, -.36, .125) @ Matrix.Rotation(.5, 4, "Z"), (.07, .10, .012), DARK)
for s in (-1, 1):
    cbox(bm, DUMP @ T(s * .30, .10, .17), (.12, .20, .12), METAL, .02)
    cbox(bm, DUMP @ T(s * .30, -.20, .15), (.14, .10, .07), DARK, .015)
tube(bm, [DUMP @ V((.42, .20, .10)), DUMP @ V((.42, .75, .10)), DUMP @ V((.42, 1.6, .10))], .035, CORAL, 8)
finish(bm, "Shutoff_Panel", room)
bm = bmesh.new()
for s in (-1, 1):
    bar(bm, DUMP @ V((s * .30, .10, .20)), DUMP @ V((s * .30, .34, .42)), .045, METAL)
tube(bm, [DUMP @ V((-.36, .35, .43)), DUMP @ V((.36, .35, .43))], .032, CORAL, 10)
lever = finish(bm, "Shutoff_Handle", room, tuple(DUMP @ V((0, .10, .20))))
alarms = []
for i, (p, n) in enumerate((((-2.9, Y0 + .04, 2.62), (0, 1, 0)), ((1.6, Y0 + .04, 5.2), (0, 1, 0)), ((3.40, -1.7, 3.6), (-1, 0, 0)), ((-1.0, Y1 - .04, 5.75), (0, -1, 0)))):
    F = facing(p, n)
    bm = bmesh.new()
    lathe(bm, F, [(0, .16), (.05, .16), (.05, .11), (.02, .10)], [METAL, METAL, DARK, DARK], 16)
    for s in (-1, 1):
        bar(bm, F @ V((s * .13, 0, .04)), F @ V((s * .09, 0, .17)), .02, METAL)
    bar(bm, F @ V((-.10, 0, .17)), F @ V((.10, 0, .17)), .02, METAL)
    finish(bm, f"Alarm_{i + 1}_Cage", room)
    bm = bmesh.new()
    lathe(bm, F, [(.02, .085), (.09, .08), (.14, .045)], [RED], 14)
    alarms.append(finish(bm, f"Alarm_{i + 1}_Lamp", room, tuple(F @ V((0, 0, .02)))))

# ---------------------------------------------------------------- spares, tools and the crew's own touches
bm = bmesh.new()
B = facing((-.15, Y1 - .03, 0), (0, -1, 0))                          # bench along the after wall, under the upper deck
cbox(bm, B @ T(0, .74, .32), (2.5, .07, .60), MUST, .015)
for x in (-1.15, 0, 1.15):
    cbox(bm, B @ T(x, .36, .32), (.07, .70, .50), METAL, .015)
for x, m in ((-.58, CORAL), (.58, TURQ)):
    for z in (.18, .42):
        cbox(bm, B @ T(x, z, .33), (.98, .20, .48), m, .015)
        box(bm, B @ T(x, z, .585), (.24, .03, .03), METAL)
cbox(bm, B @ T(0, 1.42, .04), (2.4, .92, .05), DARK, .01)            # tool board
for k in range(7):                                                   # spanners, large to small
    x, L = -1.05 + k * .14, .52 - k * .045
    bar(bm, B @ V((x, 1.74 - L, .09)), B @ V((x, 1.74, .09)), .030, METAL, .015)
    sector(bm, B @ T(x, 1.76, .08), .022, .048, .6, 5.3, 0, .02, METAL, 8)
for x, m in ((.10, CORAL), (.28, MUST), (.46, TURQ)):                # mallets
    bar(bm, B @ V((x, 1.18, .09)), B @ V((x, 1.62, .09)), .028, m)
    cbox(bm, B @ T(x, 1.68, .10), (.15, .09, .08), DARK, .015)
for r in (.17, .11, .06):                                            # a coil of wire on its peg
    sector(bm, B @ T(.86, 1.52, .08), r - .02, r + .02, 0, 2 * math.pi, 0, .04, CORAL if r > .12 else MUST, 18)
lathe(bm, B @ T(-.85, .775, .30) @ facing((0, 0, 0), (0, 1, 0), (0, 0, 1)), [(0, .10), (.10, .10), (.10, .055), (.15, .055)], [DARK, METAL, METAL], 14)     # vice
cbox(bm, B @ T(-.85, .97, .30), (.26, .12, .09), TURQ, .02)
sector(bm, B @ T(.20, .86, .34), .10, .28, .35, 2.79, -.08, .08, PALE, 4, .02)                       # a cracked cell segment waiting for repair
finish(bm, "Workbench", room)
bm = bmesh.new()
RK = facing((-3.42, 1.35, 0), (1, 0, 0))                             # spare segments racked by the starboard wall
for x in (-1.20, 0, 1.20):
    cbox(bm, RK @ T(x, 1.2, .24), (.06, 2.4, .44), METAL, .01)
for z in (.12, .88, 1.64):
    cbox(bm, RK @ T(0, z, .24), (2.44, .05, .46), METAL, .01)
    for i, x in enumerate((-.90, -.30, .30, .90)):
        m = paints.choice((TURQ, CORAL, MUST, PALE, METAL))
        sector(bm, RK @ T(x, z - .10, .24), .15, .56, math.pi / 2 - .42, math.pi / 2 + .42, -.17, .17, m, 3, .03)
        box(bm, RK @ T(x, z + .30, .425), (.05, .36, .02), CYAN if (i + round(z)) % 3 == 0 else DARK)
    bar(bm, RK @ V((-1.2, z + .36, .46)), RK @ V((1.2, z + .36, .46)), .025, MUST)
finish(bm, "Spares_Rack", room)
bm = bmesh.new()
K = facing((3.0, 2.2, DECK), (0, 0, 1), (0, 1, 0))                   # upstairs: a hammock, a kettle on the hot pipe, a mug
for i in range(13):
    u = i / 12
    y, z = 1.80 + .80 * u, DECK + 1.0
    pts = [(-2.0 + 1.9 * t, y, z - .34 * math.sin(math.pi * t) + .10 * abs(u - .5) * 2) for t in np.linspace(0, 1, 9)]
    for a, b in zip(pts, pts[1:]):
        bar(bm, a, b, .070, CORAL if i % 4 < 2 else MUST, .012)
for x in (-2.0, -.10):
    bar(bm, (x, 1.76, DECK + 1.08), (x, 2.64, DECK + 1.08), .035, METAL)
    e = -1 if x < -1 else 1
    for y in (1.76, 2.64):
        bar(bm, (x, y, DECK + 1.08), (x + e * .22, 2.2, DECK + 1.95), .012, DARK)
    bar(bm, (x + e * .22, 2.2, DECK + 1.95), (x + e * .22, 2.2, 6.95), .012, DARK)
cbox(bm, T(2.15, Y1 - .20, DECK + .80), (.75, .34, .05), METAL, .012)
for s in (-1, 1):
    bar(bm, (2.15 + s * .3, Y1 - .03, DECK + .56), (2.15 + s * .3, Y1 - .30, DECK + .78), .025, METAL)
lathe(bm, T(2.0, Y1 - .20, DECK + .825), [(0, .085), (.02, .095), (.13, .075), (.16, .030), (.18, .012)], [METAL, METAL, METAL, DARK], 16)
lathe(bm, T(2.28, Y1 - .20, DECK + .825), [(0, .032), (.075, .036), (.075, .029), (.01, .026)], [CORAL, CORAL, DARK], 12)
finish(bm, "Quiet_Corner", room)
bm = bmesh.new()                                                     # overhead beams, lamps, chain hoist
for y in (-1.9, 0, 1.9):
    cbox(bm, T(-.4, y, 6.90), (5.3, .16, .18), METAL, .02)
for x in (-2.2, 0, 1.7):
    cbox(bm, T(x, -1.35, 6.93), (.9, .26, .10), DARK, .015)
    box(bm, T(x, -1.35, 6.875), (.78, .16, .015), WARM)
for y in (-2.0, 0, 2.0):
    box(bm, facing((3.41, y, 2.35), (-1, 0, 0)), (.9, .10, .04), WARM)
    box(bm, facing((-3.41, y, 5.3), (1, 0, 0)), (.9, .10, .04), WARM)
finish(bm, "Overheads", room)

# ---------------------------------------------------------------- collision, markers
for i, ((x0, y0), (x1, y1)) in enumerate(GAL):
    collider(f"Collision_UpperDeck_{i + 1}", room, ((x0, y0, DECK - .16), (x1, y1, DECK)))
collider("Collision_Stair", room, [(SX + s * .32, y, z) for s in (-1, 1) for y, z in ((S0 - .12, 0), (S1, DECK), (S1, DECK - .25), (S0 + .2, 0))])
collider("Collision_Follower", room, [AX @ V(((R + .36) * math.cos(a), (R + .36) * math.sin(a), y)) for a in turn(16) for y in (-1.15, 1.15)])
collider("Collision_Cradle", room, ((-2.0, C.y - 1.15, 0), (2.0, C.y + 1.15, 1.6)))
collider("Collision_Desk", room, [DESK @ V(p) for p in corners((-.78, -.52, 0), (.78, 0, 1.1))])
collider("Collision_Bench", room, [B @ V(p) for p in corners((-1.26, 0, 0), (1.26, 1.9, .64))])
collider("Collision_Spares", room, [RK @ V(p) for p in corners((-1.24, 0, 0), (1.24, 2.4, .5))])
collider("Collision_Hammock", room, ((-2.0, 1.76, DECK + .62), (-.1, 2.64, DECK + 1.1)))
marker("Interact_01", room, DESK @ V((0, .32, 0)), (0, 1, 0), size=.3)                       # control desk
marker("Interact_02", room, DUMP @ V((0, -1.22, .75)), (0, -1, 0), size=.3)                 # hand shut-off
marker("Interact_03", room, B @ V((0, 0, 1.05)), (0, 1, 0), size=.3)                        # workbench
marker("Interact_04", room, (2.3, 2.15, DECK), (0, 1, 0), size=.3)                          # kettle
marker("Stand_01", room, DESK @ V((0, .32, 0)), (0, 1, 0), size=.3)
marker("Core_Center", room, C, (0, -1, 0), size=.5)
unwrap(room)

# ---------------------------------------------------------------- clips
full, TURN = (1, 1, 1), 2 * math.pi
for i, w in enumerate(wheels):
    d = 1 if i == 0 else -1
    clip(w, "Core_Idle", "rotation_euler", [(1, (0, 0, 0)), (481, (0, d * TURN, 0))], "LINEAR")
    clip(w, "Core_Charge", "rotation_euler", [(1, (0, 0, 0)), (60, (0, d * .5 * TURN, 0)), (120, (0, d * 2.5 * TURN, 0)), (180, (0, d * 6 * TURN, 0))])
    clip(w, "Core_Shutdown", "rotation_euler", [(1, (0, 0, 0)), (40, (0, d * .20 * TURN, 0)), (90, (0, d * .25 * TURN, 0)), (120, (0, d * .25 * TURN, 0))])
    clip(w, "Core_Breach_Warning", "rotation_euler", [(1, (0, 0, 0))] + [(1 + 10 * k, (.006 * (-1) ** k, d * TURN * k / 12, .006 * (-1) ** (k // 2))) for k in range(1, 12)] + [(121, (0, d * TURN, 0))], "LINEAR")
DIM = (.90, 1, .90)
for ob, _ in cells:
    clip(ob, "Core_Idle", "scale", [(1, DIM), (121, (.97, 1, .97)), (241, DIM), (361, (.97, 1, .97)), (481, DIM)])
    clip(ob, "Core_Charge", "scale", [(1, DIM), (50, DIM), (150, (1.02, 1.12, 1.02)), (180, (1.02, 1.12, 1.02))])
    clip(ob, "Core_Shutdown", "scale", [(1, DIM), (18, (.95, 1, .95)), (60, (.70, .05, .70)), (120, (.70, .05, .70))])
    clip(ob, "Core_Breach_Warning", "scale", [(1 + 10 * k, (1.02, 1.10, 1.02) if k % 2 else (.78, .5, .78)) for k in range(13)])
clip(eye, "Core_Idle", "scale", [(1, full), (121, (1, 1.05, 1)), (241, full), (361, (1, 1.05, 1)), (481, full)])
clip(eye, "Core_Charge", "scale", [(1, full), (150, (1.25, 1.10, 1.25)), (180, (1.25, 1.10, 1.25))])
clip(eye, "Core_Shutdown", "scale", [(1, full), (60, (.4, .92, .4)), (120, (.4, .92, .4))])
for ob, d in brakes:
    h = V(ob.location)
    clip(ob, "Core_Shutdown", "location", [(1, h), (22, h), (40, h + d), (120, h + d)])
    clip(ob, "Core_Breach_Warning", "location", [(1 + 20 * k, h + d * (.35 if k % 2 else 0)) for k in range(7)])
clip(lever, "Core_Shutdown", "rotation_euler", [(1, (0, 0, 0)), (6, (.08, 0, 0)), (20, (-1.75, 0, 0)), (120, (-1.75, 0, 0))])
for ob in alarms:
    clip(ob, "Core_Breach_Warning", "scale", [(1 + 15 * k, (1.25, 1.25, 1.25) if k % 2 else (.35, .35, .35)) for k in range(9)])
    clip(ob, "Core_Shutdown", "scale", [(1, (.35,) * 3), (20, (1, 1, 1)), (100, (.35,) * 3), (120, (.35,) * 3)])
    ob.scale = (.35, .35, .35)
for ob in vents:
    clip(ob, "Core_Breach_Warning", "rotation_euler", [(1, (0, 0, 0)), (20, (-1.15, 0, 0)), (101, (-1.15, 0, 0)), (121, (0, 0, 0))])
scene.frame_set(1)
export("borrowed_fortune_engine_room", room)
tally("engine room", room)

# ---------------------------------------------------------------- pictures
cam = space(scene, .30)
arm = crew()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "borrowed_fortune_engine_room.blend"))
for p, e, size in (((-.4, -1.35, 6.8), 190, 2.6), ((-2.9, -1.0, 2.7), 45, .9), ((0, 2.1, 2.75), 70, 2.0), ((-2.8, .2, 6.6), 60, 1.2), ((1.6, 2.1, 6.6), 60, 1.2), ((2.7, -1.6, 4.4), 45, .8)):
    light("Lamp", "AREA", e * 1.7, (1, .84, .66), p, (0, 0, -1), size=size)
glow = [light("CoreGlow", "POINT", 60, (.15, .72, 1), (0, y, C.z), shadow_soft_size=.6) for y in (-1.5, 1.9)]
walls = [o for o in room.children_recursive if o.name.startswith(("Wall_Fore", "Door_01", "Shutoff", "Alarm_1", "Alarm_2", "Collision"))]
mate = [cast(arm, DESK @ T(0, .20) @ Matrix(), WORK), cast(arm, T(-2.95, -.55, DECK) @ Matrix.Rotation(math.radians(80), 4, "Z"), stand(1, -6))]
for o in walls:                                                      # the camera stands where the forward wall is
    o.hide_render = True
if wanted("62_engine_room"):
    play("Core_Idle")
    scene.frame_set(70)
    look(cam, (-1.0, -5.35, 2.35), (.18, 0, 3.15), 16)
    render("62_engine_room")
if wanted("63_engine_core"):
    play("Core_Charge")
    scene.frame_set(150)
    for g in glow:
        g.data.energy = 210
    look(cam, (.75, -6.2, 3.45), (0, 0, 3.55), 20)
    render("63_engine_core")
