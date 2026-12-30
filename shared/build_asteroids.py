"""Builds the shared asteroids: 3 levels of detail, collision and baked textures each, plus a sample field layout.

    python ..\\tools\\run_blender.py build_asteroids.py [--only name,name] [--draft] [--render group,lods,binary,mined,tunnel,field]

--only builds those asteroids and nothing else, --render alone only renders from the finished .glb files, and no
arguments does everything. Meters, origin at the center. Shapes are computed twice from the same function: densely
for the textures and coarsely, without the detail too fine for the mesh, for each level of detail.
"""
import json
import math
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RENDERS = os.path.join(HERE, "asteroids"), os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
value = lambda flag: ARGS[ARGS.index(flag) + 1].split(",") if flag in ARGS else []
DRAFT = "--draft" in ARGS
POOL = ThreadPoolExecutor(4)

# size: longest side in meters. tile: texture pixels per cube face. n: mesh cells per cube face side, LOD0 to LOD2.
# planes: how many flat cuts shape the body, and how sharp. The rest are heights relative to a body about 1 across.
ROCKS = {
    "rocky_boulder": dict(kind="rock", size=5, tile=512, n=(26, 11, 5), seed=3, axes=(1, .82, .70), planes=(13, 16), lumps=.10, rough=.055, ridge=.05, craters=0, boulders=()),
    "rocky_slab": dict(kind="rock", size=28, tile=512, n=(30, 13, 5), seed=11, axes=(1, .66, .33), planes=(17, 22), lumps=.08, rough=.05, ridge=.05, craters=3, tint=(.80, .86, .95), boulders=((9, .5),)),
    "rocky_shard": dict(kind="rock", size=90, tile=1024, n=(38, 16, 6), seed=23, axes=(1, .42, .36), planes=(12, 26), lumps=.10, rough=.05, ridge=.07, craters=7, tint=(1.08, .90, .78), boulders=((14, .4),)),
    "rocky_potato": dict(kind="rock", size=420, tile=1024, n=(48, 20, 7), seed=31, axes=(1, .56, .48), planes=(9, 7), lumps=.12, rough=.016, ridge=.0, craters=80, pox=.055, tint=(.92, .95, 1.0), boulders=((16, .35), (34, .4)), bend=.22),
    "rocky_giant": dict(kind="rock", size=2000, tile=1024, n=(56, 22, 8), seed=47, axes=(1, .86, .77), planes=(8, 6), lumps=.07, rough=.011, ridge=.0, craters=230, pox=.030, tint=(1.0, 1.03, 1.10), boulders=((44, .25),), big_crater=.52),
    "metal_nugget": dict(kind="metal", size=8, tile=512, n=(28, 12, 5), seed=5, axes=(1, .74, .62), planes=(8, 9), lumps=.16, rough=.012, ridge=.0, craters=0, boulders=(), dimples=.055),
    "metal_cleft": dict(kind="metal", size=140, tile=1024, n=(42, 18, 6), seed=17, axes=(1, .62, .55), planes=(11, 20), lumps=.12, rough=.018, ridge=.10, craters=10, boulders=(), dimples=.022, cleft=.20),
    "metal_giant": dict(kind="metal", size=900, tile=1024, n=(50, 21, 7), seed=29, axes=(1, .84, .68), planes=(10, 10), lumps=.09, rough=.014, ridge=.016, craters=90, pox=.042, boulders=(), dimples=.006, big_crater=.42),
    "ice_shard": dict(kind="ice", size=15, tile=512, n=(28, 12, 5), seed=8, axes=(1, .52, .46), planes=(12, 34), lumps=.05, rough=.018, ridge=.03, craters=0, boulders=()),
    "ice_comet": dict(kind="ice", size=1200, tile=1024, n=(52, 21, 7), seed=41, axes=(1, .70, .62), planes=(9, 9), lumps=.11, rough=.018, ridge=.018, craters=8, boulders=((30, .3),), pits=.034, bend=.14),
    "carbon_rubble": dict(kind="carbon", size=60, tile=1024, n=(44, 19, 6), seed=13, axes=(1, .80, .72), planes=(7, 6), lumps=.10, rough=.030, ridge=.0, craters=0, boulders=((3.2, .75), (6.5, .7), (14, .6))),
    "carbon_top": dict(kind="carbon", size=500, tile=1024, n=(48, 20, 7), seed=37, axes=(1, .97, .86), planes=(7, 5), lumps=.05, rough=.014, ridge=.0, craters=40, pox=.040, boulders=((11, .35), (22, .5), (46, .5)), top=.17),
    "contact_binary": dict(kind="carbon", size=700, tile=1024, n=(56, 23, 8), seed=53, axes=(1, 1, 1), planes=(0, 1), lumps=.035, rough=.014, ridge=.0, craters=55, pox=.040, boulders=((15, .35), (36, .45)), binary=True),
    "mined_out": dict(kind="rock", size=350, tile=1024, n=(68, 26, 9), seed=61, axes=(1, .80, .74), planes=(9, 9), lumps=.09, rough=.018, ridge=.012, craters=45, pox=.045, boulders=((20, .35),), mined=True),
}


# ---------------------------------------------------------------- noise
def tables(seed):
    r = np.random.default_rng(seed)
    return r.uniform(-1, 1, 4096).astype(np.float32), r.permutation(4096).astype(np.int32)


class Field:
    """3D noise worked out by Blender's geometry nodes, many times faster than numpy. One vertex per point."""
    def __init__(self):
        self.trees = {}

    def tree(self, kind, octaves, gain):
        key = f"{kind} {octaves} {gain}"
        if key in bpy.data.node_groups:
            return bpy.data.node_groups[key]
        g = bpy.data.node_groups.new(key, "GeometryNodeTree")
        g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        new, link = g.nodes.new, g.links.new
        shift, add, store = new("FunctionNodeInputVector"), new("ShaderNodeVectorMath"), new("GeometryNodeStoreNamedAttribute")
        shift.name = "Shift"
        link(new("GeometryNodeInputPosition").outputs[0], add.inputs[0])
        link(shift.outputs[0], add.inputs[1])

        def math_(op, x, y, z=None):
            n = new("ShaderNodeMath")
            n.operation = op
            for i, v in enumerate((x, y, z)):
                if v is not None:
                    link(v, n.inputs[i]) if hasattr(v, "node") else setattr(n.inputs[i], "default_value", v)
            return n.outputs[0]

        def grain(vector, scale, detail):
            n = new("ShaderNodeTexNoise")
            n.noise_dimensions, n.noise_type, n.normalize = "3D", "FBM", False
            link(vector, n.inputs["Vector"])
            for name, v in (("Scale", scale), ("Detail", detail), ("Roughness", gain), ("Lacunarity", 2.07)):
                n.inputs[name].default_value = v
            return n

        store.domain, store.inputs["Name"].default_value = "POINT", "out"
        store.data_type = "FLOAT_VECTOR" if kind == "vector" else "FLOAT"
        put = next(i for i in store.inputs if i.name == "Value" and i.enabled)
        if kind == "ridged":                     # thin folded sheets that read as filaments when seen edge-on
            total, carry, amp, full = 0.0, 1.0, 1.0, 0
            for o in range(octaves):
                move = new("ShaderNodeVectorMath")
                move.inputs[1].default_value = (o * 11.7, o * 5.1, o * 7.9)
                link(add.outputs[0], move.inputs[0])
                v = math_("ABSOLUTE", grain(move.outputs[0], 2.11 ** o, 0).outputs[0], None)
                v = math_("SUBTRACT", 1.0, math_("MINIMUM", math_("MULTIPLY", v, 2.6), 1.0))
                v = math_("MULTIPLY", v, v)
                total = math_("MULTIPLY_ADD", math_("MULTIPLY", v, carry), amp, total)
                carry = math_("MINIMUM", math_("MULTIPLY", v, 1.6), 1.0)
                full, amp = full + amp, amp * gain
            link(math_("DIVIDE", total, full), put)
        else:
            n = grain(add.outputs[0], 1.0, octaves - 1)
            link(n.outputs["Color"] if kind == "vector" else n.outputs[0], put)
        i, o = new("NodeGroupInput"), new("NodeGroupOutput")
        link(i.outputs[0], store.inputs["Geometry"])
        link(store.outputs[0], o.inputs[0])
        return g

    def run(self, kind, p, seed, octaves, gain):
        if not len(p):
            return np.zeros((0, 3) if kind == "vector" else 0, np.float32)
        ob = bpy.data.objects.get("Points")
        if not ob:
            ob = bpy.data.objects.new("Points", bpy.data.meshes.new("Points"))
            bpy.context.scene.collection.objects.link(ob)
            ob.modifiers.new("Noise", "NODES")
        if len(ob.data.vertices) != len(p):
            ob.data.clear_geometry()
            ob.data.vertices.add(len(p))
        ob.data.vertices.foreach_set("co", np.ascontiguousarray(p, np.float32).ravel())
        g = self.tree(kind, octaves, gain)
        g.nodes["Shift"].vector = (seed % 89 * 1.37 + 3, seed % 53 * 2.11 + 7, seed % 31 * 3.17 + 11)
        ob.modifiers[0].node_group = g
        ob.data.update()
        ob.update_tag()
        out = np.zeros(len(p) * (3 if kind == "vector" else 1), np.float32)
        done = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.attributes["out"].data
        done.foreach_get("vector" if kind == "vector" else "value", out)
        return out.reshape(-1, 3) * 1.35 if kind == "vector" else out


FIELD = Field()
noise = lambda p, seed: FIELD.run("smooth", p, seed, 1, .5) * 1.35


def fbm(p, seed, freq, octaves, cut, gain=.5, ridged=False):
    """Octaves of noise. Those finer than `cut` cycles per unit fade out, so a coarse mesh stays clean."""
    keep = min(1.0, max(0.0, 2 - freq / cut))
    if keep == 0:
        return np.zeros(len(p), np.float32)
    octaves = min(octaves, 1 + max(0.0, math.log(cut / freq, 2.07)))
    if ridged:
        return keep * (2.2 * FIELD.run("ridged", p * freq, seed, max(1, round(octaves)), gain) - .1)
    return keep * 1.35 * FIELD.run("smooth", p * freq, seed, round(octaves, 2), gain)


def in_blocks(work, size, blocks):
    """Runs numpy work over neighboring points at a time, on four threads."""
    return list(POOL.map(lambda b: work(slice(b, min(b + BLOCK ** 2, size))), range(0, size, BLOCK ** 2))) if blocks else [work(slice(0, size))]


def stones(p, seed, freq, share, cut):
    """Boulders half sunk in the ground: height, and a random tone per stone."""
    if freq * 1.2 > cut:
        return np.zeros(len(p), np.float32), np.zeros(len(p), np.float32)
    table, perm = tables(seed)
    q = p * freq
    q = q + .16 * FIELD.run("vector", q * 2.1, seed + 5, 1, .5)
    best, tone = np.zeros(len(p), np.float32), np.zeros(len(p), np.float32)

    def work(part):
        best[part], tone[part] = heap(q[part], table, perm, share)

    in_blocks(work, len(p), len(p) > BLOCK ** 2)
    return best / freq, tone


def thumbs(p, seed, freq, cut):
    """Shallow rounded hollows side by side with soft ridges between, like a meteorite's thumbprints. 0 at the bottom, 1 on a ridge."""
    if freq * 1.2 > cut:
        return np.full(len(p), .5, np.float32)
    table, perm = tables(seed)
    q = p * freq
    q = q + .22 * FIELD.run("vector", q * .9, seed + 5, 2, .5)
    out = np.zeros(len(p), np.float32)

    def work(part):
        near, total = q[part], 0
        base = np.floor(near).astype(np.int32)
        for k in range(27):
            c = base + np.array([k % 3 - 1, k // 3 % 3 - 1, k // 9 - 1], np.int32)
            key = perm[(perm[(perm[c[:, 0] & 4095] + c[:, 1]) & 4095] + c[:, 2]) & 4095]
            d = near - c - .5 - .40 * np.stack([table[(key + 977 * j) & 4095] for j in range(3)], 1)
            total = total + np.exp(-11 * (d * d).sum(1) * (1 + .35 * table[(key + 3001) & 4095]))
        out[part] = np.clip(-np.log(total + 1e-9) / 11 * 2.6 + .12, 0, 1.2)

    in_blocks(work, len(p), len(p) > BLOCK ** 2)
    return out


def heap(q, table, perm, share):
    base = np.floor(q - .5).astype(np.int32)
    best, tone = np.zeros(len(q), np.float32), np.zeros(len(q), np.float32)
    for k in range(8):
        c = base + np.array([k & 1, k >> 1 & 1, k >> 2], np.int32)
        key = perm[(perm[(perm[c[:, 0] & 4095] + c[:, 1]) & 4095] + c[:, 2]) & 4095]
        r = [table[(key + 977 * j) & 4095] for j in range(5)]
        d = q - c - .5 - .28 * np.stack(r[:3], 1)
        radius = np.where(r[3] < share * 2 - 1, .22 + .24 * np.abs(r[4]), 0)
        h = np.sqrt(np.maximum(radius ** 2 - (d * d).sum(1), 0))
        tone = np.where(h > best, r[4], tone)
        best = np.maximum(best, h)
    return best, tone


smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
mix = lambda a, b, t: a + (b - a) * t[..., None]
rgb = lambda *c: np.array(c, np.float32)

# ---------------------------------------------------------------- the shape
FACES = [(rgb(*r), rgb(*u), rgb(*f)) for r, u, f in (
    ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((0, -1, 0), (0, 0, 1), (-1, 0, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    ((1, 0, 0), (0, 0, 1), (0, -1, 0)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((0, 1, 0), (1, 0, 0), (0, 0, -1)))]
BLOCK = 128
GUTTER = 8                                       # texture pixels past each cube face edge, so mipmaps don't bleed
MINE = unit(rgb(.10, -1, .16))                   # direction the mined-out rock's tunnel opens
MINE_R, MINE_D, STEPS = .50, .32, 5              # open pit: radius, depth and terraces, relative to the body
BACK_R, BACK_D, BACK_STEPS = .26, .09, 2         # the smaller pit at the tunnel's far end


class Rock:
    def __init__(self, name, spec):
        self.name, self.spec, self.scale, self.shift = name, spec, 1.0, rgb(0, 0, 0)
        r = np.random.default_rng(spec["seed"])
        count, self.sharp = spec["planes"]
        self.normals = unit(r.normal(size=(count, 3))).astype(np.float32)
        self.depths = r.uniform(.62, .98, count).astype(np.float32)
        sizes = np.sort(spec.get("pox", .030) * r.uniform(size=spec["craters"]) ** -.74)[::-1].clip(.012, .30)
        if "big_crater" in spec and len(sizes):
            sizes[0] = spec["big_crater"]
        dirs = unit(r.normal(size=(len(sizes), 3))).astype(np.float32)
        if len(sizes):
            dirs[0] = unit(rgb(-.25, -.9, .42))
        if spec.get("mined"):                    # none where the pit was dug
            keep = np.abs(dirs @ MINE) < .62
            dirs, sizes = dirs[keep], sizes[keep].clip(0, .16)
        self.craters = [(self.base(d[None])[0], float(s), float(a), float(w)) for d, s, a, w in zip(dirs, sizes, r.uniform(.12, .42, len(sizes)), r.uniform(size=len(sizes)))]
        probe = self.points(unit(r.normal(size=(20000, 3))).astype(np.float32), 9)[0]
        low, high = probe.min(0), probe.max(0)
        self.shift, self.scale = -(low + high) / 2, spec["size"] / float((high - low).max())

    def base(self, d):
        """The smooth body, about 1 in radius."""
        s = self.spec
        if s.get("binary"):                      # two touching lobes: one flattened, one round
            x = d[:, 0]
            t = np.arccos(np.clip(x, -1, 1)) / math.pi
            # radius along the axis: large lobe to t=.56, neck, then the small lobe
            a, b = np.clip(t / .56, 0, 1), np.clip((t - .56) / .44, 0, 1)
            big, small = (np.maximum(np.sin(math.pi * c), 0) ** .72 for c in (a, b))
            r = np.maximum((big ** 3 + (.70 * small) ** 3) ** (1 / 3), .24 * smooth(.40, .52, t) * (1 - smooth(.62, .74, t)))
            along = np.where(t < .56, .82 * np.cos(math.pi * a), -.82 - .64 * (1 - np.cos(math.pi * b)) + .06)
            along = np.where(t < .56, np.maximum(along, -.80), np.minimum(along, -.76))
            side = unit(np.stack([np.zeros_like(x), d[:, 1], d[:, 2]], 1))
            flat = 1 - .30 * smooth(.62, .5, t)
            return np.stack([along * 1.02, side[:, 1] * r * .98, side[:, 2] * r * flat + .10 * smooth(.5, .7, t)], 1).astype(np.float32)
        if len(self.normals):
            cut = np.maximum(d @ self.normals.T / self.depths, 0)
            r = ((cut ** self.sharp).sum(1) + 1) ** (-1 / self.sharp)
        else:
            r = np.ones(len(d), np.float32)
        if "top" in s:                           # spinning-top shape: a ridge around the equator
            r = r * (1 - s["top"] * np.abs(d[:, 2]) ** .8 + .05 * np.exp(-(d[:, 2] / .13) ** 2))
        p = d * r[:, None] * rgb(*s["axes"])
        if "bend" in s:
            p[:, 2] += s["bend"] * (p[:, 0] ** 2 - .3)
        return p

    def points(self, d, cut):
        """Surface points for directions d, and what the coloring needs to know about each."""
        s, seed = self.spec, self.spec["seed"] * 100
        p = self.base(d)
        t1 = unit(np.cross(d, np.where(np.abs(d[:, 2:]) < .8, rgb(0, 0, 1), rgb(1, 0, 0))))
        t2 = np.cross(d, t1)
        out = unit(np.cross(self.base(unit(d + .02 * t1)) - p, self.base(unit(d + .02 * t2)) - p))
        warp = 1.0 * FIELD.run("vector", p * 1.7, seed + 80, 2, .5)
        q, near = p + (.18 if s["size"] < 200 else .07) * warp, p + .035 * warp      # strong bending would comb fine detail into wood grain
        body = s["lumps"] * fbm(q, seed + 1, 1.5, 3, cut)
        fresh = np.zeros(len(p), np.float32)

        def strike(part):
            """All craters that touch one neighborhood."""
            P, W, B, F = p[part], warp[part], body[part], fresh[part]
            mid = P.mean(0)
            wide = np.linalg.norm(P - mid, axis=1).max()
            for c, size, deep, worn in self.craters:         # worn: 0 fresh and sharp, 1 old and soft
                if np.linalg.norm(c - mid) > 2.2 * size + wide or 2.5 / size > cut * 2:
                    continue
                x = np.linalg.norm(P - c + .10 * size * W, axis=1) / size
                deep, inside = deep * (1 - .55 * worn), 1 - smooth(.80, 1.08, x)
                bowl = -deep * np.maximum(1 - x * x, 0) ** .9 * size
                rim = (.24 - .12 * worn) * deep * size * np.exp(-((x - 1.03) / np.where(x < 1.03, .13 + .16 * worn, .32 + .12 * worn)) ** 2)
                B = B * (1 - .35 * inside) + bowl + rim
                F = np.maximum(F * (1 - inside), np.exp(-((x - .95) / .45) ** 2) * smooth(.22, .42, rgb(deep)))
            body[part], fresh[part] = B, F

        in_blocks(strike, len(p), len(p) > BLOCK ** 2)
        grit = s["rough"] * fbm(near, seed + 20, 5.5, 8, cut, .54)
        if s["ridge"]:
            grit = grit + s["ridge"] * .5 * (fbm(near * rgb(1, 1, 1.4), seed + 40, 2.6, 6, cut, .5, True) - .5)
        deep = np.zeros(len(p), np.float32)      # cracks, pits and cuts: 0 none, 1 deepest
        thumb = np.zeros(len(p), np.float32)
        if "dimples" in s:                       # hollows melted into the metal, fading out in places
            worn = smooth(-.55, .05, noise(p * 1.5, seed + 66))
            thumb = s["dimples"] * 2.0 * (thumbs(p, seed + 60, 3.0 if s["size"] < 50 else 6, cut) - .75) * (.25 + .75 * worn)
        if "cleft" in s:                         # one deep split across the body
            x = np.abs(p @ unit(rgb(1, .25, -.35)) - .16 + .22 * warp[:, 0])
            gash = np.exp(-(x / .085) ** 2)
            body = body - s["cleft"] * gash
            deep = np.maximum(deep, gash)
        if "pits" in s:                          # flat-floored hollows where ice boiled away
            n = fbm(q, seed + 70, 3.1, 3, cut)
            hole = smooth(.16, .30, n)
            grit = grit * (1 - .7 * hole) - s["pits"] * 1.5 * hole
            deep = np.maximum(deep, hole)
        crack = np.zeros(len(p), np.float32)
        if s["kind"] == "ice" and cut > 25:
            for k, f in enumerate((1.9, 4.3)):
                n = np.abs(noise(q * f + 5, seed + 90 + k) + .35 * noise(q * f * 3, seed + 95 + k))
                crack = np.maximum(crack, np.exp(-(n / (.020 + .02 * k)) ** 2) * (1 - .4 * k))
            grit = grit - .016 * crack
        tone = np.zeros(len(p), np.float32)
        for k, (f, share) in enumerate(s["boulders"]):
            patch = smooth(-.35, .25, noise(q * 2.2, seed + 120 + k)) if f > 8 else 1
            h, t = stones(p, seed + 130 + 10 * k, f, share, cut)
            grit = grit + h * patch * .95
            tone = np.where(h * patch * f > .05, t, tone)
        cutaway = np.zeros(len(p), np.float32)
        if s.get("mined"):
            r = np.linalg.norm(p + self.shift - ((p + self.shift) @ MINE)[:, None] * MINE, axis=1) + .05 * warp[:, 1]
            for sign, R in ((1, MINE_R), (-1, BACK_R)):          # pale dust thrown out around both pits
                cutaway = np.maximum(cutaway, .8 * ((p @ MINE) * sign > 0) * smooth(1.55, 1.05, r / R))
            # rows of drill cuts on the flanks: straight grooves no crater would leave
            if cut > 14:
                x = p @ unit(np.cross(MINE, rgb(0, 0, 1)))
                strip = smooth(.10, .16, noise(q * 1.6 + 3, seed + 150)) * (np.abs(d @ MINE) < .60)
                groove = strip * smooth(.55, .85, np.sin(x * 62)) * smooth(-.2, .1, d[:, 2])
                body = body - .013 * groove
                cutaway = np.maximum(cutaway, .7 * groove)
        surface = p + out * (body + grit + thumb)[:, None]
        info = dict(grit=grit, fresh=fresh, deep=deep, crack=crack, tone=tone, cut=cutaway,
                    patch=fbm(q, seed + 200, 1.6, 4, cut), fine=fbm(near, seed + 210, 11, 6, cut, .62))
        return ((surface + self.shift) * self.scale).astype(np.float32), info

    def grid(self, face, u, v, cut):
        """points() over a rectangle of one cube face. Points go in block by block, so neighbors stay together."""
        right, up, front = FACES[face]
        y, x = np.meshgrid(np.tan(v * math.pi / 4), np.tan(u * math.pi / 4), indexing="ij")
        order = np.arange(y.size).reshape(y.shape)
        if y.size > BLOCK ** 2:                  # textures only, whose sides are multiples of BLOCK
            order = order.reshape(len(v) // BLOCK, BLOCK, len(u) // BLOCK, BLOCK).transpose(0, 2, 1, 3)
        order = order.ravel()
        d = unit(x.ravel()[order, None] * right + y.ravel()[order, None] * up + front).astype(np.float32)
        p, more = self.points(d, cut)
        pts, info = np.zeros((y.size, 3), np.float32), {}
        pts[order] = p
        for k, a in more.items():
            info[k] = np.zeros(y.size, np.float32)
            info[k][order] = a
            info[k] = info[k].reshape(y.shape)
        return pts.reshape(*y.shape, 3), info


# ---------------------------------------------------------------- meshes
def make_mesh(rock, name, n, tile):
    """A cube sphere with one square of texture per cube face, laid out 3 by 2."""
    s = np.linspace(-1, 1, n + 1).astype(np.float32)
    verts, index, faces, uvs = [], {}, [], []
    inner = (tile - 2 * GUTTER) / tile
    cut = n / 3.4                                # cells per half face, so features need a few cells to appear
    for f in range(6):
        p, _ = rock.grid(f, s, s, cut)
        right, up, front = FACES[f]
        ids = np.zeros((n + 1, n + 1), int)
        for j in range(n + 1):
            for i in range(n + 1):
                d = math.tan(s[i] * math.pi / 4) * right + math.tan(s[j] * math.pi / 4) * up + front
                key = tuple(np.round(d / np.abs(d).max(), 3) + 0.0)
                if key not in index:
                    index[key] = len(verts)
                    verts.append(p[j, i].tolist())
                ids[j, i] = index[key]
        a = (s + 1) / 2 * inner + GUTTER / tile
        U, V = (f % 3 + a) / 3, (f // 3 + a) / 2
        for j in range(n):
            for i in range(n):
                quad = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                P = [Vector(verts[ids[c]]) for c in quad]
                tris = ((0, 1, 2), (0, 2, 3)) if (P[0] - P[2]).length < (P[1] - P[3]).length else ((0, 1, 3), (1, 2, 3))
                for t in tris:
                    faces.append([int(ids[quad[k]]) for k in t])
                    uvs += [(U[quad[k][1]], V[quad[k][0]]) for k in t]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.update()
    normals = np.zeros(len(verts) * 3, np.float32)
    me.vertices.foreach_get("normal", normals)
    return me, (index, np.array(verts, np.float32), normals.reshape(-1, 3))


def spread(grid, x):
    """Bilinear lookup of an (n+1, n+1, 3) grid at coordinates x along both axes, running past the edges."""
    n = len(grid) - 1
    i = np.clip(np.floor(x).astype(int), 0, n - 1)
    f = (x - i)[:, None].astype(np.float32)
    rows = grid[i] * (1 - f[..., None]) + grid[i + 1] * f[..., None]
    return rows[:, i] * (1 - f[None]) + rows[:, i + 1] * f[None]


def paint(kind, info, size, tint):
    """Base color, roughness, metalness and shade for a type of rock."""
    grit, fine, patch = info["grit"], info["fine"], info["patch"]
    low = np.clip(.5 - grit / (np.abs(grit).std() * 5 + 1e-6), 0, 1)       # 1 in hollows, 0 on crests
    speck = np.clip(fine * .5 + .5, 0, 1)
    metal = np.zeros_like(fine)
    if kind == "rock":
        c = mix(rgb(.165, .135, .108), rgb(.300, .245, .190), np.clip(.5 + .55 * patch + .25 * fine, 0, 1))
        c = mix(c, rgb(.235, .150, .095), .55 * smooth(.15, .7, patch - .3 * fine))
        c = mix(c, rgb(.40, .355, .30), .55 * info["fresh"] + .25 * smooth(.3, .0, low))
        c = mix(c, rgb(.33, .315, .30), .75 * info["cut"])
        rough = .90 - .10 * speck
    elif kind == "metal":
        bare = smooth(.74, .26, low + .16 * fine + .22 * patch) * (1 - .6 * info["deep"])
        bare = np.maximum(bare, .8 * info["fresh"])
        c = mix(rgb(.150, .118, .095), rgb(.265, .175, .110), np.clip(.4 + .8 * patch, 0, 1))
        c = mix(c, mix(rgb(.37, .345, .325), rgb(.50, .45, .39), speck), bare)
        metal, rough = .55 + .45 * bare, .68 - .22 * bare + .12 * (speck - .5)        # the brown crust is thin: iron still shines through
    elif kind == "ice":
        dirt = smooth(.10, .75, patch + .35 * fine + .55 * (low - .5) * 2 - (.35 if size < 50 else 0.0))
        c = mix(rgb(.52, .66, .76), rgb(.80, .86, .89), np.clip(.55 + .5 * fine + .4 * (.5 - low), 0, 1))
        c = mix(c, rgb(.20, .165, .135), .92 * dirt)
        c = mix(c, rgb(.62, .74, .82), .65 * info["deep"] * (1 - .6 * dirt))
        c = mix(c, rgb(.10, .36, .55), .85 * info["crack"] * (1 - .5 * dirt))
        rough = .34 + .5 * dirt + .14 * speck
    else:
        c = mix(rgb(.030, .029, .031), rgb(.062, .058, .057), np.clip(.5 + .5 * patch + .35 * fine, 0, 1))
        c = mix(c, rgb(.095, .092, .094), .7 * smooth(.35, .95, info["tone"]))
        c = mix(c, rgb(.080, .062, .050), .5 * smooth(.2, .8, -patch))
        c = mix(c, rgb(.085, .083, .085), .7 * info["fresh"])
        rough = .95 - .12 * speck
    shade = np.clip(1.12 - .75 * smooth(.45, 1.0, low), 0, 1)
    return c * rgb(*tint) * (.62 + .38 * shade)[..., None], np.clip(rough, .2, 1), metal, shade


to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)


def save_image(name, px, data):
    h, w = px.shape[:2]
    out = np.ones((h, w, 4), np.float32)
    out[..., :3] = px
    img = bpy.data.images.new(name, w, h)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.pixels.foreach_set(out.ravel())
    path = os.path.join(bpy.app.tempdir, name + ".jpg")
    img.filepath_raw, img.file_format = path, "JPEG"
    img.save(quality=95)
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)             # glTF then carries this exact JPEG
    img.name = name
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.pack()
    return img


def bake(rock, tile, n, low):
    index, verts, normals = low
    s = ((np.arange(tile) + .5 - GUTTER) / (tile - 2 * GUTTER) * 2 - 1).astype(np.float32)
    sheets = [np.zeros((tile * 2, tile * 3, 3), np.float32) for _ in range(3)]
    grid_s = np.linspace(-1, 1, n + 1)
    for f in range(6):
        p, info = rock.grid(f, s, s, 1e9)
        du, dv = np.gradient(p, axis=1), np.gradient(p, axis=0)
        fine = unit(np.cross(du, dv))
        right, up, front = FACES[f]
        P, N = np.zeros((n + 1, n + 1, 3), np.float32), np.zeros((n + 1, n + 1, 3), np.float32)
        for j in range(n + 1):
            for i in range(n + 1):
                d = math.tan(grid_s[i] * math.pi / 4) * right + math.tan(grid_s[j] * math.pi / 4) * up + front
                k = index[tuple(np.round((d / np.abs(d).max()).astype(np.float32), 3) + 0.0)]
                P[j, i], N[j, i] = verts[k], normals[k]
        T = np.gradient(P, axis=1)
        T = unit(T - (T * N).sum(-1, keepdims=True) * N)
        x = (s + 1) / 2 * n
        nn, tt = unit(spread(N, x)), spread(T, x)
        tt = unit(tt - (tt * nn).sum(-1, keepdims=True) * nn)
        bb = np.cross(nn, tt)
        t = np.stack([(fine * tt).sum(-1), (fine * bb).sum(-1), np.maximum((fine * nn).sum(-1), .15)], -1)
        c, rough, metal, shade = paint(rock.spec["kind"], info, rock.spec["size"], rock.spec.get("tint", (1, 1, 1)))
        at = np.s_[f // 3 * tile:(f // 3 + 1) * tile, f % 3 * tile:(f % 3 + 1) * tile]
        sheets[0][at], sheets[1][at] = to_srgb(c), unit(t) * .5 + .5
        sheets[2][at] = np.stack([shade, rough, metal], -1)
    return [save_image(f"{rock.name}_{k}", px, k != "color") for k, px in zip(("color", "normal", "orm"), sheets)]


def occlusion_group():
    """The node group name the glTF exporter looks for to write an occlusion map."""
    g = bpy.data.node_groups.get("glTF Material Output")
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def textured(name, color, normal, orm):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = [nt.nodes.new("ShaderNodeTexImage") for _ in range(3)]
    for node, img in zip(t, (color, normal, orm)):
        node.image = img
    nt.links.new(t[0].outputs["Color"], b.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t[1].outputs["Color"], n.inputs["Color"])
    nt.links.new(n.outputs["Normal"], b.inputs["Normal"])
    split, ao = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeGroup")
    ao.node_tree = occlusion_group()
    nt.links.new(t[2].outputs["Color"], split.inputs["Color"])
    nt.links.new(split.outputs["Red"], ao.inputs["Occlusion"])
    nt.links.new(split.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(split.outputs["Blue"], b.inputs["Metallic"])
    return m


def plain(name, color, metallic, rough, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    return m


def link(name, me, parent=None):
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent
    return ob


def hull(name, points, parent, most=48):
    """A convex shape through the outermost points in evenly spread directions."""
    pts = np.array(points, np.float32)
    if len(pts) > most:
        k = np.arange(most) + .5
        z, a = 1 - 2 * k / most, k * math.pi * (1 + 5 ** .5)
        dirs = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
        pts = pts[np.unique(((pts - pts.mean(0)) @ dirs.T).argmax(0))]
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p.tolist())
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    loose = {g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(loose), context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(name, me, parent)


# ---------------------------------------------------------------- the abandoned mine
TUNNEL = 15.0                                    # bore radius in meters, wide enough to fly a small craft through


def flow(h, w, scale, seed):
    """Seamless 2D noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.0, 0)
    n = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, 2 * np.pi, (h, w)))).real
    return ((n - n.mean()) / n.std()).astype(np.float32)


def bore_material():
    """Tiling rock scored by the boring machine's cutters."""
    w = 1024
    y = np.arange(w)[:, None] / w
    a, b = flow(w, w, 6, 1), flow(w, w, 40, 2)
    h = .7 * a + .5 * b + .9 * np.sin(2 * math.pi * 16 * y + .4 * a)
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)), (np.roll(h, -1, 0) - np.roll(h, 1, 0))
    n = unit(np.stack([-gx * 3, -gy * 3, np.ones_like(h)], -1))
    low = np.clip(.5 - h * .3, 0, 1)
    c = mix(rgb(.21, .19, .17), rgb(.085, .074, .066), low) * (1 + .12 * b)[..., None]
    c = mix(c, rgb(.46, .36, .22), .55 * smooth(1.7, 2.6, flow(w, w, 9, 5)))       # what is left of the ore vein
    return textured("Bored rock", save_image("mined_out_bore_color", to_srgb(np.clip(c, 0, 1)), False), save_image("mined_out_bore_normal", n * .5 + .5, True),
                    save_image("mined_out_bore_orm", np.stack([1 - .5 * low, .92 - .1 * low, 0 * h], -1), True))


def axis_frame():
    z = Vector(MINE)
    x = z.cross(Vector((0, 0, 1))).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_4x4()     # local Z runs out of the pit


def pit_material():
    """Tiling blasted rock: pale, chipped, with cracks and old dust. One tile covers PIT_TILE meters."""
    w = 1024
    a, b, c_ = flow(w, w, 5, 21), flow(w, w, 26, 22), flow(w, w, 90, 23)
    crack = np.exp(-(flow(w, w, 7, 24) / .035) ** 2) * smooth(-.3, .8, flow(w, w, 5, 25))
    chip = 1.3 * np.abs(flow(w, w, 6, 26)) + .5 * np.abs(flow(w, w, 17, 27))              # flat faces meeting in creases
    h = 1.4 * a + 2.6 * chip + .30 * b + .07 * c_ - 1.6 * crack
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)), (np.roll(h, -1, 0) - np.roll(h, 1, 0))
    n = unit(np.stack([-gx * 2.4, -gy * 2.4, np.ones_like(h)], -1))
    low = np.clip(.62 - .28 * chip + .8 * crack, 0, 1)
    c = mix(rgb(.350, .305, .255), rgb(.185, .150, .120), low) * (1 + .06 * b + .13 * a)[..., None]
    c = mix(c, rgb(.255, .165, .100), .6 * smooth(.2, 1.6, flow(w, w, 3, 28)))
    c = mix(c, rgb(.42, .39, .35), .5 * smooth(.6, 1.7, flow(w, w, 4, 29)))        # dust left on the flats
    return textured("Blasted rock", save_image("mined_out_pit_color", to_srgb(np.clip(c, 0, 1)), False), save_image("mined_out_pit_normal", n * .5 + .5, True),
                    save_image("mined_out_pit_orm", np.stack([1 - .45 * low, .93 - .08 * low, 0 * h], -1), True))


PIT_TILE = 38.0


def pit(level, R, D, steps, sides, fine, seed):
    """The shape blasted out of the rock, as a solid to subtract: benches going down, open at the top. Its own UVs."""
    rnd = np.random.default_rng(seed)
    turn = np.arange(sides) * 2 * math.pi / sides

    def wobble(strength, top):
        """An uneven outline: a few broad bulges and some smaller bites."""
        return sum(strength / k ** .8 * math.cos(rnd.uniform(0, 6)) * np.cos(k * turn + rnd.uniform(0, 6)) for k in range(1, top)) if top else 0

    high = D / steps
    shared = wobble(.05, 6)
    rows = []                                    # (radius per side, height per side, "wall" or "floor" for the strip that leads here)
    for k in range(steps - 1, -1, -1):           # from the deepest bench up
        r_out = R * (1 - k / (steps + .6)) * (1 + shared + wobble(.022, 14 if fine else 7))
        r_in = R * (1 - (k + 1) / (steps + .6)) * (1 + shared) if k < steps - 1 else np.full(sides, TUNNEL * .5)
        z = level - (k + 1) * high
        if k < steps - 1:
            r_in = rows[-1][0] + .55             # the lip below, a little broken off
        rough = (lambda a: rnd.uniform(-a, a, sides)) if fine else (lambda a: 0)
        rows.append((r_in, z + rough(.15), "wall"))
        for t in ((.35, .7) if fine else ()):
            rows.append((r_in + (r_out - r_in) * t, z + rough(.35), "floor"))
        rows.append((r_out - .08 * high, z + rough(.15) + .25, "floor"))
        up = high if k else R * .75
        lean = .22 * high if k else R * .30
        for t in ((.3, .62, .94) if fine else (.94,)):
            rows.append((r_out + lean * t + rough(.30), z + up * t * np.ones(sides), "wall"))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    ring = [[bm.verts.new((r_ * math.cos(a), r_ * math.sin(a), h)) for r_, h, a in zip(r, z * np.ones(sides), turn)] for r, z, _ in rows]
    v = 0.0
    for j in range(1, len(rows)):
        wall = rows[j][2] == "wall"
        mean = float(np.mean(rows[j][0]))
        around = max(1, round(2 * math.pi * mean / PIT_TILE))
        rise = math.hypot(mean - float(np.mean(rows[j - 1][0])), float(np.mean(rows[j][1] - rows[j - 1][1]))) / PIT_TILE
        for i in range(sides):
            n = (i + 1) % sides
            f = bm.faces.new((ring[j - 1][i], ring[j - 1][n], ring[j][n], ring[j][i]))
            f.smooth = True
            for loop, (a, b) in zip(f.loops, ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))):
                loop[uv].uv = (a / sides * around, v + b * rise) if wall else (loop.vert.co.x / PIT_TILE, loop.vert.co.y / PIT_TILE)
        v += rise if wall else 0
    for f in (bm.faces.new(ring[0][::-1]), bm.faces.new(ring[-1])):
        for loop in f.loops:
            loop[uv].uv = (loop.vert.co.x / PIT_TILE, loop.vert.co.y / PIT_TILE)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    return me


def tube(half, rings, sides):
    """The tunnel as a solid to subtract, with its own UVs."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rnd = np.random.default_rng(4)
    rows = []
    for k in range(rings + 1):
        z = -half + 2 * half * k / rings
        r = TUNNEL * (1 + rnd.uniform(-.015, .015, sides))
        rows.append([bm.verts.new((r[i] * math.cos(2 * math.pi * i / sides), r[i] * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)])
    for k in range(rings):
        for i in range(sides):
            f = bm.faces.new((rows[k][i], rows[k][(i + 1) % sides], rows[k + 1][(i + 1) % sides], rows[k + 1][i]))
            f.smooth = True
            for loop, (a, b) in zip(f.loops, ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))):
                loop[uv].uv = (a / sides * 4, b / rings * 2 * half / 24)
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    return me


def carve(me, cutter_me, mat, turn):
    """Subtracts a solid. The cut faces keep the solid's material and UVs."""
    cutter_me.materials.append(mat)
    cutter = link("cutter", cutter_me)
    cutter.matrix_world = turn
    ob = link("cutting", me)
    if mat.name not in me.materials:
        me.materials.append(mat)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.object, mod.operation, mod.solver, mod.material_mode = cutter, "DIFFERENCE", "EXACT", "TRANSFER"
    bpy.context.view_layer.update()
    done = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (ob, cutter):
        bpy.data.objects.remove(o)
    return done


def dig(me, rock, k, mats):
    """Both pits, then the tunnel between them, at level of detail k."""
    F, unit_ = axis_frame(), rock.scale
    ground = lambda sign: float((rock.base(MINE[None] * sign)[0] + rock.shift) @ MINE) * sign * unit_
    sides, fine = (96, 40, 16)[k], k == 0
    me = carve(me, pit(ground(1) - .15 * unit_, MINE_R * unit_, MINE_D * unit_, STEPS, sides, fine, 71), mats[0], F)
    me = carve(me, pit(ground(-1) - .05 * unit_, BACK_R * unit_, BACK_D * unit_, BACK_STEPS, sides, fine, 72), mats[0], F @ Matrix.Rotation(math.pi, 4, "X"))
    me = carve(me, tube(rock.spec["size"] * .75, (40, 16, 8)[k], (40, 24, 12)[k]), mats[1], F)
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:                           # benches keep their edges; the weathered skin stays smooth
        same = len({f.material_index for f in e.link_faces}) == 1
        e.smooth = same and (e.link_faces[0].material_index == 0 or e.calc_face_angle(0) < .60)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return me


class Kit:
    """Collects simple parts into one mesh, with UVs in meters."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def add(self, verts, mat):
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mat
            n = f.normal
            a = max(range(3), key=lambda k: abs(n[k]))
            for loop in f.loops:
                c = loop.vert.co
                loop[self.uv].uv = (c[(a + 1) % 3] * .2, c[(a + 2) % 3] * .2)

    def box(self, m, size, mat):
        r = bmesh.ops.create_cube(self.bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
        self.bm.normal_update()
        self.add(r["verts"], mat)

    def rod(self, a, b, r, mat, seg=8, r2=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=m)
        self.bm.normal_update()
        self.add(v["verts"], mat)

    def ring(self, m, r0, r1, h, mat, seg=40):
        """A flat-sided hoop."""
        rows = [[self.bm.verts.new(m @ Vector((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z))) for i in range(seg)]
                for r, z in ((r1, 0), (r1, h), (r0, h), (r0, 0))]
        for a, b in zip(rows, rows[1:] + rows[:1]):
            for i in range(seg):
                self.bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
        self.bm.normal_update()
        self.add([v for r in rows for v in r], mat)

    def truss(self, a, b, w, mat, up=(0, 0, 1), bays=None):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector(up)).normalized() * w / 2
        t = s.cross(d).normalized() * w / 2
        bays = bays or max(2, round((b - a).length / w))
        corner = [s + t, s - t, -s - t, -s + t]
        for c in corner:
            self.rod(a + c, b + c, w * .06, mat, 6)
        for k in range(bays + 1):
            p, q = a.lerp(b, k / bays), a.lerp(b, min(1, (k + 1) / bays))
            for i in range(4):
                self.rod(p + corner[i], p + corner[(i + 1) % 4], w * .035, mat, 5)
                if k < bays:
                    self.rod(p + corner[i], q + corner[(i + 1) % 4], w * .03, mat, 5)

    def finish(self, name, mats, parent):
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=.65)
        for m in mats:
            me.materials.append(m)
        me.update()
        return link(name, me, parent)


def mine_gear(rock_mesh, root):
    """What the miners left: tunnel lining, a conveyor, drill rigs, an ore bin and a dead crew cabin."""
    tree = BVHTree.FromPolygons([v.co for v in rock_mesh.vertices], [tuple(p.vertices) for p in rock_mesh.polygons])
    F = axis_frame()
    mats = [plain("Mine steel", (.23, .225, .22), .85, .55), plain("Faded ochre", (.42, .25, .07), .25, .65), plain("Rubber black", (.03, .03, .032), .0, .8),
            plain("Dead lamp", (.42, .43, .42), .1, .25), plain("Cabin paint", (.50, .49, .46), .25, .6), plain("Tunnel lamp", (1, .74, .42), 0, .4, 14)]
    STEEL, OCHRE, BLACK, LAMP, CABIN, LIT = range(6)
    k, solid, lamps = Kit(), [], []

    def block(m, size):
        """A collision box."""
        solid.append([m @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])

    def beam(a, b, w):
        d = b - a
        block(Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), (w * 1.25, w * 1.25, d.length))


    def ground(x, y, sign=1):
        """Surface height along the tunnel axis under local (x, y), and the frame standing on it."""
        o = F @ Vector((x, y, sign * 400))
        hit = tree.ray_cast(o, F.to_3x3() @ Vector((0, 0, -sign)))
        return hit[0], hit[1]

    lips = []
    for sign in (1, -1):                         # collars around both mouths, sunk well below the lowest ground
        zs = [(F.inverted() @ ground(math.cos(a) * (TUNNEL + 1.5), math.sin(a) * (TUNNEL + 1.5), sign)[0]).z for a in np.linspace(0, 6.1, 16)]
        lo, hi = min(zs), max(zs)
        base, top = (lo - 5, hi + 1.6) if sign > 0 else (hi + 5, lo - 1.6)
        lips.append(top)
        m = F @ Matrix.Translation((0, 0, min(base, top)))
        k.ring(m, TUNNEL - .9, TUNNEL + 1.4, abs(top - base), STEEL)
        m = F @ Matrix.Translation((0, 0, top - (.5 if sign > 0 else .3)))
        k.ring(m, TUNNEL - 1.1, TUNNEL + 2.6, .8, OCHRE)
        for i in range(20):
            a = 2 * math.pi * i / 20
            q = F @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((TUNNEL + 1.9, 0, top + sign * .5))
            k.box(q, (.9, .9, .5), BLACK if i % 2 else LAMP)
    top, bottom = lips
    span = top - bottom
    count = int(span / 24)
    for i in range(1, count):                    # ribs hold the bore open. One has worked loose.
        z = bottom + span * i / count
        tilt = Matrix.Rotation(.12 if i == 3 else 0, 4, "X")
        k.ring(F @ Matrix.Translation((0, 0, z)) @ tilt, TUNNEL - .75, TUNNEL + .35, .7, STEEL, 32)
        for a in (.6, 2.5):
            k.box(F @ Matrix.Translation((0, 0, z)) @ tilt @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((TUNNEL - 1.1, 0, .3)), (.5, 1.6, .5), LIT)
        lamps.append((z + .3, .6 if i % 2 else 2.5))
    side = lambda z, x=0.0, y=0.0: F @ Vector((x, -(TUNNEL - 2.0) + y, z))
    k.truss(side(bottom + 4), side(top + 2), 1.7, STEEL, up=F.to_3x3() @ Vector((1, 0, 0)), bays=int(span / 3.4))
    for a, b in ((bottom + 4, top - span * .42), (top - span * .33, top + 2)):       # the belt is broken in the middle
        q = F @ Matrix.Translation((0, -(TUNNEL - 3.0), (a + b) / 2))
        k.box(q, (2.1, .12, b - a), BLACK)
    # headframe: two legs on the terraces and a boom that lifted ore over the pit
    feet, legs = [], []
    for x, y in ((-34, 12), (34, 12)):
        p, _ = ground(x, y)
        q = F @ Vector((x * .30, 6, (F.inverted() @ p).z + 40))
        k.truss(p - (q - p).normalized() * 3, q, 2.4, OCHRE, up=F.to_3x3() @ Vector((0, 1, 0)))
        k.box(Matrix.Translation(p) @ F.to_3x3().to_4x4(), (6, 6, 2.4), STEEL)
        feet.append(q)
        legs.append(p)
    for p, q in zip(legs, feet):
        beam(p, q, 2.4)
    beam(feet[0] - (feet[1] - feet[0]) * .12, feet[1] + (feet[1] - feet[0]) * .12, 3)
    k.truss(feet[0] - (feet[1] - feet[0]) * .12, feet[1] + (feet[1] - feet[0]) * .12, 3, OCHRE, up=F.to_3x3() @ Vector((0, 0, 1)))
    mid = (feet[0] + feet[1]) / 2
    k.box(Matrix.Translation(mid - F.to_3x3() @ Vector((0, 0, 2.6))) @ F.to_3x3().to_4x4(), (4, 3, 2.6), STEEL)
    beam(mid - F.to_3x3() @ Vector((.9, 0, 0)), mid - F.to_3x3() @ Vector((.9, 0, 28)), 2.2)       # the hoist and its hook
    k.rod(mid - F.to_3x3() @ Vector((0, 0, 3)), mid - F.to_3x3() @ Vector((1.5, 0, 24)), .16, BLACK, 6)
    k.rod(mid - F.to_3x3() @ Vector((1.5, 0, 24)), mid - F.to_3x3() @ Vector((1.8, 0, 28)), .9, STEEL, 8, .3)

    def stand(x, y, sign=1, turn=0.0):
        p, n = ground(x, y, sign)
        if n.dot(F.to_3x3() @ Vector((0, 0, sign))) < 0:
            n = -n
        return Matrix.Translation(p) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(turn, 4, "Z")

    for x, y, turn, lean in ((-22, -33, .4, 0), (44, -26, 2.0, .20), (-52, 30, 1.1, 0)):    # drill rigs
        m = stand(x, y, 1, turn) @ Matrix.Rotation(lean, 4, "X")
        for a in range(3):
            q = Matrix.Rotation(2 * math.pi * a / 3, 4, "Z")
            k.rod(m @ q @ Vector((0, 0, 4.2)), m @ q @ Vector((5, 0, -1)), .28, OCHRE)
            k.box(m @ q @ Matrix.Translation((5, 0, 0)), (1.8, 1.8, .7), STEEL)
        k.box(m @ Matrix.Translation((0, 0, 4.6)), (3.4, 3.4, 2.6), OCHRE)
        block(m @ Matrix.Translation((0, 0, 3)), (6.5, 6.5, 6))
        block(m @ Matrix.Translation((0, 0, 12.5)), (1.9, 1.9, 13))
        k.truss(m @ Vector((0, 0, 5)), m @ Vector((0, 0, 19)), 1.5, STEEL, up=(.3, .9, .1))
        k.rod(m @ Vector((0, 0, -3)), m @ Vector((0, 0, 17)), .32, STEEL)
        k.rod(m @ Vector((0, 0, 15)), m @ Vector((0, 0, 17.6)), .9, BLACK)
    m = stand(60, 22, 1, .5)                     # crew cabin, dark
    k.rod(m @ Vector((-7, 0, 3.6)), m @ Vector((7, 0, 3.6)), 2.8, CABIN, 20)
    block(m @ Matrix.Translation((0, 0, 3.2)), (17, 5.6, 6.4))
    for s in (-1, 1):
        k.rod(m @ Vector((s * 7, 0, 3.6)), m @ Vector((s * 8.4, 0, 3.6)), 2.8, CABIN, 20, 1.5)
        k.box(m @ Matrix.Translation((s * 4.5, 0, .3)), (1.0, 6, 2.2), STEEL)
        k.rod(m @ Vector((s * 5.6, 0, 3.6)), m @ Vector((s * 5.95, 0, 3.6)), 2.95, OCHRE, 20)
    for i in range(3):
        k.box(m @ Matrix.Translation((-3 + i * 3, -2.72, 4.4)), (.9, .3, .5), LAMP)
    k.box(m @ Matrix.Translation((8.6, 0, 3.4)), (.5, 1.3, 2.1), STEEL)
    k.rod(m @ Vector((-3, 0, 6)), m @ Vector((-3.6, .6, 14)), .10, STEEL, 6)
    for x, y, turn in ((-62, -8, .3), (-58, -20, .9)):   # ore bins, one tipped
        m = stand(x, y, 1, turn) @ Matrix.Rotation(.0 if turn < .5 else .35, 4, "Y") @ Matrix.Translation((0, 0, .2))
        for s in (-1, 1):
            k.box(m @ Matrix.Translation((s * 4, 0, 2.5)), (.3, 5, 5), OCHRE)
            k.box(m @ Matrix.Translation((0, s * 2.5, 2.5)), (8, .3, 5), OCHRE)
            for t in (-1, 0, 1):
                k.box(m @ Matrix.Translation((t * 2.6, s * 2.75, 2.5)), (.35, .3, 5), STEEL)
        k.box(m @ Matrix.Translation((0, 0, .3)), (8, 5, .5), STEEL)
        block(m @ Matrix.Translation((0, 0, 2.5)), (8.4, 5.6, 5))
    for i in range(9):                           # lamp posts and tie-down anchors around the rim
        a = 2 * math.pi * i / 9 + .2
        m = stand(math.cos(a) * 74, math.sin(a) * 70, 1)
        if i % 3 == 0:
            k.rod(m @ Vector((0, 0, -1)), m @ Vector((0, 0, 9)), .16, STEEL, 6)
            k.box(m @ Matrix.Translation((0, 0, 9)), (2.2, .5, .7), LAMP)
        else:
            k.rod(m @ Vector((0, 0, -1)), m @ Vector((0, 0, 2.2)), .35, BLACK, 8)
            k.ring(m @ Matrix.Translation((0, 0, 2.2)), .35, .8, .35, OCHRE, 12)
    ob = k.finish("Mining_Gear", mats, root)
    for name, z in (("Tunnel_Entry_01", top + 20), ("Tunnel_Entry_02", bottom - 20)):      # -Y points into the bore
        e = link(name, None, root)
        inward = F.to_3x3() @ Vector((0, 0, -1 if z > 0 else 1))
        e.matrix_world = Matrix.Translation(F @ Vector((0, 0, z))) @ inward.to_track_quat("-Y", "Z").to_matrix().to_4x4()
    for i, (z, a) in enumerate(lamps, 1):        # one light per rib, in the file as a point light
        data = bpy.data.lights.new(f"Tunnel_Lamp_{i:02d}", "POINT")
        data.energy, data.color, data.shadow_soft_size = 9000, (1, .74, .42), .4
        link(data.name, data, root).location = F @ Vector((math.cos(a) * (TUNNEL - 2.6), math.sin(a) * (TUNNEL - 2.6), z))
    for i, corners in enumerate(solid, 1):
        hull(f"Collision_mined_out_gear_{i:02d}", corners, root)
    return ob


def planes(ob):
    """Outward normals and distances of a convex shape's sides."""
    n = np.array([p.normal for p in ob.data.polygons], np.float32)
    return n, (n * np.array([p.center for p in ob.data.polygons], np.float32)).sum(1)


def standoff(points, normals, hulls, far, free, count=36):
    """How far above each surface point the collision still blocks you, in meters. `free` is the open space above it."""
    steps = np.concatenate([[0], np.geomspace(far / 250, far, count)]).astype(np.float32)
    inside = np.zeros((len(points), len(steps)), bool)
    for n, d in hulls:
        base, rise = points @ n.T - d, normals @ n.T             # both (points, sides)
        for k, h in enumerate(steps):
            inside[:, k] |= (base + h * rise).max(1) < far * 1e-4
    open_ = ~inside[:, 1:]
    first = np.where(open_.any(1), open_.argmax(1), len(steps) - 1)
    return np.minimum(steps[first], free)


def shell(name, me, root, groups, tolerance, most):
    """Convex wedges that follow the surface. A group is (triangles, inner points). The worst wedge is split in two until
    none stands more than `tolerance` meters off the ground, or there are `most` of them."""
    V = np.array([v.co for v in me.vertices], np.float32)
    N = np.array([v.normal for v in me.vertices], np.float32)
    T = np.array([p.vertices for p in me.polygons if len(p.vertices) == 3], int)
    C = V[T].mean(1)
    far = float(np.ptp(V, axis=0).max()) * .25
    tree, free = BVHTree.FromPolygons(V.tolist(), T.tolist()), np.full(len(V), far, np.float32)
    for i, (v, n) in enumerate(zip(V, N)):       # open space above each point, up to the opposite wall of a hollow
        n = Vector(n.tolist())
        hit = tree.ray_cast(Vector(v.tolist()) + n * far * 1e-3, n)
        free[i] = far if hit[3] is None else hit[3] if hit[1].dot(n) < 0 else 0      # leaving through a far side: the point lies in a fold, inside the rock

    small = 10                                   # triangles; smaller wedges aren't worth splitting

    def wedge(tri, inner):
        k = np.unique(T[tri])
        ob = hull("wedge", np.concatenate([V[k], inner]), None, 72)
        gap = standoff(V[k], N[k], [planes(ob)], far, free[k], 16)
        rank = float((np.maximum(gap - tolerance, 0) ** 2).sum())
        return [rank, tri, inner, ob, V[k[gap.argmax()]]]

    done = [wedge(*g) for g in groups if len(g[0])]
    while len(done) < most:
        done.sort(key=lambda w: w[0] if len(w[1]) >= small else 0)      # a few triangles aren't worth splitting further
        worst = done[-1]
        if worst[0] <= 0 or len(worst[1]) < small:
            break
        done.pop()
        c = C[worst[1]] - C[worst[1]].mean(0)
        axes, tries = np.linalg.svd(c, full_matrices=False)[2], []
        for a in axes[:2]:
            x = c @ a
            through = ((worst[4] - C[worst[1]].mean(0)) @ a,)      # the bottom of the worst pit
            for cut_at in through:
                if 2 < (x < cut_at).sum() < len(x) - 2:
                    tries.append([wedge(worst[1][x < cut_at], worst[2]), wedge(worst[1][x >= cut_at], worst[2])])
        if not tries:                            # nothing left to gain here
            worst[0] = 0
            done.append(worst)
            continue
        tries.sort(key=lambda pair: max(pair[0][0], pair[1][0]) + .5 * min(pair[0][0], pair[1][0]))
        for pair in tries[1:]:
            for w in pair:
                bpy.data.objects.remove(w[3])
        bpy.data.objects.remove(worst[3])
        done += tries[0]
    for i, w in enumerate(done, 1):
        w[3].name = w[3].data.name = f"Collision_{name}_{i:02d}"
        w[3].parent = root
    seen = np.unique(np.concatenate([T[g[0]].ravel() for g in groups]))
    gap = standoff(V[seen], N[seen], [planes(w[3]) for w in done], far, free[seen])
    print("COLLISION", name, len(done), "pieces, stands off the ground by", f"median {np.median(gap):.1f} m, 95% under {np.percentile(gap, 95):.1f} m, worst {gap.max():.1f} m", flush=True)
    return len(done)


def tunnel_groups(me):
    """The dug-out rock in sectors around the bore, each anchored to its stretch of tunnel wall, so the bore stays open."""
    F, n = np.array(axis_frame().to_3x3(), np.float32), 12
    V = np.array([v.co for v in me.vertices], np.float32) @ F       # local coordinates, Z along the tunnel
    T = np.array([p.vertices for p in me.polygons], int)
    keep = np.hypot(V[T][:, :, 0], V[T][:, :, 1]).min(1) > TUNNEL * 1.03
    C = V[T].mean(1)
    sector = (np.arctan2(C[:, 1], C[:, 0]) % (2 * math.pi) / (2 * math.pi / n)).astype(int)
    mouth = [float(C[keep & (np.hypot(C[:, 0], C[:, 1]) < TUNNEL * 1.6) & (C[:, 2] * s > 0), 2].__abs__().min()) * .9 for s in (1, -1)]
    R, groups = TUNNEL * 1.02 / math.cos(math.pi / n), []
    for k in range(n):
        wall = np.array([(R * math.cos(a), R * math.sin(a), z) for a in (2 * math.pi * k / n, 2 * math.pi * (k + 1) / n) for z in (mouth[0], -mouth[1])], np.float32) @ F.T
        for side in (C[:, 2] > 0, C[:, 2] <= 0):
            groups.append((np.nonzero(keep & side & (sector == k))[0], wall))
    return groups


# ---------------------------------------------------------------- one asteroid file
def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def build(name):
    began = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    spec = ROCKS[name]
    tile = 256 if DRAFT else spec["tile"]
    rock = Rock(name, spec)
    root = link(f"Asteroid_{name}", None)
    meshes = [make_mesh(rock, f"{name}_LOD{k}", n, tile) for k, n in enumerate(spec["n"])]
    mat = textured(f"{name}", *bake(rock, tile, spec["n"][0], meshes[0][1]))
    mats = [pit_material(), bore_material()] if spec.get("mined") else None
    lods = []
    for k, (me, _) in enumerate(meshes):
        me.materials.append(mat)
        if mats:
            me = dig(me, rock, k, mats)
            me.name = f"{name}_LOD{k}"
        lods.append(link(f"{name}_LOD{k}", me, root))
    top = lods[0].data
    size, tolerance = spec["size"], min(.02 * spec["size"], 8)
    most = 250 if size >= 1000 else 90 if size >= 100 else 40 if size >= 50 else 28
    if mats:
        mine_gear(top, root)
        pieces = shell(name, top, root, tunnel_groups(top), 3, 120)
    else:
        C = np.array([p.center for p in top.polygons], np.float32)
        lobes = [np.ones(len(C), bool)]
        if spec.get("binary"):
            neck = float((rock.shift[0] - .80) * rock.scale)
            lobes = [C[:, 0] > neck, C[:, 0] <= neck]
        groups = []
        for lobe in lobes:                       # wedges meet in the middle of each body
            c = C[lobe].mean(0)
            d = C - c
            groups += [(np.nonzero(lobe & (d[:, 0] * x > 0) & (d[:, 2] * z > 0))[0], c[None]) for x in (-1, 1) for z in (-1, 1)]
        pieces = shell(name, top, root, groups, tolerance, most)
    bpy.data.objects.remove(bpy.data.objects["Points"])      # the noise calculator isn't part of the asset
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=False, export_lights=True)
    print("BUILT", name, spec["kind"], [round(v, 1) for v in lods[0].dimensions], "tris", [tris(o) for o in lods], "collision", pieces,
          f"{os.path.getsize(path) / 1e6:.1f} MB {time.time() - began:.0f} s", flush=True)


# ---------------------------------------------------------------- sample field
def field():
    """A drifting stream of rocks, thick in the middle, in glTF axes (Y up). Nothing overlaps."""
    r = random.Random(7)
    share = {"rocky_boulder": 60, "rocky_slab": 60, "rocky_shard": 34, "rocky_potato": 7, "rocky_giant": 1, "metal_nugget": 34, "metal_cleft": 10,
             "metal_giant": 1, "ice_shard": 34, "ice_comet": 1, "carbon_rubble": 46, "carbon_top": 5, "contact_binary": 1, "mined_out": 1}
    todo = sorted(((ROCKS[n]["size"] * (r.uniform(.75, 1.3) if n not in ("mined_out", "contact_binary") else 1), n) for n, c in share.items() for _ in range(c)), reverse=True)
    placed = []
    for size, name in todo:
        for _ in range(400):
            t = r.uniform(-1, 1)
            wide = 1 - .45 * abs(t)
            p = (t * 9000, r.gauss(0, 650) * wide, r.gauss(0, 1900) * wide + 1400 * math.sin(t * 2.2))
            if all(math.dist(p, q["position"]) > (size + q["size_m"]) * .62 + 15 for q in placed):
                break
        else:
            continue
        # small solid rocks may spin fast. Past about 200 m a loose one flying apart sets the limit: 2.2 hours a turn.
        period = r.uniform(40, 900) if size < 60 else r.uniform(900, 9000) if size < 200 else r.uniform(8000, 60000)
        q, axis = Quaternion((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized(), Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        placed.append(dict(asset=name, position=[round(v, 1) for v in p], rotation=[round(v, 4) for v in (q.x, q.y, q.z, q.w)], scale=round(size / ROCKS[name]["size"], 4),
                           size_m=round(size, 1), spin_axis=[round(v, 4) for v in axis], spin_deg_per_s=round(360 / period, 4)))
    data = dict(about="Sample asteroid field. Meters, glTF axes (Y up). rotation is a quaternion x, y, z, w. spin_axis is in world space. Real belts are thousands of times emptier; this one is packed for play.",
                lod_switch="Show LOD1 beyond 8 sizes away, LOD2 beyond 25, hide beyond 600.", extent_m=[18000, 4000, 9000], count=len(placed), asteroids=placed)
    with open(os.path.join(HERE, "asteroid_field.json"), "w") as f:
        f.write(json.dumps(data, indent=1).replace("\n    ", " ").replace("\n   }", " }").replace("[\n   ", "[ "))
    print("FIELD", len(placed))


# ---------------------------------------------------------------- pictures, from the finished files
def stage(sun_from, strength=4.0, rim=1.2, rim_from=(-.6, 1, .1), stars=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16 if DRAFT else 48
    sc.eevee.use_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = (800, 450) if DRAFT else (1600, 900)
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    for frm, power, col in ((sun_from, strength, (1, .94, .85)), (rim_from, rim, (.45, .62, 1))):
        if power:
            sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
            sun.data.energy, sun.data.angle, sun.data.color = power, .01, col
            sun.rotation_euler = Vector(frm).to_track_quat("Z", "Y").to_euler()
            sc.collection.objects.link(sun)
    sc.world = bpy.data.worlds.new("Space")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (.004, .006, .012, 1), 1
    if stars:
        co, big = nt.nodes.new("ShaderNodeTexCoord"), []
        total = None
        for scale, size, power in ((90, .045, 1.6), (240, .07, .5)):
            v, sep = nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeSeparateColor")
            v.inputs["Scale"].default_value = scale
            nt.links.new(co.outputs["Generated"], v.inputs["Vector"])
            nt.links.new(v.outputs["Color"], sep.inputs["Color"])
            lit, keep, mul = (nt.nodes.new("ShaderNodeMath") for _ in range(3))
            lit.operation, keep.operation, mul.operation = "LESS_THAN", "POWER", "MULTIPLY"
            lit.inputs[1].default_value, keep.inputs[1].default_value = size, 5
            nt.links.new(v.outputs["Distance"], lit.inputs[0])
            nt.links.new(sep.outputs["Red"], keep.inputs[0])
            nt.links.new(lit.outputs[0], mul.inputs[0])
            nt.links.new(keep.outputs[0], mul.inputs[1])
            gain = nt.nodes.new("ShaderNodeMath")
            gain.operation = "MULTIPLY_ADD"
            nt.links.new(mul.outputs[0], gain.inputs[0])
            gain.inputs[1].default_value, gain.inputs[2].default_value = power, 0
            if total:
                nt.links.new(total, gain.inputs[2])
            total = gain.outputs[0]
        add, far = nt.nodes.new("ShaderNodeAddShader"), nt.nodes.new("ShaderNodeBackground")
        nt.links.new(total, far.inputs["Strength"])
        far.inputs["Color"].default_value = (.85, .92, 1, 1)
        nt.links.new(bg.outputs[0], add.inputs[0])
        nt.links.new(far.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], nt.nodes["World Output"].inputs["Surface"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def load(name):
    """{part name: object} from a finished file. Collision stays hidden."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
    parts = {}
    for o in set(bpy.data.objects) - before:
        parts[o.name.split(".")[0]] = o
        o.hide_render = o.name.startswith("Collision_") or "_LOD1" in o.name or "_LOD2" in o.name
    return parts


def shot(sc, cam, name, loc, target, lens=50, clip=60000):
    cam.location, cam.data.lens, cam.data.clip_start, cam.data.clip_end = loc, lens, max(.05, clip / 1e6), clip
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(RENDERS, name + ".png")
    bpy.ops.render.render(write_still=True)


KEY = (-.75, -.55, .62)


def pictures(which):
    if "group" in which:                         # every asteroid at the same apparent size
        sc, cam = stage(KEY, 4.5)
        r = random.Random(2)
        for i, name in enumerate(ROCKS):
            parts, s = load(name), 2.0 / ROCKS[name]["size"]
            root = parts[f"Asteroid_{name}"]
            root.rotation_mode = "XYZ"
            for o in parts.values():             # lamps keep their full power when a rock is shrunk, so they would blind here
                o.hide_render = o.hide_render or o.type == "LIGHT"
            turn = (0, 0, 0) if name in ("contact_binary", "mined_out") else (r.uniform(-.4, .4), r.uniform(-.3, .3), r.uniform(-.7, .7))
            root.matrix_world = Matrix.Translation((i % 5 * 2.35 - (4.7 if i < 10 else 3.52), 0, 2.05 - i // 5 * 1.95)) @ Matrix.Rotation(turn[2], 4, "Z") @ Matrix.Rotation(turn[0], 4, "X") @ Matrix.Scale(s, 4)
        shot(sc, cam, "asteroids", (0, -24, .1), (0, 0, .1), 68, 200)
    if "lods" in which:
        sc, cam = stage(KEY, 4.5)
        for row, name in enumerate(("rocky_giant", "ice_comet")):
            parts, s = load(name), 2.0 / ROCKS[name]["size"]
            wire = bpy.data.materials.new("Wire")
            for k in range(3):
                for j in range(2):
                    o = bpy.data.objects.new("show", parts[f"{name}_LOD{k}"].data.copy())
                    sc.collection.objects.link(o)
                    o.matrix_world = Matrix.Translation(((k * 2 + j) * 2.15 - 5.4, 0, 1.15 - row * 2.3)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(s, 4)
                    if j:
                        o.data.materials.clear()
                        grey = bpy.data.materials.get("Grey") or plain("Grey", (.25, .27, .30), 0, .8)
                        o.data.materials.append(grey)
                        w = bpy.data.objects.new("wire", o.data.copy())
                        sc.collection.objects.link(w)
                        w.matrix_world = o.matrix_world
                        w.data.materials.clear()
                        w.data.materials.append(bpy.data.materials.get("Line") or plain("Line", (.15, .6, .9), 0, .6, 1.0))
                        mod = w.modifiers.new("w", "WIREFRAME")
                        mod.thickness, mod.offset = .009 / s, 1
            for o in parts.values():
                o.hide_render = True
        shot(sc, cam, "asteroid_lods", (0, -24, 0), (0, 0, 0), 66, 200)
    if "binary" in which:
        sc, cam = stage((-.6, -.6, .6), 13, 3.0)
        load("contact_binary")
        shot(sc, cam, "contact_binary", (260, -900, 260), (0, 0, 0), 42)
    if "mined" in which:
        sc, cam = stage((-.52, -.85, .55), 5.0)
        load("mined_out")
        shot(sc, cam, "mined_out", (175, -505, 215), (4, 0, 4), 45)
    if "tunnel" in which:
        sc, cam = stage((-.5, -.8, .5), 5.0)
        parts = load("mined_out")
        e = parts["Tunnel_Entry_01"].matrix_world
        inward = (e.to_3x3() @ Vector((0, -1, 0))).normalized()
        shot(sc, cam, "mined_out_tunnel", e.translation - inward * 32 + Vector((9, 0, 6)), e.translation + inward * 60, 30)
    if "field" in which:
        with open(os.path.join(HERE, "asteroid_field.json")) as f:
            data = json.load(f)
        sc, cam = stage((-.85, .10, .42), 6.0, .5, (.8, .5, -.2))
        parts = {n: load(n) for n in ROCKS}
        for p in parts.values():
            for o in p.values():
                o.hide_render = True
        turn = Matrix.Rotation(math.pi / 2, 4, "X")
        eye = Vector((-8461, 2504, -355))
        for a in data["asteroids"]:
            x, y, z = a["position"]
            q = a["rotation"]
            m = turn @ Matrix.Translation((x, y, z)) @ Quaternion((q[3], *q[:3])).to_matrix().to_4x4() @ Matrix.Scale(a["scale"], 4) @ turn.inverted()
            for part, o in parts[a["asset"]].items():
                if part.endswith("_LOD0") or part == "Mining_Gear":
                    c = bpy.data.objects.new("rock", o.data)
                    sc.collection.objects.link(c)
                    c.matrix_world = m @ Matrix.Identity(4)
        shot(sc, cam, "asteroid_field", eye, (-6160, 865, 180), 28)


only, wanted = value("--only"), value("--render")
os.makedirs(OUT, exist_ok=True)
os.makedirs(RENDERS, exist_ok=True)
if not wanted or only:
    for one in only or ROCKS:
        build(one)
if not only or "--field" in ARGS:
    field()
if wanted or not only:
    pictures(wanted or ("group", "lods", "binary", "mined", "tunnel", "field"))
print("ASTEROIDS OK")
