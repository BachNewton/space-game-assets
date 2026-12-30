"""Builds the three tools a Pellin carries: shock baton, bolt thrower, salvage reader.

Run:  python run_blender.py build_equipment.py      (SHOTS=19 or 20 renders one picture, DRAFT=1 draws it small)

Writes shock_baton.glb, bolt_thrower.glb, salvage_reader.glb, equipment.blend and renders/19 and 20.
Every origin is the middle of the main grip, whose axis runs along Z. -Y is forward: match it to Hand_R or Hand_L.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_character import *                    # noqa: E402,F403

scene = start(240)
FWD = basis((0, 0, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))             # local Z forward, local Y up


def wrap(bm, z0, z1, r, mat=DARK, M=Matrix()):
    """Taped grip: overlapping turns, each a little proud of the last."""
    n = max(2, round((z1 - z0) / .014))
    for i in range(n):
        a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        lathe(bm, M, [(a, r * .95), (a + (b - a) * .3, r * 1.03), (b, r)], [mat, mat], 14)


def screws(bm, F, pts, r=.0035):
    for x, y in pts:
        lathe(bm, F @ T(x, y), [(-.001, r), (.002, r)], [METAL], 6)


# ---------------------------------------------------------------- melee: a pry bar rebuilt as a shock baton
baton = new_root("ShockBaton")
bm = bmesh.new()
wrap(bm, -.060, .060, .0150)
wrap(bm, .150, .230, .0150, MUST)
lathe(bm, T(0, 0, -.085), [(0, .010), (.004, .018), (.020, .018), (.025, .013)], [METAL], 14)
oct8 = [(.0115 * math.cos(a), .0115 * math.sin(a)) for a in (math.pi / 8 + k * math.pi / 4 for k in range(8))]
loft(bm, T(0, 0, -.06), [(0, oct8), (.47, oct8)], [METAL] * 3)
lathe(bm, T(0, 0, .068), [(0, .013), (.004, .026), (.012, .026), (.016, .013)], [CORAL], 16)        # hand stop
claw = [(.405, .000, .0125, .0115, 0), (.440, .001, .0135, .0105, 0), (.468, -.002, .0150, .0095, 15), (.490, -.012, .0165, .0080, 38), (.503, -.028, .0180, .0060, 62),
        (.508, -.047, .0190, .0040, 82), (.507, -.064, .0195, .0016, 95)]
rows = [[V((sx * w, y + sy * t * math.cos(math.radians(g)), z + sy * t * math.sin(math.radians(g)))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for z, y, w, t, g in claw]
for a, b in zip(rows, rows[1:]):                                     # flattened pry claw, hooked forward
    quadset(bm, a + b, ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)), METAL)
quadset(bm, rows[0], ((3, 2, 1, 0),), METAL)
quadset(bm, rows[-1], ((0, 1, 2, 3),), METAL)
for z in (.275, .325, .375):                                         # insulated shock coils round the shaft
    lathe(bm, T(0, 0, z), [(-.016, .0125), (-.013, .0205), (.013, .0205), (.016, .0125)], [DARK, DARK, DARK], 16)
    lathe(bm, T(0, 0, z), [(-.005, .0225), (.005, .0225)], [CYAN], 16)
cbox(bm, T(0, .029, .105), (.034, .030, .060), PALE, .004)           # open battery cradle strapped behind the bar
for z in (.085, .128):
    cbox(bm, T(0, .016, z), (.040, .062, .008), DARK, .002)
tube(bm, [(.010, .030, .134), (.018, .030, .180), (.018, .018, .240), (.012, .014, .262)], .0028, CORAL, 7, .02)
tube(bm, [(-.010, .030, .134), (-.018, .030, .180), (-.018, .018, .240), (-.012, .014, .262)], .0028, MUST, 7, .02)
finish(bm, "Baton_Body", baton)
bm = bmesh.new()
lathe(bm, T(0, .052, .076), [(0, .008), (.003, .012), (.052, .012), (.055, .008), (.055, .005), (.060, .004)], [METAL, CORAL, METAL, METAL, METAL], 14)
lathe(bm, T(0, .052, .076), [(.020, .0125), (.030, .0125)], [CYAN], 14)
cell = finish(bm, "Baton_Cell", baton, (0, .052, .104))
marker("Grip_Main", baton, (0, 0, 0), size=.05)
marker("Grip_Off", baton, (0, 0, .19), size=.05)
marker("Tip", baton, (0, -.064, .507), (0, -1, 0), (0, 0, 1), .05)
marker("Holster", baton, (0, .014, .245), (0, 0, -1), (0, -1, 0), .05)
collider("Collision_ShockBaton", baton, ((-.026, -.066, -.086), (.026, .068, .524)))

# ---------------------------------------------------------------- long range: a magnetic bolt thrower built from scrap
gun = new_root("BoltThrower")
bm = bmesh.new()
AXIS = .066                                                          # height of the launch rail over the grip
B = FWD @ T(0, AXIS)
wrap(bm, -.052, .034, .0165)
cbox(bm, T(0, 0, -.060), (.036, .042, .014), METAL, .004)
bar(bm, (0, -.046, .012), (0, -.018, .034), .008, METAL)             # trigger lever and its guard
tube(bm, [(0, -.012, -.022), (0, -.062, -.018), (0, -.066, .036)], .0038, DARK, 7, .02)
cbox(bm, T(0, -.045, AXIS + .002), (.052, .225, .052), TURQ, .010)   # receiver, once a pump housing
cbox(bm, T(0, .078, AXIS + .004), (.044, .040, .044), PALE, .006)
for s in (-1, 1):                                                    # twin rails and the four odd coils on them
    bar(bm, (s * .015, -.150, AXIS), (s * .015, -.440, AXIS), .009, METAL, .016)
for y, r, m in ((-.185, .032, CORAL), (-.245, .028, METAL), (-.305, .032, MUST), (-.365, .028, CORAL)):
    F = B @ T(0, 0, -y)
    lathe(bm, F, [(-.017, r - .006), (-.015, r), (.015, r), (.017, r - .006), (.017, .019), (-.017, .019), (-.017, r - .006)], [m, m, m, DARK, DARK, DARK], 18)
    lathe(bm, F, [(-.004, r + .0012), (.004, r + .0012)], [CYAN], 18)
cbox(bm, T(0, -.430, AXIS), (.050, .024, .036), DARK, .006)          # muzzle brace
box(bm, T(0, -.4425, AXIS), (.014, .002, .010), CYAN)
bar(bm, (0, -.155, AXIS - .030), (0, -.425, AXIS - .026), .012, DARK)
wrap(bm, -.034, .034, .0150, MUST, T(0, -.160, AXIS - .070))         # front grip
cbox(bm, T(0, -.225, AXIS - .033), (.030, .036, .012), METAL, .003)
for s in (-1, 1):                                                    # wire shoulder stock with a cut-down pad
    tube(bm, [(s * .014, .090, AXIS + .006), (s * .014, .205, AXIS - .006)], .0045, METAL, 8)
cbox(bm, T(0, .212, AXIS - .022), (.034, .018, .086), DARK, .006)
cbox(bm, T(0, -.030, AXIS + .040), (.018, .110, .014), METAL, .003)  # sight: half a survey scope
lathe(bm, FWD @ T(0, AXIS + .060, -.020), [(0, .012), (.004, .015), (.085, .015), (.090, .018), (.105, .018), (.105, .013), (.098, .012)],
      [DARK, PALE, METAL, METAL, DARK, CYAN], 16)
screws(bm, facing((-.0262, -.045, AXIS), (-1, 0, 0)), ((-.09, .016), (.09, .016), (-.09, -.016), (.09, -.016)))
tube(bm, [(-.020, .060, AXIS + .026), (-.034, -.02, AXIS + .034), (-.032, -.13, AXIS + .020), (-.024, -.172, AXIS + .016)], .0036, CORAL, 7, .02)
cbox(bm, T(.034, -.055, AXIS + .004), (.018, .060, .050), DARK, .003)      # hopper socket on the left side
finish(bm, "Thrower_Body", gun)
bm = bmesh.new()
cbox(bm, T(.068, -.055, AXIS + .020), (.050, .054, .074), MUST, .006)      # tin of bolts, open slot shows the charge
box(bm, T(.0935, -.055, AXIS + .020), (.002, .012, .054), CYAN)
cbox(bm, T(.068, -.055, AXIS + .060), (.054, .058, .010), METAL, .003)
hopper = finish(bm, "Thrower_Hopper", gun, (.068, -.055, AXIS + .020))
marker("Grip_Main", gun, (0, 0, 0), size=.05)
marker("Grip_Off", gun, (0, -.160, AXIS - .070), size=.05)
marker("Muzzle", gun, (0, -.445, AXIS), size=.05)
marker("Holster", gun, (0, .05, AXIS + .02), (0, 0, -1), (0, -1, 0), .05)
collider("Collision_BoltThrower", gun, ((-.034, -.445, -.068), (.096, .222, .148)))

# ---------------------------------------------------------------- science: three old instruments bolted to one handle
reader = new_root("SalvageReader")
bm = bmesh.new()
wrap(bm, -.055, .040, .0150)
cbox(bm, T(0, 0, -.064), (.034, .036, .016), METAL, .004)
bar(bm, (0, 0, .036), (0, 0, .075), .020, METAL)
cbox(bm, T(0, -.030, .082), (.128, .150, .010), METAL, .003)         # the plate everything is bolted to
cbox(bm, T(.034, -.030, .108), (.056, .104, .046), PALE, .008)       # 1: hull thickness gauge with the main screen
SC = facing((.034, .0235, .110), (0, 1, .35))
cbox(bm, SC, (.050, .038, .008), DARK, .003)
box(bm, SC @ T(0, .003, .0045), (.040, .024, .002), CYAN)
for k in range(3):
    lathe(bm, SC @ T(-.014 + k * .014, -.0145, .004), [(0, .0035), (.003, .003)], [(CORAL, MUST, WARM)[k]], 8)
lathe(bm, FWD @ T(-.034, .112, -.030), [(0, .018), (.004, .022), (.070, .022), (.076, .027), (.105, .027), (.105, .021), (.094, .019)],
      [DARK, CORAL, METAL, METAL, DARK, CYAN], 20)                   # 2: spectrum lamp, a thick barrel
cbox(bm, T(.036, -.092, .104), (.034, .022, .030), MUST, .005)       # 3: field sniffer with three prongs
for x in (-.009, 0, .009):
    bar(bm, (.036 + x, -.100, .104), (.036 + x, -.128 - (.008 if x == 0 else 0), .104), .003, METAL)
tube(bm, [(-.034, .032, .112), (-.034, .046, .112), (.004, .046, .100), (.010, .020, .096)], .0030, CORAL, 7, .015)
tube(bm, [(.056, -.092, .110), (.070, -.086, .110), (.070, -.020, .106), (.060, -.010, .106)], .0026, MUST, 7, .012)
screws(bm, facing((0, 0, .0872), (0, 0, 1)), ((-.058, .036), (.0, .036), (-.058, -.096), (.012, -.096)))
lathe(bm, facing((-.072, .010, .090), (-1, 0, 0)), [(-.010, .010), (.006, .010)], [DARK], 12)      # antenna hinge
for k in range(5):                                                   # cooling fins, a strap ring and tuning wheels
    lathe(bm, FWD @ T(-.034, .112, .004 + k * .008), [(0, .0225), (.0025, .0245), (.005, .0225)], [METAL, METAL], 14)
for x in (.020, .034, .048):
    lathe(bm, facing((x, -.055, .131), (0, 0, 1)), [(0, .0065), (.006, .0055), (.007, .002)], [DARK, MUST], 10)
tube(bm, [(-.012, .016, -.072), (-.012, .034, -.080), (.012, .034, -.080), (.012, .016, -.072)], .0028, METAL, 6, .008)
finish(bm, "Reader_Body", reader)
bm = bmesh.new()
bar(bm, (-.084, .012, .090), (-.084, -.094, .090), .006, METAL)
for y, L in ((-.030, .030), (-.056, .024), (-.080, .017)):
    bar(bm, (-.084, y, .090 - L / 2), (-.084, y, .090 + L / 2), .0035, METAL)
lathe(bm, T(-.084, -.096, .083), [(0, .003), (.004, .006), (.010, .006), (.014, .003)], [CYAN], 10)
aerial = finish(bm, "Reader_Antenna", reader, (-.084, .010, .090))
marker("Grip_Main", reader, (0, 0, 0), size=.05)
marker("Grip_Off", reader, (.066, -.02, .10), size=.05)
marker("Sensor", reader, (0, -.138, .108), size=.05)
marker("Holster", reader, (0, -.03, .076), (0, 0, -1), (0, -1, 0), .05)
collider("Collision_SalvageReader", reader, ((-.090, -.138, -.073), (.074, .050, .142)))

h = V(cell.location)
clip(cell, "Cell_Eject", "location", [(1, h), (10, h + V((0, .020, 0))), (30, h + V((0, .030, -.085)))])
h = V(hopper.location)
clip(hopper, "Hopper_Release", "location", [(1, h), (8, h + V((.014, 0, 0))), (28, h + V((.075, 0, .020)))])
clip(aerial, "Antenna_Open", "rotation_euler", [(1, (0, 0, 0)), (30, (math.radians(-100), 0, 0))])
for name, rt in (("shock_baton", baton), ("bolt_thrower", gun), ("salvage_reader", reader)):
    unwrap(rt)
    export(name, rt)
    tally(name, rt)

# ---------------------------------------------------------------- pictures
play("Antenna_Open")
scene.frame_set(30)
cam = studio(scene, .15, False)
floor = bpy.data.objects["StudioFloor"]
arm = crew()
person = [arm, *arm.children_recursive]
for rt, loc, turn in ((baton, (-.40, -.24, 0), 6), (gun, (-.02, .16, 0), 78), (reader, (.44, -.14, 0), 205)):       # laid on their sides on the floor
    rt.location, rt.rotation_euler = loc, (0, math.radians(90), math.radians(turn))
    bpy.context.view_layer.update()
    rt.location.z = -min((o.matrix_world @ v.co).z for o in rt.children_recursive if o.type == "MESH" and not is_data(o) for v in o.data.vertices)
for o in person:
    o.hide_render = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "equipment.blend"))
if wanted("19_equipment"):
    look(cam, (.06, -1.15, 1.45), (.02, .0, .03), 47)
    render("19_equipment")


def carry(rt, side):
    """Puts a tool in the palm, along the hand."""
    bpy.context.view_layer.update()
    rt.matrix_world = bpy.data.objects[f"Hand_{side}"].matrix_world.normalized()


if wanted("20_equipment_held"):
    for o in person:
        o.hide_render = o.type != "MESH"
    keep = [o for rt in (baton, gun, reader) for o in rt.children_recursive if o.type == "MESH" and not is_data(o)]
    mirror = lambda items: [((a[0], -a[1], -a[2]), d) for a, d in items]
    ready = {**stand(0, 6), "upper_arm_L": [(Y, 34), (X, -10)], "forearm_L": [(TWIST, 0), (ELBOW, 78)], "upper_arm_R": mirror([(Y, 26)]), "forearm_R": mirror([(ELBOW, 62)]),
             "fingers_L": [(Y, 88)], "fingertips_L": [(Y, 92)], "fingers_R": [(Y, -88)], "fingertips_R": [(Y, -92)]}
    aim = {**stand(0, 0), "upper_arm_R": mirror([(Y, 30), (X, 2)]), "forearm_R": mirror([(ELBOW, 90)]), "upper_arm_L": [(Y, 30), (X, -48)], "forearm_L": [(TWIST, 20), (ELBOW, 46), (Z, -34)],
           "fingers_L": [(Y, 74)], "fingertips_L": [(Y, 80)], "fingers_R": [(Y, -88)], "fingertips_R": [(Y, -92)], "chest": [(Z, -12)], "head": [(Z, 10)]}
    scene.render.resolution_x, scene.render.resolution_y = 900, 1200
    for name, turns, tools, frm in (("20_equipment_held", ready, ((baton, "R"), (reader, "L")), (.9, -3.75, 1.0)), ("20b_thrower_held", aim, ((gun, "R"),), (-3.3, -1.9, 1.0))):
        pose(arm, turns)
        for o in keep:
            o.hide_render = True
        for rt, side in tools:
            carry(rt, side)
            for o in rt.children_recursive:
                o.hide_render = o not in keep
        if tools[0][0] is gun:                                       # bring the free hand onto the front grip
            grip, palm, steps = bpy.data.objects["Grip_Off"], bpy.data.objects["Hand_L"], {"a": 30.0, "b": -48.0, "c": 0.0, "e": 46.0, "s": 0.0}
            grip = next(o for o in gun.children_recursive if o.name.startswith("Grip_Off"))

            def miss(v):
                pose(arm, {**turns, "upper_arm_L": [(Y, v["a"]), (X, v["b"]), (Z, v["c"])], "forearm_L": [(TWIST, 20), (ELBOW, v["e"])], "shoulder_L": [(Z, v["s"])]})
                bpy.context.view_layer.update()
                return (palm.matrix_world.translation - grip.matrix_world.translation).length
            best, size = miss(steps), 16.0
            while size > .4:
                for k in steps:
                    for s in (size, -size):
                        trial = {**steps, k: min(max(steps[k] + s, 0), 140) if k == "e" else min(max(steps[k] + s, -24), 24) if k == "s" else steps[k] + s}
                        if miss(trial) < best - 1e-5:
                            best, steps = miss(trial), trial
                            break
                else:
                    size /= 2
                    continue
            print("CHECK free hand to front grip", round(miss(steps), 3), "m", steps)
        look(cam, frm, (0, -.04, .745), 77)
        render(name)
        if os.environ.get("SHOTS") and wanted("grip"):
            look(cam, (frm[0] * .4, -1.4, 1.15), (0, -.2, .86), 80)
            render("grip" + name[:3])
