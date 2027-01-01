"""python medical_pictures.py : draws the medical bay's glass on one sheet, medical_pictures.jpg (4096 by 1792 px).

Ordinary Python with Pillow; build_medical_bay.py runs it when the sheet is missing or older than what it is made of. The glass shows PICS, each
an id of ui/instruments. LABELS are the small lit labels on drawers, boxes and bottles, in the ship's script. DAYLIGHT is the view in the
big light panels, 2.5 wide and 1 high.
"""
import os

import numpy as np

import console_pictures as cp
from console_pictures import BACK, GOLD, ICE, SKY, W

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = (4096, 1792)
PICS = dict(ward=(0, 0, 2048, 975), heart=(2048, 0, 1024, 488), body=(3072, 0, 1024, 488), find=(2048, 488, 1024, 488), watches=(3072, 488, 1024, 488),
            keys_bed=(3072, 976, 512, 427), keys_medical=(3584, 976, 512, 427), door=(2048, 1466, 224, 320), sliders=(2272, 1466, 168, 320), room=(2440, 1466, 400, 320))
SHAPE = {k: w / h for k, (_, _, w, h) in PICS.items()}
DAYLIGHT, LABELS = (0, 976, 2048, 816), (2048, 976, 1024, 488)
RECTS = {**PICS, "labels": LABELS}               # x, y, width, height in px
DRAWN = [os.path.join(HERE, "..", "ui", "instruments", k + ".png") for k in PICS]


class Labels(cp.Sheet):
    WORDS = ("to of on in at no up by", "air day low rib arm leg eye one two", "calm rest dose food skin bone care pain last next", "blood heart pulse sleep water brain lungs fever clear",
             "breath normal stable saline muscle health steady", "patient warning healing samples comfort routine")
    UNITS = ("ml", "mg", "kg", "hz", "pa")

    def __init__(self, w, h):
        cp.np_, self.rng = np, np.random.default_rng(21)
        self.w, self.s = W, 1300
        self.im = Image.new("RGB", (round(self.w * self.s), self.s), BACK)
        self.d = ImageDraw.Draw(self.im)
        for i in range(4):
            for j in range(8):
                x, y, c = i * W / 4, j / 8, (SKY, GOLD, ICE, SKY)[(i + j * 3) % 4]
                self.d.rectangle(self.q((x, y))[0] + self.q((x + W / 4, y + 1 / 8))[0], fill=(10, 24, 48))
                self.rect(x + .012, y + .016, .070, .093, tuple(int(v * .45) for v in c), c, .012, .003)
                self.write(x + .030, y + .040, 1, .050, ICE)
                self.words(x + .105, y + .024, .37, c=ICE, h=.034)
                self.words(x + .105, y + .078, .30, h=.022)
        self.im = self.im.resize((w, h), Image.LANCZOS)


def daylight(w, h):
    """Morning over a bay at home, soft, as if seen through fine cloth: what the big light panel shows."""
    r = np.random.default_rng(6)
    x, y = np.meshgrid(np.linspace(0, w / h, w), np.linspace(0, 1, h))

    def noise(nx, ny, octaves=6):
        v = sum(np.asarray(Image.fromarray(r.normal(size=(ny * 2 ** k + 2, nx * 2 ** k + 2)).astype(np.float32)).resize((w, h), Image.BICUBIC)) * .55 ** k for k in range(octaves))
        return v / v.std()

    mix = lambda a, b, t: a * (1 - t[..., None]) + np.array(b) * t[..., None]     # noqa: E731
    t = np.clip(y / .62, 0, 1)
    c = np.array((96, 152, 214)) * (1 - t[..., None]) + np.array((222, 232, 236)) * t[..., None]
    glow = np.exp(-((x - 1.78) / .60) ** 2 - ((y - .56) / .26) ** 2)
    c = mix(c, (255, 238, 208), glow * .85)
    cloud = np.clip((noise(5, 6) + .35 * noise(3, 9, 3) - .15) / 1.5, 0, 1) ** 1.2 * np.clip(1.15 - 1.4 * np.abs(y - .28) / .5, 0, 1)
    c = mix(c, (250, 248, 244), cloud * .80)
    line = np.linspace(0, w / h, w)
    for base, high, tone, seed, haze in ((.610, .085, (150, 182, 208), 1, .5), (.635, .075, (112, 152, 176), 2, .3), (.665, .060, (74, 122, 128), 3, .15)):
        q = np.random.default_rng(seed)
        ridge = base - high * np.clip(.35 + sum(q.uniform(.3, 1) / (k + 1) ** 1.25 * np.sin(line * (1.6 + 2.1 * k) + q.uniform(0, 6)) for k in range(18)) * .55, 0, 1.4) * (1 - np.exp(-((line - 1.70 - .1 * seed) / .40) ** 2) * .92)
        edge = np.clip((y - ridge[None]) * h / 2.5, 0, 1) * (y < .672)
        c = mix(c, tone, edge * (1 - haze * np.clip((y - base) / .05, 0, 1)))
    sea = np.clip((y - .668) * h / 2, 0, 1)
    depth = np.clip((y - .668) / .332, 0, 1)
    water = np.array((168, 198, 212)) * (1 - depth[..., None]) + np.array((58, 116, 146)) * depth[..., None]
    c = c * (1 - sea[..., None]) + water * sea[..., None]
    ripple = np.asarray(Image.fromarray(r.normal(size=(h, w // 14)).astype(np.float32)).resize((w, h), Image.BICUBIC))
    path = np.exp(-((x - 1.78) / (.10 + .34 * depth)) ** 2)
    c = mix(c, (255, 244, 220), sea * np.clip(path * (.55 + .5 * ripple), 0, 1) * .85)
    c = c + (sea * ripple * (3 + 7 * depth))[..., None]
    near = 1.03 - .20 * np.exp(-((line - .10) / .55) ** 2) - .13 * np.exp(-((line - 2.6) / .38) ** 2)
    rough = np.random.default_rng(9)
    near = near + sum(.012 / (k + 1) ** .8 * np.sin(line * (9 + 13 * k) + rough.uniform(0, 6)) for k in range(14))
    shore = np.clip((y - near[None]) * h / 3, 0, 1)
    c = mix(c, (52, 92, 62), shore)
    c = c + (shore * noise(40, 20, 4) * 9)[..., None]
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6))


if __name__ == "__main__":                       # Blender reads the places from here, and has no Pillow
    from PIL import Image, ImageDraw, ImageFilter
    sheet = Image.new("RGB", SHEET, BACK)
    for (x, y, w, h), path in zip(PICS.values(), DRAWN):
        sheet.paste(Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
    sheet.paste(Labels(*LABELS[2:]).im, LABELS[:2])
    sheet.paste(daylight(*DAYLIGHT[2:]), DAYLIGHT[:2])
    sheet.save(os.path.join(HERE, "medical_pictures.jpg"), quality=80, subsampling=0)
