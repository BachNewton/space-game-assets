"""The away team's mantle, one for each body, and their three pieces of gear.   python run_blender.py build_away.py

Writes field/<body>_mantle.glb (the whole outfit: mantle, garment, hands, legs, light line) and field/listener, case, lamp .glb.
The mantle is lifted off the garment itself and keeps its skin weights, so it can't cut into it in any clip or build. It parts
along the light line. Garment that nobody can see any more is left out. Metres, feet on the origin, facing -Y.
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector as V  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from kit import Geo, MATS, R, T, add_mat, fresh, frame, material  # noqa: E402

OUT = os.path.join(HERE, "field")
CREW = dict(human="human", explorer="marowen", selvane="selvane")
LINE = np.array([(47, 1.463), (44, 1.425), (34, 1.36), (22, 1.22), (12, 1.06), (6, .90), (3, .78), (2, .692)][::-1], float)   # the light line: angle to the left, height
AXIS = .008                                                                        # depth of the body's middle
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def clip(P, W, F, f):
    """Cuts a triangle mesh along f = 0 and keeps where f is positive. Points and weights are cut alike."""
    P, W, f, new, out = list(P), list(W), list(f), {}, []

    def cross(a, b):
        k = (min(a, b), max(a, b))
        if k not in new:
            t = f[a] / (f[a] - f[b])
            new[k] = len(P)
            P.append(P[a] + (P[b] - P[a]) * t)
            W.append(W[a] + (W[b] - W[a]) * t)
            f.append(0.0)
        return new[k]
    for t in F:
        q = []
        for a, b in zip(t, np.roll(t, -1)):
            if f[a] >= 0:
                q.append(a)
            if (f[a] >= 0) != (f[b] >= 0):
                q.append(cross(a, b))
        q = [x for i, x in enumerate(q) if x != q[i - 1]]
        out += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    out = np.array([t for t in out if len(set(t)) == 3])
    used = np.unique(out)
    ix = np.full(len(P), -1)
    ix[used] = np.arange(len(used))
    return np.array(P)[used], np.array(W)[used], ix[out], used


def glue(pieces):
    P, W, F, at = [], [], [], 0
    for p, w, f in pieces:
        P.append(p), W.append(w), F.append(f + at)
        at += len(p)
    P, W, F = map(np.concatenate, (P, W, F))
    _, first, one = np.unique(np.round(P, 6), axis=0, return_index=True, return_inverse=True)
    F = one.ravel()[F]
    return P[first], W[first], F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]


def patch_holes(F, most=14):
    """Triangles that close small holes. The real openings are far longer."""
    half = {(a, b) for t in F.tolist() for a, b in zip(t, t[1:] + t[:1])}
    after = {}
    for a, b in half:
        if (b, a) not in half:
            after.setdefault(b, []).append(a)
    new, seen = [], set()
    for start in after:
        loop, at = [start], after[start][0]
        while at != start and at in after and len(loop) <= most and at not in loop:
            loop.append(at)
            at = after[at][0]
        if at == start and 3 <= len(loop) <= most and frozenset(loop) not in seen:
            seen.add(frozenset(loop))
            new += [(loop[0], loop[i], loop[i + 1]) for i in range(1, len(loop) - 1)]
    print("CHECK holes closed", len(seen))
    return np.array(new, int).reshape(-1, 3)


def normals(P, F, soft=0):
    n = np.zeros_like(P)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for i in range(3):
        np.add.at(n, F[:, i], fn)
    n = unit(n)
    for _ in range(soft):
        n = unit(spread(n, F) + n)
    return n


def spread(X, F):
    a, b = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]], F[:, [1, 0]], F[:, [2, 1]], F[:, [0, 2]]]).T
    m = np.zeros_like(X)
    np.add.at(m, a, X[b])
    return m / np.maximum(np.bincount(a, minlength=len(X)), 1).reshape(-1, *[1] * (X.ndim - 1))


def lighter(P, W, F, names, ratio):
    """The same surface with fewer triangles."""
    me = bpy.data.meshes.new("t")
    used = np.unique(F)
    ix = np.full(len(P), -1)
    ix[used] = np.arange(len(used))
    me.from_pydata(P[used].tolist(), [], ix[F].tolist())
    o = bpy.data.objects.new("t", me)
    bpy.context.collection.objects.link(o)
    for j, n in enumerate(names):
        g = o.vertex_groups.new(name=n)
        for i in np.nonzero(W[used, j] > 0)[0]:
            g.add([int(i)], float(W[used[i], j]), "REPLACE")
    whole = BVHTree.FromPolygons([V(p) for p in P], [tuple(t) for t in F.tolist()])
    fewer(o, ratio)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for k in range(14):                                                            # even triangles, still lying on the first surface
        move = [(v, sum((e.other_vert(v).co for e in v.link_edges), V()) / len(v.link_edges)) for v in bm.verts if not v.is_boundary]
        for v, c in move:
            v.co = whole.find_nearest(v.co.lerp(c, .6))[0]
        if k % 3 == 1:
            bmesh.ops.beautify_fill(bm, faces=bm.faces, edges=[e for e in bm.edges if not e.is_boundary], method="ANGLE" if k < 9 else "AREA")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    Q, G = np.array([v.co for v in bm.verts]), np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    bpy.data.objects.remove(o)
    X = np.zeros((len(Q), W.shape[1]))
    for i, q in enumerate(Q):
        at, _, t, _ = whole.find_nearest(V(q))
        a, b, c = P[F[t]]
        u, v, w = b - a, c - a, np.array(at) - a
        d = u @ u * (v @ v) - (u @ v) ** 2 + 1e-18
        y, z = (v @ v * (w @ u) - u @ v * (w @ v)) / d, (u @ u * (w @ v) - u @ v * (w @ u)) / d
        k = np.clip([1 - y - z, y, z], 0, 1)
        X[i] = (k / k.sum()) @ W[F[t]]
    return Q, X, G


def mantle(body):
    fresh()
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "..", f"joined_{CREW[body]}_crew.glb"), bone_heuristic="BLENDER")
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    find = lambda n: next(o for o in bpy.data.objects if o.type == "MESH" and any(m.name.split(".")[0] == n for m in o.data.materials))
    cloth, black = find("Joined cloth"), next(o for o in bpy.data.objects if o.type == "MESH" and [m.name.split(".")[0] for m in o.data.materials] == ["Joined black"])
    names = [g.name for g in cloth.vertex_groups]
    P = np.array([cloth.matrix_world @ v.co for v in cloth.data.vertices])
    W = np.zeros((len(P), len(names)))
    for v in cloth.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    F = np.array([p.vertices[:] for p in cloth.data.polygons])
    _, first, one = np.unique(np.round(P, 5), axis=0, return_index=True, return_inverse=True)   # points split for shading become one
    P, W, F = P[first], W[first], one.ravel()[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    arm = lambda W: W[:, [i for i, n in enumerate(names) if n.startswith(("upper_arm", "forearm", "hand", "fingers"))]].sum(1)
    n = normals(P, F)
    lining = (n[:, 0] * P[:, 0] + n[:, 1] * (P[:, 1] - AXIS) < 0) & (P[:, 2] < .75) & (arm(W) < .5)
    whole = F
    lining |= (n[:, 0] * P[:, 0] + n[:, 1] * (P[:, 1] - .02) < -.15 * np.hypot(P[:, 0], P[:, 1] - .02)) & (P[:, 2] > 1.43) & (arm(W) < .5)   # and the inside of the collar
    F = F[~lining[F].any(1)]

    def inside(P, W):
        """How far (m) a point lies within the mantle's outline."""
        a, f = arm(W) > .5, np.full(len(P), .2)
        for s in "LR":
            b = rig.data.bones["upper_arm_" + s]
            h, t = (np.array(rig.matrix_world @ q) for q in (b.head_local, b.tail_local))
            d = (t - h) / np.linalg.norm(t - h)
            on = a & (P[:, 0] * h[0] > 0)
            f[on] = .70 * np.linalg.norm(t - h) - (P[on] - h) @ d
        az = np.degrees(np.arctan2(P[:, 0], -(P[:, 1] - AXIS)))
        away = np.radians(np.abs(az - np.interp(P[:, 2], LINE[:, 1], LINE[:, 0]))) * np.hypot(P[:, 0], P[:, 1] - AXIS)
        gap = .017 + .030 * step(P[:, 2], 1.05, .70)
        body_ = ~a
        f[body_] = np.minimum(f[body_], np.where(np.abs(az[body_]) < 130, away[body_] - gap[body_], .2))
        f = np.where(body_, np.minimum(f, neck(P)), f)
        return np.minimum(f, P[:, 2] - .672)
    neck = lambda P: 1.462 + .20 * (P[:, 1] - AXIS) - P[:, 2]
    P1, W1, F1 = lighter(*clip(P, W, F, np.where(arm(W) > .5, .2, neck(P) + .006))[:3], names, .5)   # the collar stays out of it
    # first cut every triangle that crosses the light line exactly there, so the opening is clean even in a coarse mesh
    az = np.degrees(np.arctan2(P1[:, 0], -(P1[:, 1] - AXIS)))
    side = np.where(arm(W1) > .5, np.sign(P1[:, 0]) * .2, np.radians(az - np.interp(P1[:, 2], LINE[:, 1], LINE[:, 0])) * np.hypot(P1[:, 0], P1[:, 1] - AXIS))
    front = (np.abs(az)[F1] < 100).all(1)
    pieces = [clip(P1, W1, F1[front], side), clip(P1, W1, F1[front], -side), (P1, W1, F1[~front])]
    P1, W1, F1 = glue([q[:3] for q in pieces])
    P2, W2, F2, _ = clip(P1, W1, F1, inside(P1, W1))
    parts, todo = [], set(range(len(P2)))                                          # crumbs go
    near = {}
    for t in F2:
        for a in t:
            near.setdefault(a, set()).update(t)
    while todo:
        q = [todo.pop()]
        part = set(q)
        while q:
            for b in near.get(q.pop(), ()):
                if b not in part:
                    part.add(b)
                    todo.discard(b)
                    q.append(b)
        parts.append(part)
    big = [p for p in parts if len(p) > 70]
    ok = np.zeros(len(P2), bool)
    ok[[i for p in big for i in p]] = True
    F2 = F2[ok[F2].all(1)]
    print(f"CHECK mantle {body}: {len(big)} panels, {len(parts) - len(big)} crumbs left out, {len(F2)} triangles before the edge", flush=True)
    F2 = np.concatenate([F2, patch_holes(F2)])
    N = normals(P2, F2, 6)
    soft = W2.copy()                                                               # it bends in a wider curve than the garment, so its edges don't crumple in the lap
    for _ in range(10):
        soft = soft * .5 + spread(soft, F2) * .5
    k = (step(P2[:, 2], .76, .84) * (1 - step(P2[:, 2], 1.04, 1.12)) * (arm(W2) < .3))[:, None]
    W2 = W2 * (1 - k) + soft * k
    z = P2[:, 2]
    lift = .013 + .006 * step(z, 1.30, 1.44) + .006 * step(z, 1.25, 1.0) + .016 * step(z, .95, .68)
    Q = P2 + N * lift[:, None]
    open_ = np.zeros(len(P2), bool)
    q = np.sort(np.concatenate([F2[:, [0, 1]], F2[:, [1, 2]], F2[:, [2, 0]]]), 1)
    e, c = np.unique(q, axis=0, return_counts=True)
    open_[e[c == 1].ravel()] = True
    for _ in range(5):                                                             # thicker cloth lies smoother than what is under it
        Q[~open_] = (Q * .55 + spread(Q, F2) * .45)[~open_]
    Q += N * .0025
    for _ in range(3):                                                             # and small hollows fill
        m = spread(Q, F2)
        up = np.einsum("ij,ij->i", m - Q, N)
        Q += N * np.clip(up, 0, .004)[:, None]
    faces, mats = [tuple(t) for t in F2], [0] * len(F2)
    P3, W3 = list(Q), list(W2)
    count = {}
    for t in F2:
        for a, b in zip(t, np.roll(t, -1)):
            count[(a, b)] = 1
    rim = [(a, b) for a, b in count if (b, a) not in count]
    joined = {}
    for a, b in rim:
        joined.setdefault(a, set()).add(b)
        joined.setdefault(b, set()).add(a)
    small, seen = set(), set()
    for i in joined:                                                               # pinholes get no edge
        if i not in seen:
            loop, q = {i}, [i]
            while q:
                for b in joined[q.pop()] - loop:
                    loop.add(b)
                    q.append(b)
            seen |= loop
            if len(loop) < 16:
                small |= loop
                if len(loop) == 3:
                    faces.append(tuple(loop))
                    mats.append(0)
    print("CHECK pinholes in the mantle", len(small))
    rim = [e for e in rim if e[0] not in small]
    ends = sorted({i for e in rim for i in e})
    out = {i: np.zeros(3) for i in ends}
    for a, b in rim:
        k = np.cross(Q[b] - Q[a], N[a] + N[b])                                     # points away from the cloth
        for i in (a, b):
            out[i] += unit(k)
    around = {i: [] for i in ends}
    for a, b in rim:
        around[a].append(b)
        around[b].append(a)
    for _ in range(4):
        out = {i: unit(out[i] * 2 + sum(out[j] for j in around[i])) for i in ends}
        for i in ends:                                                             # a clean edge
            Q[i] = Q[i] * .5 + sum(Q[j] for j in around[i]) / len(around[i]) * .5
    P3[:len(Q)] = list(Q)
    hem = {i: float(step(P2[i][2], .74, .676)) for i in ends}
    rows = [{i: i for i in ends}]
    down = np.array([0, 0, -1.0])
    for far, along, mat in ((.0, .045, 0), (.0010, .0525, 1), (-.0070, .0515, 1), (-.0065, .010, 0)):
        row = {}
        for i in ends:
            d = unit(out[i])
            short = .0075 * (along - .040) / .0125 if along >= .040 else -.022      # the sides and cuffs get only the pale edge
            reach = short * (1 - hem[i]) + along * hem[i]
            d = unit(d * (1 - hem[i]) + (down + .22 * unit(N[i] * (1, 1, 0))) * hem[i])
            row[i] = len(P3)
            P3.append(Q[i] + d * reach + N[i] * (far - (.0045 if along == .010 else 0)))
            W3.append(W2[i])
        for a, b in rim:
            p, q = rows[-1], row
            for t in ((p[b], p[a], q[a]), (p[b], q[a], q[b])):
                faces.append(t)
                mats.append(mat)
        rows.append(row)
    me = bpy.data.meshes.new("Mantle")
    me.from_pydata([tuple(p) for p in P3], [], [tuple(int(i) for i in t) for t in faces])
    dark, pale = material("Mantle black", (.020, .019, .023), .0, .66, both=True), material("Mantle edge", (.70, .675, .67), .05, .25, both=True)
    me.materials.append(dark)
    me.materials.append(pale)
    me.polygons.foreach_set("material_index", mats)
    me.uv_layers.new(name="UVMap")
    me.shade_smooth()
    o = bpy.data.objects.new("Mantle", me)
    bpy.context.collection.objects.link(o)
    weigh(o, names, np.array(W3), rig)
    # the clasp: a small copy of the ship, a loop closed across the light line
    tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    base = BVHTree.FromObject(cloth, bpy.context.evaluated_depsgraph_get())
    zc = 1.335
    a = math.radians(float(np.interp(zc, LINE[:, 1], LINE[:, 0])))
    d = V((math.sin(a), -math.cos(a), 0))
    hit = base.ray_cast(V((0, AXIS, zc)) + d * .5, -d)
    c, y = hit[0] + hit[1] * .0195, hit[1].normalized()
    x = V((0, 0, 1)).cross(y).normalized()
    g = Geo()
    shell = add_mat(material("Clasp porcelain", (.70, .675, .67), .05, .2))
    M = frame(c, x, y, x.cross(y))
    g.torus(M @ R(90, "X"), .026, .0052, shell, 20, 6, .82)
    for sx in (-1, 1):
        g.ball(M @ T(sx * .026, -.001, 0), (.0085, .0045, .0085), shell, 8, 6)
    k = g.obj("Clasp")
    w = W2[np.argmin(np.linalg.norm(P2 - np.array(hit[0]), axis=1))]
    weigh(k, names, np.repeat(w[None], len(k.data.vertices), 0), rig)
    # leave out the garment that lies well under the mantle; keep its hem, collar, cuffs and the strip with the light
    hide = inside(P, W) > .028
    hide &= P[:, 2] > .80
    bm = bmesh.new()
    bm.from_mesh(cloth.data)
    co = one.ravel()
    bm.verts.ensure_lookup_table()
    dead = [f for f in bm.faces if all(hide[co[v.index]] for v in f.verts)]
    print("CHECK hidden garment left out", len(dead), "of", len(whole))
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(cloth.data)
    bm.free()
    for q in [q for q in bpy.data.objects if q.type == "MESH" and q.data.shape_keys]:
        bpy.data.objects.remove(q)
    seam = find("Joined seam")                                                     # the black line down the back is under the mantle too
    bm = bmesh.new()
    bm.from_mesh(seam.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y > .02 and .80 < f.calc_center_median().z < 1.43], context="FACES")
    bm.to_mesh(seam.data)
    bm.free()
    was = cloth.data                                                               # its shading at the hem and collar was evened out by hand: keep it
    from mathutils.kdtree import KDTree
    tree = KDTree(len(was.loops))
    shade = [tuple(n.vector) for n in was.corner_normals]
    for l in was.loops:
        tree.insert(was.vertices[l.vertex_index].co, l.index)
    tree.balance()
    away = cloth.vertex_groups.new(name="away")                                    # the cloth right by the light line stays as it is
    for v in cloth.data.vertices:
        p = cloth.matrix_world @ v.co
        k = abs(math.degrees(math.atan2(p.x, -(p.y - AXIS))) - float(np.interp(p.z, LINE[:, 1], LINE[:, 0])))
        away.add([v.index], (float(step(k, 14, 24)) if abs(p.x) < .2 else 1) * float(step(p.z, .77, .80) * (1 - step(p.z, 1.40, 1.43))), "REPLACE")
    weld(cloth)
    fewer(cloth, .66, "away")
    cloth.vertex_groups.remove(cloth.vertex_groups["away"])
    cloth.data.shade_smooth()
    new = []
    for v in cloth.data.vertices:
        near = [V(shade[k]) for _, k, d in tree.find_range(v.co, .004)] or [V(shade[tree.find(v.co)[1]])]
        near = [q for q in near if q.dot(v.normal) > .2] or [v.normal.copy()]
        new.append(sum(near, V()).normalized()[:])
    cloth.data.normals_split_custom_set_from_vertices(new)
    fewer(black, .46)
    fewer(next(q for q in bpy.data.objects if q.type == "MESH" and any(m.name.startswith("Skin") for m in q.data.materials)), .72)
    save(body + "_mantle", [q for q in bpy.data.objects if q.type == "MESH"] + [rig])


def weld(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()


def fewer(o, ratio, group=None):
    weld(o)
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("Fewer", "DECIMATE")
    m.ratio = ratio
    if group:
        m.vertex_group = group
    while o.modifiers[0] != m:
        bpy.ops.object.modifier_move_up(modifier=m.name)
    bpy.ops.object.modifier_apply(modifier=m.name)


def weigh(o, names, W, rig):
    for j, n in enumerate(names):
        if W[:, j].max() > .002:
            g = o.vertex_groups.new(name=n)
            for i in np.nonzero(W[:, j] > .002)[0]:
                g.add([int(i)], float(W[i, j]), "REPLACE")
    o.parent = rig
    o.modifiers.new("Armature", "ARMATURE").object = rig


def save(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.hide_set(False)
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True, export_animations=False, export_skins=True)
    print(f"FIELD {name}: {sum(len(p.vertices) - 2 for o in objects if o.type == 'MESH' for p in o.data.polygons)} triangles", flush=True)


# ---------------------------------------------------------------- gear: each piece rides on one bone
def gear():
    """Measured on all three mantles at once, so one piece fits every body."""
    def begin():
        fresh()
        trees = []
        for b in CREW:
            old = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, b + "_mantle.glb"))
            new = [o for o in bpy.data.objects if o not in old]
            for o in new:
                if o.type == "MESH" and any(m.name.startswith("Mantle") for m in o.data.materials):
                    trees.append(BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons]))
            for o in new:
                bpy.data.objects.remove(o)
        return trees, add_mat(material("Gear porcelain", (.70, .675, .67), .05, .2)), add_mat(material("Gear black", (.016, .015, .018), .1, .28)), add_mat(material("Gear light", (1, .70, .74), 0, .4, 2.2, (1, .56, .62)))

    def reach(trees, o, d):
        """The outermost mantle along a ray from outside."""
        d = V(d).normalized()
        hits = [h for t in trees if (h := t.ray_cast(V(o) + d * .6, -d))[0] is not None]
        return max(hits, key=lambda h: (h[0] - V(o)).dot(d))
    # the Listener: a shell between the shoulders that keeps a small party within the thought
    trees, shell, ink, light = begin()
    g = Geo()
    zs = (1 - np.cos(np.linspace(0, np.pi, 15))) / 2                            # closer rows toward the round ends
    rows, seat = [], []
    for u in zs:
        z = 1.095 + .285 * u
        half = .078 * math.sqrt(max(1 - (2 * u - 1) ** 2, 0)) * (.80 + .34 * u) + .0015
        row = []
        for a in np.linspace(-1, 1, 13):
            x = a * half
            y = reach(trees, (x, AXIS, z), (0, 1, 0))[0].y
            row.append((x, y, z))
        seat.append(row)
    S = np.array(seat)
    S[:, :, 1] = S[:, :, 1].max(1, keepdims=True) * .5 + S[:, :, 1] * .5            # a calm surface over the folds
    bulge = np.array([[max(1 - (2 * u - 1) ** 2, 0) ** .5 * (1 - a ** 2) ** .5 for a in np.linspace(-1, 1, 13)] for u in zs])
    outer = S + np.stack([0 * bulge, .006 + .050 * bulge, 0 * bulge], -1)
    inner = S + np.array((0, -.004, 0))
    g.grid([list(a) + list(b[::-1]) for a, b in zip(outer.tolist(), inner.tolist())], shell, wrap_v=True, caps=(True, True))
    face = BVHTree.FromPolygons([V(p) for p in outer.reshape(-1, 3)], [(i * 13 + j, i * 13 + j + 1, i * 13 + j + 14, i * 13 + j + 13) for i in range(14) for j in range(12)])

    def on(x, z, lift):
        h = face.ray_cast(V((x, 1, z)), V((0, -1, 0)))
        return h[0] + V((0, lift, 0))
    loop = lambda k, lift: [on(.050 * k * math.sin(t) * (1 + .16 * math.cos(t)), 1.262 + .072 * k * math.cos(t), lift) for t in np.linspace(0, 2 * math.pi, 26, endpoint=False)]
    g.wire(loop(1, .001), .0062, ink, 6, True)
    g.wire(loop(1, .0055), .0028, light, 5, True)
    for q in (.42, .60):
        g.wire(loop(q, .0004), .0016, ink, 4, True)
    save_gear(g, "listener", "chest")
    # the case: a clean garment, folded, for whoever says yes
    trees, shell, ink, light = begin()
    g = Geo()
    n, Z = 56, 1.005
    ring = []
    for h, lift in ((-.0125, -.004), (-.0120, .0035), (.0120, .0035), (.0125, -.004)):
        r = []
        for t in np.linspace(0, 2 * math.pi, n, endpoint=False):
            d = (math.sin(t), -math.cos(t), 0)
            p = (reach(trees, (0, AXIS, Z + h), d)[0] - V((0, AXIS, Z + h))).to_2d().length
            r.append(p + lift)
        r = np.array(r)
        for _ in range(3):
            r = (2 * r + np.roll(r, 1) + np.roll(r, -1)) / 4
        ring.append([(math.sin(t) * q, AXIS - math.cos(t) * q, Z + h) for t, q in zip(np.linspace(0, 2 * math.pi, n, endpoint=False), r)])
    g.grid(ring, ink, wrap_v=True)
    az = math.radians(180 - 24)
    d = V((-math.sin(az), -math.cos(az), 0))
    p = reach(trees, (0, AXIS, Z), d)
    M = frame(p[0] + d * .036, V((0, 0, 1)).cross(d).normalized(), d, V((0, 0, 1)))
    prof = [(-.027, .80), (-.025, .93), (-.018, 1), (.016, 1), (.025, .93), (.030, .74)]
    sq = [(math.copysign(abs(math.cos(t)) ** .42, math.cos(t)), math.copysign(abs(math.sin(t)) ** .42, math.sin(t))) for t in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    pill = lambda w, h, pr: [[tuple(M @ V((a * (w - .030 * (1 - k)), y, b * (h - .030 * (1 - k)) - .012))) for a, b in sq] for y, k in pr]
    g.grid(pill(.092, .062, prof), shell, wrap_v=True, caps=(True, True))
    g.grid(pill(.0928, .0628, [(-.0035, .97), (-.0033, 1.004), (.0003, 1.004), (.0005, .97)]), ink, wrap_v=True)
    g.wire([tuple(M @ V((x, .0305, -.012 + .010 * math.sin(x * 60)))) for x in np.linspace(-.045, .045, 16)], .0020, light, 6)
    save_gear(g, "case", "hips")
    # the lamp: a pearl on the right shoulder that lights whoever is spoken to
    trees, shell, ink, light = begin()
    g = Geo()
    p = reach(trees, (-.128, .004, 1.30), (0, 0, 1))
    c = p[0] + V((0, 0, .030))
    g.lathe(T(*p[0]) @ R(-14, "Y"), [(-.006, .034), (.004, .034), (.010, .027), (.014, .018)], ink, n=18)
    g.ball(T(*c), (.0265, .0265, .0265), shell, 18, 10)
    F_ = frame(c, V((1, 0, 0)), V((0, 0, 1)), V((0, -1, 0)))
    g.lathe(F_, [(.018, .0205), (.0255, .0190), (.0262, .0160)], ink, n=18)
    g.lathe(F_, [(.0255, .0158), (.0280, .0135), (.0290, .006)], light, n=18)
    save_gear(g, "lamp", "chest")


def save_gear(g, name, bone):
    o = g.obj(name.capitalize(), angle=40)
    o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1, "REPLACE")
    save(name, [o])


words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for b in CREW:
    if not words or b in words:
        mantle(b)
if not words or "gear" in words:
    gear()
print("AWAY OK")
