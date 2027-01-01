"""Makes the paint of the Long Winter's hull, beside this script:  python hull_pictures.py

frost_color.jpg                         4.8 m of old white paint. U runs along the hull: rime in drifts, streaks that the flow of ice has drawn aft, long scratches, chips down to the metal.
drawings.jpg                            four drawings by the ship's children, which hang in the windows.
frost_fine_normal, frost_fine_orm.jpg   1.2 m, repeated: plates forged by hand, so the surface still shows the hammer; grooves of ice and bright metal in them.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
N = 2048


def noise(wu, wv, seed, n=N):
    """Seamless noise, average 0, spread 1, with about wu waves across and wv waves down."""
    k = np.fft.fftfreq(n) * n
    V, U = np.meshgrid(k, k, indexing="ij")
    f = np.hypot(U / wu, V / wv)
    q = np.fft.ifft2(np.exp(-f ** 2) * (f > 0) * np.exp(1j * np.random.default_rng(seed).uniform(0, math.tau, (n, n)))).real
    return q / q.std()


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lines(n, rnd, count, length, spread, width, wander=.05):
    """Scratches along U in bundles, seamless. length and spread in parts of the tile."""
    im = Image.new("L", (n * 2, n * 2), 0)
    d, S = ImageDraw.Draw(im), n * 2
    for _ in range(count):
        x, y, a = rnd.uniform(0, S), rnd.uniform(0, S), rnd.normal(0, wander)
        full = rnd.exponential(length) * S
        for _ in range(rnd.integers(1, 7)):
            u, v, l = x + rnd.normal(0, .02) * S, y + rnd.normal(0, spread) * S, full * rnd.uniform(.3, 1)
            w, tone = int(rnd.integers(1, width + 1)), int(rnd.uniform(60, 255))
            for p in (-S, 0, S):
                for q in (-S, 0, S):
                    d.line([(u + p, v + q), (u + p + l * math.cos(a), v + q + l * math.sin(a))], fill=tone, width=w)
    return np.asarray(im.resize((n, n), Image.BOX)).astype(float) / 255


def chips(n, rnd, count, size):
    im = Image.new("L", (n * 2, n * 2), 0)
    d, S = ImageDraw.Draw(im), n * 2
    for _ in range(count):
        x, y, r = rnd.uniform(0, S), rnd.uniform(0, S), (rnd.exponential(.5) + .3) * size * S
        pts = [(r * rnd.uniform(.5, 1.2) * math.cos(t) * 1.8, r * rnd.uniform(.5, 1.2) * math.sin(t)) for t in np.linspace(0, math.tau, 9)[:-1]]
        for p in (-S, 0, S):
            for q in (-S, 0, S):
                d.polygon([(x + p + a, y + q + b) for a, b in pts], fill=255)
    return np.asarray(im.resize((n, n), Image.BOX)).astype(float) / 255


def color():
    r = np.random.default_rng(3)
    streak = .6 * noise(3, 60, 1) + .4 * noise(8, 180, 2)
    drift = step(-.2, 1.5, noise(5, 7, 3) + .35 * noise(30, 42, 4) + .3 * streak)
    grime = step(.5, 2.4, noise(4, 9, 5) + .5 * streak)
    scratch, chip = lines(N, r, 120, .10, .006, 3), chips(N, r, 90, .0011)
    tone = .885 + .018 * streak + .012 * noise(70, 70, 6)
    rgb = np.repeat(tone[..., None], 3, 2)
    for how, c in ((.75 * drift, (.985, .992, 1)), (.42 * grime, (.62, .60, .585)), (.55 * scratch, (.60, .61, .63)), (.85 * chip, (.42, .42, .43))):
        rgb = rgb * (1 - how[..., None]) + np.array(c) * how[..., None]
    Image.fromarray(np.uint8(np.clip(rgb, 0, 1) * 255)).save(f"{HERE}/frost_color.jpg", quality=91)


def fine(size=1.2):
    r = np.random.default_rng(5)
    mm = 1000 * size / N
    scratch, deep, chip = lines(N, r, 90, .12, .004, 3), lines(N, r, 9, .25, .004, 7, .03), chips(N, r, 60, .0010)
    k = size * 1000
    hammer = .48 * noise(k / 95, k / 95, 7) + .08 * noise(k / 30, k / 30, 8)                  # in mm: dimples as wide as a hammer's face
    h = hammer + .006 * noise(k / 5, k / 5, 9) - .045 * scratch - .28 * np.asarray(Image.fromarray(np.uint8(deep * 255)).filter(ImageFilter.GaussianBlur(1.2))) / 255 - .12 * chip
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 / mm, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 / mm
    v = np.stack([-gx * 1.7, gy * 1.7, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    Image.fromarray(np.uint8(np.clip((v * .5 + .5) * 255 + r.uniform(0, 1, v.shape), 0, 255))).save(f"{HERE}/frost_fine_normal.jpg", quality=92, subsampling=0)
    bare = np.clip(.8 * deep + chip + .25 * scratch, 0, 1)
    rough = .60 + .04 * noise(20, 20, 10) + .03 * noise(90, 90, 11) - .20 * bare + .08 * scratch
    Image.fromarray(np.uint8(np.clip(np.stack([np.ones_like(h), rough, .85 * bare], -1), 0, 1) * 255)).save(f"{HERE}/frost_fine_orm.jpg", quality=90, subsampling=0)


def crayon(d, pts, color, width, rnd):
    """A line by a hand of six years: it wanders, and presses harder at some places."""
    for a, b in zip(pts, pts[1:]):
        n = max(2, int(math.dist(a, b) / 6))
        for i in range(n):
            t = i / n
            x, y = a[0] + (b[0] - a[0]) * t + rnd.normal(0, 1.6), a[1] + (b[1] - a[1]) * t + rnd.normal(0, 1.6)
            r = width * rnd.uniform(.5, 1)
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(c * rnd.uniform(.9, 1.08)) if c < 230 else c for c in color))


def drawings():
    """The ship as a row of houses, the lamp, a family of four, a dog in a helmet."""
    r, S = np.random.default_rng(8), 512
    sheet = Image.new("RGB", (S * 2, S * 2), (236, 230, 214))
    red, blue, black, yellow, green, pink = (196, 58, 44), (58, 92, 160), (52, 48, 50), (232, 172, 40), (70, 128, 70), (228, 120, 130)
    ring = lambda x, y, e, a=0, b=math.tau: [(x + e * math.cos(t), y + e * math.sin(t)) for t in np.linspace(a, b, 18)]    # noqa: E731
    for k in range(4):
        im = Image.new("RGB", (S, S), [(238, 232, 216), (232, 228, 220), (240, 232, 208), (228, 230, 226)][k])
        d = ImageDraw.Draw(im)
        C = lambda pts, c, w=5: crayon(d, pts, c, w, r)                          # noqa: E731,B023
        if k == 0:                                                              # the ship: houses in a row, each with its window lit
            for i in range(4):
                x, y = 70 + i * 100, 250 - (i % 2) * 60
                C([(x, y), (x, y + 110), (x + 84, y + 110), (x + 84, y), (x + 42, y - 46), (x, y)], black if i % 2 else red)
                for q in range(4):
                    C([(x + 22, y + 34 + q * 9), (x + 60, y + 34 + q * 9)], yellow, 6)
            C([(40, 380), (470, 372)], blue, 7)
            for _ in range(14):
                x, y = r.uniform(20, 490), r.uniform(20, 150)
                C([(x - 7, y), (x + 7, y)], yellow, 3)
        elif k == 1:                                                            # the lamp that burns for somebody
            C([(206, 400), (306, 400), (290, 340), (222, 340), (206, 400)], black)
            C(ring(256, 250, 84), black)
            for q in range(7):
                C([(215, 210 + q * 13), (297, 212 + q * 13)], yellow, 9)
            for t in np.linspace(0, math.tau, 12)[:-1]:
                C([(256 + 110 * math.cos(t), 250 + 110 * math.sin(t)), (256 + 165 * math.cos(t), 250 + 165 * math.sin(t))], yellow, 6)
        elif k == 2:
            for x, h, c in ((110, 210, blue), (210, 230, red), (310, 130, green), (390, 105, pink)):
                y = 430
                C(ring(x, y - h, 24 if h > 150 else 30), black, 4)
                C([(x, y - h + 26), (x, y - 70)], c, 11)
                C([(x, y - 70), (x - 20, y)], black), C([(x, y - 70), (x + 20, y)], black)
                C([(x - 44, y - h * .55), (x, y - h * .68), (x + 44, y - h * .55)], c, 6)
        else:
            C([(130, 330), (350, 330), (350, 250), (150, 250), (130, 330)], black, 6)
            for x in (150, 190, 300, 340):
                C([(x, 330), (x, 400)], black, 6)
            C(ring(375, 205, 62), blue, 6), C(ring(375, 212, 38), black, 5)
            C([(130, 300), (84, 240)], black, 6), C([(60, 420), (460, 420)], green, 8)
        sheet.paste(im, ((k % 2) * S, (k // 2) * S))
    sheet.save(f"{HERE}/drawings.jpg", quality=90)


if __name__ == "__main__":
    color()
    fine()
    drawings()
