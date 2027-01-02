"""Paints the floor of a whole room as people have worn it: along the paths it is rubbed smooth and its color has changed, and where nobody walks it is as it was laid. Ordinary Python.

    draw(file, side, origin, zones, paths, spots, seed)      writes <file> with the color and <file>_orm.jpg with the gloss (occlusion, roughness and metal in red, green and blue)

The pictures are squares of `side` meters with their lower left corner at `origin`, in the room's X and Y. Colors are linear, as in a material.
zones: dicts with outline, color, worn (its color on a path), rough, worn_rough, and where it has them tiles (width, height in m), which are laid from the outline's lower left corner.
paths: (points, width in m, how worn from 0 to 1). spots: (x, y, radius, how worn).
"""
import math


def draw(file, side, origin, zones, paths, spots, seed=1, pixels=4096, wander=.6):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    r, k = np.random.default_rng(seed), pixels / side
    at = lambda p: ((p[0] - origin[0]) * k, pixels - (p[1] - origin[1]) * k)        # noqa: E731

    def noise(size):
        n = max(2, min(pixels, round(side / size)))
        return np.asarray(Image.fromarray(r.random((n, n)).astype(np.float32)).resize((pixels, pixels), Image.BICUBIC))

    def blurred(paint, blur):                    # worked out at a quarter of the size: a path has no fine detail
        im = Image.new("L", (pixels, pixels))
        paint(ImageDraw.Draw(im))
        im = im.resize((pixels // 4, pixels // 4), Image.BOX).filter(ImageFilter.GaussianBlur(blur * k / 4))
        return np.asarray(im.resize((pixels, pixels), Image.BICUBIC)).astype(np.float32) / 255
    wear = np.zeros((pixels, pixels), np.float32)
    for points, width, much in paths:
        line = lambda d, w=width: (d.line([at(p) for p in points], 255, round(w * k), joint="curve"), [d.ellipse([at(p)[0] - w * k / 2, at(p)[1] - w * k / 2, at(p)[0] + w * k / 2, at(p)[1] + w * k / 2], fill=255) for p in points])       # noqa: E731
        wear = np.maximum(wear, blurred(line, width * .27) * much)
    for x, y, radius, much in spots:
        wear = np.maximum(wear, blurred(lambda d: d.ellipse([at((x, y))[0] - radius * k, at((x, y))[1] - radius * k, at((x, y))[0] + radius * k, at((x, y))[1] + radius * k], fill=255), radius * .40) * much)
    i, j = np.indices((pixels, pixels))          # nobody walks a straight line
    wear = wear[np.clip(i + ((noise(3) - .5) * wander * k).astype(int), 0, pixels - 1), np.clip(j + ((noise(3) - .5) * wander * k).astype(int), 0, pixels - 1)]
    fine = noise(.012)
    wear = np.clip(wear * (.93 + .14 * fine), 0, 1)
    X, Yy = np.arange(pixels)[None] / k + origin[0], (pixels - np.arange(pixels))[:, None] / k + origin[1]
    out, rough = np.full((pixels, pixels, 3), .05, np.float32), np.full((pixels, pixels), .8, np.float32)
    for z in zones:
        mask = Image.new("L", (pixels, pixels))
        ImageDraw.Draw(mask).polygon([at(p) for p in z["outline"]], fill=255)
        on = np.asarray(mask) > 0
        tone, gloss, w = .985 + .03 * fine, np.zeros((pixels, pixels), np.float32), wear
        if "tiles" in z:
            tw, th = z["tiles"]
            u, v = (X - min(p[0] for p in z["outline"])) / tw, (Yy - min(p[1] for p in z["outline"])) / th
            cell = (np.floor(u).astype(int) * 7 + np.floor(v).astype(int) * 131) % 997
            each = r.random(997).astype(np.float32)[cell]
            edge = np.minimum(np.minimum(u % 1, 1 - u % 1) * tw, np.minimum(v % 1, 1 - v % 1) * th)          # meters from the nearest joint
            w = np.clip(wear * (.86 + .28 * each), 0, 1)                 # one tile is a little harder than the next
            tone = tone * (.965 + .07 * each)
            rub = np.clip(1 - np.abs(edge - .009) / .008, 0, 1) * wear   # its edges are rubbed first
            tone = tone * (1 + .16 * rub)
            gloss = gloss - .10 * rub
            joint = np.clip(1.5 - edge / (.0032 + .3 / k), 0, 1)
            tone = tone * (1 - joint * (.42 + .22 * wear) * z.get("joint", 1))               # and what the joints hold stays there
            gloss = gloss + .2 * joint
        if z.get("grain"):                       # wood: fine streaks along X
            streaks = np.asarray(Image.fromarray(r.random((pixels // 3, 24)).astype(np.float32)).resize((pixels, pixels), Image.BICUBIC))
            tone = tone * (1 + z["grain"] * (streaks - .5))
        c = np.array(z["color"])[None, None] * (1 - w[..., None]) + np.array(z["worn"])[None, None] * w[..., None]
        out[on] = (c * tone[..., None])[on]
        rough[on] = (z["rough"] * (1 - w) + z["worn_rough"] * w + gloss + .03 * (fine - .5))[on]
    lines, heels = Image.new("L", (pixels, pixels)), Image.new("L", (pixels, pixels))
    d, e = ImageDraw.Draw(lines), ImageDraw.Draw(heels)
    for n in range(26000):                       # hairlines in the polish, and a few marks of heels and wheels
        x, y = r.integers(0, pixels, 2)
        if r.random() < wear[y, x] ** 2:
            a, long_ = r.uniform(0, math.tau), r.exponential(.10) * k
            p = [(x, y), (x + long_ * math.cos(a), y + long_ * math.sin(a))]
            d.line(p, int(r.uniform(60, 200)), 1)
            if n % 60 == 0:
                e.line([(x, y), (x + .09 * k * math.cos(a), y + .09 * k * math.sin(a))], int(r.uniform(50, 110)), 1)
    lines, heels = (np.asarray(q).astype(np.float32) / 255 for q in (lines, heels))
    rough += .14 * lines
    out *= (1 + .06 * lines - .30 * heels)[..., None]
    out = np.where(out <= .0031308, out * 12.92, 1.055 * np.clip(out, .0031308, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)).save(file, quality=90)
    orm = np.zeros((pixels, pixels, 3), np.uint8)
    orm[..., 0], orm[..., 1] = 255, np.clip(rough, .05, 1) * 255 + .5
    Image.fromarray(orm).resize((pixels // 2, pixels // 2), Image.LANCZOS).save(file.replace(".jpg", "_orm.jpg"), quality=90)
