"""Builds the planet without a sun as a world like the others: its globe, its moon, and two places to land.

    python build_rogue_planet.py globe moon crack dark     writes to shared/sky/anomalies/rogue_planet/

The globe is worked out from the same formulas and numbers as sky/anomalies/rogue_planet.glsl, so cracks and snow lie where the shader draws them. Needs torch, not Blender.
"""
import io
import json
import math
import os
import struct
import sys

import numpy as np
import torch
from scipy.spatial import cKDTree
from scipy import ndimage as ndi
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import world_detail as wd  # noqa: E402

SKY = os.path.join(HERE, "sky", "anomalies")
OUT = os.path.join(SKY, "rogue_planet")
N = json.load(open(os.path.join(SKY, "anomalies.json"), encoding="utf-8"))["anomalies"]["rogue_planet"]
U = N["uniforms"]
RADIUS_KM = N["unit_m"] / 1000
DEV = "cuda" if torch.cuda.is_available() else "cpu"
T = lambda *a: torch.tensor(a, dtype=torch.float32, device=DEV)
mix = lambda a, b, t: a + (b - a) * t
dot = lambda a, b: (a * b).sum(-1)


def smoothstep(a, b, x):
    t = ((x - a) / (b - a)).clamp(0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- the shader's functions, line by line
def levels():
    a = torch.from_numpy(np.fromfile(os.path.join(HERE, "nebulae", "volumes", "detail.raw"), np.uint8).reshape(128, 128, 128, 2).astype(np.float32) / 255).to(DEV)
    out = [a]
    while out[-1].shape[0] > 1:
        b = out[-1]
        out.append(sum(b[i::2, j::2, k::2] for i in (0, 1) for j in (0, 1) for k in (0, 1)) / 8)
    return out


MIPS = levels()
NEAR = [a.cpu() for a in MIPS]                                                 # small sums are faster without the graphics card


def look_up(m, uvw):
    m = m if uvw.device == m.device else NEAR[7 - int(math.log2(m.shape[0]))]
    n = m.shape[0]
    q = uvw * n - .5
    i = torch.floor(q)
    f, i, out = q - i, i.long(), 0
    for c in range(8):
        o = torch.tensor([c & 1, c >> 1 & 1, c >> 2 & 1], device=uvw.device)
        w = torch.where(o.bool(), f, 1 - f).prod(-1, keepdim=True)
        j = (i + o) % n
        out = out + w * m[j[..., 2], j[..., 1], j[..., 0]]
    return out


def noise(p, size, pixel):
    lod = min(max(math.log2(pixel / size * 128), 0), 7)
    a = int(lod)
    r = look_up(MIPS[a], p / size)
    r = r if lod == a else mix(r, look_up(MIPS[a + 1], p / size), lod - a)
    return r[..., 0], r[..., 1]


def rift(n, px):
    (ax, ay), (bx, by), (cx, cy), (fx, fy) = noise(n, 1.9, px), noise(n, .47, px), noise(n + .3, .12, px), noise(n, .031, px)
    best, warm = torch.full_like(ax, 1e3), torch.zeros_like(ax)
    for k in range(2):
        axis, mid = T(*U["uRifts"][2 * k][:3]), T(*U["uRifts"][2 * k + 1][:3])
        half, heat = U["uRifts"][2 * k][3], U["uRifts"][2 * k + 1][3]
        along = torch.atan2(n @ torch.linalg.cross(axis, mid), n @ mid)
        ends = smoothstep(half, half * .72, along.abs() + (bx - .5) * .25)
        off = n @ axis + (ax - .5) * .34 + (bx - .5) * .10 + (cx - .5) * .030 + (fx - .5) * .008
        zone = torch.exp(-off.abs() / .055) * ends
        w = U["uCracks"][2] * (.30 + 1.5 * smoothstep(.35, .65, by)) * ends + 1e-5
        branch = (cx - .5 + (fx - .5) * .3).abs() / (w * 3.5 * zone ** 3 + 1e-5)
        for x in (off.abs() / w, (off - .030 - .035 * (bx - .3)).abs() / (w * .45), (off + .045 + .05 * (cx - .5)).abs() / (w * .35), branch):
            best = torch.minimum(best, x)
        warm = torch.maximum(warm, zone * heat)
    return best, warm


def skin(n, near, warm, px):
    ax, ay = noise(n, 1.3, px)
    bx, by = noise(n + ax[..., None] * .12, .34, px)
    cx, cy = noise(n + bx[..., None] * .02, .085, px)
    fx, fy = noise(n, .019, px)
    hills, plain = smoothstep(.50, .66, ax * .55 + bx * .45), smoothstep(.58, .40, ax)
    old = smoothstep(.56, .68, ax * .6 + bx * .4)
    v = lambda x: x[..., None]
    col = mix(T(.74, .77, .82), T(.80, .75, .69), v(smoothstep(.35, .65, ay)))
    col = mix(col, T(.30, .19, .14), v((.30 + old * (.15 + .5 * cx) - .5 * plain * bx).clamp(0, 1)))
    col = mix(col, T(.16, .15, .16), v(hills * smoothstep(.50, .66, cx * .6 + fx * .4) * .55)) * v(.80 + .4 * (cx - .3))
    snow = (smoothstep(.10, .24, warm * (.35 + 1.3 * bx) + (cx - .5) * .10) * (1 - smoothstep(.60, .95, warm)) * 1.3).clamp(0, 1)
    col = mix(col * .55, T(1, 1.02, 1.05), v(snow))
    col = mix(col, T(.045, .04, .04), v(smoothstep(5, 1.5, near)))
    return col, hills * (.45 * bx + .40 * cy + .15 * fy) + (1 - plain) * .15 * bx + .03 * cy, snow


def heat(near, grain):
    v = lambda x: x[..., None]
    return T(1, .26, .055) * v(torch.exp(-near * near * 1.6) * (.25 + 1.3 * grain)) + T(1, .72, .30) * v(torch.exp(-near * near * 9) * grain * .9)


# ---------------------------------------------------------------- writing a model
class Model:
    """A small glTF writer: nodes, meshes, materials, pictures."""

    def __init__(self, root, extras=None):
        self.j = dict(asset=dict(version="2.0", generator="build_rogue_planet.py"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name=root, children=[])], meshes=[], materials=[], textures=[], images=[],
                      samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497), dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=33071)], accessors=[], bufferViews=[])
        if extras:
            self.j["nodes"][0]["extras"] = extras
        self.data = bytearray()

    def view(self, raw, target=None):
        while len(self.data) % 4:
            self.data.append(0)
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(raw), **({"target": target} if target else {})))
        self.data += raw
        return len(self.j["bufferViews"]) - 1

    def array(self, a, kind, target):
        a = np.ascontiguousarray(a)
        c = {"float32": 5126, "uint32": 5125, "uint16": 5123, "uint8": 5121}[str(a.dtype)]
        d = dict(bufferView=self.view(a.tobytes(), target), componentType=c, count=len(a), type=kind)
        if kind == "VEC3":
            d.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        if str(a.dtype) == "uint8":
            d["normalized"] = True
        self.j["accessors"].append(d)
        return len(self.j["accessors"]) - 1

    def picture(self, a, name, quality=90, sampler=0):
        b = io.BytesIO()
        Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(b, "JPEG", quality=quality, subsampling=0)
        self.j["images"].append(dict(bufferView=self.view(b.getvalue()), mimeType="image/jpeg", name=name))
        self.j["textures"].append(dict(source=len(self.j["images"]) - 1, sampler=sampler))
        return len(self.j["textures"]) - 1

    def material(self, name, color=None, normal=None, rough=None, glow=None, roughness=1.0, strength=1.0, extras=None, both=False, bend=1.0):
        m = dict(name=name, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=roughness))
        if color is not None:
            m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=color)
        if rough is not None:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = dict(index=rough)
        if normal is not None:
            m["normalTexture"] = dict(index=normal, scale=bend)
        if glow is not None:
            m.update(emissiveTexture=dict(index=glow), emissiveFactor=[1, 1, 1])
            if strength != 1:
                m["extensions"] = dict(KHR_materials_emissive_strength=dict(emissiveStrength=strength))
                self.j["extensionsUsed"] = ["KHR_materials_emissive_strength"]
        if extras:
            m["extras"] = extras
        if both:
            m["doubleSided"] = True
        self.j["materials"].append(m)
        return len(self.j["materials"]) - 1

    def mesh(self, name, parts, parent=0):
        """parts: (positions, normals, uv, triangles, material, colors or None)"""
        out = []
        for p, n, uv, f, m, col in parts:
            a = dict(POSITION=self.array(p.astype(np.float32), "VEC3", 34962), NORMAL=self.array(n.astype(np.float32), "VEC3", 34962), TEXCOORD_0=self.array(uv.astype(np.float32), "VEC2", 34962))
            if col is not None:
                a["COLOR_0"] = self.array((np.clip(np.c_[col, np.ones(len(col))], 0, 1) * 255 + .5).astype(np.uint8), "VEC4", 34962)
            out.append(dict(attributes=a, indices=self.array(f.astype(np.uint16 if len(p) < 65536 else np.uint32).ravel(), "SCALAR", 34963), material=m))
        self.j["meshes"].append(dict(name=name, primitives=out))
        return self.node(name, parent, mesh=len(self.j["meshes"]) - 1)

    def node(self, name, parent=0, **more):
        self.j["nodes"].append(dict(name=name, **more))
        self.j["nodes"][parent].setdefault("children", []).append(len(self.j["nodes"]) - 1)
        return len(self.j["nodes"]) - 1

    def save(self, path):
        self.j["buffers"] = [dict(byteLength=len(self.data))]
        j = json.dumps({k: v for k, v in self.j.items() if v != []}, separators=(",", ":")).encode()
        j += b" " * (-len(j) % 4)
        self.data += b"\0" * (-len(self.data) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(self.data)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(self.data), b"BIN\0") + self.data)
        print("WROTE", os.path.relpath(path, os.path.join(HERE, "..")), f"{os.path.getsize(path) / 2 ** 20:.1f} MiB", flush=True)


def sphere(cols=256):
    """The same ball as the other worlds have: radius 1, north up, longitude from the left edge of the picture"""
    rows = cols // 2
    la, lo = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, rows + 1), np.linspace(-np.pi, np.pi, cols + 1), indexing="ij")
    p = np.stack([np.cos(la) * np.cos(lo), np.sin(la), -np.cos(la) * np.sin(lo)], -1).reshape(-1, 3)
    uv = np.stack([(lo + np.pi) / (2 * np.pi), .5 - la / np.pi], -1).reshape(-1, 2)
    i = np.arange((rows + 1) * (cols + 1)).reshape(rows + 1, cols + 1)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    f = np.r_[np.c_[a, b, c][cols:], np.c_[a, c, d][:-cols]]                    # one triangle each at the poles
    return p, p, uv, f


def directions(w, rows):
    la = (torch.as_tensor(rows, device=DEV, dtype=torch.float32) + .5) / (w // 2) * math.pi - math.pi / 2
    lo = (torch.arange(w, device=DEV) + .5) / w * 2 * math.pi - math.pi
    la, lo = torch.meshgrid(la, lo, indexing="ij")
    return torch.stack([la.cos() * lo.cos(), la.sin(), -la.cos() * lo.sin()], -1)


up = lambda a: a[::-1]                                                         # rows run from the south; a picture starts at the north
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)


def half(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def world(name, radius_km, kind, col, e, ground, rough, glow=None, bend=.030):
    info = dict(kind=kind, radius_km=round(radius_km, 1), ground=f"{name}_ground.jpg")
    nrm = half(wd.relief(e, bend) * .5 + .5) if col.shape[1] > 4096 else wd.relief(e, bend) * .5 + .5
    shine = half(half(np.stack([0 * rough, rough, 0 * rough], -1)))
    for level, most in enumerate((col.shape[1], 2048, 512)):                   # lighter versions of a world have smaller pictures, each more than twice as fine as the screen where it takes over
        def fit(a):
            while a.shape[1] > most:
                a = half(a)
            return a
        m = Model(name)
        mat = m.material(name, m.picture(up(srgb(fit(col))), name + "_color", 90, 1), m.picture(up(fit(nrm)), name + "_normal", 90, 1), m.picture(up(fit(shine)), name + "_rough", 88, 1),
                         m.picture(up(srgb(fit(glow))), name + "_glow", 92, 1) if glow is not None else None, extras=info)
        m.mesh("Surface", [(*sphere(), mat, None)])
        m.save(os.path.join(OUT, name + (f"_LOD{level}" if level else "") + ".glb"))
    Image.fromarray((np.clip(up(half(ground)), 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + "_ground.jpg"), quality=92, subsampling=0)


def globe(w=8192):
    px, got = 2 * math.pi / w, []
    for r in range(0, w // 2, 256):
        n = directions(w, range(r, r + 256))
        near, warm = rift(n, px)
        c, e, snow = skin(n, near, warm, px)
        g = heat(near, noise(n, .05, px)[1]) + c * T(1, .24, .07) * (smoothstep(.55, 1, warm) * .16)[..., None]
        got.append([x.cpu().numpy() for x in (c, e, snow, g, near)])
    c, e, snow, g, near = (np.concatenate(x) for x in zip(*got))
    e = e - .5 * np.exp(-(near / 2.2) ** 2) + .12 * snow                       # the cracks lie deep, the snow lies on top
    ground = np.stack([.55 + .4 * np.clip(e, 0, 1), np.clip(1 - c.mean(-1) * 2.2, 0, 1), snow], -1)
    world("rogue_planet", RADIUS_KM, "ice", c, e, ground, np.clip(.82 + .1 * snow - .2 * (near < 3), 0, 1), g)


def moon(w=4096):
    px, got = 2 * math.pi / w, []
    for r in range(0, w // 2, 256):
        n = directions(w, range(r, r + 256))
        a, c, f = noise(n + .4, .9, px)[0], noise(n, .21, px), noise(n, .05, px)
        col = mix(T(.30, .29, .29), T(.58, .58, .60), (smoothstep(.25, .75, a) * .6)[..., None]) * (.75 + .45 * c[1])[..., None]
        got.append([x.cpu().numpy() for x in (col, .5 * c[0] + .25 * f[1] + .3 * a)])
    col, e = (np.concatenate(x) for x in zip(*got))
    lift, shine = wd.small_craters(w, 4711, 5200, .0035, .16, 7)
    e = e * .5 + lift * 9
    col = col * (1 + .55 * shine[..., None] - .25 * np.clip(-lift * 30, 0, 1)[..., None])
    world("rogue_moon", RADIUS_KM * U["uMoon"][3], "rock", col, e, np.stack([.55 + .4 * np.clip(e, 0, 1), np.clip(1 - 2 * col.mean(-1), 0, 1), np.clip(shine, 0, 1)], -1), np.full(e.shape, .93, np.float32), bend=.012)


# ---------------------------------------------------------------- places to land: 1 unit = 1 m, y up, x along the crack, the crack at z < 0
W, DEEP, SALT, BED = 170.0, 260.0, (46.0, 49.0), 62.0                         # the crack: how wide, how deep, where the salt of the old sea lies, and the end of its muddy bed
SHELF, NICHE = 48.6, -163.0                                                   # how deep the way down leads, and where along it the salt lies open
sm = lambda a, b, x: wd.nsmooth(a, b, np.asarray(x, np.float64))


def rough(x, y, z, size, octaves=5, gain=.5, shift=0.0):
    """Noise around 0, about -1 to 1, largest features `size` meters"""
    p = torch.from_numpy(np.stack(np.broadcast_arrays(x, y, z), -1).astype(np.float32)) + shift
    p = p.to(DEV) if p.numel() > 60000 else p
    out, a, s = 0, 1.0, size * 6.0
    for o in range(octaves):
        out = out + a * (noise(p + 17.3 * o, s, 1e-9)[0] - .5) * 3
        a, s = a * gain, s * .47
    return out.cpu().numpy()


def graded(near, step, end, grow=1.085):
    """0, step, 2 step ... near, then ever larger steps to the end"""
    a = list(np.arange(0, near + step / 2, step))
    while a[-1] < end:
        a.append(a[-1] + (step := step * grow))
    return np.array(a)


def drop(x, z):
    return -(x * x + z * z) / (2 * RADIUS_KM * 1000)                           # the ground curves away


def normals(p, f):
    n = np.zeros_like(p)
    c = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    for k in range(3):
        for a in range(3):
            n[:, a] += np.bincount(f[:, k], c[:, a], len(p))
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def unit_(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


LEVEL = 0                                                                     # which version of a place is made: 0 full, 1 from 150 m away on, 2 from 1,200 m on
SPACE, CELL, LEAST = (0, 2.1, 14.0), (0, .35, 2.0), (0, .5, 2.5)              # how close rows and columns of a sheet may lie; for single things, how close points merge and how wide one must be (m)


def merge(p, f, cell):
    """Points within one cell become one. Returns which points stay, and the triangles"""
    _, first, back = np.unique(np.round(p / cell).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    f = back.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    used, f = np.unique(f, return_inverse=True)
    return first[used], f.reshape(-1, 3)


class Place:
    """Collects surfaces by name of part, stretch and material, and writes each as a piece of fewer than 65,536 points"""

    def __init__(self, name, tiles_, want):
        self.m, self.got, self.mat = Model(name, dict(unit_m=1, place="rogue_planet")), {}, {}
        self.stuff(tiles_, want)

    def stuff(self, tiles_, want):
        for k in want:
            t = dict(tiles_[k])
            for w in [w for w in t if w not in ("flat", "bend")] * (LEVEL > 0):
                for _ in range((0, 1, 3)[LEVEL]):
                    t[w] = half(t[w])
            side = 1 if k == "layers" else 0
            m = self.m
            self.mat[k] = m.material(k, m.picture(srgb(t["color"]), k + "_color", 72, side), m.picture(t["normal"], k + "_normal", 62, side) if "normal" in t else None, m.picture(t["rough"], k + "_rough", 80, side) if "rough" in t else None,
                                     m.picture(srgb(np.clip(t["glow"], 0, 1)), k + "_glow", 84) if "glow" in t else None, 1.0 if "rough" in t else t["flat"], 6.0, bend=t.get("bend", 1.0))

    def add(self, part, mat, p, n, uv, f, tint, single=True):
        if LEVEL and single:
            if not len(p) or np.ptp(p, 0).max() < LEAST[LEVEL]:
                return
            keep, f = merge(p, f, max(CELL[LEVEL], np.ptp(p, 0).max() / (0, 9, 4)[LEVEL]))
            p, n, uv, tint = p[keep], n[keep], uv[keep], np.broadcast_to(tint, p.shape)[keep]
            if not len(f):
                return
        self.got.setdefault(part, []).append((mat, p, n, uv, f, np.broadcast_to(tint, p.shape)))

    def sheet(self, part, P, mats, uv, tint, cuts=(), flip=False, steep=None, other=None):
        """One sheet with smooth normals throughout. mats: (first row, last row, material). cuts: x where it is divided into stretches, so that a game draws only what is in view"""
        r, c = P.shape[:2]
        p, i = P.reshape(-1, 3), np.arange(r * c).reshape(r, c)
        a, b, d, e = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
        f = np.stack([np.stack([a, b, d], -1), np.stack([a, d, e], -1)], 2)
        f = f[..., ::-1] if flip else f
        size = np.linalg.norm(np.cross(p[f[..., 1]] - p[f[..., 0]], p[f[..., 2]] - p[f[..., 0]]), axis=-1)
        n = normals(p, f[size > 1e-6])
        if LEVEL:                                                              # fewer rows and columns, with the normals of the full sheet
            around = np.allclose(P[:, 0], P[:, -1])                            # a sheet that closes on itself

            def mean(a):                                                       # of the points that fall away with each one that stays, or stains and slopes would jump about
                for axis, keep in enumerate((R, C)):
                    a = np.moveaxis(np.cumsum(np.concatenate([0 * a[:1], a]) if not axis else np.concatenate([0 * a[:, :1], a], 1), axis), axis, 0)
                    lo, hi = np.r_[0, (keep[1:] + keep[:-1] + 1) // 2], np.r_[(keep[1:] + keep[:-1] + 1) // 2, len(a) - 1]
                    a = np.moveaxis((a[hi] - a[lo]) / (hi - lo).reshape(-1, *[1] * (a.ndim - 1)), 0, axis)
                if around:
                    a[:, -1] = a[:, 0] = (a[:, 0] + a[:, -1]) / 2
                return a

            def thin(axis):
                step, kept = np.median(np.linalg.norm(np.diff(P, axis=axis), axis=2), axis=1 - axis), [0]
                run = np.r_[0, np.cumsum(step)]
                for q in range(1, len(run)):
                    if run[min(q + 1, len(run) - 1)] - run[kept[-1]] > SPACE[LEVEL]:
                        kept.append(q)
                return kept + [len(run) - 1]
            R, C = np.unique(thin(0) + [q for m_ in mats for q in m_[:2]]), np.unique(np.r_[np.arange(0, c, LEVEL + 1), c - 1] if around else thin(1))
            smooth = mean(n.reshape(r, c, 3)), mean(np.broadcast_to(tint, P.shape))
            full, uv_ = P, uv
            P, n, tint, uv = P[R][:, C], unit_(smooth[0]).reshape(-1, 3), smooth[1], lambda name, _: uv_(name, full)[R][:, C]
            other = [(w[R[:-1]][:, C[:-1]], lambda name, _, side=side: side(name, full)[R][:, C], mat) for w, side, mat in other or ()]
            mats = [(int(np.searchsorted(R, a)), int(np.searchsorted(R, b)), mat) for a, b, mat in mats]
            r, c = P.shape[:2]
            p, i = P.reshape(-1, 3), np.arange(r * c).reshape(r, c)
            a, b, d, e = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
            f = np.stack([np.stack([a, b, d], -1), np.stack([a, d, e], -1)], 2)
            f = f[..., ::-1] if flip else f
            size = np.linalg.norm(np.cross(p[f[..., 1]] - p[f[..., 0]], p[f[..., 2]] - p[f[..., 0]]), axis=-1)
        jobs = []
        for a, b, mat in mats:
            g, s = f[a:b].reshape(-1, 3), size[a:b].reshape(-1)
            odd = [np.repeat(w[a:b].reshape(-1), 2)[s > 1e-6] for w, _, _ in other or ()]
            g = g[s > 1e-6]
            for w, (_, side, stuff) in zip(odd, other or ()):                  # some faces have another picture, looked at from another side
                if w.any():
                    jobs.append((g[w], stuff, side, tint))
            if odd:
                g = g[~np.any(odd, 0)]
            if steep:                                                          # where frost can't lie, the ice under it shows
                c = np.cross(p[g[:, 1]] - p[g[:, 0]], p[g[:, 2]] - p[g[:, 0]])
                wall = (np.abs(c[:, 1]) < .62 * np.linalg.norm(c, axis=1)) & (np.abs(p[g[:, 0], 0]) < 1500)
                jobs += [(g[~wall], mat, uv, tint), (g[wall], steep, lambda n, P: np.stack([(P[..., 0] + .7 * P[..., 2]) / 32, .10 - P[..., 1] / 64], -1), np.ones_like(tint))]
            else:
                jobs.append((g, mat, uv, tint))
        for g, mat, uv, tint in jobs:
            where = np.digitize(p[g[:, 0], 0], cuts)
            for w in np.unique(where):
                used, back = np.unique(g[where == w], return_inverse=True)
                far = len(cuts) and w in (0, len(cuts))
                self.add(part + ("_Far" if far else "") + (f"_{w:02d}" if len(cuts) else ""), mat, p[used], n[used], uv(mat, P).reshape(-1, 2)[used], back.reshape(-1, 3), tint.reshape(-1, 3)[used], False)

    def save(self, path):
        total = points = 0
        for part, pieces in sorted(self.got.items()):
            out = []
            for mat in dict.fromkeys(q[0] for q in pieces):
                hold = []

                def put():
                    k, at = [], 0
                    for q in hold:
                        k.append(q[4] + at)
                        at += len(q[1])
                    out.append([np.concatenate([q[j] for q in hold]) for j in (1, 2, 3)] + [np.concatenate(k), self.mat[mat], np.concatenate([q[5] for q in hold])])
                for q in (q for q in pieces if q[0] == mat):
                    if hold and sum(len(h[1]) for h in hold) + len(q[1]) > 65000:
                        put()
                        hold.clear()
                    hold.append(q)
                put()
            print(f"    {part:18s}{sum(len(o[3]) for o in out):9,} triangles {sum(len(o[0]) for o in out):9,} points")
            total += sum(len(o[3]) for o in out)
            points += sum(len(o[0]) for o in out)
            self.m.mesh(part, out)
        print("   ", f"{total:,} triangles, {points:,} points")
        if LEVEL:                                                              # markers are only in the full model
            j = self.m.j
            gone = {i for i, q in enumerate(j["nodes"]) if i and "mesh" not in q}
            at = {i: k for k, i in enumerate(i for i in range(len(j["nodes"])) if i not in gone)}
            j["nodes"] = [q for i, q in enumerate(j["nodes"]) if i not in gone]
            j["nodes"][0]["children"] = [at[i] for i in j["nodes"][0]["children"] if i in at]
            path = path.replace(".glb", f"_LOD{LEVEL}.glb")
        self.m.save(path)


def marker(m, name, at, way=(0, 0, 1)):
    """-Y of a marker in Blender is +Z here: it points along `way` (level)"""
    a = math.atan2(way[0], way[2])
    return m.node(name, translation=[float(x) for x in at], rotation=[0, math.sin(a / 2), 0, math.cos(a / 2)])


def landing(m, at, level, back, heights):
    """The pad, and the way in along which the craft flies nose first: `back` is where it comes from"""
    b = np.array([back[0], 0, back[1]]) / math.hypot(*back)
    way = tuple(-b)
    marker(m, "Pad_01", (at[0], level, at[1]), way)
    for i, (d, h) in enumerate(heights, 1):
        marker(m, f"LandingPath_{i:02d}", (at[0] + b[0] * d, level + h, at[1] + b[2] * d), way)


def strata():
    """Every layer of ice: its lower edge in meters, and three random numbers. Each thaw laid one down"""
    r = np.random.default_rng(12)
    edges, d = [], .25
    while d < SALT[0] - .5:
        edges.append(d)
        d += r.uniform(.10, .38) if r.random() < .5 else r.uniform(.6, 1.5) if r.random() < .75 else r.uniform(1.8, 3.4)
    edges = np.array(edges + [SALT[0]])
    return edges, r.random((len(edges), 3))


def tiles():
    """Close-up pictures, seamless: frost, the bed of the old sea under frozen falls, the glowing floor, the layers in the ice, and salt"""
    import ground_tiles as gt
    X, Y, out = gt.X, gt.Y, {}
    np_ = lambda t: t.cpu().numpy()
    v3 = lambda t: t[..., None]

    def small(a, k):
        for _ in range(k):
            a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
        return a

    def bumps(h, across, down):
        a = (torch.roll(h, 1, 1) - torch.roll(h, -1, 1)) / (2 * across / h.shape[1])
        b = (torch.roll(h, -1, 0) - torch.roll(h, 1, 0)) / (2 * down / h.shape[0])
        n = torch.stack([a, b, torch.ones_like(a)], -1)                       # the picture's rows run down, green points up
        return np_(n / n.norm(dim=-1, keepdim=True) * .5 + .5)
    packed = lambda r: np_(torch.stack([0 * r, r.clamp(.04, 1), 0 * r], -1))
    grain = gt.fb(X, Y, 64, 77, 5, .8)
    # frost: crust, wind grooves and loose flakes, 7 m
    wind = gt.rid(X, Y + .03 * gt.g(X, Y, 3, 5), 6, 41, 4, .5)
    d1, d2, who = gt.cells(X + .01 * gt.g(X, Y, 20, 9), Y, 46, 12)
    h = .040 * gt.fb(X, Y, 3, 21, 4) + .022 * wind + .004 * grain + .010 * (1 - d1 * 1.4).clamp(0, 1) * (who > .6)
    out["frost"] = dict(color=small(np_(v3(.84 + .12 * gt.unit(h) + .04 * grain) * T(.94, .975, 1.0)), 1), normal=small(bumps(h, 7, 7), 1), flat=.85)
    # below the salt: dark rock, and water that froze as it ran down it, 20 m
    d1, d2, who = gt.cells(X + .02 * gt.g(X, Y, 8, 3), Y + .02 * gt.g(X, Y, 8, 4), 9, 33)
    rock = .30 * gt.fb(X, Y, 4, 61, 6, .55) + .26 * who - .2 * torch.exp(-((d2 - d1) * 9) ** 2) + .02 * grain
    run = gt.fb(X + .03 * gt.g(X, Y, 3, 8), Y * .25 % 1, 12, 25, 5, .6)
    fall = gt.smooth(-.08, .22, run + .25 * gt.g(X, Y, 3, 19))
    h = rock * (1 - .75 * fall) + fall * (.35 + .5 * run + .05 * gt.fb(X, Y, 9, 90, 3))
    col = mix(v3(.10 + .09 * gt.unit(rock) + .04 * grain) * T(.96, .97, 1.0), mix(T(.16, .34, .46), T(.66, .78, .86), v3(gt.unit(run + .2 * grain))), v3(fall))
    out["bed"] = dict(color=small(np_(col), 1), normal=small(bumps(h * .6, 20, 20), 1), rough=small(packed(.85 - .62 * fall), 2))
    # the glowing floor, 40 m
    d1, d2, who = gt.cells(X + .03 * gt.fb(X, Y, 5, 3, 4), Y + .03 * gt.fb(X, Y, 5, 4, 4), 11, 91)
    seam = torch.exp(-((d2 - d1) * 6.5) ** 2) * (.4 + .9 * gt.unit(gt.fb(X, Y, 3, 15, 4)))
    hot = (seam + .30 * gt.smooth(.5, .9, gt.unit(gt.fb(X, Y, 3, 88, 4))) + .05).clamp(0, 1.2)
    out["floor"] = dict(color=small(np_(v3(.05 + .03 * who) * T(1, .9, .85)), 1), normal=small(bumps(.5 * who - .8 * seam, 40, 40), 1), flat=.9, glow=small(np_(v3(hot) * T(1, .24, .045) + v3(gt.smooth(.7, 1.1, hot)) * T(.2, .42, .16)), 1))
    # ice that was walked on by nothing but wind: clear and blue, with white veils and a little frost in the hollows, 5 m
    a1, a2 = gt.fb(X, Y, 3, 71, 6, .55), gt.fb(X, Y, 9, 72, 5, .6)
    veil = gt.smooth(-.10, .55, a1 + .35 * a2)
    c1 = (gt.g(X + .03 * a2, Y, 4, 74) + .25 * gt.g(X, Y, 17, 75)).abs()
    split = torch.exp(-(c1 * 70) ** 2) * gt.smooth(-.2, .2, a2)
    dust = gt.smooth(.25, .6, gt.fb(X, Y, 5, 73, 6, .6))
    col = mix(mix(T(.13, .30, .40), T(.50, .66, .74), v3(veil)), T(.80, .88, .92), v3((.45 * split + .8 * dust).clamp(0, 1)))
    out["ice"] = dict(color=small(np_(col), 1), normal=small(bumps(.0035 * a2 + .004 * dust + .0012 * grain * dust, 5, 5), 1), rough=small(packed(.16 + .10 * veil + .5 * dust), 2), bend=1.5)
    # old salt: dull, pressed into grains as large as peas, with clay between them and in thin crooked seams, 4 m
    d1, d2, who = gt.cells(X + .004 * gt.g(X, Y, 30, 81), Y + .004 * gt.g(X, Y, 30, 82), 120, 83)
    a1, a2 = gt.fb(X, Y, 4, 84, 6, .55), gt.fb(X, Y, 14, 85, 5, .6)
    c1 = (gt.g(X + .05 * a2, Y * 2 % 1, 3, 86) + .3 * gt.g(X, Y, 13, 87)).abs()
    clay = (torch.exp(-(c1 * 26) ** 2) * gt.smooth(-.1, .35, a1) * .8 + .35 * gt.smooth(.2, .7, a2)).clamp(0, 1)
    gap = gt.smooth(.16, .02, d2 - d1)
    col = mix(v3(.84 + .12 * who - .16 * gap + .06 * a1) * T(1, .985, .96), T(.58, .46, .37), v3((clay * (.5 + .5 * gap)).clamp(0, 1)))
    out["salt_old"] = dict(color=small(np_(col), 1), normal=small(bumps(.030 * a1 + .012 * a2 + .0035 * who - .004 * gap - .010 * clay, 4, 4), 1), flat=.62, bend=1.0)
    # salt: four faces of a crystal, from edge to edge: terraces of growth that start at a corner or an edge, pits and scratches, and patches that damp air made dull
    half_, r = gt.N // 2, np.random.default_rng(52)
    a = (torch.arange(half_, device=DEV) + .5) / half_
    v_, u_ = torch.meshgrid(a, a, indexing="ij")
    soft = lambda d, w=.0016: torch.sigmoid(d / w)
    H_, R_ = torch.zeros(gt.N, gt.N, device=DEV), torch.zeros(gt.N, gt.N, device=DEV)
    for k in range(4):
        here = (slice(k // 2 * half_, (k // 2 + 1) * half_), slice(k % 2 * half_, (k % 2 + 1) * half_))
        x_, y_ = X[here], Y[here]
        h = .0045 * gt.fb(x_, y_, 5, 54 + k, 2)
        for i in range(6):
            a, b = [(u_, v_), (1 - u_, v_), (v_, 1 - u_), (1 - v_, 1 - u_)][r.integers(0, 4)]
            m = r.integers(7, 22)
            at = np.sort(r.random(m))
            if r.random() < .55:                                               # from a corner: shorter with every step
                long = np.sort(r.random(m + 1))[::-1] * r.uniform(.35, 1.0)
            else:                                                              # from an edge
                long = np.clip(r.uniform(.1, .7) + np.cumsum(r.normal(size=m + 1) * .05), .03, .95)
            long = long + r.normal(size=m + 1) * .012
            out_ = torch.tensor(long.astype(np.float32).copy(), device=DEV)[torch.bucketize(b.contiguous(), torch.tensor(at.astype(np.float32), device=DEV))]
            h = h + r.uniform(.0016, .0042) * soft(out_ - a) * (.55 + .45 * gt.smooth(-.5, .2, gt.fb(x_, y_, 7, 60 + i, 3)))
        dull = gt.smooth(.05, .55, gt.fb(x_, y_, 6, 91 + k, 5, .6))
        d1, _, who = gt.cells(x_, y_, 110, 95)
        pit = torch.exp(-(d1 * 4.2) ** 2) * ((who > .93).float() + (who > .55).float() * dull)
        line_ = torch.zeros_like(h)
        for i in range(16):
            w, c, s, l = r.uniform(0, math.pi), r.random(2), r.uniform(.0006, .0014), r.uniform(.03, .22)
            p, q = (u_ - c[0]) * math.cos(w) + (v_ - c[1]) * math.sin(w), (v_ - c[1]) * math.cos(w) - (u_ - c[0]) * math.sin(w)
            line_ = torch.maximum(line_, torch.exp(-((q + .1 * p * p) / s) ** 2) * gt.smooth(l, l * .6, p.abs()) * r.uniform(.4, 1))
        H_[here] = h - .0016 * pit - .0008 * line_ + .0004 * dull * grain[here]
        R_[here] = (.07 + .55 * dull * (.7 + .3 * gt.unit(grain[here])) + .25 * pit + .30 * line_).clamp(0, 1)
    out["salt"] = dict(color=small(np_(v3(.84 + .14 * R_) * T(1, 1, 1)), 2), normal=bumps(H_, 2, 2), rough=small(packed(R_), 1))
    # the layers: 32 m along the wall, 64 m down
    edges, tags = strata()
    H, Wd = 4096, 2048
    V_, U_ = torch.meshgrid((torch.arange(H, device=DEV) + .5) / H, torch.arange(Wd, device=DEV) / Wd, indexing="ij")
    depth = V_ * 64
    n1, n2 = gt.g(U_, V_, 9, 4), gt.fb(U_, V_, 24, 5, 4, .6)
    wob = depth + .05 * n1 + .035 * n2                                         # the large folds are in the model; these are the unevenness of a hand's width
    E = torch.tensor(edges, device=DEV, dtype=torch.float32)
    k = torch.searchsorted(E, wob.contiguous()).clamp(0, len(E) - 1)
    tag = torch.from_numpy(tags.astype(np.float32)).to(DEV)
    here = gt.g(U_, V_, 5, 31) + .5 * gt.g(U_, V_, 17, 32)                     # a dust line is missing where the meltwater took it away
    gone = gt.smooth(-.05, .18, here + .55 * (tag[k, 0] - .5))
    top, bottom, t3 = torch.where(k > 0, E[(k - 1).clamp(min=0)], 0 * depth), E[k], tag[k]
    into = ((wob - top) / (bottom - top).clamp(min=.05)).clamp(0, 1)
    kind = t3[..., 2] + .30 * n1 + .12 * n2                                    # clear blue ice, or ice white with bubbles; the border between the two wanders
    clear = gt.smooth(.50, .62, kind)
    bub = gt.cells(U_, V_ * 2 % 1, 230, 7)[0]
    milk = .5 + .5 * gt.unit(gt.fb(U_, V_ * 2 % 1, 20, 8, 6, .7))
    col = mix(mix(T(.60, .72, .80), T(.80, .87, .91), v3(milk)), mix(T(.07, .24, .38), T(.14, .40, .52), v3(milk * (1 - into * .6))), v3(clear))
    col = col + v3((bub < .22) * (1 - .5 * clear) * .12)
    c1 = (gt.g(U_ + .02 * n2, V_ * 2 % 1, 7, 71) + .30 * gt.g(U_, V_ * 2 % 1, 31, 72)).abs()
    c2 = (gt.g(U_ + .5 * V_ % 1, V_ * 2 % 1, 11, 73) + .25 * gt.g(U_, V_ * 2 % 1, 43, 74)).abs()
    split = torch.exp(-(c1 * 60) ** 2) * (here > -.1) + .7 * torch.exp(-(c2 * 75) ** 2) * (here < .2)
    col = mix(col, T(.80, .90, .95), v3((split * .6).clamp(0, 1)))             # cracks inside the ice show white
    dirt = torch.exp(-((bottom - wob) / (.012 + .07 * t3[..., 1] * (1 + n1))).clamp(0, 9)) * (.35 + .6 * t3[..., 0]) * gone
    scatter = (gt.cells(U_, V_ * 2 % 1, 170, 17)[0] < .16) * gt.smooth(.5, 0, bottom - wob) * .7 * gone
    col = mix(col, T(.13, .11, .10), v3((dirt + scatter).clamp(0, .95)))
    wall = wob + .10 * n2
    salt = gt.smooth(SALT[0] - .03, SALT[0] + .03, wob) * gt.smooth(SALT[1] + .2, SALT[1] - .2, wall)
    col = mix(col, v3(.88 + .08 * milk - .10 * torch.exp(-((wob * 3.3 % 1 - .5) * 9) ** 2) * (n1 > -.2)) * T(1.0, .98, .955), v3(salt))
    under = gt.smooth(SALT[1] - .2, SALT[1] + .2, wall)
    mud = gt.unit(gt.fb(U_, V_ * 2 % 1, 12, 5, 6, .6))
    col = mix(col, v3(.07 + .08 * mud) * T(.98, .98, 1.0), v3(under))
    h = -.05 * dirt - .02 * split + .020 * n2 * (1 - clear) + .012 * bub * (1 - clear) + under * .12 * mud + salt * .03 * gt.cells(U_, V_ * 2 % 1, 60, 9)[2]
    r = mix(mix(.55 + .25 * milk, .10 + .12 * milk, clear), .9 + 0 * milk, (dirt + under).clamp(0, 1)) * (1 - salt) + salt * .85
    col, nrm, r = np_(col), bumps(h, 32, 64), packed(r)
    out["layers"] = dict(color=col, normal=small(nrm, 1), rough=small(r, 2))
    return out


def line(x):
    """How the crack wanders from side to side (rogue_ground.glsl has the same formula)"""
    return (1 - np.exp(-(x / 700) ** 2)) * (150 * np.sin(x / 2300 + .4) + 45 * np.sin(x / 610))


class Wall:
    """One side of the crack. It broke into blocks: each stands a little farther out or back, and some have slipped down, layers and all"""

    def __init__(self, seed, quiet=None):
        r, self.seed = np.random.default_rng(seed), seed
        b, out, down = [-13500.0], [], []
        while b[-1] < 13500:
            far = abs(b[-1]) > 900
            b.append(b[-1] + (r.uniform(18, 62) if not far else r.uniform(150, 600)))
            out.append(r.uniform(-7, 7) if r.random() < .6 else r.uniform(6, 15))
            down.append(r.uniform(3, 12) if out[-1] > 5 else r.uniform(0, 1.2))
        self.b, self.out, self.down = np.array(b), np.array(out), np.array(down)
        self.quiet, self.small = quiet or (1e9, 1e9), quiet is not None        # only the side with the path keeps its bays all the way down
        self.edges, self.tags = strata()

    def calm(self, x):
        return 1 - sm(self.quiet[0] - 14, self.quiet[0], x) * sm(self.quiet[1] + 14, self.quiet[1], x)

    def step(self, x, a):
        at = np.stack([self.b[1:-1] - .5, self.b[1:-1] + .5], 1).ravel()
        return np.interp(x, at, np.repeat(a, 2)[1:-1]) * self.calm(x)

    def wave(self, x):
        """The small bays of the edge. They are gone a few meters down: the whole wall would stand in pleats"""
        return 1.0 * rough(x, 0, self.seed, 5, 4, .6) + (0 if self.small else 1.5 * rough(x, 0, self.seed, 21, 2))

    def slip(self, x):
        return self.step(x, self.down)

    def rim(self, x):
        lumps = 4.0 * rough(x, 0, self.seed, 45, 2 if self.small else 1) * (.35 + .65 * self.calm(x)) + self.wave(x)
        gap = 2.6 * np.exp(-(np.abs(x[:, None] - self.b[None]).min(1) / .9) ** 2) * self.calm(x)      # a joint between two blocks
        return line(x) + lumps - self.step(x, self.out) + gap

    def fold(self, x, s):
        """Meters that the layer of depth s lies away from it: folds, and layers that swell, thin out and end"""
        return (1.5 * rough(x, s * 1.3, self.seed, 46, 2) + .30 * rough(x, s * 4.5, self.seed + 9, 16, 2)) * sm(0, 3, s) * sm(BED + 30, SALT[1], s) * (1 - .8 * sm(40, 46, s) * (1 - self.calm(x)))

    def layer(self, x, d):
        s = np.broadcast_to(d - self.slip(x), np.broadcast_shapes(np.shape(d), np.shape(x))).astype(np.float64)
        q = s
        for _ in range(4):
            q = s - self.fold(x, q)
        return q

    def relief(self, x, s):
        """How far the wall stands out toward the crack at layer depth s"""
        k = np.clip(np.searchsorted(self.edges, s), 0, len(self.edges) - 1)
        a, b = np.where(k > 0, self.edges[np.maximum(k - 1, 0)], 0), self.edges[k]
        f = np.clip((s - a) / np.maximum(b - a, .05), 0, 1)
        hard = self.tags[k, 1]
        ledge = (.06 + .95 * hard ** 2.2) * np.clip(.55 + .9 * rough(x, k * 7.7, self.seed, 14, 3), 0, 1.5) * sm(0, .10, f) * sm(1.0, .86, f) * np.minimum(1, .35 + (b - a))
        ledge = ledge * sm(SALT[0] + .02, SALT[0] - .02, s) + .30 * sm(SALT[0], SALT[0] + .1, s) * sm(SALT[1] + .1, SALT[1], s)
        big = (1.6 * rough(x, s * .9, self.seed, 17, 3) + 1.1 * np.round(1.5 * rough(x, s * .55, self.seed + 50, 15, 2)) / 1.5) * (.45 + .55 * self.calm(x))
        chips = .16 * rough(x, s * 1.5, self.seed + 5, 1.6, 3)
        deep = sm(SALT[1], BED + 20, s)
        return (ledge + big + chips) * sm(0, 1.5, s) + self.wave(x) * sm(0, 7 if self.small else 11, s) + deep * (3.4 * rough(x, s * .6, self.seed + 70, 26, 4) + 1.0 * np.abs(rough(x, s * .25, self.seed + 90, 11, 3)))

    def out_at(self, x, d, s=None):
        s = self.layer(x, d) if s is None else s
        return .17 * np.maximum(d - self.slip(x), 0) + self.relief(x, s)

    def rows(self, coarse=False):
        e, out, a = self.edges, [0.0], 0.0
        for b in e:
            t = b - a
            out += [a + .9 * t] if coarse and t < .5 else [a + .15 * t, a + .9 * t] if coarse or t < .4 else [a + .05 * t, a + .13 * t, a + .5 * t, a + .88 * t, a + .97 * t] if t > 1.2 else [a + .06 * t, a + .2 * t, a + .92 * t]
            a = b
        out += [46.06, 46.10, 46.15, 46.20, 46.26, 46.33, 46.4, 46.7, 47.0, 47.3, 47.6, 47.9, 48.2, 48.5, 48.95, 49.1, 50.5] if not coarse else [46.1, 47.5, 48.9, 49.2]
        out += list(np.arange(52, BED, 2.5)) + [BED]
        step, d = 3.4, BED
        while d < DEEP:
            d += step
            out.append(d)
            step *= 1.07
        return np.array(out)


def plain_height(x, z, away, wall):
    """The frost beside the crack; away = meters from the edge"""
    h = .9 * rough(x, 0, z, 60, 3) + .16 * rough(x * .35, 0, z, 7, 4)
    h = h * sm(0, 26, away) + 1.5 * sm(5, 22, away) * sm(110, 28, away) * (.6 + .5 * rough(x, 0, z, 40, 2)) - .7 * sm(10, 1, away)
    h = h + (.30 * np.abs(rough(x, 0, z, 1.5, 3)) + .25) * sm(2.6, .5, away) - .35 * sm(.7, 0, away)                 # vapor that froze again sits thick on the very edge
    h = h - wall.slip(x) * sm(11.5, 9.5, away + 2 * rough(x, 7, z, 9, 2))
    r = np.hypot(x, z)
    return h + 130 * sm(3500, 9500, r) * np.clip(.25 + rough(x, 0, z, 3800, 5, .55), 0, 2) + 3.5 * sm(250, 1500, r) * rough(x, 0, z, 500, 4)


def level_at(h, x, z, at, level, size=(11, 9)):
    d = np.maximum(np.abs(x - at[0]) / size[0], np.abs(z - at[1]) / size[1])
    return mix(h, level, sm(1.9, 1.0, d))


# ---- loose things
def ico(n):
    t = (1 + 5 ** .5) / 2
    v = unit_(np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float))
    f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    for _ in range(n):
        e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
        u, back = np.unique(e, axis=0, return_inverse=True)
        back = back.reshape(3, -1) + len(v)
        v = np.r_[v, unit_(v[u].mean(1))]
        a, b, c = f.T
        x, y, z = back
        f = np.concatenate([np.c_[a, x, z], np.c_[b, y, x], np.c_[c, z, y], np.c_[x, y, z]])
    return v, f


BALLS = {n: ico(n) for n in (1, 2, 3, 4)}


def block(r, size, squash=(1, 1, 1), fine=3, planes=9):
    """A broken piece: a ball cut by random planes, with chipped edges. Returns points, normals, triangles"""
    v, f = BALLS[fine]
    n = unit_(r.normal(size=(planes, 3)))
    d = r.uniform(.52, .92, planes)
    c = v @ n.T
    cut = np.where(c > .05, d / np.maximum(c, .05), 9)
    k = 26.0
    rad = -np.log(np.exp(-k * np.minimum(cut, 2)).sum(1) + math.exp(-k * 1.05)) / k
    o = r.uniform(0, 900, 3)
    p = v * rad[:, None]
    p = p * (1 + .05 * rough(p[:, 0] + o[0], p[:, 1] + o[1], p[:, 2] + o[2], .5, 3)[:, None]) * np.array(squash) * size
    return p, normals(p, f), f


def spin(r, most=math.pi):
    a, u = r.uniform(-most, most), unit_(r.normal(size=3))
    K = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def box_uv(p, n, scale, at=(0, 0)):
    a = np.argmax(np.abs(n), 1)
    return np.where(a[:, None] == 0, p[:, [2, 1]], np.where(a[:, None] == 1, p[:, [0, 2]], p[:, [0, 1]])) * np.array([1, -1]) / scale + at


def loose(place, part, mat, r, at, size, squash=(1, 1, 1), fine=3, tint=(1, 1, 1), frost=.55, turn=math.pi):
    """One block where it lies, white on top where frost settled"""
    p, n, f = block(r, size, squash, fine)
    M = spin(r, turn)
    p, n = p @ M.T + at, n @ M.T
    up = sm(frost - .2, frost + .15, n[:, 1:2])
    uv = box_uv(p - at, n, 9 if mat == "layers" else 7, (r.random(), .0)) if mat != "layers" else box_uv(p - at, n, 64, (r.random(), r.uniform(.2, .5)))
    if mat == "layers" and frost < 1:                                          # frost lies on it as a skin of its own material
        top = n[f].mean(1)[:, 1] > frost
        for q, g, c in ((mat, f[~top], tint), ("frost", f[top], (.95, .97, 1.0))):
            if len(g):
                used, back = np.unique(g, return_inverse=True)
                place.add(part, q, p[used], n[used], (uv if q == mat else p[:, [0, 2]] / 7)[used], back.reshape(-1, 3), np.array(c, float))
        return
    place.add(part, mat, p, n, uv, f, mix(np.array(tint, float), np.array([.9, .93, .97]), up) if frost < 1 else np.array(tint, float))


def crystal(r, k, broken=()):
    """A cube of half size k (m), in units of k. Its faces are terraces of 1 to 4 mm with right-angled outlines, its edges are dissolved round, here more and there less, and blocks are missing along them, for salt only splits along its faces.
    broken: blocks that broke off, as (lowest corner, highest corner). Returns the corners of its four-sided faces, their normals, where they lay on the cube, and the axes and signs of the faces"""
    kind = 2 if k > .10 else 1 if k > .045 else 0                              # a large one, a small one, or a plain cube
    round_ = (0, .0055, .010)[kind] / k
    deep = [[np.cumsum(r.uniform(.001, .0032, kind)) / k for _ in (0, 1)] for _ in range(3)]
    cuts = []
    for a in range(3):
        q = [-1, 1, *[s * (1 - e * round_) for s in (-1, 1) for e in ((), (1,), (1, 2.4))[kind]], *(d - 1 for d in deep[a][0]), *(1 - d for d in deep[a][1])]
        q += [e[a] for g in broken for e in g if abs(e[a]) < .97]
        inner = (0, 2, 11)[kind]
        q += list(np.linspace(-.86, .86, inner) + r.uniform(-.06, .06, inner)) if inner else []
        q, keep = np.sort(q), [-1.0]
        for e in q[1:-1]:
            if e - keep[-1] > .0022 and 1 - e > .0022:
                keep.append(e)
        cuts.append(np.array(keep + [1.0]))
    mid = [(c[1:] + c[:-1]) / 2 for c in cuts]
    M_ = np.stack(np.meshgrid(*mid, indexing="ij"), -1)
    full = np.ones(M_.shape[:3], bool)
    for a in range(3) if kind else ():
        u, v = [b for b in range(3) if b != a]
        for s, d in zip((-1, 1), deep[a]):
            grown = np.ones((len(mid[u]), len(mid[v])), bool)
            for i, e in enumerate(d):
                p, q = (len(mid[u]), len(mid[v]))
                if r.random() < .6:                                            # what is missing reaches in from a corner, less with every step
                    far = np.sort(r.integers(0, q + 1, p))[::-1]
                else:                                                          # or from an edge
                    far = np.clip(np.repeat(r.integers(0, q, p), r.integers(1, 5, p))[:p] * r.uniform(.3, .9), 1, q - 2).astype(int)
                area = np.arange(q)[None] < far[:, None]
                area = area[::-1] if r.random() < .5 else area
                area = area[:, ::-1] if r.random() < .5 else area
                grown = grown & area
                layer = (mid[a] * s > 1 - e) & (mid[a] * s < 1 - (d[i - 1] if i else 0))
                full &= ~np.moveaxis(layer[:, None, None] & grown[None], (0, 1, 2), (a, u, v))
    for i in range((0, 2, 16)[kind]):                                          # nicks along the edges
        a = r.integers(0, 3)
        u, v = [b for b in range(3) if b != a]
        lo, hi, s = np.full(3, -2.0), np.full(3, 2.0), r.choice([-1, 1], 2)
        for b, e in zip((u, v), s):
            w = round_ * r.choice([1, 1, 2.4])
            lo[b], hi[b] = (1 - w, 2) if e > 0 else (-2, w - 1)
        c = r.uniform(-1.1, 1)
        lo[a], hi[a] = c, c + r.uniform(.08, .5)
        full &= ~((M_ > lo) & (M_ < hi)).all(-1)
    for lo, hi in broken:
        full &= ~((M_ > lo) & (M_ < hi)).all(-1)
    full = np.pad(full, 1)
    Q, ax, sg = [], [], []
    for a in range(3):
        u, v = [b for b in range(3) if b != a]
        for sign in (-1, 1):
            m = np.moveaxis(full & ~np.roll(full, -sign, a), (a, u, v), (0, 1, 2))[1:-1, 1:-1, 1:-1]
            for i, j, c in np.argwhere(m):
                q = np.zeros((4, 3))
                q[:, a], q[:, u], q[:, v] = cuts[a][i + (sign > 0)], cuts[u][[j, j + 1, j + 1, j]], cuts[v][[c, c, c + 1, c + 1]]
                if (np.cross(q[1] - q[0], q[2] - q[0])[a] > 0) != (sign > 0):
                    q = q[::-1]
                Q.append(q)
                ax.append(a)
                sg.append(sign)
    Q, ax, sg = np.array(Q), np.array(ax), np.array(sg)
    N_ = np.repeat((np.eye(3)[ax] * sg[:, None])[:, None], 4, 1)
    if not kind:
        return Q, N_, Q, ax, sg
    at = r.uniform(0, 90, 3)
    wide = round_ * np.clip(.62 + 1.1 * rough(*np.moveaxis(Q * k + at, -1, 0), .11, 3), .18, 1.0)[..., None]
    core = np.clip(Q, wide - 1, 1 - wide)
    off = Q - core
    far = np.linalg.norm(off, axis=-1, keepdims=True)
    P = core + off * np.minimum(1, wide / np.maximum(far, 1e-9))
    N_ = unit_(N_ * .55 + off / wide)
    return P, N_, Q, ax, sg


VEIN, VEIN_PX = (5.6, 1.9), (4096, 1024)                                       # size of the picture of the vein on the wall, along x and up (m)


class Vein:
    """Old salt that fills a seam in the wall. Everything is placed by u (along x), v (up) and w (out of the wall, toward -z): a crust of grains, thickest in the middle, and crystals that rise from it"""

    def __init__(self, x, y):
        self.x, self.y = x, y

    def mid(self, u):
        return .07 * u + .07 * np.sin(1.9 * u + .6) + .03 * np.sin(5.3 * u)

    def half(self, u):
        return .47 * np.clip(1 - (u / 2.65) ** 2, 0, 1) ** .7 * (1 + .15 * np.sin(2.9 * u + 1) + .10 * np.sin(7.7 * u))

    def far(self, u, v):
        """0 in the middle of the vein, 1 at its edge"""
        return np.abs(v - self.mid(u)) / np.maximum(self.half(u), .02)

    def thick(self, u, v):
        e = self.far(u, v) + .20 * rough(u, v, 3.0, .7, 4) + .08 * rough(u, v, 8.0, .12, 2)
        return .17 * np.sqrt(np.clip(1 - e, 0, 1)) * (.45 + .55 * np.clip(1 - (u / 2.65) ** 2, 0, 1)) - .07 * np.clip(e - 1, 0, 1)

    def stain(self, P):
        """How white the wall is around it"""
        u, v = P[..., 0] - self.x, P[..., 1] - self.y
        out = np.maximum(np.abs(v - self.mid(u)) - self.half(u), 0) + np.maximum(np.abs(u) - 2.5, 0)
        return np.exp(-(out / .42) ** 1.5) * np.clip(.85 + .5 * rough(u, v, 1.0, .9, 3), 0, 1)

    def on(self, tris):
        """Finds the wall: its w on a grid, by shooting at its triangles along z, then evened out"""
        self.gu, self.gv = np.linspace(-VEIN[0] / 2, VEIN[0] / 2, 225), np.linspace(-VEIN[1] / 2, VEIN[1] / 2, 77)
        U_, V_ = np.meshgrid(self.gu, self.gv)
        z = np.full(U_.shape, np.inf)
        for A, B, C in tris - np.array([self.x, self.y, 0]):
            d = (B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])
            if abs(d) < 1e-9:
                continue
            i0, i1 = np.searchsorted(self.gu, [min(A[0], B[0], C[0]), max(A[0], B[0], C[0])])
            j0, j1 = np.searchsorted(self.gv, [min(A[1], B[1], C[1]), max(A[1], B[1], C[1])])
            pu, pv = U_[j0:j1, i0:i1], V_[j0:j1, i0:i1]
            b = ((pu - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (pv - A[1])) / d
            c = ((B[0] - A[0]) * (pv - A[1]) - (pu - A[0]) * (B[1] - A[1])) / d
            q = A[2] + b * (B[2] - A[2]) + c * (C[2] - A[2])
            z[j0:j1, i0:i1] = np.where((b >= -1e-6) & (c >= -1e-6) & (b + c <= 1 + 1e-6), np.minimum(z[j0:j1, i0:i1], q), z[j0:j1, i0:i1])
        from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
        bad = ~np.isfinite(z)
        z = z[tuple(distance_transform_edt(bad, return_distances=False, return_indices=True))]
        print(f"    vein: wall found under {100 - 100 * bad.mean():.0f} %")
        self.wall = gaussian_filter(z, 2.2, mode="nearest")
        self.wall = np.minimum(self.wall, z + .02)                             # never behind the wall
        self.z = lambda u, v: map_coordinates(self.wall, [(np.atleast_1d(v) + VEIN[1] / 2) / (self.gv[1] - self.gv[0]), (np.atleast_1d(u) + VEIN[0] / 2) / (self.gu[1] - self.gu[0])], order=1, mode="nearest").reshape(np.shape(u))

    def at(self, u, v, w):
        return np.stack([self.x + u, self.y + v, self.z(u, v) - w], -1)

    def crust(self, r):
        """Heights, normals and shade of the grains, looked at from the front: for every point the highest of some ten thousand cubes that stand in each other"""
        W_, H_ = VEIN_PX
        su, sv = VEIN[0] / W_, VEIN[1] / H_
        us, vs = (np.arange(W_) + .5) * su - VEIN[0] / 2, VEIN[1] / 2 - (np.arange(H_) + .5) * sv
        g = np.meshgrid(us[::8], vs[::8])
        base = self.thick(*g)
        base = np.asarray(Image.fromarray(base.astype(np.float32)).resize((W_, H_), Image.BICUBIC))
        h, n = base - .012, np.zeros((H_, W_, 3), np.float32)
        n[..., 2] = 1
        who = np.zeros((H_, W_), np.float32)
        seeds = np.stack([r.uniform(-2.7, 2.7, 260), r.uniform(-.7, .7, 260)], 1)      # neighbors share the way they stand
        ways = [spin(r) for _ in seeds]
        tree = cKDTree(seeds)
        self.ways, self.tree = ways, tree
        count = 0
        for size, many in ((.022, 2500), (.014, 9000), (.008, 26000), (.005, 30000)):
            u = r.uniform(-2.72, 2.72, many * 2)
            v = self.mid(u) + self.half(u) * r.uniform(-1.25, 1.25, len(u))
            t = self.thick(u, v)
            ok = t > (.030 if size > .01 else .004)
            for cu, cv, ct, near in zip(u[ok], v[ok], t[ok], tree.query(np.c_[u, v][ok])[1]):
                k = size * r.uniform(.6, 1.35)
                R = ways[near] @ spin(r, .22)
                i0, i1 = int((cu - 1.75 * k + VEIN[0] / 2) / su), int((cu + 1.75 * k + VEIN[0] / 2) / su) + 2
                j0, j1 = int((VEIN[1] / 2 - cv - 1.75 * k) / sv), int((VEIN[1] / 2 - cv + 1.75 * k) / sv) + 2
                if i0 < 0 or j0 < 0 or i1 > W_ or j1 > H_:
                    continue
                a = R[0] * (us[None, i0:i1, None] - cu) + R[1] * (vs[j0:j1, None, None] - cv)
                d = np.where(np.abs(R[2]) < 1e-4, 1e-4, R[2])
                top, low = (np.sign(d) * k - a) / d, (-np.sign(d) * k - a) / d
                ax = top.argmin(-1)
                hi = np.take_along_axis(top, ax[..., None], -1)[..., 0]
                new = hi + ct + k * r.uniform(-.7, .25)
                see = (hi > low.max(-1)) & (new > h[j0:j1, i0:i1])
                h[j0:j1, i0:i1][see] = new[see]
                n[j0:j1, i0:i1][see] = (R * np.sign(d)).T[ax[see]]
                who[j0:j1, i0:i1][see] = r.random()
                count += 1
        from scipy.ndimage import gaussian_filter
        shade = np.exp(-np.clip(gaussian_filter(h, 5) - h, 0, 1) / .006) * np.exp(-np.clip(gaussian_filter(h, 18) - h, 0, 1) / .025)
        print(f"    vein: {count:,} grains")
        self.h, self.base = h, base
        t = np.clip(rough(*np.meshgrid(us[::8], vs[::8]), 5.0, 1.3, 3) * .5 + .5, 0, 1)
        t = np.asarray(Image.fromarray(t.astype(np.float32)).resize((W_, H_), Image.BICUBIC))[..., None]
        tone = mix(np.array([.93, .92, .90]), np.array([.93, .80, .68]), sm(.52, .85, t)) * mix(np.ones(3), np.array([.86, .82, .97]), sm(.45, .15, t))
        edge = sm(.0, .03, base)[..., None]                                    # where it thins out it takes the color of the wall
        col = tone * (.74 + .26 * who[..., None]) * (.25 + .75 * shade[..., None])
        col = mix(np.array([.80, .775, .74]) * (.6 + .4 * shade[..., None]), col, edge)
        n[..., 2] = np.maximum(n[..., 2], .25)
        return dict(color=col.astype(np.float32), normal=(unit_(n) * .5 + .5).astype(np.float32), flat=.34, bend=1.0)

    def top(self, u, v):
        """Height of the crust there"""
        i, j = ((np.asarray(u) + VEIN[0] / 2) / VEIN[0] * VEIN_PX[0]).astype(int).clip(0, VEIN_PX[0] - 1), ((VEIN[1] / 2 - np.asarray(v)) / VEIN[1] * VEIN_PX[1]).astype(int).clip(0, VEIN_PX[1] - 1)
        return self.h[j, i]

    def sheet(self, place):
        from scipy.ndimage import gaussian_filter
        h = gaussian_filter(self.h, 6)
        u, v = np.linspace(-VEIN[0] / 2, VEIN[0] / 2, 236), np.linspace(-VEIN[1] / 2, VEIN[1] / 2, 80)
        U_, V_ = np.meshgrid(u, v)
        i, j = ((U_ + VEIN[0] / 2) / VEIN[0] * (VEIN_PX[0] - 1)).astype(int), ((VEIN[1] / 2 - V_) / VEIN[1] * (VEIN_PX[1] - 1)).astype(int)
        P, even = self.at(U_, V_, h[j, i]), self.at(U_, V_, gaussian_filter(self.base, 24)[j, i])
        a = np.arange(U_.size).reshape(U_.shape)
        q = np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], -1).reshape(-1, 4)
        q = q[(h[j, i].ravel()[q] > -.045).any(1)]
        f = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        f = f[:, ::-1] if np.cross(P.reshape(-1, 3)[f[0, 1]] - P.reshape(-1, 3)[f[0, 0]], P.reshape(-1, 3)[f[0, 2]] - P.reshape(-1, 3)[f[0, 0]])[2] > 0 else f
        n = normals(even.reshape(-1, 3), f)
        used, back = np.unique(f, return_inverse=True)
        place.add("Salt", "salt_crust", P.reshape(-1, 3)[used], n[used], np.stack([U_ / VEIN[0] + .5, .5 - V_ / VEIN[1]], -1).reshape(-1, 2)[used], back.reshape(-1, 3), np.ones(3))

    def crystals(self, place, r):
        """Few large ones, half buried in the crust; smaller ones on their edges and in the corners between them; grains on the crust"""
        frames = []                                                            # three ways to stand, each with a corner or an edge toward the one who looks. Columns: the axes, in u, v, w
        for turn, tilt, roll in ((.62, .42, .10), (-.80, .30, .35), (.25, -.70, -.45)):
            c, s_, c1, s1, c2, s2 = math.cos(turn), math.sin(turn), math.cos(tilt), math.sin(tilt), math.cos(roll), math.sin(roll)
            frames.append(np.array([[c, 0, s_], [0, 1, 0], [-s_, 0, c]]) @ np.array([[1, 0, 0], [0, c1, -s1], [0, s1, c1]]) @ np.array([[c2, -s2, 0], [s2, c2, 0], [0, 0, 1]]))
        whole = ()
        half_gone = (((.05, -.25, -2), (2, 2, 2)), ((-.30, .10, .15), (2, 2, 2)), ((.35, -2, .30), (2, 2, 2)), ((-2, .55, .45), (2, 2, 2)))
        split = (((-2, .10, -2), (.25, 2, 2)), ((-2, -.25, .2), (-.3, 2, 2)), ((-2, .45, -.1), (2, 2, 2)), ((.5, -2, .35), (2, 2, 2)))
        big = [(.02, .02, .290, 0, .6, whole), (.46, -.10, .215, 1, .6, half_gone), (-.50, .05, .255, 1, -.45, whole), (-.15, -.19, .150, 2, .6, whole), (.98, .07, .175, 0, .5, whole), (-1.10, -.04, .160, 2, .6, whole), (.28, .25, .165, 2, .5, split)]
        out = []                                                               # middle, half size, frame, what broke off, tint
        white = lambda tone=(1, .985, .96): np.array(tone) * r.uniform(.94, 1, 3) * r.uniform(.96, 1)      # its tint is also the number by which the shader tells one crystal from another
        for u, dv, k, way, sunk, gone in big:                                  # sunk: how far its middle stands out, in heights of the crust; below 0 in half sizes
            v = self.mid(u) + dv
            out.append((np.array([u, v, self.top(u, v) * .6 + sunk * k if sunk < 0 else self.top(u, v) * sunk]), k, frames[way] @ spin(r, .07), gone, white((.90, .84, 1.0) if len(out) == 6 else (1, .93, .85) if len(out) == 1 else (1, .985, .96))))
        self.largest = self.at(*out[0][0])
        parents = list(out)
        for C, k, R, gone, tone in parents:                                            # on edges and faces, standing as the large one does
            for i in range(int(6 + 26 * k)):
                o = r.uniform(-1, 1, 3)
                a = r.permutation(3)[:2]
                o[a] = r.choice([-1, 1], len(a))
                m = k * (.04 + .15 * r.random() ** 2)
                if (R @ o)[2] < -.1 or any((o > np.array(lo) - .1).all() and (o < np.array(hi) + .1).all() for lo, hi in gone):
                    continue
                out.append((C + R @ o * (k - m * r.uniform(.45, .93)), m, R, (), white(tone / tone.max())))
            for i in range(int(20 + 190 * k)):                                 # in the corner between it and the crust
                a = r.uniform(0, 2 * np.pi)
                d = k * r.uniform(1.0, 1.55)
                u, v = C[0] + d * np.cos(a), C[1] + d * np.sin(a)
                m = k * r.uniform(.06, .30) * (1.7 - d / k)
                if self.thick(np.array([u]), np.array([v]))[0] > max(.04, .9 * m):
                    out.append((np.array([u, v, self.top(u, v) - m * r.uniform(.3, .8)]), m, (R if r.random() < .5 else frames[r.integers(0, 3)]) @ spin(r, .3), (), white()))
        for i in range(440):                                                  # the coarsest grains of the crust stand out of it
            u = r.normal() * 1.15
            v = self.mid(u) + self.half(u) * r.uniform(-1, 1)
            if abs(u) < 2.6 and self.thick(np.array([u]), np.array([v]))[0] > .035:
                m = min(.009 / r.random() ** .5, .060, 1.1 * self.thick(np.array([u]), np.array([v]))[0])
                out.append((np.array([u, v, self.top(u, v) - m * r.uniform(.3, .9)]), m, self.ways[self.tree.query([u, v])[1]] @ spin(r, .2), (), white()))
        C, K, R = np.array([o[0] for o in out]), np.array([o[1] for o in out]), np.array([o[2] for o in out])
        large, n_ = np.argsort(-K)[:90], 0
        for c, k, M, gone, tone in out:
            Q, N_, flat, ax, sg = crystal(r, k, gone) if k > .045 else self.plain
            q = Q @ M.T * k + c
            keep = (M.T[ax] * sg[:, None])[:, 2] > -.35
            keep &= (q[..., 2] > self.top(q[..., 0], q[..., 1]) - .008).any(1)
            for j in large:                                                    # what lies inside a larger one is never seen
                if K[j] > k * 1.05 and not out[j][3] and np.linalg.norm(C[j] - c) < 1.75 * (K[j] + k):
                    keep &= ~(np.abs((q - C[j]) @ R[j]).max(-1) < .80 * K[j]).all(1)
            if not keep.any():
                continue
            other = np.array([(1, 2), (0, 2), (0, 1)])[ax]
            uv = np.take_along_axis(flat, np.repeat(other[:, None], 4, 1), 2)
            face = ax * 2 + (sg > 0)
            turn, tile = r.choice([-1, 1], (6, 2))[face][:, None], r.integers(0, 2, (6, 2))[face][:, None]       # every face shows another quarter, turned another way
            swap = r.random(6)[face] < .5
            uv[swap] = uv[swap][..., ::-1]
            uv = (tile + .02 + .96 * (uv * turn * .5 + .5)) / 2
            p = np.stack([self.x + q[..., 0], self.y + q[..., 1], self.z(c[0], c[1]) - q[..., 2]], -1)[keep].reshape(-1, 3)
            n = (N_ @ M.T)[keep].reshape(-1, 3) * np.array([1, 1, -1])
            f = np.arange(len(p)).reshape(-1, 4)
            f = np.concatenate([f[:, [0, 2, 1]], f[:, [0, 3, 2]]])             # w runs toward -z, which turns the faces round
            a = np.c_[p, n, uv[keep].reshape(-1, 2)]
            _, first, back = np.unique(a.round(5), axis=0, return_index=True, return_inverse=True)
            a, f = a[first], back.reshape(-1)[f]
            place.add("Salt", "salt", a[:, :3], a[:, 3:6], a[:, 6:], f, tone)
            n_ += 1
        print(f"    vein: {n_} crystals, {len(big)} large")

    plain = crystal(np.random.default_rng(0), .01)


def broken_ice(place, r, x, P, S):
    """The edge of the ice over the niche: it broke off in blocks, and hangs over the salt by a hand's width, more here and less there"""
    row = np.median(S[:, np.abs(x - NICHE) < 9], 1)
    k0, k1 = int(np.searchsorted(row, 45.2)), int(np.searchsorted(row, 47.0))
    edge_ = [NICHE - 8.6]
    while edge_[-1] < NICHE + 8.6:
        edge_.append(edge_[-1] + min(.07 / r.random() ** .6, .60))
    jobs = []
    for a, b in zip(edge_, edge_[1:]):
        xs = np.linspace(a, b, max(2, int((b - a) / .07) + 1))
        drop_, out_, lean = r.uniform(.05, .11) + .10 * r.random() ** 3, r.uniform(.03, .09), r.uniform(-.25, .25)
        m = (xs - (a + b) / 2)
        cols = []
        for q, d_, o_ in zip(xs, drop_ + lean * m * .6 + .012 * r.normal(size=len(xs)), out_ + lean * m * .5 + .008 * r.normal(size=len(xs))):
            i = int(np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2))
            t = (q - x[i]) / (x[i + 1] - x[i])
            y, z = (P[k0:k1, i, c] * (1 - t) + P[k0:k1, i + 1, c] * t for c in (1, 2))
            e = int(np.argmin(np.abs(row[k0:k1] - 46.06)))                     # the corner
            front = lambda up: np.interp(y[e] + up, y[:e + 1][::-1], z[:e + 1][::-1])
            o_, d_ = max(o_, .02), max(d_, .03)
            up_ = z[e:][row[k0:k1][e:] < 46.45]                                # the roof, as far as it goes in
            in_ = min(.50, max(up_.max() - z[e], 0) * .6)
            out_z = min(front(0), front(.1), front(.2), up_[:4].min())
            roof = np.interp(in_ + z[e], np.maximum.accumulate(up_) + 1e-5 * np.arange(len(up_)), y[e:e + len(up_)])
            cols.append([(y[e] + .36, front(.36) + .05), (y[e] + .25, front(.25) - .3 * o_), (y[e] + .11, out_z - o_), (y[e] - .55 * d_, out_z - .9 * o_), (y[e] - d_, out_z - .25 * o_), (y[e] - .8 * d_, z[e] + .30 * in_), (min(roof, y[e] - .3 * d_) - .02, z[e] + .7 * in_), (roof + .06, z[e] + in_ + .02)])
        c = np.array(cols)
        G = np.concatenate([np.broadcast_to(xs[:, None, None], (*c.shape[:2], 1)), c], -1)
        G[:, 1:-1] += r.normal(size=G[:, 1:-1].shape) * np.array([0, .007, .007])
        G[0, :, 0] += .002
        G[-1, :, 0] -= .002
        jobs.append(G)
    F_ = []
    for G in jobs:
        q = np.stack([G[:-1, :-1], G[1:, :-1], G[1:, 1:], G[:-1, 1:]], 2).reshape(-1, 4, 3)
        F_ += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
        for side, turn in ((G[0], 1), (G[-1], -1)):                            # the broken faces between the blocks
            m = side.mean(0)
            t = np.stack([side, np.roll(side, -1, 0), np.broadcast_to(m, side.shape)], 1)
            F_.append(t[:, ::turn])
    f = np.concatenate(F_)
    n = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])
    f, n = f[np.linalg.norm(n, axis=1) > 1e-7], unit_(n[np.linalg.norm(n, axis=1) > 1e-7])
    _, same = np.unique(f.reshape(-1, 3).round(4), axis=0, return_inverse=True)
    same, N_ = same.reshape(-1), np.repeat(n, 3, 0)
    order = np.argsort(same)
    for g in np.split(order, np.flatnonzero(np.diff(same[order])) + 1):        # smooth over gentle bends, sharp at the breaks
        m = N_[g]
        N_[g] = unit_(((m @ m.T > .80)[..., None] * m[None]).sum(1))
    p = f.reshape(-1, 3)
    low = np.interp(p[:, 0], x, P[k0 + int(np.argmin(np.abs(row[k0:k1] - 46.06))), :, 1])
    white = np.clip(.62 + .5 * rough(p[:, 0], p[:, 1], p[:, 2], .5, 3) + .25 * (p[:, 1] < low - .02), .45, 1)[:, None]
    a = np.c_[p, N_, (p[:, 0] + .5 * p[:, 2]) / 5, (-p[:, 1] + .5 * p[:, 2]) / 5, white * np.array([.95, .98, 1.0])]
    _, first, back = np.unique(a.round(4), axis=0, return_index=True, return_inverse=True)
    a = a[first]
    place.add("Wall_Upper_02", "ice", a[:, :3], a[:, 3:6], a[:, 6:8], back.reshape(-1, 3), a[:, 8:])


def icicles(place, r, tops, long):
    """Thin cones hanging from the points `tops`"""
    a = np.arange(7) / 6 * 2 * np.pi
    for t, l in zip(tops, long):                                               # each grows out of the wall: its foot spreads and leans back into the ice
        w, k = .020 + .045 * l ** .7, np.array([0, .3, .7, 1.0])
        wide = np.array([2.2, .9, .36, .03]) * w * (1 + .2 * r.normal(size=4))
        p = np.stack([t[0] + wide[:, None] * np.cos(a) + .04 * l * k[:, None] * r.normal(), t[1] + .05 - l * np.repeat(k[:, None], 7, 1) + 2.5 * w * (k[:, None] == 0), t[2] + wide[:, None] * np.sin(a) + np.array([3.2, .9, 0, 0])[:, None] * w], -1)
        n = np.repeat(np.stack([np.cos(a), 0 * a + .12, np.sin(a)], -1)[None], 4, 0)
        i = np.arange(28).reshape(4, 7)
        f = np.concatenate([np.c_[i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel()], np.c_[i[:-1, :-1].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()]])
        place.add("Icicles", "layers", p.reshape(-1, 3), n.reshape(-1, 3), np.stack([np.tile(a / 40, 4) + r.random(), np.repeat(.33 + k * l / 64, 7)], -1), f, np.array([.9, 1.0, 1.05]) * r.uniform(.75, 1))


PAD = (52.0, 46.0)


def crack():
    place, r = Place("rogue_planet_crack", tiles(), ("frost", "layers", "bed", "floor", "salt", "ice", "salt_old")), np.random.default_rng(77)
    near, far = Wall(3, (-212, 58)), Wall(40)
    cuts = (-420, -200, -95, 10, 120, 420)
    x = np.r_[-206 - graded(0, .6, 13000, 1.13)[:0:-1], np.arange(-206, -172, .62), np.arange(-172, -154, .24), np.arange(-154, 10, .6), np.arange(10, 40, .34), 40 + graded(18, .6, 13000, 1.12)]
    uv = lambda name, P: P[..., [0, 2]] / {"frost": 7, "floor": 40}.get(name, 7)

    def ground_tint(x, z, away, wall):
        lip = sm(3.0, 1.2, away + .8 * rough(x, 0, z, 3, 3))[..., None]
        ice = (sm(8.5, 5.0, away + 2.2 * rough(x, 0, z, 5, 4)))[..., None]
        old = np.clip(.5 + .8 * rough(x, 3, z, 240, 4), 0, 1)[..., None] * sm(120, 500, away)[..., None]
        c = mix(np.ones(3), np.array([.20, .30, .38]), ice * .85)              # near the edge the frost is gone and bare ice shows
        c = mix(c, np.array([1.0, 1.02, 1.05]), lip)                           # on the lip new frost grows
        return mix(c, np.array([.62, .52, .45]), old * .7)
    # the plain
    gz = np.r_[np.arange(0, 3, .25), 3 + graded(7, .5, 13000, 1.12)][::-1]
    r0 = near.rim(x)
    X, Z = np.broadcast_to(x, (len(gz), len(x))), gz[:, None] + r0
    away = np.broadcast_to(gz[:, None], X.shape)
    pad = float(plain_height(np.array([PAD[0]]), np.array([PAD[1]]), np.array([46.0]), near)[0])
    top = np.stack([X, level_at(plain_height(X, Z, away, near), X, Z, PAD, pad) + drop(X, Z), Z], -1)
    place.sheet("Ground", top, [(0, len(top) - 1, "frost")], uv, ground_tint(X, Z, away, near), cuts, steep="layers")
    y0 = top[-1, :, 1] + near.slip(x)
    # the wall above the way down, and the wall below it, which stands farther out
    D = np.clip((12 - x) * .30, .02, SHELF)
    wide = (3.6 + .7 * rough(x, 0, 5.0, 14, 3)) * sm(17, 6, x) * sm(-186, -176, x) + 6.5 * sm(-146, -158, x) * sm(-186, -175, x)
    hole = lambda x, d: 1.9 * np.exp(-np.abs((x - NICHE) / 3.1) ** 4) * sm(45.9, 46.25, d)            # the niche in the salt
    zn = lambda d, s=None: r0 - near.out_at(x, d, s) + hole(x, d)
    s = near.rows()[:, None]
    d = np.maximum.accumulate(s + near.fold(x, s) + near.slip(x), 0)
    upper, lower = np.minimum(d, D + .4 * sm(0, .5, wide)), np.maximum(d, D)
    wall_uv = lambda S: lambda name, P: np.stack([(P[..., 0] + .5 * P[..., 2]) / 32, S / 64], -1) if name == "layers" else np.stack([(P[..., 0] + .5 * P[..., 2]), -P[..., 1]], -1) / 20
    bed = int(np.searchsorted(near.rows(), BED - .01))
    floor_y = float(np.interp(NICHE, x, y0)) - SHELF
    vein = Vein(NICHE, floor_y + 1.14)

    def wall_tint(P, S):
        """Near the heat the rock is bare; frost of new vapor sits on the topmost meters"""
        t = np.ones(P.shape)
        t = mix(t, np.array([1.08, 1.08, 1.08]), sm(2.5, 0, S)[..., None])
        t = mix(t, mix(np.array([.50, .475, .44]), np.array([1, .985, .95]), vein.stain(P)[..., None] * (P[..., 2] > -60)[..., None]), (sm(45.9, 46.2, S) * sm(49.2, 48.8, S))[..., None])       # old salt is dull with clay, and white around the vein
        return t * (1 - .55 * sm(130, 235, S))[..., None]
    for name, dd, push in (("Wall_Upper", upper, 0.0), ("Wall", lower, 1.0)):
        S = near.layer(x, dd)
        y = y0 - dd
        P = np.stack([np.broadcast_to(x, dd.shape), y, zn(dd, S) - push * wide], -1)
        way = np.abs(np.cross(P[1:, :-1] - P[:-1, 1:], P[1:, 1:] - P[:-1, :-1])).argmax(-1)
        flat_, aside = way == 1, way == 0
        old = (S[:-1, :-1] > SALT[0] + .05) & (S[1:, 1:] < SALT[1] + 1) & (np.abs(x[None, :-1] - NICHE) < 9) & (push == 0)      # old salt has its own picture about the niche, seen from the side that it faces most; rogueOldSalt() blends the three sides
        place.sheet(name, P, [(0, bed, "layers"), (bed, len(P) - 1, "bed")], wall_uv(S), wall_tint(P, S), cuts,
                    other=[(old & flat_, lambda n, P: P[..., [0, 2]] / 4, "salt_old"), (old & aside, lambda n, P: np.stack([P[..., 2], -P[..., 1]], -1) / 4, "salt_old"), (old & ~flat_ & ~aside, lambda n, P: np.stack([P[..., 0], -P[..., 1]], -1) / 4, "salt_old")] if old.any() else None)
        if push == 0:
            upper_mesh = P, S, dd
    if not LEVEL:
        broken_ice(place, np.random.default_rng(21), x, *upper_mesh[:2])
    zi, ze = zn(D), zn(D) - wide
    tread = lambda x, z: .10 * rough(x, 0, z, 2.6, 3)

    def path_y(px, pz):
        k = np.clip((np.interp(px, x, zi) + .5 - pz) / (np.interp(px, x, wide) + .5), 0, 1)
        a = np.arange(NICHE - 20, NICHE + 20, .1)                              # before the salt the ground is even
        flat_y = np.interp(px, a, ndi.gaussian_filter1d(np.interp(a, x, y0 - D), 22))
        quiet = sm(10, 7, np.abs(px - NICHE)) * sm(.92, .70, k)
        return mix(np.interp(px, x, y0 - D), flat_y, quiet) + tread(px, pz) * np.sin(np.pi * k) * (1 - .75 * quiet)
    xp = np.arange(-189, 18.5, .25)
    w_, in_ = np.interp(xp, x, wide), np.interp(xp, x, zi)
    bz = in_ + .5 - np.linspace(0, 1, 8)[:, None] * (w_ + .5)
    b = np.stack([np.broadcast_to(xp, bz.shape), path_y(np.broadcast_to(xp, bz.shape), bz), bz], -1)
    # its edge is broken ice that hangs over the drop a little, more here and less there
    bite = .62 + .55 * rough(xp, 0, 1.0, 6, 3) - .75 * sm(.10, .40, rough(xp, 4, 1.0, 2.6, 3)) + .42 * rough(xp, 8, 1.0, 1.1, 3) + .16 * np.random.default_rng(4).normal(size=len(xp))
    bite = np.clip(bite, .07, 1.5) * sm(.3, 1.6, w_)
    deep = (.55 + .5 * np.clip(rough(xp, 2, 2.0, 3, 3) + .5, 0, 1.5)) * sm(.3, 1.6, w_) + .05
    lip = [b]
    for out_, down in ((.55, .03), (.86, .09), (1.0, .20), (1.02, .42), (.80, .70), (.35, .90), (-.6, 1.0)):
        q = np.stack([xp, b[-1, :, 1] - down * deep, b[-1, :, 2] - out_ * bite], -1)
        k = min(1, 4 * down) * (out_ > 0)
        q += .16 * k * np.stack([rough(xp, down * 3, 20.0, 1.2, 3), .6 * rough(xp, down * 3, 30.0, 1.0, 3), rough(xp, down * 3, 40.0, .9, 3)], -1) * sm(.3, 1.6, w_)[:, None]
        q[:, 2] = np.where(out_ > 0, np.minimum(q[:, 2], b[-1, :, 2] - .03), q[:, 2])
        lip.append(q[None])
    b = np.concatenate(lip)
    b[:8, :, 1] -= .30 * sm(.86, .74, np.hypot((xp - NICHE) / 6.6, np.maximum(float(np.interp(NICHE, x, zi)) - 1.5 - b[:8, :, 2], 0) / 5.4))      # the ice before the salt lies over it
    shade_ = np.clip(.50 + .45 * rough(b[..., 0], 0, b[..., 2], 3, 4), .22, .9)[..., None] * np.array([.62, .78, .90])
    shade_[8:] = mix(shade_[8:], np.array([.85, .93, 1.0]), .6)
    place.sheet("Path", b, [(0, len(b) - 1, "frost")], uv, shade_, steep="layers")
    # the other side
    xs = np.r_[-graded(330, 2.0, 13000, 1.12)[:0:-1], graded(330, 2.0, 13000, 1.12)]
    r1 = far.rim(xs)
    other = lambda z: -W - (z - line(xs)) + line(xs)
    gf = graded(8, 1.0, 13000, 1.13)[:, None]
    Zf = other(r1) - gf
    Xf, aw = np.broadcast_to(xs, Zf.shape), np.broadcast_to(gf, Zf.shape)
    yf = plain_height(Xf, Zf, aw, far) + drop(Xf, Zf)
    place.sheet("Ground_Other", np.stack([Xf, yf, Zf], -1), [(0, len(gf) - 1, "frost")], uv, ground_tint(Xf, Zf, aw, far), (-420, 120, 420), steep="layers")
    s = far.rows(True)[:, None]
    d = np.maximum.accumulate(s + far.fold(xs, s) + far.slip(xs), 0)
    S = far.layer(xs, d)
    P = np.stack([np.broadcast_to(xs, d.shape), yf[0] + far.slip(xs) - d, other(r1 - far.out_at(xs, d, S))], -1)
    bed = int(np.searchsorted(far.rows(True), BED - .01))
    place.sheet("Wall_Other", P, [(0, bed, "layers"), (bed, len(P) - 1, "bed")], wall_uv(S), wall_tint(P, S), (-420, -95, 120, 420), True)
    # the floor, and the ice and rock that fell on it
    zf = np.linspace(34, -W - 34, 30)[:, None] + line(xs)
    X3 = np.broadcast_to(xs, zf.shape)
    heap = 15 * np.exp(-((zf - line(xs) + 45) / 12) ** 2) + 15 * np.exp(-((zf - line(xs) + W - 45) / 12) ** 2)
    F = np.stack([X3, -DEEP + 11 + 4 * rough(X3, 0, zf, 60, 4) + drop(xs, 0) + heap * np.clip(.5 + rough(X3, 0, zf, 40, 3), 0, 1.4), zf], -1)
    place.sheet("Floor", F, [(0, 29, "floor")], uv, np.ones_like(F), (-420, 420))
    for i in range(130):
        q, side = r.uniform(-700, 500), r.random() < .5
        size = min(1.6 / r.random() ** .6, 13)
        z = float(line(np.array([q]))[0]) + (-40 - r.exponential(7) if side else -W + 40 + r.exponential(7))
        loose(place, "Fallen", "bed", r, np.array([q, -DEEP + 18 + .25 * size, z]), size, (1.2, .9, 1), 1, (.62, .62, .66), 2)
    # blocks that broke from the other wall and lodged on its slipped steps, and on the edge
    for i in range(70):
        j = r.integers(0, len(far.b) - 2)
        q = far.b[j] + r.uniform(2, max(3, far.b[j + 1] - far.b[j] - 2))
        if abs(q) > 480 or far.down[j] < 2.5:
            continue
        k, size = int(np.argmin(abs(xs - q))), r.uniform(1.2, 5)
        loose(place, "Fallen", "layers", r, np.array([q, yf[0, k] + .3 * size, Zf[0, k] - r.uniform(1, 7)]), size, (1.3, .8, 1), 2, (.8, .92, 1.0), .6, .5)
    top_y = lambda q, off: float(top[np.argmin(abs(gz - off)), np.argmin(abs(x - q)), 1])
    for i in range(150):                                                       # on the near edge and the plain
        q, off = r.uniform(-230, 150), .8 + r.exponential(14)
        size = min(.10 / r.random() ** .75, 2.2)
        zz = float(r0[np.argmin(abs(x - q))]) + off
        if max(abs(q - PAD[0]) / 14, abs(zz - PAD[1]) / 12) < 1 or (abs(q - 30) < 4 and off < 4):
            continue
        loose(place, "Stones", "layers", r, np.array([q, top_y(q, off) + .2 * size, zz]), size, (1.2, .8, 1), 3 if size > 1.3 else 2 if size > .45 else 1, (.75, .9, 1.0), .5, .6)
    for i in range(170):                                                       # on the way down, against the wall or near the drop
        q = r.uniform(-184, 8)
        k = int(np.argmin(abs(x - q)))
        size = min(.05 / r.random() ** .7, .55)
        t = r.beta(.5, .9)
        if abs(q - NICHE) < 4.5:
            continue
        loose(place, "Stones", "layers", r, np.array([q, y0[k] - D[k] + .2 * size, zi[k] - .2 - t * max(wide[k] - .5, 0)]), size, (1.1, .8, 1), 2 if size > .28 else 1, (.7, .88, 1.0), .7, .7)
    # icicles under the ledges and the lip
    tops = []
    for e, h in zip(near.edges, near.tags[:, 1]):
        if h < .62:
            continue
        q = np.cumsum(r.exponential(1.0, 260)) - 205
        q = q[q < 60]
        k = np.abs(x[None] - q[:, None]).argmin(1)
        dd = e - .09 + near.fold(x[k], np.full(len(k), e))
        good = ~((D[k] > 1) & (e > D[k] - .5) & (wide[k] > .5)) & (rough(q, e * 9., 1., 9, 2) > .12) & ((dd < D[k]) | (wide[k] < .1))
        tops += list(np.c_[x[k], y0[k] - dd, r0[k] - near.out_at(x[k], dd) + hole(x[k], dd) - .02][good])
    tops = [tops[i] for i in r.permutation(len(tops))[:350]]
    icicles(place, r, tops, np.minimum(.10 / r.random(len(tops)) ** .55, 1.1))
    # the salt
    r = np.random.default_rng(12)
    P, S, dd = upper_mesh
    i = np.arange(P.shape[0] * P.shape[1]).reshape(P.shape[:2])
    f = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
    t = P.reshape(-1, 3)[f]
    vein.on(t[(np.abs(t[..., 0] - NICHE) < 3.2).any(1) & (np.abs(t[..., 1] - vein.y) < 1.3).any(1) & (S.reshape(-1)[f] > 46.35).all(1)])
    place.stuff(dict(salt_crust=vein.crust(r)), ("salt_crust",))
    vein.sheet(place)
    vein.crystals(place, r)
    # the ice before it, where the player stands: even and rounded, and banked up against the wall
    gx = graded(3.6, .068, 7, 1.10)
    gx = np.r_[-gx[:0:-1], gx] + NICHE
    zk = float(np.interp(NICHE, x, zi))
    gz_ = graded(4.2, .068, 7.5, 1.10)
    px, pz = np.meshgrid(gx, gz_)
    pz = np.interp(px, x, zi) + .45 - pz
    o = np.hypot((px - NICHE) / 6.6, np.maximum(zk - 1.5 - pz, 0) / 5.4)
    even = ndi.gaussian_filter1d(np.interp(gx_ := np.arange(NICHE - 14, NICHE + 14, .1), x, zi), 9)
    bank = .16 * np.exp(-np.maximum(np.interp(px, gx_, even) - pz + .1, 0) / .45)
    py = path_y(px, pz) + .045 - .45 * sm(.86, .97, o + .05 * rough(px, 0, pz, 1.6, 2)) - sm(.97, 1.08, o) + bank * sm(1, .6, o) + .012 * rough(px, 1, pz, 1.3, 2)
    place.sheet("Path", np.stack([px, py, pz], -1), [(0, len(gz_) - 1, "ice")], lambda n, P: P[..., [0, 2]] / 5, np.clip(.86 + .2 * rough(px, 0, pz, 2.2, 4), .5, 1)[..., None] * np.array([.95, .98, 1.0]))
    m = place.m
    m.j["nodes"][0]["extras"].update(up=[.8451, -.4993, .1911], x_runs="along the crack")
    landing(m, PAD, pad, (.944, .33), ((300, 90), (190, 45), (100, 20), (40, 8), (0, 2.5)))
    marker(m, "Interact_01", tuple(float(v) for v in vein.largest), (0, 0, -1))
    print("    largest crystal at", vein.largest.round(2).tolist(), "floor", round(floor_y, 2))
    marker(m, "Stand_02", (NICHE + .5, floor_y + .1, zk - 2.0), (0, 0, 1))
    i = int(np.argmin(abs(x - 30)))
    marker(m, "Stand_01", (30.0, float(top[np.argmin(abs(gz - .9)), i, 1]), float(r0[i]) + .9), (0, 0, -1))
    place.save(os.path.join(OUT, "rogue_planet_crack.glb"))


WIND = unit_(np.array([.86, 0, -.5]))                                         # the way the last wind blew, before the air froze


def dark():
    place, r = Place("rogue_planet_dark", tiles(), ("frost", "layers", "bed")), np.random.default_rng(5)
    pad_at, mid = (26.0, 14.0), (6.0, -4.0)
    ridge = lambda x: -46 + .22 * x + 9 * np.sin(x / 47)                       # where two sheets of the old sea's ice met
    spots = []
    for n, lim, big in ((120, 130, 1.0), (170, 900, 1.5)):
        for _ in range(n):
            sx, so = r.uniform(-lim, lim), r.normal(0, 4.2 * big)
            if big > 1 and abs(sx) < 125:
                continue
            size = big * (r.uniform(1.3, 3.0) if r.random() < .58 else r.uniform(3.5, 7.0))
            spots.append([sx, ridge(sx) + so, size, so])
    spots.sort(key=lambda q: -q[2])
    kept = []
    for q in spots:                                                            # no two large ones in the same place
        if all(math.hypot(q[0] - k[0], q[1] - k[1]) > .62 * (q[2] + k[2]) * .8 for k in kept):
            kept.append(q)
    rad = [0.3]
    while rad[-1] < 13000:
        rad.append(rad[-1] + max(.42, .0135 * rad[-1]) * (1 if rad[-1] < 220 else 1.9))
    rad = np.array(rad)[::-1, None]
    a = np.linspace(0, 2 * np.pi, 433)[None]
    X, Z = mid[0] + rad * np.cos(a), mid[1] + rad * np.sin(a)
    X[:, -1], Z[:, -1] = X[:, 0], Z[:, 0]
    import ground_tiles as gt
    g = lambda t: torch.from_numpy((t / 400 % 1).astype(np.float32)).to(DEV)

    def height(X, Z):
        R = np.hypot(X, Z)
        off = Z - ridge(X)
        h = .7 * rough(X, 0, Z, 70, 3) + 2.4 * np.exp(-(off / 8) ** 2) * np.clip(.55 + .5 * rough(X, 0, 0 * Z, 34, 2), 0, 2)
        u, v = X * WIND[0] + Z * WIND[2], -X * WIND[2] + Z * WIND[0]           # along the wind, across it
        carve = rough(u * .16, 5, v, 1.9, 4, .55)                              # the wind cut the frost into long low ribs, steep on the side it came from
        h = h + .25 * np.clip(carve, -.5, 1.4) * np.clip(.55 + .8 * rough(X, 9, Z, 24, 2), .12, 1.3) * sm(900, 200, R)
        d1, d2, _ = (q.cpu().numpy() for q in gt.cells(g(X + 2.2 * rough(X, 1, Z, 12, 3)), g(Z + 2.2 * rough(X, 2, Z, 12, 3)), 21, 6))
        h = h - .30 * np.exp(-((d2 - d1) * 19 / .6) ** 2) * sm(260, 120, R)  # the cold shrank the ground, and it split into plates 20 m wide
        for sx, sz, size, so in kept:                                          # frost piled up behind each slab, away from the wind
            if abs(sx) > 130 or size < 1.6:
                continue
            du, dv = (X - sx) * WIND[0] + (Z - sz) * WIND[2], -(X - sx) * WIND[2] + (Z - sz) * WIND[0]
            h = h + .42 * size * np.exp(-(dv / (.55 * size)) ** 2) * sm(-.6 * size, .25 * size, du) * np.exp(-np.maximum(du, 0) / (1.5 * size))
        h = h + 3 * sm(250, 1500, R) * rough(X, 0, Z, 500, 4) + 170 * sm(3800, 9500, R) * np.clip(.2 + rough(X, 0, Z, 3600, 5, .55), 0, 2)
        return level_at(h, X, Z, pad_at, .1)
    P = np.stack([X, height(X, Z) + drop(X, Z), Z], -1)
    far_ = sm(120, 600, np.hypot(X, Z))
    old = np.clip(.40 + .9 * ((1 - far_) * rough(X * .4, 3, Z, 30, 4) + far_ * rough(X * .5, 3, Z, 600, 3)), 0, 1)[..., None]      # small stains close by; far out only the large ones, which the coarse ground can carry
    tint = mix(np.array([.92, .95, 1.0]), np.array([.56, .47, .42]), old * .6) * .92
    uv = lambda name, P: P[..., [0, 2]] / 7
    edge = int(np.argmin(abs(rad[:, 0] - 220)))
    place.sheet("Ground", P, [(edge, len(P) - 1, "frost")], uv, tint, (-60, 12, 80), True)
    place.sheet("Ground_Ring", P, [(0, edge, "frost")], uv, tint, (), True)
    low = {k: v for k, v in place.got.items()}
    place.got = {k.replace("Ground_Far", "Ground"): [] for k in low}
    for k, v in low.items():
        place.got[k.replace("Ground_Far", "Ground").replace("Ground_Ring", "Ground_Far")] = v
    def ground(x, z):
        x, z = np.atleast_1d(x).astype(float)[None], np.atleast_1d(z).astype(float)[None]
        return (height(x, z) + drop(x, z))[0]
    for q, y in zip(kept, ground([q[0] for q in kept], [q[1] for q in kept])):
        slab(place, r, q[0], q[1], q[2], float(y))
    loosen = []
    for _ in range(150):                                                       # rubble at the foot of the ridge
        sx = r.uniform(-120, 120)
        sz = ridge(sx) + r.normal(0, 6.5)
        size = min(.16 / r.random() ** .7, 1.3)
        loosen.append((sx, sz, size, .25, ("layers", (1.3, .7, 1), 3 if size > .5 else 2, (.7, .88, 1.0), .5, .6)))
    n = 0
    while n < 34:                                                              # a few stones on the plain, dropped by the ice
        sx, sz = r.uniform(-70, 90), r.uniform(-34, 75)
        size = min(.09 / r.random() ** .8, 1.1)
        if sz < ridge(sx) + 9 or max(abs(sx - pad_at[0]) / 14, abs(sz - pad_at[1]) / 12) < 1:
            continue
        loosen.append((sx, sz, size, .15, ("bed", (1.2, .8, 1), 3, (.9, .85, .8), .72, .5)))
        n += 1
    for (sx, sz, size, lift, (mat, *how)), y in zip(loosen, ground([q[0] for q in loosen], [q[1] for q in loosen])):
        loose(place, "Rubble", mat, r, np.array([sx, y + lift * size, sz]), size, *how)
    m = place.m
    m.j["nodes"][0]["extras"].update(up=[.1398, .9714, -.1917], x_runs="away from the moon's side, level")
    landing(m, pad_at, .1, (.45, 1.0), ((300, 90), (190, 45), (100, 20), (40, 8), (0, 2.5)))
    marker(m, "Stand_01", (6, ground(6, 16)[0], 16), (-.2, 0, -1))
    big = min((q for q in kept if q[2] > 4), key=lambda q: abs(q[0] + 4))
    marker(m, "Interact_01", (big[0], ground(big[0], big[1])[0] + 1.2, big[1] + .6 * big[2]), (0, 0, -1))
    place.save(os.path.join(OUT, "rogue_planet_dark.glb"))


def slab(place, r, sx, sz, size, ground):
    """A plate of sea ice, broken off and pushed up on end: thick, layered, its edges chipped, frost on what faces up"""
    thick = np.clip(.34 * size, .55, 2.3) * r.uniform(.85, 1.2)
    k = r.integers(4, 7)
    a = np.sort(r.uniform(0, 2 * np.pi / k * .6, k) + np.arange(k) * 2 * np.pi / k)
    poly = np.c_[np.cos(a), np.sin(a)] * (size * r.uniform(.72, 1.1, k))[:, None] * np.array([1.25, .8])
    near = abs(sx) < 130
    gap = (.28 if size > 2.5 else .22) if near else 1.2
    out = []
    for i in range(k):                                                         # every break runs crooked: cut in the middle again and again
        q = [poly[i], poly[(i + 1) % k]]
        while np.linalg.norm(q[0] - q[1]) > gap:
            z = [q[0]]
            for u, v in zip(q[:-1], q[1:]):
                e = v - u
                z += [(u + v) / 2 + np.array([-e[1], e[0]]) * r.normal(0, .13), v]
            q = z
        out += q[:-1]
    poly = np.array(out)
    n, c = len(poly), poly.mean(0)
    w = np.linalg.norm(poly - c, axis=1, keepdims=True)
    wear = .5 + .5 * rough(np.arange(n) * .37, sx, sz, 2, 3)[:, None]
    bite = lambda m_: c + (poly - c) * (1 - m_ / w)                            # the outline drawn in by m_ meters
    h = thick / 2
    way, calm = (poly - c) / w, w[:, 0]                                        # toward the middle the outline loses its teeth, so that the broad face lies even
    for _ in range(3):
        calm = np.convolve(np.r_[calm[-n // 6:], calm, calm[:n // 6]], np.ones(2 * (n // 6) + 1) / (2 * (n // 6) + 1), "same")[n // 6 + (1 if n % 6 else 0):][:n]
    calm = np.minimum(calm, w[:, 0])[:, None]
    flat = lambda t: c + way * (calm * t)
    swell = lambda u, v: .03 * rough(u, v, sx, 1.5, 2)
    rows = [(flat(t), h) for t in ((.22, .44, .64, .80) if near else (.5,))]  + [(bite(np.minimum(.42 + .2 * wear, w * .14)), h - .02), (bite(.10 + .28 * np.abs(wear)), h - .09), (bite(.02 + .10 * np.abs(wear)), h - .16 - .10 * np.abs(wear[:, 0]))]
    q = np.linspace(.72, -.8, 6 if near else 2)
    for t in q:
        rows.append((bite(.12 * (1 + rough(np.arange(n) * .3, t * 3 + sx, sz, 1.6, 3)[:, None]) + .14 * (1 - t) * r.uniform(.2, 1)), h * t))
    rows += [(bite(.30 + .2 * wear), .02 - h), (bite(w * .6), -h)]
    ring = np.array([np.c_[p2, np.full(n, y) if np.ndim(y) == 0 else y] for p2, y in rows])
    even = 5 if near else 2
    ring[even + 1:-2, :, 2] += .05 * rough(ring[even + 1:-2, :, 0], ring[even + 1:-2, :, 2], sx, .9, 2)
    caps = np.array([[*c, h], [*c, -h]])
    p = np.r_[ring.reshape(-1, 3), caps]
    flat_xy = p[:, :2].copy()
    i = np.arange(len(ring) * n).reshape(len(ring), n)
    j = np.roll(i, -1, 1)
    f = np.concatenate([np.c_[i[:-1].ravel(), i[1:].ravel(), j[1:].ravel()], np.c_[i[:-1].ravel(), j[1:].ravel(), j[:-1].ravel()], np.c_[i[0], j[0], np.full(n, len(p) - 2)], np.c_[j[-1], i[-1], np.full(n, len(p) - 1)]])
    tilt, yaw, lean = r.uniform(.3, 1.2) * (1 if r.random() < .8 else -1), r.normal(0, .55), r.normal(0, .2)
    cy, sy, ct, st, cl, sl = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt), math.cos(lean), math.sin(lean)
    M = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]]) @ np.array([[cl, -sl, 0], [sl, cl, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.]])
    run = np.linalg.norm(np.diff(np.r_[poly, poly[:1]], axis=0), axis=1).cumsum()
    o = r.random()
    side = np.abs(unit_(normals(p, f))[:, 2]) < .8
    uv = np.where(side[:, None], np.c_[np.r_[np.tile(run, len(ring)), 0, 0] / 32 + o, .28 + (h - p[:, 2]) / 64 * 1.6], np.c_[p[:, 0] / 32 + o, .50 + p[:, 1] / 64])
    p = p @ M.T + np.array([sx, ground + size * .42 * abs(st) * r.uniform(.3, .95), sz])
    if np.einsum("ij,ij->i", np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), p[f].mean(1) - p.mean(0)).sum() < 0:
        f = f[:, ::-1]
    nn = normals(p, f)
    lid = even * n                                                             # the broad face is one even sheet of ice: its normals come from its own low swells, not from its triangles
    top, e = np.r_[np.arange(lid), len(p) - 2], .05
    q = flat_xy[top]
    g = np.stack([-(swell(q[:, 0] + e, q[:, 1]) - swell(q[:, 0] - e, q[:, 1])) / (2 * e), -(swell(q[:, 0], q[:, 1] + e) - swell(q[:, 0], q[:, 1] - e)) / (2 * e), np.ones(len(q))], 1)
    nn[top[:lid - n]], nn[top[-1]] = (unit_(g) @ M.T)[:lid - n], (unit_(g) @ M.T)[-1]
    low = np.r_[np.arange(len(p) - 2 - n, len(p) - 2), len(p) - 1]
    nn[low] = -M[:, 2]
    skin = np.where(np.isin(np.arange(len(p)), np.r_[top, low])[:, None], flat_xy, p[:, [0, 2]]) / 7
    face = nn[f].mean(1)
    white = face[:, 1] + .25 * (face @ WIND) > .50 + .22 * rough(*p[f].mean(1).T, 1.1, 3)
    up_ = M[1, 2] + .25 * (M[:, 2] @ WIND)
    isin = np.isin(f, top).all(1)
    white[isin] = up_ > .42
    white[np.isin(f, low).all(1)] = -up_ > .42
    # where the crooked edge folds over itself, two faces share a place: they get the same material, or they would flicker
    A, B, C = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    nf = np.cross(B - A, C - A)
    nf /= np.maximum(np.linalg.norm(nf, axis=1, keepdims=True), 1e-12)
    mid, w, b = (A + B + C) / 3, np.flatnonzero(white), np.flatnonzero(~white)
    reach = np.sqrt(np.maximum.reduce([((v - mid) ** 2).sum(1) for v in (A, B, C)]))
    if len(w) and len(b):
        small = np.quantile(reach, .98)                                        # the few long ones lie in the broad faces and never fold
        pairs = cKDTree(mid[w]).sparse_distance_matrix(cKDTree(mid[b]), 2 * small, output_type="coo_matrix")
        i, j = w[pairs.row], b[pairs.col]
        ok = ((nf[i] * nf[j]).sum(1) > .97) & (pairs.data < reach[i] + reach[j]) & (np.abs(((mid[i] - mid[j]) * nf[j]).sum(1)) < .016 + .25 * reach[i])
        i, j = i[ok], j[ok]
        u, v = B[j] - A[j], C[j] - A[j]
        uu, vv, uv_ = (u * u).sum(1), (v * v).sum(1), (u * v).sum(1)
        det = np.maximum(uu * vv - uv_ ** 2, 1e-15)
        for a1, a2, a3 in np.array([(q, k, 6 - q - k) for q in range(7) for k in range(7 - q)]) / 6 * .98 + .02 / 3:
            d = a1 * A[i] + a2 * B[i] + a3 * C[i] - A[j]
            du, dv = (d * u).sum(1), (d * v).sum(1)
            s_, t_ = (vv * du - uv_ * dv) / det, (uu * dv - uv_ * du) / det
            white[i[(np.abs((d * nf[j]).sum(1)) < .016) & (s_ > .01) & (t_ > .01) & (s_ + t_ < .99)]] = False
    for mat, g, t in (("layers", f[~white], np.array([.82, .94, 1.0]) * r.uniform(.7, 1)), ("frost", f[white], np.array([.92, .95, 1.0]))):
        if len(g):
            used, back = np.unique(g, return_inverse=True)
            place.add("Slabs" if near else "Slabs_Far", mat, p[used], nn[used], (uv if mat == "layers" else skin)[used], back.reshape(-1, 3), t)


def choose():
    """Where on the globe the two places lie: up, and the way x runs"""
    r = np.random.default_rng(1)
    n = r.normal(size=(400000, 3)).astype(np.float32)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    p = torch.from_numpy(n).to(DEV)
    near, warm = (q.cpu().numpy() for q in rift(p, 1e-4))
    sky, M = np.array(U["uSkyWay"]), np.array(U["uMoon"][:3])
    to = M - n
    high = (to * n).sum(1) / np.linalg.norm(to, axis=1)
    ax, h = noise(p, 1.3, 1e-4)[0].cpu().numpy(), skin(p, *rift(p, 1e-4), 1e-4)[1].cpu().numpy()
    deg = lambda v: (round(math.degrees(math.asin(v[1])), 2), round(math.degrees(math.atan2(-v[2], v[0])), 2))
    a = np.argmin(np.where((near < .5) & (warm > .9), np.abs(n @ sky - .45), 9))
    b = np.argmin(np.where((warm < .01) & (h < .12) & (ax < .5), np.abs(high - .24) + np.abs(n @ sky - .45) * .8, 9))
    for k, i in (("crack", a), ("dark", b)):
        print(k, "up", n[i].round(4).tolist(), "lat, lon", deg(n[i]), "warm", warm[i].round(3), "moon", round(math.degrees(math.asin(high[i])), 1), "degrees up, bright sky", round(math.degrees(math.asin(n[i] @ sky)), 1))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for job in sys.argv[1:] or ["globe", "moon", "crack", "dark"]:             # crack:1 makes only that version of a place
        job, _, one = job.partition(":")
        for LEVEL in ([int(one)] if one else range(3) if job in ("crack", "dark") else [0]):
            globals()[job]()
