"""Damages Borrowed Fortune: a breached ship that still flies, and a wreck in seven pieces.

Run:  python run_blender.py build_damage.py      (after build_ship.py; SHOTS=31 or 32 builds only that one)

damage/borrowed_fortune_damaged.glb keeps every name, marker and clip of the intact ship, so a game can swap one file for
the other in place. damage/borrowed_fortune_wreck.glb holds Piece_01 to Piece_07 in their unbroken positions, each with
its pivot in its own middle and its own collision, ready to be pushed apart.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loose_tide_kit import *                     # noqa: E402,F403
from mathutils import noise as mnoise            # noqa: E402

SCORCH, DEAD, EMBER = 11, 12, 13


def fresh():
    """Empty scene holding the finished ship; returns its root and visible parts."""
    MATS.clear()
    scene = start(481)
    MATS.append(material("Scorched plating", (.030, .024, .021), .35, .85))
    MATS.append(material("Dead lamp", (.045, .055, .060), .1, .35))
    MATS.append(material("Hot torn metal", (1.0, .16, .02), 0, .6, 2.2))
    for m in MATS:
        if m.name != "Bay field":
            sooty(m)
    visor = material("Clear visor", (.55, .85, .90), 0, .08)          # the suits racked in the airlocks
    visor.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .14
    visor.surface_render_method = "BLENDED"
    MATS.append(visor)
    known = {m.name: i for i, m in enumerate(MATS)}
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "borrowed_fortune.glb"))
    root = next(o for o in bpy.data.objects if o.name == "BorrowedFortune")
    offset[root] = V()
    for ob in list(bpy.data.objects):
        if ob is not root and ob not in root.children_recursive:
            bpy.data.objects.remove(ob)
    for ob in root.children_recursive:
        if is_data(ob):
            ob.hide_render, ob["ready_uv"] = True, 1
    bpy.context.view_layer.update()
    for ob in visible(root):
        if ob.name.startswith("BayField"):
            ob["ready_uv"] = 1
            continue
        idx = [known[s.material.name.split(".")[0]] for s in ob.material_slots]
        faces = [idx[p.material_index] for p in ob.data.polygons]
        ob.data.materials.clear()
        for m in MATS:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set("material_index", faces)
    return scene, root


def sooty(m):
    """Multiplies the paint by the mesh's Soot colour, which glTF carries as vertex colour."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    if b.inputs["Base Color"].is_linked:
        return
    mix, col = nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeVertexColor")
    mix.data_type, mix.blend_type, col.layer_name = "RGBA", "MULTIPLY", "Soot"
    mix.inputs[0].default_value = 1
    mix.inputs[6].default_value = b.inputs["Base Color"].default_value
    nt.links.new(col.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])


def soot_layer(bm):
    """The bmesh's Soot layer, clean (white) where it is new."""
    lay = bm.verts.layers.float_color.get("Soot")
    if lay is None:
        lay = bm.verts.layers.float_color.new("Soot")
        for v in bm.verts:
            v[lay] = (1, 1, 1, 1)
    return lay


def smoke(bm, amount):
    """Darkens every vertex by amount(position), 0 clean to 1 black."""
    lay = soot_layer(bm)
    for v in bm.verts:
        k = min(1, max(0, amount(v.co)))
        k = 1 - .95 * k * k * (3 - 2 * k)
        v[lay] = (*(min(c, k) for c in v[lay][:3]), 1)


def clean(ob):
    """Gives parts that never burned a white Soot colour."""
    if "Soot" not in ob.data.color_attributes:
        a = ob.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", [1.0] * 4 * len(a.data))


def jag(p, scale=.9, seed=0):
    return mnoise.noise(V(p) * scale + V((seed * 7.3, seed * 3.1, 0))) + .5 * mnoise.noise(V(p) * scale * 2.7 + V((0, seed, 5)))


def refine(bm, inside, size=.8):
    """Splits the faces picked by inside(centre) until no edge is longer than size."""
    pick = [f for f in bm.faces if inside(f)]
    if pick:
        bmesh.ops.triangulate(bm, faces=pick)
    for _ in range(5):
        long = {e for f in bm.faces if len(f.verts) == 3 and inside(f) for e in f.edges if e.calc_length() > size}
        if not long:
            return
        bmesh.ops.subdivide_edges(bm, edges=list(long), cuts=1)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3 and inside(f)])


def reach(f, lo, hi):
    """Does the face's own box touch the box lo..hi?"""
    cs = [v.co for v in f.verts]
    return all(min(c[k] for c in cs) < hi[k] and max(c[k] for c in cs) > lo[k] for k in range(3))


def store(bm, ob):
    bmesh.ops.transform(bm, matrix=ob.matrix_world.inverted(), verts=bm.verts)
    bm.to_mesh(ob.data)
    bm.free()


def broken_pipe(bm, a, b, r, mat, seed, hot=False):
    """Pipe that ends in a bent, open stump."""
    pick = random.Random(seed)
    a, b = V(a), V(b)
    d = (b - a).normalized()
    kink = b + (d + V([pick.uniform(-.6, .6) for _ in range(3)])) * r * 5
    tube(bm, [a, b, kink], r, mat, 7, r * 2)
    tube(bm, [kink - (kink - b).normalized() * r * .3, kink + (kink - b).normalized() * r * .4], r * 1.06, EMBER if hot else SCORCH, 7)


# ================================================================ 1: breached but flying
# centre on the hull, inward direction, radius, depth of the exposed structure
BREACHES = (((14.0, -9.2, .8), (-1, 0, -.05), 2.0, 2.4), ((13.6, 14.2, 1.2), (-1, 0, -.2), 2.1, 2.6), ((-13.0, 6.6, -1.4), (1, 0, .45), 2.4, 1.4), ((-6.2, -16.6, 1.8), (1, 0, 0), 1.9, 2.4))


def breach(root, n, c, inward, r, deep):
    c, inward = V(c), V(inward).normalized()
    for ob in visible(root):
        if ob.name.startswith(("BayField", "Airlock", "Bay_", "Crane", "Glow_", "HiddenBay", "FTL_", "Escape", "TieDown")):
            continue
        box_ = [ob.matrix_world @ V(k) for k in ob.bound_box]
        if any(min(p[k] for p in box_) > c[k] + r * 1.9 or max(p[k] for p in box_) < c[k] - r * 1.9 for k in range(3)):
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        lo, hi = c - V((r, r, r)) * 1.4, c + V((r, r, r)) * 1.4

        def near(f):
            return reach(f, lo, hi)
        refine(bm, near, 1.35)
        gone = []
        for f in bm.faces:
            m = f.calc_center_median()
            d = m - c
            along = d.dot(inward)
            flat = (d - inward * along).length
            edge = r * (1 + .42 * jag(m, .8, n))
            if flat < edge and -1.6 < along < 1.0:
                gone.append(f)
        if gone:
            bmesh.ops.delete(bm, geom=gone, context="FACES")

        def burn(p):                                                 # black at the torn edge, gone about a radius further out
            along = (p - c).dot(inward)
            flat = (p - c - inward * along).length
            return (1 - (flat - r * .9) / (r * (.95 + .5 * jag(p, .7, n + 3)))) * min(1, max(0, 3 - abs(along)))
        smoke(bm, burn)
        store(bm, ob)
    side = inward.cross(V((0, 0, 1))).normalized()                   # what the hole shows
    up = side.cross(inward).normalized()
    F = basis(c + inward * .30, side, up, -inward)
    bm = bmesh.new()
    w = r * 1.75
    cbox(bm, F @ T(0, 0, -deep), (w * 2, w * 2, .16), DARK, .04)     # inner bulkhead closes the view
    for x, m in ((-w * .55, PALE), (w * .45, TURQ)):
        cbox(bm, F @ T(x, 0, -deep + .14), (w * .85, w * 1.5, .10), m, .03)
    for y, m in ((-r * .55, METAL), (r * .62, METAL)):               # two decks with their beams
        cbox(bm, F @ T(0, y, -deep * .55), (w * 1.9, .14, deep * .9), m, .03)
        for x in np.arange(-r, r + .1, r * .5):
            box(bm, F @ T(x, y - .16, -deep * .55), (.10, .20, deep * .85), DARK)
    for i, x in enumerate(np.arange(-r * .95, r, r * .62)):          # hull frames, some snapped
        top = r * (1.0 if i % 3 != 1 else .25)
        bar(bm, F @ V((x, -r, -.42)), F @ V((x + (0 if i % 3 != 1 else .25), top, -.42 if i % 3 != 1 else -.10)), .17, METAL, .26)
        if i % 3 == 1:
            box(bm, F @ T(x + .26, top + .04, -.09), (.18, .10, .27), EMBER)
    broken_pipe(bm, F @ V((-w, r * .30, -.7)), F @ V((-r * .20, r * .30, -.6)), .13, CORAL, n, True)
    broken_pipe(bm, F @ V((w, r * .05, -.9)), F @ V((r * .35, r * .05, -.75)), .10, MUST, n + 5)
    broken_pipe(bm, F @ V((w, -r * .30, -.5)), F @ V((r * .15, -r * .32, -.4)), .07, METAL, n + 9)
    for k in range(5):                                               # hanging cables
        x = -r * .7 + k * r * .35
        tube(bm, [F @ V((x, r * .55, -.6)), F @ V((x + .1, r * .15, -.35)), F @ V((x + .25 * math.sin(k * 2.1), -r * .1 - .1 * k, -.25))], .028, (CORAL, MUST, DARK)[k % 3], 6, .15)
    for k in range(9):                                               # torn skin curling outward
        a = 2 * math.pi * (k + .3 * math.sin(k * 5)) / 9
        q = V((math.cos(a), math.sin(a), 0))
        t = V((-q.y, q.x, 0))
        L, s = r * (.30 + .12 * math.sin(k * 3.3)), r * .22
        p = [q * r * 1.06 - t * s, q * r * 1.06 + t * s, q * (r * 1.06 - L) + V((0, 0, L * .9)) + t * s * .15]
        quad = [F @ (v + V((0, 0, -.25))) for v in p]
        vs = [bm.verts.new(v) for v in quad] + [bm.verts.new(v + (-inward) * .06) for v in quad]
        for f in ((0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
            bm.faces.new([vs[i] for i in f]).material_index = SCORCH
    finish(bm, f"Breach_{n:02d}", root)
    marker(f"Damage_{n:02d}", root, c, -inward, size=2)              # where a game can add sparks or venting gas


def build_damaged():
    scene, root = fresh()
    for n, b in enumerate(BREACHES):
        breach(root, n + 1, *b)
    for ob in visible(root):                                         # dark systems and scattered burns
        name = ob.name
        dark = name.startswith(("FTL_Glow_3", "FTL_Glow_Aft", "Glow_Courier", "Glow_Tug_3", "Glow_Tug_4"))
        if name.startswith("BayField"):
            continue
        mw = ob.matrix_world
        for p in ob.data.polygons:
            c = mw @ p.center
            if p.material_index in (CYAN, WARM) and (dark or (name in ("Wheelhouse", "HullFittings", "ShieldNodesAndLights", "EscapePodsAndRails") and jag(c, .5, 4) > -.05)):
                p.material_index = DEAD
        clean(ob)
    unwrap(root)
    for f in ("damage/borrowed_fortune_damaged",):
        export(f, root)
    tally("damaged ship", root)
    cam = space(scene)
    key, rim, fill = suns()
    play()
    for ob in visible(root):
        if ob.name.startswith("Glow_") or ob.name.startswith("FTL_Glow"):
            ob.scale = (1, 1, 1)
    toward(key, (-.62, .30, -.60))
    toward(rim, (.8, -.5, .1))
    fill.data.energy = .8
    toward(fill, (-.8, .4, -.2))
    for i, (c, d, r, deep) in enumerate(BREACHES):                   # sparks and fires light the holes in the picture
        light("Fire", "POINT", 90, (1, .42, .14), V(c) + V(d) * .9, shadow_soft_size=.3)
    cam.data.lens = 60
    frame_on(cam, visible(root), (-.80, .55, -.26), 1.04)
    render("31_damaged")
    if os.environ.get("SHOTS"):
        cam.data.lens = 40
        cam.location = (27, -19, 5)
        toward(cam, V((13.5, -8.5, .6)) - cam.location)
        render("31b")
        cam.location = (-29, -10, 3)
        toward(cam, V((-10, -4, 0)) - cam.location)
        toward(key, (.62, .30, -.60))
        toward(fill, (.8, .2, -.2))
        render("31c")


# ================================================================ 2: seven pieces
HULL_CUT, BAY_CUT, KEEL_CUT, DRUM_CUT = -17.0, 1.2, -19.6, 4.1
HULLSIDE = ("Hull_", "HiddenBay", "Bay_", "FalsePanel", "Airlock", "RadarScoop", "Engine_Courier", "Tractor", "Turret_01", "Turret_02", "TurretWell_01", "TurretWell_02", "Glow_Courier")
SPINE = ("Keel", "Propellant", "Reactor", "Snout", "BowTanks", "BowThr", "Crane", "Thrust", "Engine_Hauler", "Engine_Tug", "Exposed", "CargoCowl", "Torpedo", "TubeCap", "Glow_Hauler", "Glow_Tug", "Turret_03", "TurretWell_03")
LOOSE = ("HullFittings", "EscapePods", "ShieldNodes")


def split(bm, y0, seed, keep_low):
    """Tears the mesh across y0 along an uneven line that matches the other half."""
    R = 1.2

    def near(f):
        ys = [v.co.y for v in f.verts]
        return min(ys) < y0 + R and max(ys) > y0 - R
    refine(bm, near, 1.7)
    smoke(bm, lambda p: 1 - (abs(p.y - y0 - 1.3 * jag(p, .55, seed)) - .3) / (2.6 + 1.6 * jag(p, .8, seed + 2)))
    gone = []
    for f in bm.faces:
        m = f.calc_center_median()
        line = y0 + 1.3 * jag(m, .55, seed)
        if (m.y > line) == keep_low:
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")


def outline(meshes, y, grow=.93):
    """Convex outline of the hull skin at y, pulled inwards, as (x, z) points; and its middle."""
    pts = []
    for bm in meshes:
        for e in bm.edges:
            a, b = e.verts[0].co, e.verts[1].co
            if (a.y - y) * (b.y - y) < 0:
                p = a.lerp(b, (y - a.y) / (b.y - a.y))
                pts.append((p.x, p.z))
    pts = sorted(set(pts))

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 1e-4:
                out.pop()
            out.append(p)
        return out[:-1]
    poly = half(pts) + half(pts[::-1])
    cx, cz = (min(p[0] for p in poly) + max(p[0] for p in poly)) / 2, (min(p[1] for p in poly) + max(p[1] for p in poly)) / 2
    return [(cx + (x - cx) * grow, cz + (z - cz) * grow) for x, z in poly], (cx, cz)


def innards(bm, poly, y, s, seed, decks=(-1.5, 1.1), deep=4.2):
    """Bulkhead, ring frames, decks, pipes and cables behind a tear. s points from the tear into the piece."""
    pick = random.Random(seed)
    xs, zs = [p[0] for p in poly], [p[1] for p in poly]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)

    def width(z):                                                    # clear width at a height
        hit = []
        for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):
            if (az - z) * (bz - z) < 0:
                hit.append(ax + (bx - ax) * (z - az) / (bz - az))
        return (min(hit), max(hit)) if len(hit) > 1 else (x0, x1)
    B = basis((0, y + s * deep, 0), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    loft(bm, B, [(-.12, poly), (.12, poly)], [PALE, PALE, PALE])
    for k, off in enumerate((.3, 1.7, 3.1)):                         # ring frames
        ring = [(x, z) for x, z in poly]
        for i, (p, q) in enumerate(zip(ring, ring[1:] + ring[:1])):
            if k == 0 and pick.random() < .3:
                continue
            bar(bm, (p[0], y + s * off, p[1]), (q[0], y + s * off, q[1]), .26, METAL if k else SCORCH, .34)
    for d, z in enumerate(decks):
        a, b = width(z)
        n = max(3, round((b - a) / 1.1))
        for i in range(n):                                           # planks of deck torn off at different lengths
            u0, u1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            r = pick.uniform(-.9, .9)
            span(bm, (u0 + .02, y + s * r, z - .06), (u1 - .02, y + s * (deep - .1), z + .06), METAL if (i + d) % 2 else DARK, .02)
            box(bm, T((u0 + u1) / 2, y + s * (r + .04), z), (u1 - u0 - .04, .10, .15), EMBER if pick.random() < .3 else SCORCH)
        for i in range(1, n):
            u = a + (b - a) * i / n
            bar(bm, (u, y + s * .2, z - .20), (u, y + s * (deep - .1), z - .20), .12, DARK, .26)
    levels = [z0, *decks, z1]
    for i, (za, zb) in enumerate(zip(levels, levels[1:])):           # a cabin on each deck, doors and lights gone dark
        a, b = width((za + zb) / 2)
        F = facing(((a + b) / 2, y + s * (deep - .14), za + .06), (0, -s, 0))
        if zb - za > 2.2:
            for q, m in ((-(b - a) * .24, CORAL), ((b - a) * .24, MUST)):
                cbox(bm, F @ T(q, 1.02, .05), (.95, 1.95, .10), m, .03)
                box(bm, F @ T(q, 1.45, .12), (.3, .3, .04), DEAD)
            cbox(bm, F @ T(0, .55, .4), (1.2, 1.05, .8), TURQ, .05)
        if i < len(levels) - 2 and zb - za > 1.6:                    # partition wall, broken off short
            xm = a + (b - a) * (.36 if i % 2 else .62)
            span(bm, (xm - .05, y + s * 1.6, za + .1), (xm + .05, y + s * (deep - .1), zb - .1), PALE, .02)
            box(bm, T(xm, y + s * 1.62, (za + zb) / 2), (.13, .12, zb - za - .3), SCORCH)
    for k in range(7):
        x, z = pick.uniform(x0 + 1, x1 - 1), pick.choice(decks) + pick.choice((-.45, 1.9))
        a, b = width(z)
        if a + .4 < x < b - .4:
            broken_pipe(bm, (x, y + s * (deep - .1), z), (x, y + s * pick.uniform(-.3, .8), z), pick.choice((.07, .10, .15)), pick.choice((CORAL, MUST, METAL)), seed * 20 + k, k % 3 == 0)


def build_wreck():
    scene, root = fresh()
    parts = [[] for _ in range(8)]
    bpy.context.view_layer.update()
    for ob in visible(root):
        name = ob.name
        if name.startswith(("BayField", "AirlockRoom", "AirlockInner")):     # the locks are shut, so nobody sees these
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        for f in bm.faces:
            if f.material_index in (CYAN, WARM, RED, GREEN, WHITE):
                f.material_index = DEAD
        soot_layer(bm)
        lo, hi = (V([fn(v.co[k] for v in bm.verts) for k in range(3)]) for fn in (min, max))

        def give(piece, src, cuts):
            """cuts: (y, seed, keep the low side)"""
            b = src.copy()
            for y, seed, low in cuts:
                split(b, y, seed, low)
            if b.faces:
                parts[piece].append((name, b))
        if name == "Wheelhouse":
            give(2, bm, ())
        elif name.startswith(HULLSIDE):
            for piece, cuts in ((1, ((HULL_CUT, 1, True),)), (2, ((HULL_CUT, 1, False), (BAY_CUT, 2, True))), (3, ((BAY_CUT, 2, False),))):
                a = [c for c in cuts if lo.y - 1.4 < c[0] < hi.y + 1.4]
                if any((c[2] and lo.y > c[0]) or (not c[2] and hi.y < c[0]) for c in cuts if c not in a):
                    continue
                give(piece, bm, a)
        elif name.startswith(("Field", "FTL_")):
            if hi.y < DRUM_CUT:
                give(5, bm, ())
            elif lo.y > DRUM_CUT:
                give(6, bm, ())
            else:
                give(5, bm, ((DRUM_CUT, 3, True),))
                give(6, bm, ((DRUM_CUT, 3, False),))
        elif name.startswith(SPINE):
            if hi.y < KEEL_CUT:
                give(1, bm, ())
            elif lo.y > KEEL_CUT - 1:
                give(4, bm, ())
            else:
                give(1, bm, ((KEEL_CUT, 4, True),))
                give(4, bm, ((KEEL_CUT, 4, False),))
        elif name.startswith(LOOSE):                                 # small fittings go with whatever they are bolted to
            seen, groups = set(), {}
            for f in bm.faces:
                if f in seen:
                    continue
                island, todo = [], [f]
                seen.add(f)
                while todo:
                    g = todo.pop()
                    island.append(g)
                    for e in g.edges:
                        for h in e.link_faces:
                            if h not in seen:
                                seen.add(h)
                                todo.append(h)
                c = sum((g.calc_center_median() for g in island), V()) / len(island)
                if c.x > 5.2:
                    to = 1 if c.y < HULL_CUT else 2 if c.y < BAY_CUT else 3
                elif c.x < -5.5 and c.y > -2 and c.y < 16.4:
                    to = 5 if c.y < DRUM_CUT else 6
                elif c.x < 1.8 and -20.5 < c.y < -3:
                    to = 7
                else:
                    to = 1 if c.y < KEEL_CUT else 4
                for g in island:
                    groups[g.index] = to
            for to in set(groups.values()):
                b = bm.copy()
                b.faces.ensure_lookup_table()
                bmesh.ops.delete(b, geom=[g for i, g in enumerate(b.faces) if groups[i] != to], context="FACES")
                parts[to].append((name, b))
        else:
            give(7, bm, ())
        bm.free()

    extra = [bmesh.new() for _ in range(8)]
    skin = {p: [b for n, b in parts[p] if n.startswith("Hull_" if p == 1 else ("Hull_", "HiddenBay"))] for p in (1, 2, 3)}
    for y, lowp, highp, seed in ((HULL_CUT, 1, 2, 1), (BAY_CUT, 2, 3, 2)):
        for p, s in ((lowp, -1), (highp, 1)):
            poly, _ = outline(skin[p], y + s * 3.0)
            if seed == 2:                                            # the bay is in the way here: only what lies inboard of its wall
                for k in range(4):                                   # frames between shell and bay lining
                    yy = y + s * (.4 + k * 1.4)
                    for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):
                        if (az + bz) / 2 > 2.9 or (az + bz) / 2 < -3.3 or max(ax, bx) < 7:
                            bar(bm=extra[p], p=(ax, yy, az), q=(bx, yy, bz), w=.2, mat=SCORCH if k == 0 else METAL, h=.3)
                for k in range(6):
                    broken_pipe(extra[p], (7.2 + k * .9, y + s * 5, 3.55), (7.2 + k * .9, y + s * (.3 + .3 * (k % 3)), 3.55), .08 + .02 * (k % 3), (CORAL, MUST, METAL)[k % 3], 60 + k + p, k % 2 == 0)
                    broken_pipe(extra[p], (7.2 + k * .9, y + s * 5, -3.95), (7.2 + k * .9, y + s * (.2 + .35 * (k % 2)), -3.95), .09, (METAL, CORAL)[k % 2], 80 + k + p)
            else:
                innards(extra[p], poly, y, s, 10 + p)
    for p, s in ((1, -1), (4, 1)):                                   # pipes and cables trailing from the snapped keel
        for k in range(8):
            x, z = 2.5 + (k % 4) * .95, -1.7 + (k // 4) * 3.2
            broken_pipe(extra[p], (x, KEEL_CUT + s * 4, z), (x, KEEL_CUT - s * .4 * (k % 3), z), (.10, .16, .08)[k % 3], (CORAL, METAL, MUST, TURQ)[k % 4], 100 + k + p, k % 3 == 0)
    for p, s in ((5, -1), (6, 1)):                                   # inside of the drum: spokes, coil ends, feed pipes, an inner wall
        D = T(-6.0, DRUM_CUT, 3.2) @ Matrix.Rotation(-math.pi / 2, 4, "X")
        for k in range(18):
            a0, a1 = 2 * math.pi * k / 18, 2 * math.pi * (k + 1) / 18
            sector(extra[p], D, .9, 5.1, a0 + .01, a1 - .01, s * 2.4 - .08, s * 2.4 + .08, METAL if k % 3 else TURQ, 1)
            if k % 2 == 0:
                c = V((math.cos(a0), math.sin(a0), 0))
                bar(extra[p], D @ (c * .9 + V((0, 0, s * 1.2))), D @ (c * 5.1 + V((0, 0, s * 1.2))), .24, DARK if k % 4 else MUST, .5)
            sector(extra[p], D, 3.0, 3.35, a0 + .03, a1 - .03, s * .5 - .4, s * .5 + .4, (CORAL, DARK, METAL)[k % 3], 1)
        lathe(extra[p], D, [(min(s * .1, s * 3), .95), (max(s * .1, s * 3), .95)], [DARK], 18)
        for k in range(6):
            a = 2 * math.pi * k / 6 + .3
            c = V((math.cos(a) * 4.3, math.sin(a) * 4.3, 0))
            broken_pipe(extra[p], D @ (c + V((0, 0, s * 2.4))), D @ (c + V((0, 0, s * (.1 - .35 * (k % 2))))), .14, (CORAL, MUST)[k % 2], 130 + k + p, k % 2 == 0)

    for ob in root.children_recursive:
        bpy.data.objects.remove(ob)
    bpy.data.objects.remove(root)
    wreck = new_root("BorrowedFortune_Wreck")
    pieces = []
    for p in range(1, 8):
        total = extra[p]
        soot_layer(total)
        for _, b in parts[p]:
            tmp = bpy.data.meshes.new("tmp")
            b.to_mesh(tmp)
            b.free()
            total.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        co = np.array([v.co for v in total.verts])
        mid = V((co.min(0) + co.max(0)) / 2)
        tears = [(HULL_CUT, 1), (BAY_CUT, 2), (KEEL_CUT, 4)]
        bmesh.ops.dissolve_degenerate(total, dist=.0005, edges=total.edges)
        bmesh.ops.translate(total, verts=total.verts, vec=-mid)
        mesh = bpy.data.meshes.new(f"Piece_{p:02d}")
        total.to_mesh(mesh)
        total.free()
        mesh.set_sharp_from_angle(angle=math.radians(33))
        for m in MATS:
            mesh.materials.append(m)
        ob = link(bpy.data.objects.new(f"Piece_{p:02d}", mesh), wreck)
        ob.location, pivots[ob] = mid, mid
        lo, hi = np.percentile(co, 1.5, axis=0), np.percentile(co, 98.5, axis=0)
        pts = [q for q in co[::max(1, len(co) // 1500)] if all(lo - .2 <= q) and all(q <= hi + .2)]
        collider(f"Collision_Piece_{p:02d}", ob, pts)
        pieces.append(ob)
    unwrap(wreck)
    export("damage/borrowed_fortune_wreck", wreck)
    tally("wreck", wreck)
    print("CHECK pieces", [(o.name, sum(len(q.vertices) - 2 for q in o.data.polygons), [round(k, 1) for k in o.dimensions]) for o in pieces])

    cam = space(scene, .45)
    key, rim, fill = suns()
    drift = {1: ((7, -15, 2), (14, 10, -16)), 2: ((11, -2, 6), (-8, 12, 9)), 3: ((13, 10, -1), (8, -14, 15)), 4: ((1, 2, 1), (4, 7, -5)), 5: ((-12, 0, 5), (18, 24, 8)), 6: ((-9, 14, -3), (-16, -20, -12)), 7: ((-10, -13, -6), (12, -18, 14))}
    for n, ob in enumerate(pieces, 1):
        d, r = drift[n]
        ob.location = V(ob.location) + V(d)
        ob.rotation_euler = [math.radians(a) for a in r]
    bpy.context.view_layer.update()
    toward(key, (-.70, .18, -.62))
    toward(rim, (.7, -.6, .1))
    fill.data.energy = 1.0
    toward(fill, (-.8, .4, -.2))
    for y, x in ((HULL_CUT - 8, 16), (HULL_CUT + 1, 20), (BAY_CUT + 5, 22)):
        light("Fire", "POINT", 220, (1, .42, .14), (x, y, 1), shadow_soft_size=.5)
    frame_on(cam, pieces, (-.84, .46, -.28), 1.03)
    render("32_wreck")
    if os.environ.get("SHOTS"):
        frame_on(cam, pieces[:3], (-.35, .90, -.25), 1.03)
        render("32b")
        frame_on(cam, pieces[4:6], (.55, -.80, -.25), 1.03)
        render("32c")


if wanted("31_damaged"):
    build_damaged()
if wanted("32_wreck"):
    offset.clear()
    pivots.clear()
    build_wreck()
