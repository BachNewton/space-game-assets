"""Paints a garment: weave, seams, piping, panels and wear, over the folds that uniform_bake.py measured.

    python tools/cloth.py <person.json> <folder> tunic|trousers|leather

The officer's tunic is the default. "cut": {"kind": ...} in the uniform makes other clothes: "sweater" (coarse knit, ribbed edges),
"cardigan" (fine knit with a button band, over a shirt in the color "shirt") or "jacket" (canvas with a covered closure and a yoke).
"""
import glob
import json
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

import skin
from skin import D, blur, cells, noise, save

WHO, FOLDER, PIECE = sys.argv[1:4]
who = json.load(open(WHO, encoding="utf8"))["uniform"]
KIND = who.get("cut", {}).get("kind")
out = os.path.join(FOLDER, "skin")
ramp = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(((v - a) / (b - a)).clamp(0, 1))
srgb = lambda c: torch.where(c <= .0031308, c * 12.92, 1.055 * c.clamp(min=1e-6) ** (1 / 2.4) - .055)
rgb = lambda c: torch.tensor(c, device=D, dtype=torch.float32)[None, :, None, None]


def slope(h):
    """Height in pixels to a relief to add: x and y tilt."""
    return -(torch.roll(h, -1, -1) - torch.roll(h, 1, -1)) / 2, (torch.roll(h, -1, -2) - torch.roll(h, 1, -2)) / 2


if PIECE == "leather":                           # the shoes' own picture, with a grain and creases of its own; the belt uses its plain part
    shoes = json.load(open(WHO, encoding="utf8")).get("shoes", "shoes03")
    src = skin.load(glob.glob(os.path.join(skin.ASSETS, "clothes", shoes, "*diffuse*.png"))[0])
    src = F.interpolate(src, (2048, 2048), mode="bicubic").clamp(0, 1)
    g = src.mean(1, keepdim=True)
    g[..., int(.885 * 2048):] = g.mean()           # the shoes leave this strip free: smooth, tight leather for the belt
    d1, d2, who_ = cells(2048, 2048, 7, 4)
    e1, e2, _ = cells(2048, 2048, 19, 6)
    grain = (-torch.exp(-((d2 - d1) / .13) ** 2) * .5 - torch.exp(-((e2 - e1) / .08) ** 2) * .6)[None, None]
    h = grain * .9 + (blur(g, 1.2) - blur(g, 7)).clamp(-.1, .1) * 26
    x, y = slope(h * .45)
    n = torch.cat([x, y, torch.ones_like(x)], 1)
    save(n / n.norm(dim=1, keepdim=True) * .5 + .5, os.path.join(out, "leather_normal.jpg"))
    lin = rgb(who["leather"]) * (.75 + 2.2 * (blur(g, 2) - g.mean())).clamp(.35, 2.4) * (1 + .10 * noise(2048, 2048, 60, 3) + .10 * grain)
    save(srgb(lin), os.path.join(out, "leather_color.jpg"))
    r = (.36 + .06 * noise(2048, 2048, 90, 5) - .10 * grain).clamp(.2, .8)
    save(torch.cat([torch.ones_like(r), r, torch.zeros_like(r)], 1), os.path.join(out, "leather_orm.jpg"))
    sys.exit()

get = lambda n: torch.tensor(np.load(os.path.join(FOLDER, f"{PIECE}_{n}.npy")).astype(np.float32), device=D).permute(2, 0, 1)[None]
fold, at, shade = get("fold"), get("at"), get("shade")
fit = np.load(os.path.join(FOLDER, "fit.npz"), allow_pickle=True)
J = {str(k): np.array(v) for k, v in zip(fit["joint_names"], fit["joints"])}
N = fold.shape[2]
data = np.load(os.path.join(FOLDER, PIECE + ".npz"))
import cv2                                       # noqa: E402
cover = np.zeros((N, N), np.uint8)               # where cloth is, from the light mesh's own UVs
k = 0
for f in data["faces"]:
    n = int((f >= 0).sum())
    q = data["uv"][k:k + n]
    k += n
    cv2.fillPoly(cover, [np.round(np.stack([q[:, 0] * N, (1 - q[:, 1]) * N], 1) * 16).astype(np.int32)], 1, shift=4)
on = torch.tensor(cover, device=D)[None, None].float()
A, B = data["start"][:int(data["faces"].max()) + 1], data["uv"]
f0 = data["faces"]
starts = np.concatenate([[0], np.cumsum((f0 >= 0).sum(1))])[:-1]
real = np.linalg.norm(A[f0[:, 1]] - A[f0[:, 0]], axis=1)
drawn = np.linalg.norm(B[starts + 1] - B[starts], axis=1) * N
MM = float(np.median(drawn / real)) / 1000       # pixels per millimeter
print(f"{PIECE}: {1 / MM:.2f} mm a pixel, {on.mean().item():.0%} of the picture used")
x, y, z = at[:, 0:1], at[:, 1:2], at[:, 2:3]
v, u = torch.meshgrid(torch.arange(N, device=D).float(), torch.arange(N, device=D).float(), indexing="ij")
line = lambda q, at_, w: torch.exp(-((q - at_) / w) ** 2)


def stitches(q, at_, along):
    """A row of thread at distance at_ (mm) from a line: short raised dashes."""
    return line(q, at_, .55) * ramp(-.35, .1, torch.sin(along * 2 * np.pi / 3.4))


h = torch.zeros(1, 1, N, N, device=D)            # height in mm
tone = torch.ones(1, 1, N, N, device=D)
trim = torch.zeros(1, 1, N, N, device=D)
run = (u + v)[None, None] / MM * .72
diag = lambda pitch: torch.sin((u + v)[None, None] / MM * 2 * np.pi / pitch)
shirt = torch.zeros(1, 1, N, N, device=D)        # where another garment shows
knit = None


def upright():
    """Millimeters across and along the cloth for each pixel: every piece's own up and down, however it lies in the picture."""
    s = torch.where(x > 0, 1., -1.)
    el, wr = (torch.tensor(J[b + "L"], device=D, dtype=torch.float32) for b in ("forearm_", "hand_"))
    ax = (el - wr) / (el - wr).norm()
    sleeve = x.abs() * ax[0] + z * ax[2]
    long = torch.where(x.abs() > .235, sleeve, z)
    gx, gy = (torch.roll(long, -4, 3) - torch.roll(long, 4, 3)), (torch.roll(long, -4, 2) - torch.roll(long, 4, 2))
    count, label = cv2.connectedComponents(cover)
    a, b = torch.zeros_like(x), torch.zeros_like(x)
    lab = torch.tensor(label, device=D)[None, None]
    calm = torch.hypot(gx, gy) < .02
    for k_ in range(1, count):
        m = lab == k_
        if m.sum() < 400:
            continue
        w = m & calm
        dx, dy = gx[w].mean(), gy[w].mean()
        n_ = torch.hypot(dx, dy)
        dx, dy = dx / n_, dy / n_
        a = torch.where(m, (-dy * u + dx * v) / MM, a)
        b = torch.where(m, (dx * u + dy * v) / MM, b)
    return a, b


def stitched(a, b, wide, tall):
    """Knitting: columns of leaning loops, height 0 to 1."""
    q = (a / wide) % 1
    q = (q - .5) * 2
    best = torch.zeros_like(a)
    v_ = b / tall
    for k_ in (-1, 0, 1):
        e = v_ - v_.floor() - k_ - .5
        dx = q.abs() - .50 - .26 * e
        best = torch.maximum(best, (1 - (dx / .52) ** 2 - (e / .86) ** 2).clamp(min=0).sqrt() * (1 + .18 * e))
    return best


if PIECE == "tunic" and KIND:
    front = (y < J["chest"][1] - .02).float()
    pad, cuff = torch.zeros_like(x), torch.full_like(x, 999.)
    for s, t in ((1, "L"), (-1, "R")):
        el, wr = (torch.tensor(J[b + t], device=D, dtype=torch.float32) for b in ("forearm_", "hand_"))
        ax = (wr - el) / (wr - el).norm()
        p = at[:, :3]
        along = ((p - el[None, :, None, None]) * ax[None, :, None, None]).sum(1, keepdim=True)
        far_ = ((p - el[None, :, None, None] - ax[None, :, None, None] * along)).norm(dim=1, keepdim=True)
        cuff = torch.where((x * s > .16) & (far_ < .14), ((wr - el).norm() - along) * 1000, cuff)
    trunk = (x.abs() < .27) & (cuff > 900)
    hem = torch.where(trunk, (z - z[(on > 0) & trunk].min()) * 1000, torch.full_like(z, 999.))
    top = (z - (J["neck"][2] - .008)) * 1000
    neck_ = (x.abs() < .1) * ramp(-2, 2, top)
    base = who["cloth"]
    if KIND in ("sweater", "cardigan"):
        a, b = upright()
        wide, tall = (5.2, 3.9) if KIND == "sweater" else (3.6, 2.8)
        knit = stitched(a, b, wide, tall)
        ribbed = torch.maximum(ramp(62, 58, hem), ramp(62, 58, cuff) * (cuff > -60))
        if KIND == "sweater":
            ribbed = torch.maximum(ribbed, neck_)
        else:
            # the neckline runs round the throat, with a ribbed edge
            throat = torch.hypot(x, (y - J["neck"][1]) * .85)
            open_ = (z - J["neck"][2]) * 700 + (.090 - throat) * 900 + 32 * ((y - J["neck"][1]) / .05).clamp(0, 1)      # the shirt shows further down inside the back
            neck_ = shirt = (x.abs() < .15) * ramp(-1, 1, open_)
            edge_ = (x.abs() < .15) * ramp(-15, -14, open_) * (1 - neck_)
            h += edge_ * (.9 + .5 * torch.sin(torch.atan2(x, J["neck"][1] - y) * 2 * np.pi * 24)) - (x.abs() < .15) * line(open_, 0, 1.2) * 1.2
            knit = knit * (1 - edge_)
            band_ = front * ramp(23, 21, (x * 1000).abs()) * trunk * (1 - neck_)
            ribbed = torch.maximum(ribbed, band_ * .0)
            knit = knit * (1 - band_) + band_ * (.55 + .45 * torch.sin(b * 2 * np.pi / 3.4))
            h += band_ * 1.1 - front * trunk * line((x * 1000).abs(), 23, 1.6) * .9
            h -= front * trunk * line(x * 1000, -21, 1.0) * 1.0
        rib = torch.sin(a * 2 * np.pi / (wide * 4)).clamp(-.35, .6)
        h += ribbed * rib * 2.0 - line(hem, 61, 2.0) * .7 - line(cuff, 61, 2.0) * .7
        tone = tone * (1 + .10 * ribbed * rib)
        wool, pitch, rough = 0., 2., .92
    else:                                         # jacket
        cx = x * 1000
        flap = front * trunk * (1 - neck_)
        h += flap * ramp(33, 31, cx) * ramp(-33, -31, cx) * 1.7 - flap * (line(cx.abs(), 33.5, 1.3)) * .9
        for q in (27, 21):
            h += flap * stitches(cx.abs(), q, z * 1000) * .4
        yoke = (z - (J["upper_arm_L"][2] - .055)) * 1000
        body_ = trunk.float() * (1 - flap * (cx.abs() < 34))
        h += body_ * (ramp(-1, 1, yoke) * .8 - line(yoke, -1, 1.2) * .8 + stitches(yoke, 4, x * 1000) * .4 + stitches(yoke, 9, x * 1000) * .4)
        for q in (6, 26, 32):
            h += stitches(hem, q, run) * .4 + stitches(cuff, q, run) * .4
        h -= line(hem, 29, 3) * .3 + line(cuff, 58, 1.6) * 1.0
        h += stitches(cuff, 63, run) * .4 - line(top, 0, 1.6) * (x.abs() < .1) * 1.2
        tone = tone * (1 - .07 * (torch.rand(1, device=D) * 0 + ramp(30, 0, hem) + ramp(24, 0, cuff) * (cuff > -40)))        # worn paler or darker where it rubs
        wool, pitch, rough = .8, 1.1, .74
elif PIECE == "tunic":
    front = (y < J["chest"][1] - .02).float()
    arm = torch.zeros_like(x)
    cuff = torch.full_like(x, 999.)
    pad = torch.zeros_like(x)
    for s, t in ((1, "L"), (-1, "R")):
        el, wr, sh = (torch.tensor(J[b + t], device=D, dtype=torch.float32) for b in ("forearm_", "hand_", "upper_arm_"))
        p = at[:, :3]
        ax = (wr - el) / (wr - el).norm()
        side = (x * s > .16)
        along = ((p - el[None, :, None, None]) * ax[None, :, None, None]).sum(1, keepdim=True)
        far_ = ((p - el[None, :, None, None] - ax[None, :, None, None] * along)).norm(dim=1, keepdim=True)
        cuff = torch.where(side & (far_ < .12), ((wr - el).norm() - along) * 1000, cuff)
        ua = (el - sh) / (el - sh).norm()
        q = ((p - sh[None, :, None, None]) * ua[None, :, None, None]).sum(1, keepdim=True) * 1000
        r_ = ((y - sh[1]) / .056) ** 2 + ((q - 6) / 74) ** 2
        up_ = (z > sh[2] + .012 - q / 1000 * .62)
        inside_ = ramp(1.0, .94, r_) * up_ * (x * s > .06)
        pad = torch.maximum(pad, inside_)
        h += inside_ * (torch.sin(q * 2 * np.pi / 8.5).abs() ** .6 * 1.5)
        h -= line(r_, .97, .035) * up_ * (x * s > .06) * .9
    tone = tone * (1 - .20 * pad)
    # the closure runs down his left side of the chest, from the collar to the hem
    cx = (x - .052 - .10 * ramp(J["neck"][2] - .02, J["neck"][2] - .16, z) * .35) * 1000
    lap = front * (cx.abs() < 40)
    h += lap * (ramp(-1.2, .4, -cx) * 1.0 * ramp(-34, -20, cx)) - lap * line(cx, 1.4, 1.0) * 1.1
    trim = torch.maximum(trim, lap * ramp(1.5, .8, (cx + 1.6).abs()))
    h += lap * stitches(cx, -7, z * 1000) * .35
    # cuffs, hem, collar
    trim = torch.maximum(trim, ramp(1.4, .8, (cuff - 78).abs()))
    h += ramp(1.8, .4, (cuff - 78).abs()) * .8
    tone = tone * (1 - .22 * ramp(78, 77, cuff) * (cuff > -40))
    h += stitches(cuff, 72, run) * .35 + stitches(cuff, -4, run) * .35
    hem = (z - z[on > 0].min()) * 1000
    h += stitches(hem, 14, run) * .40 - line(hem, 14, 3) * .25
    top = (z - (J["neck"][2] - .008)) * 1000 * (x.abs() < .1)
    h -= line(top, 0, 1.6) * (x.abs() < .1) * 1.2
    belt = (z - float(data["waist"])) * 1000 * (cuff > 900)
    base, wool, pitch, rough = who["cloth"], 1.0, 1.9, .82
else:
    s = torch.where(x > 0, 1., -1.)
    base, wool, pitch, rough = who["trousers"], .7, 1.5, .80
    hem = (z - z[on > 0].min()) * 1000
    h += stitches(hem, 26, run) * .30
    # a pressed crease down the front and back of each leg
    kx = torch.where(z > J["shin_L"][2], J["shin_L"][0] + (J["thigh_L"][0] - J["shin_L"][0]) * (z - J["shin_L"][2]) / (J["thigh_L"][2] - J["shin_L"][2]),
                     J["foot_L"][0] + (J["shin_L"][0] - J["foot_L"][0]) * (z - J["foot_L"][2]) / (J["shin_L"][2] - J["foot_L"][2]))
    h += torch.exp(-((x.abs() - kx).abs() * 1000 / 3.2)) * 1.6
# sewn seams: a groove with a row of stitches on either side
def sewn(q, among, along):
    global h
    h = h - among * line(q, 0, 1.2) * 1.3 + among * (stitches(q.abs(), 5.5, along) * .38 - line(q.abs(), 5.5, 2.2) * .18)


if PIECE == "tunic":
    for s_, t in ((1, "L"), (-1, "R")):
        sh = J["upper_arm_" + t]
        c0 = sh + np.array([-s_ * .020, 0, 0])
        q = ((x - c0[0]) * s_ * .88 - (z - c0[2]) * .47) * 1000
        near_ = ((x - c0[0]) ** 2 + (y - c0[1]) ** 2 + (z - c0[2]) ** 2 < .118 ** 2).float() * (1 - pad)
        sewn(q, near_, torch.atan2(y - c0[1], z - c0[2]) * 75)
        sewn((y - J["chest"][1] - .012) * 1000, ((x * s_ > .10) & (z < sh[2] - .16) & (cuff > 900)).float(), z * 1000)
else:
    for s_, t in ((1, "L"), (-1, "R")):
        sewn((y - J["shin_" + t][1] - .012) * 1000, ((x - kx * s_) * s_ > .02).float() * (x * s_ > 0), z * 1000)
# twill, uneven yarn, and the fuzz of wool
yarn = noise(N, N, 3, 41) * .35 + noise(N, N, 9, 42) * .25
if knit is not None:
    h = h + knit * (1.0 if KIND == "sweater" else .7) * (1 - shirt)
    wool = .9 * shirt                            # the shirt is plain woven cloth
weave = (diag(pitch) * .5 + torch.sin((u - v)[None, None] / MM * 2 * np.pi / (pitch * .62)) * .22) * (1 + yarn)
fuzz = noise(N, N, 1.6, 43) * .25
h = h + (weave * .20 + fuzz * .09) * wool * (1 - trim)
hp = blur(h, .7) * MM
sx, sy = slope(hp)
f3 = fold[:, :3] * 2 - 1 if fold[:, 2:3][on > 0].min() >= 0 else fold[:, :3]
good = blur(((on > 0) & (f3[:, 2:3] > .50)).float(), 4).clamp(0, 1) ** 3
f3 = f3 * good + rgb([0., 0., 1.]) * (1 - good)     # under the arms the cloth folds over itself: no relief there
n = torch.cat([f3[:, 0:1] * 1.08 / f3[:, 2:3].clamp(min=.2) + sx, f3[:, 1:2] * 1.08 / f3[:, 2:3].clamp(min=.2) + sy, torch.ones_like(sx)], 1)
save(n / n.norm(dim=1, keepdim=True) * .5 + .5, os.path.join(out, PIECE + "_normal.jpg"))
occ = shade[:, 0:1].clamp(.35, 1)
occ = torch.where(on > 0, occ, torch.ones_like(occ))
seen = blur(h - blur(h, 2.5 * MM * 2), .6)
base_ = rgb(base) if KIND is None or PIECE != "tunic" else rgb(base) * (1 - shirt) + rgb(who.get("shirt", base)) * shirt
if knit is not None:
    tone = tone * (1 - (1 - shirt) * (.30 - .34 * knit))
c = base_ * tone * (1 + .20 * weave + .24 * fuzz + .05 * noise(N, N, 60 * MM, 44) + .035 * noise(N, N, 8 * MM, 45)) * (1 + .22 * seen.clamp(-1, .6)) * (.72 + .28 * occ)
c = c * (1 - trim) + rgb(who["trim"]) * trim * (1 + .1 * weave)
col = srgb(c.clamp(0, 1))
ro = (rough + .06 * noise(N, N, 30 * MM, 46) - .05 * weave) * (1 - trim) + .42 * trim
half = lambda t: F.interpolate(t, (2048, 2048), mode="area")
save(half(col), os.path.join(out, PIECE + "_color.jpg"))
save(half(torch.cat([occ, ro.clamp(.1, 1), torch.zeros_like(ro)], 1)), os.path.join(out, PIECE + "_orm.jpg"))
