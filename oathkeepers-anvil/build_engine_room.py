"""Builds the engine room of Oathkeeper's Anvil: a hall under the drive, and the shaft that rises from it into the drive's core.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_engine_room.py
      optional, after `--`: --only 62_engine_room, --out DIR, --draft

Writes oathkeepers_anvil_engine_room.glb and renders 62 and 63. Origin at the middle of the hall floor, forward is -Y, metres.
That point is (0, 12.7, 3.8) in the ship's own coordinates; Ship_Origin marks where the ship's origin lies. The four glowing
seats high on the shaft walls are the backs of the emitter faces that the four FTL rams strike.
Three levels: the hall floor, a gallery at 3.2 m and one in the shaft at 8.6 m.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rooms import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
root = empty("OathkeepersAnvilEngineRoom", 2)
W, D, H = 8.5, 9.0, 6.4                                                        # hall half width, half depth, height
SW, SD, TOP = 3.9, 8.5, 20.0                                                   # shaft half width and depth, crown height
G1, G2, POLE = 3.2, 8.6, 17.0                                                  # galleries, and the height the rams strike at
FL = frame((0, 0, 0), Z, Y)
DX = 5.4                                                                       # the door, in the forward wall

# ---------------------------------------------------------------- shell
bm = bmesh.new()
block(bm, (-W, W), (-D, D), (-.30, -.02), SOOT, 0)
for i in range(9):
    for j in range(9):
        x, y = (i - 4) * 1.88, (j - 4) * 1.98
        if abs(x) < 2.6 and abs(y) < 3.9:
            continue
        plate(bm, FL, x, y, 1.82, 1.92, .012, IRON if (i + j) % 2 else SCORCH, .010, base=-.02)
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y, z)) for x, z in ((W, 0), (W, 4.6), (W - 1.1, H), (W - 1.0, H + .12), (W + .12, 4.66), (W + .12, 0))] for y in (-D, D)], IRON)
    block(bm, (s * SW, s * (W - .9)), (-D, D), (H, H + .15), IRON, 0)           # hall roof either side of the shaft
    block(bm, (s * SW, s * (SW + .15)), (-SD, SD), (H, TOP), IRON, 0)
    for y in (-8.6, -4.4, 0, 4.4, 8.6):                                        # bent frames carry the bedplate load
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W, 0), (W - .34, 0), (W - .30, 4.45), (W - 1.35, H - .30), (SW + .02, H - .30), (SW + .02, H), (W, H), (W, 4.6))] for d in (-.16, .16)], SCORCH)
        plate(bm, frame((s * (W - .33), y, 0), -s * X, Z), 0, 1.4, .18, 1.6, .05, BRASS, .02, base=-.03)
        if abs(y) < SD:
            for z0 in range(5):
                z = H + .4 + z0 * 2.75
                block(bm, (s * (SW - .22), s * SW), (y - .14, y + .14), (z, z + 2.5), SCORCH, .04)
    for z0, z1 in ((8.9, 11.2), (11.6, 14.2)):
        plating(bm, frame((s * SW, 0, 0), -s * X, Z), -8.2, 8.2, z0, z1, 8, 1, t=.06)
    for z in (H + .12, 11.4, 14.4, TOP - .3):
        block(bm, (s * (SW - .16), s * SW), (-SD, SD), (z - .12, z + .12), ASH, .04)
block(bm, (-SW, SW), (-SD, SD), (TOP, TOP + .15), IRON, 0)
for s in (-1, 1):
    y = s * D
    if s < 0:
        for a, b in ((-W, DX - .78), (DX + .78, W)):
            block(bm, (a, b), (y - .15, y), (0, H), IRON, 0)
        block(bm, (DX - .8, DX + .8), (y - .15, y), (2.24, H), IRON, 0)
        for a, b in ((DX - 2.5, DX - .78), (DX + .78, DX + 1.2)):               # pocket the leaf slides into, and the frame round it
            block(bm, (a, b), (y - .42, y - .30), (0, 2.6), IRON, 0)
        block(bm, (DX - .8, DX + .8), (y - .42, y - .15), (2.24, 2.6), IRON, 0)
        block(bm, (DX - .8, DX + .8), (y - .42, y), (-.05, .0), SCORCH, 0)
        f = frame((DX, y, 0), Y, Z)
        for u, w, v, h in ((-.86, .18, 1.15, 2.40), (.86, .18, 1.15, 2.40), (0, 1.9, 2.36, .20)):
            plate(bm, f, u, v, w, h, .10, OX, .03, base=0)
        for u in (-1.15, 1.15):
            rail(bm, f, u, 1.2, 1.2, True)
        plate(bm, f, 0, 2.62, .9, .10, .06, WINDOW, .02, base=0)
    else:
        block(bm, (-W, W), (y, y + .15), (0, H), IRON, 0)
        plating(bm, frame((0, y, 0), -Y, Z), -3.9, 3.9, .25, 3.0, 4, 2, t=.07)
        plating(bm, frame((0, y, 0), -Y, Z), -6.8, 6.8, 3.4, 6.0, 6, 1, t=.07)
    block(bm, (-SW, SW), (s * SD, s * (SD + .15)), (H, TOP), IRON, 0)
    block(bm, (-SW, SW), (s * SD, s * D), (H, H + .15), IRON, 0)
    f = frame((0, s * SD, 0), -s * Y, Z)
    for z in (11.0, 14.2):                                                     # ribbed heat banks up the shaft ends
        vent(bm, f @ Matrix.Translation((0, z, 0)) @ Matrix.Scale(.5, 4), 0, 0, 10.5, 4.2)
for s in (-1, 1):                                                              # the hall's side walls: heat leaves here for the armoured radiators outside
    f = frame((s * W, 0, 0), -s * X, Z)
    for y in (-2.2, 2.2):
        vent(bm, f @ Matrix.Translation((y * -s, 1.55, 0)) @ Matrix.Scale(.5, 4), 0, 0, 6.6, 4.4, True)
for s in (-1, 1):                                                              # lamps under the galleries and along the frames
    for y in (-6.5, -2.2, 2.2, 6.5):
        plate(bm, frame((s * (W - .9), y, G1 - .18), -Z, Y), 0, 0, .16, 2.2, .05, WINDOW, .02, base=0)
        plate(bm, frame((s * 5.9, y, H - .02), -Z, Y), 0, 0, .28, 2.4, .10, WINDOW, .03, base=0)
finish(bm, "EngineHall", root)

# ---------------------------------------------------------------- galleries, stair, ladder
bm = bmesh.new()


def deck(x0, x1, y0, y1, z):
    """Slotted deck panel on two edge beams."""
    block(bm, (x0, x1), (y0, y1), (z - .10, z - .02), SCORCH, 0)
    along_y = (y1 - y0) > (x1 - x0)
    n = max(1, round((y1 - y0 if along_y else x1 - x0) / 1.0))
    for i in range(n):
        q0, q1 = i / n, (i + 1) / n
        xs = (x0 + .03, x1 - .03) if along_y else (x0 + (x1 - x0) * q0 + .02, x0 + (x1 - x0) * q1 - .02)
        ys = (y0 + (y1 - y0) * q0 + .02, y0 + (y1 - y0) * q1 - .02) if along_y else (y0 + .03, y1 - .03)
        block(bm, xs, ys, (z - .03, z), IRON if i % 2 else ASH, 0)


IN = W - 1.6
deck(-W + .3, -IN, -D, D, G1)
deck(IN, W - .3, -D, D, G1)
deck(-IN, IN, -D, -7.4, G1)
deck(-IN, IN, 7.4, D, G1)
S0, S1 = -3.6, 1.2                                                             # stair foot and head, along the starboard gallery
deck(-IN, -5.7, S1, S1 + 1.3, G1)
railing(bm, [(IN, -7.4), (IN, 7.4)], G1)
railing(bm, [(-IN, 7.4), (-IN, S1 + 1.3), (-5.7, S1 + 1.3), (-5.7, S1)], G1)
railing(bm, [(-IN, S1), (-IN, -7.4)], G1)
railing(bm, [(-IN, -7.4), (IN, -7.4)], G1)
railing(bm, [(-IN, 7.4), (IN, 7.4)], G1)
for i in range(16):
    z, y = G1 * (i + 1) / 17, S0 + (S1 - S0) * (i + .5) / 16
    block(bm, (-IN + .06, -5.76), (y - .15, y + .15), (z - .05, z), ASH, .008)
    block(bm, (-IN + .06, -5.76), (y - .155, y - .12), (z - .052, z + .004), BRASS, 0)
for x in (-IN + .03, -5.73):
    skin(bm, [[Vector((x + d, y, z)) for y, z in ((S0 - .2, 0), (S0 + .15, 0), (S1 + .02, G1 - .30), (S1 + .02, G1 - .02))] for d in (-.03, .03)], IRON)
    rod(bm, (x, S0, 1.0), (x, S1, G1 + 1.0), .032, OX, 8)
    for k in range(5):
        y = S0 + (S1 - S0) * k / 4
        rod(bm, (x, y, G1 * k / 4), (x, y, G1 * k / 4 + 1.0), .022, ASH, 6)
for s in (-1, 1):                                                              # shaft gallery, with a gap where the ladder comes up
    deck(s * (SW - 1.0) if s > 0 else -SW, SW if s > 0 else -(SW - 1.0), -SD, SD, G2)
LX = 2.0
deck(-SW + 1.0, LX - .45, -SD, -SD + 1.0, G2)
deck(LX + .45, SW - 1.0, -SD, -SD + 1.0, G2)
deck(-SW + 1.0, SW - 1.0, SD - 1.0, SD, G2)
r_ = SW - 1.0
railing(bm, [(-r_, -SD + 1.0), (-r_, SD - 1.0), (r_, SD - 1.0), (r_, -SD + 1.0), (LX + .45, -SD + 1.0)], G2)
railing(bm, [(LX - .45, -SD + 1.0), (-r_, -SD + 1.0)], G2)
railing(bm, [(LX - .45, -SD + 1.0), (LX - .45, -SD + .1)], G2, gap=1)
for x in (LX - .26, LX + .26):                                                 # ladder in a cage from one gallery to the next
    rod(bm, (x, -SD + .18, G1), (x, -SD + .18, G2 + 1.1), .026, ASH, 8)
for i in range(20):
    rod(bm, (LX - .26, -SD + .18, G1 + .25 + i * .28), (LX + .26, -SD + .18, G1 + .25 + i * .28), .018, BRASS, 6)
for z in (5.6, 6.6, 7.6):
    ring = [(LX - .38, -SD + .1), (LX - .42, -SD + .6), (LX - .2, -SD + .92), (LX + .2, -SD + .92), (LX + .42, -SD + .6), (LX + .38, -SD + .1)]
    for a, b in zip(ring, ring[1:]):
        rod(bm, (*a, z), (*b, z), .016, BRASS, 6)
for s in (-1, 1):                                                              # brackets under both galleries
    for y in (-6.6, -2.2, 2.2, 6.6):
        rod(bm, (s * (W - .34), y, G1 - 1.0), (s * (IN + .1), y, G1 - .10), .05, ASH, 8)
        rod(bm, (s * SW, y, G2 - .8), (s * (r_ + .08), y, G2 - .10), .04, ASH, 8)
finish(bm, "EngineGalleries", root)

# ---------------------------------------------------------------- the machine: a stepped furnace block, a banded column, and a beam that feeds four strikers
bm = bmesh.new()


def tier(hx, hy, z0, z1, mat, cut=.4, draw=0.0):
    pts = lambda k: [Vector((sx * (hx - k - (cut if e else 0)), sy * (hy - k - (0 if e else cut)), 0)) for sx, sy, e in
                     ((-1, -1, 1), (1, -1, 1), (1, -1, 0), (1, 1, 0), (1, 1, 1), (-1, 1, 1), (-1, 1, 0), (-1, -1, 0))]
    skin(bm, [[p + Vector((0, 0, z)) for p in pts(k)] for z, k in ((z0, 0), (z1 - .12, draw), (z1, draw + .12))], mat)


tier(3.1, 4.2, 0, .55, SCORCH, .7)
tier(2.8, 3.9, .55, 1.0, ASH, .65)
tier(2.55, 3.6, 1.0, 4.7, IRON, .6, .25)
tier(2.45, 3.5, 4.7, 5.0, BRASS, .6)
tier(2.1, 3.0, 5.0, 6.1, SCORCH, .5, .35)
tier(1.62, 1.95, 6.1, 6.5, BRASS, .3)
for i in range(7):                                                             # the column: dark drums with ember seams between them
    z = 6.5 + i * 1.32
    tier(1.05, 1.35, z, z + 1.06, SCORCH if i % 2 else IRON, .28)
    tier(.92, 1.2, z + 1.0, z + 1.36, SOOT, .25)
tier(1.6, 2.0, 15.74, 16.1, BRASS, .3)
for hx, hy, z0, z1, mat in ((1.35, 8.1, 16.1, 17.9, IRON), (1.1, 7.9, 17.9, 18.4, SCORCH)):         # feeder beam along the shaft
    tier(hx, hy, z0, z1, mat, .3)
for y in (-5.0, -3.2, 3.2, 5.0):
    tier_ = [(1.5, 16.0), (1.5, 18.0)]
    block(bm, (-1.5, 1.5), (y - .22, y + .22), (15.98, 18.02), BRASS, .1)
for s in (-1, 1):
    for y in (-7.0, 7.0):                                                      # square strikers, face to face with the rams' emitters
        block(bm, (s * 1.2, s * 2.7), (y - 1.15, y + 1.15), (POLE - 1.05, POLE + 1.05), OX, .18)
        block(bm, (s * 2.7, s * 3.0), (y - .9, y + .9), (POLE - .82, POLE + .82), ASH, .08)
        for q in (1.6, 2.1):
            block(bm, (s * q, s * (q + .18)), (y - 1.25, y + 1.25), (POLE - 1.15, POLE + 1.15), BRASS, .05)
        fr = frame((s * SW, y, POLE), -s * X, Z)
        plate(bm, fr, 0, 0, 3.0, 2.9, .16, BRASS, .08, base=0)
        for a in (-1, 1):
            for b in (-1, 1):
                plate(bm, fr, a * .68, b * .66, 1.20, 1.16, .22, SOOT, .05, base=.1)
for s in (-1, 1):                                                              # furnace mouths: the same four squares the rams carry outside
    for n, reach, w in ((X, 2.55, 3.0), (Y, 3.6, 2.6)):
        fr = frame(Vector(n) * s * (reach - .12) + Vector((0, 0, 2.75)), Vector(n) * s, Z)
        plate(bm, fr, 0, 0, w + .5, 2.9, .20, BRASS, .10, base=-.1)
        plate(bm, fr, 0, 0, w + .2, 2.6, .24, SOOT, .04, base=0)
        for a in (-1, 1):
            plate(bm, fr, a * (w / 2 + .34), 0, .16, 2.4, .34, OX, .05, base=0)
        plate(bm, fr, 0, 0, .18, 2.5, .40, IRON, .05, base=.1)
        plate(bm, fr, 0, 0, w, .18, .40, IRON, .05, base=.1)
    for y in (-2.7, 2.7):                                                      # buttresses down to the bedplate
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((2.3, 5.0), (2.55, 5.0), (3.55, .3), (3.55, 0), (2.5, 0))] for d in (-.20, .20)], ASH)
finish(bm, "HeartBody", root)

bm = bmesh.new()                                                               # what feeds it and what it feeds
for s in (-1, 1):
    for y, m_, r0 in ((-1.1, OX, .20), (1.1, OX, .20), (-3.3, BRASS, .15), (3.3, BRASS, .15)):       # coolant out to the wall banks and back
        x_ = 3.0 if abs(y) > 3 else 2.9
        pts = [(s * 2.2, y, 5.45), (s * 7.6, y, 5.45), (s * (W - .36), y, 4.75), (s * (W - .36), y, 2.55), (s * (W - .1), y, 2.35)]     # overhead, then down behind the gallery
        for a, b in zip(pts, pts[1:]):
            rod(bm, a, b, r0, m_, 10)
        for p in pts[1:-1]:
            turned(bm, frame(p, Z, Y), [(r0 * .4, -r0 * 1.1), (r0 * 1.1, -r0 * .5), (r0 * 1.1, r0 * .5), (r0 * .4, r0 * 1.1)], m_, 10)
        for q in (3.6, 5.2, 6.8):
            turned(bm, frame((s * q, y, 5.45), s * X, Z), [(r0 * 1.5, -.08), (r0 * 1.5, .08)], ASH, 12)
for s in (-1, 1):                                                              # power leaves aft for the three main engines, on the same four lines as the feeds outside
    for q in (2.0, 3.9):
        rod(bm, (s * q * .55, 3.2, 4.2), (s * q, 5.6, 5.55), .20, BRASS, 12)
        rod(bm, (s * q, 5.6, 5.55), (s * q, D, 5.55), .20, BRASS, 12)
        for y in (6.3, 7.3, 8.3):
            turned(bm, frame((s * q, y, 5.55), Y, Z), [(.31, -.10), (.31, .10)], IRON, 12)
    for y in (-8.3, 8.3):                                                      # coolant risers up the shaft corners
        rod(bm, (s * (SW - .30), y, H - .3), (s * (SW - .30), y, TOP), .11, OX, 8)
        rod(bm, (s * (SW - .56), y, H - .3), (s * (SW - .56), y, TOP), .07, BRASS, 8)
finish(bm, "EnginePipes", root)

# ---- moving parts
glows, bands, seams = [], [], []
for s, n, reach, w in ((1, X, 2.55, 3.0), (-1, X, 2.55, 3.0), (1, Y, 3.6, 2.6), (-1, Y, 3.6, 2.6)):
    bm = bmesh.new()
    fr = frame((0, 0, 0), Vector(n) * s, Z)
    for a in (-1, 1):
        for b in (-1, 1):
            plate(bm, fr, a * w * .26, b * .66, w * .40, 1.02, .16, CORE, .06, base=-.05)
    ob = finish(bm, f"HeartGlow_{len(glows) + 1}", root)
    ob.location = Vector(n) * s * (reach + .10) + Vector((0, 0, 2.75))
    glows.append(ob)
for i in range(7):
    bm = bmesh.new()
    tier(1.0, 1.28, -.10, .22, CORE, .26)
    ob = finish(bm, f"HeartSeam_{i + 1}", root)
    ob.location = (0, 0, 6.5 + i * 1.32 + 1.12)
    seams.append(ob)
for i in range(3):                                                             # square hammers that ride the column
    bm = bmesh.new()
    for s in (-1, 1):
        block(bm, (s * 1.18, s * 1.62), (-1.95, 1.95), (-.32, .32), OX, .08)
        block(bm, (-1.2, 1.2), (s * 1.50, s * 1.95), (-.32, .32), OX, .08)
        block(bm, (s * 1.60, s * 1.72), (-.7, .7), (-.18, .18), BRASS, .03)
        block(bm, (-.6, .6), (s * 1.93, s * 2.05), (-.18, .18), BRASS, .03)
        for a in (-1, 1):
            turned(bm, frame((s * 1.40, a * 1.72, .30), Z, Y), [(.15, 0), (.15, .08), (.09, .12)], ASH, 10)
    ob = finish(bm, f"HeartHammer_{i + 1}", root)
    ob.location = (0, 0, 9.4 + i * 2.2)
    bands.append(ob)
bm = bmesh.new()                                                               # guide rods the hammers slide on
for sx in (-1, 1):
    for sy in (-1, 1):
        rod(bm, (sx * 1.40, sy * 1.72, 6.4), (sx * 1.40, sy * 1.72, 15.9), .07, ASH, 10)
finish(bm, "HeartGuides", root)
poles = []
for s in (-1, 1):
    for y in (-7.0, 7.0):
        bm = bmesh.new()
        fr = frame((0, 0, 0), -s * X, Z)
        for a in (-1, 1):
            for b in (-1, 1):
                plate(bm, fr, a * .68, b * .66, 1.0, .96, .10, CORE, .04, base=-.02)
        ob = finish(bm, f"StrikerGlow_{len(poles) + 1}", root)
        ob.location = (s * (SW - .20), y, POLE)
        poles.append(ob)
dampers = []
for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):            # dampers: heavy bars that drop into the furnace to put it out
    bm = bmesh.new()
    block(bm, (-.26, .26), (-.26, .26), (0, 2.2), ASH, .05)
    block(bm, (-.34, .34), (-.34, .34), (2.1, 2.4), OX, .08)
    for z in (.5, 1.0, 1.5):
        block(bm, (-.29, .29), (-.29, .29), (z, z + .08), BRASS, .01)
    ob = finish(bm, f"Damper_{i + 1}", root)
    ob.location = (sx * 1.55, sy * 2.35, 5.55)
    dampers.append(ob)
wheels = []
for s in (-1, 1):                                                              # coolant pumps with open flywheels, forward of the machine
    bm = bmesh.new()
    for k in range(16):
        a, b = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        skin(bm, [[Vector((dx, r * math.cos(t), r * math.sin(t))) for dx, r in ((-.07, .48), (.07, .48), (.07, .60), (-.07, .60))] for t in (a, b)], BRASS if k % 4 == 0 else ASH)
    for k in range(4):
        t = math.pi * k / 2
        rod(bm, (0, 0, 0), (0, .5 * math.cos(t), .5 * math.sin(t)), .045, OX, 8)
    turned(bm, frame((0, 0, 0), s * X, Z), [(.12, -.12), (.12, .12)], BRASS, 12)
    ob = finish(bm, f"PumpWheel_{len(wheels) + 1}", root)
    ob.location = (s * 3.95, -5.6, .95)
    wheels.append(ob)
beacons, bars = [], []
for i, (x, y, z) in enumerate(((-6.6, -4.4, H - .55), (6.6, -4.4, H - .55), (-6.6, 4.4, H - .55), (6.6, 4.4, H - .55), (0, -7.9, 12.6), (0, 7.9, 12.6))):
    bm = bmesh.new()
    block(bm, (-.10, .10), (-.05, .05), (-.16, .16), RED, .02)
    plate(bm, frame((0, .05, 0), Y, Z), 0, 0, .30, .42, .05, SOOT, .02, base=0)
    ob = finish(bm, f"WarningLamp_{i + 1}", root)
    ob.location, ob.scale = (x, y, z), (1, 1, 1)
    beacons.append(ob)
for s in (-1, 1):
    bm = bmesh.new()
    for y in (-6.5, -2.2, 2.2, 6.5):
        block(bm, (-.03, .03), (y - 1.3, y + 1.3), (-.04, .04), RED, .01)
    ob = finish(bm, f"WarningBar_{1 if s < 0 else 2}", root)
    ob.location = (s * (IN - .02), 0, G1 - .06)
    bars.append(ob)

# ---------------------------------------------------------------- control station, manual shut-off, workshop, stores
bm = bmesh.new()
CY = -6.90                                                                     # the desk faces aft, toward the machine
prof = [(.62, 0), (.34, 0), (.40, .30), (.30, .62), (.38, .70), (.86, .94), (.92, .88), (.80, .22)]
for x0, x1 in ((-2.35, -.75), (.75, 2.35)):
    skin(bm, [[Vector((x, CY + y, z)) for y, z in prof] for x in (x0, x0 + .06, x1 - .06, x1)], [SCORCH, IRON, SCORCH], (SCORCH, SCORCH))
    t = frame(((x0 + x1) / 2, CY + .62, .825), (0, -.44, .9), (0, .9, .44))
    for u in (-.40, .40):
        readout(bm, t, u, .08, .60, .26, 3 + round(x0 * 2) + (u > 0))
    for k in range(7):
        turned(bm, t @ Matrix.Translation(((k - 3) * .19, -.17, 0)), [(.032, 0), (.032, .022), (.020, .034)], BRASS, 10)
prof2 = [(1.30, 0), (1.05, 0), (1.05, .95), (1.18, 1.20), (1.30, 1.20)]
skin(bm, [[Vector((x, CY + y, z)) for y, z in prof2] for x in (-.62, .62)], IRON)
t = frame((0, CY + 1.10, 1.09), (0, -.88, .46), (0, .46, .88))
readout(bm, t, 0, 0, .9, .20, 8)
# manual shut-off: two hearth-mates pull it together, one lever each
f = frame((0, -4.24, 0), -Y, Z)
plate(bm, f, 0, .62, 2.2, 1.24, .34, OX, .06, base=0)
plate(bm, f, 0, .70, 1.9, .92, .38, SOOT, .03, base=.1)
for u in (-.62, .62):
    plate(bm, f, u, .70, .22, .84, .43, ASH, .03, base=.2)
    for q in (-.19, .19):
        plate(bm, f, u + q, .70, .05, .90, .52, BRASS, .012, base=.2)
turned(bm, f @ Matrix.Translation((0, .74, .38)), [(.22, 0), (.22, .05), (.15, .08), (.15, .04)], [BRASS, BRASS, RED], 20, caps=(BRASS, EMBER))
# pumps
for s in (-1, 1):
    x = s * 3.95
    block(bm, (x - s * .20, x - s * 1.25), (-6.15, -5.05), (0, .30), ASH, .05)
    turned(bm, frame((x - s * .2, -5.6, .95), -s * X, Z), [(.42, 0), (.50, .1), (.50, .8), (.40, .95)], [IRON, SCORCH, IRON], 16)
    block(bm, (x - s * .30, x - s * 1.05), (-5.9, -5.3), (.25, .6), IRON, .05)
    rod(bm, (x - s * .7, -5.3, .95), (x - s * .9, -4.3, .80), .16, OX, 12)        # into the foot of the furnace
    rod(bm, (x - s * .9, -4.3, .80), (x - s * 1.1, -3.4, .80), .16, OX, 12)
    turned(bm, frame((x - s * .9, -4.35, .80), Y, Z), [(.24, -.06), (.24, .06)], BRASS, 12)
    rod(bm, (x, -5.6, .95), (x - s * .25, -5.6, .95), .06, ASH, 8)
    railing(bm, [(x + s * .35, -6.3), (x + s * .35, -4.9)], 0, .9)
# workshop in the aft port corner
block(bm, (4.7, 7.9), (7.55, 8.45), (.84, .93), ASH, .015)
for x in (4.85, 6.3, 7.75):
    block(bm, (x - .06, x + .06), (7.62, 8.4), (0, .85), IRON, .01)
block(bm, (6.35, 7.7), (7.65, 8.4), (.10, .82), SCORCH, .03)
for k in range(3):
    plate(bm, frame((7.02, 7.65, .24 + k * .23), -Y, Z), 0, 0, 1.2, .20, .03, OX if k == 1 else IRON, .01, base=0)
    plate(bm, frame((7.02, 7.65, .24 + k * .23), -Y, Z), 0, 0, .4, .035, .06, BRASS, .008, base=0)
f = frame((6.3, D, 1.72), -Y, Z)
plate(bm, f, 0, 0, 3.0, 1.15, .06, SCORCH, .03, base=0)
for k, (u, L) in enumerate(((-1.2, .62), (-.95, .72), (-.70, .55), (-.40, .66), (.05, .5), (.30, .62), (.62, .7), (.95, .56), (1.2, .66))):      # tools hung by size
    rod(bm, f @ Vector((u, .30, .12)), f @ Vector((u, .30 - L, .12)), .020, ASH if k % 3 else OX, 8)
    if k % 2:
        plate(bm, f, u, .32, .17, .10, .16, IRON, .02, base=.07)
    else:
        turned(bm, f @ Matrix.Translation((u, .32, .07)), [(.075, 0), (.075, .08), (.04, .08), (.04, .02)], BRASS, 8)
turned(bm, frame((5.2, 7.95, .93), Z, Y), [(.13, 0), (.13, .10), (.06, .14), (.06, .24), (.15, .27), (.15, .34)], [IRON, IRON, ASH, IRON, IRON], 12)      # small anvil stake
block(bm, (5.55, 6.05), (7.78, 8.12), (.93, 1.05), OX, .02)
# racks of spare glow plates along the starboard aft wall, two tiers
for z in (.30, 1.45):
    block(bm, (-7.9, -4.6), (7.55, 8.5), (z - .06, z), ASH, .01)
    for k in range(6):
        x = -7.6 + k * .55
        block(bm, (x - .17, x + .17), (7.68, 8.38), (z, z + .82), SCORCH if k % 2 else IRON, .03)
        plate(bm, frame((x, 7.68, z + .44), -Y, Z), 0, 0, .22, .52, .02, SOOT if k in (1, 4) else EMBER, .01, base=0)
        plate(bm, frame((x, 7.68, z + .76), -Y, Z), 0, 0, .20, .04, .05, BRASS, .008, base=0)
for x in (-7.95, -6.25, -4.55):
    for y in (7.6, 8.45):
        block(bm, (x - .04, x + .04), (y - .04, y + .04), (0, 2.5), IRON, .008)
# suits against heat, a wash point and folding seats by the door
f = frame((2.2, -D, 0), Y, Z)
for k in range(4):
    turned(bm, frame((3.7 - k * .62, -D + .22, .95), Z, Y), [(.20, -.70), (.24, -.2), (.25, .25), (.15, .45), (.10, .50)], [OX, OX, SCORCH, BRASS], 10)
    turned(bm, frame((3.7 - k * .62, -D + .24, 1.62), Z, Y), [(.13, -.14), (.17, -.02), (.15, .12), (.06, .18)], [SCORCH, IRON, IRON], 12)
rod(bm, (1.5, -D + .1, 1.95), (4.0, -D + .1, 1.95), .025, BRASS, 8)
hm = frame((-3.4, -D, 1.62), Y, Z)                                             # the clans' open hearth
for u, v, w, h in ((0, -.40, .92, .13), (-.395, .03, .13, .80), (.395, .03, .13, .80), (0, .09, .15, .60)):
    plate(bm, hm, u, v, w, h, .06, BRASS, .02, base=0)
finish(bm, "EngineStations", root)
levers = []
for k, u in enumerate((-.62, .62)):
    bm = bmesh.new()
    rod(bm, (0, 0, 0), (0, -.42, .50), .035, ASH, 10)
    rod(bm, (-.13, -.42, .50), (.13, -.42, .50), .045, OX, 12)
    turned(bm, frame((-.09, 0, 0), X, Z), [(.09, 0), (.09, .18)], BRASS, 12)
    ob = finish(bm, f"ShutOffLever_{k + 1}", root)
    ob.location = (u, -4.24 - .46, .62)
    levers.append(ob)
door = sliding_door("EngineRoomDoor", root, (DX, -D - .22, 0), (-1.55, 0, 0), "EngineRoomDoor_Open")

# ---------------------------------------------------------------- clips
IDLE, CHARGE, DOWN, WARN = 121, 91, 91, 121
P = {o: o.location.copy() for o in (*bands, *dampers, *glows, *seams, *poles)}
ONE = Vector((1, 1, 1))


def put(ob, loc=None, scale=None, rot=None):
    """Adds the given curves and files them under one clip."""
    def add(name):
        for path, k in (("location", loc), ("scale", scale), ("rotation_euler", rot)):
            if k:
                key(ob, path, k)
        to_track(ob, name, "LINEAR" if rot else "BEZIER")
    return add


up = lambda z: Vector((0, 0, z))
axis = {o: Vector((0 if o in glows[:2] else 1, 1 if o in glows[:2] else 0, 1)) for o in glows}
glow_s = lambda o, k: Vector(tuple(1 if a == 0 else k for a in axis[o]))       # squares shrink within their openings
pole_s = lambda k: Vector((1, k, k))
seam_s = lambda k: Vector((1, 1, k))
for i, o in enumerate(bands):                                                  # hammers rise and fall one after another, like slow breathing
    beat = [(1 + t * 10, P[o] + up(.45 * math.sin(2 * math.pi * (t / 12 - i / 3)))) for t in range(13)]
    put(o, loc=beat)("Core_Idle")
    put(o, loc=[beat[0], (30, P[o] + up(-1.0 + .2 * i)), (62, P[o] + up(1.5)), (68, P[o] + up(1.3)), (91, P[o] + up(1.4))])("Core_Charge")
    put(o, loc=[beat[0], (20, P[o] + up(.3)), (60 + i * 6, up(7.15 + i * .72)), (65 + i * 6, up(7.22 + i * .72)), (70 + i * 6, up(7.15 + i * .72)), (91, up(7.15 + i * .72))])("Core_Shutdown")
    put(o, loc=[(1 + t * 4, P[o] + up(.10 * math.sin(t * 2.6 + i) + (0 if t in (0, 30) else .05))) for t in range(30)] + [(121, P[o] + up(.10 * math.sin(i)))])("Core_Breach_Warning")
for i, o in enumerate(seams):
    put(o, scale=[(1 + t * 15, seam_s(.62 + .25 * math.sin(2 * math.pi * (t / 8 - i / 7)))) for t in range(9)])("Core_Idle")
    put(o, scale=[(1, seam_s(.6)), (10 + i * 7, seam_s(.5)), (22 + i * 7, seam_s(1.25)), (91, seam_s(1.35))])("Core_Charge")
    put(o, scale=[(1, seam_s(.6)), (14 + (6 - i) * 8, seam_s(.6)), (26 + (6 - i) * 8, seam_s(.03)), (91, seam_s(.03))])("Core_Shutdown")
    put(o, scale=[(1 + t * 10, seam_s(.9 if t % 2 else .3)) for t in range(13)])("Core_Breach_Warning")
for i, o in enumerate(glows):
    put(o, scale=[(1 + t * 30, glow_s(o, (.88, .97, .88, .80, .88)[t])) for t in range(5)])("Core_Idle")
    put(o, scale=[(1, glow_s(o, .88)), (24, glow_s(o, .70)), (60, glow_s(o, 1.12)), (91, glow_s(o, 1.12))])("Core_Charge")
    put(o, scale=[(1, glow_s(o, .88)), (40, glow_s(o, .75)), (72, glow_s(o, .08)), (91, glow_s(o, .04))])("Core_Shutdown")
    put(o, scale=[(1 + t * 10, glow_s(o, 1.05 if t % 2 else .72)) for t in range(13)])("Core_Breach_Warning")
for i, o in enumerate(poles):                                                  # dim until the charge reaches the strikers
    put(o, scale=[(1, pole_s(.30)), (61, pole_s(.36)), (121, pole_s(.30))])("Core_Idle")
    put(o, scale=[(1, pole_s(.30)), (56, pole_s(.30)), (74, pole_s(1.0)), (91, pole_s(1.05))])("Core_Charge")
    put(o, scale=[(1, pole_s(.30)), (24, pole_s(.03)), (91, pole_s(.03))])("Core_Shutdown")
for i, o in enumerate(dampers):
    put(o, loc=[(1, P[o]), (12 + i * 3, P[o] + up(.10)), (34 + i * 3, P[o] - up(1.75)), (38 + i * 3, P[o] - up(1.68)), (42 + i * 3, P[o] - up(1.75)), (91, P[o] - up(1.75))])("Core_Shutdown")
    put(o, loc=[(1 + t * 10, P[o] - up(.30 if t % 2 else 0)) for t in range(13)])("Core_Breach_Warning")
for o in wheels:
    turn = lambda n, last: [(1, Vector((0, 0, 0))), (last, Vector((2 * math.pi * n, 0, 0)))]
    put(o, rot=turn(1, IDLE))("Core_Idle")
    put(o, rot=turn(4, CHARGE))("Core_Charge")
    put(o, rot=[(1, Vector((0, 0, 0))), (30, Vector((1.4, 0, 0))), (60, Vector((2.0, 0, 0))), (91, Vector((2.1, 0, 0)))])("Core_Shutdown")
    put(o, rot=turn(7, WARN))("Core_Breach_Warning")
for o in levers:
    put(o, rot=[(1, Vector((0, 0, 0))), (3, Vector((0, 0, 0))), (14, Vector((1.25, 0, 0))), (91, Vector((1.25, 0, 0)))])("Core_Shutdown")
for i, o in enumerate(beacons):
    put(o, rot=[(1, Vector((0, 0, 0))), (WARN, Vector((0, 0, 2 * math.pi * 4 * (1 if i % 2 else -1))))])("Core_Breach_Warning")
for i, o in enumerate(bars):
    put(o, scale=[(1 + t * 10, Vector((1, 1, 1.6 if (t + i) % 2 else .05))) for t in range(13)])("Core_Breach_Warning")
REST_SCALE = {**{o: glow_s(o, .88) for o in glows}, **{o: seam_s(.6) for o in seams}, **{o: pole_s(.30) for o in poles}, **{o: Vector((1, 1, .05)) for o in bars}}
for o in root.children_recursive:
    if o in P:
        o.location = P[o]
    o.scale = REST_SCALE.get(o, ONE)
    if o in wheels or o in levers or o in beacons:
        o.rotation_euler = (0, 0, 0)

# ---------------------------------------------------------------- collision and markers
C = helper_box
for nm, xs, ys, zs in (("Floor", (-W, W), (-D, D), (-.3, 0)), ("WallPort", (W - .34, W + .2), (-D, D), (0, H)), ("WallStbd", (-W - .2, -W + .34), (-D, D), (0, H)), ("Aft", (-W, W), (D, D + .3), (0, H)),
                       ("ForeA", (-W, DX - .78), (-D - .15, -D), (0, H)), ("ForeB", (DX + .78, W), (-D - .15, -D), (0, H)), ("ForeC", (DX - .78, DX + .78), (-D - .15, -D), (2.24, H)),
                       ("RoofPort", (SW, W), (-D, D), (H, H + .3)), ("RoofStbd", (-W, -SW), (-D, D), (H, H + .3)), ("ShaftPort", (SW, SW + .3), (-SD, SD), (H, TOP)), ("ShaftStbd", (-SW - .3, -SW), (-SD, SD), (H, TOP)),
                       ("ShaftFore", (-SW, SW), (-SD - .3, -SD), (H, TOP)), ("ShaftAft", (-SW, SW), (SD, SD + .3), (H, TOP)), ("ShaftCrown", (-SW, SW), (-SD, SD), (TOP, TOP + .3)),
                       ("HeartBase", (-3.1, 3.1), (-4.2, 4.2), (0, 6.1)), ("HeartColumn", (-1.75, 1.75), (-2.1, 2.1), (6.1, 16)), ("HeartBeam", (-1.5, 1.5), (-8.1, 8.1), (15.9, 18.4)),
                       ("GalleryPort", (IN, W), (-D, D), (G1 - .1, G1)), ("GalleryStbd", (-W, -IN), (-D, D), (G1 - .1, G1)), ("GalleryFore", (-IN, IN), (-D, -7.4), (G1 - .1, G1)), ("GalleryAft", (-IN, IN), (7.4, D), (G1 - .1, G1)),
                       ("Landing", (-IN, -5.7), (S1, S1 + 1.3), (G1 - .1, G1)), ("RailPort", (IN - .04, IN + .04), (-7.4, 7.4), (G1, G1 + 1.05)), ("RailStbdA", (-IN - .04, -IN + .04), (-7.4, S1), (G1, G1 + 1.05)),
                       ("RailStbdB", (-IN - .04, -IN + .04), (S1 + 1.3, 7.4), (G1, G1 + 1.05)), ("RailLandingA", (-5.74, -5.66), (S1, S1 + 1.3), (G1, G1 + 1.05)), ("RailLandingB", (-IN, -5.7), (S1 + 1.26, S1 + 1.34), (G1, G1 + 1.05)),
                       ("RailFore", (-IN, IN), (-7.44, -7.36), (G1, G1 + 1.05)), ("RailAft", (-IN, IN), (7.36, 7.44), (G1, G1 + 1.05)),
                       ("ShaftDeckPort", (r_, SW), (-SD, SD), (G2 - .1, G2)), ("ShaftDeckStbd", (-SW, -r_), (-SD, SD), (G2 - .1, G2)), ("ShaftDeckForeA", (-r_, LX - .45), (-SD, -SD + 1), (G2 - .1, G2)),
                       ("ShaftDeckForeB", (LX + .45, r_), (-SD, -SD + 1), (G2 - .1, G2)), ("ShaftDeckAft", (-r_, r_), (SD - 1, SD), (G2 - .1, G2)),
                       ("ShaftRailPort", (r_ - .04, r_ + .04), (-SD + 1, SD - 1), (G2, G2 + 1.05)), ("ShaftRailStbd", (-r_ - .04, -r_ + .04), (-SD + 1, SD - 1), (G2, G2 + 1.05)),
                       ("ShaftRailFore", (-r_, LX - .45), (-SD + .96, -SD + 1.04), (G2, G2 + 1.05)), ("ShaftRailAft", (-r_, r_), (SD - 1.04, SD - .96), (G2, G2 + 1.05)),
                       ("DeskA", (-2.35, -.75), (CY + .3, CY + .92), (0, .95)), ("DeskB", (.75, 2.35), (CY + .3, CY + .92), (0, .95)), ("DeskC", (-.62, .62), (CY + 1.05, CY + 1.3), (0, 1.2)),
                       ("PumpPort", (2.7, 4.4), (-6.3, -4.9), (0, 1.6)), ("PumpStbd", (-4.4, -2.7), (-6.3, -4.9), (0, 1.6)), ("Bench", (4.7, 7.9), (7.55, D), (0, 1.1)), ("SpareRack", (-8.0, -4.5), (7.5, D), (0, 2.5)), ("Suits", (1.5, 4.0), (-D, -D + .5), (0, 1.9))):
    C("Collision_" + nm, xs, ys, zs, root)
helper_hull("Collision_Stair", [[Vector((x, y, z)) for y, z in ((S0 - .1, 0), (S0 + .3, 0), (S1, G1 - .25), (S1, G1))] for x in (-IN, -5.7)], root)      # a ramp, so nobody catches on a tread
empty("Entry_01", 1, root, (DX, -D + .6, 0), (0, 0, math.pi))
for i, (nm, p, yaw) in enumerate((("control desk", (-1.55, CY - .15, 0), math.pi), ("manual shut-off", (0, -5.05, 0), math.pi), ("spare parts", (-6.2, 7.0, 0), math.pi), ("workbench", (6.0, 7.05, 0), math.pi), ("ladder", (LX, -SD + .6, G1), 0))):
    empty(f"Interact_{i + 1:02d}", .4, root, p, (0, 0, yaw))
empty("Stand_01", .4, root, (-1.55, CY - .10, 0), (0, 0, math.pi))
empty("Stand_02", .4, root, (1.55, CY - .10, 0), (0, 0, math.pi))
empty("Ship_Origin", 1, root, (0, -12.7, -3.8))
unwrap([o for o in root.children_recursive if o.type == "MESH"])
export(root, "oathkeepers_anvil_engine_room.glb")

# ---------------------------------------------------------------- checks
bpy.context.view_layer.update()
solids = [o for o in root.children_recursive if o.type == "MESH" and not is_helper(o)]
body = lambda x, y, z: ((x - .28, x + .28), (y - .28, y + .28), (z + .06, z + 1.75))
door.location.x -= 1.55
bpy.context.view_layer.update()
fits("through the door", [((DX - .30, DX + .30), (-D - .5, -7.6), (.06, 1.80))], solids)
door.location.x += 1.55
fits("round the hall floor", [body(x, y, 0) for x, y in ((5.4, -7.0), (5.4, -3), (5.4, 3), (4.6, 6.4), (0, 6.4), (-4.6, 6.2), (-4.6, 3), (-4.6, -3), (-4.9, -7), (0, -7.3), (-1.55, -7.15), (1.55, -7.15), (0, -5.15))], solids)
fits("up the stair", [body(-6.3, S0 + (S1 - S0) * t, G1 * t + .26) for t in (.1, .3, .5, .7, .9)] + [body(-6.3, S1 + .65, G1)], solids)
fits("round the first gallery", [body(x, y, G1) for x, y in ((-7.35, -6), (-7.35, -3.3), (-7.35, -1.1), (-7.35, 1.1), (-7.35, 3.3), (-7.55, 6), (7.35, 1.1), (7.35, 3.3), (7.35, -3.3), (-4, 8.1), (0, 8.1), (4, 8.1), (7.55, 6), (7.55, -2), (7.4, -7.5), (4, -8.1), (0, -8.1), (-4, -8.1))], solids)
fits("round the shaft gallery", [body(x, y, G2) for x, y in ((3.36, -5.5), (3.36, 2.2), (3.36, 6), (0, 7.96), (-3.36, 6), (-3.36, 2.2), (-3.36, -5.5), (-1, -7.96))], solids)
moving = [root, *root.children_recursive]
POSE = {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in moving}
parts = [o for o in solids if o.name in ("HeartBody", "EngineGalleries", "EnginePipes", "EngineStations", "EngineHall")]
for clip in ("Core_Idle", "Core_Charge", "Core_Shutdown", "Core_Breach_Warning"):
    hits = set()
    for f in range(1, 122, 10):
        solo(moving, POSE, clip, f)
        hits |= {(a, b) for a, b in clashes(trees(bands + wheels), trees([o for o in parts if o.name != "HeartBody"]))} if clashes(trees(bands + wheels), trees([o for o in parts if o.name != "HeartBody"])) else set()
    print("MOVING CHECK", clip, hits or "clear")
solo(moving, POSE, "none", 1)
print("BUILD OK triangles", tri_count(root), "helpers", tri_count(root, True), "materials", len({m.name for o in solids for m in o.data.materials}))

# ---------------------------------------------------------------- pictures
crew = Crew()
cast = [crew.put("Console", 30, (-1.55, CY - .10, 0), math.pi), crew.put("Console", 80, (1.55, CY - .10, 0), math.pi), crew.put("Idle", 20, (-7.4, -2.2, G1), math.radians(90)),
        crew.put("Talk", 40, (5.0, -1.2, 0), math.radians(-70)), crew.put("Talk", 90, (5.9, -.6, 0), math.radians(60)), crew.put("Idle", 60, (3.36, .5, G2), math.radians(-90)), crew.put("Console", 10, (5.8, 7.05, 0), math.pi)]
for s in (-1, 1):
    for y in (-6.5, -2.2, 2.2, 6.5):
        lamp("Hall", "AREA", 190, (1, .76, .52), (s * 5.9, y, H - .16), -Z, size=1.4)
        lamp("Under", "AREA", 40, (1, .74, .48), (s * (W - .9), y, G1 - .26), -Z, size=.8)
    lamp("Mouth", "AREA", 420, (1, .20, .03), (s * 2.95, 0, 2.75), (s, 0, -.1), size=2.6)
    lamp("MouthY", "AREA", 300, (1, .20, .03), (0, s * 4.0, 2.75), (0, s, -.1), size=2.4)
for z in (7.6, 10.4, 13.2):
    for s in (-1, 1):
        lamp("Seam", "POINT", 130, (1, .22, .04), (s * 2.0, 0, z), shadow_soft_size=.5)
        lamp("ShaftLamp", "AREA", 420, (1, .80, .60), (s * 2.6, -s * 6.0, z + 3), (-s * .5, s * .4, -1), size=1.6)
strike = [lamp("Strike", "POINT", 500, (1, .20, .03), (s * 3.3, y, POLE), shadow_soft_size=.6) for s in (-1, 1) for y in (-5.4, 5.4)]
lamp("Bounce", "AREA", 500, (1, .72, .52), (6.5, -8.2, 5.6), (-.6, .8, -.5), size=3)
world = bpy.data.worlds.new("Room")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (.075, .058, .048, 1)
cam = camera_and_look()
cam.data.clip_start = .05
for name, loc, target, lens, clip, f in (("62_engine_room", (7.7, -8.3, 5.05), (-1.2, .4, 3.1), 17, "Core_Idle", 40), ("63_engine_core", (-2.2, -8.1, 9.95), (.75, 1.4, 13.5), 15, "Core_Charge", 88),
                                         ("x_low", (-7.6, -7.6, 1.7), (1.5, 1.0, 3.6), 17, "Core_Idle", 40), ("x_up", (0, -7.0, 1.5), (0, 1, 9), 15, "Core_Charge", 88), ("x_aft", (7.4, 4.8, 1.8), (-1, 8, 1.4), 18, "Core_Idle", 1), ("x_warn", (7.35, -7.75, 4.9), (-1.0, 1.0, 2.9), 17, "Core_Breach_Warning", 16)):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    solo(moving, POSE, clip, f)
    for o in strike:
        o.hide_render = clip != "Core_Charge"
    cam.data.lens = lens
    aim(cam, loc, target)
    shoot(OUT, name)
