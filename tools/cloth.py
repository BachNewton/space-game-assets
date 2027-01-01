"""Paints the cloth of the clothes that tailor.py cuts: weave, seams, stitching, pressed edges and wear. One set of pictures serves everybody who wears the cut.

    python tools/cloth.py <out folder> tunic|trousers cut=<any person's piece_cut.npz> [fabric=wool|twill|canvas|knit|chunky|linen] [size=4096] [plain=1]
    python tools/cloth.py <out folder> leather [shoes=shoes03]

The cloth is painted in a neutral gray: a person's own color is the material's base color factor, so a crew in three colors shares the same three pictures.
Writes <piece>_color.jpg, <piece>_normal.jpg (OpenGL) and <piece>_orm.jpg (occlusion, roughness, metal). Everything lies on the flat pattern in
garment_pattern.npz, so lines are measured in real millimeters from the real seams. Folds are in the model, not here. plain=1 leaves out what belongs to
the uniform: yoke, shaping seams, button band, pocket and elbow patches.

Also writes weave.jpg, a tile of 64 x 64 mm of the bare weave, for engines that can add a detail normal map close up (16 repeats across a meter).
"""
import glob
import os
import sys

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skin
from skin import D, blur, cells, noise, save

OUT, PIECE, *REST = sys.argv[1:]
FILE, PIECE = PIECE, "tunic" if PIECE == "shirt" else PIECE          # a shirt under a vest is cut like the tunic
OPT = dict(a.split("=") for a in REST)
os.makedirs(OUT, exist_ok=True)
NEUTRAL = .62                                    # linear gray of plain cloth: a person's color is divided by this
ramp = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(((v - a) / (b - a)).clamp(0, 1))
srgb = lambda c: torch.where(c <= .0031308, c * 12.92, 1.055 * c.clamp(min=1e-6) ** (1 / 2.4) - .055)
rgb = lambda c: torch.tensor(c, device=D, dtype=torch.float32)[None, :, None, None]


def slope(h):
    """Height in pixels to a relief to add: x and y tilt."""
    return -(torch.roll(h, -1, -1) - torch.roll(h, 1, -1)) / 2, (torch.roll(h, -1, -2) - torch.roll(h, 1, -2)) / 2


def relief(h):
    x, y = slope(h)
    n = torch.cat([x, y, torch.ones_like(x)], 1)
    return n / n.norm(dim=1, keepdim=True) * .5 + .5


def small(x, n):
    """A picture painted large and kept small: people come in numbers, and half the size costs a quarter."""
    return F.interpolate(x, (n, n), mode="area")


def small_relief(x, n):
    d = small(x, n) * 2 - 1
    return d / d.norm(dim=1, keepdim=True) * .5 + .5


if PIECE == "leather":                           # the shoes' own picture, with a grain and creases of its own; the belt uses its plain part
    N = 2048
    shoes = OPT.get("shoes", "shoes03")
    src = skin.load(glob.glob(os.path.join(skin.ASSETS, "clothes", shoes, "*diffuse*.png"))[0])
    src = F.interpolate(src, (N, N), mode="bicubic").clamp(0, 1)
    g = src.mean(1, keepdim=True)
    g[..., int(.885 * N):] = g.mean()            # the shoes leave this strip free: smooth, tight leather for the belt
    d1, d2, _ = cells(N, N, 6, 4)
    e1, e2, _ = cells(N, N, 15, 6)
    f1, f2, _ = cells(N, N, 3, 4)
    g1, g2, _ = cells(N, N, 7.5, 6)
    d1[..., int(.885 * N):], d2[..., int(.885 * N):] = f1[..., int(.885 * N):], f2[..., int(.885 * N):]        # the belt's grain is finer
    e1[..., int(.885 * N):], e2[..., int(.885 * N):] = g1[..., int(.885 * N):], g2[..., int(.885 * N):]
    grain = (-torch.exp(-((d2 - d1) / .15) ** 2) * .5 - torch.exp(-((e2 - e1) / .09) ** 2) * .6)[None, None]
    creases = F.interpolate(noise(N // 10, N, 3, 8), (N, N), mode="bilinear")
    creases = -ramp(.9, 2.0, creases.abs())
    strip = torch.zeros(1, 1, N, N, device=D)
    strip[..., int(.885 * N):] = 1
    h = grain * .9 + (blur(g, 1.2) - blur(g, 7)).clamp(-.1, .1) * 26 + creases * .5 * (1 - strip)
    # the belt: two rows of stitching along its edges
    u = torch.linspace(0, 1, N, device=D)[None, None, None, :].expand(1, 1, N, N)
    v = torch.linspace(0, 1, N, device=D)[None, None, :, None].expand(1, 1, N, N)
    across = ((u - .90) / .09 - .5).abs() * 41                                     # mm from its middle
    row = torch.exp(-((across - 16.2) / .5) ** 2) * strip
    dash = ramp(-.3, .1, torch.sin(v * 2 * np.pi * 130))
    h = h - row * 1.6 + row * dash * 3.2
    save(small_relief(relief(h * .45), 1024), os.path.join(OUT, "leather_normal.jpg"), quality=72)
    worn = (noise(N, N, 130, 3) * .5 + noise(N, N, 30, 5) * .3).clamp(-1, 1)
    lin = rgb([NEUTRAL] * 3) * (.75 + 2.2 * (blur(g, 2) - g.mean())).clamp(.35, 1.6) * (1 + .08 * noise(N, N, 60, 3) + .10 * grain) * (1 + .5 * row * dash)
    save(small(srgb(lin.clamp(0, 1)), 1024), os.path.join(OUT, "leather_color.jpg"))
    r = (.50 + .06 * worn - .12 * grain - .05 * creases + .15 * row).clamp(.34, .85)
    save(small(torch.cat([1 + grain * .3, r, torch.zeros_like(r)], 1), 1024), os.path.join(OUT, "leather_orm.jpg"))
    sys.exit()

import sew  # noqa: E402
from tailor import CROTCH, FRONT, LEG, SIDE, SLEEVE, UP  # noqa: E402

N = int(OPT.get("size", 4096))
PLAIN = "plain" in OPT
FABRIC = OPT.get("fabric", "wool" if PIECE == "tunic" else "twill")
MM = N / (sew.SHEET[PIECE] * 1000)               # pixels per millimeter
cut = np.load(OPT["cut"], allow_pickle=True)     # any person's cut: the seams run through the same points for everybody
G, name, uv = cut["F"], cut["piece"], np.load(sew.PATTERN)[PIECE] / 65535.0
px = np.stack([uv[..., 0] * N, (1 - uv[..., 1]) * N], -1)


def paint(mask, face, value=1):
    cv2.fillConvexPoly(mask, np.round(px[face] * 16).astype(np.int32), value, shift=4)


cover = np.zeros((N, N), np.uint8)
for i in range(len(G)):
    paint(cover, i)
if PIECE == "tunic":                             # and the collar's strip
    q = np.array([[1.00, .850], [1.10, .850], [1.10, 1.355], [1.00, 1.355]]) / sew.SHEET["tunic"]
    cv2.fillConvexPoly(cover, np.round(np.stack([q[:, 0], 1 - q[:, 1]], 1) * N).astype(np.int32), 1)
on = torch.tensor(cover, device=D)[None, None].float()
corner = {}
for i, f in enumerate(G):
    for a in range(4):
        corner.setdefault((name[i], int(f[a])), []).append(px[i, a])


class Line:
    """Distance to a line drawn on the pattern, and how far along it, in millimeters."""

    def __init__(self, runs, reach=40):
        zero, far = np.ones((N, N), np.uint8), np.zeros((N, N), np.float32)
        at = 0.0
        for run in runs:
            run = np.asarray(run)
            for p, q in zip(run[:-1], run[1:]):
                n = max(2, int(np.linalg.norm(q - p) * 2))
                t = np.linspace(0, 1, n)
                xy = np.clip(np.round(p + (q - p) * t[:, None]).astype(int), 0, N - 1)
                zero[xy[:, 1], xy[:, 0]] = 0
                far[xy[:, 1], xy[:, 0]] = at + np.linalg.norm(q - p) * t
                at += np.linalg.norm(q - p)
        d, lab = cv2.distanceTransformWithLabels(zero, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        table = np.zeros(lab.max() + 1, np.float32)
        ys, xs = np.nonzero(zero == 0)
        table[lab[ys, xs]] = far[ys, xs]
        self.d = torch.tensor(d / MM, device=D)[None, None]
        self.s = torch.tensor(table[lab] / MM, device=D)[None, None]


def border(test):
    """Edges of the flat pieces whose two ends pass a test, as short runs."""
    use = {}
    for i, f in enumerate(G):
        for a in range(4):
            p, q = px[i, a], px[i, (a + 1) % 4]
            key = (name[i], *sorted([tuple(np.round(p, 1)), tuple(np.round(q, 1))]))
            use.setdefault(key, []).append((int(f[a]), int(f[(a + 1) % 4]), p, q, name[i]))
    global _rim
    _rim = [v[0] for v in use.values() if len(v) == 1] if "_rim" not in globals() else _rim
    hit = [(p, q) for a, b, p, q, n in _rim if test(a, b, n)]
    # chained, so that stitches run on from one short edge to the next
    after = {}
    for k, (p, q) in enumerate(hit):
        after[tuple(np.round(p, 1))] = k
    ends, runs, left = {tuple(np.round(q, 1)) for _, q in hit}, [], set(range(len(hit)))
    firsts = [k for k, (p, _) in enumerate(hit) if tuple(np.round(p, 1)) not in ends] + list(range(len(hit)))
    for k in firsts:
        if k not in left:
            continue
        run = [hit[k][0]]
        while k is not None and k in left:
            left.discard(k)
            run.append(hit[k][1])
            k = after.get(tuple(np.round(hit[k][1], 1)))
        runs.append(run)
    return runs


def along(piece, ids):
    """A line through points of the cloth, on one flat piece."""
    return [[corner[(piece, int(i))][0] for i in ids if (piece, int(i)) in corner]]


line = lambda q, at_, w: torch.exp(-((q - at_) / w) ** 2)
h = torch.zeros(1, 1, N, N, device=D)            # height in mm
tone = torch.ones(1, 1, N, N, device=D)
worn = torch.zeros(1, 1, N, N, device=D)
occ = torch.ones(1, 1, N, N, device=D)
thread = torch.zeros(1, 1, N, N, device=D)
slow, mid_ = noise(N, N, 30 * MM, 61), noise(N, N, 9 * MM, 62)


def stitch(L, at_, side=None, pitch=3.0):
    """A row of thread at distance at_ from a line: it sinks into the cloth, and each stitch is a small raised dash."""
    global h, thread
    row = line(L.d, at_, .34) * (1 if side is None else side)
    dash = ramp(-.55, -.05, torch.sin(L.s * 2 * np.pi / pitch))
    dent = line(L.d, at_, 1.1) * (1 if side is None else side)
    h = h - dent * (.20 - .06 * dash) + row * dash * .34
    thread = torch.maximum(thread, row * dash)


def seam(L, where=None, press=7.0, pucker=.22):
    """Two pieces sewn together: a groove, the turned cloth under it, and the slight pucker of thread pulled tight."""
    global h, occ, tone
    w = 1 if where is None else where
    h = h + w * (-.60 * line(L.d, 0, 1.1) + .10 * ramp(press + 2.5, press - 2.5, L.d) * ramp(0, 2.5, L.d))
    wave = torch.sin(L.s / 2.3 + slow * 2.5) * .5 + torch.sin(L.s / 3.9 + mid_ * 2) * .5
    h = h + w * wave * pucker * .6 * torch.exp(-L.d / 6.5) * ramp(0, 2, L.d)
    occ = occ * (1 - w * .45 * line(L.d, 0, 1.1))
    tone = tone * (1 - w * .16 * line(L.d, 0, 1.0))


def rub(L, reach, much=1.0, where=1):
    global worn
    worn = torch.maximum(worn, torch.exp(-L.d / reach) * much * where)


piece_mask = lambda *names: block(np.flatnonzero(np.isin(name, names)))


def block(faces):
    m = np.zeros((N, N), np.uint8)
    for i in faces:
        paint(m, i)
    return torch.tensor(m, device=D)[None, None].float()


def faces_of(ids):
    """Squares whose corners all lie in a block of points."""
    return np.flatnonzero(np.isin(G, np.unique(ids)).all(1))


has = lambda *sets: (lambda s: lambda a, b, n: a in s and b in s)(set(int(i) for q in sets for i in np.ravel(q)))
patch = torch.zeros(1, 1, N, N, device=D)        # where the grain of the cloth runs the other way
if PIECE == "tunic":
    fr, bk, low, sl = cut["id_front"], cut["id_back"], cut["id_low"], {t: cut["id_sleeve_" + t] for t in "LR"}
    sc = int(cut["sc"])
    neck = np.r_[fr[UP, sc:-sc], bk[UP, sc:-sc]]
    shoulder = np.r_[fr[UP, :sc + 1], fr[UP, -sc - 1:]]
    arm0 = np.r_[sl["L"][0], sl["R"][0]]
    hemline, wrist = low[-1], np.r_[sl["L"][-1], sl["R"][-1]]
    whole_front = np.concatenate([low[::-1][:-1, :FRONT + 1], fr])
    whole_back = np.concatenate([low[::-1][:-1, FRONT + SIDE:2 * FRONT + SIDE + 1][:, ::-1], bk])
    body_, sleeves = piece_mask("front", "back"), piece_mask("sleeve_L", "sleeve_R")
    known = has(neck, shoulder, arm0, hemline, wrist)
    L_hem, L_neck, L_sh, L_arm, L_wr = (Line(border(has(s))) for s in (hemline, neck, shoulder, arm0, wrist))
    sides = Line(border(lambda a, b, n: n in ("front", "back") and not known(a, b, n)))
    under = Line(border(lambda a, b, n: n.startswith("sleeve") and not known(a, b, n)))
    seam(L_sh)
    stitch(L_sh, 6, body_)
    seam(L_arm, press=9, pucker=.34)
    stitch(L_arm, 5.5, body_)
    seam(sides)
    seam(under)
    seam(L_neck, pucker=.12)
    if not PLAIN:
        yokes = Line(along("front", fr[UP - sew.YOKE_F]) + along("back", bk[UP - sew.YOKE_B]))
        seam(yokes, body_)
        yoke = block(np.r_[faces_of(fr[UP - sew.YOKE_F:]), faces_of(bk[UP - sew.YOKE_B:])])
        for q in (2.2, 8.0):
            stitch(yokes, q, yoke)
        tone = tone * (1 - .07 * yoke)
        # shaping seams from the yoke to the hem, in front and behind
        down_f = [whole_front[:-sew.YOKE_F, c] for c in (15, FRONT - 15)]
        down_b = [whole_back[:-sew.YOKE_B, c] for c in (17, FRONT - 17)]
        shaping = Line([r for c in down_f for r in along("front", c)] + [r for c in down_b for r in along("back", c)])
        seam(shaping, body_, press=6)
        stitch(shaping, 2.4, body_)
        # the button band and its stitching
        c0, c1 = sew.PLACKET
        band = block(faces_of(whole_front[:, c0:c1 + 1]))
        edge, back_ = Line(along("front", whole_front[:, c0])), Line(along("front", whole_front[:, c1]))
        stitch(edge, 7, band)
        stitch(edge, 34, band)
        seam(back_, body_, press=4)
        occ = occ * (1 - .5 * line(edge.d, 1.5, 2.5) * (1 - band) * body_)
        # the welt pocket
        a, b, r0, r1 = sew.POCKET
        ids = fr[r0:r1 + 1, a:b + 1]
        rim = Line(along("front", np.r_[ids[0], ids[1:, -1], ids[-1][::-1][1:], ids[::-1, 0][1:]]))
        welt = block(faces_of(ids))
        stitch(rim, 2.2, welt)
        occ = occ * (1 - .45 * torch.exp(-rim.d / 1.6) * (1 - welt) * body_)
        patch = torch.maximum(patch, welt)
    for t in "LR":                               # cuffs and elbow patches
        p = "sleeve_" + t
        cuff = block(faces_of(sl[t][-sew.CUFF - 1:]))
        ring = Line(along(p, sl[t][-sew.CUFF - 1]))
        seam(ring, sleeves * (1 - cuff), press=.1, pucker=.25)
        for q in (5, 8):
            stitch(ring, q, cuff)
        if PLAIN:
            continue
        r_, c_ = np.mgrid[0:SLEEVE + 1, 0:sl[t].shape[1]]
        mid_c, mid_r = UP + UP * .62, SLEEVE * .505
        inside = (np.abs((r_ - mid_r) / 15.5) ** 2.6 + np.abs((c_ - mid_c) / 10.5) ** 2.6) < 1
        fs = [f for f in faces_of(sl[t][inside]) if name[f] == p]
        raw = block(fs)
        soft = (blur(raw, 2.2 * MM) > .5).float()
        cont, _ = cv2.findContours((soft[0, 0].cpu().numpy() * 255).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        L = Line([np.r_[c[:, 0], c[:1, 0]].astype(float) for c in cont[:1]])
        h = h + soft * .55 * ramp(0, 1.2, L.d)
        occ = occ * (1 - .35 * torch.exp(-L.d / 1.4) * (1 - soft) * sleeves)
        for q in (2.0, 6.5):
            stitch(L, q, soft)
        patch = torch.maximum(patch, soft)
        worn = torch.maximum(worn, soft * (.55 + .25 * slow).clamp(0, 1))
        tone = tone * (1 - .05 * soft)
    stitch(L_hem, 20, body_)
    h = h + .35 * ramp(22, 19, L_hem.d) * body_
    stitch(L_wr, 5, sleeves)
    rub(L_wr, 7, .9)
    rub(L_hem, 5, .6)
    if not PLAIN:
        rub(edge, 4, .6, band)
    # the collar's strip: stitched along its edge
    S = sew.SHEET["tunic"]
    y_, x_ = torch.meshgrid(torch.arange(N, device=D).float(), torch.arange(N, device=D).float(), indexing="ij")
    cu, cv_ = (x_ / N * S - 1.00) * 1000, ((1 - y_ / N) * S - .850) * 1000
    strip = ((cu > -2) & (cu < 103) & (cv_ > -3) & (cv_ < 506)).float()[None, None]

    class Edge:
        d, s = ((cu - 44.5).abs())[None, None], cv_[None, None]
    for q in (6.0,):
        stitch(Edge, q, strip)
    rub(Edge, 5, .8, strip)
else:
    hipid, lg = cut["id_hips"], {t: cut["id_leg_" + t] for t in "LR"}
    hemline = np.r_[lg["L"][-1], lg["R"][-1]]
    waistline = hipid[-1]
    known = has(hemline, waistline)
    L_hem = Line(border(has(hemline)))
    seams = Line(border(lambda a, b, n: not known(a, b, n)))
    seam(seams)
    stitch(seams, 2.2)
    stitch(L_hem, 32)
    h = h + .30 * ramp(34, 31, L_hem.d)
    rub(L_hem, 6, .7)
    hf, inn = (LEG - CROTCH) // 2, LEG - CROTCH // 2
    lines = []
    for t in "LR":                               # creases pressed down the front and the back, slanted pockets
        lines += along("front_" + t, lg[t][4:, (hf + inn - LEG) // 2]) + along("back_" + t, lg[t][4:, (hf + inn) // 2])
    crease = Line(lines)
    h = h + torch.exp(-crease.d / 1.5) * .9
    worn = torch.maximum(worn, torch.exp(-crease.d / 1.0) * .45)
    for t in "LR":                               # knees and seat shine a little from use
        ids = lg[t][int(len(lg[t]) * .36):int(len(lg[t]) * .56)]
        knee = block([f for f in faces_of(ids) if name[f] == "front_" + t])
        worn = torch.maximum(worn, blur(knee, 22 * MM / 2) * (.50 + .20 * slow).clamp(0, 1))
    seat = block([f for f in range(len(G)) if name[f].startswith("back") and px[f][:, 1].mean() < np.percentile(px[name == name[f]][:, :, 1], 24)])
    worn = torch.maximum(worn, blur(seat, 20 * MM / 2) * (.42 + .2 * slow).clamp(0, 1))

# ---- the cloth itself
v, u = torch.meshgrid(torch.arange(N, device=D).float() / MM, torch.arange(N, device=D).float() / MM, indexing="ij")
u, v = u[None, None], v[None, None]


def weave(a, b, kind):
    """Height of the yarns, about -1 to 1, at millimeters a across and b along the cloth, and how rough they are."""
    w1, w2 = noise(N, N, 2.0 * MM, 41) * .5, noise(N, N, 7 * MM, 42) * .5
    thick = F.interpolate(noise(N // 50, N, 1.1 * MM, 43), (N, N), mode="bilinear") * .14          # single yarns are thicker and thinner
    if kind in ("wool", "twill"):
        pitch = 1.70 if kind == "wool" else 1.45
        q = (a * .86 + b * .50) / pitch * 2 * np.pi + w2 * .7
        rib = torch.sin(q) * .75 + torch.sin(2 * q + 1) * .15
        across = torch.sin((a * .5 - b * .86) / (pitch * .62) * 2 * np.pi) * .35
        return (rib + across * (rib > -.2)) * (1 + w1) + thick * .8
    if kind in ("knit", "chunky"):              # chunky: thick yarn, stitches that show from across a room
        wide, tall = (3.4, 2.7) if kind == "knit" else (9.0, 7.0)
        x = ((a / wide) % 1 - .5) * 2
        best = torch.zeros_like(a)
        t = b / tall
        for k_ in (-1, 0, 1):
            e = t - t.floor() - k_ - .5
            dx = x.abs() - .50 - .26 * e
            best = torch.maximum(best, (1 - (dx / .52) ** 2 - (e / .86) ** 2).clamp(min=0).sqrt() * (1 + .18 * e))
        return (best * 2 - 1) * 2.2 + w1 * .4
    pitch = 1.5 if kind == "canvas" else 1.25
    over = torch.sin(a * np.pi / pitch * 1.0) * torch.sin(b * np.pi / pitch * 1.0)
    return (torch.where(over > 0, torch.cos(a * 2 * np.pi / pitch).abs(), torch.cos(b * 2 * np.pi / pitch).abs()) * 1.6 - .8) * (1 + w1) + thick * 1.6


DEEP = dict(wool=.105, twill=.070, canvas=.13, knit=.20, chunky=.62, linen=.10)[FABRIC]
W = weave(u, v, FABRIC) * (1 - patch) + weave(v, -u, FABRIC) * patch
hairy = F.interpolate(noise(N, N // 6, 1.5, 44), (N, N), mode="bilinear") * .5 + F.interpolate(noise(N // 6, N, 1.5, 45), (N, N), mode="bilinear") * .5
nap = {"wool": .050, "knit": .05, "chunky": .07}.get(FABRIC, .015)
fine = h + (W * DEEP * (1 - .35 * worn) + hairy * nap) * (1 - thread)
save(small_relief(relief(blur(fine, .6) * MM), 2048), os.path.join(OUT, FILE + "_normal.jpg"), quality=66 if FABRIC == "chunky" else 80)          # thick yarn fills the picture with relief
shade = (blur(h, 1.5) - blur(h, 6 * MM)).clamp(-.8, .5)
melange = hairy * .035 + noise(N, N, 1.4, 47) * .035       # wool is spun from light and dark fibers
c = NEUTRAL * tone * (1 + .11 * W.clamp(-1.5, 1.5) * (1 - thread) + melange) * (1 + .020 * slow + .020 * mid_) * (1 + .12 * shade) * (1 + .13 * worn) * (1 - .22 * thread)
c = c * (.80 + .20 * occ)
c = srgb(c.clamp(0, 1)).expand(1, 3, N, N)
save(F.interpolate(c, (min(N, 2048),) * 2, mode="area"), os.path.join(OUT, FILE + "_color.jpg"))
base = dict(wool=.88, twill=.82, canvas=.84, knit=.92, chunky=.93, linen=.86)[FABRIC]
ro = base + .05 * (1 - occ) + .025 * slow + .02 * mid_ - .035 * W.clamp(-1, 1) - .085 * worn + .03 * hairy - .12 * thread
orm = torch.cat([occ * (1 - .10 * (W < -.5).float()), ro.clamp(.66, .96), torch.zeros_like(ro)], 1)
save(small(orm, 1024), os.path.join(OUT, FILE + "_orm.jpg"))
# ---- a tile of the bare weave
n = 1024
a = torch.arange(n, device=D).float() / n * 2 * np.pi
q = (torch.round(torch.tensor(64 * .86 / 1.7)) * a[None, :] + torch.round(torch.tensor(64 * .5 / 1.7)) * a[:, None])
r = (torch.round(torch.tensor(64 * .5 / 1.05)) * a[None, :] - torch.round(torch.tensor(64 * .86 / 1.05)) * a[:, None])
t = (torch.sin(q) * .75 + torch.sin(r) * .35)[None, None]
save(relief(t * .10 * n / 64), os.path.join(OUT, "weave.jpg"))
print(f"PAINTED {PIECE} in {FABRIC}: {1 / MM:.2f} mm a pixel, {on.mean().item():.0%} of the picture used,", {f: os.path.getsize(os.path.join(OUT, f)) // 1024 for f in os.listdir(OUT) if f.startswith(PIECE) and f.endswith("jpg")})
