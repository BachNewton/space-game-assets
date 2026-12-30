"""Builds the engine room and the medical bay of the Standing Order, each a separate walkable scene like the bridge.

Run:  python ../tools/run_blender.py build_interiors.py --room engine|medical [--draft] [--only 63_engine_core]

Writes standing_order_engine_room.glb and renders/62, 63, or standing_order_medical_bay.glb and renders/64, 65.
Metres, origin on the floor at the centre, forward -Y. crew-profile.md says where each room sits in the hull.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ CAPTURE GATE")[0])
UV = 3.0
ROOM = sys.argv[sys.argv.index("--room") + 1]
bridge = open(os.path.join(HERE, "build_bridge.py")).read()                      # the same desk and seat as on the bridge
exec("b = Build()                                    # seat position" + bridge.split("b = Build()                                    # seat position")[1].split("\nn = 0\n")[0])


def extra(name, color, metallic=0.0, rough=.6, glow=0.0, alpha=1.0):
    m = material(name, color, metallic, rough, glow)
    if alpha < 1:
        m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def wall(b, axis, at, facing, us, vs, mats, holes=()):
    """Plated wall in the plane axis = at, seen from the `facing` side. holes: (u0, u1, v0, v1) left open."""
    n = unit(axis) * facing
    pt = lambda u, v: Vector((at, u, v)) if axis == 0 else Vector((u, at, v)) if axis == 1 else Vector((u, v, at))
    us = sorted({*us, *(h[k] for h in holes for k in (0, 1))})
    vs = sorted({*vs, *(h[k] for h in holes for k in (2, 3))})
    for i, (u0, u1) in enumerate(zip(us, us[1:])):
        for j, (v0, v1) in enumerate(zip(vs, vs[1:])):
            u, v = (u0 + u1) / 2, (v0 + v1) / 2
            if any(h[0] < u < h[1] and h[2] < v < h[3] for h in holes):
                continue
            b.patch([pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)], n, mats[j % len(mats)], seam=.02)


def square_ring(b, c, r0, r1, h, mat, chamfer=0.0):
    """Flat square frame round a vertical axis, r0 to r1 out from the centre."""
    x, y, z = c
    for t in (-1, 1):
        b.box((x - r1, y + t * r0, z), (x + r1, y + t * r1, z + h), mat, chamfer=chamfer)
        b.box((x + t * r0, y - r0, z), (x + t * r1, y + r0, z + h), mat, chamfer=chamfer)


def fence(b, pts, z, h=1.05, mat=OCHRE):
    """Railing with posts, two rails and a kick plate; also adds its collision."""
    for a, c in zip(pts, pts[1:]):
        a, c = Vector((*a, z)), Vector((*c, z))
        n = max(1, round((c - a).length / 1.4))
        for k in range(n + 1):
            p = a.lerp(c, k / n)
            b.beam(p, p + Vector((0, 0, h)), .045, .045, STEEL)
        b.beam(a + Vector((0, 0, h)), c + Vector((0, 0, h)), .055, .055, mat)
        b.beam(a + Vector((0, 0, h * .52)), c + Vector((0, 0, h * .52)), .03, .03, STEEL)
        b.beam(a + Vector((0, 0, .06)), c + Vector((0, 0, .06)), .02, .12, OLIVE)
        fence.n += 1
        lo, hi = Vector(map(min, a, c)), Vector(map(max, a, c))
        helper_box(f"Collision_Rail_{fence.n:02d}", (lo.x - .04, lo.y - .04, z), (hi.x + .04, hi.y + .04, z + h), root)


fence.n = 0


def doorway(b, k, x, y, s, w=.75, h=2.3):
    """Framed sliding door in a wall across Y at y; s is the side the room lies on. A short lit lobby waits behind."""
    back = y - s * 1.7
    for t in (-1, 1):
        b.poly([Vector((x + t * w, y, 0)), Vector((x + t * w, back, 0)), Vector((x + t * w, back, h)), Vector((x + t * w, y, h))], Vector((-t, 0, 0)), ARMOR)
        b.box((x + t * w, y - s * .02, 0), (x + t * (w + .14), y + s * .10, h + .14), OCHRE, chamfer=.02)
    for z, n, m in ((0, 1, OLIVE), (h, -1, WORN)):
        b.poly([Vector((x - w, y, z)), Vector((x + w, y, z)), Vector((x + w, back, z)), Vector((x - w, back, z))], Vector((0, 0, n)), m)
    b.poly([Vector((x - w, back, 0)), Vector((x + w, back, 0)), Vector((x + w, back, h)), Vector((x - w, back, h))], Vector((0, s, 0)), PALE)
    b.box((x - w, y - s * .02, h), (x + w, y + s * .10, h + .14), OCHRE, chamfer=.02)
    b.box((x - .3, y + s * .10, h + .04), (x + .3, y + s * .12, h + .10), LAMP)
    b.box((x - .4, back + s * .04, h - .3), (x + .4, back, h - .18), CABIN)
    d = Build()
    d.box((x - w + .005, y - s * .05, .01), (x + w - .005, y - s * .13, h - .01), PALE)
    for z in (.35, 1.9):
        d.box((x - w + .06, y - s * .03, z), (x + w - .06, y - s * .06, z + .10), STEEL)
    d.box((x - .25, y - s * .03, 1.40), (x + .25, y - s * .06, 1.72), GLASS)
    d.box((x + .30, y - s * .02, 1.05), (x + .52, y - s * .06, 1.18), OCHRE)
    ob = d.done(f"Door_{k:02d}", root, (x, y - s * .09, h / 2), UV)
    helper_box(f"Collision_Door_{k:02d}", (x - w, y - s * .13, 0), (x + w, y - s * .05, h), ob)
    one_shot(ob, f"Door_{k:02d}_Open", "location", 0, 1.46, 31)
    empty(f"Entry_{k:02d}", root, (x, y, 0), .5, 180 if s > 0 else 0)
    return ob


hb = lambda n, a, c, parent=None: helper_box("Collision_" + n, a, c, parent or root)


def interact(k, p, turn=0):
    empty(f"Interact_{k:02d}", root, p, .3, turn)


def station(k, x, y, turn):
    """One desk and seat; turn 0 faces the bow."""
    for name, me in (("Desk", desk), ("SeatFrame", seat)):
        place(f"{name}_{k:02d}", me, root, (x, y, 0)).rotation_euler = (0, 0, math.radians(turn))
    empty(f"Seat_{k:02d}", root, (x, y, 0), .5, turn)
    R = Matrix.Rotation(math.radians(turn), 3, "Z")
    at = lambda *p: Vector((x, y, 0)) + R @ Vector(p)
    helper_hull(f"Collision_Desk_{k:02d}", [at(s * .9, a, z) for s in (-1, 1) for a, z in ((-1.02, 0), (-.40, 0), (-.25, .70), (-1.02, 1.02))], root)
    helper_hull(f"Collision_Seat_{k:02d}", [at(p, q, z) for p in (-.25, .25) for q in (-.22, .30) for z in (0, .95)], root)


def walks(tag, paths):
    """Moves a person-sized box along each path through what you see and through the collision."""
    bpy.context.view_layer.update()
    box = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    shut = [o for o in root.children_recursive if o.name.startswith(("Door_", "Collision_Door", "CustodyGate", "Collision_CustodyGate", "IsolationDoor", "Collision_IsolationDoor"))]
    for kind, obs in (("seen", [o for o in visible(root.children_recursive) if o not in shut]),
                      ("collision", [o for o in root.children_recursive if o.name.startswith("Collision_") and o not in shut])):
        t = tree(obs)
        for name, path in paths.items():
            bad = []
            for a, c in zip(path, path[1:]):
                a, c = Vector(a), Vector(c)
                n = max(2, int((c - a).length / .2))
                for k in range(n + 1):
                    p = a.lerp(c, k / n)
                    lift = .42 if abs(a.z - c.z) > .1 else .04                    # feet clear the step they are climbing
                    pts = [p + Vector((x, y, z)) for x in (-.25, .25) for y in (-.25, .25) for z in (lift, 1.92)]
                    if t.overlap(BVHTree.FromPolygons(pts, box)):
                        bad.append(tuple(round(v, 1) for v in p))
            print("WALK", tag, name, kind, "clear" if not bad else f"BLOCKED at {bad[:4]}")


def bring(path, clip, at, turn=0, frame=None, face=None):
    """Places an exported character in a picture, holding one frame of a movement clip. face: morph targets; talkers speak."""
    have, acts = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, path))
    new = [o for o in bpy.data.objects if o not in have]
    rig = next(o for o in new if o.type == "ARMATURE")
    act = next(a for a in bpy.data.actions if a not in acts and a.name.split(".")[0] == clip)
    for t in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(t)
    if frame:
        for fc in act.fcurves:
            v = fc.evaluate(frame)
            fc.keyframe_points.clear()
            fc.keyframe_points.insert(1, v)
    rig.animation_data.action = act
    rig.animation_data.action_slot = act.slots[0]
    for o in new:
        keys = o.data.shape_keys if o.type == "MESH" else None
        if keys:
            if keys.animation_data:
                keys.animation_data.action = None
                for t in keys.animation_data.nla_tracks:
                    t.mute = True
            shapes = face or ({"viseme_E": .6} if clip == "Talk" else {})
            for k in keys.key_blocks[1:]:
                k.value = shapes.get(k.name, 0)
    rig.location, rig.rotation_mode, rig.rotation_euler = at, "XYZ", (0, 0, math.radians(turn))
    for o in new:
        if o.name.startswith(("Icosphere", "Collision_")):
            o.hide_render = True
    return rig


def lamp(loc, energy, size, color=(1, .97, .86), aim=(0, 0, -1)):
    o = light("Room light", "AREA", energy, color, loc=loc, size=size)
    o.rotation_euler = Vector(aim).to_track_quat("-Z", "Y").to_euler()


def clips_of(ob, name, path, index, samples):
    key(ob, path, index, samples)
    bake(ob, name)


want = lambda n: ONLY is None or n in ONLY


def summary(name):
    obs = visible(root.children_recursive)
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    print("BUILD", name, "triangles", triangles(obs), "size", [[round(f(p[i] for p in pts), 1) for f in (min, max)] for i in range(3)])


# ================================================================ ENGINE ROOM
def engine_room():
    W, YF, YB, TOP, L1, L2 = 11.0, -7.0, 7.0, 12.0, 4.0, 8.0
    CX, CY, HOLE, LOW, HIGH = 0.0, 1.0, 3.15, -7.0, 19.0                         # core, its shaft, and the shaft's ends
    doors = ((1, 6.6), (2, -6.6))
    zs = (0, 1.2, 2.6, L1, 5.2, 6.6, L2, 9.4, 10.7, TOP)
    b = Build()
    holes = ((-HOLE, HOLE, CY - HOLE, CY + HOLE),)
    grid = split(-W, W, 1.6)
    wall(b, 2, 0, 1, grid, split(YF, YB, 1.6), (OLIVE,), holes)
    wall(b, 2, TOP, -1, split(-W, W, 2.4), split(YF, YB, 2.4), (WORN,), holes)
    tones = (OLIVE, ARMOR, ARMOR, WORN, ARMOR, ARMOR, WORN, ARMOR, ARMOR)
    wall(b, 1, YF, 1, grid, zs, tones, [(x - .75, x + .75, 0, 2.3) for _, x in doors])
    wall(b, 1, YB, -1, grid, zs, tones)
    for s in (-1, 1):
        wall(b, 0, s * W, -s, split(YF, YB, 1.6), zs, tones)
        for lo, hi in ((LOW, 0), (TOP, HIGH)):                                    # shaft up to one field spine and down to the other
            steps = split(lo, hi, 2.4)
            wall(b, 0, s * HOLE, -s, split(CY - HOLE, CY + HOLE, 2.1), steps, (WORN, SHADOW))
            wall(b, 1, CY + s * HOLE, -s, split(-HOLE, HOLE, 2.1), steps, (WORN, SHADOW))
    for z, n in ((LOW, 1), (HIGH, -1)):
        b.poly([Vector((x, CY + y, z)) for x, y in ((-HOLE, -HOLE), (HOLE, -HOLE), (HOLE, HOLE), (-HOLE, HOLE))], Vector((0, 0, n)), SHADOW)
    square_ring(b, (CX, CY, -.02), HOLE - .02, HOLE + .22, .10, OCHRE)
    square_ring(b, (CX, CY, TOP - .10), HOLE - .02, HOLE + .30, .12, STEEL)
    for k, x in doors:
        doorway(b, k, x, YF, 1)
    b.done("Engine_Shell", root, uv_size=UV)

    # portal frames in strict rhythm, as on the bridge
    b = Build()
    for y in (-6.7, -2.4, 2.4, 6.7):
        for s in (-1, 1):
            b.hull([Vector((s * W, y + d, z)) for d, z in ((-.22, 0), (.22, 0), (.22, TOP), (-.22, TOP))],
                   [Vector((s * (W - (.30 if z < 1 else .75)), y + d * .7, z)) for d, z in ((-.22, 0), (.22, 0), (.22, TOP), (-.22, TOP))], Vector((s * (W - .2), y, TOP / 2)), STEEL)
        for x0, x1 in (((-W + .6, -HOLE - .3), (HOLE + .3, W - .6)) if abs(y - CY) < HOLE + .3 else ((-W + .6, W - .6),)):
            b.box((x0, y - .18, TOP - .45), (x1, y + .18, TOP), STEEL, chamfer=.05)
    for x in (-8.9, -5.4, 5.4, 8.9):
        b.box((x - .14, -6.2, TOP - .60), (x + .14, 6.2, TOP - .46), OLIVE, chamfer=.03)
        for k in range(6):
            b.box((x - .10, -5.9 + k * 2.0, TOP - .63), (x + .10, -4.3 + k * 2.0, TOP - .58), CABIN)
    for z in (L1, L2):                         # strip lights under each gallery
        for s in (-1, 1):
            for k in range(5):
                b.box((s * 9.5 - .08, -6.3 + k * 2.6, z - .24), (s * 9.5 + .08, -4.9 + k * 2.6, z - .19), CABIN)
        for k in range(5):
            b.box((-6.6 + k * 2.8, -6.0, z - .24), (-5.0 + k * 2.8, -5.86, z - .19), CABIN)
    b.done("Engine_Frames", root, uv_size=UV)

    # ---------------------------------------------------------------- the core: a square lattice of field cells round one column of light
    b = Build()
    P, RISE, ROWS_ = 2.15, 2.0, 13
    for t in (-1, 1):
        for s in (-1, 1):
            b.box((t * (P - .34), s * (P - .34), 0), (t * P, s * P, RISE), STEEL, chamfer=.05)
    square_ring(b, (0, 0, RISE - .16), P - .42, P - .04, .32, ARMOR, .04)
    for q in range(4):                         # two cells a side, each a nested square like the ship's field cells
        keep, b.m = b.m, Matrix.Rotation(q * math.pi / 2, 4, "Z")
        b.box((-.13, -P + .06, .16), (.13, -P + .42, RISE - .16), STEEL)
        for u in (-.96, .96):
            for r0, r1, d, m in ((.80, .66, .10, OLIVE), (.62, .52, .24, WORN)):
                for t in (-1, 1):
                    b.box((u - r0, -P + d, RISE / 2 + t * r1), (u + r0, -P + d + .10, RISE / 2 + t * r0), m)
                    b.box((u + t * r1, -P + d, RISE / 2 - r1), (u + t * r0, -P + d + .10, RISE / 2 + r1), m)
        b.m = keep
    row = b.mesh("CoreRow", uv_size=UV)
    b = Build()
    b.box((-1.42, -1.42, -.97), (1.42, 1.42, .97), LAMP)
    glow = b.mesh("CoreGlow", uv_size=UV)
    light_rows = []
    for k in range(ROWS_):
        z = LOW + k * RISE
        place(f"CoreLattice_{k + 1:02d}", row, root, (CX, CY, z))
        ob = place(f"Core_Glow_{k + 1:02d}", glow, root, (CX, CY, z + RISE / 2))
        ob.scale = (.50, .50, 1)
        light_rows.append(ob)
    collars = []
    b = Build()                                # field collars ride up and down the lattice
    square_ring(b, (0, 0, -.30), 2.46, 2.92, .60, ARMOR, .06)
    square_ring(b, (0, 0, -.06), 2.90, 2.98, .12, LAMP)
    for t in (-1, 1):
        for s in (-1, 1):
            b.box((t * 2.40, s * 2.40, -.42), (t * 3.02, s * 3.02, .42), OLIVE, chamfer=.06)
        b.box((-.5, t * 2.40, -.38), (.5, t * 3.02, .38), OCHRE, chamfer=.05)
        b.box((t * 2.40, -.5, -.38), (t * 3.02, .5, .38), OCHRE, chamfer=.05)
    collar = b.mesh("CoreCollar", uv_size=UV)
    for k, z in enumerate((1.3, 3.2, 5.9, 7.4, 10.4)):
        collars.append(place(f"CoreCollar_{k + 1:02d}", collar, root, (CX, CY, z)))
    dampers = []
    for name, z in (("Upper", TOP + .25), ("Lower", -6.85)):                      # the gate closes on the light from both ends
        b = Build()
        square_ring(b, (0, 0, 0), 2.22, 2.36, 6.6, WORN)
        for q in range(4):
            keep, b.m = b.m, Matrix.Rotation(q * math.pi / 2, 4, "Z")
            for u in (-1.65, -.55, .55, 1.65):
                b.box((u - .08, -2.42, .1), (u + .08, -2.35, 6.5), STEEL)
            for j in range(6):
                b.box((-2.3, -2.42, .55 + j * 1.1), (2.3, -2.35, .70 + j * 1.1), STEEL)
            b.box((-2.36, -2.43, 0 if name == "Upper" else 6.4), (2.36, -2.34, .2 if name == "Upper" else 6.6), OCHRE)
            b.m = keep
        dampers.append(b.done(f"CoreDamper_{name}", root, uv_size=UV))
        dampers[-1].location = (CX, CY, z)
    warn = []
    b = Build()
    b.box((-.5, -.06, -.09), (.5, .06, .09), RED)
    bar = b.mesh("WarningLight", uv_size=UV)
    for k, (x, y, z, turn) in enumerate([(-8.12, -2, L1 - .25, 90), (8.12, -2, L1 - .25, 90), (-8.12, 3.2, L2 - .25, 90), (8.12, 3.2, L2 - .25, 90), (-4, -4.72, L1 - .12, 0), (4, -4.72, L1 - .12, 0),
                                         (-2, YB - .12, 3.4, 0), (2, YB - .12, 3.4, 0)]):
        ob = place(f"WarningLight_{k + 1:02d}", bar, root, (x, y, z))
        ob.rotation_euler = (0, 0, math.radians(turn))
        ob.scale = (.12, 1, .35)
        warn.append(ob)

    # ---------------------------------------------------------------- where heat, power and coolant go
    b = Build()
    for x in (-1.15, 1.15):                    # two power trunks aft to the drive wall
        for z in (6.8, 9.9):                  # high enough to walk under on the ring
            b.box((x - .55, CY + 2.95, z - .55), (x + .55, YB, z + .55), ARMOR, chamfer=.10)
            for y in (4.7, 5.7):
                b.box((x - .64, y, z - .64), (x + .64, y + .24, z + .64), STEEL, chamfer=.05)
            b.box((x - .30, CY + 3.6, z - .57), (x + .30, YB - .3, z - .54), LAMP)
    for i in range(7):                         # backs of the 35 sublight cells: seven columns, as seen from astern
        for j, z in enumerate((3.0, 7.65, 11.1)):
            x = (i - 3) * 2.75
            if abs(x) < 2.8 and j == 1:
                continue
            for r, d, m in ((.66, .10, STEEL), (.50, .16, OLIVE), (.30, .20, LAMP)):
                b.box((x - r, YB - d, z - r), (x + r, YB, z + r), m, chamfer=.03)
            b.beam((x, YB - .14, z + .6), (x, YB - .14, z + 1.25), .16, .16, OCHRE)
    b.box((-9.4, YB - .34, 4.55), (9.4, YB - .02, 4.95), ARMOR, chamfer=.05)
    for s in (-1, 1):                          # coolant out to the flank radiators
        for z, m in ((3.42, PALE), (2.96, OCHRE)):
            b.drum((s * (2.1 + 8.7) / 2 + s * .9, -1.42, z), (1, 0, 0), .17, .17, 9.0, m, sides=14)
            b.drum((s * 2.45, -1.42, z), (1, 0, 0), .27, .27, .4, STEEL, sides=14)
            b.drum((s * 6.2, -1.42, z), (1, 0, 0), .24, .24, .22, STEEL, sides=14)
        for z0 in (.35, 5.0, 9.0):             # radiator headers and fins on the side walls
            b.box((s * W, -1.9, z0), (s * (W - .24), 1.9, z0 + 2.3), OLIVE, chamfer=.03)
            for k in range(11):
                b.box((s * (W - .24), -1.75, z0 + .12 + k * .195), (s * (W - .34), 1.75, z0 + .19 + k * .195), STEEL)
        for y, m in ((-1.62, PALE), (-1.22, OCHRE)):
            b.drum((s * (W - .42), y, 5.6), (0, 0, 1), .13, .13, 10.6, m, sides=12)
        b.beam((s * HOLE, CY, TOP - .9), (s * (W - .2), CY, TOP - .9), .45, .30, OCHRE)
        for x in (4.6, 6.4, 8.2):
            b.box((s * x - .12, CY - .34, TOP - 1.12), (s * x + .12, CY + .34, TOP - .4), STEEL)
    b.done("Engine_Services", root, uv_size=UV)

    # ---------------------------------------------------------------- galleries, bridge to the core, stairs
    b = Build()

    def deck(x0, x1, y0, y1, z, tag):
        b.box((x0, y0, z - .16), (x1, y1, z), OLIVE)
        for k in range(int((x1 - x0) / .8)):
            b.box((x0 + .1 + k * .8, y0 + .08, z), (x0 + .7 + k * .8, y1 - .08, z + .008), WORN)
        hb(f"Deck_{tag}", (x0, y0, z - .16), (x1, y1, z))
    for lv, z in ((1, L1), (2, L2)):
        deck(-W, -8.2, YF, YB, z, f"{lv}_Starboard")
        deck(8.2, W, YF, YB, z, f"{lv}_Port")
        deck(-8.2, 8.2, YF, -4.8, z, f"{lv}_Fore")
    deck(4.6, 8.2, .2, 1.8, L1, "1_Bridge")    # crosses to the ring round the core
    for s in (-1, 1):
        deck(-4.6, 4.6, CY + s * 3.25 if s > 0 else CY - 4.6, CY + 4.6 if s > 0 else CY - 3.25, L1, f"1_Ring{'Aft' if s > 0 else 'Fore'}")
        deck(3.25 if s > 0 else -4.6, 4.6 if s > 0 else -3.25, CY - 3.25, CY + 3.25, L1, f"1_Ring{'Port' if s > 0 else 'Starboard'}")
        for y in (-3.2, 5.2):
            b.beam((s * 4.4, y + (.0 if y < 0 else 0), L1 - .1), (s * 4.4, y, 0), .22, .22, STEEL)
            hb(f"Post_{'P' if s > 0 else 'S'}{'F' if y < 0 else 'A'}", (s * 4.4 - .12, y - .12, 0), (s * 4.4 + .12, y + .12, L1 - .1))
    deck(-8.2, -6.9, -2.0, -.6, L1, "1_Landing")
    deck(6.9, 8.2, 5.4, YB, L1, "1_LandingPort")
    deck(6.9, 8.2, -2.0, -.6, L2, "2_Landing")
    for s, base in ((-1, 0), (1, L1)):         # one flight up each side
        for k in range(20):
            y = 5.4 - k * .3
            b.box((s * 6.95, y - .32, base + k * .2 + .14), (s * 8.12, y, base + k * .2 + .20), OLIVE)
            b.box((s * 6.95, y - .02, base + k * .2 + .15), (s * 8.12, y + .012, base + k * .2 + .205), OCHRE)
        for x in (6.92, 8.15):
            b.beam((s * x, 5.4, base + .05), (s * x, -.6, base + 3.97), .06, .26, STEEL)
            b.beam((s * x, 5.4, base + 1.15), (s * x, -.6, base + 5.02), .05, .05, OCHRE)
            for k in range(5):
                y = 5.3 - k * 1.45
                z = base + (5.4 - y) / 6 * 4
                b.beam((s * x, y, z), (s * x, y, z + 1.1), .04, .04, STEEL)
        helper_hull(f"Collision_Stairs_{'Starboard' if s < 0 else 'Port'}", [Vector((s * x, y, base + z)) for x in (6.9, 8.2) for y, z in ((5.4, 0), (5.4, -.1), (-.6, 4), (-.6, 3.8))], root)
    fence(b, [(-4.0, CY - 4.0), (4.0, CY - 4.0), (4.0, CY + 4.0), (-4.0, CY + 4.0), (-4.0, CY - 4.0)], 0)                     # floor rail round the shaft
    fence(b, [(-3.3, CY - 3.3), (3.3, CY - 3.3), (3.3, CY + 3.3), (-3.3, CY + 3.3), (-3.3, CY - 3.3)], L1)
    fence(b, [(4.55, 1.8), (4.55, CY + 4.55), (-4.55, CY + 4.55), (-4.55, CY - 4.55), (4.55, CY - 4.55), (4.55, .2), (8.2, .2), (8.2, -4.85), (-8.2, -4.85), (-8.2, -2.0), (-6.92, -2.0), (-6.92, -.6)], L1)
    fence(b, [(4.55, 1.8), (8.2, 1.8), (8.2, 5.4)], L1)
    fence(b, [(6.92, 5.4), (6.92, YB)], L1)
    fence(b, [(-8.2, -.6), (-8.2, YB)], L1)
    fence(b, [(8.2, -.6), (8.2, YB)], L2)
    fence(b, [(6.92, -.6), (6.92, -2.0), (8.2, -2.0), (8.2, -4.85), (-8.2, -4.85), (-8.2, YB)], L2)
    b.done("Engine_Galleries", root, uv_size=UV)

    # ---------------------------------------------------------------- control station, manual shutdown, tools and spares
    for k, x in enumerate((2.6, 0, -2.6)):
        station(k + 1, x, -5.35, 180)
        interact(k + 1, (x, -4.75, .8), 180)
    b = Build()                                # two handles, too far apart for one person: the same rule as the bridge
    X0 = 4.55
    b.box((X0, .0, 0), (X0 + .42, 2.0, 1.25), OLIVE, chamfer=.03)
    b.box((X0 + .40, .10, .15), (X0 + .45, 1.90, 1.12), WORN, chamfer=.01)
    b.box((X0, .0, 1.25), (X0 + .30, 2.0, 1.75), ARMOR, chamfer=.03)
    b.box((X0 + .29, .55, 1.34), (X0 + .32, 1.45, 1.66), SHADOW)
    for j in range(4):
        b.box((X0 + .315, .63 + j * .20, 1.40), (X0 + .33, .75 + j * .20, 1.60), LAMP if j < 3 else OCHRE)
    for y in (.28, 1.72):
        square = [(.17, .13)]
        for r0, r1 in square:
            for t in (-1, 1):
                b.box((X0 + .44, y - r0, .75 + t * r1), (X0 + .47, y + r0, .75 + t * r0), OCHRE)
                b.box((X0 + .44, y + t * r1, .75 - r1), (X0 + .47, y + t * r0, .75 + r1), OCHRE)
    b.box((X0 + .9, -.25, .002), (X0 + 1.0, 2.25, .008), OCHRE)
    b.done("ManualShutdown", root, uv_size=UV)
    hb("ManualShutdown", (X0, 0, 0), (X0 + .47, 2.0, 1.75))
    b = Build()
    b.box((0, -.05, -.05), (.10, .05, .05), STEEL)
    b.box((.08, -.035, -.24), (.14, .035, .06), OCHRE, chamfer=.01)
    b.box((.07, -.09, -.28), (.15, .09, -.21), SHADOW, chamfer=.015)
    handle = b.mesh("ShutdownHandle", uv_size=UV)
    handles = []
    for k, y in enumerate((.28, 1.72)):
        handles.append(place(f"ShutdownHandle_{k + 1:02d}", handle, root, (X0 + .45, y, .75)))
        interact(4 + k, (X0 + .75, y, .9), 90)
    b = Build()
    b.box((8.6, 6.3, .86), (10.6, 6.98, .92), PALE, chamfer=.01)                 # bench, vice, tool board
    for x in (8.65, 10.45):
        b.box((x, 6.36, 0), (x + .10, 6.95, .86), OLIVE)
    b.box((8.8, 6.4, .30), (10.4, 6.92, .36), WORN)
    b.box((9.0, 6.42, .92), (9.22, 6.72, 1.10), STEEL, chamfer=.02)
    b.box((8.6, 6.93, 1.15), (10.6, 6.99, 2.35), OLIVE, chamfer=.01)
    for k in range(9):
        x, h = 8.75 + k * .21, (.55, .40, .62, .34, .5, .46, .60, .30, .52)[k]
        b.box((x - .02, 6.88, 2.2 - h), (x + .02, 6.93, 2.2), STEEL)
        b.box((x - .035, 6.87, 2.2 - h - .09), (x + .035, 6.935, 2.2 - h + .03), (OCHRE, SHADOW, STEEL)[k % 3])
    for y0 in (2.3, 4.2):                      # spares racked by the wall
        for z in (.15, 1.05, 1.95):
            b.box((10.1, y0, z), (W - .02, y0 + 1.6, z + .05), WORN)
        for y in (y0, y0 + 1.55):
            b.box((10.1, y, 0), (10.16, y + .05, 2.5), STEEL)
            b.box((10.90, y, 0), (10.96, y + .05, 2.5), STEEL)
        for j, z in enumerate((.20, 1.10, 2.0)):
            for i in range(3):
                b.box((10.2, y0 + .10 + i * .5, z), (10.85, y0 + .48 + i * .5, z + (.55, .42, .36)[(i + j) % 3]), (ARMOR, OLIVE, OCHRE, WORN)[(i * 2 + j) % 4], chamfer=.02)
    b.box((6.0, 3.0, 0), (7.6, 4.6, .14), WORN, chamfer=.02)                     # a spare field cell on its pallet
    for r0, r1, z, m in ((.66, .54, .55, OLIVE), (.50, .40, .45, STEEL)):
        square_ring(b, (6.8, 3.8, .14), r1, r0, z, m, .02)
    b.box((6.5, 3.5, .14), (7.1, 4.1, .30), SHADOW)
    b.beam((6.8, 3.8, L1 - .4), (6.8, 3.8, 1.45), .03, .03, SHADOW)               # chain hoist on a rail
    b.box((6.65, 2.0, L1 - .35), (6.75, 5.2, L1 - .16), STEEL)
    b.box((6.62, 3.6, L1 - .75), (6.98, 4.0, L1 - .35), OCHRE, chamfer=.03)
    b.beam((6.75, 2.0, L1 - .25), (8.3, 2.0, L1 - .25), .10, .14, STEEL)
    b.beam((6.75, 5.2, L1 - .25), (8.3, 5.2, L1 - .25), .10, .14, STEEL)
    b.box((5.6, 2.6, .002), (8.4, 2.68, .008), OCHRE)
    for x in (-10.4, -9.2):                    # breathing sets and fire bottles under the starboard gallery
        b.box((x - .5, 6.3, 0), (x + .5, 6.98, 2.1), OCHRE if x < -10 else OLIVE, chamfer=.03)
        b.box((x - .06, 6.26, .95), (x + .06, 6.31, 1.2), STEEL)
    b.done("Engine_ToolsAndSpares", root, uv_size=UV)
    interact(6, (9.6, 6.0, 1.0), 180)
    hb("Bench", (8.6, 6.3, 0), (10.6, YB, 2.35))
    hb("Racks", (10.1, 2.3, 0), (W, 5.8, 2.6))
    hb("SpareCell", (6.0, 3.0, 0), (7.6, 4.6, .7))
    hb("Lockers", (-10.9, 6.3, 0), (-8.7, YB, 2.1))
    hb("Core", (-3.05, CY - 3.05, LOW), (3.05, CY + 3.05, HIGH))
    for n, a, c in (("FloorFore", (-W, YF, -.2), (W, CY - HOLE, 0)), ("FloorAft", (-W, CY + HOLE, -.2), (W, YB, 0)), ("FloorPort", (HOLE, CY - HOLE, -.2), (W, CY + HOLE, 0)),
                    ("FloorStarboard", (-W, CY - HOLE, -.2), (-HOLE, CY + HOLE, 0)), ("Ceiling", (-W, YF, TOP), (W, YB, TOP + .2)), ("WallAft", (-W, YB, 0), (W, YB + .3, TOP)),
                    ("WallPort", (W, YF, 0), (W + .3, YB, TOP)), ("WallStarboard", (-W - .3, YF, 0), (-W, YB, TOP)), ("ForeA", (-W, YF - .3, 0), (-7.35, YF, TOP)), ("ForeB", (-5.85, YF - .3, 0), (5.85, YF, TOP)),
                    ("ForeC", (7.35, YF - .3, 0), (W, YF, TOP)), ("OverDoor1", (5.85, YF - .3, 2.3), (7.35, YF, TOP)), ("OverDoor2", (-7.35, YF - .3, 2.3), (-5.85, YF, TOP))):
        hb(n, a, c)

    # ---------------------------------------------------------------- clips
    for k, ob in enumerate(light_rows):
        mid = abs(k - 6) / 6
        idle = [(t, .50 + .07 * math.sin(2 * math.pi * ((t - 1) / 120 - k / 6.5))) for t in range(1, 122, 6)]
        idle = [(t, v - idle[0][1] + .50) for t, v in idle]
        charge = [(t, .50 + .50 * ease(1 + (1 - mid) * 40, 60 + (1 - mid) * 40, t) + (.03 * math.sin(t * .9) if 60 < t < 116 else 0)) for t in range(1, 122, 4)]
        stop = [(t, .50 - .46 * ease(1 + (1 - mid) * 45, 40 + (1 - mid) * 45, t)) for t in range(1, 92, 5)]
        alarm = [(t, .50 + .22 * abs(math.sin(math.pi * (t - 1) / 20)) * (1 if k % 2 else .35) - .10 * (math.sin(math.pi * (t - 1) / 60) ** 2)) for t in range(1, 122, 4)]
        for name, data in (("Core_Idle", idle), ("Core_Charge", charge), ("Core_Shutdown", stop), ("Core_Breach_Warning", alarm)):
            for i in (0, 1):
                key(ob, "scale", i, data)
            bake(ob, name)
    goal = (4.35, 5.1, 5.9, 6.7, 7.45)
    for k, ob in enumerate(collars):
        z = ob.location.z
        clips_of(ob, "Core_Idle", "location", 2, [(t, z + .22 * math.sin(2 * math.pi * (t - 1) / 120) * (1 if k % 2 else -1)) for t in range(1, 122, 6)])
        clips_of(ob, "Core_Charge", "location", 2, [(t, z + (goal[k] - z) * ease(1, 100, t)) for t in range(1, 122, 5)])
        clips_of(ob, "Core_Shutdown", "location", 2, [(t, z + (.62 + k * .88 - z) * ease(10, 80, t)) for t in range(1, 92, 5)])
        clips_of(ob, "Core_Breach_Warning", "location", 2, [(t, z + (.09 * math.sin(t * 2.1 + k) if 1 < t < 121 else 0)) for t in range(1, 122, 2)])
    for ob, way in zip(dampers, (-1, 1)):
        z = ob.location.z
        clips_of(ob, "Core_Shutdown", "location", 2, [(t, z + way * 6.18 * ease(30, 91, t)) for t in range(1, 92, 5)])
        clips_of(ob, "Core_Breach_Warning", "location", 2, [(t, z + way * 1.6 * math.sin(math.pi * (t - 1) / 120) ** 2) for t in range(1, 122, 6)])
    for k, ob in enumerate(warn):
        clips_of(ob, "Core_Breach_Warning", "scale", 0, [(t, .12 + .88 * max(0, math.sin(2 * math.pi * ((t - 1) / 40 + (k % 2) * .5))) ** .6) for t in range(1, 122, 4)])
    for ob in handles:
        clips_of(ob, "Core_Shutdown", "rotation_euler", 0, [(t, math.radians(90) * ease(1, 18, t)) for t in range(1, 92, 6)])
    export("standing_order_engine_room.glb", root, 121)
    summary("engine room")
    walks("engine room", {
        "fore doors to control": [(6.6, -8.2, 0), (6.6, -5.6, 0), (4.6, -5.6, 0), (4.6, -3.65, 0), (-4.6, -3.65, 0), (-4.6, -5.6, 0), (-6.6, -5.6, 0), (-6.6, -8.2, 0)],
        "round the core": [(4.9, -3.6, 0), (6.0, -2.4, 0), (6.0, 2.2, 0), (5.2, 2.5, 0), (5.2, 6.0, 0), (-5.6, 6.0, 0), (-5.6, -3.6, 0)],
        "stairs to gallery 1": [(-7.5, 6.2, 0), (-7.5, 5.75, 0), (-7.5, -.6, L1), (-7.5, -1.3, L1), (-9.0, -1.3, L1), (-9.0, -5.8, L1), (9.0, -5.8, L1), (9.0, 1.0, L1), (3.95, 1.0, L1), (3.95, 4.9, L1), (-3.95, 4.9, L1), (-3.95, -2.9, L1)],
        "stairs to gallery 2": [(9.0, 1.0, L1), (9.0, 6.1, L1), (7.55, 6.1, L1), (7.55, 5.75, L1), (7.55, -.6, L2), (7.55, -1.3, L2), (9.0, -1.3, L2), (9.0, -5.8, L2), (-9.0, -5.8, L2), (-9.0, 6.0, L2)]})
    if not (want("62_engine_room") or want("63_engine_core")):
        return
    for ob in root.children_recursive:
        if is_helper(ob):
            ob.hide_render = True
    space_scene()
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .4
    for k, x in enumerate((2.6, -2.6)):
        bring("stelk_crew.glb", "Seated", (x, -5.35, 0), 180, 30 + 40 * k)
    bring("stelk_crew.glb", "Talk", (5.9, .30, 0), -90, 40)
    bring("stelk_crew.glb", "Idle", (5.9, 1.75, 0), -90, 60)
    bring("stelk_crew.glb", "Idle", (-3.9, -2.9, L1), 160, 20)
    bring("stelk_crew.glb", "Walk", (-9.4, 1.5, L1), 10, 6)
    bring("stelk_crew.glb", "Idle", (9.3, -3.4, L2), -60, 90)
    bring("stelk_crew.glb", "Talk", (-6.0, -4.0, 0), 130, 70)
    for x in (-8, -4.8, 4.8, 8):
        for y in (-4.6, 0, 4.6):
            lamp((x, y, TOP - .8), 190, 1.4)
    for x in (-9.5, 0, 9.5):
        for z in (L1, L2):
            lamp((x, -5.9, z - .3), 60, 1.6)
    for s in (-1, 1):
        for z in (L1, L2):
            lamp((s * 9.5, 3, z - .3), 70, 1.8)
        for z in (2, 6, 10):
            for x, y in ((s * 3.6, CY), (0, CY + s * 3.6)):
                light("Core light", "POINT", 420, SODIUM, loc=(x, y, z), shadow_soft_size=1.2)
    if want("62_engine_room"):
        play(31, "Core_Idle")
        look((9.9, -6.5, 2.3), (-1.4, 1.2, 4.3), 16)
        render("62_engine_room", suns=False)
    if want("63_engine_core"):
        for o in bpy.data.objects:
            if o.name.startswith("Core light"):
                o.data.energy = 330
        play(112, "Core_Charge")
        look((-6.4, -6.3, 5.75), (.3, 1.2, 6.5), 20)
        render("63_engine_core", suns=False)


# ================================================================ MEDICAL BAY
def medical_bay():
    PLASTER, FLOOR = extra("Clinic wall", (.50, .52, .46), 0, .62), extra("Clinic floor", (.235, .265, .205), 0, .55)
    LINEN, SAGE = extra("Linen", (.66, .66, .58), 0, .9), extra("Sage blanket", (.17, .30, .24), 0, .92)
    SKY, PANE_ = extra("Daylight panel", (.80, .92, .86), 0, .5, 1.5), extra("Clinic glass", (.55, .68, .62), 0, .06, 0, .16)
    LEAF = extra("Leaf", (.10, .22, .07), 0, .7)
    W, YF, YB, TOP = 10.0, -10.0, 10.0, 3.4
    WARD, IN, ISO = -2.0, 3.0, 3.0             # where the wards begin, their inner wall, the front of the isolation room
    doors = ((1, 5.4), (2, -5.4))
    zs = (0, .95, 2.35, TOP)
    b = Build()
    wall(b, 2, 0, 1, split(-W, W, 2), split(YF, YB, 2), (FLOOR,))
    wall(b, 2, TOP, -1, split(-W, W, 2.5), split(YF, YB, 2.5), (PLASTER,))
    tone = (SAGE, PLASTER, PLASTER)
    wall(b, 1, YF, 1, split(-W, W, 2), zs, tone, [(x - .75, x + .75, 0, 2.3) for _, x in doors])
    wall(b, 1, YB, -1, split(-W, W, 2), zs, tone)
    for s in (-1, 1):
        wall(b, 0, s * W, -s, split(YF, YB, 2), zs, tone)
        wall(b, 0, s * IN, s, split(ISO, YB, 1.75), zs, tone)                    # the isolation room's side walls, both faces
        wall(b, 0, s * (IN - .16), -s, split(ISO, YB, 1.75), zs, (PLASTER,))
        b.box((s * (IN - .16), ISO - .08, 0), (s * IN, ISO + .02, TOP), STEEL)
        wall(b, 1, ISO - .08, -1, sorted((s * .95, s * IN)), (0, .95, 2.35, TOP), tone, [(*sorted((s * 1.25, s * 2.7)), .95, 2.35)])
        wall(b, 1, ISO + .08, 1, sorted((s * .95, s * (IN - .16))), (0, .95, 2.35, TOP), (PLASTER,), [(*sorted((s * 1.25, s * 2.7)), .95, 2.35)])
        for x in (1.25, 2.7):
            b.box((s * x - .03, ISO - .10, .92), (s * x + .03, ISO + .10, 2.38), STEEL)
        for z in (.92, 2.35):
            b.box((s * 1.25, ISO - .10, z), (s * 2.7, ISO + .10, z + .04), STEEL)
        b.box((s * .70, ISO - .14, 0), (s * .95, ISO + .14, TOP), OCHRE, chamfer=.02)
    b.box((-.70, ISO - .14, 2.3), (.70, ISO + .14, TOP), OCHRE, chamfer=.02)
    b.box((-.3, ISO - .16, 2.62), (.3, ISO - .13, 2.72), LAMP)
    for k, x in doors:
        doorway(b, k, x, YF, 1)
    for x in (-8, -5, -1.7, 1.7, 5, 8):        # broad soft panels instead of hard strips
        for y in (-8, -5, 0, 3.6, 7.2):
            if abs(x) < 3 and y > 3:
                continue
            b.box((x - .75, y - .75, TOP - .05), (x + .75, y + .75, TOP + .01), LINEN)
            b.box((x - .65, y - .65, TOP - .06), (x + .65, y + .65, TOP - .045), SKY)
    b.done("Medical_Shell", root, uv_size=UV)
    b = Build()
    for s in (-1, 1):
        b.poly([Vector((s * 1.25, ISO, .95)), Vector((s * 2.7, ISO, .95)), Vector((s * 2.7, ISO, 2.35)), Vector((s * 1.25, ISO, 2.35))], Vector((0, -1, 0)), PANE_)
    b.poly([Vector((-IN, WARD, .5)), Vector((-W, WARD, .5)), Vector((-W, WARD, 2.5)), Vector((-IN, WARD, 2.5))], Vector((0, -1, 0)), PANE_)
    for y0, y1 in ((WARD, .1), (1.9, ISO)):
        b.poly([Vector((-IN, y0, .5)), Vector((-IN, y1, .5)), Vector((-IN, y1, 2.5)), Vector((-IN, y0, 2.5))], Vector((1, 0, 0)), PANE_)
    b.done("Medical_Glass", root, uv_size=UV)

    # ---------------------------------------------------------------- one bed, used fourteen times: the same for staff and for the held
    b = Build()                                # head against a wall at y 0, feet toward +Y
    b.box((-.46, .10, .30), (.46, 2.12, .40), ARMOR, chamfer=.02)
    for y in (.35, 1.80):
        b.box((-.30, y, .04), (.30, y + .12, .30), OLIVE, chamfer=.01)
    b.box((-.42, .22, 0), (.42, 2.05, .05), OLIVE, chamfer=.01)
    b.box((-.44, .12, .40), (.44, 2.10, .55), LINEN, chamfer=.04)
    b.box((-.30, .18, .55), (.30, .55, .65), LINEN, chamfer=.04)
    b.box((-.465, .95, .42), (.465, 2.125, .575), SAGE, chamfer=.04)
    b.box((-.465, .82, .545), (.465, .98, .585), LINEN, chamfer=.015)
    for s in (-1, 1):
        b.beam((s * .49, .75, .66), (s * .49, 1.45, .66), .03, .03, STEEL)
        for y in (.80, 1.40):
            b.beam((s * .49, y, .36), (s * .49, y, .66), .025, .025, STEEL)
    b.box((-.95, 0, .95), (.95, .06, 1.45), OLIVE, chamfer=.015)                  # monitor, reading lamp, name card, call button
    b.box((-.80, .055, 1.05), (-.15, .075, 1.36), SHADOW, chamfer=.005)
    for k in range(4):
        b.box((-.74, .074, 1.10 + k * .06), (-.74 + (.40, .28, .46, .20)[k], .080, 1.13 + k * .06), LAMP)
    b.box((.10, .055, 1.12), (.40, .07, 1.32), LINEN)
    b.box((.52, .055, 1.16), (.62, .08, 1.26), OCHRE, chamfer=.01)
    b.box((-.85, 0, 1.62), (.85, .05, 2.45), STEEL, chamfer=.015)                 # daylight panel, cut into the ship's square grid
    for i in range(4):
        for j in range(2):
            b.box((-.79 + i * .405, .045, 1.68 + j * .38), (-.435 + i * .405, .056, 2.02 + j * .38), SKY)
    b.box((.60, .08, 0), (.98, .46, .55), PALE, chamfer=.02)                      # bedside drawer: one each, as in the cabins
    b.box((.63, .455, .30), (.95, .475, .50), LINEN, chamfer=.005)
    bed = b.mesh("Bed", uv_size=UV)
    b = Build()                                # a friend's chair
    b.box((-.25, -.24, .42), (.25, .24, .47), SAGE, chamfer=.02)
    b.box((-.25, .20, .50), (.25, .26, .95), SAGE, chamfer=.02)
    for x in (-.22, .19):
        for y in (-.21, .20):
            b.box((x, y, 0), (x + .03, y + .03, .90 if y > 0 else .42), STEEL)
    chair = b.mesh("Chair", uv_size=UV)
    n = 0
    for s, tag in ((1, "Staff"), (-1, "Held")):
        spots = [(s * W, y, s * 90) for y in (-.6, 2.1, 4.8, 7.5)] + [(s * IN, y, -s * 90) for y in (4.3, 6.4, 8.5)]
        for x, y, turn in spots:
            n += 1
            R = Matrix.Rotation(math.radians(turn), 3, "Z")
            at = lambda *p: Vector((x, y, 0)) + R @ Vector(p)
            place(f"Bed_{n:02d}_{tag}", bed, root, (x, y, 0)).rotation_euler = (0, 0, math.radians(turn))
            c = place(f"Chair_{n:02d}", chair, root, at(.86, 1.05, 0))
            c.rotation_euler = (0, 0, math.radians(turn - 90))
            helper_hull(f"Collision_Bed_{n:02d}", [at(p, q, z) for p in (-.5, .5) for q in (0, 2.13) for z in (0, .65)], root)
            helper_hull(f"Collision_Chair_{n:02d}", [at(.86 + p, 1.05 + q, z) for p in (-.27, .27) for q in (-.27, .27) for z in (0, .95)], root)
            empty(f"Bed_{n:02d}_Lie", root, at(0, .1, .56), .3, turn)

    # ---------------------------------------------------------------- treatment bed and square scanner, serving both wards
    b = Build()
    TY = -5.6
    b.box((-.35, TY - .8, 0), (.35, TY + .8, .60), OLIVE, chamfer=.05)
    b.box((-.48, TY - 1.15, .60), (.48, TY + 1.15, .70), ARMOR, chamfer=.03)
    b.box((-.44, TY - 1.12, .70), (.44, TY + 1.12, .82), LINEN, chamfer=.04)
    b.box((-.26, TY + .72, .82), (.26, TY + 1.06, .89), LINEN, chamfer=.03)
    for s in (-1, 1):                          # rails the scanner runs on
        b.box((s * .98 - .07, TY - 1.5, 0), (s * .98 + .07, TY + 1.5, .09), STEEL, chamfer=.01)
        b.box((s * .98 - .02, TY - 1.45, .09), (s * .98 + .02, TY + 1.45, .11), LAMP)
    b.box((-1.7, TY - 2.0, .001), (1.7, TY + 2.0, .006), LINEN)
    b.done("TreatmentBed", root, uv_size=UV)
    empty("TreatmentBed_Lie", root, (0, TY + 1.05, .84), .3, 180)
    hb("TreatmentBed", (-.48, TY - 1.15, 0), (.48, TY + 1.15, .85))
    b = Build()
    for r0, r1, d, m in ((1.12, .92, .15, PALE), (.95, .88, .19, OLIVE), (.885, .865, .05, LAMP)):
        for t in (-1, 1):
            b.box((-r0, -d, 1.12 + t * r1), (r0, d, 1.12 + t * r0), m, chamfer=.02 if m != LAMP else 0)
            b.box((t * r1, -d, 1.12 - r1), (t * r0, d, 1.12 + r1), m, chamfer=.02 if m != LAMP else 0)
    b.box((-.35, -.17, 2.24), (.35, .17, 2.40), OLIVE, chamfer=.03)
    scan = b.done("Scanner", root, uv_size=UV)
    scan.location = (0, TY + 1.32, .02)
    b = Build()                                # its display: a square panel on an arm
    b.beam((1.75, TY + 1.1, 0), (1.75, TY + 1.1, 1.25), .08, .08, STEEL)
    b.box((1.45, TY + 1.0, 0), (2.05, TY + 1.3, .06), OLIVE, chamfer=.02)
    keep, b.m = b.m, Matrix.Translation((1.75, TY + 1.05, 1.35)) @ Matrix.Rotation(math.radians(-60), 4, "Z") @ Matrix.Rotation(math.radians(-20), 4, "X")
    b.box((-.38, -.03, -.24), (.38, .03, .28), OLIVE, chamfer=.02)
    b.box((-.34, -.04, -.20), (.34, -.025, .24), SHADOW)
    for k in range(5):
        b.box((-.30, -.045, -.15 + k * .07), (-.30 + (.20, .34, .16, .28, .24)[k], -.035, -.12 + k * .07), LAMP)
    b.box((.10, -.045, -.15), (.30, -.035, .19), SKY)
    b.m = keep
    b.done("ScannerDisplay", root, uv_size=UV)
    hb("ScannerDisplay", (1.45, TY + .85, 0), (2.05, TY + 1.35, 1.6))
    interact(1, (1.5, TY + .5, 1.3), 90)

    # ---------------------------------------------------------------- medic's station, facing the treatment bed with a ward on each side
    for k, x in enumerate((.95, -.95)):
        station(k + 1, x, .55, 0)
        interact(2 + k, (x, .1, .8))

    # ---------------------------------------------------------------- the line between the wards
    b = Build()
    for x in split(-W, -IN, 1.4):              # custody screen: the ship's square lattice, in glass and pale steel
        b.box((x - .04, WARD - .04, 0), (x + .04, WARD + .04, 2.56), PALE)
    for z in (0, .46, 1.48, 2.5):
        b.box((-W, WARD - .035, z), (-IN, WARD + .035, z + .06), PALE)
    b.box((-W, WARD - .02, .06), (-IN, WARD + .02, .46), PLASTER)
    for y0, y1 in ((WARD, .1), (1.9, ISO - .08)):
        for y in split(y0, y1, 1.1):
            b.box((-IN - .04, y - .04, 0), (-IN + .04, y + .04, 2.56), PALE)
        for z in (0, .46, 1.48, 2.5):
            b.box((-IN - .035, y0, z), (-IN + .035, y1, z + .06), PALE)
        b.box((-IN - .02, y0, .06), (-IN + .02, y1, .46), PLASTER)
    b.box((-IN - .06, .02, 2.5), (-IN + .06, 1.98, 2.72), OCHRE, chamfer=.02)
    b.box((IN - .06, .02, 2.5), (IN + .06, 1.98, 2.72), SAGE, chamfer=.02)        # the staff side has the same portal and no gate
    for y in (.02, 1.90):
        b.box((IN - .05, y, 0), (IN + .05, y + .08, 2.5), PALE)
    b.box((IN + .02, WARD - .15, 0), (W - 3.2, WARD + .15, .62), PALE, chamfer=.03)
    for k in range(11):                        # planter on the staff side
        x, h = IN + .25 + k * .33, (.42, .30, .50, .36)[k % 4]
        for a in (-.10, .0, .10):
            b.hull([Vector((x + a - .03, WARD - .02, .60)), Vector((x + a + .03, WARD - .02, .60)), Vector((x + a + .03, WARD + .02, .60)), Vector((x + a - .03, WARD + .02, .60))],
                   [Vector((x + a * 2.2 - .008, WARD - .008, .60 + h)), Vector((x + a * 2.2 + .008, WARD - .008, .60 + h)), Vector((x + a * 2.2 + .008, WARD + .008, .60 + h)), Vector((x + a * 2.2 - .008, WARD + .008, .60 + h))],
                   Vector((x + a * 1.6, WARD, .7)), LEAF)
    b.box((-2.72, -1.57, 0), (-2.36, -1.05, 1.02), OLIVE, chamfer=.03)              # custody record: two signatures open the gate
    b.box((-2.74, -1.61, 1.02), (-2.30, -1.01, 1.07), PALE, chamfer=.01)
    for y in (-1.45, -1.19):
        b.box((-2.60, y - .08, 1.07), (-2.42, y + .08, 1.085), LAMP)
    b.box((-2.96, -.30, 1.05), (-2.90, -.06, 1.35), OCHRE, chamfer=.01)           # and the handle any medic may pull without them
    b.box((-2.90, -.24, 1.10), (-2.84, -.12, 1.30), SHADOW)
    b.beam((-2.80, -.18, 1.28), (-2.80, -.18, 1.12), .035, .05, OCHRE)
    b.box((-2.88, -.20, 1.17), (-2.79, -.16, 1.23), STEEL)
    b.done("WardLine", root, uv_size=UV)
    hb("CustodyScreen_Fore", (-W, WARD - .05, 0), (-IN, WARD + .05, 2.6))
    hb("CustodyScreen_A", (-IN - .05, WARD, 0), (-IN + .05, .1, 2.6))
    hb("CustodyScreen_B", (-IN - .05, 1.9, 0), (-IN + .05, ISO, 2.6))
    hb("CustodyRecord", (-2.74, -1.61, 0), (-2.30, -1.01, 1.08))
    hb("Planter", (IN + .02, WARD - .15, 0), (W - 3.2, WARD + .15, 1.0))
    interact(4, (-2.0, -1.31, 1.1), -90)
    interact(5, (-2.6, -.18, 1.2), -90)
    d = Build()
    d.box((-.03, -.88, .02), (.03, .88, .46), PLASTER)
    for y in (-.86, -.29, .29, .86):
        d.box((-.035, y - .03, .02), (.035, y + .03, 2.48), PALE)
    for z in (.44, 1.44, 2.42):
        d.box((-.035, -.88, z), (.035, .88, z + .06), PALE)
    d.box((-.06, -.86, 1.0), (.06, -.72, 1.25), OCHRE, chamfer=.01)
    gate = d.done("CustodyGate", root, uv_size=UV)
    gate.location = (-IN - .13, 1.0, 0)
    helper_box("Collision_CustodyGate", (-.04, -.88, 0), (.04, .88, 2.5), None).parent = gate
    clips_of(gate, "CustodyGate_Open", "location", 1, [(t, 1.0 - 1.80 * ease(1, 31, t)) for t in range(1, 32, 2)])

    # ---------------------------------------------------------------- isolation and surgery
    d = Build()
    d.box((-.72, -.04, .01), (.72, .04, 2.29), PALE)
    d.box((-.45, -.055, 1.15), (.45, .055, 1.95), STEEL, chamfer=.01)
    d.box((-.38, -.06, 1.22), (.38, .06, 1.88), GLASS)
    d.box((.50, -.07, .95), (.62, .07, 1.15), OCHRE, chamfer=.01)
    iso = d.done("IsolationDoor", root, uv_size=UV)
    iso.location = (0, ISO + .22, 0)
    helper_box("Collision_IsolationDoor", (-.72, -.05, 0), (.72, .05, 2.3), None).parent = iso
    one_shot(iso, "Isolation_Open", "location", 0, 1.50, 31)
    b = Build()
    b.box((-.30, 5.9, 0), (.30, 7.3, .62), OLIVE, chamfer=.05)
    b.box((-.46, 5.5, .62), (.46, 7.7, .72), ARMOR, chamfer=.03)
    b.box((-.42, 5.53, .72), (.42, 7.67, .84), LINEN, chamfer=.04)
    b.beam((0, 6.6, TOP), (0, 6.6, 2.55), .10, .10, STEEL)
    b.box((-.62, 5.98, 2.40), (.62, 7.22, 2.56), PALE, chamfer=.03)
    for i in range(3):
        for j in range(3):
            b.box((-.54 + i * .38, 6.06 + j * .38, 2.385), (-.22 + i * .38, 6.38 + j * .38, 2.402), SKY)
    for s in (-1, 1):                          # sink, sterile store, gas and suction columns
        b.box((s * 2.24, 8.2, 0), (s * 2.84, 9.9, .92), PALE, chamfer=.02)
        b.box((s * 2.44, 8.2, 1.5), (s * 2.84, 9.9, 2.5), PALE, chamfer=.02)
        for y in (8.3, 8.86, 9.42):
            b.box((s * 2.42, y, 1.58), (s * 2.45, y + .46, 2.42), PANE_)
            b.box((s * 2.22, y, .12), (s * 2.25, y + .46, .82), PLASTER, chamfer=.005)
        b.box((s * .95, 7.95, 0), (s * 1.25, 8.25, 1.5), OLIVE, chamfer=.03)
        b.box((s * .98, 7.93, 1.0), (s * 1.22, 7.96, 1.4), SHADOW)
        b.box((s * 1.02, 7.925, 1.1), (s * 1.18, 7.94, 1.2), LAMP)
    b.box((2.34, 8.7, .91), (2.74, 9.3, .93), STEEL)
    b.beam((2.70, 9.0, .92), (2.70, 9.0, 1.20), .03, .03, STEEL)
    b.beam((2.71, 9.0, 1.20), (2.50, 9.0, 1.20), .03, .03, STEEL)
    b.done("Isolation_Fittings", root, uv_size=UV)
    hb("IsolationBed", (-.46, 5.5, 0), (.46, 7.7, .84))
    for s, t in ((1, "Port"), (-1, "Starboard")):
        hb(f"IsolationStore_{t}", (s * 2.24, 8.2, 0), (s * 2.84, 9.9, 2.5))
        hb(f"IsolationGas_{t}", (s * .95, 7.93, 0), (s * 1.25, 8.25, 1.5))
        hb(f"IsolationWall_{t}", (s * (IN - .16), ISO, 0), (s * IN, YB, TOP))
        hb(f"IsolationFront_{t}", (s * .70, ISO - .14, 0), (s * IN, ISO + .14, TOP))
    interact(6, (0, ISO - .4, 1.2), 180)
    interact(7, (.7, 6.6, 1.0), 90)

    # ---------------------------------------------------------------- a bed for visitors of other shapes, supplies, somewhere to wait
    b = Build()
    b.box((7.0, -8.6, 0), (9.4, -5.0, .18), OLIVE, chamfer=.04)
    for i in range(2):                         # eight cushions that rise, sink or part to suit the patient
        for j in range(4):
            z = .40 + (.10 if j == 3 else 0) + (.05 if (i + j) % 2 else 0)
            b.box((7.15 + i * 1.06, -8.45 + j * .84, .18), (8.12 + i * 1.06, -7.68 + j * .84, z), SAGE if j % 2 else LINEN, chamfer=.06)
    b.hull([Vector((6.3, y, z)) for y, z in ((-7.6, .01), (-6.0, .01), (-6.0, .0), (-7.6, .0))], [Vector((7.0, y, z)) for y, z in ((-7.6, .18), (-6.0, .18), (-6.0, .0), (-7.6, .0))], Vector((6.8, -6.8, .05)), ARMOR)
    b.beam((9.7, -6.8, 0), (9.7, -6.8, 2.5), .10, .10, STEEL)
    b.beam((9.7, -6.8, 2.45), (8.3, -6.8, 2.45), .07, .07, STEEL)
    b.box((7.9, -7.2, 2.36), (8.7, -6.4, 2.46), PALE, chamfer=.02)
    b.box((8.0, -7.1, 2.35), (8.6, -6.5, 2.365), SKY)
    b.box((9.92, -8.0, 1.0), (W, -5.6, 1.5), OLIVE, chamfer=.015)
    for k in range(5):
        b.box((9.90, -7.9, 1.08 + k * .07), (9.925, -7.9 + (1.2, .8, 1.5, .6, 1.0)[k], 1.11 + k * .07), LAMP)
    for x in (-2.55, -1.55, -.55, .45, 1.45):  # supplies along the fore wall, between the doors
        b.box((x, YF, 0), (x + .95, YF + .5, .95), PALE, chamfer=.02)
        b.box((x + .04, YF + .49, .10), (x + .91, YF + .51, .88), PLASTER, chamfer=.005)
        b.box((x, YF, 1.45), (x + .95, YF + .36, 2.45), PALE, chamfer=.02)
        b.box((x + .05, YF + .345, 1.52), (x + .90, YF + .37, 2.38), PANE_)
        for j in range(2):
            for i in range(4):
                b.box((x + .10 + i * .2, YF + .366, 1.56 + j * .42), (x + .24 + i * .2, YF + .40, 1.80 + j * .42), (LINEN, SAGE, OCHRE, STEEL)[(i + j) % 4])
    b.box((-W, -8.9, .38), (-W + .55, -3.4, .46), SAGE, chamfer=.03)              # waiting bench and a low table by the custody door
    b.box((-W, -8.9, .46), (-W + .12, -3.4, .95), SAGE, chamfer=.03)
    for y in (-8.7, -6.2, -3.7):
        b.box((-W + .05, y, 0), (-W + .50, y + .08, .38), STEEL)
    b.box((-8.7, -6.7, .34), (-8.1, -5.6, .40), PALE, chamfer=.01)
    b.box((-8.5, -6.3, 0), (-8.3, -6.0, .34), OLIVE)
    b.box((-9.7, -9.75, 0), (-9.1, -9.15, .5), PALE, chamfer=.03)
    for k in range(9):
        a = k * 2.4
        q, e = Vector((-9.4 + .08 * math.cos(a), -9.45 + .08 * math.sin(a), .5)), Vector((-9.4 + .32 * math.cos(a), -9.45 + .32 * math.sin(a), 1.0 + .06 * k))
        b.beam(q, q.lerp(e, .6) + Vector((0, 0, .1)), .07, .012, LEAF)
        b.beam(q.lerp(e, .6) + Vector((0, 0, .1)), e, .05, .012, LEAF)
    b.done("Medical_Fittings", root, uv_size=UV)
    interact(8, (8.2, -9.0, .8))
    interact(9, (0, -9.2, 1.0), 180)
    hb("VisitorBed", (7.0, -8.6, 0), (9.4, -5.0, .5))
    hb("Supplies", (-2.55, YF, 0), (2.40, YF + .51, 2.45))
    hb("Bench", (-W, -8.9, 0), (-W + .55, -3.4, .95))
    hb("Table", (-8.7, -6.7, 0), (-8.1, -5.6, .40))
    hb("Planter_Corner", (-9.7, -9.75, 0), (-9.1, -9.15, 1.2))
    for n_, a, c in (("Floor", (-W, YF, -.2), (W, YB, 0)), ("Ceiling", (-W, YF, TOP), (W, YB, TOP + .2)), ("WallAft", (-W, YB, 0), (W, YB + .3, TOP)), ("WallPort", (W, YF, 0), (W + .3, YB, TOP)),
                     ("WallStarboard", (-W - .3, YF, 0), (-W, YB, TOP)), ("ForeA", (-W, YF - .3, 0), (-6.15, YF, TOP)), ("ForeB", (-4.65, YF - .3, 0), (4.65, YF, TOP)), ("ForeC", (6.15, YF - .3, 0), (W, YF, TOP)),
                     ("OverDoor1", (4.65, YF - .3, 2.3), (6.15, YF, TOP)), ("OverDoor2", (-6.15, YF - .3, 2.3), (-4.65, YF, TOP))):
        hb(n_, a, c)

    clips_of(scan, "Scanner_Sweep", "location", 1, [(t, TY + 1.32 - 2.64 * (.5 - .5 * math.cos(2 * math.pi * (t - 1) / 120))) for t in range(1, 122, 4)])
    export("standing_order_medical_bay.glb", root, 121)
    summary("medical bay")
    walks("medical bay", {
        "staff door to staff ward": [(5.4, -11.2, 0), (5.4, -3.2, 0), (2.5, -3.2, 0), (2.5, 1.0, 0), (6.4, 1.0, 0), (6.4, 9.2, 0)],
        "custody door to held ward": [(-5.4, -11.2, 0), (-5.4, -3.2, 0), (-2.0, -3.2, 0), (-2.0, -.8, 0), (-2.35, -.6, 0), (-2.35, 1.0, 0), (-6.4, 1.0, 0), (-6.4, 9.2, 0)],
        "round the treatment bed": [(-5.4, -8.6, 0), (5.4, -8.6, 0), (5.4, -3.2, 0), (-5.4, -3.2, 0), (-5.4, -8.6, 0)],
        "isolation": [(2.1, 1.9, 0), (0, 1.9, 0), (0, 4.4, 0), (1.5, 4.4, 0), (1.5, 7.0, 0)]})
    if not (want("64_medical_bay") or want("65_medical_bed")):
        return
    for ob in root.children_recursive:
        if is_helper(ob):
            ob.hide_render = True
    space_scene()
    nt = scene.world.node_tree                 # light thrown back by pale walls
    back = nt.nodes["Background"]
    nt.links.remove(back.inputs["Color"].links[0])
    back.inputs["Color"].default_value, back.inputs["Strength"].default_value = (.80, .84, .76, 1), .55
    bring("stelk_crew.glb", "Seated", (-.95, .55, 0), 0, 30)
    bring("stelk_crew.glb", "Talk", (1.35, TY + .1, 0), -90, 40)                  # medic at the treatment bed
    patient = bring("stelk_crew.glb", "Idle", (0, TY - .90, .955), 0, 20, {"blink": 1})          # at rest on the bed, head on the pillow
    patient.rotation_euler = (-math.pi / 2, 0, 0)
    bring("stelk_crew.glb", "Idle", (-1.75, -1.45, 0), -90, 40)
    bring("stelk_crew.glb", "Talk", (6.9, 3.3, 0), 100, 60)
    for x in (-8, -5, -1.7, 1.7, 5, 8):
        for y in (-8, -5, 0, 3.6, 7.2):
            if not (abs(x) < 3 and y > 3):
                lamp((x, y, TOP - .12), 95, 1.3, (.97, 1, .93))
    lamp((0, 6.6, 2.3), 110, 1.1, (.97, 1, .95))
    if want("64_medical_bay"):
        play(41, "Scanner_Sweep")
        look((1.7, -9.35, 3.05), (-.35, 1.4, .55), 17)
        render("64_medical_bay", suns=False)
    if want("65_medical_bed"):
        play(46, "Scanner_Sweep")
        look((3.1, -8.5, 1.85), (-.35, TY + .5, .95), 27)
        render("65_medical_bed", suns=False)


if ROOM == "engine":
    root = empty("StandingOrderEngineRoom", size=2)
    engine_room()
else:
    root = empty("StandingOrderMedicalBay", size=2)
    medical_bay()
print("ALL DONE")
