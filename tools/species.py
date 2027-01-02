"""Builds a living person of any people: the human officers' face and body, remolded by what their world did to them.

    python tools/run_blender.py --python tools/species.py <people> <out.glb> [age=adult] [height=1.9] [fast]           people: a name in PEOPLE, below. fast: small pictures, for looking
    python tools/retarget.py <out.glb> species=<people>                                  then every clip that a person has

No Blender, but it needs a turn on the graphics card like every other run there: with the card's memory full it takes ten times as long. About a minute and a half otherwise. How a person comes about:

1. MakeHuman's body (the same points, UVs and weights for everybody) with the macros and targets of the table: `body`, `face`.
2. `warp`: bends space around the head and body, for what targets can't do, such as a taller skull. Face shapes go through the same bend, so they still fit.
3. `layers`: sculpting. Each layer gives a height in meters for a place on a *plain human head* (the template), so a layer fits every face and every age. Coarse parts
   move the mesh, and all of it goes into the normal map, so an edge is sharper than the mesh.
4. `skin`: color from what lies under it (blood, bone, sun, horn), relief from pores, creases and grain, and how wet or dull it is.
5. Eyes in two skins: a white ball with a sunken iris, and a clear cornea over it that carries the highlight. A wet line on the lower lid, lids that close on the eye, teeth, tongue, and
   brows, hair, plates, horns or beaded plaits if the people has them. Every build prints how wide the shoulders are, in head widths (`build_of`).
6. The 51 bones, 27 face shapes, `Mouth_Talk` and `Blink`, the same names as on the officers.

A new people is a row in PEOPLE and, if it needs one, a layer. An age is a row in AGES: it mixes the same settings.
"""
import glob
import gzip
import json
import math
import os
import struct
import sys

import numpy as np
import scipy.sparse as sp
import torch
import torch.nn.functional as F
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import skin as paint  # noqa: E402
from people import Body, DATA, FACE, read  # noqa: E402

ASSETS = os.path.join(HERE, "makehuman", "assets")
D = "cuda" if torch.cuda.is_available() else "cpu"
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(((x - a) / (b - a)).clip(0, 1))       # numpy and torch
tens = lambda a: torch.tensor(np.asarray(a), device=D, dtype=torch.float32)

SHAPES = {
    **{f"viseme_{v}": {f"viseme_{v}": 1} for v in "sil PP FF TH DD kk CH SS nn RR aa E I O U".split()},
    "blink": {"eyeBlinkLeft": 1, "eyeBlinkRight": 1},
    "smile": {"mouthSmileLeft": .85, "mouthSmileRight": .85, "cheekSquintLeft": 1, "cheekSquintRight": 1, "eyeSquintLeft": .30, "eyeSquintRight": .30},
    "frown": {"mouthFrownLeft": .9, "mouthFrownRight": .9, "browDownLeft": .20, "browDownRight": .20, "browInnerUp": -.20},
    "brows_up": {"browInnerUp": .8, "browOuterUpLeft": .9, "browOuterUpRight": .9},
    "brows_down": {"browDownLeft": .75, "browDownRight": .75, "browInnerUp": -.70}, "brows_worried": {"browInnerUp": 1, "mouthFrownLeft": .2, "mouthFrownRight": .2},
    "eyes_wide": {"eyeWideLeft": 1, "eyeWideRight": 1}, "squint": {"eyeSquintLeft": 1, "eyeSquintRight": 1},
    "look_left": {"eyeLookOutLeft": 1, "eyeLookInRight": 1}, "look_right": {"eyeLookInLeft": 1, "eyeLookOutRight": 1},
    "look_up": {"eyeLookUpLeft": 1, "eyeLookUpRight": 1}, "look_down": {"eyeLookDownLeft": 1, "eyeLookDownRight": 1}}      # as in person.py, which needs Blender; the smile reaches the eyes, and the inner ends of the brows lead in a frown, or it looks sad
LOOK = {"look_left": (24, 0), "look_right": (-24, 0), "look_up": (0, -18), "look_down": (0, 20)}
NAMES = {"pelvis": "hips", "spine_01": "spine", "spine_02": "spine", "spine_03": "chest", "neck_01": "neck", "head": "head", "clavicle": "shoulder", "upperarm": "upper_arm",
         "lowerarm": "forearm", "hand": "hand", "thigh": "thigh", "calf": "shin", "foot": "foot", "ball": "toes"}
FINGERS = ("thumb", "index", "middle", "ring", "pinky")


# ---------------------------------------------------------------- the body

class Base:
    """MakeHuman's mesh, its shapes for one person, and the template: a plain human on which every layer and every picture finds its place."""

    def __init__(self, body, face, origin=(1 / 3, 1 / 3, 1 / 3)):
        Body.shape, kept = self._quiet(origin), Body.shape
        try:
            b = Body(**body)
        finally:
            Body.shape = kept
        plain = Body()
        self.faces, self.fuv = np.array(b.faces), np.array(b.face_uv)
        self.uv, self.part = np.array(b.uv), np.array(b.face_group)
        self.group, self.delta = b.group, b.delta
        for n, w in face.items():
            b.shape(n, w)
        self.v, self.T = b.v, plain.v
        self.T = self.T - self.T[self.group["helper-l-eye"]].mean(0) * [0, 1, 1]          # the template's origin lies between its eyes
        self.height = 1.0

    @staticmethod
    def _quiet(origin):
        """Body mixes the three origins evenly; here each has its own share."""
        share, old = dict(zip(("african", "asian", "caucasian"), origin)), Body.shape

        def shape(self, name, amount=1.0):
            r = name.rpartition("/")[2].split("-")[0]
            return old(self, name, amount * 3 * share[r] if r in share else amount)
        return shape


def catmull(faces, n):
    """One smooth subdivision of quads: the matrix that makes the new points from the old, and the new faces as (4 per old face). Corners: old point, edge, middle, edge."""
    m = len(faces)
    e = np.stack([faces, np.roll(faces, -1, 1)], 2).reshape(-1, 2)
    key = np.sort(e, 1)
    ed, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.reshape(m, 4)
    k = len(ed)
    Fm = sp.csr_matrix((np.full(4 * m, .25), (np.repeat(np.arange(m), 4), faces.ravel())), (m, n))
    Em = sp.csr_matrix((np.full(2 * k, .5), (np.repeat(np.arange(k), 2), ed.ravel())), (k, n))
    EF = sp.csr_matrix((np.ones(4 * m), (inv.ravel(), np.repeat(np.arange(m), 4))), (k, m))
    rim = cnt == 1
    inner = sp.diags((~rim).astype(float))
    Enew = inner @ (Em * .5 + sp.diags(.5 / np.maximum(cnt, 1)) @ EF @ Fm) + sp.diags(rim.astype(float)) @ Em
    VF = sp.csr_matrix((np.ones(4 * m), (faces.ravel(), np.repeat(np.arange(m), 4))), (n, m))
    VE = sp.csr_matrix((np.ones(2 * k), (ed.ravel(), np.repeat(np.arange(k), 2))), (n, k))
    val = np.asarray(VE.sum(1)).ravel()
    nf = np.maximum(np.asarray(VF.sum(1)).ravel(), 1)
    vr = np.maximum(val, 1)
    Vin = sp.diags(1 / (nf * vr)) @ VF @ Fm + sp.diags(2 / (vr * vr)) @ VE @ Em + sp.diags((vr - 3) / vr)
    VR = VE @ sp.diags(rim.astype(float))
    onrim = np.asarray(VR.sum(1)).ravel() > 0
    Vrim = sp.diags(.5 / np.maximum(np.asarray(VR.sum(1)).ravel(), 1)) @ VR @ Em + sp.diags(np.full(n, .5))
    Vnew = sp.diags((~onrim).astype(float)) @ Vin + sp.diags(onrim.astype(float)) @ Vrim
    S = sp.vstack([Vnew, Enew, Fm]).tocsr()
    c, en, ep, mid = faces, n + inv, n + np.roll(inv, 1, 1), np.repeat(n + k + np.arange(m)[:, None], 4, 1)
    return S, np.stack([c, en, mid, ep], 2).reshape(-1, 4)


def split_uv(uv):
    """The same subdivision for one UV per corner (faces, 4, 2): straight."""
    n, p, m = (uv + np.roll(uv, -1, 1)) / 2, (uv + np.roll(uv, 1, 1)) / 2, np.repeat(uv.mean(1, keepdims=True), 4, 1)
    return np.stack([uv, n, m, p], 2).reshape(-1, 4, 2)


class Piece:
    """Some faces of the body, made finer. S makes its points from the body's."""

    def __init__(self, base, on, levels, uv):
        f = base.faces[on]
        used, f = np.unique(f, return_inverse=True)
        f = f.reshape(-1, 4)
        S = sp.csr_matrix((np.ones(len(used)), (np.arange(len(used)), used)), (len(used), len(base.v)))
        for _ in range(levels):
            s, f = catmull(f, S.shape[0])
            S, uv = (s @ S).tocsr(), split_uv(uv)
        self.S, self.faces, self.uv = S, f, uv
        self.T = S @ base.T

    def normals(self, P):
        f = self.faces
        n = np.cross(P[f[:, 2]] - P[f[:, 0]], P[f[:, 3]] - P[f[:, 1]])
        N = np.zeros_like(P)
        for i in range(4):
            np.add.at(N, f[:, i], n)
        return unit(N)


def fitted(path, v):
    """A MakeHuman accessory (teeth, tongue, lashes) on these body points: its points, faces and UVs."""
    V = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1) * 10               # MakeHuman's own axes and decimeters
    scale, rows, obj, on = np.ones(3), [], None, False
    for line in open(path, encoding="utf8"):
        w = line.split()
        if len(w) > 2 and w[0] in ("x_scale", "y_scale", "z_scale"):
            a = "xyz".index(w[0][0])
            scale[a] = abs(V[int(w[1]), a] - V[int(w[2]), a]) / float(w[3])
        elif w and w[0] == "obj_file":
            obj = w[1]
        elif w and w[0] == "verts":
            on = True
        elif on and len(w) in (1, 9) and w[0].isdigit():
            rows.append([int(w[0])] * 3 + [1, 0, 0, 0, 0, 0] if len(w) == 1 else [float(x) for x in w])
        elif on and w and not w[0].isdigit():
            on = False
    R = np.array(rows, float)
    i = R[:, :3].astype(int)
    P = (V[i] * R[:, 3:6, None]).sum(1) + R[:, 6:] * scale
    uv, fs, fu = [], [], []
    for line in open(os.path.join(os.path.dirname(path), obj), encoding="utf8"):
        w = line.split()
        if w and w[0] == "vt":
            uv.append([float(x) for x in w[1:3]])
        elif w and w[0] == "f":
            c = [x.split("/") for x in w[1:]]
            c = c + [c[-1]] * (4 - len(c))
            fs.append([int(x[0]) - 1 for x in c])
            fu.append([int(x[1]) - 1 for x in c])
    return np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1) * .1, np.array(fs), np.array(uv)[np.array(fu)]


# ---------------------------------------------------------------- drawing triangles on the graphics card

def raster(xyz, tri, H, W, behind=None):
    """Which triangle covers each pixel, and where in it. xyz: pixels right, pixels down, depth (small is near). behind: only what lies further than this."""
    p = xyz[tri]
    lo, hi = p[..., :2].amin(1).floor().long(), p[..., :2].amax(1).ceil().long()
    lim = torch.tensor([W - 1, H - 1], device=D)
    lo, hi = torch.maximum(lo, torch.zeros_like(lo)), torch.minimum(hi, lim)
    wh = (hi - lo + 1).clamp(min=0)
    area = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    n = wh[:, 0] * wh[:, 1] * (area.abs() > 1e-9) * (p[..., 2].amin(1) > -1e8)
    far = (1 << 62)
    buf = torch.full((H * W,), far, device=D, dtype=torch.int64)
    ids = torch.nonzero(n)[:, 0]
    tot = torch.cumsum(n[ids], 0)
    at, CH = 0, 12_000_000
    while at < len(ids):
        base = tot[at - 1] if at else 0
        end = int(torch.searchsorted(tot, base + CH, right=True).clamp(min=at + 1))
        sel = ids[at:end]
        at = end
        cnt = n[sel]
        who = torch.repeat_interleave(sel, cnt)
        k = torch.arange(len(who), device=D) - torch.repeat_interleave(torch.cumsum(cnt, 0) - cnt, cnt)
        x = lo[who, 0] + k % wh[who, 0]
        y = lo[who, 1] + k // wh[who, 0]
        q = p[who]
        fx, fy = x + .5, y + .5
        a = area[who]
        b1 = ((fx - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (fy - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])) / a
        b2 = ((q[:, 1, 0] - q[:, 0, 0]) * (fy - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (fx - q[:, 0, 0])) / a
        b0 = 1 - b1 - b2
        ok = (b0 >= -1e-5) & (b1 >= -1e-5) & (b2 >= -1e-5)
        z = b0 * q[:, 0, 2] + b1 * q[:, 1, 2] + b2 * q[:, 2, 2]
        if behind is not None:
            ok &= z > behind.view(-1)[(y * W + x).clamp(0, H * W - 1)]
        key = ((z[ok] * 1e6).long().clamp(0, (1 << 36) - 1) << 24) | who[ok]
        buf.scatter_reduce_(0, (y * W + x)[ok], key, "amin")
    t = torch.where(buf == far, torch.full_like(buf, -1), buf & ((1 << 24) - 1))
    yy, xx = torch.meshgrid(torch.arange(H, device=D) + .5, torch.arange(W, device=D) + .5, indexing="ij")
    q, a = p[t.clamp(min=0)], area[t.clamp(min=0)]
    fx, fy = xx.reshape(-1), yy.reshape(-1)
    b1 = ((fx - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (fy - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])) / a
    b2 = ((q[:, 1, 0] - q[:, 0, 0]) * (fy - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (fx - q[:, 0, 0])) / a
    return t.view(H, W), torch.stack([1 - b1 - b2, b1, b2], 1).view(H, W, 3)


def blend(t, b, tri, val):
    """Values at the corners, mixed for every pixel of raster()."""
    v = val[tri[t.clamp(min=0)]]
    return (v * b[..., None]).sum(-2) * (t >= 0)[..., None]


def grown(x, on, steps):
    """Fills the pixels around every island with their neighbors' mean, so that nothing bleeds in over a seam."""
    on = on[None, None].float()
    x = x.permute(2, 0, 1)[None] * on
    for _ in range(steps):
        s, c = F.avg_pool2d(x, 3, 1, 1, count_include_pad=True) * 9, F.avg_pool2d(on, 3, 1, 1, count_include_pad=True) * 9
        fill = (on < .5) & (c > .5)
        x, on = torch.where(fill, s / c.clamp(min=1e-6), x), torch.where(fill, torch.ones_like(on), on)
    return x[0].permute(1, 2, 0)


def sheltered(P, N, tri, ways=96, size=700):
    """How open each point is to the sky of its own side, 0 to 1: depth pictures from all around."""
    P, N, tri = tens(P), tens(N), torch.as_tensor(tri, device=D)
    c, r = (P.amax(0) + P.amin(0)) / 2, (P.amax(0) - P.amin(0)).norm() / 2
    seen, all_ = torch.zeros(len(P), device=D), torch.zeros(len(P), device=D)
    for k in range(ways):
        z = 1 - 2 * (k + .5) / ways
        a = math.pi * (1 + 5 ** .5) * k
        d = torch.tensor([math.cos(a) * math.sqrt(1 - z * z), math.sin(a) * math.sqrt(1 - z * z), z], device=D)
        e1 = torch.linalg.cross(d, torch.tensor([0., 0, 1] if abs(z) < .9 else [1., 0, 0], device=D))
        e1 = e1 / e1.norm()
        e2 = torch.linalg.cross(d, e1)
        q = P - c
        xy = torch.stack([(q @ e1 / r + 1) * size / 2, (q @ e2 / r + 1) * size / 2, (r - q @ d)], 1)
        t, b = raster(xy, tri, size, size)
        depth = torch.where(t >= 0, blend(t, b, tri, xy[:, 2:])[..., 0], 9.)
        i = xy[:, :2].long().clamp(0, size - 1)
        w = (N @ d).clamp(min=0)
        seen += w * (xy[:, 2] < depth[i[:, 1], i[:, 0]] + .004)
        all_ += w
    return (seen / all_.clamp(min=1e-3)).cpu().numpy()


# ---------------------------------------------------------------- bending space

BROW, TOP = .018, .105                           # heights on the template: the brow, the crown


def magnify(P, k, at=.0305):
    """Larger eyes with everything that belongs to them: ball, lids and socket."""
    Q = P.copy()
    for side in (1, -1):
        c = np.array([at * side, 0, 0])
        d = P - c
        Q += d * (k * smooth(.040, .015, np.linalg.norm(d, axis=1)) * (P[:, 0] * side > 0))[:, None]
    return Q


def parted(P, apart):
    """Eyes wider apart: each socket moves outward whole, so that the lids still fit their ball. apart: share of a human's distance."""
    Q, x = P.copy(), np.abs(P[:, 0])
    Q[:, 0] += np.sign(P[:, 0]) * apart * .0305 * smooth(.001, .017, x) * smooth(.080, .047, x) * smooth(-.060, -.018, P[:, 2]) * smooth(.060, .018, P[:, 2]) * smooth(.07, .03, P[:, 1])
    return Q


def saddle_skull(P, up=.010, rear=.024, dip=.007, back=.016, broad=.13, apart=.13, long=.011, eyes=.24):
    """A broad low dome in two swells, one over the brow and one behind, with a shallow saddle between them; eyes wide apart; a long middle of the face. P: meters from between the eyes."""
    P = parted(magnify(P, eyes), apart)
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    t = smooth(.012, TOP * .95, z)
    Q[:, 2] += t * (up * np.exp(-((y - .030) / .030) ** 2) + rear * smooth(.072, .128, y) - dip * np.exp(-((y - .068) / .020) ** 2))
    Q[:, 1] += back * smooth(.08, .16, y) * smooth(-.045, .05, z)
    Q[:, 0] *= 1 + broad * smooth(-.03, .13, y) * smooth(-.060, .045, z) + broad * .45 * t
    Q[:, 2] -= long * smooth(-.008, -.050, z)              # everything below the nose hangs lower, the body included
    return Q


def level_face(P, apart=.24, bridge=.0125, wide=.0175, tip=.72, crown=.006, full=.07, jaw=.13, eyes=.18, mouth=.14):
    """A face bred even: the brow runs down into the nose as one broad level plane, the eyes stand wide apart beside it, the crown is an even dome and the jaw as wide as the cheek."""
    P = parted(magnify(P, eyes), apart)
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    Q[:, 0] *= 1 + full * smooth(-.01, .035, z) * smooth(.10, .045, z)               # fullest at the brow, and closing to an even dome
    Q[:, 0] *= 1 + mouth * np.exp(-((z + .066) / .016) ** 2) * smooth(.03, .0, y)
    # the plane: everything from brow to nose tip, out to the inner corners of the eyes, comes up to one level
    front = smooth(.016, -.008, y) * smooth(-.040, -.022, z) * smooth(.050, .018, z)
    level = -.030 - .10 * np.clip(-z, 0, .04)
    Q[:, 1] += np.minimum(level - y, 0) * front * np.exp(-(x / wide) ** 4) * .95 - bridge * .25 * front * np.exp(-((x - wide) / .006) ** 2)
    Q[:, 1] += tip * np.clip(-.025 - y, 0, None) * smooth(-.064, -.050, z) * smooth(-.016, -.030, z)                   # the tip sinks back into the plane
    Q[:, 2] += crown * smooth(.060, TOP, z) * np.exp(-((y - .075) / .045) ** 2)
    Q[:, 1] += .014 * smooth(.10, .16, y) * smooth(-.03, .05, z)
    Q[:, 0] *= 1 + jaw * smooth(-.03, -.08, z) * smooth(.10, .03, y) * smooth(.018, .050, x) * smooth(-.16, -.12, z)
    return Q


def low_skull(P, low=.034, broad=.14, short=.012, neck=.20, nose=.0022, apart=.10, chin=.008, eyes=.30):
    """A skull pressed wide, low and short by weight, on a neck as wide as itself."""
    P = parted(magnify(P, eyes), apart)
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    Q[:, 2] -= low * smooth(.016, TOP, z)
    Q[:, 2] += chin * smooth(-.075, -.105, z) * smooth(.09, .0, y)
    Q[:, 0] *= 1 + broad * smooth(-.125, -.02, z) * smooth(.010, .050, x)
    # a large nose, broad from its root between the brows: a long damp passage for dusty air
    n = smooth(.014, -.010, y) * smooth(-.052, -.036, z) * smooth(.030, .010, z)
    Q[:, 1] -= nose * n * np.exp(-(x / .0135) ** 4)
    Q[:, 0] *= 1 + .30 * n * smooth(.024, .012, x)
    Q[:, 1] -= short * smooth(.10, .165, y) * smooth(-.07, .0, z)
    n = smooth(-.075, -.140, z) * smooth(.24, .13, x) * smooth(-.30, -.22, z)
    Q[:, 0] *= 1 + neck * n
    Q[:, 1] += (y - .07) * neck * .7 * n
    return Q


def shoulders(P, drop=.020, narrow=0, slope=.012):
    """From neck to arm. drop: how hollow the trapezius is before it rises again at the shoulder's point. narrow: meters that each arm moves in. slope: meters that the shoulder's point hangs lower."""
    Q, x, z = P.copy(), np.abs(P[:, 0]), P[:, 2]
    above = np.maximum(smooth(-.58, -.38, z), smooth(.20, .26, x)) * smooth(-.10, -.16, z)           # not the hips
    Q[:, 0] -= np.sign(P[:, 0]) * narrow * smooth(.060, .165, x) * above
    Q[:, 2] -= slope * smooth(.075, .190, x) * above
    Q[:, 2] -= drop * smooth(.066, .112, x) * smooth(.178, .128, x) * smooth(-.28, -.17, z)
    return Q


def mold(P, eyes=0, apart=0, wide=0, high=0, back=0, long=0, jaw=0, cheek=0, hollow=0, flat=0, square=0):
    """A skull in plain measures. eyes, apart: larger, further apart, as shares. wide: the braincase, jaw: the jaw, as shares. Meters: high (crown), back (behind), long (the face below the eyes),
    cheek (cheekbones out), hollow (cheeks in), flat (the front of the face toward one plane). square: the sides of the crown filled out, as a share."""
    P = parted(magnify(P, eyes), apart)
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    side = np.sign(P[:, 0]) * smooth(.030, .050, x)
    Q[:, 0] *= 1 + wide * smooth(-.03, .03, z) * smooth(.030, .055, x + np.maximum(z - .05, 0))
    Q[:, 2] += high * smooth(.016, TOP, z)
    Q[:, 0] *= 1 + square * smooth(.030, .080, z) * smooth(.004, .040, x)
    Q[:, 1] += back * smooth(.08, .16, y) * smooth(-.045, .05, z)
    Q[:, 0] *= 1 + jaw * smooth(-.03, -.08, z) * smooth(.10, .03, y) * smooth(.012, .045, x) * smooth(-.16, -.12, z)
    Q[:, 0] += side * cheek * np.exp(-((z + .026) / .014) ** 2 - ((y - .018) / .030) ** 2)
    Q[:, 0] -= side * hollow * np.exp(-((z + .062) / .018) ** 2 - ((y - .022) / .024) ** 2)
    Q[:, 1] += flat * smooth(-.020, -.040, y) * smooth(-.100, -.080, z)
    Q[:, 2] -= long * smooth(-.008, -.050, z)
    return Q


def hard_skull(P, brow=.0050, bridge=.0045, cheek=.0062, temple=.0050, angle=.0060, hollow=.0060, flat=.010, top=.004, chin=.003, sunk=.0015):
    """A skull whose bone comes forward everywhere, in meters. brow: a level bar over the eyes; bridge: the nose's root goes back; cheek: the cheekbone is one long plane from under the eye to the ear, with a crisp
    edge on top, widest just in front of the ear; temple: how much the head draws in above that edge; angle: the corner of the jaw out and down; hollow: the cheek under the plane in; flat: the back of the head
    cut off upright; top: a level crown; chin: broad and square to the front; sunk: the eyes go back."""
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    side = np.sign(P[:, 0]) * smooth(.020, .046, x)
    bar = np.exp(-((z - .0185) / .0085) ** 2) * smooth(.030, .004, y) * smooth(.062, .050, x)
    Q[:, 1] -= brow * bar * (1 - .35 * np.exp(-(x / .009) ** 2))
    Q[:, 1] += bridge * np.exp(-(x / .0105) ** 2 - ((z + .008) / .016) ** 2) * smooth(.01, -.012, y)
    Q[:, 1] += sunk * np.exp(-((x - .0305) / .019) ** 2 - ((z + .001) / .0135) ** 2) * smooth(.045, .02, y)
    d = z - np.interp(y, [-.035, -.010, .050], [-.0210, -.0165, -.0095])       # above and below the edge of the plane
    plane = np.where(d > 0, np.exp(-(np.hypot(d, .0025) - .0025) / .0085), smooth(-.062, .004, d) ** .8)
    run = np.interp(y, [-.034, -.012, .018, .040, .060, .085], [0, .34, .72, 1, .66, 0])
    Q[:, 0] += side * cheek * plane * run
    Q[:, 1] -= .40 * cheek * plane * smooth(.018, -.016, y) * smooth(.024, .040, x)
    Q[:, 0] -= side * temple * smooth(.000, .030, d) * smooth(.095, .045, z) * smooth(-.004, .034, y) * smooth(.105, .060, y)
    Q[:, 0] -= side * hollow * np.exp(-((z + .056) / .014) ** 2 - ((y - .006) / .026) ** 2)
    corner = np.exp(-((z + .078) / .017) ** 2 - ((y - .045) / .024) ** 2)
    Q[:, 0] += side * angle * corner
    Q[:, 2] -= .5 * angle * corner * smooth(.03, .05, x)
    Q[:, 1] -= chin * np.exp(-((z + .100) / .012) ** 2) * smooth(.032, .022, x) * smooth(.02, -.01, y)
    Q[:, 0] += np.sign(P[:, 0]) * chin * np.exp(-((z + .100) / .012) ** 2 - ((x - .022) / .010) ** 2) * smooth(.03, .0, y)
    Q[:, 1] -= flat * smooth(.115, .165, y) * smooth(-.075, -.03, z)
    Q[:, 2] -= top * smooth(.070, .104, z)
    return Q


def uneven(P, much=1.0):
    """No face is the same on both sides: one brow and eye a little higher, the nose a little bent, one corner of the mouth lower, one side of the jaw fuller. Differences of one to two millimeters."""
    Q, x, y, z = P.copy(), P[:, 0], P[:, 1], P[:, 2]
    front, half = smooth(.06, .02, y) * smooth(-.16, -.12, z), np.tanh(x / .018)
    Q[:, 2] += much * front * half * (.0009 * np.exp(-((z - .020) / .016) ** 2) + .0005 * np.exp(-(z / .012) ** 2) - .0010 * np.exp(-((z + .066) / .012) ** 2))
    Q[:, 0] += much * front * (.0013 * np.exp(-((z + .030) / .020) ** 2 - (x / .018) ** 2) - .0009 * np.exp(-((z + .100) / .022) ** 2))
    Q[:, 0] += much * .0010 * np.maximum(half, 0) * np.exp(-((z + .075) / .022) ** 2) * smooth(.10, .05, y)
    return Q


def webs(P, out=.0110):
    """A little web between the roots of the fingers: the skin between two of them reaches further out."""
    Q, sign = P.copy(), np.where(P[:, :1] < 0, -1., 1.) * [1, 0, 0] + [0, 1, 1]
    H = P * sign
    joints = HAND["own"]
    for a, b, far in (("index", "middle", .33), ("middle", "ring", .52), ("ring", "pinky", .75)):
        A, B = joints[a], joints[b]
        way = unit(unit(A[1] - A[0]) + unit(B[1] - B[0]))
        across = unit(B[0] - A[0] - way * ((B[0] - A[0]) @ way))
        half = abs((B[0] - A[0]) @ across) / 2
        root = (A[0] + B[0]) / 2 + way * (far * np.linalg.norm(B[1] - B[0]))
        d = H - root
        along, off = d @ way, d @ across
        rest = np.linalg.norm(d - along[:, None] * way - off[:, None] * across, axis=1)
        w = np.exp(-(off / (half * .62)) ** 4 - (along / .013) ** 2 - (rest / .012) ** 4)
        Q += (way * out * w[:, None]) * sign
    return Q


def slit_nose(P, low=.50, lean=.22, narrow=.45, root=.0040):
    """A low straight nose, for the two upright slits that `slits` cuts into it. low: how much of its depth it loses; lean: how far its underside turns forward; narrow: the nostrils that stay as the slits' lower ends; root: how far its flanks are filled up toward the cheeks, in meters, so that it grows out of the face without an edge."""
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    near = smooth(.030, .018, x) * smooth(-.0555, -.0490, z) * smooth(.014, -.010, z)
    foot = np.interp(z, [-.055, -.045, -.030, -.010, .010], [-.0305, -.0275, -.0225, -.0170, -.0170])
    out = np.maximum(foot - y, 0)
    Q[:, 1] += low * out * near
    Q[:, 2] += lean * out * near * smooth(-.016, -.044, z)
    d = x - .0085
    Q[:, 0] = np.sign(P[:, 0]) * (x - d * narrow * near * smooth(-.032, -.038, z) * np.exp(-(d / .0075) ** 4))
    Q[:, 1] -= root * np.exp(-((x - .0165) / .0075) ** 2) * smooth(-.050, -.034, z) * smooth(.014, -.006, z) * smooth(.014, -.006, y)
    return Q


def winter_coat(P, cheek=.015, crown=.004, nape=.014):
    """Room for long fur, so that it gives the head a shape of its own: a ruff that widens below the cheekbones, a crown that lies unevenly on both sides of a parting, and a nape that runs on into the neck."""
    Q, x, y, z = P.copy(), np.abs(P[:, 0]), P[:, 1], P[:, 2]
    fall = smooth(-.014, -.062, z) * smooth(-.126, -.100, z) * smooth(-.012, .026, y) * smooth(.030, .055, x)
    lumps = .5 * np.sin(P @ [95., 60., 20.]) + .5 * np.sin(P @ [-70., 120., 45.] + 1)
    Q[:, 0] += np.sign(P[:, 0]) * cheek * fall * (1 + .18 * lumps)
    Q[:, 2] -= .30 * cheek * fall
    part = np.exp(-((P[:, 0] - .012 - .05 * (y - .03)) / .0075) ** 2)
    Q[:, 2] -= .019 * smooth(.020, .100, z)                                     # fur lies flat on top, or the head becomes a column
    Q[:, 2] += crown * smooth(.040, .092, z) * smooth(-.03, .02, y) * (1 - 1.2 * part + .9 * lumps)
    Q[:, 0] *= 1 + .080 * smooth(.010, .060, z) * smooth(.0, .035, y)
    Q[:, 1] += nape * smooth(.070, .125, y) * smooth(.012, -.055, z) * smooth(-.130, -.100, z)
    return Q


def wry(P, much=.0031):
    """A mouth that has settled: one corner higher and its line a little bent."""
    Q, x, y, z = P.copy(), P[:, 0], P[:, 1], P[:, 2]
    Q[:, 2] += much * smooth(.05, .01, y) * np.exp(-((z + .066) / .011) ** 2) * (.55 * np.tanh(x / .014) + .9 * np.clip(x / .028, 0, 1.2) ** 2 - .25 * np.exp(-((x + .010) / .008) ** 2))
    return Q


WARPS = {"slit_nose": slit_nose, "winter_coat": winter_coat, "wry": wry, "hard_skull": hard_skull, "uneven": uneven, "webs": webs, "shoulders": shoulders, "mold": mold, "saddle_skull": saddle_skull, "level_face": level_face, "low_skull": low_skull}


# ---------------------------------------------------------------- the person

def rig_file(name):
    with open(os.path.join(DATA, "rigs", "standard", name + ".game_engine.json"), encoding="utf8") as f:
        return json.load(f)


def shared(name):
    base, side = (name[:-2], "_" + name[-1].upper()) if name[-2:] in ("_l", "_r") else (name, "")
    if base.split("_")[0] in FINGERS:
        return base.replace("pinky", "little") + side
    return NAMES.get(base, base) + side


def parent(n):
    p = {"hips": None, "spine": "hips", "chest": "spine", "neck": "chest", "head": "neck"}
    if n in p:
        return p[n]
    b, s = n[:-2], n[-2:]
    c = {"shoulder": "chest", "upper_arm": "shoulder" + s, "forearm": "upper_arm" + s, "hand": "forearm" + s, "thigh": "hips", "shin": "thigh" + s, "foot": "shin" + s, "toes": "foot" + s}
    if b in c:
        return c[b]
    f, k = b.split("_")
    return f"hand{s}" if k == "01" else f"{f}_{int(k) - 1:02d}{s}"


class Person:
    def __init__(self, spec):
        self.spec = s = spec
        b = self.base = Base(s["body"], s["face"], s.get("origin", (1 / 3, 1 / 3, 1 / 3)))
        w = rig_file("weights")["weights"]
        bones = []
        for n in rig_file("rig"):
            if n != "Root" and shared(n) not in bones:
                bones.append(shared(n))
        self.bones = [n for n in bones]
        W = np.zeros((len(b.v), len(bones)))
        for n, rows in w.items():
            if n != "Root" and shared(n) in bones:
                r = np.array(rows)
                W[r[:, 0].astype(int), bones.index(shared(n))] += r[:, 1]
        self.W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
        self.inhead = W[:, bones.index("head")]
        if s.get("earless"):
            self.no_ears(s["earless"])
        if s.get("ears"):
            self.big_ears(**s["ears"])
        if s.get("lost"):
            self.lose(**s["lost"])
        self.units = {n: sum(b.delta(u) * k for u, k in mix.items()) for n, mix in SHAPES.items()}
        raw = b.v
        self.eye_mid = (raw[b.group["helper-l-eye"]].mean(0) + raw[b.group["helper-r-eye"]].mean(0)) / 2
        self.hand_frames()
        self.pivot = self.joint("joint-neck", raw)
        # a smaller or larger head: everything from the neck's foot upward
        reach = smooth(0, 1, (raw[:, 2] - self.pivot[2] + .02) / (self.eye_mid[2] - self.pivot[2] - .03)) * (np.abs(raw[:, 0]) < .16)
        self.reach = reach
        for _ in range(4):                       # the head's own size against a plain human's, whatever the height
            v = self.bend(raw)
            self.scale = s["height"] / np.ptp(v[b.group["body"]][:, 2])
            s["head"] = s.get("head_size", 1) / self.scale
        v = self.bend(raw)
        self.floor = v[b.group["body"]][:, 2].min()
        self.v = self.place(raw)
        self.bent = {n: self.place(raw + d) - self.v for n, d in self.units.items()}
        self.eyes()

    def hand_frames(self):
        """Finger joints on the template's left hand, each with the way its back faces, and the same joints on this person's."""
        rig, g = rig_file("rig"), self.base.group

        def at(e, T=self.base.T):
            return T[g[e["cube_name"]]].mean(0) if e["strategy"] == "CUBE" else T[e["vertex_index"]] if e["strategy"] == "VERTEX" else T[e["vertex_indices"]].mean(0)
        places = lambda *T: {f: np.array([at(rig[f"{f}_0{k}_l"]["head"], *T) for k in (1, 2, 3)] + [at(rig[f"{f}_03_l"]["tail"], *T)]) for f in ("thumb", "index", "middle", "ring", "pinky")}
        J, own = places(), places(shoulders(self.base.v - self.eye_mid * [0, 1, 1], **self.spec.get("shoulders", {})))
        wrist = at(rig["hand_l"]["head"])
        back = unit(np.cross(J["index"][0] - wrist, J["pinky"][0] - wrist))
        back *= np.sign(back[2])
        W = dict(thumb=.0098, index=.0082, middle=.0084, ring=.0078, pinky=.0068)
        rows = []
        for f, j in J.items():
            d = back
            if f == "thumb":
                d = unit(np.cross(unit(j[3] - j[1]), unit(np.cross(unit(j[3] - j[1]), back))) * -.45 + unit(j[1] - J["pinky"][0]) * .55)
            rows.append((f, tens(j), tens(d), W[f]))
        HAND.update(elbow=at(rig["lowerarm_l"]["head"]), wrist=tens(wrist), back=tens(back), fingers=rows, own=own)

    def place(self, P):
        return (self.bend(P) - [0, 0, self.floor]) * self.scale

    def bend(self, P):
        s = self.spec
        for name, k in [("shoulders", s.get("shoulders", {})), *s.get("warp", {}).items()]:
            P = WARPS[name](P - self.eye_mid * [0, 1, 1], **k) * 1 + self.eye_mid * [0, 1, 1]
        h = s.get("head", 1)
        return P + (P - self.pivot) * (h - 1) * self.reach[:, None]

    def joint(self, name, v):
        return v[self.base.group[name]].mean(0)

    def no_ears(self, amount):
        """The ears sink into the head: their points go where a smooth skin without ears would be, on the person and on the template."""
        b = self.base
        ear = sum(np.linalg.norm(read(os.path.join(DATA, "targets", "ears", f"{s}-ear-wing-incr")), axis=1) for s in "lr")
        ear = ear > .02 * ear.max()
        body = b.part == "body"
        f = b.faces[body]
        n = len(b.v)
        i, j = np.concatenate([f, np.roll(f, -1, 1)]).ravel(), np.concatenate([np.roll(f, -1, 1), f]).ravel()
        A = sp.csr_matrix((np.ones(len(i)), (i, j)), (n, n))
        A.data[:] = 1
        for _ in range(1):                       # and a row around them
            ear = ear | (np.asarray(A @ ear.astype(float)).ravel() > 0) & (self.inhead > .5)
        L = (sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A - sp.eye(n)).tocsr()
        free, held = np.flatnonzero(ear), np.flatnonzero(~ear & (np.asarray(A.sum(1)).ravel() > 0))
        from scipy.sparse.linalg import splu
        lu, Lh = splu(L[free][:, free].tocsc()), L[free][:, held]
        spread = lambda a: lu.solve(-(Lh @ a))   # a stretched skin over the gap
        for name in ("v", "T"):
            P = getattr(b, name)
            Q = P.copy()
            Q[free, 1:] = np.stack([spread(P[held, k]) for k in (1, 2)], 1)
            e = P[ear].mean(0) * [0, 1, 1]
            # the side of the skull, as a smooth function of where one stands beside it, learned from the skin around the ear
            terms = lambda q: np.stack([((q[:, 1] - e[1]) / .05) ** i * ((q[:, 2] - e[2]) / .05) ** j for i in range(4) for j in range(4 - i)], 1)
            around = held[(self.inhead[held] > .6) & (np.linalg.norm(P[held] * [0, 1, 1] - e, axis=1) < .058) & (np.abs(P[held, 0]) > .045)]
            fit = np.linalg.lstsq(terms(P[around]), np.abs(P[around, 0]), rcond=None)[0]
            off = np.zeros(n)
            off[held] = np.where(self.inhead[held] > .3, np.abs(P[held, 0]) - terms(P[held]) @ fit, 0)
            off[held] = np.clip(off[held], -.01, .01)
            Q[free, 0] = np.sign(P[free, 0]) * (terms(Q[free]) @ fit + spread(off[held]))
            setattr(b, name, P + (Q - P) * amount)
        self.was_ear = ear

    def lose(self, side="l", fingers=("ring", "pinky"), keep=(.72, .62), round_=.0075):
        """Fingers lost long ago: each ends in a round stump on its first bone, `keep` of its length, on the person and on the template."""
        b, rig = self.base, rig_file("rig")
        get = lambda e, P: P[b.group[e["cube_name"]]].mean(0) if e["strategy"] == "CUBE" else P[e["vertex_index"]] if e["strategy"] == "VERTEX" else P[e["vertex_indices"]].mean(0)
        self.stumps = []
        for f, k in zip(fingers, keep):
            mine = [self.bones.index(shared(f"{f}_0{i}_{side}")) for i in (1, 2, 3)]
            on = np.flatnonzero((self.W[:, mine].sum(1) > .5) & (b.part == "body") if b.part.shape[0] == len(self.W) else self.W[:, mine].sum(1) > .5)
            for name in ("v", "T"):
                P = getattr(b, name).copy()
                J = np.array([get(rig[f"{f}_0{i}_{side}"]["head"], P) for i in (1, 2, 3)] + [get(rig[f"{f}_03_{side}"]["tail"], P)])
                ax, size = unit(J[1] - J[0]), np.linalg.norm(J[1] - J[0])
                t = (P[on] - J[0]) @ ax
                at = np.r_[(J - J[0]) @ ax]
                mid = np.stack([np.interp(t, at, J[:, i]) for i in range(3)], 1)
                mid[t < 0] = J[0] + ax * t[t < 0][:, None]
                r_, cut = P[on] - mid, k * size
                more = np.maximum(t - cut, 0)
                s_ = 1 - np.exp(-more / round_)
                P[on] = np.where((t > cut)[:, None], J[0] + ax * (cut + round_ * s_)[:, None] + r_ * np.sqrt(np.clip(1 - s_ ** 2, 0, 1))[:, None] * (1 - .15 * s_[:, None]), P[on])
                setattr(b, name, P)
            self.stumps.append(J[0] + ax * (cut + round_))           # on the template, which came last
            self.W[on, mine[0]] += self.W[np.ix_(on, mine[1:])].sum(1)
            self.W[np.ix_(on, mine[1:])] = 0

    def big_ears(self, size=1.5, out=18, thin=.9, up=0, back=0, tall=1.0, lean=0, tuck=0):
        """Larger ears on the same root. size: height and width of the leaf; out: degrees it stands further from the head; up, back: meters that its middle moves. tall: height for width.
        lean: degrees its top leans back. tuck: how far its lower half turns in with the skull, as a share."""
        b = self.base
        far = sum(np.linalg.norm(read(os.path.join(DATA, "targets", "ears", f"{s}-ear-wing-incr")), axis=1) for s in "lr")
        far = far / far.max()
        for sd in (1, -1):
            on = np.flatnonzero((far > .02) & (b.v[:, 0] * sd > 0))
            P, w = b.v[on], smooth(.02, .70, far[on])[:, None]
            root = P[(far[on] > .03) & (far[on] < .18)].mean(0)
            q = (P - root) * [thin, size, size * tall]
            c_, s_ = math.cos(math.radians(lean)), math.sin(math.radians(lean))
            q = np.stack([q[:, 0], q[:, 1] * c_ + q[:, 2] * s_, -q[:, 1] * s_ + q[:, 2] * c_], 1)
            a = math.radians(out) * sd
            q = np.stack([q[:, 0] * math.cos(a) + q[:, 1] * math.sin(a), -q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a), q[:, 2]], 1)
            q[:, 0] -= sd * tuck * np.maximum(.004 - q[:, 2], 0)
            b.v[on] = P + w * (q + root + [0, back, up] - P)

    def eyes(self):
        """Round eyeballs where the sockets are, and lids that lie on them in every face shape."""
        b, v = self.base, self.v
        self.ball = {}
        for s, side in (("l", 1), ("r", -1)):
            g = v[b.group[f"helper-{s}-eye"]]
            r = np.ptp(g[:, 2]) / 2 * self.spec.get("eyeball", 1.0)
            c = (g.max(0) + g.min(0)) / 2
            c[1] = g[:, 1].min() + r * 1.03 + self.spec.get("sunk", 0) * self.scale
            self.ball[side] = (c, r)
        gap = .00035
        body = b.group["body"]

        def on_ball(P):
            P = P.copy()
            for side, (c, r) in self.ball.items():
                near = body[(np.linalg.norm(v[body] - c, axis=1) < r * 1.9) & (v[body][:, 1] < c[1] - r * .25)]
                d = P[near] - c
                far = np.linalg.norm(d, axis=1, keepdims=True)
                P[near] = c + d / far * np.maximum(far, r + gap + .0012 * smooth(.9, 1.5, np.abs(d[:, :1]) / r))
            return P
        rest = on_ball(v)
        for n in self.bent:
            self.bent[n] = on_ball(v + self.bent[n]) - rest
        self.v = rest

    def sculpt(self, piece, coarse=True):
        """A finer piece with its layers: points, and the same without layers (for the relief picture)."""
        P = piece.S @ self.v
        N = piece.normals(P)
        h = layers(self.spec, tens(piece.T), tens(piece.Tn), geometry=True)[0].cpu().numpy()
        return P, N, P + N * h[:, None] * self.scale * self.spec.get("head", 1)


def skeleton(p):
    """Each bone's place and turn in the axes of glTF, just as Blender would write it."""
    b, rig = p.base, rig_file("rig")
    J, T = {}, {}

    def at(e):
        if e["strategy"] == "CUBE":
            return p.v[b.group[e["cube_name"]]].mean(0)
        if e["strategy"] == "VERTEX":
            return p.v[e["vertex_index"]]
        return p.v[e["vertex_indices"]].mean(0)
    for n, e in rig.items():
        if n != "Root" and shared(n) not in J:
            J[shared(n)], T[shared(n)] = at(e["head"]), at(e["tail"])
    nxt = {"hips": "spine", "spine": "chest", "chest": "neck", "neck": "head", "hand_L": "middle_01_L", "hand_R": "middle_01_R", "foot_L": "toes_L", "foot_R": "toes_R"}
    M = {}
    for n in p.bones:
        x, y, z = unit((J[nxt[n]] if n in nxt else T[n]) - J[n])
        t = 1 + y
        m = np.array([[1 - x * x / t, x, -x * z / t], [-x, y, -z], [-x * z / t, z, 1 - z * z / t]])
        M[n] = np.stack([m[0], m[2], -m[1]])     # Blender's z up to glTF's y up
    return J, M


gl = lambda P: np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)


def quat(m):
    w = math.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    if w > 1e-3:
        return [(m[2, 1] - m[1, 2]) / 4 / w, (m[0, 2] - m[2, 0]) / 4 / w, (m[1, 0] - m[0, 1]) / 4 / w, w]
    i = int(np.argmax(np.diag(m)))
    j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(max(1e-12, 1 + m[i, i] - m[j, j] - m[k, k])) * 2
    q = [0, 0, 0, (m[k, j] - m[j, k]) / s]
    q[i], q[j], q[k] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s
    return q


class File:
    """Writes a .glb."""

    def __init__(self):
        self.j = dict(asset=dict(version="2.0", generator="space-game-assets tools/species.py"), scene=0, scenes=[dict(name="Scene", nodes=[])], nodes=[], meshes=[], materials=[], textures=[], images=[],
                      samplers=[dict(magFilter=9729, minFilter=9987)], skins=[], accessors=[], bufferViews=[], animations=[])
        self.b = bytearray()

    def view(self, raw, target=None):
        self.b += b"\0" * (-len(self.b) % 4)
        self.j["bufferViews"].append(dict(buffer=0, byteOffset=len(self.b), byteLength=len(raw), **({"target": target} if target else {})))
        self.b += raw
        return len(self.j["bufferViews"]) - 1

    def acc(self, a, kind, comp=5126, target=None, span=False):
        a = np.ascontiguousarray(a, {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[comp])
        d = dict(bufferView=self.view(a.tobytes(), target), componentType=comp, count=len(a), type=kind)
        if span:
            d["min"], d["max"] = np.atleast_1d(a.min(0)).tolist(), np.atleast_1d(a.max(0)).tolist()
        self.j["accessors"].append(d)
        return len(self.j["accessors"]) - 1

    def sparse(self, a):
        """Offsets that are zero almost everywhere."""
        a = np.asarray(a, "<f4")
        on = np.flatnonzero(np.abs(a).max(1) > 0)
        d = dict(componentType=5126, count=len(a), type="VEC3", min=a.min(0).tolist(), max=a.max(0).tolist())
        if len(on):
            d["sparse"] = dict(count=len(on), indices=dict(bufferView=self.view(on.astype("<u2" if len(a) < 65536 else "<u4").tobytes()), componentType=5123 if len(a) < 65536 else 5125),
                               values=dict(bufferView=self.view(a[on].tobytes())))
        self.j["accessors"].append(d)
        return len(self.j["accessors"]) - 1

    def image(self, path, name=None):
        raw = open(path, "rb").read()
        self.j["images"].append(dict(name=name or os.path.splitext(os.path.basename(path))[0], mimeType="image/png" if path.endswith("png") else "image/jpeg", bufferView=self.view(raw)))
        self.j["textures"].append(dict(sampler=0, source=len(self.j["images"]) - 1))
        return len(self.j["textures"]) - 1

    def material(self, name, color=None, normal=None, orm=None, factor=None, rough=1.0, metal=0.0, mode=None, two=True, **more):
        m = dict(name=name, doubleSided=two, pbrMetallicRoughness=dict(roughnessFactor=rough, metallicFactor=metal), **more)
        if color is not None:
            m["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=color)
        if orm is not None:
            m["pbrMetallicRoughness"].update(metallicRoughnessTexture=dict(index=orm), metallicFactor=1.0, roughnessFactor=1.0)
            m["occlusionTexture"] = dict(index=orm)
        if normal is not None:
            m["normalTexture"] = dict(index=normal)
        if factor is not None:
            m["pbrMetallicRoughness"]["baseColorFactor"] = [*factor] if len(factor) == 4 else [*factor, 1]
        if mode:
            m["alphaMode"] = mode
        self.j["materials"].append(m)
        return len(self.j["materials"]) - 1

    def prim(self, V, N, faces, uv, mat, W, shapes=None, least=2.5e-4):
        """Triangles from quads with a UV per corner. Returns the primitive."""
        q = np.asarray(faces)
        key = np.concatenate([q.reshape(-1, 1).astype(np.int64), np.round(uv.reshape(-1, 2) * 65536 * 4).astype(np.int64)], 1)
        u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        at, c = q.ravel()[first], inv.reshape(-1, 4)
        d1 = np.linalg.norm(V[q[:, 0]] - V[q[:, 2]], axis=1) <= np.linalg.norm(V[q[:, 1]] - V[q[:, 3]], axis=1)
        tri = np.where(d1[:, None], c[:, [0, 1, 2, 0, 2, 3]], c[:, [0, 1, 3, 1, 2, 3]]).reshape(-1, 3)
        tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 2] != tri[:, 0])]
        A, B, C_ = (at[tri[:, k]] for k in range(3))
        if (np.cross(V[B] - V[A], V[C_] - V[A]) * (N[A] + N[B] + N[C_])).sum() < 0:          # the front is where the normals point
            tri = tri[:, ::-1]
        top = np.argsort(-W, 1)[:, :4]
        w = np.take_along_axis(W, top, 1)
        w[w < .004] = 0
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        top = np.where(w > 0, top, 0)
        uvs = uv.reshape(-1, 2)[first]
        p = dict(attributes=dict(POSITION=self.acc(gl(V[at]), "VEC3", target=34962, span=True), NORMAL=self.acc(gl(N[at]), "VEC3", target=34962),
                                 TEXCOORD_0=self.acc(np.stack([uvs[:, 0], 1 - uvs[:, 1]], 1), "VEC2", target=34962),
                                 JOINTS_0=self.acc(top[at], "VEC4", 5121, 34962), WEIGHTS_0=self.acc(w[at], "VEC4", target=34962)),
                 indices=self.acc(tri.ravel(), "SCALAR", 5125, 34963), material=mat)
        if shapes:
            p["targets"] = [dict(POSITION=self.sparse(gl(np.where(np.linalg.norm(d, axis=1, keepdims=True) < least, 0, d)[at]))) for d in shapes.values()]
        return p

    def save(self, path):
        for k in ("animations", "images", "textures", "samplers"):
            if not self.j[k]:
                del self.j[k]
        self.b += b"\0" * (-len(self.b) % 4)
        self.j["buffers"] = [dict(byteLength=len(self.b))]
        t = json.dumps(self.j, separators=(",", ":")).encode()
        t += b" " * (-len(t) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(self.b)) + struct.pack("<I4s", len(t), b"JSON") + t + struct.pack("<I4s", len(self.b), b"BIN\0") + bytes(self.b))


# ---------------------------------------------------------------- patterns in space, so that they run over every seam

def _hash(i, seed, k):
    """A number from 0 to 1 for each corner of a lattice."""
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ (seed * 2654435 + k * 9176263)
    h = (h ^ (h >> 13)) * 1274126177 & 0x7fffffff
    return ((h ^ (h >> 16)) & 0xffffff).float() / 0xffffff


def noise(P, size, seed=0):
    """Soft noise, about -1 to 1, with blobs of `size` meters (or three sizes)."""
    Q = P / torch.as_tensor(size, device=D, dtype=torch.float32) + 100.37
    i = Q.floor()
    f = Q - i
    f, i = f * f * f * (f * (f * 6 - 15) + 10), i.long()
    out = 0
    for c in range(8):
        o = torch.tensor([c & 1, c >> 1 & 1, c >> 2], device=D)
        w = torch.where(o.bool(), f, 1 - f).prod(-1)
        out = out + w * _hash(i + o, seed, 0)
    return (out - .5) * 3.2


def cells(P, size, seed=0, jitter=.9):
    """Scattered cells: distance to the nearest and second nearest middle, in cells, and a number for each cell."""
    Q = P / torch.as_tensor(size, device=D, dtype=torch.float32) + 100.37
    i = Q.floor().long()
    d1, d2, who = torch.full(Q.shape[:-1], 9., device=D), torch.full(Q.shape[:-1], 9., device=D), torch.zeros(Q.shape[:-1], device=D)
    for c in range(27):
        j = i + torch.tensor([c % 3 - 1, c // 3 % 3 - 1, c // 9 - 1], device=D)
        d = (j + .5 + (torch.stack([_hash(j, seed, k) for k in (1, 2, 3)], -1) - .5) * jitter - Q).norm(dim=-1)
        near = d < d1
        d2 = torch.where(near, d1, torch.minimum(d2, d))
        who, d1 = torch.where(near, _hash(j, seed, 4), who), torch.minimum(d, d1)
    return d1, d2, who


bell = lambda x, w: torch.exp(-(x / w) ** 2)
step = lambda a, b, x: smooth(a, b, x)


class Skin:
    """What the layers work on: places on the template, and what has been found there so far."""

    def __init__(self, T, N, geometry):
        self.T, self.N, self.geometry = T, N, geometry
        self.X, self.x, self.y, self.z = T[:, 0], T[:, 0].abs(), T[:, 1], T[:, 2]
        zero = torch.zeros(len(T), device=D)
        self.h, self.fine = zero.clone(), zero.clone()                       # meters: in the mesh and the relief; in the relief alone
        self.horn, self.soot, self.blood, self.pale, self.vein, self.wet, self.nacre, self.dark, self.calm = (zero.clone() for _ in range(9))      # shares, 0 to 1
        self.nail = zero.clone()
        self.smooth = zero.clone()                # where pores and grain stay away
        self.onhead = T[:, 2] > -.20


def rim(s, high=.0020, out=.004, at=.017):
    """A smooth rim of bone over the eye, in place of brows."""
    line = at + .006 * torch.sin(((s.x - .008) / .05).clamp(0, 1) * 2.6)
    s.h += high * bell(s.z - line, .0075) * step(-.004, .030, s.x) * step(.064, .046, s.x) * step(.06, .02, s.y)


def ear_slit(s, deep=.0034):
    """No outer ear: a slanting slit that fades out at both ends, with a soft lid of skin in front of it."""
    a, b = torch.tensor([.060, -.036], device=D), torch.tensor([.079, .002], device=D)
    p = torch.stack([s.y, s.z], 1) - a
    d = (b - a) / (b - a).norm()
    along, across = p @ d, p[:, 0] * d[1] - p[:, 1] * d[0]
    t = along / (b - a).norm()
    on = (s.x > .03).float() * torch.sin(t.clamp(0, 1) * math.pi).clamp(min=0) ** .7
    soft = (s.x > .03).float() * bell(t - .5, .42)
    across = across - .0028 * torch.sin(t.clamp(0, 1) * math.pi)
    s.h -= on * deep * bell(across, .0017)
    s.h += soft * (.0019 * bell(across + .0050, .0040) + .0008 * bell(across - .0055, .0050))
    s.dark = torch.maximum(s.dark, on * .85 * bell(across, .0017))
    s.blood += soft * .4 * bell(across, .0060)


def slits(s, deep=.0040, tall=(-.0480, -.0285), at=(.0074, .0046)):
    """Nostrils as two upright slits that can close against frost: folds of skin that start wide beside the lip, bend outward as they climb and run out. at: where they start, and how far they bend."""
    t = (s.z - tall[0]) / (tall[1] - tall[0])
    across = s.x - at[0] - at[1] * t.clamp(0, 1.2) ** 1.7
    wide = .0019 - .0011 * t.clamp(0, 1)
    front = step(-.010, -.019, s.y)
    on = step(-.10, .18, t) * step(1.05, .45, t) * front
    s.h += on * (-deep * bell(across, wide) + .0011 * bell(across - 2.3 * wide, 1.5 * wide) + .0004 * bell(across + 2.2 * wide, 1.3 * wide))
    s.dark = torch.maximum(s.dark, .9 * on * bell(across, .9 * wide))
    s.soot = torch.maximum(s.soot, .92 * on * bell(across, .50 * wide))
    s.smooth = torch.maximum(s.smooth, .6 * on * bell(across, .006))


def old_lids(s, deep=.00050):
    """Seventy winters around the eyes: folds that follow the lids above and below, and crow's feet."""
    dx, dz = s.x - .0305, s.z - .001
    e, a = torch.hypot(dx / 1.45, dz), torch.atan2(dz, dx)
    front = step(.05, .02, s.y)
    for i in range(6):
        r = .0100 + .0019 * i + .0009 * noise(s.T, .012, 331 + i) + .0012 * torch.cos(a) * (i % 2)
        on = front * step(-.35, .45, noise(s.T, .014, 341 + i) + .55) * step(.0215, .0120, e)
        s.h += on * deep * (-bell(e - r, .00042) + .55 * bell(e - r - .0010, .0007))
        s.soot += .16 * on * bell(e - r, .0004)
    rays = (torch.sin(a * 15 + 2.2 * noise(s.T, .010, 351)) * .5 + .5) ** 5
    on = front * step(.95, .35, a.abs()) * step(.0125, .0155, e) * step(.027, .018, e)
    s.h -= 1.1 * deep * rays * on
    s.soot += .12 * rays * on


def neck_lines(s, deep=.00030, apart=.0062, top=-.075):
    """Fine lines across a long neck."""
    w = s.z + noise(s.T, (.03, .03, .012), 11) * .0022 + .10 * s.y * 0
    line = torch.sin(w / apart * 6.283) * .5 + .5
    on = step(top, top - .035, s.z) * step(-.30, -.20, s.z) * step(.13, .09, s.x)
    keep = step(-.25, .35, noise(s.T, (.030, .030, .009), 12))
    s.fine -= deep * (line ** 7) * on * (.35 + .65 * keep)


def veins(s, strength=.55):
    """Blood under thin skin, at temple and throat: wide, without edges, broken where it runs deeper. It lies below the skin, so it has no relief."""
    P = s.T + torch.stack([noise(s.T, .022, k) for k in (21, 22, 23)], 1) * .006
    v = bell(noise(P, (.034, .030, .046), 24).abs(), .10) + .45 * bell(noise(P, (.016, .015, .022), 25).abs(), .13)
    v = v * step(-.5, .7, noise(s.T, .014, 26))
    temple = step(.040, .056, s.x) * step(-.005, .030, s.z) * step(.10, .05, s.y)
    throat = step(-.085, -.13, s.z) * step(.02, .05, s.x)
    s.vein += v.clamp(0, 1) * (temple + throat * .8).clamp(0, 1) * strength


def orbit(s, high=.0074, wide=.0165, cheek=.0046):
    """Bone around the eye that thickens toward the temple and runs down into the cheekbone, all of it under the skin: no edge anywhere."""
    front = step(.075, .030, s.y)
    out = step(.012, .056, s.x)
    arc = .0175 - .22 * (s.x - .034).clamp(min=0)
    s.h += high * front * bell(s.z - arc, wide) * (.10 + .90 * out) * step(.080, .062, s.x)
    s.h += high * .55 * front * bell(torch.hypot((s.x - .0565) / .010, (s.z + .004) / .019), 1.0)
    s.h += cheek * front * bell(s.z + .030 + .18 * (s.x - .045), .0125) * step(.028, .050, s.x)
    s.h += high * .22 * step(.02, -.015, s.y) * bell(s.x, .017) * bell(s.z - .014, .013)            # over the root of the nose it is thinner, and never ends
    s.pale += .22 * front * bell(s.z - arc - .002, wide * .6) * out


def freckles(s, dark=.72, size=.0042):
    """Dark mineral spots, close together over brow, temples, cheekbones and the root of the nose, and single ones elsewhere."""
    where = bell(s.z - .020 + .10 * s.x, .020) + bell(torch.hypot((s.x - .060) / 1.3, s.z + .010), .026) + .8 * bell(torch.hypot(s.x, (s.z + .012) / 1.6), .014)
    where = where.clamp(0, 1) * step(.10, .04, s.y) + .9 * step(.03, .07, s.z) + .55 * step(-.10, -.16, s.z) + -.10 * (1 - s.onhead.float()) + .55 * (1 - s.onhead.float()) * step(0, .6, s.N[:, 2])
    where = (.10 + .75 * where + .25 * noise(s.T, .018, 171)).clamp(0, .95)
    for k, c in ((172, 1.0), (173, .55)):
        d1, d2, who = cells(s.T + noise(s.T, .004, k)[:, None] * .0012, size * c, k)
        on = step(.44, .22, d1 + .10 * noise(s.T, .0012, k + 5)) * step(1.05, .95, who + 1 - where)
        s.dark = torch.maximum(s.dark, dark * on * (.5 + .5 * who))


def scales(s, size=.0030, high=.00013, line=.30):
    """Skin in fine close scales, smallest at eyes and mouth, larger toward crown and nape."""
    big = step(.02, .11, s.y) * .5 + step(.03, .09, s.z) * .5
    near = bell(torch.hypot(s.x - .032, s.z), .024) * (s.y < .03).float() + bell(torch.hypot(s.x * .8, s.z + .066), .020) * (s.y < .01).float()
    k = (.45 + .75 * big - .25 * near).clamp(.1, 1.3)
    for i, (c, lo, hi) in enumerate(((.62, -.1, .52), (1.15, .48, 1.4))):   # two sizes that take over from each other
        on = step(lo, lo + .12, k) * step(hi + .08, hi - .04, k) if i == 0 else step(.40, .56, k)
        d1, d2, who = cells(s.T + noise(s.T, .012, 61)[:, None] * .0009, (size * c, size * c, size * c * .82), 62 + i)
        dome = step(.02, .30, d2 - d1)
        s.fine += high * (.6 + .6 * c) * (dome - .6) * on * (1 - .8 * s.wet.clamp(0, 1))
        s.dark = torch.maximum(s.dark, line * (1 - dome) * on)
        s.pale += .10 * (who - .5).clamp(min=0) * dome * on
        s.smooth = torch.maximum(s.smooth, .75 * on)


def hearing_plate(s, size=(.0165, .0120), at=(.0830, -.0100), deep=.0017, turn=-25):
    """The ear: a wide shallow dish at the side of the head, closed by a taut skin that hears with its whole face."""
    a = math.radians(turn)
    y, z = s.y - at[0], s.z - at[1]
    u, v = (y * math.cos(a) + z * math.sin(a)) / size[0], (-y * math.sin(a) + z * math.cos(a)) / size[1]
    r, on = torch.hypot(u, v), (s.x > .03).float()
    s.h -= on * deep * step(1.10, .62, r)
    dish = on * step(1.02, .90, r)
    s.smooth, s.wet = torch.maximum(s.smooth, dish), torch.maximum(s.wet, dish * .12)
    s.fine += dish * .00003 * torch.sin(r * 26)
    s.dark = torch.maximum(s.dark, dish * (.22 + .25 * bell(r - .93, .09)))


def shields(s, plates, high=.0056, seed=61):
    """Large plates of horn that lie along the skull. Each rises out of the skin with no edge in front and ends in a free, rounded edge over the front of the next one behind it, like the tiles of a roof.
    plates: (y, z of the front, y, z of the back, half width) each, from the cheek to the nape."""
    there = (s.x > .010).float() * s.onhead.float()
    top, bare, run, gap = (torch.zeros_like(s.x) for _ in range(4))
    for k, (y0, z0, y1, z1, w) in enumerate(plates):
        q, p = unrolled(s, [(y0, z0), (y1, z1)])
        L = (p[1] - p[0]).norm()
        t = (p[1] - p[0]) / L
        d = q - p[0]
        u, b = (d @ t) / L, (d[:, 1] * t[0] - d[:, 0] * t[1]) / w
        b = b + .05 * noise(s.T, .020, seed + 10 + k)
        side = (.50 + .50 * step(-.1, .62, u)) * (1 - .30 * step(.72, 1.0, u)) - b.abs()                 # an egg, broad behind
        back = (1 - u) * L - .34 * w * b ** 2 + .0012 * noise(s.T, .010, seed + k)                       # meters to the free edge
        free = step(.45, .95, u)                                               # how far it has come loose of the skin
        edge = step(-.0002, .0016, back)
        body = edge * step(0, 1, side / (.85 - .55 * free)) * step(-.05, .85, u)
        lift = high * (.25 + .75 * free) * body
        cloud = .12 * noise(s.T, .012, seed + 20) + .08 * noise(s.T, .0045, seed + 21) + .06 * noise(s.T, .0018, seed + 24)
        skin = edge * step(.02, .55, u + cloud) * step(.0, .42 - .36 * free, side + cloud * (1 - .95 * free))
        under = bell(back + .0012, .0014) * step(0, .25, side) * free          # the shade below the free edge
        show = step(-.0004, .0004, lift - top)
        bare = bare * (1 - show) + torch.where(body > .02, skin, bare * 0 + skin) * show
        gap = torch.maximum(gap * (1 - show * edge), under)
        run = torch.where(lift > top, back, run)
        top = torch.maximum(top, lift)
    bare, gap = bare * there, gap * there
    s.h += there * top
    s.fine *= 1 - .85 * bare
    s.dark *= 1 - .8 * bare
    s.horn, s.smooth = torch.maximum(s.horn, bare * .95), torch.maximum(s.smooth, bare)
    s.soot += .55 * gap
    line = bell(((run + .0009 * noise(s.T, .010, seed + 22)) / .0052) % 1 - .5, .12) * step(-.6, .4, noise(s.T, .014, seed + 23))      # years, along the free edge
    s.fine -= bare * .00011 * line
    s.soot += bare * .20 * line
    s.pale += .22 * bare * step(.006, .0, run)


def along_head(s):
    """How far around the head a place lies, in meters from its side: -.11 beside the nose, -.06 at the outer eye, 0 at the ear, .11 at the back."""
    return torch.atan2(s.y - .07, s.x) * .075


def over(s, a, xs, ys):
    return tens(np.interp(a.cpu().numpy(), xs, ys)).to(s.T)


def long_brow(s, high=.0066):
    """A brow of bone that doesn't end over the eye but runs on to the temple and sinks in there. Soft above and steep below, so that the eye lies in a long shadow."""
    r = along_head(s)
    d = s.z - over(s, r, [-.112, -.085, -.060, -.035, -.010], [.0165, .0200, .0215, .0185, .0100])
    much = over(s, r, [-.118, -.100, -.075, -.055, -.030, -.008], [.25, .55, .95, 1, .70, 0]) * s.onhead.float()
    s.h += high * much * torch.where(d > 0, torch.exp(-(d / .0150) ** 2), torch.exp(-(d / .0062) ** 2))
    s.h -= .0016 * much * bell(d + .0135, .006)
    s.pale += .22 * much * bell(d, .006)


def long_ear(s, way=((.048, -.010, .0110), (.068, -.012, .0190), (.094, -.024, .0195), (.112, -.041, .0165), (.124, -.055, .0125)), high=.0110):
    """An ear swept back and down that lies tight along the skull: a leaf of ridged cartilage with a rolled rim, free along its edge, with the opening in front under a small lid."""
    there = (s.x > .002).float() * s.onhead.float()
    q, pts = unrolled(s, way)
    best, u, b = torch.full_like(s.x, 9.), torch.zeros_like(s.x), torch.zeros_like(s.x)
    run = torch.cat([torch.zeros(1, device=pts.device), (pts[1:, :2] - pts[:-1, :2]).norm(dim=1).cumsum(0)])
    for k in range(len(pts) - 1):
        e, r = pts[k + 1, :2] - pts[k, :2], q - pts[k, :2]
        t = ((r * e).sum(1) / (e * e).sum()).clamp(0, 1)
        off = r - e * t[:, None]
        w = pts[k, 2] + (pts[k + 1, 2] - pts[k, 2]) * t
        d = off.norm(dim=1) / w
        side = torch.sign(e[0] * r[:, 1] - e[1] * r[:, 0])
        near = d < best
        u = torch.where(near, (run[k] + e.norm() * t) / run[-1], u)
        b = torch.where(near, d * side, b)
        best = torch.minimum(best, d)
    leaf = step(1.0, .88 - .30 * step(.80, 1.0, u), best) * there
    rise = step(-.02, .50, u) ** .8 * (1 - .72 * step(.55, 1.0, u))
    rim = bell(best - .80, .13) * step(.05, .25, u) * step(.98, .78, u)
    inner = step(.78, .60, best)
    wave = torch.cos((b + .10 * torch.sin(u * 5)) * math.pi * 2.6)           # ridges that run its length and fan out a little
    s.h += leaf * high * rise * (.62 + .38 * rim) + leaf * inner * .0015 * wave * step(.18, .40, u) * step(.86, .60, u)
    hole = torch.exp(-(((u - .17) / .085) ** 2 + ((b + .12) / .36) ** 2) ** 1.5) * there
    s.h -= .0052 * hole
    lid = torch.exp(-((u - .045) / .050) ** 2 - ((b + .10) / .34) ** 2) * there
    s.h += .0030 * lid
    s.dark = torch.maximum(s.dark, .95 * hole)
    s.blood += leaf * (.30 * inner + .15)
    s.pale += leaf * .22 * rim + leaf * inner * .12 * wave.clamp(min=0)
    s.soot += .45 * there * bell(best - 1.03, .07) * step(.15, .4, u)        # the shade under the free edge
    s.smooth = torch.maximum(s.smooth, leaf * .25)


def dusk_patch(s, at=(.033, .004), size=(.026, .023), dark=.62):
    """The dark pigment of infancy that stayed around one eye, with a torn edge."""
    d = torch.hypot((s.X - at[0]) / size[0], (s.z - at[1] - .25 * (s.X - at[0])) / size[1])
    d = d + .55 * noise(s.T, .016, 201) + .30 * noise(s.T, .0060, 202) + .14 * noise(s.T, .0022, 203)
    on = step(1.12, .86, d) * (s.X > 0).float() * (s.y < .06).float() * s.onhead.float()
    s.dark = torch.maximum(s.dark, dark * on * (.86 + .14 * noise(s.T, .004, 204)))


def dew_bands(s, dark=.75):
    """Two clear bands of fine close freckles on each side: one from the brow back over the temple, one from beside the nose under the eye to the ear. Small glands that bead water off the face; they break up at the rims."""
    u = s.x + .8 * (s.y + .012).clamp(min=0)
    un = u.cpu().numpy()
    inside = torch.zeros_like(s.x)
    for xs, zs, wide, a, b in (([.012, .030, .050, .070, .100], [.0345, .0405, .0395, .0330, .0200], .0066, .016, .112), ([.010, .024, .040, .060, .085, .112], [-.0170, -.0235, -.0265, -.0240, -.0180, -.0110], .0082, .011, .122)):
        q = (s.z - tens(np.interp(un, xs, zs))).abs() / wide + .22 * noise(s.T, .010, 215)
        inside = torch.maximum(inside, step(1.45, .15, q) * step(a - .005, a + .006, u) * step(b + .004, b - .014, u))
    inside = inside * s.onhead.float()
    for k, size in ((216, .0029), (217, .0018)):
        d1, _, who = cells(s.T + noise(s.T, .004, k)[:, None] * .0009, size, k)
        on = step(.56, .26, d1 + .08 * noise(s.T, .0012, k + 5)) * step(1.05, .95, who + 1 - 1.15 * inside)
        s.dark = torch.maximum(s.dark, dark * on * (.65 + .35 * who))
        s.fine += .00004 * on
    s.dark = torch.maximum(s.dark, .30 * inside * (.7 + .3 * noise(s.T, .006, 218)))


def hands(s, folds=1.0, cords=1.0, blood=.5, nail=(1.0, 1.0), rough=.6):
    """What makes a hand a hand: folds over the knuckles, cords to each finger, veins below the skin and nails set into it."""
    side = s.X.sign()
    Q = torch.stack([s.x, s.y, s.z], 1)
    Nq = torch.stack([s.N[:, 0] * side, s.N[:, 1], s.N[:, 2]], 1)
    off = (1 - s.onhead.float())
    dot = lambda a, b: (a * b).sum(-1)
    wrist, back = HAND["wrist"], HAND["back"]
    plate, cov = torch.zeros_like(s.x), torch.zeros_like(s.x)
    fold = noise(s.T, .0028, 151)
    rise, cut, red, pale = (torch.zeros_like(s.x) for _ in range(4))
    for k, (name, J, dorsal, w) in enumerate(HAND["fingers"]):
        # ---- joints of this finger
        for i in (1, 2) if name != "thumb" else (1, 2):
            ax = F.normalize(J[i + 1] - J[i - 1], dim=0)
            d = Q - J[i]
            a = dot(d, ax)
            r = d - a[:, None] * ax
            far = r.norm(dim=1)
            up = F.normalize(dorsal - ax * dot(dorsal, ax), dim=0)
            c = dot(Nq, up)
            lat = dot(r, torch.linalg.cross(ax, up)) / w
            here = step(w * 2.0, w * 1.55, far) * step(.0130, .0085, a.abs())
            top = here * step(.15, .65, c)
            size = 1.0 if i == 1 else .72
            rise += top * .00055 * size * bell(a, .0060)
            for m in range(-3, 4):
                bend = m * .00185 * size * (1 + .22 * lat ** 2 * (1 if m else 0)) + fold * .00035
                cut += top * (.00042 if m % 2 == 0 else .00026) * size * bell(a - bend, .00036) * math.exp(-(m / 3.2) ** 2) * (1 - .55 * lat.abs().clamp(0, 1))
            red += top * .70 * bell(a, .0055) * size
            under = here * step(-.15, -.65, c)
            cut += under * .00050 * (bell(a, .00050) + .6 * bell(a - .0022, .0004))
        # ---- the nail
        J2, tip = J[2], J[3]
        ax = F.normalize(tip - J2, dim=0)
        L = (tip - J2).norm()
        up = F.normalize(dorsal - ax * dot(dorsal, ax), dim=0)
        d = Q - J2
        a = dot(d, ax)
        r = d - a[:, None] * ax
        c, lat = dot(Nq, up), dot(r, torch.linalg.cross(ax, up))
        half, l0, l1 = w * .74 * nail[0], L * .50, L * (.50 + .52 * nail[1])
        u, v = lat / half, (a - (l0 + l1) / 2) / ((l1 - l0) / 2)
        q = (u.abs() ** 3.2 + v.abs() ** 3.2).clamp(min=1e-9) ** (1 / 3.2)
        on = step(w * 2.2, w * 1.7, r.norm(dim=1)) * step(-.05, .20, c) * step(L * 1.35, L * 1.15, a) * step(0, L * .2, a)
        n_ = on * step(1.03, .97, q)
        plate = torch.maximum(plate, n_)
        rise += on * (.00016 * step(1.0, .90, q) + .00030 * bell(q - 1.20, .11) * (v < .5).float())
        cut += on * .00030 * bell(q - 1.05, .05)
        pale += n_ * (.20 * step(-.55, -.80, v + .25 * u ** 2) + .45 * step(.84, .93, v + .10 * u ** 2))
        red += on * .25 * bell(q - 1.15, .12)
        # ---- the cord on the back of the hand, and the knuckle it runs over
        if name == "thumb":
            continue
        ax = F.normalize(J[0] - wrist, dim=0)
        L = (J[0] - wrist).norm()
        d = Q - wrist
        a = dot(d, ax) / L
        up = F.normalize(back - ax * dot(back, ax), dim=0)
        c, lat = dot(Nq, up), dot(d, torch.linalg.cross(ax, up))
        top = step(.25, .65, c) * step(.045, .030, (d - dot(d, ax)[:, None] * ax).norm(dim=1))
        rise += cords * top * .00075 * bell(lat + fold * .0006, .0031) * step(.25, .72, a) * step(1.02, .86, a) * (.75 + .5 * noise(s.T, .012, 152))
        rise += top * .0013 * bell(torch.hypot((a - 1.0) * L / 1.15, lat), .0068)
        red += top * .35 * bell(torch.hypot((a - 1.0) * L, lat), .0060)
        for m in (-2, -1, 0, 1, 2):
            cut += top * .00013 * bell((a - 1) * L - m * .0024 - fold * .0006, .00045) * bell(lat, .0075)
    rise, cut = rise * off, cut * off * folds
    s.h += rise - (0 if s.geometry else cut)
    P = s.T + torch.stack([noise(s.T, .016, k) for k in (161, 162, 163)], 1) * .004
    ax = F.normalize(HAND["fingers"][2][1][0] - wrist, dim=0)
    long = P - (P * ax * torch.tensor([1., 1., 1.], device=D)).sum(1, keepdim=True) * ax * .62            # they run with the fingers
    v = bell(noise(long, .0125, 164), .13) * step(-.4, .6, noise(s.T, .016, 165))
    onback = off * step(.25, .7, dot(Nq, back)) * step(.0, .10, dot(Q - wrist, ax) + .02)
    s.vein += .55 * v * onback * blood * (1 - plate)
    s.fine += 0 if s.geometry else .00018 * paint_soft(v) * onback * blood
    s.blood += (red * off).clamp(0, 1) * .8
    s.soot += .35 * off * (cut / .0003).clamp(0, 1) * .5
    s.nail, s.pale = torch.maximum(s.nail, plate * off), s.pale + pale * off
    s.smooth = torch.maximum(s.smooth, plate * off)


paint_soft = lambda v: v * v * (3 - 2 * v)
HAND = {}


def hairline(T, line=0.0):
    """How thickly hair grows at a place of the head, 0 to 1: a plain line over brow, temple, ear and nape."""
    side = np.abs(T[:, 0])
    front = np.interp(side, [0, .03, .050, .060, .068, .075], [.064, .062, .050, .030, .008, -.02]) + line
    rest = np.interp(T[:, 1], [.055, .066, .085, .10, .13], [.012, .012, -.005, -.055, -.072])
    w = .0022 * np.sin(T @ [310., 270., 390.]) + .0016 * np.sin(T @ [-720., 510., 640.])
    return smooth(0, .010, T[:, 2] + w - np.where(T[:, 1] < .055, front, rest)) * (side < .078)


def middle(T, rows):
    """Half the width of a free strip over the middle of the head, by angle around the head."""
    return np.interp(np.degrees(np.arctan2(T[:, 2] - .004, .070 - T[:, 1])) % 360, *zip(*rows))


def roots(s, dark=.9, line=0.0, bare=None, low=-.2):
    """The shade of hair roots in the skin, thinning out before the hair itself."""
    T = s.T.double().cpu().numpy()
    k = sum(tens(hairline(T + [0, 0, d], line)).to(s.T) * a for d, a in ((-.009, .2), (-.005, .2), (-.001, .2), (.004, .2), (.009, .2)))
    k = (k + 4 * k * (1 - k) * (.07 * noise(s.T, .0034, 53) + .07 * noise(s.T, .0014, 54))).clamp(0, 1) * step(low - .010, low + .004, s.z)
    if bare:
        w = middle(T, bare)
        k = k * tens(smooth(w - .008, w + .006, np.abs(T[:, 0]))).to(s.T)
    d1, _, _ = cells(s.T, .0011, 52)
    s.soot += dark * k * (.35 + .65 * k) * (.55 + .45 * step(.45, .15, d1)) * s.onhead.float()
    s.dark = torch.maximum(s.dark, max(0, dark - 1) * k * s.onhead.float())                       # black hair on a light scalp


def creases(s, rows, deep=.0006, seed=41):
    """Folds of skin where a body bends. rows: where, as (height of the first, distance, how many, front or back)."""
    for z0, apart, many, back in rows:
        for i in range(many):
            zc = z0 - i * apart + noise(s.T, .030, seed + i) * .0024 + (.06 if back else -.02) * s.x
            on = (step(.085, .115, s.y) if back else step(.03, .0, s.y)) * step(.064, .036, s.x + .010 * noise(s.T, .02, seed + 20 + i))
            s.h -= deep * bell(s.z - zc, .0016) * on
            s.h += deep * .7 * bell(s.z - zc - .0038, .0032) * on
            s.soot += .25 * bell(s.z - zc, .0011) * on


def mantle(s, dark=.35, low=.030, size=.011, seed=131, throat=.25, patchy=.65, ragged=False):
    """A darker crown and nape that break up toward the face, and a paler throat: no living skin has one color."""
    edge = s.z - low + 1.1 * (s.y - .02).clamp(min=0) * step(-.11, -.03, s.z) + .010 * noise(s.T, .020, seed)
    d1, d2, who = cells(s.T + noise(s.T, .014, seed + 1)[:, None] * .0022, size, seed + 2)
    patch = step(-.1, .55, d2 - d1) * (.35 + .65 * who) * (.7 + .3 * noise(s.T, size * .5, seed + 3)).clamp(0, 1)
    k = step(-.012, .040, edge)
    if ragged:                                   # two colors that meet in blotches and islands
        torn = edge + .010 * noise(s.T, .013, seed + 5) + .006 * noise(s.T, .0050, seed + 6) + .0025 * noise(s.T, .0019, seed + 7)
        e1, _, which = cells(s.T + noise(s.T, .005, seed + 8)[:, None] * .0016, .0068, seed + 9)
        spot = step(.50, .30, e1 + .12 * noise(s.T, .0018, seed + 10))
        k = torch.maximum(step(-.0015, .0022, torn), spot * step(-.030, .0, torn + .030 * (which - 1)))
        f1, _, whose = cells(s.T + noise(s.T, .003, seed + 11)[:, None] * .0008, .0034, seed + 12)                 # and single specks, rarer with every millimeter, for three centimeters
        far = (-torn / .030).clamp(0, 1)
        k = torch.maximum(k, step(.46, .30, f1 + .10 * noise(s.T, .0012, seed + 13)) * step(.0, .06, .42 * (1 - far) ** 1.6 - whose) * step(1, .9, far))
        k = k * (1 - .85 * spot * step(.030, .0, torn) * step(.55, .60, which) * step(-.0015, .0022, torn)) * (.72 + .28 * step(0, .05, edge))
    s.dark = torch.maximum(s.dark, dark * k * (1 - patchy + patchy * patch) * s.onhead.float())
    s.pale += throat * step(-.085, -.120, s.z) * step(.07, .01, s.y)


def batch_mark(s, rows=("1101011", "1011100", "1110101"), at=(.066, -.082)):
    """A mark of bars, pressed into the side of the neck while the skin was soft."""
    for k, row in enumerate(rows):
        for i, c in enumerate(row):
            if c == "1":
                y, z = at[0] + i * .0030, at[1] - k * .0058 - .25 * (i * .0030)
                m = step(.0011, .0007, (s.y - y).abs()) * step(.0025, .0021, (s.z - z).abs()) * (s.X > .02).float()
                s.fine -= .00040 * m
                s.soot += .55 * m


KEEL = ([0, 18, 40, 62, 90, 125, 160], [.0080, .0100, .0130, .0175, .0200, .0185, .0130])            # half the width of the ridge, by angle from the root of the nose over the crown


def countershade(s, dark=.90, low=-.046, high=.050):
    """Dark above and pale below, as in a sea animal: the slate thins out slowly from the crown over the whole upper face to the cheeks, and its last third is specks of all sizes."""
    at = s.z + 1.05 * (s.y - .012).clamp(min=0) * step(-.13, -.04, s.z) + .55 * (s.x - .030).clamp(min=0) + .011 * noise(s.T, .026, 311) + .005 * noise(s.T, .010, 312)
    k = ((at - low) / (high - low)).clamp(0, 1)
    wash = (k * k * (3 - 2 * k)) ** 1.25
    out = wash * (.80 + .20 * noise(s.T, .006, 313).clamp(-1, 1))
    for size, seed, much in ((.0105, 314, .30), (.0056, 315, .55), (.0030, 316, .75), (.0016, 317, .80)):
        d1, _, who = cells(s.T + noise(s.T, size * .8, seed)[:, None] * size * .35, size, seed)
        on = step(.52, .20, d1 + .10 * noise(s.T, size * .35, seed + 20)) * step(.0, .10, much * (4 * k * (1 - k)) ** .8 * (.35 + .65 * k) * 1.5 - who)
        out = torch.maximum(out, on * (.30 + .55 * k + .15 * who))
    s.dark = torch.maximum(s.dark, dark * out * s.onhead.float())
    s.pale += .30 * step(-.075, -.115, s.z) * step(.07, .01, s.y)


def clay(s, warm=.48, cool=.80):
    """Blood and salt in a clay-rose face: redder over nose, cheeks and ears, grayer along the jaw and down the neck, in uneven clouds."""
    cloud = .70 + .30 * noise(s.T, .017, 301) + .18 * noise(s.T, .0060, 302)
    nose = bell(torch.hypot(s.x, s.z + .034), .017) * step(.01, -.012, s.y)
    cheek = bell(torch.hypot((s.x - .044) / 1.25, s.z + .026), .018) * step(.045, .0, s.y)
    ears = step(.070, .077, s.x) * step(.045, .058, s.y) * s.onhead.float()
    s.blood += warm * (torch.maximum(torch.maximum(.55 * nose, .85 * cheek), ears) * cloud).clamp(0, 1)
    jaw = torch.maximum(step(-.070, -.096, s.z), step(.028, .056, s.x) * step(-.045, -.075, s.z)) * s.onhead.float()
    s.vein = torch.maximum(s.vein, cool * (jaw * cloud).clamp(0, 1))
    s.pale += .22 * (noise(s.T, .012, 303) - .15).clamp(min=0) * s.onhead.float()


def keel(s, high=.0092, spread=.011):
    """A ridge from between the brows back over the crown, gone at the nape. It is round on top and wanders a little in width and height; its foot runs out into brow and forehead over one to two centimeters
    (spread), without an edge. The skin over it is thick and close-grained in short cells, which grow shallow and fade into the skin beside it."""
    a = (torch.rad2deg(torch.atan2(s.z - .004, .070 - s.y)) + 90) % 360 - 90                     # below zero on the nose
    rise = step(-10, 24, a) * (.66 + .34 * step(10, 44, a)) * step(196, 120, a) * s.onhead.float()     # it grows out of the nose's root
    rise = rise * (1 - .55 * torch.exp(-((a - 88) / 34) ** 2))                                   # low over the crown, so that it doesn't end the outline in a point
    w = tens(np.interp(a.cpu().numpy(), *KEEL)) * (1 + .16 * noise(s.T * tens([0., 1., 1.]), .030, 141)) + .0012 * noise(s.T, .012, 144)
    x = (s.X - .0016 * noise(s.T * tens([0., 1., 1.]), .045, 147)).abs()
    top = torch.exp(-(x / w) ** 2 * 1.15)
    foot = torch.exp(-(x / (w + spread)) ** 2 * 1.5)
    s.h += high * rise * (.76 * top + .24 * foot) * (1 + .11 * noise(s.T * tens([.3, 1., 1.]), .034, 145) + .03 * noise(s.T, .012, 148))
    s.blood += .10 * rise * (foot - top).clamp(min=0)
    skin = rise * step(w * 1.9, w * .5, x + .0035 * noise(s.T, .010, 146) + .0015 * noise(s.T, .0035, 149))
    q = torch.stack([s.X, torch.zeros_like(s.x), torch.deg2rad(a) * .092], 1)
    d1, d2, who = cells(q + noise(s.T, .009, 142)[:, None] * .0010, (.0023, .0100, .0034), 143)
    net = bell(d2 - d1, .14)
    s.fine += skin ** 1.5 * .00013 * (step(.02, .34, d2 - d1) - .6)
    s.dark = torch.maximum(s.dark, skin * (.62 + .22 * net + .16 * who))
    s.smooth = torch.maximum(s.smooth, .7 * skin)


def wedge(s, high=.0026, wide=.0085):
    """The nose as part of the bone: a straight back of one width from the brow to the tip, with level sides."""
    on = step(.030, .016, s.z) * step(-.040, -.030, s.z) * step(.014, -.006, s.y)
    s.h += high * on * step(wide + .0035, wide - .0015, s.x) * (1 - .25 * bell(s.z + .010, .012))
    s.pale += .18 * on * step(wide, wide * .4, s.x)


def strata(s, rows=(.052, .039, .027, .012, -.004, -.022, -.037, -.055, -.071, -.090, -.104, -.121, -.140), dark=.30, notch=(.0300, .0045)):
    """Level bands of darker and paler skin on the sides of head and neck, like the layers of a canyon wall, gone toward the face, and one fine healed notch through the left brow, filled with pale stone dust.
    notch: where (x) and how long; none without it."""
    side = step(.036, .060, s.x + .55 * (s.y - .02).clamp(min=0) + .30 * (-.095 - s.z).clamp(min=0)) * (.55 + .45 * step(-.5, .5, noise(s.T, .030, 240)))
    for i, z0 in enumerate(rows):
        z = s.z - z0 + .0016 * noise(s.T, .022, 231 + i)
        wide = (.0042, .0026, .0034)[i % 3]
        s.dark = torch.maximum(s.dark, (dark, .6 * dark, .8 * dark)[i % 3] * side * step(wide, wide * .55, z.abs()))
        s.pale += .10 * side * bell(z + wide * 1.5, .0018)
    if notch:
        x0, long = notch
        a = (s.X - x0) + .22 * (s.z - .0215)
        cut = bell(a, .00075) * step(long * 1.35, long * .85, (s.z - .0215).abs()) * step(.03, .0, s.y)
        s.fine -= .00045 * cut
        s.fine += .00018 * bell(a.abs() - .0018, .0009) * step(long * 1.5, long, (s.z - .0215).abs()) * step(.03, .0, s.y)
        s.pale = torch.maximum(s.pale, 1.5 * cut)
        s.smooth = torch.maximum(s.smooth, cut)


def ruff(T):
    """Where the coat stands off in a ruff, 0 to 1: along the jaw, from the cheek to under the ear."""
    x, y, z = np.abs(T[:, 0]), T[:, 1], T[:, 2]
    return np.exp(-((z + .062 - .25 * (y - .03)) / .030) ** 2) * smooth(.030, .052, x) * smooth(-.010, .022, y) * smooth(.095, .060, y)


def furred(T):
    """How long fur is at a place, in meters of a plain head: velvet up to the lids, the lips and the pad of the nose, and ever longer toward crown, neck and jaw, where it ends in a ruff."""
    x, y, z = np.abs(T[:, 0]), T[:, 1], T[:, 2]
    w = .0010 * np.sin(T @ [520., 410., 610.]) + .0006 * np.sin(T @ [-1130., 730., 920.])
    out = np.hypot(x / .062, (z + .024) / .079) + .55 * smooth(.005, .065, y) + .7 * smooth(.055, .095, y) + w * 12
    long = np.interp(out, [0, .45, .62, .80, .95, 1.10, 1.35, 1.7], [.0024, .0028, .0036, .0060, .0105, .0165, .0230, .0270])
    long = long + .034 * ruff(T)
    eye = np.hypot((x - .0305) / 1.45, z - .001) + w
    nose = np.minimum(np.hypot(np.maximum(x - .0085, 0), np.maximum(np.abs(z + .0430) - .0040, 0)), np.hypot(np.maximum(np.abs(x - .0094) - .0012, 0), np.maximum(np.abs(z + .0385) - .0070, 0))) + .5 * w
    lips = np.hypot(np.maximum(x - .0225, 0), (z + .0665) * 1.35) + w
    groove = np.hypot(np.maximum(x - .0012, 0) * 1.3, np.maximum(np.abs(z + .0550) - .0070, 0)) + .5 * w
    near = smooth(.0088, .0150, eye) * smooth(.0005, .0048, nose) * smooth(.0020, .0080, lips) * smooth(.0005, .0036, groove)
    return long * (1 - smooth(.040, .015, y) * (1 - near))


def pelt(s, old=0):
    """The skin under the fur: single hairs at first, then closed velvet in the fur's shade. old: how white it has grown around the mouth."""
    long = tens(furred(s.T.double().cpu().numpy())).to(s.T)
    hair = .5 + .5 * noise(s.T * torch.tensor([1., .5, .28], device=D), .00042, 252) + .35 * noise(s.T, .0020, 253)
    k = step(.0002, .0022, long)
    k = step(.95, .35, hair - 1.15 * k + .12) * k.clamp(0, 1) ** .45 * s.onhead.float()
    s.horn = torch.maximum(s.horn, k)
    white = old * bell(torch.hypot(s.x / 1.5, s.z + .078), .034) * step(.04, .0, s.y)
    s.pale = torch.maximum(s.pale, .9 * old * bell(torch.hypot(s.x / 1.6, s.z + .070), .017) * step(.03, .0, s.y))
    s.pale = torch.maximum(s.pale, k * (.05 + .60 * step(.004, .014, long) + 1.0 * white).clamp(0, 1))
    s.fine += .00012 * k * (hair - .5)
    s.smooth = torch.maximum(s.smooth, .8 * k)


def frostbite(s, at=(), ink=0):
    """What a life leaves on two hands. at: the ends of lost fingers, drawn together and pale. ink: a stain on thumb, index and middle finger of the right hand, darkest in the folds."""
    for p_ in at:
        d = (s.T - tens(p_)).norm(dim=1)
        s.pale = torch.maximum(s.pale, .6 * bell(d, .0060))
        s.fine += -.0006 * bell(d, .0016) - .00012 * bell(d, .008) * torch.sin(torch.atan2(s.y - p_[1], s.z - p_[2]) * 7).abs()
        s.smooth = torch.maximum(s.smooth, bell(d, .006))
    if ink:
        Q = torch.stack([s.x, s.y, s.z], 1)
        for name, J, _, w in HAND["fingers"][:3]:
            d = (Q - (J[2] * .25 + J[3] * .75)).norm(dim=1)
            k = (s.X < 0).float() * step(w * 2.0, w * .7, d + .0035 * noise(s.T, .005, 271)) * (.6 + .4 * noise(s.T, .0012, 272)).clamp(0, 1)
            s.soot = torch.maximum(s.soot, ink * k)


def lived(s, scars=(), worn=()):
    """What a life leaves on a face. scars: (x, z, x, z, half width) on the front of the face, healed, paler and a little drawn in. worn: (x, z, radius) where scales or pores are rubbed smooth."""
    front = step(.05, .02, s.y)
    q = torch.stack([s.X, s.z], 1)
    for x0, z0, x1, z1, w in scars:
        a, e = tens((x0, z0)), tens((x1 - x0, z1 - z0))
        t = (((q - a) @ e) / (e @ e))
        d = (q - a - e * t.clamp(0, 1)[:, None]).norm(dim=1) + .0006 * noise(s.T, .006, 261)
        on = front * bell(d, w) * step(-.02, .15, t) * step(1.02, .85, t)
        s.fine += -.00030 * on + .00014 * front * bell(d - w * 2, w)
        s.pale = torch.maximum(s.pale, .75 * on)
        s.smooth = torch.maximum(s.smooth, on)
    for x0, z0, rad in worn:
        k = front * step(rad, rad * .3, torch.hypot(s.X - x0, s.z - z0) + .004 * noise(s.T, .010, 262))
        s.smooth = torch.maximum(s.smooth, .85 * k)
        s.pale += .22 * k


def along_arm(T):
    """How far a place is from the wrist toward the elbow, in meters on the template, and the angle round the arm. Elsewhere: -1."""
    Q = T * np.where(T[:, :1] < 0, [-1, 1, 1], [1, 1, 1])
    wrist, mid = HAND["wrist"].cpu().numpy(), HAND["fingers"][2][1][0].cpu().numpy()
    go = HAND["elbow"] - wrist
    go = go / np.linalg.norm(go)
    a = np.where(Q[:, 0] > .28, (Q - wrist) @ go, -1)
    up = unit(np.cross(go, [0, 1, 0]))
    c = Q - wrist - a[:, None] * go
    return a, np.arctan2(c @ np.cross(go, up), c @ up)


def burns(s, at=()):
    """Old burns on the forearms, from stoves and pans: smooth, a little paler and pinker than the skin around them. at: (side, meters from the wrist, angle round the arm, half length, half width, lean)."""
    a, g = (tens(q).to(s.T) for q in along_arm(s.T.double().cpu().numpy()))
    for side, far, turn, long, wide, lean in at:
        u, v = a - far, (torch.remainder(g - turn + math.pi, 2 * math.pi) - math.pi) * .034
        u, v = u * math.cos(lean) + v * math.sin(lean), v * math.cos(lean) - u * math.sin(lean)
        d = torch.hypot(u / long, v / wide) + .30 * noise(s.T, .009, 281) + .12 * noise(s.T, .0032, 282)
        k = (s.X * side > 0).float() * (a > -.5).float() * step(1.05, .80, d)
        s.pale = torch.maximum(s.pale, .55 * k)
        s.blood = s.blood + .45 * k + .35 * (s.X * side > 0).float() * (a > -.5).float() * bell(d - 1.0, .12)
        s.smooth = torch.maximum(s.smooth, .9 * k)
        s.fine += -.00016 * k + .00010 * bell(d - 1.0, .10) * (a > -.5).float() * (s.X * side > 0).float()


def brow_folds(s, high=.0014, ways=(0, 38), long=(.036, .034), start=.0240):
    """Three soft folds that fan up from between the brows: skin over small muscles, one upright and one leaning out on each side. They start above the brows, so that a face at rest doesn't seem to frown; round on top and gone without an edge."""
    front = step(.040, .0, s.y)
    px, pz = s.x, s.z - start
    for k, (deg, far) in enumerate(zip(ways, long)):
        a = math.radians(deg)
        u, v = px * math.sin(a) + pz * math.cos(a), px * math.cos(a) - pz * math.sin(a)
        v = v + .12 * u * u / far * (1 if k else 0) + .0008 * noise(s.T, .016, 271 + k)
        t = (u / far).clamp(0, 1.3)
        wide = .0024 + .0030 * t
        on = front * step(-.05, .28, t) * step(1.15, .55, t)
        s.h += high * on * bell(v, wide)
        s.h -= high * .30 * on * (bell(v - wide * 1.9, wide * .55) + bell(v + wide * 1.9, wide * .55))
        s.blood += .22 * on * bell(v, wide)
        s.fine += .00005 * on * bell(v, wide) * torch.sin(u / .0011 + 2 * noise(s.T, .004, 275))


def eye_band(s, dark=.80):
    """A natural dark band of skin from temple to temple that kills the glare: widest at the eyes, torn at its edges like a birthmark."""
    half = .0150 + .004 * step(.0, .030, s.x) - .006 * step(.045, .075, s.x)
    d = (s.z + .002 + .10 * (s.x - .03).clamp(min=0)).abs() - half + .0045 * noise(s.T, .011, 281) + .0022 * noise(s.T, .0042, 282) + .0008 * noise(s.T, .0017, 283)
    k = step(.0085, -.0095, d) ** 1.3
    for size, seed in ((.0052, 285), (.0027, 286), (.0014, 287)):               # it breaks up into flecks, ever fewer with the distance
        d1, _, who = cells(s.T + noise(s.T, size, seed)[:, None] * size * .3, size, seed)
        k = torch.maximum(k, .85 * step(.50, .24, d1) * step(.0, .08, .9 * step(.0150, -.0060, d) ** 1.6 - who))
    k = k * step(.085, .050, s.y) * step(.0, .010, s.x + .006 - .2 * (s.y + .03).clamp(min=0))
    s.dark = torch.maximum(s.dark, dark * k * (.85 + .15 * noise(s.T, .006, 284)))


def unrolled(s, way):
    """The head unrolled around its axis, and a line on it from places (y, z, and whatever else belongs to each) on the template."""
    a = np.array(way, float)
    a[:, 0] = np.arctan2(a[:, 0] - .07, .074) * .075
    return torch.stack([torch.atan2(s.y - .07, s.x) * .075, s.z], 1), tens(a)


def fan_bed(s, path, ribs=9, high=.0042, out=.0085):
    """Where a fan grows: the skin rises to its root, and low ridges run up from it into the ribs."""
    pts = tens(along(path, 60))
    q = torch.stack([s.x, s.y, s.z], 1)
    d, at = torch.full_like(s.x, 9.), torch.zeros_like(s.x)
    for i in range(0, len(q), 400_000):
        d[i:i + 400_000], k = torch.cdist(q[i:i + 400_000], pts).min(1)
        at[i:i + 400_000] = k / 59.
    f = (at * (ribs - 1) + .5) % 1 - .5
    rib = bell(f, .22)
    s.h += high * bell(d, out) * (.72 + .28 * rib) + .0009 * rib * bell(d, out * 1.9)
    s.vein = torch.maximum(s.vein, .85 * bell(d, out * 1.5) * (1 - .45 * rib))
    s.pale += .25 * rib * bell(d, out * 1.3)


def violet(s, much=.60):
    """Thin skin lets the blood show: violet at lids, lips, ears and throat, and in clouds over the cheek."""
    eye = bell(torch.hypot((s.x - .0305) / 1.55, s.z + .001), .0135) * step(.012, -.002, s.y)
    lips = bell(torch.hypot(s.x / 2.6, s.z + .0665), .0085) * step(.0, -.014, s.y)
    ears = step(.0725, .0790, s.x) * step(.045, .058, s.y) * step(.110, .095, s.y) * s.onhead.float()
    neck = step(-.085, -.120, s.z) * s.onhead.float()
    cheek = .30 * bell(torch.hypot(s.x - .048, s.z + .030), .022) * step(.05, .0, s.y)
    s.vein = torch.maximum(s.vein, much * (torch.stack([eye, 1.1 * lips, .9 * ears, .75 * neck, cheek]).max(0).values * (.78 + .22 * noise(s.T, .009, 291))).clamp(0, 1))


def bared_bone(s, parts, high=.0024, color=.72):
    """Bone that comes up under skin until the skin is gone: broad smooth faces without an edge, whose color, pores and lines run out into the skin around them.
    parts: lines of (y, z, half width), one along each bone."""
    there = (s.x > .012).float() * s.onhead.float()
    deep, size = torch.zeros_like(s.x), torch.zeros_like(s.x)
    for way in parts:
        q, pts = unrolled(s, way)
        for a, b in zip(pts[:-1], pts[1:]):
            e, r = b[:2] - a[:2], q - a[:2]
            t = ((r * e).sum(1) / (e * e).sum()).clamp(0, 1)
            w = a[2] + (b[2] - a[2]) * t
            d = 1 - (r - e * t[:, None]).norm(dim=1) / w
            size = torch.where(d > deep, (w / .018).clamp(max=1), size)
            deep = torch.maximum(deep, d)
    deep = deep * there                                                        # 0 at the rim, 1 on the line
    cloud = .09 * noise(s.T, .012, 181) + .05 * noise(s.T, .0042, 182) + .05 * noise(s.T, .0016, 183)
    bare = step(.0, 1.0, deep + cloud * (deep > 0)) * step(0, .45, deep)
    s.h += high * step(0, .80, deep) * size ** 1.5                              # it runs out at both ends
    bare = bare * step(.15, 1, size)
    s.horn = torch.maximum(s.horn, color * bare)
    s.smooth = torch.maximum(s.smooth, .80 * bare)
    s.pale += .10 * bare * noise(s.T, .014, 186)
    s.blood += .09 * bell(deep - .25, .20) * step(0, .14, deep)                             # thin, and drawn tight
    far = (1 - deep) + .05 * noise(s.T, .012, 187) + .02 * noise(s.T, .004, 188)
    line = bell((far * 7) % 1 - .5, .12) * step(-.3, .7, noise(s.T, .013, 189)) * bare
    s.fine -= .000030 * line + .000030 * bare * step(.80, .97, noise(s.T * tens([1., .25, 1.]), .0011, 184)) * step(-.2, .5, noise(s.T, .02, 185))               # growth, and old scratches
    s.soot += .07 * line + .03 * bell(deep - .15, .15) * step(0, .15, deep)                   # and a shade in the hollow beside it


def cracks(s, deep=.00007):
    """Dry skin: a fine net that has opened here and there, most beside the plates and around the eyes."""
    d1, d2, _ = cells(s.T + noise(s.T, .006, 191)[:, None] * .0010, .0044, 192)
    near = torch.maximum(bell(torch.hypot(s.x - .046, s.z + .004), .016) * (s.y < .03).float(), bell(s.smooth - .25, .22))
    where = step(-.3, .8, noise(s.T, .020, 193)) * near * s.onhead.float() * (1 - .6 * s.smooth)
    s.fine -= deep * step(.10, .02, d2 - d1) * where
    s.pale += .10 * step(.13, .03, d2 - d1) * where


def script(s, rows=3, apart=.0052, at=.0035, ink=.62):
    """Lines of writing along the hairline, pricked into the skin by a teacher, a line at a time: the oldest, nearest the hair, has run and faded."""
    edge = tens(np.interp(s.x.cpu().numpy(), [0, .03, .050, .060, .068, .075], [.064, .062, .050, .030, .008, -.02]))
    slope = tens(np.interp(s.x.cpu().numpy(), [0, .03, .04, .050, .060, .068, .075], [1, .98, .80, .55, .40, .32, .30]))       # the hairline falls steeply at the temple
    down = (edge - at - s.z) * slope
    run = torch.where(s.x < .045, s.X, s.X.sign() * (.045 + (.058 - s.z).clamp(min=0) * .9))
    out = torch.zeros_like(s.x)
    for k in range(rows):
        v = (down - k * apart) / (apart * .62)
        cell = (run / .0036 + k * 17.3 + 400)
        i, u = cell.floor().long(), cell % 1
        pick = lambda a: _hash(torch.stack([i, torch.full_like(i, k), torch.zeros_like(i)], -1), 77, a)
        soft = .07 + .045 * (rows - 1 - k)
        g = bell(u - .25 - .1 * pick(1), soft) * step(.05 + .3 * pick(2), .12 + .3 * pick(2), v) * step(1.0, .9, v)
        g = torch.maximum(g, bell(v - .15 - .25 * pick(3), soft) * step(.12, .2, u) * step(.9, .8, u) * (pick(4) > .25).float())
        g = torch.maximum(g, bell(torch.hypot(u - .6, (v - .62) * 1.1) - .20, soft) * (pick(5) > .45).float())
        g = torch.maximum(g, bell(v - .5 - .9 * (u - .5) * (pick(6) - .5).sign(), soft) * step(.2, .3, u) * step(.85, .75, u) * (pick(7) > .55).float())
        ends = step(-.05, .05, v) * step(1.1, 1.0, v) * (pick(8) > .14).float() * step(.060 - .010 * k, .052 - .010 * k, run.abs())
        out = torch.maximum(out, g * ends * (1 - .22 * (rows - 1 - k)))
    s.soot += ink * out * (.8 + .2 * noise(s.T, .002, 201)) * (s.y < .06).float() * s.onhead.float()


def horn_bed(s, path, size=.0125, out=.30):
    """Skin that swells up around the root of a horn and runs out over it."""
    Q = torch.stack([s.x, s.y, s.z], 1)
    way = tens(path)
    d = torch.full_like(s.x, 9.)
    for a, b in zip(way[:-1], way[1:]):
        e = b - a
        d = torch.minimum(d, (Q - a - e * (((Q - a) @ e) / (e @ e)).clamp(0, 1)[:, None]).norm(dim=1))
    near = step(size * 5.0, size * 1.5, (Q - way[0]).norm(dim=1))
    s.h += size * out * bell(d, size * 1.35) * near + .0010 * bell(d, size * 1.9) * (1 - near)
    s.blood += .18 * bell(d - size, size * .5) * near
    s.soot += .22 * bell(d - size * .95, size * .22) * (1 - near) * (s.y < .175).float()


LAYERS = {f.__name__: f for f in (burns, old_lids, countershade, frostbite, slits, keel, clay, violet, fan_bed, brow_folds, eye_band, lived, wedge, strata, pelt, shields, long_brow, long_ear, dusk_patch, dew_bands, bared_bone, cracks, script, horn_bed, mantle, freckles, roots, rim, ear_slit, neck_lines, veins, orbit, creases, scales, hearing_plate, hands, batch_mark)}


def layers(spec, T, N, geometry=False):
    """Every layer of a people on these places. Returns the height that the mesh follows, and all the rest."""
    out = []
    for i in range(0, len(T), 1_500_000):
        s = Skin(T[i:i + 1_500_000], N[i:i + 1_500_000], geometry)
        for name, k in [*spec.get("layers", {}).items(), ("hands", spec.get("hands", {}))]:
            k = {"path": spec["horns"]["path"], **k} if name == "horn_bed" else k
            LAYERS[name.split(":")[0]](s, **k)
        out.append(s)
    return torch.cat([s.h for s in out]), out


# ---------------------------------------------------------------- pictures of skin

lin = lambda c: torch.where(c <= .04045, c / 12.92, ((c.clamp(min=0) + .055) / 1.055) ** 2.4)
srgb = lambda c: torch.where(c <= .0031308, c * 12.92, 1.055 * c.clamp(min=1e-9) ** (1 / 2.4) - .055)
GREY = (.25, .62, .13)


def photo(names, size, even=0.0):
    """MakeHuman's photographed skins, laid out like our picture, in linear light: only their light and dark and their blood are used."""
    k = size / paint.N
    full = [paint.load(glob.glob(os.path.join(ASSETS, "skins", s, "*diffuse*.png"))[0]) for s in names]
    big = max((f.shape[2:] for f in full), key=lambda q: q[0])
    S = lin(sum(F.interpolate(f, big, mode="bicubic") for f in full) / len(full)).clamp(.002, 1)
    out = torch.full((size, size, 3), float("nan"), device=D)
    for part in ("head", "hands", "neck"):
        _, (l, t, r, b), turned, (x, y, w, h) = paint.PLACES[part]
        H, W = S.shape[2:]
        c = S[:, :, int(t * H + .5):int(b * H + .5), int(l * W + .5):int(r * W + .5)]
        c = c.transpose(2, 3) if turned else c
        x, y, w, h = (int(q * k) for q in (x, y, w, h))
        out[y:y + h, x:x + w] = F.interpolate(c, (h, w), mode="bicubic")[0].permute(1, 2, 0).clamp(.002, 1)
        if part == "head" and even:
            out[y:y + h, x:x + w] = out[y:y + h, x:x + w] * (1 - even / 2) + out[y:y + h, x:x + w].flip(1) * even / 2
    return out


def skin_pictures(p, pieces, out, size):
    """Color, relief and roughness of head, neck and hands. pieces: (piece, points, points without layers, normals without layers, UVs in the picture, openness, how near the eyeball)."""
    s, k = p.spec["skin"], size / 4096
    at, px = [], {n: [] for n in ("T", "Tn", "Ns", "Nl", "ao", "lid", "dx", "dy", "tx")}
    cover = torch.zeros(size, size, dtype=torch.bool, device=D)
    for q, P, P0, N0, uv, ao, lid in pieces:
        xy = tens(np.stack([uv[..., 0] * size, (1 - uv[..., 1]) * size, np.zeros(uv.shape[:2])], -1)).reshape(-1, 3)
        f = np.arange(len(q.faces) * 4).reshape(-1, 4)
        tri = torch.tensor(np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]), device=D)
        t, b = raster(xy, tri, size, size)
        on = (t >= 0) & ~cover
        cover |= on
        ids, b = t[on], b[on]
        c = tri[ids]
        flat = torch.tensor(q.faces.ravel(), device=D)[c]                    # corners to points
        mix = lambda a: (tens(a)[flat] * b[..., None]).sum(1)
        px["T"].append(mix(q.T)), px["Tn"].append(mix(q.Tn)), px["Ns"].append(mix(N0)), px["Nl"].append(mix(q.normals(P)))
        px["ao"].append(mix(ao[:, None])), px["lid"].append(mix(lid[:, None]))
        for name, R in (("dx", P0), ("tx", P)):  # how the surface runs under a step right and a step down
            A, V = xy[tri][..., :2], tens(R)[torch.tensor(q.faces.ravel(), device=D)[tri]]
            e1, e2, d1, d2 = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0], V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]
            det = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
            det = torch.where(det.abs() < 1e-9, torch.full_like(det, 1e-9), det)[:, None]
            right, down = (d1 * e2[:, 1:] - d2 * e1[:, 1:]) / det, (d2 * e1[:, :1] - d1 * e2[:, :1]) / det
            if name == "dx":
                px["dx"].append(right[ids]), px["dy"].append(down[ids])
            else:
                px["tx"].append(right[ids])
        at.append(on.view(-1).nonzero()[:, 0])
    order = torch.cat(at)
    v = {n: torch.cat(a) for n, a in px.items()}
    T, Tn = v["T"], F.normalize(v["Tn"], dim=1)

    def flat_image(a, fill=0.):
        im = torch.full((size * size, a.shape[-1]), fill, device=D)
        im[order] = a
        return im.view(size, size, -1)
    # ---- what the photographs know: folds, lips, spots
    ph = torch.nan_to_num(photo(s["photo"], size, s.get("even", 0)), nan=.3)
    lum = (ph * torch.tensor(GREY, device=D)).sum(-1)[None, None]
    fine, folds = paint.blur(lum, 1.5 * k) - paint.blur(lum, 7 * k), paint.blur(lum, 4 * k) - paint.blur(lum, 34 * k)
    pick = lambda im: im.reshape(size * size, -1)[order]
    L = pick(torch.log(lum / pick(lum[0, 0][..., None]).median())[0, 0][..., None])[:, 0].clamp(-1.3, .5)
    red = pick(torch.log(ph[..., :1] / ph[..., 1:2]))[:, 0]
    red = red - red.median()
    X, x, y, z = T[:, 0], T[:, 0].abs(), T[:, 1], T[:, 2]
    head = (z > -.20).float() * (x < .14).float()
    scalp = (smooth(.040, .062, z + .30 * (x - .03).clamp(min=0)) + smooth(.045, .062, y) * smooth(-.040, -.015, z) + smooth(.085, .105, y) * smooth(-.085, -.065, z)).clamp(0, 1) * head
    face = (1 - scalp) * torch.where(head > 0, smooth(-.125, -.095, z) * smooth(.055, .035, y + .25 * (z + .06).clamp(max=0)), 1.)
    L, red = L * face * (1 + .8 * (1 - head)), red * face
    hp = (pick(folds[0, 0][..., None])[:, 0].clamp(-.06, .06) * .0022 + pick(fine[0, 0][..., None])[:, 0].clamp(-.03, .03) * .0012) * face * s.get("folds", 1) * (1 + 1.6 * (1 - head))
    # ---- the layers
    _, parts = layers(p.spec, T, Tn)
    assert torch.isfinite(L).all() and torch.isfinite(red).all(), 'photo'
    g = {n: torch.cat([getattr(q, n) for q in parts]) for n in ("h", "fine", "horn", "soot", "blood", "pale", "vein", "wet", "nacre", "dark", "smooth", "nail")}
    lipsish = smooth(.25, .6, red) * head * smooth(-.040, -.055, z) * smooth(-.095, -.084, z) * (y < .0)
    # ---- skin close up: pores, grain, the net between them
    gr = s.get("grain", {})
    pore, net = torch.zeros_like(x), torch.zeros_like(x)
    sz = gr.get("size", .00105)
    for i in range(0, len(T), 1_500_000):
        Q = T[i:i + 1_500_000]
        d1, d2, who = cells(Q, sz if np.isscalar(sz) else tuple(sz), 3)
        e1, e2, _ = cells(Q, [.0024] * 3 if np.isscalar(sz) else [2.3 * a for a in sz], 5)
        pore[i:i + 1_500_000] = -bell(d1, .24) * (.35 + .65 * who)
        net[i:i + 1_500_000] = -bell(d2 - d1, .12) * .55 - bell(e2 - e1, .08) * .6
    oily = bell(x, .020) * smooth(-.055, -.035, z) * (y < .03) + s.get("brow_oil", 1) * bell(x, .035) * bell(z - .045, .03) * (y < .03) + .5 * s.get("brow_oil", 1) * bell(x - .035, .018) * bell(z + .028, .018)
    calm = (1 - g["smooth"]) * (1 - .6 * lipsish)
    close = (pore * gr.get("pores", 1) * (.55 + .9 * oily) + net * gr.get("net", 1)) * (1 + .35 * noise(T, .03, 9)).clamp(.4, 1.6)
    lips = torch.sin(X / .0011 + noise(T, .004, 15) * 2.2) * lipsish                     # the small upright folds of lips
    h = g["h"] + g["fine"] + hp * (1 - g["smooth"]) + close * .000045 * gr.get("deep", 1) * calm + lips * .00006
    # ---- color, in linear light
    col = lambda n, d: torch.tensor(s.get(n, d), device=D)
    c = col("base", (.5, .3, .2))[None] * torch.exp(L * s.get("contrast", .8))[:, None]
    mott = noise(T, .022, 101) * .5 + noise(T, .0085, 102) * .35 + noise(T, .0034, 103) * .25
    c = c * (1 + s.get("mottle", .10) * mott)[:, None]
    c = c * (1 + (close * .10 * calm)[:, None])
    flush = (red.clamp(0, 1) * 1.1 + g["blood"] + s.get("flush", .16) * (noise(T, .035, 104) * .5 + .5) * (bell(x - .038, .02) * bell(z + .030, .022) + bell(x, .014) * bell(z + .034, .016)) * 2)
    knuck = (1 - head) * smooth(.1, .8, L.neg())
    c = c * torch.exp((flush + .4 * knuck).clamp(0, 1.25)[:, None] * torch.log(col("blood", (.9, .5, .45)))[None])
    up = smooth(-.2, .9, v["Ns"][:, 2])
    c = c * (1 - s.get("sun", .10) * up)[:, None]
    under = smooth(.3, -.8, v["Ns"][:, 2]) * head
    c = c * (1 + .12 * under)[:, None]
    for name, amount, d in (("vein", .55, (.2, .15, .35)), ("pale", .65, (.7, .55, .45))):
        a = (g[name].clamp(0, 1) * amount)[:, None]
        c = c * (1 - a) + col(name, d)[None] * a
    if "horn" in s:
        a = g["horn"].clamp(0, 1)[:, None] * .78
        c = c * (1 - a) + col("horn", 0)[None] * (1 + .22 * mott + .10 * noise(T, (.02, .02, .002), 105))[:, None] * (1 + .9 * (g["pale"].clamp(0, 1))[:, None]) * a
    spots = s.get("spots", 0)
    if spots:
        d1, _, who = cells(T, .0105, 111)
        c = c * (1 - spots * smooth(.34 * who + .08, .16 * who, d1 + .05 * noise(T, .002, 112)) * (who > .55) * smooth(0, .5, up))[:, None]
    c = c * (1 - .80 * g["soot"].clamp(0, 1))[:, None]
    c = c * torch.exp(-g["dark"].clamp(0, 1)[:, None] * (1.35 * (1 - torch.tensor(s.get("darkhue", (0, .05, .1)), device=D)))[None])
    a = g["nail"].clamp(0, 1)[:, None] * .85
    c = c * (1 - a) + col("nail", (.42, .27, .21))[None] * (1 + .55 * g["pale"].clamp(0, 1))[:, None] * a
    shine = noise(T, .006, 121)
    nac = torch.stack([.62 + .10 * torch.sin(shine * 3), .66 + .08 * torch.sin(shine * 3 + 2), .58 + .12 * torch.sin(shine * 3 + 4)], 1)
    c = c + (nac * .85 - c) * g["nacre"].clamp(0, 1)[:, None]
    lid = v["lid"][:, 0]
    c = c * (1 - .75 * lid[:, None]) + col("wetskin", (.45, .12, .10))[None] * .75 * lid[:, None]
    inside = head * smooth(.16, .05, v["ao"][:, 0]) * smooth(-.030, -.020, y) * smooth(.040, .032, x) * smooth(-.045, -.052, z) * smooth(-.096, -.088, z)
    c = c * (1 - inside[:, None]) + col("mouth", (.18, .03, .03))[None] * inside[:, None]
    assert torch.isfinite(h).all(), 'h'
    assert torch.isfinite(c).all(), 'color'
    # ---- openness, roughness
    ao = v["ao"][:, 0].clamp(0, 1)
    him = flat_image(h[:, None])
    him = grown(him, cover, 6)
    cav = pick((him[..., 0][None, None] - paint.blur(him[..., 0][None, None], 9 * k))[0, 0][..., None])[:, 0]
    occ = (ao * 1.15).clamp(0, 1) * (1 + cav.clamp(-.0005, 0) * 900).clamp(.35, 1)
    c = c * (.55 + .45 * occ)[:, None] ** torch.tensor([.55, .85, .9], device=D)        # light that has passed through skin is warmer in the creases
    r = s.get("rough", .50) + .05 * noise(T, .016, 131) - .05 * close - s.get("oil", .08) * oily * calm + .10 * (1 - head) + cav.clamp(-.0002, .0002) * -250
    r = r + (.66 - r) * g["horn"].clamp(0, 1) * .8
    for m, to in ((lipsish, .40), (g["nacre"].clamp(0, 1), .20), (g["nail"].clamp(0, 1), .30), (g["wet"].clamp(0, 1), .30), (inside, .16), (lid.clamp(0, 1), .13)):
        r = r + (to - r) * m
    # ---- relief: the real surface seen from the mesh's own smooth one
    gx = pick((torch.roll(him, -1, 1) - torch.roll(him, 1, 1)) / 2)[:, 0]
    gy = pick((torch.roll(him, -1, 0) - torch.roll(him, 1, 0)) / 2)[:, 0]
    size_ = p.scale * p.spec.get("head", 1)
    gx, gy = gx * size_, gy * size_
    a, b2, d = (v["dx"] ** 2).sum(1), (v["dx"] * v["dy"]).sum(1), (v["dy"] ** 2).sum(1)
    det = (a * d - b2 * b2).clamp(min=1e-16)
    grad = v["dx"] * ((d * gx - b2 * gy) / det)[:, None] + v["dy"] * ((a * gy - b2 * gx) / det)[:, None]
    steep = grad.norm(dim=1, keepdim=True)
    grad = grad * (2.2 / steep.clamp(min=2.2))
    n = F.normalize(F.normalize(v["Ns"], dim=1) - grad, dim=1)
    Nl = F.normalize(v["Nl"], dim=1)
    t_ = F.normalize(v["tx"] - Nl * (v["tx"] * Nl).sum(1, keepdim=True), dim=1)
    bt = torch.linalg.cross(Nl, t_)
    bt = bt * torch.where((bt * v["dy"]).sum(1, keepdim=True) > 0, -1., 1.)
    nt = torch.stack([(n * t_).sum(1), (n * bt).sum(1), (n * Nl).sum(1).clamp(min=.12)], 1)
    nt = F.normalize(nt, dim=1)
    wide = F.max_pool2d(cover.float()[None, None], 17, 1, 8)[0, 0][..., None] > 0
    image = lambda a, fill: torch.where(wide, grown(flat_image(a), cover, 8), torch.tensor(fill, device=D)).permute(2, 0, 1)[None]
    paint.save(srgb(image(c.clamp(0, 1), [float(q) for q in s["base"]])), os.path.join(out, "skin_color.jpg"))
    paint.save(image(nt * .5 + .5, [.5, .5, 1.]), os.path.join(out, "skin_normal.jpg"))
    orm = image(torch.stack([occ, r.clamp(.06, 1), torch.zeros_like(r)], 1), [1., .5, 0.])
    paint.save(F.interpolate(orm, (size // 2, size // 2), mode="area"), os.path.join(out, "skin_orm.jpg"))


# ---------------------------------------------------------------- eyes

def eye_picture(e, out, size=1024):
    """An eye seen from the front, out to 110 degrees: fibers, a dark rim, and a white that isn't white."""
    yy, xx = torch.meshgrid(torch.linspace(1, -1, size, device=D), torch.linspace(-1, 1, size, device=D), indexing="ij")
    r, a = torch.hypot(xx, yy) * 110, torch.atan2(yy, xx)
    P = torch.stack([xx, yy, torch.zeros_like(xx)], -1).reshape(-1, 3)
    n = lambda size_, seed: noise(P, size_, seed).view(size, size)
    R, pu = e["iris"], e["pupil"]
    w = e.get("pupil_wide", 1.0)                                             # wider than high: for horizontal pupils
    rp = torch.hypot(xx / w, yy) * 110
    if e.get("crescent"):                                                    # a broad crescent that hangs under an awning of iris
        up = pu / 110
        rp = pu * torch.maximum(torch.hypot(xx / 1.55, yy + .10 * up) / up, 1.95 - torch.hypot(xx / 1.25, yy - .62 * up) / up)
    t = ((r - pu) / (R - pu)).clamp(0, 1)
    ring = lambda k, seed: noise(torch.stack([torch.cos(a) * k, torch.sin(a) * k, t * .8 + seed], -1).reshape(-1, 3), 1.0, seed).view(size, size)
    fib = ring(26, 1) * .5 + ring(60, 2) * .5 + ring(9, 3) * .35
    inner, outer, edge = (torch.tensor(e[q], device=D) for q in ("inner", "outer", "edge"))
    mix = smooth(.10, .55, t + .10 * ring(12, 5))[..., None]
    c = inner * (1 - mix) + outer * mix
    c = c * (1 + .42 * fib)[..., None].clamp(.25, 2.2)
    c = c * (1 - .35 * bell(t - .30, .05))[..., None]                       # the collar where the fibers turn over
    c = c * (1 + .35 * smooth(.3, -.8, yy / (R / 110)))[..., None]           # light gathers low in an iris, and the lid shades its top
    c = c + (edge - c) * (smooth(.70, .97, t) * .85)[..., None]
    hole = smooth(pu * .93, pu * 1.10, rp + .25 * ring(20, 6))[..., None]
    c = c * hole + torch.tensor(e.get("deep", (0., 0., 0.)), device=D) * (1 - hole) * (1 - .6 * smooth(0, pu, rp))[..., None]              # deep: what a mirror behind the pupil gives back
    c = c * (1 - .45 * bell(t - 1.0, .10) - .28 * smooth(.25, .95, yy / (R / 110)))[..., None]       # the shadow of its own rim, and of the lid
    white = torch.tensor(e["white"], device=D) * (1 - .22 * smooth(R, 75, r))[..., None]
    V = P.view(size, size, 3) + torch.stack([n(.10, 11), n(.10, 12), torch.zeros_like(xx)], -1) * .030
    line = bell(noise(V.reshape(-1, 3), .115, 13).view(size, size).abs(), .030) + .6 * bell(noise(V.reshape(-1, 3), .05, 14).view(size, size).abs(), .035)
    line = line * smooth(R * 1.05, 62, r) * (.35 + .65 * smooth(.2, .9, torch.cos(a).abs())) * e.get("veined", .6)
    white = white * torch.exp(line[..., None] * torch.log(torch.tensor(e["vein"], device=D))) * (1 + .05 * n(.2, 15))[..., None]
    white = white * ((1 - .42 * smooth(.02, .24, yy)) * (1 - .40 * smooth(R * 1.05, 64, r)) * (1 - .15 * smooth(-.10, -.26, yy)))[..., None]         # the lids keep the light off most of it
    c = c * 1.25                                                             # the cornea over it takes some light
    b = smooth(R * .955, R * 1.055, r)[..., None]
    c = c * (1 - b) + white * b
    paint.save(srgb(c.clamp(0, 1)).permute(2, 0, 1)[None], os.path.join(out, "eye.jpg"))


def eyeball(c, r, iris):
    """Two nested skins. The eye itself: a white ball whose iris lies flat and sunken behind the rim, as a shallow bowl. And the clear cornea over it, which carries the
    highlight. Both face -Y; the picture is seen from the front. Returns both as (points, normals, faces, UVs)."""
    m = 48
    ang = np.linspace(0, 2 * np.pi, m, endpoint=False)
    R0 = math.radians(iris)

    def turn(rows):
        V = [[0, -rows[0][1], 0]] + [[a * math.cos(g), -d, a * math.sin(g)] for a, d, _ in rows[1:] for g in ang]
        uv = [[.5, .5]] + [[.5 + .5 * t / 110 * math.cos(g), .5 + .5 * t / 110 * math.sin(g)] for _, _, t in rows[1:] for g in ang]
        F_ = [[0, 1 + i, 1 + (i + 1) % m, 1 + (i + 1) % m] for i in range(m)]
        F_ += [[1 + k * m + i, 1 + (k + 1) * m + i, 1 + (k + 1) * m + (i + 1) % m, 1 + k * m + (i + 1) % m] for k in range(len(rows) - 2) for i in range(m)]
        V, F_, uv = np.array(V, float), np.array(F_), np.array(uv)
        n = np.cross(V[F_[:, 1]] - V[F_[:, 0]], V[F_[:, 2]] - V[F_[:, 0]])
        if (n * (V[F_[:, 0]] + [0, -.2, 0])).sum() < 0:
            F_ = F_[:, ::-1]
        N = normals_of(V, F_)
        return c + V * r, N, F_, uv[F_]
    edge, depth = math.sin(R0), math.cos(R0)
    bowl = [(edge * q, depth - .055 * (1 - q * q) ** .8 - .030 * (q < .999), iris * q) for q in np.linspace(0, 1, 9)[:-1]]
    white = [(math.sin(t), math.cos(t), math.degrees(t)) for t in np.radians(np.r_[iris, iris * 1.05, np.linspace(iris * 1.15, 110, 13)])]
    swell = lambda t: 1 + .0035 + .060 * np.clip(1 - (t / (R0 * 1.16)) ** 2, 0, 1) ** 1.15
    clear = [(math.sin(t) * swell(t), math.cos(t) * swell(t), math.degrees(t)) for t in np.r_[np.linspace(0, R0 * 1.18, 12), np.linspace(R0 * 1.3, math.radians(88), 7)]]
    return turn(bowl + white), turn(clear)


def tear_line(hq, c, r):
    """The wet edge: a thread of tears that lies along the lower lid against the eye."""
    d = np.linalg.norm(hq.P - c, axis=1) - r
    low = hq.P[(d < .0016) & (hq.P[:, 1] < c[1] - r * .25) & (hq.P[:, 2] < c[2] + .0005)]
    x = np.linspace(low[:, 0].min() + .0035, low[:, 0].max() - .0035, 26)
    top = np.array([low[np.abs(low[:, 0] - a) < .0011][:, 2].max(initial=-9) for a in x])
    ok = top > -8
    top = np.polyval(np.polyfit(x[ok] - c[0], top[ok], 5), x - c[0])
    size = .00060 * np.sin(np.linspace(.12, np.pi - .12, len(x))) ** .5
    rows = []
    for a in np.linspace(-.5, np.pi * .75, 6):
        z = top + size * np.sin(a) * .9
        y = c[1] - np.sqrt(np.maximum((r + .0001 + size * (.35 + .65 * max(0, math.cos(a)))) ** 2 - (x - c[0]) ** 2 - (z - c[2]) ** 2, 1e-9))
        rows.append(np.stack([x, y, z], 1))
    V = np.concatenate(rows)
    n = len(x)
    F_ = np.array([[k * n + i, k * n + i + 1, (k + 1) * n + i + 1, (k + 1) * n + i] for k in range(len(rows) - 1) for i in range(n - 1)])
    if (normals_of(V, F_)[:, 1]).mean() > 0:
        F_ = F_[:, ::-1]
    return V, normals_of(V, F_), F_, np.zeros((len(F_), 4, 2)), cKDTree(hq.P).query(V)[1]


def inner_lid(c, r, side, lid=.15, over=.80):
    """The clear second lid: a thin skin on the eyeball that shows as a bright crescent in the inner corner, and sweeps over the eye when it blinks. Returns points, normals, faces, UVs and how each point moves in a blink."""
    n, m = 13, 15
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, m), indexing="ij")

    def at(reach, lift):
        edge = -62 + 128 * reach - 16 * reach ** .3 * (1 - b ** 2)           # its free edge is hollow
        yaw, pitch = np.radians(-74 + (edge + 74) * a), np.radians(46 * b)
        d = np.stack([side * np.sin(yaw) * np.cos(pitch), -np.cos(yaw) * np.cos(pitch), np.sin(pitch)], -1)
        return (c + d * (r + lift * (1 - .7 * a ** 8))[..., None]).reshape(-1, 3)
    V, W_ = at(lid, .00028 * np.ones_like(a)), at(over, .00095 * np.ones_like(a))
    g = np.arange(n * m).reshape(n, m)
    F_ = np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], -1).reshape(-1, 4)
    N = unit(V - c)
    if (normals_of(V, F_) * N).sum() < 0:
        F_ = F_[:, ::-1]
    return V, N, F_, np.zeros((len(F_), 4, 2)), W_ - V


def turned(V, c, yaw, pitch):
    a, b = math.radians(yaw), math.radians(pitch)
    Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return (V - c) @ (Rz @ Rx).T + c - V


# ---------------------------------------------------------------- a plain undersuit, until the clothes of tailor.py fit every people

def normals_of(V, F_):
    F_ = np.asarray(F_)
    n = np.cross(V[F_[:, 2]] - V[F_[:, 0]], V[F_[:, 3]] - V[F_[:, 1]])
    N = np.zeros_like(V)
    for i in range(4):
        np.add.at(N, F_[:, i], n)
    return unit(N)


class Section:
    """The outline of a limb or neck where a plane cuts it: how far out the skin is, by angle."""

    def __init__(self, P, c, axis, half=.006, reach=.14, order=5, mean=False):
        self.c, self.k = np.asarray(c, float), unit(np.asarray(axis, float))
        self.a = unit(np.cross([0, 1.0, 0] if abs(self.k[1]) < .8 else [1.0, 0, 0], self.k))
        self.b = np.cross(self.k, self.a)
        q = P - self.c
        q = q[(np.abs(q @ self.k) < half) & (np.linalg.norm(q, axis=1) < reach)]
        g, r = np.arctan2(q @ self.b, q @ self.a), np.hypot(q @ self.a, q @ self.b)
        near = lambda t: r[np.abs((g - t + np.pi) % (2 * np.pi) - np.pi) < (.14 if mean else .22)]
        out = np.array([near(t).mean() if mean and len(near(t)) else near(t).max(initial=0) for t in np.linspace(-np.pi, np.pi, 48, endpoint=False)])
        t = np.linspace(-np.pi, np.pi, 48, endpoint=False)
        ok = out > 0
        self.order = order
        self.fit = np.linalg.lstsq(self.waves(t[ok]), out[ok], rcond=None)[0]

    def waves(self, t):
        return np.stack([np.ones_like(t)] + [f(k * t) for k in range(1, self.order + 1) for f in (np.cos, np.sin)], 1)

    def at(self, t, lift, along=0.0):
        r = self.waves(t) @ self.fit + lift
        return self.c + self.a * (np.cos(t) * r)[:, None] + self.b * (np.sin(t) * r)[:, None] + self.k * along


def band(sections, rows, m=72, scale=12):
    """A closed strip around a limb. rows: (section, lift, along). Returns points, faces, UVs."""
    t = np.linspace(-np.pi, np.pi, m, endpoint=False)
    V = np.concatenate([sections[i].at(t, lift, al) for i, lift, al in rows])
    F_ = np.array([(k * m + i, k * m + (i + 1) % m, (k + 1) * m + (i + 1) % m, (k + 1) * m + i) for k in range(len(rows) - 1) for i in range(m)])
    run = np.r_[0, np.cumsum([np.linalg.norm(V[(k + 1) * m] - V[k * m]) for k in range(len(rows) - 1)])] * scale
    around = 2 * np.pi * np.linalg.norm(V[0] - sections[0].c) * scale
    around = max(1, round(around))
    uv = np.array([[(i / m * around, run[k]), ((i + 1) / m * around, run[k]), ((i + 1) / m * around, run[k + 1]), (i / m * around, run[k + 1])] for k in range(len(rows) - 1) for i in range(m)])
    return V, F_, uv


def knit_pictures(out, color, size=1024):
    """A dense technical jersey, 8 cm of it, that repeats. Nothing in it is regular, so that no distance makes it shimmer."""
    g = torch.Generator(device=D).manual_seed(5)
    fx, fy = torch.fft.fftfreq(size, device=D)[None] * 6.28, torch.fft.fftfreq(size, device=D)[:, None] * 6.28
    wrap = lambda a, b: (lambda f: f / f.std())(torch.fft.ifft2(torch.fft.fft2(torch.randn(size, size, device=D, generator=g)) * torch.exp(-((fx * a) ** 2 + (fy * b) ** 2) / 2)).real)
    k = size / 1024
    knit, fuzz, cloud = wrap(2.2 * k, 7 * k), wrap(1.2 * k, 1.2 * k), wrap(26 * k, 26 * k)
    h = knit * .5 + fuzz * .25
    paint.save(paint.normal_of(h[None, None], .22) * .5 + .5, os.path.join(out, "suit_normal.jpg"))
    c = torch.tensor(color, device=D)[:, None, None] * (.92 + .035 * knit + .03 * fuzz + .012 * cloud)
    paint.save(srgb(c.clamp(0, 1))[None], os.path.join(out, "suit_color.jpg"))
    paint.save(torch.stack([torch.ones_like(knit), .80 + .008 * cloud, torch.zeros_like(knit)])[None].clamp(0, 1), os.path.join(out, "suit_orm.jpg"))


def neckline(T):
    """How high a place is on the neck, for a cut that runs around it: lower toward the front, and falling fast where the neck becomes shoulder."""
    out = np.maximum(0, np.hypot(T[:, 0], (T[:, 1] - .072) * .9) - .056) * smooth(-.110, -.128, T[:, 2])
    return T[:, 2] + .25 * (T[:, 1] - .05) - 1.3 * out


def loop(P, faces, level, at, c, m=72):
    """The closed line on a surface where `level` has one value: m points around c, evenly by angle."""
    f = faces[(level[faces].min(1) < at) & (level[faces].max(1) >= at)]
    a, b = f.ravel(), np.roll(f, -1, 1).ravel()
    on = (level[a] < at) != (level[b] < at)
    a, b = a[on], b[on]
    q = P[a] + (P[b] - P[a]) * ((at - level[a]) / (level[b] - level[a]))[:, None]
    g = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    k = np.argsort(g)
    t = np.linspace(-np.pi, np.pi, m, endpoint=False)
    R = np.stack([np.interp(t, g[k], q[k, i], period=2 * np.pi) for i in range(3)], 1)
    for _ in range(3):
        R = (np.roll(R, 1, 0) + R * 2 + np.roll(R, -1, 0)) / 4
    return R


def torso_relief(T, N, k=1.0, lean=1.0):
    """What shows through close cloth: collarbones and the hollows over them, shoulder points, the three heads of the shoulder muscle, shoulder blades and the furrow of the spine. Meters along the skin."""
    x, y, z = np.abs(T[:, 0]), T[:, 1], T[:, 2]
    bump = lambda a, w: np.exp(-(a / w) ** 2)

    def line(pts, a, b):
        d, t = np.full(len(a), 9.), np.zeros(len(a))
        for i, (p, q) in enumerate(zip(pts[:-1], pts[1:])):
            p, q = np.array(p), np.array(q)
            u = np.clip(((a - p[0]) * (q - p)[0] + (b - p[1]) * (q - p)[1]) / ((q - p) @ (q - p)), 0, 1)
            e = np.hypot(a - p[0] - u * (q - p)[0], b - p[1] - u * (q - p)[1])
            t = np.where(e < d, (i + u) / (len(pts) - 1), t)
            d = np.minimum(d, e)
        return d, t
    front, back = smooth(.02, -.35, N[:, 1]), smooth(-.05, .4, N[:, 1])
    out = smooth(.05, .6, np.abs(N[:, 0]))
    h = np.zeros(len(T))
    d, t = line([(.014, -.196), (.045, -.190), (.085, -.181), (.120, -.179), (.158, -.184)], x, z)
    ends = smooth(0, .06, t) * smooth(1.0, .9, t)
    h += lean * front * ends * .0042 * bump(d, .0080)
    d, t = line([(.050, -.172), (.085, -.163), (.120, -.163)], x, z)
    h -= lean * front * .0052 * bump(d, .014)
    h -= front * .0035 * bump(np.hypot(x, z + .190), .010)                                      # the notch of the throat
    h += lean * .0030 * bump(np.linalg.norm(np.stack([x - .172, y - .098, z + .186], 1), axis=1), .018)
    d, t = line([(.126, -.192), (.150, -.225), (.168, -.275)], x, z)
    h -= k * front * .0036 * bump(d, .0125) * smooth(1, .7, t)                                  # between chest and shoulder muscle
    h += k * .0046 * bump(np.linalg.norm(np.stack([x - .205, (y - .09) * .8, z + .235], 1), axis=1), .046) * (.4 + .6 * out)
    h -= k * .0038 * out * bump(np.hypot((x - .262) * .9, z + .318), .020)                      # where the shoulder muscle ends in the arm
    h += k * .0030 * front * bump(np.hypot(x - .285, z + .345), .030)                           # the arm's front muscle
    h += k * .0028 * front * bump(np.hypot((x - .085) * .8, z + .265), .045)
    h -= front * .0025 * bump(x, .010) * smooth(-.20, -.23, z) * smooth(-.50, -.40, z)
    h -= k * back * .0050 * bump(x, .012) * smooth(-.17, -.21, z)
    h += lean * back * .0034 * bump(line([(.045, -.245), (.100, -.222), (.150, -.200)], x, z)[0], .010)
    h += back * .0028 * bump(line([(.050, -.25), (.058, -.31), (.085, -.345)], x, z)[0], .012)
    return h * (1 - .85 * smooth(.100, .074, np.hypot(x, y - .10)) * smooth(-.205, -.185, z))


def finer(b, on, region):
    """Cloth that is fine where the body has much to say (region: a test on template points) and coarse elsewhere, without cracks."""
    from types import SimpleNamespace
    q1, q = Piece(b, on, 1, b.uv[b.fuv[on]]), Piece(b, on, 2, b.uv[b.fuv[on]])
    f1 = q1.faces
    fine = region(q1.T[f1].mean(1))
    key = lambda a, c: np.minimum(a, c).astype(np.int64) * 10 ** 7 + np.maximum(a, c)
    nxt = np.roll(f1, -1, 1)
    border = np.isin(key(f1, nxt), key(f1[~fine], nxt[~fine]).ravel()) & fine[:, None]
    i, c = np.nonzero(border)
    mid, a, z = q.faces[4 * i + c, 1], f1[i, c], nxt[i, c]
    out = SimpleNamespace(S=q.S, T=q.T, faces=np.concatenate([q.faces[np.repeat(fine, 4)], f1[~fine]]), whole=q)

    def seal(A):
        A = np.array(A)
        A[mid] = (A[a] + A[z]) / 2
        return A
    out.seal, out.normals = seal, q.normals
    return out


def cuff(T):
    """How far a place is past the line where a sleeve ends, in meters along the forearm. Elsewhere on the body: -1."""
    Q = T * np.where(T[:, :1] < 0, [-1, 1, 1], [1, 1, 1])
    wrist, mid = HAND["wrist"].cpu().numpy(), HAND["fingers"][2][1][0].cpu().numpy()
    a = (Q - wrist) @ unit(mid - wrist)
    return np.where(Q[:, 0] > .33, a - .007, -1)


def lengthened(q, J, more=(.008, .020, .032)):
    """The hands with a stretch of forearm added to their open ends, which stays inside the sleeve however the wrist bends. Returns points, normals, faces, UVs, weights."""
    e = np.stack([q.faces, np.roll(q.faces, -1, 1)], -1).reshape(-1, 2)
    at = np.stack(np.meshgrid(np.arange(len(q.faces)), np.arange(4), indexing="ij"), -1).reshape(-1, 2)
    _, first, many = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True)
    first = first[many == 1]
    far = np.abs(q.T[e[first, 0], 0])
    first = first[far < far.min() + .03]         # only the ends at the arm
    e, at = e[first], at[first]
    rim, k = np.unique(e, return_inverse=True)
    k = k.reshape(-1, 2)
    back = np.stack([unit(J["forearm_" + s] - J["hand_" + s]) for s in "LR"])[(q.P[rim, 0] * J["hand_L"][0] < 0).astype(int)]
    wrist = np.stack([J["hand_" + s] for s in "LR"])[(q.P[rim, 0] * J["hand_L"][0] < 0).astype(int)]
    V, N_, W, F_, U = [q.P], [q.N], [q.W], [q.faces], [q.uv]
    u0, u1, last, n = q.uv[at[:, 0], at[:, 1]], q.uv[at[:, 0], (at[:, 1] + 1) % 4], rim, len(q.P)
    for far in more:
        out = q.P[rim] - wrist                   # thinner and thinner, so that it never shows through the cloth
        out = out - back * (out * back).sum(1, keepdims=True)
        V.append(q.P[rim] + back * far - out * (.05 + 9 * far)), N_.append(q.N[rim]), W.append(q.W[rim])
        new = n + np.arange(len(rim))
        F_.append(np.stack([last[k[:, 1]], last[k[:, 0]], new[k[:, 0]], new[k[:, 1]]], 1)), U.append(np.stack([u1, u0, u0, u1], 1))
        last, n = new, n + len(rim)
    return np.concatenate(V), np.concatenate(N_), np.concatenate(F_), np.concatenate(U), np.concatenate(W)


def lay(T, P, N, line, wide, high, m=40):
    """A flat strip of cloth on the chest along a line (x, z on the template). Returns points, faces, UVs."""
    on = np.flatnonzero((T[:, 1] < .06) & (T[:, 2] > -.76) & (np.abs(T[:, 0]) < .20))
    tree = cKDTree(T[on][:, [0, 2]])
    line = np.array(line, float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    c = np.stack([np.interp(np.linspace(0, run[-1], m), run, line[:, i]) for i in (0, 1)], -1)
    for _ in range(6):
        c[1:-1] = (c[:-2] + c[1:-1] * 2 + c[2:]) / 4
    t = unit(np.gradient(c, axis=0))
    V = []
    for off, h in ((-.5, -.0010), (-.5, high), (-.17, high * 1.05), (.17, high * 1.05), (.5, high), (.5, -.0010)):
        d, i = tree.query(c + np.stack([-t[:, 1], t[:, 0]], -1) * off * wide, 10)
        w = np.exp(-(d / .006) ** 2) + 1e-9
        w = (w / w.sum(1, keepdims=True))[..., None]
        V.append((P[on[i]] * w).sum(1) + unit((N[on[i]] * w).sum(1)) * h)
    V = np.concatenate(V)
    F_ = np.array([(k * m + i, k * m + i + 1, (k + 1) * m + i + 1, (k + 1) * m + i) for k in range(5) for i in range(m - 1)])
    uv = np.array([[(k * .06, i * .1), (k * .06, i * .1 + .1), (k * .06 + .06, i * .1 + .1), (k * .06 + .06, i * .1)] for k in range(5) for i in range(m - 1)])
    return V, F_, uv


def undersuit(p, skin_points, hand_points):
    """Close-fitting cloth on the body, a stand collar and boots. Yields (points, faces, UVs, weights, which material)."""
    b, W = p.base, p.W
    on = b.part == "helper-tights"
    q = finer(b, on, lambda t: (t[:, 2] > -.33) & (np.abs(t[:, 0]) < .28))
    P, w = q.S @ p.v, np.asarray(q.S @ W)
    N = q.normals(P)
    lean = p.spec.get("lean", 1.0)
    past = cuff(q.T)
    P = P + N * ((.0022 + torso_relief(q.T, q.normals(q.T), p.spec.get("brawn", 1.0), lean) * p.scale) * (1 - .55 * smooth(-.07, -.01, past)))[:, None]
    arm = np.unique(b.faces[(b.part == "body") & (np.abs(b.T[b.faces][:, :, 0]) > .30).all(1)])       # toward the wrist the sleeve narrows until it lies on the skin
    d, i = cKDTree(p.v[arm]).query(P, 5)
    k = (np.exp(-(d / .008) ** 2) + 1e-12)[..., None]
    n_ = unit((normals_of(p.v, b.faces[b.part == "body"])[arm[i]] * k).sum(1))
    off = ((P - (p.v[arm[i]] * k).sum(1) / k.sum(1)) * n_).sum(1) - .0016
    P = P0 = q.seal(P - n_ * (off * smooth(-.11, -.03, past) * (past > -.9))[:, None])
    bones = p.bones
    J = p.J
    col = p.spec.get("collar", -.150)                                        # where the collar stands, on the template
    Zt = neckline(q.T)
    foot = w[:, [i for i, n in enumerate(bones) if n.startswith(("foot", "toes"))]].sum(1)
    near_neck = np.abs(q.T[:, 0]) < .13
    past = np.where(near_neck, Zt - (col - .0105), past)
    far = past > 0                               # a clean edge at neck and wrist: points just past the cut slide back along their edges onto it
    i, j = q.faces.ravel(), np.roll(q.faces, -1, 1).ravel()
    i, j = np.r_[i, j], np.r_[j, i]
    on_cut = far[i] & ~far[j] & (past[j] > -.9)
    i, j = i[on_cut], j[on_cut]
    k = (past[i] / (past[i] - past[j]))[:, None]
    total, many_ = np.zeros_like(P), np.zeros(len(P))
    np.add.at(total, i, P[i] + (P[j] - P[i]) * k), np.add.at(many_, i, 1)
    P = np.where(many_[:, None] > 0, total / np.maximum(many_, 1)[:, None], P)
    keep = ~((far & (many_ == 0))[q.faces].any(1) | (foot[q.faces] > .6).any(1))
    main = np.argmax(w, 1)
    group = lambda n: n.replace("shoulder", "upper_arm").replace("chest", "hips").replace("spine", "hips").replace("neck", "hips").replace("toes", "foot")
    names = np.array([group(n) for n in bones])[main]
    uv = np.zeros((len(q.faces), 4, 2))
    for i, f in enumerate(q.faces):              # wound around each limb, with its seam at the back
        n = names[f[0]]
        if n == "hips":
            c, ax = np.array([0, J["spine"][1] - .02, 0]), np.array([0, 0, 1.0])
        else:
            tip = {"upper_arm": "forearm", "forearm": "hand", "thigh": "shin", "shin": "foot"}.get(n[:-2])
            a_, b_ = (J[n], J[tip + n[-2:]]) if tip else (J["shin" + n[-2:]], J["foot" + n[-2:]])
            c, ax = a_, unit(b_ - a_)
        side = unit(np.cross(ax, [0, 1.0, 0]))
        fr = np.cross(side, ax)
        d = P[f] - c
        ang = np.arctan2(d @ side, d @ fr)
        ang = ang[0] + (ang - ang[0] + np.pi) % (2 * np.pi) - np.pi
        rad = {"hips": .14, "thigh": .085, "shin": .055}.get(n if n == "hips" else n[:-2], .045) * p.scale
        uv[i] = np.stack([ang * rad * 12, d @ ax * 12], 1)
    yield P, q.faces[keep], uv[keep], w, "suit"
    near, near_skin = (lambda V, t=cKDTree(Q), a=a: a[t.query(V, 6)[1]].mean(1) for Q, a in ((P, w), (skin_points, p.skin_w)))
    # the collar stands on the neck's own outline and runs out into the cloth
    neck_level, mine = neckline(p.skin_T), np.abs(p.skin_T[:, 0]) < .1
    ring = skin_points[(np.abs(neck_level - col) < .004) & mine]
    c, u = (ring.max(0) + ring.min(0)) / 2, p.scale
    torso = np.abs(q.T[:, 0]) < .14
    hi = p.spec.get("collar_high", .020)
    sf = p.skin_faces[(np.abs(p.skin_T[p.skin_faces][:, :, 0]) < .1).all(1)]
    tf = q.faces[torso[q.faces].all(1)]
    under_ = loop(P0, tf, Zt, col - .014, c)
    rows = [(under_, .0002, 0), (under_, .0036, 0), (loop(P0, tf, Zt, col - .010, c), .0052, .0006), (loop(skin_points, sf, neck_level, col - .001, c), .0064, 0)]
    edge = loop(skin_points, sf, neck_level, col + hi * .8, c)
    if p.spec.get("collar_top"):                 # a tall collar ends on a level line around the neck
        edge = loop(skin_points, sf, p.skin_T[:, 2] - .10 * (p.skin_T[:, 1] - .05), p.spec["collar_top"], c)
    rows += [(edge, .0046, -.002), (edge, .0040, 0), (edge, .0024, .0001), (edge, .0014, -.0015), (loop(skin_points, sf, neck_level, col, c), .0004, 0)]
    L = np.stack([L + unit((L - c) * [1, 1, 0]) * lift + [0, 0, up] for L, lift, up in rows])          # (row, angle, 3)
    n, m = len(L), L.shape[1]
    wrap = p.spec.get("wrap")
    if wrap:                                     # one end of the collar lies over the other, to one side of the throat, and a hem runs on from there over the chest
        over, end, M_ = .75, -np.pi / 2 - wrap, 104
        a = np.linspace(end - 2 * np.pi - over, end, M_)
        L = np.stack([[np.interp(a, np.linspace(-np.pi, np.pi, m, endpoint=False), L[k, :, i], period=2 * np.pi) for i in range(3)] for k in range(n)]).transpose(0, 2, 1)
        out_ = .0040 * smooth(end - over - .5, end - over + .1, a)[:, None] * np.linspace(1, .8, n)[:, None, None]
        L = L + unit((L - c) * [1, 1, 0]) * out_
        L[3:7, :, 2] -= (.35 * (L[3:7, :, 2] - L[2, :, 2]) * smooth(end - .10, end, a) ** 2)             # a rounded corner
        m, turn = M_, M_ - 1
    else:
        turn = m
    V = L.reshape(-1, 3)
    F_ = [(k * m + i, k * m + (i + 1) % m, (k + 1) * m + (i + 1) % m, (k + 1) * m + i) for k in range(n - 1) for i in range(turn)]
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=2).mean(1))] * 12
    uv = [[(i / 12, far[k]), ((i + 1) / 12, far[k]), ((i + 1) / 12, far[k + 1]), (i / 12, far[k + 1])] for k in range(n - 1) for i in range(turn)]
    if wrap:
        F_ += [(k * m + e, (k + 1) * m + e, (n - 2 - k) * m + e, (n - 1 - k) * m + e)[::o] for e, o in ((0, 1), (m - 1, -1)) for k in range(n // 2)]
        uv += [[(0, 0), (.1, 0), (.1, .1), (0, .1)]] * (2 * (n // 2))
    F_, uv = np.array(F_), np.array(uv)
    yield V, F_, uv, near_skin(V), "trim"
    if wrap:
        line = [(-.030 - .01 * (wrap - .5), -.1905), (-.050, -.225), (-.084, -.300), (-.104, -.400), (-.118, -.540), (-.126, -.690)]
        V, F_, uv = lay(q.T, P0, q.normals(P0), line, .017, .0021)
        yield V, F_, uv, near(V), "trim"
        mid = V.reshape(6, 40, 3)[2:4].mean(0)
        for k in range(int(p.spec.get("pins", 0))):      # a pin for each ten years of life
            o, go = mid[1 + 2 * k], unit(mid[2 + 2 * k] - mid[2 * k])
            up = unit((o - [0, J["chest"][1], o[2]]) * [1, 1, 0])
            x = unit(np.cross(go, up))
            ang = np.linspace(-np.pi, np.pi, 10, endpoint=False)
            ends = [(-.0062, 0), (-.0062, .8), (-.0052, 1), (.0052, 1), (.0062, .8), (.0062, 0)]
            V = np.concatenate([o + up * .0010 + x * s_ + (go * np.cos(ang)[:, None] * .0011 + up * np.sin(ang)[:, None] * .0013) * r_ for s_, r_ in ends])
            F_ = np.array([(a_ * 10 + i, a_ * 10 + (i + 1) % 10, (a_ + 1) * 10 + (i + 1) % 10, (a_ + 1) * 10 + i) for a_ in range(5) for i in range(10)])
            if (normals_of(V, F_)[20:30] * (V[20:30] - o)).sum() < 0:
                F_ = F_[:, ::-1]
            yield V, F_, np.zeros((len(F_), 4, 2)), near(V), "pin"
    for s in "LR":                               # a hem closes the sleeve on the wrist
        at_, mid_ = J["hand_" + s], J["middle_01_" + s]
        ax = unit(mid_ - at_)
        sec = [Section(P0, at_ + ax * d * u, ax, .006, .06 * u, 4, True) for d in (-.004, .0070)]
        V, F_, uv = band(sec, [(0, -.0012, -.001), (0, .0009, 0), (1, .0010, 0), (1, .0002, .0010), (1, -.0022, .0006)], 48)
        yield V, F_, uv, near(V), "suit"
    for s in "LR":                               # boot tops
        k, f = J["shin_" + s], J["foot_" + s]
        ax = unit(f - k)
        long = np.linalg.norm(f - k)
        secs, rows = [], []
        for i, t in enumerate(np.linspace(.42, 1.0, 9)):
            secs.append(Section(P, k + (f - k) * t, ax, .012, .11 * u, 3))
            rows.append((i, .0042 + .0025 * (i == 0), 0))
        V, F_, uv = band(secs, [(0, -.0030, -.006), (0, .0002, .002), (0, .0030, .0005)] + rows, 48)
        yield V, F_, uv, near(V), "boot"
    V, F_, uv = fitted(os.path.join(ASSETS, "clothes", "shoes03", "shoes03.mhclo"), p.v)
    yield V, F_, uv * 6, near(V), "boot"


# ---------------------------------------------------------------- hair, grown by hair.py

def hair_module():
    """hair.py asks Blender for the nearest place on the head. Outside Blender, a search tree over the fine skin gives the same answer."""
    import types

    class Tree:
        V = N = tree = None

        @classmethod
        def FromPolygons(cls, *_):
            return cls()

        def find_nearest(self, p):
            _, i = Tree.tree.query(p)
            n = Tree.N[i]
            return p - n * ((p - Tree.V[i]) @ n), n, i, 0
    if "mathutils" not in sys.modules:
        m, bv = types.ModuleType("mathutils"), types.ModuleType("mathutils.bvhtree")
        m.Vector, bv.BVHTree, m.bvhtree = (lambda v: np.array(v, float)), Tree, bv
        sys.modules["mathutils"], sys.modules["mathutils.bvhtree"] = m, bv
    import hair
    hair.BVHTree, hair.Cards = Tree, Locks
    return hair, Tree, cKDTree


# ---------------------------------------------------------------- everything together

def grouped(spec, age):
    """A people's row with an age mixed in: numbers in `add` are added, everything else replaces."""
    s = json.loads(json.dumps(spec))
    for src in (AGES[age], spec.get("ages", {}).get(age, {})):
        for key, val in src.items():
            if key == "then":
                val(s)
            elif key == "add":
                for where, d in val.items():
                    for n, a in d.items():
                        s.setdefault(where, {})[n] = s.get(where, {}).get(n, 0) + a
            elif isinstance(val, dict) and isinstance(s.get(key), dict):
                s[key].update(val)
            else:
                s[key] = val
    return s


def build(name, out, age="adult", fast=False, clothes=None, **change):
    import tempfile
    import time
    t0 = time.time()
    s = grouped(PEOPLE[name], age)
    s.update({k: float(v) for k, v in change.items()})
    p = Person(s)
    if hasattr(p, "stumps"):
        s["layers"].setdefault("frostbite", {})["at"] = [q.tolist() for q in p.stumps]
    b = p.base
    p.J, M = skeleton(p)
    tmp = tempfile.mkdtemp(prefix="species_")
    size = 2048 if fast else 4096
    # ---- which faces are skin that shows
    cen = b.uv[b.fuv].mean(1)
    u, v1 = cen[:, 0], 1 - cen[:, 1]
    body = b.part == "body"
    rect = lambda r: (u > r[0]) & (u < r[2]) & (v1 > r[1]) & (v1 < r[3])
    hrect, nrect = rect(paint.PLACES["head"][1]), rect(paint.PLACES["neck"][1])
    zt = neckline(b.T)[b.faces].mean(1)
    xt = np.abs(b.T[b.faces][:, :, 0]).mean(1)
    low = -.215 if clothes else s.get("collar", -.150) - .011
    head = body & (hrect | nrect) & (zt > low) & (xt < .12)
    grip = p.W[:, [i for i, n in enumerate(p.bones) if n.startswith("hand") or n.split("_")[0] in ("thumb", "index", "middle", "ring", "little")]].sum(1)
    hands = body & rect(paint.PLACES["hands"][1]) & (grip[b.faces].max(1) > .02)
    uv = b.uv[b.fuv]
    bare = s.get("bare_arms", 0)                                           # meters of forearm that rolled sleeves leave free
    arm = np.zeros(len(b.faces), bool)
    if bare:
        far, turn = along_arm(b.T)
        arm = body & ~hands & (far[b.faces].min(1) > -.02) & (far[b.faces].min(1) < bare + .05) & (np.abs(b.T[b.faces][:, :, 0]).min(1) > .28)
        g_ = turn[b.faces]
        g_ = np.where(g_ - g_[:, :1] > np.pi, g_ - 2 * np.pi, np.where(g_ - g_[:, :1] < -np.pi, g_ + 2 * np.pi, g_)) / (2 * np.pi) + .5
        right = b.T[b.faces][:, :, 0].mean(1) < 0
        arm_uv = np.stack([(2560 + g_ * 560 + 90 + 740 * right[:, None]) / 4096, 1 - (2230 + far[b.faces] * 4600) / 4096], -1)
    place = np.where(hrect[:, None, None], paint.move_uv("head", uv.reshape(-1, 2)).reshape(-1, 4, 2), paint.move_uv("neck", uv.reshape(-1, 2)).reshape(-1, 4, 2))
    hq, gq = Piece(b, head, 2, place[head]), Piece(b, hands | arm, 1, (np.where(arm[:, None, None], arm_uv, paint.move_uv("hands", uv.reshape(-1, 2)).reshape(-1, 4, 2)) if bare else paint.move_uv("hands", uv.reshape(-1, 2)).reshape(-1, 4, 2))[hands | arm])
    pieces = []
    for q in (hq, gq):
        q.Tn = q.normals(q.T)
        P0, N0, P = p.sculpt(q)
        tri = np.concatenate([q.faces[:, [0, 1, 2]], q.faces[:, [0, 2, 3]]])
        ao = sheltered(P, q.normals(P), tri)
        lid = np.zeros(len(P))
        if q is hq:
            for c, r in p.ball.values():
                d = np.linalg.norm(P - c, axis=1)
                lid = np.maximum(lid, smooth(.0026, .0009, d - r) * (P[:, 1] < c[1] + r * .2))
        q.P, q.N, q.W = P, q.normals(P), np.asarray(q.S @ p.W)
        pieces.append((q, P, P0, N0, q.uv, ao, lid))
    p.skin_T, p.skin_w, p.skin_faces = hq.T, hq.W, hq.faces
    wrist_points = gq.P
    gq.P = gq.P - gq.N * (.0016 * (smooth(bare - .012, bare, along_arm(gq.T)[0]) if bare else smooth(-.003, -.009, cuff(gq.T))))[:, None]         # under the sleeve the arm gives way
    skin_pictures(p, pieces, tmp, size)
    eye_picture(s["eyes"], tmp, 512 if fast else 1024)
    knit_pictures(tmp, s["suit"], 512 if fast else 1024)
    print(f"painted {time.time() - t0:.0f} s", flush=True)
    # ---- the file
    g = File()
    pic = lambda n: g.image(os.path.join(tmp, n))
    sub = dict(radius_m=s["skin"].get("scatter", (.0035, .0014, .0008)), color=s["skin"].get("under", (.8, .25, .15)))
    skin = g.material("Skin", pic("skin_color.jpg"), pic("skin_normal.jpg"), pic("skin_orm.jpg"), two=False, extras=dict(subsurface=sub))
    eye = g.material("Eyes", pic("eye.jpg"), rough=.16, two=False)
    from PIL import Image
    tint = np.array(s.get("teeth", (.80, .74, .64)))
    for src, n, tc in ((os.path.join(ASSETS, "teeth", "teeth_base", "teeth.png"), "teeth.jpg", tint), (os.path.join(ASSETS, "tongue", "tongue01", "tongue01_diffuse.png"), "tongue.jpg", np.array(s.get("tongue", (.75, .5, .5))))):
        im = np.asarray(Image.open(src).convert("RGB").resize((512, 512)), float) / 255
        Image.fromarray((im * tc ** (1 / 2.2) * 255).clip(0, 255).astype("uint8")).save(os.path.join(tmp, n), quality=86)
    teeth, tongue = g.material("Teeth", pic("teeth.jpg"), rough=.24, two=False), g.material("Tongue", pic("tongue.jpg"), rough=.35, two=False)
    hi = np.zeros(len(p.bones))
    hi[p.bones.index("head")] = 1
    full = lambda V: np.tile(hi, (len(V), 1))
    N0 = hq.N
    shapes = {n: np.asarray(hq.S @ d) for n, d in p.bent.items()}
    prims = [g.prim(hq.P, N0, hq.faces, hq.uv, skin, hq.W, shapes)]
    clear = g.material("Cornea", factor=(0, 0, 0, .16), rough=.03, two=False, mode="BLEND", extras=dict(cornea=dict(ior=1.376, keep_highlights=True)))
    for side, (c, r) in p.ball.items():
        for (V, N_, F_, uve), m_ in zip(eyeball(c, r, s["eyes"]["iris"]), (eye, clear)):
            prims.append(g.prim(V, N_, F_, uve, m_, full(V), {n: turned(V, c, *LOOK[n]) if n in LOOK else np.zeros_like(V) for n in SHAPES}))
        if s.get("inner_lid"):
            V, N_, F_, uve, sweep = inner_lid(c, r, side)
            film = g.material("InnerLid", factor=(*s["inner_lid"], .55), rough=.10, mode="BLEND")
            prims.append(g.prim(V, N_, F_, uve, film, full(V), {n: sweep * dict(blink=1, squint=.25).get(n, 0) for n in SHAPES}))
        V, N_, F_, uve, near = tear_line(hq, c, r)
        prims.append(g.prim(V, N_, F_, uve, clear, full(V), {n: d[near] for n, d in shapes.items()}))
    raw = p.v
    for path, mat in ((("teeth", "teeth_base"), teeth), (("tongue", "tongue01"), tongue)):
        f = os.path.join(ASSETS, *path, path[1] + ".mhclo")
        V, F_, uvt = fitted(f, raw)
        prims.append(g.prim(V, normals_of(V, F_), F_, uvt, mat, full(V), {n: fitted(f, raw + d)[0] - V for n, d in p.bent.items()}))
    if s.get("lashes"):
        paint.recolor(os.path.join(ASSETS, "eyelashes", s["lashes"], s["lashes"] + ".png"), s.get("lash_color", (.045, .028, .02)), os.path.join(tmp, "lashes.png"))
        f = os.path.join(ASSETS, "eyelashes", s["lashes"], s["lashes"] + ".mhclo")
        V, F_, uvt = fitted(f, raw)
        prims.append(g.prim(V, normals_of(V, F_), F_, uvt, g.material("Lashes", pic("lashes.png"), rough=.6, mode="BLEND"), full(V), {n: fitted(f, raw + d)[0] - V for n, d in p.bent.items()}))
    if s.get("brows"):
        V, N_, F_, w, moved = brow_hairs(hq, s["brows"], shapes, p.scale)
        prims.append(g.prim(V, N_, F_, np.zeros((len(F_), 4, 2)), g.material("Brows", factor=s["brows"]["color"], rough=.55), w, moved))
    if s.get("hair"):
        prims += hairdo(p, hq, g, tmp, s["hair"], shapes, full)
    if s.get("horns"):
        horn_pictures(tmp, s["horns"], s["skin"]["base"])
        V, F_, uvp, w, moved = horns(p, hq, s["horns"], shapes)
        prims.append(g.prim(V, normals_of(V, F_), F_, uvp, g.material("Horn", pic("horn_color.jpg"), pic("horn_normal.jpg"), pic("horn_orm.jpg")), w, moved))
    if s.get("fans"):
        fan_pictures(tmp, s["fans"], s["skin"]["base"])
        V, F_, uvp, w, moved = fans(p, hq, s["fans"], shapes)
        prims.append(g.prim(V, normals_of(V, F_), F_, uvp, g.material("Fan", pic("fan_color.jpg"), pic("fan_normal.jpg"), rough=.52, extras=dict(translucent=.45)), w, moved))
    if s.get("fur"):
        fur_pictures(tmp, s["fur"])
        look = g.material("Fur", pic("fur.png"), pic("fur_normal.jpg"), rough=.70, mode="MASK", alphaCutoff=.35)
        for V, N_, F_, uvp, w, moved, least in fur(p, hq, s["fur"], shapes):          # a lock doesn't need to follow what nobody can see
            prims.append(g.prim(V, N_, F_, uvp, look, w, moved, least))
    if s.get("beard"):
        fur_pictures(tmp, s["beard"])
        look = g.material("Fur", pic("fur.png"), pic("fur_normal.jpg"), rough=.62, mode="MASK", alphaCutoff=.35)
        *places, w, moved = beard(p, hq, s["beard"], shapes)
        prims.append(g.prim(*places, look, w, moved, 1.1e-3))
    if s.get("cords"):
        cord_pictures(tmp, s["cords"])
        still = lambda V: {n: np.zeros_like(V) for n in shapes}
        look = (g.material("Plaits", pic("cord_color.jpg"), pic("cord_normal.jpg"), rough=.50), g.material("Beads", pic("beads.jpg"), rough=.12))
        for (V, F_, uvp), m_ in zip(cords(p, hq, s["cords"], shapes), look):
            prims.append(g.prim(V, normals_of(V, F_), F_, uvp, m_, full(V), still(V)))
    g.j["meshes"].append(dict(name=name + "_Head", primitives=prims, extras=dict(targetNames=list(SHAPES))))
    V, N_, F_, uve, w = lengthened(gq, p.J)
    both = [g.prim(V, N_, F_, uve, skin, w)]
    if s.get("fur", {}).get("hands"):
        V, N_, F_, uvp, w = hand_fur(p, gq, s["fur"])
        both.append(g.prim(V, N_, F_, uvp, next(i for i, m_ in enumerate(g.j["materials"]) if m_["name"] == "Fur"), w))
    if s.get("grip"):
        import species_clothes
        for V, F_, uvp, w, look in species_clothes.cord_grip(p, gq, **s["grip"]):
            both.append(g.prim(V, normals_of(V, F_), F_, uvp, g.material("Grip_" + look[0], factor=look[1], rough=look[2]), w))
    g.j["meshes"].append(dict(name="Hands", primitives=both))
    if clothes:
        import species_clothes
        species_clothes.dress(p, g, tmp, clothes)
    kn, ko = (0, 0) if clothes else (pic("suit_normal.jpg"), pic("suit_orm.jpg"))
    cloth = {} if clothes else dict(suit=g.material("Undersuit", pic("suit_color.jpg"), kn, ko), trim=g.material("Trim", factor=s.get("trim", (.03, .03, .035)), rough=.62, normal=kn), pin=g.material("Gold", factor=(.72, .46, .17), rough=.28, metal=1.0), boot=g.material("Boots", factor=(.018, .016, .015), rough=.48))
    suit = [g.prim(V, normals_of(V, F_), F_, uvs, cloth[mat], w) for V, F_, uvs, w, mat in ([] if clothes else undersuit(p, hq.P, wrist_points))]
    if suit:
        g.j["meshes"].append(dict(name="Undersuit", primitives=suit))
    # ---- bones, in the order of the officers
    ids = {n: i for i, n in enumerate(p.bones)}
    G = {n: np.vstack([np.c_[M[n], gl(p.J[n][None])[0]], [0, 0, 0, 1]]) for n in p.bones}
    for n in p.bones:
        L = np.linalg.inv(G[parent(n)]) @ G[n] if parent(n) else G[n]
        g.j["nodes"].append(dict(name=n, translation=L[:3, 3].tolist(), rotation=[float(q) for q in quat(L[:3, :3])], children=[ids[k] for k in p.bones if parent(k) == n]))
    for s_ in "LR":
        w, i, l, mid = (p.J[n + s_] for n in ("hand_", "index_01_", "little_01_", "middle_01_"))
        z = unit(mid - w)
        y = unit((i - l) - z * ((i - l) @ z))
        x = np.cross(y, z)
        at = w + (mid - w) * .82 + (-x if s_ == "L" else x) * .030 * p.scale
        L = np.linalg.inv(G["hand_" + s_]) @ np.vstack([np.c_[gl(np.stack([x, y, z])).T, gl(at[None])[0]], [0, 0, 0, 1]])
        g.j["nodes"].append(dict(name="Hand_" + s_, translation=L[:3, 3].tolist(), rotation=[float(q) for q in quat(L[:3, :3])]))
        g.j["nodes"][ids["hand_" + s_]]["children"].append(len(g.j["nodes"]) - 1)
    for n, (bone, at, y, z) in getattr(p, "marks", {}).items():           # where a stowed thing's grip lies, axes as on Hand_L and Hand_R
        y = unit(y)
        z = unit(z - y * (z @ y))
        L = np.linalg.inv(G[bone]) @ np.vstack([np.c_[gl(np.stack([np.cross(y, z), y, z])).T, gl(np.asarray(at)[None])[0]], [0, 0, 0, 1]])
        g.j["nodes"].append(dict(name=n, translation=L[:3, 3].tolist(), rotation=[float(q) for q in quat(L[:3, :3])]))
        g.j["nodes"][ids[bone]]["children"].append(len(g.j["nodes"]) - 1)
    for q in g.j["nodes"]:
        if not q.get("children", 1):
            del q["children"]
    inv = np.stack([np.linalg.inv(G[n]).T for n in p.bones]).reshape(-1, 16)
    g.j["skins"].append(dict(name="OfficerRig", joints=list(range(len(p.bones))), inverseBindMatrices=g.acc(inv, "MAT4")))
    first = len(g.j["nodes"])
    for i, q in enumerate(g.j["meshes"]):
        g.j["nodes"].append(dict(name=q["name"], mesh=i, skin=0))
    g.j["nodes"].append(dict(name="OfficerRig", children=[*range(first, len(g.j["nodes"])), ids["hips"]]))
    g.j["scenes"][0]["nodes"] = [len(g.j["nodes"]) - 1]
    face_clips(g, next(i for i in range(first, len(g.j["nodes"])) if g.j["nodes"][i]["name"] == name + "_Head"))
    for q in g.j["meshes"]:
        if "targets" in q["primitives"][0]:
            q["weights"] = [0] * len(q["extras"]["targetNames"])
    g.save(out)
    count = {q["name"]: sum(g.j["accessors"][k["indices"]]["count"] // 3 for k in q["primitives"]) for q in g.j["meshes"]}
    print("TRIANGLES", count, "all", sum(count.values()), "| height", round(float(hq.P[:, 2].max()), 3), "m |", round(os.path.getsize(out) / 2 ** 20, 1), "MB |", round(time.time() - t0), "s")
    print("BUILD", build_of(p))
    check(p, hq)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    return p


LINE = "sil aa nn DD E sil PP O RR SS I TH aa sil FF U kk E CH sil".split()


def face_clips(g, node):
    """Mouth_Talk and Blink, as on the officers: face shapes by time, 30 pictures a second."""
    names = list(SHAPES)
    talk = np.zeros((len(LINE) * 3 + 1, len(names)))
    for i, v in enumerate(LINE):
        for d, a in ((-3, 0), (-2, .3), (-1, .6), (0, .9), (1, .6), (2, .3)):
            if v != "sil" and 0 <= i * 3 + d < len(talk):
                k = names.index("viseme_" + v)
                talk[i * 3 + d, k] = max(a, talk[i * 3 + d, k])
    blink = np.zeros((6, len(names)))
    blink[2:4, names.index("blink")] = 1
    for n, t, w in (("Mouth_Talk", np.arange(len(talk)) / 30, talk), ("Blink", np.array([0, 59, 61, 62, 65, 95]) / 30, blink)):
        g.j["animations"].append(dict(name=n, channels=[dict(sampler=0, target=dict(node=node, path="weights"))],
                                      samplers=[dict(input=g.acc(t[:, None], "SCALAR", span=True), output=g.acc(w.reshape(-1, 1), "SCALAR"), interpolation="LINEAR")]))


def brow_hairs(hq, st, shapes, scale, seed=3):
    """Brows, hair by hair: each a thin blade that leaves the skin, bends over and lies down again. They stand up at the nose and lie outward at the temple. st: line (x, z on the template, from nose
    to temple), many (a side), long, thick, high (of the brow)."""
    rng, V, N, F_, Near, Share = np.random.default_rng(seed), [], [], [], [], []
    front = np.flatnonzero((hq.T[:, 1] < .05) & (np.abs(hq.T[:, 2] - .02) < .04))
    line = np.array(st["line"], float)
    made = 0
    for side in (1, -1):
        on = front[hq.T[front, 0] * side > -.004]
        tree = cKDTree(hq.T[on][:, [0, 2]] * [side, 1])
        t = rng.beta(1.15, 1.25, st["many"])
        x = line[0, 0] + (line[-1, 0] - line[0, 0]) * t
        thin = np.clip(1.25 - t, .25, 1) * np.clip(.45 + t * 5, 0, 1)
        z = np.interp(x, line[:, 0], line[:, 1]) + rng.normal(0, .42, len(x)).clip(-1, 1) * st["high"] * thin
        up = np.interp(t, [0, .12, .4, 1], [72, 48, 16, -14]) - 16 * (z - np.interp(x, line[:, 0], line[:, 1])) / st["high"] + rng.normal(0, 9, len(x))
        long = st["long"] * np.interp(t, [0, .2, .7, 1], [.6, 1, 1, .7]) * rng.uniform(.65, 1.15, len(x))
        for x0, z0, a0, l in zip(x, z, np.radians(up), long):
            s = np.array([0, .33, .68, 1.0])
            a = a0 - .35 * s * np.sign(math.cos(a0))
            q = np.stack([x0 + l * s * np.cos(a), z0 + l * s * np.sin(a)], 1)
            d, i = tree.query(q, 8)
            w = np.exp(-(d / .0016) ** 2) + 1e-9
            w /= w.sum(1, keepdims=True)
            P, n = (hq.P[on[i]] * w[..., None]).sum(1), unit((hq.N[on[i]] * w[..., None]).sum(1))
            P = P + n * (np.array([-.0003, .0008, .0011, .0006]) * rng.uniform(.7, 1.4))[:, None]
            x_ = unit(np.cross(np.gradient(P, axis=0), n))
            half = (st["thick"] / 2 * rng.uniform(.75, 1.2) * np.array([.8, 1, .7, .08]))[:, None] * scale
            V += [P - x_ * half, P + x_ * half]
            N += [unit(n + x_ * k) for k in (-.5, .5)]
            F_ += [(made + k, made + k + 1, made + k + 5, made + k + 4) for k in range(3)]
            Near += [on[i]] * 2
            Share += [w] * 2
            made += 8
    i, w = np.concatenate(Near), np.concatenate(Share)[..., None]
    return np.concatenate(V), np.concatenate(N), np.array(F_), (hq.W[i] * w).sum(1), {n: (d[i] * w).sum(1) for n, d in shapes.items()}


class Locks:
    """Strips for hair.py in place of its own: narrower, with two edges, so that there can be many more for the same triangles."""

    least = 0                                    # thin hair leaves out the fullest pictures
    begun = []                                   # where each strip starts, and which way it goes
    thick = None                                 # how thickly hair grows at each point of the skin

    def __init__(self):
        self.V, self.N, self.F, self.U, self.root, self.n = [], [], [], [], [], 0

    def strip(self, path, side, up, width, tex, root, flat=.75, start=0, across=None):
        at = np.linspace(0, len(path) - 1, min(len(path), 11))
        path, side, up = (np.stack([np.interp(at, np.arange(len(a)), a[:, i]) for i in range(3)], 1) for a in (path, side, up))
        k, s = len(path), np.linspace(0, 1, len(path))
        if np.ndim(width):                                                                            # hair.py has shaped this one already
            w = np.interp(at, np.arange(len(width)), width)[:, None]
        else:
            w = width * (1 - .35 * s ** 2)[:, None]
            t = 1 if self.thick is None else self.thick[root]
            if t < .97 and tex >= 0:                                                                  # at the hairline a strip is a few loose hairs, and keeps its width: gathered to a point it would be a tooth
                w, tex = w * (.75 + .25 * smooth(0, .30, s))[:, None], 6 + self.n // 2 % 2 if t < .70 else 4 + self.n // 2 % 4
        Locks.begun.append((path[0], path[min(2, len(path) - 1)] - path[0]))
        side = unit(side + up * np.random.default_rng(self.n).uniform(-.45, .45))                     # not all lie flat
        for e in (-1, 1):
            self.V.append(path + side * w * .5 * e)
            self.N.append(unit(up + side * e * .55))
        tex = tex if tex >= self.least else self.least + self.n % (8 - self.least)
        u0, u1 = (tex + .02) / 8, (tex + .98) / 8
        turned = 1 if (np.cross(side, np.gradient(path, axis=0)) * up).sum() > 0 else -1
        for i in range(k - 1):
            self.F.append((self.n + i, self.n + k + i, self.n + k + i + 1, self.n + i + 1)[::turned])
            v0, v1 = 1 - start - (1 - start) * s[i], 1 - start - (1 - start) * s[i + 1]
            self.U.append(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])[::turned])
        self.root += [root] * (2 * k)
        self.n += 2 * k

    def hair(self, path, side, up, width, root):
        """One single hair that ends nearly in a point, with the color from the middle of the fullest picture."""
        k = len(path)
        for e in (-1, 1):
            self.V.append(path + side * (width * np.linspace(1, .12, k))[:, None] * .5 * e)
            self.N.append(unit(up + side * e * .3))
        turned = 1 if (np.cross(side, np.gradient(path, axis=0)) * up).sum() > 0 else -1
        v = np.linspace(.90, .70, k)
        for i in range(k - 1):
            self.F.append((self.n + i, self.n + k + i, self.n + k + i + 1, self.n + i + 1)[::turned])
            self.U.append(np.array([[.0620, v[i]], [.0630, v[i]], [.0630, v[i + 1]], [.0620, v[i + 1]]])[::turned])
        self.root += [root] * (2 * k)
        self.n += 2 * k

    def done(self):
        return np.concatenate(self.V), np.concatenate(self.N), self.F, self.U, np.array(self.root)


def lock_pictures(out, hair, loose=0, h=2048, w=192, frost=None):
    """Eight locks side by side, root at the top, from full to a few loose hairs. Single fine hairs start side by side, gather in clumps, and each ends by itself. loose: the hairs also begin at different heights, as a share of the lock, so that no lock shows a cut edge at the hairline."""
    v, u = torch.meshgrid(torch.linspace(0, 1, h, device=D), torch.arange(w, device=D).float(), indexing="ij")
    g = torch.Generator(device=D).manual_seed(12)
    R = lambda a, b: a + (b - a) * float(torch.rand(1, device=D, generator=g))
    hair = torch.tensor(hair, device=D)[:, None, None]
    strips, reliefs = [], []
    for many, clumps, end in ((210, 5, .80), (190, 4, .74), (130, 4, .66), (120, 3, .62), (105, 3, .60), (90, 3, .55), (34, 3, .5), (20, 2, .45)):
        depth, shade = torch.full((h, w), -1.0, device=D), torch.full((h, w), .6, device=D)
        tips = [((c + R(.25, .75)) * w / clumps, R(-1, 1), R(.9, 1.0), R(.86, 1.12)) for c in range(clumps)]
        for i in range(many):
            x0 = R(4, w - 4)
            to, bend, far, tone = min(tips, key=lambda q: abs(q[0] - x0) + R(0, 12))
            x = x0 + (to - x0) * (R(.55, .95) * v ** 1.5) + bend * 7 * torch.sin(v * 3) + R(-3, 3) * torch.sin(v * R(3, 9) + R(0, 6))
            stop = R(end, far) if i % 4 else R(end * .7, end)
            begin = R(0, .16) ** 1.3 + loose * R(0, 1) ** 1.6
            half = R(.75, 1.25) * ((stop - v) / .35).clamp(0, 1) ** .5 * ((v - begin) / .05).clamp(0, 1) ** .7
            off = (u - x) / half.clamp(min=1e-3)
            z = torch.where((off.abs() < 1) & (half > .25), (1 - off ** 2).clamp(min=0).sqrt() * .35 + R(0, 1), torch.full_like(off, -1.0))
            on = z > depth
            shade = torch.where(on, tone * R(.80, 1.2) * (.55 + .45 * (v / .16).clamp(0, 1)) * (.80 + .20 * z), shade)
            depth = torch.maximum(depth, z)
        tone_ = hair if frost is None else hair + (torch.tensor(frost, device=D)[:, None, None] - hair) * smooth(.35, .85, v)[None]       # guard hairs with frost on the tips
        c = torch.cat([(tone_ * shade).clamp(0, 1), (depth > -.5).float()[None]])
        c[3, :, :2] = c[3, :, -2:] = 0
        strips.append(c)
        reliefs.append(torch.where(depth > -.5, depth, torch.zeros_like(depth)))
    paint.save(torch.cat(strips, 2)[None], os.path.join(out, "strands.png"), "RGBA")
    paint.save(paint.normal_of(paint.blur(torch.cat(reliefs, 1)[None, None], .7), .5) * .5 + .5, os.path.join(out, "strands_normal.jpg"))


def hairdo(p, hq, g, tmp, st, shapes, full):
    """Hair grown by hair.py on this skull: any of its cuts."""
    hair, Tree, KD = hair_module()
    lock_pictures(tmp, st["color"], st.get("loose", 0))
    Tree.V, Tree.N, Tree.tree = hq.P, hq.N, KD(hq.P)
    u = p.scale * p.spec.get("head", 1)
    Locks.least = st.get("sparse", 0)
    thick = hairline(hq.T, st.get("line", 0)) * smooth(st.get("nape", -.2) - .012, st.get("nape", -.2), hq.T[:, 2])
    ridge = lambda T: np.interp(np.degrees(np.arctan2(T[:, 2] - .004, .070 - T[:, 1])) % 360, *zip(*st["ridge"]))
    if "ridge" in st:                            # how far to each side hair grows, by angle over the head
        w = ridge(hq.T)
        thick = thick * smooth(w * 1.15, w * .8, np.abs(hq.T[:, 0])) * (w > .001)
    bare = lambda T: middle(T, st["bare"])
    if "bare" in st:                             # and how wide the middle stays without any
        thick = thick * smooth(bare(hq.T) - .003, bare(hq.T) + .005, np.abs(hq.T[:, 0]))
    Locks.thick, Locks.begun = thick, []
    scalp = [tuple(f) for f in hq.faces[thick[hq.faces].max(1) > .12]]
    eyes = (p.ball[1][0] + p.ball[-1][0]) / 2
    hv, hn, hf, hu, root = hair.grow(hq.P, [tuple(f) for f in hq.faces], scalp, thick, eyes, st)
    if st.get("single") and st["kind"] == "swept":                    # single hairs of 1 to 4 cm along the hairline in front, combed like the strips beside them
        rng, one = np.random.default_rng(21), Locks()
        at, go = (np.array(a) for a in zip(*Locks.begun))
        near, skin = KD(at), KD(hq.P)
        ok = np.flatnonzero((thick > .08) & (thick < .72) & (hq.T[:, 1] < .060) & (hq.T[:, 2] > .020))
        for i in rng.choice(ok, min(st["single"], len(ok) * 3)):
            q, L, path, ups = hq.P[i] + rng.normal(0, .0008, 3), rng.uniform(.010, .040) * u, [], []
            for h in (0, .0007, .0010, .0008):
                k = skin.query(q)[1]
                n = hq.N[k]
                q = q - n * ((q - hq.P[k]) @ n)
                path.append(q + n * h * u), ups.append(n)
                d = go[near.query(q, 2)[1]].mean(0)
                d = unit(d - n * (d @ n) + rng.normal(0, .0012, 3))
                q = q + d * L / 3
            path, ups = np.array(path), np.array(ups)
            one.strip(path, unit(np.cross(ups, np.gradient(path, axis=0))), ups, rng.uniform(.0016, .0036) * (1 - .6 * np.linspace(0, 1, 4)), int(rng.integers(6, 8)), i)
        v2, n2, f2, u2, r2 = one.done()
        hf, hu = [*hf, *(tuple(np.add(f, len(hv))) for f in f2)], [*hu, *u2]
        hv, hn, root = np.concatenate([hv, v2]), np.concatenate([hn, n2]), np.concatenate([root, r2])
    # no strip hangs across the face
    from scipy.sparse.csgraph import connected_components
    hv, F_ = np.asarray(hv), np.array(hf)
    strip = connected_components(sp.csr_matrix((np.ones(F_.size), (F_.ravel(), np.roll(F_, 1, 1).ravel())), (len(hv), len(hv))), False)[1]
    q = (hv - eyes) / u
    bad = np.unique(strip[(np.abs(q[:, 0]) < .050) & (q[:, 1] < .035) & (q[:, 2] < st.get("brow", .030))])
    if st.get("back", 0) > .9 and "bare" not in st:                   # nor sideways along the forehead
        first, last = np.unique(strip, return_index=True)[1], len(strip) - 1 - np.unique(strip[::-1], return_index=True)[1]
        go = hv[last] - hv[first]
        bad = np.r_[bad, np.flatnonzero((q[first, 1] < .045) & (q[first, 2] > .02) & (go[:, 1] < .55 * np.linalg.norm(go, axis=1)))]
    if "ridge" in st:                            # nor beside where it grows
        T_ = hq.T[Tree.tree.query(hv)[1]]
        bad = np.r_[bad, np.unique(strip[(np.abs(T_[:, 0]) > ridge(T_) * 1.35 + .004) | (ridge(T_) < .001)])]
        if "bare" in st:
            bad = np.r_[bad, np.unique(strip[np.abs(T_[:, 0]) < bare(T_) - .008])]
    if st.get("clear"):                          # nor over the ears
        T_ = hq.T[Tree.tree.query(hv)[1]]
        bad = np.r_[bad, np.unique(strip[(np.abs(T_[:, 0]) > .050) & (T_[:, 1] > .030) & (T_[:, 1] < .100) & (T_[:, 2] < .012) & (T_[:, 2] > -.060)])]
    keep = ~np.isin(strip[F_[:, 0]], bad)
    hf, hu = F_[keep], np.array(hu)[keep]
    mat = g.material("Hair", g.image(os.path.join(tmp, "strands.png")), g.image(os.path.join(tmp, "strands_normal.jpg")), rough=.62, mode="MASK", alphaCutoff=.35)
    return [g.prim(np.asarray(hv), np.asarray(hn), np.array(hf), np.array(hu), mat, full(hv), {n: d[root] for n, d in shapes.items()})]


def build_of(p):
    """The bare body in numbers that compare people of any size. Arms hang, 8 degrees out. Widths in head widths: the skull above the ears, without them.
    shoulders: widest over the upper arms in their first 8 cm. arm: thickness seen from the front, halfway to the elbow. Adult humans: shoulders 2.9 to 3.1 (men), 2.7 to 2.9 (women); arm .56 to .68."""
    b, v, J = p.base, p.v, p.J
    body = b.group["body"]
    P, T, W = v[body].copy(), b.T[body], p.W[body]
    head = 2 * np.abs(P[(T[:, 2] > .006) & (T[:, 2] < TOP), 0]).max()
    a, e = J["upper_arm_L"], J["forearm_L"]
    now, want = unit(e - a), unit(np.array([math.tan(math.radians(8)), 0, -1.0]))
    k, c = np.cross(now, want), now @ want
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + K + K @ K / (1 + c)
    arm = W[:, [i for i, n in enumerate(p.bones) if n.endswith("_L") and n.split("_")[0] in ("upper", "forearm", "hand", "thumb", "index", "middle", "ring", "little")]].sum(1)[:, None]
    P = P * (1 - arm) + ((P - a) @ R.T + a) * arm
    u = p.spec["height"] / 1.75
    top = P[(P[:, 0] > 0) & (P[:, 2] < a[2]) & (P[:, 2] > a[2] - .08 * u) & (arm[:, 0] > .3)]
    mid = a + want * np.linalg.norm(e - a) * .5
    half = P[(np.abs((P - mid) @ want) < .012 * u) & (arm[:, 0] > .8)]
    return dict(head_cm=round(head * 100, 1), shoulders=round(2 * top[:, 0].max() / head, 2), arm=round(np.ptp(half[:, 0]) / head, 2), shoulders_of_height=round(2 * top[:, 0].max() / p.spec["height"], 3))


def on_skin(hq, pts, soft=.0035):
    """Places near the head (x, y, z on the template) found on this person's skin: points, normals, and which skin points they hang on."""
    d, i = cKDTree(hq.T).query(pts, 16)
    w = np.exp(-((d - d[:, :1]) / soft) ** 2) + 1e-9
    w /= w.sum(1, keepdims=True)
    return (hq.P[i] * w[..., None]).sum(1), unit((hq.N[i] * w[..., None]).sum(1)), i, w


def along(path, m, soften=8):
    """A path through a few points, as m even and rounded steps."""
    path = np.array(path, float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    c = np.stack([np.interp(np.linspace(0, run[-1], m), run, path[:, i]) for i in range(path.shape[1])], -1)
    for _ in range(soften):
        c[1:-1] = (c[:-2] + c[1:-1] * 2 + c[2:]) / 4
    return c


def tube(C, up, rx, ry, n=16, turns=1.0, tip=True):
    """A closed rounded body along points C: half widths rx to the side and ry toward `up`. Returns points, faces, UVs (x along, y around)."""
    m, t = len(C), unit(np.gradient(C, axis=0))
    up = unit(up - t * (up * t).sum(1, keepdims=True))
    sd = np.cross(t, up)
    g = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = (C[:, None] + sd[:, None] * (np.cos(g)[None, :, None] * np.reshape(rx, (-1, 1, 1))) + up[:, None] * (np.sin(g)[None, :, None] * np.reshape(ry, (-1, 1, 1)))).reshape(-1, 3)
    F_ = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(m - 1) for k in range(n)]
    uv = [((i / (m - 1), k / n * turns), (i / (m - 1), (k + 1) / n * turns), ((i + 1) / (m - 1), (k + 1) / n * turns), ((i + 1) / (m - 1), k / n * turns)) for i in range(m - 1) for k in range(n)]
    if tip:
        V = np.concatenate([V, [C[-1] + t[-1] * rx[-1] * .8]])
        F_ += [((m - 1) * n + k, (m - 1) * n + (k + 1) % n, m * n, m * n) for k in range(n)]
        uv += [((1, 0), (1, 0), (1, 0), (1, 0))] * n
    return V, np.array(F_), np.array(uv, float)


def horn_pictures(out, st, skin, size=1024):
    """A horn from root (left) to tip (right): skin that runs out over the root, a ridge for each year, and a tip worn smooth."""
    v, u = torch.meshgrid(torch.linspace(0, 1, size // 2, device=D), torch.linspace(0, 1, size, device=D), indexing="ij")
    P = torch.stack([u * 3, torch.cos(v * 6.283) * .25, torch.sin(v * 6.283) * .25], -1).reshape(-1, 3)
    n = lambda s_, seed: noise(P, s_, seed).view(u.shape)
    year = u * st["years"] + .35 * n(.30, 1) + .12 * n(.09, 2)
    cut = bell((year % 1) - .5, .10) * (.15 + .85 * step(-.2, .9, n(.25, 3)))
    worn = step(.55, .95, u + .08 * n(.3, 4))
    h = -cut * .35 * (1 - .75 * worn) + .10 * n((.5, .02, .02), 5) + .07 * n(.05, 6)
    dark, light = tens(st["dark"]), tens(st["light"])
    c = dark + (light - dark) * (.25 + .55 * u + .16 * n(.35, 7) + .10 * n((.6, .03, .03), 8)).clamp(0, 1)[..., None]
    c = c * (1 - .38 * cut * (1 - .6 * worn))[..., None]
    root = step(.17, .05, u + .03 * n(.15, 9))[..., None]
    c = c * (1 - root) + tens(skin) * (1 + .12 * n(.05, 10))[..., None] * root
    gx, gy = torch.roll(h, -1, 1) - torch.roll(h, 1, 1), torch.roll(h, -1, 0) - torch.roll(h, 1, 0)
    N = F.normalize(torch.stack([-gx, gy, torch.full_like(h, .35)], -1), dim=-1)
    paint.save(srgb(c.clamp(0, 1)).permute(2, 0, 1)[None], os.path.join(out, "horn_color.jpg"))
    paint.save((N * .5 + .5).permute(2, 0, 1)[None], os.path.join(out, "horn_normal.jpg"))
    r = .52 - .16 * worn + .10 * cut + .2 * root[..., 0]
    paint.save(torch.stack([1 - .35 * cut, r, torch.zeros_like(r)])[None].clamp(0, 1), os.path.join(out, "horn_orm.jpg"))


def horns(p, hq, st, shapes):
    """Two horns that lie along the skull. st: path (x, y, z on the template, from root to tip), size (half width at the root), flat (height for width), lift (how far the tip leaves the head)."""
    m, u = 44, p.scale * p.spec.get("head", 1)
    s = np.linspace(0, 1, m)
    Vs, Fs, Us, Ws, Ms, made = [], [], [], [], [], 0
    for side in (1, -1):
        P, N, i, w = on_skin(hq, along(st["path"], m) * [side, 1, 1], .008)
        r = st["size"] * np.interp(s, [0, .10, .30, .7, 1], [.90, 1, .95, .62, .22]) * (1 + .005 * np.sin(s * st["years"] * 6.283) * smooth(.1, .2, s)) * u
        for a in (P, N):
            for _ in range(6):
                a[1:-1] = (a[:-2] + a[1:-1] * 2 + a[2:]) / 4
        N = unit(N)
        C = P + N * (r * st["flat"] * np.interp(s, [0, .12, .4, 1], [-1.35, -.05, .35, .6]) + st["lift"] * u * s ** 3)[:, None]
        V, F_, uv = tube(C, N, r, r * st["flat"], 20)
        ring = np.r_[np.repeat(np.arange(m), 20), m - 1]
        if (normals_of(V, F_)[:20 * m] * (V[:20 * m] - C[ring[:-1]])).sum() < 0:
            F_, uv = F_[:, ::-1], uv[:, ::-1]
        move = {n: ((d[i] * w[..., None]).sum(1) * (1 - s[:, None]) ** 3)[ring] for n, d in shapes.items()}
        Vs.append(V), Fs.append(F_ + made), Us.append(uv), Ws.append((hq.W[i] * w[..., None]).sum(1)[ring]), Ms.append(move)
        made += len(V)
    return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Us), np.concatenate(Ws), {n: np.concatenate([q[n] for q in Ms]) for n in shapes}


def cord_pictures(out, st, size=512):
    """A plait, one turn of it, that repeats along a cord; and the colors of the beads, side by side."""
    v, u = torch.meshgrid(torch.linspace(0, 1, size, device=D), torch.linspace(0, 1, size, device=D), indexing="ij")
    P = torch.stack([u, torch.cos(v * 6.283) * .2, torch.sin(v * 6.283) * .2], -1).reshape(-1, 3)
    n = lambda s_, seed: noise(P, s_, seed).view(size, size)
    a = (v * 2) % 1                                                          # two rows of strands that cross
    way = torch.where((v * 2) % 2 < 1, u + (a - .5) * .35, u - (a - .5) * .35) + .5 * ((v * 2) % 2 >= 1).float() * .5
    t = (way * 2) % 1
    lock = torch.sin(t * math.pi).clamp(min=0) ** .5 * torch.sin(a * math.pi).clamp(min=0) ** .35
    hairs = torch.sin(t * 60 + 2.5 * n(.10, 2)) * .5 + .5
    h = lock * 1.0 + hairs * .05
    c = tens(st["color"])[:, None, None] * (.30 + .75 * lock) * (.80 + .35 * hairs) * (1 + .12 * n(.2, 3))
    gx, gy = (torch.roll(h, -1, 1) - torch.roll(h, 1, 1)) * 8, (torch.roll(h, -1, 0) - torch.roll(h, 1, 0)) * 8
    paint.save(srgb(c.clamp(0, 1))[None], os.path.join(out, "cord_color.jpg"))
    paint.save((F.normalize(torch.stack([-gx, gy, torch.ones_like(h)], -1), dim=-1) * .5 + .5).permute(2, 0, 1)[None], os.path.join(out, "cord_normal.jpg"))
    b = torch.cat([tens(q)[:, None, None].expand(3, 64, 64) for q in st["beads"]], 2)
    paint.save(srgb(b)[None], os.path.join(out, "beads.jpg"))


def cords(p, hq, st, shapes, seed=6):
    """Hair plaited along the keel: cords that start one behind the other, run back over the crown side by side and hang down the nape, strung with beads.
    st: starts (height angle over the head where each begins, in degrees, and how far to the side), thick, hang (how far below the skull), beads (their colors)."""
    rng, u = np.random.default_rng(seed), p.scale * p.spec.get("head", 1)
    hair, beads = [], []
    for a0, x0 in st["starts"]:
        g = np.radians(np.linspace(a0, 196, 40))
        pts = np.stack([x0 * np.interp(np.linspace(0, 1, 40), [0, .15, .8, 1], [.6, 1, 1.2, 1.0]), .070 - .13 * np.cos(g), .010 + .13 * np.sin(g)], 1)
        q = pts - [0, .070, .010]
        for k in range(40):                      # inward along the ray until the skin
            rr = np.linspace(.13, .05, 60)
            ray = np.array([0, .070, .010]) + np.outer(rr / .13, q[k] * [0, 1, 1]) + [pts[k, 0], 0, 0]
            pts[k] = ray[np.argmin(cKDTree(hq.T).query(ray)[0])]
        P, N, i, w = on_skin(hq, pts, .004)
        for A in (P, N):
            for _ in range(4):
                A[1:-1] = (A[:-2] + A[1:-1] * 2 + A[2:]) / 4
        r = st["thick"] * u * rng.uniform(.85, 1.1)
        C = P + unit(N) * (r * np.interp(np.arange(40), [0, 4, 39], [-.6, .75, 1.1]) + .0022 * u * rng.uniform(0, 1))[:, None]
        low = st["hang"] * u * rng.uniform(.75, 1.1)
        down = np.linspace(0, 1, 18)[1:, None]
        C = np.concatenate([C, C[-1] + np.array([x0 * .5, .010, 0]) * u * down + np.array([0, 0, -1]) * low * down + unit(C[-1] - C[-3]) * low * .25 * down * (1 - down)])
        up = np.concatenate([unit(N), np.tile(unit(N)[-1], (17, 1))])
        long = np.linalg.norm(np.diff(C, axis=0), axis=1).sum()
        s = np.linspace(0, 1, len(C))
        R_ = r * np.interp(s, [0, .05, .8, 1], [.35, 1, .8, .45]) * (1 + .06 * np.sin(s * long / (r * 3.2) * 6.283))
        V, F_, uv = tube(C, up, R_, R_ * .85, 8)
        uv[..., 0] *= long / (r * 6.4)
        hair.append((V, F_, uv))
        at = .45 + rng.uniform(0, .12)
        while at < .97:                          # beads, close together near the end
            k = int(at * (len(C) - 1))
            t, big = unit(C[k + 1] - C[k]), r * rng.uniform(1.25, 1.65)
            z = np.linspace(-1, 1, 7)
            body = np.sqrt(np.clip(1 - np.abs(z) ** 2.6, .12, 1))
            V, F_, uv = tube(C[k] + t * (z * big * rng.uniform(.55, 1.0))[:, None], np.tile(up[k], (7, 1)), body * big, body * big, 12, tip=False)
            uv[:] = ((rng.integers(len(st["beads"])) + .5) / len(st["beads"]), .5)
            beads.append((V, F_, uv))
            at += rng.choice([.05, .07, .14, .20])
    out = []
    for parts in (hair, beads):
        at = np.r_[0, np.cumsum([len(q[0]) for q in parts])]
        V, F_, uv = np.concatenate([q[0] for q in parts]), np.concatenate([q[1] + a for q, a in zip(parts, at)]), np.concatenate([q[2] for q in parts])
        out.append((V, F_, uv))
    return out


def fan_pictures(out, st, skin, size=1024):
    """The skin of a fan: u from its first rib to its last, v from root to edge. Ribs are paler, blood branches between them, and the edge darkens."""
    v, u = torch.meshgrid(torch.linspace(0, 1, size, device=D), torch.linspace(0, 1, size, device=D), indexing="ij")
    P = torch.stack([u, v, torch.zeros_like(u)], -1).reshape(-1, 3)
    n = lambda s_, seed: noise(P, s_, seed).view(size, size)
    k = st["ribs"] - 1
    f = (u * k + .5) % 1 - .5
    rib = bell(f, .085 - .045 * v)
    net = bell(n((.045, .09, 1.), 3), .07) + .6 * bell(n((.020, .045, 1.), 4), .09)
    edge = step(.45, 1.0, v + .06 * n(.08, 5))[..., None]
    c = tens(skin) * (1 + .10 * n(.06, 6) + .07 * n(.015, 7))[..., None]
    c = c * (1 - edge) + tens(st["edge"]) * (1 + .12 * n(.05, 8))[..., None] * edge
    c = c * (1 - .30 * (net * (1 - rib) * step(.03, .2, v)).clamp(0, 1))[..., None]
    c = c + (tens(st["rib"]) - c) * (.55 * rib)[..., None]
    for at in st.get("lines", ()):                # a fine pale line along a rib for each thing promised
        line = bell((u - (at[0] + .10 * (at[1] - .5)) / k) * size, 2.2) * step(.10, .14, v) * step(at[1] * .5 + .46, at[1] * .5 + .42, v)
        c = c + (tens((.74, .72, .62)) - c) * (.85 * line)[..., None]
    h = rib * .9 - net * .10 + .12 * n((.006, .03, 1.), 9)
    gx, gy = torch.roll(h, -1, 1) - torch.roll(h, 1, 1), torch.roll(h, -1, 0) - torch.roll(h, 1, 0)
    paint.save(srgb(c.clamp(0, 1)).permute(2, 0, 1)[None], os.path.join(out, "fan_color.jpg"))
    paint.save((F.normalize(torch.stack([-gx, gy, torch.full_like(h, .30)], -1), dim=-1) * .5 + .5).permute(2, 0, 1)[None], os.path.join(out, "fan_normal.jpg"))


def fans(p, hq, st, shapes):
    """A fan on each side from behind the ear to the nape: ribs of cartilage with thin skin between them, lying back along the neck.
    st: path (x, y, z on the template) and long (meters) for its root line, ribs, open (how far it stands off the neck, 0 to 1)."""
    u, m, k = p.scale * p.spec.get("head", 1), 6 * (st["ribs"] - 1) + 1, 13
    a, v = np.linspace(0, 1, m), np.linspace(0, 1, k)
    way = along(st["path"], m)
    long = np.interp(a, np.linspace(0, 1, len(st["long"])), st["long"])
    f = np.abs((a * (st["ribs"] - 1) + .5) % 1 - .5) * 2                       # 0 on a rib, 1 between two
    Vs, Fs, Us, Ws, Ms, made = [], [], [], [], [], 0
    for side in (1, -1):
        P, N, i, w = on_skin(hq, way * [side, 1, 1], .010)
        for A in (P, N):
            for _ in range(10):
                A[1:-1] = (A[:-2] + A[1:-1] * 2 + A[2:]) / 4
        N, t = unit(N), unit(np.gradient(P, axis=0))
        lie = unit(np.cross(t, N))
        lie *= np.sign(lie[:, 1:2])
        lie = unit(lie + np.array([0, .25, 0]) + np.linspace(1, -1, m)[:, None] * -t * .6 * st.get("spread", .35))
        L = long * (1 - st.get("scallop", .13) * f ** 2) * u
        layers_ = []
        for face in (1, -1):
            rows = []
            for s in v:
                rise = st["open"] * np.sin(s * 1.9) * .62
                thick = (.00035 + (.0011 * (1 - s) ** 2 + .0005) * np.exp(-(f / .15) ** 2) + .0022 * np.exp(-s / .10)) * (1 - .60 * s) * u           # skin between ribs, thick where it leaves the neck
                sag = -.0006 * f ** 2 * np.sin(s * math.pi) * u
                rows.append(P - N * (.0022 * np.exp(-s / .05)) * u + lie * (L * s)[:, None] + N * (L * rise + sag + face * thick * (1 if s < 1 else .25))[:, None])
            layers_.append(np.stack(rows, 1))
        V = np.concatenate([q.reshape(-1, 3) for q in layers_])
        g = np.arange(m * k).reshape(m, k)
        quad = np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]], -1).reshape(-1, 4)
        rim_ = [(g[j, -1], g[j + 1, -1], g[j + 1, -1] + m * k, g[j, -1] + m * k) for j in range(m - 1)]
        rim_ += [(g[e, j], g[e, j + 1], g[e, j + 1] + m * k, g[e, j] + m * k) for e in (0, -1) for j in range(k - 1)]
        F_ = np.concatenate([quad, quad[:, ::-1] + m * k, np.array(rim_)])
        uv = np.stack([np.repeat(a, k), np.tile(v, m)], 1)
        uv = np.concatenate([uv, uv])
        if (normals_of(V, F_)[:m * k] * np.repeat(N, k, 0)).sum() < 0:
            F_ = F_[:, ::-1]
        near = np.tile(np.repeat(np.arange(m), k), 2)
        W = (hq.W[i] * w[..., None]).sum(1)
        ease = np.tile(np.tile(1 - .6 * v, m), 2)[:, None]
        Vs.append(V), Fs.append(F_ + made), Us.append(uv[F_]), Ws.append(W[near])
        Ms.append({n: (d[i] * w[..., None]).sum(1)[near] * ease for n, d in shapes.items()})
        made += len(V)
    return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Us), np.concatenate(Ws), {n: np.concatenate([q[n] for q in Ms]) for n in shapes}


def fur_pictures(out, st):
    """Three coats side by side on one picture, eight locks each: velvet, the long coat and white hair."""
    from PIL import Image
    color, relief = [], []
    for tone, tip in ((st["velvet"], [1.12 * q for q in st["velvet"]]), (st["color"], st["tips"]), (st.get("white", st["tips"]), st.get("white", st["tips"]))):
        lock_pictures(out, tone, .25, frost=tip)
        color.append(np.asarray(Image.open(os.path.join(out, "strands.png")).resize((768, 1024), Image.LANCZOS)))
        relief.append(np.asarray(Image.open(os.path.join(out, "strands_normal.jpg")).resize((768, 1024), Image.LANCZOS)))
    Image.fromarray(np.concatenate(color, 1)).save(os.path.join(out, "fur.png"))
    Image.fromarray(np.concatenate(relief, 1)).save(os.path.join(out, "fur_normal.jpg"), quality=88)


def locks(rng, q_, tree, P, d, long, lift, stand, width, tex, coat, u, k):
    """Flat locks of fur that start at P on the piece q_ and run along d over its skin, in k steps. lift, stand: how high they lie and how far their ends stand off, in meters. tex, coat: which lock of which coat on the picture."""
    many = len(P)
    path, ups, q = [], [], P
    for j in range(k):
        i = tree.query(q)[1]
        n = q_.N[i]
        foot = q - n * np.sum((q - q_.P[i]) * n, 1, keepdims=True)
        s = j / (k - 1)
        high = (.0004 + lift * s ** .8 + stand * s ** 1.2) * u
        path.append(foot + n * high[:, None] if j else foot - n * .0004 * u)
        ups.append(n)
        go = unit(d - n * np.sum(d * n, 1, keepdims=True))
        d = d * .8 + np.array([0, .05, -.10])
        q = foot + go * (long / (k - 1))[:, None]
    path, ups = np.stack(path, 1), np.stack(ups, 1)
    side = unit(np.cross(ups, unit(np.gradient(path, axis=1))) + ups * rng.uniform(-.2, .2, (many, 1, 1)))
    s = np.linspace(0, 1, k)
    wide = (width * np.clip(long / (.020 * u), .24, 1) * u * rng.uniform(.7, 1.2, many))[:, None] * (.45 + .55 * smooth(0, .4, s) if k > 2 else 1) * (1 - .74 * s ** 1.4)
    V = np.stack([path - side * wide[..., None] * .5, path + side * wide[..., None] * .5], 2)          # lock, step, edge
    N = unit(np.stack([ups - side * .45, ups + side * .45], 2))
    g = np.arange(many * k * 2).reshape(many, k, 2)
    F_ = np.stack([g[:, :-1, 0], g[:, :-1, 1], g[:, 1:, 1], g[:, 1:, 0]], -1)
    u0, u1 = (tex + .02 + 8 * coat) / 24, (tex + .98 + 8 * coat) / 24
    v = 1 - s
    uv = np.stack([np.stack([np.broadcast_to(c[:, None], (many, k - 1)), np.broadcast_to(h, (many, k - 1))], -1) for c, h in ((u0, v[:-1]), (u1, v[:-1]), (u1, v[1:]), (u0, v[1:]))], 2)
    flat = V.reshape(-1, 3)
    F_, uv = F_.reshape(-1, 4), uv.reshape(-1, 4, 2)
    turned = np.sum(np.cross(flat[F_[:, 1]] - flat[F_[:, 0]], flat[F_[:, 3]] - flat[F_[:, 0]]) * N.reshape(-1, 3)[F_[:, 0]], 1) < 0
    F_[turned], uv[turned] = F_[turned][:, ::-1], uv[turned][:, ::-1]
    return flat, N.reshape(-1, 3), F_, uv


def hand_fur(p, q_, st, seed=18):
    """The same coat on the backs of both hands, from the wrist to the first joint of the fingers."""
    rng, u = np.random.default_rng(seed), p.scale
    wrist, back = (HAND[n].cpu().numpy() for n in ("wrist", "back"))
    fingers = {n: J.cpu().numpy() for n, J, _, _ in HAND["fingers"]}
    ax = unit(fingers["middle"][0] - wrist)
    T, side = q_.T * [1, 1, 1], np.sign(q_.T[:, 0])
    M = np.stack([np.abs(T[:, 0]), T[:, 1], T[:, 2]], 1)
    up = (np.stack([q_.Tn[:, 0] * side, q_.Tn[:, 1], q_.Tn[:, 2]], 1) * back).sum(1)
    far = (M - wrist) @ ax / np.linalg.norm(fingers["middle"][0] - wrist)
    on = smooth(.05, .55, up) * smooth(1.35, .85, far)
    f = q_.faces[on[q_.faces].min(1) > .15]
    A, B, C, E = (q_.P[f[:, i]] for i in range(4))
    w = np.linalg.norm(np.cross(C - A, E - B), axis=1) * on[f].mean(1)
    many = st["hands"]
    pick = rng.choice(len(f), many, p=w / w.sum())
    a, b = rng.random((2, many, 1))
    P = (A[pick] * (1 - a) + B[pick] * a) * (1 - b) + (E[pick] * (1 - a) + C[pick] * a) * b
    tree = cKDTree(q_.P)
    near = tree.query(P)[1]
    go = {s: unit(p.J["middle_01_" + n] - p.J["hand_" + n]) for s, n in ((1, "L"), (-1, "R"))}
    out = {s: unit(p.J["little_01_" + n] - p.J["index_01_" + n]) for s, n in ((1, "L"), (-1, "R"))}
    d = np.stack([go[s] + .35 * out[s] for s in side[near]]) + rng.normal(0, .07, (many, 3))
    long = (.005 + .007 * on[near]) * rng.uniform(.8, 1.2, many) * u
    coat = np.where(rng.random(many) < .10 * st.get("old", 0) * on[near], 2, np.where(rng.random(many) < .35 * on[near], 1, 0))
    V, N, F_, uv = locks(rng, q_, tree, P, d, long, np.full(many, .0009), np.zeros(many), st["width"], rng.integers(0, 8, many), coat, u, 3)
    return V, N, F_, uv, q_.W[np.repeat(near, 6)]


def fur(p, hq, st, shapes, seed=8):
    """A winter coat on the head: flat locks that lie like combed water, as long as `furred` says. Velvet on the face is a lock of a few millimeters, the coat behind it has long guard hairs.
    Yields the velvet, then the coat, each with the smallest movement of the face that it has to follow.
    st: many and velvets (locks of each), width, lift, old (0 to 1: white around the mouth, thin at the brow), low (where the neck's coat ends under the collar)."""
    rng, u = np.random.default_rng(seed), p.scale * p.spec.get("head", 1)
    ax, ay, az = np.abs(hq.T[:, 0]), hq.T[:, 1], hq.T[:, 2]
    worn = st.get("old", 0) * np.exp(-((ax - .060) / .018) ** 2 - ((az - .034) / .020) ** 2 - ((ay - .018) / .024) ** 2)
    slit = lambda y, z: y - .056 + .35 * (z + .004)                            # the ear lies in a fold of the fur
    fold = np.exp(-((az + .004) / .019) ** 2 - (slit(ay, az) / .0048) ** 2) * smooth(.050, .062, ax)
    want = furred(hq.T) * smooth(st.get("low", -.150), st.get("low", -.150) + .006, az) * (1 - .55 * worn) * (1 - .6 * fold)
    want = np.where(az < -.110, np.minimum(want, .0062 + .02 * smooth(.030, .055, ay)), want)      # short under the chin, where the collar stands
    tree = cKDTree(hq.P)
    f_all = hq.faces[(want[hq.faces].min(1) > .0009) & (np.linalg.norm(hq.T[hq.faces].mean(1) - [0, .07, 0], axis=1) < .20)]
    parts, old = [], st.get("old", 0)
    for many, k, test in ((st["velvets"], 2, lambda q: q < .0130), (st["many"], 4, lambda q: q >= .0070)):
        f = f_all[test(want[f_all].mean(1))]
        A, B, C, E = (hq.P[f[:, q]] for q in range(4))
        area = np.linalg.norm(np.cross(C - A, E - B), axis=1)
        w_ = area * (smooth(.0004, .0022, want[f].mean(1)) * (1 + .9 * smooth(.045, .0, hq.T[f].mean(1)[:, 1]) * smooth(.055, .025, hq.T[f].mean(1)[:, 2])) if k == 2 else 1 + .6 * smooth(.07, .0, hq.T[f].mean(1)[:, 1])) * (1 - .5 * worn[f].mean(1)) * ~((hq.T[f].mean(1)[:, 2] < (-.114 if k > 2 else -.150)) & (hq.T[f].mean(1)[:, 1] < .035))
        pick = rng.choice(len(f), many, p=w_ / w_.sum())
        a, b = rng.random((2, many, 1))
        P = (A[pick] * (1 - a) + B[pick] * a) * (1 - b) + (E[pick] * (1 - a) + C[pick] * a) * b
        near = tree.query(P)[1]
        T = hq.T[near]
        x, y, z, sd = np.abs(T[:, 0]), T[:, 1], T[:, 2], np.sign(T[:, 0])
        top, low = smooth(.006, .030, z), smooth(-.030, -.085, z)
        d = np.stack([sd * (.75 * smooth(.0, .025, x) * (1 - low) + .22 * low), .30 + .75 * (1 - low) * smooth(-.02, .03, y) + .35 * top, .75 * top * smooth(.03, -.02, y) - (1 - top) * (.55 + .9 * low)], 1)
        m = np.stack([x * sd, np.zeros_like(x), z + .0665], 1)                  # around the mouth it parts and lies away from the lips
        near_m = (smooth(.046, .022, np.hypot(x, (z + .0665) * 1.5)) * smooth(.02, -.01, y))[:, None]
        d = d * (1 - near_m) + near_m * (unit(m + 1e-6) * [1.5, 0, 1] + np.array([0, .25, -.35]))
        d += .10 * np.stack([np.sin(T @ q) for q in ([90., 60., 130.], [-110., 80., 70.], [60., -120., 90.])], 1) + rng.normal(0, .06 if k == 2 else .035, d.shape)
        stand = ruff(T)
        d += np.stack([.55 * sd * stand, .35 * stand, -.1 * stand], 1)
        ear = np.exp(-((z + .004) / .022) ** 2 - (slit(y, z) / .016) ** 2) * smooth(.050, .062, x)
        d[:, 1] += 1.1 * np.sign(slit(y, z)) * ear
        seat = cKDTree(P[rng.choice(many, 120)]).query(P + rng.normal(0, .003, P.shape))[1]         # hair lies in clumps, and some lie across others
        turn = rng.normal(0, .14, 120) * np.where(rng.random(120) < .13, 2.3, 1)
        if k > 2:
            over = smooth(.055, .088, z) * smooth(.13, .06, y)
            d[:, 0] += .9 * over * np.tanh((T[:, 0] - .012 - .05 * (y - .03)) / .008)
            d = unit(d)
            d += np.cross(hq.N[near], d) * turn[seat][:, None]
        long = want[near] * (1.55 if k == 2 else 1.5) * st.get("long", 1) * rng.uniform(.75, 1.2, many) * u
        over = smooth(-.088, -.112, z) * smooth(.055, .030, y)                  # in front it falls over the collar, at the nape it goes down inside
        tuck = smooth(-.118, -.140, z) * (1 - over)
        long = np.maximum(long * (rng.uniform(.78, 1.22, 120)[seat] if k > 2 else 1) * (1 - .86 * over), .0036 * u)
        level = rng.random(many)
        tex = np.where(level < .55, rng.integers(0, 4, many), rng.integers(3, 8, many))
        white = old * smooth(.052, .020, np.hypot(x / 1.5, z + .078)) * smooth(.05, .01, y) + old * .25 * smooth(.02, .05, z) * smooth(.04, .0, y)
        coat = np.where(rng.random(many) < white, 2, np.where(rng.random(many) < smooth(.0045, .0120, want[near]), 1, 0))
        rise = st["lift"] * np.minimum(1, long / (.016 * u)) * (.35 + .65 * level) * (1 - .8 * tuck)
        rise = rise * (rng.uniform(.6, 1.7, 120)[seat] if k > 2 else 1)
        off = (.0160 * over + .0120 * stand + .0018 * smooth(.02, .07, z)) * np.minimum(1, long / (.02 * u)) * (.4 + .6 * level)
        flat, N, F_, uv = locks(rng, hq, tree, P, d, long, rise, off, st["width"], tex, coat, u, k)
        tip = (flat[:, 2].reshape(many, -1).min(1) - hq.P[near, 2]) / u + z    # no tuft comes out through the collar by itself
        F_, uv = (q[~((tip < (-.139 if k > 2 else -.150)) & (y < .05))[F_[:, 0] // (k * 2)]] for q in (F_, uv))
        parts.append((flat, N, F_ + sum(len(q_[0]) for q_ in parts), uv, np.repeat(near, k * 2)))
    V, N, F_, uv, root = (np.concatenate(a) for a in zip(*parts))
    some = [(0, len(parts[0][0])), (len(parts[0][0]), len(V))]
    for (a, b), least in zip(some, (1.1e-3, 1.5e-3)):
        own = (F_[:, 0] >= a) & (F_[:, 0] < b)
        yield V[a:b], N[a:b], F_[own] - a, uv[own], hq.W[root[a:b]], {n: dd[root[a:b]] for n, dd in shapes.items()}, least


def bearded(T):
    """How long a full short beard is at a place, as a share of its length: cheeks, jaw and chin, and a moustache. Never on the lips, nor under the jaw where the collar stands."""
    x, y, z = np.abs(T[:, 0]), T[:, 1], T[:, 2]
    w = .0016 * np.sin(T @ [410., 330., 520.]) + .0010 * np.sin(T @ [-930., 610., 770.])
    line = np.interp(y, [-.02, .0, .02, .045, .065, .078], [-.054, -.053, -.050, -.040, -.022, -.004])
    cheek = smooth(0, -.007, z - line + w) * smooth(.020, .034, x + .6 * np.maximum(0, -.072 - z))
    chin = smooth(-.0765, -.0810, z + w * .5)
    lip = smooth(.0355, .0300, x) * smooth(-.0480, -.0510, z + w * .5) * smooth(.0008, .0030, x)
    lips = np.hypot(np.maximum(x - .0235, 0), (z + .0665) * 1.25) + w * .5
    nose = np.hypot(np.maximum(x - .0095, 0), np.maximum(np.abs(z + .0430) - .0040, 0))
    on = np.maximum(np.maximum(cheek, chin), lip) * smooth(.0082, .0125, lips) * smooth(.0010, .0045, nose)
    return on * smooth(.080, .070, y) * smooth(-.124, -.110, z + .55 * np.maximum(y - .015, 0)) * smooth(-.30, -.2, T[:, 2])


def beard(p, hq, st, shapes, seed=23):
    """A short full beard, lock by lock. st: many, long (meters), width, lift, tones as for fur, gray (share of white locks; the chin whitens first)."""
    rng, u = np.random.default_rng(seed), p.scale * p.spec.get("head", 1)
    on = bearded(hq.T)
    f = hq.faces[on[hq.faces].min(1) > .12]
    A, B, C, E = (hq.P[f[:, i]] for i in range(4))
    w = np.linalg.norm(np.cross(C - A, E - B), axis=1) * (.35 + .65 * on[f].mean(1)) * (1 + 1.1 * smooth(.034, .026, np.abs(hq.T[f].mean(1)[:, 0])) * smooth(-.075, -.060, hq.T[f].mean(1)[:, 2]))
    many = st["many"]
    pick = rng.choice(len(f), many, p=w / w.sum())
    a, b = rng.random((2, many, 1))
    P = (A[pick] * (1 - a) + B[pick] * a) * (1 - b) + (E[pick] * (1 - a) + C[pick] * a) * b
    tree = cKDTree(hq.P)
    near = tree.query(P)[1]
    T = hq.T[near]
    x, z, sd = np.abs(T[:, 0]), T[:, 2], np.sign(T[:, 0])
    lip = smooth(-.074, -.064, z) * smooth(.040, .030, x)
    d = np.stack([sd * (.22 * (1 - lip) + .95 * lip), np.full(many, .12), -1. + .35 * lip], 1)
    seat = cKDTree(P[rng.choice(many, 90)]).query(P + rng.normal(0, .003, P.shape))[1]
    d = d + rng.normal(0, .17, (90, 3))[seat] + rng.normal(0, .12, d.shape)
    long = st["long"] * u * (.45 + .55 * on[near]) * (1 + .45 * smooth(-.082, -.100, z) * smooth(.045, .02, x) - .35 * lip) * rng.uniform(.7, 1.25, many)
    level = rng.random(many)
    white = st.get("gray", .4) * (.55 + .9 * smooth(.045, .012, x) * smooth(-.070, -.085, z))
    tone = np.where(rng.random(many) < white, 2, np.where(rng.random(many) < .5, 1, 0))
    V, N, F_, uv = locks(rng, hq, tree, P, d, long, st["lift"] * (.3 + .9 * level), .0030 * level * (1 + smooth(-.085, -.1, z)), st["width"], rng.integers(0, 8, many), tone, u, 3)
    root = np.repeat(near, 6)
    return V, N, F_, uv, hq.W[root], {n: q[root] for n, q in shapes.items()}


def check(p, hq):
    """Do the lids close, and does nothing go through the eye?"""
    gaps = {}
    for n in ("rest", "blink", "squint", "smile", "look_down", "viseme_aa"):
        P = hq.P + (np.asarray(hq.S @ p.bent[n]) if n != "rest" else 0)
        tri = torch.tensor(np.concatenate([hq.faces[:, [0, 1, 2]], hq.faces[:, [0, 2, 3]]]), device=D)
        c, r = p.ball[1]
        k = 9000
        xyz = tens(np.stack([(P[:, 0] - c[0]) * k + 200, (c[2] - P[:, 2]) * k + 200, P[:, 1] - c[1] + 1], 1))
        t, b = raster(xyz, tri, 400, 400)
        z = torch.where(t >= 0, blend(t, b, tri, xyz[:, 2:])[..., 0], 9.)
        yy, xx = torch.meshgrid((torch.arange(400, device=D) - 200) / k, (torch.arange(400, device=D) - 200) / k, indexing="ij")
        d2 = r * r - xx ** 2 - yy ** 2
        ball = torch.where(d2 > 0, 1 - d2.clamp(min=0).sqrt(), 9.)
        seen = (ball < z) & (ball < 9)
        gaps[n] = round(float(seen.sum()) / k / k * 1e6, 1)
    print("EYE SHOWS, square mm:", gaps)


# ---------------------------------------------------------------- the peoples

def young(s):
    """A teenager: the trunk lags behind the limbs, bones are still light, the people's sign is two thirds grown and the skin is smooth and a little oily."""
    s["height"] *= .94
    s["head_size"] = s.get("head_size", 1) * 1.015
    s["face"] = {k: v * (.45 if k.startswith(("head/", "chin/", "nose/", "eyebrows/")) else .7) for k, v in s["face"].items() if "bag" not in k and "laugh" not in k}
    s["face"].update({"head/head-age-decr": .55, "cheek/cheek-volume-incr_both": .25, "cheek/cheek-bones-incr_both": 0, "neck/neck-scale-horiz-decr": .35, "eyes/eye-height2-decr_both": .35, "eyes/eye-height3-decr_both": .25,
                      # hips and chest are not grown yet, arms and legs are thin
                      "torso/torso-scale-horiz-decr": .35, "torso/measure-bust-circ-decr": .6, "torso/measure-hips-circ-decr": .8, "hip/hip-scale-horiz-decr": .7, "hip/hip-scale-depth-decr": .35, "buttocks/buttocks-volume-decr": .7,
                      "legs/measure-thigh-circ-decr": .7, "legs/upperleg-fat-decr_both": .5, "legs/measure-calf-circ-decr": .5, "torso/torso-scale-depth-decr": .3})
    s.setdefault("shoulders", {})["narrow"] = s.get("shoulders", {}).get("narrow", 0) * .5
    for k in s["warp"].values():
        for n in k:
            k[n] *= .67
    for name in ("orbit",):
        if name in s["layers"]:
            s["layers"][name] = dict(high=.0030, cheek=.0016)
    s["layers"].pop("creases", None)
    k = s["skin"]
    k["photo"] = ["young_" + n.split("_", 1)[1] for n in k["photo"]]
    k.update(folds=.15, spots=0, contrast=k["contrast"] * .55, oil=k.get("oil", .08) + .04, flush=k.get("flush", .16) + .10)
    k["grain"] = {**k["grain"], "pores": k["grain"]["pores"] * .6, "net": k["grain"]["net"] * .6}
    if "shields" in s["layers"]:                 # the last plate comes last
        k = s["layers"]["shields"]
        s["layers"]["shields"] = {**k, "high": .0030, "plates": k["plates"][:-1]}
    if "bared_bone" in s["layers"]:              # the bone is still under soft skin
        s["layers"]["bared_bone"] = {**s["layers"]["bared_bone"], "high": .0008, "color": .22}
    if s.get("pins"):
        s["pins"] = 1
    s["brawn"] = .5


AGES = dict(
    teenager=dict(body=dict(age=.31, muscle=.42, weight=.40), then=young),
    young_adult=dict(body=dict(age=.5), skin=dict(folds=.7, spots=0)),
    adult={},
    elder=dict(body=dict(age=.95), add=dict(face={"cheek/cheek-volume-decr_both": .4, "eyes/eye-bag-incr_both": .5, "head/head-age-incr": .5}), skin=dict(folds=1.8, spots=.30)))

MAROWEN_BARE = [(a, w - .0015) for a, w in zip(*KEEL)][1:-2] + [(128, .018), (146, .0)]          # hair begins on the slope of the ridge

PEOPLE = dict(
    oshene=dict(
        height=2.05, head_size=1.02, earless=1.0, wrap=.5, pins=5, collar=-.176, collar_top=-.130, brawn=.55, lean=1.25, shoulders=dict(drop=.026),
        body=dict(gender=.45, age=.66, muscle=.42, weight=.30, proportions=.62, height=.85), origin=(.15, .45, .40),
        face={"head/head-oval": .3, "chin/chin-width-decr": .15, "nose/nose-scale-horiz-decr": .75, "nose/nose-volume-decr": .5, "nose/nose-scale-vert-incr": .5,
              "nose/nose-scale-depth-decr": .35, "nose/nose-hump-decr": .3, "nose/nose-flaring-decr": .7, "mouth/mouth-scale-horiz-decr": .35, "mouth/mouth-upperlip-volume-decr": .5,
              "mouth/mouth-philtrum-volume-incr": .5, "mouth/mouth-angles-up": .12, "cheek/cheek-bones-incr_both": .25, "cheek/cheek-volume-decr_both": .45, "eyes/eye-scale-incr_both": 1.0,
              "eyes/eye-eyefold-down_both": .4, "neck/neck-scale-vert-incr": 1.0, "neck/measure-neck-height-incr": .9, "neck/neck-scale-horiz-decr": .55,
              "hands/hand-fingers-length-incr_both": .9, "hands/hand-fingers-diameter-decr_both": .4, "torso/torso-scale-horiz-decr": .3, "torso/measure-shoulder-dist-decr": .4, "eyebrows/eyebrows-trans-forward": .2},
        warp=dict(saddle_skull={}),
        layers=dict(mantle=dict(dark=.30, low=.055, size=.016, throat=.35), rim=dict(high=.0018), ear_slit={}, neck_lines={}, veins={}),
        hands=dict(cords=1.25, blood=.8, nail=(.9, 1.1)),
        skin=dict(photo=["middleage_caucasian_female", "old_caucasian_female", "middleage_asian_male"], base=(.185, .145, .235), blood=(.60, .42, .78), vein=(.100, .085, .205), pale=(.33, .28, .37), contrast=.62, mottle=.10, sun=.08, nail=(.20, .15, .27),
                  flush=.14, folds=1.0, rough=.47, oil=.06, wetskin=(.26, .11, .25), mouth=(.10, .025, .09), darkhue=(.05, .0, .18), grain=dict(size=.00080, pores=.45, net=1.1, deep=.8), scatter=(.0040, .0022, .0034), under=(.55, .22, .75)),
        eyes=dict(iris=30, pupil=13, inner=(.14, .070, .085), outer=(.070, .030, .075), edge=(.010, .005, .014), white=(.34, .31, .38), vein=(.70, .50, .85), veined=.6),
        teeth=(.74, .70, .72), tongue=(.45, .25, .55), suit=(.075, .072, .070), trim=(.034, .031, .036)),
    brannoc=dict(
        height=1.56, head_size=1.15, collar=-.140, collar_high=.011, brawn=1.1, lean=.75, shoulders=dict(drop=.018, narrow=.034, slope=.020),
        body=dict(gender=.0, age=.66, muscle=.54, weight=.66, proportions=.30, height=.10), origin=(.10, .25, .65),
        face={"head/head-square": .35, "chin/chin-width-incr": .35, "chin/chin-bones-incr": .25, "eyebrows/eyebrows-trans-up": .55, "eyes/eye-height2-incr_both": .30, "nose/nose-scale-vert-decr": .10, "nose/nose-scale-horiz-decr": .30, "nose/nose-volume-decr": .25, "nose/nose-scale-depth-decr": .45, "nose/nose-point-down": .12, "eyes/eye-corner2-up_both": .45, "nose/nose-flaring-decr": .5, "nose/nose-nostrils-width-decr": .5, "nose/nose-width3-decr": .2,
              "nose/nose-point-width-decr": .35, "nose/nose-hump-decr": 1.0, "mouth/mouth-scale-horiz-incr": .30, "mouth/mouth-lowerlip-volume-decr": .45, "mouth/mouth-upperlip-volume-decr": .6, "mouth/mouth-cupidsbow-decr": .5, "mouth/mouth-laugh-lines-in": .15, "mouth/mouth-angles-up": .26,
              "cheek/cheek-volume-incr_both": .60, "ears/ear-scale-decr_both": .3,
              "neck/neck-scale-horiz-incr": .7, "neck/neck-scale-depth-incr": .6, "neck/neck-scale-vert-decr": 1.0, "legs/upperlegs-height-decr": .7, "legs/lowerlegs-height-decr": .7,
              "hands/hand-fingers-diameter-incr_both": .8, "hands/hand-fingers-length-decr_both": .5, "hands/hand-scale-incr_both": .4, "torso/torso-scale-depth-incr": .4, "torso/measure-shoulder-dist-decr": 1.0, "arms/upperarm-shoulder-muscle-decr_both": .8, "arms/measure-upperarm-circ-decr": .25},
        warp=dict(low_skull=dict(nose=.0004, low=.020, broad=.085), mold=dict(jaw=.125, high=.003)),
        layers=dict(freckles=dict(dark=.85, size=.0034), orbit=dict(cheek=.0015, high=.0060), wedge=dict(high=.0012, wide=.0080), roots=dict(dark=.25), creases=dict(rows=[(-.045, .0095, 4, True)])),
        hands=dict(cords=.7, folds=1.3, blood=.35, nail=(1.1, .85)),
        skin=dict(photo=["old_caucasian_female", "middleage_caucasian_female", "middleage_asian_female"], base=(.108, .103, .102), blood=(.86, .64, .58), pale=(.25, .235, .215), contrast=.60, mottle=.17, sun=.14, nail=(.20, .17, .14), spots=.05,
                  flush=.06, folds=.95, rough=.64, oil=.03, brow_oil=.3, wetskin=(.36, .09, .06), mouth=(.13, .035, .03), grain=dict(size=.00125, pores=1.3, net=1.2, deep=1.3), scatter=(.0032, .0011, .0006), darkhue=(1.10, .40, -.30), under=(.60, .34, .26)),
        eyes=dict(iris=24, pupil=8.0, inner=(.20, .19, .13), outer=(.085, .088, .070), edge=(.020, .018, .016), white=(.40, .34, .28), vein=(.90, .45, .36), veined=.9),
        lashes="eyelashes02", lash_color=(.10, .075, .050), brows=dict(line=[(.011, .0235), (.024, .0270), (.040, .0265), (.054, .0195)], many=210, long=.0080, thick=.00016, high=.0046, color=(.25, .175, .105)), teeth=(.74, .64, .48), suit=(.030, .022, .021), trim=(.022, .020, .020),
        hair=dict(kind="swept", color=(.50, .45, .37), length=.135, lift=.013, back=.36, wave=.0014, turns=.7, single=420, brow=.046, cards=880, fine=100, width=.0060, part=.55, nape=-.046)),
    kesh=dict(
        height=1.95, head_size=1.05, earless=1.0, collar=-.140, collar_high=.016, brawn=1.0, shoulders=dict(drop=.020, narrow=.014, slope=.020),
        body=dict(gender=.80, age=.55, muscle=.80, weight=.48, proportions=.80, height=.60), origin=(.15, .35, .50),
        face={"head/head-rectangular": .25, "chin/chin-width-incr": .35, "chin/chin-bones-incr": .2, "nose/nose-scale-depth-decr": 1.0, "nose/nose-volume-decr": .8, "nose/nose-hump-decr": .6, "nose/nose-scale-vert-incr": .3, "chin/chin-height-incr": .25,
              "nose/nose-width1-decr": .3, "nose/nose-width2-decr": .2, "nose/nose-scale-horiz-decr": 1.0, "nose/nose-point-width-decr": .7, "nose/nose-nostrils-width-decr": .8, "nose/nose-flaring-decr": 1.0, "eyes/eye-corner2-up_both": .5, "mouth/mouth-scale-horiz-incr": .4, "mouth/mouth-upperlip-volume-decr": .5, "mouth/mouth-lowerlip-volume-decr": .4,
              "mouth/mouth-philtrum-volume-decr": .5, "cheek/cheek-bones-incr_both": .2, "eyes/eye-height2-incr_both": .35, "eyes/eye-height1-incr_both": .2, "eyes/eye-height3-incr_both": .2, "eyes/eye-scale-incr_both": .25, "eyebrows/eyebrows-trans-forward": .2,
              "neck/neck-scale-horiz-incr": .5, "neck/neck-scale-depth-incr": .3, "hands/hand-scale-incr_both": .3, "torso/measure-shoulder-dist-decr": .6, "arms/upperarm-shoulder-muscle-decr_both": .8, "arms/measure-upperarm-circ-decr": .2},
        warp=dict(level_face=dict(mouth=.08, wide=.0105, tip=.50)),
        layers=dict(mantle=dict(dark=1.0, size=.0085, low=.022), scales={}, hearing_plate=dict(at=(.1240, -.0180)), shields=dict(plates=[(-.036, -.018, .050, -.040, .037), (.010, -.036, .106, -.030, .043)]), batch_mark={}),
        hands=dict(cords=.9, folds=.8, blood=.0, nail=(1.05, .9)),
        skin=dict(horn=(.060, .048, .036), photo=["young_caucasian_male", "young_asian_male", "young_african_male"], even=1.0, base=(.140, .122, .103), blood=(.80, .62, .66), pale=(.30, .27, .22), contrast=.45, mottle=.10, sun=.16, nail=(.10, .070, .045),
                  flush=.06, folds=.8, rough=.57, oil=.03, wetskin=(.17, .10, .10), mouth=(.09, .035, .035), darkhue=(.0, .0, .06), grain=dict(size=.00095, pores=.10, net=.5, deep=.8), scatter=(.0022, .0016, .0016), under=(.45, .35, .40)),
        eyes=dict(iris=29, pupil=6.2, pupil_wide=2.7, inner=(.56, .33, .065), outer=(.26, .12, .022), edge=(.040, .018, .008), white=(.26, .25, .25), vein=(.80, .62, .60), veined=.4),
        teeth=(.70, .68, .55), tongue=(.40, .32, .36), suit=(.035, .032, .085), trim=(.020, .021, .024)),
    lorune=dict(
        height=1.78, head_size=1.02, collar=-.150, collar_high=.022, brawn=.45, lean=1.3, shoulders=dict(drop=.026, narrow=.012, slope=.018),
        body=dict(gender=1.0, age=.80, muscle=.38, weight=.30, proportions=.55, height=.55), origin=(.15, .25, .60),
        face={"mouth/mouth-angles-up": .28, "head/head-oval": .35, "head/head-scale-horiz-decr": .35, "chin/chin-width-incr": .15, "chin/chin-bones-incr": .55, "head/head-age-incr": .6, "mouth/mouth-laugh-lines-in": .6, "chin/chin-height-incr": .30, "nose/nose-scale-vert-decr": .50, "nose/nose-scale-horiz-decr": .25, "nose/nose-hump-decr": .7, "nose/nose-scale-depth-decr": .75,
              "nose/nose-point-up": .25, "mouth/mouth-trans-up": .45, "nose/nose-flaring-decr": .3, "mouth/mouth-scale-horiz-decr": .10, "mouth/mouth-upperlip-volume-decr": .5, "mouth/mouth-lowerlip-volume-decr": .2, "mouth/mouth-philtrum-volume-decr": .2,
              "cheek/cheek-volume-decr_both": .45, "cheek/cheek-bones-incr_both": .45, "eyes/eye-scale-incr_both": .45, "eyes/eye-bag-incr_both": .45, "ears/ear-scale-decr_both": .35, "ears/ear-trans-down_both": .5,
              "ears/ear-wing-decr_both": .4, "neck/neck-scale-vert-incr": .5, "neck/neck-scale-horiz-decr": .45, "hands/hand-fingers-length-incr_both": .6, "hands/hand-fingers-diameter-decr_both": .4, "torso/torso-scale-horiz-decr": .2},
        warp=dict(hard_skull=dict(brow=.0036, bridge=.0010, cheek=.0, temple=.0, angle=.0040, hollow=.0, flat=.0, top=.0, chin=.0015, sunk=.0008), mold=dict(eyes=.12, apart=.03, wide=-.03, high=.006, back=.008, long=.003, jaw=-.06, cheek=.0015, hollow=.0040)),
        layers=dict(mantle=dict(dark=.10, low=.050, size=.020, throat=.20), roots=dict(dark=.75, line=.010), veins=dict(strength=.45), violet=dict(much=.95), fan_bed=dict(path=[(.0705, .096, -.030), (.0670, .102, -.046), (.0610, .107, -.063), (.0540, .112, -.080), (.0470, .117, -.094)])),
        fans=dict(path=[(.0705, .096, -.030), (.0670, .102, -.046), (.0610, .107, -.063), (.0540, .112, -.080), (.0470, .117, -.094)], long=[.034, .054, .064, .058, .036], spread=1.15, ribs=9, open=.42, scallop=.06, edge=(.150, .115, .215), rib=(.47, .45, .50), lines=((1, .8), (2, .5), (3, .9), (4, .6), (4.2, .3), (6, .7))),
        hands=dict(cords=1.2, folds=1.2, blood=.7, nail=(.9, 1.1)),
        skin=dict(photo=["old_caucasian_male", "middleage_caucasian_male", "middleage_asian_male"], base=(.222, .222, .232), blood=(.78, .58, .74), vein=(.130, .070, .200), pale=(.44, .43, .48), contrast=.72, mottle=.12, sun=.10, nail=(.33, .30, .36), spots=.08,
                  flush=.10, folds=1.35, rough=.55, oil=.03, wetskin=(.34, .15, .27), mouth=(.12, .03, .065), grain=dict(size=.00085, pores=.55, net=1.4, deep=1.0), scatter=(.0036, .0021, .0030), under=(.62, .34, .62)),
        eyes=dict(iris=29, pupil=12, inner=(.36, .42, .50), outer=(.19, .25, .34), edge=(.018, .024, .040), white=(.46, .43, .38), vein=(.85, .50, .48), veined=.7),
        lashes="eyelashes01", lash_color=(.30, .29, .27), brows=dict(line=[(.010, .0200), (.024, .0240), (.040, .0225), (.053, .0150)], many=120, long=.0090, thick=.00014, high=.0036, color=(.42, .41, .38)),
        hair=dict(kind="swept", color=(.42, .42, .41), length=.052, lift=.005, back=.9, wave=0, single=600, cards=620, fine=140, line=.010, width=.0064, part=0, nape=-.030, clear=True, loose=.35),
        teeth=(.74, .68, .54), suit=(.085, .075, .062), trim=(.050, .034, .022)),
    marowen=dict(
        height=1.75, head_size=1.03, collar=-.150, collar_high=.012, brawn=1.0, lean=.95, shoulders=dict(drop=.016, narrow=.010, slope=.014),
        body=dict(gender=1.0, age=.66, muscle=.66, weight=.50, proportions=.60, height=.50), origin=(.30, .20, .50),
        face={"head/head-square": .15, "chin/chin-width-incr": .45, "chin/chin-prominent-incr": .15, "nose/nose-scale-horiz-decr": .30, "nose/nose-scale-depth-decr": .40, "nose/nose-point-width-decr": .4, "nose/nose-point-down": .18, "nose/nose-flaring-decr": .8, "nose/nose-nostrils-width-decr": .8, "nose/nose-hump-decr": .5,
              "mouth/mouth-scale-horiz-incr": .55, "mouth/mouth-angles-up": .36, "mouth/mouth-upperlip-volume-decr": .35, "chin/chin-bones-incr": .35, "mouth/mouth-laugh-lines-in": .5, "cheek/cheek-bones-incr_both": .5, "cheek/cheek-volume-incr_both": .15, "eyes/eye-height2-incr_both": .15,
              "eyes/eye-bag-incr_both": .3, "ears/ear-scale-decr_both": .75, "ears/ear-wing-decr_both": 1.0, "neck/neck-scale-horiz-incr": .85, "neck/neck-scale-depth-incr": .5, "hands/hand-scale-incr_both": .5,
              "torso/torso-vshape-incr": .25, "torso/torso-scale-vert-incr": .25, "arms/upperarm-shoulder-muscle-decr_both": .3},
        warp=dict(mold=dict(eyes=.15, apart=.20, wide=.055, high=-.010, square=.11, back=.012, jaw=.085, cheek=.0020, flat=.003), hard_skull=dict(brow=.0040, bridge=.0, cheek=.0, temple=.0, angle=.0020, hollow=.0, flat=.0, top=.0, chin=.0015, sunk=.0016), webs={}, uneven={}),
        layers=dict(countershade=dict(low=-.098, dark=.86), clay=dict(warm=.12, cool=.45), keel={}, roots=dict(dark=1.2, bare=MAROWEN_BARE)),
        hair=dict(kind="swept", color=(.125, .072, .038), length=.085, lift=.007, back=.75, wave=.0016, turns=1.0, single=500, cards=520, fine=140, width=.0076, part=0, nape=-.072, loose=.40, ridge=[(4, .0002), (8, .090), (200, .090)], bare=MAROWEN_BARE),
        hands=dict(cords=1.0, folds=1.1, blood=.4, nail=(1.05, .95)),
        skin=dict(photo=["middleage_caucasian_male", "middleage_asian_male", "old_caucasian_male"], base=(.138, .149, .136), blood=(.94, .78, .72), vein=(.105, .122, .120), pale=(.33, .35, .32), contrast=.85, mottle=.13, sun=.08, nail=(.30, .18, .11), spots=.25,
                  flush=.10, folds=1.45, rough=.63, oil=.13, brow_oil=.15, darkhue=(.02, .46, .58), wetskin=(.34, .13, .10), mouth=(.15, .025, .022), grain=dict(size=.00105, pores=.9, net=1.3, deep=1.1), scatter=(.0035, .0013, .0008), under=(.62, .48, .38)),
        eyes=dict(iris=27, pupil=6.5, inner=(.20, .175, .070), outer=(.085, .100, .046), edge=(.016, .020, .012), white=(.44, .40, .33), vein=(.88, .46, .36), veined=.9),
        lashes="eyelashes01", lash_color=(.035, .022, .015), brows=dict(line=[(.0155, .0165), (.026, .0205), (.040, .0200), (.055, .0125)], many=180, long=.0085, thick=.00013, high=.0062, color=(.060, .034, .019)), teeth=(.78, .72, .58), suit=(.022, .060, .066), trim=(.050, .046, .038)),
    stelk=dict(
        height=1.85, head_size=1.02, collar=-.146, collar_high=.026, brawn=.85, lean=1.15, shoulders=dict(drop=.012, narrow=.032, slope=.008),
        body=dict(gender=1.0, age=.66, muscle=.60, weight=.36, proportions=.70, height=.60), origin=(.20, .45, .35),
        face={"mouth/mouth-angles-up": .16, "head/head-square": .30, "head/head-scale-horiz-decr": .30, "head/head-age-incr": .35, "mouth/mouth-laugh-lines-in": .55, "eyes/eye-corner2-up_both": .35, "eyes/eye-bag-incr_both": .15, "chin/chin-width-incr": .70, "chin/chin-height-incr": .2, "chin/chin-bones-incr": .3, "nose/nose-scale-horiz-decr": .5, "nose/nose-flaring-decr": .5, "nose/nose-hump-decr": .3, "nose/nose-point-width-decr": .2, "mouth/mouth-upperlip-volume-decr": .9,
              "mouth/mouth-lowerlip-volume-decr": .9, "mouth/mouth-cupidsbow-decr": .8, "mouth/mouth-scale-horiz-incr": .1, "mouth/mouth-philtrum-volume-decr": .4, "cheek/cheek-bones-incr_both": .25, "cheek/cheek-volume-decr_both": .35, "eyes/eye-height1-decr_both": .2, "eyes/eye-height2-decr_both": .1,
              "eyes/eye-height3-decr_both": .15, "ears/ear-wing-decr_both": .9, "ears/ear-scale-decr_both": .25, "ears/ear-lobe-decr_both": .8, "neck/neck-scale-horiz-decr": .1, "hands/hand-fingers-length-incr_both": .2, "arms/upperarm-shoulder-muscle-decr_both": .5},
        warp=dict(mold=dict(eyes=.02, apart=.02, wide=-.060, long=.009, jaw=-.03), hard_skull=dict(hollow=.0015, cheek=.0056, temple=.0040), uneven=dict(much=1.3)),
        layers=dict(mantle=dict(dark=.16, low=.050, size=.014, throat=.15), bared_bone=dict(high=.0012, parts=[[(-.038, -.0270, .006), (-.016, -.0230, .013), (.006, -.0200, .018), (.034, -.0170, .018), (.060, -.0110, .007)], [(.040, -.040, .006), (.042, -.062, .019), (.036, -.080, .024), (.012, -.096, .018), (-.018, -.105, .006)]]), cracks={}, roots=dict(dark=1.25)),
        hands=dict(cords=1.0, folds=1.0, blood=.25, nail=(1.0, 1.0)),
        skin=dict(photo=["middleage_caucasian_male", "middleage_asian_male", "old_caucasian_male"], base=(.135, .146, .102), blood=(.84, .62, .58), pale=(.36, .36, .27), horn=(.260, .252, .182), contrast=.60, mottle=.09, sun=.06, nail=(.20, .18, .125),
                  flush=.10, spots=.10, folds=1.6, rough=.58, oil=.02, wetskin=(.28, .14, .11), mouth=(.11, .035, .03), darkhue=(.05, .05, .0), grain=dict(size=.00070, pores=.45, net=.7, deep=.7), scatter=(.0026, .0018, .0011), under=(.55, .42, .25)),
        eyes=dict(iris=25, pupil=6.0, inner=(.20, .23, .15), outer=(.10, .125, .085), edge=(.014, .018, .014), white=(.42, .41, .34), vein=(.84, .56, .46), veined=.6),
        lashes="eyelashes01", lash_color=(.02, .02, .016), brows=dict(line=[(.0115, .0155), (.026, .0190), (.040, .0205), (.054, .0175)], many=240, long=.0078, thick=.00011, high=.0060, color=(.030, .030, .022)),
        teeth=(.74, .70, .58), suit=(.060, .062, .052), trim=(.045, .047, .040)),
    selvane=dict(
        height=1.80, head_size=.99, earless=1.0, collar=-.146, collar_high=.030, brawn=.55, lean=1.25, shoulders=dict(drop=.016, narrow=.022, slope=.018),
        body=dict(gender=.12, age=.68, muscle=.46, weight=.32, proportions=.72, height=.60), origin=(.10, .45, .45),
        face={"mouth/mouth-angles-up": .20, "chin/chin-width-decr": .55, "chin/chin-height-incr": .15, "nose/nose-scale-horiz-decr": .55, "nose/nose-flaring-decr": .5, "nose/nose-hump-incr": .15, "nose/nose-scale-vert-incr": .2, "nose/nose-point-width-decr": .3,
              "mouth/mouth-upperlip-volume-decr": .20, "mouth/mouth-lowerlip-volume-decr": .05, "eyes/eye-bag-incr_both": .3, "mouth/mouth-cupidsbow-decr": .5, "mouth/mouth-scale-horiz-incr": .1, "mouth/mouth-laugh-lines-in": .45, "cheek/cheek-bones-incr_both": .75,
              "cheek/cheek-volume-decr_both": .65, "eyes/eye-scale-incr_both": .8, "eyes/eye-height2-decr_both": .75, "eyes/eye-height1-decr_both": .3, "eyes/eye-height3-decr_both": .3, "neck/neck-scale-vert-incr": .35, "neck/neck-scale-horiz-decr": .35,
              "hands/hand-fingers-length-incr_both": .35, "hands/hand-fingers-diameter-decr_both": .3, "torso/measure-shoulder-dist-decr": .3},
        warp=dict(mold=dict(eyes=.20, apart=.06, wide=-.03, high=.003, back=.010, long=.004, jaw=-.09, cheek=.0032, hollow=.0030), uneven={}),
        layers=dict(mantle=dict(dark=.45, low=.030, size=.018, throat=.25), long_brow={}, long_ear={}, dusk_patch={}, roots=dict(dark=.45, low=-.008)),
        hands=dict(cords=1.0, folds=1.0, blood=.3, nail=(.95, 1.05)),
        skin=dict(photo=["middleage_caucasian_female", "middleage_asian_female", "old_caucasian_female"], base=(.138, .114, .162), blood=(.80, .56, .74), vein=(.13, .14, .22), pale=(.24, .26, .32), contrast=.68, mottle=.11, sun=.03, nail=(.16, .17, .21), spots=.06,
                  flush=.14, folds=1.2, rough=.60, oil=.05, brow_oil=.3, wetskin=(.30, .15, .22), mouth=(.11, .03, .055), darkhue=(.0, .05, .22), grain=dict(size=.00080, pores=.55, net=1.1, deep=.8), scatter=(.0030, .0022, .0024), under=(.50, .30, .55)),
        eyes=dict(iris=39, pupil=19, inner=(.25, .215, .26), outer=(.110, .092, .135), edge=(.022, .014, .026), deep=(.016, .0055, .0080), white=(.42, .40, .41), vein=(.80, .52, .62), veined=.6),
        lashes="eyelashes01", lash_color=(.05, .05, .06), brows=dict(line=[(.0120, .0195), (.027, .0235), (.042, .0240), (.060, .0185)], many=220, long=.0080, thick=.00011, high=.0045, color=(.30, .30, .33)),
        hair=dict(kind="bun", color=(.205, .20, .235), lift=.005, cards=350, fine=760, width=.0066, wave=0, nape=-.008, loose=.45),
        teeth=(.76, .72, .62), suit=(.040, .040, .062), trim=(.050, .040, .062)),
    ombrey=dict(
        height=1.90, head_size=1.02, collar=-.146, collar_high=.024, brawn=.95, lean=1.1, shoulders=dict(drop=.014, narrow=.020, slope=.012),
        body=dict(gender=1.0, age=.64, muscle=.58, weight=.46, proportions=.72, height=.60), origin=(.20, .35, .45),
        face={"head/head-square": .45, "head/head-rectangular": .25, "chin/chin-width-incr": .45, "chin/chin-bones-incr": .7, "nose/nose-scale-vert-decr": .55, "nose/nose-scale-horiz-decr": .55, "nose/nose-width3-decr": .5, "nose/nose-volume-decr": .3, "mouth/mouth-trans-up": .3, "mouth/mouth-angles-up": .24, "nose/nose-scale-depth-decr": .5, "nose/nose-hump-decr": .7, "nose/nose-flaring-decr": .9,
              "nose/nose-nostrils-width-decr": .7, "nose/nose-point-width-decr": .35, "mouth/mouth-upperlip-volume-decr": .6, "mouth/mouth-lowerlip-volume-decr": .3, "eyes/eye-bag-incr_both": .35, "head/head-age-incr": .35, "mouth/mouth-laugh-lines-in": .5, "mouth/mouth-scale-horiz-incr": .1, "mouth/mouth-trans-backward": .5, "cheek/cheek-bones-incr_both": .35, "cheek/cheek-volume-decr_both": .25,
              "eyes/eye-scale-incr_both": .25, "eyes/eye-height2-incr_both": .35, "eyes/eye-height1-incr_both": .2, "eyes/eye-height3-incr_both": .2, "ears/ear-scale-decr_both": 1.0, "ears/ear-wing-decr_both": .9, "ears/ear-trans-up_both": .7,
              "hands/hand-fingers-length-incr_both": .4, "hands/hand-scale-incr_both": .15, "torso/torso-scale-vert-incr": .3, "arms/upperarm-shoulder-muscle-decr_both": .4},
        warp=dict(hard_skull=dict(brow=.0036, bridge=.0, cheek=.0, temple=.0, angle=.0045, hollow=.0, flat=.0, top=.0, chin=.0022, sunk=.0012), level_face=dict(apart=.13, wide=.0125, tip=.30, crown=.000, full=.0, jaw=.05, eyes=.08, mouth=.0), mold=dict(wide=-.050, high=.008, square=.17, back=.004, long=.002), uneven=dict(much=.9)),
        layers=dict(mantle=dict(dark=.60, low=.055, size=.016, throat=.30), strata=dict(dark=.80), roots=dict(dark=.5, line=.006)),
        hands=dict(cords=.9, folds=.9, blood=.4, nail=(1.15, .95)),
        skin=dict(photo=["middleage_caucasian_male", "young_asian_male", "middleage_asian_male"], base=(.040, .021, .054), blood=(.84, .56, .78), pale=(.185, .120, .200), contrast=.62, mottle=.17, sun=.08, nail=(.20, .12, .11), spots=0,
                  flush=.05, folds=1.6, rough=.62, oil=.03, brow_oil=.3, darkhue=(.05, .0, .0), wetskin=(.24, .080, .085), mouth=(.12, .024, .028), grain=dict(size=.00070, pores=.55, net=1.1, deep=.85), scatter=(.0034, .0014, .0015), under=(.58, .20, .46)),
        eyes=dict(iris=29, pupil=8.5, crescent=True, inner=(.40, .42, .34), outer=(.19, .215, .165), edge=(.030, .030, .026), white=(.46, .42, .39), vein=(.88, .50, .50), veined=.5),
        lashes="eyelashes01", lash_color=(.30, .25, .19), brows=dict(line=[(.0135, .0195), (.027, .0220), (.041, .0220), (.055, .0175)], many=300, long=.0080, thick=.00014, high=.0060, color=(.50, .43, .33)),
        hair=dict(kind="swept", single=500, color=(.55, .52, .44), length=.088, lift=.005, back=1.0, line=.006, wave=.0006, turns=1, cards=660, fine=220, width=.0074, part=0, nape=-.052, loose=.40),
        teeth=(.78, .74, .64), suit=(.030, .034, .052), trim=(.050, .046, .040)),
    hallin=dict(
        height=2.00, head_size=1.09, earless=1.0, collar=-.150, collar_high=.016, brawn=1.15, lean=.95, shoulders=dict(drop=.012, narrow=.012, slope=.008),
        body=dict(gender=1.0, age=.62, muscle=.72, weight=.62, proportions=.55, height=.60), origin=(.10, .40, .50),
        face={"head/head-square": .15, "head/head-age-incr": .3, "mouth/mouth-laugh-lines-in": .3, "chin/chin-width-incr": .20, "chin/chin-prominent-decr": .1, "mouth/mouth-angles-up": .30, "mouth/mouth-scale-horiz-incr": .15,
              "mouth/mouth-trans-backward": .5, "mouth/mouth-upperlip-volume-decr": .7, "mouth/mouth-lowerlip-volume-decr": .6, "mouth/mouth-cupidsbow-decr": .8, "mouth/mouth-philtrum-volume-decr": .6, "cheek/cheek-bones-incr_both": .35,
              "nose/nose-hump-decr": .6, "nose/nose-flaring-decr": .6, "nose/nose-width3-decr": .4, "eyes/eye-scale-incr_both": .55, "eyes/eye-height2-incr_both": .15, "eyebrows/eyebrows-trans-up": .35, "ears/ear-scale-decr_both": 1.0, "ears/ear-wing-decr_both": 1.0,
              "neck/neck-scale-horiz-incr": .6, "neck/neck-scale-depth-incr": .4, "hands/hand-scale-incr_both": .35, "hands/hand-fingers-diameter-incr_both": .4, "forehead/forehead-scale-vert-incr": .1},
        warp=dict(slit_nose={}, mold=dict(eyes=.12, apart=.10, wide=.045, high=.001, square=.03, back=.008, jaw=.04, flat=.004, cheek=.0015), uneven={}, winter_coat={}),
        layers=dict(pelt={}, slits={}),
        hands=dict(cords=.6, folds=1.3, blood=.1, nail=(1.1, .95)),
        skin=dict(horn=(.140, .132, .121), photo=["middleage_caucasian_male", "old_caucasian_male", "middleage_asian_male"], base=(.076, .071, .067), blood=(.84, .66, .66), pale=(.20, .20, .20), contrast=.50, mottle=.16, sun=.08, nail=(.11, .12, .13), spots=0,
                  flush=.10, folds=1.2, rough=.60, oil=.06, brow_oil=.2, darkhue=(.05, .05, .10), wetskin=(.18, .13, .15), mouth=(.10, .035, .045), grain=dict(size=.00105, pores=.5, net=1.3, deep=1.1), scatter=(.0026, .0018, .0016), under=(.50, .36, .38)),
        eyes=dict(iris=29, pupil=8, inner=(.50, .44, .26), outer=(.27, .24, .165), edge=(.022, .020, .020), white=(.42, .41, .40), vein=(.80, .55, .58), veined=.5), inner_lid=(.72, .78, .80),
        lashes="eyelashes01", lash_color=(.06, .055, .05),
        fur=dict(velvet=(.290, .272, .248), color=(.360, .333, .295), tips=(.56, .54, .50), many=4300, velvets=7600, hands=2400, width=.0086, lift=.0026),
        teeth=(.77, .74, .64), suit=(.045, .050, .034), trim=(.060, .040, .026)),
    amarit=dict(
        height=1.66, head_size=.97, collar=-.146, collar_high=.014, brawn=.55, lean=1.15, shoulders=dict(drop=.016, narrow=.016, slope=.016),
        body=dict(gender=.10, age=.58, muscle=.58, weight=.38, proportions=.65, height=.50), origin=(.25, .35, .40),
        face={"head/head-oval": .25, "chin/chin-width-decr": .70, "chin/chin-height-incr": .15, "chin/chin-bones-incr": .2, "nose/nose-scale-horiz-decr": .45, "nose/nose-flaring-decr": .5, "nose/nose-hump-decr": .3, "nose/nose-point-width-decr": .2,
              "mouth/mouth-scale-horiz-incr": .25, "mouth/mouth-cupidsbow-decr": .3, "mouth/mouth-angles-up": .30, "mouth/mouth-laugh-lines-in": .15, "cheek/cheek-bones-incr_both": .6, "cheek/cheek-volume-decr_both": .35, "eyes/eye-scale-incr_both": .65, "eyes/eye-height2-incr_both": .2,
              "ears/ear-lobe-incr_both": 1.0, "ears/ear-wing-decr_both": .8, "neck/neck-scale-horiz-decr": .25, "hands/hand-fingers-length-incr_both": .2},
        warp=dict(mold=dict(eyes=.12, apart=.06, wide=-.01, high=.004, back=.006, jaw=-.07, cheek=.0026, hollow=.0016), uneven={}),
        layers=dict(mantle=dict(dark=.35, low=.050, size=.014, throat=.30), eye_band={}, brow_folds=dict(start=.0335, ways=(13, 47), long=(.031, .031)), roots=dict(dark=1.1)),
        hands=dict(cords=1.2, folds=1.2, blood=.35, nail=(.95, .9)),
        skin=dict(photo=["middleage_caucasian_female", "middleage_asian_female", "old_caucasian_female"], base=(.108, .093, .050), blood=(.92, .72, .60), pale=(.30, .28, .17), contrast=.70, mottle=.20, sun=.04, nail=(.21, .19, .13), spots=.04,
                  flush=.13, folds=1.3, rough=.58, oil=.05, brow_oil=.4, darkhue=(.10, .10, .05), wetskin=(.28, .13, .11), mouth=(.11, .03, .05), grain=dict(size=.00085, pores=.6, net=1.0, deep=.8), scatter=(.0030, .0020, .0022), under=(.60, .42, .26)),
        eyes=dict(iris=31, pupil=9, inner=(.21, .105, .050), outer=(.105, .047, .022), edge=(.022, .009, .007), white=(.44, .42, .38), vein=(.84, .50, .52), veined=.7),
        lashes="eyelashes01", lash_color=(.012, .012, .016), brows=dict(line=[(.0165, .0225), (.028, .0240), (.041, .0225), (.055, .0160)], many=200, long=.0072, thick=.00011, high=.0040, color=(.012, .013, .019)),
        hair=dict(kind="bun", color=(.026, .030, .048), lift=.008, cards=350, fine=620, width=.0070, wave=0, nape=-.040, loose=.45, knot=[.112, -.012, .040]),
        teeth=(.77, .73, .64), suit=(.090, .050, .030), trim=(.060, .046, .026)),
    pellin=dict(
        height=1.45, head_size=.86, collar=-.140, collar_high=.012, brawn=.7, lean=1.2, ears=dict(size=.80, tall=1.45, out=5, thin=.8, lean=12, up=.003, back=.006, tuck=.30), shoulders=dict(drop=.016, narrow=.016, slope=.014),
        body=dict(gender=1.0, age=.80, muscle=.60, weight=.34, proportions=.75, height=.50), origin=(.20, .25, .55),
        face={"mouth/mouth-angles-up": .34, "head/head-oval": .15, "head/head-age-incr": .95, "neck/neck-double-incr": .30, "eyes/eye-bag-incr_both": .55, "head/head-scale-horiz-decr": .25, "chin/chin-width-incr": .40, "chin/chin-bones-incr": .7, "nose/nose-scale-depth-decr": .55, "nose/nose-volume-decr": .15, "nose/nose-base-up": .15, "nose/nose-scale-horiz-decr": .60, "nose/nose-width2-decr": .4, "nose/nose-flaring-decr": .6,
              "nose/nose-point-width-decr": .1, "nose/nose-hump-decr": .9, "mouth/mouth-trans-up": .35, "mouth/mouth-philtrum-volume-decr": .2, "mouth/mouth-upperlip-volume-decr": .7, "mouth/mouth-lowerlip-volume-decr": .5, "mouth/mouth-laugh-lines-in": .8, "cheek/cheek-bones-incr_both": .55,
              "cheek/cheek-volume-decr_both": .35, "eyes/eye-scale-incr_both": .30, "eyes/eye-height2-incr_both": .15, "ears/ear-shape-round_both": 1.0, "ears/ear-lobe-decr_both": .35, "neck/neck-scale-horiz-decr": .25,
              "hands/hand-fingers-length-incr_both": .55, "hands/hand-fingers-diameter-decr_both": .2, "torso/torso-scale-horiz-decr": .25},
        warp=dict(hard_skull=dict(brow=.0042, bridge=.0012, cheek=.0, temple=.0, angle=.0040, hollow=.0, flat=.0, top=.0, chin=.002, sunk=.0010), mold=dict(eyes=.08, apart=.03, wide=-.045, high=.002, back=.020, cheek=.0016, hollow=.0022, jaw=.0), uneven=dict(much=1.1)),
        layers=dict(mantle=dict(dark=.55, low=.040, size=.016, throat=.35), dew_bands={}, roots=dict(dark=.6, line=.017)),
        hands=dict(cords=1.1, folds=1.0, blood=.25, nail=(1.0, 1.0)),
        skin=dict(photo=["middleage_caucasian_male", "middleage_asian_male", "old_caucasian_male"], base=(.224, .236, .130), blood=(.90, .66, .48), pale=(.46, .47, .34), contrast=.72, mottle=.14, sun=.10, nail=(.34, .30, .16), spots=0,
                  flush=.14, folds=1.7, rough=.58, oil=.07, brow_oil=.3, darkhue=(-.05, .30, .05), wetskin=(.40, .20, .11), mouth=(.14, .045, .03), grain=dict(size=.00085, pores=.6, net=1.1, deep=.9), scatter=(.0030, .0022, .0009), under=(.62, .50, .18)),
        eyes=dict(iris=32, pupil=13, inner=(.075, .045, .016), outer=(.50, .33, .085), edge=(.050, .032, .012), white=(.44, .42, .34), vein=(.86, .54, .40), veined=.6),
        lashes="eyelashes01", lash_color=(.05, .035, .018), brows=dict(line=[(.0115, .0185), (.026, .0225), (.040, .0220), (.054, .0155)], many=220, long=.0078, thick=.00012, high=.0048, color=(.20, .175, .13)),
        hair=dict(kind="swept", color=(.34, .33, .29), line=.017, length=.085, lift=.0045, back=1.0, single=450, cards=430, fine=200, width=.0074, wave=.0012, turns=1, part=0, nape=-.062, clear=True, loose=.40),
        teeth=(.77, .73, .62), suit=(.050, .060, .070), trim=(.050, .042, .030)),
)


def another(row, face=(), warp=(), skin=(), **layers):
    """Somebody else of the same people: the same row with a few things of their own."""
    return {**row, "face": {**row["face"], **dict(face)}, "warp": {**row["warp"], **dict(warp)}, "skin": {**row["skin"], **dict(skin)}, "layers": {**row["layers"], **layers}}


# All Kesh have one face, and after a few years nobody confuses two of them.
PEOPLE["kesh_2"] = another(PEOPLE["kesh"], {"eyes/l-eye-height2-decr": .35, "mouth/mouth-angles-down": .12}, lived=dict(scars=[(.018, .046, .040, .004, .0011)], worn=[(-.030, .050, .016)]))                       # an old cut through one brow, and an eye that narrows
PEOPLE["kesh_3"] = another(PEOPLE["kesh"], {"head/head-age-incr": 1.0, "mouth/mouth-angles-up": .18, "mouth/mouth-laugh-lines-in": .7, "eyes/eye-bag-incr_both": .9, "cheek/cheek-volume-decr_both": .6, "neck/neck-double-incr": .3}, skin=dict(photo=["old_caucasian_male", "middleage_asian_male", "old_caucasian_male"], folds=1.8, contrast=.75, even=.6), lived=dict(scars=[(-.030, -.060, -.012, -.088, .0009)], worn=[(0, .052, .030), (.045, -.040, .016)]))      # the old one: a brow rubbed smooth by a helmet, corners of the mouth that have learned to lift
# The watch-keeper of "The second call", 74: white around the mouth and thinner at the brow.
PEOPLE["hallin_elder"] = another(PEOPLE["hallin"], {"head/head-age-incr": .9, "cheek/cheek-volume-decr_both": .45, "eyes/eye-bag-incr_both": .6, "mouth/mouth-laugh-lines-in": .7, "mouth/mouth-angles-up": .46, "eyes/eye-height2-incr_both": 0}, dict(hard_skull=dict(brow=.0046, bridge=0, cheek=.0022, temple=.0030, angle=0, hollow=.0020, flat=0, top=0, chin=0, sunk=.0022), wry={}), skin=dict(photo=["old_caucasian_male", "old_asian_male", "old_caucasian_male"], folds=2.0, contrast=.70), pelt=dict(old=1.0), old_lids={}, frostbite=dict(ink=.8))
PEOPLE["hallin_elder"].update(
    height=1.95, lost=dict(side="l", fingers=["ring", "pinky"]), moves=dict(also=["Seated_Hand_Rest", "Seated_Press", "Seated_Listen"]), grip=dict(side="L"), body={**PEOPLE["hallin"]["body"], "age": .95, "muscle": .60, "weight": .58}, fur={**PEOPLE["hallin"]["fur"], "old": 1.0, "white": (.66, .65, .62), "velvet": (.40, .382, .355), "color": (.36, .345, .32), "many": 4500},
    wears=dict(make="watch_coat", light=dict(all=208000), name="Coat", cut=dict(kind="jacket", belt=False, hem=.25, ease=1.55, collar=.046, sleeve=1.0, leg=.066), fabric=dict(tunic="wool", trousers="twill"), shoes="shoes03", trousers=(.040, .038, .036), leather=(.060, .034, .020),
               cloths=dict(Coat=dict(like="tunic", color=(.066, .033, .022)), Shirt=dict(like="tunic", color=(.25, .23, .18)), ShirtCollar=dict(color=(.25, .23, .18), pale=dict(at=(.034, .042), much=1.6)),
                           Lining=dict(stripes=[((.285, .248, .185), 5), ((.165, .100, .042), 3), ((.120, .046, .034), 2), ((.285, .248, .185), 2), ((.040, .060, .061), 4), ((.120, .046, .034), 1), ((.165, .100, .042), 2)]),
                           Patch=dict(like="tunic", color=(.060, .065, .050)), Rib=dict(stripes=[((.200, .172, .128), 1)]), Cord=dict(color=(.30, .24, .15), rough=.8), Horn=dict(color=(.26, .19, .11), rough=.35))))

# ---------------------------------------------------------------- what somebody of each people wears on a working day. The people and their work are in the crew profiles ("Civilians").

def _wears(name, plan, cloths, cut=None, tunic="wool", trousers="twill", legs=(.045, .042, .038), leather=(.060, .034, .020)):
    return dict(make="cut_coat", name=name, plan=plan, fabric=dict(tunic=tunic, trousers=trousers), shoes="shoes03", trousers=legs, leather=leather,
                cut={**dict(kind="jacket", belt=False, hem=.25, ease=1.35, collar=.046, sleeve=1.0, leg=.064), **(cut or {})},
                cloths={k: v if isinstance(v, dict) else dict(like="tunic", color=v) for k, v in cloths.items()})


CLOTHES = dict(
    # a weigher on the quays: a quilted vest over unbleached linen, closed with brass, in the wind off the harbor
    ombrey=_wears("Vest", dict(vest=True, quilt=(9, .006, "rows"), close=[(0, 32), (2, 32)], trim=("Edge", .026), buttons=dict(name="Brass", at=[.10, .32, .54, .76, .98, 1.25], off=0, kind="bar"),
                               sash=dict(name="Sash", wide=.060, knot=None, down=3)),
                  dict(Coat=(.036, .046, .062), Edge=(.022, .026, .034), Shirt=(.34, .295, .215), Sash=(.190, .105, .028), Brass=dict(color=(.55, .36, .13), rough=.32, metal=1)), cut=dict(belt=True, leg=.085), tunic="linen", legs=(.060, .052, .044), leather=(.020, .017, .019)),
    # a boatbuilder of Longquay: a coat quilted from top to bottom, closed at the right side, held by a wide woven sash
    marowen=_wears("Coat", dict(quilt=(4, .0045, "cols"), close=[(0, 20), (.35, 9), (1, 7), (2, 7)], trim=("Edge", .020), sash=dict(name="Sash", wide=.095, knot=12, tails=(26, 32), ripples=4), cuffs="Edge"),
                   dict(Coat=(.115, .085, .050), Edge=(.060, .038, .024), Sash=(.030, .060, .085)), cut=dict(belt=True), tunic="canvas", legs=(.050, .055, .055), leather=(.105, .066, .036)),
    # a mender of clothes: a weather coat made of three others, its joins sewn with gold, two long voyages on the cuff
    amarit=_wears("Coat", dict(close=[(0, 30), (2, 40)], trim=("Coat", .024), sleeves={"L": "Other"}, panel=[("Third", 4, 28, .42, 1.1)], piping="Gold", rings=("Gold", 80, 84), scarf=dict(name="Scarf", thick=.017, turns=2, tail=44),
                               patches=[(("sleeve_R", 44, 40), (8, 7), "Third")], buttons=dict(name="Shell", at=[.22, .48, .74, 1.0, 1.26], off=-.2, kind="disc")),
                  dict(Coat=(.070, .040, .034), Other=(.040, .050, .070), Third=(.120, .062, .030), Gold=dict(color=(.62, .40, .12), rough=.38, metal=.6), Scarf=(.170, .125, .070), Shell=dict(color=(.42, .36, .28), rough=.3)), cut=dict(hem=.28)),
    # a keeper of the heat mains: thick felt under a leather yoke for carrying, closed high on the right with iron bars, a scarf against the ash
    brannoc=_wears("Coat", dict(yoke=("Yoke", 15, 15), close=[(0, 22), (.5, 16), (2, 16)], trim=("Yoke", .034), buttons=dict(name="Iron", at=[.34, .56, .78, 1.0], off=0, kind="bar", size=1.25),
                                sash=dict(name="Yoke", wide=.048, knot=None, ripples=0), scarf=dict(name="Scarf", thick=.019, turns=1, tail=None), cuffs="Yoke"),
                   dict(Coat=(.075, .070, .066), Yoke=dict(like="leather", color=(.085, .040, .022)), Iron=dict(color=(.20, .20, .21), rough=.42, metal=1), Scarf=(.120, .036, .026)), cut=dict(belt=True, ease=1.4)),
    # a lock keeper: a straight service coat of pale drill with a hard-wearing reed-green front, and the marks of a water gauge up the left forearm
    stelk=_wears("Coat", dict(close=[(0, 46), (2, 46)], trim=("Reed", .020), panel=[("Reed", 18, 46, 0, 2)], rings=("Mark", 56, 62, 68, 74, 80), cuffs="Coat", collar="Reed",
                              sash=dict(name="Strap", wide=.042, knot=None, ripples=0), buttons=dict(name="Steel", at=[.12, .36, .60, .84], off=0, kind="disc", size=.8)),
                 dict(Coat=(.255, .240, .200), Reed=(.070, .088, .055), Mark=(.040, .046, .036), Strap=dict(like="leather", color=(.050, .046, .040)), Steel=dict(color=(.36, .36, .35), rough=.38, metal=1)), cut=dict(belt=True, ease=1.7, hem=.28), tunic="twill", legs=(.115, .108, .090), leather=(.034, .033, .030)),
    # a walker of the water channels: a wrapped coat closed slantwise, with a wide clay edge, a neck cloth and bound forearms against dust
    oshene=_wears("Coat", dict(close=[(0, 42), (1, 12), (2, 6)], trim=("Clay", .046), scarf=dict(name="Cloth", thick=.0135, turns=2, tail=None), bound=("Cloth", 54, 88), sash=dict(name="Clay", wide=.034, knot=14, tails=(14, 18), ripples=1)),
                  dict(Coat=(.060, .060, .062), Clay=(.165, .085, .050), Cloth=(.31, .27, .20)), cut=dict(belt=True, ease=1.4), tunic="canvas", legs=(.075, .070, .064)),
    # a mender of cargo nets: a short waxed vest over a striped jersey, held with rope
    pellin=_wears("Vest", dict(vest=True, close=[(0, 36), (2, 36)], trim=("Edge", .020), half=[("Patchwork", 46, 65)], piping="Rope", buttons=dict(name="Rope", at=[.2, .5, .8, 1.1], off=0, kind="bar", size=.9),
                               sash=dict(name="Rope", wide=.018, knot=None, ripples=0)),
                  dict(Coat=(.155, .105, .028), Patchwork=(.095, .078, .036), Edge=(.050, .042, .030), Shirt=(.080, .115, .125), Rope=dict(color=(.30, .235, .14), rough=.85)), cut=dict(belt=True, hem=.17), tunic="canvas", legs=(.050, .062, .070)),
    # from the tram sheds of an icy coast: a quilted coat in two halves, his right one kept dark, with toggles and a thick scarf
    selvane=_wears("Coat", dict(quilt=(10, .007, "slant"), close=[(0, 32), (2, 32)], trim=("Dark", .022), half=[("Dark", -1, 32)], sleeves={"R": "Dark"}, buttons=dict(name="Horn", at=[.16, .42, .68, .94, 1.3], off=0, kind="toggle", size=1.2),
                                scarf=dict(name="Scarf", thick=.022, turns=2, tail=46), cuffs="Dark"),
                   dict(Coat=(.060, .038, .066), Dark=(.016, .013, .024), Horn=dict(color=(.22, .17, .12), rough=.35), Scarf=(.105, .115, .125)), cut=dict(hem=.27), tunic="canvas", legs=(.030, .030, .038)),
    # a maker who works shell: the ochre shirt, closed along the shoulder and down the side, hard cloth where the plates rub, the own cord on the belt
    kesh=_wears("Shirt", dict(close=[(0, 20), (.12, 8), (.4, 5), (2, 5)], trim=("Edge", .016), yoke=("Edge", 8, 34), sash=dict(name="Cord", wide=.022, knot=46, tails=(20, 26), ripples=0), cuffs="Edge"),
                dict(Coat=(.235, .125, .035), Edge=(.046, .050, .060), Cord=dict(color=(.38, .33, .25), rough=.8)), cut=dict(belt=True, ease=1.15, hem=.20), tunic="twill", legs=(.046, .050, .060)),
    # a field coat handed down: it wraps across the body to the left hip, and every owner has patched it with the last one's
    lorune=_wears("Coat", dict(close=[(0, 22), (.25, 30), (1, 55), (2, 58)], trim=("Oiled", .030), yoke=("Oiled", 10, 8), sash=dict(name="Oiled", wide=.062, knot=55, tails=(28, 34), ripples=2), piping="Copper",
                               patches=[(("sleeve_L", 46, 42), (8, 7), "First"), (("front", 34, 22), (8, 7), "Second")]),
                  dict(Coat=(.066, .078, .042), Oiled=(.045, .030, .022), First=(.110, .050, .028), Second=(.060, .070, .085), Copper=dict(color=(.48, .22, .11), rough=.45, metal=.5)), cut=dict(belt=True, hem=.28), legs=(.060, .058, .050)))
for _n, _w in CLOTHES.items():
    PEOPLE[_n]["wears"] = _w
PEOPLE["brannoc"]["wears"]["light"] = dict(all=206000)                     # leather, iron and a scarf take their share



def _crew(row, post, name_cut=(), also=(), rank=1, cloths=(), emblem=.56, **more):
    """Somebody of this people in the uniform of the Common Resolve. post: the color of the cloth, by what they do aboard."""
    row = {k: v for k, v in row.items() if k != "wears"}
    row.update(more)
    color = dict(command=(.058, .0155, .046), science=(.055, .085, .022), rescue=(.058, .090, .135), engineering=(.200, .105, .022))[post]
    row["wears"] = dict(make="uniform", name="Tunic", cut=dict(name_cut), fabric=dict(tunic="wool", trousers="twill"), rank=rank, emblem=emblem, trousers=(.020, .021, .026), leather=(.018, .014, .013), also=dict(also),
                        cloths=dict(Tunic=dict(like="tunic", color=color), Trim=dict(color=(.42, .25, .12), rough=.55, metal=.35), Insignia=dict(color=(.62, .42, .22), rough=.30, metal=1.0),
                                    Leather=dict(like="leather", color=(.018, .014, .013)), **dict(cloths)))
    return row


# The ship's cook of the Common Resolve: Torve Askeld, 54. Heavy and slow to turn, his sleeves rolled up over the burns of thirty years at stoves.
PEOPLE["crew_cook"] = _crew(another(PEOPLE["brannoc"], {"head/head-age-incr": .25, "chin/chin-width-incr": .6, "chin/chin-bones-incr": .4, "nose/nose-scale-vert-decr": .0, "nose/nose-scale-horiz-decr": .0, "nose/nose-volume-decr": .0, "nose/nose-scale-depth-decr": .25, "nose/nose-hump-decr": .5,
                                                        "eyes/eye-corner2-up_both": .1, "eyes/eye-bag-incr_both": .5, "mouth/mouth-angles-up": .12, "mouth/mouth-laugh-lines-in": .35, "neck/neck-double-incr": .35},
                                    skin=dict(photo=["middleage_caucasian_male", "old_caucasian_male", "middleage_asian_male"], flush=.12, spots=.08),
                                    burns=dict(at=[(1, .085, 2.2, .020, .0050, .25), (1, .120, 1.5, .012, .0060, -.3), (-1, .070, 2.0, .026, .0042, -.15), (-1, .135, 2.6, .010, .0070, .4), (-1, .105, 1.2, .015, .0035, .6)])),
                            "engineering", dict(sleeve=.46, ease=1.0), dict(sleeve_rolls={}, apron={}, shoulder_cloth={}), cloths=dict(Apron=dict(plain="trousers", color=(.135, .125, .105)), Towel=dict(plain="tunic", color=(.52, .50, .45))),
                            emblem=.80, people="brannoc", height=1.63, bare_arms=.17, brawn=1.0, lean=.70, body=dict(gender=1.0, age=.70, muscle=.60, weight=.84, proportions=.28, height=.15),
                            brows={**PEOPLE["brannoc"]["brows"], "many": 420, "long": .0105, "thick": .00018, "high": .0058, "color": (.20, .165, .13)},
                            beard=dict(many=4600, long=.0110, width=.0038, lift=.0020, gray=.45, velvet=(.235, .205, .17), color=(.28, .25, .215), tips=(.37, .34, .30), white=(.42, .40, .37)),
                            hair=dict(kind="swept", color=(.30, .27, .235), length=.040, lift=.006, back=.75, wave=.0008, single=420, cards=800, fine=120, width=.0060, part=.5, nape=-.040, loose=.3))


# ---------------------------------------------------------------- the other side in a fight on foot: four of one breaching hearth of the Oathkeeper's Anvil ("The four of the ninth hearth" in its crew profile)

def _breacher(face, warp=(), skin=(), layers=(), **own):
    row = another(PEOPLE["brannoc"], face, warp, skin, **dict(layers))
    return {**row, "people": "brannoc", **own, "body": {**row["body"], **own.get("body", {})}, "hair": {**row["hair"], **own.get("hair", {})}, "brows": {**row["brows"], **own.get("brows", {})}}


_BARE = {k: 0.0 for k in ("nose/nose-scale-horiz-decr", "nose/nose-volume-decr", "nose/nose-scale-vert-decr")}      # a man's nose keeps its size
# Hadrun Voll, 34, the strongest of the hearth and so the first through the door
PEOPLE["brannoc_fighter_01"] = _breacher({"head/head-square": .5, "chin/chin-width-incr": .45, "cheek/cheek-bones-incr_both": .35, "cheek/cheek-volume-incr_both": .35, "nose/nose-scale-depth-decr": .30, "mouth/mouth-scale-horiz-incr": .45, "mouth/mouth-angles-up": .22, "eyes/eye-height2-incr_both": .15},
    skin=dict(photo=["middleage_caucasian_female", "middleage_asian_female", "young_caucasian_female"], base=(.116, .068, .056), blood=(.88, .58, .50), pale=(.26, .17, .135), spots=.02, folds=.8, flush=.10),
    layers=dict(lived=dict(scars=[(.046, .040, .037, .013, .0010), (-.020, -.083, -.034, -.092, .0008)])),
    height=1.63, brawn=1.15, lean=.85, body=dict(age=.56, muscle=.86, weight=.62), hair=dict(kind="bun", color=(.40, .34, .25), lift=.006, cards=420, fine=560, width=.0066, wave=0, nape=-.040, loose=.55))
# Orm Tarrick, 45, who carries the long gun with its shield, and eleven people behind him
PEOPLE["brannoc_fighter_02"] = _breacher({**_BARE, "nose/nose-scale-depth-decr": .15, "nose/nose-hump-decr": .3, "nose/nose-width3-decr": 0.0, "chin/chin-width-incr": .6, "chin/chin-bones-incr": .45, "head/head-age-incr": .15, "eyes/eye-bag-incr_both": .35, "mouth/mouth-laugh-lines-in": .3, "mouth/mouth-angles-up": .18, "neck/neck-double-incr": .15},
    skin=dict(photo=["middleage_caucasian_male", "middleage_asian_male", "old_caucasian_male"], base=(.172, .128, .068), blood=(.88, .62, .50), pale=(.33, .26, .155), flush=.10, spots=.04),
    height=1.70, brawn=1.05, lean=.75, body=dict(gender=1.0, age=.66, muscle=.80, weight=.74, proportions=.32, height=.20),
    brows=dict(many=400, long=.0100, thick=.00018, high=.0056, color=(.17, .125, .085)), beard=dict(many=4200, long=.0095, width=.0038, lift=.0018, gray=.12, velvet=(.170, .130, .090), color=(.21, .165, .115), tips=(.27, .22, .16), white=(.38, .35, .31)),
    hair=dict(color=(.235, .185, .13), length=.034, lift=.005, back=.8, wave=.0006, single=420, cards=800, fine=120, part=0, nape=-.036, loose=.35))
# Yrsa Dunmark, 61, who has stood in the line for forty years and may call "hold"
PEOPLE["brannoc_fighter_03"] = _breacher({"head/head-age-incr": .75, "cheek/cheek-volume-incr_both": 0.0, "cheek/cheek-volume-decr_both": .5, "cheek/cheek-bones-incr_both": .3, "eyes/eye-bag-incr_both": .55, "mouth/mouth-laugh-lines-in": .6, "mouth/mouth-angles-up": .30, "nose/nose-scale-depth-decr": .2, "nose/nose-hump-decr": .5, "neck/neck-scale-horiz-incr": .45},
    skin=dict(photo=["old_caucasian_female", "old_caucasian_female", "old_asian_female"], base=(.118, .116, .116), folds=1.6, spots=.22), height=1.54, brawn=.95, lean=1.0, body=dict(age=.86, muscle=.66, weight=.44),
    brows=dict(many=150, color=(.42, .40, .37)), hair=dict(color=(.60, .59, .56), length=.046, lift=.008, back=.7, wave=.0012, turns=.8, single=520, cards=760, fine=160, width=.0054, part=.4, nape=-.034, loose=.6))
# Eskil Varn, 20, sworn in the spring. It is his first door
PEOPLE["brannoc_fighter_04"] = _breacher({**_BARE, "head/head-square": .40, "chin/chin-width-incr": .40, "chin/chin-bones-incr": .45, "chin/chin-prominent-incr": .25, "cheek/cheek-volume-incr_both": .10, "cheek/cheek-bones-incr_both": .3, "nose/nose-scale-depth-decr": .15, "nose/nose-hump-decr": .5, "eyes/eye-height2-incr_both": .25, "eyebrows/eyebrows-trans-up": .30, "mouth/mouth-laugh-lines-in": 0.0, "mouth/mouth-angles-up": .12, "neck/neck-scale-horiz-incr": .45},
    skin=dict(photo=["young_caucasian_male", "young_asian_male", "young_caucasian_male"], base=(.178, .152, .100), blood=(.88, .62, .52), pale=(.36, .32, .22), folds=.45, spots=0, flush=.14), layers=dict(freckles=dict(dark=1.0, size=.0030)),
    height=1.62, brawn=.8, lean=1.0, body=dict(gender=1.0, age=.47, muscle=.60, weight=.46, proportions=.40, height=.12), brows=dict(many=420, long=.0095, thick=.00018, high=.0056, color=(.11, .07, .035)),
    hair=dict(color=(.20, .135, .07), length=.050, lift=.009, back=.55, wave=.0016, turns=.8, single=520, cards=820, fine=180, part=.45, nape=-.034, loose=.6))


def _breach(plan, cloths, cut=None, also=None, legs=(.040, .039, .040)):
    """Clothes for a fight: a short padded jacket, the shoulders in the color of the hearth, leather where one kneels, falls and is struck."""
    w = _wears("Coat", {**dict(quilt=(16, .0085, "rows"), yoke=("Yoke", 15, 20), close=[(0, 32), (2, 32)], trim=("Hide", .030), sash=dict(name="Hide", wide=.050, knot=None, ripples=0),
                               buttons=dict(name="Brass", at=[.26, .50, .74], off=0, kind="bar", size=1.3)), **plan},
               {**dict(Coat=(.046, .046, .050), Yoke=(.118, .022, .018), Hide=dict(like="leather", color=(.062, .034, .021)), Brass=dict(color=(.60, .40, .16), rough=.34, metal=1.0), Iron=dict(color=(.17, .17, .18), rough=.44, metal=1.0), Linen=dict(plain="tunic", color=(.42, .39, .33))), **cloths},
               cut={**dict(belt=True, ease=1.35, hem=.150), **(cut or {})}, legs=legs, leather=(.040, .025, .018))
    return {**w, "light": dict(all=208000), "also": {**dict(harness={}, hearth_mark={}, knee_guards={}, shin_guards={}, belt_gear={}, stow_back={}), **(also or {})}}


PEOPLE["brannoc_fighter_01"]["wears"] = _breach(dict(bound=("Hide", 58, 90), rings=("Brass", 50, 53)), {}, also=dict(belt_gear=dict(hammer="L", pouches=(2.4,))))
PEOPLE["brannoc_fighter_02"]["wears"] = _breach(dict(close=[(0, 14), (2, 14)], cuffs="Hide", panel=[("Hide", 14, 50, .30, .92)], rings=("Brass", 74, 77, 80), patches=[(("sleeve_R", 40, 44), (8, 7), "Yoke")]), dict(Coat=(.050, .047, .043)), also=dict(belt_gear=dict(hammer="R", pouches=(.9, 2.2)), harness=dict(x=.100)))
PEOPLE["brannoc_fighter_03"]["wears"] = _breach(dict(close=[(0, 22), (.5, 16), (2, 16)], scarf=dict(name="Scarf", thick=.015, turns=1, tail=None), bound=("Scarf", 62, 90), patches=[(("sleeve_L", 44, 42), (8, 7), "Mend"), (("front", 34, 44), (9, 8), "Mend")]),
                                                 dict(Coat=(.062, .060, .058), Yoke=(.140, .046, .036), Scarf=(.20, .185, .155), Mend=(.045, .050, .060)), cut=dict(hem=.19), also=dict(belt_gear=dict(hammer="L", pouches=(1.0,)), harness=dict(x=.080)))
PEOPLE["brannoc_fighter_04"]["wears"] = _breach(dict(close=[(0, 42), (2, 42)], sleeves={"L": "Yoke", "R": "Yoke"}, cuffs="Hide"), dict(Coat=(.040, .041, .046)), also=dict(belt_gear=dict(hammer="R", pouches=(.85,), roll=2.2), harness=dict(x=.076)))

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in PEOPLE:
        sys.exit(__doc__ + "\nPeoples: " + ", ".join(PEOPLE))
    opt = dict(a.split("=", 1) for a in sys.argv[3:] if "=" in a)
    if "fit" in opt:                             # only the body, for tailor.py
        import species_clothes
        person = Person(grouped(PEOPLE[sys.argv[1]], opt.get("age", "adult")))
        person.J = skeleton(person)[0]
        species_clothes.fit(person, opt["fit"])
        sys.exit()
    build(sys.argv[1], sys.argv[2], opt.pop("age", "adult"), "fast" in sys.argv[3:], **opt)
