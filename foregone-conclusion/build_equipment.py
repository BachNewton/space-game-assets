"""Builds the three things a Kesh is issued: kept_edge.glb, last_clause.glb and fair_reading.glb.

Run:  python ..\\tools\\run_blender.py build_equipment.py   optional: --only 19_equipment (or none)  --out DIR  --draft
Origin at the main grip, forward -Y, up +Z, metres. Empties Grip_Main, Grip_Off, Holster, and Tip, Muzzle or Sensor.
kept_edge     melee: a short straight blade carried along the forearm, with a guard that catches another blade.
last_clause   long range: a carbine built as a small lance, two focusing rails round a cell.
fair_reading  scientific tool: a hand reader with a probe that slides out. Clip Probe_Extend.
The others have Brace_Fold (kept_edge) and Cell_Eject (last_clause).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
WRAP = len(MATS)
MATS.append(material("Grip wrap", (.030, .026, .036), 0, .92))
CORD = len(MATS)
MATS.append(material("Knotted cord", (.42, .30, .05), 0, .85))
EDGE = len(MATS)
MATS.append(material("Honed edge", (.62, .64, .66), 1, .16))
tops = {}
SAME = {SLATE: GRAPH, PALE: STEEL, INDIGO: SHELL, VIOLET: SHELL, SOOT: GRAPH}    # few materials, so each prop is cheap to draw
finish_ = finish


def finish(bm, name, parent):
    for f in bm.faces:
        f.material_index = SAME.get(f.material_index, f.material_index)
    return finish_(bm, name, parent)



def oval(m, a, b, z, n=16):
    return [m @ Vector((a * math.cos(2 * math.pi * k / n), b * math.sin(2 * math.pi * k / n), z)) for k in range(n)]


def grip(bm, m, L, a=.0165, b=.021, n=9):
    """Wrapped handle: ridges a hand can close on. m has Z along the handle."""
    lps = []
    for i in range(n * 2 + 1):
        z = -L / 2 + L * i / (n * 2)
        k = 1 if i % 2 else .90
        lps.append(oval(m, a * k, b * k, z))
    skin(bm, lps, WRAP, smooth=True)


def slab(bm, pts, x0, x1, mat, inset=.0):
    """Plate cut from a side profile (y, z), its long edges eased."""
    c = Vector((0, sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    lp = lambda x, k: [Vector((x, c.y + (y - c.y) * (1 - k / max(.001, abs(y - c.y) + .0001)) if abs(y - c.y) > k else y, c.z + (z - c.z) * (1 - k / max(.001, abs(z - c.z) + .0001)) if abs(z - c.z) > k else z)) for y, z in pts]
    skin(bm, [lp(x0, inset), lp(x0 + inset, 0), lp(x1 - inset, 0), lp(x1, inset)] if inset else [lp(x0, 0), lp(x1, 0)], mat)


def knots(bm, a, b, n, sag=.02):
    p = [Vector(a).lerp(Vector(b), i / 8) - Z * sag * math.sin(i / 8 * math.pi) for i in range(9)]
    for q, r in zip(p, p[1:]):
        rod(bm, q, r, .0022, CORD, 6)
    for i in range(n):
        t = (i + 1) / (n + 1) * 8
        turned(bm, frame(p[int(t)].lerp(p[int(t) + 1], t % 1), p[int(t) + 1] - p[int(t)], X), [(.003, -.006), (.0062, -.002), (.0062, .003), (.003, .007)], CORD, 8)


# ---------------------------------------------------------------- Kept Edge
top = tops["kept_edge"] = empty("KeptEdge", .2)
bm = bmesh.new()
YZ = frame((0, 0, 0), Y, Z)                                                    # handle runs fore and aft
grip(bm, YZ, .125, n=20)
secs = [(-.085, .046, .010, .012), (-.12, .050, .0085, .012), (-.30, .047, .0072, .004), (-.46, .041, .0060, -.004), (-.55, .030, .0048, -.010)]      # y, half height, half thickness, middle height
lps = []
for y, hh, t, zc in secs:
    lps.append([Vector((x, y, zc + z)) for x, z in ((0, hh), (t, hh * .72), (t, -hh * .35), (t * .30, -hh * .82), (0, -hh), (-t * .30, -hh * .82), (-t, -hh * .35), (-t, hh * .72))])
lps.append([Vector((x * .1, -.615, .012 + z)) for x, z in ((0, .004), (.004, .003), (.004, -.001), (.001, -.003), (0, -.004), (-.001, -.003), (-.004, -.001), (-.004, .003))])
i0 = len(bm.faces)
skin(bm, lps, STEEL)
bm.faces.ensure_lookup_table()
for f in list(bm.faces)[i0:]:                                                  # the cutting edge is honed bright; the back is lacquered
    c = f.calc_center_median()
    zc = ip(-c.y, [.085, .12, .30, .46, .55, .615], [.012, .012, .004, -.004, -.010, .012])
    hh = ip(-c.y, [.085, .55, .615], [.046, .030, .004])
    if c.z < zc - hh * .5:
        f.material_index = EDGE
    elif c.z > zc + hh * .75:
        f.material_index = SHELL
for s in (-1, 1):                                                              # a light line in each fuller: the charge that keeps the edge
    skin(bm, [[Vector((s * x, y, z)) for y, z in ((-.12, .024), (-.44, .008), (-.44, .002), (-.12, .014))] for x in (.004, .0094)], CORE)
slab(bm, [(-.060, -.062), (-.090, -.070), (-.100, -.030), (-.092, .070), (-.064, .082), (-.070, .0)], -.013, .013, GRAPH, .004)      # guard, hooked forward below to trap a blade
slab(bm, [(-.094, -.070), (-.128, -.082), (-.132, -.066), (-.096, -.050)], -.008, .008, STEEL, .002)
skin(bm, [oval(YZ, .019, .024, .060), oval(YZ, .022, .028, .068), oval(YZ, .020, .026, .092), oval(YZ, .012, .016, .100)], [STEEL, SLATE, STEEL])
finish(bm, "KeptEdgeBody", top)
bm = bmesh.new()
pts = [(.055, .050), (.10, .070), (.27, .066), (.285, .054), (.27, .046), (.11, .048), (.075, .030), (.055, .030)]      # forearm brace: the blow goes into the arm, not the wrist
slab(bm, pts, -.011, .011, VIOLET, .004)
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y, z)) for x, z in ((.004, .046), (.030, .040), (.042, .022), (.036, .018), (.026, .032), (.004, .038))] for y in (.17, .235)], GRAPH)
rod(bm, (-.015, .066, .052), (.015, .066, .052), .009, STEEL, 12)              # hinge: folded forward, the brace covers the edge of the hand
bmesh.ops.translate(bm, verts=bm.verts, vec=(0, -.066, -.052))
brace = finish(bm, "Brace", top)
brace.location = (0, .066, .052)
bm = bmesh.new()
rod(bm, (0, .060, .0), (0, .066, .044), .008, STEEL, 10)
knots(bm, (.012, .088, -.018), (.012, .040, -.052), 3, .012)
finish(bm, "KeptEdgePommel", top)
for n, p in (("Holster", (0, .16, .06)), ("Tip", (0, -.615, .012))):
    empty(n, .04, top, p)
empty("Grip_Main", .04, top, rot=(math.radians(90), 0, 0))                     # thumb toward the blade, knuckles on the side of the edge

# ---------------------------------------------------------------- Last Clause
top = tops["last_clause"] = empty("LastClause", .2)
bm = bmesh.new()
gm = frame((0, .012, -.022), (0, .26, -.97), Y)                                # pistol grip, raked back
grip(bm, gm, .115, .0155, .023)
skin(bm, [oval(gm, .017, .025, .056), oval(gm, .020, .029, .064), oval(gm, .018, .027, .078)], [STEEL, SLATE])
bz = .070                                                                      # bore height
slab(bm, [(-.20, .030), (-.17, .018), (.05, .022), (.10, .034), (.13, .060), (.12, .104), (.04, .116), (-.17, .112), (-.20, .098)], -.026, .026, GRAPH, .008)      # receiver
for s in (-1, 1):                                                              # lacquered cheek plates, parted along the top
    skin(bm, [[Vector((s * x, y, z)) for x, z in (((.022, bz - .026), (.032, bz - .018), (.034, bz + .012), (.024, bz + .040), (.010, bz + .050), (.010, bz + .043)) if k else ((.022, bz - .020), (.029, bz - .014), (.030, bz + .010), (.022, bz + .032), (.010, bz + .042), (.010, bz + .036)))] for y, k in ((-.215, 0), (-.16, 1), (.03, 1), (.095, 0))], (SHELL, INDIGO, SHELL))
    for i in range(4):
        skin(bm, [[Vector((s * x, -.175 + i * .032 + d, z)) for d, z in ((0, bz - .012), (.018, bz - .012), (.018, bz + .004), (0, bz + .004))] for x in (.028, .0355)], CORE if i < 3 else STEEL)
bore = frame((0, -.19, bz), -Y, Z)
turned(bm, bore, [(.017, 0), (.017, .10), (.013, .11), (.013, .37)], [SLATE, STEEL, STEEL], 16)
for k in range(2):                                                             # two rails focus the shot, like the ship's own lances
    r = bore @ Matrix.Rotation(k * math.pi, 4, "Z")
    skin(bm, [[r @ Vector((x, y, z)) for x, y in ((-.009, .016), (.009, .016), (.006, .032 - .008 * e), (-.006, .032 - .008 * e))] for z, e in ((.02, 1), (.05, 0), (.34, 0), (.43, 1))], [SLATE, GRAPH, STEEL])
for z in (.14, .20, .26, .32):
    turned(bm, bore, [(.0165, z), (.0165, z + .012)], CORE, 16)
    turned(bm, bore, [(.021, z + .020), (.021, z + .028)], STEEL, 16)
turned(bm, bore, [(.015, .37), (.019, .38), (.019, .41), (.010, .41), (.008, .37)], [STEEL, STEEL, PALE, CORE], 16)
skin(bm, [[Vector((x, y, z)) for x, z in ((-.021, bz - .060), (.021, bz - .060), (.026, bz - .040), (.020, bz - .026), (-.020, bz - .026), (-.026, bz - .040))] for y in (-.40, -.25)], WRAP)      # fore grip, ribbed below
for i in range(6):
    skin(bm, [[Vector((x, -.39 + i * .025 + d, z)) for x, z in ((-.023, bz - .063), (.023, bz - .063), (.0285, bz - .040), (.022, bz - .028), (-.022, bz - .028), (-.0285, bz - .040))] for d in (0, .010)], SOOT)
for z0, y0, y1, r in ((bz + .010, .10, .285, .009), (bz - .024, .10, .285, .007)):      # skeleton stock
    for s in (-1, 1):
        rod(bm, (s * .013, y0, z0), (s * .013, y1, z0 - .012), r, STEEL, 10)
slab(bm, [(.275, .084), (.300, .092), (.310, .030), (.300, -.040), (.280, -.044), (.284, .020)], -.017, .017, VIOLET, .005)
skin(bm, [[Vector((x, y, z)) for x, y in ((-.016, -.115), (.016, -.115), (.016, -.052), (-.016, -.052))] for z in (.012, .024)], SLATE)          # cell well ahead of the grip
main_, bm = bm, bmesh.new()
skin(bm, [[Vector((x, y, z)) for x, y in ((-.0145, -.113), (.0145, -.113), (.0145, -.054), (-.0145, -.054))] for z in (-.052, .012)], INDIGO)
plate(bm, frame((0, -.083, -.052), -Z, Y), 0, 0, .040, .070, .008, STEEL, .002, base=-.004)
for s in (-1, 1):
    plate(bm, frame((s * .016, -.083, -.014), s * X, Z), 0, 0, .012, .050, .003, CORE, .001, base=-.001)
cell = finish(bm, "Cell", top)
bm = main_
arc = [(-.046, .020), (-.050, -.006), (-.036, -.026), (-.010, -.030)]           # trigger guard and trigger
for a, b in zip(arc, arc[1:]):
    rod(bm, (0, *a), (0, *b), .0036, STEEL, 8)
rod(bm, (0, -.026, .022), (0, -.022, -.004), .0036, PALE, 8)
slab(bm, [(-.10, .112), (-.02, .112), (-.03, .134), (-.09, .134)], -.007, .007, SLATE, .002)      # sight: a slit, as on the bridge
for y, n in ((-.02, Y), (-.10, -Y)):
    plate(bm, frame((0, y + (.0 if n is Y else 0), .142), n, Z), 0, 0, .040, .024, .010, GRAPH, .003, base=-.02)
    plate(bm, frame((0, y, .142), n, Z), 0, 0, .030, .006, .0115, CORE, .001, base=0)
for y in (-.21, .115):
    turned(bm, frame((-.030, y, bz - .01), -X, Z), [(.008, -.006), (.008, .004), (.005, .008)], STEEL, 10)
for i in range(7):                                                             # one scratched mark for each friend who carried it before
    plate(bm, frame((.017, .291 + i * 0, .064 - i * .012), X, Z), 0, 0, .014, .0022, .0012, PALE, .0002, base=-.001)
finish(bm, "LastClauseBody", top)
for n, p in (("Grip_Main", (0, .012, -.022)), ("Holster", (-.03, -.05, bz)), ("Muzzle", (0, -.605, bz))):
    empty(n, .04, top, p)
empty("Grip_Off", .04, top, (0, -.325, bz - .045), Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_euler())      # palm up under the fore-end, thumb forward

# ---------------------------------------------------------------- Fair Reading
top = tops["fair_reading"] = empty("FairReading", .2)
bm = bmesh.new()
gm = frame((0, .005, -.045), (0, .18, -.98), Y)
grip(bm, gm, .110, .0150, .0205)
skin(bm, [oval(gm, .017, .023, .054), oval(gm, .019, .026, .060), oval(gm, .016, .022, .070)], [STEEL, SLATE])
sec_ = lambda y, w, z0, z1, c: [Vector((x, y, z)) for x, z in ((-w + c, z0), (w - c, z0), (w, z0 + c), (w, z1 - c), (w - c, z1), (-w + c, z1), (-w, z1 - c), (-w, z0 + c))]
skin(bm, [sec_(.085, .036, .020, .040, .006), sec_(.070, .046, .012, .050, .009), sec_(-.060, .050, .010, .052, .010), sec_(-.115, .042, .014, .048, .010), sec_(-.130, .032, .020, .042, .008)], [SLATE, GRAPH, GRAPH, SLATE])
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y, z)) for x, z in ((.050 + g, .022), (.056 + g, .032), (.050 + g, .046), (.040, .0565), (.034, .0545), (.044, .044))] for y, g in ((-.10, -.007), (-.05, 0), (.06, -.003))], VIOLET if s > 0 else SHELL)
face = frame((0, .015, .052), Z, -Y)
plate(bm, face, 0, 0, .062, .096, .0035, SOOT, .002, base=-.002)
r_ = random.Random(4)
for i in range(9):                                                             # display: a plain list of what is there, sorted by how much
    w = .050 * (1 - i * .09) * r_.uniform(.8, 1)
    plate(bm, face, -.026 + w / 2, .040 - i * .0095, w, .0045, .0045, CORE if i % 3 else PALE, .0005, base=.003)
for i in range(3):
    turned(bm, frame(((i - 1) * .020, .076, .0465), (0, .25, 1), Y), [(.0065, -.004), (.0065, .003), (.005, .0045)], (STEEL, PALE, STEEL)[i], 12)
nose = frame((0, -.130, .031), -Y, Z)
turned(bm, nose, [(.0125, -.004), (.0125, .006), (.0095, .009), (.0080, .009), (.0080, -.002)], [STEEL, PALE, SOOT, SOOT], 16)
for s in (-1, 1):                                                              # two sniffers and an eye
    turned(bm, frame((s * .022, -.127, .031), (s * .15, -1, 0), Z), [(.0065, -.004), (.0065, .008), (.0045, .009)], [SLATE, CORE], 12)
plate(bm, frame((0, .087, .030), Y, Z), 0, 0, .046, .010, .004, INDIGO, .002, base=-.004)      # sample drawer
rod(bm, (-.012, .092, .030), (.012, .092, .030), .002, PALE, 6)
knots(bm, (-.030, .080, .020), (-.004, .034, -.085), 2, .02)
finish(bm, "FairReadingBody", top)
bm = bmesh.new()
turned(bm, frame((0, 0, 0), -Y, Z), [(.0062, -.10), (.0062, 0), (.0072, .003), (.0072, .012), (.0045, .018), (.0015, .026)], [STEEL, STEEL, PALE, CORE, CORE], 14)
probe = finish(bm, "Probe", top)
probe.location = (0, -.133, .031)
sensor = empty("Sensor", .04, probe, (0, -.026, 0))
for n, p in (("Grip_Main", (0, .005, -.045)), ("Holster", (0, .05, .015))):
    empty(n, .04, top, p)
a = probe.location.copy()
for t in tops.values():
    unwrap([o for o in t.children_recursive if o.type == "MESH"])
key(brace, "rotation_euler", [(1, (0, 0, 0)), (24, (math.radians(150), 0, 0))])
to_track(brace, "Brace_Fold")
key(cell, "location", [(1, (0, 0, 0)), (6, (0, 0, -.004)), (18, (0, 0, -.095))])
to_track(cell, "Cell_Eject")
helper_box("Collision_KeptEdge", (-.03, .03), (-.61, .28), (-.07, .08), tops["kept_edge"])
helper_box("Collision_LastClause", (-.04, .04), (-.60, .31), (-.08, .16), tops["last_clause"])
helper_box("Collision_FairReading", (-.056, .056), (-.14, .09), (-.10, .06), tops["fair_reading"])
key(probe, "location", [(1, a), (20, a + Vector((0, -.085, 0)))])
to_track(probe, "Probe_Extend")
for fn, t in tops.items():
    print("ITEM", fn, tri_count(t), "materials", len({m.name for o in t.children_recursive if o.type == "MESH" for m in o.data.materials}))
    export(t, fn + ".glb")

# ---------------------------------------------------------------- picture: laid out on a plain grey table
cam = camera_and_look()
cam.data.clip_start = .01
w = bpy.data.worlds.new("Studio")
scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.32, .33, .35, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = .7
me = bpy.data.meshes.new("Table")
me.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
me.materials.append(material("Table", (.20, .20, .21), 0, .7))
scene.collection.objects.link(bpy.data.objects.new("Table", me))
probe.location = a + Vector((0, -.085, 0))
for t, x, y, turn in ((tops["kept_edge"], .02, .36, 0), (tops["last_clause"], .15, 0, 0), (tops["fair_reading"], .52, .33, 0)):
    lay = Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")      # on its side, pointing left
    if t is tops["fair_reading"]:
        lay = Matrix.Rotation(math.radians(-75), 4, "Z") @ Matrix.Rotation(math.radians(62), 4, "Y")
    t.matrix_world = lay
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for o in t.children_recursive if o.type == "MESH" for v in o.data.vertices)
    t.matrix_world = Matrix.Translation((x, y, -low + .001)) @ lay
lamp("K", "AREA", 26, (1, .93, .84), (-1.0, -.6, 1.5), (.75, .5, -1.1), size=.7)
lamp("R", "AREA", 20, (.75, .84, 1), (1.3, 1.2, 1.0), (-1, -.9, -.8), size=.9)
cam.data.lens = 50
aim(cam, (.03, -.95, 1.30), (.03, .14, .0))
if not ONLY or "19_equipment" in ONLY:
    shoot(OUT, "19_equipment")
