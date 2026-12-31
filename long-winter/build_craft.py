"""Builds the Short Thaw, the Long Winter's rescue craft: a glazed cabin module with a drive module under each side.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_craft.py
Writes short_thaw.blend, short_thaw.glb and renders/6_craft.png. Origin at the craft's centre, bow along -Y.
The rest pose is flight-ready: gear stowed, hatch shut.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
from mathutils import Matrix, Vector
from kit import *

scene = fresh(3)
craft = empty("ShortThaw", None)
CAB, POD, POD_X, POD_Z = 2.4, 1.3, 1.645, -.95       # cabin and drive module widths, drive module centre
STAND = 2.25                                         # origin height above the deck with the gear down
RAKE = .55                                           # slant of the glazed bow: the brow reaches furthest forward
bm = bmesh.new()


def skin(f, cx, cz, stops, skip=(), band=None):
    """Insulation panels over a small module."""
    for j in range(6):
        if j in skip:
            continue
        m = hexface(f, j, cx, cz)
        half = f / S3 / 2 - .06
        for i, (a, b) in enumerate(zip(stops, stops[1:])):
            panel(bm, m, a + .02, b - .02, -half, half, CORAL if i == band else GREY if (i * 2 + j) % 7 == 3 else FROST, .04)


def raked(p):
    """Slants the bow so the pilot looks out and down."""
    k = min(max((-3.3 - p.y) / 1.4, 0), 1)
    return Vector((p.x, p.y - RAKE * k * p.z, p.z))


def nose_point(j, u, v):
    a, b = (Vector((math.cos(math.radians(60 * k)), 0, math.sin(math.radians(60 * k)))) for k in (j, j + 1))
    return raked(a.lerp(b, v) * (1.45 + (CAB - 1.45) * u) / S3 + Vector((0, -4.75 + 1.45 * u, 0)))


inside = CAB - .16
sweep(bm, [hexring(inside, -1.9), hexring(inside, -3.3), hexring(CAB, -3.3), hexring(CAB, 2.3), hexring(CAB * .96, 2.4)],
      [HEARTH, SLATE, SLATE, SLATE], (HEARTH, SLATE))
skin(CAB, 0, 0, [-3.25, -2.95, -2.55, -1.5, -.4, .7, 1.8, 2.28], band=1)
pt = lambda k, u: nose_point(k % 6, u, 0)
for k in range(6):                                # frame of the glazed bow: sill, longerons and mullions
    tube(bm, pt(k, 0), pt(k + 1, 0), .055, SLATE, 8)
    tube(bm, pt(k, 0), pt(k, 1), .06, SLATE, 8)
    tube(bm, pt(k, .5).lerp(pt(k + 1, .5), 0), pt(k, .5).lerp(pt(k + 1, .5), 1), .03, SLATE, 6)
    if k != 4:
        tube(bm, pt(k, 0).lerp(pt(k + 1, 0), .5), pt(k, 1).lerp(pt(k + 1, 1), .5), .03, SLATE, 6)
        for u0, u1 in ((0, .5), (.5, 1)):
            pane(bm, [nose_point(k, u0, 0), nose_point(k, u1, 0), nose_point(k, u1, 1), nose_point(k, u0, 1)], .03, .02, GLASS)
c0 = sum((pt(k, 0) for k in range(6)), Vector()) / 6
for k in range(6):
    pane(bm, [c0, pt(k + 1, 0), pt(k, 0)], .02, .02, GLASS)
for k in (0, 1, 2):                               # three bars across the front light
    tube(bm, pt(k, 0), pt(k + 3, 0), .022, SLATE, 6)
pane(bm, [nose_point(4, 0, 0), nose_point(4, 1, 0), nose_point(4, 1, 1), nose_point(4, 0, 1)], .0, .04, GREY, SLATE)
pane(bm, [nose_point(4, 0, 1), nose_point(4, 1, 1), nose_point(4, 1, 0), nose_point(4, 0, 0)], .0, .02, SLATE)      # cabin floor
floor = -CAB / 2 + .1
block(bm, (0, -2.6, floor + .02), (1.3, 1.5, .05), SLATE)
for x in (-.36, .36):                             # two seats, a shared console and the pilot displays
    block(bm, (x, -2.55, floor + .42), (.46, .46, .14), CORAL, bevel=.04)
    block(bm, (x, -2.30, floor + .82), (.46, .13, .72), CORAL, bevel=.04)
    block(bm, (x, -2.27, floor + 1.26), (.26, .10, .18), GREY, bevel=.03)
    block(bm, (x, -2.52, floor + .2), (.16, .24, .36), SLATE)
    block(bm, (x, -3.42, floor + .82), (.44, .05, .26), CABIN, Matrix.Translation((0, 0, 0)), .01)
block(bm, (0, -3.5, floor + .5), (1.45, .32, .5), GREY, bevel=.08)
for z in (.35, .85):                              # lamps on the cabin's aft wall
    tile(bm, endframe(-1.9), rect(0, z - .1, 1.0, .12), 0, .04, .02, CABIN)
tile(bm, endframe(-1.9), rect(0, -.45, .8, .9), 0, .05, .03, GREY)
for x in (-.3, .3):                               # floodlights under the nose
    lathe(bm, pointing((x, -3.6, -1.18), (0, -1, -.35)), [(0, .13), (.24, .15), (.22, .12)], [SLATE, GREY], (None, CABIN), 12)
for j in (0, 2):                                  # cabin portholes and handrails
    m = hexface(CAB, j)
    for y in (-2.05, -.95, .15, 1.25):
        tile(bm, m, rect(y, 0, .62, .52), .04, .075, .03, SLATE)
        tile(bm, m, rect(y, 0, .46, .36), .07, .09, .02, CABIN if y != .15 else GLASS)
    for t in (-.48, .48):
        handrail(bm, m, -2.2, 1.4, t, .16, .022)
roof = hexface(CAB, 1)
docking_port(bm, roof @ Matrix.Translation((-.6, 0, .02)), .72)
tile(bm, roof, rect(1.55, 0, .8, .7), .04, .2, .06, SLATE)              # avionics box, antennas, beacon
for t, h in ((.2, .62), (-.2, .5)):
    tube(bm, roof @ Vector((1.65, t, .18)), roof @ Vector((2.0, t, h)), .02, GREY)
lathe(bm, roof @ Matrix.Translation((1.35, 0, .19)), [(0, .1), (.12, .08)], SIGNAL, (None, SIGNAL), 10)
jets, mains = [], []
for s in (-1, 1):                                 # drive modules: propellant, power and engine
    x = s * POD_X
    sweep(bm, [hexring(POD * .62, -2.75, x, POD_Z), hexring(POD, -2.2, x, POD_Z), hexring(POD, 3.3, x, POD_Z),
               hexring(POD * .85, 3.5, x, POD_Z)], [GREY, SLATE, SLATE], (GREY, SLATE))
    skin(POD, x, POD_Z, [-2.18, -1.85, -1.55, -.6, .35, 1.3, 2.25, 3.28], (2 if s > 0 else 0,), band=1)
    lathe(bm, endframe(-2.75) @ Matrix.Translation((x, POD_Z, 0)), [(0, .26), (.1, .24), (.08, .19)], [SLATE, GREY], (None, CABIN), 16)
    n = Vector((-s * S3 / 2, 0, .5))
    for y in (-1.4, .4, 2.0):                     # saddle mounts to the cabin
        tile(bm, pointing(Vector((x, y, POD_Z)) + n * (POD / 2 - .05), n), rect(0, 0, .5, .36), 0, .16, 0, SLATE)
    out, under = hexface(POD, 0 if s > 0 else 2, x, POD_Z), hexface(POD, 5 if s > 0 else 3, x, POD_Z)
    tile(bm, out, rect(.95, 0, 2.3, .58), .03, .09, .02, SLATE)      # finned radiator
    for k in range(12):
        tile(bm, out, rect(-.07 + k * .185, 0, .07, .52), .08, .15, .01, GREY)
    handrail(bm, under, -1.0, .9, .18, .12, .022)
    tile(bm, under, rect(1.75, 0, .9, .5), .03, .07, .03, GREY)
    for y, along in ((-1.85, -1), (2.95, 1)):     # maneuvering clusters fore and aft, above and below
        for m in (out, under):
            jets += thrusters(bm, m @ Matrix.Translation((y, 0, .03)), [(along, 0, .3), (0, 0, 1)], .30)
    drive = pointing((x, 3.5, POD_Z), (0, 1, 0))
    lathe(bm, drive, [(0, .50), (.45, .50), (.5, .33), (.62, .35), (.85, .48), (1.25, .56), (1.25, .51), (.85, .42), (.62, .27)],
          [GREY, SLATE, DARK, SLATE, GREY, CORAL, DARK, SIGNAL], (None, SLATE), 32)
    running_light(bm, out @ Matrix.Translation((-.62, 0, .03)) @ Matrix.Scale(.45, 4), RED if s > 0 else GREEN)
    mains.append((Vector((x, 4.75, POD_Z)), Vector((0, 1, 0))))
    for k in range(6):
        r = drive @ Matrix.Rotation(math.pi / 3 * k, 4, "Z")
        tile(bm, r @ Matrix.Translation((.48, 0, .24)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), rect(0, 0, .3, .24), 0, .07, .02, SLATE)
running_light(bm, endframe(2.4, True) @ Matrix.Translation((0, 1.02, 0)) @ Matrix.Scale(.4, 4), WHITE)
aft = endframe(2.4, True)                         # aft doorway, closed off by the ramp hatch
tile(bm, aft, rect(0, -.1, 1.30, 2.06), 0, .05, .02, SLATE)
tile(bm, aft, rect(0, -.1, 1.06, 1.90), .04, .06, .01, HEARTH)
for x in (-.9, .9):
    tile(bm, aft, rect(x, .1, .12, .5), 0, .09, .02, CABIN)
finish(bm, "ShortThaw_Hull", craft)

bm = bmesh.new()                                  # hatch folds down as a boarding ramp
hm, back = endframe(0, True), endframe(0) @ Matrix.Translation((0, 0, .03))
tile(bm, hm, rect(0, .96, 1.10, 1.92), -.03, .09, .03, FROST)
tile(bm, back, rect(0, .96, 1.10, 1.92), -.01, .01, .02, GREY)
for k in range(7):
    tile(bm, back, rect(0, .25 + k * .24, .9, .05), 0, .03, .01, SLATE)
tile(bm, hm, rect(0, 1.4, .5, .36), .08, .11, .02, CABIN, DARK)
tile(bm, hm, rect(0, .75, .95, .16), .08, .10, .01, CORAL)
tube(bm, (-.5, .02, 0), (.5, .02, 0), .06, SLATE, 10)
ramp = finish(bm, "ShortThaw_Hatch", craft, (0, 2.5, -1.06))
animate(ramp, "Hatch_Open", "rotation_euler", [(1, (0, 0, 0)), (46, (math.radians(-125), 0, 0))])

for i, (at, d) in enumerate(mains):               # engine glow, a separate part so ignition is plain motion
    bm = bmesh.new()
    lathe(bm, pointing((0, 0, 0), (0, 1, 0)), [(0, .26), (.22, .30), (.45, .12)], SIGNAL, (SIGNAL, SIGNAL), 20)
    g = finish(bm, f"ShortThaw_DriveGlow_{i + 1:02d}", craft, (at.x, 4.13, at.z))
    g.scale = (.45, .25, .45)
    animate(g, "Drive_Ignite", "scale", [(1, (.45, .25, .45)), (14, (.7, .5, .7)), (22, (.55, .4, .55)), (45, (1.05, 1.25, 1.05))])
    nozzle_empty(f"Main_{i + 1:02d}", craft, at, d)
for i, (at, d) in enumerate(jets):
    nozzle_empty(f"RCS_{i + 1:02d}", craft, at, d)

LEG_Z = POD_Z - POD / 2 - .15                     # four wide feet on short folding legs
LEG = STAND + LEG_Z - .12
for sx, sy, label in ((1, -1.35, "FwdPort"), (-1, -1.35, "FwdStbd"), (1, 2.35, "AftPort"), (-1, 2.35, "AftStbd")):
    at = (sx * POD_X, sy, LEG_Z)
    bm = bmesh.new()
    for x in (-.17, .17):
        tile(bm, Matrix.Translation((x, 0, .2)) @ Matrix.Rotation(math.pi, 4, "X"), rect(0, 0, .08, .34), 0, .3, .03, SLATE)
    finish(bm, f"ShortThaw_Bracket_{label}", craft, at)
    leg = empty(f"ShortThaw_Leg_{label}", craft, at)
    bm = bmesh.new()
    tube(bm, (-.2, 0, 0), (.2, 0, 0), .06, GREY, 10)
    tube(bm, (0, 0, 0), (0, 0, -LEG * .65), .08, FROST, 12)
    tube(bm, (0, 0, -LEG * .55), (0, 0, -LEG), .045, GREY, 12)
    lathe(bm, Matrix.Rotation(math.pi, 4, "X"), [(LEG * .60, .095), (LEG * .66, .10), (LEG * .72, .07)], CORAL, n=12)
    for x in (-.11, .11):                         # damper either side of the main strut
        tube(bm, (x, 0, -.02), (x * .55, 0, -LEG * .82), .02, SLATE, 6)
    finish(bm, f"ShortThaw_Strut_{label}", leg)
    foot = empty(f"ShortThaw_Ankle_{label}", leg, (0, 0, -LEG))
    bm = bmesh.new()
    base = Matrix.Translation((0, 0, -.12))
    lathe(bm, base, [(0, .30), (.02, .33), (.045, .33), (.065, .27), (.075, .15), (.10, .13), (.12, .085), (.155, .08), (.175, .05)],
          [DARK, SLATE, SLATE, FROST, SLATE, GREY, GREY, SLATE], (DARK, SLATE), 24)
    for k in range(6):                            # six broad toes spread the load on ice; each has a grip rib and a pin
        q = base @ Matrix.Rotation(math.radians(60 * k + 30), 4, "Z")
        toe = [(.20, -.085), (.40, -.115), (.44, -.05), (.44, .05), (.40, .115), (.20, .085)]
        tile(bm, q, toe, .012, .05, .02, GREY)
        tile(bm, q @ Matrix.Translation((0, 0, .012)) @ Matrix.Rotation(math.pi, 4, "X"), toe, 0, .012, .008, DARK)
        tile(bm, q, rect(.33, 0, .15, .03), .049, .072, .008, CORAL)
        tube(bm, q @ Vector((.225, -.06, .06)), q @ Vector((.225, .06, .06)), .014, SLATE, 6)
        tube(bm, q @ Vector((.26, 0, .055)), q @ Vector((.10, 0, .115)), .013, GREY, 5)
    finish(bm, f"ShortThaw_Foot_{label}", foot)
    turn = math.radians(84) * (1 if sy < 0 else -1)
    for ob, k in ((leg, 1), (foot, -1)):          # the ankle keeps the pad level while the leg swings
        ob.rotation_euler = (turn * k, 0, 0)
        animate(ob, "Gear_Deploy", "rotation_euler", [(1, (turn * k, 0, 0)), (40, (0, 0, 0))])

nozzle_empty("Port_01", craft, (0, -.6, CAB / 2 + .02 + COLLAR), (0, 0, 1))      # roof collar mating face
empty("Gear_Contact", craft, (0, 0, -STAND))                           # deck contact with the gear down
empty("Hatch_Exit", craft, (0, 4.6, -STAND), 180)
collider("Collision_Cabin", craft, [Vector(p) for r in ([raked(p) for p in hexring(1.55, -4.8)], hexring(CAB + .1, -3.3), hexring(CAB + .1, 2.6)) for p in r])
for s, n in ((1, "Port"), (-1, "Stbd")):
    collider(f"Collision_Drive_{n}", craft, [Vector(p) for y in (-2.8, 4.75) for p in hexring(POD + .2, y, s * POD_X, POD_Z)])

unwrap(craft)
lo = [min(c[i] for c in corners(visible_meshes(craft))) for i in range(3)]
hi = [max(c[i] for c in corners(visible_meshes(craft))) for i in range(3)]
print("CHECK craft size (gear stowed)", [round(b - a, 2) for a, b in zip(lo, hi)], "min", [round(v, 2) for v in lo])
check_propulsion(craft, 3)
export("short_thaw.glb", craft)

stage = Stage()
scene.frame_start, scene.frame_end = 1, 46
only("Gear_Deploy")
scene.frame_set(46)
if wanted("6_craft"):
    stage.point((0, -2.4, .7), 14, (1, .62, .32), .1)        # the cabin's own lamps
    stage.frame_up((.95, -1.0, .42), (-.05, -1.0, .8), (.5, .9, .35), corners(visible_meshes(craft)))
    stage.shoot("6_craft")
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "short_thaw.blend"))
print("BUILD OK craft triangles", triangles(craft))
