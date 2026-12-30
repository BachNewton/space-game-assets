"""Builds the Borrowed Fortune, a 65 m free trader and blockade runner of the Loose Tide.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_ship.py

Writes borrowed_fortune.blend, borrowed_fortune.glb and renders/ 1 to 5 and 7 next to this script. Picture 7 also
needs loose_change.glb from build_craft.py. SHOTS=1,4 renders only those pictures.
A box-girder keel carries everything. To port: a curved armoured hull with the crew forward and a hold behind false
panels. To starboard: a cargo cowl, clamped containers and a field drum meant for a far larger ship. The ship is laid
out around its keel; the root's offset then moves its centre to the origin. +X is port.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403

LOOP = 480                                       # idle loop in frames
scene = start(LOOP + 1)
visor = material("Clear visor", (.55, .85, .90), 0, .08)               # only on the suits racked in the airlocks
visor.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .14
visor.surface_render_method = "BLENDED"
MATS.append(visor)
root = new_root("BorrowedFortune", (1.4, 0, 0))
lamps, rcs, mains, glows = [], [], [], []


def hoop(bm, M, r0, r1, z0, z1, mat, seg=36):
    """Closed ring of rectangular section about local Z."""
    loops = [[bm.verts.new(M @ V((r * math.cos(a), r * math.sin(a), z))) for r, z in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))]
             for a in (2 * math.pi * k / seg for k in range(seg))]
    for a, b in zip(loops, loops[1:] + loops[:1]):
        for k in range(4):
            f = bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
            f.material_index, f.smooth = mat, True


# ---------------------------------------------------------------- hull forms
SECTION = [(-1, -.5), (-.86, -.86), (-.55, -1), (0, -1), (.45, -.98), (.72, -.86), (.90, -.62), (.985, -.32), (1, 0),
           (.97, .30), (.88, .58), (.72, .80), (.50, .93), (.25, 1), (-.30, 1), (-.75, .95), (-.95, .80), (-1, .55)]
FULL = (4.7, 12.8, -4.3, 4.1)
PORT = Hull([(-31.4, 3.5, 4.6, -1.0, .5), (-28.5, 3.9, 6.9, -1.9, 1.4), (-24.5, 4.3, 9.4, -3.0, 2.5),
             (-19.5, 4.6, 11.6, -3.9, 3.5), (-12.4, *FULL), (16.7, *FULL), (18.7, 5.9, 10.7, -4.1, 4.3)], SECTION)
COWL = Hull([(-31.2, .5, 1.5, -1.0, .5), (-28, -1.8, 1.2, -2.0, 1.5), (-24.6, -4.9, .8, -3.3, 3.0),
             (-21, -7.7, .5, -4.4, 4.15)], [(-u, v) for u, v in SECTION])
PSEAMS = [-28.4, -25.2, -21.8, -18.2, -14.8, -11.4, -8.2, 12.2, 15.0]
patches = {(c, k): rng.choice((None,) * 22 + (PALE, METAL)) for c in range(16) for k in range(9)}


def livery(y, k, shift=0.0):
    """Turquoise over a grey belly, a mustard shoulder line and a coral slash across the bow quarter."""
    odd = patches[(sum(y > s for s in PSEAMS), k // 2)]
    if k <= 3 or k >= 17:
        return PALE
    if -21.8 < y + shift < -20.4:
        return CORAL
    if k == 11:
        return MUST
    return TURQ if odd is None else odd


bm = bmesh.new()
O0, O1 = -5.0, 9.4                               # ends of the bay opening
PORT.skin(bm, -31.4, O0, .75, PSEAMS, livery, caps=(TURQ, DARK))
ALC = (5.3, 10.9, -3.6, 3.2)                     # work rooms open off both ends of the bay: x0, x1, z0, z1


def alcove(bm, y, depth):
    """Swaps the bulkhead at y for one with an opening, and lines the room behind it. depth is signed."""
    bm.verts.ensure_lookup_table()
    cap = next(f for f in bm.faces if len(f.verts) > 8 and all(abs(v.co.y - y) < .01 for v in f.verts))
    edges = list(cap.edges)
    bmesh.ops.delete(bm, geom=[cap], context="FACES_ONLY")
    x0, x1, z0, z1 = ALC
    a = [bm.verts.new((x, y, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    b = [bm.verts.new((v.co.x, y + depth, v.co.z)) for v in a]
    mouth = [bm.edges.new((a[i], a[(i + 1) % 4])) for i in range(4)]
    for g in bmesh.ops.triangle_fill(bm, edges=edges + mouth, use_beauty=True)["geom"]:
        if isinstance(g, bmesh.types.BMFace):
            g.material_index = DARK
    for f in [f for f in bm.faces if set(f.verts) == set(a)]:
        bm.faces.remove(f)
    for i in range(4):
        bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i])).material_index = METAL if i == 0 else PALE
    bm.faces.new(b).material_index = PALE


alcove(bm, O0, -2.4)
hull_fore = finish(bm, "Hull_Fore", root)
bm = bmesh.new()
PORT.skin(bm, O1, 18.7, .85, PSEAMS, livery)
alcove(bm, O1, 1.5)
finish(bm, "Hull_Aft", root)
bm = bmesh.new()
COWL.skin(bm, -31.2, -21, .5, [-28.4, -25.2, -22.8], lambda y, k: livery(y, k, 1.3), caps=(TURQ, METAL))
cap = facing((-3.6, -21, -.1), (0, 1, 0))                            # braced bulkhead that shields the cargo
for x in (-3.2, -1.1, 1.1, 3.2):
    cbox(bm, cap @ T(x, 0, .10), (.3, 6.6, .25), METAL, .05)
finish(bm, "CargoCowl", root)

# ---------------------------------------------------------------- keel: an open box girder
KX, KW, KH = 2.5, 3.4, 4.0                      # centre, width, height
K0, K1 = -29.2, 21.0
bm = bmesh.new()
truss(bm, T(KX, K0, 0), K1 - K0, (KW, KH), (KW, KH), 15, .46, .24, METAL, METAL)
for x in (KX - KW / 2, KX + KW / 2):            # runner rails that the clamps bite on
    for z in (1.0, -1.2):
        bar(bm, (x, K0, z), (x, K1, z), .22, DARK, .34)
span(bm, (KX - .7, K0, -.8), (KX + .7, K1, .5), DARK, .15)
for x, z, r, m in ((KX - .85, 1.15, .30, PALE), (KX + .05, 1.2, .42, TURQ), (KX + .95, 1.1, .24, METAL),
                   (KX - .5, -1.35, .36, METAL), (KX + .55, -1.4, .28, CORAL)):
    tube(bm, [(x, K0, z), (x, K1, z)], r, m, 10)
top = facing((KX, 0, KH / 2 + .22), (0, 0, 1), (0, 1, 0))
for y, L, m, w in ((-18.6, 3.0, PALE, 2.35), (-13.6, 2.4, METAL, 2.35), (-9, 5.2, TURQ, 2.35), (12.4, 2.0, PALE, 3.5)):
    patch(bm, top, 0, y, w, L, m, .12)
for s in (-1, 1):                               # crane rails with end stops
    x = KX + s * 1.42
    bar(bm, (x, -20.8, 2.42), (x, -1.9, 2.42), .30, METAL, .36)
    bar(bm, (x, -20.8, 2.66), (x, -1.9, 2.66), .44, DARK, .12)
    for y in (-20.8, -1.9):
        cbox(bm, T(x, y, 2.6), (.55, .4, .85), MUST)
belly = facing((KX, 0, -KH / 2 - .22), (0, 0, -1), (0, 1, 0))
for y, L, m in ((-24, 5, PALE), (-15.5, 5.4, METAL), (13.4, 3.4, PALE)):
    patch(bm, belly, 0, y, 3.3, L, m, .12)
    clutter(bm, belly @ T(0, y, .1), 2.4, L - 1, 5, (METAL, DARK, PALE), .5)
finish(bm, "Keel", root)

bm = bmesh.new()                                # propellant tanks slung under the keel
for y0, y1, m in ((-11.5, -5.3, PALE), (-4.3, 2.9, METAL), (3.95, 10.4, PALE)):
    tank(bm, aft_frame(KX, y0, -3.75), 1.32, y1 - y0, m, 2, 18, MUST)
    for y in (y0 + (y1 - y0) * .25, y0 + (y1 - y0) * .75):
        for s in (-1, 1):
            bar(bm, (KX + s * 1.45, y, -2.0), (KX + s * 1.1, y, -3.1), .22, METAL)
for y in (-4.8, 3.42):
    tube(bm, [(KX, y - .8, -3.75), (KX, y + .8, -3.75)], .15, METAL)
tube(bm, [(KX, 10.2, -3.75), (KX, 11.6, -3.75), (KX, 11.6, -1.0)], .2, METAL)
finish(bm, "PropellantTanks", root)

bm = bmesh.new()                                # the reactor, in an armoured casing on the keel deck
RX = aft_frame(KX + .15, -.6, 3.75)
lathe(bm, RX, [(0, .7), (.5, 1.25), (.5, 1.42), (11.6, 1.42), (11.6, 1.25), (12.1, .7)], [METAL, METAL, PALE, METAL, METAL], 22)
for i in range(6):
    lathe(bm, RX, [(1.2 + i * 1.95, 1.60), (1.75 + i * 1.95, 1.60)], [METAL if i % 2 else DARK], 22)
for y in (.8, 5.2, 9.8):
    span(bm, (KX - 1.35, y - .45, 2.0), (KX + 1.6, y + .45, 2.95), DARK, .1)
for i in range(3):                              # inspection ports into the core
    F = facing((KX + .15 - 1.42, 1.5 + i * 3.9, 3.75), (-1, 0, 0))
    cbox(bm, F, (1.0, .7, .2), METAL, .05)
    box(bm, F @ T(0, 0, .08), (.74, .30, .08), CYAN)
finish(bm, "Reactor", root)

# ---- square snout with the docking collar
bm = bmesh.new()
B = basis((KX, -28.6, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))          # local Z runs forward
loft(bm, B, [(0, cutrect(3.7, 4.4, .5)), (1.4, cutrect(3.7, 4.4, .7)), (3.0, cutrect(3.1, 3.3, .8)),
             (3.5, cutrect(3.1, 3.3, .8))], [PALE, TURQ, METAL, DARK, DARK])
for s in (-1, 1):
    F = B @ facing((0, s * 1.925, 2.2), (0, 1.6 * s, .55), (1, 0, 0))
    patch(bm, F, 0, 0, 1.4, 2.3, MUST if s > 0 else CORAL, .10)
    for sy in (-1, 1):
        cbox(bm, B @ T(s * 1.42, sy * 1.42, 3.45), (.42, .42, .5), METAL, .08)
        box(bm, B @ T(s * 1.42, sy * 1.42, 3.71), (.28, .28, .06), WARM)
collar(bm, B @ T(0, 0, 4.1), .7)
for x, y, h in ((KX + 1.3, -29.4, 3.4), (KX - 1.4, -29.6, 1.8)):     # forward sensor booms
    bar(bm, (x, y, 1.9), (x, y, 2.3 + h), .13, METAL)
    cbox(bm, T(x, y, 2.4 + h), (.42, .7, .3), DARK, .05)
    bar(bm, (x - .5, y, 1.8 + h), (x + .5, y, 1.8 + h), .08, METAL)
finish(bm, "Snout", root)

bm = bmesh.new()                                                     # oxidiser bottles between the cheeks
for x, r, y0, y1, m in ((KX - .95, .88, -28.0, -23.9, METAL), (KX + .95, .88, -27.8, -22.6, MUST)):
    z = KH / 2 + .38 + r
    tank(bm, aft_frame(x, y0, z), r, y1 - y0, m, 2, 16, DARK)
    for y in (y0 + (y1 - y0) * .25, y0 + (y1 - y0) * .75):
        span(bm, (x - .75, y - .22, KH / 2 + .1), (x + .75, y + .22, KH / 2 + .72), DARK)
    tube(bm, [(x, y1 - .1, z), (x, y1 + .8, z), (x, y1 + .8, 1.2)], .13, METAL)
finish(bm, "BowTanks", root)

# ---------------------------------------------------------------- fittings on the port hull
bm = bmesh.new()
for z, ys in ((.95, (-24.3, -23.2, -20.6, -19.5, -18.9 + .5, -17.3, -16.2, -13.6)), (-2.05, (-20.6, -19.5, -17.3, -16.2))):
    for y in ys:
        window(bm, PORT.side(y, z), 0, 0)
for y in (-15.8, -8.4, 0.2, 7.4, 13.6):                              # tie-ins to the keel
    span(bm, (KX + KW / 2 - .15, y - .8, -1.7), (5.0, y + .8, 1.5), METAL)
for y, w, m in ((-9.2, 2.6, PALE), (13.4, 2.2, METAL)):
    patch(bm, PORT.side(y, -1.3), 0, 0, w, 1.5, m, .10)
clutter(bm, facing((7.0, 1.6, -4.3), (0, 0, -1), (0, 1, 0)), 2.6, 9, 7, (METAL, DARK, PALE), .4)
for y in (-18.2, 13.4):                                              # folded landing pads
    z = PORT.extent(y)[2]
    cbox(bm, T(8.4, y, z - .15), (3.4, 1.6, .7), DARK, .15)
    cbox(bm, T(8.4, y, z - .55), (2.9, 1.2, .3), METAL, .1)
bar(bm, (12.05, -12.1, -3.86), (12.05, 16.5, -3.86), .12, DARK, .14)  # slide rails for the false panels
for y in range(-12, 17, 4):
    span(bm, (11.3, y - .15, -3.98), (12.12, y + .15, -3.80), METAL, .03)
bar(bm, (9.5, -12.0, 4.16), (9.5, 16.5, 4.16), .16, DARK, .14)
radiator(bm, facing((8.45, 15.75, 4.12), (0, 0, 1), (0, 1, 0)), 2.6, 1.3)
running_light(bm, PORT.side(-22.0, 1.0), RED)
finish(bm, "HullFittings", root)

# ---- wheelhouse with a wraparound window, raked back
BX, BY, BW, BL = 8.1, -17.8, 6.5, 8.8
SILL, HEAD_Z, DECK = 3.72, 5.30, 3.0             # window band and the floor inside


def bridge_warp(p):
    rake = min(max((-15.5 - p.y) / 5, 0), 1) * min(max(p.z - 2.2, 0), 4) * .34
    return V((p.x, p.y + rake, p.z))


def ring(grow):
    return cutrect(BW + grow, BL + grow, (1.5, 2.1, .7, .7))


bm = bmesh.new()
plated(bm, T(BX, BY, 2.0), ring(0), SILL - 2.0, 2.4, [.1, .9, 1.68], lambda i, c, r: TURQ if r else PALE)
loft(bm, T(BX, BY, SILL), [(0, ring(-.42)), (HEAD_Z - SILL, ring(-.62))], [GLASS, DARK, DARK])
plated(bm, T(BX, BY, HEAD_Z - .04), ring(.30), .50, 3.2, [.03, .48], paint(TURQ, TURQ, (METAL,), 0, .06), caps=((1, PALE), (0, DARK)))
lo, hi = ring(-.30), ring(-.50)
o = V((BX, BY, SILL + .02))
for i in range(8):
    a, b = V((*lo[i], 0)), V((*lo[(i + 1) % 8], 0))
    a2, b2 = V((*hi[i], HEAD_Z - SILL - .04)), V((*hi[(i + 1) % 8], HEAD_Z - SILL - .04))
    n = max(1, round((b - a).length / 1.15))
    nrm = (b - a).cross(V((0, 0, 1))).normalized()
    for k in range(n):
        p0, p1, q0, q1 = a.lerp(b, k / n), a.lerp(b, (k + 1) / n), a2.lerp(b2, k / n), a2.lerp(b2, (k + 1) / n)
        bar(bm, o + p0, o + q0, .24, METAL)
        if i in (4, 5, 6) or (i == 7 and k < n / 2):                 # stores and the ladderway: plated over
            quadset(bm, [o + v - nrm * .2 for v in (p0, p1, q1, q0)] + [o + v + nrm * .05 for v in (p0, p1, q1, q0)], BOXF,
                    rng.choice((TURQ, TURQ, METAL, PALE)))
        elif rng.random() < .8:                                      # lamplight from the consoles
            c0, c1, u0, u1 = p0.lerp(p1, .16), p0.lerp(p1, .84), q0.lerp(q1, .16), q0.lerp(q1, .84)
            h = rng.choice((.30, .30, .45))
            pts = [c0.lerp(u0, .06), c1.lerp(u1, .06), c1.lerp(u1, .06 + h), c0.lerp(u0, .06 + h)]
            quadset(bm, [o + v - nrm * .22 for v in pts] + [o + v - nrm * .04 for v in pts], BOXF, WARM)
FAIR = Hull([(-13.45, 4.95, 11.2, 2.4, 5.72), (-12.2, 4.95, 10.0, 2.4, 5.62), (-8.8, 5.0, 9.5, 2.4, 5.0), (-5.0, 5.1, 9.1, 2.4, 4.05)],
            [(-1, -1), (1, -1), (1, .35), (.88, .72), (.62, .94), (.2, 1), (-.4, 1), (-.8, .92), (-1, .7)])
FAIR.skin(bm, -13.45, -5.0, .7, [-11.4, -8.2], lambda y, k: MUST if k == 3 else CORAL if k in (4, 5, 6) and -10.6 < y < -9.6 else TURQ)
clutter(bm, T(7.0, -18.0, 5.84), 2.6, 4.6, 5, (METAL, DARK, PALE), .4)
for x, y, h in ((5.6, -14.4, 3.0), (6.1, -14.4, 2.0), (5.7, -19.6, 1.6)):   # whip antennas
    bar(bm, (x, y, 5.7), (x, y, 5.9 + h), .08, METAL)
    cbox(bm, T(x, y, 5.95), (.3, .3, .35), DARK, .04)
RP = V((9.3, -15.0, 7.3))
lathe(bm, T(RP.x, RP.y, 5.75), [(0, .75), (.35, .6), (.35, .28), (1.55, .22)], [METAL, METAL, MUST], 14)
finish(bm, "Wheelhouse", root, warp=bridge_warp)

# ---- crew airlocks, escape pods, handrails for walks outside
LOCKS = (facing((12.56, -13.5, -1.55), (1, 0, 0)), PORT.frame(-21.3, 3, .15) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
doors = [airlock(i + 1, root, hull_fore, M, suits=2 - i) for i, M in enumerate(LOCKS)]
bm = bmesh.new()
for n, (x, y) in enumerate(((8.7, -10.3), (8.7, -7.2), (8.7, 11.5))):    # three six-place pods behind blow-off caps
    P = facing((x, y, -4.26), (0, 0, -1), (0, 1, 0))
    lathe(bm, P, [(-.05, 1.42), (.14, 1.38), (.14, 1.16), (.06, 1.14)], [METAL, METAL, DARK], 18)
    lathe(bm, P, [(.04, 1.13), (.20, 1.02), (.24, .60)], [MUST, MUST], 18)
    cbox(bm, P @ T(0, 0, .25), (.62, .62, .08), CORAL, .06)
    bar(bm, P @ V((-.2, 0, .33)), P @ V((.2, 0, .33)), .07, METAL)
    for k in range(4):
        cbox(bm, P @ Matrix.Rotation(math.pi / 4 + k * math.pi / 2, 4, "Z") @ T(1.27, 0, .16), (.26, .22, .10), CORAL, .03)
    box(bm, P @ T(0, 1.27, .18), (.4, .10, .05), CYAN)
    marker(f"Escape_{n + 1:02d}", root, P.translation, (0, 0, -1), (0, 1, 0))
grabs = []


def on_hull(y, z):
    F = PORT.side(y, z)
    return F.translation, F.to_3x3() @ V((0, 0, 1))


handrail(bm, root, [on_hull(y, -.62) for y in (-15.2, -17, -19, -21, -23, -24.8)], grabs)                 # to the bow
ups = [PORT.point(-12.75, *SECTION[k]) for k in range(8, 13)]                                             # over the shoulder
handrail(bm, root, [(p, p - V((8.6, -12.75, -.1))) for p in ups] + [(V((9.6, -12.5, 5.1)), (.6, 0, 1)), (V((8.4, -12.0, 5.62)), (0, 0, 1))], grabs)
handrail(bm, root, [(V((6.6, y, FAIR.extent(y)[3] - .02)), (0, .15, 1)) for y in (-12.0, -10.4, -8.8, -7.2, -5.8)] +
         [(V((5.75, y, 4.08)), (0, 0, 1)) for y in (-4.2, -2, .2, 2.4, 4.6, 6.8, 9, 11.2, 13.4, 15.6)], grabs)   # tractor, guns, drives
belly_z = lambda y: PORT.extent(y)[2]
handrail(bm, root, [(V((6.1, y, belly_z(y) + .03)), (0, 0, -1)) for y in (-19.6, -17.4, -15.2, -13, -10.8, -8.6, -6.4)], grabs)
handrail(bm, root, [(V((10.6, y, -4.26)), (0, 0, -1)) for y in (-4.4, -2.2, 0, 2.2, 4.4, 6.6, 8.8, 11, 13.2, 15.4)], grabs)
handrail(bm, root, [(V((-9.75, y, 1.2)), (-1, 0, 0)) for y in (17.9, 19.1, 20.3)], grabs)
finish(bm, "EscapePodsAndRails", root)

# ---- radar scoop, turning on a bearing
bm = bmesh.new()
R = T(*RP)
lathe(bm, R, [(0, .42), (.4, .42), (.55, .25)], [DARK, DARK], 14)
N = 11                                                               # open trough, curved top to bottom
arc = [(.95 * math.sin(math.radians(t)), -1.15 * math.cos(math.radians(t))) for t in np.linspace(12, 168, N)]
outer = [bm.verts.new(R @ V((sx * 1.75, y - .10, z + 1.75))) for sx in (-1, 1) for y, z in arc]
inner = [bm.verts.new(R @ V((sx * 1.67, y * .93 - .20, z * .94 + 1.75))) for sx in (-1, 1) for y, z in arc]
for i in range(N - 1):
    bm.faces.new((outer[i], outer[i + 1], outer[N + i + 1], outer[N + i])).material_index = PALE
    bm.faces.new((inner[i], inner[N + i], inner[N + i + 1], inner[i + 1])).material_index = METAL
    for s in (0, N):
        bm.faces.new((outer[s + i], inner[s + i], inner[s + i + 1], outer[s + i + 1])).material_index = CORAL
for i in (0, N - 1):
    bm.faces.new((outer[i], outer[N + i], inner[N + i], inner[i])).material_index = CORAL
bar(bm, R @ V((0, .3, .45)), R @ V((0, .86, 1.3)), .3, METAL)
for s in (-1, 1):
    bar(bm, R @ V((s * 1.2, .72, 1.75)), R @ V((0, -1.0, 1.75)), .08, METAL)
cbox(bm, R @ T(0, -1.0, 1.75), (1.1, .3, .3), DARK)
cbox(bm, R @ T(0, 1.0, .9), (.8, .7, .6), DARK)
radar = finish(bm, "RadarScoop", root, RP)

# ---------------------------------------------------------------- the hidden bay
FLOOR, CEIL, YC = -3.6, 3.45, (O0 + O1) / 2
CXH, CZH, HWH, HHH = (FULL[0] + FULL[1]) / 2, (FULL[2] + FULL[3]) / 2, (FULL[1] - FULL[0]) / 2, (FULL[3] - FULL[2]) / 2
A5, A13 = 5, 13                                  # section points where the panels start and stop


def on_section(k, scale=1.0):
    u, v = SECTION[k]
    return V((CXH + u * HWH * scale, 0, CZH + v * HHH * scale))


bm = bmesh.new()                                 # fixed shell round the opening
fixed = [on_section(k) for k in (*range(A13, 18), *range(0, A5 + 1))]
inside = [V((11.4, 0, FLOOR - .06)), V((5.05, 0, FLOOR - .06)), V((5.05, 0, CEIL + .1)), V((9.7, 0, CEIL + .1))]
prof = fixed + inside
PORT.skin(bm, O0 - .02, O1 + .02, 3.6, [-1.4, 2.2, 5.8], lambda y, k: PALE if 4 <= k <= 9 else TURQ if k < 4 else DARK,
          loop=lambda y, s: [V((CXH + (p.x - CXH) * (s if i < len(fixed) else 1), y, CZH + (p.z - CZH) * (s if i < len(fixed) else 1)))
                             for i, p in enumerate(prof)])
for i in range(4):                                                   # lining, frames and lamps
    y0, y1 = O0 + i * 3.6 + .06, O0 + (i + 1) * 3.6 - .06
    for z0, z1 in ((FLOOR, -1.3), (-1.18, 1.1), (1.22, CEIL)):
        span(bm, (5.0, y0, z0), (5.16, y1, z1), PALE, 0)
    span(bm, (5.1, y0, FLOOR - .1), (11.35, y1, FLOOR), METAL, 0)
    box(bm, T(5.18, (y0 + y1) / 2, 1.16), (.08, 2.9, .07), WARM)
    for x in (6.6, 8.9):
        cbox(bm, T(x, (y0 + y1) / 2, CEIL + .04), (.34, 3.3, .14), METAL, .03)
        box(bm, T(x, (y0 + y1) / 2, CEIL - .04), (.2, 3.1, .06), WARM)
    span(bm, (5.1, y1 - .06, FLOOR), (5.24, y1 + .18, CEIL), METAL, .03)
for y, m in ((-3.2, TURQ), (.4, CORAL), (4.0, TURQ), (7.6, MUST)):    # shallow lockers, service panel, hose hooks
    for k in (-1, 0, 1):
        cbox(bm, T(5.17, y + k * .95, FLOOR + 1.1), (.08, .86, 1.9), m if k else PALE, 0)
        box(bm, T(5.215, y + k * .95 + .28, FLOOR + 1.15), (.02, .06, .34), DARK)
for y in (-1.4, 5.8):
    cbox(bm, T(5.17, y, .1), (.08, 1.5, .9), DARK, .03)
    box(bm, T(5.215, y - .3, .15), (.02, .6, .5), CYAN)
    for k in range(3):
        box(bm, T(5.215, y + .3, -.1 + k * .22), (.03, .5, .08), (WARM, MUST, CORAL)[k])
tube(bm, [(5.26, -4.8, 2.35), (5.26, 9.2, 2.35)], .07, CORAL, 7)
for x0, x1, y0, y1, m in ((5.6, 11.3, YC - .09, YC + .09, MUST), (6.2, 11.3, YC - 4.1, YC - 3.95, CORAL),
                          (6.2, 11.3, YC + 3.95, YC + 4.1, CORAL)):  # painted line-up marks on the deck
    box(bm, T((x0 + x1) / 2, (y0 + y1) / 2, FLOOR + .006), (x1 - x0, y1 - y0, .016), m)
for i in range(6):                                                   # guide lamps let into the deck
    for y in (YC - 4.6, YC + 4.6):
        box(bm, T(6.2 + i, y, FLOOR + .01), (.16, .16, .03), CYAN)
for y, s in ((O0, 1), (O1, -1)):                                     # glowing emitter frame of the force field
    for k in range(A5, A13):
        for f, w, m in ((.945, .20, METAL), (.905, .09, CYAN)):
            p, q = on_section(k, f), on_section(k + 1, f)
            bar(bm, (p.x, y + s * .08, max(p.z, FLOOR)), (q.x, y + s * .08, max(q.z, FLOOR)), w, m)
box(bm, T(11.28, YC, FLOOR + .02), (.10, O1 - O0 - .3, .06), CYAN)
box(bm, T(9.62, YC, CEIL - .02), (.10, O1 - O0 - .3, .06), CYAN)
finish(bm, "HiddenBay", root)

bm = bmesh.new()                                                     # fore room: control booth over the crew door
y0 = O0 - 2.4
MZ = -.35                                                            # booth floor, 2.2 m clear below it
span(bm, (5.3, y0, MZ - .16), (8.7, O0 - .05, MZ), METAL, .04)
span(bm, (8.6, y0, MZ), (8.75, O0 - .05, 3.2), PALE, .03)
span(bm, (5.3, O0 - .22, MZ), (8.75, O0 - .02, MZ + .95), TURQ, .04)
span(bm, (5.3, O0 - .22, 2.35), (8.75, O0 - .02, 3.2), TURQ, .04)
for x in (5.38, 6.5, 7.6, 8.66):                                     # mullions of the control window
    span(bm, (x - .07, O0 - .20, MZ + .9), (x + .07, O0 - .04, 2.4), METAL, .02)
box(bm, T(7.0, O0 - .05, MZ + .97), (3.3, .12, .06), MUST)
cbox(bm, T(7.0, O0 - .62, MZ + .72) @ Matrix.Rotation(.35, 4, "X"), (3.0, .62, .14), DARK, .04)       # desk with lit keys
for x, w, m in ((6.0, .7, CYAN), (6.9, .5, WARM), (7.8, .8, CYAN)):
    box(bm, T(x, O0 - .64, MZ + .81) @ Matrix.Rotation(.35, 4, "X"), (w, .32, .04), m)
box(bm, T(7.0, O0 - .62, MZ + .35), (2.8, .3, .7), METAL)
cbox(bm, T(6.6, O0 - 1.45, MZ + .55), (.5, .5, .12), CORAL, .04)     # stool
bar(bm, (6.6, O0 - 1.45, MZ), (6.6, O0 - 1.45, MZ + .5), .12, METAL)
box(bm, T(7.0, O0 - 1.2, 3.17), (2.6, .3, .06), WARM)
box(bm, T(7.0, O0 - 1.0, MZ - .19), (2.4, .2, .06), WARM)
IN = facing((0, y0, 0), (0, 1, 0))                                   # back wall; local X runs to starboard
hatch(bm, IN, -6.3, FLOOR + .02, CORAL, 1.0, 1.95, .06)
box(bm, IN @ T(-7.6, 1.2, .04), (1.0, .8, .06), CYAN)                # booth wall display
ladder(bm, facing((8.35, O0 - .02, 0), (0, 1, 0)), 0, FLOOR, MZ + 1.0, .16)
span(bm, (9.1, y0 + .05, FLOOR + .8), (10.8, y0 + .85, FLOOR + .94), METAL, .03)      # tool bench and lockers
for x in (9.2, 10.7):
    span(bm, (x - .07, y0 + .1, FLOOR), (x + .07, y0 + .8, FLOOR + .8), DARK, .02)
clutter(bm, T(9.95, y0 + .45, FLOOR + .92), 1.4, .6, 4, (CORAL, MUST, DARK), .35, .18, .4)
for x, m in ((9.35, TURQ), (9.95, MUST), (10.55, PALE)):
    span(bm, (x - .27, y0, FLOOR + 1.7), (x + .27, y0 + .5, FLOOR + 3.4), m, .04)
box(bm, T(9.95, y0 + .3, FLOOR + 1.62), (1.5, .14, .06), WARM)
box(bm, T(9.9, O0 - 1.2, 3.17), (1.4, .3, .06), WARM)
finish(bm, "Bay_ControlRoom", root)

bm = bmesh.new()                                                     # aft room: strapped stores, fuelling reel, crew door
y1 = O1 + 1.5
OUTW = facing((0, y1, 0), (0, -1, 0))                                # back wall; local X runs to port
hatch(bm, OUTW, 6.2, FLOOR + .02, CORAL, 1.0, 1.95, .06)
for z in (FLOOR + .08, FLOOR + 2.0, FLOOR + 4.0):
    span(bm, (7.5, O1 + .15, z - .06), (10.8, y1 - .02, z + .06), METAL, .03)
for x in (7.5, 9.15, 10.8):
    span(bm, (x - .07, O1 + .12, FLOOR), (x + .07, O1 + .28, FLOOR + 5.4), DARK, .02)
for x, z, w, h, m in ((8.3, .08, 1.3, 1.2, CORAL), (10.0, .08, 1.3, 1.5, TURQ), (7.95, 2.0, .7, 1.0, MUST), (8.7, 2.0, .6, .8, PALE),
                      (9.95, 2.0, 1.3, 1.1, MUST), (8.3, 4.0, 1.2, .8, TURQ), (9.9, 4.0, 1.0, 1.1, CORAL)):
    cbox(bm, T(x, O1 + .82, FLOOR + z + .06 + h / 2), (w, 1.0, h), m, .06)
    box(bm, T(x, O1 + .82, FLOOR + z + .06 + h / 2), (.10, 1.03, h + .03), DARK)
R2 = facing((6.3, y1 - .3, .55), (0, -1, 0))
lathe(bm, R2, [(-.3, .62), (-.2, .62), (-.2, .40), (.15, .40), (.15, .62), (.25, .62), (.25, .15)], [METAL, METAL, MUST, METAL, METAL, METAL], 20)
box(bm, T(8.1, O1 + .8, 3.17), (4.6, .24, .06), WARM)
finish(bm, "Bay_StoresRoom", root)

bm = bmesh.new()                                                     # overhead hoist, parked clear of the landing area
for x in (5.95, 9.35):
    span(bm, (x - .10, O0 + .2, CEIL - .28), (x + .10, O1 - .2, CEIL - .02), METAL, .03)
span(bm, (5.75, 8.35, CEIL - .72), (9.55, 8.8, CEIL - .30), MUST, .05)
cbox(bm, T(7.3, 8.57, CEIL - .95), (.9, .7, .5), DARK, .06)
bar(bm, (7.3, 8.57, CEIL - 1.2), (7.3, 8.57, CEIL - 1.75), .07, METAL)
cbox(bm, T(7.3, 8.57, CEIL - 1.85), (.3, .3, .3), CORAL, .05)
finish(bm, "Bay_Hoist", root)

curve = [V((11.33, 0, FLOOR + .03))] + [on_section(k, .925) for k in range(A5 + 1, A13)] + [V((9.66, 0, CEIL - .03))]
dense = [a.lerp(b, t / 2) for a, b in zip(curve, curve[1:]) for t in (0, 1)] + [curve[-1]]
bay_field = sheet("BayField_01", root, [[V((p.x, O0 + .1 + (O1 - O0 - .2) * i / 12, min(p.z, CEIL - .03))) for p in dense] for i in range(13)],
                  field_texture())

panels = []
for name, y0, y1 in (("FalsePanel_Fore", O0, YC), ("FalsePanel_Aft", YC, O1)):
    bm = bmesh.new()
    a, b = y0 + .03, y1 - .03
    ks = list(range(A5, A13 + 1))
    PORT.skin(bm, a, b, .9, [y0 + 3.6], lambda y, k: livery(y, A5 + k) if k < 8 else DARK,
              loop=lambda y, s: [on_section(k, s) + V((0, y, 0)) for k in ks] + [on_section(k, .957) + V((0, y, 0)) for k in reversed(ks)])
    for y in (a + .8, b - .8):                                       # rollers on the rails
        cbox(bm, T(9.72, y, 4.14), (.36, .5, .18), METAL, .04)
        cbox(bm, T(11.82, y, -3.74), (.42, .5, .16), METAL, .04)
    if y0 < 0:
        patch(bm, PORT.side(-2.2, -1.5), 0, 0, 1.7, 1.4, PALE, .10)
        window(bm, PORT.side(-.6, .95), 0, 0, lit=True)              # painted-on innocence: lamps behind false ports
        window(bm, PORT.side(.5, .95), 0, 0, lit=True)
    else:
        patch(bm, PORT.side(6.4, .9), 0, 0, 1.9, 1.5, CORAL, .10)
        window(bm, PORT.side(3.6, .95), 0, 0, lit=False)
        window(bm, PORT.side(4.7, .95), 0, 0, lit=True)
    ob = finish(bm, name, root, (12.8, (a + b) / 2, 0))
    panels.append(ob)
    for i, group in enumerate(((5, 6, 7), (7, 8, 9, 10), (10, 11, 12, 13))):
        collider(f"Collision_{name}_{i + 1}", ob, [on_section(k, s) + V((0, y, 0)) for k in group for s in (.957, 1) for y in (a, b)])

# ---------------------------------------------------------------- the field drum, strapped into the keel frame
DX, DZ, RC, RH = -7.4, 3.2, 7.4, 8.0            # axis position, coil radius, hoop radius
AX = aft_frame(DX, 0, DZ)
HOOPS, COILS, CL = (-1.2, 4.0, 9.2, 14.4), (1.4, 6.6, 11.8), 4.1
bm = bmesh.new()
lathe(bm, AX, [(-1.6, 5.2), (14.8, 5.2)], [DARK], 28)
for y in HOOPS:
    hoop(bm, AX, 6.7, RH, y - .32, y + .32, METAL)
    hoop(bm, AX, RH - .02, RH + .12, y - .22, y + .22, MUST)         # the strap itself
    for k in range(12):
        a = 2 * math.pi * k / 12
        c, s = math.cos(a), math.sin(a)
        bar(bm, AX @ V((c * 5.0, s * 5.0, y)), AX @ V((c * 6.9, s * 6.9, y)), .5, DARK if k % 3 else METAL, .42)
    for deg in (95, 160, 320):                                       # turnbuckles
        F = AX @ T(0, 0, y) @ Matrix.Rotation(math.radians(-deg), 4, "Z") @ T(RH + .2, 0, 0)
        cbox(bm, F, (.5, 1.5, .8), DARK, .08)
        for e in (-1, 1):
            box(bm, F @ T(.08, e * .95, 0), (.42, .4, .66), METAL)
    for z0, z1, xx in ((1.2, 2.1, .1), (-2.1, -1.2, -1.2)):          # saddles into the keel
        span(bm, (xx, y - .55, z0), (KX - KW / 2 + .15, y + .55, z1), METAL, .1)
    bar(bm, (KX - KW / 2, y, -1.6), (DX + 6.0, y, DZ - 5.0), .45, METAL)
for deg in (48, 120):                                                # stringers that keep the hoops square
    c, s = math.cos(math.radians(deg)) * 7.75, -math.sin(math.radians(deg)) * 7.75
    bar(bm, AX @ V((c, s, HOOPS[0])), AX @ V((c, s, HOOPS[-1])), .30, METAL)
finish(bm, "FieldDrum_Frame", root)

bm = bmesh.new()                                                     # curved armour over the outboard and lower side
for i, (y0, y1) in enumerate(zip(HOOPS, HOOPS[1:])):
    for j, (d0, d1) in enumerate(((172, 206), (207.5, 241.5), (243, 277))):
        m = CORAL if (i, j) == (0, 0) else METAL if (i, j) == (2, 1) else TURQ
        sector(bm, AX, RH + .10, RH + .34, math.radians(-d1), math.radians(-d0), y0 + .30, y1 - .30, m, 5, .08)
        for y in (y0 + .5, y1 - .5):
            sector(bm, AX, RH - .3, RH + .2, math.radians(-d1 + 6), math.radians(-d0 - 6), y - .12, y + .12, DARK, 5)
    sector(bm, AX, RH + .33, RH + .37, math.radians(-206), math.radians(-172), y0 + 1.2, y0 + 1.5, MUST, 6)
finish(bm, "FieldDrum_Armour", root)

bm = bmesh.new()                                                     # end faces: scooped rims round the emitter grids
for y, s in ((HOOPS[0] - .3, -1), (HOOPS[-1] + .3, 1)):
    F = basis((DX, y, DZ), (1, 0, 0), (0, 0, -s), (0, s, 0))         # local Z points away from the drum
    lathe(bm, F, [(-.1, 7.5), (.25, 7.5), (1.0, 7.0), (1.5, 6.2), (1.45, 5.6), (.75, 4.8), (.40, 1.9), (1.0, 1.5), (1.0, .2)],
          [METAL, TURQ if s < 0 else PALE, TURQ if s < 0 else PALE, METAL, DARK, DARK, METAL, METAL], 40)
    for k in range(16):
        a = 2 * math.pi * (k + .5) / 16
        c, d = math.cos(a), math.sin(a)
        bar(bm, F @ V((c * 1.75, d * 1.75, .62)), F @ V((c * 5.0, d * 5.0, .92)), .16, METAL, .34)
finish(bm, "FieldDrum_Faces", root)

ftl_glow = []
for label, y, s in (("Fore", HOOPS[0] - .3, -1), ("Aft", HOOPS[-1] + .3, 1)):
    bm = bmesh.new()
    F = basis((DX, y, DZ), (1, 0, 0), (0, 0, -s), (0, s, 0))
    for k in range(16):
        a = 2 * math.pi * k / 16
        c, d = math.cos(a), math.sin(a)
        bar(bm, F @ V((c * 2.1, d * 2.1, .55)), F @ V((c * 4.6, d * 4.6, .80)), .24, CYAN, .16)
    lathe(bm, F, [(.9, .95), (1.06, .85)], [CYAN], 20)
    ftl_glow.append((finish(bm, f"FTL_Glow_{label}", root, (DX, y + s * .55, DZ)), (1, .55, 1), (1, 1.25, 1)))

coils = []
SCHEMES = ((METAL, {3: CORAL, 4: CORAL, 11: PALE}), (TURQ, {1: MUST, 6: METAL, 7: METAL}), (METAL, {5: TURQ, 9: MUST, 10: MUST, 14: CORAL}))
for n, (y, (base, odd)) in enumerate(zip(COILS, SCHEMES)):           # turning coil sections, each from another drum
    bm = bmesh.new()
    F, h = AX @ T(0, 0, y), CL / 2
    for z in (-h + .12, h - .12):
        hoop(bm, F, 5.25, 6.9, z - .10, z + .10, DARK)
    for k in range(16):
        a0, a1 = 2 * math.pi * (k + .11) / 16, 2 * math.pi * (k + .89) / 16
        m = odd.get(k, base)
        sector(bm, F, 5.5, RC, a0, a1, -h + .2, h - .2, m, 2, .22)
        for z in (-.8, .8):                                          # winding clamps
            sector(bm, F, RC - .1, RC + .07, a0 + .03, a1 - .03, z - .14, z + .14, METAL if m != METAL else DARK, 1)
    coil = finish(bm, f"FieldCoil_{n + 1}", root, (DX, y, DZ))
    bm = bmesh.new()
    for k in range(16):
        sector(bm, F, 6.35, 7.28, 2 * math.pi * (k - .085) / 16, 2 * math.pi * (k + .085) / 16, -h + .35, h - .35, CYAN, 1)
    ftl_glow.append((finish(bm, f"FTL_Glow_{n + 1}", coil, (DX, y, DZ)), (.86, 1, .86), (1, 1, 1)))
    coils.append(coil)

bm = bmesh.new()                                                     # power feeds from the reactor
for y in (4.0, 9.2):
    a = math.radians(24)
    c = V((DX + (RH + .25) * math.cos(a), y, DZ + (RH + .25) * math.sin(a)))
    cbox(bm, Matrix.Translation(c) @ Matrix.Rotation(-a, 4, "Y"), (.9, 1.2, 1.3), METAL, .1)
    for d, r, m in ((-.36, .26, CORAL), (.36, .26, DARK), (0, .17, MUST)):
        tube(bm, [(KX - .2, y + d, 4.9), (KX - .2, y + d, c.z + .8 + d * .3), c + V((.2, d, .8 + d * .3)), c + V((-.1, d, .2))], r, m, 9, .9)
finish(bm, "FieldDrum_Feeds", root)

# ---------------------------------------------------------------- cargo, starboard side
XA, XB, ZL, ZU = -1.75, -5.75, -2.1, 1.9
LOAD = [(XA, -20.4, -11.4, ZL, METAL, "dry"), (XA, -11.0, -3.4, ZL, TURQ, "dry"), (XA, -20.4, -14.4, ZU, PALE, "tank", METAL),
        (XA, -14.0, -3.4, ZU, CORAL, "dry"), (XB, -20.4, -12.4, ZU, MUST, "dry"), (XB, -12.0, -3.4, ZU, PALE, "dry"),
        (XB, -20.4, -14.4, ZL, CORAL, "rack", METAL), (XB, -14.0, -3.4, ZL, MUST, "dry")]
for i, (x, y0, y1, z, mat, kind, *fm) in enumerate(LOAD):
    bm = bmesh.new()
    container(bm, T(x, (y0 + y1) / 2, z), y1 - y0, mat, kind, *fm)
    finish(bm, f"Container_{i + 1:02d}_{kind}", root)

bm = bmesh.new()                                                     # cradle ribs and the standard clamps
for y in (-20.0, -12.0, -4.8, 3.42):
    out = -7.75 if y < 0 else KX - KW / 2
    span(bm, (out, y - .3, -4.75), (KX + KW / 2, y + .3, -4.25), METAL)
    for x in (KX - KW / 2, KX + KW / 2 - .5):
        span(bm, (x, y - .3, -4.5), (x + .5, y + .3, -1.9), METAL)
for x, y0, y1, z, *_ in LOAD:
    if x == XA:
        zc = 1.0 if z > 0 else -1.2
        for y in (y0 + 1.5, y1 - 1.5):
            span(bm, (.02, y - .55, zc - .5), (.98, y + .55, zc + .5), MUST)
            span(bm, (-.25, y - .3, zc - .25), (.1, y + .3, zc + .25), DARK)
finish(bm, "CargoClamps", root)

bm = bmesh.new()                                                     # curved blast strakes from the cowl to the drum
LENS = [(-1, -.75), (-.2, -1), (.6, -.8), (1, -.3), (1, .3), (.6, .8), (-.2, 1), (-1, .75)]
for z0, z1, m in ((-4.1, -1.2, TURQ), (2.5, 4.2, TURQ)):
    zm, th = (z0 + z1) / 2, (z1 - z0) / 2
    S = Hull([(-21.3, -7.78, -7.66, zm - th * .25, zm + th * .25), (-18, -8.45, -8.05, z0 + .1, z1 - .1), (-9, -8.75, -8.25, z0, z1),
              (-3.0, -8.75, -8.55, zm - th * .4, zm + th * .4)],
             [(-u, v) for u, v in LENS])
    S.skin(bm, -21.3, -3.0, .9, [-17.4, -13.2, -9.0, -5.6], lambda y, k, m=m: CORAL if -8.8 < y < -7.2 else m)
    for y in (-20.0, -12.0, -4.8):
        zz = (z0 + z1) / 2
        span(bm, (-8.3 if y > -19 else -7.85, y - .3, zz - .35), (-7.6, y + .3, zz + .35), METAL, .06)
finish(bm, "CargoStrakes", root)

bm = bmesh.new()


def strap(x0, x1, z0, z1, y, mat=DARK, w=.22):
    """Tie-down band with a ratchet housing on the outboard side."""
    e, c = .05, .10
    for x in (x0 - e, x1 + e):
        box(bm, T(x, y, (z0 + z1) / 2), (c, w, z1 - z0 + .2), mat)
    for z in (z0 - e, z1 + e):
        box(bm, T((x0 + x1) / 2, y, z), (x1 - x0 + .2, w, c), mat)
    cbox(bm, T(x0 - .10, y, z0 + (z1 - z0) * .4), (.22, .42, .6), METAL, .05)


a0, a1, b0 = XA - 1.9, XA + 1.9, XB - 1.9
for y in (-18.9, -15.4, -10.9, -4.4):
    strap(b0, a1, 0, 3.8, y)
for y in (-18.4, -15.8, -10.4, -7.2):
    strap(b0, a1, -4, -.2, y)
finish(bm, "TieDownStraps", root)

# ---------------------------------------------------------------- sublight engines salvaged from three ships
HXC, HZC, QX = -6.0, 1.2, 8.3                    # hauler block centre, courier drive x
bm = bmesh.new()
span(bm, (KX - 2.1, 15.7, -2.45), (KX + 2.1, 17.4, 2.45), DARK, .2)
for z in (1.35, -1.35):
    span(bm, (-9.0, 16.0, z - .55), (7.0, 17.1, z + .55), METAL, .12)
for x in (-8.4, -6.0, -3.2, -.6):
    span(bm, (x - .3, 16.15, -2.5), (x + .3, 16.95, 2.5), PALE, .08)
for y in (16.4, 19.8):
    for x in (KX - 1.4, KX + 1.4):
        span(bm, (x - .3, y - .5, 1.9), (x + .3, y + .5, 4.8), METAL)
finish(bm, "ThrustFrame", root)


def engine_glow(name, M, size):
    glows.append(glow_part(name, root, M, size, CYAN))


# main: a heavy hauler block with four square bells
bm = bmesh.new()
E = aft_frame(HXC, 17.0, HZC)
loft(bm, E, [(0, cutrect(5.4, 5.2, 1.6)), (.9, cutrect(6.9, 6.7, 1.7)), (1.7, cutrect(7.3, 7.1, 1.7))], [METAL, PALE, METAL, DARK])
plated(bm, E @ T(0, 0, 1.6), cutrect(7.4, 7.2, 1.7), 6.0, 2.5, [.1, 1.0, 1.5, 3.8, 5.9],
       lambda i, c, r: MUST if r == 1 else paint(PALE, METAL, (METAL, MUST), .12, .08)())
loft(bm, E, [(7.5, cutrect(6.6, 6.4, 1.4)), (9.2, cutrect(6.0, 5.8, 1.2)), (9.6, cutrect(6.6, 6.4, 1.2)),
             (10.2, cutrect(6.6, 6.4, 1.2))], [DARK, METAL, METAL, DARK, DARK])
for i in range(5):
    loft(bm, E, [(7.75 + i * .3, cutrect(6.75, 6.55, 1.4)), (7.88 + i * .3, cutrect(6.75, 6.55, 1.4))], [DARK] * 3)
for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
    P = E @ T(sx * 1.55, sy * 1.5)
    loft(bm, P, [(10.1, cutrect(2.1, 2.1, .4)), (11.3, cutrect(2.35, 2.3, .5)), (12.5, cutrect(2.95, 2.85, .6)), (12.5, cutrect(2.65, 2.55, .5)),
                 (11.0, cutrect(1.9, 1.9, .4))], [METAL, METAL if sx * sy > 0 else PALE, METAL, DARK, DARK, DARK])
    for k in (-.42, .42):
        box(bm, P @ T(k, 0, 11.45), (.12, 2.0, .5), DARK)
    engine_glow(f"Glow_Hauler_{i + 1}", P @ T(0, 0, 11.12), (1.75, 1.75, .3))
    mains.append((P @ V((0, 0, 12.5)), V((0, 1, 0))))
radiator(bm, E @ facing((0, -3.70, 4.6), (0, -1, 0), (0, 0, 1)), 3.4, 4.6)
stbd = facing((HXC - 3.8, 21, HZC), (-1, 0, 0))
hatch(bm, stbd, 1.5, -1.2, CORAL, 1.0, 2.0)
thrusters(bm, facing((HXC - 3.75, 23.4, HZC), (-1, 0, 0)), 1.4, ((0, 1), (0, -1), (0, 0)), rcs)
running_light(bm, E @ facing((0, -3.2, 10.2), (0, -1, 0), (0, 0, 1)), WHITE)
finish(bm, "Engine_HaulerBlock", root)

# port: a tall courier drive
bm = bmesh.new()
E = aft_frame(QX, 17.6, .1)
plated(bm, E, cutrect(4.4, 8.0, (.8, .8, 1.3, 1.3)), 8.8, 2.6, [.1, 2.9, 5.9, 8.7], paint(PALE, METAL, (TURQ, METAL), .12, .10),
       caps=((0, METAL),))
loft(bm, E, [(8.7, cutrect(3.7, 7.2, .8)), (9.8, cutrect(3.5, 7.0, .8)), (10.0, cutrect(4.4, 8.0, 1.0)),
             (14.4, cutrect(3.6, 7.0, .8)), (14.4, cutrect(3.1, 6.5, .7)), (13.0, cutrect(3.0, 6.4, .7))],
     [DARK, METAL, TURQ, METAL, DARK, DARK, DARK])
for i, sy in enumerate((-2.0, 0, 2.0)):
    engine_glow(f"Glow_Courier_{i + 1}", E @ T(0, sy, 13.12), (2.4, 1.2, .4))
    for k in (-.65, 0, .65):
        box(bm, E @ T(k, sy, 13.45), (.09, 1.35, .3), DARK)
    mains.append((E @ V((0, sy, 14.4)), V((0, 1, 0))))
for z in (10.9, 11.7, 12.5):                                         # cooling louvres along the housing
    for s in (-1, 1):
        w = 2.2 - (z - 10.0) * .091
        cbox(bm, E @ T(s * w, 0, z), (.16, 4.2, .42), DARK, .03)
        box(bm, E @ T(s * (w + .04), 0, z), (.12, 3.8, .10), METAL)
qside = facing((QX + 2.25, 22, 0), (1, 0, 0))
radiator(bm, qside @ T(-1.7, 0, .07), 3.0, 4.2)
thrusters(bm, facing((QX + 2.25, 24.9, .1), (1, 0, 0)), 1.4, ((0, 1), (0, -1), (0, 0)), rcs)
running_light(bm, E @ facing((0, -3.9, 10.6), (0, -1, 0), (0, 0, 1)), WHITE)
finish(bm, "Engine_CourierDrive", root)

# top: a flat little tug motor
bm = bmesh.new()
E = aft_frame(KX, 13.8, 6.1)
plated(bm, E, cutrect(5.4, 2.7, (.4, .4, .9, .9)), 7.4, 2.8, [.1, 1.6, 4.5, 7.3], paint(CORAL, CORAL, (METAL, PALE), 0, .12),
       caps=((0, METAL),))
loft(bm, E, [(7.3, cutrect(4.8, 2.2, .4)), (8.4, cutrect(4.8, 2.2, .4)), (10.8, cutrect(6.2, 2.8, .5)),
             (10.8, cutrect(5.8, 2.4, .4)), (9.4, cutrect(4.8, 1.8, .3))], [METAL, DARK, METAL, DARK, DARK, DARK])
for k in range(4):
    engine_glow(f"Glow_Tug_{k + 1}", E @ T(-1.65 + k * 1.1, 0, 9.55), (.62, .95, .4))
    cbox(bm, E @ T(-1.1 + k * 1.1, 0, 9.75), (.16, 1.7, .9), METAL, .04) if k < 3 else None
    mains.append((E @ V((-1.65 + k * 1.1, 0, 10.8)), V((0, 1, 0))))
for sx in (-1, 1):                                                   # coolant cores on the front face
    radiator(bm, E @ facing((sx * 1.3, 0, -.1), (0, 0, -1), (0, -1, 0)), 1.9, 1.6, METAL)
clutter(bm, facing((KX, 17.8, 7.55), (0, 0, 1), (0, 1, 0)), 3.0, 5.4, 4, (METAL, DARK), .35)
finish(bm, "Engine_TugMotor", root)

bm = bmesh.new()                                                     # exposed plumbing
for pts, r, m in (
        ([(3.9, 12.3, 1.2), (3.9, 12.3, 6.2), (3.9, 13.9, 6.2)], .24, METAL),
        ([(1.4, 13.0, 1.2), (1.4, 13.0, 5.6), (1.4, 13.9, 5.6)], .17, MUST),
        ([(4.45, -4.0, -1.0), (4.45, -4.0, -3.7), (4.45, 11.0, -3.7), (4.45, 11.0, -1.0)], .16, METAL),
        ([(-2.6, 17.2, 3.0), (-2.6, 15.6, 3.0), (.2, 15.6, 3.0), (.2, 17.0, 1.4)], .22, CORAL)):
    tube(bm, pts, r, m, 9)
finish(bm, "ExposedPipes", root)

# ---------------------------------------------------------------- crane on the keel rails
CY = -4.4
CP = V((KX, CY, 7.3))
bm = bmesh.new()
for s in (-1, 1):
    for y in (CY - 1.5, CY + 1.5):                                   # bogies clamped round the rail heads
        cbox(bm, T(KX + s * 1.42, y, 2.95), (.62, 1.1, .5), MUST)
        for d in (-1, 1):
            cbox(bm, T(KX + s * 1.42 + d * .32, y, 2.62), (.12, .9, .5), METAL, .03)
span(bm, (KX - 1.75, CY - 1.9, 3.1), (KX + 1.75, CY + 1.9, 3.55), DARK, .1)
loft(bm, T(KX, CY, 3.5), [(0, cutrect(2.4, 2.4, .5)), (.6, cutrect(1.7, 1.7, .4)), (3.2, cutrect(1.5, 1.5, .4))],
     [METAL, PALE, MUST, MUST])
lathe(bm, T(KX, CY, 6.65), [(0, 1.25), (.45, 1.25)], [DARK], 20)
for a in range(4):
    d = T(KX, CY, 0) @ Matrix.Rotation(a * math.pi / 2, 4, "Z")
    bar(bm, d @ V((1.45, 0, 3.5)), d @ V((.8, 0, 5.6)), .24, METAL)
finish(bm, "CraneCarriage", root)

head = V((-7.0, -14.6, 0)).normalized()
CB = basis(CP, V((head.y, -head.x, 0)), head, (0, 0, 1))             # local Y runs out along the boom
bm = bmesh.new()
lathe(bm, T(*CP), [(-.2, 1.15), (.35, 1.15)], [METAL], 20)
cbox(bm, CB @ T(0, -.9, 1.0), (2.0, 4.2, 1.4), MUST, .25)
cbox(bm, CB @ T(0, -3.0, 1.0), (2.4, 1.2, 1.9), DARK, .25)           # counterweight
cbox(bm, CB @ T(-1.75, .3, 1.3), (1.5, 1.9, 2.0), PALE, .25)         # operator's cab
for F in (CB @ facing((-1.75, 1.25, 1.55), (0, 1, 0)), CB @ facing((-2.5, .3, 1.55), (-1, 0, 0))):
    window(bm, F, 0, 0, .8, .7, True, .02)
BM = CB @ T(0, .6, 1.5) @ Matrix.Rotation(math.radians(15), 4, "X")
truss(bm, BM, 12.0, (1.5, 1.5), (.9, .9), 7, .20, .11, MUST, MUST)
level = basis((0, 0, 0), CB.col[0].xyz, CB.col[1].xyz, (0, 0, 1))
elbow = BM @ V((0, 12.0, 0))
cbox(bm, Matrix.Translation(elbow) @ level, (1.3, 1.2, 1.2), DARK, .15)
JM = Matrix.Translation(elbow) @ level @ Matrix.Rotation(math.radians(-28), 4, "X")
truss(bm, JM, 4.6, (.85, .85), (.45, .5), 4, .15, .09, METAL, METAL)
tip = JM @ V((0, 4.6, 0))
cbox(bm, Matrix.Translation(tip) @ level, (.9, .9, .8), DARK, .1)
for s in (-1, 1):                                                    # hydraulic lift rams
    a, b = CB @ V((s * .95, .9, .5)), BM @ V((s * .72, 4.6, -.6))
    bar(bm, a, a.lerp(b, .55), .3, DARK)
    bar(bm, a.lerp(b, .5), b, .18, METAL)
tube(bm, [CB @ V((.45, .9, 1.9)), BM @ V((.45, 5.0, 1.0)), BM @ V((.35, 11.6, .75))], .1, DARK, 6)
work_light(bm, elbow + V((0, 0, -.8)), head * .5 + V((0, 0, -1)), lamps=lamps)
arm = finish(bm, "CraneArm", root, CP)

bm = bmesh.new()                                                     # rigid telescoping mast and spreader
drop = tip.z - 5.3
W = Matrix.Translation(tip) @ level
lathe(bm, W @ facing((0, 0, 0), (1, 0, 0)) @ T(0, 0, -.6), [(0, .3), (1.2, .3)], [METAL], 14)
for z0, z1, w, m in ((.0, .45, .62, PALE), (.40, .75, .46, METAL), (.70, 1.0, .32, PALE)):
    cbox(bm, W @ T(0, 0, -drop * (z0 + z1) / 2 - .2), (w, w, drop * (z1 - z0)), m, .05)
S = Matrix.Translation(tip) @ T(0, 0, -drop - .1)
cbox(bm, S, (1.1, 1.1, .5), DARK, .08)
for s in (-1, 1):
    cbox(bm, S @ T(s * 1.7, 0, -.1), (.3, 3.9, .3), MUST, .04)       # same corner spacing as a container
    cbox(bm, S @ T(0, s * 1.2, -.08), (3.4, .28, .28), MUST, .04)
    for d in (-1, 1):
        cbox(bm, S @ T(s * 1.7, d * 1.8, -.3), (.4, .4, .5), METAL, .04)
spreader = finish(bm, "CraneSpreader", arm, tip)

# ---------------------------------------------------------------- thrusters at the bow
bm = bmesh.new()
F = PORT.side(-26.9, -.2)
p = F.translation
thrusters(bm, facing((p.x - .12, p.y, p.z), (1, -.35, 0)), 1.25, ((0, 1), (0, -1), (-1, 0), (0, 0)), rcs)
p = COWL.side(-25.9, -.2, -1).translation
thrusters(bm, facing((p.x + .12, p.y, p.z), (-1, -.35, 0)), 1.25, ((0, 1), (0, -1), (1, 0), (0, 0)), rcs)
finish(bm, "BowThrusters", root)

# ---------------------------------------------------------------- weapons, mostly out of sight
turrets = []


def turret(n, M, kind):
    """Second-hand gun on a lift. Stowed, its lid lies flush like any other hatch. M: Z out of the hull, -Y forward."""
    bm = bmesh.new()
    box(bm, M @ T(0, 0, .03), (1.84, 4.0, .10), DARK)
    for s in (-1, 1):
        cbox(bm, M @ T(s * 1.0, 0, .07), (.18, 4.36, .20), METAL, .04)
        cbox(bm, M @ T(0, s * 2.09, .07), (1.9, .18, .20), METAL, .04)
    finish(bm, f"TurretWell_{n:02d}", root)
    bm = bmesh.new()
    cbox(bm, M @ T(0, 0, .10), (1.74, 3.9, .16), TURQ if n < 3 else PALE, .04)
    for y in (-1.3, 1.3):
        box(bm, M @ T(0, y, .19), (.5, .12, .05), DARK)
    lathe(bm, M, [(-2.9, .42), (-1.25, .42), (-1.25, .62), (-1.05, .62)], [METAL, METAL, DARK], 18)
    for s in (-1, 1):
        cbox(bm, M @ T(s * .58, .3, -.62), (.16, 1.0, 1.2), METAL, .04)
    G = M @ T(0, 0, -.62) @ basis((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))     # local Z along the barrel
    if kind == "cutter":                                             # industrial cutting lance, long and thin
        cbox(bm, G @ T(0, 0, -.55), (.86, .74, 1.7), CORAL, .10)
        lathe(bm, G, [(.2, .26), (.7, .26), (.7, .17), (1.7, .14), (1.7, .22), (1.95, .22), (1.95, .12), (1.80, .10)],
              [METAL, METAL, METAL, DARK, METAL, DARK, CYAN], 14)
        tube(bm, [G @ V((.36, .1, -.9)), G @ V((.36, .3, 0)), G @ V((.1, .2, .9))], .06, MUST, 6, .3)
    else:                                                            # three short dock-breaker tubes in a clamp
        cbox(bm, G @ T(0, 0, -.5), (.92, .78, 1.6), MUST, .10)
        for a in range(3):
            t = 2 * math.pi * a / 3 + .5
            lathe(bm, G @ T(.23 * math.cos(t), .21 * math.sin(t), 0), [(.2, .17), (1.5, .17), (1.5, .11), (1.3, .10)], [METAL, METAL, DARK, CYAN], 12)
        cbox(bm, G @ T(0, 0, 1.05), (.86, .80, .22), DARK, .06)
    ob = finish(bm, f"Turret_{n:02d}", root, tuple(M.translation))
    n3 = M.to_3x3()
    marker(f"Muzzle_{n:02d}", ob, G @ V((0, 0, 1.95 if kind == "cutter" else 1.5)), n3 @ V((0, -1, 0)), n3 @ V((0, 0, 1)))
    collider(f"Collision_Turret_{n:02d}", ob, corners((-.87, -1.95, -1.3), (.87, 1.95, .18)), M)
    turrets.append((ob, n3 @ V((0, 0, 1.55))))


turret(1, T(7.6, 12.6, FULL[3] - .02) @ Matrix.Rotation(math.pi, 4, "Z"), "cutter")   # rests facing aft
turret(2, basis((8.0, -13.2, PORT.extent(-13.2)[2] + .02), (-1, 0, 0), (0, 1, 0), (0, 0, -1)), "breaker")
zc = COWL.point(-23.1, .2, 1)
sl = (COWL.point(-22.6, .2, 1) - COWL.point(-23.6, .2, 1)).normalized()
turret(3, basis(zc - V((0, 0, .02)), (1, 0, 0), sl, V((1, 0, 0)).cross(sl)), "cutter")

covers = []
bm = bmesh.new()                                                     # torpedo tube 1: under a hinged cap in the cowl
L1 = basis((-2.35, -28.6, -.35), (1, 0, 0), (0, 0, 1), (0, -1, 0))
lathe(bm, L1, [(-4.0, .66), (-.05, .66), (0, .60), (0, .47), (-3.2, .47)], [METAL, METAL, METAL, DARK], 16)
for z in (-.5, -1.1):
    lathe(bm, L1, [(z - .1, .72), (z + .1, .72)], [MUST], 16)
L2 = facing((-7.72, -8.3, 1.55), (-1, 0, 0))                         # torpedo tube 2: inside a false container
cbox(bm, L2 @ T(0, 0, -.02), (1.7, 1.7, .16), DARK, .04)
lathe(bm, L2, [(-3.4, .62), (.10, .62), (.16, .56), (.16, .47), (-2.9, .47)], [METAL, METAL, METAL, DARK], 16)
finish(bm, "TorpedoTubes", root)
bm = bmesh.new()
lathe(bm, L1, [(.02, .64), (.14, .60), (.20, .30)], [CORAL, CORAL], 16)
cbox(bm, L1 @ T(0, .66, .08), (.4, .18, .2), METAL, .04)
covers.append((finish(bm, "TubeCap_01", root, L1 @ V((0, .70, .08))), "rotation_euler", V((math.radians(-125), 0, 0))))
bm = bmesh.new()
cbox(bm, L2 @ T(0, 0, .24), (1.66, 1.62, .10), PALE, .03)
corrugated(bm, L2 @ T(0, 0, .30), 1.6, 1.5, PALE, .53, .06)
covers.append((finish(bm, "TubeCap_02", root, L2 @ V((0, 0, .26))), "location", V((0, 1.78, 0))))
marker("Launcher_01", root, L1 @ V((0, 0, .02)))
marker("Launcher_02", root, L2 @ V((0, 0, .16)), (-1, 0, 0))

# ---- tractor projector over the bay: the best-kept machine aboard
bm = bmesh.new()
TB = T(7.35, YC, FULL[3] - .05)
lathe(bm, TB, [(0, 1.25), (.25, 1.2), (.25, .95), (.55, .9)], [METAL, DARK, METAL], 24)
for s in (-1, 1):
    cbox(bm, TB @ T(0, s * 1.62, 1.35), (.8, .22, 2.2), TURQ, .08)
    span(bm, (-.4, s * .7, .4), (.4, s * 1.72, .75), METAL, .06, TB)
TR = TB @ facing((.1, 0, 1.75), (1, 0, -.10))                        # local Z along the pull line
lathe(bm, TR, [(-1.1, .55), (-.6, 1.05), (.1, 1.45), (.35, 1.45), (.35, 1.15), (-.10, .95), (-.18, .30)],
      [DARK, PALE, METAL, METAL, DARK, CYAN], 32)
for k in range(6):                                                   # focusing claws
    G = TR @ Matrix.Rotation(2 * math.pi * k / 6, 4, "Z")
    cbox(bm, G @ T(1.36, 0, .62) @ Matrix.Rotation(math.radians(-14), 4, "Y"), (.16, .38, .95), CORAL if k % 3 == 0 else METAL, .04)
    box(bm, G @ T(1.18, 0, .80) @ Matrix.Rotation(math.radians(-14), 4, "Y"), (.08, .20, .42), CYAN)
lathe(bm, TR, [(-.2, .30), (.45, .16), (.50, .05)], [METAL, CYAN], 12)
finish(bm, "TractorProjector", root)
marker("Tractor_01", root, TR @ V((0, 0, 1.0)), TR.to_3x3() @ V((0, 0, 1)))
marker("Tractor_02", spreader, S @ V((0, 0, -.6)), (0, 0, -1), (0, 1, 0))

bm = bmesh.new()                                                     # shield projectors, work lights, last running light
for M in (PORT.frame(-28.3, 14, .2), PORT.frame(-24.6, 4, .5), PORT.side(-14.6, -3.0 + 3.4 + .0), facing((6.5, 11.6, -4.3), (0, 0, -1), (0, 1, 0)),
          facing((7.0, -6.2 + 1.9, 4.1), (0, 0, 1), (0, 1, 0)), facing((QX, 24.0, 4.12), (0, 0, 1), (0, 1, 0)),
          facing((QX, 24.0, -3.92), (0, 0, -1), (0, 1, 0)), facing((HXC, 20.6, HZC - 3.62), (0, 0, -1), (0, 1, 0)),
          facing((HXC - 3.72, 19.0, HZC), (-1, 0, 0)), COWL.side(-22.6, -.6, 1), facing((-3.6, -22.2, COWL.extent(-22.2)[2]), (0, 0, -1), (0, 1, 0)),
          AX @ facing((8.33 * math.cos(math.radians(-190)), 8.33 * math.sin(math.radians(-190)), 6.6), (math.cos(math.radians(-190)), math.sin(math.radians(-190)), 0), (0, 0, 1)),
          AX @ facing((8.33 * math.cos(math.radians(-260)), 8.33 * math.sin(math.radians(-260)), 6.6), (math.cos(math.radians(-260)), math.sin(math.radians(-260)), 0), (0, 0, 1))):
    shield_node(bm, M, .55)
running_light(bm, AX @ facing((8.33 * math.cos(math.radians(-176)), 8.33 * math.sin(math.radians(-176)), 1.4), (-1, 0, 0), (0, 0, 1)), GREEN)
running_light(bm, COWL.side(-24.2, .9, 1), GREEN)
work_light(bm, (KX - .6, -21.6, 4.6), (-.8, .9, -.5), (KX - .6, -21.6, 2.2), lamps=lamps)
work_light(bm, (5.6, 9.9, 5.2), (.8, -.5, -.5), (5.6, 9.9, 3.7), lamps=lamps)
work_light(bm, (-.9, 16.6, 4.2), (-1, -.3, .25), (-.9, 16.6, 1.6), lamps=lamps)
finish(bm, "ShieldNodesAndLights", root)

# ---------------------------------------------------------------- docking data and collision
REST = V((8.72, YC, FLOOR + 2.30))                                    # the tug stands on its extended feet
marker("Dock_01_Rest", root, REST)
marker("Dock_01_Approach", root, REST + V((12, 0, .6)))
marker("Dock_01_Hold", root, REST + V((30, 0, 1.5)))
marker("Port_01", root, (KX, -32.7, 0))
marker("FTL_01", root, (DX, HOOPS[-1] + 2.0, DZ), (0, 1, 0), size=4)
for i, (p, d) in enumerate(mains):
    marker(f"Main_{i + 1:02d}", root, p, d, size=2)
for i, (p, d) in enumerate(rcs):
    marker(f"RCS_{i + 1:02d}", root, p, d)
collider("Trigger_01", root, ((5.3, O0 + .2, FLOOR), (15.5, O1 - .2, CEIL)))
for i, (y0, y1) in enumerate(((-31.4, -24.5), (-24.5, -12.4), (-12.4, O0))):
    colliders_around(f"Collision_HullFore_{i + 1}", root, PORT.ring(y0) + PORT.ring(y1), [h for M in LOCKS for h in lock_holes(M)] if i == 1 else ())
collider("Collision_HullAft", root, PORT.ring(O1) + PORT.ring(18.6))
collider("Collision_Cowl", root, COWL.ring(-31.2) + COWL.ring(-26) + COWL.ring(-21))
for name, pts in (
        ("Keel", ((.6, -29, -2.3), (4.4, 21, 2.8))), ("Snout", [B @ V((x, y, z)) for z, w, h in ((0, 1.9, 2.3), (1.4, 1.9, 2.3), (4.1, 1.4, 1.4)) for x in (-w, w) for y in (-h, h)]),
        ("BowTanks", ((.6, -28.0, 2.2), (4.4, -21.6, 4.3))), ("BellyTanks", ((1.1, -11.5, -5.1), (3.9, 10.5, -2.2))),
        ("Reactor", ((KX - 1.5, -.6, 2.0), (KX + 1.8, 11.6, 5.4))),
        ("Wheelhouse", [bridge_warp(V(p)) for p in corners((4.8, -22.3, 2.4), (11.4, -13.2, 5.9))]),
        ("Fairing", FAIR.ring(-13.4) + FAIR.ring(-5)),
        ("CargoLower", ((-9.0, -21, -4.4), (.3, -3.1, 0))), ("CargoUpper", ((-9.0, -21, 0), (.3, -3.1, 4.4))),
        ("Bay_Floor", ((4.7, O0, -4.35), (11.45, O1, FLOOR))), ("Bay_Wall", ((4.7, O0, FLOOR), (5.2, O1, 3.9))),
        ("Bay_Ceiling", ((4.7, O0, CEIL), (9.7, O1, 4.15))),
        ("FieldDrum", [AX @ V((8.4 * math.cos(math.pi * k / 8), 8.4 * math.sin(math.pi * k / 8), z)) for k in range(16) for z in (-3.0, 16.2)]),
        ("ThrustFrame", ((-9.0, 15.7, -2.6), (7, 17.4, 2.6))),
        ("Engine_Hauler", ((HXC - 3.8, 17.0, HZC - 3.7), (HXC + 3.8, 29.6, HZC + 3.8))),
        ("Engine_Courier", ((QX - 2.3, 17.6, -4), (QX + 2.3, 32, 4.2))),
        ("Engine_Tug", ((KX - 3.1, 13.5, 4.7), (KX + 3.1, 24.6, 7.6))), ("Tractor", ((6.0, YC - 1.8, 4), (9.0, YC + 1.8, 7.4))),
        ("CraneMast", ((KX - 1.75, CY - 2.05, 2.6), (KX + 1.75, CY + 2.05, 7.1)))):
    collider("Collision_" + name, root, pts)
collider("Collision_CraneArm", arm, [BM @ V((x, y, z)) for x in (-.8, .8) for y in (-4.2, 12.6) for z in (-.8, .8)])
collider("Collision_CraneSpreader", spreader, [S @ V(p) for p in corners((-2, -2.1, -.6), (2, 2.1, .3))])
unwrap(root)


# ---------------------------------------------------------------- clips
def sway(axis, deg, turns=1):
    out = []
    for f in range(0, LOOP + 1, 12):
        e = [0, 0, 0]
        e[axis] = math.radians(deg) * math.sin(2 * math.pi * turns * f / LOOP)
        out.append((f + 1, tuple(e)))
    return out


clip(radar, "Idle", "rotation_euler", [(1, (0, 0, 0)), (LOOP + 1, (0, 0, 4 * math.pi))], "LINEAR")
clip(arm, "Idle", "rotation_euler", sway(2, 2.4, 1), "LINEAR")
clip(spreader, "Idle", "rotation_euler", sway(0, 1.0, 3), "LINEAR")
for ob, way in zip(coils, (1, -1, 1)):
    clip(ob, "Idle", "rotation_euler", [(1, (0, 0, 0)), (LOOP + 1, (0, way * 2 * math.pi, 0))], "LINEAR")
    clip(ob, "FTL_Charge", "rotation_euler", [(1, (0, 0, 0)), (60, (0, way * .5 * math.pi, 0)), (120, (0, way * 2.5 * math.pi, 0)),
                                              (180, (0, way * 6 * math.pi, 0))])
for ob, dim, full in ftl_glow:                  # the light climbs out of the slots as the sections spin up
    clip(ob, "FTL_Charge", "scale", [(1, dim), (40, dim), (150, full), (180, full)])
for ob in glows:
    clip(ob, "Drive_Ignite", "scale", [(1, (.35, 1, .35)), (28, (1.12, 1, 1.12)), (48, (1, 1, 1))])
for ob, way in zip(panels, (-1, 1)):            # lift clear of the hull, then slide along the rails
    home = ob.location.copy()
    lift = home + V((.62, 0, .30))
    clip(ob, "BayDoor_Open", "location", [(1, home), (20, lift), (90, lift + V((0, way * 7.12, 0)))])
for n, (ob, pop, way, (inside, slide, back)) in enumerate(doors):
    home = inside.location.copy()
    clip(inside, f"Airlock_{n + 1:02d}_Inner_Open", "location", [(1, home), (10, home + back), (40, home + back + slide)])
    home = ob.location.copy()
    clip(ob, f"Airlock_{n + 1:02d}_Open", "location", [(1, home), (12, home + pop), (45, home + pop + way * (1.55 if n == 0 else -1.55))])
for ob, up in turrets:
    home = ob.location.copy()
    clip(ob, "Weapons_Deploy", "location", [(1, home), (45, home + up)])
    if ob.name == "Turret_03":                                       # its deck slopes, so it levels itself as it rises
        aim = bpy.data.objects["Muzzle_03"].matrix_local.to_3x3() @ V((0, -1, 0))
        clip(ob, "Weapons_Deploy", "rotation_euler", [(1, (0, 0, 0)), (20, (0, 0, 0)), (45, tuple(aim.rotation_difference(V((0, -1, .04))).to_euler()))])
for ob, path, move in covers:
    home = V(getattr(ob, path))
    clip(ob, "Weapons_Deploy", path, [(1, home), (30, home + move)])
scene.frame_set(1)
export("borrowed_fortune", root)

# ---------------------------------------------------------------- presentation, not exported
for ob in glows:                                # engines lit and the drum glowing for the portraits
    ob.scale = (1, 1, 1)
for ob, dim, full in ftl_glow:
    ob.scale = V(dim).lerp(V(full), .8)
cam = space(scene)
key, rim, fill = suns()
sh = offset[root]
for d, e in ((-1.0, 34), (-2.9, 16)):
    light("LockGlow", "POINT", e, (1, .82, .62), V((12.56 + d, -13.5, -.75)) + sh, shadow_soft_size=.15)
for i, (p, d) in enumerate(lamps):
    light(f"WorkLamp_{i}", "SPOT", 1300, (1, .72, .45), p + sh, d, shadow_soft_size=.15, spot_size=math.radians(95), spot_blend=.6)
for y in (YC - 4, YC + 4):
    light("BayGlow", "POINT", 230, (1, .80, .60), V((8.2, y, 2.7)) + sh, shadow_soft_size=.4)
for p, e in (((7.0, O0 - 1.2, 2.6), 60), ((7.2, O0 - 1.0, -1.0), 50), ((9.9, O0 - 1.0, 1.5), 60), ((8.1, O1 + .3, 2.4), 80)):
    light("RoomGlow", "POINT", e, (1, .80, .60), V(p) + sh, shadow_soft_size=.2)
for p, e in (((QX, 33.4, 0), 380), ((HXC, 31.4, HZC), 380), ((DX, -4.4, DZ), 300), ((DX, 17.8, DZ + 4), 240),
             ((DX - 5.4, 4.0, DZ + 7.6), 240), ((DX - 5.4, 9.2, DZ + 7.6), 240)):
    light("CyanSpill", "POINT", e, (.05, .65, 1), V(p) + sh, shadow_soft_size=1)

tug_file = os.path.join(HERE, "loose_change.glb")
tug = []
if os.path.exists(tug_file):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=tug_file)
    new = set(bpy.data.objects) - before
    tug_root = next(o for o in new if o.parent is None)
    tug_root.rotation_mode = "XYZ"
    for o in new:
        o.hide_render = o.type != "MESH" or o.name.startswith("Collision_")
        if o.type == "MESH" and not o.hide_render:
            tug.append(o)

ship_set = visible(root)
bay_set = [o for o in ship_set if o.name.startswith(("False", "HiddenBay", "Tractor", "Bay_"))]
# name, subject, view direction, active clips, frame, key and rim directions
SHOTS = (("1_hero", "ship", (-.72, .80, -.38), ("Idle",), 1, (-.30, .75, -.62), (.8, -.5, .1)),
         ("2_top", "ship", None, ("Idle",), 1, (.45, .35, -.82), (-.8, -.3, -.35)),
         ("3_side", "ship", (-1, .06, -.10), ("Idle",), 1, (-.72, .40, -.56), (.5, -.8, .1)),
         ("4_rear", "ship", (.66, -.80, -.36), ("Idle",), 1, (.80, -.22, -.55), (-.6, .75, -.1)),
         ("5_below", "ship", (.62, .74, .46), ("Weapons_Deploy",), 45, (.70, .55, .18), (-.7, -.4, .5)),
         ("7_launch", "bay", (-.80, .52, -.30), ("BayDoor_Open",), 90, (-.55, .45, -.66), (.8, -.5, .1)),
         ("7b_bay_interior", "inside", (-.42, -.86, -.30), ("BayDoor_Open",), 90, (-.55, .45, -.66), (.8, -.5, .1)),
         ("28_airlock_inside", "lock", None, ("Airlock_01_Inner_Open",), 40, (-.55, .45, -.66), (.8, -.5, .1)),
         ("alt", "ship", (.72, .80, -.30), ("Weapons_Deploy",), 45, (.62, .38, -.68), (-.8, -.5, .1)))


def stage(shot):
    name, subject, view, clips, f, k, r = shot
    play(*clips, *(("Gear_Deploy",) if subject == "inside" else ()))
    if tug:
        tug_root.location = REST + sh + (V((11, 0, .55)) if subject == "bay" else V())
    for o in tug:
        o.hide_render = subject == "ship"
    scene.frame_set(f)
    toward(key, k)
    toward(rim, r)
    toward(fill, view or (0, 0, -1))
    cam.data.lens = 60
    if subject == "lock":                                            # from the outer doorway, looking in
        room = facing((12.56, -13.5, -1.55), (1, 0, 0))
        cam.data.lens, cam.data.clip_start = 11, .03
        cam.location = room @ V((.02, .58, -.35)) + sh
        toward(cam, room.to_3x3() @ V((.03, -.42, -1.0)))
    elif subject == "inside":                                          # from the outer edge of the bay, looking forward
        cam.data.lens = 17
        cam.location = V((10.6, O1 + .6, 2.5)) + sh
        toward(cam, view)
    else:
        frame_on(cam, ship_set if subject == "ship" else bay_set + tug, view, 1.05)


stage(SHOTS[0])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "borrowed_fortune.blend"))
for shot in SHOTS:
    if wanted(shot[0]) and (shot[0] != "alt" or os.environ.get("SHOTS")):
        stage(shot)
        scene.eevee.use_raytracing = shot[1] != "inside" and not os.environ.get("DRAFT")     # traced rays through the field take minutes
        render(shot[0])
play()
scene.frame_set(1)
tally("ship", root)
