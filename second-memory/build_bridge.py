"""Builds the bridge of the Second Memory: a two-level reading room in the bow, behind a tall window that looks straight ahead.

Run:  blender --background --factory-startup --python build_bridge.py -- [--final]
Needs build_ship.py (shared modelling kit) and lorune_crew.blend beside it.

Writes second_memory_bridge.blend, second_memory_bridge.glb and renders/12 to 14.
Metres, origin on the floor at the centre, bow along -Y. In the ship's own coordinates the origin sits at the empty
Bridge_01; the empty Ship_Origin marks the ship's origin as seen from here. The window itself is shared with the hull:
kit.bridge_window builds both.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ship as kit
from build_ship import box, beam, lathe, finish, animate, collider, empty, export, link, axis, I
from build_ship import HULL, MOSS, COPPER, FRAME, SEAM, LAMP, LILAC

FULL = "--final" in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
kit.make_materials()
kit.MATS += [kit.material("Window glass", (.20, .24, .32), rough=.05, alpha=.05), kit.material("Deck", (.075, .085, .070), rough=.8),
             kit.material("Seat cloth", (.16, .20, .09), rough=.9), kit.material("Record spines", (.36, .30, .20), rough=.7)]
kit.MATS[-4].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .08       # coated glass: no lamp glare over the stars
CLEAR, DECK, CLOTH, SPINE = range(len(kit.MATS) - 4, len(kit.MATS))
BASE = empty("SecondMemoryBridge")                 # the bridge looks along -Y; its parts are laid out looking along +X
TURN = Matrix.Rotation(-math.pi / 2, 4, "Z")
room = empty("Bridge_Room", BASE)
room.matrix_basis = TURN
empty("Ship_Origin", BASE, -Vector(kit.BRIDGE))
XB, YE, H = -5.0, 4.2, 4.7                         # back wall, end walls, ceiling
T1, T2 = .45, 1.20                                 # second row of desks, mezzanine
MZ, ROW2 = -2.15, .45                              # mezzanine edge, front edge of the second tier


wall_x = kit.bridge_x                              # inner face of the bow, the same curve as the hull outside
WIN = kit.WINDOW_POSTS[-1]


# ---------------------------------------------------------------- shell
bm = bmesh.new()


def end_wall(x0, y):
    """Side wall from x0 forward to the curve of the bow."""
    zs_ = [0, .1, .22, .5, .95, 1.6, 2.4, 3.2, 3.85, 4.3, 4.58, H]
    ring = [(x0, 0), *((wall_x(z) + .05, z) for z in zs_), (x0, H)]
    a, b = ([bm.verts.new((x, y + d, z)) for x, z in ring] for d in (-.08, .08))
    for k in range(len(a)):
        bm.faces.new((a[k], a[(k + 1) % len(a)], b[(k + 1) % len(a)], b[k])).material_index = HULL
    for end in (a, b):
        bm.faces.new(end).material_index = HULL


box(bm, I, (-.65, 0, -.04), (9.1, 2 * YE + .3, .08), DECK)              # thin plates: the hull closes in quickly toward the bow
box(bm, I, (-.55, 0, H + .04), (9.2, 2 * YE + .3, .08), HULL)
box(bm, I, (XB - .08, 0, H / 2), (.16, 2 * YE + .3, H), HULL)
DOORS = ((-3.95, T2), (3.05, 0))                   # x, floor height; both in the aft wall
for e in (-1, 1):
    y = e * (YE + .08)
    if e < 0:
        end_wall(XB, y)
    else:
        xs = [XB, DOORS[0][0] - .62, DOORS[0][0] + .62, DOORS[1][0] - .62, DOORS[1][0] + .62, 5.0]
        end_wall(xs[4], y)
        for a, b in ((0, 1), (2, 3)):
            box(bm, I, ((xs[a] + xs[b]) / 2, y, H / 2), (xs[b] - xs[a], .16, H), HULL)
        for x, z in DOORS:
            box(bm, I, (x, y, (z + 2.2 + H) / 2), (1.24, .16, H - z - 2.2), HULL)
            if z:
                box(bm, I, (x, y, z / 2), (1.24, .16, z), HULL)
    box(bm, I, (0, e * (YE - .015), 1.05 if e < 0 else 3.72), (7.4, .04, .10), COPPER)        # trim lines
    box(bm, I, (0, e * (YE - .015), 3.9), (7.4, .05, .06), LILAC)
finish(bm, "Shell", room)
bm = bmesh.new()                                   # wall panels, air returns and lockers, so the end walls are worked in
for e in (-1, 1):
    y = e * (YE - .02)
    for k in range(4):
        x = -1.9 + k * 1.15
        box(bm, I, (x, y, 2.78), (1.05, .05, 1.36), MOSS if k % 2 else HULL, .02)
        for b in (-.44, .44):
            box(bm, I, (x + b, y - e * .03, 2.78), (.03, .02, 1.1), COPPER)
        if k in (0, 3):
            for v in range(6):
                box(bm, I, (x, y - e * .03, 2.40 + v * .06), (.6, .02, .025), SEAM)
        else:
            box(bm, I, (x, y - e * .03, 2.80), (.56, .02, .76), SEAM)
            for v in range(5):                     # each generation's line, left by the families who sailed in her
                box(bm, I, (x - .04 * (v % 3), y - e * .042, 2.56 + v * .12), (.40 - .05 * (v % 2), .008, .014), LILAC)
finish(bm, "WallPanels", room)

# ---- hull side: solid ends, five frames and two bars, matching the outside
bm = bmesh.new()
zs = [0, .22, .5, .95, 1.6, 2.4, 3.2, 3.85, 4.3, 4.58, H]


def strip(y0, y1, a, b, mat, off=0.0):
    bm.faces.new([bm.verts.new((wall_x(z) + off, y, z)) for y, z in ((y0, a), (y1, a), (y1, b), (y0, b))]).material_index = mat


for a, b in zip(zs, zs[1:]):
    for e in (-1, 1):
        for off in (0, .10):
            strip(*sorted((e * WIN, e * (YE + .15))), a, b, HULL, off)
    if a < .22 or b > 4.58:
        for off in (0, .10):
            strip(-WIN, WIN, a, b, HULL, off)
glass = bmesh.new()
kit.bridge_window(bm, glass, I, CLEAR)
finish(bm, "WindowFrames", room)
bm = glass
finish(bm, "WindowGlass", room)

# ---- structure and light
bm = bmesh.new()
for y in (-2.8, 0, 2.8):                           # ceiling ribs, back-wall ribs and the lamps between them
    box(bm, I, (-.2, y, H - .10), (9.4, .22, .20), HULL, .04)
    box(bm, I, (-.2, y, H - .215), (9.4, .07, .03), COPPER)
for y in (-3.55, -1.4, 1.4, 3.55):
    for x in (-3.4, -.6, 2.0):
        box(bm, I, (x, y, H - .02), (1.9, .34, .05), FRAME)
        box(bm, I, (x, y, H - .04), (1.75, .20, .05), LILAC if x < 2 else LAMP)
for y in (-2.1, 2.1):                              # vents
    for k in range(7):
        box(bm, I, (3.1 + k * .11, y, H - .03), (.05, .8, .06), FRAME)
finish(bm, "CeilingFrames", room)

# ---- tiers, steps, mezzanine with map drawers in its face
bm = bmesh.new()
box(bm, I, ((ROW2 + MZ) / 2, 0, T1 / 2), (ROW2 - MZ, 2 * 2.95, T1), DECK)
box(bm, I, ((MZ + XB) / 2, 0, T2 - .08), (MZ - XB, 2 * YE, .16), DECK)
box(bm, I, (MZ - .32, 0, (T2 - .16) / 2), (.6, 2 * 2.95, T2 - .16), MOSS)
box(bm, I, (ROW2 + .012, 0, T1 - .03), (.03, 5.9, .05), LAMP)
box(bm, I, (MZ + .012, 0, T2 - .05), (.03, 5.9, .05), LAMP)
for e in (-1, 1):                                  # stairs along both end walls, 1.2 m wide
    n = 6
    for k in range(n):
        x0, z = 1.35 - k * .58, T2 * (k + 1) / n
        box(bm, I, ((x0 + MZ - .1) / 2 if k < n - 1 else (x0 + MZ) / 2, e * 3.575, z - T2 / n / 2), (x0 - MZ + (.1 if k < n - 1 else 0), 1.25, T2 / n), DECK)
        box(bm, I, (x0 - .02, e * 3.575, z - .012), (.05, 1.2, .03), COPPER)
        box(bm, I, (x0 + .004, e * 3.575, z - .07), (.012, 1.0, .03), LAMP)
finish(bm, "Tiers", room)
bm = bmesh.new()
for k in range(8):                                 # shallow map drawers opening toward the second row
    for j in range(3):
        y, z = -2.55 + k * .73, .56 + j * .17
        box(bm, I, (MZ - .01, y, z), (.05, .68, .15), HULL, .012)
        box(bm, I, (MZ + .03, y, z), (.03, .20, .025), COPPER)
finish(bm, "MapDrawers", room)

# ---- record shelves: cases of every age, held by retaining bars
shelves = bmesh.new()
import random
rnd = random.Random(28)
for bay in range(4):
    y0 = -2.96 + bay * 1.5
    for yy in (y0 - .02, y0 + 1.44):
        box(shelves, I, (XB + .22, yy, T2 + 1.32), (.44, .05, 2.64), HULL)
    for lvl in range(6):
        z = T2 + .10 + lvl * .43
        box(shelves, I, (XB + .22, y0 + .71, z), (.42, 1.42, .035), COPPER)
        y = y0 + .04
        while y < y0 + 1.30 and lvl < 6:
            w, h = rnd.uniform(.035, .10), rnd.uniform(.24, .34)
            if rnd.random() < .10:
                y += w
                continue
            mat = rnd.choice((SPINE, SPINE, MOSS, HULL, COPPER))
            box(shelves, I, (XB + .20, y + w / 2, z + .02 + h / 2), (.28, w - .006, h), mat, .006)
            box(shelves, I, (XB + .345, y + w / 2, z + .02 + h * .75), (.006, w * .6, .02), COPPER if mat != COPPER else HULL)
            y += w
        beam(shelves, I, (XB + .42, y0, z + .20), (XB + .42, y0 + 1.42, z + .20), .018, FRAME)
        box(shelves, I, (XB + .40, y0 + .71, z + .40), (.03, 1.36, .012), LILAC)
finish(shelves, "RecordShelves", room)


# ---------------------------------------------------------------- stations; built facing -Y, then turned to face the window
def facing(x, y, z, deg=90):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(deg), 4, "Z")


def desk_mesh():
    bm = bmesh.new()
    slope = Matrix.Translation((0, -.60, .80)) @ Matrix.Rotation(math.radians(-14), 4, "X")
    box(bm, slope, (0, 0, 0), (1.46, .66, .05), HULL, .015)
    box(bm, slope, (0, 0, .027), (1.36, .56, .012), SEAM)
    box(bm, slope, (0, .325, .012), (1.46, .03, .05), COPPER, .01)
    for e in (-1, 1):
        box(bm, I, (e * .68, -.66, .37), (.07, .44, .74), HULL, .02)
        box(bm, I, (e * .68, -.66, .03), (.12, .56, .06), COPPER, .015)
        lathe(bm, slope @ Matrix.Translation((e * .56, .12, .03)), [(.045, 0), (.045, .025), (.036, .04), (.012, .042)], 18, COPPER)       # turning controls
        for k in range(6):                         # one key for every finger
            box(bm, slope, (e * (.20 + k * .048), .20, .04), (.036, .060, .022), HULL if k % 2 else MOSS, .005)
        for k in range(4):
            box(bm, slope, (e * .60, -.20 + k * .055, .04), (.05, .03, .02), FRAME, .004)
            lathe(bm, slope @ Matrix.Translation((e * .60, -.20 + k * .055, .05)), [(.007, 0), (.005, .035)], 8, COPPER)
    box(bm, I, (0, -.93, .55), (1.40, .05, .62), MOSS, .015)
    box(bm, I, (0, -.955, .80), (1.2, .02, .03), LILAC)
    beam(bm, I, (-.62, -.98, .92), (.62, -.98, .92), .035, COPPER)       # grab rail along the desk's far edge
    return finish(bm, "Desk", None)


def seat_mesh():
    bm = bmesh.new()
    lathe(bm, I, [(.24, 0), (.24, .03), (.07, .06), (.06, .33), (.16, .36)], 20, FRAME)
    box(bm, I, (0, -.03, .385), (.46, .46, .07), CLOTH, .03)
    back = Matrix.Translation((0, .205, .74)) @ Matrix.Rotation(math.radians(-6), 4, "X")
    box(bm, back, (0, 0, 0), (.42, .06, .62), CLOTH, .025)
    box(bm, back, (0, .045, 0), (.46, .04, .68), HULL, .02)
    box(bm, back, (0, .07, .10), (.10, .02, .30), COPPER, .008)
    beam(bm, I, (0, .19, .36), (0, .24, .56), .07, FRAME)
    for e in (-1, 1):                              # restraint straps parked against the seat back
        box(bm, back, (e * .12, -.034, .02), (.045, .010, .58), SEAM)
        box(bm, back, (e * .12, -.040, .16), (.055, .012, .05), COPPER)
    return finish(bm, "Seat", None)


desk, seat = desk_mesh(), seat_mesh()
STATIONS = [("Sky", 2.35, -1.8, 0), ("Helm", 2.35, 0, 0), ("Wards", 2.35, 1.8, 0), ("Drive", -.95, -1.05, T1), ("Voices", -.95, 1.05, T1)]
STATIONS = [(n, x - (.75 if z == 0 else 0), y, z) for n, x, y, z in STATIONS]
seats = []
for n, (name, x, y, z) in enumerate(STATIONS):
    m = facing(x, y, z)
    link(bpy.data.objects.new(f"Desk_{name}", desk.data), room, m)
    link(bpy.data.objects.new(f"Chair_{name}", seat.data), room, m)
    bm = bmesh.new()                               # each desk's own displays, abstract and wordless
    slope = Matrix.Translation((0, -.60, .80)) @ Matrix.Rotation(math.radians(-14), 4, "X")
    for k in range(9):
        if n == 0:                                 # sky: rings round a point
            lathe(bm, slope @ Matrix.Translation((0, -.07, .034)), [(.03 + k * .014, 0), (.033 + k * .014, 0), (.033 + k * .014, .003), (.03 + k * .014, .003)], 26, LILAC, ring=True) if k % 2 == 0 else None
        elif n == 1:                               # helm: a course line between bars
            box(bm, slope, (-.24 + k * .06, -.07 + .05 * math.sin(k * .8), .035), (.045, .010, .004), LILAC)
            box(bm, slope, (-.24 + k * .06, -.20, .035), (.006, .03 + .02 * (k % 3), .004), LAMP)
        elif n == 2:                               # wards: the shield as eight panes
            a = k * math.pi / 4.5
            box(bm, slope @ Matrix.Translation((.13 * math.cos(a), -.07 + .10 * math.sin(a), .035)), (0, 0, 0), (.045, .03, .004), LILAC if k != 3 else LAMP)
        elif n == 3:                               # drive: columns
            box(bm, slope, (-.24 + k * .06, -.17 + .05 * (1 + k % 4) / 2, .035), (.034, .05 * (1 + k % 4), .004), LILAC if k % 3 else LAMP)
        else:                                      # voices: two lines answering one another
            for s_ in (-1, 1):
                box(bm, slope, (-.24 + k * .06, -.07 + s_ * (.03 + .02 * ((k * 3 + s_) % 4)), .035), (.04, .008, .004), LILAC if s_ > 0 else LAMP)
    finish(bm, f"Display_{name}", room, m)
    s = empty(f"Seat_{n + 1:02d}", room)
    s.matrix_basis = Matrix.Translation((0, 0, .022)) @ m      # so soles and palms rest on floor and desk
    seats.append((s, name))
    collider(f"Collision_Desk_{name}", room, (0, -.66, .45), (1.48, .66, .95), m)
    collider(f"Collision_Chair_{name}", room, (0, .05, .45), (.48, .56, .90), m)
bpy.data.objects.remove(desk)
bpy.data.objects.remove(seat)

# ---- mezzanine: the Reader's lectern and the Keeper's chart table, with a rail over the desks below
stands = []
for n, (y, name) in enumerate(((0, "Reader"), (1.75, "Keeper"))):
    m = facing(-3.35, y, T2)
    bm = bmesh.new()
    lathe(bm, Matrix.Translation((0, -.52, 0)), [(.22, 0), (.22, .04), (.07, .10), (.06, .94), (.14, 1.0)], 20, HULL)
    top = Matrix.Translation((0, -.50, 1.04)) @ Matrix.Rotation(math.radians(-18), 4, "X")
    w = .62 if name == "Reader" else 1.10
    box(bm, top, (0, 0, 0), (w, .42, .05), MOSS, .015)
    box(bm, top, (0, 0, .027), (w - .08, .34, .010), SEAM)
    box(bm, top, (0, .21, .015), (w, .03, .05), COPPER, .01)
    for k in range(6):
        box(bm, top, (-w * .36 + k * w * .144, .13, .036), (.034, .045, .02), HULL, .004)
        box(bm, top, (-w * .30 + (k % 2) * .02, -.13 + k * .034, .034), (w * (.20 + .06 * (k % 3)), .008, .004), LILAC)
        box(bm, top, (w * .20, -.13 + k * .034, .034), (w * (.16 + .05 * (k % 2)), .008, .004), LAMP if k == 2 else LILAC)
    finish(bm, f"Lectern_{name}", room, m)
    s = empty(f"Stand_{n + 1:02d}", room)
    s.matrix_basis = m
    stands.append(s)
    collider(f"Collision_Lectern_{name}", room, (0, -.5, .55), (w, .45, 1.1), m)
s = empty("Stand_03", room)                        # the reading place at the glass: anyone may stand here and look
s.matrix_basis = facing(3.55, 0, 0)
stands.append(s)
bm = bmesh.new()
for z in (.55, 1.02):
    beam(bm, I, (MZ - .10, -2.95, T2 + z), (MZ - .10, 2.95, T2 + z), .045, COPPER)
for k in range(9):
    beam(bm, I, (MZ - .10, -2.95 + k * .7375, T2), (MZ - .10, -2.95 + k * .7375, T2 + 1.02), .04, FRAME)
for e in (-1, 1):                                  # stair and wall handrails
    beam(bm, I, (1.35, e * 4.12, 1.0), (MZ, e * 4.12, T2 + .95), .045, COPPER)
    for x, z in ((1.2, 1.03), (-.4, 1.55), (-2.0, 2.10)):
        beam(bm, I, (x, e * 4.12, z), (x, e * 4.2, z), .035, FRAME)
beam(bm, I, (4.72, -3.5, .95), (4.72, 3.5, .95), .045, COPPER)
finish(bm, "Rails", room)

# ---------------------------------------------------------------- moving parts
for n, (x, z) in enumerate(DOORS):
    bm = bmesh.new()
    y = YE + .02
    for e in (-1, 1):
        box(bm, I, (x + e * .67, y - .03, z + 1.12), (.12, .22, 2.36), COPPER, .02)
    box(bm, I, (x, y - .03, z + 2.27), (1.46, .22, .14), COPPER, .02)
    box(bm, I, (x, y - .15, z + 2.27), (.8, .03, .05), LAMP)
    box(bm, I, (x + .86, y - .04, z + 1.15), (.12, .04, .18), FRAME, .01)
    box(bm, I, (x + .86, y - .065, z + 1.18), (.07, .02, .05), LILAC)
    finish(bm, f"DoorFrame_{n + 1:02d}", room)
    for e, side in ((-1, "A"), (1, "B")):          # two pressure leaves part along the wall's thickness
        bm = bmesh.new()
        box(bm, I, (e * .305, 0, 1.1), (.61, .08, 2.2), HULL, .02)
        box(bm, I, (e * .32, -.045, 1.1), (.40, .02, 1.9), MOSS, .008)
        box(bm, I, (e * .035, -.045, 1.1), (.05, .03, 2.16), COPPER)
        box(bm, I, (e * .32, -.06, 1.62), (.18, .02, .30), FRAME)
        box(bm, I, (e * .32, -.066, 1.62), (.13, .02, .25), LAMP)
        leaf = finish(bm, f"Door_{n + 1:02d}{side}", room, Matrix.Translation((x, YE + .10, z)))
        p = leaf.location.copy()
        animate(leaf, "location", [(0, p), (24, p + Vector((e * .60, 0, 0)))], f"Door_{n + 1:02d}_Open")
        collider(f"Collision_Door_{n + 1:02d}{side}", leaf, (e * .305, 0, 1.1), (.61, .10, 2.2))
bm = bmesh.new()                                   # shade rails, and the slats that ride down them
for y in (-WIN - .08, WIN + .08):
    for a, b in zip(zs, zs[1:]):
        beam(bm, I, (wall_x(a) - .24, y, a), (wall_x(b) - .24, y, b), .05, COPPER)
box(bm, I, (wall_x(4.5) - .40, 0, 4.52), (.50, 2 * WIN + .3, .22), HULL, .04)
box(bm, I, (wall_x(4.5) - .655, 0, 4.46), (.02, 2 * WIN, .04), LILAC)
finish(bm, "ShadeHousing", room)
bm = bmesh.new()
box(bm, I, (0, 0, 0), (.025, 2 * WIN + .06, .40), MOSS, .008)
box(bm, I, (-.016, 0, -.18), (.012, 2 * WIN, .03), COPPER)
proto = finish(bm, "Slat", None)
for k in range(11):
    slat = link(bpy.data.objects.new(f"Shade_{k + 1:02d}", proto.data), room)
    z = .42 + k * .385
    tilt = math.atan2(wall_x(z + .15) - wall_x(z - .15), .30)
    up, down = Vector((wall_x(4.5) - .62 + k * .040, 0, 4.52)), Vector((wall_x(z) - .24, 0, z))
    slat.location = up
    for f, p, a in ((1, up, 0), (11, up, 0), (61, down, tilt)):              # position and tilt share one action
        slat.location, slat.rotation_euler = p, (0, a, 0)
        slat.keyframe_insert("location", frame=f)
        slat.keyframe_insert("rotation_euler", frame=f)
    slat.location, slat.rotation_euler = up, (0, 0, 0)
    ad = slat.animation_data
    act, slot = ad.action, ad.action_slot
    act.name = f"Shade_Close_{slat.name}"
    track = ad.nla_tracks.new()
    track.name = "Shade_Close"
    st = track.strips.new("Shade_Close", 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None
bpy.data.objects.remove(proto)

# ---- simple collision for the room
for name, c, s in (("Floor", (-.5, 0, -.05), (9, 8.6, .1)), ("Sill", (4.05, 0, .55), (.2, 8.6, 1.1)), ("TierOne", ((ROW2 + MZ) / 2, 0, T1 / 2), (ROW2 - MZ, 5.9, T1)), ("Mezzanine", ((MZ + XB) / 2, 0, T2 / 2), (MZ - XB, 8.4, T2)),
                   ("Ceiling", (-.55, 0, H + .04), (9.2, 8.6, .08)), ("BackWall", (XB + .16, 0, H / 2), (.6, 8.4, H)), ("BowWall", (-.4, -YE - .1, H / 2), (9.2, .2, H)),
                   ("Window", (4.98, 0, H / 2), (.2, 8.4, 3.4)), ("MezzanineRail", (MZ - .1, 0, T2 + .55), (.08, 5.9, 1.1)),
                   ("AftWall_1", (-4.79, YE + .1, H / 2), (.42, .2, H)), ("AftWall_2", (-.45, YE + .1, H / 2), (5.74, .2, H)), ("AftWall_3", (3.935, YE + .1, H / 2), (.53, .2, H))):
    collider("Collision_" + name, room, c, s)
for e, side in ((-1, "Bow"), (1, "Aft")):          # stairs as one ramp each
    run, rise = 1.35 - MZ, T2
    collider(f"Collision_Stairs_{side}", room, (0, 0, -.1), (math.hypot(run, rise), 1.25, .2),
             Matrix.Translation(((1.35 + MZ) / 2, e * 3.575, rise / 2)) @ Matrix.Rotation(math.atan2(rise, run), 4, "Y"))
export(BASE, "second_memory_bridge.glb")

# ---------------------------------------------------------------- presentation, not exported
parts = [o for o in room.children_recursive if o.type == "MESH" and not o.hide_render]
total = 0
for o in parts:
    o.data.calc_loop_triangles()
    total += len(o.data.loop_triangles)
print("TRIANGLES bridge", total, "materials", len({m.name for o in parts for m in o.data.materials}))
for o in room.children_recursive:
    if o.animation_data:
        for t in o.animation_data.nla_tracks:
            t.mute = True

with bpy.data.libraries.load(os.path.join(HERE, "lorune_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("Lorune", "LoruneRig")]
    dst.actions = [n for n in src.actions if n in ("Idle", "Seated")]
rig = {o.name: o for o in dst.objects}
acts = {a.name: a for a in dst.actions}
for o in dst.objects:
    link(o) if o.name == "LoruneRig" else bpy.context.collection.objects.link(o)
crew = {}
arm = rig["LoruneRig"]
for t in arm.animation_data.nla_tracks:
    t.mute = True
for spot, clip, f in [(s, "Seated", 1 + 20 * k) for k, (s, _) in enumerate(seats)] + [(s, "Idle", 1 + 30 * k) for k, s in enumerate(stands)]:
    arm.animation_data.action = acts[clip]
    arm.animation_data.action_slot = acts[clip].slots[0]
    scene.frame_set(f)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(rig["Lorune"].evaluated_get(bpy.context.evaluated_depsgraph_get()))
    crew[spot.name] = link(bpy.data.objects.new("Crew at " + spot.name, me), matrix=spot.matrix_world.copy())
rig["Lorune"].hide_render = True
scene.frame_set(1)

# fit check: no crew member may pass through furniture, and the eye lines to the window must be clear
from mathutils.bvhtree import BVHTree


def tree(o):
    return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])


bpy.context.view_layer.update()
solid = {o.name: tree(o) for o in parts if o.name != "WindowGlass"}
for o in crew.values():                            # soles rest exactly on the floor, so test 4 mm above it
    o.location.z += .004
bpy.context.view_layer.update()
people = {k: tree(o) for k, o in crew.items()}
for o in crew.values():
    o.location.z -= .004
bpy.context.view_layer.update()
print("FIT:", sorted((k, n) for k, t in people.items() for n, s in solid.items() if s.overlap(t)) or "no contact")
for k, spot in [(s.name, s) for s, _ in seats] + [(s.name, s) for s in stands]:
    eye = spot.matrix_world @ Vector((0, -.17, 1.512 - (.395 if k.startswith("Seat") else 0)))
    seen = 0
    for y in (-2.4, -.8, .8, 2.4):
        for z in (1.4, 2.0, 2.6, 3.2):
            d = TURN @ Vector((wall_x(z) - .3, y, z)) - eye
            seen += not any(t.ray_cast(eye, d.normalized(), d.length)[0] for n, t in [*solid.items(), *((a, b) for a, b in people.items() if a != k)])
    print("VIEW", k, f"{seen}/16 window points clear")

world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
nt = world.node_tree
coord, vor, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
vor.inputs["Scale"].default_value = 110
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .030, (.9, .9, 1, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .055, (.005, .007, .014, 1)
nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], nt.nodes["Background"].inputs["Color"])


def lamp(loc, energy, size, color, toward=(0, 0, -1)):
    d = bpy.data.lights.new("Lamp", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = link(bpy.data.objects.new("Lamp", d))
    o.location, o.rotation_euler = TURN @ Vector(loc), (TURN @ Vector(toward)).to_track_quat("-Z", "Y").to_euler()


for y in (-2.4, 2.4):
    lamp((-3.4, y, 4.4), 110, 1.6, (.80, .72, 1))
    lamp((-.6, y, 4.4), 110, 1.6, (.86, .78, 1))
    lamp((2.3, y, 4.4), 120, 1.6, (1, .86, .70))
lamp((4.6, 0, 3.4), 130, 3, (.75, .82, 1), (-1, 0, -.35))
sun = link(bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")))
sun.data.energy, sun.data.color = 1.5, (1, .92, .80)
sun.rotation_euler = (TURN @ Vector((-.8, .45, -.45))).to_track_quat("-Z", "Y").to_euler()
cam = link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
cam.data.clip_start = .03
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (800, 450)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "second_memory_bridge.blend"))
eye = TURN.inverted() @ (stands[0].matrix_world @ Vector((0, -.19, 1.55)))
for name, loc, target, lens, hide in (("12_bridge_wide", (4.35, -3.75, 3.1), (-1.6, .9, 1.25), 19, ()), ("13_bridge_station", (3.55, -1.55, 1.55), (1.55, .25, .95), 32, ()),
                                      ("14_bridge_view", eye, (5, 0, 1.75), 20, ("Stand_01",))):
    for k, o in crew.items():
        o.hide_render = k in hide
    cam.location, cam.data.lens = TURN @ Vector(loc), lens
    cam.rotation_euler = (TURN @ (Vector(target) - Vector(loc))).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)
print("BUILD OK")
