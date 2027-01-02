"""The part of lod.py that runs inside Blender. Reads one full model and works out its lighter versions: shapes and textures.

    python tools/run_blender.py --shape tools/lod_make.py <jobs.json>

With LOD_COUNT=1 set, each step says how many rays it cast and how many nearest points it looked up. That is its cost; seconds mean nothing on this computer.

How a lighter version is made:
  1. What nobody can see is left out: every triangle is tested with rays from all around.
  2. The model falls apart into its loose pieces. Each piece gets many simpler stand-ins: itself with fewer triangles, a turned shape with fewer
     sides, a box, a flat plate, or nothing. Each stand-in is measured against the real piece.
  3. The triangles go where they keep the most of the outline. So a thin mast survives, and a bevel doesn't.
     Small window holes in a hull are closed first, and one of the few lights that a model has always stays.
  4. The farthest version is one closed shape around the whole, or a flat picture of what is flat: whichever keeps the outline best from all sides.
  5. Color, roughness, light and shape of the full model are baked onto the result, piece and all that it lost.
"""
import copy
import json
import math
import os
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_set import load, values  # noqa: E402
from lod import EMPTY, HEIGHT, HIDDEN, RECOLOR, SCREEN, SWITCH, matrix  # noqa: E402

rng = np.random.default_rng(1)
SHEEN = .09                                                            # how much of a fuzz color (KHR_materials_sheen) an eye sees on average over a round body
COUNT, STEP = {}, [""]                                                 # with LOD_COUNT set: how often each step asks what a ray meets or what lies nearest


class Counted:
    """A search tree that keeps count of what it is asked."""
    def __init__(self, tree, size):
        self.tree = tree
        self.add("triangles sorted into trees", size)

    @staticmethod
    def add(what, n=1):
        COUNT[STEP[0], what] = COUNT.get((STEP[0], what), 0) + n

    def ray_cast(self, *a):
        self.add("rays")
        return self.tree.ray_cast(*a)

    def find_nearest(self, *a):
        self.add("nearest points")
        return self.tree.find_nearest(*a)

    def find_nearest_range(self, *a):
        self.add("nearest points")
        return self.tree.find_nearest_range(*a)


def plant(V, F):
    tree = BVHTree.FromPolygons(V, F, all_triangles=True)
    return Counted(tree, len(F)) if os.environ.get("LOD_COUNT") else tree


def step(name):
    STEP[0] = name


unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-20)
apply = lambda m, p: p @ m[:3, :3].T + m[:3, 3]


def directions(n):
    i = np.arange(n) + .5
    z, a = 1 - 2 * i / n, i * math.pi * (1 + 5 ** .5)
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


AROUND = directions(56)


def bvh(tri):
    tri = tri.reshape(-1, 3)
    return plant(tri.tolist(), np.arange(len(tri)).reshape(-1, 3).tolist()) if len(tri) else None


def area_of(tri):
    return np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2


def scatter(tri, n, weight=None):
    """n points spread evenly over triangles, with the triangle each lies on."""
    a = area_of(tri) * (1 if weight is None else weight)
    if a.sum() <= 0:
        return np.zeros((0, 3)), np.zeros(0, int)
    c = np.cumsum(a) / a.sum()
    k = np.minimum(np.searchsorted(c, (np.arange(n) + rng.random(n)) / n), len(a) - 1)
    u = rng.random((n, 2))
    u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
    t = tri[k]
    return t[:, 0] + u[:, :1] * (t[:, 1] - t[:, 0]) + u[:, 1:] * (t[:, 2] - t[:, 0]), k


def nearest(tree, points, facing=None, far=0):
    """Distance from each point to a surface. With `facing`, one that looks the other way doesn't count, up to the distance `far`."""
    f = tree.find_nearest
    d = np.array([f(p)[3] for p in points.tolist()]) if len(points) else np.zeros(0)
    if facing is not None:
        for i in np.nonzero(d < far)[0].tolist():
            n = Vector(facing[i].tolist())
            d[i] = min((h[3] for h in tree.find_nearest_range(Vector(points[i].tolist()), far) if h[1].dot(n) > 0), default=far)
    return d


# ---------------------------------------------------------------- the full model
class Full:
    def __init__(self, path):
        self.j, self.blob = load(path)
        j = self.j
        self.nodes, self.path = j["nodes"], path
        self.names = [n.get("name", str(i)) for i, n in enumerate(self.nodes)]
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", [])}
        self.mats = j.get("materials", []) or [{}]
        self.skin = j["skins"][0] if j.get("skins") else None
        self.images = {}
        self.order = []
        stack = [i for i in range(len(self.nodes)) if i not in self.parent]
        while stack:
            i = stack.pop()
            self.order.append(i)
            stack += self.nodes[i].get("children", [])
        self.local = {i: matrix(n) for i, n in enumerate(self.nodes)}
        self.rest = self.world({})
        self.poses = [({}, None)] + list(self.sample())
        self.worlds = [self.rest] + [self.world(p) for p, _ in self.poses[1:]]
        size = lambda w, i: abs(np.linalg.det(w[i][:3, :3]))           # a part that is shrunk to nothing at rest is measured at its largest
        self.away = {i for i in self.order if size(self.rest, i) < 1e-12}
        self.show = {i: max(self.worlds, key=lambda w: size(w, i))[i] if i in self.away else self.rest[i] for i in self.order}
        self.read()

    def world(self, pose):
        out = {}
        for i in self.order:
            m = self.local[i]
            if i in pose:
                m = matrix(dict({k: v for k, v in self.nodes[i].items() if k in ("translation", "rotation", "scale")}, **pose[i]))
            out[i] = out[self.parent[i]] @ m if i in self.parent else m
        return out

    def sample(self):
        """Every clip at a handful of moments: {node: how it stands}, clip name."""
        for a in self.j.get("animations", []):
            tracks = []
            for c in a["channels"]:
                s = a["samplers"][c["sampler"]]
                if c["target"]["path"] != "weights":
                    tracks.append((c["target"]["node"], c["target"]["path"], values(self.j, self.blob, s["input"]).ravel(), values(self.j, self.blob, s["output"])))
            if not tracks or self.skin:
                continue
            end = max(t[2][-1] for t in tracks)
            for when in np.linspace(0, end, 13):
                pose = {}
                for node, path, T, V in tracks:
                    i = int(np.clip(np.searchsorted(T, when, side="right") - 1, 0, max(0, len(T) - 2)))
                    f = float(np.clip((when - T[i]) / max(T[i + 1] - T[i], 1e-9), 0, 1)) if len(T) > 1 else 0
                    a_, b_ = V[i], V[min(i + 1, len(T) - 1)]
                    b_ = -b_ if path == "rotation" and (a_ * b_).sum() < 0 else b_
                    v = a_ + (b_ - a_) * f
                    pose.setdefault(node, {})[path] = (v / np.linalg.norm(v) if path == "rotation" else v).tolist()
                yield pose, a["name"]

    def bone_above(self, i):
        joints = set(self.skin["joints"])
        while i is not None and i not in joints:
            i = self.parent.get(i)
        return i

    def read(self):
        """Every drawn triangle, corner by corner, standing as in the file. People stand as their skin was bound."""
        j, keep = self.j, {k: [] for k in "pos nrm uv uv1 col mat node tan JW morph".split()}
        ibm = values(j, self.blob, self.skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float) if self.skin else None
        self.joint_at = {n: k for k, n in enumerate(self.skin["joints"])} if self.skin else {}
        self.targets = {}
        for i, n in enumerate(self.nodes):
            if "mesh" not in n or HIDDEN.search(self.names[i]):
                continue
            mesh, m, rigid = j["meshes"][n["mesh"]], self.show[i], None
            if "skin" in n:
                m = np.eye(4)
                to = [self.joint_at[x] for x in j["skins"][n["skin"]]["joints"]]
            elif self.skin and self.bone_above(i) is not None:
                b = self.bone_above(i)
                rigid = self.joint_at[b]
                m = np.linalg.inv(ibm[rigid]) @ np.linalg.inv(self.rest[b]) @ m
            elif self.skin:
                b = self.skin["joints"][0]
                rigid = 0
                m = np.linalg.inv(ibm[0]) @ np.linalg.inv(self.rest[b]) @ m
            turn = np.linalg.inv(m[:3, :3]).T if abs(np.linalg.det(m[:3, :3])) > 1e-18 else np.eye(3)
            if any(p.get("targets") for p in mesh["primitives"]):
                self.targets[i] = mesh.get("extras", {}).get("targetNames") or [str(k) for k in range(len(mesh["primitives"][0]["targets"]))]
            for p in mesh["primitives"]:
                at, mat = p["attributes"], p.get("material", 0)
                if p.get("mode", 4) != 4 or EMPTY.search(self.mats[mat].get("name", "")):
                    continue
                factor = self.mats[mat].get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])
                if self.mats[mat].get("alphaMode") == "BLEND" and factor[3] < .03:
                    continue
                get = lambda name: values(j, self.blob, at[name]).astype(float) if name in at else None
                P = get("POSITION")
                I = values(j, self.blob, p["indices"])[:, 0].astype(int).reshape(-1, 3) if "indices" in p else np.arange(len(P)).reshape(-1, 3)
                if not len(I):
                    continue
                N, U, U1, C = get("NORMAL"), get("TEXCOORD_0"), get("TEXCOORD_1"), get("COLOR_0")
                if C is not None:
                    top = {5121: 255, 5123: 65535}.get(j["accessors"][at["COLOR_0"]]["componentType"], 1)
                    C = C / top
                    C = C if C.shape[1] == 4 else np.c_[C, np.ones(len(C))]
                keep["pos"].append(apply(m, P)[I])
                keep["nrm"].append(unit((N if N is not None else np.zeros_like(P)) @ turn.T)[I])
                keep["uv"].append((U if U is not None else np.zeros((len(P), 2)))[I])
                keep["uv1"].append((U1 if U1 is not None else U if U is not None else np.zeros((len(P), 2)))[I])
                keep["col"].append((C if C is not None else np.ones((len(P), 4)))[I])
                keep["mat"].append(np.full(len(I), mat))
                keep["node"].append(np.full(len(I), i))
                if self.skin:
                    W = np.zeros((len(P), len(self.skin["joints"])), np.float32)
                    if rigid is not None:
                        W[:, rigid] = 1
                    else:
                        J, w = values(j, self.blob, at["JOINTS_0"]).astype(int), get("WEIGHTS_0")
                        w = w / {5121: 255, 5123: 65535}.get(j["accessors"][at["WEIGHTS_0"]]["componentType"], 1)
                        for k in range(4):
                            np.add.at(W, (np.arange(len(P)), np.array(to)[J[:, k]]), w[:, k])
                    keep["JW"].append(W[I])
                    if i in self.targets:
                        D = []
                        for t in p["targets"]:
                            d = values_sparse(j, self.blob, t["POSITION"]) if "POSITION" in t else np.zeros_like(P)
                            D.append(d @ m[:3, :3].T)
                        keep["morph"].append((i, len(np.concatenate(keep["pos"])) - len(I), np.array(D, np.float32)[:, I]))
        for k in "pos nrm uv uv1 col mat node".split():
            setattr(self, k, np.concatenate(keep[k]))
        self.JW = np.concatenate(keep["JW"]) if self.skin else None
        self.morph = keep["morph"]
        ok = area_of(self.pos) > 0
        self.drawn = len(self.pos)
        self.ok = ok
        flat = unit(np.cross(self.pos[:, 1] - self.pos[:, 0], self.pos[:, 2] - self.pos[:, 0]))
        none = np.linalg.norm(self.nrm, axis=2) < .5
        self.nrm[none] = np.repeat(flat[:, None], 3, 1)[none]
        self.face = flat
        self.two = np.array([m.get("doubleSided", False) for m in self.mats])[self.mat]
        if self.two.any() and not self.skin:                           # a closed wall needs no second side, and would show its inside through its outside where both become coarser
            s = np.nonzero(self.two & ok)[0]
            V, f = weld(self.pos[s], 1e-6 * float(np.ptp(self.pos[ok].reshape(-1, 3), axis=0).max()))
            lab = pieces(f, f.max() + 1)
            a, b = f.ravel(), np.roll(f, -1, 1).ravel()
            way, edge = np.where(a < b, 1, -1), np.unique(np.minimum(a, b) * len(V) + np.maximum(a, b), return_inverse=True)[1].ravel()
            open_ = np.bincount(edge, way) != 0
            n = lab.max() + 1
            holes = np.bincount(np.repeat(lab, 3), open_[edge], n)
            p = self.pos[s] - V.mean(0)
            inside = np.bincount(lab, (p[:, 0] * np.cross(p[:, 1], p[:, 2])).sum(1), n)
            self.two[s[((holes == 0) & (inside != 0))[lab]]] = False
            turn = s[((holes == 0) & (inside < 0))[lab]]               # a closed wall that is inside out shows its other side everywhere: turned the right way round
            for k in ("pos", "nrm", "uv", "uv1", "col"):
                v = getattr(self, k)
                if v is not None and len(v) == len(self.pos):
                    v[turn] = v[turn][:, ::-1]
            self.face[turn] *= -1
            self.nrm[turn] *= np.where((self.nrm[turn] * self.face[turn][:, None]).sum(2, keepdims=True) < 0, -1, 1)
        self.shines = np.array([max(m.get("emissiveFactor", [0])) > 0 for m in self.mats])[self.mat]
        self.alpha = np.array([m.get("alphaMode", "OPAQUE") != "OPAQUE" for m in self.mats])[self.mat]
        lo, hi = self.pos[ok].reshape(-1, 3).min(0), self.pos[ok].reshape(-1, 3).max(0)
        self.size, self.middle = float((hi - lo).max()), (lo + hi) / 2

    def image(self, tex, small):
        """Pixels of a texture as rows, top first, halved until one pixel is about as large as what will be baked."""
        t = self.j["textures"][tex["index"]]
        src = t.get("source")
        if src is None:
            src = t["extensions"]["EXT_texture_webp"]["source"]
        if (src, small) not in self.images:
            if src not in self.images:
                d = self.j["images"][src]
                v = self.j["bufferViews"][d["bufferView"]]
                f = os.path.join(tempfile.gettempdir(), f"lod_{os.getpid()}_{src}." + d["mimeType"].split("/")[1])
                open(f, "wb").write(self.blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])
                im = bpy.data.images.load(f)
                im.colorspace_settings.name = "Non-Color"
                im.alpha_mode = "CHANNEL_PACKED"
                px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                im.pixels.foreach_get(px)
                self.images[src] = px.reshape(im.size[1], im.size[0], 4)[::-1]
                bpy.data.images.remove(im)
                os.remove(f)
            a = self.images[src]
            for _ in range(small):
                if min(a.shape[:2]) < 8:
                    break
                a = a[:a.shape[0] // 2 * 2, :a.shape[1] // 2 * 2].reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 4).mean((1, 3))
            self.images[src, small] = a
        return self.images[src, small]

    def look(self, tri, bary, texel, flip):
        """What the surface is like at points on it: color, alpha, metal, roughness, shade, light it gives off, and which way it faces."""
        n = len(tri)
        mix = lambda a: np.einsum("nk,nkd->nd", bary, a[tri])
        col, nrm = mix(self.col), unit(mix(self.nrm))
        out = dict(rgb=np.ones((n, 3)), a=np.ones(n), metal=np.ones(n), rough=np.ones(n), ao=np.ones(n), glow=np.zeros((n, 3)))
        has_ao = False
        mats = self.mat[tri]
        for k in np.unique(mats):
            s, m = np.nonzero(mats == k)[0], self.mats[k]
            p = m.get("pbrMetallicRoughness", {})
            t = tri[s]

            def tex(d):
                uv = (self.uv1 if d.get("texCoord") else self.uv)
                corner = uv[t]
                a = self.pos[t]
                im = self.j["images"][self.j["textures"][d["index"]]["source"]]
                per = np.sqrt(np.abs(np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])) / np.maximum(2 * area_of(a), 1e-20))      # texture widths per meter
                full = self.image(d, 0)
                small = int(max(0, math.floor(math.log2(max(1, float(np.median(per)) * full.shape[1] * texel)))))
                px = self.image(d, small)
                q = np.einsum("nk,nkd->nd", bary[s], corner) % 1.0
                return px[np.minimum((q[:, 1] * px.shape[0]).astype(int), px.shape[0] - 1), np.minimum((q[:, 0] * px.shape[1]).astype(int), px.shape[1] - 1)]
            f = np.array(p.get("baseColorFactor", [1, 1, 1, 1]), float)
            c = col[s] * f
            if "baseColorTexture" in p:
                x = tex(p["baseColorTexture"])
                c = c * np.c_[linear(x[:, :3]), x[:, 3]]
            fuzz = m.get("extensions", {}).get("KHR_materials_sheen", {}).get("sheenColorFactor")
            if fuzz:                                                   # one material has to do for cloth, skin and metal: what the fuzz adds from all sides together goes into the color
                c[:, :3] = c[:, :3] * (1 - SHEEN * max(fuzz)) + SHEEN * np.array(fuzz)
            out["rgb"][s] = c[:, :3]
            mode = m.get("alphaMode", "OPAQUE")
            out["a"][s] = 1 if mode == "OPAQUE" else c[:, 3] if mode == "BLEND" else c[:, 3] >= m.get("alphaCutoff", .5)
            out["metal"][s], out["rough"][s] = p.get("metallicFactor", 1), p.get("roughnessFactor", 1)
            if "metallicRoughnessTexture" in p:
                x = tex(p["metallicRoughnessTexture"])
                out["metal"][s] *= x[:, 2]
                out["rough"][s] *= x[:, 1]
            if "occlusionTexture" in m:
                out["ao"][s] = 1 + (tex(m["occlusionTexture"])[:, 0] - 1) * m["occlusionTexture"].get("strength", 1)
                has_ao = True
            e = np.array(m.get("emissiveFactor", [0, 0, 0]), float) * m.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1)
            if e.max() > 0:
                out["glow"][s] = e * (linear(tex(m["emissiveTexture"])[:, :3]) if "emissiveTexture" in m else 1)
            if "normalTexture" in m:
                x = tex(m["normalTexture"])[:, :3] * 2 - 1
                x[:, :2] *= m["normalTexture"].get("scale", 1)
                uv = (self.uv1 if m["normalTexture"].get("texCoord") else self.uv)[t]
                e1, e2 = self.pos[t][:, 1] - self.pos[t][:, 0], self.pos[t][:, 2] - self.pos[t][:, 0]
                d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
                det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
                good = np.abs(det) > 1e-14
                det = np.where(good, det, 1)[:, None]
                T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det
                up = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det
                N = nrm[s]
                T = unit(T - (T * N).sum(1, keepdims=True) * N)
                B = np.cross(N, T)
                B *= np.sign((B * up).sum(1, keepdims=True)) + (np.abs((B * up).sum(1, keepdims=True)) < 1e-20)
                bent = unit(T * x[:, :1] + B * x[:, 1:2] + N * x[:, 2:])
                nrm[s] = np.where(good[:, None], bent, N)
        nrm[flip] *= -1
        out["nrm"], out["has_ao"] = nrm, has_ao
        return out


def values_sparse(j, blob, i):
    a = j["accessors"][i]
    v = values(j, blob, i).astype(float).copy()
    if "sparse" in a:
        s = a["sparse"]
        for part in ("indices", "values"):
            j["accessors"].append(dict(bufferView=s[part]["bufferView"], byteOffset=s[part].get("byteOffset", 0), count=s["count"], componentType=s[part].get("componentType", a["componentType"]),
                                       type="SCALAR" if part == "indices" else a["type"]))
        v[values(j, blob, len(j["accessors"]) - 2)[:, 0].astype(int)] = values(j, blob, len(j["accessors"]) - 1)
        del j["accessors"][-2:]
    return v


linear = lambda c: np.where(c <= .04045, c / 12.92, ((np.maximum(c, 0) + .055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- what moves, and what can be seen
def groups(m, px, least, most):
    """Which triangles move together, as far as anyone can tell at this size. {node that carries them: its triangles}; -1 carries what stands still."""
    moving = {n for p, _ in m.poses for n in p}
    carrier = {}
    for i in np.unique(m.node).tolist():
        if m.skin:
            carrier[i] = i if i in m.targets and px < m.size / 200 else -1
            continue
        k = i
        while k is not None and k not in moving:
            k = m.parent.get(k)
        carrier[i] = i if SWITCH.search(m.names[i]) else -1 if k is None else k
    tris = {c: np.isin(m.node, [n for n, k in carrier.items() if k == c]) & m.ok for c in set(carrier.values())}
    tris = {c: t for c, t in tris.items() if t.any()}
    if m.skin:
        return tris, {}
    glow = np.array([max(x.get("emissiveFactor", [0])) > 0 for x in m.mats])[m.mat]
    box = {}
    for c, t in tris.items():
        p = m.pos[t].reshape(-1, 3)
        lo, hi = p.min(0), p.max(0)
        box[c] = np.array([[(lo, hi)[a][0], (lo, hi)[b][1], (lo, hi)[d][2]] for a in (0, 1) for b in (0, 1) for d in (0, 1)])
    eye = np.eye(4)

    def path(c, p):
        """Where points that hang on a carrier go in every pose."""
        if c == -1:
            return np.repeat(p[None], len(m.worlds), 0)
        try:
            back = np.linalg.inv(m.show[c])
        except np.linalg.LinAlgError:
            return None
        return np.array([apply(w[c] @ back, p) for w in m.worlds])
    whole = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * m.size + m.middle
    order = sorted(tris, key=lambda c: -area_of(m.pos[tris[c]]).sum())
    if -1 in order:                                                    # what stands still comes first, unless it is next to nothing
        order.remove(-1)
        order.insert(0, -1)
    lead, paths = [], {}
    for c in order:                                                    # parts that always go the same way are one
        mine = path(c, whole)
        for other in lead:
            if mine is not None and paths[other] is not None and np.abs(mine - paths[other]).max() < .25 * px and not SWITCH.search(m.names[c]):
                tris[other] = tris[other] | tris.pop(c)
                box[other] = np.concatenate([box[other], box[c]])
                break
        else:
            lead.append(c)
            paths[c] = mine
    main = max(lead, key=lambda c: area_of(m.pos[tris[c]]).sum())
    score = {}
    for c in lead:
        if c == main:
            continue
        up = m.parent.get(c) if c != -1 else None
        while up is not None and up not in lead:
            up = m.parent.get(up)
        up = main if up is None else up
        p = box[c]
        lit = (area_of(m.pos[tris[c]]) * glow[tris[c]]).sum() > .5 * area_of(m.pos[tris[c]]).sum()
        a, b = path(c, p), path(up, p)
        if a is None:
            continue
        far = np.linalg.norm(a - (b if b is not None else p), axis=2).max() / px
        wide = np.linalg.norm(p.max(0) - p.min(0)) / px
        if SWITCH.search(m.names[c]):
            score[c] = 1e9
        elif far > (least[0] * .35 if lit else least[0]) and wide > (least[1] * .35 if lit else least[1]):
            score[c] = far * wide
    kept = set(sorted(score, key=lambda c: -score[c])[:most])
    joins = {}
    for c in lead:
        if c == main or c in kept:
            continue
        up = m.parent.get(c) if c != -1 else None
        while up is not None and up not in kept and up != main:
            up = m.parent.get(up)
        joins[c] = main if up is None else up
    for c, up in joins.items():
        t = tris.pop(c)
        if c not in m.away:                                            # a part that is shrunk to nothing at rest stays away
            tris[up] = tris[up] | t
    return tris, {c: [m.names[c]] for c in kept if c != -1}


def seen(pos, face, two, trees, n_most=6, px=None, aim=None, any_=False, sides=None):
    """How much of each triangle can be seen from outside, 0 to 1: a ray from points on it in all directions, until one gets away. The way out of the
    last point is tried first, as its neighbor often has the same. With `any_`, one visible point is enough to know. A large triangle that seems hidden is looked at closely:
    a wall behind panels may show in a narrow gap between them, and would leave a hole there. `sides`: for each tree, which of its triangles
    have two sides. The back of a surface with one side isn't drawn, so it hides nothing."""
    a = area_of(pos)
    out = np.zeros(len(pos))
    eps, last, sky = aim, 0, [Vector(w) for w in AROUND.tolist()]

    def free(tree, way, q, w):
        for _ in range(12):
            at, faces, k, _ = tree.ray_cast(q, w)
            if at is None:
                return True
            if way is None or way[k] or faces.dot(w) > -1e-3:
                return False
            q = at + w * eps
        return False
    clear = lambda q, w: all(free(tree, way, q, w) for tree, way in zip(trees, sides or [None] * len(trees)))
    for i in range(len(pos)):
        k = min(n_most, 1 + int(a[i] / (px * px) / 4))
        u = rng.random((k, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        if k > 2:
            u[0] = 1 / 3
        t = pos[i]
        P = t[0] + u[:, :1] * (t[1] - t[0]) + u[:, 1:] * (t[2] - t[0])
        for side in ((1, -1) if two[i] else (1,)):
            n = face[i] * side
            d = AROUND @ n
            ways, hit = None, 0
            for p in P:
                q = Vector((p + n * eps).tolist())
                if d[last] > .08 and clear(q, sky[last]):
                    hit += 1
                elif clear(q, Vector(n.tolist())):
                    hit += 1
                else:
                    if ways is None:
                        ways = np.argsort(-d)[:int((d > .08).sum())].tolist()
                    way = next((w for w in ways if (w != last or d[last] <= .08) and clear(q, sky[w])), None)
                    if way is not None:
                        last, hit = way, hit + 1
                if hit and any_:
                    break
            out[i] = max(out[i], hit / k)
            if hit == k or hit and any_:
                break
            many = min(150, int(a[i] / (px * px) / 2))
            if not hit and many > 2 * k:
                ways = [w for w in np.argsort(-d).tolist()[::2] if d[w] > .08]
                hit = sum(any(clear(q, sky[w]) for w in ways) for q in map(Vector, (scatter(pos[i:i + 1], many)[0] + n * eps).tolist()))
                out[i] = max(out[i], hit / many)
    return out


def drawn_deep(pos, two, ask, middle, size, px):
    """Which of the triangles `ask` show in a picture from one of the sides from which lod_holes.py looks: far inside a pipe, for example, where hardly any ray of seen() gets out."""
    from lod_holes import SIDES, depth
    n = int(size / px / .9 * 2)
    i = np.arange(SIDES) + .5
    up, a = 1 - 2 * i / SIDES, i * math.pi * (1 + 5 ** .5)
    face, found = np.cross(pos[ask, 1] - pos[ask, 0], pos[ask, 2] - pos[ask, 0]), np.zeros(len(ask), bool)
    mix = np.array([(x, y, 6 - x - y) for x in range(7) for y in range(7 - x)]) / 6 * .97 + .01
    dots = np.einsum("sk,ikd->isd", mix, pos[ask]) - middle
    for w in np.stack([np.sqrt(1 - up ** 2) * np.cos(a), up, np.sqrt(1 - up ** 2) * np.sin(a)], 1):
        Z = depth(pos, two, w, middle, size, n)[0]
        x = np.cross((0, 1, 0) if abs(w[1]) < .9 else (1, 0, 0), w)
        x = x / np.linalg.norm(x)
        u, v, z = (dots @ x / size * n * .9 + n / 2 - .5, dots @ np.cross(w, x) / size * n * .9 + n / 2 - .5, dots @ w / size * n * .9)
        u, v = (np.clip(np.round(q), 0, n - 1).astype(int) for q in (u, v))
        found |= ((z > Z[v, u] - 2).any(1)) & ((face @ w > 0) | two[ask])
    return found


def openness(pos, face, tree, step, px):
    """How much of the sky each triangle sees, 0 to 1, over points all across it."""
    out = np.zeros(len(pos))
    many = np.clip(1 + area_of(pos) / (px * px), 1, 24).astype(int)
    for i, n in enumerate(face):
        d = AROUND @ n
        up = np.nonzero(d > .08)[0]
        ways = [Vector(AROUND[k].tolist()) for k in up]
        for p in scatter(pos[i:i + 1], many[i])[0] if many[i] > 1 else pos[i:i + 1].mean(1):
            q = Vector((p + n * step).tolist())
            clear = np.array([tree.ray_cast(q, w)[0] is None for w in ways])
            out[i] += (d[up] * clear).sum() / d[up].sum() / many[i]
    return out


# ---------------------------------------------------------------- loose pieces
def weld(tri, step):
    """Points that share a place become one: (points, triangles)."""
    p = tri.reshape(-1, 3)
    _, first, inv = np.unique(np.round(p / step).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return p[first], inv.reshape(-1, 3)


def pieces(faces, n):
    """Number of the loose piece each triangle belongs to."""
    label = np.arange(n)
    while True:
        low = label[faces].min(1)
        new = label.copy()
        for k in range(3):
            np.minimum.at(new, faces[:, k], low)
        while True:
            jump = new[new]
            if (jump == new).all():
                break
            new = jump
        # hooking: a root takes the lowest label of anything in its piece
        np.minimum.at(new, label, new[np.arange(n)])
        new = new[new]
        if (new == label).all():
            break
        label = new
    return np.unique(label[faces[:, 0]], return_inverse=True)[1]


class Cutter:
    """Blender's own decimation, one piece at a time."""
    def __init__(self):
        self.o = bpy.data.objects.new("cut", bpy.data.meshes.new("cut"))
        bpy.context.scene.collection.objects.link(self.o)
        self.mod = self.o.modifiers.new("d", "DECIMATE")
        self.mod.use_collapse_triangulate = True

    def set(self, V, F):
        old = self.o.data
        me = bpy.data.meshes.new("cut")
        me.from_pydata(V.tolist(), [], F.tolist())
        self.o.data = me
        bpy.data.meshes.remove(old)

    def cut(self, ratio):
        self.mod.ratio = ratio
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = self.o.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        F = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", F)
        ev.to_mesh_clear()
        return V.reshape(-1, 3).astype(float), F.reshape(-1, 3)


def tidy(V, F, angle=.02):
    """Flat areas without needless triangles in them."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V.tolist()]
    for f in F.tolist():
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.dissolve_limit(bm, angle_limit=angle, verts=bm.verts, edges=bm.edges, use_dissolve_boundaries=False)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    V = np.array([v.co for v in bm.verts]).reshape(-1, 3)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], int).reshape(-1, 3)
    bm.free()
    return V, F


def hull(V, angle):
    bm = bmesh.new()
    for v in V.tolist():
        bm.verts.new(v)
    try:
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if angle:
            bmesh.ops.dissolve_limit(bm, angle_limit=angle, verts=bm.verts, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.verts.index_update()
        return np.array([v.co for v in bm.verts]).reshape(-1, 3), np.array([[v.index for v in f.verts] for f in bm.faces], int).reshape(-1, 3)
    finally:
        bm.free()


BOX = np.array([(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)])


def frames(V, tri):
    """Likely axes of a piece: the grid, its own long and short directions, and the directions its surface faces most."""
    out = [np.eye(3)]
    w, a = np.linalg.eigh(np.cov((V - V.mean(0)).T) + np.eye(3) * 1e-20)
    out.append(a.T)
    n, ar = unit(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])), area_of(tri)
    first = n[np.argmax(ar)]
    near = np.abs(n @ first) > .999
    rest = ar * (np.abs(n @ first) < .05)
    if rest.max() > 0 and near.any():
        x = unit(n[np.argmax(rest)] - (n[np.argmax(rest)] @ first) * first)
        out.append(np.stack([x, np.cross(first, x), first]))
    return [f if np.linalg.det(f) > 0 else f * np.array([[1], [1], [-1]]) for f in out]


def box(V, f):
    q = V @ f.T
    lo, hi = q.min(0), q.max(0)
    c = np.array([[(lo, hi)[x][0], (lo, hi)[y][1], (lo, hi)[z][2]] for z in (0, 1) for y in (0, 1) for x in (0, 1)])
    return c @ f, BOX, float(np.prod(hi - lo))


def thin(line, tol):
    """Fewer points along a line, none further than tol from it."""
    keep = np.zeros(len(line), bool)
    keep[[0, -1]] = True
    stack = [(0, len(line) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d, e = line[b] - line[a], line[a + 1:b] - line[a]
        L = np.hypot(*d)
        h = np.abs(e[:, 0] * d[1] - e[:, 1] * d[0]) / L if L > 1e-12 else np.hypot(e[:, 0], e[:, 1])
        k = int(h.argmax())
        if h[k] > tol:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return line[keep]


def turned(V, F, diag):
    """If a piece is round about an axis, like a tank, a dish or a bell: that axis, its outline, and how many sides it has."""
    edges = np.unique(np.sort(np.concatenate([F[:, :2], F[:, 1:], F[:, ::2]]), 1), axis=0)
    tried = []
    for f in frames(V, V[F]):
        for axis in f:
            if any(abs(axis @ t) > .9999 for t in tried):
                continue
            tried.append(axis)
            x = unit(np.cross(axis, (0, 0, 1) if abs(axis[2]) < .9 else (1, 0, 0)))
            y = np.cross(axis, x)
            q = np.stack([V @ x, V @ y, V @ axis], 1)
            mid = (q[:, :2].min(0) + q[:, :2].max(0)) / 2
            r, step = np.hypot(*(q[:, :2] - mid).T), diag * 2e-3
            _, first, ring, count = np.unique(np.round(np.stack([r, q[:, 2]], 1) / step), axis=0, return_index=True, return_inverse=True, return_counts=True)
            ring = ring.ravel()
            if len(count) * 5 > len(V) or len(count) < 2:
                continue
            at = np.stack([np.bincount(ring, q[:, 2]) / count, np.bincount(ring, r) / count], 1)
            open_ = at[:, 1] > step
            if (count[open_] < 5).any() or not open_.any():
                continue
            m = int(np.median(count[open_]))
            if (np.abs(count[open_] - m) > 0).any():
                continue
            e = np.unique(np.sort(ring[edges], 1), axis=0)
            e = e[e[:, 0] != e[:, 1]]
            degree = np.bincount(e.ravel(), minlength=len(count))
            if degree.max() > 2 or degree.min() < 1:
                continue
            caps = set(np.unique(ring[F[(ring[F] == ring[F[:, :1]]).all(1)][:, 0]]).tolist())
            link = {i: [] for i in range(len(count))}
            for a, b in e.tolist():
                link[a].append(b)
                link[b].append(a)
            ends = [i for i in link if len(link[i]) == 1]
            lines, left = [], set(link)
            while left:
                start = next((i for i in ends if i in left), min(left))
                walk, seen_ = [start], {start}
                while True:
                    nxt = [i for i in link[walk[-1]] if i not in seen_]
                    if not nxt:
                        break
                    walk.append(nxt[0])
                    seen_.add(nxt[0])
                left -= seen_
                loop = len(walk) > 2 and walk[0] in link[walk[-1]]
                lines.append((at[walk], loop, walk[0] in caps and not loop, walk[-1] in caps and not loop))
            if len(lines) > 3:
                continue
            return dict(axes=np.stack([x, y, axis]), mid=mid, sides=m, lines=lines, turn=float(np.arctan2(q[0, 1] - mid[1], q[0, 0] - mid[0])))
    return None


def lathe(t, sides, tol):
    V, F = [], []
    fit = t["sides"] * math.sin(math.pi / t["sides"]) / (sides * math.sin(math.pi / sides))       # as far around as before, so that it looks as wide
    a = t["turn"] + np.arange(sides) * 2 * math.pi / sides
    circle = np.stack([np.cos(a), np.sin(a)], 1)
    for line, loop, cap0, cap1 in t["lines"]:
        if loop:
            k = int(np.hypot(*(line - line[0]).T).argmax())
            p = np.concatenate([thin(line[:k + 1], tol), thin(np.concatenate([line[k:], line[:1]]), tol)[1:-1]])
            if len(p) < 3:
                return None
        else:
            p = thin(line, tol)
        rows = []
        for z, r in p:
            if r < 1e-6 + tol * .2 and not loop:
                rows.append([len(V)])
                V.append((t["mid"][0], t["mid"][1], z))
            else:
                rows.append(list(range(len(V), len(V) + sides)))
                V += [(t["mid"][0] + r * fit * c, t["mid"][1] + r * fit * s, z) for c, s in circle]
        for a_, b_ in zip(rows, rows[1:] + ([rows[0]] if loop else [])):
            for k in range(sides):
                n = (k + 1) % sides
                if len(a_) > 1:
                    F.append((a_[k], a_[n], b_[k % len(b_)]))
                if len(b_) > 1:
                    F.append((a_[n % len(a_)], b_[n], b_[k]))
        for row, cap, turn in ((rows[0], cap0, False), (rows[-1], cap1, True)):
            if cap and len(row) > 1:
                F += [(row[0], row[k], row[k + 1]) if turn else (row[0], row[k + 1], row[k]) for k in range(1, sides - 1)]
    return np.array(V, float) @ t["axes"], np.array(F, int).reshape(-1, 3)


def plate(V, tri):
    """A flat piece as a single rectangle."""
    n = unit(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
    a = area_of(tri)
    up = unit((n * a[:, None]).sum(0))
    if (n @ up).min() < .97:
        return None
    best = None
    edges = unit(np.concatenate([tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 1]]))
    for x in edges[np.argsort(-np.linalg.norm(np.concatenate([tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 1]]), axis=1))[:12]]:
        x = unit(x - (x @ up) * up)
        y = np.cross(up, x)
        q = np.stack([V @ x, V @ y], 1)
        lo, hi = q.min(0), q.max(0)
        if best is None or np.prod(hi - lo) < best[0]:
            best = np.prod(hi - lo), x, y, lo, hi
    _, x, y, lo, hi = best
    mid, half = (lo + hi) / 2, (hi - lo) / 2 * math.sqrt(min(1, a.sum() / max(best[0], 1e-30)))      # same area
    h = float((V @ up).mean())
    return np.array([(mid[0] + sx * half[0]) * x + (mid[1] + sy * half[1]) * y + h * up for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), np.array([(0, 1, 2), (0, 2, 3)])


def standins(tri, weight, px, cutter, skin):
    """[(triangles, error, points, faces)], from the piece as it is to its plainest stand-in. Error is area times distance squared, as far as it is seen."""
    V, F = weld(tri, max(1e-7, px * 1e-3))
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
    if not len(F):
        return []
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    area = float((area_of(tri) * weight).sum())
    n = int(np.clip(area / (px * px), 24, 2500))
    S, _ = scatter(tri, n, np.maximum(weight, .02))
    tree = plant(V.tolist(), F.tolist())
    share = area / max(area_of(tri).sum(), 1e-30)
    normals = unit(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]))

    def error(v, f, other, a):
        """None for one that is worse than another with no more triangles: nothing would ever choose it."""
        if os.environ.get("LOD_COUNT"):
            Counted.add("stand-ins measured")
        t = v[f]
        back, _ = scatter(t, max(24, n // 2))
        if not len(back):
            return None
        most = min((w[1] for w in out if w[0] <= len(f)), default=np.inf) * (1 + 1e-9)
        if a is None:
            other = other or plant(v.tolist(), f.tolist())
            a, total = np.zeros(0), 0
            for k in range(0, len(S), 48):
                d = nearest(other, S[k:k + 48])
                a, total = np.concatenate([a, d]), total + (d * d).sum()
                if total / len(S) * area > most:
                    return None
        near = (a * a).mean() * area
        if near > most:
            return None
        b = nearest(tree, back)
        return near + (b * b).mean() * area_of(t).sum() * share
    out, whole = [], area_of(tri).sum()

    def swell(v, f):
        """Cutting corners makes round things thinner. This moves the surface out again until it lies as far outside the real one as inside."""
        t = v[f]
        n = unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
        other = plant(v.tolist(), f.tolist())
        hit = [other.find_nearest(p) for p in S.tolist()]
        far = np.array([h[3] for h in hit])
        away = S - np.array([h[0] for h in hit])
        off = (away * n[[h[2] for h in hit]]).sum(1)
        ok = np.linalg.norm(away, axis=1) < np.abs(off) * 1.3 + 1e-12      # only where it lies straight above or below
        if ok.sum() < 8 or abs(off[ok].mean()) < .01 * px:
            return v, other, far
        out = np.zeros_like(v)
        for k in range(3):
            np.add.at(out, f[:, k], n * area_of(t)[:, None])
        out = unit(out)
        lean = np.zeros(len(v))
        many = np.zeros(len(v))
        for k in range(3):
            np.add.at(lean, f[:, k], (out[f[:, k]] * n).sum(1))
            np.add.at(many, f[:, k], 1)
        out /= np.maximum(lean / np.maximum(many, 1), .5)[:, None]
        by = off[ok].mean() * ok.mean()
        now, step = area_of(t).sum(), diag * 1e-3
        grows = (area_of((v + out * step)[f]).sum() - now) / step      # how wide a thing looks goes with its surface, so that decides when it asks for less
        need = (whole - now) / grows if grows > 1e-9 else by
        if by * need <= 0:
            return v, other, far
        return v + out * min(abs(by), abs(need)) * np.sign(by), None, None

    def add(v, f):
        if len(f) and area_of(v[f]).max() > 0:
            v, other, far = swell(v, f)
            e = error(v, f, other, far)
            if e is not None:
                out.append((len(f), float(e), v, f))
    Vt, Ft = tidy(V, F) if not skin and len(F) < 60000 else (V, F)
    if not len(Ft):
        Vt, Ft = V, F
    out.append((len(Ft), 0.0, Vt, Ft))
    if len(Ft) > 4:
        cutter.set(Vt, Ft)
        step = .84 if len(Ft) > 2000 else .72
        k, last = len(Ft) * (step if len(Ft) > 40 else .8), len(Ft)
        while k >= (4 if len(Ft) < 2000 else max(4, len(Ft) * .002)):
            v, f = cutter.cut(k / len(Ft))
            if 0 < len(f) < last:
                add(v, f)
                last = len(f)
            k *= step
    if skin:
        return out
    if len(F) >= 12:
        t = turned(V, F, diag)
        if t:
            done = set()
            for sides in (24, 16, 12, 10, 8, 6, 5, 4, 3):
                if sides >= t["sides"]:
                    continue
                for tol in (1e-3, .015, .04, .09, .2):
                    r = lathe(t, sides, tol * diag)
                    if r is None or not len(r[1]) or len(r[1]) in done or len(r[1]) >= len(Ft):
                        continue
                    v, f = r
                    done.add(len(f))
                    c, fn = v[f].mean(1), np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
                    hit = [tree.find_nearest(p)[2] for p in c.tolist()]
                    if (fn * normals[hit]).sum() < 0:
                        f = f[:, ::-1]
                    add(v, f)
    if len(Ft) > 12:
        v, f, _ = min((box(V, f) for f in frames(V, tri)), key=lambda b: b[2])
        add(v, f)
    if len(Ft) > 24:
        for angle in (.35, .8):
            try:
                v, f = hull(V, angle)
                if 4 <= len(f) < len(Ft):
                    add(v, f)
            except (RuntimeError, ValueError):
                pass
    if len(Ft) > 2:
        r = plate(V, tri)
        if r:
            add(*r)
    return out


class Piece:
    pass


def take_apart(m, tris, px, vis, cutter):
    """Every loose piece of every group, with its stand-ins and what it would cost to leave it out."""
    out = []
    for g, mask in tris.items():
        for clear in (False, True):
            idx = np.nonzero(mask & (m.alpha == clear) & (vis > 0))[0]
            if not len(idx):
                continue
            layers = [idx] if not clear else [idx[m.mat[idx] == k] for k in np.unique(m.mat[idx])]
            for idx in layers:
                if m.skin:                                             # clothes and body are cut by mesh as well, so that neither drags the other along
                    lots = [idx[m.node[idx] == n] for n in np.unique(m.node[idx])]
                else:
                    _, f = weld(m.pos[idx], max(1e-7, m.size * 2e-6))
                    lab = pieces(f, f.max() + 1)
                    order = np.argsort(lab, kind="stable")
                    lots = np.split(idx[order], np.nonzero(np.diff(lab[order]))[0] + 1)
                for lot in lots:
                    p = Piece()
                    p.group, p.clear, p.tris, p.mat = g, clear, lot, int(m.mat[lot[0]]) if clear else -1
                    p.weight = vis[lot]
                    p.area = float((area_of(m.pos[lot]) * p.weight).sum())
                    out.append(p)
    for p in out:
        p.light = float((area_of(m.pos[p.tris]) * p.weight * m.shines[p.tris]).sum())
    total = sum(p.light for p in out)
    for p in out:
        p.light /= max(total, 1e-30)
    out.sort(key=lambda p: -p.area)
    return out


def uncovers(m, tree, p):
    """How far each point of a piece stands from what one would see without it: a strip between two panels lies close to both, but covers the gap behind it."""
    far = 12 * m.px1
    d = nearest(tree, p.dots, p.facing, far)
    if m.skin:
        return d
    start, way = p.dots + p.facing * m.size * 2e-6, -p.facing
    deep = [tree.ray_cast(Vector(o), Vector(w), far)[3] for o, w in zip(start.tolist(), way.tolist())]
    return np.maximum(d, [far if x is None else x for x in deep])


def leave_out(m, ps, chosen=None):
    """What it costs to leave a piece out: how far its surface stands from the next thing behind it. That thing will carry its picture."""
    for g in {p.group for p in ps}:
        mine = [p for p in ps if p.group == g and not p.clear]
        clear = [p for p in ps if p.group == g and p.clear]
        if chosen is not None:
            base = [p for p in mine if chosen[id(p)] is not None]
            tree = bvh(np.concatenate([chosen[id(p)][2][chosen[id(p)][3]] for p in base])) if base else None
            for p in mine + clear:
                if chosen[id(p)] is None:
                    d = (uncovers(m, tree, p) if p.facing is not None else nearest(tree, p.dots)) if tree else np.full(len(p.dots), m.size)
                    p.gone = float((d * d).mean() * p.area)
                    p.stands = float(d.max())
            continue
        size, tree = 0, None
        for k, p in enumerate(mine):
            n = max(3, int(np.clip(p.area / (m.px1 ** 2) * .5, 6, 120)))
            p.dots, of = scatter(m.pos[p.tris], n, np.maximum(p.weight, .02))
            p.facing = m.face[p.tris[of]]
            if k >= max(1, 2 * size):
                size = k
                tree = bvh(m.pos[np.concatenate([q.tris for q in mine[:k]])])
            d = uncovers(m, tree, p) if tree else np.full(len(p.dots), m.size)
            p.gone, p.stands = float((d * d).mean() * p.area), float(d.max())
        for p in clear:
            p.dots, p.facing = scatter(m.pos[p.tris], 24)[0], None
            d = nearest(tree, p.dots) if tree else np.full(len(p.dots), m.size)
            p.gone, p.stands = float((d * d).mean() * p.area), float(d.max()) + m.px1
            p.gone = max(p.gone, p.area * (.5 * m.px1) ** 2)


def choose(m, ps, budget, px):
    """Spends the triangles where each one keeps the most of the outline."""
    steps = []
    chosen = {id(p): None for p in ps}
    for p in ps:
        if p.stands < 1.1 * px or not p.ways:                         # what lies this flat is drawn on what is behind it
            continue
        ways = sorted([(0, p.gone, None, None)] + p.ways, key=lambda w: (w[0], w[1]))
        line = [ways[0]]
        for w in ways[1:]:                                             # only steps that give more per triangle than the next one
            if w[1] >= line[-1][1]:
                continue
            while len(line) > 1 and (line[-2][1] - line[-1][1]) / (line[-1][0] - line[-2][0]) < (line[-1][1] - w[1]) / (w[0] - line[-1][0]):
                line.pop()
            line.append(w)
        for a, b in zip(line, line[1:]):
            only = a[2] is None and p.light > .1                       # one of the few lights that the whole model has stays, however small
            steps.append((1e30 if only else (a[1] - b[1]) / (b[0] - a[0]), len(steps), p, b, b[0] - a[0]))
    steps.sort(key=lambda s: (-s[0], s[1]))
    used, stuck = 0, set()
    for gain, _, p, way, cost in steps:
        if id(p) in stuck or gain < (.03 * px) ** 2 * px * px * .05:
            continue
        if used + cost > budget:
            stuck.add(id(p))
            continue
        used += cost
        chosen[id(p)] = way
    return chosen, used


# ---------------------------------------------------------------- the lighter mesh, its map, and the bake
def assemble(m, ps, chosen, px):
    """All chosen stand-ins as one soup of triangles, without those nobody can see."""
    T, G, C, E = [], [], [], []
    for p in ps:
        w = chosen[id(p)]
        if w is not None:
            t = w[2][w[3]]
            ok = area_of(t) > (px * 1e-3) ** 2
            T.append(t[ok])
            G += [p.group] * int(ok.sum())
            C += [p.mat] * int(ok.sum())
            E += [math.sqrt(w[1] / max(p.area, 1e-30))] * int(ok.sum())
    T, G, C, E = np.concatenate(T), np.array(G), np.array(C), np.array(E)
    keep = np.ones(len(T), bool)
    if not m.skin:
        two = True if m.two.any() else False
        for g in np.unique(G):
            s = np.nonzero(G == g)[0]
            tree = bvh(T[s[C[s] < 0]])
            face = unit(np.cross(T[s][:, 1] - T[s][:, 0], T[s][:, 2] - T[s][:, 0]))
            if tree:
                keep[s] = seen(T[s], face, np.full(len(s), two), [tree], 14, px * .35, m.size * 2e-6, True, [[two] * int((C[s] < 0).sum())]) > 0
        if m.deep and (~keep).any():
            gone = np.nonzero(~keep)[0]
            keep[gone[drawn_deep(T, np.full(len(T), two), gone, (T.min((0, 1)) + T.max((0, 1))) / 2, m.size, px)]] = True
    return T[keep], G[keep], C[keep], E[keep]


def walls(m, s, T, G, C, px):
    """Two sides of a thin wall in different paint, each made simpler, would cut through each other and show in patches. Lifts each a little off the other."""
    T = T.copy()
    for g in np.unique(G[C < 0]) if not m.skin else ():
        k = (G == g) & (C < 0)
        ids = np.nonzero(s["tris"][g] & (s["vis"] > 0) & ~m.alpha)[0]
        tree = bvh(m.pos[ids])
        if not tree or len(np.unique(m.mat[ids])) < 2:
            continue
        V, F = weld(T[k], max(1e-7, m.size * 2e-6))
        cross = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        N, total = np.zeros_like(V), np.zeros(len(V))
        for c in range(3):
            np.add.at(N, F[:, c], cross)
            np.add.at(total, F[:, c], np.linalg.norm(cross, axis=1))
        length = np.linalg.norm(N, axis=1)
        for i in np.nonzero(length > .6 * np.maximum(total, 1e-30))[0].tolist():                # not at the rim, where both sides meet
            n = Vector((N[i] / length[i]).tolist())
            o, gone, front = Vector(V[i].tolist()) + n * (2 * px), 0, []
            for _ in range(8):
                h, d, j, far = tree.ray_cast(o, -n, 4 * px - gone)
                if h is None:
                    break
                gone += far + px * 1e-3
                o = h - n * (px * 1e-3)
                if d.dot(n) > .4:
                    front.append((gone, m.mat[ids[j]]))
                elif d.dot(n) < -.4 and front and gone - front[-1][0] < px and m.mat[ids[j]] != front[-1][1]:
                    lift = 2 * px - front[-1][0] + .6 * (px - gone + front[-1][0])
                    if abs(front[-1][0] - 2 * px) < 1.5 * px and lift > 0:
                        V[i] += np.array(n) * min(lift, px)
                    break
        T[k] = V[F]
    return T


def small_holes(V, F, most):
    """Holes in a surface that are shorter around than `most`, as triangles that close them, with the triangle beside each."""
    a, b = F.ravel(), np.roll(F, -1, 1).ravel()
    there = set((a * len(V) + b).tolist())
    ahead, used, out = {}, set(), []
    for i, (p, q) in enumerate(zip(a.tolist(), b.tolist())):
        if q * len(V) + p not in there:
            ahead.setdefault(p, []).append((q, i // 3))
    for p in ahead:
        loop, at, owner = [], p, 0
        while at in ahead and len(ahead[at]) == 1 and at not in used and len(loop) < 16:
            used.add(at)
            loop.append(at)
            at, owner = ahead[at][0]
        if at == p and len(loop) > 2 and np.linalg.norm(V[loop] - np.roll(V[loop], 1, 0), axis=1).sum() < most:
            out.append((V[loop], owner))
    return out


def closes(P, full, now, px):
    """Whether a hole has something of the full model in it that the lighter one lacks."""
    out = np.cross(P - P.mean(0), np.roll(P, -1, 0) - P.mean(0)).sum(0)
    if np.linalg.norm(out) < 1e-9 * px * px:
        return False
    out = Vector(unit(out).tolist())
    o = Vector(P.mean(0).tolist()) + out * px
    return full.ray_cast(o, -out, 2 * px)[0] is not None and (now is None or now.ray_cast(o, -out, 2 * px)[0] is None)


fan = lambda P: [P[[0, i + 1, i]] for i in range(1, len(P) - 1)]


def plug(m, s, T, G, C, E, px):
    """Closes small holes whose window or hatch was too small to keep, so that nobody looks through the ship. The patch gets that window's picture."""
    more = []
    for g in np.unique(G[C < 0]) if not m.skin else ():
        k = np.nonzero((G == g) & (C < 0))[0]
        V, F = weld(T[k], max(1e-7, m.size * 2e-6))
        ids = np.nonzero(s["tris"][g] & (s["vis"] > 0) & ~m.alpha)[0]
        full, now = bvh(m.pos[ids]), bvh(T[k])
        for P, owner in small_holes(V, F, 18 * px) if full else ():
            if closes(P, full, now, px):
                more += [(t, g, E[k[owner]] + .5 * px) for t in fan(P)]
    if more:
        T = np.concatenate([T, np.array([x[0] for x in more])])
        G, C, E = np.r_[G, [x[1] for x in more]], np.r_[C, [-1] * len(more)], np.r_[E, [x[2] for x in more]]
    return T, G, C, E


def mend(m, s, T, G, C, E, level, stands, patches=None):
    """Looks at the finished shape as lod_holes.py does and from some more sides. Where it has a hole, the triangles of the full model that show there come back,
    or those of `patches` that lie nearest to them: a rock has thousands of tiny ones."""
    from lod_holes import gaps
    solid = np.nonzero(m.ok & ~m.alpha & ~np.isin(m.node, list(m.away)))[0]
    full, here, back = (m.pos[solid], m.two[solid]), C < 0, set()
    for sides in (16, 25):
        for bad, who, _ in gaps(full, (T[here], np.full(here.sum(), m.two.any())), SCREEN[level] * HEIGHT, stands, sides):
            back |= set(np.unique(who[bad]).tolist())
    back = solid[sorted(back - {-1})]
    if patches is not None and len(back):
        tree = bvh(patches)
        new = patches[np.unique([tree.find_nearest(p)[2] for p in m.pos[back].mean(1).tolist()])]
        n = len(new)
        return np.concatenate([T, new]), np.r_[G, np.full(n, G[0])], np.r_[C, np.full(n, -1)], np.r_[E, np.full(n, E[0])], n
    group = np.full(len(m.pos), min(s["tris"]))
    for g, t in s["tris"].items():
        group[t] = g
    s["vis"][back] = np.maximum(s["vis"][back], .1)                    # so that the bake finds them
    n = len(back)
    return np.concatenate([T, m.pos[back]]), np.r_[G, group[back]], np.r_[C, np.full(n, -1)], np.r_[E, np.zeros(n)], n


def borders(m, s, T, G, C, E, px, fine):
    """Cuts triangles where paint that the game may change meets anything else, so that each is all one or all the other."""
    kind = np.array([k if RECOLOR.match(x.get("name", "")) else -1 for k, x in enumerate(m.mats)])
    if kind.max() < 0:
        return T, G, C, E
    done = []
    for g, c in np.unique(np.c_[G, C], axis=0):
        k = (G == g) & (C == c)
        ids = np.nonzero(s["tris"][g] & (s["vis"] > 0) & (~m.alpha if c < 0 else m.mat == c))[0]
        t, e = T[k], E[k]
        if len(np.unique(kind[m.mat[ids]])) > 1:
            tree = bvh(m.pos[ids])
            steps = np.linspace(.02, .98, 9 if fine else 3)
            for _ in range(3 if fine else 1):                          # a stripe across a large triangle takes two cuts, one for each edge of it
                V, F = weld(t, max(1e-7, m.size * 2e-6))
                n = unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
                ends = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1)
                edge, at = np.unique(ends, axis=0, return_inverse=True)
                at = at.reshape(-1, 3)
                N, deep = np.zeros((len(edge), 3)), np.zeros(len(edge))
                for q in range(3):
                    np.add.at(N, at[:, q], n)
                    np.maximum.at(deep, at[:, q], e)
                N, a, d = unit(N + 1e-9), V[edge[:, 0]], V[edge[:, 1]] - V[edge[:, 0]]
                reach = np.clip(2.5 * deep + .7 * px, 0, m.size * .08)
                paint_at = lambda f: kind[m.mat[find(m, tree, ids, a + d * f[:, None], N, reach, px, s.get("lost", {}).get((int(g), int(c))))[0]]]
                one, far = np.ones(len(edge)), np.linalg.norm(d, axis=1)
                long_ = far > (5 if fine else 6) * px
                seen_ = np.stack([paint_at(one * f) for f in steps])
                differs = seen_[1:] != seen_[:-1]
                first = differs.argmax(0)                              # the first place along the edge where the paint changes
                cut, lo, hi, A = long_ & differs.any(0), steps[first], steps[first + 1], seen_[first, np.arange(len(edge))]
                for _ in range(6):
                    mid = (lo + hi) / 2
                    near = paint_at(mid) == A
                    lo, hi = np.where(near, mid, lo), np.where(near, hi, mid)
                where = (lo + hi) / 2
                cut &= (where > .03) & (where < .97) & (np.minimum(where, 1 - where) * far > 1.2 * px)
                if not cut.any():
                    break
                P, out, deeper = a + d * where[:, None], [], []
                for i in range(len(t)):
                    on = [bool(cut[x]) for x in at[i]]
                    p, x = t[i], P[at[i]]
                    if not any(on):
                        new = [p]
                    elif all(on):
                        new = [(p[0], x[0], x[2]), (x[0], p[1], x[1]), (x[2], x[1], p[2]), (x[0], x[1], x[2])]
                    elif sum(on) == 1:
                        q = on.index(True)
                        new = [(p[q], x[q], p[(q + 2) % 3]), (x[q], p[(q + 1) % 3], p[(q + 2) % 3])]
                    else:
                        q = (on.index(False) + 2) % 3                  # the corner between the two cut edges
                        new = [(p[q], x[q], x[(q + 2) % 3]), (x[q], p[(q + 1) % 3], p[(q + 2) % 3]), (x[q], p[(q + 2) % 3], x[(q + 2) % 3])]
                    out += [np.array(y) for y in new]
                    deeper += [e[i]] * len(new)
                t, e = np.array(out), np.array(deeper)
                ok = area_of(t) > (px * 1e-3) ** 2
                t, e = t[ok], e[ok]
        done.append((t, np.full(len(t), g), np.full(len(t), c), e))
    return tuple(np.concatenate(x) for x in zip(*done))


def charts(T, F, limit):
    """Lays the surface flat in patches that don't turn far, each seen straight on. Returns the patch of every triangle and its place on the plane, in meters."""
    n, a = unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])), area_of(T)
    beside = {}
    for i, f in enumerate(F.tolist()):
        for k in range(3):
            beside.setdefault((min(f[k], f[k - 1]), max(f[k], f[k - 1])), []).append(i)
    near = [[] for _ in F]
    for fs in beside.values():
        for i in fs:
            near[i] += [x for x in fs if x != i]
    patch, flat, count = np.full(len(F), -1), np.zeros((len(F), 3, 2)), 0
    N = n.tolist()
    dot = lambda u, v: u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
    for seed in np.argsort(-a).tolist():
        if patch[seed] >= 0:
            continue
        way, mine, todo = N[seed], [], [seed]
        patch[seed] = count
        while todo:
            i = todo.pop()
            mine.append(i)
            for x in near[i]:
                if patch[x] < 0 and dot(N[x], way) > limit:
                    patch[x] = count
                    todo.append(x)
        up = unit((n[mine] * a[mine][:, None]).sum(0))
        x = unit(np.cross(up, (0, 0, 1) if abs(up[2]) < .9 else (1, 0, 0)))
        q = np.stack([T[mine] @ x, T[mine] @ np.cross(up, x)], 2)
        pts = np.unique(q.reshape(-1, 2), axis=0)
        best = None
        for t in np.arange(12) * math.pi / 24:                         # turned so that it wastes the least room
            r = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
            e = np.ptp(pts @ r.T, axis=0)
            if best is None or e.prod() < best[0]:
                best = e.prod(), r if e[0] >= e[1] else np.array([[0, -1], [1, 0]]) @ r
        q = q @ best[1].T
        flat[mine] = q - q.reshape(-1, 2).min(0)
        count += 1
    return patch, flat, count


def place(wide, R, gap):
    """Rows of rectangles, tallest first. Their corners, or None if they don't fit a square of R."""
    at = np.zeros_like(wide)
    x = y = gap
    row = 0
    for i in np.argsort(-wide[:, 1]).tolist():
        w, h = wide[i]
        if x + w + gap > R:
            x, y, row = gap, y + row + gap, 0
        if x + w + gap > R or y + h + gap > R:
            return None
        at[i] = x, y
        x, row = x + w + gap, max(row, h)
    return at


def unfold(T, G, C, skin, px, lo, hi, sharp=None):
    """The texture map and the shading. Returns corner places, normals, tangents, map positions, which triangles are left, and the texture's width."""
    step = max(1e-7, np.ptp(T.reshape(-1, 3), axis=0).max() * 2e-6)
    spot = np.unique(np.round(T.reshape(-1, 3) / step).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3)
    part = np.unique(np.c_[G, C], axis=0, return_inverse=True)[1].ravel()
    low = spot.argmin(1)
    ring = np.take_along_axis(spot, (low[:, None] + np.arange(3)) % 3, 1)         # the same triangle always reads the same, and its back side reads the other way
    back = ring[:, 1] > ring[:, 2]
    good = (spot[:, 0] != spot[:, 1]) & (spot[:, 1] != spot[:, 2]) & (spot[:, 2] != spot[:, 0])
    once = np.zeros(len(T), bool)
    once[np.unique(np.c_[ring, part], axis=0, return_index=True)[1]] = True
    good &= once
    _, same, many = np.unique(np.c_[np.sort(spot, 1), part], axis=0, return_inverse=True, return_counts=True)
    key = np.c_[spot.ravel(), np.repeat(part * 2 + (back & (many[same.ravel()] > 1)), 3)]
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    F = inv.reshape(-1, 3)[good]
    T = T.reshape(-1, 3)[first][F]
    patch, flat, count = charts(T, F, .5 if skin else .68)
    wide = np.zeros((count, 2))
    np.maximum.at(wide, patch, flat.max(1))
    want, gap, R, at = 1.25 / px, 2 if lo > 64 else 1.5, lo, None      # a little more than one texel per pixel
    while at is None:
        at = place(wide * want * .7, R, gap)
        if at is None:
            if R >= hi:
                want *= .93
            else:
                R *= 2
    scale = want * .7
    for more in np.linspace(1, 1.8, 17)[1:]:                           # then as sharp as the room allows
        new = place(wide * want * .7 * more, R, gap)
        if new is None:
            break
        at, scale = new, want * .7 * more
    UV = (flat * scale + at[patch][:, None]) / R
    me = bpy.data.meshes.new("low")
    me.from_pydata(T.reshape(-1, 3)[np.unique(F.ravel(), return_index=True)[1]].tolist(), [], np.unique(F.ravel(), return_inverse=True)[1].reshape(-1, 3).tolist())
    me.uv_layers.new(name="UVMap")
    me.uv_layers[0].data.foreach_set("uv", UV.astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.set_sharp_from_angle(angle=math.radians(sharp or (80 if skin else 48)))
    me.calc_tangents(uvmap="UVMap")
    n = len(me.loops)
    out = []
    for name, w in (("normal", 3), ("tangent", 3), ("bitangent_sign", 1)):
        a = np.empty(n * w, np.float32)
        me.loops.foreach_get(name, a)
        out.append(a.reshape(-1, 3, w).astype(float))
    bpy.data.meshes.remove(me)
    bad = np.linalg.norm(out[0], axis=2) < .5
    out[0][bad] = np.repeat(unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))[:, None], 3, 1)[bad]
    return T, out[0], out[1], out[2][..., 0], UV, good, R


def spread(UV, R, over):
    """Which triangle lies under every sample of the texture: (texel, triangle, place in the triangle)."""
    n = R * over
    P = UV * n - .5
    cells, which, place = [], [], []
    for i, t in enumerate(P):
        lo, hi = np.maximum(np.floor(t.min(0)).astype(int), 0), np.minimum(np.ceil(t.max(0)).astype(int), n - 1)
        if (hi < lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        x, y = x.ravel(), y.ravel()
        d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
        if abs(d) < 1e-12:
            continue
        b = ((x - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (y - t[0, 1])) / d
        c = ((t[1, 0] - t[0, 0]) * (y - t[0, 1]) - (x - t[0, 0]) * (t[1, 1] - t[0, 1])) / d
        s = (b >= -1e-6) & (c >= -1e-6) & (b + c <= 1 + 1e-6)
        if not s.any():                                                # slimmer than a sample: its middle still gets a color
            q = np.clip(np.round(t.mean(0)).astype(int), 0, n - 1)
            cells.append(np.array([q[1] // over * R + q[0] // over]))
            which.append(np.array([i]))
            place.append(np.full((1, 3), 1 / 3))
            continue
        x, y, b, c = x[s], y[s], b[s], c[s]
        cells.append(y // over * R + x // over)
        which.append(np.full(len(x), i))
        place.append(np.stack([1 - b - c, b, c], 1))
    return np.concatenate(cells), np.concatenate(which), np.concatenate(place)


def left_out(m, ps, chosen, px):
    """The pieces that the lighter version lacks or has only roughly, as a search tree for each group and kind of glass: {(group, glass): (tree, its triangles)}"""
    out = {}
    for p in ps:
        w = chosen[id(p)]
        if w is None or math.sqrt(w[1] / max(p.area, 1e-30)) > .3 * px:
            out.setdefault((int(p.group), p.mat), []).append(p.tris)
    return {k: (bvh(m.pos[np.concatenate(t)]), np.concatenate(t)) for k, t in out.items()}


def find(m, tree, ids, P, N, reach, px, lost=None):
    """The point of the full model that each point of the lighter one stands for: the first surface met from just outside, or else the nearest.
    A light that lies under a cover there stays hidden: the cover is taken instead. `lost`: pieces that were left out or cut short. They show on what was behind them."""
    cast, near = tree.ray_cast, tree.find_nearest
    face, both = m.face[ids], m.two[ids]
    start, way = list(map(Vector, (P + N * reach[:, None]).tolist())), list(map(Vector, (-N).tolist()))
    got = [cast(o, d, r) for o, d, r in zip(start, way, (reach * 2.2).tolist())]
    k = np.array([-1 if h[2] is None else h[2] for h in got])
    met = k >= 0
    toward = np.zeros(len(P))
    toward[met] = (face[k[met]] * N[met]).sum(1)
    good = met & ((toward > .02) | both[k])
    at = np.array([h[0] if h[0] is not None else (0, 0, 0) for h in got], float).reshape(-1, 3)
    for i in np.nonzero(met & ~good)[0].tolist():                      # met a surface from behind: what comes after it?
        o, d, left = Vector(at[i].tolist()), way[i], reach[i] * 2.2 - got[i][3]
        for _ in range(3):
            o = o + d * (reach[i] * 1e-3 + 1e-7)
            q, _, n, gone = cast(o, d, left)
            if q is None:
                break
            o, left = q, left - gone
            turn = float(face[n] @ N[i])
            if turn > .02 or both[n]:
                at[i], k[i], toward[i], good[i] = q, n, turn, True
                break
            if left <= 0:
                break
    for i in np.nonzero(~good)[0].tolist():
        o, d = Vector((P[i] - N[i] * reach[i] * 1e-3).tolist()), -way[i]
        for _ in range(3):                                             # the surface may stand farther out
            q, _, n, _ = cast(o, d, reach[i] * 3)
            if q is None:
                break
            if float(face[n] @ N[i]) > .02:
                at[i], k[i], toward[i], good[i] = q, n, float(face[n] @ N[i]), True
                break
            o = q + d * (reach[i] * 1e-3 + 1e-7)
        if good[i]:
            continue
        q, _, n, _ = near(P[i].tolist())
        at[i], k[i], toward[i] = q, n, float(face[n] @ N[i])
    for i in np.nonzero(m.shines[ids[k]])[0].tolist():
        way_out, top = Vector(N[i].tolist()), None
        o = Vector(at[i].tolist()) + way_out * (px * .02)
        for _ in range(4):
            q, _, n, gone = cast(o, way_out, px * 4)
            if q is None:
                break
            if float(face[n] @ N[i]) > .02 or both[n]:
                top = q, n
            o = q + way_out * (px * .02)
        if top and not m.shines[ids[top[1]]]:
            at[i], k[i], toward[i] = top[0], top[1], 1
    tri, flip = ids[k], both[k] & (toward < 0)
    if lost:
        high, cell = 2 * px, 4 * px                                    # as far out as a left out piece still looks as if it lay on the surface
        cells, of = np.unique(np.floor(P / cell).astype(int), axis=0, return_inverse=True)
        near_ = np.array([lost[0].find_nearest(c, .87 * cell + high)[0] is not None for c in ((cells + .5) * cell).tolist()])
        own = ((at - P) * N).sum(1)
        for i in np.nonzero(near_[of.ravel()])[0].tolist():
            q, _, n, gone = lost[0].ray_cast(Vector((P[i] + N[i] * high).tolist()), way[i], high + .7 * px)
            if q is not None and high - gone > own[i]:
                t = lost[1][n]
                turn = float(m.face[t] @ N[i])
                if turn > .02 or m.two[t]:
                    at[i], tri[i], flip[i] = q, t, turn < 0
    return tri, at, flip


def barycentric(t, p):
    a, b, c = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0], p - t[:, 0]
    aa, ab, bb, ca, cb = (a * a).sum(1), (a * b).sum(1), (b * b).sum(1), (c * a).sum(1), (c * b).sum(1)
    d = np.maximum(aa * bb - ab * ab, 1e-30)
    v, w = (bb * ca - ab * cb) / d, (aa * cb - ab * ca) / d
    x = np.clip(np.stack([1 - v - w, v, w], 1), 0, 1)
    return x / x.sum(1, keepdims=True)


def fill(a, have):
    """Carries colors on over the empty parts of a texture, so that no gap bleeds in when it shrinks."""
    w = have[..., None].astype(float)
    steps = [(a * w, w)]
    while min(steps[-1][0].shape[:2]) > 1:
        steps.append(tuple(x.reshape(x.shape[0] // 2, 2, x.shape[1] // 2, 2, -1).sum((1, 3)) for x in steps[-1]))
    out = steps[-1][0] / np.maximum(steps[-1][1], 1e-9)
    for c, w in reversed(steps[:-1]):
        out = np.where(w > 0, c / np.maximum(w, 1e-9), out.repeat(2, 0).repeat(2, 1))
    return out


def under_hair(m, T, C, which, P, n, tri, at, flip, px):
    """Skin takes the look of the hair that lies over it. So it doesn't shine through where strands are gone, and short hair stays when its own surface sinks into a coarser head."""
    hair = np.nonzero(np.array([x.get("alphaMode") == "MASK" for x in m.mats])[m.mat])[0]
    if not len(hair):
        return
    tree, reach = bvh(m.pos[hair]), float(np.clip(2.5 * px, .006 * m.size, .03 * m.size))
    middle = T.mean(1)
    close = nearest(tree, middle) < reach + np.linalg.norm(T - middle[:, None], axis=2).max(1)
    k = np.nonzero(close[which] & (C[which] < 0))[0]
    below = .003 * m.size
    o, d, left = P[k] + n[k] * reach, -n[k], np.full(len(k), reach + below)
    for _ in range(8):                                                 # through the gaps between strands to those behind
        if not len(k):
            break
        hit = [tree.ray_cast(Vector(a), Vector(b), c) for a, b, c in zip(o.tolist(), d.tolist(), left.tolist())]
        met = np.array([h[2] is not None for h in hit], bool)
        k, o, d, left, hit = k[met], o[met], d[met], left[met], [h for h in hit if h[2] is not None]
        if not len(k):
            break
        t, q, far = hair[[h[2] for h in hit]], np.array([h[0] for h in hit], float), np.array([h[3] for h in hit])
        solid = m.look(t, barycentric(m.pos[t], q), px * .3, np.zeros(len(t), bool))["a"] > .5
        i = k[solid]
        tri[i], at[i], flip[i] = t[solid], q[solid], (m.face[t[solid]] * n[i]).sum(1) < 0
        o, left = q + d * 1e-5, left - far - 1e-5
        on = ~solid & (left > 0)
        k, o, d, left = k[on], o[on], d[on], left[on]


def as_lit(m, s, T, C, which, P, n, area, glow, cell):
    """How much stronger or weaker the light of each point has to be, so that each place gives off as much as the full model does there. Only light that gets out counts:
    lamps that lie deep and rooms behind windows change differently when they are made of fewer triangles."""
    lum, ways, count = np.array([.2126, .7152, .0722]), directions(32), 40_000
    shine = np.array([max(x.get("emissiveFactor", [0])) * x.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1) for x in m.mats])[m.mat]
    used = np.logical_or.reduce(list(s["tris"].values()))
    lit, out = np.nonzero(used & (s["vis"] > 0) & (shine > 0) & ~m.alpha)[0], np.ones(len(P))
    on = np.nonzero((glow @ lum > 1e-4) & (C[which] < 0))[0]
    if not len(on) or not len(lit):
        return out

    def gets_out(tree, at, face):
        total = np.zeros(len(at))
        for d in ways:
            c = face @ d
            for i in np.nonzero(c > .05)[0]:
                if tree.ray_cast((at[i] + face[i] * m.size * 2e-6).tolist(), d.tolist())[0] is None:
                    total[i] += c[i]
        return total
    at, of = scatter(m.pos[lit], count)
    there = m.look(lit[of], barycentric(m.pos[lit[of]], at), 0, np.zeros(count, bool))["glow"] @ lum * area_of(m.pos[lit]).sum() / count
    there *= gets_out(s["whole"], at, m.face[lit[of]])
    power = glow[on] @ lum * area[on]
    some = on[np.searchsorted(np.cumsum(power) / power.sum(), (np.arange(count) + .5) / count).clip(0, len(on) - 1)]
    flat = unit(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
    here = power.sum() / count * gets_out(bvh(T[C < 0]), P[some], flat[which[some]])
    lo = np.minimum(at.min(0), P[on].min(0)) - 2 * cell
    wide = np.ceil((np.maximum(at.max(0), P[on].max(0)) - lo) / cell).astype(np.int64) + 3
    key = lambda c: (c[:, 0] * wide[1] + c[:, 1]) * wide[2] + c[:, 2]
    place = lambda p: np.floor((p - lo) / cell).astype(np.int64)
    mine, back = np.unique(key(place(P[on])), return_inverse=True)
    full, light = np.zeros(len(mine)), np.zeros(len(mine))
    for d in np.stack(np.meshgrid(*[(-1, 0, 1)] * 3), 3).reshape(-1, 3):
        for c, w, total in ((place(at), there, full), (place(P[some]), here, light)):
            k = key(c + d)
            i = np.minimum(np.searchsorted(mine, k), len(mine) - 1)
            ok = mine[i] == k
            total += np.bincount(i[ok], w[ok], len(mine))
    few = 5 * (there.sum() + here.sum()) / (2 * count)                 # a place with hardly any light in the sample stays as it is
    out[on] = np.clip((full + few) / (light + few), .3, 3)[back]
    return out


def paint(m, s, T, N, Tn, sign, UV, G, C, E, R, over, px, steepest=None):
    """Bakes the full model onto the lighter one. Each low triangle only sees the part of the model it stands for."""
    texel, which, place = spread(UV, R, over)
    P = np.einsum("nk,nkd->nd", place, T[which])
    n = unit(np.einsum("nk,nkd->nd", place, N[which]))
    tri, at, flip = np.empty(len(P), int), np.empty((len(P), 3)), np.zeros(len(P), bool)
    for g, c in np.unique(np.c_[G, C], axis=0):
        k = np.nonzero((G[which] == g) & (C[which] == c))[0]
        ids = np.nonzero(s["tris"][g] & (s["vis"] > 0) & (~m.alpha if c < 0 else m.mat == c))[0]
        if not len(k):
            continue
        reach = np.clip(2.5 * E[which[k]] + .7 * px, 0, m.size * .08)
        tri[k], at[k], flip[k] = find(m, bvh(m.pos[ids]), ids, P[k], n[k], reach, px, s.get("lost", {}).get((int(g), int(c))))
    if m.skin:
        under_hair(m, T, C, which, P, n, tri, at, flip, px)
    look = m.look(tri, barycentric(m.pos[tri], at), px * .6, flip)
    # a low triangle whose full surface is mostly paint that the game may recolor takes that paint's material, factor and all
    # and one under a coat of clear lacquer takes a material with that coat: all such paints share one
    special = [-1] + [k for k, x in enumerate(m.mats) if RECOLOR.match(x.get("name", ""))]
    coated = [k for k, x in enumerate(m.mats) if k not in special and x.get("extensions", {}).get("KHR_materials_clearcoat", {}).get("clearcoatFactor", 0) > .3] if over < 6 else []
    if coated:
        special.append(max(coated, key=lambda k: (m.mat[tri] == k).sum()))
    votes = np.zeros((len(T), len(special)))
    of = np.array([len(special) - 1 if k in coated else special.index(k) if k in special else 0 for k in range(len(m.mats))])[m.mat[tri]]
    np.add.at(votes, (which, of), 1)
    slot = votes.argmax(1)
    b = np.cross(n, unit(np.einsum("nk,nkd->nd", place, Tn[which]))) * sign[which, 0][:, None]
    t = np.cross(b, n) * sign[which, 0][:, None]
    flat = np.stack([(look["nrm"] * unit(t)).sum(1), (look["nrm"] * unit(b)).sum(1), np.maximum((look["nrm"] * n).sum(1), .05)], 1)
    lean = np.hypot(flat[:, 0], flat[:, 1])                            # a bump can't lean further than this, or thin parts catch light that comes from behind them
    most = math.sin(math.radians(steepest or (60 if over < 4 else 40)))
    flat[:, :2] *= np.minimum(1, most / np.maximum(lean, 1e-9))[:, None]
    flat[:, 2] = np.sqrt(np.maximum(1 - flat[:, 0] ** 2 - flat[:, 1] ** 2, .05))
    top = max(float(look["glow"].max()), 1e-9)
    base_ref, glow_ref = np.ones((len(special), 3)), np.full((len(special), 3), top)
    for q, k in enumerate(special[1:], 1):
        x = m.mats[k]
        if k in coated:
            continue
        base_ref[q] = np.maximum(x.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])[:3], 1e-4)
        e = np.array(x.get("emissiveFactor", [0, 0, 0]), float) * x.get("extensions", {}).get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1)
        if e.max() > 0:
            glow_ref[q] = np.maximum(e, 1e-4)
    if m.relight and over < 6 and look["glow"].max() > 0:
        look["glow"] = look["glow"] * as_lit(m, s, T, C, which, P, n, (area_of(T) / np.maximum(np.bincount(which, minlength=len(T)), 1))[which], look["glow"], 8 * px)[:, None]
    if m.tint is not None:                                             # what came out too dark or too light before: of people their hair, else everything
        hair = np.ones(len(C), bool) if not m.skin else np.array([x.get("alphaMode") == "MASK" for x in m.mats])[np.maximum(C, 0)] & (C >= 0)
        look["rgb"] = np.where(hair[which][:, None], look["rgb"] * m.tint, look["rgb"])
    look["rgb"] = np.minimum(look["rgb"] / base_ref[slot[which]], 1)
    glow = np.minimum(look["glow"] / glow_ref[slot[which]], 1)
    count = np.bincount(texel, minlength=R * R).astype(float)
    have = count > 0
    solid = look["a"] if (C >= 0).any() else np.ones(len(texel))
    w = np.maximum(solid, 1e-3)
    W = np.maximum(np.bincount(texel, w, R * R), 1e-9)
    mean = lambda v, w_=w, W_=W: np.stack([np.bincount(texel, v[:, k] * w_, R * R) / W_ for k in range(v.shape[1])], 1)
    nm = mean(unit(flat))
    short = np.clip(np.linalg.norm(nm, axis=1), .2, 1)
    orm = mean(np.stack([look["ao"], look["rough"], look["metal"]], 1))
    rough2 = np.clip(orm[:, 1] ** 4 + (1 - short) * .9, 0, 1)                  # bumps too small to draw make a surface look rougher
    orm[:, 1] = np.maximum(orm[:, 1], rough2 ** .25)
    grid = lambda a: fill(a.reshape(R, R, -1), have.reshape(R, R))[::-1].astype(np.float32)          # top row first
    maps = dict(base=grid(mean(look["rgb"])), orm=grid(orm), normal=grid(unit(nm)))
    if look["glow"].max() > 0:
        maps["glow"] = grid(mean(glow))
    if (C >= 0).any():
        cover = np.bincount(texel, solid, R * R) / np.maximum(count, 1)
        for c in np.unique(C[C >= 0]):                                 # a texel holds the mean of many strands, and the cut at one half would thin the hair out: so as many texels stay as were covered
            if m.mats[c].get("alphaMode") == "MASK":
                here = np.unique(texel[C[which] == c])
                cut = float(np.quantile(cover[here], 1 - min(1, cover[here].mean()))) if len(here) else .5
                cover[here] = np.clip(cover[here] * .5 / max(cut, .02), 0, 1)
        maps["alpha"] = grid(cover[:, None])
    return maps, slot, special, top, look["has_ao"], float(have.mean())


def carry(m, s, T, G, C):
    """Skin weights and face shapes for every corner, from the nearest point of the full model."""
    W, shapes = np.zeros((len(T), 3, 4)), {}
    J = np.zeros((len(T), 3, 4), int)
    for g, c in np.unique(np.c_[G, C], axis=0):
        k = np.nonzero((G == g) & (C == c))[0]
        ids = np.nonzero(s["tris"][g] & (s["vis"] > 0) & (~m.alpha if c < 0 else m.mat == c))[0]
        tree = bvh(m.pos[ids])
        P = T[k].reshape(-1, 3)
        found = [tree.find_nearest(p) for p in P.tolist()]
        tri = ids[[f[2] for f in found]]
        bary = barycentric(m.pos[tri], np.array([f[0] for f in found]))
        full = np.einsum("nk,nkd->nd", bary, m.JW[tri])
        best = np.argsort(-full, 1)[:, :4]
        w = np.take_along_axis(full, best, 1)
        W[k], J[k] = (w / w.sum(1, keepdims=True)).reshape(-1, 3, 4), np.where(w > 0, best, 0).reshape(-1, 3, 4)
        if g in m.targets:
            D = shapes.setdefault(g, np.zeros((len(m.targets[g]), len(T), 3, 3), np.float32))
            for node, first, d in m.morph:
                if node == g:
                    here = np.nonzero((tri >= first) & (tri < first + d.shape[1]))[0]
                    got = np.einsum("nk,tnkd->tnd", bary[here], d[:, tri[here] - first])
                    flat = D[:, k].reshape(len(D), -1, 3)
                    flat[:, here] = got
                    D[:, k] = flat.reshape(len(D), len(k), 3, 3)
    return J, W, shapes


def standing(m):
    """People as they stand in their Idle clip, for the farthest version: corner places and normals."""
    a = next((a for a in m.j.get("animations", []) if a["name"] == "Idle"), None)
    pose = {}
    for c in a["channels"] if a else []:
        if c["target"]["path"] != "weights":
            pose.setdefault(c["target"]["node"], {})[c["target"]["path"]] = values(m.j, m.blob, a["samplers"][c["sampler"]]["output"])[0].tolist()
    w = m.world(pose)
    ibm = values(m.j, m.blob, m.skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    B = np.array([w[n] @ ibm[k] for k, n in enumerate(m.skin["joints"])])
    M = np.einsum("tcj,jab->tcab", m.JW, B)
    return np.einsum("tcab,tcb->tca", M[..., :3, :3], m.pos) + M[..., :3, 3], unit(np.einsum("tcab,tcb->tca", M[..., :3, :3], m.nrm))


def wrap(m, tri, n=44):
    """One closed skin around everything, as if shrunk onto it: gaps and holes narrower than a grid step close. Returns points, triangles and where each point would touch."""
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    h = (hi - lo).max() / n
    many = np.ceil((hi - lo) / h).astype(int) + 5
    lo = (lo + hi) / 2 - (many - 1) * h / 2
    tree = bvh(tri)
    grid = np.stack(np.meshgrid(*[np.arange(k) for k in many], indexing="ij"), 3).reshape(-1, 3) * h + lo
    thick = .55 * h
    spot, far, known = np.stack(np.meshgrid(*[np.arange(k) for k in many], indexing="ij"), 3), np.full(many, 9 * h * n), np.zeros(many, bool)
    grid = grid.reshape(*many, 3)
    ask = np.zeros(many, bool)
    ask[::4, ::4, ::4] = True
    for wide in (4, 2, 1):                                             # only near the surface does the exact distance matter: coarse steps rule out the rest
        new = ask & ~known
        far[new], known[new] = nearest(tree, grid[new]), True
        if wide > 1:
            by = np.minimum(np.round(spot / wide).astype(int), (np.array(many) - 1) // wide) * wide
            close = far[tuple(np.moveaxis(by, 3, 0))] - h * np.linalg.norm(spot - by, axis=3) < thick + (2.75 if wide == 4 else 1.01) * h
            ask = close & (spot % (wide // 2) == 0).all(3)
    free, out = far > thick, np.zeros(many, bool)
    out[0], out[-1], out[:, 0], out[:, -1], out[:, :, 0], out[:, :, -1] = (True,) * 6
    while True:                                                        # the outside spreads inward until walls stop it
        new = out.copy()
        for a in range(3):
            x, y = [slice(None)] * 3, [slice(None)] * 3
            x[a], y[a] = slice(1, None), slice(None, -1)
            new[tuple(x)] |= out[tuple(y)]
            new[tuple(y)] |= out[tuple(x)]
        new &= free
        if (new == out).all():
            break
        out = new
    f = np.where(out | ~free, far, -far) - thick
    cell = np.full(many - 1, -1)
    corner = np.array([(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)])
    at = lambda c: f[tuple(slice(c[a], many[a] - 1 + c[a]) for a in range(3))]
    F = np.stack([at(c) for c in corner], 3)
    on = (F.min(3) < 0) & (F.max(3) >= 0)
    cell[on] = np.arange(on.sum())
    F, total, count = F[on], np.zeros((on.sum(), 3)), np.zeros(on.sum())
    for p in range(8):
        for q in range(p + 1, 8):
            if np.abs(corner[p] - corner[q]).sum() == 1:
                x = (F[:, p] < 0) != (F[:, q] < 0)
                t = F[x, p] / (F[x, p] - F[x, q])
                total[x] += corner[p] + t[:, None] * (corner[q] - corner[p])
                count[x] += 1
    V = (np.argwhere(on) + total / count[:, None]) * h + lo
    Q = []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        x = [slice(1, k - 1) for k in many]
        x[a] = slice(0, many[a] - 1)
        y = list(x)
        y[a] = slice(1, many[a])
        one, two = f[tuple(x)] < 0, f[tuple(y)] < 0
        for way, k in ((False, one & ~two), (True, two & ~one)):
            e = np.argwhere(k) + [0 if d == a else 1 for d in range(3)]
            eb, ec = np.eye(3, dtype=int)[b], np.eye(3, dtype=int)[c]
            four = np.stack([cell[tuple((e - u).T)] for u in (eb + ec, ec, 0 * eb, eb)], 1)
            Q.append(four[:, ::-1] if way else four)
    Q = np.concatenate(Q)
    near = np.array([tuple(tree.find_nearest(p)[0]) for p in V.tolist()])
    return V, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]), near


def crust(m, tri, face, n):
    """The outside of a layered rock as one sheet: wrapped, moved close to the real surface, and without what the wrapping closed or what it drew on the inside. Points, triangles,
    and every triangle of the wrapping that faces the way the rock does there."""
    V, F, near = wrap(m, tri, n)
    V = V + (near - V) * .8
    t = V[F]
    way = unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
    step = np.ptp(tri.reshape(-1, 3), axis=0).max() / n
    hit = [bvh_.find_nearest(p) for bvh_ in (bvh(tri),) for p in t.mean(1).tolist()]
    out = (face[[h[2] for h in hit]] * way).sum(1) > 0
    keep, size = out & (np.array([h[3] for h in hit]) < 1.5 * step), area_of(t)
    for _ in range(3):                                                 # a ragged edge becomes smooth
        part, all_ = (np.bincount(F.ravel(), np.repeat(size * k, 3), len(V)) for k in (keep, 1))
        keep = (part / np.maximum(all_, 1e-30))[F].mean(1) > .45
    gone = np.nonzero(~keep)[0]                                        # and a hole stays only when it is as large as the underside
    if len(gone):
        lab = pieces(F[gone], len(V))
        keep[gone[(np.bincount(lab, size[gone]) < .03 * size.sum())[lab]]] = True
    F = F[keep]
    lab = pieces(F, len(V))
    area = np.bincount(lab, area_of(V[F]))
    F = F[area[lab] > .01 * area.sum()]                                # crumbs
    used, F = np.unique(F, return_inverse=True)
    return V[used], F.reshape(-1, 3), t[out]


def thicker(T, by, step):
    """A soup of triangles with every point moved outward."""
    if not by:
        return T
    V, F = weld(T, max(1e-7, step))
    cross, N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), np.zeros_like(V)
    for c in range(3):
        np.add.at(N, F[:, c], cross)
    return (V + unit(N) * by)[F]


class Silhouettes:
    """How much the outline of a shape differs from the real one, over sides all around: 0 is the same."""
    def __init__(self, tri, upright):
        self.size, self.n = np.ptp(tri.reshape(-1, 3), axis=0).max(), 80
        self.middle = (tri.reshape(-1, 3).min(0) + tri.reshape(-1, 3).max(0)) / 2
        self.views = [v for v in directions(40) if not upright or abs(v[1]) < .5]
        self.real = [self.mask(scatter(tri, 60000)[0], v) for v in self.views]
        self.looks = []
        for w in self.views[::max(1, len(self.views) // 10)]:
            x = unit(np.cross((0, 1, 0) if abs(w[1]) < .9 else (1, 0, 0), w))
            a, b = np.meshgrid(np.linspace(-.6, .6, 64), np.linspace(-.6, .6, 64))
            self.looks.append((x, np.cross(w, x), a.ravel(), b.ravel(), Vector((-w).tolist()), (self.middle + (w * 2 + a.reshape(-1, 1) * x + b.reshape(-1, 1) * np.cross(w, x)) * self.size).tolist()))
        self.filled = self.cover(tri)

    def cover(self, tri):
        """How many of the rays meet it, for each side: gaps in an open frame count, however narrow."""
        if len(tri) > 2000:
            tree = bvh(tri)
            return np.array([sum(tree.ray_cast(Vector(o), d)[0] is not None for o in starts) for _, _, _, _, d, starts in self.looks])
        out = []
        for x, y, a, b, _, _ in self.looks:                            # few triangles: laid flat, and every ray tried against all at once
            p = np.stack([(tri - self.middle) @ x, (tri - self.middle) @ y], 2) / self.size
            on = np.zeros(len(a), bool)
            for t in np.array_split(p, max(1, len(p) // 200)):
                side = [(t[:, k - 2, :1] - t[:, k, :1]) * (b - t[:, k, 1:]) - (t[:, k - 2, 1:] - t[:, k, 1:]) * (a - t[:, k, :1]) for k in range(3)]
                flat = np.abs(sum(side)) < 1e-12
                on |= (((side[0] >= 0) & (side[1] >= 0) & (side[2] >= 0) | (side[0] <= 0) & (side[1] <= 0) & (side[2] <= 0)) & ~flat).any(0)
            out.append(on.sum())
        return np.array(out)

    def mask(self, P, w):
        x = unit(np.cross((0, 1, 0) if abs(w[1]) < .9 else (1, 0, 0), w))
        Q = P - self.middle
        q = np.floor(np.stack([Q @ x, Q @ np.cross(w, x)], 1) / self.size * self.n + self.n).astype(int)
        out = np.zeros((2 * self.n, 2 * self.n), bool)
        out[tuple(q[((q >= 0) & (q < 2 * self.n)).all(1)].T)] = True
        return out

    def off(self, tri):
        P = scatter(tri, 60000)[0]
        cover = np.abs(self.cover(tri) / np.maximum(self.filled, 1) - 1).mean()
        return float(.7 * cover + np.mean([(self.mask(P, v) ^ r).sum() / r.sum() for v, r in zip(self.views, self.real)]))


def far_shape(m, s, upright, cutter, say, most=150, rock=False):
    """The version for the farthest view: one closed shape of 60 to 150 triangles, or a flat picture of what is flat. Takes whichever keeps the outline best;
    a few separate pieces have to be clearly better than one skin. `most`: as many triangles as it may have."""
    if m.skin:
        m.pos, m.nrm = standing(m)
        m.face = unit(np.cross(m.pos[:, 1] - m.pos[:, 0], m.pos[:, 2] - m.pos[:, 0]))
    m.alpha = m.alpha.copy()
    clear = np.nonzero(m.alpha)[0]
    if len(clear):                                                     # hair is drawn as solid, and glass is left out
        m.alpha[clear[m.look(clear, np.full((len(clear), 3), 1 / 3), m.size / 64, np.zeros(len(clear), bool))["a"] > .35]] = False
    mask = m.ok & ~np.isin(m.node, list(m.away)) & ~m.alpha
    px = m.size / (SCREEN[3] * HEIGHT)
    tri = m.pos[mask]
    vis = np.zeros(len(m.pos))
    ids = np.nonzero(mask)[0]
    vis[ids] = seen(tri, m.face[ids], m.two[ids], [bvh(tri)], 3, px / 4, m.size * 2e-6)
    tri = m.pos[vis > 0]
    like, found = Silhouettes(tri, upright), []
    for n in (44, 30, 20, 14, 10) if rock else (44, 30, 20):                                             # a coarser skin closes more holes, and each hole costs triangles
        V, F, near = (*crust(m, tri, m.face[vis > 0], n)[:2], None) if rock else wrap(m, tri, n)
        near = V if rock else near
        for by in (1,) if rock else (.4, .75, 1):
            cutter.set(V + (near - V) * by, F)
            for part in (.6, .8, 1):
                goal = part * most
                for _ in range(4):
                    v, f = cutter.cut(goal / len(F))
                    if len(f) <= most:
                        break
                    goal *= .8 * most / len(f)
                if .25 * most <= len(f) <= most:
                    found.append((like.off(v[f]), "wrapped", v[f], None))
    if s and not m.skin:
        ps = s["ps"]
        for p in ps:
            p.first = p.gone, p.stands
        for goal in (.6 * most, .84 * most, .96 * most):
            T, G, C, E = assemble(m, ps, choose(m, ps, goal, px)[0], px)
            if .25 * most <= len(T) <= most and (C < 0).all():
                T = walls(m, s, T, G, C, px)
                for by in (0, .07, .15, .3):                                # thin parts made a little thicker stand in for those that were left out
                    fat = thicker(T, by * px, m.size * 2e-6)
                    found.append((like.off(fat) * 1.25, "pieces", fat, E))
    f = min((box(tri.reshape(-1, 3), f)[2], k, f) for k, f in enumerate(frames(tri.reshape(-1, 3), tri)))[2]
    f = f / np.linalg.norm(f, axis=1, keepdims=True)
    wide = np.ptp(tri.reshape(-1, 3) @ f.T, axis=0)
    say("LOD3 tries:", " ".join(f"{name} {len(t)}: {off:.3f}" for off, name, t, _ in found))
    if wide.min() < .05 * wide.max() or not found:
        return None, f[wide.argmin()], vis, mask, px
    return min(found, key=lambda x: x[0]), None, vis, mask, px


def pictures(m, across, R, over):
    """A flat thing as one card, with its picture on each side. `across` is the way through it."""
    ids = np.nonzero(m.ok & ~np.isin(m.node, list(m.away)))[0]
    P = m.pos[ids].reshape(-1, 3)
    tree = bvh(m.pos[ids])
    middle = (P.min(0) + P.max(0)) / 2
    up = unit(np.cross(across, (1, 0, 0) if abs(across[0]) < .9 else (0, 1, 0)))
    spin = [math.cos(a) * up + math.sin(a) * np.cross(across, up) for a in np.linspace(0, math.pi, 36, endpoint=False)]
    up = min(spin, key=lambda u: np.ptp(P @ u) * np.ptp(P @ np.cross(u, across)))                     # the tightest picture
    ways, ups = [across, -across], [up, up]
    cols, rows = 2, 1
    atlas = {k: np.zeros((rows * R, cols * R, n), np.float32) for k, n in (("base", 3), ("orm", 3), ("normal", 3), ("glow", 3), ("alpha", 1))}
    T, UV, N, Tn = [], [], [], []
    size = float(np.ptp(P, axis=0).max())
    top = 1e-9
    todo = []
    for k, (w, up) in enumerate(zip(ways, ups)):
        right = np.cross(up, w)
        q = np.stack([(P - middle) @ right, (P - middle) @ up], 1)
        half = np.abs(q).max(0) * 1.03
        n = R * over
        x, y = np.meshgrid((np.arange(n) + .5) / n * 2 - 1, (np.arange(n) + .5) / n * 2 - 1)
        o = middle + x.ravel()[:, None] * half[0] * right + y.ravel()[:, None] * half[1] * up + w * size * 1.5
        d = Vector((-w).tolist())
        tri, at, cover = [], [], np.zeros(len(o))
        for i, s in enumerate(o.tolist()):
            s, got = Vector(s), None
            for _ in range(5):                                         # through clear hair and glass to what is behind
                h, _, t, _ = tree.ray_cast(s, d)
                if h is None:
                    break
                got = h, ids[t]
                if not m.alpha[ids[t]] or m.look(np.array([ids[t]]), barycentric(m.pos[ids[t]][None], np.array(h)[None]), size / R, np.zeros(1, bool))["a"][0] > .5:
                    break
                got, s = None, h + d * size * 1e-5
            if got:
                cover[i] = 1
                at.append(got[0])
                tri.append(got[1])
        s = np.nonzero(cover)[0]
        tri, at = np.array(tri), np.array(at)
        look = m.look(tri, barycentric(m.pos[tri], at), size / R / 2, (m.face[tri] @ w) < 0)
        cell = (np.arange(n * n) // n // over * R + np.arange(n * n) % n // over)[s]
        many = np.bincount(cell, minlength=R * R).astype(float)
        mean = lambda v: np.stack([np.bincount(cell, v[:, c], R * R) / np.maximum(many, 1) for c in range(v.shape[1])], 1).reshape(R, R, -1)
        flat = np.stack([look["nrm"] @ right, look["nrm"] @ up, np.maximum(look["nrm"] @ w, .05)], 1)
        have = (many > 0).reshape(R, R)
        orm, nm = mean(np.stack([look["ao"], look["rough"], look["metal"]], 1)), mean(unit(flat))
        short = np.clip(np.linalg.norm(nm, axis=2), .2, 1)
        orm[..., 1] = np.clip(np.maximum(orm[..., 1], .6) ** 4 + (1 - short) * .9, 0, 1) ** .25          # a mirror this small would only flash
        todo.append((k, have, dict(base=mean(look["rgb"]), orm=orm, normal=unit(nm), glow=mean(look["glow"])),
                     (many / over ** 2).reshape(R, R, 1)))
        top = max(top, float(look["glow"].max()))
        c, r = k % cols, k // cols
        u0, v0 = c / cols, 1 - (r + 1) / rows
        quad = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        V = [middle + a * half[0] * right + b * half[1] * up for a, b in quad]
        U = [(u0 + (a + 1) / 2 / cols, v0 + (b + 1) / 2 / rows) for a, b in quad]
        for f in ((0, 1, 2), (0, 2, 3)):
            T.append([V[i] for i in f])
            UV.append([U[i] for i in f])
            N.append([w] * 3)
            Tn.append([right] * 3)
    for k, have, maps, cover in todo:
        r, c = k // cols, k % cols
        here = (slice(r * R, (r + 1) * R), slice(c * R, (c + 1) * R))
        maps["glow"] = maps["glow"] / top
        for name, a in maps.items():
            atlas[name][here] = fill(a, have)[::-1]
        # the engine draws a dot or leaves it out: as many dots are drawn as the thing covers, also where it is thinner than a dot
        share = cover.sum() / max((cover > 0).sum(), 1)                # low when it is mostly thin lines, and those also fade when the card is seen aslant
        line = float(np.quantile(cover, 1 - min(1, cover.mean() * (1.35 if share < .7 else 1))))
        cover = np.clip(.5 + 8 * (cover - line), 0, 1) if 0 < line < 1 else cover
        atlas["alpha"][here] = cover[::-1]
    if top < 1e-6:
        del atlas["glow"]
    return np.array(T), np.array(N), np.array(UV), atlas, top


def lamps(m):
    """Each separate light of a model with few of them: its material, its triangles, its place in the tree, and a flat pane that stands for it on the side it shines from."""
    glow = np.array([max(x.get("emissiveFactor", [0])) > 0 for x in m.mats])[m.mat] & m.ok & ~m.alpha
    at, out = np.nonzero(glow)[0], []
    if not len(at):
        return out
    group = pieces(weld(m.pos[at], max(1e-7, m.size * 2e-6))[1], 3 * len(at))
    if len(np.unique(group)) > 4:                                      # a wall of windows is no lamp
        return out
    rest = bvh(m.pos[m.ok & ~glow])
    for g in np.unique(group):
        t = at[group == g]
        P, size = m.pos[t].reshape(-1, 3), area_of(m.pos[t])
        free = openness(m.pos[t], m.face[t], rest, m.size * 2e-6, m.px1) if rest else np.ones(len(t))
        n = m.face[t[np.argmax(free * size)]]
        flat = P - P.mean(0) - ((P - P.mean(0)) @ n)[:, None] * n
        a = np.linalg.svd(flat, full_matrices=False)[2][0]
        b = np.cross(n, a)
        lo, hi = np.stack([P @ a, P @ b, P @ n], 1).min(0), np.stack([P @ a, P @ b, P @ n], 1).max(0)
        out.append(dict(mat=int(m.mat[t[0]]), tris=t, middle=a * (lo[0] + hi[0]) / 2 + b * (lo[1] + hi[1]) / 2 + n * hi[2], right=a, up=b, n=n, half=(hi - lo)[:2] / 2))
    return out


def pane(middle, right, up, half):
    V = [middle + x * half[0] * right + y * half[1] * up for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return np.array([[V[0], V[1], V[2]], [V[0], V[2], V[3]]])


def outside(m, lamp, shape, px):
    """Panes on the outside of a closed shape, where the light of a lamp inside it comes out of the full model. They give off as much as comes out there."""
    others = np.ones(len(m.pos), bool)
    others[lamp["tris"]] = False
    rest, tree = bvh(m.pos[others & m.ok & ~m.alpha]), bvh(shape)
    way = directions(400)
    way = way[way @ lamp["n"] > .02]
    a, b = np.meshgrid(np.linspace(-.9, .9, 9), np.linspace(-.9, .9, 3))
    start = lamp["middle"] + lamp["n"] * m.size * 1e-4 + a.reshape(-1, 1) * lamp["half"][0] * lamp["right"] + b.reshape(-1, 1) * lamp["half"][1] * lamp["up"]
    found = []
    for p in start:
        for d in way:
            if rest and rest.ray_cast(p.tolist(), d.tolist())[0] is not None:
                continue
            q, last = p, None
            for _ in range(20):
                hit = tree.ray_cast(q.tolist(), d.tolist())
                if hit[0] is None:
                    break
                last = np.array(hit[0]), np.array(hit[1])
                q = last[0] + d * m.size * 1e-5
            if last and last[1] @ d > 0:
                side = np.argmax(np.abs(last[1]))
                found.append((side * 2 + (last[1][side] > 0), d @ lamp["n"], *last[0], *last[1]))
    if not found:
        return []
    F, out = np.array(found), []
    for s in np.unique(F[:, 0]):
        x = F[F[:, 0] == s]
        if x[:, 1].sum() < .1 * F[:, 1].sum():
            continue
        n, P = unit(x[:, 5:].mean(0)[None])[0], x[:, 2:5]
        area = 4 * lamp["half"][0] * lamp["half"][1] * x[:, 1].sum() / (len(start) * (way @ lamp["n"]).sum())
        flat = np.cross(n, lamp["n"]) if abs(n @ lamp["n"]) < .9 else lamp["right"]
        right = unit(flat[None])[0]
        up = np.cross(n, right)
        wide = min(2 * P.std(0) @ np.abs(right), .5 * np.ptp(shape.reshape(-1, 3) @ right)) + 1e-9
        out.append((pane(P.mean(0) + n * max(0, ((shape.reshape(-1, 3) - P.mean(0)) @ n).max()) + n * .15 * px, right, up, (wide, area / (4 * wide))), n))
    return out


def hang(out, panes, m):
    """Adds lamps to a finished version, each with the material that it has in the full model."""
    for mat, g, T, n in panes:
        if g >= 0:
            back = np.linalg.inv(m.show[int(g)])
            T, n = apply(back, T.reshape(-1, 3)).reshape(-1, 3, 3), unit((n @ m.show[int(g)][:3, :3])[None])[0]
        if mat not in out["special"]:
            out["special"] = np.append(out["special"], mat)
        more = dict(V=T, N=np.tile(n, (2, 3, 1)), UV=np.zeros((2, 3, 2)), G=[g] * 2, C=[-1] * 2, slot=[list(out["special"]).index(mat)] * 2)
        out.update({k: np.concatenate([out[k], x]) for k, x in more.items()})
        out["plain"] = np.append(out.get("plain", np.zeros(0, int)), mat)


def make(job):
    global rng
    rng = np.random.default_rng(1)                                     # the same model always comes out the same
    COUNT.clear()
    step("reading")
    m = Full(job["full"])
    say = lambda *a: print("LOD", os.path.basename(job["full"]), *a, flush=True)
    m.px1 = m.size / (SCREEN[1] * HEIGHT)
    m.deep, m.tint, m.relight = bool(job.get("deep")), None, bool(job.get("relight"))
    cutter = Cutter()
    say(f"{m.drawn} triangles, {m.size:.3g} m")
    info = dict(size=m.size, drawn=m.drawn)
    made, shining = {}, lamps(m) if job.get("lamps") else []           # lights that are made by themselves in LOD2 and LOD3
    for level in (1, 2):
        px = m.size / (SCREEN[level] * HEIGHT)
        m.tint = (job.get("tint") or {}).get(str(level))
        tris, movers = groups(m, px, (3, 8) if level == 1 else (5, 14), 60 if level == 1 else 8)
        where = {}
        for k, x in enumerate(shining) if level == 2 else ():
            for g, t in tris.items():
                if t[x["tris"]].any():
                    where[k] = g
                    t[x["tris"]] = False
        key = tuple(sorted((int(g), int(t.sum())) for g, t in tris.items()))
        solid, before = m.ok & ~m.alpha, made.get(key)
        rock = level == 2 and job.get("rock")                          # layers of stone fall apart when they are made of fewer triangles, so the whole becomes one sheet
        if level == 2 and not m.skin and solid.any() and not rock:                  # more holes are small now, so pieces with such holes are made anew
            near = small_holes(*weld(m.pos[solid], max(1e-7, m.size * 2e-6)), 18 * px)
            key = (level, *key) if len(near) > 20 else key
        if key not in made:
            step("stand-ins")
            if before:
                whole = before["whole"]
                tris, vis, ps = before["tris"], before["vis"], [copy.copy(p) for p in before["ps"]]
            else:
                step("what shows")
                vis = np.zeros(len(m.pos))
                everything = np.logical_or.reduce(list(tris.values())) & ~m.alpha
                whole = bvh(m.pos[everything])
                for g, t in tris.items():
                    s = np.nonzero(t)[0]
                    alone = bvh(m.pos[t & ~m.alpha]) if len(tris) > 1 and (t & ~m.alpha).any() else None
                    v = seen(m.pos[s], m.face[s], m.two[s], [whole] if whole else [], 6, px, m.size * 2e-6, sides=[m.two[everything].tolist()])
                    if alone and not m.skin:                               # uncovered only when something in front moves away
                        hid = np.nonzero(v == 0)[0]
                        v[hid] = .12 * seen(m.pos[s[hid]], m.face[s[hid]], m.two[s[hid]], [alone], 3, px, m.size * 2e-6, sides=[m.two[t & ~m.alpha].tolist()])
                    vis[s] = v
                if job.get("deep"):
                    solid_, hid = np.nonzero(everything)[0], vis[everything] == 0
                    P = m.pos[solid_]
                    shows = drawn_deep(P, m.two[solid_], np.nonzero(hid)[0], (P.min((0, 1)) + P.max((0, 1))) / 2, m.size, m.px1)
                    vis[solid_[np.nonzero(hid)[0][shows]]] = .3
                    say(f"level {level}: {shows.sum()} more triangles show deep inside")
                if m.skin:                                                 # skin just under a hem has to stay: the hem moves
                    hid = np.nonzero((vis == 0) & m.ok)[0]
                    show = bvh(m.pos[vis > 0])
                    near = nearest(show, m.pos[hid].mean(1)) < m.size * .012
                    vis[hid[near]] = .02
                glow = np.array([max(x.get("emissiveFactor", [0])) > 0 for x in m.mats])[m.mat]
                lit = np.nonzero(glow & (vis > 0) & ~m.alpha & ~m.two)[0]
                if whole and len(lit) and not m.skin:                      # a light deep in a crack only lights the crack: made of fewer triangles, it would break out of it
                    free, size = openness(m.pos[lit], m.face[lit], whole, m.size * 2e-6, m.px1), area_of(m.pos[lit]) / m.px1 ** 2
                    group = pieces(weld(m.pos[lit], max(1e-7, m.size * 2e-6))[1], 3 * len(lit))
                    shines = np.bincount(group, free * size, minlength=group.max() + 1)[group]
                    deep = (free < .08) & (shines < 5)                     # a strip of windows behind bars lets out plenty
                    say(f"level {level}: {deep.sum()} of {len(lit)} triangles of light are too deep to show")
                    vis[lit[deep]] = 0
                step("stand-ins")
                weigh = vis * np.where(glow, 3, 1)
                say(f"level {level}: {len(tris)} moving groups, {(vis > 0).sum()} triangles seen")
                ps = take_apart(m, tris, px, weigh, cutter)
                step("leaving out")
                leave_out(m, ps)
                step("stand-ins")
            shut = 0
            for p in ps:
                P, W, holes = m.pos[p.tris], p.weight, []
                if not m.skin and not p.clear:                         # holes for small windows are closed first: each costs the hull more than the window does
                    holes = [h for h in small_holes(*weld(P, max(1e-7, m.size * 2e-6)), 18 * px) if whole and closes(h[0], whole, None, px)]
                    fans = [(t, W[owner]) for Q, owner in holes for t in fan(Q)]
                    shut += len(holes)
                    if fans:
                        P, W = np.concatenate([P, np.array([f[0] for f in fans])]), np.r_[W, [f[1] for f in fans]]
                if before and len(holes) == p.holes:
                    continue
                p.holes = len(holes)
                p.ways = [] if p.stands < .3 * m.px1 else standins(P, W, m.px1, cutter, bool(m.skin))
            made[key] = dict(whole=whole, tris=tris, vis=vis, ps=ps, movers=movers)
            say(f"level {level}: {shut} window holes closed, {len(ps)} loose pieces, {sum(len(p.ways) for p in ps)} stand-ins")
        s = made[key]
        ps = s["ps"]
        goal = min(m.drawn * min((.6, .3)[level - 1] * job["more"][level - 1], .9), max(job["share"][level - 1] * m.drawn, job["least"][level - 1]) * job["more"][level - 1])
        budget = goal
        for p in ps:
            p.first = p.gone, p.stands
        for turn in range(0 if rock else 4):
            step("leaving out")
            chosen, used = choose(m, ps, budget, px)
            for p in ps:
                p.gone, p.stands = p.first
            leave_out(m, ps, chosen)                                   # measured again, now that what is behind may be gone too
            chosen, used = choose(m, ps, budget, px)
            step("putting together")
            s["lost"] = left_out(m, ps, chosen, px)
            T, G, C, E = assemble(m, ps, chosen, px)
            T = walls(m, s, T, G, C, px)
            before = len(T)
            T, G, C, E = plug(m, s, T, G, C, E, px)
            plugs = len(T) - before
            whole = len(T)
            step("cutting along paint")
            T, G, C, E = borders(m, s, T, G, C, E, px, level == 1)
            cost = whole + max(0, len(T) - whole - goal * (.12 if level == 1 else .3))          # cutting along paint may cost a little extra, or the shape would pay for it
            if goal * .93 < cost < goal * 1.05 or cost < goal and used < budget * .9 or turn == 3:
                break
            budget *= min(1.8, goal / max(cost, 1))
        if rock:
            step("putting together")
            shows, n = solid & (s["vis"] > 0), 72
            v, f, patches = crust(m, m.pos[shows], m.face[shows], n)
            cutter.set(v, f)
            v, f = cutter.cut(min(1, goal / len(f)))
            T, s["lost"], plugs = v[f], {}, 0
            main = max(s["tris"], key=lambda g: s["tris"][g].sum())
            s["tris"] = {main: solid}
            G, C, E = np.full(len(T), main), np.full(len(T), -1), np.full(len(T), .5 * m.size / n)
        for p in ps:
            p.gone, p.stands = p.first
        mended = 0
        if not m.skin:
            step("mending")
            for lot in (patches, None) if rock else (None,):
                T, G, C, E, more = mend(m, s, T, G, C, E, level, bool(job.get("rock")), lot)
                mended += more
        step(f"baking LOD{level}")
        V, N, Tn, sign, UV, good, R = unfold(T, G, C, bool(m.skin), px, *((128, 1024) if level == 1 else (64, 512)))
        G, C, E = G[good], C[good], E[good]
        maps, slot, special, top, ao, filled = paint(m, s, V, N, Tn, sign, UV, G, C, E, R, 2 if level == 1 or R > 256 else 4, px, 60 if level == 1 else 40)
        out = dict(V=V, N=N, UV=UV, G=G, C=C, slot=slot, special=np.array(special), glow_top=top, ao=ao, two=bool((m.two & (s["vis"] > 0) & np.logical_or.reduce(list(s["tris"].values()))).any()), **{"map_" + k: v for k, v in maps.items()})
        if m.skin:
            J, W, shapes = carry(m, s, V, G, C)
            out.update(J=J, W=W, **{f"morph_{g}": d for g, d in shapes.items()})
        else:                                                          # into the place of the node that carries each group
            for g in np.unique(G):
                if g >= 0:
                    w = m.show[int(g)]
                    k = G == g
                    back = np.linalg.inv(w)
                    V[k], N[k] = apply(back, V[k].reshape(-1, 3)).reshape(-1, 3, 3), unit(N[k] @ w[:3, :3])
        hang(out, [(shining[k]["mat"], g, pane(*(shining[k][x] for x in ("middle", "right", "up", "half"))), shining[k]["n"]) for k, g in where.items()], m)
        np.savez(job["out"] + f"_{level}.npz", **out)
        info[str(level)] = dict(triangles=len(V), texture=R, filled=round(filled, 2), moving=sorted(m.names[int(g)] for g in np.unique(G) if g >= 0), goal=int(goal))
        say(f"LOD{level}: {len(V)} triangles of {int(goal)}, {plugs} close small holes, {mended} came back where a hole was, {R} px, map {filled:.0%} full")
    if job["far"]:
        step("LOD3 shapes")
        m.tint = None
        found, across, vis, mask, px = far_shape(m, made.get(key), job["upright"], cutter, say, min(200 if job.get("rock") else 138 if shining else 150, int(.8 * info["2"]["triangles"])) if "2" in info else 150, job.get("rock"))
        if found:
            off, name, T, E = found
            G = C = np.full(len(T), -1)
            step("baking LOD3")
            V, N, Tn, sign, UV, good, R = unfold(T, G, C, False, px / 2, 64, 64, 180)
            G, C, E = G[good], C[good], np.full(good.sum(), m.size / 44) if E is None else E[good] + .3 * px
            maps, slot, special, top, ao, _ = paint(m, dict(tris={-1: mask}, vis=vis), V, N, Tn, sign, UV, G, C, E, R, 6, px, 65)
            out = dict(V=V, N=N, UV=UV, G=G, C=C, slot=slot, special=np.array(special), glow_top=top, ao=ao, two=False, **{"map_" + k: v for k, v in maps.items()})
            hang(out, [(x["mat"], -1, T, n) for x in shining for T, n in outside(m, x, V, px)], m)
            np.savez(job["out"] + "_3.npz", **out)
            say(f"LOD3: {len(V)} triangles, {name}, {R} px")
        else:
            T, N, UV, atlas, top = pictures(m, across, 64, 4)
            np.savez(job["out"] + "_3.npz", V=T, N=N, UV=UV, G=np.full(len(T), -1), C=np.full(len(T), -1), slot=np.zeros(len(T), int), special=np.array([-1]), glow_top=top, ao=False, two=False,
                     **{"map_" + k: v for k, v in atlas.items()})
            say("LOD3: flat, a picture on each side")
    json.dump(info, open(job["out"] + ".json", "w"))
    for (where, what), n in sorted(COUNT.items(), key=lambda x: -x[1]):
        say(f"COUNT {where}: {n:,} {what}")


if __name__ == "__main__":
    for job in json.load(open(sys.argv[sys.argv.index("--") + 1])):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            make(job)
        except Exception:
            import traceback
            print("LOD FAILED", job["full"])
            traceback.print_exc()
