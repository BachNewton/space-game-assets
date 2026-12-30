"""Builds the Unspoken Answer damaged, and as a wreck.

Run:  python ../tools/run_blender.py build_damage.py     (after a full build_ship.py)

Writes damage/unspoken_answer_damaged.glb, damage/unspoken_answer_wreck.glb and renders 31 and 32.
The damaged ship is the real exported ship with holes cut through its armour. Behind every hole stand torn decks, frames,
pipes and rooms. It keeps the ship's node names and clips. The wreck is the same ship cut into named pieces.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    SHIP_SOURCE = f.read()
exec(SHIP_SOURCE.split("# ======================== KIT END")[0])
exec("#" + SHIP_SOURCE.split("- energy: textures and force fields")[1].split("# ================================================================ the ship\n")[0])
from mathutils.bvhtree import BVHTree
MATS += [material("Charred composite", (.012, .010, .011), .1, .9), material("Torn alloy", (.13, .12, .13), .9, .5),
         material("Ember", (1.0, .28, .05), glow=3.0), material("Dead light", (.045, .028, .038), .2, .5)]
CHAR, TORN, EMBER, DEAD = range(len(MATS) - 4, len(MATS))


def soot_material(name, seed, stretch=1.0, core=.0, tint=(.006, .006, .006), gain=.010):
    """Soot that thins out from the middle, with streaks."""
    n = 256
    gy, gx = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    r = np.hypot(gx, gy * stretch)
    rag = flow(n, n, 6, seed) * .13 + flow(n, n, 22, seed + 1) * .07
    a = np.clip(1.12 - (r + rag) * 1.25, 0, 1) ** 1.1
    a *= np.clip((1 - np.maximum(np.abs(gx), np.abs(gy))) * 6, 0, 1)
    if core:
        a *= np.clip((r + rag * .5 - core) * 9, 0, 1)
    px = np.empty((n, n, 4), np.float32)
    px[..., :3] = np.array(tint) + gain * np.clip(flow(n, n, 14, seed + 2), 0, 2)[..., None]
    px[..., 3] = a * .93
    img = bpy.data.images.new(name, n, n, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (0, 0, 0), 0, .95)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def soot_edge_material():
    """Soot along a broken edge: dense at the break (v = 0), gone at v = 1, with streaks of uneven length."""
    h, w = 128, 1024
    v, _ = np.meshgrid(np.linspace(0, 1, h), np.arange(w), indexing="ij")
    reach_ = .62 + .16 * flow(1, w, 40, 21)[0] + .10 * flow(1, w, 150, 22)[0]
    a = np.clip(1.08 - v / np.clip(reach_, .25, 1)[None, :] + .10 * flow(h, w, 30, 23), 0, 1) ** 1.2 * np.clip((1 - v) * 5, 0, 1)
    px = np.empty((h, w, 4), np.float32)
    px[..., :3] = .007
    px[..., 3] = a * .94
    img = bpy.data.images.new("Soot along a break", w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material("Soot along a break", (0, 0, 0), 0, .95)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.extension = img, "EXTEND"
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


SOOT_EDGE = soot_edge_material()
SOOT_HOLE, SOOT_SCAR = soot_material("Soot around a breach", 5, 1, .16), soot_material("Beam scar", 9, 3.2)


def soot(parent, name, facet, p, w, h, mat, turn=0.0):
    """A soot patch lying on a facet and trimmed to its outline."""
    q = facet.inv @ Vector(p)
    c, s = math.cos(turn), math.sin(turn)
    pts = [(q.x + x * w / 2 * c - y * h / 2 * s, q.y + x * w / 2 * s + y * h / 2 * c) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    edge_ = inset(facet.pts, .9)
    tags = [0] * 4
    for a, b in zip(edge_, edge_[1:] + edge_[:1]):
        l = math.dist(a, b)
        if l > 1e-6:
            pts, tags = clip(pts, tags, a, ((b[0] - a[0]) / l, (b[1] - a[1]) / l), 0)
    if area(pts) < .5:
        return
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new(facet.fr @ Vector((*k, .13))) for k in pts])
    f.material_index = mat
    for lp, (x, y) in zip(f.loops, pts):
        x, y = x - q.x, y - q.y
        lp[uv].uv = ((x * c + y * s) / w + .5, (-x * s + y * c) / h + .5)
    finish(bm, name, parent)


def slice_out(ob, world_planes, reach):
    """Cuts a convex hole through one mesh: slices along each plane, then removes what lies inside all of them."""
    inv = ob.matrix_world.inverted()
    M3 = ob.matrix_world.to_3x3()
    mid, rad = reach
    planes = [(inv @ co, (M3.transposed() @ no).normalized()) for co, no in world_planes]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    far = lambda f: (min(((ob.matrix_world @ v.co) - mid).length for v in f.verts) > rad and
                     (ob.matrix_world @ f.calc_center_median() - mid).length - max(e.calc_length() for e in f.edges) > rad)
    near = {f for f in bm.faces if not far(f)}
    if not near:
        bm.free()
        return 0
    for co, no in planes:
        geom = list(near) + list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts})
        old = set(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=co, plane_no=no)
        near = {f for f in near if f.is_valid} | (set(bm.faces) - old)
    gone = [f for f in near if all((f.calc_center_median() - co).dot(no) < 1e-4 for co, no in planes)]
    if gone:
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        bm.to_mesh(ob.data)
    bm.free()
    return len(gone)


def under(bm, planes):
    """Trims away whatever lies outside any of these planes."""
    for co, no in planes:
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], dist=1e-4, plane_co=co, plane_no=no, clear_outer=True)


def breach(parent, name, facet, p, r, obs, seed, deep=6.5, soot_size=3.6, shell=None, cold=False):
    """Opens the armour at a point and fills the hole with what a ship is made of."""
    q = random.Random(seed)
    c = facet.inv @ Vector(p)
    h = facet.fr @ T(c.x, c.y, 0)
    if abs(h.col[2].z) < .9:                         # local y runs up the hull
        u = Z.cross(h.col[2].xyz)
        h = basis(u, h.col[2].xyz, h.translation)
    rims = []
    for k, (ox, oy, rr) in enumerate(((0, 0, 1.0), (r * .55, r * .25, .66), (-r * .5, -r * .35, .62))):       # three overlapping ragged holes
        n = 7
        pts = [(ox + rr * r * q.uniform(.72, 1.05) * math.cos(a), oy + rr * r * q.uniform(.72, 1.05) * math.sin(a)) for a in (math.tau * (i + q.uniform(-.2, .2)) / n for i in range(n))]
        hull_pts = [tuple(v) for v in convex(pts)]
        rims.append(hull_pts)
        planes = [(h.translation + h.col[2].xyz * 3, h.col[2].xyz), (h.translation - h.col[2].xyz * 4.2, -h.col[2].xyz)]
        for a, b in zip(hull_pts, hull_pts[1:] + hull_pts[:1]):
            d = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
            planes.append((h @ Vector((*a, 0)), h.to_3x3() @ Vector((d.y, -d.x, 0))))
        total = sum(slice_out(o, planes, (h.translation, r * 1.9)) for o in obs)
    bm = bmesh.new()
    P = lambda x, y, z: h @ Vector((x, y, z))
    R_ = r * 1.35
    shell_ = [(R_ * math.cos(math.tau * i / 10), R_ * math.sin(math.tau * i / 10)) for i in range(10)]
    lo, hi = [P(x, y, -deep) for x, y in shell_], [P(x * 1.05, y * 1.05, -.75) for x, y in shell_]
    bridge(bm, hi, lo, CHAR)                         # soot-blackened surroundings and the last closed bulkhead
    poly(bm, lo, SHADOW)
    gap = 2.9
    levels = [i * gap - .4 for i in range(-3, 4) if abs(i * gap - .4) < R_ * .96]
    for lv in levels:                                # decks, torn back unevenly
        w = math.sqrt(max(.2, R_ ** 2 - lv ** 2))
        m = max(3, round(w * 2 / .9))
        front = [-.9 - q.random() ** 1.5 * 2.6 for _ in range(m + 1)]
        xs = [-w + 2 * w * i / m for i in range(m + 1)]
        top = [Vector((x, lv + .14, z)) for x, z in zip(xs, front)] + [Vector((w, lv + .14, -deep)), Vector((-w, lv + .14, -deep))]
        loft(bm, [[h @ (v - Vector((0, .28, 0))) for v in top], [h @ v for v in top]], BLACK)
        for (x0, z0), (x1, z1) in zip(zip(xs, front), zip(xs[1:], front[1:])):
            a, b = Vector((x0, lv, z0)), Vector((x1, lv, z1))
            box(bm, h @ basis(b - a, Y, (a + b) / 2), ((b - a).length, .16, .34), TORN)
        for i in range(m):                           # joists below, some bent out through the hole
            if i % 2 == 0:
                x = (xs[i] + xs[i + 1]) / 2
                rod(bm, P(x, lv - .32, -deep), P(x + q.uniform(-.1, .1), lv - .32 - q.random() * .3, front[i] + q.uniform(-.2, 1.2)), .07, TORN, 6)
    for i, x in enumerate((-.62 * R_, -.05 * R_, .55 * R_)):    # walls between the decks, with doors and dead lamps
        for a, b in zip(levels, levels[1:]):
            if q.random() < .8 and x * x + max(abs(a), abs(b)) ** 2 < R_ ** 2 * 1.05:
                z0 = -deep * q.uniform(.38, .6)
                box(bm, h @ T(x, (a + b) / 2, (z0 - deep) / 2), (.14, gap - .3, deep + z0), PLUM)
                box(bm, h @ T(x + .5, a + 1.2, -deep + .1), (.95, 2.05, .12), SILVER)
                box(bm, h @ T(x + .5, a + 1.2, -deep + .16), (.78, 1.9, .10), BLACK)
        lp = [P(x + q.uniform(-.2, .2), yy, -1.05) for yy in (-math.sqrt(max(.1, R_ ** 2 - x * x)), -.25 * R_ + q.uniform(-.4, .2))]
        rod(bm, *lp, .15, TORN, 6)                   # a broken hull frame, both stumps
        lp = [P(x + q.uniform(-.2, .2), yy, -1.05) for yy in (math.sqrt(max(.1, R_ ** 2 - x * x)), .35 * R_ + q.uniform(-.2, .4))]
        rod(bm, *lp, .15, TORN, 6)
    for lv in levels[:-1]:                           # what was in the rooms
        for _ in range(3):
            x = q.uniform(-.55, .55) * R_
            sx, sy, sz = q.uniform(.4, 1.0), q.uniform(.4, 1.3), q.uniform(.4, .8)
            box(bm, h @ T(x, lv + .16 + sy / 2, -deep * q.uniform(.6, .85)) @ R(q.uniform(-20, 20), "Y"), (sx, sy, sz), q.choice((PLUM, SILVER, BLACK)))
        box(bm, h @ T(.2 * R_, lv + gap - .22, -deep * .75), (1.4, .08, .3), CABIN if q.random() < .3 and not cold else DEAD)
    under(bm, [(h.translation - h.col[2].xyz * .30, h.col[2].xyz)])        # torn decks and joists stay behind the armour
    for i in range(5):                               # pipes and cables, snapped and sprung outwards
        y, z = q.uniform(-.7, .7) * R_, -q.uniform(1.4, 2.8)
        s = q.choice((-1, 1))
        end = q.uniform(-.30, .45) * r               # they come out through the hole, never through whole plates
        y = max(-.55 * r, min(.55 * r, y))
        pipe(bm, [P(s * R_ * .95, y, z), P(s * end, y, z), P(s * (end - .5), y + q.uniform(-.5, .5), z + q.uniform(.6, 1.7))], q.choice((.06, .09, .14)), q.choice((SILVER, PLUM, BLACK)), 6)
        if q.random() < .6:
            box(bm, h @ T(s * (end - .5), y, z + .6), (.10, .10, .10), TORN if cold else EMBER)
    if shell:                                        # nothing behind the hole may show through the neighbouring facets
        under(bm, [(shell.n[a] * (shell.d[a] - .5), shell.n[a]) for a in shell.n if shell.n[a].dot(facet.n) < .999])
    for rim in rims:                                 # armour bent outwards round the rim, edges still hot
        n = len(rim)
        for i in range(n):
            a, b = Vector((*rim[i], .02)), Vector((*rim[(i + 1) % n], .02))
            if (b - a).length < .5 or any(o is not rim and point_in(o, ((a + b) / 2).xy) for o in rims):
                continue
            m = max(1, round((b - a).length / .8))
            for j in range(m):
                p0, p1 = a.lerp(b, j / m), a.lerp(b, (j + 1) / m)
                away = ((p0 + p1) / 2).normalized()
                tip = (p0 + p1) / 2 + away * q.uniform(-.1, .45) + Vector((0, 0, q.uniform(.15, .85)))
                t = Vector((0, 0, -.16))
                poly(bm, [h @ v for v in (p0, p1, tip)], CHAR)
                poly(bm, [h @ v for v in (p1 + t, p0 + t, tip)], TORN)
                poly(bm, [h @ v for v in (p0 + t, p0, tip)], TORN)
                poly(bm, [h @ v for v in (p1, p1 + t, tip)], TORN)
                if q.random() < .22:
                    rod(bm, h @ (p0 + t), h @ (p1 + t), .035, CHAR if cold else EMBER, 5)
    finish(bm, f"{name}_Inside", parent)
    soot(parent, f"{name}_Soot", facet, h.translation, r * soot_size, r * soot_size, SOOT_HOLE)
    print("BREACH", name, "faces removed", total, "decks", len(levels))
    return h


def convex(pts):
    pts = sorted(pts)

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def point_in(poly_, p):
    return all((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0 for a, b in zip(poly_, poly_[1:] + poly_[:1]))


def swap_lights(ob, share, q, lit):
    """Turns off lit faces: whole windows and strips at a time, because each is its own island of faces."""
    me = ob.data
    slot = {i for i, m in enumerate(me.materials) if m and m.name.split(".")[0] in lit}
    if not slot:
        return
    dead = MATS[DEAD]
    if dead.name not in me.materials:
        me.materials.append(dead)
    di = list(me.materials).index(dead)
    for p in me.polygons:
        if p.material_index in slot and random.Random(hash((q, tuple(round(c / 1.4) for c in p.center)))).random() < share:
            p.material_index = di


# ======================== SHARED CUT END ========================
CELL = (7.2, 4.4)
fore, aft = Shell(FORE, 1.4, 2.6, 1.0, CELL), Shell(AFT, 1.4, 2.6, 1.0, CELL)
waist = Shell(WAIST, 1.4, 2.6, 1.0, CELL)
citadel = Shell(CITADEL, 1.4, 2.6, 1.0, CELL, skip=("Base",))
reactor = Shell(ENGINE_HOUSE, 1.4, 2.6, 1.0, CELL, skip=("Base",))
os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "unspoken_answer.glb"))
SHIP = [o for o in bpy.data.objects if not o.name.startswith("Icosphere")]
top = next(o for o in SHIP if o.parent is None)
for o in list(SHIP):                                 # bodies shared by several objects must not be cut together
    if o.type == "MESH" and o.data.users > 1:
        o.data = o.data.copy()
    if o.animation_data:
        o.animation_data.action = None
        for t in o.animation_data.nla_tracks:
            t.mute = True
bpy.context.view_layer.update()
SOLID = [o for o in SHIP if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_", "BayField"))]
BY = {m.name.split(".")[0]: m for m in MATS}         # the import brings its own copies of the materials
for o in SHIP:
    if o.type == "MESH":
        for i, m in enumerate(o.data.materials):
            if m and m.name.split(".")[0] in BY:
                o.data.materials[i] = BY[m.name.split(".")[0]]
whole = [(o, o.data.copy()) for o in SOLID]          # kept for the wreck

SPOTS = [("Breach_Prow", fore, "ProwTopStbd", (-5.5, -21.5, 5), 3.0), ("Breach_Stern", aft, "TopStbd", (-6.0, 26.5, 5), 3.9),
         ("Breach_Citadel", citadel, "Stbd", (-2.6, -6.0, 9.4), 2.1), ("Breach_Flank", aft, "FlankPort", (13.4, 39.8, -.6), 2.0), ("Breach_Keel", aft, "BellyStbd", (-6.5, 27, -5), 3.4)]
for i, (name, sh, f, p, r) in enumerate(SPOTS):
    breach(top, name, sh.facets[f], p, r, SOLID, 31 + i, deep=4.2 if "Citadel" in name else 6.0, shell=sh)
for i, (sh, f, p, w, h, a) in enumerate(((fore, "TopStbd", (-13, -5, 4), 17, 5, .5), (fore, "ProwTopStbd", (1.5, -35, 3), 12, 3.4, -.4), (aft, "TopStbd", (-3, 40, 6), 15, 4.5, .3), (citadel, "Brow", (2, -19, 11), 8, 3, .9),
                                          (waist, "TopStbd", (-10, 12, 4), 9, 3, 1.2), (fore, "ProwFlankPort", (11.5, -29, 1), 12, 3.4, .1), (aft, "FlankPort", (14, 30, 1), 11, 3.2, -.2), (fore, "BellyStbd", (-9, -3, -5), 14, 5, .6))):
    soot(top, f"Scar_{i + 1}", sh.facets[f], p, w, h, SOOT_SCAR, a)
LIT = {"Guide light", "Cabin light", "Drive emitter"}
for o in SOLID:
    c = sum((o.matrix_world @ Vector(b) for b in o.bound_box), Vector()) / 8
    share = .92 if c.y > 19 else .45 if o.name.startswith(("Citadel", "Fore", "JointFrames")) else .3
    if "Airlock" in o.name or "Hangar" in o.name:
        share = .15
    if o.name.startswith("GuidePulse"):
        share = 1 if c.y > 3 or o.name[-1] in "13579" else 0
    swap_lights(o, share, 3, LIT)
new = [o for o in top.children_recursive if o not in SHIP]
unwrap(new)
bpy.context.view_layer.update()
EVERY = [top, *top.children_recursive]
CLIP_NAMES = sorted({t.name for o in EVERY if o.animation_data for t in o.animation_data.nla_tracks})


def write(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    was = {o: o.hide_render for o in objects}
    for o in objects:
        o.hide_render = False
        o.select_set(True)
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = False
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, path), export_format="GLB", use_selection=True, export_apply=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=False)
    for o in objects:
        o.hide_render = was[o]
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = True


write("damage/unspoken_answer_damaged.glb", EVERY)
drawn = [o for o in EVERY if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_"))]
print("DAMAGED triangles", count_tris(drawn), "materials", len({m.name for o in drawn for m in o.data.materials if m}), "clips", len(CLIP_NAMES))
stamp("damaged")
LIGHTS, cam = space_scene()
for o in EVERY:
    if o.name.startswith(("Collision_", "Trigger_", "BayField")):
        o.hide_render = True
HULL = [p for s in (fore, waist, aft, citadel, reactor) for _, p in s.verts]
glows = [lamp("Fire", sh.facets[f].fr @ (sh.facets[f].inv @ Vector(p)) - sh.n[f] * 2.6, 420, (1, .45, .18), .5) for _, sh, f, p, _ in SPOTS]
shoot(cam, LIGHTS, (-.80, -.62, .72), Z, .92, HULL)
render("31_damaged")
if "SHIP_FAST" in os.environ:
    a = sum((Vector(p) for _, _, _, p, _ in SPOTS[1:2]), Vector())
    cam.data.lens = 40
    eye = a + Vector((-7, -10, 17))
    cam.matrix_world = basis((a - eye).cross(Z), eye - a, eye)
    render("test_breach")
    cam.data.lens = 50
for o in glows:
    bpy.data.objects.remove(o)

# ================================================================ the wreck
for o, me in whole:
    o.data = me
CUTS = [("bow", (0, -29.5, 0), (.12, 1, .16)), ("mid", (0, 2.2, 0), (0, 1, 0)), ("tail", (0, 20.2, 0), (-.06, 1, .10)), ("blade", (-7.0, 0, 0), (1, .10, .18))]
CUT = {n: (Vector(p), Vector(d).normalized()) for n, p, d in CUTS}
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
skin = bm.faces.layers.int.new("skin")
index = {m.name: i for i, m in enumerate(MATS)}
for o, me in whole:
    if o.name.startswith("GuidePulse"):
        continue
    mw = o.matrix_world
    base = [bm.verts.new(mw @ v.co) for v in me.vertices]
    uvs = me.uv_layers[0].data if me.uv_layers else None
    flip = mw.to_3x3().determinant() < 0
    slots = [index.get(m.name.split(".")[0], SHADOW) if m else SHADOW for m in me.materials]
    for p in me.polygons:
        ls = list(p.loop_indices)
        try:
            f = bm.faces.new([base[me.loops[i].vertex_index] for i in ls])
        except ValueError:
            continue
        f.material_index = slots[p.material_index]
        f[skin] = int(o.name.startswith(("Fore_", "Aft_", "Waist_", "Citadel_", "ReactorHouse_", "FTLDoor_")) and not any(k in o.name for k in ("Actuator", "HingeMount")))
        if uvs:
            for lp, i in zip(f.loops, ls):
                lp[uv].uv = uvs[i].uv
        if flip:
            f.normal_flip()
q = random.Random(12)
for n, (co, no) in CUT.items():
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-4, plane_co=co, plane_no=no)
side_of = lambda n, p: (p - CUT[n][0]).dot(CUT[n][1])


def piece_of(p):
    if citadel.inside(p, -1.4) and p.z > 4.2 and not fore.inside(p, .7):
        return 3
    if side_of("tail", p) > 0:
        return 6 if side_of("blade", p) > 0 else 7
    if side_of("mid", p) > 0:
        return 5
    if side_of("bow", p) < 0:
        return 1
    return 2 if side_of("blade", p) > 0 else 4


NAMES = {1: "Bow", 2: "Hangar", 3: "Citadel", 4: "ForeBlade", 5: "DriveChamber", 6: "Stern", 7: "AftBlade"}
groups = {i: [] for i in NAMES}
for f in bm.faces:
    c = f.calc_center_median()
    i = piece_of(c)
    near = min(abs(side_of(n, c)) for n in CUT) if i != 3 else 9
    if near < 3.2 and f.calc_area() < 34 and q.random() < .42 * (1 - near / 3.2):       # plates torn away along the breaks
        continue
    if MATS[f.material_index].name in LIT and q.random() < .97:
        f.material_index = DEAD
    groups[i].append(f)
wreck = new_empty("UnspokenAnswerWreck", None, size=6)
REGION = {1: [(fore, [("bow", 1)])], 2: [(fore, [("bow", -1), ("mid", 1), ("blade", -1)])], 4: [(fore, [("bow", -1), ("mid", 1), ("blade", 1)])], 3: [(citadel, [])],
          5: [(waist, [])], 6: [(aft, [("tail", -1), ("blade", -1)]), (reactor, [("blade", -1)])], 7: [(aft, [("tail", -1), ("blade", 1)])]}
FACES = {1: ["bow"], 2: ["bow", "mid", "blade"], 4: ["bow", "mid", "blade"], 5: ["mid", "tail"], 6: ["tail", "blade"], 7: ["tail", "blade"], 3: []}


def structure(bm, shell, limits, n, q, dep=8.0):
    """Decks, frames, walls and pipes behind one break, trimmed to the hull's real cross-section there."""
    co, no = CUT[n]
    sign = dict(limits)[n]
    into = -no * sign
    up = (Z - into * into.z).normalized()
    F = basis(up.cross(into), into, co)              # local x across, y up, z into the piece
    pts, tags = [(-90, -90), (90, -90), (90, 90), (-90, 90)], [0] * 4
    halves = [(shell.n[a], shell.d[a] - 1.3) for a in shell.n] + [(CUT[m][1] * s, (CUT[m][1] * s).dot(CUT[m][0]) - .4) for m, s in limits if m != n]
    for nn_, d in halves:                            # half planes of the hull in the plane of the break
        v = F.to_3x3().transposed() @ nn_
        l = math.hypot(v.x, v.y)
        if l < 1e-4:
            continue
        w = (d - nn_.dot(F.translation)) / l
        a = (v.x / l * w, v.y / l * w)
        pts, tags = clip(pts, tags, a, (-v.y / l, v.x / l), 0)
        if len(pts) < 3:
            return
    if area(pts) < 8:
        return
    at = lambda p, z: F @ Vector((*p, z))
    for z in (1.0, 4.4 if dep > 5 else 2.4):                             # ring frames
        inn = inset(pts, 1.0)
        if inn and len(inn) == len(pts):
            for a, b, c, d in zip(pts, pts[1:] + pts[:1], inn, inn[1:] + inn[:1]):
                for zz, order in ((z, 1), (z + .4, -1)):
                    poly(bm, [at(v, zz) for v in (a, b, d, c)][::-order], TORN)
                poly(bm, [at(c, z), at(d, z), at(d, z + .4), at(c, z + .4)], SILVER)
    if dep > 5:                                      # a shallow break leaves what stands behind it in view
        poly(bm, [at(p, dep) for p in pts][::-1], SHADOW)
    span = lambda y: [t for t in (row(pts, y))]
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    y = math.ceil(y0 / 2.9) * 2.9
    while y < y1 - .3:
        r_ = row(pts, y)
        if r_ and r_[1] - r_[0] > 2.5:
            m = max(2, round((r_[1] - r_[0]) / 2.2))
            xs = [r_[0] + (r_[1] - r_[0]) * i / m for i in range(m + 1)]
            fr = [q.uniform(-1.6, 2.6) for _ in xs]
            loop_ = [(x, z) for x, z in zip(xs, fr)] + [(xs[-1], dep), (xs[0], dep)]
            loft(bm, [[F @ Vector((x, y - .15, z)) for x, z in loop_], [F @ Vector((x, y + .15, z)) for x, z in loop_]], BLACK)
            for i in range(m):
                a, b = Vector((xs[i], y, fr[i])), Vector((xs[i + 1], y, fr[i + 1]))
                box(bm, F @ basis(b - a, Y, (a + b) / 2), ((b - a).length, .14, .40), TORN)
                if q.random() < .55:                 # a wall up to the next deck, and what was in the room
                    r2_ = row(pts, y + 2.8)
                    if r2_ and r2_[0] < xs[i] < r2_[1]:
                        z0 = q.uniform(1.5, 4.0) * dep / 8
                        box(bm, F @ T(xs[i], y + 1.45, (z0 + dep) / 2), (.14, 2.6, dep - z0), PLUM)
                        box(bm, F @ T(xs[i] + .9, y + 1.15, dep - .1), (.9, 2.0, .12), SILVER)
                if q.random() < .5:
                    s = q.uniform(.5, 1.1)
                    box(bm, F @ T((xs[i] + xs[i + 1]) / 2, y + .15 + s / 2, q.uniform(3.2, 6.5) * dep / 8) @ R(q.uniform(-25, 25), "Y"), (s, s, s * 1.3), q.choice((PLUM, SILVER, BLACK)))
        y += 2.9
    for p in pts:                                    # longerons at the corners, snapped at different lengths
        p = Vector(p) * .96
        rod(bm, at(p, dep), at(p, -q.uniform(.4, 3.0)), .28, SILVER, 8)
    c = Vector((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)))
    for _ in range(9):
        p = c + (Vector(q.choice(pts)) - c) * q.uniform(.15, .75)
        z = -q.uniform(-.8, 1.6)
        pipe(bm, [at(p, dep), at(p, z), at(p + Vector((q.uniform(-.9, .9), q.uniform(-.9, .9))), z - q.uniform(.5, 1.6))], q.choice((.09, .13, .2)), q.choice((PLUM, SILVER, BLACK)), 6)


def row(pts, y):
    """Where a horizontal line crosses a convex outline."""
    xs = [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(pts, pts[1:] + pts[:1]) if (a[1] - y) * (b[1] - y) < 0]
    return (min(xs), max(xs)) if len(xs) > 1 else None


SOOT_REACH = 7.0
center = Vector((0, 0, 1))
PIECES = []
for i, name in NAMES.items():
    keep = set(groups[i])
    b2 = bm.copy()
    b2.faces.ensure_lookup_table()
    bm.faces.index_update()
    ids = {f.index for f in keep}
    bmesh.ops.delete(b2, geom=[f for k, f in enumerate(b2.faces) if k not in ids], context="FACES")
    if i == 5:                                       # the blast tore out the bulkhead behind the coils
        out_ = [f for f in b2.faces if abs(f.normal.y) > .85 and f.calc_center_median().y > 16.6 and f.calc_area() > .8]
        print("BULKHEAD faces torn out", len(out_), "area", round(sum(f.calc_area() for f in out_), 1))
        bmesh.ops.delete(b2, geom=out_, context="FACES")
    pts = []
    for sh, limits in REGION[i]:
        ns, ds = dict(sh.n), dict(sh.d)
        for m, s in limits:
            ns[m], ds[m] = CUT[m][1] * s, (CUT[m][1] * s).dot(CUT[m][0])
        pts.append([p for _, p in corners_of(ns, ds)])
    flat_ = [p for g in pts for p in g]
    piv = sum(flat_, Vector()) / len(flat_)
    e = new_empty(f"Piece_{i:02d}", wreck, T(*piv), 3)
    bmesh.ops.translate(b2, verts=b2.verts, vec=-piv)
    sm = bmesh.new()                                 # soot on the plating beside the breaks, fading with distance
    suv = sm.loops.layers.uv.new("UVMap")
    layer = b2.faces.layers.int["skin"]
    for f in b2.faces:
        if not f[layer] or i == 3 or MATS[f.material_index].name in LIT:
            continue
        if min(abs(side_of(n, v.co + piv)) for n in FACES[i] for v in f.verts) > SOOT_REACH:
            continue
        c = f.calc_center_median() + piv
        n = min(FACES[i], key=lambda n: abs(side_of(n, c)))
        along = f.normal.cross(CUT[n][1])
        if along.length < .25:                       # faces lying in the break itself
            continue
        along.normalize()
        g = sm.faces.new([sm.verts.new(v.co + f.normal * .02) for v in f.verts])
        g.material_index = SOOT_EDGE
        for lp in g.loops:
            p = lp.vert.co + piv
            lp[suv].uv = (min(max(p.dot(along) / 70 + .5, 0), 1), abs(side_of(n, p)) / SOOT_REACH)
    if len(sm.faces):
        finish(sm, f"Piece_{i:02d}_Soot", e)
    else:
        sm.free()
    finish(b2, f"Piece_{i:02d}_{name}", e)
    s2 = bmesh.new()
    for sh, limits in REGION[i]:
        if sh in (reactor,):
            continue
        lim = limits if i != 5 else [("mid", -1), ("tail", 1)]
        if i == 5:                                   # the drive chamber keeps its own machinery: only a frame and pipes at each end
            for n in ("mid", "tail"):
                co, no = CUT[n]
                for t, p in waist.verts:
                    p = waist.inner(t, 2.2)
                    s_ = 1 if n == "tail" else -1
                    end = Vector((p.x, co.y - s_ * 1.0, p.z))
                    rod(s2, end, end + Vector((q.uniform(-.4, .4), s_ * q.uniform(1.5, 4), q.uniform(-.4, .4))), .3, TORN, 8)
            structure(s2, waist, lim, "tail", q, 3.0)
            continue
        for n in FACES[i]:
            structure(s2, sh, lim, n, q)
    if i == 3:                                       # the citadel's torn foot: deck edges and lift shafts
        ring_ = [p for t, p in citadel.verts if "Base" in t]
        mid_ = sum(ring_, Vector()) / len(ring_)
        ring_.sort(key=lambda p: math.atan2(p.y - mid_.y, p.x - mid_.x))
        for z in (5.2, 8.2):
            sc = .90 if z < 6 else .80
            pr = [mid_ + (p - mid_) * sc * q.uniform(.9, 1) for p in ring_]
            loft(s2, [[Vector((p.x, p.y, z - .15)) for p in pr], [Vector((p.x, p.y, z + .15)) for p in pr]], BLACK)
        for _ in range(16):
            p = mid_ + (q.choice(ring_) - mid_) * q.uniform(.15, .8)
            rod(s2, (p.x, p.y, 8), (p.x + q.uniform(-.4, .4), p.y + q.uniform(-.4, .4), q.uniform(1.5, 4)), q.choice((.12, .2, .32)), q.choice((SILVER, TORN, PLUM)), 6)
    if len(s2.faces):
        bmesh.ops.translate(s2, verts=s2.verts, vec=-piv)
        finish(s2, f"Piece_{i:02d}_Structure", e)
    else:
        s2.free()
    for k, g in enumerate(pts):
        collision(f"Piece_{i:02d}" + (f"_{k + 1}" if k else ""), e, [p - piv for p in g])
    away = (piv - center)
    away = Vector((away.x * .95, away.y * .42, away.z * .9))
    if i == 3:
        away = Vector((3, -5, 15))
    if i == 5:
        away = Vector((2, 1, -7))
    e.matrix_basis = T(*(piv + away)) @ R(q.uniform(-16, 16), "X") @ R(q.uniform(-14, 14), "Y") @ R(q.uniform(-13, 13), "Z")
    PIECES.append(e)
bm.free()
WRECK = [wreck, *wreck.children_recursive]
unwrap(WRECK)
bpy.context.view_layer.update()
for o in WRECK:
    o.select_set(False)
write("damage/unspoken_answer_wreck.glb", WRECK)
drawn = [o for o in WRECK if o.type == "MESH" and not o.name.startswith("Collision_")]
print("WRECK triangles", count_tris(drawn), "pieces", {o.name: count_tris(o.children) for o in PIECES}, "materials", len({m.name for o in drawn for m in o.data.materials}))
stamp("wreck")
for o in EVERY:
    o.hide_render = True
shoot(cam, LIGHTS, (-.72, -.80, .50), Z, .94, bounds(WRECK))
eye = cam.matrix_world.translation
for e in PIECES:                                     # work lights on the torn ends, so the decks inside can be read
    at = e.matrix_basis.translation
    lamp("Salvage light", at + (eye - at).normalized() * 17 - Z * 5, 9000, (1, .80, .66), 2)
render("32_wreck")
print("BUILD OK")
