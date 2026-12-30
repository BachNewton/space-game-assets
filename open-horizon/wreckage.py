"""Tools for broken ships: ragged breaches with real decks, frames and pipes behind them, soot, and dead lights.
Used by build_damage.py and build_space.py."""
from kit import *  # noqa: F403
from mathutils import noise

BURNT = []                                                           # slot of the burnt metal material, set by prepare()


def prepare():
    BURNT.clear()
    MATS.append(material("Burnt structure", (.060, .045, .036), metallic=.35, rough=.72))
    BURNT.append(len(MATS) - 1)
    n = 256                                                          # soot: dense in the middle, ragged and gone at the rim
    gy, gx = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    r, a = np.hypot(gx, gy), np.arctan2(gy, gx)
    rng = np.random.default_rng(4)
    rag = sum(np.sin(k * a + rng.random() * 6.3) / k for k in range(3, 19)) * .10
    grain = veils(n, n, 9, 4, .3)
    alpha = np.clip(1.25 - (r + rag * r) * 1.45, 0, 1) ** 1.2 * (.74 + .26 * grain) * np.clip((1 - r) * 6, 0, 1) * .93
    slot = energy("Soot", alpha, 0, (.014, .011, .010), (.014, .011, .010))
    BURNT.append(slot)


def full(ob):
    """Gives a mesh every material slot, in palette order, so pieces can be cut and joined without mixing colors."""
    names = {m.name: i for i, m in enumerate(MATS)}
    me = ob.data
    table = np.array([names.get(m.name, names.get(m.name.split(".")[0], 0)) if m else 0 for m in me.materials] or [0])
    idx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", idx)
    me.materials.clear()
    for m in MATS:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", table[np.clip(idx, 0, len(table) - 1)])
    return ob


def slim(ob):
    """Drops unused material slots."""
    me = ob.data
    idx = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", idx)
    used = sorted(set(idx.tolist()))
    mats = [me.materials[i] for i in used]
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.searchsorted(used, idx).astype(np.int32))
    return ob


def tidy(ob):
    """Merges the flat slivers that cutting leaves behind."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0008)
    bmesh.ops.dissolve_limit(bm, angle_limit=rad(1.2), use_dissolve_boundaries=False, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"})
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def loose(bm, name="Temp"):
    """Unparented object from a bmesh, carrying every slot."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def blast(at, size, seed, mat=None, rag=.34, detail=3):
    """Ragged closed blob, used to cut a breach."""
    bm = bmesh.new()
    geo = bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    for v in geo["verts"]:
        k = 1 + rag * noise.noise(v.co * 2.3 + Vector((seed * 7.1, 0, 0))) + rag * .7 * noise.noise(v.co * 5.5 + Vector((0, seed * 3.3, 0)))
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) * k + Vector(at)
    for f in bm.faces:
        f.material_index = BURNT[0] if mat is None else mat
    return loose(bm, "Blast")


def slab(y0, y1, x0, x1, z0, z1, seed, rag=1.5, m=None):
    """Box whose fore and aft faces are torn; used to break a hull across."""
    bm = bmesh.new()
    n = 14
    faces = []
    grid = []
    for y in (y0, y1):
        grid.append([[bm.verts.new((x0 + (x1 - x0) * i / n, y + (rag * noise.noise(Vector((i * .9, j * .9, seed + y))) + rag * .9 * noise.noise(Vector((i * 2.1, j * 2.1, seed + y + 9))) if abs(y) < 200 else 0),
                                   z0 + (z1 - z0) * j / n)) for j in range(n + 1)] for i in range(n + 1)])
    a, b = grid
    for i in range(n):
        for j in range(n):
            faces.append(bm.faces.new((a[i][j], a[i + 1][j], a[i + 1][j + 1], a[i][j + 1])))
            faces.append(bm.faces.new((b[i][j], b[i][j + 1], b[i + 1][j + 1], b[i + 1][j])))
    rim = [(i, 0) for i in range(n)] + [(n, j) for j in range(n)] + [(i, n) for i in range(n, 0, -1)] + [(0, j) for j in range(n, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        faces.append(bm.faces.new((a[i][j], b[i][j], b[k][l], a[k][l])))
    for f in faces:
        f.material_index = BURNT[0]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if m:
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return loose(bm, "Slab")


def boolean(ob, cutter, op="DIFFERENCE"):
    """Applies an exact boolean. ob keeps its place; both need full() slots."""
    mod = ob.modifiers.new("Cut", "BOOLEAN")
    mod.object, mod.operation, mod.solver = cutter, op, "EXACT"
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = me
    if not old.users:
        bpy.data.meshes.remove(old)
    return ob


def hollow(ob, y, depth):
    """Pushes the solid cap left by a cut at y back into the hull, so the decks and frames behind the break can be seen."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    caps = [f for f in bm.faces if f.material_index == BURNT[0] and abs(f.calc_center_median().y - y) < 4]
    if caps:
        new = bmesh.ops.extrude_face_region(bm, geom=caps)["geom"]
        bmesh.ops.delete(bm, geom=caps, context="FACES")
        vs = [g for g in new if isinstance(g, bmesh.types.BMVert)]
        mid = sum((v.co for v in vs), Vector()) / len(vs)
        for v in vs:
            v.co = Vector((mid.x + (v.co.x - mid.x) * .90, v.co.y + depth, mid.z + (v.co.z - mid.z) * .90))
        bm.to_mesh(ob.data)
    bm.free()


def drop(*obs):
    for o in obs:
        me = o.data
        bpy.data.objects.remove(o)
        if me and not me.users:
            bpy.data.meshes.remove(me)


def copy(ob):
    new = bpy.data.objects.new("Copy", ob.data.copy())
    bpy.context.collection.objects.link(new)
    new.matrix_world = ob.matrix_world.copy()
    return new


def structure(x0, x1, y0, y1, z0, z1, seed, floor=0.0):
    """What a hull is made of: decks every three metres, cross frames, corridor walls, pipes and cable trays."""
    rng = random.Random(seed)
    bm = bmesh.new()
    zs = [floor + 3 * k for k in range(-6, 7) if z0 < floor + 3 * k < z1]
    for z in zs:
        block(bm, x0, x1, y0, y1, z - .14, z + .05, SHELL)
        y = y0
        while y < y1 - .1:                                           # floor plates: scorched, missing, a few still clean
            e, m = min(y + rng.uniform(1.6, 3.0), y1), rng.choice((TAN, TAN, BURNT[0], BURNT[0], None))
            if m is not None:
                block(bm, x0, x1, y + .03, e - .03, z + .055, z + .10, m)
            y = e
        for k in range(int((x1 - x0) / 1.8)):                         # joists under the deck
            x = x0 + .9 + k * 1.8
            block(bm, x - .07, x + .07, y0, y1, z - .46, z - .145, BURNT[0])
        for k in range(3):                                           # pipes and trays below the joists
            x, r = rng.uniform(x0, x1), rng.choice((.10, .14, .20))
            rod(bm, (x, y0, z - .72), (x, y1, z - .72), r, rng.choice((SHELL, GOLD, TAN)), 8)
        x = (x0 + x1) / 2 + rng.uniform(-.8, .8)                     # corridor walls
        for d in (-.95, .95):
            y = y0
            while y < y1 - .1:                                       # wall panels between studs, torn to different heights
                e, m = min(y + rng.uniform(1.2, 2.2), y1), rng.choice((WHITE, SHELL, BURNT[0], BURNT[0], None))
                if m is not None:
                    block(bm, x + d - .06, x + d + .06, y + .05, e - .05, z + .10, z + rng.choice((2.5, 2.5, 1.7, 1.0)), m)
                y = e
    y = y0 + rng.uniform(.6, 1.4)
    while y < y1:                                                    # cross frames
        for x in (x0 + k * 3.1 for k in range(int((x1 - x0) / 3.1) + 1)):
            block(bm, x - .13, x + .13, y - .16, y + .16, z0, z1, BURNT[0])
        for z in zs:
            block(bm, x0, x1, y - .10, y + .10, z - .62, z - .14, BURNT[0])
        y += 2.7
    return loose(bm, "Structure")


def fill(hull, cutter, box_, seed, floor=0.0, shrink=.965):
    """Structure that shows inside a breach: kept only where it lies within both the hull and the cut."""
    st = structure(*box_, seed, floor)
    bm = bmesh.new()
    bm.from_mesh(cutter.data)
    c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    for v in bm.verts:                                               # torn back unevenly from the skin
        d = v.co - c
        v.co = c + d * (.90 + .24 * noise.noise(v.co * .9 + Vector((seed, 3, 1))))
    inner = loose(bm, "Inner")
    skin = copy(hull)
    m = skin.matrix_world.copy()
    skin.data.transform(m)
    skin.matrix_world = Matrix()
    w = [v.co.copy() for v in skin.data.vertices]
    lo, hi = Vector([min(p[i] for p in w) for i in range(3)]), Vector([max(p[i] for p in w) for i in range(3)])
    mid = (lo + hi) / 2
    for v in skin.data.vertices:
        v.co = Vector((mid.x + (v.co.x - mid.x) * shrink, v.co.y, mid.z + (v.co.z - mid.z) * shrink))
    out = loose(bmesh.new(), "Fill")
    parts = split_loose(st)
    joined = bmesh.new()
    for p in parts:                                                  # each beam on its own: exact cuts need clean solids
        boolean(p, inner, "INTERSECT")
        if len(p.data.polygons):
            boolean(p, skin, "INTERSECT")
        joined.from_mesh(p.data)
    joined.to_mesh(out.data)
    joined.free()
    drop(inner, skin, *parts)
    return tidy(out)


def split_loose(ob):
    """Groups disjoint solids so that overlapping ones never share an object."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen, islands = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for q in e.link_faces:
                    if q.index not in seen:
                        seen.add(q.index)
                        stack.append(q)
        co = [v.co for g in isl for v in g.verts]
        islands.append((isl, [min(c[i] for c in co) for i in range(3)], [max(c[i] for c in co) for i in range(3)]))
    groups = []
    for isl, lo, hi in islands:
        for g in groups:
            if all(any(hi[i] < l[i] - .001 or lo[i] > h[i] + .001 for i in range(3)) for _, l, h in g):
                g.append((isl, lo, hi))
                break
        else:
            groups.append([(isl, lo, hi)])
    out = []
    for g in groups:
        new = bmesh.new()
        for isl, _, _ in g:
            vs = {}
            for f in isl:
                for v in f.verts:
                    if v.index not in vs:
                        vs[v.index] = new.verts.new(v.co)
                nf = new.faces.new([vs[v.index] for v in f.verts])
                nf.material_index = f.material_index
        out.append(loose(new, "Part"))
    bm.free()
    drop(ob)
    return out


def soot(obs, at, normal, radius, name="Soot", lift=.05):
    """Dark burn laid over every face near a breach, fading to nothing at its edge."""
    n = Vector(normal).normalized()
    m, _ = axis_frame(Vector((0, 0, 0)), n)
    ex, ez = m.col[0].to_3d(), m.col[2].to_3d()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    at = Vector(at)
    for ob in obs:
        mw = ob.matrix_world
        nm = mw.to_3x3()
        for p in ob.data.polygons:
            if p.material_index == BURNT[0] or (nm @ p.normal).normalized().dot(n) < .05:
                continue
            co = [mw @ ob.data.vertices[i].co for i in p.vertices]
            if min(max(abs((c - at).dot(ex)) for c in co), max(abs((c - at).dot(ez)) for c in co)) > radius * 3:
                continue
            q = [((c - at).dot(ex) / radius, (c - at).dot(ez) / radius) for c in co]
            if min(a for a, _ in q) > 1 or max(a for a, _ in q) < -1 or min(b for _, b in q) > 1 or max(b for _, b in q) < -1:
                continue
            if min((c - at).dot(n) for c in co) < -radius * 1.2:
                continue
            f = bm.faces.new([bm.verts.new(c + (nm @ p.normal).normalized() * lift) for c in co])
            f.material_index = BURNT[1]
            for loop, (a, b) in zip(f.loops, q):
                loop[uv].uv = (a * .5 + .5, b * .5 + .5)
    ob = loose(bm, name)
    ob["keep_uv"] = True
    return ob


def deepen(ob, at, normal, reach, depth, grow=1.12):
    """Pushes the wall of a breach back behind the skin, so decks and frames stand free in front of it."""
    n, at = Vector(normal).normalized(), Vector(at)
    mw, back = ob.matrix_world, ob.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for v in bm.verts:
        d = mw @ v.co - at
        if d.length < reach and v.link_faces and all(f.material_index == BURNT[0] for f in v.link_faces):
            q = d.dot(n)
            v.co = back @ (at + (d - n * q) * grow + n * (q - depth))
    bm.to_mesh(ob.data)
    bm.free()


def shards(obs, at, normal, radius, count, seed):
    """Bent plates rooted in the torn edge of a breach: each starts where the skin around the hole really is."""
    from mathutils.bvhtree import BVHTree
    rng = random.Random(seed)
    at, n = Vector(at), Vector(normal).normalized()
    vs, fs = [], []
    for ob in obs:
        k = len(vs)
        vs += [ob.matrix_world @ v.co for v in ob.data.vertices]
        fs += [([k + i for i in p.vertices], p.material_index) for p in ob.data.polygons]
    skin = BVHTree.FromPolygons(vs, [f for f, _ in fs])
    m, _ = axis_frame(Vector((0, 0, 0)), n)
    ex, ez = m.col[0].to_3d(), m.col[2].to_3d()
    bm = bmesh.new()
    for i in range(count):
        a = 2 * math.pi * (i + rng.random() * .6) / count
        out = ex * math.cos(a) + ez * math.sin(a)
        base = None
        for k in range(8, 34):
            hit, nn, idx, _ = skin.ray_cast(at + out * radius * k / 20 + n * 6, -n, 6 + radius)
            if hit and fs[idx][1] != BURNT[0] and nn.dot(n) > .25:
                base = hit
                break
        if base is None:
            continue
        side = n.cross(out)
        w, long = rng.uniform(.35, .95), rng.uniform(.8, 1.9)
        rows = []
        for k in range(4):                                           # curls outward as it leaves the skin
            u = k / 3
            c = base + out * .12 - n * .08 + n * long * u - out * long * .30 * math.sin(math.pi * u * .6)
            ww = w * (1 - .72 * u) * rng.uniform(.8, 1.1)
            rows.append([c - side * ww, c + side * ww, c + side * ww - out * .07, c - side * ww - out * .07])
        color = rng.choice((WHITE, TAN, BURNT[0]))
        loft(bm, rows, lambda i, k: BURNT[0] if k in (2, 3) else color)
    return loose(bm, "Shards")


def cables(at, normal, radius, count, seed, long=.55):
    """Snapped pipes and cables that reach out of a breach from the structure inside."""
    rng = random.Random(seed)
    at, n = Vector(at), Vector(normal).normalized()
    m, _ = axis_frame(Vector((0, 0, 0)), n)
    ex, ez = m.col[0].to_3d(), m.col[2].to_3d()
    bm = bmesh.new()
    for i in range(count):
        a, r = rng.uniform(0, 6.28), rng.uniform(.25, .75) * radius
        p = at + (ex * math.cos(a) + ez * math.sin(a)) * r - n * radius * .65
        d, thick, mat = n.copy(), rng.choice((.05, .07, .13)), rng.choice((GOLD, DARK, TAN, SHELL))
        for k in range(rng.randint(4, 6)):
            q = p + d * long * (1.4 if k == 0 else 1)
            rod(bm, p, q, thick, mat, 4)
            p = q
            d = (d + Vector([rng.uniform(-.5, .5) for _ in range(3)])).normalized()
    return loose(bm, "TornPipes")


def islands(ob, wanted=lambda f: True):
    """Connected groups of faces, joined where corners share a place (imported meshes split them)."""
    root_ = {}

    def find(k):
        while root_.setdefault(k, k) != k:
            root_[k] = root_[root_[k]]
            k = root_[k]
        return k
    me = ob.data
    key = lambda i: tuple(round(c, 3) for c in me.vertices[i].co)
    faces = [p for p in me.polygons if wanted(p)]
    for p in faces:
        ks = [key(i) for i in p.vertices]
        for k in ks[1:]:
            root_[find(k)] = find(ks[0])
    out = {}
    for p in faces:
        out.setdefault(find(key(p.vertices[0])), []).append(p.index)
    return list(out.values())


def dim(ob, keep, seed=0, slots=None):
    """Turns lights off, compartment by compartment; every lamp or window is wholly lit or wholly dark. keep(p) is the chance that one at p still burns."""
    mw, me = ob.matrix_world, ob.data
    for group in islands(ob, lambda p: p.material_index in (slots or (CABIN, DRIVE))):
        c = mw @ (sum((me.polygons[i].center for i in group), Vector()) / len(group))
        cell = (round(c.x / 5), round(c.y / 3.2), round(c.z / 3), seed)
        if random.Random(str(cell)).random() > keep(c):
            for i in group:
                me.polygons[i].material_index = DARK


def join(obs, name, parent=None, origin=(0, 0, 0)):
    """One object from many, with its own pivot. Soot keeps its texture coordinates in the first map."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for ob in obs:
        me = ob.data
        me.transform(ob.matrix_world)
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        for i in range(len(me.uv_layers) - 1, 0, -1):
            me.uv_layers.remove(me.uv_layers[i])
        me.uv_layers[0].name = "UVMap"
        bm.from_mesh(me)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    new = loose(bm, name)
    drop(*obs)
    new.parent = parent
    new.location = origin
    new["keep_uv"] = True
    return slim(new)


def soften_flat(ob, angle=30):
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.modifiers.new("Edge split", "EDGE_SPLIT").split_angle = rad(angle)
    return ob


def planar_uv(ob):
    """Quick box-projected coordinates, for cut faces that have none."""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    lay = me.uv_layers[0].data
    for p in me.polygons:
        a = max(range(3), key=lambda i: abs(p.normal[i]))
        i, j = [(1, 2), (0, 2), (0, 1)][a]
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            lay[li].uv = (c[i] * .05, c[j] * .05)
