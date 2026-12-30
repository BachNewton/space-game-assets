"""Builds the four shared nebulae: a seamless sky texture each, and a fly-through set of soft cloud cards.

    python ..\\tools\\run_blender.py build_nebulae.py [--only emission,reflection,dark,remnant] [--draft] [--sky] [--cards] [--render]

--resume <folder> keeps finished card pictures there and stops after 70 s; run it again to go on.

--sky, --cards and --render each do just that step. Without them all three run. Every nebula is a real 3D cloud of
gas and dust, defined by one function and lit by its own stars. The sky looks at that cloud from outside, and each
card is a picture of the part of the cloud around it, so the two match.
"""
import math
import os
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, RENDERS = os.path.join(HERE, "nebulae"), os.path.join(HERE, "renders")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
TEMP = tempfile.mkdtemp()
NAMES = ("emission", "reflection", "dark", "remnant")
rgb = lambda *c: np.array(c, np.float32)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
length = lambda v: np.sqrt((v * v).sum(-1))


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
fbm = lambda p, seed, octaves, gain=.5: FIELD.run("smooth", p, seed, octaves, gain) * 1.35
threads = lambda p, seed, octaves, gain=.55: FIELD.run("ridged", p, seed, octaves, gain)
warped = lambda p, seed, amount, freq=1.3, octaves=2: p + amount * FIELD.run("vector", p * freq, seed, octaves, .5)


# ---------------------------------------------------------------- the four clouds, each about 1 in radius
class Cloud:
    """gas(p, detail) gives light-giving gas and dust at points p. shine() colors it from the light that reaches it."""
    stars = [((0, 0, 0), 1.0, (1, 1, 1))]        # position, brightness, color
    smother = 4.0                                # how strongly dust blocks light
    exposure = 1.0
    back = dict(count=26000, glow=(.010, .012, .020), band=.5)

    def light(self):
        """Star light reaching each cell of a coarse grid, dimmed by the dust in between."""
        n = 56 if DRAFT else 84
        self.n, s = n, np.linspace(-1.15, 1.15, n, dtype=np.float32)
        grid = np.stack(np.meshgrid(s, s, s, indexing="ij"), -1).reshape(-1, 3)
        dust = self.gas(grid, 4)[1].reshape(n, n, n)
        lit = []
        for pos, power, _ in self.stars:
            total, steps = np.zeros(len(grid), np.float32), 26
            ray = rgb(*pos) - grid
            for k in range(steps):
                total += self.look(dust, grid + ray * ((k + .5) / steps))
            thick = total * length(ray) / steps
            fall = power / (length(ray) ** 2 + .035)
            lit.append((np.exp(-thick * self.smother), fall))
        self.lamp = self.lights(lit).astype(np.float32).reshape(n, n, n, -1)

    def lights(self, lit):
        """What each grid cell keeps: here, the total light that arrives."""
        return sum(t * f for t, f in lit)

    def look(self, grid, p):
        """Trilinear lookup of a grid with any number of channels."""
        n = self.n
        x = np.clip((p + 1.15) / 2.3 * (n - 1), 0, n - 1.001).astype(np.float32)
        i = x.astype(np.int32)
        f = x - i.astype(np.float32)
        flat, out, base = grid.reshape(n ** 3, -1), 0, (i[:, 0] * n + i[:, 1]) * n + i[:, 2]
        for a in (0, 1):
            for b in (0, 1):
                w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1])
                k = base + (a * n + b) * n
                out = out + (flat[k] * (1 - f[:, 2:]) + flat[k + 1] * f[:, 2:]) * w[:, None]
        return out if out.shape[1] > 1 else out[:, 0]


class Emission(Cloud):
    """A star nursery: young hot stars have blown a cavity in the cloud and set its walls glowing."""
    stars = [((.06, -.02, .10), .34, (.80, .90, 1)), ((-.12, .05, .02), .16, (.85, .93, 1)), ((.17, .08, -.06), .10, (.9, .95, 1))]
    smother, exposure = 5.0, .60
    back = dict(count=24000, glow=(.012, .009, .012), band=.55)

    def gas(self, p, detail):
        low = fbm(p * 1.7, 100, 2)
        q = warped(p, 110, .24)
        body, web = fbm(q * 2.3, 140, detail), threads(q * 2.4, 160, detail)
        r = length(p * rgb(.92, 1.02, 1.30)) + .34 * low
        env = smooth(1.02, .22, r + .22 * body - .16 * web)
        d = length(p - rgb(.05, 0, .06)) + .15 * low + .13 * body
        hollow = smooth(.12, .36, d)
        wall = np.exp(-((d - .39) / .075) ** 2)
        gas = env * np.exp(2.1 * body + 3.4 * (web - .42)) * (.05 + .75 * hollow + 1.1 * wall)
        clump = np.clip(1.25 * fbm(q * 2.9 + 7, 180, detail) + .9 * web - .50, 0, 2)
        return np.minimum(gas, 6), .16 * gas + (4.6 * clump + 5 * np.clip(web - .60, 0, 1)) * env * (.06 + hollow), low

    def shine(self, p, gas, dust, low):
        reach = self.look(self.lamp, p)
        hot = np.clip(np.log2(reach + .02) / 7 + .62, 0, 1)
        c = np.stack([np.interp(hot, (0, .30, .52, .72, .90, 1), ch) for ch in
                      ((.34, .80, 1.0, .95, .40, .35), (.035, .060, .115, .36, .78, .85), (.022, .040, .100, .30, .80, 1.0))], 1).astype(np.float32)
        return c * (gas * (reach ** .60 * 1.7 + .02))[:, None]


class Reflection(Cloud):
    """Cold dust combed into streaks, lit blue by a loose cluster passing through it."""
    stars = [((.10, -.10, .12), .30, (.62, .78, 1)), ((-.30, .06, -.05), .20, (.60, .76, 1)), ((.42, .12, -.18), .14, (.66, .80, 1)),
             ((-.06, .22, .40), .11, (.70, .82, 1)), ((-.50, -.12, .26), .09, (.75, .85, 1)), ((.14, -.02, -.36), .07, (1, .80, .55))]
    smother, exposure = 2.6, .62
    back = dict(count=30000, glow=(.008, .011, .020), band=.35)
    ALONG = np.array(Quaternion((.2, 1, .35), .62).to_matrix(), np.float32)

    def gas(self, p, detail):
        low = fbm(p * 1.4 + 3, 200, 2)
        env = smooth(1.0, .12, length(p * rgb(.88, 1.0, 1.22)) + .38 * low)
        far = length(p)                          # thins out in uneven wisps, all gone before the edge of the space that is drawn
        env = env * smooth(1.02, .50, far + .42 * fbm(warped(p, 215, .3) * rgb(1.6, 2.6, 2.6), 220, 4)) * smooth(1.10, .84, far)
        q = warped(p, 210, .26, 1.1) @ self.ALONG
        streak = threads(q * rgb(.9, 3.4, 4.2), 240, detail, .62)
        veil = fbm(q * rgb(1.3, 2.6, 2.6), 260, detail)
        gas = np.minimum(env * np.exp(1.9 * veil + 4.2 * (streak - .44)) * .8, 6)
        return gas, gas * .45 + env * 4.2 * np.clip(1.2 * fbm(q * 2.2 + 9, 280, detail) + .5 * streak - .45, 0, 2), low

    def shine(self, p, gas, dust, low):
        return (self.look(self.lamp, p) * 1.55 + rgb(.020, .016, .018)) * gas[:, None]

    def lights(self, lit):
        out = 0
        for (through, fall), (_, _, col) in zip(lit, self.stars):
            tint = rgb(*col) ** 3.0 * np.stack([.40 + .5 * (1 - through), .62 + 0 * through, .55 + .45 * through], 1)
            out = out + tint * (through * fall ** .62)[:, None]
        return out


class Dark(Cloud):
    """Dust so thick that it hides the stars. A bright field lies behind, and one side catches a sun's light."""
    stars = [((-.12, .98, .72), 1.5, (1, .72, .45))]
    smother, exposure = 3.4, 1.5
    back = dict(count=95000, glow=(.060, .046, .042), band=.9)

    def gas(self, p, detail):
        low = fbm(p * 1.3 + 5, 300, 2)
        q = warped(p, 310, .24)
        # two leaning columns joined at the foot, and a detached knot
        def column(a, b, r0, r1):
            a, b = rgb(*a), rgb(*b)
            t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            return length(q - a - t[:, None] * (b - a)) / (r0 + (r1 - r0) * t)
        near = np.minimum(np.minimum(column((-.10, .1, -.95), (-.26, -.05, .52), .42, .17), column((.12, 0, -.95), (.44, .06, .16), .40, .13)),
                          np.minimum(column((.02, .15, .60), (.20, .12, .72), .13, .08), column((-.9, .2, -.86), (.95, .1, -.80), .25, .22)))
        body, web = fbm(q * 2.8, 340, detail), threads(q * 3.0, 360, detail)
        edge = near + .50 * body - .42 * (web - .3)
        dust = smooth(1.12, .55, edge) * (1.6 + 2.5 * np.clip(web, 0, 1))
        haze = smooth(2.1, .8, near + .5 * body) * np.clip(web - .16 + .3 * body, 0, 1) * smooth(1.05, .7, length(p))
        fade = smooth(1.10, .80, length(p * rgb(1, 1, .98)))
        return dust * fade + .20 * haze, (dust * 4.2 + .32 * haze) * fade, low

    def shine(self, p, gas, dust, low):
        rim = self.look(self.lamp, p)
        c = np.stack([1.0 * rim + .010, .40 * rim + .007, .17 * rim + .008], 1)
        return (c * (gas * .95)[:, None]).astype(np.float32)


class Remnant(Cloud):
    """What a dead star threw off, thousands of years on: a torn, glowing web around its spinning core."""
    stars = [((0, 0, 0), .10, (.72, .82, 1))]
    smother, exposure = .5, 2.3
    back = dict(count=27000, glow=(.009, .010, .017), band=.45)

    def gas(self, p, detail):
        low = fbm(p * 1.6 + 2, 400, 3)
        r = length(p * rgb(.96, 1.05, 1.08))
        q = warped(p, 410, .13, 2.2)
        front = .80 + .13 * low
        x = (r - front) / np.where(r > front, .045, .13)
        web = threads(q * 2.7, 440, detail, .66)
        fine = threads(q * 6.1 + 4, 460, max(2, detail - 2), .6)
        patchy = smooth(-.55, .55, fbm(p * 1.5 + 8, 480, 2)) * .85 + .15
        shell = np.exp(-x * x) * patchy
        strands = np.clip(web - .40, 0, 1) ** 1.8 * 22 + np.clip(fine - .50, 0, 1) ** 1.6 * 8
        inner = np.exp(-((r - .46) / .22) ** 2) * np.clip(web - .46, 0, 1) ** 1.6 * 10 * patchy
        core = np.exp(-(r / .26) ** 2) * (.10 + .5 * np.clip(fine, 0, 1))
        self_x = np.clip(x * .5 + .5, 0, 1)
        return shell * (strands + .05) + inner + core, .10 * shell * strands + .12 * inner, np.stack([self_x, inner, core, shell * strands], 1)

    def shine(self, p, gas, dust, more):
        x, inner, core, shell = more.T
        c = mix3(rgb(1.0, .075, .050), rgb(.045, .62, .72), smooth(.25, .75, x + .25 * fbm(p * 4, 499, 1)))
        glow = c * (shell * 1.25)[:, None] + c * (np.maximum(gas - shell - inner - core, 0) * .7)[:, None]
        return glow + rgb(1.0, .30, .07) * inner[:, None] * .62 + rgb(.20, .27, 1.0) * core[:, None] * 1.4


mix3 = lambda a, b, t: a + (b - a) * t[:, None]
CLOUDS = dict(emission=Emission, reflection=Reflection, dark=Dark, remnant=Remnant)
REDDEN = rgb(.72, 1.0, 1.30)                     # dust stops blue light first
AWAY = dict(emission=1.42, reflection=1.40, dark=1.18, remnant=1.75)    # distance from the eye to the cloud's center


def march(cloud, o, d, t0, t1, steps, detail, window=None):
    """Adds up light front to back along rays. Returns light and what share of the background still shows (per color)."""
    out, through = np.zeros((len(o), 3), np.float32), np.ones((len(o), 3), np.float32)
    dt = (t1 - t0) / steps
    shift = np.random.default_rng(1).uniform(.42, .58, len(o)).astype(np.float32)
    for k in range(steps):
        p = o + d * (t0 + dt * (k + shift))[:, None]
        live = np.nonzero(length(p) < 1.12)[0]
        live = live[through[live, 1] > .012]
        if not len(live):
            continue
        p = p[live]
        if window is not None:
            some = window(p, live) > .004
            live, p = live[some], p[some]
            if not len(live):
                continue
        gas, dust, low = cloud.gas(p, detail)
        if window is not None:
            w = window(p, live)
            gas, dust = gas * w, dust * w
        on = np.nonzero(gas + dust > .002)[0]
        if not len(on):
            continue
        live, h = live[on], (dt[live] if np.ndim(dt) else dt)
        h = h[on] if np.ndim(h) else h
        glow = cloud.shine(p[on], gas[on], dust[on], low[on])
        tau = np.exp(-(dust[on] * h * cloud.smother)[:, None] * REDDEN)
        out[live] += through[live] * glow * (h[:, None] if np.ndim(h) else h) * 6
        through[live] *= tau
    return out, through


def tone(x):
    """Film-like curve that keeps the hue of bright gas instead of bleaching it."""
    peak = x.max(-1, keepdims=True)
    k = (1 - np.exp(-peak)) / np.maximum(peak, 1e-6)
    y = x * k
    white = np.clip((peak - 1.6) / 6, 0, .55)
    return y + (k * peak - y) * white


to_srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)


def save_png(path, px):
    """8-bit PNG with a little dither, so dark gradients don't band."""
    h, w = px.shape[:2]
    full = np.ones((h, w, 4), np.float32)
    full[..., :px.shape[2]] = px
    full[..., :3] += np.random.default_rng(0).uniform(-.5, .5, (h, w, 1)) / 255
    img = bpy.data.images.new(os.path.basename(path)[:-4], w, h, alpha=px.shape[2] == 4)
    img.alpha_mode = "STRAIGHT" if px.shape[2] == 4 else "NONE"
    img.pixels.foreach_set(np.clip(full, 0, 1).ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


# ---------------------------------------------------------------- sky
def directions(W, rows):
    """Equirectangular: the middle of the picture looks along +X, up is +Z, and the picture reads correctly from inside."""
    H = W // 2
    lon = -((np.arange(W) + .5) / W - .5) * 2 * math.pi
    lat = ((np.asarray(rows) + .5) / H - .5) * math.pi
    lat, lon = np.meshgrid(lat, lon, indexing="ij")
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1).astype(np.float32)


def star_layer(W, back, seed):
    """Thousands of distant stars, drawn round at any latitude."""
    H, r = W // 2, np.random.default_rng(seed)
    n = back["count"]
    d = r.normal(size=(n * 3, 3))
    d /= length(d)[:, None]
    pole = rgb(.25, .42, .87)
    share = np.exp(-((d @ (pole / length(pole))) / .30) ** 2)
    d = d[r.uniform(size=len(d)) < (1 - back["band"]) * .5 + back["band"] * share][:n]
    n = len(d)
    bright = np.minimum(.055 * r.uniform(size=n) ** -.62, 5)
    heat = r.beta(2, 2, n)
    col = np.stack([np.interp(heat, (0, .4, 1), ch) for ch in ((1, 1, .62), (.62, .93, .78), (.36, .82, 1))], 1)
    sky = np.zeros((H, W, 3), np.float32)
    u, v = (.5 - np.arctan2(d[:, 1], d[:, 0]) / (2 * math.pi)) * W - .5, (np.arcsin(d[:, 2]) / math.pi + .5) * H - .5
    wide = 1 / np.maximum(np.cos(np.arcsin(d[:, 2])), .02)
    s = W / 4096
    for group, rad in ((bright < .5, 2), (bright >= .5, 6)):
        g = np.nonzero(group)[0]
        sig = (.62 + .22 * np.minimum(bright[g], 4)) * max(s, .5)
        for dy in range(-rad, rad + 1):
            y = np.floor(v[g]).astype(int) + dy
            ok = (y >= 0) & (y < H)
            reach = np.minimum(np.ceil(rad * wide[g]).astype(int), W // 2 - 1)
            for dx in range(-int(min(reach.max(), 60)), int(min(reach.max(), 60)) + 1):
                m = ok & (np.abs(dx) <= reach)
                if not m.any():
                    continue
                k = g[m]
                x = np.floor(u[k]).astype(int) + dx
                far = ((x - u[k]) / wide[k]) ** 2 + (y[m] - v[k]) ** 2
                np.add.at(sky, (y[m], x % W), (np.exp(-far / (2 * sig[m] ** 2)) * bright[k])[:, None] * col[k])
    return sky


def enlarge(img, times):
    """Doubles an equirectangular picture with a sharp (Catmull-Rom) filter that wraps left to right."""
    if times == 1:
        return img
    for axis in (0, 1):
        at = lambda k: np.roll(img, -k, 1) if axis else img[np.clip(np.arange(len(img)) + k, 0, len(img) - 1)]
        near = (at(-2) * -.0234 + at(-1) * .2266 + at(0) * .8672 + at(1) * -.0703)     # a quarter pixel to either side
        far = (at(2) * -.0234 + at(1) * .2266 + at(0) * .8672 + at(-1) * -.0703)
        out = np.stack([near, far], axis + 1)
        img = out.reshape(img.shape[0] * (1 if axis else 2), img.shape[1] * (2 if axis else 1), 3)
    return img


def make_sky(name, cloud):
    W = 1024 if DRAFT else 4096
    H, G, steps, detail = W // 2, 1 if DRAFT else 2, 40 if DRAFT else 64, 5 if DRAFT else 7
    back, away = cloud.back, AWAY[name]
    center = rgb(away, 0, 0)
    gas, clear = np.zeros((H // G, W // G, 3), np.float32), np.ones((H // G, W // G, 3), np.float32)
    stars = star_layer(W, back, 77 + len(name))
    pole = rgb(.25, .42, .87) / length(rgb(.25, .42, .87))

    def work(job):
        y0, x0 = job
        d = directions(W // G, range(y0, min(y0 + 256, H // G)))[:, x0:x0 + 512]
        shape = d.shape[:2]
        d = d.reshape(-1, 3)
        far = fbm(d * 3.1, 900, 6)
        lane = threads(d * 2.3 + 5, 920, 5)
        band = np.exp(-((d @ pole + .10 * far) / .24) ** 2) * back["band"]
        veil = np.clip(1.05 - 1.1 * band * np.clip(lane + .5 * far - .15, 0, 1) * 1.4, .1, 1)
        c = rgb(*back["glow"]) * (.30 + (1.6 * band + .25 * np.clip(far, 0, 1)) * 1.4)[:, None] * veil[:, None]
        if name == "dark":                       # a glowing wall of thin gas far behind the dust
            wall = np.clip(.55 + .6 * fbm(warped(d * 2.2, 940, .4), 950, 6), 0, 2) * smooth(.45, .98, d[:, 0])
            c += (rgb(.17, .055, .045) * wall[:, None] ** 1.5 + rgb(.018, .045, .052) * (np.clip(threads(d * 3.7, 960, 6) - .25, 0, 1) * smooth(.45, .98, d[:, 0]))[:, None] * 2.2)
        see = np.repeat(veil[:, None] ** 2, 3, 1)
        b = d @ center
        gap = b * b - (away * away - 1.12 ** 2)
        hit = np.nonzero((gap > 0) & (b > 0))[0]
        if len(hit):
            half = np.sqrt(gap[hit])
            glow, through = march(cloud, np.tile(-center, (len(hit), 1)), d[hit], np.maximum(b[hit] - half, .02), b[hit] + half, steps, detail)
            c[hit] = c[hit] * through + glow * cloud.exposure * .5
            see[hit] *= through
        gas[y0:y0 + 256, x0:x0 + 512], clear[y0:y0 + 256, x0:x0 + 512] = c.reshape(*shape, 3), see.reshape(*shape, 3)

    for y0 in range(0, H // G, 256):
        for x0 in range(0, W // G, 512):
            work((y0, x0))
    out = np.maximum(enlarge(gas, G), 0) + stars * np.clip(enlarge(clear, G), 0, 1)
    dirs = directions(W, range(H))
    for pos, power, col in cloud.stars if name != "dark" else ():                  # the cloud's own stars, with a soft glow
        at = center + rgb(*pos)
        d = at / length(at)
        _, t = march(cloud, -center[None], d[None], np.array([.02], np.float32), np.array([length(at) - .03], np.float32), 60, 5)
        ang = np.arccos(np.clip(dirs @ d, -1, 1))
        px = math.pi / 2048
        size = (2.0 + 9 * power ** .5) * px if name != "remnant" else 3.2 * px
        shape = 9 * np.exp(-(ang / size) ** 2) + .55 / (1 + (ang / (size * 1.5)) ** 2) ** 1.35 * np.exp(-ang / (size * 13))
        out += (shape * np.clip(t[0].mean() * 1.3, .25, 1))[..., None] * (rgb(*col) * .8 + .2)
    save_png(os.path.join(OUT, name + "_sky.png"), to_srgb(tone(out * 1.15)))
    seam = np.abs(out[:, 0] - out[:, -1]).mean() / max(1e-9, np.abs(out[:, 1:] - out[:, :-1]).mean())
    print(f"SKY {name} {W}x{H}, seam step / typical step = {seam:.2f}", flush=True)


# ---------------------------------------------------------------- fly-through cards
SPAN = 6000.0                                    # radius of the fly-through set in meters
COLS, ROWS = 8, 4


def places(name):
    """Card centers and sizes: an even scatter through the cloud, denser where there is gas."""
    r = np.random.default_rng(len(name) + 40)
    cloud, spots = CLOUDS[name](), []
    p = r.uniform(-.92, .92, (60000, 3)).astype(np.float32)
    p = p[length(p) < .95]
    gas, dust, _ = cloud.gas(p, 3)
    weight = np.clip(gas + .25 * dust, 0, 1.5)
    apart, order = .34, np.argsort(-weight * r.uniform(.35, 1, len(p)))
    while len(spots) < COLS * ROWS:
        for i in order:
            if weight[i] > .05 and all(length(p[i] - q) > apart for q in spots):
                spots.append(p[i])
                if len(spots) == COLS * ROWS:
                    break
        apart *= .92
    return np.array(spots), r.uniform(.34, .50, len(spots))


def make_cards(name, cloud):
    G = 1 if DRAFT else 2                        # as with the sky, gas is worked out at half size and enlarged
    T = 128 if DRAFT else 512
    steps, detail = 16 if DRAFT else 20, 5 if DRAFT else 6
    centers, sizes = places(name)
    sheet = np.zeros((ROWS * T, COLS * T, 4), np.float32)

    def work(k):
        t = T // G
        s = ((np.arange(t) + .5) / t * 2 - 1).astype(np.float32)
        z, x = np.meshgrid(s, s, indexing="ij")
        c, size = centers[k], float(sizes[k])
        o = np.stack([x.ravel() * size, np.full(t * t, -size, np.float32), z.ravel() * size], 1) + c
        d = np.tile(rgb(0, 1, 0), (t * t, 1))
        ragged = np.clip(.20 * fbm(np.stack([x.ravel(), z.ravel(), np.full(t * t, k * 3.1, np.float32)], 1) * 2.2, 800, 4), -.05, .3)
        out = np.hypot(x, z).ravel() + ragged    # distance from the middle, with a ragged outline
        flat = smooth(.93, .38, out)
        glow, through = march(cloud, o, d, 0.0, 2 * size, steps, detail, lambda p, live: flat[live] * smooth(1, .3, np.abs(p[:, 1] - c[1]) / size))
        glow, through = (np.maximum(enlarge(v.reshape(t, t, 3), G), 0).reshape(-1, 3) for v in (glow, through))
        c = tone(glow * cloud.exposure * dict(emission=.24, reflection=.15, dark=.80, remnant=.36)[name])
        fade = enlarge(np.repeat(smooth(.96, .20, out), 3).reshape(t, t, 3), G)[..., 0].ravel()
        a = np.clip(np.maximum(1 - through.mean(1), c.max(1)), 0, 1)
        color = c / np.maximum(a, 1e-4)[:, None]
        return k, np.concatenate([to_srgb(np.clip(color, 0, 1)), np.clip(a * fade, 0, 1)[:, None]], 1).reshape(T, T, 4)

    keep = ARGS[ARGS.index("--resume") + 1] if "--resume" in ARGS else None
    began = time.time()
    for k in range(COLS * ROWS):
        done = os.path.join(keep, f"{name}_{k:02d}.npy") if keep else ""
        if keep and os.path.exists(done):
            px = np.load(done)
        elif keep and time.time() - began > 70:
            print(f"CARDS {name}: {k} of {COLS * ROWS} pictures done, run again to go on", flush=True)
            return
        else:
            px = work(k)[1]
            if keep:
                np.save(done, px)
        y, x = k // COLS * T, k % COLS * T
        sheet[y:y + T, x:x + T] = px
    path = os.path.join(TEMP, name + "_cards.png")
    save_png(path, sheet)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    link = lambda n, me, parent=None: (lambda o: (bpy.context.collection.objects.link(o), setattr(o, "parent", parent), o)[2])(bpy.data.objects.new(n, me))
    img = bpy.data.images.load(path)
    img.pack()
    mat = glow_material(f"{name}_gas", img)
    root = link(f"Nebula_{name}", None)
    r = np.random.default_rng(9)
    jobs = [(k, centers[k], sizes[k], 0.0) for k in range(len(centers))]
    for k in range(COLS * ROWS):                 # smaller copies between them add depth up close
        i = int(r.integers(COLS * ROWS))
        p = centers[i] + r.normal(size=3) * .16
        if length(p) < .98:
            jobs.append((i, p, sizes[i] * r.uniform(.40, .62), r.uniform(0, 6.28)))
    for number, (k, at, size, spin) in enumerate(jobs, 1):
        n, verts, faces, uvs = 6, [], [], []
        for j in range(n + 1):
            for i in range(n + 1):
                x, z = i / n * 2 - 1, j / n * 2 - 1
                verts.append((x * size * SPAN, .16 * (x * x + z * z) * size * SPAN, z * size * SPAN))       # slightly dished
        for j in range(n):
            for i in range(n):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                faces.append([b * (n + 1) + a for a, b in q])
                uvs += [((k % COLS + a / n) / COLS, (k // COLS + b / n) / ROWS) for a, b in q]
        me = bpy.data.meshes.new(f"Card_{number:02d}")
        me.from_pydata(verts, [], faces)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
        me.materials.append(mat)
        o = link(f"Card_{number:02d}", me, root)
        o.location, o.rotation_euler = [float(v) * SPAN for v in at], (0, spin, 0)
    for i, (pos, power, col) in enumerate(cloud.stars if name != "dark" else (), 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=SPAN * (.002 + .005 * power ** .5), location=[v * SPAN for v in pos])
        o = bpy.context.object
        o.name, o.parent = f"Star_{i:02d}", root
        o.data.materials.append(plain_glow(f"{name}_star_{i:02d}", col, 40))
        for f in o.data.polygons:
            f.use_smooth = True
    bpy.ops.object.select_all(action="SELECT")
    glb = os.path.join(OUT, name + "_flythrough.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_apply=True, export_animations=False)
    print(f"CARDS {name}: {len(jobs)} cards, {sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == 'MESH' for p in o.data.polygons)} tris, {os.path.getsize(glb) / 1e6:.1f} MB", flush=True)


def glow_material(name, img):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0, 0, 0, 1), 1
    b.inputs["Specular IOR Level"].default_value = 0
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Emission Strength"].default_value = 1
    m.surface_render_method = "BLENDED"
    return m


def plain_glow(name, col, power):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*col, 1), power
    return m


# ---------------------------------------------------------------- pictures
def stage(name, turn=0.0, strength=1.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16 if DRAFT else 48
    sc.render.resolution_x, sc.render.resolution_y = (800, 450) if DRAFT else (1600, 900)
    sc.view_settings.view_transform = "Standard"     # the sky is already toned, so show its real colors
    sc.world = bpy.data.worlds.new("Space")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    env, at, co = nt.nodes.new("ShaderNodeTexEnvironment"), nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    env.image = bpy.data.images.load(os.path.join(OUT, name + "_sky.png"))
    at.inputs["Rotation"].default_value = (0, 0, turn)
    nt.links.new(co.outputs["Generated"], at.inputs["Vector"])
    nt.links.new(at.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = strength
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start, cam.data.clip_end = 1, 1e5
    sc.use_nodes = True                                  # bloom around the bright stars, as a game would add
    nt = sc.node_tree
    nt.nodes.clear()
    a, g, out = (nt.nodes.new(n) for n in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
    g.glare_type = "BLOOM"
    for n, v in (("Threshold", 1.5), ("Strength", 1.0), ("Size", .5)):
        g.inputs[n].default_value = v
    nt.links.new(a.outputs[0], g.inputs[0])
    nt.links.new(g.outputs[0], out.inputs[0])
    return sc, cam


def aim(cam, loc, target, lens):
    cam.location, cam.data.lens = loc, lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def rock(sc, name, loc, scale, turn, sun, color, power):
    path = os.path.join(HERE, "asteroids", name + ".glb")
    if not os.path.exists(path):
        return
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = set(bpy.data.objects) - old
    for o in new:
        o.hide_render = o.type == "MESH" and not o.name.split(".")[0].endswith("_LOD0")
        if o.parent is None:
            o.rotation_mode = "XYZ"
            o.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(turn, 4, (.4, .5, .8)) @ Matrix.Scale(scale, 4)
    lamp = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    lamp.data.energy, lamp.data.color = power, color
    lamp.rotation_euler = Vector(sun).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(lamp)


SCENES = {                                       # foreground rock: asset, place, scale, turn, light from, light color, power
    "emission": ("rocky_shard", (260, 96, -46), .75, 2.1, (.8, -.4, .45), (1, .55, .50), 5),
    "reflection": ("ice_shard", (260, -98, -44), 3.6, .6, (.9, .15, .4), (.55, .75, 1), 4),
    "dark": ("carbon_rubble", (260, -100, -50), 1.0, 1.0, (.3, 1, .45), (1, .70, .45), 9),
    "remnant": ("metal_cleft", (300, 112, -54), .52, .4, (.85, -.5, .1), (.65, .80, 1), 4)}


def pictures(name):
    sc, cam = stage(name)
    aim(cam, (0, 0, 0), (100, 0, 0), dict(emission=17, reflection=17, dark=17, remnant=21)[name])
    rock(sc, *SCENES[name])
    sc.render.filepath = os.path.join(RENDERS, f"nebula_{name}.png")
    bpy.ops.render.render(write_still=True)

    sc, cam = stage(name, math.radians(140), .8)         # inside the cards, with the calm side of the sky behind
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + "_flythrough.glb"))
    eye = Vector(dict(emission=(300, -6900, 500), reflection=(-500, -6400, -300), dark=(300, -7600, -900), remnant=(900, -5200, 700))[name])
    target = Vector(dict(emission=(200, 0, 300), reflection=(0, 0, 200), dark=(200, 0, -700), remnant=(-300, 0, 0))[name])
    aim(cam, eye, target, 24)
    for o in bpy.data.objects:                           # what the game should do: turn each card to the camera
        if o.name.startswith("Card_"):
            o.rotation_mode = "QUATERNION"
            p = o.matrix_world.translation
            o.rotation_quaternion = (o.parent.matrix_world.to_quaternion().inverted() @ (eye - p).to_track_quat("-Y", "Z"))
    sc.render.filepath = os.path.join(RENDERS, f"nebula_{name}_inside.png")
    bpy.ops.render.render(write_still=True)


os.makedirs(OUT, exist_ok=True)
os.makedirs(RENDERS, exist_ok=True)
every = not any(f in ARGS for f in ("--sky", "--cards", "--render"))
for one in ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else NAMES:
    began, one_cloud = time.time(), CLOUDS[one]()
    if every or "--sky" in ARGS or "--cards" in ARGS:
        one_cloud.light()
    if every or "--sky" in ARGS:
        make_sky(one, one_cloud)
    if every or "--cards" in ARGS:
        make_cards(one, one_cloud)
    print(f"{one} built in {time.time() - began:.0f} s", flush=True)
    if every or "--render" in ARGS:
        pictures(one)
print("NEBULAE OK")
