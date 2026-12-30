"""Builds two later states of the Open Horizon from open_horizon.glb:
  damage/open_horizon_damaged.glb   still flying: four breaches, soot, half her lights out. Keeps every marker and
                                    collision name of the healthy ship, so it can replace her in place.
  damage/open_horizon_wreck.glb     broken into Piece_01 to Piece_07, each with its own pivot and Collision_Piece_nn.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_damage.py [-- damaged|wreck, options, see kit.py]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wreckage import *  # noqa: F403

LIGHTS_OUT = ("BayField", "MainEngineGlow")


def load():
    reset()
    prepare()
    top, parts = bring("open_horizon")
    for ob in list(parts.values()):
        if ob.type == "MESH" and not is_helper(ob):
            if ob.name.startswith(LIGHTS_OUT):
                parts.pop(ob.name.split(".")[0])
                bpy.data.objects.remove(ob)
            else:
                full(ob)
    return top, parts


def finish_export(top, name):
    """Points every helper at one material and writes the file."""
    keep = helper_material()
    for ob in top.children_recursive:
        if ob.type == "MESH" and is_helper(ob):
            ob.data.materials.clear()
            ob.data.materials.append(keep)
    export(name, top)
    report(top, name)
    n = len({m.name for o in top.children_recursive if o.type == "MESH" and not is_helper(o) for m in o.data.materials})
    print(f"CHECK {name}: {n} materials")


# breach: center, half size, outward normal, structure bounds, deck level, soot radius, objects it cuts through
BREACHES = [
    dict(at=(25.4, -11, -2.6), size=(5.0, 6.2, 3.4), n=(1, -.05, .1), box=(14, 31, -21, -1, -7, 2), floor=-4.0, soot=11.5, hull="Hull_Port"),
    dict(at=(1.4, 29, 10.3), size=(4.0, 5.4, 5.0), n=(.2, 0, 1), box=(-7, 9, 20, 38, 0, 13), floor=5.6, soot=11, hull="Hull_Center"),
    dict(at=(-24.5, 37, 1.2), size=(3.6, 5.0, 3.6), n=(-.35, 0, 1), box=(-31, -17, 29, 45, -6, 3), floor=-2.4, soot=9.5, hull="Hull_Starboard"),
    dict(at=(4.4, -45.5, 1.0), size=(2.8, 3.2, 1.8), n=(1, -.2, .05), box=(-1, 7, -52, -39, -3, 4.4), floor=.2, soot=5.5, hull="Hull_Center"),
]
SKINS = ("Hull_", "BridgeFairing", "DorsalSpine")


def wound(parts, only=None):
    """Cuts the breaches and returns the new pieces: structure, torn plates and pipes, soot."""
    new = []
    for i, b in enumerate(BREACHES):
        if only is not None and i not in only:
            continue
        at, r, n = Vector(b["at"]), max(b["size"]), Vector(b["n"]).normalized()
        cut = blast(at, b["size"], i + 1)
        room = blast(at - n * 1.0, [v * 1.14 for v in b["size"]], i + 1)
        inside = fill(parts[b["hull"]], room, b["box"], i + 11, b["floor"])
        drop(room)
        near = [o for o in parts.values() if o.type == "MESH" and not is_helper(o) and any(
            (o.matrix_world @ v.co - at).length < r * 1.7 for v in list(o.data.vertices)[::3])]
        skins = []
        for o in near:
            if o.name.split(".")[0].startswith(SKINS):
                boolean(o, cut)
                deepen(o, at, n, r * 1.7, 1.5)
                skins.append(o)
                continue
            mw = o.matrix_world                                      # fittings: a window or lamp goes whole, larger work is torn face by face
            into = lambda c: sum((((mw @ c - at)[k]) / (b["size"][k] * 1.06)) ** 2 for k in range(3)) < 1
            me, gone = o.data, set()
            for group in islands(o):
                hit = [q for q in group if into(me.polygons[q].center)]
                gone.update(group if hit and len(group) < 60 else hit)
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in gone], context="FACES")
            bm.to_mesh(me)
            bm.free()
        new += [inside, soot([parts[k] for k in parts if k.startswith(("Hull_", "HullFittings", "DorsalSpine", "BridgeFairing", "GardenArmor"))], at, n, b["soot"], f"Soot_{i + 1}")]
        wide = min(sorted(b["size"])[1], 4.6)
        new += [shards(skins, at, n, wide, 13, i + 3), cables(at, n, wide * .8, 9, i + 7)]
        drop(cut)
    return new


def lattice_loss(ob, boxes):
    """Tears bays out of the open deck: faces inside a noisy box go."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    mw = ob.matrix_world
    gone = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        w = 1.6 * noise.noise(c * .35)
        if any(x0 + w < c.x < x1 + w and y0 + w * 1.5 < c.y < y1 + w * 1.5 for x0, x1, y0, y1 in boxes):
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def damaged():
    top, parts = load()
    extra = wound(parts)
    lost = [(11.5, 19, -7, 7)]
    for k in ("LatticeDeck", "FieldCoils", "Crossings"):
        if k in parts:
            lattice_loss(parts[k], lost)
    for k in [k for k in parts if k.startswith("FieldCoilGlow")]:     # a drive ring only glows where its whole housing is still there
        c = parts[k].matrix_world.translation
        if any(x0 - 4.2 < c.x < x1 + 4.2 and y0 - 5.6 < c.y < y1 + 5.6 for x0, x1, y0, y1 in lost) or any((c - Vector(b["at"])).length < 9 for b in BREACHES):
            bpy.data.objects.remove(parts.pop(k))
    for k, o in parts.items():
        if o.type != "MESH" or is_helper(o):
            continue
        if k == "FieldCoils":                                        # the port field coils are dead, starboard ones falter
            dim(o, lambda c: .0 if c.x > 0 else .72, 2)
        elif k.startswith(("Windows_", "BridgeWindows")):
            dim(o, lambda c: .12 if any((c - Vector(b["at"])).length < 15 for b in BREACHES) else .50, 3)
        elif k.startswith(("HullFittings", "Garden", "CollarsAnd")):
            dim(o, lambda c: .55, 4)
    for ob in extra:
        ob.parent = top
    stray = bmesh.new()                                              # snapped cables hanging in the torn deck
    rng = random.Random(8)
    for i in range(7):
        p = Vector((rng.uniform(12, 18), rng.choice((-7.5, 7.5)), rng.uniform(-1.5, 2)))
        d = Vector((rng.uniform(-.5, .5), -math.copysign(1, p.y), rng.uniform(-.6, .6)))
        for k in range(5):
            q = p + d * .9
            d = (d + Vector((rng.uniform(-.5, .5), 0, rng.uniform(-.5, .5)))).normalized()
            rod(stray, p, q, .07, rng.choice((GOLD, DARK, TAN)), 4)
            p = q
    o = loose(stray, "TornCables")
    o.parent = top
    for ob in extra:
        ob.name = ("Breach_" if not ob.name.startswith(("Soot", "Shards")) else "") + ob.name
    for ob in top.children_recursive:
        if ob.type == "MESH" and not is_helper(ob):
            if not ob.data.uv_layers:
                planar_uv(ob)
            slim(ob)
    top.name = "OpenHorizonDamaged"
    finish_export(top, "damage/open_horizon_damaged")
    st = Stage()
    st.space_light()
    for b in BREACHES[:3]:
        st.lamp("POINT", 420, (1, .38, .08), Vector(b["at"]) - Vector(b["n"]) * .5, .8)
    st.shoot("31_damaged", (66, -98, 50), (3, -8, -1), 35)
    if "close" in OPT:
        for i, (b, d) in enumerate(zip(BREACHES, ((24, -12, 6), (14, -12, 22), (-14, 14, 20), (18, -10, 7)))):
            st.shoot(f"c31_{i}", Vector(b["at"]) + Vector(d), b["at"], 40)
    save("damage/open_horizon_damaged")


def ravage_garden(parts):
    """The broken garden: its armored roof stays, bent and holed near the break; panes are splinters, plants burnt or gone."""
    y_cut = CUTS["center"][0]
    armor = parts["GardenArmor"]
    bm = bmesh.new()
    bm.from_mesh(armor.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 3.4], cuts=1, use_grid_fill=True)
    mw = armor.matrix_world
    gone = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        near = max(1 - abs(c.y - y_cut) / 5.5, 0)
        if noise.noise(c * .42 + Vector((3, 0, 5))) > .46 - near * .42:
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    for v in bm.verts:                                               # peeled outward toward the break, dented elsewhere
        c = mw @ v.co
        near = max(1 - abs(c.y - y_cut) / 8, 0) ** 1.6
        axis = Vector((0, c.y, 7.0))
        out = (c - axis).normalized()
        wave = noise.noise(c * .30 + Vector((9, 2, 0)))
        v.co = mw.inverted() @ (c + out * (near * (1.0 + 2.4 * wave) + .30 * wave) + Vector((0, math.copysign(1, y_cut - c.y) * near * .9, 0)))
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        if noise.noise(c * .33 + Vector((0, 7, 1))) + max(1 - abs(c.y - y_cut) / 9, 0) * .55 > .34:
            f.material_index = BURNT[0]
    bm.to_mesh(armor.data)
    bm.free()
    tidy(armor)
    glass = parts["GardenGlass"]
    bm = bmesh.new()
    bm.from_mesh(glass.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .8], cuts=3, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    keep = lambda c: noise.noise(c * 1.5) + .4 * noise.noise(c * 4.1) > .30 and abs(c.y - y_cut) > 3
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
    bm.to_mesh(glass.data)
    bm.free()
    beds = parts["Garden"]
    rng = random.Random(21)
    me, burnt, lost = beds.data, set(), set()
    groups = islands(beds)
    tops = {}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    for group in groups:
        mats = {me.polygons[i].material_index for i in group}
        vs = {v for i in group for v in bm.faces[i].verts}
        lo, hi = [Vector([f(v.co[k] for v in vs) for k in range(3)]) for f in (min, max)]
        size, mid = hi - lo, (lo + hi) / 2
        trunk = max(size.x, size.y) < .3 and size.z > .6
        if LEAF in mats:
            if rng.random() < .62 or abs(mid.y - y_cut) < 4:
                lost.update(group)
            else:
                burnt.update(group if rng.random() < .8 else ())
                for v in vs:                                         # fallen, shrivelled
                    v.co = mid + (v.co - mid) * .62 + Vector((0, 0, -.35 * size.z))
        elif trunk:
            burnt.update(group)
            turn = R(rng.uniform(35, 80), rng.choice("XY"))
            for v in vs:
                v.co = lo + turn @ (v.co - lo) * rng.uniform(.98, 1.0)
        elif rng.random() < .85 or abs(mid.y - y_cut) < 9:
            burnt.update(group)
    for i in burnt:
        bm.faces[i].material_index = BURNT[0]
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in lost], context="FACES")
    bm.to_mesh(me)
    bm.free()


def torn_bay(bay):
    """Seams and soot on the craft bay's hull, and the wreckage of the decks it was torn from along its top."""
    bm = bmesh.new()
    bm.from_mesh(bay.data)
    seams = (-19, -8.5, 1.5, 12)
    for y in seams:
        for e in (-.08, .08):
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, y + e, 0), plane_no=(0, 1, 0), dist=.0001)
    for axis, places in ((1, [-29 + 1.7 * k for k in range(21)]), (2, (-8.6, -7.4, -6.6, -5.9, -5.2))):       # a fine grid near the tear, so its edge is ragged
        for q in places:
            f = [f for f in bm.faces if max(v.co.z for v in f.verts) > -8.6 and min(v.co.y for v in f.verts) < 6]
            at = Vector((0, q, 0)) if axis == 1 else Vector((0, 0, q))
            geom = list({x for g in f for x in (*g.verts, *g.edges)}) + f
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=at, plane_no=(0, 1, 0) if axis == 1 else (0, 0, 1), dist=.0001)
    gone = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < 5.8 and any(abs(c.y - y) < .08 for y in seams) and f.calc_area() > .05:
            f.material_index = DARK
        edge = c.z + 1.1 * noise.noise(c * .45) + .5 * noise.noise(c * 1.3)
        if edge > -5.2 and c.y < 22:
            gone.append(f)
        elif edge > -6.4 and c.y < 22:
            f.material_index = BURNT[0]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(bay.data)
    bm.free()
    new = []
    st = structure(-5.6, 5.6, -21, 21, -7.6, -2.4, 77, -5.9)
    cut = bmesh.new()                                                # ragged slab that follows the bay's own taper
    n = 40
    rows = []
    for i in range(n + 1):
        y = -22 + 44 * i / n
        w = min(5.7, 1.2 + (y + 24) * .22)
        t = lambda s: .9 * noise.noise(Vector((y * .5, s * 5, 2))) + .5 * noise.noise(Vector((y * 1.4, s * 5, 8)))
        rows.append([Vector((-w - t(1), y, -7.4)), Vector((w + t(2), y, -7.4)), Vector((w + t(3), y, -5.0 + 2.2 * t(4))), Vector((0, y, -4.3 + 2.6 * t(5))), Vector((-w - t(6), y, -5.0 + 2.2 * t(7)))])
    loft(cut, rows, lambda i, k: BURNT[0])
    cut = loose(cut, "Cut")
    out = bmesh.new()
    for p in split_loose(st):
        boolean(p, cut, "INTERSECT")
        out.from_mesh(p.data)
        drop(p)
    drop(cut)
    tidy(bay)
    new.append(tidy(loose(out, "BayDecks")))
    for i, (x, y) in enumerate(((3.4, -12), (-3.8, -4), (4.4, 7), (0, -17))):
        new.append(cables((x, y, -4.6), (x * .06, 0, 1), 1.8, 5, 40 + i))
    for i, (at, nn, r) in enumerate((((8.2, -2, -8), (1, -.25, .15), 7.5), ((-8.2, 9, -8), (-1, 0, .2), 8.5), ((4, 14, -13.4), (.1, 0, -1), 7))):
        new.append(soot([bay], at, nn, r, f"Soot_{i + 8}"))
    return new


CUTS = dict(center=(-23.5, 23.0), port=-3.0)
PIECES = ["", "center bow", "center middle", "center stern", "port bow", "port stern with deck", "starboard hull with deck", "craft bay"]


def region(c):
    """Which piece a point of the ship belongs to."""
    w = 1.8 * noise.noise(c * .22) + .8 * noise.noise(c * .9)
    if c.x > 19.2 - max(0, (-c.y - 8) * .22) + w:
        return 4 if c.y < CUTS["port"] + w else 5
    if abs(c.x) > 7.7 + w * .6 and c.z > -5:
        return (5 if c.y > CUTS["port"] + w else 4) if c.x > 0 else 6
    if c.x < -10:
        return 6
    if c.z < -4.9 and -31 < c.y < 26:
        return 7
    return 1 if c.y < CUTS["center"][0] + w else 3 if c.y > CUTS["center"][1] + w else 2


def wreck():
    top, parts = load()
    extra = wound(parts, (0, 2))
    ravage_garden(parts)
    groups = {i: [] for i in range(1, 8)}
    a, b = CUTS["center"]
    big = 400
    spans = {"C": {1: (-big, a), 2: (a, b), 3: (b, big)}, "P": {4: (-big, CUTS["port"]), 5: (CUTS["port"], big)}}
    closed = {"Hull_Center": "C", "BridgeFairing": "C", "DorsalSpine": "C", "Hull_Port": "P"}
    raw = {k: copy(parts[k]) for k in ("Hull_Center", "Hull_Port")}
    for k, o in list(parts.items()):
        if o.type != "MESH" or is_helper(o):
            continue
        world = copy(o)
        if k in closed:
            for i, (y0, y1) in spans[closed[k]].items():
                ys = [(world.matrix_world @ v.co).y for v in world.data.vertices]
                if max(ys) < y0 - 3 or min(ys) > y1 + 3:
                    continue
                c = slab(y0, y1, -45, 45, -30, 40, 2.0)
                p = copy(world)
                boolean(p, c, "INTERSECT")
                drop(c)
                if k.startswith("Hull"):
                    p.data.transform(p.matrix_world)
                    p.matrix_world = Matrix()
                    for y, way in ((y0, 1), (y1, -1)):
                        if abs(y) < big:
                            hollow(p, y, 4.5 * way)
                if len(p.data.polygons):
                    groups[i].append(p)
                else:
                    drop(p)
            drop(world)
            continue
        if k in ("CraftBay",):
            groups[7] += [world, *torn_bay(world)]
            continue
        if k == "Hull_Starboard":
            groups[6].append(world)
            continue
        mw = world.matrix_world
        by = {}
        for p in world.data.polygons:
            by.setdefault(region(mw @ p.center), []).append(p.index)
        for i, faces in by.items():
            if len(faces) == len(world.data.polygons):
                groups[i].append(copy(world))
                continue
            new = copy(world)
            bm = bmesh.new()
            bm.from_mesh(new.data)
            keep = set(faces)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context="FACES")
            bm.to_mesh(new.data)
            bm.free()
            groups[i].append(new)
        drop(world)
    for ob in extra:
        c = sum((v.co for v in ob.data.vertices), Vector()) / max(len(ob.data.vertices), 1)
        groups[4 if c.x > 0 and c.y < CUTS["port"] else 5 if c.x > 0 else 6].append(ob)
    # torn ends: decks, frames and pipes reach out past the skin on both sides of each break
    ends = [("Hull_Center", a, (1, 2), (-8, 8, -4, 9), 2.2), ("Hull_Center", b, (2, 3), (-8, 8, -4, 10), 2.4), ("Hull_Port", CUTS["port"], (4, 5), (17, 30, -8, 2), -3.4)]
    for n, (hull, y, pair, (x0, x1, z0, z1), floor) in enumerate(ends):
        for i, (lo, hi) in zip(pair, ((y - 7, y + .9), (y - .9, y + 7))):
            c = slab(lo, hi, x0 - 6, x1 + 6, z0 - 6, z1 + 6, 5.0 + n * 2 + i, 1.7)
            groups[i].append(fill(raw[hull], c, (x0, x1, lo - 2, hi + 2, z0, z1), 30 + n * 2 + i, floor))
            drop(c)
    drop(*raw.values())
    for o in list(parts.values()):
        bpy.data.objects.remove(o)
    root = empty("OpenHorizonWreck")
    drift = {1: ((-3, -17, 4), (9, -5, -13)), 2: ((0, 0, 3), (-4, 9, 4)), 3: ((3, 15, -3), (7, 4, 15)), 4: ((15, -14, -5), (-14, 17, 16)),
             5: ((13, 5, 3), (4, -12, -7)), 6: ((-12, 3, -4), (5, 10, 7)), 7: ((3, -4, -16), (-12, 6, -9))}
    for i in range(1, 8):
        for o in groups[i]:
            dim(o, lambda c: .0, 1)
            if not o.data.uv_layers:
                planar_uv(o)
        pts = [o.matrix_world @ v.co for o in groups[i] for v in o.data.vertices]
        lo, hi = [Vector([f(p[k] for p in pts) for k in range(3)]) for f in (min, max)]
        mid = (lo + hi) / 2
        ob = soften_flat(join(groups[i], f"Piece_{i:02d}", root, mid), 28)
        move, spin = drift[i]
        cloud = [v.co.copy() for v in list(ob.data.vertices)[::7]]
        convex(f"Collision_Piece_{i:02d}", ob, cloud)
        ob.location = mid + Vector(move)
        ob.rotation_euler = [rad(v) for v in spin]
        ob["part"] = PIECES[i]
    finish_export(root, "damage/open_horizon_wreck")
    for i in range(1, 8):
        c = bpy.data.objects[f"Collision_Piece_{i:02d}"]
        print(f"CHECK Piece_{i:02d}: {PIECES[i]}, collision {len(c.data.polygons)} faces, size {[round(v, 1) for v in bpy.data.objects[f'Piece_{i:02d}'].dimensions]}")
    st = Stage()
    st.space_light()
    st.lamp("POINT", 1500, (1, .40, .10), (4, -30, 6), 2)
    st.lamp("POINT", 1500, (1, .40, .10), (4, 32, 5), 2)
    st.shoot("32_wreck", (-96, -132, 62), (2, -5, -3), 41)
    if "close" in OPT:
        for i, (at, d) in enumerate((((3, -21, -10), (-26, -30, 16)), ((3, -21, -10), (30, 24, 14)), ((0, -10, 9), (-24, -26, 20)))):
            st.shoot(f"c32_{i}", Vector(at) + Vector(d), at, 32)
        st.shoot("c32_break", (-26, -52, 14), (0, -20, 4), 42)
    save("damage/open_horizon_wreck")


if __name__ == "__main__":
    both = "damaged" not in OPT and "wreck" not in OPT
    if both or "damaged" in OPT:
        damaged()
    if both or "wreck" in OPT:
        wreck()
