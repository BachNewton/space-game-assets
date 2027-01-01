"""Paints the floor of a whole room as people have worn it: paths between its doors, places where many stand, scuffs, and dirt where nobody cleans. Ordinary Python.

    draw(file, side, origin, zones, paths, spots, seed)

The picture is a square of `side` meters with its lower left corner at `origin`, in the room's X and Y. Colors are linear, as in a material.
zones: (outline, color, worn color), or (outline, color, worn color, "boards") for boards along Y. paths: (points, width in m, how worn from 0 to 1). spots: (x, y, radius, how worn).
"""
import math


def draw(file, side, origin, zones, paths, spots, seed=1, pixels=2048):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    r, k = np.random.default_rng(seed), pixels / side
    at = lambda p: ((p[0] - origin[0]) * k, pixels - (p[1] - origin[1]) * k)        # noqa: E731

    def noise(size):
        n = max(2, round(side / size))
        return np.asarray(Image.fromarray(r.random((n, n)).astype(np.float32)).resize((pixels, pixels), Image.BICUBIC))

    def blurred(paint, blur):
        im = Image.new("L", (pixels, pixels))
        paint(ImageDraw.Draw(im))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(blur * k))).astype(np.float32) / 255
    wear = np.zeros((pixels, pixels), np.float32)
    for points, width, much in paths:
        line = lambda d, w=width: (d.line([at(p) for p in points], 255, round(w * k), joint="curve"), [d.ellipse([at(p)[0] - w * k / 2, at(p)[1] - w * k / 2, at(p)[0] + w * k / 2, at(p)[1] + w * k / 2], fill=255) for p in points])       # noqa: E731
        wear = np.maximum(wear, blurred(line, width * .32) * much)
    for x, y, radius, much in spots:
        wear = np.maximum(wear, blurred(lambda d: d.ellipse([at((x, y))[0] - radius * k, at((x, y))[1] - radius * k, at((x, y))[0] + radius * k, at((x, y))[1] + radius * k], fill=255), radius * .45) * much)
    i, j = np.indices((pixels, pixels))          # nobody walks a straight line
    wear = wear[np.clip(i + ((noise(2.2) - .5) * .9 * k).astype(int), 0, pixels - 1), np.clip(j + ((noise(2.2) - .5) * .9 * k).astype(int), 0, pixels - 1)]
    wear = np.clip(wear * (.72 + .36 * noise(.5) + .24 * noise(.09)), 0, 1)
    out = np.full((pixels, pixels, 3), .05, np.float32)
    for outline, color, worn, *how in zones:
        mask = Image.new("L", (pixels, pixels))
        ImageDraw.Draw(mask).polygon([at(p) for p in outline], fill=255)
        on = np.asarray(mask) > 0
        tone = np.ones((pixels, pixels), np.float32)
        if how:
            X = np.arange(pixels) / k
            Yy = (pixels - np.arange(pixels)) / k
            col = (X / .16).astype(int)
            row = ((Yy[:, None] + (col * 7 % 5)[None] * .48) / 2.4).astype(int)
            tone = .84 + .32 * r.random((200, 20))[col[None] % 200, row % 20].astype(np.float32)
            edge = (X % .16 < 1 / k) | ((Yy[:, None] + (col * 7 % 5)[None] * .48) % 2.4 < 1 / k)
            tone = np.where(edge, tone * .62, tone)
        tone = tone * (.90 + .14 * noise(1.7) + .06 * noise(.05))
        c = np.array(color)[None, None] * (1 - wear[..., None]) + np.array(worn)[None, None] * wear[..., None]
        out[on] = (c * tone[..., None])[on]
    scuffs = Image.new("L", (pixels, pixels))
    d = ImageDraw.Draw(scuffs)
    for _ in range(900):                         # heels, trolleys and chairs, where people are
        x, y = r.integers(0, pixels, 2)
        if r.random() < wear[y, x] * 1.4:
            a, n = r.uniform(0, math.tau), r.uniform(.03, .22) * k
            d.line([(x, y), (x + n * math.cos(a), y + n * math.sin(a))], int(r.uniform(50, 130)), 1)
    out *= 1 - .45 * (np.asarray(scuffs).astype(np.float32) / 255)[..., None]
    out = np.where(out <= .0031308, out * 12.92, 1.055 * np.clip(out, .0031308, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)).save(file, quality=92)
