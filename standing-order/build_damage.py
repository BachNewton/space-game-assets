"""Builds the damaged and wrecked states of the Standing Order from the ship's own geometry.

Run:  python ../tools/run_blender.py build_damage.py [--draft] [--only 31_damaged]

Writes damage/standing_order_damaged.glb with --only 31_damaged and damage/standing_order_wreck.glb with --only 32_wreck,
and the matching render. Every opening shows what the hull is made of: decks at cabin height, pressure frames, pipes and torn plate.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_ship.py")).read().split("# ================================================================ COMPANION CRAFT")[0])
os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
MATS.append(material("Scorched armor", (.022, .020, .018), .1, .85))
SCORCH = len(MATS) - 1
MATS.append(material("Hot metal", (1, .26, .03), 0, .5, 3))
EMBER = len(MATS) - 1
Build.fine = 9.0                               # no bevels on torn structure
rng = random.Random(77)
LIT = {MATS[LAMP], MATS[CABIN], MATS[RED], MATS[GREEN]}


def rough(p, seed=0.0):
    """Smooth pseudo-noise from -1 to 1 that makes torn edges wander."""
    return (math.sin(p.x * .83 + seed) * math.cos(p.z * .71 - seed * 2) + math.sin(p.y * .59 + p.z * .43 + seed * 3) * .8 + math.sin(p.x * 1.9 - p.y * 1.7 + seed) * .5) / 2.3


def slot_of(me, mat):
    m = MATS[mat]
    for i, k in enumerate(me.materials):
        if k == m:
            return i
    me.materials.append(m)
    return len(me.materials) - 1


def innards(b, axis, at, side, u, v, depth=7.0, seed=1):
    """Exposed structure behind a torn opening. axis: 0 x, 1 y, 2 z; the opening faces along side at coordinate `at`.
    u and v are ranges on the other two axes in order; decks lie flat whenever z is one of them."""
    r = random.Random(seed)
    others = [k for k in range(3) if k != axis]
    def bx(d0, d1, u0, u1, v0, v1, m):
        lo, hi = [0] * 3, [0] * 3
        lo[axis], hi[axis] = at + side * d0, at + side * d1
        lo[others[0]], hi[others[0]] = u0, u1
        lo[others[1]], hi[others[1]] = v0, v1
        b.box(lo, hi, m)
    bx(-depth - .4, -depth, u[0], u[1], v[0], v[1], WORN)                         # inner bulkhead
    levels = split(v[0], v[1], 3.2)
    bays = split(u[0], u[1], 3.4)
    for j, w in enumerate(levels):             # decks, each length torn back by a different amount
        for u0, u1 in zip(bays, bays[1:]):
            out = r.uniform(-2.8, .7) if 0 < j < len(levels) - 1 else r.uniform(-1.4, .2)
            bx(-depth, out, u0, u1, w - .14, w + .14, r.choice((STEEL, PALE, ARMOR, OLIVE)))
            if r.random() < .55:               # bent floor beams and pipes run on past the plate
                a = [0, 0, 0]
                a[axis], a[others[0]], a[others[1]] = at + side * (out - 1.5), r.uniform(u0, u1), w - .35
                c = list(a)
                c[axis], c[others[0]], c[others[1]] = at + side * (out + r.uniform(.5, 2.4)), a[others[0]] + r.uniform(-.8, .8), a[others[1]] + r.uniform(-1.2, .4)
                t = r.choice((.16, .24, .34))
                b.beam(a, c, t, t, r.choice((STEEL, WORN, OCHRE, SCORCH)))
            if r.random() < .06:               # a few torn edges still glow
                bx(out - .1, out + .06, u0 + .9, u1 - .9, w - .15, w + .15, EMBER)
    for k, w in enumerate(bays):               # pressure frames and cabin walls
        for z0, z1 in zip(levels, levels[1:]):
            out = r.uniform(-3.6, .3)
            bx(-depth, out, w - .10, w + .10, z0, z1, (ARMOR, WORN, OLIVE)[k % 3] if r.random() < .8 else SCORCH)
            if r.random() < .16 and k:
                bx(-depth + .02, -depth + .08, w - 1.4, w - .6, z0 + 1.2, z0 + 1.7, CABIN)     # a light still on somewhere


def fade(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def soot(p, hits):
    """How much of the paint still shows: near black at a breach, fading outward over about twice its size."""
    v = 1.0
    for c, r in hits:
        d = (p - c).length / r + rough(p * .7, c.y) * .22 + rough(p * .23, c.x) * .25
        v *= .035 + .965 * fade((d - .85) / 1.75)
    return v


def paint_soot(me, value):
    """Writes soot as a vertex color, which glTF engines multiply over the base color."""
    layer = me.color_attributes.new("Soot", "BYTE_COLOR", "POINT")
    flat = np.ones((len(me.vertices), 4), np.float32)
    flat[:, :3] = np.array([value(v.co) for v in me.vertices], np.float32)[:, None]
    layer.data.foreach_set("color", flat.ravel())
    me.color_attributes.active_color = layer


for m in MATS:                                 # every material lets the soot through
    nt, bsdf = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    if bsdf.inputs["Base Color"].is_linked:
        continue
    mix, col = nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeVertexColor")
    mix.data_type, mix.blend_type, col.layer_name = "RGBA", "MULTIPLY", "Soot"
    mix.inputs[0].default_value = 1
    mix.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
    nt.links.new(col.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])


def wounded(ob, hits, dark=lambda p: False):
    """Tears open, blackens and darkens one object in place. hits: [(centre, radius)] in ship space."""
    M = ob.matrix_world.copy()
    near = [(c, r) for c, r in hits if (M @ (sum((Vector(k) for k in ob.bound_box), Vector()) / 8) - c).length < r * 2.9 + ob.dimensions.length / 2]
    lights = any(m in LIT for m in ob.data.materials)
    if not near and not lights:
        if "Soot" not in ob.data.color_attributes:
            paint_soot(ob.data, lambda p: 1)
        return
    ob.data = ob.data.copy()
    me = ob.data
    if "Soot" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Soot"])
    off = slot_of(me, SHADOW)
    bm = bmesh.new()
    bm.from_mesh(me)
    for c, r in near:
        for k in range(4):                     # fine plates at the wound for a ragged edge, coarser ones further out for the soot
            edges = []
            for e in bm.edges:
                n, d = e.calc_length(), (M @ ((e.verts[0].co + e.verts[1].co) / 2) - c).length
                if (n > max(r * .18, .6) and d < r * 1.3 + n * .5) or (n > r * .42 and d < r * 2.6 + n * .5):
                    edges.append(e)
            if edges:
                bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
        gone = [f for f in bm.faces if (M @ f.calc_center_median() - c).length / r + rough(M @ f.calc_center_median(), c.y) * .24 < 1]
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        for v in bm.verts:                     # plate edges curl outwards
            p = M @ v.co
            if v.is_boundary and (p - c).length / r + rough(p, c.y) * .24 < 1.25:
                v.co += (M.to_3x3().inverted() @ (p - c).normalized()) * rng.uniform(-.1, .45) * min(r / 8, 1)
    for f in bm.faces:
        if me.materials[f.material_index] in LIT and dark(M @ f.calc_center_median()):
            f.material_index = off
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    paint_soot(me, lambda p: soot(M @ p, near))


def furnished(b, axis_at, side, seed):
    """A whole broken end of the slab: decks across both parts of its section, cabins, pipe runs and a central trunk."""
    r = random.Random(seed)
    y = lambda d: axis_at + side * d
    for u, v in (((-25.2, 25.2), (-14.5, 14.5)), ((-20.4, 20.4), (14.5, 19.5)), ((-20.4, 20.4), (-19.5, -14.5))):
        innards(b, 1, axis_at, side, u, v, 7.5, seed)
        seed += 1
    for z in split(-14.5, 14.5, 3.2)[:-1]:
        for k in range(11):                    # cabins still furnished: bunks, lockers, desks
            x = -23 + k * 4.6 + r.uniform(-.4, .4)
            d = r.uniform(-6.6, -3.2)
            b.box((x - .9, y(d) - .5, z + .14), (x + .9, y(d) + .5, z + .62), r.choice((PALE, OLIVE, WORN)))
            if r.random() < .6:
                b.box((x + 1.1, y(d) - .4, z + .14), (x + 1.7, y(d) + .4, z + 2.1), r.choice((OLIVE, ARMOR, OCHRE)))
            if r.random() < .3:
                b.box((x - .5, y(-7.44) - .04, z + 1.5), (x + .5, y(-7.44) + .04, z + 1.95), CABIN)
        for k in range(3):                     # pipes and ducts hung under each deck, snapped at different lengths
            x, w = r.uniform(-22, 22), r.choice((.22, .34, .5))
            a, e = Vector((x, y(-7.4), z + 2.75)), Vector((x + r.uniform(-.5, .5), y(r.uniform(-1.5, 2.6)), z + 2.7 - r.uniform(0, 1.1)))
            b.beam(a, e, w, w, r.choice((STEEL, PALE, OCHRE, WORN)))
    for x, z, rad, m in ((0, 0, 1.9, STEEL), (-9.5, -4.8, .8, PALE), (9.5, -4.8, .8, PALE), (-9.5, 4.8, .8, OCHRE), (9.5, 4.8, .8, PALE)):        # the main trunk and its feeds
        reach = r.uniform(.8, 3.4)
        b.drum((x, y(-7.4), z), (0, side, 0), rad, rad, 7.4 + reach, m, sides=16)
        b.drum((x, y(reach + .02), z), (0, side, 0), rad * .82, rad * .82, .06, SHADOW, sides=16)
        for d in (-5, -2.4, .2):
            b.drum((x, y(d), z), (0, side, 0), rad * 1.14, rad * 1.14, .35, WORN, sides=16)
    for k in range(26):                        # cables trailing out of the break
        x, z = r.uniform(-23, 23), r.uniform(-13.5, 13.5)
        p = Vector((x, y(r.uniform(-1.5, .3)), z))
        for _ in range(4):
            q = p + Vector((r.uniform(-.7, .7), side * r.uniform(.3, 1.0), r.uniform(-.8, .5)))
            b.beam(p, q, .10, .10, r.choice((SHADOW, OCHRE, STEEL)))
            p = q


ship_all = visible(root.children_recursive)
bpy.context.view_layer.update()
if ONLY is None or "31_damaged" in ONLY:
    # ================================================================ DAMAGED: hit three times on the port side, still fighting
    HITS = [(Vector((26.5, -21.5, 6.5)), 7.6), (Vector((36, -69, 27.5)), 7.0), (Vector((25.6, 58.5, -13)), 6.4), (Vector((15.5, 27, 20.2)), 4.6)]
    patchy = lambda p: (p.y > 8 and p.x > 4 and p.y < 53 and rough(p * .3, 2) > -.5) or any((p - c).length < r * 3 for c, r in HITS)
    for ob in ship_all:
        if ob.name.startswith("BayField"):
            continue
        wounded(ob, HITS, patchy)
    b = Build()
    innards(b, 0, 25.6, 1, (-31, -13), (-1.5, 14.5), 6.5, 3)
    innards(b, 1, -72.4, -1, (29.5, 41.0), (21.5, 34.0), 5.5, 5)
    innards(b, 0, 26.2, 1, (52.6, 64.4), (-19, -6.5), 6.0, 8)
    innards(b, 2, 19.4, 1, (10.5, 20.5), (22, 32), 4.0, 9)
    paint_soot(b.done("ExposedStructure", root).data, lambda p: .62 + .38 * rough(p * 1.3, 3))
    drop = bpy.data.objects.get("SearchlightTurret_UpperPort")
    drop.rotation_euler = (math.radians(17), math.radians(11), math.radians(70))   # knocked off its bearing
    lance = bpy.data.objects.get("ComplianceLance_UpperPort")
    lance.rotation_euler = (math.radians(8), math.radians(6), math.radians(-32))
    for k in (3, 4, 8, 11, 12, 19):            # drive emitters that will not light again
        bpy.data.objects[f"DriveGlow_{k:02d}"].scale = (.01, 1, .01)
    for k, (c, r) in enumerate(HITS):
        empty(f"Breach_{k + 1:02d}", root, c, 4)
    bpy.data.objects.remove(bpy.data.objects["Port_03"])                          # its collar is blown off, so nothing docks there
    export("damage/standing_order_damaged.glb", root, 1)
    print("BUILD damaged triangles", triangles(visible(root.children_recursive)))
    space_scene()
    for loc, e in (((0, -44, 8), 9000), ((0, -66, 0), 9000)):
        light("Glow", "POINT", e, SODIUM, loc=loc, shadow_soft_size=5)
    for c, r in HITS:
        light("Burning", "POINT", 900 * r, (1, .42, .12), loc=c * .93, shadow_soft_size=1)
    for ob in root.children_recursive:
        if is_helper(ob):
            ob.hide_render = True
    fit((1.0, -.95, .34), visible(root.children_recursive), 42)
    render("31_damaged")
else:
    # ================================================================ WRECK: broken along its joints into six pieces
    drop = ("BayField", "FieldGlow", "DriveGlow", "AirlockStatus", "GateShutter_Port_2", "LightLance_LowerStarboard", "LightLance_UpperPort_3")
    keep = [o for o in ship_all if not o.name.startswith(drop)]
    CUT = [-50.5, 10.9, 53.0]                  # gate | throat and first block | second block | reactor

    def piece_of(p):
        q = p.y + rough(p, 4) * 2.0
        if q < CUT[0]:
            if p.z > GZ + 5.9 and p.x > 25:
                return 5                       # one sensor turret, torn off its trunk
            return 0 if p.x + rough(p, 9) * 2.4 > 0 else 1
        return 2 if q < CUT[1] else 3 if q < CUT[2] else 4

    names = ("Gate port half", "Gate starboard half", "Throat and first block", "Second block", "Reactor section", "Sensor turret")
    store = [bmesh.new() for _ in names]
    grime = [m.verts.layers.color.new("Soot") for m in store]
    layers = [m.loops.layers.uv.new("UVMap") for m in store]
    HOLES = [(Vector((26, -8, -8)), 8.5), (Vector((-26, 34, 7)), 8.0), (Vector((-9, 20, 21)), 6.5), (Vector((-35, -73, -10)), 8.0), (Vector((20, 71, 9)), 7.5)]
    for ob in keep:
        if ob.name.startswith("BlockJoint"):
            continue                           # torn apart: this is where the ship broke
        M = ob.matrix_world.copy()
        me = ob.data
        bm = bmesh.new()
        bm.from_mesh(me)
        if ob.name.startswith("GateControl"):  # the two houses have large single plates: cut them small so they can tear
            back = M.inverted()
            for axis, lo, hi in ((0, -7.6, 7.6), (1, -72, -55), (2, -43, 43)):
                n = Vector([float(i == axis) for i in range(3)])
                v = lo
                while v < hi:
                    v += .95
                    if axis < 2 or abs(v) > GZ:
                        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=back @ (n * v), plane_no=(back.to_3x3() @ n).normalized(), dist=.0005)
        for _ in range(2):
            edges = []
            for e in bm.edges:
                p, n = M @ ((e.verts[0].co + e.verts[1].co) / 2), e.calc_length()
                if n > 3.0 and (any(abs(p.y - c) < 3.4 + n * .5 for c in CUT) or (p.y < CUT[0] and abs(p.x) < 3.6 + n * .5) or any((p - c).length < r * 1.6 + n * .5 for c, r in HOLES)):
                    edges.append(e)
            if edges:
                bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
        turn = M.to_3x3()
        src = bm.loops.layers.uv.active
        maps = [{} for _ in names]
        for f in bm.faces:
            p = M @ f.calc_center_median()
            if any((p - c).length / r + rough(p, c.y) * .24 < 1 for c, r in HOLES):
                continue
            if abs(p.z) > GZ + .3 and p.y < CUT[0] and abs(p.x + rough(p, 9) * 2.4) < .9 + 1.7 * abs(rough(p * 1.9, 5)):
                continue                       # plates blown away along the break through the houses
            if abs((turn @ f.normal).y) > .85 and abs(p.x) < 25.8 and abs(p.z) < 19.9 and min(abs(p.y - c) for c in CUT[1:]) < 4.5:
                continue                       # no plate closes the broken ends; the decks behind them show
            k = piece_of(p)
            mat = me.materials[f.material_index]
            i = SHADOW if mat in LIT else MATS.index(mat)
            vs = []
            for v in f.verts:
                if v not in maps[k]:
                    w = M @ v.co
                    maps[k][v] = store[k].verts.new(w)
                    edge = min([abs(w.y + rough(w, 4) * 2 - c) for c in CUT] + ([abs(w.x)] if w.y < CUT[0] else []) + [((w - c).length - r) * 1.2 for c, r in HOLES])
                    g_ = .05 + .95 * fade((edge + rough(w * .5, 6) * 2.2) / 7.5)
                    maps[k][v][grime[k]] = (g_, g_, g_, 1)
                vs.append(maps[k][v])
            if len(set(vs)) < 3:
                continue
            try:
                g = store[k].faces.new(vs)
            except ValueError:
                continue
            g.material_index = i
            for a, c in zip(g.loops, f.loops):
                a[layers[k]].uv = c[src].uv
        bm.free()
    builds = [Build() for _ in names]          # structure exposed at every break
    furnished(builds[2], 9.4, 1, 21)
    furnished(builds[3], 12.6, -1, 24)
    furnished(builds[3], 51.6, 1, 27)
    furnished(builds[4], 54.6, -1, 30)
    for k, s in ((0, -1), (1, 1)):
        for z0, z1 in ((22.6, 35), (-35, -22.6)):
            for y0, y1 in ((-73, -66.6), (-59.4, -54)):
                innards(builds[k], 0, -s * 1.2, s, (y0, y1), (z0, z1), 6, 30 + k + int(z0))
    for k, s in ((0, -1), (1, 1)):             # decks and pipes inside the broken houses
        for z0, z1 in ((36.6, 41.6), (-41.6, -36.6)):
            innards(builds[k], 0, -s * 1.6, s, (-70.2, -56.6), (z0, z1), 4.5, 60 + k + int(z0))
    innards(builds[2], 0, 25.4, 1, (-17, 1), (-14.6, -1), 6, 41)
    innards(builds[3], 0, -25.4, -1, (25, 43), (-1, 14.6), 6, 42)
    innards(builds[3], 2, 19.4, 1, (-16, -3), (13.5, 27), 4, 43)
    innards(builds[1], 1, -72.8, -1, (-41, -29.5), (-18, -2), 5, 44)
    innards(builds[4], 1, 69.6, 1, (12.5, 22), (2, 16), 6, 45)
    wreck = empty("StandingOrderWreck", size=10)
    PLACE = [((17, -22, 6), (4, -7, 9)), ((-19, -14, -8), (-6, 10, -8)), ((0, 0, 0), (3, 2, 0)), ((7, 15, -9), (-9, 5, 7)), ((-9, 36, 9), (11, -13, 12)), ((34, -34, 30), (38, 24, 50))]
    used_total = 0
    for k, title in enumerate(names):
        torn = builds[k].bm
        uv = torn.loops.layers.uv.new("UVMap")
        for f in torn.faces:
            f.normal_update()
            a = max(range(3), key=lambda i: abs(f.normal[i]))
            for lp in f.loops:
                p = lp.vert.co / 8
                lp[uv].uv = ((p.y, p.z), (p.x, p.z), (p.x, p.y))[a]
        dust = torn.verts.layers.color.new("Soot")
        for v in torn.verts:
            g_ = .70 + .30 * rough(v.co, 3)
            v[dust] = (g_, g_, g_, 1)
        extra = bpy.data.meshes.new("torn")
        torn.to_mesh(extra)
        store[k].from_mesh(extra)
        pts = [v.co for v in store[k].verts]
        pivot = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])
        bmesh.ops.translate(store[k], verts=store[k].verts, vec=-pivot)
        used = sorted({f.material_index for f in store[k].faces})
        for f in store[k].faces:
            f.material_index = used.index(f.material_index)
        me = bpy.data.meshes.new(f"Piece_{k + 1:02d}")
        store[k].to_mesh(me)
        for i in used:
            me.materials.append(MATS[i])
        me.color_attributes.active_color = me.color_attributes["Soot"]
        ob = place(f"Piece_{k + 1:02d}", me, wreck, pivot + Vector(PLACE[k][0]))
        ob.rotation_euler = [math.radians(a) for a in PLACE[k][1]]
        ob["part"] = title
        BOXES = [[((0, -74.8, OZ), (GX, -53, GZ)), ((0, -74.8, -GZ), (GX, -53, -OZ)), ((OX, -74.8, -OZ), (GX, -53, OZ))],
                 [((-GX, -74.8, OZ), (0, -53, GZ)), ((-GX, -74.8, -GZ), (0, -53, -OZ)), ((-GX, -74.8, -OZ), (-OX, -53, OZ))],
                 [((-27, -31, -21), (27, 10, 21)), ((-38, -50, 20), (38, -31, 31)), ((-38, -50, -31), (38, -31, -20))],
                 [((-27, 12, -21), (27, 53, 21))], [((-27, 54, -21), (27, 73, 21))], [((31, -67, 42), (42, -59, 52))]][k]
        for j, (lo, hi) in enumerate(BOXES):   # collision follows each piece
            c = helper_box(f"Collision_Piece_{k + 1:02d}_{chr(65 + j)}", lo, hi, ob)
            c.location += Vector(PLACE[k][0])
        print("PIECE", k + 1, title, "triangles", triangles([ob]))
    for ob in list(root.children_recursive) + [root]:
        bpy.data.objects.remove(ob)
    export("damage/standing_order_wreck.glb", wreck, 1)
    print("BUILD wreck triangles", triangles(visible(wreck.children_recursive)))
    space_scene()
    for ob in wreck.children_recursive:
        if is_helper(ob):
            ob.hide_render = True
    fill = light("Search light", "SUN", 1.7, (.92, .95, 1), angle=.3)              # looks into the broken ends from the viewer's side
    fill.rotation_euler = Vector((-.55, 1, -.20)).to_track_quat("-Z", "Y").to_euler()
    for loc in ((10, 14, -4), (0, 62, 2), (4, -75, 30)):
        light("Embers", "POINT", 7000, (1, .42, .12), loc=loc, shadow_soft_size=3)
    fit((.95, -1.0, .42), visible(wreck.children_recursive), 42)
    render("32_wreck")
print("ALL DONE")
