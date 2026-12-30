"""Builds the shared explosions: an animated mesh version and an 8x8 sprite sheet of each, and a short film.

    python ..\\tools\\run_blender.py build_explosions.py [--only hit_small,system_blast,ship_destroyed,shield_impact]
                                                       [--draft] [--sheet] [--mesh] [--render] [--video] [--film]

With none of the step flags, everything runs. --film renders only the video. In vacuum nothing slows the gas down and
nothing holds it up: every piece keeps the speed it was thrown with, the cloud stays round, thins and cools fast.
"""
import json
import math
import os
import random
import struct
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RENDERS, VIDEO = (os.path.join(HERE, d) for d in ("explosions", "renders", "video"))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
TEMP = tempfile.mkdtemp()
POOL = ThreadPoolExecutor(4)
FPS = 30
rgb = lambda *c: np.array(c, np.float32)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
length = lambda v: np.sqrt((v * v).sum(-1))
to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)

# radius: how far the gas reaches, in meters. bursts: place (in radii), start (share of the clip), size, brightness.
KINDS = {
    "hit_small": dict(radius=5, seconds=.9, frame=256, bursts=[((0, 0, 0), 0, 1, 1)], puffs=26, patches=14, chunks=9, embers=34, seed=1),
    "system_blast": dict(radius=30, seconds=1.8, frame=512, bursts=[((0, 0, 0), 0, 1, 1), ((.30, .10, .16), .09, .55, .8), ((-.26, -.12, -.20), .17, .50, .8)], puffs=52, patches=26, chunks=22, embers=60, seed=2),
    "ship_destroyed": dict(radius=350, seconds=3.6, frame=512, bursts=[((-.20, .02, .03), 0, .24, .9), ((.17, -.05, -.02), .06, .22, .9), ((-.07, .05, -.05), .12, .26, .9), ((.26, .04, .04), .17, .22, .9), ((0, 0, 0), .24, 1, 1.35)],
                           puffs=84, patches=46, chunks=44, embers=80, seed=3),
    "shield_impact": dict(radius=14, seconds=1.1, frame=512, bursts=[], puffs=0, patches=0, chunks=0, embers=26, seed=4),
}


# ---------------------------------------------------------------- the gas, as a 3D picture that only ever grows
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


def fbm(p, seed, octaves, gain=.5, ridged=False):
    return FIELD.run("ridged", p, seed, octaves, gain) if ridged else 1.35 * FIELD.run("smooth", p, seed, octaves, gain)


def warp(p, seed, octaves):
    return FIELD.run("vector", p, seed, octaves, .5)


class Gas:
    """Lumps and streaks in a cube of side 2. Streaks run outward, because the blast combed them that way."""
    N = 96 if DRAFT else 144

    def __init__(self, seed):
        n, s = self.N, np.linspace(-1, 1, self.N, dtype=np.float32)
        g = np.stack(np.meshgrid(s, s, s, indexing="ij"), -1).reshape(-1, 3)

        r = length(g)[:, None]
        bend = .16 * warp(g * 2.2, seed, 3)
        lump = fbm((g + bend) * 3.0, seed + 30, 5, .55)
        comb = fbm(g / np.maximum(r, 1e-4) * 5.5 + r * 1.3 + .8 * bend, seed + 50, 4, .55, True)
        self.grid = np.stack([lump, comb], 1).reshape(n, n, n, 2)

    def at(self, p):
        x = np.clip((p + 1) / 2 * (self.N - 1), 0, self.N - 1.001)
        i = x.astype(np.int32)
        f = x - i
        flat, n, out = self.grid.reshape(-1, 2), self.N, 0
        base = (i[:, 0] * n + i[:, 1]) * n + i[:, 2]
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
                    out = out + flat[base + (a * n + b) * n + c] * w[:, None]
        return out


def heat_color(t):
    """Glow of hot gas for t from 0 (cold) to 1 (blue-white)."""
    return np.stack([np.interp(t, (0, .12, .30, .50, .72, 1), ch) for ch in
                     ((.0, .20, .95, 1.0, 1.0, .82), (.0, .022, .20, .50, .84, .92), (.0, .010, .030, .11, .50, 1.0))], -1).astype(np.float32)


def tone(x):
    peak = x.max(-1, keepdims=True)
    k = (1 - np.exp(-peak)) / np.maximum(peak, 1e-6)
    y = x * k
    return y + (k * peak - y) * np.clip((peak - 2.2) / 9, 0, .75)


def burst(gas, o, half, age, size, power, steps):
    """Light and cover from one blast. Its cloud has grown to `size` times `age`, and density falls as it grows."""
    reach = size * (.12 + 1.02 * age ** .72)
    grown = max(age, .02)
    out, through = np.zeros((len(o), 3), np.float32), np.ones(len(o), np.float32)
    near = np.nonzero(np.hypot(o[:, 0], o[:, 1]) < reach)[0]
    if age <= 0 or age >= 1 or not len(near):
        return out, through
    o = o[near] / reach
    deep = np.sqrt(np.maximum(1 - (o ** 2).sum(1), 0))
    light, clear = np.zeros((len(o), 3), np.float32), np.ones(len(o), np.float32)
    dt = 2 * deep / steps
    for k in range(steps):
        p = np.stack([o[:, 0], o[:, 1], -deep + dt * (k + .5)], 1)
        lump, comb = gas.at(p).T
        r = length(p)
        skin = np.exp(-((r - .80 - .10 * lump) / .10) ** 2)
        body = smooth(1.0, .55, r + .30 * lump - .10 * comb)
        hollow = smooth(.0, .62, r / max(1e-3, 1.05 * grown ** .55))       # the middle empties as everything flies apart
        rho = body * (.35 + .65 * hollow) * np.clip(.42 + 1.0 * lump + .85 * (comb - .35) - .80 * grown ** .8, 0, 2) + .55 * skin * np.clip(comb - .30 - .35 * grown, 0, 1) * smooth(.95, .5, grown)
        rho = rho * 9 * (1 - grown) ** .8
        t = np.clip(1.06 - .90 * grown ** .46 - .26 * r + .22 * lump + .16 * (comb - .4), 0, 1)
        glow = heat_color(t) * (rho * (t ** 1.7) * 7 * power)[:, None]
        light += clear[:, None] * glow * dt[:, None]
        clear *= np.exp(-rho * dt * 1.15)
    out[near], through[near] = light, clear
    return out, through


def double(img):
    """Twice the size, with a sharp (Catmull-Rom) filter."""
    for axis in (0, 1):
        n = img.shape[axis]
        at = lambda j: np.take(img, np.clip(np.arange(n) + j, 0, n - 1), axis)
        near = at(-2) * -.0234 + at(-1) * .2266 + at(0) * .8672 + at(1) * -.0703
        far = at(2) * -.0234 + at(1) * .2266 + at(0) * .8672 + at(-1) * -.0703
        shape = list(img.shape)
        shape[axis] *= 2
        img = np.stack([near, far], axis + 1).reshape(shape)
    return img


def make_sheet(name, k):
    T, frames = (128 if DRAFT else k["frame"]), 64
    sheet = np.zeros((8 * T, 8 * T, 4), np.float32)
    s = ((np.arange(T) + .5) / T * 2 - 1).astype(np.float32)
    y, x = np.meshgrid(s, s, indexing="ij")
    flat = np.stack([x.ravel(), y.ravel()], 1)
    gas = Gas(k["seed"] * 100) if k["bursts"] else None
    t_ = T // 2 if T > 256 else T                # large frames: gas is soft, so it is worked out at half size
    s = ((np.arange(t_) + .5) / t_ * 2 - 1).astype(np.float32)
    y, x = np.meshgrid(s, s, indexing="ij")
    small = np.stack([x.ravel(), y.ravel()], 1)
    rnd = np.random.default_rng(k["seed"])
    n = k["embers"] * 3
    v = rnd.normal(size=(n, 3))
    v = v / length(v)[:, None] * rnd.uniform(.35, .97, n)[:, None] ** .7
    life = rnd.uniform(.35, .95, n)

    def shield(t):
        """A wave of light running outward through the shield from the point that was struck."""
        r = np.hypot(*flat.T)
        a = flat / np.maximum(r, 1e-4)[:, None]
        q = np.stack([flat[:, 0] * 2.6, flat[:, 1] * 2.6, np.full(len(r), t * .9)], 1)
        bend = fbm(q, 700, 3)
        wisp = fbm(np.stack([a[:, 0] * 2.2, a[:, 1] * 2.2, r * 5 - t * 5], 1) + .55 * bend[:, None], 720, 5, .55, True)
        fine = fbm(np.stack([flat[:, 0] * 5, flat[:, 1] * 5, np.full(len(r), t * 1.5)], 1) + .5 * bend[:, None], 740, 4, .55, True)
        light = 0
        for lag, amp in ((0, 1.0), (.13, .55), (.26, .30)):
            if t > lag:
                g = t - lag
                front = .90 * g ** .62
                w = .035 + .10 * g
                rr = r + .055 * bend * (1 - .3 * g)
                wave = np.exp(-(np.maximum(rr - front, 0) / (w * .55)) ** 2) * np.exp(-np.maximum(front - rr, 0) / (w * 2.6))
                light = light + amp * wave * (.18 + 1.35 * np.clip(wisp - .22, 0, 1) + .5 * np.clip(fine - .35, 0, 1)) * (1 - g) ** 1.7 * 2.6
        light = light + 6 * np.exp(-(r / (.07 + .20 * t)) ** 2) * math.exp(-t * 13) + .8 * np.exp(-(r / (.10 + t)) ** 2) * math.exp(-t * 7) * np.clip(fine, 0, 1)
        light = light * smooth(.99, .80, r)
        return (rgb(.36, .62, 1.0) * light[:, None] * 1.15).astype(np.float32), np.ones(len(r), np.float32)

    def work(f):
        t = f / (frames - 1)
        if gas is None:
            c, through = shield(max(t, .004))
        else:
            c, through = np.zeros((t_ * t_, 3), np.float32), np.ones(t_ * t_, np.float32)
            for at, start, size, power in k["bursts"]:
                age = (t - start) / (1 - start)
                if age < 0:
                    continue
                o = (small - rgb(at[0], at[2])) / .96
                light, clear = burst(gas, o, 1, max(age, .004), size * (1 - .5 * max(map(abs, at)) if size < 1 else 1), power, 16 if DRAFT else 28)
                c, through = c * clear[:, None] + light, through * clear
                far = np.hypot(*o.T)                 # the flash itself: a few frames of white light, gone at once
                c += rgb(1, .93, .82) * (power * size * 9 * math.exp(-age * 40) * smooth(1, .3, far) / (1 + (far / (size * (.10 + .5 * age ** .6))) ** 2) ** 2.2)[:, None]
            c = np.maximum(double(c.reshape(t_, t_, 3)), 0).reshape(-1, 3) if t_ < T else c
            through = np.clip(double(through.reshape(t_, t_, 1)), 0, 1).ravel() if t_ < T else through
        big = max(k["bursts"], key=lambda b: b[2])[1] if k["bursts"] else 0
        age = (t - big) / (1 - big)
        if age > 0:                              # embers, drawn as short streaks along their path
            spot = np.zeros(T * T, np.float32).reshape(T, T)
            for (vx, vy, vz), l in zip(v, life):
                if age > l or (gas is None and vz < 0):
                    continue
                fade = (1 - age / l) ** .8
                for back in np.linspace(0, .045, 5):
                    a = max(age - back, 0)
                    px, py = ((vx * a * .95 + 1) / 2 * T - .5), ((vy * a * .95 + 1) / 2 * T - .5)
                    i, j = int(px) - 2, int(py) - 2
                    if 0 <= i < T - 5 and 0 <= j < T - 5:
                        gx, gy = np.arange(i, i + 6)[None] - px, np.arange(j, j + 6)[:, None] - py
                        spot[j:j + 6, i:i + 6] += np.exp(-(gx ** 2 + gy ** 2) / (.55 * (T / 256) ** 1.2)) * fade * .38
            c += np.minimum(spot, 1.6).ravel()[:, None] * (heat_color(np.array(.75 - .45 * age)) * 1.6 if gas is not None else rgb(.55, .78, 1.0) * 1.3)
        c = tone(c) * smooth(.995, .90, np.maximum(np.abs(flat[:, 0]), np.abs(flat[:, 1])))[:, None]
        if f == frames - 1:
            c, through = c * 0, through * 0 + 1
        a = np.clip(np.maximum(1 - through, c.max(1) ** .65), 0, 1)
        a = np.where(a < .004, 0, a)
        px = np.concatenate([to_srgb(np.clip(c / np.maximum(a, 1e-4)[:, None], 0, 1)), a[:, None]], 1)
        return f, px.reshape(T, T, 4)

    for f, px in (POOL.map if gas else map)(work, range(frames)):
        row, col = 7 - f // 8, f % 8             # frame 1 is at the top left
        sheet[row * T:(row + 1) * T, col * T:(col + 1) * T] = px
    save_png(os.path.join(OUT, name + "_sheet.png"), sheet)
    print("SHEET", name, sheet.shape[1], "px,", f"{os.path.getsize(os.path.join(OUT, name + '_sheet.png')) / 1e6:.1f} MB", flush=True)


def save_png(path, px):
    h, w = px.shape[:2]
    img = bpy.data.images.new(os.path.basename(path)[:-4], w, h, alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(np.clip(px, 0, 1).astype(np.float32).ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


# ---------------------------------------------------------------- textures and materials for the mesh version
def puff_sheets():
    """Eight soft puffs of torn gas in three temperatures, one glow and one ripple of shield light."""
    T, made = 128 if DRAFT else 256, {}
    s = ((np.arange(T) + .5) / T * 2 - 1).astype(np.float32)
    y, x = np.meshgrid(s, s, indexing="ij")
    flat = np.stack([x.ravel(), y.ravel()], 1)
    r = np.hypot(*flat.T)
    for tag, (hot, cold, solid) in dict(hot=(.86, .46, .75), warm=(.56, .24, .80), cool=(.34, .08, .85)).items():
        sheet = np.zeros((T * 2, T * 4, 4), np.float32)
        for k in range(8):
            p = np.stack([flat[:, 0], flat[:, 1], np.full(len(r), k * 2.7)], 1)
            q = p + .30 * warp(p * 1.9, 60, 3)
            lump, web = fbm(q * 2.1, 90, 6, .55), fbm(q * 2.4, 110, 6, .55, True)
            edge = smooth(.98, .10, r + .32 * lump)
            a = np.clip(edge * (.45 + .9 * lump + 1.3 * (web - .30)), 0, 1) * smooth(.97, .70, r)
            t = np.clip(cold + (hot - cold) * (1.25 * web + .5 * lump + .35 * (1 - r) - .10), 0, 1)
            c = tone(heat_color(t) * 1.5)
            sheet[k // 4 * T:(k // 4 + 1) * T, k % 4 * T:(k % 4 + 1) * T] = np.concatenate([to_srgb(c), a[:, None] * solid], 1).reshape(T, T, 4)
        made[tag] = sheet
    glow = 1.25 / (1 + (r / .20) ** 2) ** 2
    a = np.clip(glow * smooth(.98, .15, r), 0, 1) ** .5      # half the falloff in color, half in alpha: no 8-bit steps at the rim
    made["flash"] = np.concatenate([to_srgb((rgb(1, .88, .70) + rgb(0, .10, .24) * a[:, None]) * a[:, None]), a[:, None]], 1).reshape(T, T, 4)
    T = T * 4                                    # a ring of light: sharp in front, trailing off in threads toward the middle
    s = ((np.arange(T) + .5) / T * 2 - 1).astype(np.float32)
    y, x = np.meshgrid(s, s, indexing="ij")
    flat = np.stack([x.ravel(), y.ravel()], 1)
    r = np.hypot(*flat.T)
    a = flat / np.maximum(r, 1e-4)[:, None]
    p = np.stack([flat[:, 0] * 2.4, flat[:, 1] * 2.4, np.zeros(len(r))], 1)
    bend = fbm(p, 700, 3)
    web = fbm(np.stack([a[:, 0] * 2.6, a[:, 1] * 2.6, r * 3.4], 1) + .6 * bend[:, None], 720, 5, .55, True)
    fine = fbm(p * 2.2 + .5 * bend[:, None], 740, 4, .55, True)
    back = .905 + .022 * bend - r                # how far behind the front
    front = np.exp(-(np.minimum(back, 0) / .016) ** 2) * np.where(back > 0, np.exp(-back / .035) + .95 * np.exp(-back / .30) * np.clip(3.2 * (web - .30) + 1.0 * (fine - .32), .05, 1.2), 1)
    a = np.clip(front, 0, 1) * smooth(.985, .95, r) * smooth(.04, .45, r)
    c = rgb(.30, .56, 1.0) + (rgb(.86, .95, 1) - rgb(.30, .56, 1.0)) * smooth(.35, 1.0, a)[:, None]
    made["ripple"] = np.concatenate([to_srgb(c), a[:, None]], 1).reshape(T, T, 4)
    return {n: save_png(os.path.join(TEMP, f"explosion_{n}.png"), px) for n, px in made.items()}


def glow_texture(name, path, power, see=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.pack()
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0, 0, 0, 1), 1
    b.inputs["Specular IOR Level"].default_value = 0
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    if see < 1:                                  # thinner overall: becomes the base color factor's alpha in glTF
        m_ = nt.nodes.new("ShaderNodeMath")
        m_.operation, m_.inputs[1].default_value = "MULTIPLY", see
        nt.links.new(t.outputs["Alpha"], m_.inputs[0])
        nt.links.new(m_.outputs[0], b.inputs["Alpha"])
    else:
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Emission Strength"].default_value = power
    m.surface_render_method = "BLENDED"
    return m


def plain(name, color, metallic=0.0, rough=.6, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(color if not glow else (0, 0, 0)), 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    return m


# ---------------------------------------------------------------- mesh version
class Scene:
    def __init__(self, name, k):
        self.k, self.r, self.last = k, random.Random(k["seed"]), round(k["seconds"] * FPS) + 1
        self.root = bpy.data.objects.new(f"Explosion_{name}", None)
        bpy.context.collection.objects.link(self.root)
        self.count = {}

    def add(self, kind, me, askew=False):
        self.count[kind] = self.count.get(kind, 0) + 1
        o = bpy.data.objects.new(f"{kind}_{self.count[kind]:02d}", me)
        bpy.context.collection.objects.link(o)
        o.parent, o.rotation_mode = self.root, "QUATERNION"
        if askew:                                # no card edge-on to the usual camera directions
            o.rotation_quaternion = Quaternion((.8, .5, .3), .95)
        return o

    def move(self, o, places, sizes, spin=None):
        """Keys at given shares of the clip, straight lines between them: nothing in vacuum speeds up or slows down."""
        for t, p in places:
            o.location = p
            o.keyframe_insert("location", frame=1 + t * (self.last - 1))
        for t, s in sizes:
            o.scale = [max(v, .0001) for v in (s if isinstance(s, tuple) else (s,) * 3)]
            o.keyframe_insert("scale", frame=1 + t * (self.last - 1))
        if spin:
            axis, turns = spin
            start = o.rotation_quaternion.copy()
            for i in range(9):
                o.rotation_quaternion = Quaternion(axis, turns * 2 * math.pi * i / 8) @ start
                o.keyframe_insert("rotation_quaternion", frame=1 + i / 8 * (self.last - 1))
        act = o.animation_data.action
        for c in act.fcurves:
            for key in c.keyframe_points:
                key.interpolation = "LINEAR"
        track = o.animation_data.nla_tracks.new()
        track.name = "Explode"
        track.strips.new("Explode", 1, act).name = "Explode"
        o.animation_data.action = None

    def heading(self):
        z, a = self.r.uniform(-1, 1), self.r.uniform(0, 2 * math.pi)
        return Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))


def cards(name, mat, tile=None, planes=3, dish=0.0):
    """Soft crossed cards 2 units across, so a puff has body from every side."""
    verts, faces, uvs, n = [], [], [], 4 if dish else 1
    u0, v0, us, vs = (0, 0, 1, 1) if tile is None else (tile % 4 / 4, tile // 4 / 2, 1 / 4, 1 / 2)
    for a in range(planes):
        q = (Quaternion((0, 0, 1), 0), Quaternion((1, 0, 0), math.pi / 2), Quaternion((0, 1, 0), math.pi / 2))[a]
        base = len(verts)
        for j in range(n + 1):
            for i in range(n + 1):
                x, y = i / n * 2 - 1, j / n * 2 - 1
                verts.append(q @ Vector((x, y, -dish * (x * x + y * y))))
        for j in range(n):
            for i in range(n):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                faces.append([base + b * (n + 1) + a_ for a_, b in c])
                uvs += [(u0 + a_ / n * us, v0 + b / n * vs) for a_, b in c]
    return mesh(name, verts, faces, uvs, [mat])


def dish(name, mat, rings=8, sides=40):
    """A round sheet with y = x^2 + z^2. Scaled by (s, s^2 / 2c, s) it lies on a shield of curvature radius c at any size s."""
    verts, faces = [Vector((0, 0, 0))], []
    for j in range(1, rings + 1):
        q = (j / rings) ** .7
        verts += [Vector((q * math.cos(2 * math.pi * i / sides), q * q, q * math.sin(2 * math.pi * i / sides))) for i in range(sides)]
    at = lambda j, i: 1 + (j - 1) * sides + i % sides
    faces += [[0, at(1, i), at(1, i + 1)] for i in range(sides)]
    faces += [[at(j, i), at(j + 1, i), at(j + 1, i + 1), at(j, i + 1)] for j in range(1, rings) for i in range(sides)]
    return mesh(name, verts, faces, [(verts[i].x * .5 + .5, verts[i].z * .5 + .5) for f in faces for i in f], [mat])


def mesh(name, verts, faces, uvs, mats, soft=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [soft] * len(faces))
    me.update()
    return me


def chunk(r, mats):
    """A torn bit of plate with a glowing broken edge, about 1 across."""
    n = r.randint(6, 9)
    rim = []
    for i in range(n):
        a = 2 * math.pi * i / n + r.uniform(-.2, .2)
        q = r.uniform(.28, .56)
        rim.append(Vector((q * math.cos(a) * 1.25, q * math.sin(a) * .8, .10 * math.cos(2 * a + r.random()))))
    verts = [v + Vector((0, 0, z)) for z in (.05, -.05) for v in rim] + [Vector((0, 0, .10)), Vector((.05, 0, -.02))]
    verts = [v.copy() for v in verts]
    faces = [[i, (i + 1) % n, 2 * n] for i in range(n)] + [[n + (i + 1) % n, n + i, 2 * n + 1] for i in range(n)] + [[(i + 1) % n, i, n + i, n + (i + 1) % n] for i in range(n)]
    uvs = [(verts[i].x + .5, verts[i].y + .5) for f in faces for i in f]
    me = mesh("Chunk", verts, faces, uvs, mats, False)
    for k, f in enumerate(me.polygons):
        f.material_index = 0 if k < 2 * n else 1 if (k * 7 + n) % 3 else 0
    return me


def streak(name, mat):
    """A spark: a long thin diamond pointing along +Z."""
    ring = [Vector((.10 * math.cos(a), .10 * math.sin(a), .25)) for a in (0, 2.09, 4.19)]
    verts = ring + [Vector((0, 0, .5)), Vector((0, 0, -1.3))]
    faces = [[0, 1, 3], [1, 2, 3], [2, 0, 3], [1, 0, 4], [2, 1, 4], [0, 2, 4]]
    return mesh(name, verts, faces, [(verts[i].x + .5, verts[i].z * .5 + .5) for f in faces for i in f], [mat])


def ball(name, mat, seg=20):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1, calc_uvs=True)
    if not bm.loops.layers.uv:
        bm.loops.layers.uv.new("UVMap")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.materials.append(mat)
    return me


def make_mesh(name, k):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paths = puff_sheets()
    s, r, R = Scene(name, k), random.Random(k["seed"] * 11), k["radius"]
    flash = glow_texture("Flash", paths["flash"], 6)
    fl = cards("Flash", flash)
    if name == "shield_impact":
        core, spark = plain("Impact core", (.72, .86, 1), glow=9), plain("Impact spark", (.45, .72, 1), glow=7)
        blue, curve, made = tinted(paths["flash"], (.45, .70, 1)), R * 2.4, {}       # the skin is struck at the origin from -Y and curves away behind

        def sheet_of(kind, level):
            """Clips can't fade a material, so each brightness step is its own mesh."""
            level = max(1, round(level * (40 if level > .4 else 250)) * (1 if level <= .4 else 6.25))       # in 250ths, finer where it is dim
            if (kind, level) not in made:
                path, power = (paths["ripple"], 2.6) if kind == "Wave" else (blue, 5.0)
                made[kind, level] = dish(kind, glow_texture(f"Shield {kind.lower()} {level * .4:.1f}%", path, power, level / 250))
            return made[kind, level]

        def spread(kind, begin, end, size, bright, turn):
            """A sheet of light that grows along the skin while brighter copies hand over to dimmer ones."""
            a, b = round(1 + begin * (s.last - 1)), round(1 + end * (s.last - 1))
            holder = s.add(kind + "_Path", None)
            holder.rotation_quaternion = Quaternion((0, 1, 0), turn)
            keys = [(0, 0)] + ([((a - 1) / (s.last - 1), 0)] if a > 1 else [])
            for f in range(a + 1, b + 1):
                w = R * size((f - a) / (b - a))
                keys.append(((f - 1) / (s.last - 1), (w, w * w / (2 * curve), w)))
            s.move(holder, [(0, (0, -.004 * R * (1 + turn), 0))], keys + ([(1, keys[-1][1])] if b < s.last else []))
            f, step = a, 0
            while f < b:
                f, step = f + step, 2 if f + step < b - 14 else 1        # frame by frame once it dims, or the fade looks like a staircase
                level = bright((min(f + step / 2, b) - a) / (b - a))
                if f >= b or level < .0025:
                    break
                o = s.add(kind, sheet_of(kind, level))
                o.parent = holder
                for at, on in ((1, f <= 1), (f, True), (min(f + step, b), False)):
                    o.scale = [1 if on else .0001] * 3
                    o.keyframe_insert("scale", frame=at)
                act = o.animation_data.action
                for c in act.fcurves:
                    for key in c.keyframe_points:
                        key.interpolation = "CONSTANT"
                track = o.animation_data.nla_tracks.new()
                track.name = "Explode"
                track.strips.new("Explode", 1, act).name = "Explode"
                o.animation_data.action = None

        for begin, strength, turn in ((0, 1, 0), (.12, .55, 2.2), (.25, .32, 4.1)):
            spread("Wave", begin, 1, lambda x, b=begin: .06 + 1.0 * (x * (1 - b)) ** .62, lambda x, g=strength: g * (1 - x) ** 1.9, turn)
        spread("Glow", 0, .55, lambda x: .55 + .25 * x, lambda x: .95 * (1 - x) ** 1.8, 0)
        s.move(s.add("Flash", ball("Core", core), True), [(0, (0, -.02 * R, 0))], [(0, R * .05), (.035, R * .06), (.10, R * .03), (.16, 0), (1, 0)])
        me = streak("Spark", spark)
        for _ in range(k["embers"]):
            d = s.heading()
            d.y = -abs(d.y) * .8 - .12           # thrown back the way the shot came
            o, speed, life = s.add("Ember", me), R * r.uniform(.35, .95), r.uniform(.35, .9)
            o.rotation_quaternion = d.to_track_quat("Z", "Y")
            size = R * r.uniform(.012, .026)
            s.move(o, [(0, (0, 0, 0)), (1, d * speed)], [(0, 0), (.02, size), (life * .6, size * .8), (life, 0), (1, 0)])
    else:
        hot, warm, cool = (glow_texture(f"Gas {t}", paths[t], p) for t, p in (("hot", 3.4), ("warm", 2.0), ("cool", 1.15)))
        core = plain("Fireball core", (1, .86, .62), glow=11)
        steel, edge = plain("Scorched plate", (.17, .16, .155), .6, .5), plain("Molten edge", (1, .26, .05), glow=5)
        ember = plain("Ember", (1, .50, .14), glow=8)
        puffs = {m: [cards(f"Puff{i}", m, i) for i in range(8)] for m in (hot, warm, cool)}
        skins = {m: [cards(f"Skin{i}", m, i, 1, .16) for i in range(8)] for m in (warm, cool)}
        main = max(k["bursts"], key=lambda b: b[2])
        cb = ball("Core", core)
        for at, start, size, power in k["bursts"]:
            c, span = Vector(at) * R, 1 - start
            t = lambda a: start + a * span
            for me, wide, end in ((cb, .13, .10), (fl, .75, .13), (fl, .42, .26)):
                s.move(s.add("Flash", me, True), [(0, c)], [(0, 0), (t(0), 0), (t(.018), R * size * wide), (t(end * .55), R * size * wide * .72), (t(end), 0), (1, 0)] if start else
                       [(0, 0), (.022, R * size * wide), (end * .55, R * size * wide * .72), (end, 0), (1, 0)])
            n = round(k["puffs"] * (1 if (at, start) == (main[0], main[1]) else .22))
            for i in range(n):                   # the gas: faster outside, slower inside, each puff growing as it thins
                d, u = s.heading(), (i + .5) / n
                q = u ** .55
                m, life = (hot, .28 + .14 * r.random()) if q < .52 else (warm, .42 + .16 * r.random()) if q < .84 else (cool, .64 + .18 * r.random())
                if i % 3 == 0:
                    m, life = cool, .66 + .16 * r.random()
                o = s.add("Gas", puffs[m][r.randrange(8)])
                o.rotation_quaternion = Quaternion((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
                w = R * size * r.uniform(.25, .42) * (1.1 - .35 * q)
                s.move(o, [(0, c), (t(0), c), (1, c + d * R * size * q)] if start else [(0, c), (1, d * R * size * q)],
                       ([(0, 0), (t(0), 0)] if start else [(0, 0)]) + [(t(.03), w * .32), (t(life * .55), w), (t(life * .8), w * .85), (t(life), 0), (1, 0)] if life < .995 else [(0, 0)],
                       (s.heading(), r.uniform(-.10, .10)))
        t = lambda a: main[1] + a * (1 - main[1])
        hold = [(0, (0, 0, 0)), (t(0), (0, 0, 0))] if main[1] else [(0, (0, 0, 0))]
        zero = [(0, 0), (t(0), 0)] if main[1] else [(0, 0)]
        n = k["patches"]
        for i in range(n):                       # the fast outer shell, already in pieces, breaking up as it goes
            z, a = 1 - 2 * (i + .5) / n, i * math.pi * (1 + 5 ** .5)
            d = Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
            o = s.add("Shell", skins[warm if i % 3 else cool][i % 8])
            o.rotation_quaternion = d.to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), r.uniform(0, 6.28))
            life, w = r.uniform(.26, .46), R * 2.1 / math.sqrt(n)
            far = r.uniform(.96, 1.06)
            s.move(o, hold + [(1, d * R * far * 1.25)], zero + [(t(.03), w * .10), (t(life * .6), w * .62), (t(life), 0), (1, 0)])
        for i in range(k["chunks"]):             # hull fragments outlive the light
            d, o = s.heading(), s.add("Fragment", chunk(r, [steel, edge]))
            size = R * r.uniform(.030, .080) * (1.5 if i % 6 == 0 else 1)
            o.rotation_quaternion = Quaternion((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
            s.move(o, hold + [(1, d * R * r.uniform(.45, 1.35))], zero + [(t(.03), size), (t(.90), size), (1, 0)], (s.heading(), r.uniform(.3, 1.6)))
        me = streak("Ember", ember)
        for _ in range(k["embers"]):
            d, o, life = s.heading(), s.add("Ember", me), r.uniform(.40, .97)
            o.rotation_quaternion = d.to_track_quat("Z", "Y")
            size = R * r.uniform(.009, .022)
            s.move(o, hold + [(1, d * R * r.uniform(.6, 1.45))], zero + [(t(.025), size), (t(life * .6), size * .8), (t(life), 0), (1, 0)])
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end, sc.render.fps = 1, s.last, FPS
    if "Points" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["Points"])      # the noise calculator isn't part of the asset
    bpy.ops.object.select_all(action="SELECT")
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_animations=True, export_animation_mode="NLA_TRACKS")
    if name == "shield_impact":
        switch(path, ("Wave_", "Glow_"))
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print("MESH", name, "tris", tris, "nodes", len(bpy.data.objects), s.count, f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)


def switch(path, names):
    """Makes the on/off scale tracks of these nodes jump instead of blend. The exporter only writes sampled, linear ones."""
    with open(path, "rb") as f:
        data = f.read()
    size = struct.unpack("<I", data[12:16])[0]
    js = json.loads(data[20:20 + size])
    for anim in js["animations"]:
        for c in anim["channels"]:
            node = js["nodes"][c["target"]["node"]]["name"]
            if node.startswith(names) and "Path" not in node:
                anim["samplers"][c["sampler"]]["interpolation"] = "STEP"
    text = json.dumps(js, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = data[20 + size:]
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) + struct.pack("<I4s", len(text), b"JSON") + text + rest)


def tinted(path, color):
    img = bpy.data.images.load(path)
    px = np.zeros(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(img.size[1], img.size[0], 4)
    px[..., :3] *= to_srgb(rgb(*color))
    return save_png(path[:-4] + "_blue.png", px)


# ---------------------------------------------------------------- pictures and films, from the finished files
def stage(name, k, beside=False):
    """The mesh version and a card playing the sprite sheet, together as a game would layer them, or side by side."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc, R = bpy.context.scene, k["radius"]
    sc.render.engine, sc.render.fps = "BLENDER_EEVEE_NEXT", FPS
    sc.eevee.taa_render_samples = 16 if DRAFT else 32
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.world = bpy.data.worlds.new("Space")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg, co, v = nt.nodes["Background"], nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 130
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = .0, (.55, .62, .72, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = .055, (.003, .004, .008, 1)
    nt.links.new(co.outputs["Generated"], v.inputs["Vector"])
    nt.links.new(v.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
    last = round(k["seconds"] * FPS) + 1
    for frm, power, col in (((-.7, -.6, .7), 2.2, (1, .94, .86)), ((.7, .7, -.1), .8, (.45, .62, 1))):
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy, sun.data.color = power, col
        sun.rotation_euler = Vector(frm).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_end, cam.data.clip_start, cam.data.lens = R * 60, R / 100, 50
    eye = Vector((.72, -4.30, .96)) * R if name != "shield_impact" else Vector((2.3, -3.8, 1.0)) * R      # all of it in view, with a margin
    cam.location = eye
    cam.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()
    m = glow_texture("Sheet", os.path.join(OUT, name + "_sheet.png"), 2.4)
    nt = m.node_tree
    t = nt.nodes["Image Texture"]
    move, uv = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    move.inputs["Scale"].default_value = (1 / 8, 1 / 8, 1)
    nt.links.new(uv.outputs["UV"], move.inputs["Vector"])
    nt.links.new(move.outputs["Vector"], t.inputs["Vector"])
    for f in range(64):
        move.inputs["Location"].default_value = (f % 8 / 8, (7 - f // 8) / 8, 0)
        move.inputs["Location"].keyframe_insert("default_value", frame=1 + f / 63 * (last - 1))
    for c in nt.animation_data.action.fcurves:
        for key in c.keyframe_points:
            key.interpolation = "CONSTANT"
    me = cards("Billboard", m, None, 1)
    card = bpy.data.objects.new("Billboard", me)
    sc.collection.objects.link(card)
    card.scale = (R, R, R)
    card.rotation_euler = eye.to_track_quat("Z", "Y").to_euler() if name != "shield_impact" else (math.pi / 2, 0, 0)
    flash = bpy.data.objects.new("Light", bpy.data.lights.new("Light", "POINT"))
    flash.data.color, flash.data.shadow_soft_size = (1, .72, .42) if name != "shield_impact" else (.45, .7, 1), R * .1
    sc.collection.objects.link(flash)
    peak = max(k["bursts"], key=lambda b: b[2])[1] if k["bursts"] else 0
    for t_, e in ((0, 0 if peak else 1), (peak, .1 if peak else 1), (peak + .03, 1), (peak + .30, .25), (peak + .7, 0)):
        flash.data.energy = e * R * R * 900
        flash.data.keyframe_insert("energy", frame=1 + t_ * (last - 1))
    glare(sc)
    return sc, cam, card, last


def glare(sc):
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    a, g, out = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    g.glare_type = "BLOOM"
    for n, v in (("Threshold", 1.0), ("Strength", .35), ("Size", .5)):
        if n in g.inputs:
            g.inputs[n].default_value = v
    nt.links.new(a.outputs[0], g.inputs[0])
    nt.links.new(g.outputs[0], out.inputs[0])


def pictures(names):
    """For each explosion, five moments of the mesh version (top) and the matching sprite frames (bottom)."""
    for name in names:
        k = KINDS[name]
        sc, cam, card, last = stage(name, k)
        R = k["radius"]
        sc.render.resolution_x, sc.render.resolution_y = (160, 180) if DRAFT else (320, 450)
        tiles = {}
        peak = max(k["bursts"], key=lambda b: b[2])[1] if k["bursts"] else 0
        moments = [peak + (1 - peak) * a for a in (.035, .13, .30, .52, .76)] if not 0 < peak < .2 else [.03, .14, .30, .52, .76]
        if peak > .2:
            moments = [.10, peak + .03, peak + .13, peak + .32, peak + .55]
        for row in (0, 1):
            for o in bpy.data.objects:
                if o.type == "MESH":
                    o.hide_render = (o == card) == (row == 0)
            if row and name == "shield_impact":
                cam.location = (0, -4.6 * R, 0)
                cam.rotation_euler = (math.pi / 2, 0, 0)
            for i, m in enumerate(moments):
                sc.frame_set(round(1 + m * (last - 1)))
                sc.render.filepath = os.path.join(TEMP, f"m{row}{i}.png")
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(sc.render.filepath)
                w, h = img.size
                px = np.zeros(w * h * 4, np.float32)
                img.pixels.foreach_get(px)
                tiles[row, i] = px.reshape(h, w, 4)
                bpy.data.images.remove(img)
        sheet = np.concatenate([np.concatenate([tiles[row, i] for i in range(5)], 1) for row in (1, 0)], 0)
        save_png(os.path.join(RENDERS, f"explosion_{name}.png"), sheet)


def films(names):
    for name in names:
        k = KINDS[name]
        sc, cam, card, last = stage(name, k)
        sc.render.resolution_x, sc.render.resolution_y = (640, 360) if DRAFT else (1280, 720)
        cam.data.lens = 35
        card.hide_render = name == "shield_impact"       # mesh and sheet show the same light: one or the other
        sc.eevee.taa_render_samples = 8
        for lamp in bpy.data.lights:             # shadow maps of hundreds of see-through cards take most of the time and show nothing
            lamp.use_shadow = False
        sc.world.probe_resolution = "128"
        sc.frame_start, sc.frame_end = 1, last + 8
        sc.render.image_settings.file_format = "FFMPEG"
        ff = sc.render.ffmpeg
        ff.format, ff.codec, ff.constant_rate_factor, ff.ffmpeg_preset, ff.gopsize = "MPEG4", "H264", "HIGH", "GOOD", 15
        sc.render.filepath = os.path.join(VIDEO, f"explosion_{name}.mp4")
        began = time.time()
        bpy.ops.render.render(animation=True)
        print("FILM", name, sc.frame_end, f"frames, {time.time() - began:.0f} s", flush=True)


def describe():
    data = dict(about="Sprite sheets are 8 by 8 frames, frame 1 at the top left, reading right then down. PNG, sRGB color, straight alpha, emissive: do not light them. "
                      "size_m is the width of one frame at the size of the mesh version. Mesh clips are all named Explode.", explosions={})
    for name, k in KINDS.items():
        peak = max(k["bursts"], key=lambda b: b[2])[1] if k["bursts"] else 0
        data["explosions"][name] = dict(mesh=name + ".glb", clip="Explode", seconds=k["seconds"], sheet=name + "_sheet.png", columns=8, rows=8, frames=64, frame_px=k["frame"], fps=round(64 / k["seconds"], 1), loop=False,
                                        size_m=2 * k["radius"], blend="alpha, or additive for a brighter look", facing="camera" if name != "shield_impact" else "flat against the shield; -Y in Blender, +Z in glTF, points out toward the shooter",
                                        light=dict(color=[1, .72, .42] if name != "shield_impact" else [.45, .7, 1], peak_at_s=round((peak + .03) * k["seconds"], 2), gone_at_s=round(min(1, peak + .7) * k["seconds"], 2), range_m=k["radius"] * 4))
    with open(os.path.join(OUT, "explosions.json"), "w") as f:
        json.dump(data, f, indent=1)


for d in (OUT, RENDERS, VIDEO):
    os.makedirs(d, exist_ok=True)
chosen = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else list(KINDS)
step = {f for f in ("--sheet", "--mesh", "--render", "--video", "--film") if f in ARGS}
for one in chosen:
    if not step or "--sheet" in step:
        make_sheet(one, KINDS[one])
    if not step or "--mesh" in step:
        make_mesh(one, KINDS[one])
describe()
if not step or "--render" in step:
    pictures(chosen)
if not step or step & {"--video", "--film"}:
    films(chosen)
print("EXPLOSIONS OK")
