"""Keeps surfaces from flickering while a model is being built, inside Blender. Nobody types a small offset by hand: whoever puts something on a surface says what it lies on.

    import layers
    layers.begin(22)                                          first, once: how large the finished model is, corner to corner, in meters
    with layers.on(bm, wall, layer=1):                        whatever the block adds to bm lies on wall. Without a wall: on whatever bm held before
        box(bm, ...)
    layers.lay(stripe, on=hull, layer=1)                      the same for an object that is finished
    at(u, v, layers.step(1))                                  the distance itself, for helpers that take one. layers.step(2) lies over layer 1
    layers.cut_behind(panel, on=wall)                         instead of covering: takes away the triangles of wall that the panel hides completely
    layers.placed(ob)                                         compares a finished object with itself and with what is near it, and stops if they would flicker.
                                                              interior_kit.py calls it by itself for everything that it makes
    with layers.apart(): ...                                  what stands nowhere yet, such as the one mesh of many copies, is only compared with itself
    layers.placed(ob, again=True)                             after an object was moved or changed on purpose

on and lay push a part out along the surface below it, also a curved one, just far enough, and leave what stands clear already as it is. The whole part moves, so its own
steps stay. The back of a box and the sides of a rim don't count: only what faces the same way as the surface below it can flicker. What lies inside something solid isn't reported.
The distances are those of zfight.py, with room to spare, so what passes here passes there. zfight.py still has the last word on the finished file, because it alone sees
what several scripts build separately.
placed() names both parts, their materials, the place and the line of the script. begin(size, stop=False) only says it and goes on; summary() lists what was found.
A model that fills a whole ship but is seen from inside, such as its hallways, counts as 20 m: begin(20).
"""
import os
import sys
import traceback

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zfight import GAP, GAP_MIN, GRID, HIDE, overlaps  # noqa: E402

ROOMY = 1.5                                                            # one layer, in gaps of zfight.py. Its --fix wants 1.2
DEEP = 5                                                               # layers; what lies deeper than that inside another part is never seen
KITS = {"layers.py", "interior_kit.py", "duty_kit.py", "kit.py", "solid_room.py", "glass.py", "room_lamps.py"}       # not where the mistake was made
SIZE, STOP, THERE, FOUND, APART = None, True, {}, [], 0


def begin(size, stop=True):
    global SIZE, STOP
    SIZE, STOP = size, stop
    THERE.clear()
    FOUND.clear()


class apart:
    """with layers.apart(): what is made in the block stands nowhere yet, such as the one mesh of many copies. It is only compared with itself."""

    def __enter__(self):
        global APART
        APART += 1

    def __exit__(self, *_):
        global APART
        APART -= 1


def gap():
    if SIZE is None:
        raise RuntimeError("layers.begin(size) comes first: the distance depends on how large the finished model is")
    return max(GAP * SIZE, GAP_MIN)


def step(layer=1):
    """How far a layer lies over the bare surface, in meters."""
    return layer * ROOMY * gap()


def world(ob):
    """Where an object stands, without waiting for Blender to update the scene."""
    m = ob.matrix_basis.copy()
    while ob.parent:
        m = ob.matrix_parent_inverse @ m
        ob = ob.parent
        m = ob.matrix_basis @ m
    return m


def corners(ob):
    """World corners of every triangle of an object, and the name of its material."""
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    V, F, M = np.empty(len(me.vertices) * 3, np.float32), np.empty(n * 3, np.int32), np.empty(n, np.int32)
    me.vertices.foreach_get("co", V)
    me.loop_triangles.foreach_get("vertices", F)
    me.loop_triangles.foreach_get("material_index", M)
    w = np.array(world(ob))
    T = (V.reshape(-1, 3).astype(float) @ w[:3, :3].T + w[:3, 3])[F.reshape(-1, 3)]
    if np.linalg.det(w[:3, :3]) < 0:
        T = T[:, ::-1]
    names = [s.material.name if s.material else "-" for s in ob.material_slots] or ["-"]
    return T, np.array(names)[np.minimum(M, len(names) - 1)]


def tree(T):
    return BVHTree.FromPolygons([Vector(p) for p in T.reshape(-1, 3)], [(i, i + 1, i + 2) for i in range(0, len(T) * 3, 3)], all_triangles=True)


def normals(T):
    X = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    return X / np.maximum(np.linalg.norm(X, axis=1), 1e-30)[:, None]


def near(T, lo, hi):
    return ((T.min(1) <= hi) & (T.max(1) >= lo)).all(1)


def lowest(P, B, base, want, ways=None):
    """How high the part's faces P stand over the base B where they come closest, among those that could flicker. None if there are none. ways gets which way the base faces there."""
    n, out = normals(P), None
    less = GRID[::5] if len(P) < 4000 else GRID[27:28]
    for points, N, other, sign in ((np.concatenate([P, np.einsum("sk,ikd->isd", less, P)], 1), n, base, 1), (B, normals(B), tree(P), -1)):
        for q, a in zip(points, N):
            a = Vector(a)
            for p in q:
                p = Vector(p)
                where, b, _, far = other.find_nearest(p, want * DEEP * 2)
                if where is None or a.dot(b) < .9:
                    continue
                h = sign * (p - where).dot(b)
                if abs(abs(h) - far) > want * .5 or h < -want * DEEP or h > want:        # beside it, deep inside, or clear already
                    continue
                out = h if out is None else min(out, h)
                if ways is not None:
                    ways.append(tuple(b) if sign > 0 else tuple(a))
    return out


def raised(P, B, layer):
    """How far the part's triangles P have to go along the surface B below them: a move for each corner, or None if it is clear."""
    want = step(layer)
    reach = want * DEEP * 2
    B = B[near(B, P.min((0, 1)) - reach, P.max((0, 1)) + reach)]
    if not len(B) or not len(P):
        return None
    base, Q, by, ways = tree(B), P.copy(), 0.0, []
    h = lowest(Q, B, base, want, ways)
    if h is None or h >= want * .97:
        return None
    mean = np.mean(ways, 0)                                            # only the side it lies on decides which way is out, not what else is near its edges
    if np.linalg.norm(mean) > .3:
        B = B[normals(B) @ (mean / np.linalg.norm(mean)) > .2]
        base = tree(B)
    flat = P.reshape(-1, 3)
    spots, back = np.unique(np.round(flat, 6), axis=0, return_inverse=True)
    near_ = [base.find_nearest(Vector(p)) for p in spots]
    way = np.array([tuple(x[1]) if x[0] is not None else (0, 0, 0) for x in near_])[back.ravel()]
    for _ in range(6):
        h = lowest(Q, B, base, want)
        if h is None or h >= want * .97:
            break
        by += want - h
        Q = (flat + way * by).reshape(P.shape)
    return way * by if by else None


def surface(on):
    """The triangles of whatever something lies on: an object, several, or triangles themselves."""
    if isinstance(on, np.ndarray):
        return on
    return np.concatenate([corners(o)[0] for o in (on if isinstance(on, (list, tuple, set)) else [on])])


def lay(part, on, layer=1):
    """Lays a finished object on another. Returns how far it was pushed out, in meters."""
    T, _ = corners(part)
    me = part.data
    move = raised(T, surface(on), layer)
    if move is None:
        return 0.0
    F = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", F)
    w = np.array(world(part).inverted())[:3, :3]
    if np.linalg.det(w) < 0:
        F = F.reshape(-1, 3)[:, ::-1].ravel()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    add = np.zeros_like(V)
    add[F] = move @ w.T
    me.vertices.foreach_set("co", (V + add).ravel())
    me.update()
    THERE.pop(part.name, None)
    return float(np.linalg.norm(move, axis=1).max())


class on:
    """with layers.on(bm, wall, layer=1): ... See the top of this file. wall may also be a list of objects, or the number of a material in bm."""

    def __init__(self, bm, what=None, layer=1, check=True):
        self.bm, self.what, self.layer, self.check = bm, what, layer, check

    def faces(self, faces):
        """Triangles of faces of the bmesh, whose corner they are, and their materials."""
        T, C, M = [], [], []
        for f in faces:
            v = f.verts[:]
            for a, b in zip(v[1:], v[2:]) if len(v) < 5 else ():
                T.append((v[0].co[:], a.co[:], b.co[:]))
                C.append((v[0], a, b))
                M.append(f.material_index)
            if len(v) > 4:
                from mathutils.geometry import tessellate_polygon
                f.normal_update()
                for a, b, c in tessellate_polygon([[x.co for x in v]]):
                    t = (v[a], v[b], v[c])
                    if (t[1].co - t[0].co).cross(t[2].co - t[0].co).dot(f.normal) < 0:
                        t = t[::-1]
                    T.append(tuple(x.co[:] for x in t))
                    C.append(t)
                    M.append(f.material_index)
        return np.array(T, float).reshape(-1, 3, 3), C, np.array(M, int)

    def __enter__(self):
        self.old = set(self.bm.faces)
        return self

    def __exit__(self, kind, *_):
        if kind:
            return False
        new = [f for f in self.bm.faces if f not in self.old]
        if not new:
            return False
        points = np.array([v.co[:] for f in new for v in f.verts])
        reach = step(self.layer) * DEEP * 2
        lo, hi = points.min(0) - reach, points.max(0) + reach
        close = [f for f in self.old if f.is_valid and all(a <= y and b >= x for a, b, x, y in zip(*(map(min, zip(*(v.co for v in f.verts))), map(max, zip(*(v.co for v in f.verts)))), lo, hi))]
        if isinstance(self.what, int):
            below = self.faces([f for f in close if f.material_index == self.what])[0]
        else:
            below = self.faces(close)[0] if self.what is None else surface(self.what)
        T, C, M = self.faces(new)
        move = raised(T, below, self.layer)
        if move is not None:
            to = {v: m for t, m3 in zip(C, move.reshape(-1, 3, 3)) for v, m in zip(t, m3)}
            for v, m in to.items():
                v.co += Vector(m)
            T = self.faces(new)[0]
        if self.check:                                                 # with itself and with what the mesh held before
            B, _, N = self.faces(close)
            clash(T, M, "the new part", B, N, "what was there before", lambda i: f"material {i}")
        return False


def buried(A, which, g, far=.5):
    """Which of these triangles nobody can ever see, because they lie inside something solid: whoever looks out from them meets the back of a surface first."""
    solid, out = tree(A), {}
    for i in np.unique(which).tolist():
        n = Vector(np.cross(A[i, 1] - A[i, 0], A[i, 2] - A[i, 0])).normalized()
        hits = (solid.ray_cast(Vector(x) + n * g * 2, n, far) for x in GRID[::5] @ A[i])
        out[i] = all(h[0] is not None and h[1].dot(n) > .1 for h in hits)
    return np.array([out[i] for i in which.tolist()], bool)


def clash(T, M, name, B, N, others, words=str):
    """Stops if the triangles T would flicker with each other or with B. M, N: their materials, others: the name of B or one for each triangle."""
    if not len(T):
        return
    g = gap()
    if len(B):
        ok = near(B, T.min((0, 1)) - g, T.max((0, 1)) + g)
        B, N, others = B[ok], N[ok], others if isinstance(others, str) else others[ok]
    A, K = np.concatenate([T, B]) if len(B) else T, np.concatenate([M, N]) if len(B) else M
    R = overlaps(A, g)
    p, q = R[:, 0].astype(int), R[:, 1].astype(int)
    ok = ((p < len(T)) | (q < len(T))) & (K[p] != K[q])
    R, p, q = R[ok], p[ok], q[ok]
    if len(R):
        ok = ~buried(A, p, g)
        R, p, q = R[ok], p[ok], q[ok]
    if not len(R) or R[:, 2].sum() <= max((SIZE * 5e-4) ** 2, 2.5e-5):   # too small to be seen, as zfight.py counts
        return
    i = int(np.argmax(R[:, 2]))
    a, b = (int(x[i]) for x in (p, q))
    call = lambda k: f"{name if k < len(T) else others if isinstance(others, str) else others[k - len(T)]} ({words(K[k])})"
    line = next((f"{os.path.basename(f.filename)}, line {f.lineno}" for f in reversed(traceback.extract_stack()) if os.path.basename(f.filename) not in KITS and not f.filename.startswith("<")), "?")
    at = ", ".join(f"{x:.3f}" for x in A[a].mean(0))
    text = (f"FLICKER {line}: {call(a)} lies on {call(b)}, {abs(R[i, 3]) * 1000:.2f} mm apart where {g * 1000:.2f} mm is the least, at ({at}). {len(R)} pairs, {R[:, 2].sum():.3g} m2. "
            "Say what it lies on: layers.on or layers.lay. If it hides the other completely, leave the other out there. If they pass through each other, move one.")
    FOUND.append(text)
    if STOP:
        raise SystemExit(text)
    print(text, flush=True)


def placed(ob, again=False):
    """Compares one object with itself and with everything placed before it that is near."""
    if SIZE is None or ob.type != "MESH" or HIDE.search(ob.name) or ob.hide_render or (ob.name in THERE and not again):
        return ob
    T, M = corners(ob)
    THERE.pop(ob.name, None)
    if not len(T):
        return ob
    if APART:
        clash(T, M, ob.name, np.zeros((0, 3, 3)), np.zeros(0, str), "")
        return ob
    lo, hi, g = T.min((0, 1)), T.max((0, 1)), gap()
    gone, close = [], []
    for name, (mesh, t, m, a, b) in THERE.items():
        o = bpy.data.objects.get(name)
        if o is None or o.type != "MESH" or o.data.name != mesh:
            gone.append(name)
        elif (a <= hi + g).all() and (b >= lo - g).all():
            k = near(t, lo - g, hi + g)
            if k.any():
                close.append((t[k], m[k], np.full(k.sum(), name)))
    for name in gone:
        del THERE[name]
    THERE[ob.name] = ob.data.name, T, M, lo, hi
    B, N, O = (np.concatenate(x) for x in zip(*close)) if close else (np.zeros((0, 3, 3)), np.zeros(0, str), np.zeros(0, str))
    clash(T, M, ob.name, B, N, O)
    return ob


def cut_behind(part, on, deep=.05):
    """Takes away the triangles of an object that part hides completely, up to `deep` meters behind it. Returns how many."""
    P, B = corners(part)[0], corners(on)[0]
    front, n, me = tree(P), normals(B), on.data
    some = near(B, P.min((0, 1)) - deep, P.max((0, 1)) + deep)
    gone = {}
    for i, t in enumerate(me.loop_triangles):
        hidden = False
        if some[i]:
            a = Vector(n[i])
            hidden = all(x[0] is not None and x[1].dot(a) > .5 for x in (front.ray_cast(Vector(p) - a * gap(), a, deep) for p in np.concatenate([B[i] * .999 + B[i].mean(0) * .001, GRID[::3] @ B[i]])))
        gone[t.polygon_index] = gone.get(t.polygon_index, True) and hidden
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    dead = [bm.faces[i] for i, x in gone.items() if x]
    count = sum(len(f.verts) - 2 for f in dead)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(me)
    bm.free()
    THERE.pop(on.name, None)
    return count


def summary():
    """What placed() found, for the end of a build that does not stop."""
    print(f"LAYERS: {len(THERE)} objects compared as they were placed, {len(FOUND)} would flicker", flush=True)
    return FOUND


def _test():
    """python tools/run_blender.py --shape tools/layers.py"""
    def plate(bm, m, w, h, mat, n=1):
        g = bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=.5, matrix=m @ Matrix.Diagonal((w, h, 1, 1)))
        for f in {f for v in g["verts"] for f in v.link_faces}:
            f.material_index = mat

    def thing(bm, name):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        for k in range(3):
            me.materials.append(bpy.data.materials.get(f"M{k}") or bpy.data.materials.new(f"M{k}"))
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        return ob

    def stops(do):
        try:
            do()
        except SystemExit as e:
            print("  stopped:", e)
            return True
        return False
    bpy.ops.wm.read_factory_settings(use_empty=True)
    begin(20)
    bm = bmesh.new()
    plate(bm, Matrix(), 4, 4, 0, 4)
    with on(bm):                                                       # flat, in the same plane, then a second one over both
        plate(bm, Matrix(), 1, 1, 1)
    with on(bm, layer=1):
        plate(bm, Matrix.Translation((.2, .2, .0001)), .5, .5, 2)
    z = sorted({round(v.co.z, 6) for v in bm.verts})
    assert len(z) == 3 and min(np.diff(z)) > gap() * 1.2, z
    wall = placed(thing(bm, "Wall"))
    bm = bmesh.new()
    plate(bm, Matrix.Translation((1.2, 1.2, .0001)), .5, .5, 1)
    sign = thing(bm, "Sign")
    assert stops(lambda: placed(sign))
    lay(sign, wall)
    assert not stops(lambda: placed(sign, again=True))
    bm = bmesh.new()                                                   # two undersides inside a block: nobody sees them
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((5, 0, 0)))
    for z, mat in ((0, 1), (.0001, 2)):
        plate(bm, Matrix.Translation((5, 0, z)) @ Matrix.Rotation(np.pi, 4, "X"), .5, .5, mat)
    assert not stops(lambda: placed(thing(bm, "Inside")))
    bm = bmesh.new()                                                   # a coarse label round a fine pipe
    bmesh.ops.create_cone(bm, segments=48, radius1=.5, radius2=.5, depth=2, cap_ends=False)
    pipe = placed(thing(bm, "Pipe"))
    bm = bmesh.new()
    a = [[bm.verts.new((.5 * np.cos(t), .5 * np.sin(t), z)) for z in (-.2, .2)] for t in np.linspace(0, 1, 5)]
    for x, y in zip(a, a[1:]):
        bm.faces.new((x[0], y[0], y[1], x[1])).material_index = 1
    label = thing(bm, "Label")
    far = lay(label, pipe)
    assert not stops(lambda: placed(label))
    T, _ = corners(label)
    assert lowest(T, corners(pipe)[0], tree(corners(pipe)[0]), step(1)) is None or lowest(T, corners(pipe)[0], tree(corners(pipe)[0]), step(1)) > gap() * 1.2
    bm = bmesh.new()
    plate(bm, Matrix.Translation((-1, -1, .01)), 2.1, 2.1, 1)
    assert cut_behind(thing(bm, "Panel"), wall) > 0
    print(f"LAYERS: all good. One layer is {step() * 1000:.2f} mm here; the label round the pipe went out {far * 1000:.2f} mm")


if __name__ == "__main__":
    _test()
