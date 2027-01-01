"""Makes a room solid, for baked light and for shadows: every surface faces the people in it, and its outer walls, floors and ceilings have a back.

In a room's build script, after the UVs and before the lamps and the export:
    import solid_room
    solid_room.close(root, thick=.10)      turns what shows its back, then gives each outer sheet a back and closed edges

Why surfaces get turned: Blender's recalc_face_normals only knows which way is out for a closed body. For an open sheet (a wall, a floor, a
ceiling, a screen, a strip) it guesses, and a surface drawn as the outside of a shape faces away from the room inside it. Materials that are
drawn from both sides hide this in pictures. So close() looks: from many places where people can be, it sees which side of each connected
sheet is in view, and turns the whole sheet to match. Closed bodies nobody sees are turned outwards by their volume.

An outer sheet is an open one with nothing behind it. Its back lies at most `thick` meters away from the room, and closer where a groove, a
recess or the next room leaves less space behind the surface. It has few triangles and is joined to every edge of the front, so doorways and window openings are closed too. Where two outer sheets meet, such as wall and floor, their backs
overlap so that no light comes through the corner. Nothing is added on the side of the room. tools/inside_out.py measures the result.

Works on finished objects: any mesh under `root`, one UV map, no shape keys or bones. Names, materials and positions stay as they are.
"""
import heapq
import math
import random
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
from mathutils.kdtree import KDTree

HELPERS = ("Collision", "Trigger", "Icosphere")
MARKERS = ("Stand_", "Interact_", "Seat_", "Entry_", "Visitor_")


def drawn(root):
    return [o for o in root.children_recursive if o.type == "MESH" and not o.name.startswith(HELPERS) and len(o.data.polygons)]


def clear(m):
    """Glass and the like, which light passes."""
    b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
    return bool(m) and "lass" in m.name or bool(b) and (b.inputs["Alpha"].default_value < .99 and not b.inputs["Alpha"].is_linked or b.inputs["Transmission Weight"].default_value > .1)


def thin_leaf(m):
    return bool(m) and "eaves" in m.name


class Sheet:
    """A mesh as plain arrays, with its connected pieces. flip: pieces that turn."""

    def __init__(self, me):
        self.me = me
        nv, nl, n = len(me.vertices), len(me.loops), len(me.polygons)
        self.co, self.vi, self.nrm = np.empty(nv * 3), np.empty(nl, int), np.empty(nl * 3)
        self.start, self.tot, self.mat = np.empty(n, int), np.empty(n, int), np.empty(n, int)
        me.vertices.foreach_get("co", self.co)
        me.loops.foreach_get("vertex_index", self.vi)
        me.corner_normals.foreach_get("vector", self.nrm)
        me.polygons.foreach_get("loop_start", self.start)
        me.polygons.foreach_get("loop_total", self.tot)
        me.polygons.foreach_get("material_index", self.mat)
        self.co, self.nrm = self.co.reshape(-1, 3), self.nrm.reshape(-1, 3)
        self.uv = np.zeros(nl * 2)
        if me.uv_layers:
            me.uv_layers[0].data.foreach_get("uv", self.uv)
        self.uv = self.uv.reshape(-1, 2)
        self.at = np.unique(np.round(self.co, 4) + 0.0, axis=0, return_inverse=True)[1].ravel()      # points in the same place are one
        self.changed = False
        self.extra = []                          # (points, faces, normals per point, material) that are added at the end
        self.pieces()

    def faces(self):
        return [self.vi[s:s + t].tolist() for s, t in zip(self.start, self.tot)]

    def pieces(self):
        edges = defaultdict(list)
        for f, loop in enumerate(self.faces()):
            q = self.at[loop].tolist()
            for a, b in zip(q, q[1:] + q[:1]):
                if a != b:
                    edges[(a, b) if a < b else (b, a)].append((f, a < b))
        link, self.open = defaultdict(list), set()
        for e, users in edges.items():
            if len(users) == 2 and users[0][0] != users[1][0]:
                (f, p), (g, q) = users
                link[f].append((g, p == q))      # they disagree when both run along the edge the same way
                link[g].append((f, p == q))
            elif len(users) == 1:
                self.open.add(users[0][0])
        n = len(self.tot)
        self.piece, self.turn = np.full(n, -1), np.zeros(n, bool)      # turn: lies the other way around than the first face of its piece
        k = 0
        for f in range(n):
            if self.piece[f] < 0:
                self.piece[f], todo = k, [f]
                while todo:
                    a = todo.pop()
                    for b, other in link[a]:
                        if self.piece[b] < 0:
                            self.piece[b], self.turn[b] = k, self.turn[a] ^ other
                            todo.append(b)
                k += 1
        self.count = k
        self.is_open = np.zeros(k, bool)
        self.is_open[self.piece[list(self.open)]] = True

    def geometry(self):
        """Area vector and middle of each face."""
        face = np.repeat(np.arange(len(self.tot)), self.tot)
        after = np.arange(len(self.vi)) + 1      # the next corner of the same face; a mesh keeps its corners in the order of its faces
        after[self.start + self.tot - 1] = self.start
        p = self.co[self.vi]
        d = p - p[self.start][face]
        return np.add.reduceat(np.cross(d, d[after]), self.start) / 2, np.add.reduceat(p, self.start) / self.tot[:, None]

    def geometry_of(self, f):
        return np.round(self.co[self.vi[self.start[f]:self.start[f] + self.tot[f]]].mean(0), 2).tolist()

    def flip(self, which):
        if not which.any():
            return
        self.changed = True
        for f in np.flatnonzero(which):
            s = slice(self.start[f], self.start[f] + self.tot[f])
            self.vi[s], self.uv[s], self.nrm[s] = self.vi[s][::-1].copy(), self.uv[s][::-1].copy(), -self.nrm[s][::-1]

    def write(self):
        if not (self.changed or self.extra):
            return
        co, vi, uv, nrm, tot, mat = [self.co], [self.vi], [self.uv], [self.nrm], [self.tot], [self.mat]
        base = len(self.co)
        for P, F, N, m in self.extra:
            L = np.concatenate([np.array(f) for f in F])
            co.append(P)
            vi.append(L + base)
            uv.append((P[:, :2] + P[:, 2:] * (.37, .61))[L])
            nrm.append(N[L])
            tot.append(np.array([len(f) for f in F]))
            mat.append(np.full(len(F), m))
            base += len(P)
        co, vi, uv, nrm, tot, mat = (np.concatenate(x) for x in (co, vi, uv, nrm, tot, mat))
        me = self.me
        name = me.uv_layers[0].name if me.uv_layers else "UVMap"
        me.clear_geometry()
        me.vertices.add(len(co))
        me.vertices.foreach_set("co", co.ravel())
        me.loops.add(len(vi))
        me.loops.foreach_set("vertex_index", vi)
        me.polygons.add(len(tot))
        me.polygons.foreach_set("loop_start", np.append(0, np.cumsum(tot)[:-1]))
        me.polygons.foreach_set("material_index", mat)
        me.polygons.foreach_set("use_smooth", np.ones(len(tot), bool))
        me.update(calc_edges=True)
        (me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name=name)).data.foreach_set("uv", uv.ravel())
        me.normals_split_custom_set([tuple(n) for n in nrm])
        me.update()


class View:
    """Everything drawn in the room, for looking around in it."""

    def __init__(self, obs, sheets):
        V, F, self.who, self.clear, n = [], [], [], [], 0
        for o in obs:
            s = sheets[o.data.name]
            m = np.array(o.matrix_world)
            mirrored = np.linalg.det(m[:3, :3]) < 0
            V.append(s.co @ m[:3, :3].T + m[:3, 3])
            glass = [clear(x) for x in o.data.materials] or [False]
            self.clear += [glass[i] for i in s.mat]
            for f, loop in enumerate(s.faces()):
                F.append([n + i for i in (loop[::-1] if mirrored else loop)])
                self.who.append((o.data.name, f))
            n += len(s.co)
        self.V = np.concatenate(V)
        self.tree = BVHTree.FromPolygons(self.V.tolist(), F)

    def through(self, at, d, far=1e9):
        """What a look meets: each glass on the way, then the first thing that is not glass. (place, normal, face) of each."""
        for _ in range(12):
            p, n, i, gone = self.tree.ray_cast(at, d, far)
            if p is None:
                return
            yield p, n, i
            if not self.clear[i]:
                return
            at, far = p + d * .0005, far - gone - .0005

    def free(self, a, b):
        d = b - a
        return d.length < 1e-6 or self.tree.ray_cast(a, d.normalized(), d.length)[0] is None


def eyes(root, view, also=(), per=14, rnd=None):
    """Places where somebody's eyes can be: at each marker, then wandering from there without passing through anything."""
    rnd = rnd or random.Random(4)
    out = [Vector(p) for p in also]
    for o in root.children_recursive:
        if o.type == "EMPTY" and o.name.startswith(MARKERS):
            at = o.matrix_world.translation + Vector((0, 0, 1.6))
            out.append(at)
            for _ in range(per):
                a = rnd.uniform(0, math.tau)
                to = at + Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(.5, 4)
                to.z = o.matrix_world.translation.z + rnd.uniform(.5, 2.0)
                if view.free(at, to):
                    out.append(to)
                    at = to if rnd.random() < .6 else at
    return out


def look(view, places, rays, rnd, beyond=False):
    """Yields (mesh name, face, seen from its front, nothing behind it)."""
    for eye in places:
        for _ in range(rays):
            z, a = rnd.uniform(-1, 1), rnd.uniform(0, math.tau)
            s = math.sqrt(1 - z * z)
            d = Vector((s * math.cos(a), s * math.sin(a), z))
            for at, n, i in view.through(eye, d):
                yield *view.who[i], n.dot(d) < 0, beyond and view.tree.ray_cast(at + d * .0005, d)[0] is None


def look_closely(view, obs, sheets, places, front, seen, rnd):
    """Small open pieces, such as a lamp far up in the ceiling, are easily missed: look straight at each. Where nobody can see one, as behind
    louvers, its front is the side whose light reaches what people do see."""
    some = places if len(places) < 40 else rnd.sample(places, 40)
    for o in obs:
        s, n = sheets[o.data.name], o.data.name
        weak = np.flatnonzero(s.is_open & (np.bincount(s.piece, seen[n], s.count) < 12))
        if not len(weak):
            continue
        N, C = s.geometry()
        size = np.linalg.norm(N, axis=1)
        m = np.array(o.matrix_world)
        C, N = C @ m[:3, :3].T + m[:3, 3], N @ np.linalg.inv(m[:3, :3])
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
        faces = defaultdict(list)
        for f in np.argsort(-size).tolist():
            if len(faces[s.piece[f]]) < 3:
                faces[s.piece[f]].append(f)
        for k in weak:
            met = 0
            for f in faces[k]:
                c, d = Vector(C[f]), Vector(N[f])
                for eye in some:
                    to = c - eye
                    for _, _, i in view.through(eye, to.normalized(), to.length + .01):
                        g = view.who[i][1]
                        if view.who[i][0] == n and s.piece[g] == k:
                            front[n][g] += Vector(N[g]).dot(to) < 0
                            seen[n][g] += 1
                            met += 1
                            break
            if met < 3:
                f = faces[k][0]
                c, lit = Vector(C[f]), [0, 0]
                for _ in range(80):
                    d = Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized()
                    side = d.dot(Vector(N[f])) < 0
                    hits = list(view.through(c + d * .002, d))
                    lit[side] += bool(hits) and any(view.free(hits[-1][0] - d * .002, eye) for eye in some[:12])
                if max(lit) > 2 + 1.5 * min(lit):
                    front[n][f] += 3 * (lit[0] > lit[1])
                    seen[n][f] += 3


def near_by(points):
    tree = KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    return tree


class Front:
    """An open piece k of sheet s, and how deep its back may lie behind each of its points. deep(points, directions): the depth that the
    surroundings allow. Finding this out once is enough: later only the surroundings of a tight spot change."""

    def __init__(self, s, k, thick, world, deep):
        tri = []
        for f in np.flatnonzero(s.piece == k):
            loop = s.vi[s.start[f]:s.start[f] + s.tot[f]]
            if len(loop) == 3:
                tri.append(loop)
            elif len(loop) == 4:
                tri += [loop[[0, 1, 2]], loop[[0, 2, 3]]]
            else:
                cut = np.array(tessellate_polygon([[Vector(p) for p in s.co[loop]]]))
                p = s.co[loop]
                want, got = np.cross(p - p[0], np.roll(p - p[0], -1, 0)).sum(0), np.cross(p[cut[:, 1]] - p[cut[:, 0]], p[cut[:, 2]] - p[cut[:, 0]]).sum(0)
                tri += [loop[c if want @ got > 0 else c[::-1]] for c in cut]
        tri = np.array(tri)
        first = np.zeros(s.at.max() + 1, int)
        first[s.at] = np.arange(len(s.at))
        T = s.at[tri]
        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
        ids, T = np.unique(T, return_inverse=True)
        self.T = T = T.reshape(-1, 3)
        self.P = P = s.co[first[ids]]
        N = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]) / 2
        size = np.linalg.norm(N, axis=1)
        self.unit = unit = N / np.maximum(size, 1e-12)[:, None]
        near = np.zeros_like(P)                  # which way the surface faces around each point, so that grooves don't count
        np.add.at(near, T.ravel(), np.repeat(N, 3, 0))
        middles = near_by(P[T].mean(1))
        for i, p in enumerate(P):
            near[i] += N[[f for _, f, _ in middles.find_range(p, thick * 1.2)]].sum(0)
        self.near = near = near / np.maximum(np.linalg.norm(near, axis=1), 1e-12)[:, None]
        square = np.zeros(len(P))                # a corner goes out further, so that both sides keep their thickness
        np.add.at(square, T.ravel(), np.repeat(size, 3) * np.einsum("ij,ij->i", np.repeat(unit, 3, 0), near[T.ravel()]))
        total = np.zeros(len(P))
        np.add.at(total, T.ravel(), np.repeat(size, 3))
        self.wider = np.minimum(1.4, 1 / np.maximum(square / np.maximum(total, 1e-12), .5))
        self.thick, self.world, self.points = thick, world, near_by(P)
        self.depth = np.full(len(P), thick)
        self.limit(range(len(P)), deep(self.out(P), -near @ world[:3, :3].T))

    def out(self, q):
        return q @ self.world[:3, :3].T + self.world[:3, 3]

    def limit(self, which, most):
        """The surroundings of a shallow place are shallow too, as the back runs straight between its points."""
        for i, m in zip(which, most):
            if m < self.thick:
                for _, j, d in self.points.find_range(self.P[i], .05 + 2 * (self.thick - m)):
                    self.depth[j] = min(self.depth[j], m + max(d - .05, 0) * .5)

    def tighten(self, spots, reach=.35, most=.004):
        """spots: where the back has to be thin, for a reason that deep() did not see."""
        w = self.out(self.P)
        for at in spots:
            which = np.flatnonzero(np.linalg.norm(w - np.array(at), axis=1) < reach)
            self.limit(which, [most] * len(which))


def backing(front, hidden, touches, space):
    """The back of a front: points, faces and normals. space: distance between its points, away from the edges. hidden(points): which of
    these world points nobody in the room can see. touches(points, to): which lie on other outer sheets, with the points `to` behind all of
    those."""
    P, T, near, depth, W = front.P, front.T, front.near, front.depth, front.out
    back = P - near * (depth * front.wider)[:, None]

    half = defaultdict(int)
    for a, b in np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]).tolist():
        half[a, b] += 1
        half[b, a] -= 1
    rim = [e for e, c in half.items() if c > 0]  # the front's edges, in the order its faces run
    edge = sorted({p for e in rim for p in e})
    if edge:
        # along each edge: outwards over the neighbouring sheet where they meet, else a little inwards, so that it never fights with what lines an opening
        away = np.zeros_like(P)
        for a, b in rim:
            d = P[b] - P[a]
            o = np.cross(d, near[a] + near[b])
            away[[a, b]] += o / max(np.linalg.norm(o), 1e-12)
        e = np.array(edge)
        away = away[e] / np.maximum(np.linalg.norm(away[e], axis=1), 1e-12)[:, None]
        wide = back[e] + away * depth[e][:, None]
        meets, slot = hidden(W(wide)) & hidden(W((wide + P[e]) / 2 + away * .01)), {p: n for n, p in enumerate(edge)}
        for a, b in rim:                         # all along the edge, not just at its ends
            a_, b_ = slot[a], slot[b]
            if meets[a_] or meets[b_]:
                q = np.linspace(.05, .95, 2 + min(18, int(np.linalg.norm(P[b] - P[a]) / .2)))[:, None]
                if not touches(W(P[a] + (P[b] - P[a]) * q), W(wide[a_] + (wide[b_] - wide[a_]) * q)).all():
                    meets[[a_, b_]] = False
        back[e] = np.where(meets[:, None], wide, back[e] - away * depth[e][:, None] * .12)

    rnd = np.random.default_rng(1)               # few points: every edge point, and some in between. Each other point joins the nearest along the surface
    kept, free = [], set(range(len(P))) - set(edge)

    def choose(among, space):
        grid = defaultdict(list)
        for i in kept:
            grid[tuple(np.floor(P[i] / space).astype(int))].append(i)
        for i in rnd.permutation(among):
            c = tuple(np.floor(P[i] / space).astype(int))
            if all(np.linalg.norm(P[i] - P[j]) >= space for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) for j in grid[c[0] + x, c[1] + y, c[2] + z]):
                grid[c].append(i)
                kept.append(int(i))

    links = defaultdict(list)
    for a, b in half:
        links[a].append((b, float(np.linalg.norm(P[a] - P[b]))))
    choose(sorted(free), space)
    least = depth.copy()                         # a face of the back may not stray further than its shallowest corner allows
    np.minimum.at(least, T.ravel(), np.repeat(depth[T].min(1), 3))
    for turn in range(14):
        own, far = np.arange(len(P)), np.full(len(P), np.inf)
        far[edge] = -1
        heap = [(0.0, i, i) for i in kept] + [(space * .35 + d, j, int(i)) for i in edge for j, d in links[i]]      # edge points reach less far
        heapq.heapify(heap)
        while heap:
            d, i, o = heapq.heappop(heap)
            if d < far[i]:
                far[i], own[i] = d, o
                for j, q in links[i]:
                    if d + q < far[j]:
                        heapq.heappush(heap, (d + q, j, o))
        gone = back - back[own]                  # bends need more points, or the back would cut the corner and come through one of the faces beside it
        off = np.abs(np.einsum("ij,ij->i", gone, near))
        np.maximum.at(off, T.ravel(), np.abs(np.einsum("ij,ij->i", gone[T.ravel()], np.repeat(front.unit, 3, 0))))
        bad = np.flatnonzero(off > np.minimum(least, depth[own]) * .5)
        if not len(bad):
            break
        choose(bad, space / (2 + turn) if turn < 7 else 1e-4)
    B = own[T]
    B = B[(B[:, 0] != B[:, 1]) & (B[:, 1] != B[:, 2]) & (B[:, 2] != B[:, 0])]
    net = defaultdict(int)                       # two faces that fell back to back cancel out; the back stays closed
    for a, b, c in B.tolist():
        r = (a, b, c) if a < b and a < c else (b, c, a) if b < c else (c, a, b)
        o = (r[0], r[2], r[1])
        if net.get(o, 0) > 0:
            net[o] -= 1
        else:
            net[r] += 1
    B = [(r[0], r[2], r[1]) for r, c in net.items() for _ in range(c)]

    used = sorted({i for f in B for i in f} | set(edge))
    slot = {i: n for n, i in enumerate(used)}
    pts, F = [back[used]], [[slot[i] for i in f] for f in B]
    nb = len(used)
    place = {p: n for n, p in enumerate(edge)}
    pts += [P[edge], back[edge]]
    F += [[nb + place[b], nb + place[a], nb + len(edge) + place[a], nb + len(edge) + place[b]] for a, b in rim]
    pts = np.concatenate(pts)
    nrm = np.zeros_like(pts)
    for f in F:
        q = pts[f]
        nrm[f] += np.cross(q[1] - q[0], q[2] - q[0]) + (np.cross(q[2] - q[0], q[3] - q[0]) if len(f) == 4 else 0)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
    return pts, F, nrm


def close(root, thick=.10, space=.45, rays=1500, also=(), skip=(), turns=4):
    """Turns what shows its back, and gives the outer sheets a back. also: more places to look from, such as behind a closed door.
    skip: names of objects that stay open on purpose. turns: how often to look for backs that reach into the room, at most."""
    bpy.context.view_layer.update()
    obs, rnd = drawn(root), random.Random(7)
    sheets = {o.data.name: Sheet(o.data) for o in obs}
    view = View(obs, sheets)
    places = eyes(root, view, also)
    front, seen, bare = ({n: np.zeros(len(s.tot), int) for n, s in sheets.items()} for _ in range(3))
    for n, f, ok, empty in look(view, places, rays, rnd, True):
        front[n][f] += ok
        seen[n][f] += 1
        bare[n][f] += empty
    look_closely(view, obs, sheets, places, front, seen, rnd)
    turned, both = 0, []
    outer = []
    for n, s in sheets.items():
        N, C = s.geometry()
        sign = np.where(s.turn, -1, 1)
        fore = np.bincount(s.piece, np.where(s.turn, seen[n] - front[n], front[n]), s.count)
        hits = np.bincount(s.piece, seen[n], s.count)
        size = np.bincount(s.piece, np.linalg.norm(N, axis=1), s.count)
        volume = np.bincount(s.piece, np.einsum("ij,ij->i", N, C - s.co.mean(0)) * sign, s.count)
        keep = np.bincount(s.piece, np.where(s.turn, -1, 1) * np.linalg.norm(N, axis=1), s.count) >= 0      # how most of it lay already
        good = np.where(hits >= 3, fore * 2 >= hits, np.where(s.is_open, keep, volume >= 0))
        which = s.turn ^ ~good[s.piece]
        turned += which.sum()
        s.flip(which)
        for k in np.flatnonzero(hits > 40):
            m = sheets[n].me.materials[s.mat[np.argmax(s.piece == k)]] if s.me.materials else None
            if .08 < fore[k] / hits[k] < .92 and not clear(m) and not thin_leaf(m):
                both.append((hits[k], n, m.name if m else "-", round(fore[k] / hits[k], 2)))
        empty = np.bincount(s.piece, bare[n], s.count)
        for k in np.flatnonzero(s.is_open & (empty > 20) & (empty > .25 * hits) & (size > .3)):
            f = np.flatnonzero(s.piece == k)
            most = np.bincount(s.mat[f], np.linalg.norm(N[f], axis=1)).argmax()
            if not clear(s.me.materials[most]) and not thin_leaf(s.me.materials[most]) and not any(o.data.name == n and o.name in skip for o in obs):
                outer.append((n, k, most))
    print(f"CLOSE turned {turned} faces of {sum(len(s.tot) for s in sheets.values())}, looking from {len(places)} places")
    for h, n, m, share in sorted(both, reverse=True)[:12]:
        print(f"    seen from both sides: {n} / {m}, {share:.0%} front, {h} looks")

    where = {o.data.name: np.array(o.matrix_world) for o in obs}
    view = View(obs, sheets)                     # as everything lies now
    flat, box = {}, {}
    for n, k, _ in outer:
        s, m = sheets[n], where[n]
        co, loops = s.co @ m[:3, :3].T + m[:3, 3], [s.vi[s.start[f]:s.start[f] + s.tot[f]].tolist() for f in np.flatnonzero(s.piece == k)]
        flat[n, k] = BVHTree.FromPolygons(co.tolist(), loops)
        own = co[np.unique(np.concatenate(loops))]
        box[n, k] = own.min(0) - .02, own.max(0) + .02
    around, seen_, met_ = near_by(places), {}, {}

    def hidden(points):
        out = []
        for p in points:
            key = tuple(np.round(p, 5))
            if key not in seen_:
                p = Vector(p)
                seen_[key] = not any(view.free(p, places[i]) for _, i, _ in around.find_n(p, len(places) if len(places) <= 100 else 50))
            out.append(seen_[key])
        return np.array(out)

    def deep(points, ways):
        out = np.full(len(points), thick)
        for i, (p, w) in enumerate(zip(points, ways)):
            p, w, gone = Vector(p), Vector(w).normalized(), .0015
            for _ in range(12):                  # from inside the wall, the first surface met from behind is where the next hollow begins
                at, nor, _, d = view.tree.ray_cast(p + w * gone, w, thick * 1.5 - gone)
                if at is None:
                    break
                gone += d + .0005
                if nor.dot(w) > .2:
                    out[i] = max(gone * .45, .004)
                    break
        return out

    def back_of(n, k):
        others = [t for key, t in flat.items() if key != (n, k) and (box[key][0] <= box[n, k][1]).all() and (box[key][1] >= box[n, k][0]).all()]

        def touches(q, to):
            out = np.zeros(len(q), bool)
            for i, (p, w) in enumerate(zip(q, to)):
                key = (n, k, *np.round(p, 5), *np.round(w, 5))
                if key not in met_:
                    met = [x for x in (t.find_nearest(Vector(p), .03) for t in others) if x[0] is not None]
                    met_[key] = bool(met) and all((Vector(w) - x[0]).dot(x[1]) < .001 for x in met)
                out[i] = met_[key]
            return out
        return backing(fronts[n, k], hidden, touches, space)

    fronts = {(n, k): Front(sheets[n], k, thick, where[n], deep) for n, k, _ in outer}
    backs = {key: back_of(*key) for key in fronts}
    def some_way():
        return Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized()

    todo = list(backs)                           # somebody who stepped out through an open door sees much of nothing, and rightly the outside of walls
    outdoors = {tuple(p) for p in places if sum(view.tree.ray_cast(p, some_way())[0] is None for _ in range(100)) > 30} if backs else set()
    looks = [(eye, some_way(), None, False) for eye in places if tuple(eye) not in outdoors for _ in range(rays)] if backs else []
    for turn in range(turns):                        # where backs reach into the room, make them thin, and look there again
        V, T, who = [], [], []
        for n, k in todo:
            P, F, _ = backs[n, k]
            T += [[len(V) + i for i in f] for f in F]
            V += (P @ where[n][:3, :3].T + where[n][:3, 3]).tolist()
            who += [(n, k)] * len(F)
        if not T:
            break
        tree, found = BVHTree.FromPolygons(V, T), defaultdict(list)
        for eye, d, before, same in looks:
            at, nor, i, gone = tree.ray_cast(eye, d)
            if at is not None and nor.dot(d) < 0:
                hits = list(view.through(eye, d, gone + .01))
                if not hits or view.clear[hits[-1][2]] or (hits[-1][0] - eye).length > gone + .0005:
                    found[tuple(eye)].append((who[i], at, d, before, same))
        if not turn:
            outdoors |= {eye for eye, f in found.items() if len(f) > rays * .12}
        # thin now, and still in the same look: that is the outside of the wall, seen through an opening, and no reason to search on beside it
        outside = {before for f in found.values() for _, _, _, before, same in f if same}
        new, looks = defaultdict(list), []
        for eye, f in found.items():
            for key, at, d, before, _ in f if eye not in outdoors else ():
                if before not in outside and all((at - q).length > .15 for q in new[key]):
                    new[key].append(at)
                    spot = (key, tuple(at))
                    looks += [(Vector(eye), d, spot, True)] + [(Vector(eye), (d + some_way() * .05).normalized(), spot, False) for _ in range(8)]
        todo = [key for key in backs if new[key]]
        if not todo:
            break
        print(f"    turn {turn + 1}: a back shows at {sum(map(len, new.values()))} new spots")
        for key in todo:
            fronts[key].tighten(new[key])
            backs[key] = back_of(*key)
    added = 0
    for n, k, most in outer:
        P, F, N = backs[n, k]
        sheets[n].extra.append((P, F, N, most))
        count = sum(len(f) - 2 for f in F)
        added += count
        print(f"    a back for {n} / {sheets[n].me.materials[most].name}: {count} triangles")
    for s in sheets.values():
        s.write()
    print(f"CLOSE {len(outer)} outer sheets are solid now, up to {thick * 100:.0f} cm, with {added} more triangles")
    if outer:                                    # the backs must never show in the room
        now = {o.data.name: Sheet(o.data) for o in obs}
        first = {n: len(s.tot) for n, s in sheets.items()}
        shown = defaultdict(int)
        total = 0
        where_ = {}
        last = View(obs, now)
        for eye in [p for p in places if tuple(p) not in outdoors]:
            met = [(n, f) for n, f, _, _ in look(last, [eye], 400, rnd)]
            backs_ = [(n, f) for n, f in met if f >= first[n]]
            if len(backs_) > 400 * .12:          # a place inside the wall itself, such as in a doorway
                continue
            total += len(met)
            for n, f in backs_:
                shown[n] += 1
                where_[n] = now[n].geometry_of(f)
        for n, c in shown.items():
            if c:
                print(f"    WATCH: the back of {n} shows in the room, {100 * c / total:.3f}% of looks, for example near {where_[n]}")
