"""Builds Open Stacks, the Palimpsest College's research station: three archive decks held apart on four twisted
columns, with a starship berth in each gap and an observatory turning on top.

Run:  blender --background --factory-startup --python build_station.py -- [--final] [view names such as 17_station_docked]
Needs build_ship.py (shared kit), second_memory.glb and margin_note.glb beside it.

Writes open_stacks.blend, open_stacks.glb and renders/15 to 18. Metres; ships berth with their bows along -Y.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ship as kit
from build_ship import (box, beam, lathe, finish, animate, collider, empty, export, link, axis, marker, port, Hull, lit_pane, recess, boolean, cutter,
                        small_window, shield_emitter, hatch, ALONG, I, HULL, MOSS, COPPER, FRAME, SEAM, GLASS, LAMP, LILAC, RED, GREEN, FIELD)

FULL = "--final" in sys.argv
VIEWS = [a for a in sys.argv[sys.argv.index("--") + 1:] if a[0].isdigit()] if "--" in sys.argv else []
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
kit.make_materials()
deck_gray = kit.MATS[FRAME].node_tree.nodes["Principled BSDF"].inputs       # broad decks: painted gray, not bare metal
deck_gray["Metallic"].default_value, deck_gray["Roughness"].default_value = .25, .6
root = empty("OpenStacks")
HX, Y0, Y1, CORNER, HT = 46.0, -76.0, 70.0, 17.0, 4.5                     # deck half width, ends, corner radius, half thickness
GAP = 69.0                                                                # deck to deck
DECKS = ((-GAP, "Lower"), (0.0, "Middle"), (GAP, "Upper"))
BERTHS = ((GAP / 2, "01"), (-GAP / 2, "02"))
COLUMNS = [(x, y) for x in (-37, 37) for y in (-52, 50)]


def outline(inset, step=9):
    """Rounded rectangle, counter-clockwise, with even points round the corners."""
    r = CORNER - inset * .6
    out = []
    for cx, cy, a0 in ((HX - inset - r, Y1 - inset - r, 0), (-HX + inset + r, Y1 - inset - r, 90), (-HX + inset + r, Y0 + inset + r, 180), (HX - inset - r, Y0 + inset + r, 270)):
        out += [Vector((cx + r * math.cos(math.radians(a0 + 90 * k / step)), cy + r * math.sin(math.radians(a0 + 90 * k / step)), 0)) for k in range(step + 1)]
    return out


def along_edge(inset, pitch, skip=lambda p: False):
    """Evenly spaced frames round a deck's rim: local Z outward, local Y up, local X along the edge."""
    pts = outline(inset, 24)
    seg = [(a, b, (b - a).length) for a, b in zip(pts, pts[1:] + pts[:1]) if (b - a).length > 1e-6]
    total = sum(s for *_, s in seg)
    n, out, t, k = int(total / pitch), [], 0.0, 0
    for i in range(n):
        want = total * i / n
        while t + seg[k][2] < want:
            t += seg[k][2]
            k += 1
        a, b, s = seg[k]
        d = (b - a) / s
        p = a + d * (want - t)
        if not skip(p):
            out.append(Matrix.Translation(p) @ Matrix((d, Z_, d.cross(Z_))).transposed().to_4x4())
    return out


Z_ = Vector((0, 0, 1))
# ---------------------------------------------------------------- the decks
PROFILE = [(16, -4.5, HULL), (5.0, -4.5, HULL), (1.2, -3.7, COPPER), (.8, -3.45, MOSS), (0, -3.1, COPPER), (0, -2.8, SEAM), (.55, -2.7, SEAM), (.55, -.65, SEAM), (0, -.55, MOSS), (0, .25, SEAM),
           (.55, .35, SEAM), (.55, 2.4, SEAM), (0, 2.5, COPPER), (0, 2.8, MOSS), (.9, 3.4, HULL), (3.6, 4.5, FRAME), (16, 4.5, FRAME)]
BAYS = ((-14.0, "03"), (16.0, "04"))                                      # craft bays through the middle deck's port edge
BW, BH, BD, BZ = 15.0, 7.0, 17.0, 0.0


def deck_shell(name, z, cut):
    bm = bmesh.new()
    loops = [[bm.verts.new(p + Vector((0, 0, h))) for p in outline(g)] for g, h, _ in PROFILE]
    n = len(loops[0])
    for (a, b), (_, _, m) in zip(zip(loops, loops[1:]), PROFILE):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = m
    bm.faces.new(loops[0]).material_index = HULL
    bm.faces.new(loops[-1]).material_index = FRAME
    ob = finish(bm, name, root, Matrix.Translation((0, 0, z)))
    if cut:
        bpy.context.view_layer.update()
        for y, _ in BAYS:
            boolean(ob, cutter((HX - BD / 2 + 2, y, BZ), (BD + 4, BW, BH), HULL))
    return ob


shells = {}
first = deck_shell("Deck_Lower", -GAP, False)
shells["Lower"] = first
shells["Middle"] = deck_shell("Deck_Middle", 0, True)
shells["Upper"] = link(bpy.data.objects.new("Deck_Upper", first.data), root, Matrix.Translation((0, 0, GAP)))


def rim_windows(skip):
    bm = bmesh.new()
    for row, z in enumerate((-1.68, 1.38)):                               # two inhabited storeys: study rooms below, cabins above
        for i, q in enumerate(along_edge(.55, 2.5, skip)):
            if i % 9 == 8:                                                # structural ribs break the rows into rooms
                box(bm, q, (0, z, .12), (.5, 2.05, .5), COPPER)
            else:
                lit_pane(bm, q @ Matrix.Translation((0, z, 0)), 1.0 if row else .7, 1.05, (i * 7 + row * 3) % 11 < 8, -.05, .12, .14)
    return bm


far = lambda p: p.y < Y0 + 14 and abs(p.x) < 17                            # the tower stands here
near_bay = lambda p: far(p) or (p.x > 40 and any(abs(p.y - y) < BW / 2 + 3.2 for y, _ in BAYS))
w = finish(rim_windows(far), "RimWindows_Lower", root, Matrix.Translation((0, 0, -GAP)))
link(bpy.data.objects.new("RimWindows_Upper", w.data), root, Matrix.Translation((0, 0, GAP)))
finish(rim_windows(near_bay), "RimWindows_Middle", root)

# ---- everything that sits on a berth floor: guide lines, vault modules, lamps
bm = bmesh.new()
top = HT + .02
for x in (-14, 14):                                                       # lit lane the width of a ship, read from the approach
    for k in range(23):
        box(bm, I, (x, -60 + k * 5.6, top), (.5, 3.2, .06), LILAC)
for k in range(23):
    box(bm, I, (0, -60 + k * 5.6, top), (.30, 2.0, .06), LAMP)
for y in (-62, 62):
    box(bm, I, (0, y, top), (28.5, .5, .06), LAMP)
for x in (-22, 22):
    box(bm, I, (x, -3, top), (.12, 128, .05), SEAM)
for k in range(9):
    box(bm, I, (0, -56 + k * 14, top - .01), (44, .12, .05), SEAM)
for e, c in ((1, RED), (-1, GREEN)):                                      # port and starboard as seen by a ship flying in
    for k in range(4):
        box(bm, I, (e * (17 + k * 3), 66.2, HT - .35), (.9, .5, .5), c)
floor_ = finish(bm, "BerthFloor_01", root)
link(bpy.data.objects.new("BerthFloor_02", floor_.data), root, Matrix.Translation((0, 0, -GAP)))

VAULT = Hull([(-9.0, 3.2, 1.2, 0, .9), (-8.4, 4.2, 2.1, 0, 1.1), (-7, 4.8, 2.7, 0, 1.2), (7, 4.8, 2.7, 0, 1.2), (8.4, 4.2, 2.1, 0, 1.1), (9.0, 3.2, 1.2, 0, .9)], 4.0, 2)
bm = bmesh.new()                                                          # a sealed vault: one generation's records in each
VAULT.mesh(bm, 28, lambda y, a: MOSS if math.sin(a) > .75 else HULL, (-4.5, 0, 4.5), .97, .08)
for y in (-5.8, 5.8):
    pts = [VAULT.frame(y, math.radians(a)) @ Vector((0, 0, .05)) for a in range(0, 181, 15)]
    for a, b in zip(pts, pts[1:]):
        beam(bm, I, a, b, .30, COPPER)
for e in (-1, 1):
    for k in range(6):
        lit_pane(bm, VAULT.flank(e, -3.9 + k * 1.56, 1.6), 1.1, .7, k % 4 != 2, -.06, .10, .12)
box(bm, I, (0, 0, 3.95), (1.4, 7.0, .16), SEAM)
for k in range(9):
    box(bm, I, (0, -3.2 + k * .8, 4.02), (1.2, .10, .12), COPPER)
vault = finish(bm, "Vault_01", root, Matrix.Translation((36, -26, HT)))
spots = [(e * 36, y, z + HT) for z, _ in DECKS for e in (1, -1) for y in (-26, -2, 22)][1:]
for n, p in enumerate(spots):
    link(bpy.data.objects.new(f"Vault_{n + 2:02d}", vault.data), root, Matrix.Translation(p))

bm = bmesh.new()                                                          # deck undersides: deep ribs, conduits and work lamps
for k in range(8):
    y = -56 + k * 16
    box(bm, I, (0, y, -HT - .35), (76, .7, .8), HULL, .12)
    for x in (-18, 18):
        box(bm, I, (x, y + 8, -HT - .1), (.7, 5.5, .22), FRAME)
        box(bm, I, (x, y + 8, -HT - .2), (.45, 5.2, .12), LAMP)
for x in (-27, -25.8, 25.8, 27):
    beam(bm, I, (x, -62, -HT - .55), (x, 60, -HT - .55), .5, COPPER)
under = finish(bm, "DeckUnderside_Lower", root, Matrix.Translation((0, 0, -GAP)))
for z, label in DECKS[1:]:
    link(bpy.data.objects.new(f"DeckUnderside_{label}", under.data), root, Matrix.Translation((0, 0, z)))

# ---- four columns, each a closed core with two lit ribbons wound round it like the ship's own hulls
bm = bmesh.new()
SPAN = GAP - 2 * HT
lathe(bm, I, [(3.6, -SPAN / 2 - .4), (3.6, -SPAN / 2 + 1.2), (2.3, -SPAN / 2 + 3.2), (2.3, SPAN / 2 - 3.2), (3.6, SPAN / 2 - 1.2), (3.6, SPAN / 2 + .4)], 24, HULL)
for z in (-20, -10, 0, 10, 20):
    lathe(bm, I, [(2.42, z - .3), (2.42, z + .3)], 24, COPPER)
STEPS = 52
for turn in (0, math.pi):
    loops = []
    for k in range(STEPS + 1):
        u = k / STEPS
        a, z = turn + 2 * math.pi * 1.25 * u, -SPAN / 2 + SPAN * u
        n = Vector((math.cos(a), math.sin(a), 0))
        t = Vector((-math.sin(a) * 4.7 * 2 * math.pi * 1.25, math.cos(a) * 4.7 * 2 * math.pi * 1.25, SPAN)).normalized()
        b = t.cross(n)
        fade = min(1, min(u, 1 - u) * 9)
        c, hw = n * (3.4 + 1.3 * fade) + Vector((0, 0, z)), 1.1 + 1.0 * fade
        loops.append([bm.verts.new(c + b * (x * hw) + n * y) for x, y in ((-1, -.35), (-.86, -.55), (.86, -.55), (1, -.35), (1, .35), (.86, .55), (-.86, .55), (-1, .35))])
        if k % 2 == 1 and 5 < k < STEPS - 4:
            q = Matrix.Translation(c + n * .55) @ Matrix((b, n.cross(b), n)).transposed().to_4x4()
            lit_pane(bm, q, .8, 1.1, k % 3 != 0, -.05, .08, .12)
    for a, b in zip(loops, loops[1:]):
        for j in range(8):
            bm.faces.new((a[j], a[(j + 1) % 8], b[(j + 1) % 8], b[j])).material_index = (COPPER, HULL, COPPER, SEAM, COPPER, MOSS, COPPER, SEAM)[j]
    for end in (loops[0], loops[-1]):
        bm.faces.new(end).material_index = HULL
proto = finish(bm, "Column", None)
for n, (x, y) in enumerate(COLUMNS):
    for z, b in BERTHS:
        link(bpy.data.objects.new(f"Column_{n + 1}_{b}", proto.data), root, Matrix.Translation((x, y, z)))
bpy.data.objects.remove(proto)

# ---- the tower at the bow end: lifts, quarters, transfer halls, reactor at the foot, traffic control at the head
STAND = Matrix(((1, 0, 0, 0), (0, 0, -1, -83.0), (0, 1, 0, 0), (0, 0, 0, 1)))        # loft runs along Y; this stands it up
TOWER = Hull([(-98, 3.5, 3.0), (-96, 6.0, 5.0), (-90, 9.5, 7.6), (-80, 13.0, 8.8), (-66, 14.0, 9.2), (66, 14.0, 9.2), (78, 13.0, 8.6), (88, 9.5, 6.8), (96, 6.4, 5.0), (99, 5.2, 4.2)], 3.4, 3)
bm = bmesh.new()
faces = TOWER.mesh(bm, 48, lambda y, a: COPPER if y < -95 else MOSS if y < -72 or y > 76 or abs(y) < 7 or abs(math.cos(a)) > .93 else HULL,
                   (-88, -76, -60, -46, -23, -10, 10, 23, 46, 60, 74, 84), .985, .14)
for lo, hi in ((-58, -48), (-21, -12), (12, 21), (48, 58)):               # radiators, let into the shaded back of the tower
    recess(bm, [f for f, y, a in faces if f.is_valid and lo < y < hi and math.sin(a) > .80], .35, .35, SEAM, FRAME)
finish(bm, "Tower", root, STAND)
bm = bmesh.new()
for lo, hi in ((-58, -48), (-21, -12), (12, 21), (48, 58)):
    for k in range(8):
        for x in (-4.6, 0, 4.6):
            box(bm, STAND @ TOWER.frame(lo + 1.0 + k * (hi - lo - 1.6) / 8, math.pi / 2 - x * .06), (0, 0, -.2), (4.2, .22, .3), COPPER)
rows = [z for z in np.arange(-86, 86, 3.1) if all(abs(z - s) > 1.0 for s in (-88, -76, -60, -46, -23, -10, 10, 23, 46, 60, 74, 84))]
for r_, z in enumerate(rows):                                             # guest quarters: a window for every cabin
    for e in (-1, 1):
        for k in range(4):
            a = math.radians((18, 6, -6, -18)[k])
            q = TOWER.frame(z, a if e > 0 else math.pi - a)
            lit_pane(bm, STAND @ q, .8, 1.1, (r_ * 5 + k * 3 + e) % 9 < 6, -.05, .10, .14)
finish(bm, "TowerFittings", root)
bm = bmesh.new()                                                          # traffic control, looking down both approach lanes
CAB = Hull([(-8, 3.0, 1.1, 0, 0), (-7.2, 4.6, 2.0), (-4, 6.2, 2.6), (3, 6.4, 2.6), (6, 5.2, 2.2), (7, 4.2, 1.6)], 3.2, 3)
cab_faces = CAB.mesh(bm, 40, lambda y, a: MOSS if math.sin(a) > .55 else HULL, (-1.0,), .98, .08)
recess(bm, [f for f, y, a in cab_faces if f.is_valid and y < -2.0 and -.30 < math.sin(a) < .42], .14, .16, GLASS, COPPER)
finish(bm, "TrafficControl", root, Matrix.Translation((0, -75.5, 84)) @ Matrix.Rotation(math.pi, 4, "Z"))
bm = bmesh.new()
for x, h in ((-2.6, 9), (0, 14), (2.6, 7)):                               # short armoured masts behind the cab
    lathe(bm, Matrix.Translation((x, -83, 98.5)), [(.55, 0), (.45, h * .6), (.18, h)], 12, FRAME)
    lathe(bm, Matrix.Translation((x, -83, 98.5 + h * .6)), [(.75, 0), (.75, .5)], 14, COPPER)
box(bm, I, (0, -83, 113), (.5, .5, .5), LAMP)
finish(bm, "Antennas", root)

# ---------------------------------------------------------------- starship berths; heights are measured from the berthed ship's origin
SHIP_PORT = -57.9
bm = bmesh.new()                                                          # shared parts: gangway tubes, masts and service arms
lathe(bm, ALONG, [(2.05, -9.5), (2.05, 0), (1.72, 0), (1.72, -9.5)], 28, HULL, ring=True)
for y in (-.3, -3.2, -6.1):
    lathe(bm, ALONG @ Matrix.Translation((0, 0, y - .3)), [(2.05, 0), (2.18, 0), (2.18, .34), (2.05, .34)], 28, COPPER, ring=True)
for e in (-1, 1):
    for k in range(3):
        lit_pane(bm, Matrix.Translation((e * 2.05, -1.9 - k * 2.9, .2)) @ Matrix.Rotation(e * math.pi / 2, 4, "Y"), .7, 1.0, True, -.05, .06)
box(bm, I, (0, -5.35, -.93), (1.7, 8.3, .05), FRAME)                      # its floor slides over the tube's
sleeve = finish(bm, "sleeve", None)
bm = bmesh.new()
lathe(bm, ALONG, [(1.66, -13.6), (1.66, -.75), (1.20, -.55), (1.20, -.5), (.82, -.5), (.82, -.9), (1.40, -1.15), (1.40, -13.6)], 28, HULL, ring=True)
box(bm, I, (0, -7.35, -1.00), (1.9, 12.4, .08), SEAM)                     # level floor, lamps and rails: tall enough to stand up in
box(bm, I, (0, -7.35, 1.30), (.30, 12.0, .06), LAMP)
for e in (-1, 1):
    box(bm, I, (e * .92, -7.35, -.95), (.06, 12.4, .04), LILAC)
    beam(bm, I, (e * 1.22, -13.2, -.05), (e * 1.22, -1.4, -.05), .05, COPPER)
port(bm, ALONG, lid=False)
for k in range(3):
    lathe(bm, ALONG @ Matrix.Translation((0, 0, -2.2 - k * 1.6)), [(1.66, 0), (1.71, .1), (1.71, .3), (1.66, .4)], 28, MOSS, ring=True)
for e in (-1, 1):
    box(bm, I, (e * 1.35, -.55, .75), (.16, .10, .16), LILAC)
tube = finish(bm, "tube", None)
bm = bmesh.new()                                                          # mast stages: outer sleeve, then the one that carries the pad
lathe(bm, I, [(1.25, -12.5), (1.25, 0), (1.0, 0), (1.0, -12.5)], 22, HULL, ring=True)
lathe(bm, I, [(1.25, -.9), (1.36, -.9), (1.36, -.2), (1.25, -.2)], 22, COPPER, ring=True)
stage = finish(bm, "stage", None)
bm = bmesh.new()
lathe(bm, I, [(.92, -12.5), (.92, -1.2), (.55, -.9), (.55, -.55)], 22, FRAME)
box(bm, I, (0, 0, -.42), (2.3, 2.6, .34), COPPER, .06)
box(bm, I, (0, 0, -.14), (2.1, 2.4, .28), SEAM, .08)
for x in (-1, 1):
    for y in (-1, 1):
        beam(bm, I, (x * .4, y * .4, -1.3), (x * .85, y * 1.0, -.55), .16, FRAME)
pad = finish(bm, "pad", None)
bm = bmesh.new()                                                          # pedestal, also the outermost guide for the mast
lathe(bm, I, [(2.6, -.2), (2.6, .5), (1.9, 1.1), (1.9, 2.4), (1.62, 2.6), (1.30, 2.6), (1.30, -.2)], 24, MOSS, ring=True)
for k in range(6):
    beam(bm, Matrix.Rotation(k * math.pi / 3, 4, "Z"), (2.4, 0, .4), (1.8, 0, 2.2), .22, COPPER)
pedestal = finish(bm, "pedestal", None)
bm = bmesh.new()                                                          # service arm: folded along the lane, swings in to the ship
lathe(bm, I, [(1.1, -1.4), (1.1, 1.4)], 20, COPPER)
for z in (-.8, .8):
    for x in (-.5, .5):
        beam(bm, I, (x, 0, z), (x * .7, 19.4, z * .7), .22, HULL)
for k in range(8):
    y, s_ = 1.2 + k * 2.4, 1 - k * .035
    beam(bm, I, (-.5 * s_, y, -.8 * s_), (-.5 * s_, y + 2.4, .8 * s_), .13, FRAME)
    beam(bm, I, (.5 * s_, y, .8 * s_), (.5 * s_, y + 2.4, -.8 * s_), .13, FRAME)
    beam(bm, I, (-.5 * s_, y, .8 * s_), (.5 * s_, y, .8 * s_), .13, FRAME)
for x, m in ((-.22, COPPER), (.05, LILAC), (.28, FRAME)):                 # fuel, power and air lines
    beam(bm, I, (x, .5, 0), (x, 19.6, 0), .18, m)
box(bm, I, (0, 20.0, 0), (1.5, 1.2, 1.6), MOSS, .12)
for x in (-.42, 0, .42):
    lathe(bm, axis(x, 20.5, 0, (0, 1, 0)), [(.16, 0), (.16, .7), (.22, .75), (.22, 1.1)], 12, COPPER)
box(bm, I, (0, 19.3, .95), (.9, .4, .3), LAMP)
arm = finish(bm, "arm", None)
bm = bmesh.new()                                                          # where the arm grips its column
lathe(bm, I, [(5.9, -1.9), (5.9, -1.3), (5.5, -1.3), (5.5, -1.9)], 24, COPPER, ring=True)
lathe(bm, I, [(5.9, 1.3), (5.9, 1.9), (5.5, 1.9), (5.5, 1.3)], 24, COPPER, ring=True)
bracket = finish(bm, "bracket", None)
moving = {}


def put(proto, name, parent, m):
    return link(bpy.data.objects.new(name, proto.data), parent, m)


MASTS = (("Fore", 0, -52.0, -14.80, 1), ("Aft", 0, 38.0, -6.55, 1), ("Top", 0, 38.0, 6.55, -1))        # where each pad meets the hull
ARMS = ((-37, 50, -1, -10), (37, 50, 1, -10), (-37, -52, -1, 24), (37, -52, 1, 24))
for z, b in BERTHS:
    berth = empty(f"Berth_{b}", root, (0, 0, z))
    base = -GAP / 2 + HT
    # gangway: retracted, its mouth sits in the tower's face
    bm = bmesh.new()
    lathe(bm, Matrix.Translation((0, -75.2, 0)) @ ALONG, [(3.4, 0), (3.4, 1.0), (2.9, 1.7), (2.2, 1.7), (2.2, 0)], 32, COPPER, ring=True)
    for e in (-1, 1):
        box(bm, I, (e * 4.8, -73.9, 0), (1.4, .4, 3.2), FRAME, .08)
        box(bm, I, (e * 4.8, -73.65, .2), (1.1, .1, 2.2), LAMP)
    for e in (-1, 1):                                                    # the station's own door at the inner end
        box(bm, I, (e * .78, -73.98, .02), (.12, .16, 2.10), COPPER, .02)
    box(bm, I, (0, -73.98, 1.05), (1.68, .16, .10), COPPER, .02)
    box(bm, I, (0, -73.98, -1.0), (1.68, .16, .08), SEAM)
    finish(bm, f"Berth_{b}_GangwayCollar", berth)
    bpy.context.view_layer.update()
    boolean(bpy.data.objects["Tower"], cutter((0, -76.0, z + .02), (1.72, 5.0, 2.06), HULL))
    bm = bmesh.new()                                                      # a small lit lobby; it fits inside the stowed gangway
    box(bm, I, (0, -76.3, -.985), (1.70, 4.2, .05), SEAM)
    box(bm, I, (0, -76.3, 1.02), (1.70, 4.2, .04), HULL)
    box(bm, I, (0, -76.3, .985), (.36, 3.4, .03), LAMP)
    for e in (-1, 1):
        box(bm, I, (e * .83, -76.3, .02), (.04, 4.2, 1.98), HULL)
        box(bm, I, (e * .80, -76.4, -.52), (.03, 3.5, .80), MOSS)
        beam(bm, I, (e * .78, -74.7, .05), (e * .78, -78.1, .05), .04, COPPER)
        box(bm, I, (e * .78, -76.3, -.94), (.04, 3.8, .03), LILAC)
    box(bm, I, (0, -78.36, .02), (1.66, .08, 1.98), COPPER, .02)
    box(bm, I, (0, -78.30, .0), (1.20, .06, 1.86), HULL, .02)
    box(bm, I, (0, -78.26, .45), (.32, .03, .42), LAMP)
    finish(bm, f"Berth_{b}_Lobby", berth)
    for e, side in ((-1, "A"), (1, "B")):
        bm = bmesh.new()
        box(bm, I, (e * .36, 0, .02), (.72, .06, 1.94), HULL, .012)
        box(bm, I, (e * .38, .035, .02), (.50, .02, 1.70), MOSS, .008)
        box(bm, I, (e * .38, .05, .48), (.20, .02, .36), LAMP)
        leaf = finish(bm, f"Berth_{b}_Door{side}", berth, Matrix.Translation((0, -74.12, 0)))
        collider(f"Collision_Berth_{b}_Door{side}", leaf, (e * .36, 0, .02), (.72, .08, 1.94))
        animate(leaf, "location", [(0, leaf.location.copy()), (30, leaf.location + Vector((e * .72, 0, 0)))], f"Berth_{b}_Door")
    marker(f"Berth_{b}_Entry", berth, (0, -76.6, -.95), (0, -1, 0))
    s_ = put(sleeve, f"Berth_{b}_GangwaySleeve", berth, Matrix.Translation((0, -73.4, 0)))
    t_ = put(tube, f"Berth_{b}_GangwayTube", berth, Matrix.Translation((0, -73.2, 0)))
    marker(f"Port_{b}", t_, (0, 0, 0), (0, 1, 0))
    for ob, reach in ((s_, 7.0), (t_, SHIP_PORT + 73.2)):
        p = ob.location.copy()
        animate(ob, "location", [(0, p), (90, p + Vector((0, reach, 0)))], f"Berth_{b}_Gangway")
    for ob, tag, y, long, top in ((t_, "Gangway", -7.2, 12.8, -.96), (s_, "Sleeve", -4.75, 9.5, -.905)):          # hollow, so people can walk through
        for part, c, size in (("Floor", (0, y, top - .4), (2.6, long, .8)), ("Roof", (0, y, 1.55), (2.6, long, .34)),
                              ("SideA", (-1.55, y, .1), (.34, long, 2.6)), ("SideB", (1.55, y, .1), (.34, long, 2.6))):
            collider(f"Collision_Berth_{b}_{tag}{part}", ob, c, size)
    marker(f"Berth_{b}_Port", t_, (0, 0, 0), (0, 1, 0))
    for label, x, y, end, up in MASTS:
        m = Matrix.Translation((x, y, 0)) @ (I if up > 0 else Matrix.Rotation(math.pi, 4, "X"))
        put(pedestal, f"Berth_{b}_{label}Pedestal", berth, m @ Matrix.Translation((0, 0, base)))
        rest_, far_ = base + 3.4, -abs(end)
        a = put(stage, f"Berth_{b}_{label}Stage", berth, m @ Matrix.Translation((0, 0, rest_ - .9)))
        p_ = put(pad, f"Berth_{b}_{label}Pad", berth, m @ Matrix.Translation((0, 0, rest_)))
        for ob, d in ((a, (far_ - rest_) * .5), (p_, far_ - rest_)):
            p = ob.location.copy()
            animate(ob, "location", [(0, p), (100, p + Vector((0, 0, up * d)))], f"Berth_{b}_Clamps")
        collider(f"Collision_Berth_{b}_{label}Pad", p_, (0, 0, -.3), (2.3, 2.6, .6))
    for n, (x, y, side, h) in enumerate(ARMS):
        put(bracket, f"Berth_{b}_ArmBracket_{n + 1}", berth, Matrix.Translation((x, y, h)))
        inward = Matrix.Rotation(math.radians(90 if side > 0 else -90), 4, "Z")
        toward = -1 if y > 0 else 1                                       # parked pointing along the lane, away from the deck's end
        park = Matrix.Rotation(0 if toward > 0 else math.pi, 4, "Z")
        hinge = Vector((x - side * 6.4, y, h))
        ob = put(arm, f"Berth_{b}_ServiceArm_{n + 1}", berth, Matrix.Translation(hinge) @ park)
        a0 = park.to_euler().z
        a1 = inward.to_euler().z
        while a1 - a0 > math.pi:
            a1 -= 2 * math.pi
        while a1 - a0 < -math.pi:
            a1 += 2 * math.pi
        lean = math.radians(18) * (1 if a1 > a0 else -1)
        ob.rotation_euler = (0, 0, a0)
        animate(ob, "rotation_euler", [(0, Vector((0, 0, a0))), (100, Vector((0, 0, a1 - lean)))], f"Berth_{b}_ServiceArms")
        collider(f"Collision_Berth_{b}_ServiceArm_{n + 1}", ob, (0, 10, 0), (1.6, 21, 2.2))
    marker(f"Dock_{b}_Rest", berth, (0, 0, 0), (0, -1, 0))
    marker(f"Dock_{b}_Approach", berth, (0, 165, 0), (0, -1, 0))
    marker(f"Dock_{b}_Hold", berth, (0, 260, 0), (0, -1, 0))
    collider(f"Trigger_{b}", berth, (0, 0, 0), (40, 136, 44))
for ob in (sleeve, tube, stage, pad, pedestal, arm, bracket):
    bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- craft bays, furnished, sharing one interior
F, XO = -BH / 2, HX                                                        # floor height, outer edge
bm = bmesh.new()                                                           # local origin at the middle of the bay's mouth, looking out along +X
for e in (-1, 1):
    y = e * BW / 2
    box(bm, I, (-.35, y - e * .14, 0), (.55, .28, BH), COPPER)             # field emitter frame
    box(bm, I, (-.35, y - e * .30, 0), (.16, .06, BH - .5), LILAC)
    box(bm, I, (-.35, 0, e * (BH / 2 - .10)), (.55, BW, .20), COPPER)
    box(bm, I, (-.35, 0, e * (BH / 2 - .22)), (.16, BW - .8, .05), LILAC)
    for k in range(5):                                                     # ribs, lamps
        x = -2.6 - k * 3.3
        box(bm, I, (x, y - e * .08, 0), (.35, .16, BH), COPPER)
        box(bm, I, (x - 1.6, y - e * .06, 2.4), (2.2, .10, .18), LAMP)
        box(bm, I, (x - 1.6, e * 3.2, BH / 2 - .04), (2.4, .32, .10), LAMP)
    box(bm, I, (-8.6, e * 6.75, BH / 2 - .36), (15.6, .26, .32), FRAME)    # gantry rails
    for x, h, m in ((-10.6, 1.4, MOSS), (-12.2, 1.4, HULL), (-11.4, 1.0, FRAME)):          # cargo, lashed
        lift = 1.4 if h == 1.0 else 0
        box(bm, I, (x, e * 6.4, F + h / 2 + lift), (1.45, 1.4, h), m, .08)
        box(bm, I, (x, e * 6.4, F + h / 2 + lift), (.12, 1.44, h + .04), COPPER)
    box(bm, I, (-4.6, e * 6.6, F + .5), (1.7, .9, .55), FRAME, .06)        # service cart
    box(bm, I, (-4.6, e * 6.6, F + .85), (1.4, .7, .12), COPPER)
    box(bm, I, (-8.4, e * 1.9, F + .02), (8.6, .10, .03), LAMP)            # touchdown box
    box(bm, I, (-8.4 + e * 4.3, 0, F + .02), (.10, 3.9, .03), LAMP)
    box(bm, I, (-16.93, e * 4.6, F + 1.15), (.12, 1.3, 2.3), MOSS, .03)    # crew doors
    box(bm, I, (-16.88, e * 4.6, F + 2.45), (.14, 1.3, .12), LILAC)
box(bm, I, (-8.6, 0, F + .02), (16, .18, .03), LILAC)
box(bm, I, (-16.7, 0, 1.55), (.5, 6.4, 1.9), HULL, .08)                    # control room, a window onto the whole bay
box(bm, I, (-16.42, 0, 1.6), (.10, 5.8, 1.3), GLASS)
for y in (-1.45, 0, 1.45):
    box(bm, I, (-16.38, y, 1.6), (.12, .10, 1.4), FRAME)
box(bm, I, (-16.36, 0, 2.15), (.06, 5.4, .10), LAMP)
box(bm, I, (-14.6, 0, BH / 2 - .52), (.55, 13.6, .40), COPPER, .05)        # gantry bridge and hoist, parked at the back
box(bm, I, (-14.6, 3.6, BH / 2 - .9), (.8, 1.0, .5), FRAME, .06)
beam(bm, I, (-14.6, 3.6, BH / 2 - 1.1), (-14.6, 3.6, BH / 2 - 2.0), .09, FRAME)
box(bm, I, (-14.6, 3.6, BH / 2 - 2.1), (.2, .8, .26), COPPER)
interior = finish(bm, "interior", None)
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
f = bm.faces.new([bm.verts.new((0, y, z)) for y, z in ((-BW / 2 + .3, F + .2), (BW / 2 - .3, F + .2), (BW / 2 - .3, -F - .2), (-BW / 2 + .3, -F - .2))])
f.material_index = FIELD
for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop[uv].uv = c
field = finish(bm, "field", None, unwrap=False)
bm = bmesh.new()                                                           # sliding door leaf, thick and ribbed
box(bm, I, (0, BW / 4, 0), (.5, BW / 2, BH + .4), HULL, .08)
for k in range(4):
    box(bm, I, (.28, 1.1 + k * 1.75, 0), (.12, 1.3, BH - .5), MOSS if k % 2 else HULL, .04)
box(bm, I, (.30, .16, 0), (.12, .14, BH - .6), LILAC)
leaf = finish(bm, "leaf", None)
for y, b in BAYS:
    q = Matrix.Translation((XO, y, BZ))
    put(interior, f"Bay_{b}_Interior", root, q)
    put(field, f"BayField_{b}", root, q @ Matrix.Translation((-.35, 0, 0)))
    bm = bmesh.new()                                                       # door tracks over and under the opening
    for z in (BH / 2 + .42, -BH / 2 - .42):
        box(bm, I, (XO + .45, y, z), (1.0, 2 * BW + .6, .30), COPPER, .05)
    for e in (-1, 1):
        box(bm, I, (XO + .7, y + e * (BW / 2 + .5), BH / 2 + .75), (.5, .5, .3), RED if b == "03" else GREEN)
    finish(bm, f"Bay_{b}_Tracks", root)
    for e, side in ((1, "A"), (-1, "B")):
        m = Matrix.Translation((XO + .42, y, BZ)) @ (I if e > 0 else Matrix.Rotation(math.pi, 4, "X"))
        ob = put(leaf, f"Bay_{b}_Door{side}", root, m)
        p = ob.location.copy()
        animate(ob, "location", [(0, p), (75, p + Vector((0, e * (BW / 2 - .05), 0)))], f"Bay_{b}_Door")
        collider(f"Collision_Bay_{b}_Door{side}", ob, (0, BW / 4, 0), (.6, BW / 2, BH + .4))
    for n, (dx, dy) in enumerate(((3.4, .95), (3.4, -.95), (-3.35, 1.32), (-3.35, -1.32))):         # clamps for the cutter's four feet
        bm = bmesh.new()
        e = math.copysign(1, dy)
        box(bm, I, (0, e * .77, .16), (.56, .34, .28), FRAME, .03)
        box(bm, I, (0, e * .50, .20), (.44, .40, .10), COPPER)
        c = finish(bm, f"Bay_{b}_Clamp_{n + 1}", root, Matrix.Translation((XO - 8.4 + dx, y + dy + e * .45, F)))
        p = c.location.copy()
        animate(c, "location", [(0, p), (30, p - Vector((0, e * .45, 0)))], f"Bay_{b}_Clamps")
        collider(f"Collision_Bay_{b}_Clamp_{n + 1}", c, (0, e * .62, .16), (.58, .66, .30))
    dock = empty(f"Dock_{b}", root)
    marker(f"Dock_{b}_Rest", dock, (XO - 8.4, y, F + 2.73), (-1, 0, 0))
    marker(f"Dock_{b}_Approach", dock, (XO + 34, y, F + 3.6), (-1, 0, 0))
    marker(f"Dock_{b}_Hold", dock, (XO + 80, y, F + 3.6), (-1, 0, 0))
    collider(f"Trigger_{b}", dock, (XO - 8.4, y, 0), (16, BW - .6, BH - .3))
for ob in (interior, field, leaf):
    bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- roof: cargo yard, crane, and the observatory
ROOF = GAP + HT
bm = bmesh.new()
box(bm, I, (0, -44, .12), (40, 22, .24), FRAME, .06)
for x in (-19, 19):
    box(bm, I, (x, -44, .5), (.7, 23, .7), COPPER, .08)
for i in range(6):
    for j in range(3):
        if (i * 5 + j * 3) % 7 == 0:
            continue
        for lvl in range(1 + ((i + j) % 3 == 0)):
            box(bm, I, (-14 + i * 5.6, -51 + j * 6.6, 1.55 + lvl * 2.6), (2.5, 6.0, 2.5), (MOSS, HULL, COPPER)[(i + 2 * j + lvl) % 3], .10)
            box(bm, I, (-14 + i * 5.6, -51 + j * 6.6, 1.55 + lvl * 2.6), (2.56, .30, 2.56), FRAME)
finish(bm, "CargoYard", root, Matrix.Translation((0, 0, ROOF)))
bm = bmesh.new()
for x in (-19, 19):
    for y in (-2, 2):
        beam(bm, I, (x, y, .8), (x, y * .5, 10.5), .7, HULL)
    box(bm, I, (x, 0, 1.0), (1.3, 5.6, .8), FRAME, .1)
for z in (10.5, 12.0):
    beam(bm, I, (-20, 0, z), (20, 0, z), .7, HULL)
for k in range(12):
    beam(bm, I, (-19 + k * 3.2, 0, 10.5), (-17.4 + k * 3.2, 0, 12.0), .25, COPPER)
box(bm, I, (5, 0, 9.9), (2.6, 2.6, 1.0), MOSS, .12)
for x in (4.2, 5.8):
    beam(bm, I, (x, 0, 9.6), (x, 0, 7.6), .12, FRAME)
box(bm, I, (5, 0, 7.5), (2.7, 1.2, .4), COPPER, .06)
box(bm, I, (5, 0, 9.3), (.8, 2.7, .2), LAMP)
halls = bmesh.new()                                                       # reading rotundas and the binders' hall at the after end of the roof
for x, y, r in ((-17, 50, 7.5), (17, 50, 7.5), (-23, -12, 5.0), (23, -12, 5.0)):
    q, s = Matrix.Translation((x, y, 0)), r / 7.5
    lathe(halls, q, [(r + .9, 0), (r + .9, .5), (r, .8), (r, 2.0)], 32, HULL)
    lathe(halls, q, [(r - .25, 1.9), (r - .25, 3.4)], 32, SEAM)
    for k in range(16):
        if k % 5 != 3:
            box(halls, q @ Matrix.Rotation(k * math.pi / 8, 4, "Z"), (r - .2, 0, 2.65), (.12, r * .24, 1.0), LAMP)
    lathe(halls, q, [(r + .1, 3.3), (r + .25, 3.7), (r * .78, 4.7 * s + .9), (r * .45, 5.3 * s + .9)], 32, MOSS)
    lathe(halls, q, [(r * .45, 5.2 * s + .9), (r * .45, 5.9 * s + .9), (r * .25, 6.2 * s + .9), (.001, 6.2 * s + .9)], 24, COPPER)
box(halls, I, (0, 50, 1.6), (18, 9, 3.2), HULL, .5)
box(halls, I, (0, 50, 3.4), (16, 7, .6), MOSS, .2)
for k in range(9):
    box(halls, I, (-7 + k * 1.75, 50, 3.75), (.22, 6.4, .16), COPPER)
    for e in (-1, 1):
        if k % 4 != 2:
            box(halls, I, (-7 + k * 1.75, 50 + e * 4.52, 1.8), (.9, .06, 1.1), LAMP)
for e in (-1, 1):                                                         # covered ways between them
    beam(halls, I, (e * 23, -7, 1.1), (e * 23, 43, 1.1), 1.6, HULL)
    for k in range(9):
        box(halls, I, (e * 23, -4 + k * 5.4, 1.1), (1.75, .3, 1.75), COPPER)
finish(halls, "RoofHalls", root, Matrix.Translation((0, 0, ROOF)))
crane = finish(bm, "CargoCrane", root, Matrix.Translation((0, -51, ROOF)))
p = crane.location.copy()
animate(crane, "location", [(0, p), (120, p + Vector((0, 14, 0)))], "CargoCrane_Travel")
for n, (x, y) in enumerate(((-36, 40), (36, 40))):
    link(bpy.data.objects.new(f"Vault_{len(spots) + 2 + n:02d}", vault.data), root, Matrix.Translation((x, y - 1, ROOF)) @ Matrix.Rotation(math.pi / 2 * 0, 4, "Z")) if False else None

bm = bmesh.new()                                                           # observatory pier: a round reading room under the instrument
lathe(bm, I, [(15, -.3), (15, 1.2), (13.6, 2.4), (13.6, 2.6)], 48, HULL)
lathe(bm, I, [(13.0, 2.5), (13.0, 6.0)], 48, SEAM)
lathe(bm, I, [(14.2, 6.0), (14.2, 6.6), (12.2, 8.2), (7.0, 9.8), (5.0, 10.2), (5.0, 12.6)], 48, MOSS)
for z in (2.55, 6.0):
    lathe(bm, I, [(13.5, z - .15), (14.35, z - .15), (14.35, z + .2), (13.5, z + .2)], 48, COPPER, ring=True)
for k in range(48):
    a = 2 * math.pi * (k + .5) / 48
    lit_pane(bm, axis(13.0 * math.cos(math.pi / 48) * math.cos(a), 13.0 * math.cos(math.pi / 48) * math.sin(a), 4.2, (math.cos(a), math.sin(a), 0)), 1.9 if False else 1.2, 1.2, k % 7 != 3, -.05, .12, .14)
lathe(bm, I, [(5.3, 12.0), (5.3, 12.8)], 40, COPPER)
finish(bm, "ObservatoryPier", root, Matrix.Translation((0, 18, ROOF)))
bm = bmesh.new()                                                           # the boom: telescope at one end, instruments and ballast at the other
lathe(bm, I, [(4.6, 0), (4.6, 2.2), (3.2, 3.4), (3.0, 7.0)], 36, HULL)
TIP = 46.0
for x in (-1.5, 1.5):
    for z in (4.2, 7.0):
        beam(bm, I, (x, -30, z), (x * .8, TIP, z + 3.0), .42, HULL)
for k in range(19):
    y = -28 + k * 4
    z = 4.2 + (y + 30) * 3 / 76
    s_ = -1 if k % 2 else 1
    for x in (-1.4, 1.4):
        beam(bm, I, (x, y, z), (x, y + 4, z + 2.8), .18, FRAME)
        beam(bm, I, (x, y, z), (x, y, z + 2.8), .18, COPPER)
    beam(bm, I, (-1.4 * s_, y, z), (1.4 * s_, y + 4, z), .18, FRAME)
box(bm, I, (0, -29, 5.6), (7.0, 7.0, 5.0), MOSS, .7)
box(bm, I, (0, -29, 5.6), (7.2, 1.0, 5.2), COPPER, .1)
for x in (-2, 0, 2):
    lit_pane(bm, axis(x, -32.5, 6.2, (0, -1, 0)), 1.0, 1.0, True, -.05, .10)
tele = Matrix.Translation((0, TIP + 1, 8.6)) @ Matrix.Rotation(math.radians(-38), 4, "X")
lathe(bm, tele, [(3.6, -9), (4.4, -8), (4.4, 6), (4.9, 7), (4.9, 13), (4.5, 13), (4.5, 7.5), (4.0, -6), (.3, -6.4), (.3, -9)], 40, HULL, ring=True)
for z in (-7.4, -1.5, 6.6, 12.2):
    lathe(bm, tele, [(4.45, z), (5.15, z), (5.15, z + .7), (4.45, z + .7)], 40, COPPER, ring=True)
lathe(bm, tele, [(4.1, -5.2), (2.2, -5.9), (.9, -5.95)], 40, GLASS)
lathe(bm, tele, [(1.0, 9.0), (1.2, 9.4), (1.2, 10.2), (.3, 10.8)], 20, FRAME)
for k in range(3):
    beam(bm, tele @ Matrix.Rotation(k * 2 * math.pi / 3, 4, "Z"), (1.0, 0, 9.8), (4.6, 0, 9.8), .22, FRAME)
lathe(bm, tele, [(4.52, 7.7), (4.52, 8.0), (4.40, 8.0), (4.40, 7.7)], 40, LILAC, ring=True)
beam(bm, I, (-3.9, TIP - 1, 7.6), (3.9, TIP - 1, 7.6), 1.1, FRAME)
boom = finish(bm, "ObservatoryBoom", root, Matrix.Translation((0, 18, ROOF + 12.8)))
animate(boom, "rotation_euler", [(0, Vector((0, 0, 0))), (900, Vector((0, 0, 2 * math.pi)))], "Idle_Observatory", "LINEAR")

# ---- lifeboats and shield emitters round the rims
bm = bmesh.new()
lathe(bm, I, [(1.5, -.3), (1.5, .16), (1.3, .34)], 22, HULL)
lathe(bm, I, [(1.5, -.05), (1.68, -.05), (1.68, .22), (1.5, .22)], 22, COPPER, ring=True)
box(bm, I, (0, 0, .36), (.95, 1.4, .10), COPPER, .03)
box(bm, I, (0, .2, .43), (.34, .34, .05), LAMP)
boat = finish(bm, "boat", None)
n = 0
for z, _ in DECKS:
    for x, y in ((-24, 58), (24, 58), (-24, -62), (24, -62)):
        n += 1
        ob = put(boat, f"Lifeboat_{n:02d}", root, Matrix.Translation((x, y, z - HT - .02)) @ Matrix.Rotation(math.pi, 4, "X"))
        marker(f"Escape_{n:02d}", ob, (0, 0, .45), (0, 0, 1))
bpy.data.objects.remove(boat)
bm = bmesh.new()
for q in along_edge(0, 40, far):
    shield_emitter(bm, q @ Matrix.Translation((0, 3.0, -.15)) @ Matrix.Rotation(math.radians(-40), 4, "X"), 1.0)
emit = finish(bm, "ShieldEmitters_Lower", root, Matrix.Translation((0, 0, -GAP)))
link(bpy.data.objects.new("ShieldEmitters_Upper", emit.data), root, Matrix.Translation((0, 0, GAP)))

# ---------------------------------------------------------------- collision
solid = empty("Collision", root)
for z, label in DECKS:
    if label == "Middle":
        depth = HX - BD
        collider("Collision_Deck_Middle_Core", solid, ((depth - HX) / 2, (Y0 + Y1) / 2, 0), (HX + depth, Y1 - Y0, 2 * HT))
        edges = [Y0, BAYS[0][0] - BW / 2, BAYS[0][0] + BW / 2, BAYS[1][0] - BW / 2, BAYS[1][0] + BW / 2, Y1]
        for k in (0, 2, 4):
            collider(f"Collision_Deck_Middle_Edge_{k // 2 + 1}", solid, (HX - BD / 2, (edges[k] + edges[k + 1]) / 2, 0), (BD, edges[k + 1] - edges[k], 2 * HT))
        for y, b in BAYS:
            for s_, part in ((1, "Roof"), (-1, "Floor")):
                collider(f"Collision_Bay_{b}_{part}", solid, (HX - BD / 2, y, s_ * (BH / 2 + .5)), (BD, BW, 1.0))
    else:
        collider(f"Collision_Deck_{label}", solid, (0, (Y0 + Y1) / 2, z), (2 * HX, Y1 - Y0, 2 * HT))
for n, (x, y) in enumerate(COLUMNS):
    for z, b in BERTHS:
        collider(f"Collision_Column_{n + 1}_{b}", solid, (x, y, z), (10.6, 10.6, SPAN))
collider("Collision_Tower", solid, (0, -85.3, 0), (28, 13.8, 194))
for e, side in ((-1, "Star"), (1, "Port")):
    collider(f"Collision_Tower_Front_{side}", solid, (e * 7.42, -76.1, 0), (13.16, 4.6, 194))
for n, (a, c) in enumerate(((-97, -GAP / 2 - 1.0), (-GAP / 2 + 1.04, GAP / 2 - 1.0), (GAP / 2 + 1.04, 97))):
    collider(f"Collision_Tower_Front_{n + 1}", solid, (0, -76.1, (a + c) / 2), (1.68, 4.6, c - a))
collider("Collision_Observatory", solid, (0, 18, ROOF + 6), (28, 28, 12))
for n, (x, y, r, h) in enumerate(((-17, 50, 16.8, 7), (17, 50, 16.8, 7), (-23, -12, 11.8, 5), (23, -12, 11.8, 5), (0, 50, 18, 4))):
    collider(f"Collision_RoofHall_{n + 1}", solid, (x, y, ROOF + h / 2), (r, r if n < 4 else 9, h))
for e, side in ((-1, "Star"), (1, "Port")):
    collider(f"Collision_CoveredWay_{side}", solid, (e * 23, 18, ROOF + .95), (1.75, 48, 1.9))
collider("Collision_CargoYard", solid, (0, -44, ROOF + 2.5), (40, 23, 5))
collider("Collision_Boom", boom, (0, 8, 6.5), (5, 90, 9))
for n, p in enumerate([(36, -26, -0 + HT)] + spots):
    collider(f"Collision_Vault_{n + 1:02d}", solid, Vector(p) + Vector((0, 0, 1.3)), (9.6, 18, 5.2))
export(root, "open_stacks.glb")
parts = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]
total, sizes = 0, []
for o in parts:
    o.data.calc_loop_triangles()
    total += len(o.data.loop_triangles)
    sizes.append((len(o.data.loop_triangles), o.name))
print("TRIANGLES station", total, "materials", len({m.name for o in parts for m in o.data.materials}), sorted(sizes, reverse=True)[:12])

# ---------------------------------------------------------------- the real ship and cutter, brought in only to check and to render


def bring(filename, label):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, filename))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = True
        if o.animation_data:
            o.animation_data.action = None
        if o.name.startswith(("Collision", "Trigger")):
            o.hide_render = True
    holder = empty(label)
    for o in new:
        if o.parent is None:
            o.parent = holder
    bpy.context.view_layer.update()
    return holder, [o for o in new if o.type == "MESH" and not o.hide_render]


def twin(holder, label):
    """A second copy that shares the first one's meshes."""
    made = {holder: empty(label)}
    for o in holder.children_recursive:
        c = o.copy()
        c.animation_data_clear()
        bpy.context.collection.objects.link(c)
        made[o] = c
    for o, c in made.items():
        if o is not holder:
            c.parent = made[o.parent]
            c.matrix_parent_inverse = o.matrix_parent_inverse
            c.matrix_basis = o.matrix_basis
    return made[holder]


def tree(o):
    return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])


def play(*clips, frame=151):
    for o in root.children_recursive:
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = t.name not in clips
        if o.animation_data:
            o.update_tag()
    for o, b in RESTING.items():
        o.matrix_basis = b
    scene.frame_set(frame)
    bpy.context.view_layer.update()


RESTING = {o: o.matrix_basis.copy() for o in root.children_recursive if o.animation_data}
ship, ship_parts = bring("second_memory.glb", "Berthed ship")
craft, craft_parts = bring("margin_note.glb", "Docked cutter")
stage_ = [o for o in parts if not o.name.startswith("BayField")]


def hull_cloud(obs, holder):
    inv = holder.matrix_world.inverted()
    return np.concatenate([np.array([inv @ (o.matrix_world @ v.co) for v in list(o.data.vertices)[::3]]) for o in obs])


def nearest(cloud, pose, trees, every=9):
    best = (1e9, "")
    for p in cloud[::every]:
        q = pose @ Vector(p)
        for name, t in trees:
            hit = t.find_nearest(q, best[0])
            if hit[0] is not None and hit[3] < best[0]:
                best = (hit[3], name)
    return best


for holder, obs, b, pts, doors in ((ship, ship_parts, "01", 9, ()), (craft, craft_parts, "03", 12, ("Bay_03_Door",))):
    play(*doors)
    trees, moving_trees = [(o.name, tree(o)) for o in stage_], None
    poses = [bpy.data.objects[f"Dock_{b}_{k}"].matrix_world.copy() for k in ("Hold", "Approach", "Rest")]
    hits = set()
    for a, c in zip(poses, poses[1:]):
        for k in range(pts + 1):
            holder.matrix_world = a.lerp(c, k / pts)
            bpy.context.view_layer.update()
            for o in obs:
                t = tree(o)
                hits |= {(round(k / pts, 2), o.name, n) for n, s in trees if t.overlap(s)}
    print("DOCK", b, "flight path overlaps:", sorted(hits)[:8] or "none")
    holder.matrix_world = poses[-1]
    bpy.context.view_layer.update()
    print("DOCK", b, "least room at rest: %.1f m from %s" % nearest(hull_cloud(obs, holder), holder.matrix_world, trees))
play("Berth_01_Gangway", "Berth_01_Clamps", "Berth_01_ServiceArms")
ship.matrix_world = bpy.data.objects["Dock_01_Rest"].matrix_world
bpy.context.view_layer.update()
collar = next(o for o in ship.children_recursive if o.name.split(".")[0] == "Port_01")
print("GANGWAY to the ship's Port_01: %.3f m" % (collar.matrix_world.translation - bpy.data.objects["Berth_01_Port"].matrix_world.translation).length)
ship_trees = [(o.name, tree(o)) for o in ship_parts]
for o in stage_:
    if o.name.startswith("Berth_01"):
        t = tree(o)
        touch = [n for n, s in ship_trees if t.overlap(s)]
        gap = min((s.find_nearest(o.matrix_world @ v.co)[3] or 1e9 for v in list(o.data.vertices)[::4] for _, s in ship_trees), default=9) if "Pad" in o.name else None
        if touch or gap is not None:
            print("  ", o.name, "touches", touch, "" if gap is None else "gap %.2f m" % gap)

# ---------------------------------------------------------------- presentation, not exported
with bpy.data.libraries.load(os.path.join(HERE, "second_memory.blend")) as (src, dst):
    dst.worlds = ["Space"]
scene.world = dst.worlds[0]


def sun(toward, energy, color, angle=2):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy, d.color, d.angle = energy, color, math.radians(angle)
    link(bpy.data.objects.new("Sun", d)).rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()


sun((-.80, -.30, -.50), 3.6, (1, .93, .82))
sun((.75, -.20, .05), 1.8, (.55, .72, 1))
sun((-.6, -.2, .75), 1.0, (.55, .62, .95), 30)
sun((-.5, -.8, .05), 1.1, (.8, .82, 1), 30)
for y, _ in BAYS:
    d = bpy.data.lights.new("Bay lamp", "AREA")
    d.energy, d.color, d.size = 900, (1, .80, .58), 8
    link(bpy.data.objects.new("Bay lamp", d), matrix=Matrix.Translation((HX - 9, y, 3.2)))
scene.use_nodes = True
ct = scene.node_tree
layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
glare = ct.nodes.new("CompositorNodeGlare")
glare.glare_type = "BLOOM"
for key, val in (("Threshold", 1.2), ("Strength", .25), ("Size", .4)):
    if key in glare.inputs:
        glare.inputs[key].default_value = val
ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
cam.data.clip_end = 6000
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (800, 450)
craft.matrix_world = bpy.data.objects["Dock_03_Rest"].matrix_world
second = twin(ship, "Second ship")
second.matrix_world = bpy.data.objects["Dock_02_Rest"].matrix_world
ALL = ("Berth_01_Door", "Berth_02_Door", "Berth_01_Gangway", "Berth_01_Clamps", "Berth_01_ServiceArms", "Berth_02_Gangway", "Berth_02_Clamps", "Berth_02_ServiceArms", "Bay_03_Door", "Bay_04_Door")
play()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "open_stacks.blend"))


def shot(name, loc, target, lens, clips, visitors, up=(0, 0, 1)):
    if VIEWS and name not in VIEWS:
        return
    play(*clips)
    for o in [*ship.children_recursive, *second.children_recursive, *craft.children_recursive]:
        if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")):
            o.hide_render = not visitors
    b = (Vector(loc) - Vector(target)).normalized()
    s_ = Vector(up).cross(b).normalized()
    cam.matrix_world = Matrix.Translation(loc) @ Matrix((s_, b.cross(s_), b)).transposed().to_4x4()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


shot("15_station_hero", (318, 150, 96), (0, -9, 4), 31, ("Bay_03_Door", "Bay_04_Door", "Idle_Observatory"), False)
shot("16_station_top", (0, -8, 700), (0, -8, 0), 62, ("Bay_03_Door",), False, up=(0, 1, 0))
shot("17_station_docked", (390, 375, 95), (0, -8, 6), 50, ALL, True)
shot("18_station_berth", (30, 150, 46), (0, -20, 32), 30, (), False)
print("BUILD OK")
