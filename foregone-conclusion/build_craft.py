"""Builds Settled Matter, the Foregone Conclusion's boarding craft: a clamp, a door, and twelve standing places.

Run:  python ..\\tools\\run_blender.py build_craft.py   optional: --only 6_craft (or none)  --out DIR  --draft
Writes settled_matter.blend, settled_matter.glb and renders 6, 7. Metres, nose -Y, origin CRAFT_Z above the deck on its feet.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
scene = start()
root = empty("SettledMatter", 2)
CRAFT_Z = 1.95
marks = {"RCS": [], "Main": [], "Muzzle": []}
ROWS = [(-4.5, 1.95, -1.30, 1.10), (-3.3, 2.55, -1.50, 1.62), (-1, 2.75, -1.55, 1.80), (2.6, 2.6, -1.50, 1.70), (4.3, 2.15, -1.40, 1.45)]


def sec(y):
    return [ip(y, [r[0] for r in ROWS], [r[k] for r in ROWS]) for k in (1, 2, 3)]


def ring(y, out=0.0, c=.62):
    hw, z0, z1 = sec(y)
    hw, z0, z1 = hw + out, z0 - out, z1 + out
    return [Vector((x, y, z)) for x, z in ((-hw + c * .6, z0), (hw - c * .6, z0), (hw, z0 + c * .6), (hw, z1 - c * 1.5), (hw - c * 1.5, z1), (-hw + c * 1.5, z1), (-hw, z1 - c * 1.5), (-hw, z0 + c * .6))]


def pivoted(bm, name, at, parent=root):
    at = Vector(at)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-at)
    ob = finish(bm, name, parent)
    ob.location = at
    return ob


# ---- pressure hull with a real cabin cut into it
bm = bmesh.new()
skin(bm, [ring(y) for y in (-4.5, -3.3, -1, 1, 2.6, 4.3)], GRAPH, caps=(SLATE, SLATE))
hull = finish(bm, "Hull", root)
FL, CEIL, CX, CY = -1.22, 1.12, 1.95, (-2.9, 3.9)                               # cabin floor, ceiling, half width, length
HY = -1.6                                                                      # middle of the side hatch
cut = bmesh.new()
block(cut, (-CX, CX), CY, (FL, CEIL), SLATE, 0)
block(cut, (-1.15, 1.15), (3.5, 5), (FL, .98), SLATE, 0)
block(cut, (-4, -1.5), (HY - .55, HY + .55), (FL, .86), SLATE, 0)
c_ = finish(cut, "tmp", None)
mod = hull.modifiers.new("Cabin", "BOOLEAN")
mod.object, mod.operation, mod.solver = c_, "DIFFERENCE", "EXACT"
bpy.context.view_layer.update()
hull.data = bpy.data.meshes.new_from_object(hull.evaluated_get(bpy.context.evaluated_depsgraph_get()))
hull.modifiers.clear()
bpy.data.objects.remove(c_)
hull.data.set_sharp_from_angle(angle=math.radians(28))

# ---- cabin: twelve places, six a side, knees to the middle
bm = bmesh.new()
for i in range(7):
    block(bm, (-.78, .78), (-2.75 + i * .94, -1.87 + i * .94), (FL, FL + .03), SLATE if i % 2 else GRAPH, .01)
for s in (1, -1):
    w = frame((s * CX, 0, 0), -s * X, Z)
    ux = lambda y: (w.inverted() @ Vector((s * CX, y, 0))).x
    for i in range(6):
        y = -2.2 + i * 1.02
        if s < 0 and abs(y - HY) < .75:
            continue
        plate(bm, w, ux(y), -.12, .60, 1.75, .14, VIOLET, .05, base=0)
        for d in (-.24, .24):
            rod(bm, (s * (CX - .12), y + d, .62), (s * (CX - .50), y + d, .42), .025, PALE, 6)
        rod(bm, (s * (CX - .50), y - .24, .42), (s * (CX - .50), y + .24, .42), .03, PALE, 6)
    block(bm, (s * .35, s * .47), (-2.7, 3.6), (CEIL - .08, CEIL), WINDOW, .02)
    rod(bm, (s * .75, -2.7, CEIL - .14), (s * .75, 3.6, CEIL - .14), .025, PALE, 6)
f = frame((0, CY[0], -.05), Y, Z)                                              # inner nose door, behind the clamp
plate(bm, f, 0, 0, 1.9, 2.1, .10, SLATE, .05, base=0)
turned(bm, f @ Matrix.Translation((0, 0, .08)), [(.80, 0), (.80, .06), (.70, .10)], VIOLET, 20)
plate(bm, f, 0, .0, .7, .08, .22, CORE, .01, base=0)
finish(bm, "Cabin", root)

# ---- two lacquered case halves over the back, not meeting: the drive shows between them
bm = bmesh.new()


def shell(s, y, v, lift):
    hw, z0, z1 = sec(y)
    a = math.radians(6 + 108 * v)
    e = .62
    k = 1 + .05 * math.sin((y + 4) / 8.6 * math.pi)
    return Vector((s * (.10 + .34 * max(0, (y + 1) / 5.6) + (hw + .10 + lift) * k * math.sin(a) ** e), y,
                   -.10 + (z1 + .24 + lift) * k * math.copysign(abs(math.cos(a)) ** e, math.cos(a))))


def patch(s, v0, v1, ya, yb, lift, mats, nv=6, nt=18, seams=(.3, .66), th=.13):
    ts = sorted({i / nt for i in range(nt + 1)} | {q + d for q in seams for d in (-.006, .006)})
    vs = [i / nv for i in range(nv + 1)]
    g = {}
    for lay, d in ((0, 0), (1, -th)):
        for i, t in enumerate(ts):
            for j, q in enumerate(vs):
                seam = any(abs(t - z) < .0065 for z in seams)
                rim = t in (0, 1) or q in (0, 1)
                y = (ya[0] + (ya[1] - ya[0]) * q) * (1 - t) + (yb[0] + (yb[1] - yb[0]) * q) * t
                g[lay, i, j] = bm.verts.new(shell(s, y, v0 + (v1 - v0) * q, lift + d - (.035 if lay == 0 and (rim or seam) else 0)))
    def fc(vv, m, sm=True):
        x = bm.faces.new(vv if s < 0 else vv[::-1])
        x.material_index, x.smooth = m, sm
    for i in range(len(ts) - 1):
        tm = (ts[i] + ts[i + 1]) / 2
        m = SOOT if any(abs(tm - z) < .006 for z in seams) else mats[sum(z < tm for z in seams)]
        for j in range(nv):
            fc((g[0, i, j], g[0, i + 1, j], g[0, i + 1, j + 1], g[0, i, j + 1]), m)
            fc((g[1, i, j], g[1, i, j + 1], g[1, i + 1, j + 1], g[1, i + 1, j]), GRAPH)
        fc((g[0, i, 0], g[1, i, 0], g[1, i + 1, 0], g[0, i + 1, 0]), SLATE, False)
        fc((g[0, i, nv], g[0, i + 1, nv], g[1, i + 1, nv], g[1, i, nv]), SLATE, False)
    for j in range(nv):
        fc((g[0, 0, j], g[0, 0, j + 1], g[1, 0, j + 1], g[1, 0, j]), STEEL, False)
        n = len(ts) - 1
        fc((g[0, n, j], g[1, n, j], g[1, n, j + 1], g[0, n, j + 1]), STEEL, False)


for s in (1, -1):
    patch(s, 0, .46, (-3.0, -2.75), (4.75, 5.05), .13, (INDIGO, SHELL, SHELL))
    if s > 0:
        patch(s, .43, .94, (-2.5, -2.0), (4.9, 4.55), 0, (SHELL, VIOLET, INDIGO))
    else:                                                                      # opened up round the side hatch
        patch(s, .43, .94, (-.86, -.86), (4.9, 4.55), 0, (SHELL, VIOLET, INDIGO), nt=14)
bed = frame((0, 2.2, sec(2.2)[2]), Z, -Y)                                      # the seam: field cells too small to jump, big enough to hurry
plate(bm, bed, 0, 0, .9, 4.0, .10, SOOT, .04)
for i in range(6):
    plate(bm, bed, 0, -1.6 + i * .62, .62, .34, .17, CORE if i % 2 else GLOW, .04, base=0)
    plate(bm, bed, 0, -1.3 + i * .62, .84, .14, .22, STEEL, .03, base=0)
finish(bm, "Cases", root)

# ---- bow: shared docking collar in a heavy clamp ring, pilot's slit above
bm = bmesh.new()
PY = -5.62
PZ = -.10
m = frame((0, PY + COLLAR, PZ), -Y, Z)
skin(bm, [[Vector((x, -4.4, z)) for x, z in [(q.x, q.z) for q in ring(-4.5, .02)]]] + [[Vector((1.62 * math.cos(a), y, PZ + 1.36 * math.sin(a))) for a in [math.radians(-112.5 + 45 * k) for k in range(8)]] for y in (-5.02,)], SLATE)
docking_port(bm, m, flare=1.46)
fr = frame((0, -3.88, 1.42), Vector((0, -.42, .91)), Vector((0, .91, .42)))    # brow with three armoured panes
plate(bm, fr, 0, .02, 3.1, 1.02, .16, GRAPH, .10, base=-.3)
for u in (-.95, 0, .95):
    plate(bm, fr, u, .02, .82, .52, .19, WINDOW, .03, base=0)
for u in (-1.44, -.475, .475, 1.44):
    plate(bm, fr, u, .02, .14, .74, .27, SLATE, .04, base=0)
for v in (-.33, .37):
    plate(bm, fr, 0, v, 3.0, .13, .27, SLATE, .04, base=0)
finish(bm, "Bow", root)
claws = []
for k in range(4):                                                             # four claws that take hold of a hull round the collar
    a = math.radians(45 + 90 * k)
    d = Vector((math.cos(a), 0, math.sin(a)))
    base = Vector((0, -4.55, PZ)) + Vector((d.x * 1.72, 0, d.z * 1.50))
    t = d.cross(Y).normalized()
    bm = bmesh.new()
    prof = [(-.10, .15), (.10, -.05), (.34, -.75), (.20, -1.32), (-.16, -1.52), (-.14, -1.30), (.06, -1.10), (.10, -.72), (-.14, -.02)]      # outward, along Y
    for q0, q1 in ((0, 9),):
        pts = prof
        half = [[base + d * p + Y * q + t * w for p, q in pts] for w in (-.17, .17)]
        n = len(pts)
        idx = [(0, 1, 7, 8), (1, 2, 6, 7), (2, 3, 5, 6), (3, 4, 5)]
        for ids in idx:
            skin(bm, [[h[i] for i in ids] for h in half], STEEL if ids[0] == 3 else GRAPH)
    rod(bm, base - t * .26, base + t * .26, .13, STEEL, 12)
    claws.append((pivoted(bm, f"Claw_{k + 1:02d}", base), t))
    bm = bmesh.new()
    for w in (-.27, .27):
        plate(bm, frame(base + t * w - d * .12 + Y * .10, t * (1 if w > 0 else -1), Y), 0, 0, .44, .46, .07, SLATE, .03, base=-.05)
    finish(bm, f"ClawMount_{k + 1:02d}", root)

# ---- drive pods either side of the ramp, thrusters, guns, lights
bm = bmesh.new()
burn = []
rr = lambda w, h, c: [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
for s in (1, -1):
    lp = lambda w, h, c, y: [Vector((s * 2.42 + x, y, z - .15)) for x, z in rr(w, h, c)]
    skin(bm, [lp(.45, .60, .16, 2.4), lp(.72, .98, .24, 3.4), lp(.74, 1.0, .24, 5.0), lp(.70, .96, .22, 5.35), lp(.56, .82, .18, 5.35), lp(.52, .78, .18, 4.95)], [SLATE, GRAPH, SLATE, STEEL, SOOT], caps=(SLATE, SOOT))
    for i in range(4):
        block(bm, (s * 2.42 - .54, s * 2.42 + .54), (5.05, 5.2), (-.15 - .52 + i * .347 - .03, -.15 - .52 + i * .347 + .03), STEEL, .01)
    g = bmesh.new()
    skin(g, [[Vector((s * 2.42 + x, y, z - .15)) for x, z in rr(.50, .76, .18)] for y in (4.96, 4.99)], CORE)
    burn.append(pivoted(g, f"DriveGlow_{1 if s > 0 else 2:02d}", (s * 2.42, 4.96, -.15)))
    marks["Main"].append((Vector((s * 2.42, 5.40, -.15)), Y))
    vent(bm, frame((s * 3.155, 4.2, -.15), s * X, Z) @ Matrix.Scale(.42, 4), 0, 0, 2.6, 2.6, True)
    for y, z, n, sk in ((-3.75, -.35, (s, -.38, 0), ()), (1.2, -1.22, (s, 0, -.72), ())):
        p = Vector((s * (sec(y)[0] + .02) if y < 0 else s * (sec(y)[0] - .16), y, z))
        plate(bm, frame(p, n, Z), 0, 0, .6, .6, .10, SLATE, .03)
        rcs(bm, frame(p, n, Z) @ Matrix.Translation((0, 0, .08)), 0, 0, .30, marks["RCS"], sk)
    top = Vector((s * 1.45, 4.62, sec(4.3)[2] + .30))
    rcs(bm, frame(top, (0, .2, 1), -Y), 0, 0, .28, marks["RCS"], ())
    gm = frame((s * 1.55, -3.2, -1.42), -Y, Z)                                  # chin guns
    block(bm, (s * 1.55 - .22, s * 1.55 + .22), (-3.6, -2.2), (-1.72, -1.30), GRAPH, .08)
    turned(bm, gm, [(.12, .2), (.12, .9), (.08, .95), (.08, 1.7), (.11, 1.72), (.11, 1.9)], [SLATE, STEEL, STEEL, STEEL, SLATE], 10, caps=(GRAPH, CORE))
    marks["Muzzle"].append((gm @ Vector((0, 0, 1.95)), -Y))
    m = frame((s * 2.74, .6, -.9), s * X, Z)
    plate(bm, m, 0, 0, .30, .30, .10, GRAPH, .04)
    plate(bm, m, 0, 0, .16, .16, .15, RED if s > 0 else GREEN, .03, base=0)
    for y in (-2.4, 2.0):
        shield_emitter(bm, frame((s * (sec(y)[0] + .02), y, -1.0), s * X, Z), .16)
plate(bm, frame((0, 4.32, 1.18), Y, Z), 0, 0, .3, .16, .10, WINDOW, .03)
rod(bm, (.9, 3.9, 1.6), (.9, 4.3, 2.5), .02, STEEL, 6)
finish(bm, "DriveAndArms", root)

# ---- doors: a ramp at the back, a hatch on the starboard side
bm = bmesh.new()
rf = frame((0, 4.32, 0), Y, Z)
plate(bm, rf, 0, -.12, 2.28, 2.24, .12, GRAPH, .05, base=0)
plate(bm, rf, 0, -.12, 1.7, 1.7, .17, INDIGO, .05, base=0)
plate(bm, rf, 0, -.12, .8, .07, .20, PALE, .01, base=0)
for i in range(6):
    plate(bm, frame((0, 4.32, 0), -Y, Z), 0, -1.0 + i * .34, 1.8, .06, .03, STEEL, .01, base=0)
ramp = pivoted(bm, "Ramp", (0, 4.36, FL - .02))
bm = bmesh.new()
sf = frame((-sec(HY)[0], HY, -.18), -X, Z)
plate(bm, sf, 0, 0, 1.16, 2.10, .10, GRAPH, .05, base=0)
plate(bm, sf, 0, .42, .36, .36, .14, WINDOW, .03, base=0)
plate(bm, sf, 0, -.42, .7, .7, .13, VIOLET, .04, base=0)
plate(bm, sf, .40, 0, .07, .4, .20, PALE, .01, base=0)
hatch_ = pivoted(bm, "SideHatch", (-sec(HY)[0] - .02, HY + .60, -.18))
bm = bmesh.new()
for q in (-.72, .72):
    plate(bm, sf, q, 0, .16, 2.3, .16, SLATE, .04, base=-.05)
    rail(bm, sf @ Matrix.Translation((0, 0, .1)), q * 1.24, 0, 1.2, True)
plate(bm, sf, 0, 1.14, 1.6, .14, .16, SLATE, .04, base=-.05)
plate(bm, sf, 0, -1.16, 1.6, .16, .30, SLATE, .04, base=-.05)
finish(bm, "HatchFrame", root)

# ---- landing feet, stowed at frame 1
feet = []
for i, (x, y) in enumerate(((1.7, -2.6), (-1.7, -2.6), (1.0, 3.2), (-1.0, 3.2))):
    bm = bmesh.new()
    rod(bm, (x, y, -1.05), (x, y, -1.44), .11, STEEL, 10)
    skin(bm, [[Vector((x + a * g, y + b * g, z)) for a, b in ((-.30, -.42), (.30, -.42), (.30, .42), (-.30, .42))] for z, g in ((-1.52, 1), (-1.60, 1), (-1.44, .6))][::1], GRAPH)
    feet.append(pivoted(bm, f"Foot_{i + 1:02d}", (x, y, -1.2)))
DROP = CRAFT_Z - 1.60

for k in marks:
    nozzle_empties(k, marks[k], root, .4)
nozzle_empties("Port", [(Vector((0, PY, PZ)), -Y)], root)
empty("Entry_01", .5, root, (-2.9, HY, FL))
empty("Entry_02", .5, root, (0, 5.2, FL))
helper_hull("Collision_Hull", [ring(-4.5, .1), ring(-3.3, .35), ring(2.6, .35), ring(4.9, .2)], root)
helper_hull("Collision_Bow", [[Vector((1.7 * math.cos(a), y, PZ + 1.5 * math.sin(a))) for a in [2 * math.pi * k / 8 for k in range(8)]] for y in (-5.6, -4.4)], root)
for s, n in ((1, "Port"), (-1, "Stbd")):
    helper_box(f"Collision_Drive{n}", (s * 1.7, s * 3.2), (2.5, 5.35), (-1.2, .9), root)
helper_box("Collision_Ramp", (-1.1, 1.1), (0, .16), (0, 2.2), ramp)

unwrap([o for o in root.children_recursive if o.type == "MESH"])
bpy.context.view_layer.update()
REST = {o: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in root.children_recursive}
for o in feet:
    a = o.location.copy()
    key(o, "location", [(1, a), (30, a - Vector((0, 0, DROP)))])
    to_track(o, "Gear_Deploy")
key(hatch_, "rotation_euler", [(1, (0, 0, 0)), (30, (0, 0, math.radians(-115)))])
to_track(hatch_, "Hatch_Open")
key(ramp, "rotation_euler", [(1, (0, 0, 0)), (45, (math.radians(-108), 0, 0))])
to_track(ramp, "Ramp_Lower")
for o, t in claws:                                                             # open to closed: the tips swing in to grip a rim
    o.rotation_mode = "QUATERNION"
    from mathutils import Quaternion
    q0, q1 = Quaternion(t, math.radians(0)), Quaternion(t, math.radians(20))
    if (q1 @ Vector((0, -1, 0))).dot(Vector((o.location.x, 0, o.location.z - PZ))) > 0:
        q1 = q1.inverted()
    key(o, "rotation_quaternion", [(1, q0), (20, q1)])
    to_track(o, "Claws_Close")
for g in burn:
    key(g, "scale", [(1, (1, 1, .12)), (12, (1, 1, 1)), (18, (1, 5, 1)), (24, (1, 3, 1))])
    to_track(g, "Drive_Ignite")
objs = list(root.children_recursive)
solo(objs, REST, None, 1)
control_check(marks["RCS"] + marks["Main"], "Settled Matter")
allt = trees([o for o in objs if o.type == "MESH" and not is_helper(o)])
for k in marks:
    hits = [(i + 1, n) for i, (p, d) in enumerate(marks[k]) for n, t in allt if t.ray_cast(p + d * .05, d, 8)[0] is not None]
    print("PATH CHECK", k, hits or "clear")
vs = [o.matrix_world @ v.co for o in objs if o.type == "MESH" and not is_helper(o) for v in o.data.vertices]
print("CRAFT TRIS", tri_count(root), "SIZE", [(round(min(v[i] for v in vs), 2), round(max(v[i] for v in vs), 2)) for i in range(3)])
export(root, "settled_matter.glb")

cam = camera_and_look()
starfield()
suns()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "settled_matter.blend"), compress=True)


def pose(clips):
    solo(objs, REST, clips, 100)


D = 9999
for n, l, t, lens, c in (("6_craft", (9.5, -14.5, 6.2), (0, -.2, -.2), 45, ("Gear_Deploy",)), ("x_craft_back", (-9, 13, 5), (0, .4, -.2), 45, ("Gear_Deploy", "Ramp_Lower", "Hatch_Open")),
                         ("x_craft_side", (-15, -2, 1), (0, 0, -.2), 45, ("Gear_Deploy", "Hatch_Open")), ("x_craft_front", (0, -16, .8), (0, 0, 0), 45, ("Claws_Close",))):
    if (n not in ONLY) if ONLY else (n.startswith("x_") and "--draft" not in sys.argv):
        continue
    pose(c)
    bpy.context.view_layer.update()
    lamps = [lamp("Cab", "POINT", 320, (1, .75, .5), (0, y, .6), shadow_soft_size=.3) for y in (-1.6, 1.8)]
    cam.data.lens = lens
    aim(cam, l, t)
    shoot(OUT, n)
    for o in lamps:
        bpy.data.objects.remove(o)
if (not ONLY or "7_launch" in ONLY) and os.path.exists(os.path.join(HERE, "foregone_conclusion.glb")):
    pose(("Drive_Ignite", "Gear_Deploy"))
    had = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "foregone_conclusion.glb"))
    ship = [o for o in scene.objects if o not in had]
    for o in ship:
        o.hide_render = is_helper(o)
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = True
                if t.name == "BayDoor_Open":
                    for fc in t.strips[0].action.fcurves:
                        o.rotation_mode = "QUATERNION" if "quaternion" in fc.data_path else o.rotation_mode
                        getattr(o, fc.data_path)[fc.array_index] = fc.evaluate(1000)
    scene.frame_set(100)
    bpy.context.view_layer.update()
    e = {k: next(o for o in ship if o.name == f"Dock_01_{k}").matrix_world.copy() for k in ("Rest", "Approach", "Hold")}
    hullt = trees([o for o in ship if o.type == "MESH" and not is_helper(o) and not o.name.startswith("BayField")])
    for f in (0, .1, .2, .35, .5, .7, 1):                                      # stands on its feet, then flies out with them folded
        pose(("Drive_Ignite", "Gear_Deploy") if f == 0 else ("Drive_Ignite",))
        root.matrix_world = Matrix.Translation(e["Rest"].translation.lerp(e["Hold"].translation, f)) @ e["Rest"].to_3x3().to_4x4()
        bpy.context.view_layer.update()
        solid = [o for o in objs if o.type == "MESH" and not is_helper(o)]
        near = {"side": (30, ""), "above": (30, ""), "below": (30, "")}
        for o in solid:
            for i in range(0, len(o.data.vertices), 25):
                p = o.matrix_world @ o.data.vertices[i].co
                for n_, t in hullt:
                    q, _, _, d_ = t.find_nearest(p, 30)
                    if q is not None:
                        k = "side" if abs(q.z - p.z) < .7 * d_ else "above" if q.z > p.z else "below"
                        near[k] = min(near[k], (round(d_, 2), f"{o.name}>{n_}"))
        print("BAY PATH", f, "clashes", clashes(trees([o for o in solid if f or not o.name.startswith("Foot")]), hullt) or "none", near)
    pose(("Drive_Ignite", "Gear_Deploy"))
    root.matrix_world = Matrix.Translation(e["Approach"].translation + Vector((-1.5, -1.0, 0))) @ e["Rest"].to_3x3().to_4x4() @ Matrix.Rotation(math.radians(180), 4, "Z")
    for x in (-2, 5, 11):
        lamp("BayLamp", "AREA", 900, (1, .78, .55), (x, 0, BAY["z1"] - .35), -Z, size=5)
    cam.data.lens = 34
    aim(cam, (47, -25, 5), (17.5, -.5, -5.0))
    shoot(OUT, "7_launch")
