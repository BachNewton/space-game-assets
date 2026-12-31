"""Builds the Loose Change, a 7.6 m one-sided tug carried by the Borrowed Fortune.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_craft.py

Writes loose_change.blend, loose_change.glb and renders/6_craft.png. The cab sits to port, half a cargo container to
starboard, and one oversized salvaged thruster on the centreline. Origin at the craft's centre, bow along -Y.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403

scene = start(60)
clear = material("Cab glass", (.03, .06, .07), 0, .04)
clear.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .10
clear.surface_render_method = "BLENDED"
PANE = len(MATS)
MATS.append(clear)
craft = new_root("LooseChange")
rcs = []

# ---------------------------------------------------------------- belly pan and frame
ROUND = [(-1, -.1), (-.94, -.6), (-.74, -1), (.74, -1), (.94, -.6), (1, -.1), (1, 1), (-1, 1)]
PAN = Hull([(-3.72, -1.15, 1.15, -.92, -.60), (-3.2, -1.62, 1.62, -1.08, -.55), (-1.5, -1.74, 1.74, -1.10, -.55),
            (1.5, -1.74, 1.74, -1.10, -.55), (2.2, -1.25, 1.25, -1.0, -.55)], ROUND)
bm = bmesh.new()
PAN.skin(bm, -3.72, 2.2, .35, [-2.5, -1.0, .5], lambda y, k: MUST if k in (0, 4) and y < 1.7 else PALE if k in (1, 2, 3) else METAL, caps=(DARK, DARK))
for x in (-.85, .85):                                                # rubber push fenders
    cbox(bm, T(x, -3.76, -.76), (.62, .18, .42), DARK, .08)
lathe(bm, facing((0, -3.70, -.76), (0, -1, 0)), [(-.1, .30), (.14, .27), (.14, .19), (.04, .17), (.10, .05)], [METAL, METAL, DARK, CYAN], 18)
for x in (-1.2, 1.2):
    for y in (-2.3, 1.3):                                            # hinge lugs for the feet
        for s in (-1, 1):
            span(bm, (x + s * .16 - .05, y - .14, -1.42), (x + s * .16 + .05, y + .14, -1.0), DARK, .02)
        bar(bm, (x - .24, y, -1.3), (x + .24, y, -1.3), .09, METAL)
for x in (-1.1, 1.1):                                                # thrust frame up to the motor ring
    bar(bm, (x, 1.75, -.7), (x, 1.75, 1.1), .2, METAL)
bar(bm, (-1.2, 1.75, 1.1), (1.2, 1.75, 1.1), .2, METAL)
for s in (-1, 1):
    thrusters(bm, facing((s * 1.56, -3.12, -.80), (s, -.25, 0)), .46, ((0, 1), (0, -1), (-s, 0), (0, 0)), rcs)
finish(bm, "Tug_BellyPan", craft)

# ---------------------------------------------------------------- square cab
CABS = [(-1, -1), (1, -1), (1, .55), (.86, .88), (.60, 1), (-.62, 1), (-.88, .88), (-1, .55)]
CAB = Hull([(-3.30, -.12, 1.46, -.56, .22), (-2.92, -.24, 1.64, -.56, .72), (-2.35, -.28, 1.70, -.56, 1.44), (-1.85, -.28, 1.70, -.56, 1.56),
            (-.70, -.28, 1.70, -.56, 1.56)], CABS)


def cab_paint(y, k):
    if y < -2.28 and k in (2, 3, 4, 5, 6):
        return PANE
    return CORAL if k in (2, 3) and y > -1.9 else TURQ


bm = bmesh.new()
CAB.skin(bm, -3.30, -.70, .19, [-2.28], cab_paint, caps=(TURQ, PALE))
cab = finish(bm, "Tug_CabShell", craft)
bm = bmesh.new()                                                     # hollow the nose, leaving a thin shell: walls below, clear glass above
CAB.skin(bm, -3.22, -2.12, .18, [], lambda y, k: PANE if y < -2.28 and k in (2, 3, 4, 5, 6) else PALE, caps=(PALE, PALE), loop=lambda y, s: CAB.ring(y, .93))
nose = finish(bm, "nose", craft)
bpy.context.view_layer.update()
mod = cab.modifiers.new("nose", "BOOLEAN")
mod.object, mod.operation, mod.solver = nose, "DIFFERENCE", "EXACT"
bpy.context.view_layer.objects.active = cab
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(nose)
ROOM = (V((-.10, -2.20, -.50)), V((1.55, -.80, 1.46)))               # standing room for the pilot and one more, straight through the hatch
carve(cab, Matrix.Translation((ROOM[0] + ROOM[1]) / 2), tuple(ROOM[1] - ROOM[0]), PALE)
carve(cab, T(1.65, -1.27, .47), (.5, .92, 1.94), DARK)
bm = bmesh.new()
span(bm, (-.09, -2.19, -.50), (1.60, -.81, -.45), DARK)              # deck, treads, seats, console, lamp and handholds
for x in (.2, .6, 1.0, 1.4):
    box(bm, T(x, -1.27, -.44), (.10, 1.1, .02), METAL)
for y in (-1.62,):
    cbox(bm, T(.28, y, .02), (.50, .50, .10), CORAL, .03)
    cbox(bm, T(.28, y + .27, .38), (.48, .10, .66), CORAL, .03)
    bar(bm, (.28, y, -.45), (.28, y, 0), .10, METAL)
cbox(bm, T(.72, -2.12, .16), (1.50, .30, .10), METAL, .03)              # console, below the sight line
for x, m in ((.10, CYAN), (.45, WARM), (.80, CYAN), (1.15, CORAL)):
    box(bm, T(x, -2.11, .215), (.24, .16, .02), m)
box(bm, T(.72, -1.5, 1.44), (.9, .16, .03), WARM)
bar(bm, (.0, -.86, .1), (.0, -.86, 1.1), .035, MUST)
bar(bm, (1.30, -.86, .1), (1.30, -.86, 1.1), .035, MUST)
ys = np.linspace(-3.26, -2.28, 7)
for u, v in ((1, .55), (.60, 1), (0, 1), (-.62, 1), (-1, .55)):      # framed armoured windscreen
    pts = [CAB.point(y, u, v) for y in ys]
    for a, b in zip(pts, pts[1:]):
        bar(bm, a, b, .055, METAL)
for y in (-3.26, -2.80, -2.28):
    pts = [CAB.point(y, u, v, 1.005) for u, v in CABS[2:] ]
    for a, b in zip(pts, pts[1:]):
        bar(bm, a, b, .06, METAL)
SIDE = facing((1.70, 0, 0), (1, 0, 0))                               # port flank: local X is +Y
window(bm, SIDE, -2.06, .62, .34, .62, True, .02)
for s in (-1, 1):                                                    # frame round the open doorway
    cbox(bm, SIDE @ T(-1.27 + s * .50, .46, .02), (.07, 2.12, .12), DARK, .02)
    cbox(bm, SIDE @ T(-1.27, .46 + s * 1.02, .02), (1.06, .07, .12), DARK, .02)
for z in (1.56, -.62):                                               # hatch rails
    bar(bm, (1.92, -1.82, z), (1.92, .52, z), .06, METAL)
    for y in (-1.78, .48):
        bar(bm, (1.62, y, z), (1.92, y, z), .07, METAL)
for x in (1.28, .10):
    work_light(bm, (x, -2.02, 1.70), (0, -1, -.2), None, .42)
running_light(bm, facing((1.2, -.95, 1.56), (0, 0, 1), (0, 1, 0)) @ Matrix.Scale(.6, 4), RED)
finish(bm, "Tug_Cab", craft)

bm = bmesh.new()                                                     # port hatch, 2 m tall
cbox(bm, T(1.86, -1.27, .46), (.10, .94, 2.0), CORAL, .04)
box(bm, T(1.915, -1.27, 1.02), (.05, .32, .32), GLASS)
box(bm, T(1.94, -.94, .30), (.07, .08, .40), METAL)
for z in (0, .3):
    cbox(bm, T(1.92, -1.35, z - .25), (.05, .55, .08), METAL, .02)
tug_hatch = finish(bm, "Tug_Hatch", craft, (1.86, -1.27, .46))

# ---------------------------------------------------------------- half a container, cut along its length
bm = bmesh.new()
HX, HY0, HY1, HZ0, HZ1 = -1.7, -2.75, 1.45, -.60, 1.36
hw, hl, hh = 1.32, HY1 - HY0, HZ1 - HZ0
HC = T(HX + hw / 2, (HY0 + HY1) / 2, (HZ0 + HZ1) / 2)
for sx in (-1, 1):
    m = CORAL if sx < 0 else METAL                                   # bare metal along the cut
    for sy in (-1, 1):
        cbox(bm, HC @ T(sx * (hw / 2 - .08), sy * (hl / 2 - .08)), (.16, .16, hh), m, .03)
        for sz in (-1, 1):
            cbox(bm, HC @ T(sx * (hw / 2 - .09), sy * (hl / 2 - .09), sz * (hh / 2 - .09)), (.22, .22, .20), METAL, .03)
    for sz in (-1, 1):
        cbox(bm, HC @ T(sx * (hw / 2 - .08), 0, sz * (hh / 2 - .08)), (.15, hl - .2, .15), m, .03)
for sz in (-1, 1):
    for sy in (-1, 1):
        cbox(bm, HC @ T(0, sy * (hl / 2 - .08), sz * (hh / 2 - .08)), (hw - .2, .15, .15), CORAL, .03)
E = HC @ facing((0, hl / 2 - .1, 0), (0, 1, 0))
cbox(bm, E, (hw - .3, hh - .3, .12), CORAL, .03)
for b in (-.3, .3):
    bar(bm, E @ V((b, -hh / 2 + .2, .09)), E @ V((b, hh / 2 - .2, .09)), .06, METAL)
    box(bm, E @ T(b, -.15, .11), (.26, .09, .08), METAL)
corrugated(bm, HC @ facing((-hw / 2 + .09, 0, 0), (-1, 0, 0)), hl - .28, hh - .28, CORAL, .34, .07)
corrugated(bm, HC @ facing((0, 0, hh / 2 - .09), (0, 0, 1), (1, 0, 0)), hl - .28, hw - .28, CORAL, .34, .07)
box(bm, HC @ T(hw / 2 - .1, 0, 0), (.08, hl - .28, hh - .28), METAL)
for k in range(5):
    cbox(bm, HC @ T(hw / 2 - .03, -hl / 2 + .5 + k * .8, 0), (.10, .12, hh - .3), DARK, .02)
patch(bm, HC @ facing((-hw / 2 + .02, 0, 0), (-1, 0, 0)), .9, .2, .8, .7, PALE, .07)
CAP = Hull([(-3.42, -1.42, -.62, -.52, .10), (-3.15, -1.60, -.48, -.58, .72), (-2.74, -1.70, -.38, -.60, 1.36)],
           [(-1, -.8), (-.8, -1), (.8, -1), (1, -.8), (1, .7), (.75, 1), (-.6, 1), (-.88, .86), (-1, .55)])
CAP.skin(bm, -3.42, -2.74, .12, [-3.0], lambda y, k: TURQ, caps=(TURQ, DARK))
work_light(bm, (-1.02, -3.34, .02), (0, -1, -.1), None, .42)
radiator(bm, HC @ facing((0, 1.1, hh / 2 + .01), (0, 0, 1), (0, 1, 0)), .96, 1.7)
running_light(bm, HC @ facing((-hw / 2, -1.75, .5), (-1, 0, 0)) @ Matrix.Scale(.6, 4), GREEN)
finish(bm, "Tug_HalfContainer", craft)

# ---------------------------------------------------------------- bottles, transfer collar
bm = bmesh.new()
for x, z in ((.28, -.08), (1.12, -.08), (.70, .60)):
    tank(bm, aft_frame(x, -.56, z), .40, 2.08, METAL if z > 0 else PALE, 2, 18, MUST)
for x, z in ((.70, .60), (.28, -.08), (1.12, -.08)):
    tube(bm, [(x, 1.45, z), (x, 1.75, z), (x * .7 + .1, 1.95, z)], .08, METAL, 8, .15)
for y in (-.3, 1.2):
    bar(bm, (-.2, y, -.52), (1.6, y, -.52), .12, METAL)
    for x in (-.17, 1.57):
        bar(bm, (x, y, -.6), (x, y, 1.30), .10, METAL)
    bar(bm, (-.6, y, 1.30), (1.6, y, 1.30), .12, METAL)
collar(bm, T(.28, .45, 1.78), .5)
finish(bm, "Tug_BottlesAndCollar", craft)

# ---------------------------------------------------------------- one oversized salvaged thruster
bm = bmesh.new()
E = aft_frame(0, 1.85, .15)
plated(bm, E, cutrect(2.9, 2.55, .75), .95, 1.0, [.03, .92], paint(PALE, MUST, (MUST,), .2, .06), caps=((0, DARK),))
loft(bm, E, [(.9, cutrect(2.5, 2.2, .6)), (1.12, cutrect(2.2, 1.95, .55)), (1.5, cutrect(2.5, 2.25, .62)), (1.95, cutrect(3.1, 2.8, .75)),
             (1.95, cutrect(2.82, 2.52, .68)), (1.15, cutrect(2.0, 1.75, .5))], [DARK, METAL, METAL, TURQ, DARK, DARK, DARK])
for k in (-.5, 0, .5):
    box(bm, E @ T(k, 0, 1.44), (.08, 1.8, .22), DARK)
box(bm, E @ T(0, 0, 1.44), (2.0, .08, .22), DARK)
for a in range(8):                                                   # stiffeners down the bell
    t = math.radians(22.5 + a * 45)
    c, s = math.cos(t), math.sin(t)
    bar(bm, E @ V((c * 1.12, s * 1.0, 1.12)), E @ V((c * 1.50, s * 1.36, 1.88)), .09, DARK)
tube(bm, [E @ V((-1.0, -1.32, .2)), E @ V((-1.0, -1.45, .5)), E @ V((-.8, -1.15, 1.2))], .07, CORAL, 8, .15)
for x in (-1, 1):
    thrusters(bm, facing((x * 1.5, 2.35, .15), (x, 0, 0)), .46, ((0, 1), (0, -1), (0, 0)), rcs)
running_light(bm, E @ facing((0, -1.32, .5), (0, -1, 0), (0, 0, 1)) @ Matrix.Scale(.6, 4), WHITE)
finish(bm, "Tug_Thruster", craft)
tug_glow = glow_part("Glow_Tug", craft, E @ T(0, 0, 1.24), (1.75, 1.5, .16), CYAN)

feet = []
for label, x, y, d in (("ForePort", 1.2, -2.3, 1), ("ForeStbd", -1.2, -2.3, 1), ("AftPort", 1.2, 1.3, -1), ("AftStbd", -1.2, 1.3, -1)):
    bm = bmesh.new()                                                 # folded flat under the pan
    P = T(x, y, -1.3)
    lathe(bm, P @ facing((0, 0, 0), (1, 0, 0)) @ T(0, 0, -.10), [(0, .11), (.2, .11)], [DARK], 12)
    bar(bm, P @ V((0, 0, 0)), P @ V((0, d * .62, 0)), .16, METAL)
    bar(bm, P @ V((0, d * .5, 0)), P @ V((0, d * .92, 0)), .10, PALE)
    cbox(bm, P @ T(0, d * .95, 0), (.50, .10, .40), DARK, .03)
    feet.append((finish(bm, f"Tug_Foot_{label}", craft, (x, y, -1.3)), d))

# ---------------------------------------------------------------- data, clips, export
marker("Seat_01", craft, (.28, -1.62, -.45), size=.3)
marker("Port_01", craft, (.28, .45, 1.78), (0, 0, 1), (0, 1, 0), .5)      # transfer collar
marker("Gear_Contact", craft, (0, 0, -2.30), size=.5)                          # deck contact with the feet down
marker("Main_01", craft, E @ V((0, 0, 1.95)), (0, 1, 0))
marker("Tractor_01", craft, (0, -3.9, -.76))
for i, (p, d) in enumerate(rcs):
    marker(f"RCS_{i + 1:02d}", craft, p, d, size=.4)
FREE = ((Matrix(), (1.50, -1.72, -.50), (2.2, -.82, 1.42)), (Matrix(), (-.08, -2.18, -.50), (1.56, -.82, 1.44)))
colliders_around("Collision_Tug_Body", craft, corners((-1.75, -3.75, -1.45), (1.75, 1.8, 1.4)), FREE)
colliders_around("Collision_Tug_Cab", craft, corners((-.3, -2.4, 1.4), (1.97, -.7, 1.9)), FREE)
collider("Collision_Tug_Hatch", tug_hatch, ((1.80, -1.74, -.54), (1.98, -.80, 1.46)))
collider("Collision_Tug_Thruster", craft, ((-1.55, 1.7, -1.3), (1.55, 3.8, 1.6)))
unwrap(craft)
h = tug_hatch.location.copy()
pop = h + V((.13, 0, 0))
clip(tug_hatch, "Hatch_Open", "location", [(1, h), (12, pop), (45, pop + V((0, 1.10, 0)))])
for ob, d in feet:
    clip(ob, "Gear_Deploy", "rotation_euler", [(1, (0, 0, 0)), (45, (math.radians(-d * 90), 0, 0))])
clip(tug_glow, "Drive_Ignite", "scale", [(1, (.35, 1, .35)), (20, (1.1, 1, 1.1)), (36, (1, 1, 1))])
scene.frame_set(1)
export("loose_change", craft)
tally("tug", craft)

# ---------------------------------------------------------------- portrait
cam = space(scene)
key, rim, fill = suns()
tug_glow.scale = (1, 1, 1)
play("Gear_Deploy")
scene.frame_set(45)
for k, d in ((key, (-.30, .75, -.62)), (rim, (.8, -.5, .1)), (fill, (-.80, .74, -.42))):
    toward(k, d)
frame_on(cam, visible(craft), (-.74, .80, -.40), 1.12)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "loose_change.blend"))
if wanted("6_craft"):
    render("6_craft")
if wanted("altc"):
    frame_on(cam, visible(craft), (.74, -.70, -.36), 1.12)
    toward(key, (.7, -.3, -.62))
    render("altc")
