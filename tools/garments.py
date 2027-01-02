"""What people wear over their clothes: aprons, pockets, buttons, knitted caps and glasses, fitted to the person who wears them.

A person file asks for them in "wears": a list such as [{"what": "apron", "color": [...]}, {"what": "cap", "color": [...]}].
person.py calls dress() here once the tunic and trousers hang on the body. Colors are linear, as everywhere in our person files.
    apron     color, metal          a gardener's apron: bib, straps, wide pocket and ties behind
    pockets   z, half, high, color  a patch pocket on either side of the front; z is how far under the waist it starts
    buttons   count, color, x       a row down the front, from the chest to the hem
    bands     color                 a reflecting band round each upper arm
    cap       color                 a knitted cap with a turned-up edge
    undercollar  color, high, room, kind, name   the collar of something worn beneath: high: meters over the outer collar; room: 0 at the neck, 1 at the outer collar
    glasses   color, size, cord     round glasses with clear lenses; cord: the color of a cord round the neck
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import materials

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
soft = lambda x: (lambda q: q * q * (3 - 2 * q))(np.clip(x, 0, 1))


def cloth_of(name, kind, color, rough=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = m.use_fake_user = True
    materials.dress(m, kind, tuple(color), rough=rough)
    return m


def plain(name, color, rough=.4, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = m.use_fake_user = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Alpha"].default_value = rough, metal, alpha
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    return m


class Wear:
    """c: what person.py hands over: J, bones, rig, mesh, bind, hems, cloth (draped pieces), head (points), eyes (points)."""

    def __init__(self, c):
        self.__dict__.update(c)
        T, R = self.cloth["tunic"], self.cloth["trousers"]
        td = T[2]
        self.waist = float(td["waist"])
        self.fine = td["end"]
        arm = [i for i, b in enumerate(self.bones) if b.startswith(("upper_arm", "forearm", "hand"))]
        self.TV, self.TW = T[0], td["weights"]
        body = self.TW[:, arm].sum(1) < .5
        self.body = self.TV[body]
        faces = [tuple(int(i) for i in f if i >= 0) for f in td["fine"]]
        self.tree = BVHTree.FromPolygons([tuple(v) for v in self.fine], faces)
        ring = self.body[np.abs(self.body[:, 2] - self.waist) < .03]
        self.cx, self.cy = 0.0, float((ring[:, 1].max() + ring[:, 1].min()) / 2)
        both = np.concatenate([self.body, R[2]["end"][R[2]["end"][:, 2] < self.waist - .02]])
        # how far the clothes reach out, by direction (0 is the front) and height
        a, r = np.arctan2(both[:, 0] - self.cx, self.cy - both[:, 1]), np.hypot(both[:, 0] - self.cx, both[:, 1] - self.cy)
        self.na, self.za = np.linspace(-np.pi, np.pi, 97), np.arange(.10, float(self.J["neck"][2]), .012)
        field = np.zeros((len(self.za), len(self.na)))
        for i, z in enumerate(self.za):
            near = np.abs(both[:, 2] - z) < .014
            for j, t in enumerate(self.na):
                k = near & (np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < .075)
                field[i, j] = r[k].max() if k.any() else 0
        self.field = field

    def reach(self, field, t, z):
        """Between the measured places, evenly."""
        j = np.clip((t + np.pi) / (2 * np.pi) * (len(self.na) - 1), 0, len(self.na) - 1.001)
        i = np.clip((z - self.za[0]) / .012, 0, len(self.za) - 1.001)
        i0, j0 = i.astype(int), j.astype(int)
        u, v = i - i0, j - j0
        return (field[i0, j0] * (1 - v) + field[i0, j0 + 1] * v) * (1 - u) + (field[i0 + 1, j0] * (1 - v) + field[i0 + 1, j0 + 1] * v) * u

    def like_cloth(self, V):
        """Bone weights: as the cloth beneath, and with the thighs below the hips, exactly as the skirt does."""
        W = np.zeros((len(V), len(self.bones)))
        for i in range(0, len(V), 256):
            d = np.linalg.norm(V[i:i + 256, None] - self.body[None], axis=2)
            n = np.argsort(d, 1)[:, :6]
            W[i:i + 256] = self.TW[self.which()[n]].mean(1)
        top = float(self.J["thigh_L"][2])
        leg = soft((top + .05 - V[:, 2]) / .17)[:, None]
        left = soft((V[:, 0] + .07) / .14)
        s = np.zeros_like(W)
        s[:, self.bones.index("thigh_L")], s[:, self.bones.index("thigh_R")] = left, 1 - left
        return W * (1 - leg) + s * leg

    def which(self):
        if not hasattr(self, "_which"):
            arm = [i for i, b in enumerate(self.bones) if b.startswith(("upper_arm", "forearm", "hand"))]
            self._which = np.flatnonzero(self.TW[:, arm].sum(1) < .5)
        return self._which

    def near(self, V):
        """For things sewn to the tunic: the cloth points around each point of theirs, and each one's share."""
        out = np.zeros((len(V), 24), int), np.zeros((len(V), 24))
        for i in range(0, len(V), 128):
            d = np.linalg.norm(V[i:i + 128, None] - self.TV[None], axis=2)
            n = np.argpartition(d, 24, 1)[:, :24]
            d = np.take_along_axis(d, n, 1)
            s = np.exp(-((d - d.min(1, keepdims=True)) / .008) ** 2)
            out[0][i:i + 128], out[1][i:i + 128] = n, s / s.sum(1, keepdims=True)
        return out

    def laid(self, V, shape, lift):
        """A sheet pressed onto the cloth from outside, rather than hung in front of it. It lies on the folds and bridges narrow ones."""
        P = V.reshape(*shape, 3)
        c = np.stack([np.full(shape, self.cx), np.full(shape, self.cy), P[..., 2]], -1)
        d = unit(P - c)
        r = np.linalg.norm(P - c, axis=-1)
        for i in range(shape[0]):
            for j in range(shape[1]):
                hit = self.tree.ray_cast(Vector(c[i, j] + d[i, j] * (r[i, j] + .04)), Vector(-d[i, j]), .09)
                if hit[0] is not None:
                    r[i, j] += .04 - hit[3]
        low = r.copy()
        for _ in range(4):
            q = np.pad(r, 1, mode="edge")
            r = np.maximum(low, (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4)
        return (c + d * (r + lift)[..., None]).reshape(-1, 3)

    def add(self, name, V, F, uv, mat, W=None, thick=.0016, deep=.012, hem=True, sewn=False, stiff=0):
        """stiff: every so many points are one hard thing, such as a button: it turns with the cloth and keeps its shape."""
        W = self.like_cloth(V) if W is None else W
        if hem:
            V, F, uv, W = self.hems(V, F, uv, W, thick, deep)
        ob = self.mesh(name, V, F, uv, [mat])
        if sewn:                                 # it moves and folds with the cloth under it
            V = np.asarray(V, float)
            n, s = self.near(V)
            W = (self.TW[n] * s[:, :, None]).sum(1)
            if stiff:
                W = np.repeat(W.reshape(-1, stiff, W.shape[1]).mean(1), stiff, 0)
            td = self.cloth["tunic"][2]
            ob.shape_key_add(name="Basis")
            for key, q in zip(td["names"], td["moves"]):
                go = (q[n] * s[:, :, None]).sum(1)
                for a in range(0, len(V) if stiff else 0, stiff or 1):          # the nearest turn and shift without stretching
                    P, Q = V[a:a + stiff], V[a:a + stiff] + go[a:a + stiff]
                    cp, cq = P.mean(0), Q.mean(0)
                    u, _, vt = np.linalg.svd((P - cp).T @ (Q - cq))
                    turn = vt.T @ np.diag([1, 1, np.sign(np.linalg.det(vt.T @ u.T))]) @ u.T
                    go[a:a + stiff] = (P - cp) @ turn.T + cq - P
                if np.linalg.norm(go, axis=1).max() > 4e-4:
                    ob.shape_key_add(name=str(key)).data.foreach_set("co", (V + go).ravel())
        self.bind(ob, self.rig, W, self.bones)
        self.made.append(ob)
        return ob

    def sheet(self, t0, t1, zs, lift, tile, nu=41, field=None, fold=None):
        """Cloth over the front: between angles t0 and t1 (one pair for each height in zs, from the top down)."""
        field = self.field if field is None else field
        nv = len(zs)
        u = np.linspace(0, 1, nu)
        t = np.array([a + (b - a) * u for a, b in zip(t0, t1)])
        z = np.repeat(np.asarray(zs)[:, None], nu, 1)
        r = self.reach(field, t, z) + lift
        if fold is not None:
            r = r + fold(t, z)
        V = np.stack([self.cx + r * np.sin(t), self.cy - r * np.cos(t), z], -1)
        F, uv = [], []
        s = np.concatenate([np.zeros((nv, 1)), np.cumsum(np.linalg.norm(np.diff(V, axis=1), axis=2), 1)], 1)
        s = s - s[:, nu // 2:nu // 2 + 1]
        for i in range(nv - 1):
            for j in range(nu - 1):
                q = ((i + 1, j), (i + 1, j + 1), (i, j + 1), (i, j))
                F.append(tuple(a * nu + b for a, b in q))
                uv.append(np.array([[s[a, b], z[a, b]] for a, b in q]) / tile)
        return V.reshape(-1, 3), F, uv

    def ribbon(self, path, out, width, tile, thick=.0022):
        """A flat band with real edges along a path; out: which way its face looks."""
        go = unit(np.gradient(path, axis=0))
        side = unit(np.cross(go, out))
        out = unit(np.cross(side, go))
        prof = [(-.5, 0), (-.5, .7), (-.46, 1), (.46, 1), (.5, .7), (.5, 0)]
        V = np.array([p + s * width * a + o * thick * b for p, s, o in zip(path, side, out) for a, b in prof])
        k, n = len(prof), len(path)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        F, uv = [], []
        for i in range(n - 1):
            for j in range(k - 1):
                q = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
                F.append(tuple(a * k + b for a, b in q))
                uv.append(np.array([[prof[b][0] * width, run[a]] for a, b in q]) / tile)
        for i, flip in ((0, 1), (n - 1, -1)):
            F.append(tuple(i * k + j for j in range(k))[::flip])
            uv.append(np.array([[prof[j][0] * width, prof[j][1] * thick] for j in range(k)][::flip]) / tile)
        return V, F, uv

    def on_cloth(self, p, lift):
        q, n, _, _ = self.tree.find_nearest(Vector(p))
        q, n = np.array(q), np.array(n)
        n = n if n @ (np.asarray(p) - np.array([self.cx, self.cy, p[2]]) + np.array([0, 0, .02])) > 0 else -n
        return q + n * lift, n

    # ---- the things themselves
    def apron(self, color, metal=(.62, .42, .22)):
        J, tile = self.J, materials.tile("canvas")
        mat = cloth_of("Apron", "canvas", color)
        top, low = float(J["chest"][2]) + .055, float(J["shin_L"][2]) + .085
        f = self.field.copy()                    # it hangs: what sticks out above holds it off what is below
        for i in range(len(self.za) - 2, -1, -1):
            f[i] = np.maximum(f[i], f[i + 1] - .0022)
        for _ in range(3):
            f = (np.roll(f, 1, 1) + 2 * f + np.roll(f, -1, 1)) / 4
            f[1:-1] = np.maximum(f[1:-1], (f[:-2] + 2 * f[1:-1] + f[2:]) / 4)
        zs = np.r_[np.linspace(top, self.waist + .03, 20), np.linspace(self.waist + .015, low, 36)]
        half = np.where(zs > self.waist + .025, .100 + .025 * soft((top - zs) / (top - self.waist)), 0)
        r0 = self.reach(f, np.zeros_like(zs), zs) + .006
        side = np.where(half > 0, half / r0, .72 + .62 * soft((self.waist + .02 - zs) / .05))
        for _ in range(2):
            side[1:-1] = (side[:-2] + 2 * side[1:-1] + side[2:]) / 4
        fold = lambda t, z: .009 * np.sin(t * 6.5 + .8) * soft((self.waist - .05 - z) / .40) + .004 * np.sin(t * 13 + z * 5) * soft((self.waist - .02 - z) / .3)
        V, F, uv = self.sheet(-side, side, zs, .0062, tile, 49, f, fold)
        self.add("Apron", V, F, uv, mat)
        zp = np.linspace(self.waist - .085, self.waist - .255, 13)
        rp = float(self.reach(f, np.zeros(1), zp[:1])[0])
        V, F, uv = self.sheet(np.full(13, -.135 / rp), np.full(13, .135 / rp), zp, .0098, tile, 25, f, fold)
        self.add("Apron_Pocket", V, F, uv, mat)
        # straps: from the bib's corners over the shoulders and round the neck
        half_top = half[0] - .014
        neck = float(J["neck"][2])
        marks = np.array([[half_top, -.2, top - .012], [half_top * .98, -.2, top + .05], [.092, -.10, neck - .02], [.096, -.01, neck + .01], [.080, .065, neck + .01], [0, .11, neck - .015]])
        marks = np.concatenate([marks, marks[-2::-1] * [-1, 1, 1]])
        s = np.linspace(0, len(marks) - 1, 61)
        path = np.stack([np.interp(s, np.arange(len(marks)), marks[:, k]) for k in range(3)], 1)
        for _ in range(4):
            path[1:-1] = (path[:-2] + 2 * path[1:-1] + path[2:]) / 4
        got = [self.on_cloth(p, .0045) for p in path]
        P, N_ = np.array([g[0] for g in got]), np.array([g[1] for g in got])
        for _ in range(5):
            P[1:-1], N_[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4, (N_[:-2] + 2 * N_[1:-1] + N_[2:]) / 4
        V, F, uv = self.ribbon(P, unit(N_), .024, tile)
        self.add("Apron_Straps", V, F, uv, mat, hem=False)
        # ties behind, with a bow
        begin = float(np.interp(self.waist + .004, zs[::-1], side[::-1])) - .07      # sewn under the apron's edge
        t = np.linspace(begin, 2 * np.pi - begin, 49)
        tt = (t + np.pi) % (2 * np.pi) - np.pi
        zt = np.full(len(t), self.waist + .004)
        r = np.full(len(t), np.nan)
        for i, a in enumerate(tt):
            hit = self.tree.ray_cast(Vector((self.cx, self.cy, zt[i])), Vector((math.sin(a), -math.cos(a), 0)), .3)
            r[i] = hit[3] if hit[0] is not None else np.nan
        k = np.isfinite(r)
        r = np.interp(np.arange(len(t)), np.flatnonzero(k), r[k]) + .003
        for _ in range(2):
            r[1:-1] = np.maximum(r[1:-1], (r[:-2] + r[2:]) / 2)
        P = np.stack([self.cx + r * np.sin(tt), self.cy - r * np.cos(tt), zt], 1)
        V, F, uv = self.ribbon(P, P - [self.cx, self.cy, 0] * np.array([1, 1, 0]) - np.array([0, 0, 1]) * P[:, 2:], .022, tile)
        self.add("Apron_Ties", V, F, uv, mat, hem=False)
        knot = P[24] + [0, .001, 0]
        a = np.linspace(0, 2 * np.pi, 25)
        for k, s in enumerate((-1, 1)):
            loop = knot + np.stack([s * .046 * (1 - np.cos(a)) / 2 * 1.3, .002 + .004 * np.abs(np.sin(a / 2)) + .002 * np.sin(a), .016 * np.sin(a) - .018 * (1 - np.cos(a)) / 2], 1)
            V, F, uv = self.ribbon(loop, np.stack([s * np.cos(a) * 0 + .001, .4 + 0 * a, np.sin(a) + 1e-3], 1), .019, tile)
            self.add(f"Apron_Bow_{k + 1}", V, F, uv, mat, hem=False)
            q = np.linspace(0, 1, 14)
            zq = knot[2] - .085 * q
            rq = np.maximum.accumulate(self.reach(self.field, np.full(14, np.pi), zq)) + .004
            tail = np.stack([knot[0] + s * (.006 + .026 * q), self.cy + rq + .002 * np.sin(q * 5), zq], 1)
            V, F, uv = self.ribbon(tail, np.tile([0, 1., 0], (14, 1)), .019, tile)
            self.add(f"Apron_Tail_{k + 1}", V, F, uv, mat, hem=False)

    def pockets(self, z=.04, half=.075, high=.15, color=(.5, .5, .5), kind="canvas", at=.115, flap=False):
        mat = cloth_of("Pocket", kind, color)
        tile = materials.tile(kind)
        zs = np.linspace(self.waist - z, self.waist - z - high, 13)
        r = float(self.reach(self.field, np.array([.6]), zs[6:7])[0])
        for s, n in ((1, "L"), (-1, "R")):
            m = s * math.asin(min(.95, at / r))
            V, F, uv = self.sheet(np.full(13, m - half / r), np.full(13, m + half / r), zs, .0036, tile, 15)
            self.add("Pocket_" + n, self.laid(V, (13, 15), .0030), F, uv, mat, sewn=True)
            if flap:
                zf = np.linspace(zs[0] + .012, zs[0] - .048, 7)
                V, F, uv = self.sheet(np.full(7, m - half * 1.05 / r), np.full(7, m + half * 1.05 / r), zf, .0072, tile, 15)
                self.add("Pocket_Flap_" + n, self.laid(V, (7, 15), .0062), F, uv, mat, sewn=True)

    def buttons(self, count=6, color=(.10, .06, .035), x=.0, size=.0095, metal=0.0):
        mat = plain("Buttons", color, .35, metal)
        hem = float(self.body[:, 2].min())
        V, F, uv, W = [], [], [], []
        for z in np.linspace(float(self.J["chest"][2]) + .075, hem + .10, count):
            q, n, _, _ = self.tree.ray_cast(Vector((x, self.cy - .5, z)), Vector((0, 1, 0)))
            p, n = np.array(q), unit(np.array(n))
            n = unit((n if n[1] < 0 else -n) + [0, -1.5, 0])      # a button sits level, whatever fold is under it
            e1 = unit(np.cross(n, [0, 0, 1.]))
            e2 = np.cross(n, e1)
            a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
            at = len(V)
            prof = [(1, 0), (1, .0028), (.90, .0038), (.74, .0036), (.66, .0026), (.25, .0026)]
            for r, h in prof:
                V += [p + size * r * (math.cos(b) * e1 + math.sin(b) * e2) + n * (h + .0002) for b in a]
            for i in range(len(prof) - 1):
                F += [(at + i * 20 + j, at + i * 20 + (j + 1) % 20, at + (i + 1) * 20 + (j + 1) % 20, at + (i + 1) * 20 + j) for j in range(20)]
            F.append(tuple(at + (len(prof) - 1) * 20 + j for j in range(20)))
            w = self.like_cloth(p[None])
            W.append(np.repeat(w, len(prof) * 20, 0))
        V = np.array(V)
        self.add("Buttons", V, F, [np.array([[V[i][0], V[i][2]] for i in f]) * 8 for f in F], mat, np.concatenate(W), hem=False, sewn=True, stiff=len(prof) * 20)

    def bands(self, color=(.75, .77, .78), wide=.045, down=.62):
        mat = plain("Reflector", color, .42)
        rows, n = np.array([(-.5, -.0006), (-.5, .0012), (-.48, .0017), (-.25, .0018), (0, .0018), (.25, .0018), (.48, .0017), (.5, .0012), (.5, -.0006)]), 48
        for s in "LR":
            a, b = np.array(self.J["upper_arm_" + s]), np.array(self.J["forearm_" + s])
            ax = unit(b - a)
            e1 = unit(np.cross(ax, [0, 1., 0]))
            e2 = np.cross(ax, e1)
            around = [math.cos(t) * e1 + math.sin(t) * e2 for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]
            far = np.zeros((len(rows), n))
            for i, (w, _) in enumerate(rows):
                o = a + (b - a) * down + ax * w * wide
                for j, d in enumerate(around):
                    hit = self.tree.ray_cast(Vector(o), Vector(d), .13)
                    far[i, j] = hit[3] if hit[0] is not None else np.nan
            for i in range(len(rows)):
                k = np.isfinite(far[i])
                far[i] = np.interp(np.arange(n), np.flatnonzero(k), far[i][k], period=n)
            tight = far
            for _ in range(4):
                tight = np.maximum((np.roll(tight, 1, 1) + 2 * tight + np.roll(tight, -1, 1)) / 4, far - .0004)
            V = np.array([a + (b - a) * down + ax * w * wide + d * (tight[i, j % n] + h) for i, (w, h) in enumerate(rows) for j, d in enumerate(around + around[:1])])
            F, uv = [], []
            for i in range(len(rows) - 1):
                for j in range(n):
                    q = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
                    F.append(tuple(x * (n + 1) + y for x, y in q))
                    uv.append(np.array([[y / n, rows[x][0]] for x, y in q]))
            p, q, w_ = (V[list(F[4 * n])][k] for k in range(3))
            if np.cross(q - p, w_ - q) @ around[0] < 0:
                F, uv = [f[::-1] for f in F], [u[::-1] for u in uv]
            near = np.argsort(np.linalg.norm(V[:, None] - self.TV[None], axis=2), 1)[:, :6]
            self.add("Band_" + s, V, F, uv, mat, self.TW[near].mean(1), hem=False)

    def on_head(self, name, V, F, uv, mat):
        W = np.zeros((len(V), len(self.bones)))
        W[:, self.bones.index("head")] = 1
        return self.add(name, V, F, uv, mat, W, hem=False)

    def cap(self, color, edge=.052):
        mat, tile = cloth_of("Cap", "knit", color), materials.tile("knit")
        eye = self.eyes.mean(0)
        c = np.array([0, eye[1] + .088, eye[2] + .040])
        H = self.head - c
        n, k = 72, 26
        around = np.linspace(0, 2 * np.pi, n + 1)
        low = lambda t: .016 - .016 * (1 - math.cos(t)) / 2 - .016 * (1 - math.cos(t)) / 2      # t 0 is the front: over the forehead, down to the nape
        H = H[np.abs(H[:, 0]) < .079]            # without the ears
        dirs = unit(H)
        R = np.linalg.norm(H, axis=1)

        def skull(d):
            q = dirs @ d
            m = q > .975
            return R[m].max() if m.any() else .1
        way, far = np.zeros((k + 1, n, 3)), np.zeros((k + 1, n))
        for i in range(k + 1):                   # from the edge up to the crown
            for j, t in enumerate(around[:-1]):
                e = math.asin(np.clip(low(t) / .10, -.9, .9))
                el = e + (math.pi / 2 - e) * i / k
                way[i, j] = math.sin(t) * math.cos(el), -math.cos(t) * math.cos(el), math.sin(el)
                far[i, j] = skull(way[i, j])

        def even(q):
            q = (np.roll(q, 1, 1) + 2 * q + np.roll(q, -1, 1)) / 4
            q[-1] = q[-2:].mean()
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
            return q
        knit = far
        for step in range(30):                   # stretched over the head: it bridges hollows and shows no bumps
            knit = even(knit)
            if step < 24:
                knit = np.maximum(knit, far - .0025)
        round_ = soft((np.arange(k + 1) / k - .55) / .40)[:, None]       # the crown is one even dome
        knit = knit * (1 - round_) + max(knit[-6].mean(), far[-3:].max()) * round_
        gap = math.cos(math.pi / 2 / k)
        for _ in range(200):                     # pulled tight from edge to crown, so it never curves inward
            knit[1:-1] = np.maximum(knit[1:-1], 2 * knit[:-2] * knit[2:] * gap / (knit[:-2] + knit[2:]))
        rise = np.sin(np.pi * np.arange(k + 1) / k)[:, None]
        V0 = way * (knit + .0075 + .007 * rise)[..., None]
        V0 = np.concatenate([V0, V0[:, :1]], 1)
        up = np.cumsum(np.linalg.norm(np.diff(V0, axis=0), axis=2).mean(1))
        m = int(np.searchsorted(up, edge)) + 1
        out_ = unit(V0 * [1, 1, .55])
        # inside edge, turned up outside, over its own top, then on to the crown
        turn = [V0[0] - out_[0] * .003 + [0, 0, .012], V0[0] - [0, 0, .002], V0[0] + out_[0] * .0045 - [0, 0, .003]]
        turn += [V0[i] + out_[i] * (.0078 + .0012 * math.sin(i / m * 3.1)) for i in range(0, m + 1)]
        turn += [V0[m] + out_[m] * .0066 + [0, 0, .0025], V0[m] + out_[m] * .0015 + [0, 0, .0010]]
        G = np.array(turn + [V0[i] for i in range(m + 1, k + 1)])
        rib = np.sin(around * 44) * .0013        # the turned edge is ribbed
        G[3:len(turn) - 1] += out_[0][None] * rib[None, :, None]
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]
        V = (G + c).reshape(-1, 3)
        F, uv = [], []
        for i in range(len(G) - 1):
            for j in range(n):
                q = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
                F.append(tuple(a * (n + 1) + b for a, b in q))
                uv.append(np.array([[b / n * .6, run[a]] for a, b in q]) / tile)
        self.on_head("Cap", V, F, uv, mat)

    def undercollar(self, color, high=.006, room=.6, kind="knit", name="Undercollar"):
        neck, n, k = np.asarray(self.J["neck"], float), 64, 7
        skin = self.head[(self.head[:, 2] < self.eyes[:, 2].mean() - .13)]
        cloth = self.TV[(self.TV[:, 2] > neck[2] - .03) & (np.abs(self.TV[:, 0]) < .10)]
        c = np.array([0, (skin[:, 1].min() + skin[:, 1].max()) / 2 + .004])
        polar = lambda P: (np.arctan2(P[:, 0], c[1] - P[:, 1]), np.hypot(P[:, 0], P[:, 1] - c[1]))
        (ca, cr), (sa, sr) = polar(cloth), polar(skin)
        around = np.linspace(0, 2 * np.pi, n, endpoint=False)
        gap = lambda a, t: np.abs((a - t + np.pi) % (2 * np.pi) - np.pi)
        top, edge, inner = np.zeros(n), np.zeros(n), np.zeros((k, n))
        for j, t in enumerate(around):
            near = (gap(ca, t) < .12) & (cr < .115)
            top[j] = cloth[near, 2].max()
            edge[j] = cr[near & (cloth[:, 2] > top[j] - .012)].min()
        even = lambda v: (np.roll(v, 1, -1) + 2 * v + np.roll(v, -1, -1)) / 4
        for _ in range(4):
            top, edge = even(top), even(edge)
        up = np.linspace(-.022, high, k)
        for i, h in enumerate(up):
            for j, t in enumerate(around):
                near = (gap(sa, t) < .16) & (np.abs(skin[:, 2] - top[j] - h) < .010)
                inner[i, j] = sr[near].max() if near.any() else edge[j] - .012
        for _ in range(3):
            inner = even(inner)
        R_ = np.minimum(inner + .004 + room * np.maximum(edge - .006 - inner - .004, 0), np.where(up[:, None] > -.006, np.maximum(edge - .0045, inner + .0025), edge - .0045))
        V = np.stack([R_ * np.sin(around), c[1] - R_ * np.cos(around), top + up[:, None]], -1).reshape(-1, 3)
        F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)]
        tile = materials.tile(kind)
        uv = [np.array([(x * .0062 / tile, y * .0075 / tile) for x, y in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))]) for i in range(k - 1) for j in range(n)]
        self.add(name, V, F, uv, cloth_of(name, kind, color), thick=.0022, deep=.010)

    def glasses(self, color=(.45, .30, .14), size=.0225, cord=None):
        """cord: the color of a cord from the ends of its arms round the back of the neck."""
        wire, lens = plain("Glasses", color, .28, 1.0), plain("Lens", (.9, .95, 1.), .04, 0, .10)
        sides = [self.eyes[self.eyes[:, 0] * s > 0].mean(0) for s in (1, -1)]
        front = self.eyes[:, 1].min() - .0135
        V, F, uv = [], [], []

        def tube(path, r, closed=False, k=8):
            path = np.asarray(path, float)
            go = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0)) if closed else unit(np.gradient(path, axis=0))
            up = unit(np.cross(go, np.tile([.13, .21, .97], (len(path), 1))))
            si = np.cross(go, up)
            at = len(V)
            for p, a, b in zip(path, up, si):
                V.extend(p + r * (math.cos(t) * a + math.sin(t) * b) for t in np.linspace(0, 2 * np.pi, k, endpoint=False))
            m = len(path)
            for i in range(m if closed else m - 1):
                for j in range(k):
                    F.append((at + i * k + j, at + i * k + (j + 1) % k, at + (i + 1) % m * k + (j + 1) % k, at + (i + 1) % m * k + j))
        a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        LV, LF = [], []
        rims, ends = [], []
        for e, s in zip(sides, (1, -1)):
            o = np.array([e[0] + s * .001, front, e[2] - .003])
            tilt = np.array([s * .10, 1.0, -.10])            # wrapped a little round the face, leaning in at the bottom
            ring = np.stack([o[0] + size * np.cos(a), np.full(48, o[1]), o[2] + size * .94 * np.sin(a)], 1)
            ring[:, 1] += (ring[:, 0] - o[0]) * s * tilt[0] * 1.6 - (ring[:, 2] - o[2]) * tilt[2] * -1.0
            tube(ring, .00085, True)
            rims.append((o, ring))
            at = len(LV)
            LV += [ring.mean(0) - [0, .0012, 0]] + list(ring)
            LF += [(at, at + 1 + (i + 1) % 48, at + 1 + i) for i in range(48)]
            hinge = ring[np.argmax(ring[:, 0] * s)] + [0, 0, .004]
            q = self.head
            wide = lambda y: (q[(np.abs(q[:, 1] - y) < .006) & (np.abs(q[:, 2] - hinge[2]) < .006) & (q[:, 0] * s > 0)][:, 0] * s)
            ys = np.linspace(hinge[1] + .012, hinge[1] + .100, 12)
            path = [hinge, hinge + [s * .004, .003, 0]]
            x0, y0 = abs(hinge[0]) + .004, hinge[1] + .003
            need = [(w[w < .080].max() + .0012 - x0) / (y - y0) for y in ys if y > y0 + .03 for w in [wide(y)] if (w < .080).any()]
            lean = float(np.clip(max(need, default=.05), 0, .22))      # one straight arm that just clears the temple
            path += [np.array([s * (x0 + lean * (y - y0)), y, hinge[2] - .002 * (y - ys[0]) / .1]) for y in ys]
            path += [path[-1] + [0, .010, -.006], path[-1] + [-s * .001, .017, -.020], path[-1] + [-s * .002, .019, -.032]]
            tube(path, .0009)
            ends.append(path[-1])
        (o1, r1), (o2, r2) = rims
        l, r = r1[np.argmin(r1[:, 0])] + [0, 0, .003], r2[np.argmax(r2[:, 0])] + [0, 0, .003]
        s = np.linspace(0, 1, 11)[:, None]
        tube(l + (r - l) * s + np.array([0, -.0035, .0045]) * np.sin(np.pi * s), .0010)
        V = np.array(V)
        self.on_head("Glasses", V, F, [np.zeros((len(f), 2)) for f in F], wire)
        self.on_head("Glasses_Lenses", np.array(LV), LF, [np.zeros((3, 2)) for f in LF], lens)
        if cord:                                 # it hangs from behind the ears, outside the collar, round the nape
            T = self.TV[np.abs(self.TV[:, 0]) < .03]
            nape = T[(T[:, 1] > self.cy) & (T[:, 2] > T[:, 2].max() - .03)]
            back = np.array([0, nape[:, 1].max() + .004, nape[:, 2].max() - .016])
            ends.sort(key=lambda p: p[0])
            side = [np.array([math.copysign(abs(back[1] - p[1]) * .0 + .074, p[0]), p[1] + .022, back[2] + .012]) for p in ends]
            marks = np.array([ends[0], ends[0] + [0, .004, -.018], side[0], back * [1, 1, 1] + [-.036, -.014, .002], back, back + [.036, -.014, .002], side[1], ends[1] + [0, .004, -.018], ends[1]])
            at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(marks, axis=0), axis=1))]
            way = np.stack([np.interp(np.linspace(0, at[-1], 72), at, marks[:, j]) for j in range(3)], 1)
            for _ in range(25):
                way[1:-1] = (way[:-2] + 2 * way[1:-1] + way[2:]) / 4
            V, F = [], []
            tube(way, .0009, k=6)
            V = np.array(V)
            up = soft((V[:, 2] - back[2] - .004) / max(.02, ends[0][2] - back[2] - .012))[:, None]
            W = self.like_cloth(V) * (1 - up)
            W[:, self.bones.index("head")] += up[:, 0]
            self.add("Glasses_Cord", V, F, [np.zeros((len(f), 2)) for f in F], plain("Cord", cord, .8), W, hem=False)


def dress(things, context):
    made = []
    w = Wear({**context, "made": made})
    for t in things:
        t = dict(t)
        getattr(w, t.pop("what"))(**t)
    return made
