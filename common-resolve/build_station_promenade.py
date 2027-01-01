"""The promenade of the station Open Door: where travelers of every people wait, trade, eat, ask for help and look for each other.

    python tools/run_blender.py --shape common-resolve/build_station_promenade.py <folder>      writes open_door_promenade.glb

Axes as in the station: bow -Y, port +X, up +Z, with the origin on the floor in the middle of the hall; Ship_Origin says where the station's own origin lies. Places are given by an angle
round the hall, 0 at the bow and growing toward port, and a distance from its middle. The ring runs all the way round. Before the lift it has rooms on its inner side, behind the lift it opens into the muster court.

A node Prop_<name>_<nn> is where one of this project's other things stands. Its extras say which: `file`, from the folder that holds all assets. Plant_<kind>_<nn> is the same for plants.
Where a file holds several things side by side, `shape` says which one. A plant adds its state to that name: _fresh, _thirsty or _dead.
The glass, the shutters and the six bulkheads belong to open_door.glb.
"""
import ast
import json
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import interior_kit as kit  # noqa: E402
import layers  # noqa: E402
import materials  # noqa: E402
import promenade_pictures as pics  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, X, Y, Z, block, box, empty, facing, finish, flat_at, framed, loft, revolve, rounded, sweep  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(A[0]) if A else HERE
FAST = "fast" in A                               # shapes only: no backs, for a first look
RI, RG, RW = 22.0, 26.2, 32.45                   # the inner wall, the gallery's edge and the wall under the glass
G, TOP, BROW = 4.6, 8.9, 8.65                    # the gallery's floor, the ceiling and the upper edge of the glass
SILL = 1.0
BUTTRESS = (37.5, 97.5, 157.5, -157.5, -97.5, -37.5)
DOORS = {"Door_09": (0, 2.4), "Door_13": (30, 1.8), "Door_15": (-30, 1.8), "Door_17": (67.5, 1.2)}
SHOPS = {"Parts": (55.2, 4.0), "Provisions": (-15.0, 5.0), "Letters": (79.5, 4.2), "Clothing": (-80.0, 4.4)}
rad = math.radians
rng = random.Random(11)

OUTW = lambda a: Vector((math.sin(rad(a)), -math.cos(rad(a)), 0))     # noqa: E731
TAN = lambda a: Vector((math.cos(rad(a)), math.sin(rad(a)), 0))       # noqa: E731      toward a larger angle
at = lambda a, r, z=0.0: OUTW(a) * r + Z * z                          # noqa: E731


def looking(p, n):
    """A wall frame at p: -Y along n, out of the wall, X to the right of whoever looks at it."""
    n = Vector(n).normalized()
    return Matrix.Translation(p) @ Matrix(((-n).cross(Z), -n, Z)).transposed().to_4x4()


inner = lambda a, r=RI, z=0.0: looking(at(a, r, z), OUTW(a))          # noqa: E731      a wall on the inner side, seen from the walk
outer = lambda a, r=RW, z=0.0: looking(at(a, r, z), -OUTW(a))         # noqa: E731      a wall on the glass side
deg = lambda m, r: math.degrees(m / r)                                # noqa: E731


def ring(bm, prof, mats, a0=-180.0, a1=180.0, closed=False, step=1.875):
    """A section (distance, height) drawn round the hall."""
    revolve(bm, prof, mats, seg=max(1, round((a1 - a0) / step)), closed=closed, arc=(rad(a0 - 90), rad(a1 - 90)), exact=True)


# ================================================================ materials and pictures
kit.start()
layers.begin(20, stop=not FAST)                 # seen from the far end as well, so floor paint, stone and signs stand at least 2.5 mm clear
root = kit.new_root("OpenDoorPromenade")
folder = os.path.join(OUT, "pictures")
os.makedirs(folder, exist_ok=True)
sheet_file, floor_file = (os.path.join(folder, f"promenade_{n}.jpg") for n in ("sheet", "floor"))
if not os.path.exists(floor_file) or os.path.getmtime(floor_file) < os.path.getmtime(os.path.join(HERE, "promenade_pictures.py")):
    subprocess.run(["python", os.path.join(HERE, "promenade_pictures.py"), folder], check=True)
SHEET_IMG = bpy.data.images.load(sheet_file)
kit.RECTS.update(pics.RECTS)
OWN = kit.add(kit.material("Display Promenade", (.006, .008, .012), 0, .16, 1.5))
kit.picture(OWN, SHEET_IMG)
PAPER = kit.add(kit.material("Display notices", (.5, .5, .5), 0, .82))
kit.picture(PAPER, SHEET_IMG, "Base Color")
SIGNP = kit.add(kit.material("Display signs", (.006, .008, .012), 0, .30, .62))
kit.picture(SIGNP, SHEET_IMG)
kit.picture(SIGNP, SHEET_IMG, "Base Color")


def dressed(name, set_, color, rough, metal=0, relief=1):
    m = kit.material(name, color, metal, rough)
    materials.dress(m, set_, color, rough, metal, relief)
    return kit.add(m)


WOOD = dressed("Oiled wood", "wood", (.17, .085, .040), .50)
WOODP = dressed("Pale wood", "wood", (.34, .23, .135), .52)
STONE = dressed("Cut stone", "cast", (.20, .195, .185), .78, 0, 1.5)
RUST = dressed("Rust cloth", "canvas", (.22, .060, .030), .90)
OCHRE = dressed("Ochre cloth", "canvas", (.33, .19, .055), .90)
GREENC = dressed("Green cloth", "canvas", (.045, .125, .085), .90)
GREYC = dressed("Gray canvas", "canvas", (.16, .165, .16), .90)
HIDE = dressed("Worn case", "composite", (.060, .042, .030), .62)
STEEL = dressed("Brushed steel", "brushed", (.50, .52, .54), .38, 1, 0)
PLAIN = dressed("Ceiling plates", "ceiling", (.30, .32, .345), .66)
YELLOW = dressed("Floor paint yellow", "painted", (.50, .30, .035), .60)
WHITEP = dressed("Floor paint white", "painted", (.55, .56, .57), .62)
RUSTP = dressed("Rust paint", "painted", (.20, .060, .032), .58)
OCHREP = dressed("Ochre paint", "painted", (.30, .175, .055), .58)
EARTH = dressed("Soil", "cast", (.055, .036, .022), .95, 0, 3)
WALK = kit.material("Walk plates", (.1, .1, .1), 0, .6)
materials.dress(WALK, "deck", (.2, .2, .2), .70)
WALK["tile_m"] = 8.0                             # its picture covers 8 m; the grain of the deck repeats each meter
nt = WALK.node_tree
pic = nt.nodes.new("ShaderNodeTexImage")
pic.image = bpy.data.images.load(floor_file)
mix = next(n for n in nt.nodes if n.type == "MIX")
nt.links.remove(mix.inputs[6].links[0])
nt.links.new(pic.outputs["Color"], mix.inputs[6])
mix.inputs[7].default_value = (.42, .43, .45, 1)
for t in [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.name != pic.name]:
    uv, by = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeMapping")
    uv.uv_map, by.vector_type = "UVMap", "POINT"
    by.inputs["Scale"].default_value = (8, 8, 8)
    nt.links.new(uv.outputs["UV"], by.inputs["Vector"])
    nt.links.new(by.outputs["Vector"], t.inputs["Vector"])
WALK = kit.add(WALK)
P, L, S, B, D, BZ, E = kit.PEARL, kit.PALE, kit.SHADE, kit.BLUE, kit.DARK, kit.BRONZE, kit.EDGE
SCREENS, COLLIDE, LIGHTS, PROPS = {}, [], [], {}


def shown(make, mat):
    """Draws with one of this room's pictures in place of the kit's."""
    old, kit.DISPLAY = kit.DISPLAY, mat
    make()
    kit.DISPLAY = old


def sign(bm, m, name, w, both=False, frame_=S):
    """A lit enamel plate. m: the middle of its back, Z out, Y up."""
    h = w * pics.RECTS[name][3] / pics.RECTS[name][2]
    rounded(bm, m @ T3(0, 0, .012), (w + .05, h + .05, .024), frame_, .008)
    shown(lambda: kit.middle(bm, m @ T3(0, 0, .024), w, h, name, r=.012, rim=.008, high=.008, mat=frame_), SIGNP)
    if both:
        sign(bm, m @ T3(0, 0, -.001) @ Matrix.Rotation(math.pi, 4, "Y"), name, w, frame_=frame_)


def pane(name, m, w, h, k, shows, parent=None):
    """A pane of glass that a game draws on. m: its middle, Z out, Y up. The frame round it is the caller's."""
    b = bmesh.new()
    lay = b.loops.layers.uv.verify()
    f = b.faces.new([b.verts.new(m @ Vector((x * w / 2, y * h / 2, 0))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = OWN
    for lo, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lo[lay].uv = kit.picture_uv(k, *q)
    SCREENS[name] = (finish(b, name, parent, recalc=False), shows, w, h)


def prop(file, M, **more):
    """One of the project's other things stands here."""
    n = os.path.basename(file)[:-4]
    PROPS[n] = PROPS.get(n, 0) + 1
    o = empty(f"Prop_{n}_{PROPS[n]:02d}", M.translation, -(M.to_3x3() @ Y))
    o["file"] = file
    for k, v in more.items():
        o[k] = v
    return o


PLANTS = {}
POTS = {"pot_small": .11, "pot_violet": .07, "pot_large": .23, "vase_tulip": 0, "glass_daisy": 0}      # how high the soil is in each. Cut flowers start at the foot of their vase


def plant(shape, p, forward=(0, -1, 0), pot=None):
    """One shape of plants/, in a pot of plants/pots or straight in the soil at p."""
    kind, p = shape.split("_")[0], Vector(p)
    PLANTS[kind] = PLANTS.get(kind, 0) + 1
    if pot:
        o = empty(f"Prop_{pot}_{PLANTS[kind]:02d}_{kind}", p, forward)
        o["file"], o["shape"] = "plants/pots/pots.glb", pot
        p = p + Z * POTS[pot]
    o = empty(f"Plant_{kind}_{PLANTS[kind]:02d}", p, forward)
    o["file"], o["shape"] = f"plants/{kind}/{kind}.glb", shape


def hard(name, m, size):
    """Something one bumps into."""
    COLLIDE.append(name)
    block(f"Collision_{name}_{COLLIDE.count(name):02d}", m, size)


def lamp_box(bm, m, w, l, key, case=S, high=.05):
    """A light in a slim case. m: on the ceiling, Z down into the room."""
    rounded(bm, m @ T3(0, 0, high / 2), (w + .06, l + .06, high), case, .012)
    rounded(bm, m @ T3(0, 0, high), (w, l, .012), key, .004)


down = lambda p, a: Matrix.Translation(p) @ Matrix((TAN(a), -OUTW(a), -Z)).transposed().to_4x4()     # noqa: E731      hangs from a ceiling: X along the walk

# ================================================================ floors: where many walk, the plates are worn
b = bmesh.new()
lay = b.loops.layers.uv.verify()
drawn = b.faces.layers.int.new("drawn")


def floor(r0, r1, mat, v0, a0=-180, a1=180, z=0.0, n=3, step=1.875, zone=None):
    """One lane of the floor. v0: where in the worn picture it begins."""
    m = round((a1 - a0) / step)
    R = np.linspace(r0, r1, n + 1)
    V = [[b.verts.new(at(a0 + (a1 - a0) * i / m, r, z)) for r in R] for i in range(m if a1 - a0 == 360 else m + 1)]
    mid = (r0 + r1) / 2
    for i in range(m):
        for j in range(n):
            q = V[i], V[(i + 1) % len(V)]
            f = b.faces.new((q[0][j], q[0][j + 1], q[1][j + 1], q[1][j]))
            f.material_index, f[drawn] = mat, 1
            s = round(rad(a1 - a0) * mid / 8) * 8 / m if mat == WALK else rad(a1 - a0) * mid / m      # the picture closes where it began
            for lo, (u, v) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lo[lay].uv = u * s, v0 + R[v] - r0


floor(26.32, 30.12, WALK, .1)                    # the walk, four meters wide: two streams of people, and room between them for a stretcher
floor(30.18, RW - .02, kit.INLAY, 0)             # the side for waiting
floor(22.0, 26.26, WALK, 4.0, -91.0, 91.0)
floor(22.0, 26.26, WALK, 4.0, 91.0, 269.0)
for r0, r1 in ((26.26, 26.32), (30.12, 30.18)):  # bronze between them
    ring(b, [(r1, 0), (r1, .004), (r0, .004), (r0, 0)], BZ)
kit.sheet(b, [(math.sin(rad(a)) * 22.0, -math.cos(rad(a)) * 22.0) for a in np.linspace(94.35, 265.65, 97)], 0, kit.WORKDECK, step=1.6)       # the court
floor_ = finish(b, "Floor", recalc=False)
floor_.data.uv_layers[0].name = "UVMap"            # by this name the walk's material finds it

b = bmesh.new()                                  # what is painted on it, 3 mm thick and worn through in places
for k in range(120):                             # the way that stays free for stretchers: an edge line on both sides, broken by wear
    a = -180 + 3 * k
    for r in (26.62, 29.82):
        if rng.random() < .86:
            w = rng.uniform(1.0, 1.45)
            box(b, Matrix.Translation(at(a + rng.uniform(0, .2), r, .001)) @ Matrix((TAN(a), OUTW(a), Z)).transposed().to_4x4(), (w, .085, .006), WHITEP)
for i in range(3):                               # the muster court's squares, each with its number over the lockers
    for s in (-1, 1):
        c = Vector((s * (4.6 + 4.6 * (i % 2)) if i < 2 else s * 13.8, 5.9, 0))
        for dx, dy, w, d_ in ((0, 1.9, 4.0, .09), (0, -1.9, 4.0, .09), (1.95, 0, .09, 3.7), (-1.95, 0, .09, 3.7)):
            box(b, T3(c.x + dx, c.y + dy, .001), (w, d_, .006), YELLOW)
layers.lay(finish(b, "Floor_Paint"), on=floor_)

# ================================================================ the glass side: a wall to lean on, slim bars between the panes, and the ribs of the hall
near_tube = lambda a, z: abs(math.cos(rad(a))) * 33.9 > 20 and min(math.hypot(33.9 * math.sin(rad(a)), z - 1.6 - t) for t in (9.4, -9.4)) < 6.1     # noqa: E731      where a berth's tube covers the outside
b = bmesh.new()
low = [(RW + .30, SILL + .012), (RW + .02, SILL + .012), (RW - .025, SILL + .006), (RW - .040, SILL - .020), (RW - .030, SILL - .050), (RW, SILL - .060), (RW, .62), (RW + .02, .60), (RW + .02, .585), (RW, .57), (RW, .16), (RW + .05, .14), (RW + .05, 0)]
ring(b, low, [WOOD, WOOD, WOOD, WOOD, S, P, S, D, S, B, D, D])
finish(b, "Glass_Wall", recalc=False)
b = bmesh.new()
PANE_ROWS = [SILL + (BROW - SILL) / 4 * j for j in range(5)]
for k in range(48):
    a0, mid = -180 + 7.5 * k, -176.25 + 7.5 * k
    rib = k % 2 == 1                             # a strong rib behind every other joint
    for a, w, d_ in ((a0, .30 if rib else .15, .0), (mid, .09, .0)):
        if any(abs(a - q) < .1 for q in BUTTRESS):
            continue
        if rib and a == a0:                      # the rib: a flanged beam that leans into the ceiling
            F = outer(a, RW + .30)
            sec = lambda g, z, y: [F @ Vector((x, y_, z)) for x, y_ in ((-.15 - g, 0), (.15 + g, 0), (.15 + g, -y + .05), (.17 + g, -y + .05), (.17 + g, -y), (-.17 - g, -y), (-.17 - g, -y + .05), (-.15 - g, -y + .05))]     # noqa: E731
            loft(b, [sec(.05, 0, .55), sec(.05, .10, .55), sec(0, .16, .48), sec(0, 7.0, .48), sec(0, 7.9, .62), sec(0, 8.55, .95), sec(0, TOP + .05, 1.5)], lambda i, j: S if i < 2 else P)
            for z in (.30, 2.6, 4.9, 7.2):
                kit.fastener(b, F @ facing((-.10, -.48, z), -Y), .012)
                kit.fastener(b, F @ facing((.10, -.48, z), -Y), .012)
            continue
        rounded(b, outer(a, RW + .30) @ T3(0, -.09, (SILL + BROW) / 2), (w, .18, BROW - SILL + .05), P if w > .1 else S, .012, 1)
    for j, z in enumerate(PANE_ROWS):
        for o in (-1.875, 1.875):
            a = mid + o
            rounded(b, outer(a, RW + .30) @ T3(0, -.075, z), (rad(3.75) * 32.7 + .02, .15, .10 if 0 < j < 4 else .16), S, .012, 1)
            if j < 4 and any(near_tube(a + q, z + h) for q in (-1.6, 1.6) for h in (.1, 1.8)):           # where a berth's tube passes outside there is a wall
                at_ = flat_at(outer(a, RW + .30) @ facing((0, -.05, 0), -Y) @ T3(-.98, z + .04))
                kit.plate(b, at_, 1.96, (BROW - SILL) / 4 - .08, L, .012, .03, False)
finish(b, "Glass_Bars")
b = bmesh.new()                                  # what the wall under the glass holds: warm air, covers to get at the pipes, and lamps for when the power is out
for k in range(48):
    a = -176.25 + 7.5 * k
    if any(abs(a - q) < 4 for q in BUTTRESS):
        continue
    F = outer(a)
    at_ = flat_at(F @ facing((0, 0, 0), -Y) @ T3(-1.75, .20))
    if k % 3 == 0:
        kit.vent(b, flat_at(F @ facing((0, -.016, 0), -Y) @ T3(-1.3, .22)), 2.6, .28, 7)
    elif k % 3 == 1:
        kit.plate(b, flat_at(F @ facing((0, -.014, 0), -Y) @ T3(-.9, .20)), 1.8, .34, B, .010, .02, False)
    if k % 4 == 1:
        kit.battery(b, F @ facing((1.2 if k % 3 else 0, -.016, .32 if k % 3 else .75), -Y), .36, .05)
finish(b, "Glass_Wall_Fittings")
for k in range(48):
    a = -176.25 + 7.5 * k
    hard("Glass", outer(a, RW + .12) @ T3(0, .10, TOP / 2), (4.3, .28, TOP))
    hard("Floor", outer(a, 27.3) @ T3(0, 0, -.11), (4.4, 10.9, .2))

# ================================================================ the ceiling: plates, a trench that shows the pipes, and the light over the walk
b = bmesh.new()
ring(b, [(RW + .32, BROW - .04), (RW + .10, BROW - .04), (RW, BROW + .02), (RW - .25, TOP - .04), (RW - .40, TOP), (31.2, TOP)], [S, S, L, L, PLAIN])
ring(b, [(31.2, TOP), (31.2, TOP + .03), (31.14, TOP + .03), (31.14, TOP), (28.1, TOP), (28.1, TOP - .05), (28.0, TOP - .05), (28.0, TOP + .55), (26.9, TOP + .55), (26.9, TOP - .05), (26.8, TOP - .05), (26.8, TOP), (24.2, TOP), (24.2, TOP + .03), (24.14, TOP + .03), (24.14, TOP), (22.0, TOP)],
     [D, D, D, PLAIN, S, S, D, D, D, S, S, PLAIN, D, D, D, PLAIN])
finish(b, "Ceiling", recalc=False)
b = bmesh.new()
kit.sheet(b, [(math.sin(rad(a)) * 22.0, -math.cos(rad(a)) * 22.0) for a in np.linspace(94.35, 265.65, 97)], TOP, PLAIN, up=False, step=2.0)
finish(b, "Ceiling_Court", recalc=False)
b = bmesh.new()
for r, q, m in ((27.16, .085, kit.SHADE), (27.42, .055, BZ), (27.60, .055, B), (27.76, .035, STEEL)):       # water, air, warmth and a main for the fire crew
    pts = [at(a, r, TOP + .22 + (.06 if r > 27.5 else 0)) for a in np.linspace(-180, 180, 97)]
    sweep(b, pts, q, m, 14)
    for k in range(24):
        a = -180 + 15 * k + 3.3
        revolve(b, [(q + .004, -.05), (q + .030, -.05), (q + .030, .05), (q + .004, .05)], S, facing(at(a, r, TOP + .22 + (.06 if r > 27.5 else 0)), TAN(a)), 18)
for k in range(48):                              # the cables lie in a tray, tied every step, and a bracket carries all of it
    a = -180 + 7.5 * k
    box(b, Matrix.Translation(at(a, 27.45, TOP + .40)) @ Matrix((TAN(a), OUTW(a), Z)).transposed().to_4x4(), (.05, 1.06, .05), S, .006)
for q in (.0, .045, .09):
    sweep(b, [at(a, 27.95 - q + .006 * math.sin(a * 1.9 + q * 40), TOP + .33 + .012 * math.sin(a * 2.7 + q * 90)) for a in np.linspace(-180, 180, 241)], .018, (D, B, D)[round(q / .045)], 8)
finish(b, "Ceiling_Pipes")
b = bmesh.new()
for k in range(24):                              # beams from the ribs to the middle, and a light between each two
    a = -172.5 + 15 * k
    if not any(abs(a - q) < .1 for q in BUTTRESS):
        for r0, r1 in ((28.0, 31.4), (22.05, 26.9)):
            m = Matrix.Translation(at(a, (r0 + r1) / 2, TOP - .05)) @ Matrix((TAN(a), OUTW(a), Z)).transposed().to_4x4()
            rounded(b, m, (.34, r1 - r0, .22), P, .02, 2)
            rounded(b, m @ T3(0, 0, -.11), (.10, r1 - r0 - .3, .02), S, .005, 1)
    c = -180 + 15 * k
    for r, w, l in ((29.5, 5.2, .34), (24.2, 4.6, .20)):
        m = down(at(c, r, TOP), c)
        lamp_box(b, m, w, l, kit.LIT, S, .06)
        for s in (-1, 1):                        # a rim against glare
            rounded(b, m @ T3(0, s * (l / 2 + .045), .060), (w + .10, .020, .12), S, .006, 1)
finish(b, "Ceiling_Lights")
b = bmesh.new()                                  # over the court: a wide ring of light that hangs from four beams
for k in range(5):
    a = 105 + 37.5 * k
    m = Matrix.Translation(at(a, 11.4, TOP - .10)) @ Matrix((TAN(a), OUTW(a), Z)).transposed().to_4x4()
    rounded(b, m, (.42, 20.6, .30), P, .03, 2)
for r in (9.0, 16.5):
    revolve(b, [(r - .30, TOP - .62), (r + .30, TOP - .62), (r + .36, TOP - .56), (r + .30, TOP - .36), (r - .30, TOP - .36), (r - .36, TOP - .56)], [D, S, S, S, S, S], seg=72, arc=(rad(12 if r < 10 else 7), rad(168 if r < 10 else 173)), exact=True)
    revolve(b, [(r - .20, TOP - .635), (r + .20, TOP - .635), (r + .20, TOP - .615), (r - .20, TOP - .615)], kit.LIT, seg=72, arc=(rad(13 if r < 10 else 8), rad(167 if r < 10 else 172)), exact=True)
    if r > 10:                                   # and some of it goes up, so that the ceiling is not dark
        revolve(b, [(r - .16, TOP - .340), (r - .16, TOP - .352), (r + .16, TOP - .352), (r + .16, TOP - .340)], kit.LIT, seg=72, arc=(rad(8), rad(172)), exact=True)
    for k in range(9):
        a = rad(20 + 17.5 * k)
        sweep(b, [Vector((r * math.cos(a), r * math.sin(a), TOP - .37)), Vector((r * math.cos(a), r * math.sin(a), TOP + .01))], .014, S, 8)
finish(b, "Court_Lights")
hard("Ceiling", T3(0, 0, TOP + .7), (66, 66, .2))

# ================================================================ the gallery: a floor on posts, where twelve peoples have an office
b = bmesh.new()
ring(b, [(RI, G), (RG - .03, G), (RG, G - .012), (RG, G - .07), (RG - .02, G - .09), (RG - .02, G - .22), (RG + .01, G - .24), (RG + .01, G - .30), (RG - .08, G - .34), (RI, G - .34)], [kit.WORKDECK, BZ, BZ, S, P, S, S, S, PLAIN])
finish(b, "Gallery", recalc=False)
b = bmesh.new()                                  # a line of light round the gallery's edge: blue on an ordinary day, red in an alert
for a0, a1 in zip(sorted(BUTTRESS), sorted(BUTTRESS)[1:] + [min(BUTTRESS) + 360]):
    ring(b, [(RG - .016, G - .135), (RG + .002, G - .135), (RG + .002, G - .175), (RG - .016, G - .175)], [S, kit.SIGNAL, S], a0 + 1.6, a1 - 1.6)
finish(b, "Gallery_Line", recalc=False)
b = bmesh.new()
for k in range(48):                              # posts of painted steel, each with a foot bolted to the deck and a head that spreads under the edge
    a = -180 + 7.5 * k + 3.75
    if any(abs(rad(a - q)) * 24 < w / 2 + .5 for q, w in SHOPS.values()):
        continue                                 # a shop's front carries the gallery itself
    if any(abs((a - q + 180) % 360 - 180) * .45 < DOORS[n][1] / 2 + .35 for n, (q, _) in DOORS.items()) and abs(a) < 90 or any(abs(a - q) < 4 for q in BUTTRESS) or k % 2 and abs(a) < 90 and not 40 < a < 62 or abs(a) < 5:
        continue
    M = Matrix.Translation(at(a, RG - .30))
    revolve(b, [(.20, 0), (.20, .018), (.19, .024), (.135, .030), (.115, .055), (.105, .16), (.100, .17), (.100, 1.10), (.106, 1.105), (.106, 1.155), (.100, 1.16), (.100, G - .78), (.108, G - .77), (.112, G - .70), (.15, G - .50), (.24, G - .36), (.24, G - .335)],
            [S, S, S, S, S, S, B, S, S, S, P, S, S, P, P, S], M, 32, closed=False)
    for i in range(6):
        t = math.tau * i / 6
        revolve(b, [(.014, .020), (.014, .032), (.010, .036), (0, .036)], BZ, M @ T3(.165 * math.cos(t), .165 * math.sin(t)), 8, closed=False)
    hard("Post", M @ T3(0, 0, G / 2), (.24, .24, G - .3))
finish(b, "Gallery_Posts")
b = bmesh.new()
for k in range(48):                              # under it: a service duct, ribs and the light
    a = -180 + 7.5 * k
    rounded(b, Matrix.Translation(at(a, 24.1, G - .38)) @ Matrix((TAN(a), OUTW(a), Z)).transposed().to_4x4(), (.12, 3.9, .10), S, .01, 1)
for k in range(24):
    a = -180 + 15 * k + 1.9
    for s in (0, 7.5):
        lamp_box(b, down(at(a + s, 24.6, G - .34), a + s), 2.1, .16, kit.LIT, S, .05)
ring(b, [(22.95, G - .345), (22.95, G - .62), (22.85, G - .66), (22.45, G - .66), (22.35, G - .62), (22.35, G - .345)], [L, S, L, S, L], -91, 91)
ring(b, [(22.95, G - .345), (22.95, G - .62), (22.85, G - .66), (22.45, G - .66), (22.35, G - .62), (22.35, G - .345)], [L, S, L, S, L], 96, 264)
for k in range(24):
    a = -172.5 + 15 * k
    ring(b, [(22.96, G - .36), (22.97, G - .63), (22.86, G - .675), (22.44, G - .675), (22.33, G - .63), (22.34, G - .36)], S, a - .12, a + .12, step=.24)
finish(b, "Gallery_Under")


def rail(bm, glass, r, a0, a1, z=G, side=1):
    """Glass to look through, a bronze rail to lean on, and a foot that holds both."""
    n = max(1, round((a1 - a0) / 3.75))
    ring(bm, [(r - .035, z), (r - .035, z + .09), (r - .018, z + .10), (r + .018, z + .10), (r + .035, z + .09), (r + .035, z)], S, a0, a1)
    sweep(bm, [at(a0 + (a1 - a0) * i / (2 * n), r, z + 1.04) for i in range(2 * n + 1)], .026, BZ, 14)
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        rounded(bm, outer(a, r) @ T3(0, 0, z + .55), (.045, .022, .96), S, .006, 1)
    for i in range(n):
        a = a0 + (a1 - a0) * (i + .5) / n
        rounded(glass, outer(a, r) @ T3(0, 0, z + .55), (rad((a1 - a0) / n) * r - .09, .012, .86), kit.GLASS, .003, 1)
        hard("Rail", outer(a, r) @ T3(0, 0, z + .55), (rad((a1 - a0) / n) * r, .06, 1.1))


b, g = bmesh.new(), bmesh.new()
STAIR = 15.1                                     # the stairs' landings meet the gallery at these places
spans = sorted(BUTTRESS)
for a0, a1 in zip(spans, spans[1:] + [spans[0] + 360]):
    rail(b, g, RG - .08, a0 + 1.5, a1 - 1.5)
land = math.degrees(math.atan2(STAIR, -16.9))    # about 138
half_ = deg(2.05, RI)
for a0, a1 in ((99, land - half_), (land + half_, 156), (159, 201), (204, 360 - land - half_), (360 - land + half_, 261)):
    rail(b, g, RI + .08, a0, a1)
finish(b, "Gallery_Rail")
finish(g, "Gallery_Rail_Glass")
for k in range(48):
    a = -176.25 + 7.5 * k
    hard("Gallery", outer(a, 24.1) @ T3(0, 0, G - .17), (3.5, 4.2, .33))

# ================================================================ the six frames that can close the ring, built round the curtains and doors of open_door.glb
b = bmesh.new()
for n, a in enumerate(BUTTRESS, 1):
    F = looking(at(a, 0), TAN(a))                # X runs outward or inward along the frame
    s = 1 if (F.to_3x3() @ X).dot(OUTW(a)) > 0 else -1
    for r0, r1 in ((22.0, 22.48), (26.2, 26.68), (32.28, 32.74)):
        rounded(b, F @ T3(s * (r0 + r1) / 2, 0, TOP / 2), (r1 - r0, 1.16, TOP), P, .03, 2)
        rounded(b, F @ T3(s * (r0 + r1) / 2, 0, .15), (r1 - r0 + .03, 1.20, .32), S, .02, 1)
        for y in (-1, 1):
            if r0 > 23:
                rounded(b, F @ T3(s * (r0 + r1) / 2, y * .585, 1.45), (.10, .02, 2.2), S, .006, 1)
        hard("Frame", F @ T3(s * (r0 + r1) / 2, 0, TOP / 2), (r1 - r0, 1.16, TOP))
    for r0, r1, z0 in ((26.66, 32.3, 6.92), (22.46, 26.22, 7.02)):
        for y in (-1, 1):                        # two cheeks: the curtain runs between them
            rounded(b, F @ T3(s * (r0 + r1) / 2, y * .525, (z0 + TOP) / 2), (r1 - r0, .11, TOP - z0), P, .015, 1)
            rounded(b, F @ T3(s * (r0 + r1) / 2, y * .585, z0 + .13), (r1 - r0 - .3, .012, .10), YELLOW, .003, 1)
            rounded(b, F @ T3(s * (r0 + r1) / 2, y * .59, TOP - .55), (1.5, .012, .05), kit.SIGNAL, .004, 1)
    kit.stencil(b, F @ facing((s * 26.44, -.58, 1.95), -Y), f"3-{n:02d}", .085)
    kit.stencil(b, F @ facing((s * 26.44, .58, 1.95), Y), f"3-{n:02d}", .085)
    box(b, F @ T3(s * 29.48, 0, -.002), (5.62, 1.0, .016), BZ, .003)        # the sill that the curtain comes down on
    for y in (-.52, .52):
        box(b, F @ T3(s * 29.48, y, .001), (5.6, .07, .008), YELLOW)
finish(b, "Bulkhead_Frames")

# ================================================================ the inner side: a wall with doors, and above it the offices
b = bmesh.new()
cuts = sorted((q - deg(w / 2 + .10, RI), q + deg(w / 2 + .10, RI)) for q, w in DOORS.values())
wall = [(RI - .05, 0), (RI - .05, .12), (RI, .14), (RI, .94), (RI + .018, .955), (RI + .018, .985), (RI, 1.0), (RI, 2.50), (RI - .012, 2.515), (RI - .012, 2.535), (RI, 2.55), (RI, G - .33)]
mats = [D, D, B, BZ, BZ, BZ, L, D, D, D, L]
edges = [-94.3] + [v for c in cuts for v in c] + [94.3]
for a0, a1 in zip(edges[::2], edges[1::2]):
    ring(b, wall, mats, a0, a1)
for a0, a1 in cuts:                              # over the doors
    ring(b, [(RI, 2.28), (RI, 2.50), *wall[8:]], [L, L, D, D, L], a0, a1)
up_ = [(RI, G), (RI - .03, G + .02), (RI - .03, G + .10), (RI, G + .12), (RI, G + 1.02), (RI + .015, G + 1.03), (RI + .015, G + 1.06), (RI, G + 1.07), (RI, TOP)]
ring(b, up_, [D, D, D, S, BZ, BZ, BZ, L], -94.3, 94.3)
finish(b, "Inner_Wall", recalc=False)
b = bmesh.new()
for k in range(49):                              # seams between its panels
    a = -90 + 3.75 * k
    if not any(a0 - .3 < a < a1 + .3 for a0, a1 in cuts):
        for z0, z1 in ((.16, .92), (1.02, 2.48), (2.57, 3.88)):
            rounded(b, inner(a) @ T3(0, .002, (z0 + z1) / 2), (.012, .010, z1 - z0), D, .002, 1)
ids = list(pics.PEOPLES)
for k in range(12):                              # an office for each people that wants one. Their doors are shut for the night, and behind some windows there is light
    a = -82.5 + 15 * k
    F = inner(a, RI, G)
    for z0, z1, x0, x1 in ((0, 2.25, -1.95, -.85),):
        rounded(b, F @ T3((x0 + x1) / 2, .0, z1 / 2), (x1 - x0, .09, z1), S, .015, 2)
        rounded(b, F @ T3((x0 + x1) / 2, -.032, z1 / 2), (x1 - x0 - .14, .05, z1 - .10), (B, WOOD, GREENC, E)[k % 4] if k % 4 != 2 else kit.TEAL, .012, 2)
        framed(b, flat_at(F @ facing(((x0 + x1) / 2, -.057, 0), -Y) @ T3(-.11, 1.25)), .22, .55, r=.04, rim=.014, high=.006, fill=kit.TINT, bend=1)
        kit.pull(b, F @ facing((x1 - .18, -.057, 1.02), -Y) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .22, .008, .04)
    sign(b, F @ facing((.72, -.001, 2.62), -Y), f"office_{ids[k]}", 1.86)
    w, h = 2.0, 1.05
    m = F @ facing((.72, -.012, 1.66), -Y)
    framed(b, flat_at(m @ T3(-w / 2, -h / 2)), w, h, r=.05, rim=.045, high=.05, fill=kit.TINT if k % 3 else OCHRE, bend=1)
    if k % 3:                                    # blinds, half down
        n = 5 + k % 7
        for i in range(n):
            rounded(b, m @ T3(0, h / 2 - .05 - i * .055, .026), (w - .06, .046, .004), (L, GREYC, WOODP)[k % 3], .001, 1)
    if k % 2:
        kit.print_(b, F @ facing((2.35, -.001, 1.62), -Y), "GUESTS" if k % 4 == 1 else "STATUS", .34, .26)
    plant(("aspidistra_a", "aspidistra_b")[k % 2], F @ Vector((-.35, -.28, 0)), OUTW(a), "pot_large") if k in (1, 4, 6, 9) else None
finish(b, "Offices")
for k in range(24):
    a = -86.25 + 7.5 * k
    hit = [c for c in cuts if c[0] < a + 3.75 and c[1] > a - 3.75]
    if not hit:
        hard("Inner", inner(a) @ T3(0, .12, TOP / 2), (2.95, .24, TOP))
    else:
        a0, a1 = a - 3.75, a + 3.75
        hard("Inner", inner(a) @ T3(0, .12, (TOP + 2.3) / 2), (2.95, .24, TOP - 2.3))
        for p, q in ((a0, min(hit[0][0], a1)), (max(hit[0][1], a0), a1)):
            if q - p > .2:
                hard("Inner", inner((p + q) / 2) @ T3(0, .12, 1.15), (rad(q - p) * RI, .24, 2.3))
for name, (a, w) in DOORS.items():
    top = kit.door(name, inner(a, RI - .15), w, 2.2, .30, "street")
b = bmesh.new()
for n, a, w in (("Clinic", 30, 1.9), ("Transporter", -30, 1.9), ("Security", 67.5, 1.5)):
    sign(b, inner(a) @ facing((0, 0, 2.92), -Y), n, w)
sign(b, inner(0) @ facing((0, 0, 2.95), -Y), "Lift", 1.3)
finish(b, "Door_Signs")

# ---------------------------------------------------------------- the wall behind the lift, and the court
b = bmesh.new()
W0, xs = looking((0, 1.72, 0), Y), 21.9
lx = -(-1.6)                                     # the lift's door lies at x = -1.6; in this frame X runs the other way
W_ = lambda x: W0 @ Vector((x, 0, 0))            # noqa: E731
right = (W0.to_3x3() @ X).x                      # -1: the frame's X points to starboard
d0 = -1.6 * right
rows = [(0, .05, D), (.12, .05, D), (.14, 0, B), (.94, 0, BZ), (.955, -.018, BZ), (.985, -.018, BZ), (1.0, 0, L), (2.28, 0, L), (3.3, 0, D), (3.315, .012, D), (3.335, .012, D), (3.35, 0, L), (6.1, 0, D), (6.115, .012, D), (6.135, .012, D), (6.15, 0, L), (TOP, 0, L)]
lay, drawn = b.loops.layers.uv.verify(), b.faces.layers.int.new("drawn")
cols = [-xs, d0 - .70, d0 + .70, xs]
cols = sorted({*cols, *np.linspace(-xs, d0 - .70, 9), *np.linspace(d0 + .70, xs, 9)})
for x0, x1 in zip(cols, cols[1:]):
    for (z0, y0, m), (z1, y1, _) in zip(rows, rows[1:]):
        if z1 <= 2.28 and abs((x0 + x1) / 2 - d0) < .69:
            continue
        f = b.faces.new([b.verts.new(W0 @ Vector(q)) for q in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))])
        f.material_index, f[drawn] = m, 1
        for lo, q in zip(f.loops, ((x0, z0), (x1, z0), (x1, z1), (x0, z1))):
            lo[lay].uv = q
bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
finish(b, "Court_Wall", recalc=False)
kit.door("Door_10", W0 @ T3(d0, .15, 0), 1.2, 2.2, .30, "street")
for x0, x1, z0, z1 in ((-xs, d0 - .7, 0, TOP), (d0 + .7, xs, 0, TOP), (d0 - .7, d0 + .7, 2.3, TOP)):
    hard("CourtWall", W0 @ T3((x0 + x1) / 2, .1, (z0 + z1) / 2), (x1 - x0, .2, z1 - z0))
hard("Floor", W0 @ T3(0, -9.8, -.11), (43.6, 20.0, .2))
b = bmesh.new()
for x in np.linspace(-xs + .3, xs - .3, 13):     # ribs up the wall, and seams between
    if abs(x - d0) > 1.3:
        rounded(b, W0 @ T3(x, -.05, TOP / 2), (.26, .16, TOP), P, .02, 2)
        rounded(b, W0 @ T3(x, -.072, .13), (.30, .20, .28), S, .012, 1)
sign(b, W0 @ facing((d0, 0, 2.86), -Y), "Lift", 1.7)
sign(b, W0 @ facing((9.3, -.13, 4.2), -Y), "Muster court", 3.6)
sign(b, W0 @ facing((-9.3, -.13, 4.2), -Y), "Emergency suits", 3.6)
for s in (-1, 1):                                # a suit for everyone on the ring, each locker with a lamp that says whether it is ready
    for i in range(12):
        x = s * (4.45 + i * 1.24) + (0 if s < 0 else .3)
        F = W0 @ T3(x, 0, 0)
        rounded(b, F @ T3(0, -.34, 1.10), (1.20, .62, 2.20), S, .02, 2)
        for q in (-1, 1):
            rounded(b, F @ T3(q * .295, -.66, 1.12), (.572, .045, 2.02), (P, P, B)[(i + (s > 0)) % 3], .012, 2)
            framed(b, flat_at(F @ facing((q * .295, -.683, 0), -Y) @ T3(-.13, 1.42)), .26, .34, r=.05, rim=.014, high=.006, fill=kit.TINT, bend=1)
            kit.pull(b, F @ facing((q * .07, -.683, 1.05), -Y) @ Matrix.Rotation(math.pi / 2, 4, "Z"), .20, .009, .04)
            rounded(b, F @ facing((q * .295, -.685, 1.93), -Y), (.16, .030, .012), kit.GUIDE, .004, 1)
            for z in (.28, .36, .44):
                rounded(b, F @ facing((q * .295, -.683, z), -Y), (.34, .014, .006), D, .002, 1)
        kit.stencil(b, F @ facing((0, -.655, 2.28), -Y), f"{(i + 1 + (12 if s > 0 else 0)):02d}", .08)
    hard("Lockers", W0 @ T3(s * (4.45 + 5.5 * 1.24) + (0 if s < 0 else .3), -.34, 1.12), (12 * 1.24, .70, 2.24))
for x in (d0 - 1.45, d0 + 1.45):                 # air and rescue on one side of the lift, fire gear on the other
    kit.stores(b, W0 @ T3(x, 0, 0), f"Collision_Stores_{'1' if x < d0 else '2'}", None, x > d0)
finish(b, "Court_Fittings")
b = bmesh.new()
MAPW = 2.1
m = W0 @ facing((2.95 if right > 0 else 3.25, -.02, 1.72), -Y)
finish(b, "Spare") if len(b.verts) else b.free()

b = bmesh.new()                                  # the stairs: broad, with a lit nosing on every step
for s in (-1, 1):
    for i in range(23):
        x, z = s * (5.2 + i * .34 + .17), .2 * (i + 1) - (.006 if i == 22 else 0)
        rounded(b, T3(x, 16.5, z - .03), (.37, 3.3, .06), kit.WORKDECK, .008, 1)
        rounded(b, T3(x - s * .172, 16.5, z - .028), (.030, 3.312, .070), BZ, .006, 1)
        if i % 2 == 0:
            for y in (14.92, 18.08):
                rounded(b, T3(x, y, z + .030), (.10, .012, .030), kit.EMERGENCY, .004, 1)
    for y in (14.8, 18.2):
        prof = [(5.0, 0), (5.45, 0), (12.9, G - .36), (13.05, G - .36), (13.05, G + .02), (12.75, G + .06), (5.0, .32)]
        for t, mat in ((.0, P),):
            loft(b, [[Vector((s * x, y + d_, z)) for x, z in prof] for d_ in (-.05, .05)], mat)
        pts = [Vector((s * x, y, z)) for x, z in ((4.95, .35), (4.95, 1.18), (5.10, 1.28), (12.85, G + 1.02), (13.1, G + 1.04), (14.9, G + 1.04))]
        sweep(b, kit.smooth(pts[:3], 4) + pts[3:], .024, BZ, 14)
        for i in range(7):
            x = 5.6 + i * 1.18
            z = .45 + (x - 5.4) * (G / 7.82)
            sweep(b, [Vector((s * x, y, z - .15)), Vector((s * x, y, z + .86))], .013, S, 10)
    rounded(b, T3(s * 14.35, 16.5, G - .185), (2.7, 3.5, .34), P, .02, 1)      # the landing
    box(b, T3(s * 14.35, 16.5, G + .002), (2.66, 3.4, .012), kit.WORKDECK)
    for y in (14.80, 18.20):
        sweep(b, [Vector((s * 14.9, y, G + 1.04)), Vector((s * 14.9, y, G))], .016, S, 10)
    for x, y in ((13.3, 15.0), (13.3, 18.0)):
        revolve(b, [(.16, 0), (.16, .02), (.10, .05), (.085, .12), (.085, G - .6), (.15, G - .36)], [S, S, S, S, P], T3(s * x, y), 24, closed=False)
    for i in range(12):                          # a walker's way up it: a slope
        pass
    d_ = Vector((7.82, 0, G))
    block(f"Collision_Stair_{'P' if s > 0 else 'S'}", T3(s * 9.11, 16.5, G / 2 - .10) @ Matrix.Rotation(-s * math.atan2(G, 7.82), 4, "Y"), (d_.length, 3.4, .2))
    hard("Landing", T3(s * 14.35, 16.5, G - .1), (2.7, 3.5, .2))
    for y in (14.78, 18.22):
        block(f"Collision_StairRail_{'P' if s > 0 else 'S'}_{1 if y < 15 else 2}", T3(s * 9.8, y, G / 2 + .55) @ Matrix.Rotation(-s * math.atan2(G, 7.82), 4, "Y"), (10.6, .08, 1.2))
finish(b, "Stairs")

# the board: every ship that is here, on her way, or overdue. People stop under it before they do anything else
b = bmesh.new()
C = Vector((0, 11.0, 0))
revolve(b, [(3.0, 0), (3.0, .10), (2.95, .13), (2.70, .13), (2.70, .43), (2.74, .45), (2.74, .49), (2.70, .51), (2.22, .51), (2.20, .49), (0, .49)], [STONE, STONE, STONE, D, WOODP, WOODP, WOODP, WOODP, S, S], Matrix.Translation(C), 72, closed=False, exact=True)      # a round seat of stone and wood
for k in range(36):
    t = math.tau * k / 36
    box(b, Matrix.Translation(C) @ Matrix.Rotation(t, 4, "Z") @ T3(2.46, 0, .512), (.49, .008, .006), D)
for s in (-1, 1):
    rounded(b, Matrix.Translation(C) @ T3(0, s * 1.95, 3.25), (.26, .24, 5.6), P, .03, 2)
    rounded(b, Matrix.Translation(C) @ T3(0, s * 1.95, .62), (.34, .32, .28), S, .02, 1)
Q = Matrix.Translation(C) @ T3(0, 0, 4.35)
rounded(b, Q, (.34, 4.9, 2.10), S, .05, 3)
rounded(b, Q @ T3(0, 0, -1.10), (.22, 4.5, .06), BZ, .01, 1)
bw, bh = 4.60, 4.60 * 760 / 2048
for s in (-1, 1):
    m = Q @ facing((s * .172, 0, 0), (s, 0, 0))
    loft(b, [kit.ring_of(flat_at(m @ T3(-bw / 2, -bh / 2)), 0, bw, 0, bh, g, l, .03) for g, l in ((.055, -.02), (.055, .020), (.045, .030), (.012, .030), (.002, .022), (.0, .004))], S, cap=False)
    pane(f"Screen_Ships_{1 if s < 0 else 2:02d}", m @ T3(0, 0, .010), bw, bh, "BOARD", "station_board")
finish(b, "Ship_Board")
for k in range(8):
    hard("Board", Matrix.Translation(C) @ Matrix.Rotation(math.tau * k / 8, 4, "Z") @ T3(1.35, 0, .25), (2.7, 1.9, .5))
hard("BoardPost", Matrix.Translation(C) @ T3(0, 0, 2.9), (.5, 4.9, 4.9))
for k in range(12):                              # people who wait for a name to appear
    t = math.tau * (k + .5) / 12
    d_ = Vector((math.cos(t), math.sin(t), 0))
    kit.SEATS.append((C + d_ * 2.46, d_, None))

b = bmesh.new()                                  # round the board the deck is stone, worn smooth where people stand
for r0, r1, m in ((3.06, 4.30, STONE), (4.36, 5.60, STONE)):
    revolve(b, [(r1, 0), (r1, .006), (r0, .006), (r0, 0)], m, Matrix.Translation(C), 96, exact=True)
for r0, r1 in ((4.30, 4.36), (5.60, 5.68)):
    revolve(b, [(r1, 0), (r1, .008), (r0, .008), (r0, 0)], BZ, Matrix.Translation(C), 96, exact=True)
for k in range(24):
    t = math.tau * k / 24
    for r0, r1, o in ((3.08, 4.28, 0), (4.38, 5.58, .5)):
        box(b, Matrix.Translation(C) @ Matrix.Rotation(t + o * math.tau / 24, 4, "Z") @ T3((r0 + r1) / 2, 0, .0065), (r1 - r0, .010, .004), D)
finish(b, "Court_Stone")

# two elms in stone beds, with a seat of wood round each: humans bring trees wherever they mean to stay
b = bmesh.new()
for s in (-1, 1):
    c = Vector((s * 11.0, 11.2, 0))
    M = Matrix.Translation(c)
    revolve(b, [(1.72, 0), (1.72, .05), (1.66, .07), (1.60, .07), (1.60, .66), (1.62, .68), (1.62, .76), (1.58, .78), (1.34, .78), (1.32, .76), (1.32, .66)], [D, D, D, STONE, STONE, STONE, STONE, STONE, STONE, STONE], M, 64, closed=False, exact=True)
    vs = [[b.verts.new(c + Vector((r * math.cos(t), r * math.sin(t), .68 + .035 * kit.ripple(3 * r * math.cos(t), 3 * r * math.sin(t), s) + (.05 if r < .5 else 0)))) for t in np.linspace(0, math.tau, 48, endpoint=False)] for r in (1.325, 1.0, .7, .4, .15)]
    for p, q in zip(vs, vs[1:]):
        for i in range(48):
            b.faces.new((p[i], p[(i + 1) % 48], q[(i + 1) % 48], q[i])).material_index = EARTH
    b.faces.new(vs[-1]).material_index = EARTH
    revolve(b, [(2.06, .42), (2.10, .43), (2.10, .47), (2.06, .48), (1.64, .48), (1.64, .42)], WOODP, M, 72, exact=True)
    for k in range(40):
        t = math.tau * k / 40
        box(b, M @ Matrix.Rotation(t, 4, "Z") @ T3(1.87, 0, .4805), (.42, .007, .005), D)
    for k in range(10):
        t = math.tau * k / 10
        rounded(b, M @ Matrix.Rotation(t, 4, "Z") @ T3(1.82, 0, .30), (.42, .05, .24), S, .008, 1)
    plant(("elm_b", "elm_c")[s > 0], c + Z * .70, (-s, .3, 0))
    for k, t in enumerate((20, 75, 130, 200, 255, 320)):          # a cover of periwinkle, with bare soil between where somebody always digs
        if (k + s) % 5:
            plant("periwinkle_" + "abc"[k % 3], c + Vector((.88 * math.cos(rad(t)), .88 * math.sin(rad(t)), .695)), (math.cos(rad(t)), math.sin(rad(t)), 0))
    sweep(b, kit.smooth([c + Vector(q) for q in ((1.25, .2, .60), (1.20, .25, .77), (.9, .7, .76), (.1, 1.05, .76), (-.8, .65, .765), (-1.0, -.2, .76), (-.5, -.95, .765))], 6), .012, D, 8)          # the hose that waters it
    lamp_box(b, Matrix.Translation(c + Vector((0, 0, TOP - .30))) @ Matrix.Rotation(math.pi, 4, "X"), 1.5, 1.5, kit.COOL, S, .08)                                   # daylight for it
    for q in (-.6, .6):
        sweep(b, [c + Vector((q, q, TOP - .30)), c + Vector((q, q, TOP + .01))], .012, S, 8)
    hard("Tree", M @ T3(0, 0, .39), (2.6, 2.6, .78))
    hard("Tree", M @ Matrix.Rotation(math.pi / 4, 4, "Z") @ T3(0, 0, .24), (3.3, 3.3, .48))
    hard("Trunk", M @ T3(0, 0, 2.0), (.36, .36, 2.6))
    for k in range(8):
        t = math.tau * k / 8 + .2
        d_ = Vector((math.cos(t), math.sin(t), 0))
        kit.SEATS.append((c + d_ * 1.86, d_, None))
finish(b, "Tree_Beds")

# ================================================================ places to wait: seats that look out at the berths, with room between them for what people carry
SEAT = {}


def settle(a, r, n=3, turn=0, cloth=None, flat=False):
    """A bench with a back. turn: 0 looks out through the glass, 180 at the walk."""
    w, cloth = n * .62, cloth if cloth is not None else kit.CLOTH
    F = T3(a, r) @ kit.RZ(180 - turn) if flat else looking(at(a, r), OUTW(a) if turn == 0 else -OUTW(a))         # flat: a and r are x and y in the court, turn 0 looks aft

    def make(b):
        for x in (-w / 2 + .16, w / 2 - .16):    # cast feet, bolted down
            loft(b, [[Vector((x + q * t, y, z)) for q, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))] for z, y0, y1, t in ((0, -.27, .27, .035), (.014, -.27, .27, .035), (.03, -.24, .24, .018), (.20, -.16, .20, .016), (.36, -.24, .24, .018), (.385, -.26, .26, .030))], S)
            sweep(b, kit.smooth([Vector((x, .22, .37)), Vector((x, .29, .52)), Vector((x, .35, .86))], 4), .017, S, 10)
            for y in (-.22, .22):
                kit.fastener(b, T3(x, y, .0145), .009)
        for k in range(n):
            x = (k - (n - 1) / 2) * .62
            rounded(b, T3(x, 0, .400), (.585, .52, .032), WOODP, .012, 2)
            kit.cushion(b, T3(x, -.01, .4215), .55, .48, .060, cloth, .02, k, 10, 9, .24)
            rounded(b, T3(x, .325, .70) @ Matrix.Rotation(-.17, 4, "X"), (.585, .024, .34), WOODP, .010, 2)
        for x in (-w / 2 - .005, w / 2 + .005):
            sweep(b, kit.smooth([Vector((x, .30, .62)), Vector((x, .0, .64)), Vector((x, -.20, .63)), Vector((x, -.235, .55)), Vector((x, -.22, .39))], 5), .014, S, 10)
    name = kit.count("Settle")
    kit.place(name, kit.again(f"Settle_{n}_{cloth}", make), F)
    hard("Settle", F @ T3(0, .04, .42), (w, .62, .84))
    for k in range(n):
        kit.SEATS.append(((F @ T3((k - (n - 1) / 2) * .62, -.06, 0)).translation, -(F.to_3x3() @ Y), None))


WAIT = [k for k in range(48) if not any(abs(-176.25 + 7.5 * k - q) < 5.0 for q in BUTTRESS)]
for k in WAIT:
    a = -176.25 + 7.5 * k
    if abs(a) < 5 or k % 4 == 3 or -72 < a < -44:
        continue                                 # in between one can walk up to the glass
    settle(a, 31.30, 4 if k % 3 else 3, 0, (kit.CLOTH, GREYC, kit.CLOTH, OCHRE)[k % 4 if k % 5 == 0 else 0])
for a in (104, 112, 120, 150, -104, -112, -120, -150, 172, -172):       # under the gallery behind the lift it is darker, and quieter
    settle(a, 22.9, 3, 0, GREYC)

for x in (-2.15, 2.15):                          # two rows back to back behind the board, and two that face the lift
    for y, t in ((19.05, 0), (18.25, 180)):
        settle(x, y, 4, t, (GREYC, kit.CLOTH)[x > 0], flat=True)
for x in (-6.9, 6.9):
    settle(x, 10.6, 3, 90 if x < 0 else -90, kit.CLOTH, flat=True)

# what they carry. Everything stands beside a seat, because it belongs to somebody
BAGS = {}


def bag(kind, M):
    """Luggage. Each kind is one mesh."""
    def case(b):
        rounded(b, T3(0, 0, .29), (.44, .19, .54), HIDE, .035, 3)
        for z in (.13, .45):
            rounded(b, T3(0, 0, z), (.452, .202, .030), S, .004, 1)
        for x in (-.13, .13):
            rounded(b, T3(x, -.103, .45), (.05, .016, .055), BZ, .004, 1)
        sweep(b, kit.smooth([Vector((-.08, 0, .555)), Vector((-.07, 0, .60)), Vector((.07, 0, .60)), Vector((.08, 0, .555))], 4), .010, D, 10)
        for x in (-.18, .18):
            for y in (-.07, .07):
                rounded(b, T3(x, y, .012), (.03, .03, .026), D, .006, 1)

    def duffel(b):
        rows = []
        for t in np.linspace(0, 1, 15):
            k = (1 - abs(2 * t - 1) ** 5) ** .5 * (1 + .05 * math.sin(9 * t)) if 0 < t < 1 else .02
            rows.append([Vector(((t - .5) * .74, .165 * k * math.cos(q), .155 + .155 * k * max(math.sin(q), -.93) * (1 - .10 * math.sin(7 * t + 2 * q)))) for q in np.linspace(0, math.tau, 22, endpoint=False)])
        loft(b, rows, GREENC)
        for x in (-.17, .17):
            sweep(b, kit.smooth([Vector((x, -.168, .10)), Vector((x * .9, -.15, .25)), Vector((x * .5, -.05, .38)), Vector((0, -.02, .40)), Vector((-x * .0, .0, .40))], 5), .011, HIDE, 8)
            sweep(b, kit.smooth([Vector((x, y * .172, .155 + .165 * s_)) for y, s_ in ((-.3, -.9), (-1, 0), (-.7, .72), (0, 1.0), (.7, .72), (1, 0), (.3, -.9))], 4), .010, HIDE, 8)

    def bundle(b):                               # a blanket with everything in it, tied twice
        rows = []
        for t in np.linspace(0, 1, 13):
            k = math.sin(math.pi * (t * .92 + .04)) ** .55 * (1 - .22 * (math.exp(-((t - .33) / .05) ** 2) + math.exp(-((t - .67) / .05) ** 2)))
            rows.append([Vector((.25 * k * math.cos(q) * (1 + .07 * math.sin(5 * q + 9 * t)), (t - .5) * .62, .20 + .20 * k * max(math.sin(q), -.96) * (1 + .06 * math.sin(3 * q + 4 * t)))) for q in np.linspace(0, math.tau, 24, endpoint=False)])
        loft(b, rows, RUST)
        for y in (-.105, .105):
            sweep(b, [Vector((.205 * math.cos(q), y, .20 + .168 * max(math.sin(q), -1))) for q in np.linspace(0, math.tau, 25)], .008, OCHRE, 6)

    def chest(b):                                # a family's box, with its corners mended
        rounded(b, T3(0, 0, .20), (.72, .42, .36), WOOD, .010, 2)
        rounded(b, T3(0, 0, .405), (.74, .44, .055), WOOD, .010, 2)
        for x in (-.35, .35):
            for y in (-.205, .205):
                rounded(b, T3(x, y, .20), (.05, .05, .375), STEEL, .006, 1)
        rounded(b, T3(0, -.222, .36), (.09, .016, .12), BZ, .004, 1)
        for x in (-.372, .372):
            sweep(b, kit.smooth([Vector((x, -.08, .27)), Vector((x * 1.08, -.06, .25)), Vector((x * 1.08, .06, .25)), Vector((x, .08, .27))], 4), .011, D, 8)

    def trolley(b):
        rounded(b, T3(0, 0, .175), (.62, 1.02, .030), S, .012, 2)
        for x in (-.24, .24):
            for y in (-.38, .38):
                m = T3(x, y, .065) @ Matrix.Rotation(math.pi / 2, 4, "Y")
                revolve(b, [(.063, -.016), (.065, -.012), (.065, .012), (.063, .016), (.030, .018), (.030, -.018)], [D, D, D, S, S, S], m, 20)
                rounded(b, T3(x, y, .125), (.055, .06, .075), S, .008, 1)
        sweep(b, kit.smooth([Vector((-.26, .47, .18)), Vector((-.26, .52, .6)), Vector((-.24, .58, .98)), Vector((.24, .58, .98)), Vector((.26, .52, .6)), Vector((.26, .47, .18))], 6), .015, STEEL, 12)
        rounded(b, T3(0, .525, .62), (.50, .012, .05), STEEL, .004, 1)
    make = dict(case=case, duffel=duffel, bundle=bundle, chest=chest, trolley=trolley)[kind]
    kit.place(kit.count(f"Bag_{kind.title()}"), kit.again("Bag_" + kind, make), M)
    BAGS[kind] = BAGS.get(kind, 0) + 1


turned = lambda a, r, t, z=0.0: looking(at(a, r, z), OUTW(a)) @ kit.RZ(t)     # noqa: E731
for a, r, t, kind in ((-20.4, 31.2, 8, "case"), (-20.9, 30.8, 70, "duffel"), (20.6, 31.3, -12, "chest"), (21.0, 31.25, 15, "bundle"), (43.2, 31.5, 4, "case"), (43.0, 30.85, 82, "case"), (49.6, 31.2, 20, "duffel"), (80.5, 31.3, 0, "trolley"),
                      (57.8, 30.75, 95, "bundle"), (-42.6, 31.3, -7, "chest"), (-80.4, 30.8, 60, "bundle"), (110, 31.3, 3, "case"), (128.2, 31.2, 75, "duffel"), (-118, 31.3, 0, "chest"),
                      (-134, 31.2, 18, "case"), (-142, 31.0, 80, "duffel"), (148.5, 23.1, 10, "bundle"), (154, 23.0, 0, "case"), (-154, 23.0, 78, "duffel"), (115.9, 22.95, 0, "chest"), (-116.1, 22.9, 86, "case"), (173.8, 31.3, 15, "case"), (174.6, 31.15, 100, "bundle")):
    z = .449 if (a, kind) == (21.0, "bundle") else 0
    bag(kind, turned(a if not z else 20.6, r, t, z))
bag("case", turned(80.5, 31.3, 90, .19) @ T3(-.22, .0, 0))
bag("duffel", turned(80.5, 31.3, 4, .19) @ T3(0, .22, 0))

# ================================================================ trade: four places, each behind a shutter of its own


def shop(name, title, tint, shutter):
    """A bay under the gallery: two side walls, a beam with the shutter's housing and the name, a counter. Returns its frame on the floor at the inner wall, in which -Y runs to the walk."""
    a, w = SHOPS[name]
    F = inner(a)
    b = bmesh.new()
    back, front_ = -.06, -3.62                   # from the wall to the front
    for s in (-1, 1):
        rounded(b, F @ T3(s * (w / 2 + .05), (back + front_) / 2, 1.5), (.10, back - front_, 3.0), P, .015, 2)
        rounded(b, F @ T3(s * (w / 2 + .05), (back + front_) / 2, .105), (.13, back - front_ + .02, .24), S, .012, 1)
        rounded(b, F @ T3(s * (w / 2 + .05), front_ - .02, 1.5), (.17, .17, 3.02), S, .02, 2)
        for side, x in ((s, s * (w / 2 + .10)), (-s, s * (w / 2))):        # panels on both faces, a rail against carts, and a duct for the cables
            q = F @ facing((x, 0, 0), (side, 0, 0))
            flip = -1 if (q.to_3x3() @ X).dot(F.to_3x3() @ Y) < 0 else 1
            for i in range(3):
                y0 = (back + front_) / 2 + (i - 1) * 1.13
                for z, h, c in ((.28, .625, tint), (1.02, 1.04, L), (2.14, .76, L)):
                    kit.plate(b, flat_at(q @ T3(flip * y0 - .53, z)), 1.06, h, c, .010, .02, False)
            rounded(b, q @ T3(flip * (back + front_) / 2, .98, .022), (3.3, .05, .024), BZ, .008, 2)
            if side == s:                        # whoever comes along the wall reads the name as well
                with layers.on(b):
                    sign(b, q @ T3(flip * (back + front_) / 2, 2.52), title, 2.0, frame_=S)
                sweep(b, [q @ Vector((flip * (front_ + .35), z, .035)) for z in (.3, 2.9)], .016, D, 8)
                for z in (.6, 1.5, 2.4):
                    rounded(b, q @ T3(flip * (front_ + .35), z, .03), (.06, .03, .05), S, .005, 1)
        for z in (.5, 1.4, 2.3):
            kit.fastener(b, F @ facing((s * (w / 2 + .05), front_ - .106, z), -Y), .010)
        hard("Shop", F @ T3(s * (w / 2 + .05), (back + front_) / 2, 1.5), (.14, back - front_, 3.0))
    rounded(b, F @ T3(0, front_ - .03, 2.93), (w + .28, .34, .62), tint, .03, 2)                       # the housing the shutter rolls up in
    rounded(b, F @ T3(0, front_ - .03, 2.60), (w - .06, .20, .05), D, .01, 1)
    sign(b, F @ facing((0, front_ - .205, 2.95), -Y), title, min(w * .62, 2.5), frame_=BZ)
    for s in (-1, 1):                            # the track it runs in
        rounded(b, F @ T3(s * (w / 2 - .02), front_ - .02, 1.3), (.05, .07, 2.6), STEEL, .008, 1)
    rounded(b, F @ T3(0, (back + front_) / 2, 3.03), (w + .1, back - front_, .05), L, .01, 1)                            # a roof against dust from the gallery
    for y in (-1.15, -2.55):
        lamp_box(b, Matrix.Translation(F @ Vector((0, y, 3.005))) @ F.to_3x3().to_4x4() @ Matrix.Rotation(math.pi, 4, "X"), w - .8, .12, kit.LIT, S, .045)
    finish(b, f"Shop_{name}")
    b = bmesh.new()                              # slats of steel, drawn up
    n = 26
    for i in range(n):
        z = -.05 - i * .1
        rounded(b, T3(0, 0, z), (w - .10, .022, .094), shutter, .006, 1)
        rounded(b, T3(0, -.012, z - .02), (w - .14, .012, .02), S, .003, 1)
    rounded(b, T3(0, 0, -n * .1 - .02), (w - .10, .05, .06), BZ, .01, 1)
    rest = F @ T3(0, front_ - .02, 2.60 + n * .1 * .012)
    o = finish(b, f"Shutter_{name}", None, rest.translation)
    o.rotation_euler = rest.to_euler()
    o.scale = (1, 1, .012)                       # rolled up, it is only a thick edge. It comes down with the clip
    kit.clip(f"{name}_Close", o, "scale", [(1, (1, 1, .012)), (48, (1, 1, 1))])
    LIGHTS.append(f"Shop_{name}")
    return F


def shelves(b, F, x0, x1, y, zs, deep=.42, mat=None, back=True):
    """Steel uprights with boards between them, against the back wall."""
    mat = WOODP if mat is None else mat
    for x in np.linspace(x0, x1, max(2, round((x1 - x0) / 1.25) + 1)):
        for q in (0, deep - .04):
            rounded(b, F @ T3(x, y - .02 - q, max(zs) / 2 + .12), (.04, .04, max(zs) + .24), S, .005, 1)
    for z in zs:
        rounded(b, F @ T3((x0 + x1) / 2, y - deep / 2, z - .015), (x1 - x0 + .03, deep - .016, .030), mat, .005, 1)
    if back:
        rounded(b, F @ T3((x0 + x1) / 2, y + .010, max(zs) / 2 + .1), (x1 - x0, .012, max(zs)), S, .003, 1)


def counter(b, F, x0, x1, y, deep=.70, top=WOOD, front_=None, high=.95):
    """A counter with a foot, panels and a worn edge."""
    front_ = B if front_ is None else front_
    w, c = x1 - x0, (x0 + x1) / 2
    rounded(b, F @ T3(c, y, .07), (w - .10, deep - .16, .14), D, .01, 1)
    rounded(b, F @ T3(c, y, (high + .10) / 2), (w, deep - .06, high - .13), front_, .012, 2)
    n = max(1, round(w / .85))
    for i in range(n):                           # framed panels on the walk's side
        q = F @ facing((x0 + w * (i + .5) / n, y - deep / 2 + .030, .53), -Y)
        kit.plate(b, flat_at(q @ T3(-w / n / 2 + .045, -.34)), w / n - .09, .68, front_, .010, .02, False)
    rounded(b, F @ T3(c, y, high - .02), (w + .08, deep + .06, .045), top, .014, 3)
    rounded(b, F @ T3(c, y - deep / 2 - .008, .25), (w - .1, .03, .03), BZ, .008, 1)                # a bar that boots scrape along
    hard("Counter", F @ T3(c, y, high / 2), (w + .06, deep + .04, high))


CR = "trade/containers/"
# ---- parts and repair: a mender from the Loose Tide. What is broken lies on the bench, what is mended hangs on the wall
F = shop("Parts", "Parts and repair", RUSTP, STEEL)
b = bmesh.new()
shelves(b, F, -1.85, .55, -.08, (.42, .95, 1.48, 2.02), .46, S)
counter(b, F, -1.95, .85, -3.10, .72, WOOD, S)
rounded(b, F @ T3(1.30, -.40, .90), (1.20, .70, .06), WOOD, .012, 2)          # the workbench, with a vise
for x in (.78, 1.82):
    for y in (-.12, -.68):
        rounded(b, F @ T3(x, y, .44), (.06, .06, .88), S, .006, 1)
rounded(b, F @ T3(1.30, -.40, .30), (1.1, .6, .03), S, .005, 1)
m = F @ T3(1.66, -.68, .93)
rounded(b, m @ T3(0, 0, .03), (.16, .18, .06), S, .01, 2)
rounded(b, m @ T3(0, .05, .10), (.14, .06, .11), S, .01, 2)
rounded(b, m @ T3(0, -.06, .10), (.14, .05, .11), S, .01, 2)
sweep(b, [m @ Vector((0, -.20, .07)), m @ Vector((0, .05, .07))], .013, STEEL, 12)
sweep(b, [m @ Vector((-.11, -.19, .07)), m @ Vector((.11, -.19, .07))], .007, STEEL, 8)
q = F @ facing((1.30, -.030, 1.62), -Y)          # a board where every tool has its outline
rounded(b, q @ T3(0, 0, .010), (1.15, .92, .018), WOODP, .004, 1)
for i in range(11):
    x, y, h = -.48 + .19 * (i % 6), .22 - .44 * (i // 6), rng.uniform(.17, .32)
    rounded(b, q @ T3(x, y - .027, .030), (.022, h, .016), (S, STEEL)[i % 2], .005, 1)
    if i % 3 == 0:
        revolve(b, [(.040, -.010), (.040, .010), (.022, .010), (.022, -.010)], STEEL, q @ T3(x, y + h / 2, .034), 16)
    elif i % 3 == 1:
        rounded(b, q @ T3(x, y - h / 2 - .03, .032), (.032, .11, .030), (RUST, B)[i % 2], .010, 2)
    else:
        rounded(b, q @ T3(x, y + h / 2 + .003, .034), (.085, .037, .031), S, .006, 1)
for i in range(9):                               # drawers for small things
    q = F @ facing((-1.55 + .24 * i, -.40, .14), -Y)
    rounded(b, q @ T3(0, 0, .0), (.225, .20, .16), (L, L, B)[i % 3], .006, 1)
    rounded(b, q @ T3(0, .01, .084), (.07, .022, .012), BZ, .004, 1)
sweep(b, kit.smooth([F @ Vector(v) for v in ((1.05, -.25, .935), (1.15, -.35, 1.15), (1.02, -.45, 1.42), (1.10, -.55, 1.45))], 6), .009, S, 8)      # a lamp on a bent arm
revolve(b, [(.012, .07), (.03, .05), (.075, 0), (.072, 0), (.0, .03)], [B, B, B, kit.LIT], Matrix.Translation(F @ Vector((1.10, -.57, 1.38))), 24, closed=False)
finish(b, "Parts_Fittings")
hard("Bench", F @ T3(1.3, -.4, .47), (1.2, .7, .94))
for file, x, y, z, t in (("trade/goods/air_scrubber.glb", -1.5, -.28, .95, 10), ("trade/goods/water_filter.glb", -.80, -.28, .95, -8), ("trade/goods/ship_lamp.glb", -.20, -.28, .95, 30), ("trade/goods/ship_lamp.glb", .18, -.30, .95, -14), ("trade/goods/field_coil.glb", 1.45, -1.55, 0, 90),
                         ("trade/goods/stun_cells.glb", -1.55, -.28, 1.48, 0), ("trade/goods/precision_lens.glb", -1.0, -.28, 1.48, 12), ("trade/goods/translator.glb", -.45, -.28, 1.48, 4), ("trade/goods/water_filter.glb", 1.12, -.36, .93, 24), ("trade/goods/translator.glb", -.9, -3.08, .955, 15)):
    prop(file, F @ T3(x, y, z) @ kit.RZ(t))
for c, x, y, z in (("pellin_crate_s", -1.48, -.31, .42), ("pellin_crate_s", -.80, -.31, .42), ("pellin_crate_s", -.1, -.31, .42), ("pellin_crate_s", -1.4, -.31, 2.02), ("pellin_crate_s", -.3, -.31, 2.02)):
    prop(CR + c + ".glb", F @ T3(x, y, z))
pane("Screen_Parts_01", F @ T3(.52, -3.02, 1.06) @ facing((0, 0, 0), (0, -.9, .5)), .30, .30 * 560 / 1024, "COUNTER", "station_shop")
PANELS = [(F @ T3(.52, -3.02, 1.06) @ facing((0, 0, 0), (0, -.9, .5)), .30, .30 * 560 / 1024)]
empty("Stand_Parts", F @ Vector((-.3, -2.35, 0)), F.to_3x3() @ -Y)
empty("Interact_Parts", F @ Vector((-.3, -3.95, 0)), F.to_3x3() @ Y)

# ---- provisions: what a ship eats, in crates and bins. A scale, a cold crate, strings of dried things
F = shop("Provisions", "Provisions", OCHREP, STEEL)
b = bmesh.new()
shelves(b, F, -2.35, 2.35, -.08, (.50, 1.05, 1.58, 2.10), .50, WOODP)
counter(b, F, -2.45, .75, -3.10, .74, WOOD, WOODP)
for i in range(3):                               # bins with a slanted front, full of grain and roots
    q = F @ T3(2.13, -3.05 + .62 * i, 0)
    rounded(b, q @ T3(0, 0, .28), (.62, .56, .56), WOOD, .010, 1)
    rounded(b, q @ T3(0, 0, .565), (.66, .60, .030), WOODP, .008, 1)
    rounded(b, q @ T3(0, 0, .582), (.54, .48, .012), (OCHRE, EARTH, RUST, WOODP)[i], .004, 1)
    for _ in range(46):
        x, y = rng.uniform(-.23, .23), rng.uniform(-.20, .20)
        r = rng.uniform(.026, .046)
        kit.ball(b, q @ T3(x, y, .59 + .05 * (1 - (x / .27) ** 2 - (y / .24) ** 2)) @ Matrix.Rotation(rng.uniform(0, 3), 4, (rng.random(), rng.random(), .3)), (r * rng.uniform(1.0, 1.6), r, r), (OCHRE, WOOD, RUST, WOODP)[i], 8)
    hard("Bin", q @ T3(0, 0, .3), (.66, .6, .6))
for i in range(9):                               # strings of dried fruit from the roof
    p = F @ Vector((-2.1 + .52 * i, -2.55 - .1 * (i % 2), 2.98))
    h = rng.uniform(.35, .6)
    sweep(b, [p, p - Z * h], .003, OCHRE, 5)
    for j in range(int(h / .055)):
        kit.ball(b, Matrix.Translation(p - Z * (.06 + .055 * j)) @ Matrix.Rotation(rng.uniform(0, 3), 4, "Z"), (.030, .022, .026), (RUST, OCHRE, GREENC)[i % 3], 8)
finish(b, "Provisions_Fittings")
for file, x, z, t in [("trade/goods/tinned_food.glb", -2.2 + .17 * i, 1.05, 20 * i) for i in range(8)] + [("trade/goods/tea.glb", -.7 + .24 * i, 1.05, 9 * i) for i in range(4)] + [("trade/goods/ration.glb", .5 + .22 * i, 1.05, 5 * i) for i in range(6)] \
        + [("trade/goods/spirits.glb", 1.4 + .16 * i, 1.58, 30 * i) for i in range(5)] + [("trade/goods/grain.glb", -2.1 + .5 * i, 1.58, 11 * i) for i in range(5)] + [("trade/goods/seed_stock.glb", .5, 1.58, 0), ("trade/goods/seed_stock.glb", .85, 1.58, 16)]:
    prop(file, F @ T3(x, -.33, z) @ kit.RZ(t))
for c, x, y, z, t in (("marowen_crate_s", -1.95, -.33, .50, 0), ("marowen_crate_s", -1.25, -.33, .50, 0), ("marowen_crate_s", .2, -.33, .50, 0), ("human_crate_s", 1.0, -.33, .50, 0), ("marowen_crate_s", 1.75, -.33, .50, 0), ("marowen_crate_s", -1.6, -.33, 2.10, 0),
                      ("ombrey_crate_s", .6, -.33, 2.10, 0), ("crate_cold", -2.0, -1.10, 0, 90), ("marowen_crate_m", 2.0, -1.0, 0, 0), ("marowen_crate_m", 2.0, -1.0, .6, 0)):
    prop(CR + c + ".glb", F @ T3(x, y, z) @ kit.RZ(t))
m = F @ T3(-.05, -3.02, 1.06) @ facing((0, 0, 0), (0, -.9, .5))
pane("Screen_Provisions_01", m, .30, .30 * 560 / 1024, "COUNTER", "station_shop")
PANELS.append((m, .30, .30 * 560 / 1024))
empty("Stand_Provisions", F @ Vector((-.9, -2.3, 0)), F.to_3x3() @ -Y)
empty("Interact_Provisions", F @ Vector((-.9, -3.95, 0)), F.to_3x3() @ Y)

# ---- letters and parcels: what goes by hand on a ship because no relay reaches there, or because somebody wants it so
F = shop("Letters", "Letters and parcels", E, STEEL)
b = bmesh.new()
counter(b, F, -2.05, 1.15, -3.10, .70, WOODP, B)
W_, H_, n, k_ = 4.0, 2.1, 16, 9                  # one pigeonhole for each ship that calls here
rounded(b, F @ T3(0, -.08, .25 + H_ / 2), (W_, .02, H_), E, .004, 1)
for i in range(n + 1):
    rounded(b, F @ T3(-W_ / 2 + W_ * i / n, -.26, .25 + H_ / 2), (.014, .34, H_), WOODP, .003, 1)
for j in range(k_ + 1):
    rounded(b, F @ T3(0, -.26, .25 + H_ * j / k_), (W_ + .014, .344, .014), WOODP, .003, 1)
for i in range(n):
    for j in range(k_):
        q = F @ T3(-W_ / 2 + W_ * (i + .5) / n, -.25, .25 + H_ * j / k_ + .008)
        if rng.random() < .62:
            x = -.095
            while x < .07:
                t, h = rng.uniform(.006, .022), rng.uniform(.12, .185)
                rounded(b, q @ T3(x + t / 2, rng.uniform(-.02, .03), h / 2) @ Matrix.Rotation(rng.uniform(-.05, .09), 4, "Y"), (t, .25, h), rng.choice((GREYC, WOODP, L, OCHRE, WHITEP, L)), .001, 1)
                x += t + rng.uniform(.003, .03)
        rounded(b, q @ facing((0, -.186, -.008), -Y), (.10, .016, .004), rng.choice((BZ, BZ, L)), .001, 1)
rounded(b, F @ T3(0, -.27, .12), (W_, .36, .24), S, .01, 1)
for x, y, z, sx, sy, sz, c in ((1.72, -1.6, 0, .5, .42, .36, GREYC), (1.70, -1.62, .36, .40, .36, .22, WOODP), (1.68, -2.25, 0, .46, .5, .28, OCHRE), (-1.55, -3.05, .955, .34, .26, .16, GREYC), (-1.62, -2.0, 0, .55, .42, .50, WOODP), (-1.6, -2.02, .5, .38, .30, .20, GREYC)):          # parcels, tied
    q = F @ T3(x, y, z + sz / 2) @ kit.RZ(rng.uniform(-14, 14))
    rounded(b, q, (sx, sy, sz), c, .012, 2)
    for v in ((sx + .006, .008, sz + .006), (.008, sy + .006, sz + .006)):
        rounded(b, q, v, HIDE, .002, 1)
q = F @ T3(.35, -3.05, .955)                     # a balance
revolve(b, [(.10, 0), (.10, .012), (.06, .02), (.014, .03), (.012, .30), (.0, .31)], BZ, q, 28, closed=False)
sweep(b, [q @ Vector((-.17, 0, .285)), q @ Vector((0, 0, .30)), q @ Vector((.17, 0, .285))], .007, BZ, 10)
for s in (-1, 1):
    revolve(b, [(.0, .07), (.05, .072), (.085, .09), (.083, .092), (.05, .076), (0, .074)], BZ, q @ T3(s * .17, 0, 0), 28, closed=False)
    for t in range(3):
        u = math.tau * t / 3
        sweep(b, [q @ Vector((s * .17, 0, .285)), q @ Vector((s * .17 + .082 * math.cos(u), .082 * math.sin(u), .091))], .0016, BZ, 5)
finish(b, "Letters_Fittings")
m = F @ T3(-.45, -3.02, 1.06) @ facing((0, 0, 0), (0, -.9, .5))
pane("Screen_Letters_01", m, .30, .30 * 560 / 1024, "COUNTER", "station_shop")
PANELS.append((m, .30, .30 * 560 / 1024))
prop("trade/goods/ship_log.glb", F @ T3(-1.0, -3.02, .955) @ kit.RZ(8))
empty("Stand_Letters", F @ Vector((-.5, -2.3, 0)), F.to_3x3() @ -Y)
empty("Interact_Letters", F @ Vector((-.5, -3.95, 0)), F.to_3x3() @ Y)

# ---- warm clothing: everybody's idea of a comfortable room is a different one, so a traveler needs a coat more often than a ticket
F = shop("Clothing", "Warm clothing", kit.TEAL, STEEL)
b = bmesh.new()
counter(b, F, -.45, 2.1, -3.10, .74, WOODP, kit.TEAL)
shelves(b, F, .35, 2.1, -.08, (.45, .95, 1.45, 1.95), .46, WOODP)
for i in range(16):                              # folded blankets and jackets
    z = (.45, .95, 1.45, 1.95)[i // 4]
    x = .62 + .40 * (i % 4)
    for j in range(rng.randrange(2, 6)):
        rounded(b, F @ T3(x + rng.uniform(-.01, .01), -.30, z + .032 + .058 * j), (.35 - .01 * j, .34, .054), rng.choice((kit.BLANKET, OCHRE, GREYC, RUST, GREENC, kit.CLOTH)), .020, 3)
sweep(b, [F @ Vector((-2.05, -.62, 1.78)), F @ Vector((.05, -.62, 1.78))], .016, STEEL, 12)                     # coats on a rail
for x in (-2.0, 0):
    sweep(b, [F @ Vector((x, -.62, 1.78)), F @ Vector((x, -.02, 1.90))], .012, S, 10)


def coat(b, M, c, lining, k):
    """A coat on a hanger: shoulders, sleeves that hang, and a heavy hem."""
    sweep(b, kit.smooth([M @ Vector(v) for v in ((0, 0, .03), (.0, .03, .055), (0, .0, .075), (0, -.02, .05))], 4), .004, STEEL, 6)
    n = 28
    rows = []
    for z, w, d_ in ((0, .07, .05), (-.03, .20, .07), (-.08, .43, .10), (-.16, .45, .125), (-.45, .42, .135), (-.80, .47, .15), (-1.05, .50, .165), (-1.07, .49, .16)):
        rows.append([M @ Vector((d_ / 2 * math.copysign(abs(math.sin(q)) ** .8, math.sin(q)) * (1 + .22 * math.sin(6 * q + k) * min(1, -z)), w / 2 * math.cos(q), z)) for q in np.linspace(0, math.tau, n, endpoint=False)])
    loft(b, rows, lambda i, j: lining if i == 0 else c)
    for s in (-1, 1):
        sweep(b, kit.smooth([M @ Vector(v) for v in ((0, s * .19, -.09), (.01, s * .245, -.20), (.02, s * .265, -.45), (.015, s * .255, -.68))], 4), lambda t: .062 - .014 * t, c, 12)


for i in range(10):
    coat(b, F @ T3(-1.92 + .19 * i, -.62, 1.70 - .004 * (i * 5 % 11)) @ kit.RZ(rng.uniform(-7, 7)), (kit.BLANKET, RUST, GREYC, OCHRE, kit.CLOTH, GREENC)[i % 6], (OCHRE, GREYC)[i % 2], i)
rounded(b, F @ T3(-1.0, -.42, .30), (2.1, .60, .04), WOODP, .008, 1)              # boots below
for x in (-2.0, -.0):
    rounded(b, F @ T3(x, -.42, .15), (.05, .55, .30), S, .006, 1)
for i in range(7):
    for s in (-1, 1):
        q = F @ T3(-1.88 + .29 * i + s * .055, -.46, .32)
        loft(b, [[q @ Vector((.045 * k * math.cos(t), y0 + d_ * math.sin(t), z)) for t in np.linspace(0, math.tau, 12, endpoint=False)] for z, k, y0, d_ in ((0, 1, -.05, .13), (.025, 1.05, -.05, .135), (.06, 1, -.045, .125), (.10, .95, .0, .075), (.24, 1.05, .01, .072), (.26, 1.0, .01, .068))], (HIDE, D, WOOD)[i % 3])
finish(b, "Clothing_Fittings")
hard("Shelf", F @ T3(-1.0, -.45, 1.0), (2.2, .7, 2.0))
m = F @ T3(1.55, -3.02, 1.06) @ facing((0, 0, 0), (0, -.9, .5))
pane("Screen_Clothing_01", m, .30, .30 * 560 / 1024, "COUNTER", "station_shop")
PANELS.append((m, .30, .30 * 560 / 1024))
for i in range(3):
    prop("trade/goods/heat_pack.glb", F @ T3(.9 + .18 * i, -3.05, .955) @ kit.RZ(25 * i))
prop("trade/goods/mended_cloth.glb", F @ T3(-.1, -3.08, .955) @ kit.RZ(-6))
prop(CR + "hallin_crate_m.glb", F @ T3(-1.75, -2.2, 0) @ kit.RZ(4))
plant("tulip_a", F @ Vector((.35, -3.05, .955)), F.to_3x3() @ -Y, "vase_tulip")
empty("Stand_Clothing", F @ Vector((.6, -2.3, 0)), F.to_3x3() @ -Y)
empty("Interact_Clothing", F @ Vector((.6, -3.95, 0)), F.to_3x3() @ Y)
b = bmesh.new()
for m, w, h in PANELS:                           # each trader's pane stands on a foot of its own
    rounded(b, m @ T3(0, 0, -.014), (w + .03, h + .03, .024), S, .006, 2)
    rounded(b, m @ T3(0, -h / 2 + .02, -.05), (.10, .05, .06), S, .008, 1)
    loft(b, [kit.ring_of(flat_at(m @ T3(-w / 2, -h / 2)), 0, w, 0, h, g, l, .006, m=1) for g, l in ((.014, -.003), (.014, .004), (.010, .006), (.002, .005), (.0005, .001), (.0005, -.003))], S, cap=False)
finish(b, "Trader_Panes")

# ================================================================ the clinic's queue: seats along the wall, and the way to the door stays free
for k, a in enumerate((12.0, 17.6, 23.2)):
    F = inner(a, 22.02)
    n = 3
    settle(a, 22.5, n, 0, GREENC)
b = bmesh.new()
F = inner(25.6)
pw = 1.10
m = F @ facing((-.35, -.03, 2.05), -Y)
for a, n in ((23.4, "CLINIC"),):
    m = inner(a) @ facing((0, -.03, 2.12), -Y)
    rounded(b, m @ T3(0, 0, -.006), (pw + .07, pw * 560 / 1024 + .07, .045), S, .012, 2)
    loft(b, [kit.ring_of(flat_at(m @ T3(-pw / 2, -pw * 560 / 2048)), 0, pw, 0, pw * 560 / 1024, g, l, .01, m=1) for g, l in ((.018, .014), (.018, .026), (.012, .030), (.002, .028), (.0005, .020), (.0005, .014))], S, cap=False)
    pane("Screen_Clinic_01", m @ T3(0, 0, .0215), pw, pw * 560 / 1024, n, "station_clinic")
F = inner(36.0 - 1.9)                            # beside the door: gloves, masks, a basin to wash, and a stretcher that waits
kit.water(b, inner(9.0) @ T3(0, -.007, 0))
sign(b, inner(9.0) @ facing((0, 0, 1.78), -Y), "Drinking water", .8)
hard("Water", inner(9.0) @ T3(0, -.18, .8), (.4, .36, .5))
empty("Interact_Water", inner(9.0) @ Vector((0, -.75, 0)), -OUTW(9))
kit.stores(b, inner(35.2), "Collision_Stores_3", None, False)
finish(b, "Clinic_Queue")
b = bmesh.new()                                  # lines on the floor where the stretcher comes out
for s in (-1, 1):
    box(b, inner(30) @ T3(s * 1.15, -2.0, .001), (.08, 3.6, .006), YELLOW)
for i in range(5):
    box(b, inner(30) @ T3(0, -.9 - i * .7, .001) @ kit.RZ(-35), (2.4, .08, .006), YELLOW)
layers.lay(finish(b, "Floor_Paint_Clinic"), on=floor_)
# ---------------------------------------------------------------- opposite: who came by the transporter finds somebody who speaks their language
b = bmesh.new()
F = inner(-46.0)
rounded(b, F @ facing((0, 0, 1.55), -Y) @ T3(0, .55, .02), (2.6, 1.25, .04), WOODP, .01, 1)
sign(b, F @ facing((0, -.04, 2.45), -Y), "Interpreters", 2.0)
for i in range(12):                              # the same greeting in twelve scripts
    sign(b, F @ facing((-.84 + .56 * (i % 4), -.04, 1.98 - .145 * (i // 4)), -Y), f"office_{ids[i]}", .50)
rounded(b, F @ T3(0, -1.55, .74), (2.0, .80, .045), WOODP, .014, 3)
for s in (-1, 1):
    rounded(b, F @ T3(s * .86, -1.55, .36), (.06, .70, .72), S, .012, 1)
    rounded(b, F @ T3(s * .86, -1.55, .015), (.10, .76, .03), S, .008, 1)
rounded(b, F @ T3(0, -1.25, .52), (1.66, .02, .38), E, .004, 1)
hard("Desk", F @ T3(0, -1.55, .38), (2.0, .8, .76))
lamp_box(b, down(at(-46.0, RI + 1.5, 2.95), -46.0), 1.8, .16, kit.LIT, S, .05)          # a light of their own, because people read faces here
for s in (-.8, .8):
    sweep(b, [F @ Vector((s, -1.5, 2.95)), F @ Vector((s, -1.5, G - .33))], .012, S, 8)
finish(b, "Interpreters")
prop("trade/goods/translator.glb", F @ T3(-.6, -1.5, .763) @ kit.RZ(20))
prop("trade/goods/manuscript.glb", F @ T3(.45, -1.55, .763) @ kit.RZ(-9))
plant("lily_a", F @ Vector((1.25, -.45, 0)), OUTW(-46), "pot_large")
for x, y, f in ((-.45, -.85, -1), (.45, -.85, -1), (-.5, -2.35, 1), (.5, -2.35, 1)):
    q = F @ T3(x, y, 0) @ (Matrix() if f < 0 else kit.RZ(180))

    def chair(b):
        for sx in (-1, 1):
            sweep(b, kit.smooth([Vector((sx * .20, -.20, 0)), Vector((sx * .19, -.18, .43)), Vector((sx * .19, .16, .43)), Vector((sx * .20, .22, 0))], 5), .011, S, 10)
            sweep(b, kit.smooth([Vector((sx * .17, .16, .42)), Vector((sx * .17, .21, .62)), Vector((sx * .16, .25, .84))], 4), .010, S, 10)
        rounded(b, T3(0, -.02, .445), (.42, .41, .020), WOODP, .009, 2)
        kit.cushion(b, T3(0, -.02, .4605), .39, .38, .045, kit.CLOTH, .015, 2, 9, 8, .24)
        rounded(b, T3(0, .235, .72) @ Matrix.Rotation(-.14, 4, "X"), (.40, .018, .20), WOODP, .008, 2)
    kit.place(kit.count("Chair"), kit.again("Chair", chair), q)
    hard("Chair", q @ T3(0, 0, .42), (.44, .46, .84))
    kit.SEATS.append(((q @ T3(0, -.03, 0)).translation, -(q.to_3x3() @ Y), None))

# ================================================================ the post where the guards stand: in the middle of the traffic, with a view both ways and of the clinic's door
b = bmesh.new()
PA = 46.3
F = looking(at(PA, 24.15), OUTW(PA))
for i in range(13):                              # a counter bent round two places
    t0, t1 = rad(-112 + 224 * i / 13), rad(-112 + 224 * (i + 1) / 13)
    q = [Vector((1.55 * math.sin(t), -1.25 * math.cos(t), 0)) for t in (t0, t1)]
    m_, d_ = (q[0] + q[1]) / 2, q[1] - q[0]
    M = F @ Matrix.Translation(m_) @ Matrix((d_.normalized(), Z.cross(d_.normalized()), Z)).transposed().to_4x4()
    l = d_.length + .01
    rounded(b, M @ T3(0, 0, .56), (l, .09, 1.02), B, .010, 1)
    rounded(b, M @ T3(0, 0, .07), (l + .008, .14, .15), S, .008, 1)
    rounded(b, M @ T3(0, -.055, .80), (l - .02, .016, .05), BZ, .004, 1)
    rounded(b, M @ T3(0, .05, 1.085), (l + .03, .34, .04), E, .010, 2)
    rounded(b, M @ T3(0, .30, .76), (l, .46, .035), L, .008, 1)
    hard("Post", M @ T3(0, .05, .55), (l, .35, 1.1))
for s in (-1, 1):
    rounded(b, F @ T3(s * 1.28, .25, 1.55), (.10, .10, 3.1), P, .016, 2)
    rounded(b, F @ T3(s * 1.28, .25, .09), (.16, .16, .20), S, .012, 1)
rounded(b, F @ T3(0, -.45, 3.20), (3.0, 1.7, .22), P, .04, 3)                            # a roof, and a light under it
for y in (-1.31, .41):
    sign(b, F @ facing((0, y, 3.20), (0, -1 if y < 0 else 1, 0)) @ T3(0, 0, -.004), "Security", 1.0, frame_=S)
lamp_box(b, Matrix.Translation(F @ Vector((0, -.45, 3.09))) @ F.to_3x3().to_4x4() @ Matrix.Rotation(math.pi, 4, "X"), 2.0, .22, kit.LIT, S, .05)
sign(b, F @ facing((0, -1.305, .55), -Y), "Ask here", .8)
finish(b, "Security_Post")
pb = bmesh.new()
for i, (x, k) in enumerate(((-.62, "WATCH"), (.62, "POST")), 1):
    m = F @ T3(x, -.72, 1.06) @ facing((0, 0, 0), (-.25 * (1 if x > 0 else -1), .9, .55))
    w, h = .62, .62 * 560 / 1024
    rounded(pb, m @ T3(0, 0, -.016), (w + .04, h + .04, .028), S, .008, 2)
    rounded(pb, F @ T3(x, -.78, .90), (.08, .06, .26), S, .01, 1)
    loft(pb, [kit.ring_of(flat_at(m @ T3(-w / 2, -h / 2)), 0, w, 0, h, g, l, .008, m=1) for g, l in ((.018, -.004), (.018, .006), (.012, .009), (.002, .007), (.0005, .001), (.0005, -.004))], S, cap=False)
    pane(f"Screen_Security_{i:02d}", m, w, h, k, ("station_security", "station_calls")[i - 1])
finish(pb, "Security_Panes")
empty("Stand_Security_01", F @ Vector((-.6, .05, 0)), F.to_3x3() @ Vector((-.5, -1, 0)))
empty("Stand_Security_02", F @ Vector((.6, .05, 0)), F.to_3x3() @ Vector((.5, -1, 0)))
empty("Interact_Security", F @ Vector((0, -1.95, 0)), F.to_3x3() @ Y)

# ================================================================ meals: one long counter, and tables where nobody asks who sits beside whom
b = bmesh.new()
F = inner(-61.5)
ring(b, [(24.75, 0), (24.75, .12), (24.82, .14), (24.82, .90), (24.9, .905), (24.9, .95), (24.15, .95), (24.15, .905), (24.2, .90), (24.2, 0)], [D, D, kit.TEAL, STEEL, STEEL, STEEL, STEEL, STEEL, L], -71, -52)
for a in (-71, -52):
    rounded(b, inner(a, 24.49) @ T3(0, 0, .46), (.06, .64, .92), S, .01, 1)
for k in range(5):
    hard("MealCounter", inner(-69.1 + 3.8 * k, 24.5) @ T3(0, 0, .47), (1.64, .72, .95))
for i in range(6):                               # pots sunk into it, two with a lid
    q = Matrix.Translation(at(-68.5 + 2.0 * i, 24.48, .952))
    revolve(b, [(.20, .0), (.20, .012), (.19, .016), (.172, .014), (.170, -.0), (.165, -.09), (0, -.095)] if i % 3 else [(.20, 0), (.20, .012), (.19, .02), (.12, .045), (.03, .055), (.028, .075), (0, .08)], STEEL if i % 3 == 0 else [STEEL] * 5 + [(RUST, OCHRE, GREENC)[i % 3]], q, 36, closed=False)
ring(b, [(24.95, 1.32), (24.95, 1.345), (24.55, 1.365), (24.55, 1.34)], kit.GLASS, -71, -57, closed=True)          # a shelf for plates over them
for k in range(5):
    a = -70.5 + 3.3 * k
    sweep(b, [at(a, 24.75, .94), at(a, 24.75, 1.33)], .012, STEEL, 10)
for i in range(9):
    q = at(-70 + 1.45 * i, 24.75, 1.366)
    for j in range(rng.randrange(3, 9)):
        revolve(b, [(0, 0), (.055, 0), (.105, .016), (.103, .019), (.055, .005), (0, .005)], (WHITEP, WHITEP, kit.TEAL)[i % 3], Matrix.Translation(q + Z * .008 * j), 24, closed=False)
ring(b, [(22.10, .0), (22.10, .10), (22.72, .12), (22.72, .90), (22.76, .905), (22.76, .94), (22.02, .94)], [D, D, L, STEEL, STEEL, STEEL], -71, -52)                                             # where they cook
for k in range(5):
    a = -69 + 3.8 * k
    kit.plate(b, flat_at(inner(a, 22.72) @ facing((0, -.0, 0), -Y) @ T3(-.66, .18)), 1.32, .66, STEEL, .012, .02, True)
    if k in (1, 2):
        for s in (-1, 1):
            revolve(b, [(.17, 0), (.17, .008), (.13, .010), (.12, .004), (0, .004)], [D, D, D, kit.ALARM if k == 1 and s < 0 else D], inner(a, 22.4) @ T3(s * .30, 0, .942), 32, closed=False)
        q = inner(a, 22.4) @ T3(.30, 0, .953)
        revolve(b, [(.0, 0), (.14, 0), (.15, .012), (.15, .22), (.156, .225), (.146, .225), (.140, .02), (0, .02)], STEEL, q, 36, closed=False)
        sweep(b, kit.smooth([q @ Vector(v) for v in ((.15, 0, .17), (.20, 0, .18), (.20, 0, .10), (.15, 0, .11))], 4), .008, STEEL, 8)
ring(b, [(22.9, 2.5), (22.75, 2.9), (22.02, 3.1), (22.02, 2.5)], [STEEL, STEEL, S, STEEL], -67.5, -60.0, closed=True)             # the hood
sign(b, inner(-61.5, 22.02) @ facing((0, 0, 3.45), -Y), "Meals", 2.0)
ring(b, [(22.30, 1.62), (22.30, 1.645), (22.02, 1.645), (22.02, 1.62)], WOODP, -59.5, -52.3, closed=True)                     # and a shelf of cups
for i in range(13):
    q = Matrix.Translation(at(-59 + .5 * i, 22.16, 1.646))
    revolve(b, [(0, 0), (.032, 0), (.038, .01), (.040, .085), (.037, .085), (.034, .012), (0, .010)], (B, WHITEP, kit.TEAL, RUST)[i * 5 % 4], q, 18, closed=False)
for s, r, w in ((-71.3, 23.4, 2.75), (-51.7, 22.42, .80)):          # at this end the cooks walk in
    rounded(b, inner(s, r) @ T3(0, 0, .72), (.08, w, 1.44), P, .014, 2)
    hard("MealWall", inner(s, r) @ T3(0, 0, .72), (.1, w, 1.44))
finish(b, "Meals_Counter")
hard("Kitchen", inner(-66.0) @ T3(0, -.37, .47), (3.9, .76, .95))
hard("Kitchen", inner(-57.0) @ T3(0, -.37, .47), (3.9, .76, .95))
empty("Stand_Meals_01", at(-60, 23.5), OUTW(-60))
empty("Stand_Meals_02", at(-66, 23.5), OUTW(-66))
empty("Interact_Meals", at(-60, 25.45), -OUTW(-60))


def table(M, w=2.3, set_=0):
    """A long table with a bench on both sides, for eight."""
    def make(b):
        for k in range(4):
            rounded(b, T3(0, -.30 + .20 * k, .735), (w, .194, .040), WOOD, .010, 2)
        for s in (-1, 1):
            x = s * (w / 2 - .30)
            rounded(b, T3(x, 0, .70), (.07, .72, .035), S, .006, 1)
            rounded(b, T3(x, 0, .36), (.07, .12, .66), S, .012, 1)
            rounded(b, T3(x, 0, .018), (.10, .70, .036), S, .010, 1)
            for y in (-.28, .28):
                kit.fastener(b, T3(x, y, .036), .010)
        rounded(b, T3(0, 0, .30), (w - .6, .04, .06), S, .008, 1)
        for y in (-.62, .62):
            for q in (-.085, .085):
                rounded(b, T3(0, y + q, .435), (w, .160, .036), WOOD, .010, 2)
            for s in (-1, 1):
                x = s * (w / 2 - .30)
                rounded(b, T3(x, y, .405), (.06, .30, .026), S, .006, 1)
                rounded(b, T3(x, y, .21), (.05, .08, .40), S, .008, 1)
                rounded(b, T3(x, y, .012), (.08, .28, .024), S, .006, 1)
    kit.place(kit.count("Table"), kit.again(f"Table_{w}", make), M)
    hard("Table", M @ T3(0, 0, .38), (w, .80, .76))
    for y in (-.62, .62):
        hard("TableBench", M @ T3(0, y, .23), (w, .34, .46))
        for k in range(3):
            kit.SEATS.append(((M @ T3((k - 1) * .68, y, 0)).translation, M.to_3x3() @ Vector((0, -math.copysign(1, y), 0)), None))


b = bmesh.new()
T_ = [(at(-48.2, 30.9), -48.2), (at(-54.4, 30.9), -54.4), (at(-60.6, 30.9), -60.6), (at(-66.8, 30.9), -66.8)]
for i, (p, a) in enumerate(T_):                  # by the glass, across from the counter: the seats for waiting give way to tables here
    M = looking(p, OUTW(a)) @ kit.RZ(0)
    table(M, 2.3, i)
    for k in range(7):                           # what the last ones left
        x, y = -.98 + .32 * k + rng.uniform(-.03, .03), rng.choice((-.24, .24)) + rng.uniform(-.05, .05)
        q = M @ T3(x, y, .756)
        if k % 2:
            revolve(b, [(0, 0), (.034, 0), (.040, .01), (.042, .088), (.039, .088), (.036, .012), (0, .010)], (B, WHITEP, kit.TEAL, RUST)[(k + i) % 4], q, 18, closed=False)
        else:
            revolve(b, [(0, 0), (.055, 0), (.105, .016), (.103, .019), (.055, .005), (0, .005)], (WHITEP, kit.TEAL)[k % 4 // 2], q, 26, closed=False)
            sweep(b, [q @ Vector((-.14, -.07, .004)), q @ Vector((-.14, .09, .004))], .004, STEEL, 6)
    if i in (1, 3):
        plant("violet_a" if i == 1 else "daisy_cut", M @ Vector((0, 0, .757)), OUTW(a), "pot_violet" if i == 1 else "glass_daisy")
finish(b, "Table_Things")

# ================================================================ have you seen them: a board that everybody passes between the lift and the berths
b = bmesh.new()
NOTICES = {}


def notice(M, k, w=.20, free=False, turn=0.0):
    """A sheet of paper on a pin. The free ones are parts of their own, for a game to fill."""
    h = w * 232 / 170
    q = M @ Matrix.Rotation(turn, 4, "Z")
    bb = bmesh.new() if free else b
    lay = bb.loops.layers.uv.verify()
    n = 4
    bend = lambda u, v: .003 + .010 * (1 - v) ** 2 * (.4 + .6 * abs(math.sin(k * 1.7 + u * 2)))     # noqa: E731
    vs = [[bb.verts.new(q @ Vector(((u - .5) * w, (v - .5) * h, bend(u, v)))) for v in np.linspace(0, 1, n + 1)] for u in np.linspace(0, 1, n + 1)]
    for i in range(n):
        for j in range(n):
            f = bb.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
            f.material_index = PAPER
            for lo, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lo[lay].uv = kit.picture_uv(f"notice_{k:02d}", u / n, v / n)
    if free:
        name = f"Notice_{len(NOTICES) + 1:02d}"
        NOTICES[name] = finish(bb, name, recalc=False)
        NOTICES[name]["width_m"], NOTICES[name]["height_m"] = w, round(h, 3)
    revolve(b, [(.006, .0), (.007, .010), (.004, .013), (0, .014)], (BZ, kit.RED, STEEL)[k % 3], q @ T3(0, h / 2 - .018, .002), 8, closed=False)


NA = 52.6
M = looking(at(NA, 30.95), -TAN(NA) * .75 - OUTW(NA) * .66)          # it stands across the way out of the walk, so that whoever comes from the lift sees all of it
rounded(b, M @ T3(0, .03, 1.45), (3.1, .05, 1.75), WOODP, .010, 2)
rounded(b, M @ T3(0, .03, 2.37), (3.24, .12, .09), S, .012, 2)
rounded(b, M @ T3(0, .03, .55), (3.24, .12, .07), S, .012, 2)
for s in (-1, 1):
    rounded(b, M @ T3(s * 1.60, .03, 1.24), (.08, .10, 2.48), S, .014, 2)
    rounded(b, M @ T3(s * 1.60, .03, .03), (.14, .62, .06), S, .012, 2)
    for y, o in ((-.38, -1), (.44, 1)):          # lamps on arms, far enough out to light the lowest row as well
        rounded(b, M @ T3(s * .8, y, 2.485), (1.3, .09, .05), S, .008, 1)
        rounded(b, M @ T3(s * .8, y, 2.455), (1.24, .055, .016), kit.LIT, .004, 1)
        for x in (.35, 1.25):
            sweep(b, [M @ Vector((s * x, y, 2.49)), M @ Vector((s * x, .03 + o * .05, 2.40))], .009, S, 8)
rounded(b, M @ T3(0, .03, 2.66), (.08, .05, .58), S, .008, 1)
k = 0
for side in (0, 1):                              # full on both faces
    Q = M @ T3(0, .03, 0) @ kit.RZ(180 * side) @ T3(0, -.03, 0)
    sign(b, Q @ facing((0, -.03, 2.80), -Y), "Have you seen them?", 1.9)
    for j in range(4):
        for i in range(12):
            x, z = -1.38 + .25 * i + rng.uniform(-.02, .02), 2.14 - .385 * j + rng.uniform(-.03, .03)
            if rng.random() < .10:
                continue
            free = k < 24 and (i + j + side) % 4 == 0
            notice(Q @ facing((x, .004, z), -Y), 24 + k % 24 if free else 24 + (k * 7 + 5 * i + j) % 24, .20, free, rng.uniform(-.06, .06))
            k += free
hard("Notices", M @ T3(0, .03, 1.25), (3.3, .2, 2.5))
empty("Interact_Notices", M @ Vector((0, -1.1, 0)), M.to_3x3() @ Y)
for s in (-1, 1):                                # a narrow shelf below, where people leave things
    sweep(b, kit.smooth([M @ Vector(v) for v in ((s * 1.2, .0, .60), (s * 1.2, -.14, .66), (s * 1.2, -.20, .72))], 4), .010, S, 8)
rounded(b, M @ T3(0, -.13, .735), (2.9, .20, .025), WOODP, .008, 2)
for a, r in ((-22.6, 22.0), (40.9, 22.0)):       # and ordinary notices, on two boards by the wall
    M = inner(a)
    rounded(b, M @ T3(0, -.034, 1.62), (1.55, .030, 1.15), GREYC, .006, 1)
    for z in (1.03, 2.21):
        rounded(b, M @ T3(0, -.040, z), (1.62, .05, .05), WOOD, .008, 1)
    for s in (-1, 1):
        rounded(b, M @ T3(s * .79, -.040, 1.62), (.05, .05, 1.22), WOOD, .008, 1)
    sign(b, M @ facing((0, 0, 2.42), -Y), "Notices", .9)
    for j in range(3):
        for i in range(6):
            if rng.random() < .85:
                notice(M @ facing((-.60 + .24 * i, -.0505, 1.98 - .36 * j + rng.uniform(-.03, .03)), -Y), rng.randrange(24), .20, False, rng.uniform(-.07, .07))
finish(b, "Notice_Boards", recalc=False)

# ================================================================ signs over the walk, a map by the lift, grips and the last lamps
b = bmesh.new()


def hanging(a, r, names, back=(), w=1.5, z=3.45, top=TOP, face=None):
    """A sign across the walk. names: what somebody reads who walks toward a larger angle, from top to bottom. back: the other way."""
    n = -TAN(a) if face is None else face
    F = looking(at(a, r), n)
    h = w * 192 / 1024 + .02
    rows = max(len(names), len(back))
    for side, words in ((1, names), (-1, back)):
        for i, k in enumerate(words):
            q = F @ facing((0, -side * .020, z - i * h), (0, -side, 0))
            sign(b, q, k, w)
    for s in (-1, 1):
        sweep(b, [F @ Vector((s * (w / 2 - .12), 0, z - (rows - 1) * h)), F @ Vector((s * (w / 2 - .12), 0, top))], .014, S, 10)
        revolve(b, [(.05, 0), (.05, .012), (.02, .03), (.0, .03)], S, Matrix.Translation(F @ Vector((s * (w / 2 - .12), 0, top))) @ Matrix.Rotation(math.pi, 4, "X"), 16, closed=False)


hanging(0, 27.3, ("left_clinic", "left_security", "left_trade"), w=1.5, z=3.55, face=-OUTW(0)) if False else None
FR = looking(at(0, 26.45), -OUTW(0))             # opposite the door from the lift: what lies on either hand
for i, (l, r_) in enumerate((("left_clinic", "right_provisions"), ("left_security", "right_transporter"), ("left_trade", "right_meals"))):
    for s, k in ((-1, l), (1, r_)):
        sign(b, FR @ facing((s * .82, -.02, 3.62 - i * .30), -Y), k, 1.5)
for s in (-1.45, -.1, .1, 1.45):
    sweep(b, [FR @ Vector((s, .012, 2.95)), FR @ Vector((s, .012, G - .33))], .014, S, 10)
hanging(12.5, 28.2, ("on_clinic", "on_security", "on_trade"), ("on_lift", "on_meals"), 1.7, 4.3)
hanging(-12.5, 28.2, ("on_lift", "on_clinic"), ("on_meals", "on_court"), 1.7, 4.3)
hanging(62.0, 28.2, ("on_trade", "on_court"), ("on_security", "on_clinic"), 1.7, 4.3)
hanging(-74.0, 28.2, ("on_meals", "on_lift"), ("on_court",), 1.7, 4.3)
hanging(120.0, 28.2, ("on_court",), ("on_trade", "on_security"), 1.7, 4.3)
hanging(-120.0, 28.2, ("on_meals", "on_lift"), ("on_court",), 1.7, 4.3)
finish(b, "Hanging_Signs")
b = bmesh.new()
HERE_LIT = kit.add(kit.material("Mark light", (1, .48, .11), 0, .5, 1.6))
MAPS = ((inner(6.3), 1.15, 1.58, 1), (W0 @ T3(d0 + 3.5, -.13, 0), 1.7, 1.75, 2))
for F, w, z, n in MAPS:
    h = w * 1288 / 2048
    m = F @ facing((0, -.02, z), -Y)
    o = kit.pivot(f"Map_{n:02d}", m.translation, None, m.to_euler())
    bb = bmesh.new()
    rounded(bb, T3(0, 0, -.004), (w + .09, h + .09, .045), S, .012, 2)
    loft(bb, [kit.ring_of(flat_at(T3(-w / 2, -h / 2)), 0, w, 0, h, g, l, .01, m=1) for g, l in ((.020, .016), (.020, .028), (.013, .032), (.002, .030), (.0005, .022), (.0005, .016))], BZ, cap=False)
    finish(bb, f"Map_{n:02d}_Frame", o)
    pane(f"Map_{n:02d}_Screen", T3(0, 0, .0235), w, h, "MAP", "ship_map", o)
    a, r = ((6.3, 22.8), (0, 0))[n - 1]
    p = at(a, r) if n == 1 else F @ Vector((0, -.8, 0))
    k = w / 1600                                 # the picture ship_map: 14 of its 1600 units are a meter, and the middle of the deck lies at 545, 500 of 1000
    x, y = (-w / 2 + (545 - 14 * p.x) * k, -14 * p.y * k)
    bb = bmesh.new()
    revolve(bb, [(.022, .0), (.022, .006), (.014, .010), (.008, .010), (.0, .003)], [HERE_LIT, HERE_LIT, HERE_LIT, D], T3(0, 0, 0), 24, closed=False)
    finish(bb, f"Map_{n:02d}_Here", o, (x, y, .0245))
b.free()
b = bmesh.new()
for a0, a1 in ((-94, -87), (-71.0, -71.0), (-51.3, -49), (-43, -38.9), (-36.2, -32.6), (-27.4, -25), (7.9, 7.9), (32.9, 33.9), (49, 49.9), (61.6, 65.7), (69.4, 73.3), (86, 94)):       # a rail to hold on to when the weight goes
    if a1 - a0 > 1:
        sweep(b, [at(a, RI + .085, .99) for a in np.linspace(a0 + .2, a1 - .2, max(3, round((a1 - a0) / 1.5)))], .019, D, 12)
        for a in np.linspace(a0 + .5, a1 - .5, max(2, round((a1 - a0) / 2.5))):
            sweep(b, [at(a, RI + .01, .97), at(a, RI + .085, .985)], .010, BZ, 8)
for a in (-88, -40, -27, 8.0, 41.5, 63.2, 72.3, 90):
    kit.battery(b, inner(a) @ facing((0, 0, .32), -Y) @ T3(0, 0, .012), .36, .055)
for x in (-18, -10.5, 11, 18.5):
    kit.battery(b, W0 @ facing((x, 0, 2.95), -Y) @ T3(0, 0, .012), .44, .06)
finish(b, "Rails")
# crates on their way from the bay to the shops, strapped together where they are in nobody's way
for i, (c, a, r, z, t) in enumerate((("brannoc_crate_m", 88.5, 24.6, 0, 3), ("brannoc_crate_m", 88.5, 24.6, .6, 3), ("amarit_crate_l", 91.5, 24.3, 0, -4), ("stelk_crate_m", 94.0, 23.2, 0, 90), ("human_crate_l", -92.0, 24.4, 0, 2), ("human_crate_l", -92.0, 24.4, .9, 2),
                                     ("lorune_crate_m", -94.4, 23.6, 0, 8), ("crate_live", -88.6, 23.0, 0, 0), ("oshene_crate_m", 101.5, 23.2, 0, 0), ("crate_fragile", 101.5, 24.1, 0, 5), ("kesh_crate_m", -101.5, 23.3, 0, 0), ("ombrey_crate_m", -102.0, 24.3, 0, 12), ("human_crate_m", 164, 23.2, 0, 4), ("human_crate_m", 164, 23.2, .6, 4))):
    prop(CR + c + ".glb", looking(at(a, r, z), OUTW(a)) @ kit.RZ(t))
for k, a in enumerate((-9.2, 9.6)):              # green on both sides of the way out of the lift
    plant(("aspidistra_a", "aspidistra_b")[k], at(a if k else -6.6, 22.45), OUTW(a), "pot_large")
for a in (143, 161, -143, -161):
    plant("aspidistra_a" if a > 0 else "lily_b", at(a, 22.55), OUTW(a), "pot_large")
b = bmesh.new()                                  # troughs hooked over the gallery's rail, with something green that hangs down toward the walk
for a in (-50, -58, -66, 44, 52, 60, 23, -24):
    M = outer(a, RG + .075) @ T3(0, 0, G + .80) @ kit.RZ(180)
    for x, y, w, d_ in ((0, -.110, .90, .014), (0, .110, .90, .014), (-.443, 0, .014, .206), (.443, 0, .014, .206)):
        rounded(b, M @ T3(x, y, 0), (w, d_, .20), S, .004, 1)
    rounded(b, M @ T3(0, 0, -.09), (.872, .206, .014), S, .003, 1)
    rounded(b, M @ T3(0, 0, .035), (.868, .203, .05), EARTH, .01, 2)
    for x in (-.3, .3):
        sweep(b, kit.smooth([M @ Vector(v) for v in ((x, .122, .0), (x, .124, .18), (x, .155, .275), (x, .19, .25), (x, .195, .18))], 4), .007, STEEL, 8)
    plant("pothos_hang", M @ Vector((-.18, -.02, .062)), OUTW(a))
    if a % 4 == 0:
        plant("pothos_hang", M @ Vector((.22, -.02, .062)), OUTW(a))
finish(b, "Gallery_Troughs")

empty("Entry_01", at(0, 22.9), OUTW(0))
empty("Entry_02", Vector((-1.6, 2.7, 0)), Y)
for n, a, r, f in (("Stand_01", 14, 30.3, 1), ("Stand_02", -5, 31.6, 1), ("Stand_03", 36, 25.5, 1), ("Stand_04", -33, 25.3, 1), ("Stand_05", 95, 31.7, 1), ("Stand_06", -95, 31.7, 1), ("Stand_07", 172, 31.6, 1), ("Stand_08", 28, 24.3, -1), ("Stand_09", 73, 27.0, -1), ("Stand_10", -35, 28.9, 1)):
    empty(n, at(a, r), OUTW(a) * f)
for n, x, y, z, f in (("Stand_11", 3.9, 9.0, 0, (-1, .6, 0)), ("Stand_12", -4.2, 12.6, 0, (1, -.4, 0)), ("Stand_13", 0, -25.6, G, (0, -1, 0)), ("Stand_14", 17.9, 17.9, G, (1, 1, 0))):
    empty(n, (x, y, z), f)
for k, (x, f) in enumerate(((-7.5, 1), (7.5, 1)), 1):
    empty(f"Interact_Suits_{k:02d}", W0 @ Vector((x, -1.35, 0)), W0.to_3x3() @ Y)

empty("Ship_Origin", (0, 0, 1.6), (0, -1, 0))
kit.tidy(root)
import glass  # noqa: E402

for name, (ob, shows, w, h) in SCREENS.items():
    me = ob.data
    lay = me.uv_layers.new(name="Screen")
    for lo, q in zip(me.polygons[0].loop_indices, ((0, 1), (1, 1), (1, 0), (0, 0))):
        lay.data[lo].uv = q[0], 1 - q[1]
    me.uv_layers[0].active_render = True
    ob["shows"], ob["format"], ob["width_m"], ob["height_m"] = shows, "2D", round(w, 3), round(h, 3)
if not FAST:
    solid_room.close(root, rays=900, also=[at(a, r, z) for a in range(-180, 180, 15) for r, z in ((28.2, 1.7), (24.2, G + 1.7), (24.4, 1.7), (31.9, 1.5))] + [Vector((x, y, z)) for x in (-15, -7, 0, 7, 15) for y in (4, 9, 14) for z in (1.7, 6.0)]
                     + [inner(a) @ Vector((0, -1.9, 1.6)) for a in (55.2, -15, 79.5, -80, -61.5)])

# ================================================================ lamps
bpy.context.view_layer.update()
lamps = room_lamps.Lamps(root)
WHITE, battery = (1, .95, .89), dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
angle = lambda p: math.degrees(math.atan2(p.middle[0], -p.middle[1]))     # noqa: E731
radius = lambda p: math.hypot(p.middle[0], p.middle[1])                   # noqa: E731
downward = lambda ps: [q for q in (p.side((0, 0, -1)) for p in ps) if q.area > .01]     # noqa: E731


def grouped(ps, n):
    """Neighbors along the ring become one lamp."""
    g = {}
    for p in ps:
        g.setdefault(int((angle(p) + 180.01) % 360 // (360 / n)), []).append(p)
    return [room_lamps.joined(v) for v in g.values()]


ceiling = downward(room_lamps.glowing("Ceiling_Lights", "Cabin light"))
for p in grouped([q for q in ceiling if radius(q) > 27], 12):
    lamps.add("Walk", p, 1060, color=WHITE, toward=-Z, sizes=(.5, 8.0), cone=150, alert="dim")
for p in grouped([q for q in ceiling if radius(q) < 27], 6):
    lamps.add("Gallery", p, 330, color=WHITE, toward=-Z, sizes=(.4, 9.0), cone=150, alert="dim")
for p in grouped(downward(room_lamps.glowing("Gallery_Under", "Cabin light")), 8):
    lamps.add("Under", p, 270, color=WHITE, toward=-Z, sizes=(.3, 10.0), cone=150)
for p in [q for q in downward(room_lamps.glowing("Court_Lights", "Cabin light")) if q.middle[2] < TOP - .5]:
    lamps.add("Court", room_lamps.round_(p, 2 if radius(p) < 14 else 3, (0, 0)), 2600 if radius(p) > 14 else 1500, color=WHITE, toward=-Z, sizes=(.5, 9.0), cone=150, alert="dim", power_loss="off" if radius(p) > 14 else "dim")        # people gather here when something is wrong, so the inner ring also burns on batteries
up = room_lamps.joined([q for q in (p.side((0, 0, 1)) for p in room_lamps.glowing("Court_Lights", "Cabin light")) if q.area > .01])
lamps.add("Court_Up", room_lamps.round_(up, 2, (0, 0)), 500, color=WHITE, toward=Z, sizes=(.3, 9.0), cone=160, alert="dim")
for p in downward(room_lamps.glowing("Tree_Beds", "Work light")):
    lamps.add("Trees", p, 420, color=(.90, .95, 1), toward=-Z, shape="panel", sizes=(1.5, 1.5), cone=60)
for name in LIGHTS:
    lamps.add("Shops", room_lamps.joined(downward(room_lamps.glowing(name, "Cabin light"))), 115, color=WHITE, toward=-Z, sizes=(1.2, 3.2), cone=150)
lamps.add("Interpreters", room_lamps.joined(downward(room_lamps.glowing("Interpreters", "Cabin light"))), 75, color=WHITE, toward=-Z, sizes=(.16, 1.8), cone=140)
lamps.add("Post", room_lamps.joined(downward(room_lamps.glowing("Security_Post", "Cabin light"))), 70, color=WHITE, toward=-Z, sizes=(.2, 2.0), cone=130)
board = looking(at(NA, 30.95), -TAN(NA) * .75 - OUTW(NA) * .66)
for o in (-1, 1):                                # one on each side of the board of the missing
    ps = [p for p in downward(room_lamps.glowing("Notice_Boards", "Cabin light")) if (board.inverted() @ Vector(p.middle)).y * o > 0]
    lamps.add("Notices", room_lamps.joined(ps), 20, color=WHITE, toward=board.to_3x3() @ Vector((0, -o * .45, -1)), sizes=(.06, 2.8), cone=140)
for i, n in enumerate(("Screen_Ships_01", "Screen_Ships_02")):
    lamps.add("Board", room_lamps.glowing(n, "Display Promenade"), 22, color=(.50, .66, 1), shape="panel", sizes=(1.7, 4.6), power_loss="dim")
em = []
for n in ("Glass_Wall_Fittings", "Rails", "Stairs"):
    em += [p for p in room_lamps.glowing(n, "Emergency light")]
for p in grouped(em, 14):
    lamps.add("Emergency", p, 150, toward=lambda q: (-q.middle[0], -q.middle[1], 4) if radius(q) > 30 else (q.middle[0], q.middle[1], 4), **battery)
for p in grouped([p for p in room_lamps.glowing("Gallery_Line", "Signal light")], 12):
    lamps.add("Line", p, 110, toward=lambda q: (q.middle[0], q.middle[1], -3), sizes=(.04, 9.0), cone=160, color=(.45, .65, 1), alert="red", power_loss="off")
kit.seats()
lamps.report()
print("PROPS", sum(PROPS.values()), len(PROPS), "PLANTS", PLANTS, "SEATS", len(kit.SEATS), "BAGS", BAGS)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "open_door_promenade.blend"))
kit.export(root, os.path.join(OUT, "open_door_promenade.glb"))
