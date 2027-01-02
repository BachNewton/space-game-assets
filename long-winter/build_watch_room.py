"""Builds the watch room of the Long Winter: long_winter_bridge.glb.

    python tools/run_blender.py --shape long-winter/build_watch_room.py <out folder>

Every call comes in here. Two chairs stand at one desk: the first is as old as the ship, the second is newer. A lamp burns in the window beside them, and it has no switch. Only the desks have light;
behind them the room is dark and quiet, lined with felt. Ship_Origin lies at 0: the room is built where it stands in the ship (floor-plans/long-winter.json). Pictures: room_pictures.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room  # noqa: E402
from room import *  # noqa: E402,F403
from room import bmesh, form, math, random  # noqa: E402

OUT = os.path.abspath(form.kit.ARGS[0])
root = empty("LongWinterBridge", None)
empty("Ship_Origin", root)
BOW = lambda x, z: -56 + .8 * max(z + 1, 0) + IN                                  # noqa: E731
AFT = -37.4
sheet({"flight": (0, 0, .5, .24), "course": (.5, 0, .5, .24), "signal": (0, .24, .5, .24), "find": (.5, .24, .5, .24), "shields": (0, .48, .5, .24), "drive": (.5, .48, .5, .24), "around": (0, .72, .5, .24),
       "power": (.5, .72, .25, .12), "ship": (.75, .72, .25, .12), "keys_helm": (.5, .84, .13, .11), "keys_communications": (.63, .84, .13, .11), "keys_tactical": (.76, .84, .12, .11), "keys_engineering": (.88, .84, .12, .11)})

# ================================================================ the shell
S = Shell(hexagon(9.6), 0, BOW, AFT)
SIDES = [(a, y) for a in (30, 150) for y in (-50.2, -47.7, -45.2, -42.7, -40.2)]
ROW = (-51.55, -48.95, -46.45, -43.95, -41.45, -38.95)                         # the frames that carry the hull stand between the windows
bow_panes = lights(hexagon(9.6), .78, .95, 3.35, pane=.98, rib=.13)
DX, DW, DH = 1.8, 1.3, 2.35
hole = [(DX - DW / 2, SILL), (DX + DW / 2, SILL), (DX + DW / 2, DH), (DX - DW / 2, DH)]
bm = S.build([(a, y - .72, y + .72, 1.03, 2.32) for a, y in SIDES], [shrink(h, .03) for h in bow_panes], [hole], floor=DARKFELT)
finish(bm, "Walls", root)
S.collide(root)

bm = bmesh.new()                                                               # planks where people walk, a grating by the door for the snow
r = random.Random(4)
W = .30
for i in range(int(8.0 / W)):
    x, y = -4.0 + W * (i + .5), -38.75
    while y > -53.0:
        l = min(r.uniform(1.8, 3.4), y + 53.0)
        if l > .3:
            fs = len(bm.faces)
            rbox(bm, (x, y - l / 2, 0), (W - .006, l - .006, layers.step(3)), WORNWOOD, soft=0)
            bm.faces.ensure_lookup_table()
            tint(bm.faces[fs:], r.uniform(.72, 1.0) * (1.25 if abs(x - 1.5) < .5 and y > -45 or abs(x) < .6 and y < -43 else 1), bm)
        y -= l
finish(bm, "Floor", root)
bm = bmesh.new()
rbox(bm, (DX, -38.08, 0), (1.9, 1.2, .012), RUBBER, soft=0)
for i in range(21):
    rbox(bm, (DX - .88 + i * .088, -38.08, .012), (.012, 1.16, .018), BARE, soft=0)
for y in (-38.62, -38.08, -37.54):
    rbox(bm, (DX, y, .012), (1.86, .02, .016), FRAME, soft=0)
finish(bm, "Snow_Grate", root)

AW = lambda x, z, off=0: Matrix.Translation((x, AFT - off, z)) @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))       # noqa: E731
bm = bmesh.new()                                                               # frames, boards, felt
TOP = S.i[1][1] if S.i[1][1] > 3 else max(z for _, z in S.i)
for y in ROW:
    for a in (30, 150):
        st = S.steep(a)
        m = S.on(a, y, TOP / 2)
        rbox(bm, (0, 0, -.02), (.26, TOP * st + .06, .15), SLATE_IN, m=m, soft=.025)
        rbox(bm, (0, 0, .12), (.13, TOP * st - .1, .03), TIDY, m=m, soft=.01)
        for z in (.35, 1.0, 2.5, 3.4):
            for s in (-1, 1):
                lathe(bm, S.on(a, y + s * .095, z, .13), [(0, .014), (.008, .012)], [BARE], (None, BARE), 8)
    rbox(bm, (0, y, TOP - .15), (S.half(TOP - .1) * 2, .26, .17), SLATE_IN, soft=.025)
bays = [(p + .13, q - .13) for p, q in zip(ROW, ROW[1:])] + [(ROW[-1] + .13, AFT)]
for a in (30, 150):
    st = S.steep(a)
    for y0, y1 in bays:
        mid, w = (y0 + y1) / 2, y1 - y0
        win = y0 < -39
        for i in range(5 if win else 0):                                       # boards below the window
            rbox(bm, (0, 0, 0), (w - .01, .165 * st, .022), TIDY, m=S.on(a, mid, .12 + i * .18), soft=.006)
        rows = [(2.50, 2.98), (3.02, 3.50), (3.54, 4.0)] if win else [(.1, .62), (.66, 1.18), (1.22, 1.74), (1.78, 2.30), (2.34, 2.86), (2.9, 3.42), (3.46, 4.0)]
        for z0, z1 in rows:                                                    # felt that swallows every sound but the calls
            n = max(1, round(w / .62))
            for i in range(n):
                dome(bm, S.on(a, y0 + w * (i + .5) / n, (z0 + z1) / 2, -.005), w / n - .015, (z1 - z0) * st - .012, .055, BAFFLE, .35, i + int(z0 * 10), 8, .002, .0)
        if win:
            edge_frame(bm, S.on(a, mid, (1.03 + 2.32) / 2), 1.44, 1.29 * st, TIDY, .065, .055)
            x = S.half(1.0)
            s = 1 if a == 30 else -1
            rbox(bm, (s * (x - .03), mid, .945), (.30, w - .02, .035), POLISHED, soft=.012)
for x0, x1, rows in ((-3.0, DX - DW / 2 - .16, 3), (DX + DW / 2 + .16, 3.2, 3)):        # the wall behind
    n = max(1, round((x1 - x0) / .62))
    for z0, z1 in ((2.5, 2.98), (3.02, 3.5), (3.54, 4.0)):
        for i in range(n):
            w = (x1 - x0) / n
            x = x0 + w * (i + .5)
            if abs(x) + w / 2 < S.half(z1):
                dome(bm, AW(x, (z0 + z1) / 2, -.005), w - .015, z1 - z0 - .012, .055, BAFFLE, .35, i, 8, .002, .0)
for i in range(13):
    z = .10 + i * .185
    for x0, x1 in ((-min(S.half(z), 4.0) + .02, DX - DW / 2 - .15), (DX + DW / 2 + .15, min(S.half(z + .17), 4.0) - .02)):
        rbox(bm, (0, 0, 0), (x1 - x0, .17, .022), TIDY, m=AW((x0 + x1) / 2, z + .085), soft=.006)
for s in (-1, 1):
    rbox(bm, (0, 0, 0), (.13, DH + .14, .05), WOOD, m=AW(DX + s * (DW / 2 + .065), (DH + .14) / 2), soft=.015)
rbox(bm, (0, 0, 0), (DW, .14, .05), WOOD, m=AW(DX, DH + .07), soft=.015)
for h in bow_panes:                                                            # a deep slate frame round each pane ahead
    q = shrink(h, .03)
    f = [V((x, BOW(x, z), z)) for x, z in q]
    g = [V((x, BOW(x, z), z)) for x, z in shrink(h, -.045)]
    n = V((0, 1, -.8)).normalized()
    for k in range(len(q)):
        a, b = k, (k + 1) % len(q)
        for quad, mat in (((f[a] + n * .05, f[b] + n * .05, g[b] + n * .05, g[a] + n * .05), SLATE_IN), ((g[a] + n * .05, g[b] + n * .05, g[b] - n * .01, g[a] - n * .01), SLATE_IN), ((f[b] + n * .05, f[a] + n * .05, f[a] - n * .02, f[b] - n * .02), FRAME)):
            fc = bm.faces.new([bm.verts.new(p) for p in quad])
            fc.material_index = mat
            fc.normal_update()
            c = sum(f, V()) / len(f)
            want = n if mat == SLATE_IN and quad[2] in (g[a] + n * .05, g[b] + n * .05) and quad[0] == f[a] + n * .05 else ((fc.calc_center_median() - c) if quad[0] != f[b] + n * .05 else (c - fc.calc_center_median()))
            if fc.normal.dot(want) < 0:
                fc.normal_flip()
for z0, z1 in ((3.44, 3.78), (3.82, 4.10)):                                    # felt over the windows ahead
    w = S.half(z1) * 2 - .3
    for i in range(8):
        z = (z0 + z1) / 2
        dome(bm, Matrix.Translation((-w / 2 + w * (i + .5) / 8, BOW(0, z) - .005, z)) @ Matrix.Rotation(math.radians(180), 4, "Z") @ Matrix.Rotation(math.radians(90 - math.degrees(math.atan(.8))) * 1, 4, "X"), w / 8 - .015, (z1 - z0) * 1.28 - .012, .055, BAFFLE, .35, i, 8, .002, .0)
finish(bm, "Frames", root)

bm = bmesh.new()                                                               # pipes and trays under the roof
for x, rr, mat in ((1.55, .10, TIDY), (1.27, .055, SLATE_IN), (-1.55, .10, CORAL), (-1.27, .055, SLATE_IN)):
    tube(bm, (x, -52.0, TOP - .36), (x, AFT, TOP - .36), rr, mat, 16)
    for y in ROW[1:]:
        lathe(bm, Matrix.Translation((x, y - .05, TOP - .36)) @ Matrix.Rotation(math.radians(-90), 4, "X"), [(0, rr + .005), (0, rr + .016), (.10, rr + .016), (.10, rr + .005)], [BARE] * 3, n=16)
        rbox(bm, (x, y, TOP - .36 + rr), (.03, .03, .26 - rr), FRAME, soft=0)
rbox(bm, (0, -45.3, TOP - .30), (.34, 13.0, .05), FRAME, soft=.01)
for i in range(5):
    tube(bm, (-.12 + i * .06, -51.7, TOP - .235), (-.12 + i * .06, -38.9, TOP - .235), .018, (RUBBER, CORD, RUBBER, SLATE_IN, RUBBER)[i], 7)
finish(bm, "Ceiling_Pipes", root)

bm = bmesh.new()                                                               # cord rails at two heights, for tall people, for children and for whoever sits in a chair with wheels
for s in (-1, 1):
    x0, x1 = s * (S.half(.9) - .24), s * (S.half(.58) - .18)
    for y0, y1 in ((-41.3, -38.0),) if s > 0 else ((-39.4, -38.0),):
        rail(bm, [(x0, y0, .88), (x0, y1, .88)], .021, out=(-s, 0, 0))
        rail(bm, [(x1, y0, .56), (x1, y1, .56)], .017, out=(-s, 0, 0))
for x0, x1 in ((2.72, 3.55),):
    rail(bm, [(x0, AFT - .08, .88), (x1, AFT - .08, .88)], .021, out=(0, -1, 0))
    rail(bm, [(x0, AFT - .08, .56), (x1, AFT - .08, .56)], .017, out=(0, -1, 0))
finish(bm, "Cord_Rails", root)

# ================================================================ the desk of the watch: two places, side by side
DZ = layers.step(3)
LIT = []
for name, x, panes, k, seed_ in (("Communications", -.84, [("signal", .78), ("around", .52)], "keys_communications", 1), ("Command", .84, [("find", .78), ("ship", .46)], "keys_tactical", 2)):
    m, l = station(name, root, x, -46.9, 0, 1.68, DZ, panes, k, .92, seed_, lamp=False, tilt=40, high=.34)
bm = bmesh.new()
DT = DZ + .745
rbox(bm, (0, -46.0 - .48, DT - .046), (3.30, .05, .046), POLISHED, soft=.018)
RX, RY = 0, -46.86                                                             # the recorder: one large key, two reels, and the voice that comes out of it
rbox(bm, (RX, RY, DT), (.30, .36, .12), SLATE_IN, soft=.018)
for s in (-1, 1):
    lathe(bm, Matrix.Translation((RX + s * .07, RY - .06, DT + .12)), [(0, .060), (.006, .060), (.008, .056), (.020, .056), (.022, .060), (.027, .060), (.029, .012), (.045, .010)], [BARE, BARE, INK, INK, BARE, BARE, BARE], (None, BARE), 24)
rbox(bm, (RX, RY + .095, DT + .12), (.15, .10, .024), CORAL, soft=.010)
tint([f for f in bm.faces if f.material_index == CORAL], 1, bm)
for i in range(5):
    rbox(bm, (RX - .10 + i * .05, RY + .183, DT + .03), (.012, .008, .06), RUBBER, soft=0)
LOG = Matrix.Translation((-1.12, -46.60, DT)) @ Matrix.Rotation(math.pi + .07, 4, "Z")
book(bm, LOG, .21, .29, .034, open_=True, seed=3)                              # the paper log, which the watch trusts more than the recorder
pipe_run(bm, [LOG @ V((.11, -.03, .035)), LOG @ V((.19, .09, .030))], .0045, CORAL, 7)
for i, (x, y, t) in enumerate(((-1.47, -46.85, 5), (-1.47, -46.85, -4), (-1.46, -46.86, 2))):
    book(bm, Matrix.Translation((x, y, DT + i * .036)) @ Matrix.Rotation(math.radians(t), 4, "Z"), .19, .27, .034, (SLATE_IN, LEATHER, WOOL)[i])
mug(bm, (-.50, -46.50, DT), CREAM, 20)
mug(bm, (.42, -46.56, DT), CORAL, -35)
mug(bm, (1.43, -46.62, DT), ENAMEL, 60, False)
paper(bm, Matrix.Translation((1.16, -46.60, DT)) @ Matrix.Rotation(math.pi - .12, 4, "Z"), .20, .27, 5, 4)
paper(bm, Matrix.Translation((.72, -46.52, DT)) @ Matrix.Rotation(math.pi + .3, 4, "Z"), .11, .15, 6, 7)
for i, (c, a) in enumerate(((CORAL, .5), (INK, -.3), (OCHRE, 1.2))):            # a jar with pencils
    pipe_run(bm, [(1.50, -46.95, DT + .01), (1.50 + .035 * math.cos(a * 4), -46.95 + .035 * math.sin(a * 4), DT + .175)], .0042, c, 6)
lathe(bm, Matrix.Translation((1.50, -46.95, DT)), [(0, .036), (.10, .040), (.10, .034), (.01, .032)], [STONE] * 3, (None, None), 16)
folded(bm, Matrix.Translation((-1.45, -46.56, DT)) @ Matrix.Rotation(1.3, 4, "Z"), .17, .12, .03, BLUEWOOL, 2, 8)       # fingerless gloves
for s in (-1, 1):                                                              # head sets on their hooks, where a hand finds them in the dark
    x = s * 1.70
    rbox(bm, (x, -46.70, DT - .10), (.03, .05, .04), FRAME, soft=.006)
    pipe_run(bm, [(x + s * .03, -46.70 + .085 * math.cos(a), DT - .17 + .10 * math.sin(a)) for a in np.linspace(-.3, math.pi + .3, 11)], .008, BARE, 7)
    for e in (-1, 1):
        dome(bm, Matrix.Translation((x + s * .03, -46.70 + e * .085, DT - .21)) @ Matrix.Rotation(math.radians(-90 * e), 4, "X"), .075, .075, .035, LEATHER, .6, 2, 8, 0)
    pipe_run(bm, [(x + s * .03, -46.62, DT - .24), (x + s * .05, -46.66, DT - .48), (x + s * .03, -46.80, DT - .40), (x - s * .01, -46.95, DT - .16)], .005, CORD, 6)
finish(bm, "Watch_Things", root)
bm = bmesh.new()                                                               # two shades hang low over the desk
for x in (-.84, .84):
    m = Matrix.Translation((x, -46.72, 2.02))
    tube(bm, (x, -46.72, 2.22), (x, -46.72, TOP - .28), .009, CORD, 6)
    lathe(bm, m, [(0, .235), (.025, .232), (.14, .10), (.20, .038), (.26, .030)], [SLATE_IN] * 4, (None, SLATE_IN), 32)
    lathe(bm, m, [(.002, .226), (.13, .094), (.135, .04)], [ENAMEL, ENAMEL], n=32)
    lathe(bm, m, [(.012, .012), (.016, .05), (.05, .064), (.09, .05), (.13, .03)], [LAMP] * 4, (LAMP, None), 18)
finish(bm, "Watch_Shades", root)

c1 = chair("Chair_01", root, -.84, -46.02, 6, DZ, old=True)
c2 = chair("Chair_02", root, .84, -46.05, -5, DZ)
seat(1, c1), seat(2, c2)

# ================================================================ the other places
m, l = station("Helm", root, 0, -51.55, 0, 2.05, DZ, [("course", .56), ("flight", .78), ("power", .46)], "keys_helm", .78, 4, 2, tilt=44, high=.32)
LIT.append(("Helm", l))
c = chair("Chair_03", root, 0, -50.72, 0, DZ, cloth=FELT)
seat(3, c)
bm = bmesh.new()                                                               # the yoke: a bar for two mittens
p = m @ V((.0, .20, .745))
pipe_run(bm, [p + V((0, 0, .0)), p + V((0, .02, .10)), p + V((0, .05, .15))], .020, BARE, 10)
pipe_run(bm, [p + V((-.21, .03, .22)), p + V((-.19, .05, .15)), p + V((.19, .05, .15)), p + V((.21, .03, .22))], .016, CORD, 10)
finish(bm, "Helm_Yoke", root)
for n, (name, s, y, panes, k, lv) in enumerate((("Tactical", 1, -48.55, [("shields", .68), ("ship", .46)], "keys_tactical", 1), ("Operations", -1, -48.95, [("around", .68), ("power", .46)], "keys_helm", 2),
                                                ("Engineering", 1, -43.6, [("drive", .68), ("power", .46)], "keys_engineering", 2), ("Sciences", -1, -42.75, [("around", .68), ("find", .46)], "keys_communications", 0))):
    m, l = station(name, root, s * 3.50, y, 90 * s, 1.55, DZ, panes, k, .74, 5 + n, lv)
    LIT.append((name, l))
    c = chair(f"Chair_{n + 4:02d}", root, s * 2.66, y, 90 * s + (12, -30, 8, 34)[n], DZ, cloth=(BLUEWOOL, FELT, FELT, BLUEWOOL)[n], high=(.49, .49, .49, .41)[n])
    seat(n + 4, c, .50 if n < 3 else .42)
    bm = bmesh.new()                                                           # what its keeper has put there
    at = lambda u, v: m @ V((u, v, .745))                                      # noqa: E731,B023
    mug(bm, at(-.62, .10), (ENAMEL, CREAM, CORAL, STONE)[n], 30 * n)
    if n == 0:
        pipe_run(bm, [at(.45, .24), at(.52, .18), at(.58, .24), at(.52, .29), at(.46, .25)], .012, OCHRE, 8)            # knitting that waits
        dome(bm, Matrix.Translation(at(.62, .12)), .10, .10, .09, OCHRE, .9, 5, 10, .004)
        for q in (-1, 1):
            pipe_run(bm, [at(.48, .2), at(.66, .24 + q * .03)], .0035, BARE, 6)
    elif n == 1:
        paper(bm, Matrix.Translation(at(.48, .20)) @ Matrix.Rotation(-1.4, 4, "Z"), .18, .25, 9, 3)
    elif n == 2:
        rbox(bm, at(.5, .22), (.16, .10, .05), SLATE_IN, 70, .01)
        pipe_run(bm, [at(.42, .10), at(.58, .13)], .009, BARE, 8)
        lathe(bm, pointing(at(.58, .13), (1, .2, 0)), [(0, .018), (.02, .018)], [BARE], (BARE, BARE), 6)
    else:                                                                       # a low chair, and a slate to write on for somebody without a voice
        rbox(bm, at(.50, .22), (.30, .21, .012), WOOD, 80, .004)
        rbox(bm, at(.50, .22) + V((0, 0, .012)), (.26, .17, layers.step()), INK, 80, 0)
    finish(bm, f"{name}_Things", root)

# ================================================================ the chart chest: drawers full of paper, for when the panes go dark
bm = bmesh.new()
CX, CY = .15, -42.35
rbox(bm, (CX, CY, 0), (.92, 1.72, .10), FRAME, soft=.01)
rbox(bm, (CX, CY, .10), (1.00, 1.80, .76), SLATE_IN, soft=.015)
for s in (-1, 1):
    for i in range(5):
        for d in (-1, 1):
            z = .15 + i * .138
            rbox(bm, (CX + s * .50, CY + d * .44, z), (.022, .84, .124), TIDY if (i, d, s) != (2, 1, 1) else WORNWOOD, soft=.005)
            pipe_run(bm, [(CX + s * .51, CY + d * .44 - .07, z + .065), (CX + s * .545, CY + d * .44 - .06, z + .065), (CX + s * .545, CY + d * .44 + .06, z + .065), (CX + s * .51, CY + d * .44 + .07, z + .065)], .006, BARE, 6)
rbox(bm, (CX, CY, .86), (1.10, 1.92, .045), POLISHED, soft=.018)
CT = .905
paper(bm, Matrix.Translation((CX - .04, CY + .18, CT)) @ Matrix.Rotation(.05, 4, "Z"), .78, 1.02, 11, 2, lines=False)
q = Matrix.Translation((CX - .04, CY + .18, CT + layers.step(3))) @ Matrix.Rotation(.05, 4, "Z")
rr = random.Random(12)
for i in range(6):                                                             # a hand-drawn chart: the routes of thirty years, one of them in red
    a = [V((rr.uniform(-.33, .33), -.44 + j * .176, 0)) for j in range(6)]
    for u, v in zip(a, a[1:]):
        d = v - u
        rbox(bm, (0, 0, 0), (.0035 if i else .006, d.length, layers.step(1)), INK if i else CORAL, m=q @ Matrix.Translation((u + v) / 2) @ Matrix.Rotation(math.atan2(-d.x, d.y), 4, "Z"), soft=0)
for i in range(30):
    lathe(bm, q @ Matrix.Translation((rr.uniform(-.34, .34), rr.uniform(-.46, .46), 0)), [(0, rr.uniform(.003, .009)), (layers.step(2), .002)], [INK], (None, INK), 7)
for x, y in ((-.38, .62), (.33, .60), (-.36, -.24), (.34, -.28)):               # stones hold its corners
    dome(bm, Matrix.Translation((CX + x, CY + y, CT + layers.step(3))), .075, .06, .032, STONE, .9, int(y * 50) + 60, 8, .002)
for i, (a, l) in enumerate(((.1, .8), (.14, .7), (.03, .86))):                  # rolled charts
    tube(bm, (CX - .32, CY - .60 - i * .065, CT + .03), (CX - .32 + l, CY - .60 - i * .065 + a * .2, CT + .03), .029, PAPER, 14)
    lathe(bm, pointing((CX + .02, CY - .60 - i * .065 + .015, CT + .03), (1, 0, 0)), [(0, .0305), (.02, .0305)], [CORD], n=14)
lathe(bm, Matrix.Translation((CX + .36, CY + .05, CT)), [(0, .055), (.012, .055), (.016, .042), (.016, 0.001)], [BARE, BARE, GLASS], (None, None), 24)
finish(bm, "Chart_Chest", root)
solid("Collision_Chart_Chest", root, (CX, CY, .46), (1.1, 1.92, .92))

# ================================================================ the lamp in the window. It has no switch
bm = bmesh.new()
LX, LY, LZ = -(S.half(1.0) - .10), -45.2, .98
lathe(bm, Matrix.Translation((LX, LY, LZ)), [(0, .082), (.008, .085), (.030, .080), (.036, .060), (.058, .052), (.066, .060), (.072, .060)], [BARE] * 6, (None, BARE), 28)
for k in range(5):
    a = math.tau * k / 5
    pipe_run(bm, [(LX + .058 * math.cos(a), LY + .058 * math.sin(a), LZ + .07), (LX + .070 * math.cos(a), LY + .070 * math.sin(a), LZ + .14), (LX + .056 * math.cos(a), LY + .056 * math.sin(a), LZ + .225)], .0035, BARE, 6)
lathe(bm, Matrix.Translation((LX, LY, LZ)), [(.22, .070), (.228, .074), (.262, .030), (.28, .012), (.30, .014)], [BARE] * 4, (BARE, BARE), 24)
pipe_run(bm, [(LX, LY + .03 * math.cos(a), LZ + .325 + .03 * math.sin(a)) for a in np.linspace(0, math.tau, 13)], .0035, BARE, 6)
lathe(bm, Matrix.Translation((LX, LY, LZ)), [(.072, .018), (.085, .030), (.125, .036), (.165, .022), (.20, .004)], [LAMP] * 4, (LAMP, LAMP), 18)
finish(bm, "Window_Lamp", root)
bm = bmesh.new()                                                               # beside it: what people leave for somebody who is out there
dome(bm, Matrix.Translation((LX + .02, LY + .36, LZ)), .09, .07, .045, STONE, .9, 77, 8, .002)
dome(bm, Matrix.Translation((LX + .01, LY + .47, LZ)), .06, .05, .030, TIDY, .9, 78, 8, .002)
folded(bm, Matrix.Translation((LX + .01, LY - .42, LZ)) @ Matrix.Rotation(math.radians(90), 4, "Z"), .24, .17, .055, WOOL, 2, 30)
finish(bm, "Sill_Things", root)
for i, (x, y, what) in enumerate(((S.half(1.0) - .13, -47.95, "basil_a_fresh"), (S.half(1.0) - .13, -40.45, "basil_b_fresh"), (-(S.half(1.0) - .13), -40.75, "chard_young_fresh"))):       # for the soup, and for the light they stand in
    potted(root, i + 1, (x, y, .98), what, turn=70 * i)

# ================================================================ the warm corner: for whoever comes off watch
bm = bmesh.new()
SX, SY = -2.35, -38.85
rbox(bm, (SX, SY, 0), (1.25, 1.15, .05), STONE, soft=.012)
m = Matrix.Translation((SX, SY, .05)) @ Matrix.Rotation(math.radians(30), 4, "Z")
lathe(bm, m, [(0, .34), (.03, .36), (.12, .36), (.14, .33), (.20, .32), (.82, .30), (.86, .33), (.92, .34), (.95, .32), (.97, .10)], [FRAME, FRAME, FRAME, SLATE_IN, SLATE_IN, SLATE_IN, FRAME, FRAME, FRAME], (None, FRAME), 6)
lathe(bm, m, [(.97, .085), (1.02, .075), (TOP - .1, .075)], [FRAME] * 2, n=18)
for z in (1.5, 2.3, 3.1):
    lathe(bm, m, [(z, .078), (z, .086), (z + .05, .086), (z + .05, .078)], [BARE] * 3, n=18)
f = Matrix.Translation((SX, SY - .28, .33))                                    # the door of the stove, with a mica pane
rbox(bm, (0, 0, 0), (.27, .05, .34), FRAME, m=f, soft=.012)
rbox(bm, (0, -.018, .07), (.18, .03, .18), EMBER, m=f, soft=.008)
for i in range(3):
    rbox(bm, (-.045 + i * .045, -.034, .07), (.010, .012, .18), FRAME, m=f, soft=.003)
pipe_run(bm, [f @ V((.11, -.03, .20)), f @ V((.11, -.075, .19)), f @ V((.11, -.075, .09)), f @ V((.11, -.03, .08))], .008, BARE, 7)
kettle(bm, (SX - .08, SY + .02, 1.02), 1.05, SLATE_IN, 200)
mug(bm, (SX + .15, SY - .10, 1.02), ENAMEL, 10, False)
for k in range(4):                                                             # split wood, for the smell more than for the heat
    for q in range(4 - k % 2):
        tube(bm, (SX - .62 - .0 * q, SY - .34 + q * .15 + (k % 2) * .07, .07 + k * .12), (SX - .98, SY - .34 + q * .15 + (k % 2) * .07, .075 + k * .12), .062, (WORNWOOD, WOOD, WORNWOOD, NEWWOOD)[(k + q) % 4], 9)
finish(bm, "Stove", root)
solid("Collision_Stove", root, (SX, SY, .55), (.78, .78, 1.1))
solid("Collision_Stove_Wood", root, (SX - .80, SY - .1, .28), (.45, .75, .55))

bm = bmesh.new()
BX, BY = -3.62, -40.55                                                         # a bench long enough to lie on, with a step for short legs
rbox(bm, (BX, BY, .40), (.56, 1.95, .05), POLISHED, soft=.018)
for s in (-1, 1):
    rbox(bm, (BX, BY + s * .85, 0), (.46, .06, .40), SLATE_IN, soft=.012)
pipe_run(bm, [(BX + .22, BY - .84, .13), (BX + .22, BY + .84, .13)], .018, BARE, 10)
dome(bm, Matrix.Translation((BX, BY, .45)), .54, 1.90, .07, FELT, .35, 41, 14, .004)
folded(bm, Matrix.Translation((BX - .01, BY + .68, .52)) @ Matrix.Rotation(math.radians(90), 4, "Z"), .44, .36, .12, CREAM, 3, 42, WOOL)
folded(bm, Matrix.Translation((BX - .02, BY + .66, .64)) @ Matrix.Rotation(math.radians(86), 4, "Z"), .42, .34, .07, BLUEWOOL, 2, 43)
dome(bm, Matrix.Translation((BX - .05, BY - .70, .51)), .40, .30, .13, LINEN, .8, 44, 12, .006)
boots(bm, Matrix.Translation((BX + .05, BY - .45, 0)) @ Matrix.Rotation(math.radians(80), 4, "Z"), LEATHER, 1.1, 1)
boots(bm, Matrix.Translation((BX + .05, BY + .05, 0)) @ Matrix.Rotation(math.radians(95), 4, "Z"), BLUEWOOL, .95, 2)
finish(bm, "Bench", root)
solid("Collision_Bench", root, (BX, BY, .25), (.56, 1.95, .5))

bm = bmesh.new()                                                               # two rows of hooks by the door: one for the Hallin, one that everybody else can reach
for z, x0, n in ((1.78, -1.20, 6), (1.20, -1.02, 5)):
    rbox(bm, (0, 0, 0), (2.15, .11, .03), POLISHED, m=AW(-.12, z, .018), soft=.01)
    for i in range(n):
        hook(bm, AW(x0 + i * (.43 if n == 6 else .45), z, .048))
coats = ((-1.20, 1.78, .50, 1.05, BLUEWOOL, 1, True), (-.77, 1.78, .50, 1.10, LEATHER, 2, True), (.52, 1.78, .48, .98, SAFETY, 3, True))
for x, z, w, l, mat, sd, hd in coats:
    hanging(bm, (x, AFT - .12, z + .01), w, l, mat, sd, hood=hd, lining=CREAM)
for x, z, w, l, mat, sd in ((-.12, 1.20, .36, .68, OCHRE, 4), (.33, 1.20, .42, .74, FELT, 5)):      # coats for shorter people, and for thinner skins, on the lower row
    hanging(bm, (x, AFT - .12, z + .01), w, l, mat, sd, lining=CREAM)
coil(bm, AW(.95, 1.78, .05), .13, .010, 6)
rbox(bm, (-.12, AFT - .24, .14), (2.1, .30, .025), WOOD, soft=.006)             # boots dry on a rack under them
for s in (-1, 1):
    rbox(bm, (-.12 + s * .98, AFT - .24, 0), (.04, .28, .14), FRAME, soft=.006)
for i, (x, mat, k) in enumerate(((-.98, LEATHER, 1.1), (-.66, RUBBER, 1.15), (-.20, OCHRE, .80), (.10, LEATHER, .9), (.62, BLUEWOOL, 1.05))):
    boots(bm, Matrix.Translation((x, AFT - .25, .165)), mat, k, 10 + i)
wall_light(bm, AW(-.12, 2.12, .03), .5)                                         # one short light over the coats, and one over the door
finish(bm, "Hooks", root)
bm = bmesh.new()
wall_light(bm, AW(DX, DH + .24, .03), .4)
finish(bm, "Door_Light", root)
solid("Collision_Hooks", root, (-.12, AFT - .18, .9), (2.2, .36, 1.8))

bm = bmesh.new()                                                               # the board beside the door: who sits when, calls of this month, a drawing
rbox(bm, (0, 0, 0), (.74, .86, .03), WOOD, m=AW(3.05, 1.60, .022), soft=.01)
rbox(bm, (0, 0, .018), (.68, .80, .014), FELT, m=AW(3.05, 1.60, .022), soft=.004)
for i, (x, z, w, h) in enumerate(((-.19, .20, .21, .29), (.07, .24, .17, .22), (.24, .20, .11, .15), (-.20, -.15, .20, .27), (.22, -.06, .14, .19))):
    paper(bm, AW(3.05 + x, 1.60 + z, .055), w, h, 20 + i)
    lathe(bm, AW(3.05 + x, 1.60 + z + h / 2 - .02, .057), [(0, .006), (.010, .008), (.014, .004)], [CORAL] * 2, (None, CORAL), 8)
finish(bm, "Board", root)
bm = bmesh.new()                                                               # the cabinet for an emergency: breathing masks, a hand lamp, a rescue line
m = S.on(30, -38.25, .0)
for z0, h, mat in ((1.12, .95, SAFETY),):
    q = S.on(30, -38.20, 1.62, .0)
    rbox(bm, (0, 0, .03), (.62, h, .20), mat, m=q, soft=.02)
    rbox(bm, (0, 0, .225), (.54, h - .08, .014), TIDY, m=q, soft=.006)
    rbox(bm, (0, .30, .236), (.30, .05, .02), EMERGENCY, m=q, soft=.006)
    pipe_run(bm, [q @ V((.20, -.08, .23)), q @ V((.20, -.08, .275)), q @ V((.20, .08, .275)), q @ V((.20, .08, .23))], .009, CORAL, 7)
finish(bm, "Emergency_Cabinet", root)

bm = bmesh.new()                                                               # faint lines along the way, for the dark
for s in (-1, 1):
    rbox(bm, (DX + s * (DW / 2 + .012), AFT - .052, .25), (.012, .006, .35), LINE, soft=0)
for y in ROW:
    for s in (-1, 1):
        q = S.on(30 if s > 0 else 150, y, .16, .15)
        rbox(bm, (0, 0, 0), (.14, .018, .006), LINE, m=q, soft=0)
finish(bm, "Way_Lights", root)

# ================================================================ shutters: five blades that lie below the windows ahead and rise over them
d = V((0, .8, 1)).normalized()
n = V((0, 1, -.8)).normalized()
LOW, HIGH, N = .93, 3.40, 5
bm = bmesh.new()
rbox(bm, (0, BOW(0, .55) + .26, .05), (8.2, .10, .84), SLATE_IN, soft=.02)
finish(bm, "Shutter_Box", root)
h = (HIGH - LOW) / N
for i in range(N):
    z0, z1 = LOW + i * h - .02, LOW + (i + 1) * h + .03
    a, b = S.half(z0) - .12, S.half(z1) - .12
    hold = empty(f"Shutter_{i + 1:02d}", root)
    bm = bmesh.new()
    off = .075 + .022 * (N - i)
    P = lambda x, z, e: V((x, BOW(0, z), z)) + n * e                            # noqa: E731
    loft(bm, [[P(-a, z0, e), P(a, z0, e), P(b, z1, e), P(-b, z1, e)] for e in (off, off + .014)], [GREY], (GREY, GREY))
    for k in range(9):
        x = -a + .3 + (2 * a - .6) * k / 8
        loft(bm, [[P(x * (1 if j < 2 else b / a) + q, z, e) for j, (q, z) in enumerate(((-.03, z0 + .06), (.03, z0 + .06), (.03, z1 - .06), (-.03, z1 - .06)))] for e in (off + .013, off + .020)], [SLATE_IN], (None, SLATE_IN))
    finish(bm, f"Shutter_{i + 1:02d}_Blade", hold)
    drop = -d * ((i + 1) * h * math.hypot(1, .8) + .02)
    hold.location = drop
    animate(hold, "Shutters_Close", "location", [(1, tuple(drop)), (8 + 4 * (N - i), tuple(drop)), (60, (0, 0, 0))])

# ================================================================ the door, and the clips
F = Matrix.Translation((DX, AFT + .075, 0))
door("Door_01", root, F, DW, DH)
for i in range(1, 8):
    ob = bpy.data.objects[f"Chair_{i:02d}"]
    a = ob.rotation_euler.z
    animate(ob, f"Seat_{i:02d}_Turn", "rotation_euler", [(1, (0, 0, a)), (30, (0, 0, a + math.radians(75 if ob.location.x <= 0 else -75)))])
empty("Entry_01", root, (DX, AFT - .8, 0), 0)
empty("Stand_01", root, (-1.9, -45.6, 0), 30)                                  # beside the first chair, where the lamp is in view
empty("Stand_02", root, (CX, CY + 1.45, 0), 0)
empty("Stand_03", root, (SX + .2, SY - 1.0, 0), 180)
solid("Trigger_01", root, (0, -46.2, 1.1), (4.2, 2.6, 2.2))


def lit(lamps):
    warm = (1, .74, .48)
    lamps.add("Desk", room_lamps.glowing("Watch_Shades", "Lamp"), 60, color=(1, .80, .58), shape="disc", toward=V((0, .08, -1)), cone=105, sizes=(.14, .14), power_loss="dim", lift=.06)
    for name, (at, way) in LIT:
        lamps.add("Place", room_lamps.glowing(f"Console_{name}", "Lamp")[:1], 26, color=(1, .80, .58), shape="disc", toward=way, cone=100, sizes=(.09, .09), alert="same", power_loss="off")
    lamps.add("Window", room_lamps.glowing("Window_Lamp", "Lamp")[:1], 16, color=(1, .66, .34), shape="point", power_loss="same")
    lamps.add("Stove", room_lamps.glowing("Stove", "Fire")[:1], 48, color=(1, .46, .19), shape="panel", toward=V((.1, -1, -.15)), power_loss="same")
    for k in ("Helm", "Communications", "Command", "Tactical", "Operations", "Engineering", "Sciences"):
        sc_ = room_lamps.joined([q for o in root.children if o.name.startswith(f"Screen_{k}_") for q in room_lamps.glowing(o.name, "Displays")])
        ob = bpy.data.objects[f"Console_{k}"]
        lamps.add("Screens", sc_, 2.6, surface=f"Screen_{k}_*/Displays", color=(.62, .78, 1), shape="panel", power_loss="dim", sizes=(.25, .9))
    for k in ("Hooks", "Door_Light"):
        lamps.add("Wall", room_lamps.glowing(k, "Lamp")[:1], 14, color=(1, .74, .48), shape="strip", toward=V((0, -.55, -1)), alert="dim", power_loss="off")
    lamps.add("Way", room_lamps.joined(room_lamps.glowing("Way_Lights", "Signal light")[:2]), 1.2, color=(1, .55, .28), power_loss="same", alert="red", sizes=(.03, 1.2), toward=V((0, -1, -.2)))
    lamps.add("Emergency", room_lamps.glowing("Emergency_Cabinet", "Emergency light")[:1], 60, color=(.70, .84, 1), normal="off", alert="off", power_loss="on")


close(root, {f"Console_{k}": k for k in ("Helm", "Communications", "Command", "Tactical", "Operations", "Engineering", "Sciences")}, lit, also=[(DX, AFT + .9, 1.3)])
write(os.path.join(OUT, "long_winter_bridge.glb"), root)
