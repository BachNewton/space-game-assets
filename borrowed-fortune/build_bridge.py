"""Builds the inside of the Borrowed Fortune's wheelhouse: a cramped L with five crisis stations for five partners.

Run:  python run_blender.py build_bridge.py      (SHOTS=12,14 renders only those pictures, DRAFT=1 draws them small)

Writes borrowed_fortune_bridge.blend/.glb and renders/12 to 14. Outline, rake and window posts repeat the wheelhouse in
build_ship.py. Origin on the floor under the middle of the wheelhouse, forward along -Y. That point is
(9.5, -17.8, 3.0) in the ship's own space.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_character import *                    # noqa: E402,F403

scene = start(120)
room = new_root("BorrowedFortune_Bridge")
glass = material("Armoured glass", (.03, .06, .07), 0, .04)
glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .07
glass.surface_render_method = "BLENDED"
PANE = len(MATS)
MATS.append(glass)
BW, BL, SILL, HEADER, CEIL = 6.5, 8.8, .72, 2.30, 2.52
AT = V((8.1, -17.8, 3.0))                                            # this room's origin in the ship's layout


def rake(p):
    """The wheelhouse's backward lean, as in build_ship.py."""
    q = p + AT
    return V((p.x, p.y + min(max((-15.5 - q.y) / 5, 0), 1) * min(max(q.z - 2.2, 0), 4) * .34, p.z))


def ring(grow):
    return [V((*p, 0)) for p in cutrect(BW + grow, BL + grow, (1.5, 2.1, .7, .7))]


WALL, SKIN = ring(-.62), ring(-.24)
UP = V((0, 0, 1))


def slab(bm, a, b, z0, z1, mat, out=.10, inn=0.0):
    """Upright panel along the wall line a to b."""
    n = (b - a).cross(UP).normalized()
    quadset(bm, [p + UP * z for z in (z0, z1) for p in (a - n * inn, b - n * inn, b + n * out, a + n * out)], BOXF, mat)


# ---------------------------------------------------------------- shell: floor, sill, posts, glass, ceiling
bm = bmesh.new()
loft(bm, T(0, 0, -.16), [(0, [p.xy for p in ring(-.3)]), (.12, [p.xy for p in ring(-.3)])], [DARK] * 3)
finish(bm, "Floor_Slab", room, warp=rake)
bm = bmesh.new()
for i in range(8):                                                   # deck plates, no two repairs alike
    for k in range(6):
        x0, y0 = -2.86 + k * .955, -3.62 + i * .955
        cx, cy = x0 + .47, y0 + .47
        lo = 0 if cy > -2.3 else (abs(cx + .15) - 1.35 + (-2.3 - cy) * 1.1)
        if lo > .3 or (cx < -.5 and cy > .75) or cy > 3.9:
            continue
        m = rng.choice((METAL, METAL, METAL, DARK, PALE, PALE))
        cbox(bm, T(cx, cy, -.02), (.935, .935, .04), m, .008)
        for sx in (-.41, .41):
            for sy in (-.41, .41):
                lathe(bm, T(cx + sx, cy + sy, 0), [(-.002, .014), (.003, .012)], [DARK], 6)
        if rng.random() < .3:
            cbox(bm, T(cx, cy, .004), (.5, .34, .012), rng.choice((MUST, TURQ, DARK)), .004)
finish(bm, "Floor_Plates", room)

shell, frames, panes = bmesh.new(), bmesh.new(), bmesh.new()
shutters = []
for i in range(8):
    a, b = WALL[i], WALL[(i + 1) % 8]
    n = max(1, round((ring(-.30)[i] - ring(-.30)[(i + 1) % 8]).length / 1.15))
    N = (b - a).cross(UP).normalized()
    for k in range(n):
        p, q = a.lerp(b, k / n), a.lerp(b, (k + 1) / n)
        plated_over = i in (4, 5, 6) or (i == 7 and k < n / 2)
        door = i == 5 and p.lerp(q, .5).x > 1.0
        L = (q - p).length
        along = (q - p) / L
        bar(frames, p + N * .06, p + N * .06 + UP * CEIL, .13, METAL, .20)
        bar(frames, p - N * .05 + UP * .02, p - N * .05 + UP * CEIL, .05, DARK)
        if door:
            continue
        slab(shell, p, q, 0, SILL, TURQ if not plated_over else PALE, .16)
        slab(shell, p, q, HEADER, CEIL, TURQ, .16)
        for z0, z1 in ((.05, .30), (.34, .66)):                      # raised lining plates
            slab(shell, p + along * .09, q - along * .09, z0, z1, rng.choice((TURQ, TURQ, PALE, METAL)), .01, .022)
        if plated_over:
            slab(shell, p, q, SILL, HEADER, PALE, .16)
            for z0, z1 in ((.74, 1.22), (1.26, 1.74), (1.78, 2.26)):
                slab(shell, p + along * .09, q - along * .09, z0, z1, rng.choice((TURQ, PALE, PALE, METAL, CORAL)), .01, .022)
        else:
            slab(panes, p + along * .06, q - along * .06, SILL, HEADER, PANE, .10, -.05)
            for z in (SILL + .02, HEADER - .02):
                slab(frames, p, q, z - .05, z + .05, METAL, .12, .035)
            slab(shell, p + along * .12, q - along * .12, SILL + .055, SILL + .068, WARM, .0, .03)
            if i in (0, 1, 2):
                shutters.append((p + along * .05, q - along * .05))
finish(shell, "Walls", room, warp=rake)
finish(frames, "Window_Frames", room, warp=rake)
finish(panes, "Window_Glass", room, warp=rake)
slats = []
for s in range(3):                                                   # three nested shutter curtains outside the glass
    bm = bmesh.new()
    for a, b in shutters:
        N = (b - a).cross(UP).normalized() * (.18 + s * .035)
        slab(bm, a + N, b + N, HEADER + .02, HEADER + .55, PALE if s else MUST, .025)
        slab(bm, a + N, b + N, HEADER + .02, HEADER + .07, DARK, .032)
    slats.append(finish(bm, f"Shutter_{s + 1}", room, (0, -3.0, HEADER), warp=rake))

bm = bmesh.new()
loft(bm, T(0, 0, CEIL), [(0, [p.xy for p in ring(-.36)]), (.08, [p.xy for p in ring(-.36)])], [DARK, DARK, DARK])
finish(bm, "Ceiling", room, warp=rake)
bm = bmesh.new()
for y in (-2.5, -1.2, .1, 1.4, 2.7):                                 # roof beams with lamps and ducts between
    x0 = -2.75 if y < .6 else -.45
    cbox(bm, T((x0 + 2.8) / 2, y, CEIL - .05), (2.8 - x0, .11, .12), METAL, .015)
for y, x in ((-1.85, .3), (-.55, -1.3), (-.55, 1.3), (.75, 1.2), (2.05, 1.2), (3.2, 1.2)):
    cbox(bm, T(x, y, CEIL - .035), (1.1, .26, .07), DARK, .012)
    box(bm, T(x, y, CEIL - .074), (.98, .14, .012), WARM)
lathe(bm, basis((-2.2, .40, CEIL - .17), (1, 0, 0), (0, 0, 1), (0, -1, 0)) @ T(0, 0, 0), [(0, .13), (2.6, .13)], [PALE], 16)       # air duct
for k in range(4):
    lathe(bm, basis((-2.2, .40 - .1 - k * .8, CEIL - .17), (1, 0, 0), (0, 0, 1), (0, -1, 0)), [(0, .145), (.05, .145)], [METAL], 16)
for y in (-.2, -1.5):
    radiator(bm, facing((-2.2, y, CEIL - .31), (0, 0, -1), (0, 1, 0)) @ Matrix.Scale(.35, 4), .9, .7, METAL)
for x, m, r in ((-.34, CORAL, .022), (-.28, MUST, .016), (-.23, TURQ, .026), (2.52, CORAL, .020), (2.46, METAL, .028)):
    tube(bm, [(x, 3.7, CEIL - .10), (x, -.4 if x < 0 else -1.4, CEIL - .10)], r, m, 8)
finish(bm, "Ceiling_Fittings", room)

# ---------------------------------------------------------------- the walled-off corner: ladderway and stores
bm = bmesh.new()
X0, Y0 = -.50, .72
span(bm, (-2.92, Y0 - .10, 0), (X0, Y0, CEIL), PALE, .01)
span(bm, (X0 - .10, Y0 - .10, 0), (X0, 1.62, CEIL), PALE, .01)
span(bm, (X0 - .10, 2.74, 0), (X0, 4.0, CEIL), PALE, .01)
span(bm, (X0 - .10, 1.62, 2.0), (X0, 2.74, CEIL), PALE, .01)
FACE = facing((0, Y0 - .10, 0), (0, -1, 0))                          # forward side: lockers and patched panels; X runs to port
for x, z, w, h, m in ((-2.45, 1.25, .62, 1.9, TURQ), (-1.80, 1.62, .60, 1.16, CORAL), (-1.80, .66, .60, .66, METAL), (-1.13, 1.25, .62, 1.9, TURQ)):
    cbox(bm, FACE @ T(x, z, .03), (w, h, .07), m, .012)
    box(bm, FACE @ T(x + w * .36, z, .075), (.02, .16, .03), METAL)
    for k in range(3):
        box(bm, FACE @ T(x, z + h / 2 - .09 - k * .035, .067), (w * .5, .012, .008), DARK)
SIDE = facing((X0, 0, 0), (1, 0, 0))                                 # port side of the corner; X runs aft
hatch(bm, SIDE @ T(0, 0, -.12), 2.18, .06, CORAL, .92, 1.85, .10, False)
grab(bm, SIDE, (1.50, .9), (1.50, 1.6), .07)
cbox(bm, SIDE @ T(1.10, 1.30, .02), (.5, .8, .06), DARK, .01)        # breaker board
for r in range(5):
    for c in range(4):
        cbox(bm, SIDE @ T(.93 + c * .115, 1.02 + r * .14, .06), (.05, .08, .03), rng.choice((METAL, METAL, CORAL, MUST, WARM)), .006)
lathe(bm, SIDE @ facing((3.20, .25, .10), (0, 1, 0), (0, 0, 1)), [(0, .07), (.38, .07), (.43, .03), (.48, .03)], [CORAL, CORAL, METAL], 14)      # fire bottle
bar(bm, SIDE @ V((3.12, .45, .02)), SIDE @ V((3.28, .45, .02)), .03, DARK)
finish(bm, "Ladderway_Wall", room)

# ---------------------------------------------------------------- consoles
kbd = random.Random(7)


def keys(bm, M, w, h, nx, ny, lit=.35):
    """A field of real buttons and toggles."""
    for i in range(nx):
        for j in range(ny):
            P = M @ T(-w / 2 + (i + .5) * w / nx, -h / 2 + (j + .5) * h / ny)
            r = kbd.random()
            if r < .15:
                lathe(bm, P, [(0, .011), (.010, .010), (.012, .005), (.030, .004)], [DARK, DARK, METAL], 8)
            else:
                cbox(bm, P @ T(0, 0, .005), (w / nx * .62, h / ny * .55, .014), kbd.choice((WARM, CYAN, MUST, CORAL)) if r < .15 + lit else METAL, .003)


def display(bm, M, w, h, kind):
    """Framed screen with abstract shapes: no letters, no numbers."""
    cbox(bm, M, (w + .05, h + .05, .05), DARK, .012)
    if kind == "sweep":
        for r in (.42, .28, .14):
            sector(bm, M, h * r - .003, h * r + .003, 0, 2 * math.pi, .025, .028, CYAN, 24)
        bar(bm, M @ V((0, 0, .027)), M @ V((h * .3, h * .28, .027)), .005, CYAN)
        for x, y in ((.12, .05), (-.08, .10), (.02, -.12)):
            box(bm, M @ T(x * h * 2.2, y * h * 2, .027), (.014, .014, .003), MUST)
    elif kind == "bars":
        for i in range(8):
            t = kbd.uniform(.2, .85) * h
            box(bm, M @ T((-.42 + i * .12) * w, -h * .42 + t / 2, .027), (w * .07, t, .003), CYAN if i % 3 else MUST)
    else:
        for i in range(5):
            box(bm, M @ T(-w * .1 + kbd.uniform(-.08, .08), (-.36 + i * .18) * h, .027), (w * kbd.uniform(.35, .7), h * .05, .003), CYAN if i != 2 else CORAL)
        box(bm, M @ T(w * .38, 0, .027), (w * .1, h * .8, .003), CYAN)


def console(name, M, w, body, trim, screens, lever=True, low=False):
    """Seated desk in its own frame: the operator sits on the +Y side facing -Y. Knees fit below."""
    bm = bmesh.new()
    for s in (-1, 1):
        cbox(bm, M @ T(s * (w / 2 - .05), -.24, .28), (.07, .46, .56), body, .015)
    cbox(bm, M @ T(0, -.44, .33), (w, .10, .66), body, .02)
    TOP = M @ T(0, -.22, .62) @ Matrix.Rotation(math.radians(14), 4, "X") @ Matrix.Rotation(0, 4, "Z")
    TOP = M @ facing((0, -.24, .635), (0, .30, 1), (0, -1, .3))
    cbox(bm, TOP, (w, .50, .06), body, .015)
    cbox(bm, TOP @ T(0, -.245, .012), (w, .035, .07), trim, .012)
    for x, kw in ((-w * .30, w * .30), (w * .30, w * .30)):
        cbox(bm, TOP @ T(x, .02, .032), (kw + .03, .30, .014), DARK, .005)
        keys(bm, TOP @ T(x, .02, .039), kw, .27, 7, 6)
    if lever:
        for x, m in ((-.05, CORAL), (.05, MUST)):
            box(bm, TOP @ T(x, .02, .035), (.018, .24, .012), DARK)
            bar(bm, TOP @ V((x, .02, .03)), TOP @ V((x, -.02, .13)), .014, METAL)
            cbox(bm, TOP @ T(x, -.022, .14), (.045, .035, .035), m, .010)
    for x, sw, kind in screens:
        S = M @ (facing((x, -.50, .715), (0, 1, 1.15)) if low else facing((x, -.47, .80), (0, 1, .55)))      # low: nothing between the pilot and the glass
        display(bm, S, sw, .24, kind)
        bar(bm, M @ V((x, -.46, .62)), M @ V((x, -.48, .78)), .04, METAL)
    grab(bm, M @ facing((0, -.03, .60), (0, 1, 0)), (-w * .36, -.05), (w * .36, -.05), .045)
    for s in (-1, 1):
        tube(bm, [M @ V((s * w * .3, -.40, .30)), M @ V((s * w * .3, -.30, .10)), M @ V((s * w * .3, -.42, .02))], .016, rng.choice((CORAL, MUST, METAL)), 7, .06)
    finish(bm, name, room)


def seat_frame(x, y, deg):
    return T(x, y) @ Matrix.Rotation(math.radians(deg), 4, "Z")


PILOT, GUNS, DRIVE = seat_frame(.20, -2.02, 0), seat_frame(1.72, -.72, 90), seat_frame(1.72, 1.15, 90)
console("Console_Pilot", PILOT @ T(0, -.36), 1.30, TURQ, MUST, ((-.42, .34, "bars"), (0, .36, "sweep"), (.42, .34, "lines")), False, True)
console("Console_Weapons", GUNS @ T(0, -.36), 1.25, METAL, CORAL, ((-.28, .42, "sweep"), (.28, .36, "bars")))
console("Console_Drive", DRIVE @ T(0, -.36), 1.35, PALE, TURQ, ((-.42, .32, "bars"), (0, .36, "lines"), (.42, .32, "bars")))
bm = bmesh.new()                                                     # the tiller: whoever holds it decides
P = PILOT @ T(0, -.52, .66)
lathe(bm, P, [(0, .055), (.03, .05), (.05, .02), (.13, .018)], [DARK, DARK, METAL], 14)
bar(bm, P @ V((-.12, .02, .14)), P @ V((.12, .02, .14)), .026, METAL)
for s in (-1, 1):
    bar(bm, P @ V((s * .12, .02, .13)), P @ V((s * .13, .045, .24)), .030, DARK)
    lathe(bm, P @ T(s * .13, .045, .24), [(0, .017), (.012, .015), (.016, .006)], [CORAL], 10)
finish(bm, "Tiller", room)

# standing crane and tractor station at the starboard window
CR = seat_frame(-2.02, -1.18, -90)                                   # the operator faces -X
bm = bmesh.new()
cbox(bm, CR @ T(0, -.44, .40), (1.35, .24, .80), MUST, .03)
D = CR @ facing((0, -.42, .85), (0, .45, 1), (0, -1, .45))
cbox(bm, D, (1.40, .36, .06), DARK, .015)
keys(bm, D @ T(-.44, 0, .032), .36, .26, 6, 5)
keys(bm, D @ T(.46, 0, .032), .32, .26, 5, 5)
for s in (-1, 1):                                                    # twin joysticks for slew and lift
    Q = D @ T(s * .13, 0, .03)
    lathe(bm, Q, [(0, .045), (.02, .035), (.03, .012), (.12, .010)], [DARK, DARK, METAL], 12)
    cbox(bm, Q @ T(0, 0, .145), (.035, .040, .07), CORAL if s > 0 else TURQ, .010)
display(bm, CR @ facing((-.35, -.60, 1.06), (0, 1, .5)), .34, .20, "lines")
grab(bm, CR @ facing((0, -.28, .70), (0, 1, 0)), (-.6, 0), (.6, 0), .06)
for x in (-.13, .13):                                                # boot bars, for working without weight
    bar(bm, CR @ V((x - .08, -.05, .07)), CR @ V((x + .08, -.05, .07)), .02, MUST)
    for s in (-.08, .08):
        bar(bm, CR @ V((x + s, -.05, 0)), CR @ V((x + s, -.05, .07)), .02, MUST)
finish(bm, "Console_Crane", room)

# the broker's rail behind the pilot
BR = seat_frame(.20, -.50, 0)
bm = bmesh.new()
for s in (-1, 1):
    bar(bm, BR @ V((s * .46, -.33, 0)), BR @ V((s * .46, -.33, .92)), .045, METAL)
    cbox(bm, BR @ T(s * .46, -.33, .015), (.14, .14, .03), DARK, .006)
tube(bm, [BR @ V((-.52, -.33, .92)), BR @ V((.52, -.33, .92))], .024, MUST, 10)
D = BR @ facing((0, -.36, .98), (0, .55, 1), (0, -1, .55))
cbox(bm, D, (.50, .24, .05), CORAL, .012)
display(bm, D @ T(-.09, 0, .02), .24, .15, "bars")
keys(bm, D @ T(.16, 0, .027), .12, .16, 3, 4)
tube(bm, [BR @ V((.27, -.35, .96)), BR @ V((.32, -.32, 1.05)), BR @ V((.26, -.27, 1.13))], .008, DARK, 7, .03)      # microphone
lathe(bm, facing(BR @ V((.26, -.27, 1.13)), (-.3, 1, .3)), [(0, .016), (.03, .018), (.04, .010)], [METAL], 10)
finish(bm, "Broker_Rail", room)

# ---------------------------------------------------------------- three seats from three ships, on floor rails
bm = bmesh.new()
for M, lo, hi in ((PILOT, -.10, 1.0),):
    for s in (-.17, .17):
        bar(bm, M @ V((s, lo - .2, .015)), M @ V((s, hi, .015)), .05, METAL, .03)
        bar(bm, M @ V((s, lo - .2, .032)), M @ V((s, hi, .032)), .02, DARK, .01)
for s in (-.17, .17):                                                # one long rail serves both side seats
    x = 1.72 + s
    bar(bm, (x, -1.25, .015), (x, 2.75, .015), .05, METAL, .03)
    bar(bm, (x, -1.25, .032), (x, 2.75, .032), .02, DARK, .01)
for M in (PILOT @ T(0, 1.02),):
    cbox(bm, M @ T(0, 0, .03), (.46, .05, .06), MUST, .01)
for y in (-1.27, 2.77):
    cbox(bm, T(1.72, y, .03), (.46, .05, .06), MUST, .01)
finish(bm, "Seat_Rails", room)


def seat(n, name, M, style):
    bm = bmesh.new()
    main, second = {"bucket": (CORAL, DARK), "couch": (MUST, PALE), "frame": (TURQ, METAL)}[style]
    cbox(bm, M @ T(0, .02, .065), (.44, .40, .05), METAL, .01)
    lathe(bm, M @ T(0, .02, .08), [(0, .10), (.05, .06), (.20, .055), (.22, .12)], [DARK, METAL, DARK], 14)
    cbox(bm, M @ T(0, -.02, .345), (.42, .44, .10), main, .030)
    B = M @ T(0, .215, .40) @ Matrix.Rotation(math.radians(-7), 4, "X")
    if style == "bucket":
        cbox(bm, B @ T(0, .02, .30), (.42, .09, .62), main, .03)
        for s in (-1, 1):
            cbox(bm, B @ T(s * .215, -.04, .26), (.07, .18, .44), second, .025)
        cbox(bm, B @ T(0, .02, .70), (.24, .08, .16), second, .03)
    elif style == "couch":
        for z, m in ((.12, main), (.33, second), (.54, main)):
            cbox(bm, B @ T(0, .02, z), (.44, .10, .195), m, .035)
        cbox(bm, B @ T(0, .02, .75), (.28, .09, .14), main, .035)
    else:
        for s in (-1, 1):
            tube(bm, [B @ V((s * .19, .03, -.05)), B @ V((s * .19, .03, .66)), B @ V((0, .03, .80))], .016, second, 8, .10)
        for k in range(5):
            cbox(bm, B @ T(0, .015, .10 + k * .12), (.40, .025, .085), main, .010)
    for s in (-1, 1):
        if style != "frame":
            bar(bm, M @ V((s * .25, .14, .38)), M @ V((s * .25, .14, .60)), .03, METAL)
            cbox(bm, M @ T(s * .25, .01, .61), (.055, .30, .035), DARK, .012)
        bar(bm, B @ V((s * .07, -.035, .58)), B @ V((s * .10, -.040, .06)), .045, DARK, .008)      # harness
    lathe(bm, facing(B @ V((0, -.052, .20)), M.to_3x3() @ V((0, -1, 0))), [(0, .035), (.012, .032)], [METAL], 12)
    bar(bm, M @ V((.23, -.10, .09)), M @ V((.23, -.24, .13)), .02, CORAL)      # slide release
    ob = finish(bm, f"Seat_{name}", room, tuple(M.translation))
    m3 = M.to_3x3()
    marker(f"Seat_{n:02d}", ob, M.translation, m3 @ V((0, -1, 0)), size=.4)
    collider(f"Collision_Seat_{name}", ob, [M @ V(p) for p in corners((-.26, -.24, 0), (.26, .32, 1.2))])
    return ob


seats = [seat(1, "Pilot", PILOT, "bucket"), seat(2, "Weapons", GUNS, "couch"), seat(3, "Drive", DRIVE, "frame")]
marker("Ship_Origin", room, -(AT + V((1.4, 0, 0))), size=2)            # parent the ship here and it lines up with this room
marker("Stand_01", room, CR.translation, CR.to_3x3() @ V((0, -1, 0)), size=.4)
marker("Stand_02", room, BR.translation, size=.4)
marker("Stand_03", room, (1.6, -2.3, 0), (math.sin(math.radians(60)), -math.cos(math.radians(60)), 0), size=.4)      # the place to stand and simply look

# ---------------------------------------------------------------- overheads, galley corner, small life
bm = bmesh.new()
OV = facing((.20, -1.72, 2.20), (0, .42, -1), (0, -1, -.4))          # switch bank over the pilot
cbox(bm, OV @ T(0, 0, -.05), (1.30, .42, .12), DARK, .02)
for x in (-.42, 0, .42):
    keys(bm, OV @ T(x, 0, .012), .36, .34, 7, 6, .22)
for s in (-1, 1):
    bar(bm, (.20 + s * .6, -1.70, 2.24), (.20 + s * .6, -1.70, CEIL), .04, METAL)
OV = facing((2.36, .2, 2.16), (-.7, 0, -1), (0, 1, 0))               # and a scrounged one over the side desks
cbox(bm, OV @ T(0, 0, -.04), (.34, 1.7, .09), PALE, .02)
for y in (-.55, 0, .55):
    keys(bm, OV @ T(0, y, .006), .26, .46, 4, 8, .22)
for pts in ([(-.6, -.95, 2.28), (1.9, -.95, 2.28)], [(.55, .9, 2.28), (.55, 3.3, 2.28)], [(-1.0, -2.3, 2.28), (-1.0, .2, 2.28)]):       # ceiling grab rails
    a, b = (V(p) for p in pts)
    tube(bm, [a, b], .016, MUST, 8)
    for t in (.04, .5, .96):
        c = a.lerp(b, t)
        bar(bm, c, c + V((0, 0, CEIL - c.z)), .022, METAL)
finish(bm, "Overheads", room)

bm = bmesh.new()
GA = facing((.30, 3.62, 0), (0, -1, 0))                              # galley against the aft wall; X runs to port
cbox(bm, GA @ T(0, .40, .16), (1.30, .80, .46), PALE, .02)
cbox(bm, GA @ T(0, .82, .18), (1.36, .04, .52), METAL, .012)
for x, m in ((-.42, TURQ), (0, CORAL), (.42, TURQ)):
    cbox(bm, GA @ T(x, .40, .40), (.38, .66, .03), m, .008)
    box(bm, GA @ T(x + .13, .60, .425), (.02, .10, .02), METAL)
lathe(bm, T(.02, 3.42, .84), [(0, .075), (.02, .085), (.12, .070), (.15, .030), (.17, .010)], [METAL, METAL, METAL, DARK], 16)         # kettle in a clamp
tube(bm, [(.10, 3.42, .88), (.16, 3.42, .93), (.17, 3.42, .96)], .010, METAL, 7, .02)
for x, m in ((.42, CORAL), (.54, MUST), (.66, TURQ), (.78, PALE), (.90, CORAL)):                                                    # five partners, five mugs
    lathe(bm, T(x, 3.46, .84), [(0, .032), (.075, .036), (.075, .029), (.01, .026)], [m, m, DARK], 12)
    tube(bm, [(x, 3.424, .860), (x, 3.395, .875), (x, 3.395, .895), (x, 3.424, .905)], .005, m, 6, .01)
bar(bm, (.36, 3.40, .905), (.96, 3.40, .905), .010, METAL)
cbox(bm, GA @ T(0, 1.55, .06), (1.30, .46, .26), TURQ, .02)          # cupboard with a net front
for k in range(7):
    bar(bm, GA @ V((-.6 + k * .2, 1.34, .20)), GA @ V((-.6 + k * .2, 1.76, .20)), .010, MUST)
box(bm, GA @ T(0, 1.30, .10), (1.0, .02, .08), WARM)
FL = facing((-.49, 3.15, .74), (0, 0, 1), (0, 1, 0))                 # folding table and two stools where votes are held
cbox(bm, FL @ T(.24, -.02, 0), (.44, .62, .035), MUST, .012)
bar(bm, (-.46, 3.15, .45), (-.12, 3.15, .72), .03, METAL)
for y in (2.98,):
    lathe(bm, T(.30, y, 0), [(0, .12), (.02, .12), (.03, .025), (.38, .025), (.39, .13), (.43, .13)], [METAL, DARK, METAL, CORAL, CORAL], 16)
finish(bm, "Galley_Corner", room)

# aft pressure door in the port end of the aft wall
a, b = WALL[5], WALL[6]
DX = [p.x for p in (a.lerp(b, k / 5) for k in range(6)) if p.x > 1.0]
bm = bmesh.new()
AFT = facing((1.90, WALL[5].y, 0), (0, -1, 0))                       # X runs to port
for x0, x1, z0, z1 in ((1.0, 1.36, 0, CEIL), (2.44, 2.62, 0, CEIL), (1.36, 2.44, 2.02, CEIL)):
    span(bm, (x0, WALL[5].y - .02, z0), (x1, WALL[5].y + .16, z1), PALE, .01)
for s in (-1, 1):
    cbox(bm, AFT @ T(s * .50, 1.0, .02), (.09, 2.06, .22), METAL, .015)
cbox(bm, AFT @ T(0, 2.03, .02), (1.09, .09, .22), METAL, .015)
cbox(bm, AFT @ T(0, .02, .02), (1.0, .05, .22), MUST, .01)
box(bm, AFT @ T(0, 2.03, .14), (.4, .03, .02), CYAN)
for s in (-1, 1):                                                    # short passage aft, down to the cabins' own door
    box(bm, AFT @ T(s * .62, 1.03, -1.0), (.04, 2.10, 1.86), METAL)
    box(bm, AFT @ T(s * .59, 1.00, -1.0), (.03, .10, 1.80), MUST)
box(bm, AFT @ T(0, -.02, -1.0), (1.28, .04, 1.86), DARK)
box(bm, AFT @ T(0, 2.09, -1.0), (1.28, .04, 1.86), DARK)
box(bm, AFT @ T(0, 2.06, -1.0), (.24, .03, 1.2), WARM)
cbox(bm, AFT @ T(0, 1.03, -1.92), (1.24, 2.10, .06), TURQ, .01)
box(bm, AFT @ T(0, 1.50, -1.88), (.26, .26, .03), WARM)
finish(bm, "AftDoor_Frame", room)
bm = bmesh.new()
cbox(bm, AFT @ T(0, 1.0, 0), (.94, 1.98, .08), CORAL, .02)
for z in (.45, 1.0):
    cbox(bm, AFT @ T(0, z, .045), (.70, .10, .03), METAL, .01)
box(bm, AFT @ T(0, 1.50, .045), (.26, .26, .02), PANE)
for s in (-1, 1):
    cbox(bm, AFT @ T(s * .16, 1.50, .045), (.05, .37, .04), METAL, .01)
    cbox(bm, AFT @ T(0, 1.50 + s * .16, .045), (.37, .05, .04), METAL, .01)
lathe(bm, AFT @ T(-.30, 1.0, .05), [(0, .06), (.03, .05)], [DARK], 12)
bar(bm, AFT @ V((-.30, .90, .09)), AFT @ V((-.30, 1.10, .09)), .025, MUST)
door = finish(bm, "AftDoor", room, tuple(AFT @ V((0, 1.0, 0))))
collider("Collision_AftDoor", door, [AFT @ V(p) for p in corners((-.47, 0, -.05), (.47, 2.0, .05))])

for name, pts in (("Floor", ((-2.95, -3.7, -.16), (2.95, 4.1, 0))), ("Ceiling", ((-2.95, -3.0, CEIL), (2.95, 4.1, CEIL + .1))), ("Ladderway", ((-2.95, Y0 - .13, 0), (X0 + .04, 4.1, CEIL))),
                  ("Galley", ((-.35, 3.10, 0), (.98, 4.0, 1.9))), ("BrokerRail", ((-.36, -.90, 0), (.76, -.78, 1.05))),
                  ("Console_Pilot", [PILOT @ V(p) for p in corners((-.66, -.90, 0), (.66, -.40, .95))]), ("Console_Weapons", [GUNS @ V(p) for p in corners((-.64, -.90, 0), (.64, -.40, .95))]),
                  ("Console_Drive", [DRIVE @ V(p) for p in corners((-.69, -.90, 0), (.69, -.40, .95))]), ("Console_Crane", [CR @ V(p) for p in corners((-.7, -.62, 0), (.7, -.26, .95))]),
                  ("Overhead", ((-.46, -1.95, 2.14), (.86, -1.48, CEIL)))):
    collider("Collision_" + name, room, pts)
for i in range(8):
    if i != 5:
        a, b = WALL[i], WALL[(i + 1) % 8]
        N = (b - a).cross(UP).normalized() * .16
        collider(f"Collision_Wall_{i + 1}", room, [rake(p + UP * z) for p in (a, b, a + N, b + N) for z in (0, CEIL)])
collider("Collision_Wall_6", room, ((X0, WALL[5].y, 0), (1.40, WALL[5].y + .16, CEIL)))
unwrap(room)

clip(door, "AftDoor_Open", "location", [(1, V(door.location)), (10, V(door.location) + V((0, .09, 0))), (40, V(door.location) + V((-.98, .09, 0)))])
for s, ob in enumerate(slats):
    h, d = V(ob.location), (s + 1) * .53
    clip(ob, "Shutters_Close", "location", [(1, h), (20 + s * 12, h + V((0, -.34 * d, -d)))])
for n, (ob, shift) in enumerate(zip(seats, ((0, .75, 0), (0, .55, 0), (0, 1.20, 0)))):
    h = V(ob.location)
    clip(ob, f"Seat_{n + 1:02d}_Slide", "location", [(1, h), (30, h + V(shift))])
scene.frame_set(1)
export("borrowed_fortune_bridge", room)
tally("bridge", room)

# ---------------------------------------------------------------- pictures: the real ship outside, crew at work inside
play()
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "borrowed_fortune.glb"))
for o in set(bpy.data.objects) - before:
    o.hide_render = o.type != "MESH" or is_data(o) or o.name.split(".")[0] in ("Wheelhouse", "Hull_Fore", "RadarScoop", "AirlockFrame_01", "AirlockDoor_01")
    if o.parent is None:
        o.location = -(AT + V((1.4, 0, 0)))
cam = space(scene, .48)
key, rim, fill = suns()
toward(key, (-.55, .45, -.60))
toward(rim, (.7, .5, -.3))
fill.data.energy = .15
key.data.energy = 2.4
for p, e in (((.3, -1.85, 2.38), 9), ((-1.3, -.55, 2.38), 16), ((1.3, -.4, 2.38), 16), ((1.2, .75, 2.38), 16), ((1.2, 2.05, 2.38), 16), ((1.2, 3.2, 2.38), 10)):
    light("Lamp", "AREA", e * 2.6, (1, .84, .66), p, (0, 0, -1), size=.9)
for M in (PILOT, GUNS, DRIVE):
    light("Glow", "POINT", 1.6, (.15, .75, 1), M @ V((0, -.62, .98)), shadow_soft_size=.15)
arm = crew()
people = [arm, *arm.children_recursive]
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "borrowed_fortune_bridge.blend"))


def cast(M, turns, move=(0, 0, 0)):
    """Frozen copy of the crew member for a picture."""
    pose(arm, turns, None, move)
    arm.matrix_world = M
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in people:
        if o.type == "MESH":
            c = link(bpy.data.objects.new("cast", bpy.data.meshes.new_from_object(o.evaluated_get(dg))), None)
            c.matrix_world = o.matrix_world


cast(PILOT, seated(4, 6, -8), SIT)
cast(DRIVE, seated(2, 2, 14, 8), SIT)
WORK = {**stand(0, 0), **pair(upper_arm=[(Y, 33), (X, -28)], forearm=[(TWIST, 20), (ELBOW, 52)], fingers=[(Y, 34)], fingertips=[(Y, 34)])}
cast(CR, WORK)
for o in people:
    o.hide_render = True
old = set(bpy.data.objects)                                          # Slackwater, off the bow
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "home-system", "bodies", "slackwater.glb"))
world = [o for o in bpy.data.objects if o not in old and o.type == "MESH" and not o.name.startswith(("Atmosphere", "NightLights", "Collision")) and "_LOD1" not in o.name and "_LOD2" not in o.name]
for o in set(bpy.data.objects) - old:
    o.hide_render = True
bpy.context.view_layer.update()
wide_ = max((o.matrix_world @ V(c)).length for o in world for c in o.bound_box) / 1.7
for o in set(bpy.data.objects) - old:
    if o.parent is None:
        o.matrix_world = Matrix.Translation((520, -2300, 40)) @ Matrix.Scale(900 / wide_, 4) @ o.matrix_world
day = light("Day", "SUN", 3.2, (1, .95, .88), angle=.01)
toward(day, (-.72, -.62, -.30))
for name, frm, at, lens in (("12_bridge_wide", (1.75, 3.35, 2.05), (-.35, -2.2, .85), 18), ("13_bridge_station", (-1.25, -3.05, 1.42), (.42, -1.75, .84), 24),
                            ("14_bridge_view", (.20, -.50, 1.30), (.15, -4.0, 1.12), 18)):
    if wanted(name):
        look(cam, frm, at, lens)
        for o in world:
            o.hide_render = not name.startswith("14")
        render(name)
if os.environ.get("SHOTS") and wanted("altb"):
    look(cam, (-2.2, .35, 2.0), (1.4, .4, .8), 16)
    render("altb")
