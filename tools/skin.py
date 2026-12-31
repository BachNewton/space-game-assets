"""Makes the picture set of one realistic person from a MakeHuman skin: color, relief and roughness.

    python tools/skin.py <person.json> <out folder>

Only the head and hands show on a dressed person, so they get nearly all of the 4096 x 4096 picture, about 0.15 mm a pixel. The eyes and
teeth share it. PLACES says where each part of the MakeHuman pictures went; person.py moves the UVs the same way.
Writes brows.png and lashes.png in the right color, color.jpg, normal.jpg (OpenGL, as glTF wants), orm.jpg (occlusion, roughness, metal), hair.png (eight layers of short hair with
alpha) and hair_mask.npy (where hair grows, in the MakeHuman skin's own UVs).
"""
import glob
import math
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "makehuman", "assets")
D = "cuda" if torch.cuda.is_available() else "cpu"
N = 4096
# part: source picture, its rectangle (left, top, right, bottom as shares), turned?, place in the new picture (left, top, width, height in pixels)
PLACES = {"head": ("skin", (.632, .172, .998, .866), True, (0, 0, 4096, 2160)),
          "hands": ("skin", (.355, .792, .772, .998), False, (0, 2184, 2456, 1213)),
          "neck": ("skin", (.10, .018, .67, .242), False, (0, 3410, 1746, 686)),
          "eyes": ("eyes", (0, 0, 1, 1), False, (2480, 2184, 796, 796)),
          "teeth": ("teeth", (0, 0, 1, 1), False, (3300, 2184, 796, 796))}
SCALP = (.632, .172, .868, .866)                 # the part of the skin where hair layers may grow
LAYERS = 8


def move_uv(part, uv):
    """MakeHuman UVs (v up) to UVs in the new picture (v up)."""
    _, (l, t, r, b), turned, (x, y, w, h) = PLACES[part]
    a, c = (uv[:, 0] - l) / (r - l), (1 - uv[:, 1] - t) / (b - t)
    if turned:
        a, c = c, a
    return np.stack([(x + a * w) / N, 1 - (y + c * h) / N], 1)


def scalp_uv(layer, uv):
    l, t, r, b = SCALP
    a, c = (uv[:, 0] - l) / (r - l), (1 - uv[:, 1] - t) / (b - t)
    return np.stack([c, 1 - (layer + .01 + .98 * a) / LAYERS], 1)


load = lambda p: torch.tensor(np.asarray(Image.open(p).convert("RGB"), np.float32) / 255, device=D).permute(2, 0, 1)[None]


def blur(x, s):
    r = max(1, int(s * 3))
    k = torch.exp(-torch.arange(-r, r + 1, device=D).float() ** 2 / (2 * s * s))
    k = (k / k.sum())[None, None]
    c = x.shape[1]
    x = F.conv2d(F.pad(x, (r, r, 0, 0), mode="replicate"), k[:, :, None].expand(c, 1, 1, -1), groups=c)
    return F.conv2d(F.pad(x, (0, 0, r, r), mode="replicate"), k[..., None].expand(c, 1, -1, 1), groups=c)


def noise(h, w, cell, seed):
    g = torch.Generator(device=D).manual_seed(seed)
    n = torch.randn(1, 1, max(2, int(h / cell)), max(2, int(w / cell)), device=D, generator=g)
    return F.interpolate(n, (h, w), mode="bicubic")


def cells(h, w, size, seed):
    """Scattered points: distance to the nearest and the second nearest, in cells, and a number for each."""
    g = torch.Generator(device=D).manual_seed(seed)
    gh, gw = int(h / size) + 3, int(w / size) + 3
    P, tag = torch.rand(gh, gw, 2, device=D, generator=g), torch.rand(gh, gw, device=D, generator=g)
    y, x = torch.meshgrid(torch.arange(h, device=D) / size + 1, torch.arange(w, device=D) / size + 1, indexing="ij")
    i, j = x.long(), y.long()
    d1, d2, who = torch.full_like(x, 9), torch.full_like(x, 9), torch.zeros_like(x)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            jj, ii = (j + dj).clamp(0, gh - 1), (i + di).clamp(0, gw - 1)
            q = P[jj, ii]
            d = torch.hypot(ii + q[..., 0] - x, jj + q[..., 1] - y)
            near = d < d1
            d2 = torch.where(near, d1, torch.minimum(d2, d))
            who, d1 = torch.where(near, tag[jj, ii], who), torch.minimum(d, d1)
    return d1, d2, who


def normal_of(h, strength):
    """Relief from a height in pixels."""
    dx = (torch.roll(h, -1, -1) - torch.roll(h, 1, -1)) / 2 * strength
    dy = (torch.roll(h, -1, -2) - torch.roll(h, 1, -2)) / 2 * strength
    n = torch.cat([-dx, dy, torch.ones_like(h)], 1)
    return n / n.norm(dim=1, keepdim=True)


def save(x, path, mode="RGB"):
    Image.fromarray((x[0].permute(1, 2, 0).clamp(0, 1) * 255 + .5).byte().cpu().numpy(), mode).save(path, **({"quality": 82, "subsampling": 0 if "normal" in path else 2} if path.endswith("jpg") else {}))


def recolor(path, to, out):
    """Brows and lashes keep their hairs' light and dark, in another color."""
    b = np.array(Image.open(path).convert("RGBA"), np.float32)
    g = b[..., :3].mean(-1, keepdims=True)
    b[..., :3] = (g / max(1, g[b[..., 3] > 60].mean())).clip(.35, 1.9) * np.array(to) * 255
    Image.fromarray(b.clip(0, 255).astype("uint8")).save(out)


def make(skin, out, hair=(.42, .41, .40), eyes="brown", warm=(1, 1, 1), brows="eyebrow012", brow_color=(.20, .19, .18), lashes="eyelashes02", hairline=None):
    os.makedirs(out, exist_ok=True)
    recolor(os.path.join(ASSETS, "eyebrows", brows, brows + ".png"), brow_color, os.path.join(out, "brows.png"))
    recolor(os.path.join(ASSETS, "eyelashes", lashes, lashes + ".png"), (.03, .025, .02), os.path.join(out, "lashes.png"))
    tones = [load(glob.glob(os.path.join(ASSETS, "skins", s, "*diffuse*.png"))[0]) for s in ([skin] if isinstance(skin, str) else skin)]
    size = max((s.shape[2:] for s in tones), key=lambda q: q[0])
    src = {"skin": sum(F.interpolate(s, size, mode="bicubic") for s in tones) / len(tones),          # several skins: the tone between them
           "eyes": load(os.path.join(ASSETS, "eyes", "materials", eyes + "_eye.png")),
           "teeth": load(os.path.join(ASSETS, "teeth", "teeth_base", "teeth.png"))}
    S = src["skin"]
    H, W = S.shape[2:]
    y, x = torch.meshgrid(torch.arange(H, device=D) / H, torch.arange(W, device=D) / W, indexing="ij")
    lum = (S * torch.tensor([.3, .6, .1], device=D)[None, :, None, None]).sum(1, keepdim=True)
    ramp = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(((v - a) / (b - a)).clamp(0, 1))
    # ---- where hair grows: dark after blurring, on the back and top of the head only
    side = (y - .518).abs()                       # 0 in the middle of the face, .14 at the ears, .34 at the nape
    low = torch.full_like(x, .765)                # how far down the head hair may reach there
    for a, b, d in ((.07, .115, .025), (.115, .135, .012), (.172, .185, .062)):
        low = low + ramp(a, b, side) * d
    dark = load(glob.glob(os.path.join(ASSETS, "skins", "old_african_male", "*diffuse.png"))[0])       # the one skin with its scalp painted dark: every skin is laid out the same way
    dark = F.interpolate((dark * torch.tensor([.3, .6, .1], device=D)[None, :, None, None]).sum(1, keepdim=True), (H, W), mode="bicubic")
    mask = ramp(.225, .14, blur(dark, 4)) * ramp(.006, -.006, x - low)[None, None] * ((x > .634) & (y > .174) & (y < .864))[None, None]
    if hairline is not None:                      # longer hair: its own hairline, a little ragged, and `hairline` further down the forehead
        at, to = (0, .05, .080, .100, .125, .150, .172, .188, .34), (.768, .771, .781, .799, .822, .818, .814, .872, .876)
        line = torch.tensor(np.interp(side.cpu().numpy(), at, to).astype("float32"), device=D) + hairline * ramp(.19, .15, side)
        hairs = F.interpolate(noise(H, W // 12, 1.6 * H / 2048, 51), (H, W), mode="bilinear")[0, 0]      # single hairs, across the edge
        ragged = hairs * .0040 + noise(H, W, 28 * H / 2048, 52)[0, 0] * .0014
        mask = (ramp(.007, -.011, x - line - ragged) * ((x > .634) & (y > .174) & (y < .864)))[None, None]
    mask = blur(mask, 4.5 if hairline is None else .8)
    np.save(os.path.join(out, "hair_mask.npy"), mask[0, 0].cpu().numpy())
    col = torch.zeros(1, 3, N, N, device=D) + torch.tensor([.30, .17, .11], device=D)[None, :, None, None]
    height, rough = torch.zeros(1, 1, N, N, device=D), torch.full((1, 1, N, N), .55, device=D)
    occ = torch.ones(1, 1, N, N, device=D)
    warm = torch.tensor(warm, device=D)[None, :, None, None]
    grey = torch.tensor(hair, device=D)[None, :, None, None]
    for part, (pic, (l, t, r, b), turned, (px, py, w, h)) in PLACES.items():
        P = src[pic]
        ph, pw = P.shape[2:]
        cut = lambda z: (lambda q: q.transpose(2, 3) if turned else q)(z[:, :, int(t * ph + .5):int(b * ph + .5), int(l * pw + .5):int(r * pw + .5)])
        big = lambda z: F.interpolate(cut(z), (h, w), mode="bicubic", align_corners=False)
        c = big(P).clamp(0, 1)
        if pic == "skin":
            c = c * warm
            g = (c * torch.tensor([.3, .6, .1], device=D)[None, :, None, None]).sum(1, keepdim=True)
            m = big(mask).clamp(0, 1) if part == "head" else torch.zeros_like(g)
            fine, folds = blur(g, 1.5) - blur(g, 6), blur(g, 4) - blur(g, 34)
            # skin close up: pores, and the net of tiny lines between them
            d1, d2, who = cells(h, w, 7.5, 3)
            e1, e2, _ = cells(h, w, 17, 5)
            pore = -torch.exp(-(d1 / .24) ** 2) * (.35 + .65 * who)
            net = -torch.exp(-((d2 - d1) / .10) ** 2) * .30 - torch.exp(-((e2 - e1) / .07) ** 2) * .45
            patch = (noise(h, w, 260, 9) * .25 + 1).clamp(.5, 1.5)
            hgt = (pore + net)[None, None] * .55 * patch + folds.clamp(-.10, .10) * 26 + fine * 9
            curl = noise(h, w, 5, 21) + .6 * noise(h, w, 10, 22)
            if hairline is not None:             # combed strands instead of cropped curls
                curl = F.interpolate(noise(h // 14, w, 2.2, 21), (h, w), mode="bilinear") * .6
            hgt = hgt * (1 - .7 * m) + curl * 1.1 * m
            blot = noise(h, w, 22, 11) * .012 + noise(h, w, 90, 12) * .018
            c = c * (1 + blot + (pore + net)[None, None] * .05) * (1 + torch.tensor([.03, -.01, -.02], device=D)[None, :, None, None] * noise(h, w, 140, 13))
            hairy = grey * (.55 + .30 * curl.clamp(-1, 1.2))
            c = c * (1 - m) + (c * .25 + hairy * .55) * m
            ro = .50 + .05 * noise(h, w, 120, 15) + (pore + net)[None, None] * -.05 + .30 * m
            if part == "head":                   # nose, forehead and lips shine a little more than cheeks
                V, U = torch.meshgrid(torch.arange(h, device=D) / h, torch.arange(w, device=D) / w, indexing="ij")
                zone = torch.exp(-(((U - .50) / .085) ** 2 + ((V - .62) / .30) ** 2))[None, None]
                ro = ro - .09 * zone * (1 - m)
            oc = (1 + folds.clamp(-.12, .02) * 2.2)
        else:
            hgt, oc = torch.zeros(1, 1, h, w, device=D), torch.ones(1, 1, h, w, device=D)
            ro = torch.full((1, 1, h, w), .07 if part == "eyes" else .22, device=D)
            if part == "teeth":
                c = c * torch.tensor([.86, .82, .76], device=D)[None, :, None, None]
            else:
                iris = ramp(.06, .22, c.max(1, keepdim=True)[0] - c.min(1, keepdim=True)[0])
                g = c.mean(1, keepdim=True)          # the library's brown is nearly red
                c = c * (1 - iris) * torch.tensor([.90, .86, .82], device=D)[None, :, None, None] + iris * (g * torch.tensor([1.45, .92, .55], device=D)[None, :, None, None] if eyes.startswith("brown") else (c * .62 + g * .38) * .74)
        col[:, :, py:py + h, px:px + w], height[:, :, py:py + h, px:px + w] = c, hgt
        rough[:, :, py:py + h, px:px + w], occ[:, :, py:py + h, px:px + w] = ro, oc
    save(col, os.path.join(out, "color.jpg"))
    save(normal_of(height, .42) * .5 + .5, os.path.join(out, "normal.jpg"))
    save(F.interpolate(torch.cat([occ, rough.clamp(.05, 1), torch.zeros_like(rough)], 1), (2048, 2048), mode="area"), os.path.join(out, "orm.jpg"))
    # ---- short curly hair as eight layers: each one holds the curls that reach that high
    n, tall = 2048, 4096
    l, t, r, b = SCALP
    strip = tall // LAYERS
    m = F.interpolate(mask[:, :, int(t * H):int(b * H), int(l * W):int(r * W)].transpose(2, 3), (strip, n), mode="bilinear")
    a = torch.zeros(1, 4, tall, n, device=D)
    d1, d2, who = [F.interpolate(x[None, None], (strip, n), mode="bilinear" if i < 2 else "nearest")[0, 0] for i, x in enumerate(cells(strip, n // 4, 3.6, 31))]   # a layer is four times finer across
    m = ((blur(m, 18) - .42) * 2.0 + noise(strip, n, 5, 36) * .09 + noise(strip, n, 22, 37) * .07).clamp(0, 1)      # the hairline thins out unevenly
    swirl = noise(strip, n, 3, 33) * .16
    top = (1.02 - d1 * .85)[None, None] + swirl + (who[None, None] - .5) * .28 + noise(strip, n, 26, 34) * .05
    for k in range(LAYERS):
        f = (k + .6) / LAYERS
        al = ramp(-.06, .06, top * ramp(.08, .60, m) - f * .80)
        shade = (.60 + .40 * f) * (1 + .10 * noise(strip, n, 70, 35).clamp(-1, 1) + .55 * (who[None, None] - .55))   # salt and pepper, curl by curl
        shade = (shade * 20).round() / 20
        y0 = k * strip
        a[:, :3, y0:y0 + strip], a[:, 3:, y0:y0 + strip] = (grey * 1.12 * shade).clamp(0, 1), (al > .5).float()
    save(a, os.path.join(out, "hair.png"), "RGBA")


def strands(out, hair):
    """Long hair for hair.py: eight strips side by side, root at the top, from full to a few loose hairs. Color with alpha, and relief."""
    h, w = 2048, 256
    v, u = torch.meshgrid(torch.linspace(0, 1, h, device=D), torch.arange(w, device=D).float(), indexing="ij")
    g = torch.Generator(device=D).manual_seed(8)
    R = lambda a, b: a + (b - a) * float(torch.rand(1, device=D, generator=g))
    hair = torch.tensor(hair, device=D)[:, None, None]
    strips, reliefs = [], []
    for k, (many, end) in enumerate(((260, .97), (220, .92), (150, .86), (138, .80), (120, .78), (104, .70), (44, .70), (26, .62))):
        depth, shade = torch.full((h, w), -1.0, device=D), torch.full((h, w), .62, device=D)
        locks = [(R(20, w - 20), R(-1, 1)) for _ in range(9)]
        for i in range(many):
            x0 = R(5, w - 5)
            lock, bend = min(locks, key=lambda q: abs(q[0] - x0))
            x = x0 + (lock - x0) * (.15 + .45 * R(0, 1)) * v ** 1.6 + bend * 9 * torch.sin(v * R(2.6, 3.4)) + R(1, 4) * torch.sin(v * R(5, 14) + R(0, 6))
            stop = R(end - .30, 1.0) if i % 3 else R(end, 1.0)
            begin = R(0, .015 if k < 2 else .07)
            half = R(1.1, 2.1) * ((stop - v) / .22).clamp(0, 1) ** .6 * ((v - begin) / .03).clamp(0, 1) ** .5
            off = (u - x) / half.clamp(min=1e-3)
            z = torch.where((off.abs() < 1) & (half > .45), (1 - off ** 2).clamp(min=0).sqrt() * .5 + R(0, 1), torch.full_like(off, -1.0))
            on = z > depth
            shade = torch.where(on, R(.78, 1.22) * (.62 + .38 * (v / .12).clamp(0, 1)) * (.85 + .15 * z), shade)
            depth = torch.maximum(depth, z)
        al = (depth > -.5).float()
        c = torch.cat([(hair * shade).clamp(0, 1), al[None]])
        c[3, :, :2] = c[3, :, -2:] = 0
        strips.append(c)
        reliefs.append(torch.where(depth > -.5, depth, torch.zeros_like(depth)))
    save(torch.cat(strips, 2)[None], os.path.join(out, "strands.png"), "RGBA")
    save(normal_of(blur(torch.cat(reliefs, 1)[None, None], .7), .7) * .5 + .5, os.path.join(out, "strands_normal.jpg"))


if __name__ == "__main__":
    import json
    w = json.load(open(sys.argv[1], encoding="utf8"))
    make(w["skin"], sys.argv[2], w["hair"], w["eyes"], w["warm"], w["brows"], w["brow_color"], w["lashes"], w["style"].get("hairline", 0) if w.get("style") else None)
    if w.get("style"):
        strands(sys.argv[2], w["hair"])
