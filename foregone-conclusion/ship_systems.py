"""Second half of build_ship.py, run inside it: bay, doors, marked points, collision, clips, export and pictures."""
# ================================================================ drop bay
bm = bmesh.new()
for i in range(6):                                                             # deck plates that grip
    for j in range(5):
        plate(bm, frame((BX0 + 1.7 + i * 3.22, -6.05 + j * 3.02, BZ0), Z, Y), 0, 0, 3.14, 2.94, .05, SLATE if (i + j) % 2 else GRAPH, .03, base=-.02)
deck = lambda x, y, w, h, m: plate(bm, frame((x, y, BZ0 + .05), Z, Y), 0, 0, w, h, .012, m, .002, base=0)
deck(5.2, 0, 15.0, .16, PALE)                                                  # the line a pilot follows in
for q in (-4.6, 4.6):
    deck(4.6, q, 13.0, .12, PALE)
for a in range(16):
    t = 2 * math.pi * a / 16
    m = frame((4.2 + 3.4 * math.cos(t), 3.4 * math.sin(t), BZ0 + .05), Z, Vector((math.cos(t), math.sin(t), 0)))
    plate(bm, m, 0, 0, .95, .12, .014, PALE, .002, base=0)
for x in range(-3, 13, 3):
    for q in (-5.1, 5.1):
        turned(bm, frame((x, q, BZ0 + .05), Z, Y), [(.14, 0), (.14, .03), (.08, .05)], CORE, 10)
for q in (-1, 1):                                                              # ranks: twelve standing racks down each side, where the assault waits
    wl = frame((0, q * BY, BZ0), -q * Y, Z)
    ux = lambda x: (wl.inverted() @ Vector((x, q * BY, BZ0))).x
    plate(bm, wl, ux(2.0), 4.3, 14.6, .30, .55, SLATE, .08, base=0)
    plate(bm, wl, ux(2.0), 4.12, 14.2, .07, .50, CORE, .01, base=.1)
    plate(bm, wl, ux(2.0), 5.75, 15.6, 1.9, .10, GRAPH, .05, base=0)
    for i in range(12):
        x = -3.9 + i * 1.08
        plate(bm, wl, ux(x), 1.35, .62, 1.9, .20, VIOLET, .08, base=0)
        plate(bm, wl, ux(x), 2.55, .46, .34, .24, GRAPH, .06, base=0)
        plate(bm, wl, ux(x) + .54, 2.1, .10, 4.1, .34, SLATE, .03, base=0)
        block(bm, (x - .30, x + .30), (q * (BY - .75), q * (BY - .15)), (BZ0 + .05, BZ0 + .11), STEEL, .02)
        rod(bm, (x - .30, q * (BY - .52), BZ0 + 2.55), (x + .30, q * (BY - .52), BZ0 + 2.55), .035, PALE, 8)
        for d in (-.30, .30):
            rod(bm, (x + d, q * (BY - .52), BZ0 + 2.55), (x + d, q * (BY - .05), BZ0 + 2.75), .03, STEEL, 6)
bw = frame((BX0, 0, BZ0), X, Z)                                                # back wall: door, control room above, stores below
plate(bm, bw, 0, 3.6, 15, 7.2, .06, GRAPH, .02, base=0)
for u in (-3.4,):
    plate(bm, bw, u, 1.25, 2.0, 2.7, .22, SLATE, .1, base=0)
    plate(bm, bw, u, 1.17, 1.3, 2.2, .28, VIOLET, .06, base=0)
    plate(bm, bw, u, 1.65, .34, .30, .32, WINDOW, .03, base=0)
    plate(bm, bw, u + .9, 1.2, .16, .30, .30, CORE, .03, base=0)
block(bm, (BX0, BX0 + 1.5), (-.6, 6.4), (BZ0 + 3.7, BZ0 + 4.1), SLATE, .1)      # control room gallery
block(bm, (BX0, BX0 + 1.5), (-.6, 6.4), (BZ0 + 6.2, BZ0 + 6.6), SLATE, .1)
for y in (-.5, 1.8, 4.1, 6.3):
    block(bm, (BX0, BX0 + 1.4), (y - .12, y + .12), (BZ0 + 4, BZ0 + 6.3), SLATE, .04)
block(bm, (BX0, BX0 + .1), (-.5, 6.3), (BZ0 + 4, BZ0 + 6.3), WINDOW, 0)
for y in (.65, 2.95, 5.2):
    block(bm, (BX0 + 1.12, BX0 + 1.20), (y - 1.05, y + 1.05), (BZ0 + 4.05, BZ0 + 6.25), GLASS, 0)
    block(bm, (BX0 + .75, BX0 + 1.0), (y - .6, y + .6), (BZ0 + 4.1, BZ0 + 5.0), GRAPH, .05)
    plate(bm, frame((BX0 + .85, y, BZ0 + 5.0), Z, Y), 0, 0, .18, 1.0, .03, CORE, .01, base=0)
for i in range(8):                                                             # ladder up to it
    rod(bm, (BX0 + .35, -1.3, BZ0 + .4 + i * .42), (BX0 + .35, -.8, BZ0 + .4 + i * .42), .03, STEEL, 6)
for d in (-1.3, -.8):
    rod(bm, (BX0 + .35, d, BZ0), (BX0 + .35, d, BZ0 + 4.0), .035, PALE, 6)
for y, z, w in ((1.0, .6, 1.1), (2.3, .6, 1.1), (3.6, .6, 1.1), (1.65, 1.75, 1.1), (2.95, 1.75, 1.1), (5.3, .75, 1.4)):       # sealed issue crates
    block(bm, (BX0 + .15, BX0 + 1.35), (y - w / 2, y + w / 2), (BZ0 + z - .54, BZ0 + z + .54), VIOLET if w > 1.2 else SLATE, .08)
    seal(bm, frame((BX0 + 1.35, y, BZ0 + z), X, Z), 0, 0, .42)
for q in (-2.6, 2.6):                                                          # overhead hoist on two rails
    block(bm, (BX0 + .4, BX1 - 1.2), (q - .16, q + .16), (BZ1 - .42, BZ1), SLATE, .04)
block(bm, (-3.6, -2.7), (-3.0, 3.0), (BZ1 - .85, BZ1 - .42), GRAPH, .08)
block(bm, (-3.65, -2.65), (-.7, .7), (BZ1 - 1.25, BZ1 - .8), VIOLET, .08)
rod(bm, (-3.15, 0, BZ1 - 1.2), (-3.15, 0, BZ1 - 2.0), .04, STEEL, 6)
turned(bm, frame((-3.15, 0, BZ1 - 2.0), -Z, Y), [(.12, 0), (.22, .1), (.22, .25), (.1, .32)], STEEL, 10)
for x in (-1.0, 3.2, 7.4, 11.2):
    for q in (-4.6, 0, 4.6):
        plate(bm, frame((x, q, BZ1), -Z, Y), 0, 0, 2.4, .34, .12, SLATE, .04, base=0)
        plate(bm, frame((x, q, BZ1), -Z, Y), 0, 0, 2.2, .20, .14, WINDOW, .02, base=0)
finish(bm, "BayRoom", root)
bm = bmesh.new()                                                               # emitter frame round the mouth, and guide lights
for s_, y in ((1, BY), (-1, -BY)):
    block(bm, (hw - .5, hw + .42), (y - .02 * s_, y + .75 * s_), (BZ0 - .55, BZ1 + .55), SLATE, .10)
    block(bm, (hw - .3, hw - .1), (y - .06 * s_, y), (BZ0 + .1, BZ1 - .1), CORE, 0)
for z, d in ((BZ1, 1), (BZ0, -1)):
    block(bm, (hw - .5, hw + .42), (-BY - .7, BY + .7), (z, z + .55 * d), SLATE, .10)
    if d > 0:
        block(bm, (hw - .3, hw - .1), (-BY, BY), (z - .06, z), CORE, 0)
for y in (-BY - .4, BY + .4):
    for z in (-9, -7.2, -5.4, -3.6):
        plate(bm, frame((hw + .42, y, z), X, Z), 0, 0, .28, .5, .06, CORE, .02, base=0)
for y in (-9.5, 9.5):                                                          # tractor emitters: ribbed dishes either side of the bay
    m = frame((hw + .05, y, -6.2), X, Z)
    turned(bm, m, [(.95, -.3), (.95, .22), (.80, .42), (.62, .42), (.38, .12)], [SLATE, STEEL, STEEL, SOOT], 20, caps=(GRAPH, SOOT))
    for q in (.18, .30):
        turned(bm, m, [(.60 if q > .2 else .50, q), (.60 if q > .2 else .50, q + .04)], GLOW, 20)
    marks["Tractor"].append((m @ Vector((0, 0, .45)), Vector((1, -.32 if y > 0 else .32, 0)).normalized()))
finish(bm, "BayFrame", root)
fx = hw - .2
bay_field("BayField_01", [Vector((fx, y, z)) for y, z in ((-BY, BZ0 + .06), (BY, BZ0 + .06), (BY, BZ1), (-BY, BZ1))], root, FIELD)
bm = bmesh.new()                                                               # bay door: drops outward on its sill to make a landing tongue
m = frame((hw + .44, 0, 0), X, Z)
H_ = BZ1 - BZ0 + .30
plate(bm, m, 0, (BZ0 + BZ1) / 2, 2 * BY + .5, H_, .34, GRAPH, .12, base=0)
for u in (-5.6, -1.9, 1.9, 5.6):
    plate(bm, m, u, (BZ0 + BZ1) / 2, 3.3, H_ - .7, .48, SLATE if abs(u) > 3 else VIOLET, .10, base=0)
seal(bm, frame((hw + .92, 0, -5.9), X, Z), 0, 0, 2.2)
mi = frame((hw + .44, 0, 0), -X, Z)
plate(bm, mi, 0, (BZ0 + BZ1) / 2, .16, H_ - .8, .02, PALE, .003, base=0)
for u in (-4.6, 4.6):
    for i in range(6):
        plate(bm, mi, u, BZ0 + .8 + i * 1.15, .16, .5, .03, CORE, .01, base=0)
door = pivoted(bm, "BayDoor_01", (hw + .5, 0, BZ0 - .18))
bm = bmesh.new()
for y in (-6.4, -2.2, 2.2, 6.4):
    rod(bm, (hw + .45, y - .6, BZ0 - .18), (hw + .45, y + .6, BZ0 - .18), .20, STEEL, 10)
finish(bm, "BayDoorHinges", root)

# ================================================================ airlock doors
lockdoors = []
for i, s in enumerate((1, -1)):
    nn = f"{i + 1:02d}"
    x = keel(AIRLOCK_Y)[0]
    sf = side(s, AIRLOCK_Y, AIRLOCK_Z + 1.1)
    bm = bmesh.new()
    plate(bm, sf, 0, 1.30, 2.0, .34, .34, SLATE, .08, base=-.2)
    plate(bm, sf, 0, -1.28, 2.0, .30, .55, SLATE, .08, base=-.2)
    for q in (-.86, .86):
        plate(bm, sf, q, 0, .40, 2.5, .34, SLATE, .08, base=-.2)
        plate(bm, sf, q, 0, .10, 1.9, .38, CORE, .02, base=0)
        rail(bm, sf, q * 1.42, 0, 1.6, True)
    plate(bm, sf, .0, -1.30, 1.5, .10, .60, PALE, .01, base=0)
    finish(bm, f"AirlockFrame_{nn}", root)
    bm = bmesh.new()
    df = sf @ Matrix.Translation((0, 0, -.30))
    plate(bm, df, 0, 0, 1.36, 2.26, .14, GRAPH, .05, base=-.02)
    plate(bm, df, 0, .45, .40, .40, .20, WINDOW, .04, base=0)
    plate(bm, df, 0, -.45, .80, .70, .18, VIOLET, .05, base=0)
    plate(bm, df, -.46, 0, .10, .55, .24, PALE, .02, base=0)
    lockdoors.append(pivoted(bm, f"AirlockDoor_{nn}", df.translation))
    bm = bmesh.new()
    block(bm, (-1.9, 1.9), (-1.2, 1.5), (-.86, -.78), SOOT, 0)
    bm.transform(sf)
    finish(bm, f"AirlockPlug_{nn}", root)
    n = sf.to_3x3() @ Z
    empty(f"Airlock_{nn}", 1, root, sf @ Vector((0, -1.1, 0)), n.to_track_quat("-Y", "Z").to_euler())
marks["Grab"] += [(side(s, AIRLOCK_Y + d, AIRLOCK_Z + 1.1, .3).translation, Vector((s, 0, 0))) for s in (1, -1) for d in (-1.22, 1.22)]

# ================================================================ marked points
for k in ("Main", "FTL", "Muzzle", "Launcher", "Tractor", "Grab"):
    nozzle_empties(k, marks[k], root, 1.5)
nozzle_empties("RCS", marks["RCS"], root, .8)
nozzle_empties("Port", [(side(s, PORT_Y, PORT_Z, .55 + COLLAR).translation, side(s, PORT_Y, PORT_Z).to_3x3() @ Z) for s in (1, -1)], root)
nozzle_empties("Escape", [(side(s, y, z, .5).translation, side(s, y, z).to_3x3() @ Z) for s, y, z in PODS], root)
CRAFT_Z = 1.95                                                                 # the craft's own origin above the deck, on its feet
dock_empties(1, (4.6, 0, BZ0 + .05 + CRAFT_Z), (32, 0, BZ0 + .05 + CRAFT_Z), (52, 0, BZ0 + .05 + CRAFT_Z), math.radians(-90), root)

# ================================================================ collision
for s, tag in SIDES:
    for i in range(6):
        u0, u1 = [.0, .10, .24, .42, .62, .82][i], [.10, .24, .42, .62, .82, 1.04][i]
        loops = []
        for u in (u0, u1):
            pts = [case(s, min(u, .9) if v < .3 else u, v, 1.3 if v < .5 else .3) for v in (0, .2, .5, .72)] + [case(s, u, .98, .2), case(s, u, .5, -2.2), case(s, u, .0, -1.2)]
            loops.append([p - CASE[s].location for p in pts])
        helper_hull(f"Collision_Case{tag}_{i + 1:02d}", loops, CASE[s])
box = helper_box
for i, (a, b) in enumerate(((-42, -24), (-24, -10.6), (10.6, 30), (30, 34.9), (39.1, 51))):
    helper_hull(f"Collision_Keel_{i + 1:02d}", [keel_loop(a, .1), keel_loop(b, .1)], root)
x_ = keel(AIRLOCK_Y)[0] - 1
box("Collision_LockCore", (-.9, .9), (34.9, 39.1), (-8, 4.2), root)
for s, tag in SIDES:
    for n_, ys_, zs_ in (("Fore", (34.9, 35.1), (-8, 4)), ("Aft", (38.9, 39.1), (-8, 4)), ("Under", (34.9, 39.1), (-8, AIRLOCK_Z - .1)), ("Over", (34.9, 39.1), (AIRLOCK_Z + 2.6, 4))):
        box(f"Collision_Lock{tag}{n_}", (s * .9, s * x_), ys_, zs_, root)
    for n_, ys_ in (("A", (34.9, AIRLOCK_Y - .66)), ("B", (AIRLOCK_Y + .66, 39.1))):
        box(f"Collision_LockSkin{tag}{n_}", (s * x_, s * (x_ + 1)), ys_, (-8, 4), root)
    helper_hull(f"Collision_Lance{tag}", [[Vector((s * LANCE[0] + r * math.cos(t), y, LANCE[1] + r * math.sin(t))) for t in [math.pi / 8 + k * math.pi / 4 for k in range(8)]] for y, r in ((-13.5, 2.8), (-41.5, 2.2))], root)
sect_box = lambda n_, xs, ys_, zs: box("Collision_Bay" + n_, xs, ys_, zs, root)
sect_box("Roof", (-hw, hw), (-10.6, 10.6), (BZ1, 8.2))
sect_box("Floor", (-hw, hw), (-10.6, 10.6), (-11.5, BZ0))
sect_box("Back", (-hw, BX0), (-10.6, 10.6), (BZ0, BZ1))
sect_box("Fore", (BX0, hw), (-10.6, -BY), (BZ0, BZ1))
sect_box("Aft", (BX0, hw), (BY, 10.6), (BZ0, BZ1))
helper_hull("Collision_Head", [head_ring(HEAD_Z[0]), head_ring(HEAD_Z[1]), P(ROOF, 5.0)], root)
helper_hull("Collision_Chin", [P(CHIN, -6.1), head_ring(HEAD_Z[0])], root)
helper_hull("Collision_Engines", [keel_loop(51), [Vector((x, 55.4, z + EZ)) for x, z in rr(7.3, 3.6, 1.2)]], root)
helper_box("Collision_BayDoor_01", (-.1, .5), (-BY, BY), (.1, 7.3), door)
for i, d in enumerate(lockdoors):
    helper_box(f"Collision_AirlockDoor_{i + 1:02d}", (-.12, .12), (-.68, .68), (-1.1, 1.1), d)
box("Trigger_01", (BX0, hw + 6), (-BY, BY), (BZ0, BZ1), root)
for i, s in enumerate((1, -1)):
    c = side(s, PORT_Y, PORT_Z, 2.2).translation
    box(f"Trigger_{i + 2:02d}", (c.x - 1.4, c.x + 1.4), (c.y - 1.4, c.y + 1.4), (c.z - 1.4, c.z + 1.4), root)

# ================================================================ clips
REST = {}
unwrap([o for o in root.children_recursive if o.type == "MESH"])
bpy.context.view_layer.update()
for o in root.children_recursive:
    REST[o] = (o.location.copy(), o.rotation_euler.copy(), o.scale.copy())
for i, c in enumerate(coils):                                                  # neighbours turn against each other
    q = 2 * math.pi * (1 if i % 2 else -1)
    key(c, "rotation_euler", [(1, (0, 0, 0)), (61, (0, q / 4, 0)), (121, (0, q / 2, 0)), (181, (0, q * .75, 0)), (241, (0, q, 0))])
    to_track(c, "Drive_Idle", "LINEAR")
for i, g in enumerate(glows):                                                  # charge runs up the seam, coil by coil
    f = 1 + i * 6
    key(g, "scale", [(1, (.86, .7, .86)), (f + 4, (.86, .7, .86)), (f + 16, (1.05, 1.25, 1.05)), (f + 24, (1, 1, 1)), (84, (1, 1, 1)), (92, (1.06, 1.5, 1.06)), (100, (1.03, 1.3, 1.03))])
    to_track(g, "FTL_Charge")
for g in burn:
    key(g, "scale", [(1, (.55, 1, .10)), (10, (1, 1, .10)), (22, (1, 1, 1.0)), (28, (1, 4, 1)), (40, (1, 2.4, 1))])
    to_track(g, "Drive_Ignite")
for o in lances:
    a = o.location.copy()
    key(o, "location", [(1, a), (5, a + Vector((0, .25, 0))), (32, a + Vector((0, -6.2, 0))), (40, a + Vector((0, -6.0, 0)))])
    to_track(o, "Weapons_Deploy")
for s, tag in SIDES:                                                           # both cases lift off the drive to shed heat
    key(CASE[s], "rotation_euler", [(1, (0, 0, 0)), (12, (0, s * math.radians(.8), 0)), (60, (0, s * math.radians(11), 0)), (70, (0, s * math.radians(10.5), 0))])
    to_track(CASE[s], "Cases_Open")
key(door, "rotation_euler", [(1, (0, 0, 0)), (8, (0, math.radians(1.5), 0)), (70, (0, math.radians(90), 0))])
to_track(door, "BayDoor_Open")
for i, (d, s) in enumerate(zip(lockdoors, (1, -1))):                           # slides aft into the wall
    a = d.location.copy()
    along = side(s, AIRLOCK_Y, 0).to_3x3() @ X * s
    key(d, "location", [(1, a), (24, a + along * 1.42)])
    to_track(d, f"Airlock_{i + 1:02d}_Open")
for o, up in shutters:                                                         # each leaf slides along its own slope
    a = o.location.copy()
    key(o, "location", [(1, a), (36, a + up)])
    to_track(o, "Shutters_Open")
objs = list(root.children_recursive)
solo(objs, REST, None, 1)
control_check(marks["RCS"] + marks["Main"], "ship")
rest_all = trees([o for o in objs if o.type == "MESH" and not is_helper(o) and not o.name.startswith("BayField")])
for k, far in (("RCS", 12), ("Muzzle", 150), ("Launcher", 150), ("Main", 60), ("Tractor", 40)):
    hits = []
    for i, (p, d) in enumerate(marks[k]):
        for n_, t in rest_all:
            h_ = t.ray_cast(p + d * .15, d, far)
            if h_[0] is not None:
                hits.append((i + 1, n_, round(h_[3], 1)))
    print("PATH CHECK", k, len(marks[k]), hits or "clear")
solo(objs, REST, "Weapons_Deploy", 99)
out_ = trees([o for o in objs if o.type == "MESH" and not is_helper(o)])
print("LANCE PATHS deployed", [(i + 1, n_) for i, (p, d) in enumerate(marks["Muzzle"]) for n_, t in out_ if t.ray_cast(p + d * (6.3 if i < 2 else .15), d, 150)[0] is not None] or "clear")
solo(objs, REST, None, 1)
vol = sum(((b - a) * (2 * keel((a + b) / 2)[0]) * (keel((a + b) / 2)[2] - keel((a + b) / 2)[1])) for a, b in zip(range(-42, 51), range(-41, 52))) * .96 + 700
print("VOLUME keel m3", round(vol), "TRIS", tri_count(root), "helpers", tri_count(root, True))
vs = [o.matrix_world @ v.co for o in objs if o.type == "MESH" and not is_helper(o) for v in o.data.vertices]
print("SIZE", [(round(min(v[i] for v in vs), 1), round(max(v[i] for v in vs), 1)) for i in range(3)])
if not QUICK:
    export(root, "foregone_conclusion.glb")

# ================================================================ pictures
D = 9999
VIEWS = (("1_hero", (95, -141, 60), (3, -8.5, -1.5), 60, "Weapons_Deploy", D), ("2_top", None, (0, 1, 0), 60, "Weapons_Deploy", D), ("3_side", (210, 3, 0), (0, 3, .5), 60, None, 1),
         ("4_rear", (68, 134, 46), (0, 4, -1), 60, "Drive_Ignite", D), ("5_below", (76, -130, -74), (2, -4, -2), 60, "Weapons_Deploy", D), ("x_front", (0, -170, 6), (0, 0, 0), 60, None, 1),
         ("x_bow", (22, -78, 12), (3, -42, 0), 50, "Shutters_Open", D), ("x_bowshut", (24, -76, 3), (3, -42, 0), 50, None, 1), ("x_seam", (16, 66, 34), (0, 22, 5), 50, "Cases_Open", D), ("x_flank", (52, 34, -8), (10, 24, -4), 50, None, 1),
         ("x_bay", (40, -14, -4), (4, 0, -6.4), 40, "BayDoor_Open", D), ("x_bayin", (12.6, -5.8, -5.0), (-5, 2, -7), 20, "BayDoor_Open", D), ("x_lock", (22, 44, -2), (10, 37, -3.4), 45, "Airlock_01_Open", D))
cam = camera_and_look()
starfield()
suns()
for x in (-2, 5, 11):
    lamp("BayLamp", "AREA", 900, (1, .78, .55), (x, 0, BZ1 - .35), -Z, size=5)
if not QUICK:
    solo(objs, REST, None, 1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "foregone_conclusion.blend"), compress=True)
for n, l, t, lens, clip_, f in VIEWS:
    if (n not in ONLY) if ONLY else (n.startswith("x_") and "--draft" not in sys.argv):
        continue
    solo(objs, REST, clip_, f)
    cam.data.lens = lens
    if l:
        aim(cam, l, t)
    else:
        cam.location, cam.rotation_euler = (0, 0, 212), (0, 0, math.radians(90))
    shoot(OUT, n)
