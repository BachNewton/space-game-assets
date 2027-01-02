"""Makes the picture set of one realistic person from a MakeHuman skin: color, relief and roughness.

    python tools/skin.py <person.json> <out folder> [arms]        arms: the picture for the player's own arms (first_person.py), nothing else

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
          "arm_L": ("skin", (.626, .124, .754, .242), False, (1770, 3410, 744, 686)),
          "arm_R": ("skin", (.006, .124, .134, .242), False, (2530, 3410, 744, 686)),
          "eyes": ("eyes", (0, 0, 1, 1), False, (2480, 2184, 796, 796)),
          "teeth": ("teeth", (0, 0, 1, 1), False, (3300, 2184, 796, 796))}
ARMS = {"hands": ("skin", (.355, .792, .772, .998), False, (0, 0, 4096, 2023)),            # a picture of the arms alone, for the player's own view: first_person.py
        "arm_L": ("skin", (.500, .095, .760, .290), False, (0, 2040, 2000, 1500)), "arm_R": ("skin", (0, .095, .260, .290), False, (2080, 2040, 2000, 1500))}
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


def noise_on(xyz, size, seed):
    """Noise that lies on the body itself (xyz: a place in meters for each pixel), so it runs on across the cuts between two pieces of the picture."""
    g = torch.Generator(device=D).manual_seed(seed)
    v = torch.randn(64, 64, 64, device=D, generator=g)
    q = xyz / size
    i = torch.floor(q).long()
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                share = (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
                out = out + share * v[(i[0] + a) % 64, (i[1] + b) % 64, (i[2] + c) % 64]
    return (out * .85)[None, None]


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


def brush(xyz, dens, way, length, rate, seed, bend=.16):
    """Single hairs painted on the skin, each with its own root, direction and shade. xyz: the place on the body for each pixel. dens: how thickly they grow there, 0 to 1. way(points):
    which way they lie. length in meters, rate: hairs on a square millimeter where dens is 1. Returns how much of each pixel is hair, and how light that hair is (1 in the middle)."""
    import cv2
    rng = np.random.default_rng(seed)
    X = cv2.GaussianBlur(xyz.permute(1, 2, 0).cpu().numpy(), (0, 0), 5)
    gy, gx = np.gradient(X, axis=(0, 1))
    area = np.linalg.norm(np.cross(gx, gy), axis=2)
    p = (area * np.clip(dens, 0, 1.5) * ((area > 1e-9) & (area < 1e-7))).ravel()
    h, w = area.shape
    cover, tone = np.zeros((h, w), np.uint8), np.full((h, w), 128, np.uint8)
    n = int(p.sum() * 1e6 * rate)
    if n < 1:
        return (torch.zeros(1, 1, h, w, device=D),) * 2
    at = np.searchsorted(np.cumsum(p), rng.random(n) * p.sum()).clip(0, h * w - 1)
    y, x = at // w, at % w
    d, a, b = way(X[y, x]), gx[y, x], gy[y, x]
    d = d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
    aa, bb, ab, da, db = (a * a).sum(1), (b * b).sum(1), (a * b).sum(1), (d * a).sum(1), (d * b).sum(1)
    det = np.maximum(aa * bb - ab * ab, 1e-20)
    v = np.stack([(da * bb - db * ab) / det, (db * aa - da * ab) / det], 1) * (length * rng.uniform(.55, 1.15, n))[:, None]
    t = rng.normal(0, bend, n)
    v = np.stack([v[:, 0] * np.cos(t) - v[:, 1] * np.sin(t), v[:, 0] * np.sin(t) + v[:, 1] * np.cos(t)], 1)
    far = np.linalg.norm(v, axis=1, keepdims=True)
    v *= np.minimum(1, 130 / np.maximum(far, 1e-6))
    off = v[:, ::-1] * [1, -1] * rng.normal(0, .07, n)[:, None]
    o = np.stack([x, y], 1) + rng.random((n, 2))
    lines = np.round(np.stack([o, o + v * .5 + off, o + v], 1) * 16).astype(np.int32)
    for q, s in zip(lines, rng.integers(70, 190, n)):
        cv2.polylines(cover, [q], False, 255, 1, cv2.LINE_AA, 4)
        cv2.polylines(tone, [q], False, int(s), 1, cv2.LINE_AA, 4)
    as_ = lambda z: torch.tensor(z.astype("float32"), device=D)[None, None]
    return as_(cover) / 255, as_(tone) / 128


def normal_of(h, strength):
    """Relief from a height in pixels."""
    dx = (torch.roll(h, -1, -1) - torch.roll(h, 1, -1)) / 2 * strength
    dy = (torch.roll(h, -1, -2) - torch.roll(h, 1, -2)) / 2 * strength
    n = torch.cat([-dx, dy, torch.ones_like(h)], 1)
    return n / n.norm(dim=1, keepdim=True)


def save(x, path, mode="RGB", quality=82, most=0):
    """most: the largest the file may become, in MiB. Old skin has so much detail that it would outgrow the person's budget."""
    Image.fromarray((x[0].permute(1, 2, 0).clamp(0, 1) * 255 + .5).byte().cpu().numpy(), mode).save(path, **({"quality": quality, "subsampling": 0 if "normal" in path else 2} if path.endswith("jpg") else {}))
    if most and os.path.getsize(path) > most * 2 ** 20 and quality > 56:
        save(x, path, mode, quality - 4, most)


def recolor(path, to, out):
    """Brows and lashes keep their hairs' light and dark, in another color. A fourth number below 1 makes them thinner."""
    b = np.array(Image.open(path).convert("RGBA"), np.float32)
    g = b[..., :3].mean(-1, keepdims=True)
    b[..., :3] = (g / max(1, g[b[..., 3] > 60].mean())).clip(.35, 1.9) * np.array(to[:3]) * 255
    b[..., 3] *= to[3] if len(to) > 3 else 1
    Image.fromarray(b.clip(0, 255).astype("uint8")).save(out)


def make(skin, out, hair=(.42, .41, .40), eyes="brown", warm=(1, 1, 1), brows="eyebrow012", brow_color=(.20, .19, .18), lashes="eyelashes02", hairline=None, cut=True, part=None, freckles=0.0, pores=1.0, young=0.0, lash_color=(.03, .025, .02), lips=1.0, beard=0.0, beard_kind="full", bald=False, back=False, beard_long=.0016, places=None):
    """hairline: for hair that is combed, how much further down the forehead it starts. cut: it is clipped short at the sides and the nape, so it fades out there.
    part: where longer hair is parted, in meters to his left: the skin shows there. freckles: 0 to 1. pores: how coarse the skin is close up, 1 for an adult and about .35 for a child.
    young: 1 for a child's hairline, which runs round over the temples instead of drawing back there.
    lips: how much of their own color the lips keep, 0 for the skin around them.
    bald: short hair grows only in a wreath from temple to temple round the back.
    back: hair is combed away from the face.
    Every hairline ends hair by hair: the fewer, the farther out. There is no edge.
    beard: how dark the roots of a beard are, 0 to 1. Its hairs are strips of hair.py."""
    os.makedirs(out, exist_ok=True)
    recolor(os.path.join(ASSETS, "eyebrows", brows, brows + ".png"), brow_color, os.path.join(out, "brows.png"))
    recolor(os.path.join(ASSETS, "eyelashes", lashes, lashes + ".png"), lash_color, os.path.join(out, "lashes.png"))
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
    low = low - .011 * torch.exp(-((side - .058) / .018) ** 2)                # it draws back at the temples
    low = low + noise(H, W, 7 * H / 2048, 54)[0, 0] * .0022 + noise(H, W, 24 * H / 2048, 55)[0, 0] * .0022
    dark = load(glob.glob(os.path.join(ASSETS, "skins", "old_african_male", "*diffuse.png"))[0])       # the one skin with its scalp painted dark: every skin is laid out the same way
    dark = F.interpolate((dark * torch.tensor([.3, .6, .1], device=D)[None, :, None, None]).sum(1, keepdim=True), (H, W), mode="bicubic")
    mask = ramp(.225, .14, blur(dark, 4)) * ramp(.006, -.006, x - low)[None, None] * ((x > .634) & (y > .174) & (y < .864))[None, None]
    if hairline is not None:                      # longer hair: its own hairline, a little ragged, and `hairline` further down the forehead
        at, to = (0, .030, .055, .080, .100, .125, .150, .172, .188, .34), (.775 - .010 * young, .768 - .002 * young, .767, .778, .803, .834, .824, .814, .872, .876)
        line = torch.tensor(np.interp(side.cpu().numpy(), at, to).astype("float32"), device=D) + hairline * ramp(.19, .15, side) + young * .020 * torch.exp(-((side - .088) / .036) ** 2)
        hairs = F.interpolate(noise(H, W // 12, 1.1 * H / 2048, 51), (H, W), mode="bilinear")[0, 0]      # single hairs, across the edge
        ragged = hairs * .0018 + noise(H, W, 28 * H / 2048, 52)[0, 0] * .0022 + noise(H, W, 70 * H / 2048, 56)[0, 0] * .0042
        thin = ramp(.070, .100, side) * ramp(.190, .165, side) * (1 - .6 * young)            # at the temples it thins out over a longer way
        mask = (ramp(.010 + .003 * thin, -.015 - .018 * thin, x - line - ragged) * ((x > .634) & (y > .174) & (y < .864)))[None, None]
    if bald:                                     # the crown and the forehead are bare: the ring lies low behind, and reaches forward over the ears
        s_ = side.cpu().numpy()
        edge_ = torch.tensor(np.interp(s_, (0, .078, .095, .120, .150, .20, .27, .34), (.90, .90, .780, .742, .722, .706, .698, .696)).astype("float32"), device=D) + noise(H, W, 30 * H / 2048, 57)[0, 0] * .004
        low_ = torch.tensor(np.interp(s_, (0, .088, .100, .118, .135, .150, .172, .188, .34), (.70, .775, .802, .832, .826, .818, .814, .872, .876)).astype("float32"), device=D)
        mask = (ramp(-.030, .040, x - edge_) * ramp(.006, -.010, x - low_ - noise(H, W, 30 * H / 2048, 58)[0, 0] * .003) * ((x > .634) & (y > .174) & (y < .864)))[None, None]
    if cut:                                      # clipped hair fades out over the last centimeters of the nape
        mask = mask * ramp(.866, .838, x + noise(H, W, 9 * H / 2048, 53)[0, 0] * .0035)[None, None]
    mask = blur(mask, 7 if cut else .8)
    # how far inside the hairline a place lies, 0 to 1: cropped hair thins out there, hair by hair. The cut of the skin picture over the crown is no hairline.
    import cv2
    on = mask[0, 0].cpu().numpy() > .35
    last = np.where(on.any(1), W - 1 - np.argmax(on[:, ::-1], 1), W)
    clear = ((np.arange(W)[None] <= last[:, None])).astype(np.uint8)
    far = torch.tensor(cv2.distanceTransform(clear, cv2.DIST_L2, 5), device=D) * 2048 / H
    inside = (far / ((66 + 30 * ramp(.06, .12, side) + 52 * ramp(.14, .18, side)) if cut and hairline is None else (26 + 12 * ramp(.06, .12, side) + 46 * ramp(.14, .18, side) * (1 if cut else .5))))[None, None].clamp(0, 1)
    if bald:                                     # toward the crown it thins out over four centimeters
        inside = (far / 30)[None, None].clamp(0, 1) * mask
    if cut:
        mask = mask * ramp(0, 1, inside)
    np.save(os.path.join(out, "hair_mask.npy"), mask[0, 0].cpu().numpy())
    import skin_places
    plain = skin_places.load()
    cover = np.zeros((H, W), np.uint8)            # where the skin picture is used: what lies beside it must not show at the cuts
    for f in plain[2]:
        cv2.fillPoly(cover, [np.round([[plain[1][u][0] * W, (1 - plain[1][u][1]) * H] for _, u in f]).astype(np.int32)], 1)
    _, near_ = cv2.distanceTransformWithLabels(1 - cover, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    order = np.zeros(near_.max() + 1, np.int64)
    order[near_[cover > 0]] = np.flatnonzero(cover)
    S = src["skin"] = S.reshape(1, 3, -1)[:, :, torch.tensor(order[near_].ravel(), device=D)].reshape(1, 3, H, W)
    cover = torch.tensor(cv2.distanceTransform(cover, cv2.DIST_L2, 5), device=D)[None, None] * 2048 / H
    col = torch.zeros(1, 3, N, N, device=D) + torch.tensor([.30, .17, .11], device=D)[None, :, None, None]
    height, rough = torch.zeros(1, 1, N, N, device=D), torch.full((1, 1, N, N), .55, device=D)
    occ = torch.ones(1, 1, N, N, device=D)
    warm = torch.tensor(warm, device=D)[None, :, None, None]
    grey = torch.tensor(hair, device=D)[None, :, None, None]
    parting, cut_ = part, cut
    for part, (pic, (l, t, r, b), turned, (px, py, w, h)) in (places or PLACES).items():
        P = src[pic]
        ph, pw = P.shape[2:]
        cut = lambda z: (lambda q: q.transpose(2, 3) if turned else q)(z[:, :, int(t * ph + .5):int(b * ph + .5), int(l * pw + .5):int(r * pw + .5)])
        big = lambda z: F.interpolate(cut(z), (h, w), mode="bicubic", align_corners=False)
        c = big(P).clamp(0, 1)
        if pic == "skin":
            c = c * warm
            g = (c * torch.tensor([.3, .6, .1], device=D)[None, :, None, None]).sum(1, keepdim=True)
            m = big(mask).clamp(0, 1) if part == "head" else torch.zeros_like(g)
            xyz = torch.tensor(skin_places.positions((l, t, r, b), (int((b - t) * 900), int((r - l) * 900)), *plain[:3]), device=D).permute(2, 0, 1)[None]
            xyz = F.interpolate(xyz.transpose(2, 3) if turned else xyz, (h, w), mode="bilinear")[0]
            near = lambda q, size: torch.exp(-(((xyz - torch.tensor(q, device=D, dtype=torch.float32)[:, None, None]) / torch.tensor(size, device=D, dtype=torch.float32).reshape(-1, 1, 1)) ** 2).sum(0))[None, None]
            both = lambda q, size: near(q, size) + near([-q[0], *q[1:]], size)
            if parting is not None and part == "head":               # a line of skin from the forehead to the crown
                line_ = ramp(.0018, .0006, (xyz[0] - parting - .0012 * noise(h, w, 160, 57)[0, 0]).abs()) * ramp(.775, .785, xyz[1]) * ramp(-.005, .030, xyz[2])
                m = m * (1 - .65 * line_[None, None])
            on_skin = lambda px, seed: noise_on(xyz, px / 9000, seed)           # px: as on the head, which has 9 pixels a millimeter
            inner = big(cover).clamp(0, 8) / 8          # no crease along a cut
            fine, folds = (blur(g, 1.5) - blur(g, 6)) * inner, (blur(g, 4) - blur(g, 34)) * inner
            # skin close up: pores, and the net of tiny lines between them
            d1, d2, who = cells(h, w, 7.5 if part != "neck" else 3.5, 3)          # the neck has fewer pixels a millimeter
            e1, e2, _ = cells(h, w, 17 if part != "neck" else 8, 5)
            pore = -torch.exp(-(d1 / .24) ** 2) * (.35 + .65 * who)
            if part == "head":                   # pores are wide on the nose and beside it, and hardly there at the temples
                oily = (near([0, .700, .150], .030) + both([.032, .690, .135], .024) + .6 * near([0, .775, .130], (.045, .028, .05)) + .5 * near([0, .625, .140], .022)).clamp(0, 1)
                pore = pore * (.70 + .75 * oily[0, 0])
            net = -torch.exp(-((d2 - d1) / .10) ** 2) * .30 - torch.exp(-((e2 - e1) / .07) ** 2) * .45
            pore, net = pore * pores, net * pores
            patch = (on_skin(260, 9) * .25 + 1).clamp(.5, 1.5)
            hgt = (pore * 1.5 + net)[None, None] * .62 * patch + folds.clamp(-.10, .10) * 26 + fine * 9
            curl = (noise(h, w, 4, 21) + .5 * noise(h, w, 9, 22)) * .6
            if hairline is not None:             # combed strands instead of cropped curls
                curl = F.interpolate(noise(h // 14, w, 2.2, 21), (h, w), mode="bilinear") * .6
            if part == "head":                   # m is the ground between the hairs; near the hairline there are only single ones
                field = (big(inside).clamp(0, 1) * ramp(.02, .30, m))
                crown = np.array([0, .845, .01])
                out_ = (lambda q: np.array([0, .76, -.07]) - q) if back else (lambda q: (q - crown) * [1, 1, 1.4] + [0, -.02, 0])
                grown, shade = brush(xyz, field[0, 0].cpu().numpy() ** 1.25, out_, .0026 if hairline is None else .0042 if cut_ else .0085, (2.3 if hairline is None else 1.7) if cut_ else 1.3, 71)
                m = m * ramp(.30, 1.0, field) * (.80 if cut_ else .92)
                if bald:                         # the library's old heads have stubble painted on the crown: this one is bare
                    bare = (ramp(.772, .792, xyz[1])[None, None] * (1 - field)).clamp(0, 1)
                    smooth_ = blur(c, 30)
                    c = c * (1 - bare * .88) + smooth_ * (1 + .035 * on_skin(60, 72) + .02 * on_skin(14, 73)) * bare * .88
                hgt = hgt + grown * .5 * (1 - m)
            hgt = hgt * (1 - .7 * m) + curl * 1.1 * m
            blot = on_skin(22, 11) * .012 + on_skin(90, 12) * .018
            c = c * (1 + blot + (pore * 1.6 + net)[None, None] * .07) * (1 + torch.tensor([.03, -.01, -.02], device=D)[None, :, None, None] * on_skin(140, 13))
            # blood near the surface: nose, cheeks, ears and knuckles are redder, the forehead yellower, the eye sockets darker. Strong on fair skin, faint on dark skin.
            fair = (g.mean() * 1.7).clamp(.35, 1)
            if part == "head":
                red = .50 * near([0, .693, .166], .017) + .34 * both([.014, .689, .152], .011) + .48 * both([.046, .697, .118], (.022, .019, .03)) + .35 * near([0, .618, .142], .018)
                ear = (ramp(.064, .074, xyz[0].abs()) * ramp(.672, .690, xyz[1]) * ramp(.775, .760, xyz[1]))[None, None]
                red = red + .60 * ear
                socket = both([.030, .716, .135], (.017, .0075, .03)) + .8 * both([.016, .731, .135], (.009, .010, .03)) + .6 * both([.032, .741, .140], (.017, .0060, .03))
                yellow = near([0, .782, .125], (.045, .024, .05))
            else:
                red, socket, yellow = torch.zeros_like(g), torch.zeros_like(g), torch.zeros_like(g)
                if part == "hands":
                    for name, q in plain[3].items():
                        if name.startswith("joint-l-finger") and name[-1] in "123" and "finger-1-1" not in name:
                            red = red + (.9 if name[-1] == "1" else .6) * both(list(q), .0105 if name[-1] == "1" else .0080)
                        elif name.startswith("joint-l-finger") and name[-1] == "4":
                            red = red + .5 * both(list(q), .010)
            if young and part == "head":         # the library's faces are red round the eyes, the nostrils and in the ears, as after crying: children lose half of that
                sore = (both([.032, .716, .135], (.026, .017, .04)) + both([.012, .690, .150], (.011, .009, .02)) + ear).clamp(0, 1) * young
                plain_ = ((xyz[1] > .742) & (xyz[1] < .768) & (xyz[2] > .11))[None, None].float()
                even = (c * plain_).sum((2, 3), keepdim=True) / (g * plain_).sum((2, 3), keepdim=True).clamp(min=1e-6)
                c = c * (1 - .6 * sore) + g * even * .6 * sore
                red = red * (1 - .5 * young)
            red = (red * (1 + .45 * noise(h, w, 34, 41) + .30 * noise(h, w, 80, 42))).clamp(0, 1.3) * fair
            tint = lambda *q: torch.tensor(q, device=D)[None, :, None, None]
            c = c * (1 + red * tint(.07, -.17, -.15)) * (1 + yellow * fair * tint(.015, .01, -.05)) * (1 - socket.clamp(0, 1) * tint(.10, .15, .10))
            vein = on_skin(46, 43) * .5 + on_skin(17, 44) * .5                  # skin is never one color, even where nothing else is
            c = c * (1 + vein * fair * tint(.008, -.026, -.022))
            if freckles and part == "head":
                f1, _, fw = cells(h, w, 15, 45)
                where = (near([0, .712, .15], (.055, .020, .05)) + .35 * near([0, .78, .12], (.05, .03, .05))).clamp(0, 1)
                spot = torch.exp(-(f1 / (.14 + .20 * ((fw * 7.7) % 1))) ** 2)[None, None] * (fw[None, None] < .50 * where).float()
                c = c * (1 - freckles * blur(spot, 1.2) * tint(.16, .30, .38))
            if beard and part != "hands":
                b_ = torch.tensor(skin_places.beard(xyz.permute(1, 2, 0).cpu().numpy(), beard_kind).astype("float32"), device=D)
                b_ = b_ * (1 + .22 * on_skin(150, 62)[0, 0]).clamp(.5, 1.4)
                down = lambda q: np.stack([np.sign(q[:, 0]) * .22, -np.ones(len(q)), np.where(q[:, 1] < .615, .5, 0)], 1)
                stub, tint_ = brush(xyz, b_.cpu().numpy(), down, beard_long, 1.15, 61, bend=.34)
                c = c * (1 - b_ * .13 * beard)             # the roots under the skin
                c = c * (1 - stub * .80 * beard) + grey * tint_ * .75 * stub * .80 * beard
                hgt = hgt + stub * .35 * beard
            if lips < 1 and part == "head":
                lip = ramp(1.45, .95, torch.sqrt((xyz[0] / .0265) ** 2 + ((xyz[1] - .6675) / .0118) ** 2))[None, None]
                rim = ((xyz[0].abs() < .05) & (xyz[1] > .645) & (xyz[1] < .692))[None, None].float() * (1 - lip).clamp(0, 1).round()
                own = (c * rim).sum((2, 3), keepdim=True) / rim.sum().clamp(min=1)
                mine = (c * lip).sum((2, 3), keepdim=True) / lip.sum().clamp(min=1)
                c = c * (1 - lip * (1 - lips) * (1 - own / mine))
            hairy = grey * ((.55 + .30 * curl.clamp(-1, 1.2)) if hairline is not None else (.74 + .14 * curl.clamp(-1, 1.2)))
            if part == "head":
                c = c * (1 - grown * .85) + grey * (.55 + .35 * shade) * grown * .85
            c = c * (1 - m) + ((c * .25 + hairy * (.50 + .40 * m * m)) if hairline is None else (c * .12 + hairy * (.62 + .34 * float(grey.mean()) ** .7))) * m
            ro = .50 + .05 * on_skin(120, 15) + (pore + net)[None, None] * -.05 + .30 * m
            if part == "head":                   # short hair doesn't shine like the skin it stands on
                ro = ro + .26 * field * (1 - m)
            if part == "head":                   # nose, forehead and lips shine a little more than cheeks
                V, U = torch.meshgrid(torch.arange(h, device=D) / h, torch.arange(w, device=D) / w, indexing="ij")
                zone = torch.exp(-(((U - .50) / .085) ** 2 + ((V - .62) / .30) ** 2))[None, None]
                ro = ro + (.04 - .05 * zone - .075 * oily - .03 * both([.034, .700, .140], .018)) * (1 - m) - (pore * .10)[None, None] * (1 - m)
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
    save(col, os.path.join(out, "color.jpg"), most=1.25)
    save(normal_of(height, .50) * .5 + .5, os.path.join(out, "normal.jpg"), quality=76, most=1.35)
    rough = torch.where(rough > .3, rough + .06, rough)          # skin is not wet
    save(F.interpolate(torch.cat([occ, rough.clamp(.05, 1), torch.zeros_like(rough)], 1), (2048, 2048), mode="area"), os.path.join(out, "orm.jpg"))
    if places:
        return
    # ---- short curly hair as eight layers: each one holds the curls that reach that high
    n, tall = 2048, 4096
    l, t, r, b = SCALP
    strip = tall // LAYERS
    m = F.interpolate(mask[:, :, int(t * H):int(b * H), int(l * W):int(r * W)].transpose(2, 3), (strip, n), mode="bilinear")
    a = torch.zeros(1, 4, tall, n, device=D)
    d1, d2, who = [F.interpolate(x[None, None], (strip, n), mode="bilinear" if i < 2 else "nearest")[0, 0] for i, x in enumerate(cells(strip, n // 2, 1.75, 31) if hairline is None else cells(strip // 3, n, 1.8, 31))]   # curls, or straight stubble that lies downward
    deep_ = F.interpolate(inside[:, :, int(t * H):int(b * H), int(l * W):int(r * W)].transpose(2, 3), (strip, n), mode="bilinear")
    deep_ = (deep_ + noise(strip, n, 9, 36) * .05 + noise(strip, n, 30, 37) * .06).clamp(0, 1)
    stands = ((who * 7.31) % 1)[None, None] < ((deep_ - .36) / .64).clamp(0, 1) ** 1.3 * 1.15                                       # fewer and fewer curls toward the hairline
    m = (m > .02).float() * stands * (.25 + .75 * ramp(0, .8, deep_))                           # and shorter ones
    swirl = noise(strip, n, 3, 33) * .16
    top = (1.02 - d1 * .85)[None, None] + swirl + (who[None, None] - .5) * .28 + noise(strip, n, 26, 34) * .05
    for k in range(LAYERS):
        f = (k + .6) / LAYERS
        al = ramp(-.06, .06, top * ramp(.05, .85, m) - f * .80)
        shade = ((.72 + .28 * f) if hairline is not None else (.86 + .14 * f)) * (1 + .05 * noise(strip, n, 70, 35).clamp(-1, 1) + (.13 if hairline is None else .20) * (who[None, None] - .55))   # salt and pepper, curl by curl
        shade = (shade * 12).round() / 12
        y0 = k * strip
        a[:, :3, y0:y0 + strip], a[:, 3:, y0:y0 + strip] = torch.where(al > .5, (grey * 1.12 * shade).clamp(0, 1), (grey * .95).clamp(0, 1).expand(1, 3, strip, n)), (al > .5).float()
    save(a, os.path.join(out, "hair.png"), "RGBA")


def strands(out, hair):
    """Long hair for hair.py: eight strips side by side, root at the top, from full to a few loose hairs. Color with alpha, and relief."""
    h, w = 2048, 256
    v, u = torch.meshgrid(torch.linspace(0, 1, h, device=D), torch.arange(w, device=D).float(), indexing="ij")
    g = torch.Generator(device=D).manual_seed(8)
    R = lambda a, b: a + (b - a) * float(torch.rand(1, device=D, generator=g))
    hair = torch.tensor(hair, device=D)[:, None, None]
    strips, reliefs = [], []
    tone = (1, .96, 1.04, .98, 1.05, .95, 1.03, 1)                # strips differ a little, as locks do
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
            shade = torch.where(on, R(.84, 1.17) * (.62 + .38 * (v / .12).clamp(0, 1)) * (.85 + .15 * z), shade)
            depth = torch.maximum(depth, z)
        al = (depth > -.5).float()
        c = torch.cat([(hair * shade * tone[k]).clamp(0, 1), al[None]])
        c[3, :, :2] = c[3, :, -2:] = 0
        strips.append(c)
        reliefs.append(torch.where(depth > -.5, depth, torch.zeros_like(depth)))
    save(torch.cat(strips, 2)[None], os.path.join(out, "strands.png"), "RGBA")
    save(normal_of(blur(torch.cat(reliefs, 1)[None, None], .7), .5) * .5 + .5, os.path.join(out, "strands_normal.jpg"))


if __name__ == "__main__":
    import json
    w = json.load(open(sys.argv[1], encoding="utf8"))
    st = w.get("style") or {}
    make(w["skin"], sys.argv[2], w["hair"], w["eyes"], w["warm"], w["brows"], w["brow_color"], w["lashes"], st.get("hairline", 0) if st else None, not st or st["kind"] in ("short", "bald", "parted"),
         st["part"] * .055 if "part" in st and st["kind"] not in ("short", "parted") else None, w.get("freckles", 0), w.get("pores", 1), st.get("young", 0), w.get("lash_color", (.03, .025, .02)), w.get("lips", 1), (w.get("beard") or {}).get("roots", .8 if w.get("beard") else 0),
         (w.get("beard") or {}).get("kind", "full"), st.get("kind") == "bald", st.get("kind") == "bun" or st.get("back", 0) > .5, min(.004, (w.get("beard") or {}).get("length", .002)), places=ARMS if "arms" in sys.argv[3:] else None)
    if w.get("style") and "arms" not in sys.argv[3:]:
        strands(sys.argv[2], w["hair"])
