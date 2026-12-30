"""Builds the medical bay: long_winter_medical_bay.blend, .glb and renders 64 and 65.

Rimewatch care begins with warmth: a hearth by the door, low lamps, a chair beside every bed, and nobody left to wake alone.
It fills the forward deck of the lower port module, right above the craft bay, so a stretcher has the shortest way to go.
Origin on the floor at the middle of the doorway, aft along +Y; Ship_Origin marks the ship's own origin.
Clips: Scanner_Sweep (loop), Door_Open, Surgery_Door_Open.
Queue:  python ../tools/run_blender.py build_medical_bay.py [64] [65] [final]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *
import rooms
from rooms import frame

fresh(5)
scene, rng = bpy.context.scene, random.Random(5)
FLEECE = len(MATS)
MATS.append(material("Fleece", (.60, .50, .38), 0, .95))
W, L, H, S = 6.9, 11.0, 2.9, 3.6                      # main room, and the surgery's length beyond it
X0, Z0, Y0, DOWN = 10 * math.cos(math.radians(330)), 10 * math.sin(math.radians(330)), -29.6, -1.45      # module axis, room station, floor below the axis
DOOR, SDOOR = (1.6, 2.2), (1.6, 2.2)
root = empty("LongWinterMedicalBay", None)
empty("Ship_Origin", root, (-X0, -Y0, -(Z0 + DOWN)))
on = lambda x, y, turn=0, z=0: Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")

bm = bmesh.new()
MAIN, BACK = Matrix(), Matrix.Translation((0, L + .30, 0))
f = rooms.shell(bm, MAIN, W, L, H, door=DOOR, back=SDOOR)
rooms.shell(bm, BACK, W, S, H, door=SDOOR)
rooms.reveal(bm, MAIN, 0, *DOOR, .30)
rooms.reveal(bm, BACK, 0, *SDOOR, .30)
for y in (2.75, 5.5, 8.25):                           # soft ribs that break up the long room, a warm line in each
    for s in (-1, 1):
        block(bm, (s * (W / 2 - .09), y, H / 2), (.18, .20, H), FROST, None, .05)
        block(bm, (s * (W / 2 - .19), y, 1.75), (.02, .05, 1.5), CABIN)
    block(bm, (0, y, H - .08), (W, .20, .16), FROST, None, .05)
finish(bm, "MedicalBay_Shell", root)

bm = bmesh.new()
BEDS = [(3.9, -1), (6.85, -1), (9.55, -1)]            # three beds for Hallin, heads to the wall
for y, s in BEDS:
    m = on(s * (W / 2 - 1.30), y, -90 * s)
    rooms.cot(bm, m, FLEECE, cover=CORAL)
    rooms.stool(bm, on(s * (W / 2 - 1.55), y + 1.02), FLEECE)
    rail = Vector((s * (W / 2 - 2.55), y - .0, 2.35))
    head = frame((s * W / 2, y, 1.62), (0, -s, 0), (0, 0, 1))
    tile(bm, head, rect(0, 0, 1.0, .42), .05, .10, .03, SLATE)
    flat(bm, head, rect(0, 0, .86, .30), .105, CABIN)
    for k in range(7):                                # a calm trace, no writing
        flat(bm, head, rect(-.33 + k * .11, .05 * math.sin(k * 1.4), .08, .025), .108, CORAL)
    tube(bm, (s * (W / 2 - .15), y - .9, 1.0), (s * (W / 2 - .15), y - .9, 1.35), .05, GREY, 10)       # bedside lamp
    lathe(bm, Matrix.Translation((s * (W / 2 - .15), y - .9, 1.35)), [(0, .06), (.05, .12), (.20, .10), (.26, .03)], CABIN, (None, CABIN), 12)
for y in (5.42, 8.17):                                # fleece curtains between beds, drawn back
    n = 26
    for x0, x1 in ((-W / 2 + .25, -W / 2 + 1.35),):
        pts = [(x0 + (x1 - x0) * i / n, y + .06 * math.sin(i * 1.5)) for i in range(n + 1)]
        for side in (1, -1):
            for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                q = [Vector((xa, ya + .008 * side, .12)), Vector((xb, yb + .008 * side, .12)), Vector((xb, yb + .008 * side, 2.32)), Vector((xa, ya + .008 * side, 2.32))]
                bm.faces.new([bm.verts.new(p) for p in (q if side < 0 else q[::-1])]).material_index = FLEECE
    tube(bm, (-W / 2 + .1, y, 2.35), (-W / 2 + 2.6, y, 2.35), .02, SLATE, 8)
# a wide low couch for visitors of other shapes: flat wings fold out, bolsters move, no fixed head or foot
v = on(W / 2 - 1.15, 9.1)
block(bm, (0, 0, .16), (1.5, 2.2, .32), SLATE, v, .05)
block(bm, (0, 0, .40), (1.75, 2.75, .18), FLEECE, v, .08)
for s in (-1, 1):
    wing = v @ Matrix.Translation((s * .87, 0, .42)) @ Matrix.Rotation(math.radians(-s * 16), 4, "Y")
    block(bm, (s * .13, 0, 0), (.30, 2.2, .10), FLEECE, wing, .04)
for y, a in ((-.95, 0), (.55, 8), (1.15, 0)):
    lathe(bm, v @ Matrix.Translation((-.55, y, .60)) @ Matrix.Rotation(math.radians(a), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y"), [(0, .07), (.04, .13), (1.06, .13), (1.10, .07)], CORAL, (CORAL, CORAL), 14)
# medic's station by the door, where both the way in and every bed can be seen
rooms.console(bm, on(2.55, 3.75, -90), 1.8, 2)
rooms.stool(bm, on(1.80, 3.75), CORAL)
rooms.shelves(bm, on(W / 2 - .30, 1.55, -90), 1.7, 2.2, rng, FLEECE)
# the hearth corner: where a friend waits
rooms.hearth(bm, on(-1.95, 1.55), 1.0)
rooms.bench(bm, on(-W / 2 + .34, 1.45, 90), 1.9, FLEECE)
block(bm, (-W / 2 + .45, 1.45, .50), (.44, .60, .06), CORAL, None, .025)
kettle = on(-1.0, .42)
block(bm, (0, 0, .42), (.8, .42, .84), GREY, kettle, .04)
for x in (-.22, .02, .24):                            # cups
    lathe(bm, kettle @ Matrix.Translation((x, 0, .84)), [(0, .05), (.11, .06), (.11, .05), (.03, .045)], CORAL if x < 0 else FROST, (None, SLATE), 12)
finish(bm, "MedicalBay_Fittings", root)

# treatment bed, clear on both sides, with the scanner arch
TX, TY = .62, 6.6
bm = bmesh.new()
m = on(TX, TY)
block(bm, (0, 0, .08), (.9, 2.0, .16), SLATE, m, .03)
block(bm, (0, 0, .42), (.42, 1.1, .56), GREY, m, .05)
block(bm, (0, 0, .76), (.98, 2.35, .12), FROST, m, .04)
block(bm, (0, 0, .86), (.88, 2.25, .10), FLEECE, m, .045)
block(bm, (0, .92, .93), (.56, .32, .09), FROST, m, .04)
for s in (-1, 1):                                     # rails the arch runs on
    block(bm, (s * .60, 0, .70), (.08, 2.5, .10), SLATE, m, .015)
    block(bm, (s * .60, 0, .755), (.03, 2.4, .02), CORAL, m)
tube(bm, (TX, TY + .2, H), (TX, TY + .2, 2.45), .06, SLATE, 10)
lathe(bm, Matrix.Translation((TX, TY + .2, 2.30)), [(0, .40), (.05, .46), (.15, .14)], [FROST, GREY], (CABIN, GREY), 20)
finish(bm, "TreatmentBed", root)
bm = bmesh.new()
arc = [(math.cos(math.pi * k / 14) * .66, math.sin(math.pi * k / 14) * .78) for k in range(15)]
sections = []
for x, z in arc:
    n = Vector((x / .66, 0, z / .78)).normalized()
    sections.append([Vector((x, d, z)) + n * e for d, e in ((-.14, -.03), (-.14, .09), (.14, .09), (.14, -.03))])
loops = [[bm.verts.new(p) for p in q] for q in sections]
for a, b in zip(loops, loops[1:]):
    for k in range(4):
        bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k])).material_index = (FROST, GREY, FROST, CABIN)[k]
bm.faces.new(loops[0]), bm.faces.new(loops[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for s in (-1, 1):
    block(bm, (s * .64, 0, -.06), (.16, .40, .16), GREY, None, .03)
arch = finish(bm, "Scanner_Arch", root, (TX, TY - .85, .86))
block_at = arch.location.copy()
far = block_at + Vector((0, 1.65, 0))
animate(arch, "Scanner_Sweep", "location", [(1, block_at), (70, far), (85, far), (150, block_at)])
bm = bmesh.new()                                      # the reading: a slim screen on an arm that friend and medic can both see
tube(bm, (TX + .95, TY + 1.0, 0), (TX + .95, TY + 1.0, 1.35), .035, SLATE, 10)
lathe(bm, on(TX + .95, TY + 1.0), [(0, .22), (.04, .20)], SLATE, (None, SLATE), 16)
s = Matrix.Translation((TX + .95, TY + .98, 1.55)) @ Matrix.Rotation(math.radians(-25), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
block(bm, (0, 0, -.02), (.74, .50, .04), SLATE, s, .01)
flat(bm, s, rect(0, 0, .66, .42), .003, CABIN)
for k in range(5):
    flat(bm, s, rect(0, -.14 + k * .07, .5 - .08 * abs(k - 2), .03), .006, CORAL if k == 3 else SLATE)
finish(bm, "Treatment_Screen", root)

# surgery and isolation, behind its own door
bm = bmesh.new()
c = on(0, L + .30 + 1.95)
block(bm, (0, 0, .08), (.8, 1.5, .16), SLATE, c, .03)
block(bm, (0, 0, .50), (.34, .7, .72), GREY, c, .04)
block(bm, (0, 0, .92), (.86, 2.2, .14), FROST, c, .05)
block(bm, (0, .85, 1.02), (.46, .30, .07), FLEECE, c, .03)
for x, y in ((-.75, .3), (.75, -.1)):                 # two hooded lamps on ceiling arms
    p = c @ Vector((x * .6, y, 2.05))
    tube(bm, p, (p.x + x * .7, p.y, H), .04, SLATE, 8)
    lathe(bm, pointing(p, Vector((x * .35, 0, 1))), [(-.02, .30), (.05, .33), (.16, .08)], [FROST, GREY], (WHITE, GREY), 18)
arm = c @ Vector((-.95, .9, 0))                       # steady hands: one slim jointed arm, folded away
lathe(bm, Matrix.Translation(arm), [(0, .26), (.10, .24), (.14, .10), (1.05, .10)], [SLATE, SLATE, FROST], (None, SLATE), 16)
tube(bm, arm + Vector((0, 0, 1.05)), arm + Vector((.18, -.30, 1.50)), .06, FROST, 10)
tube(bm, arm + Vector((.18, -.30, 1.50)), arm + Vector((.10, -.05, 1.16)), .045, GREY, 10)
rooms.shelves(bm, on(-W / 2 + .30, L + 1.9, 90), 2.2, 2.2, rng, FLEECE)
wash = on(W / 2 - .36, L + 1.6, -90)
block(bm, (0, 0, .43), (1.3, .60, .86), GREY, wash, .04)
tile(bm, wash, rect(0, -.02, .8, .36), .86, .90, .02, SLATE)
tube(bm, wash @ Vector((0, .18, .86)), wash @ Vector((0, .10, 1.16)), .025, FROST, 8)
rooms.cot(bm, on(W / 2 - .75, L + .30 + S - 1.28), FLEECE, w=.95, l=2.2, cover=GREY)
finish(bm, "Surgery_Fittings", root)

rooms.sliding_pair("Door", "Door_Open", root, frame((0, -.15, 0), (-1, 0, 0), (0, 0, 1)), *DOOR)
rooms.sliding_pair("SurgeryDoor", "Surgery_Door_Open", root, frame((0, L + .15, 0), (-1, 0, 0), (0, 0, 1)), *SDOOR)
empty("Entry_01", root, (0, .4, 0), 180, .3)
for n, x, y, a in (("Treatment", TX - .95, TY, 90), ("MedicStation", 1.8, 3.75, 90), ("Supplies", 2.4, 1.55, 90), ("Surgery", -.9, L + 2.2, 90), ("Hearth", -1.95, 2.5, 0), ("VisitorBed", 1.1, 9.1, 90), *[(f"Bed_{i + 1}", -.75, y, -90) for i, (y, s) in enumerate(BEDS)]):
    empty(f"Interact_{n}", root, (x, y, 0), a, .2)
empty("Seat_01", root, (1.80, 3.75, 0), 90, .3)
empty("Seat_02", root, (-W / 2 + .36, 1.45, 0), 90, .3)

rooms.room_colliders("Ward", root, MAIN, W, L, H, door=DOOR, back=SDOOR)
rooms.room_colliders("Surgery", root, BACK, W, S, H, door=SDOOR)
collider("Collision_Sill", root, box_points((0, -.15, -.08), (1.8, .34, .16)))
collider("Collision_SurgerySill", root, box_points((0, L + .15, -.08), (1.8, .34, .16)))
for n, c0, size in ([(f"Bed_{i + 1}", (-W / 2 + 1.25, y, .4), (2.4, 1.1, .8)) for i, (y, s) in enumerate(BEDS)] +
                    [("Treatment", (TX, TY, .5), (1.36, 2.5, 1.0)), ("VisitorBed", (W / 2 - 1.15, 9.1, .3), (2.2, 2.75, .6)), ("MedicStation", (2.55, 3.75, .5), (.7, 1.8, 1.0)),
                     ("Supplies", (W / 2 - .3, 1.55, 1.1), (.5, 1.75, 2.2)), ("Hearth", (-1.95, 1.55, .5), (.6, .6, 1.0)), ("Bench", (-W / 2 + .34, 1.45, .45), (.6, 1.95, .9)),
                     ("Kettle", (-1.0, .42, .45), (.8, .45, .9)), ("Screen", (TX + .95, TY + 1.0, .8), (.3, .3, 1.6)), ("SurgeryTable", (0, L + 2.25, .5), (.9, 2.2, 1.0)), ("SurgeryArm", (-.95, L + 3.15, .7), (.5, .5, 1.4)),
                     ("SurgeryShelf", (-W / 2 + .3, L + 1.9, 1.1), (.5, 2.2, 2.2)), ("Wash", (W / 2 - .36, L + 1.6, .45), (.62, 1.3, .9)), ("IsolationBed", (W / 2 - .75, L + S - .98, .4), (1.0, 2.3, .8))]):
    collider("Collision_" + n, root, box_points(c0, size))
unwrap(root)
need = max(max(abs(x * math.cos(a) + (z + DOWN) * math.sin(a)) for a in map(math.radians, (30, 90, 150))) for x in (-W / 2 - .15, W / 2 + .15) for z in (-.1, H + .1))
print(f"CHECK fits the lower port module: half width used {need:.2f} of 4.30 m, stations {Y0 - .3:.1f} to {Y0 + L + .3 + S + .15:.1f} of -34 to -12", "OK" if need < 4.2 else "FAIL")
export("long_winter_medical_bay.glb", root)
print("BUILD OK medical bay triangles", triangles(root), "OK" if triangles(root) <= 60000 else "OVER")

# ---------------------------------------------------------------- renders
stage = Stage(lens=20)
import hallin
only("Scanner_Sweep")
scene.frame_set(48)
bpy.context.view_layer.update()
for x, y, z, e, r in ((-1.9, 1.6, 1.25, 25, .2), (0, 1.8, 2.5, 90, .7), (1.4, 4.2, 2.5, 80, .7), (-1.6, 5.2, 2.5, 80, .7), (.6, 6.8, 2.2, 70, .4), (-1.6, 9.0, 2.5, 80, .7), (1.9, 9.0, 2.5, 80, .7), (0, 13, 2.5, 90, .6)):
    stage.point((x, y, z), e, (1, .80, .60), r)
for sun in (stage.key, stage.rim, stage.fill):
    sun.data.energy = .02
stage.cam.data.clip_start = .05
rest = hallin.standing()
people = [rooms.crew((TX, TY - 1.02, 1.02), 0, rest, -90),                                   # resting on the treatment bed, head on the pillow
          rooms.crew((TX - 1.06, TY + .15, 0), 90, rooms.reaching(1.12, -.42, .24)), rooms.crew((-W / 2 + .36, 1.45, 0), 90, hallin.seated())]
if wanted("64_medical_bay"):
    stage.look_from((2.3, .35, 2.45), (-.75, 7.0, .75), 17)
    stage.shoot("64_medical_bay")
if wanted("65_medical_bed"):
    stage.look_from((TX + 2.15, TY - 2.15, 1.95), (TX - .25, TY + .15, 1.02), 26)
    stage.shoot("65_medical_bed")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "long_winter_medical_bay.blend"))
print("BUILD OK done")
