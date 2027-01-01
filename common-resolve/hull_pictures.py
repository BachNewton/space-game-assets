"""Makes the pictures that the Common Resolve's hull uses, beside this script:  python hull_pictures.py

hull_color.jpg                          the tone of 4 by 4 cells of CELL meters: each painted on its own day, soot along the joints, old scratches.
                                        The build script fits whole cells to every plate, so that joints and fasteners end at its edges.
hull_fine_normal, hull_fine_orm.jpg     one cell, repeated: 0.6 mm in a pixel, for eyes half a meter away. Joints, flush fasteners, the coat of paint, scuffs, tiny pits.
coat_fine_normal, coat_fine_orm.jpg     0.6 m of the same paint without joints, for everything that isn't a plate.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
N, CELL = 2048, 1.2
px = N / (4 * CELL)                              # pixels in a meter
rng = np.random.default_rng(7)


def noise(scale, seed):
    """Seamless noise, average 0, spread 1. scale: how many waves across the tile."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing="ij"))
    n = np.fft.ifft2(np.exp(-(f / scale) ** 2) * (f > 0) * np.exp(1j * np.random.default_rng(seed).uniform(0, math.tau, (N, N)))).real
    return n / n.std()


def hull_color():
    c, dirt = N // 4, Image.new("L", (N * 2, N * 2), 0)
    d, m = ImageDraw.Draw(dirt), 2 * px
    for i in range(5):                           # soot along the joints, and round the fasteners beside them
        for a in ([(i * c * 2, 0), (i * c * 2, 8 * c)], [(0, i * c * 2), (8 * c, i * c * 2)]):
            d.line(a, fill=150, width=round(.018 * m))
    for i in range(4):
        for j in range(4):
            for x, y in fasteners():
                q, r = ((i * CELL + x) * m, (j * CELL + y) * m), .0165 * m
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=70)
    scratch = Image.new("L", (N, N), 0)
    s = ImageDraw.Draw(scratch)
    for _ in range(170):
        x, y = rng.uniform(0, N, 2)
        a, l = rng.normal(0, .5), rng.exponential(.10) * px * 2
        s.line([(x, y), (x + l * math.cos(a), y + l * math.sin(a))], fill=int(rng.uniform(40, 170)))
    scratch = np.asarray(scratch) / 255
    dirt = np.asarray(dirt.resize((N, N), Image.BOX).filter(ImageFilter.GaussianBlur(3))) / 255
    tone = np.empty((N, N))
    for i in range(4):
        for j in range(4):                       # each cell was painted on its own day
            tone[j * N // 4:(j + 1) * N // 4, i * N // 4:(i + 1) * N // 4] = rng.uniform(.958, .992)
    tone = tone + .012 * noise(6, 3) + .006 * noise(40, 8) - .20 * dirt - .05 * scratch
    Image.fromarray(np.uint8(np.clip(np.repeat(tone[..., None], 3, 2) * (1, .998, .99), 0, 1) * 255)).save(f"{HERE}/hull_color.jpg", quality=90)


def fasteners():
    """Places in a cell, in meters: three along each side."""
    return [q for k in range(3) for t in ((.5 + k) / 3 * CELL,) for q in ((t, .045), (t, CELL - .045), (.045, t), (CELL - .045, t))]


def fine(name, size, n, joints):
    """A repeating tile of paint as it looks from half a meter: size in meters, n pixels."""
    S, r = 2, np.random.default_rng(11)
    m = n * S / size
    h, bare, dirt, scuff = (Image.new("F" if k == 0 else "L", (n * S, n * S), 0) for k in range(4))
    d, db, dd, ds = (ImageDraw.Draw(q) for q in (h, bare, dirt, scuff))
    if joints:
        for w, z in ((.011, -.25), (.009, -.7), (.007, -1.7)):                 # a joint with worn shoulders, along the edge of the tile
            for a in ([(0, 0), (0, n * S)], [(n * S, 0), (n * S, n * S)], [(0, 0), (n * S, 0)], [(0, n * S), (n * S, n * S)]):
                d.line(a, fill=z, width=round(w * m))
                dd.line(a, fill=int(110 - 70 * z), width=round(w * 1.3 * m))
        for x, y in fasteners():                                               # countersunk, with a hexagon recess
            a0 = r.uniform(0, 60)
            disc = lambda q, e: [(x - e) * m, (y - e) * m, (x + e) * m, (y + e) * m]     # noqa: E731,B023
            for e, z in ((.0150, -.25), (.0138, -.55), (.0118, -.12), (.0108, 0.0)):
                d.ellipse(disc(0, e), fill=z)
            dd.ellipse(disc(0, .0165), fill=110)
            dd.ellipse(disc(0, .0112), fill=30)
            d.polygon([((x + .0048 * math.cos(math.radians(a0 + 60 * k))) * m, (y + .0048 * math.sin(math.radians(a0 + 60 * k))) * m) for k in range(6)], fill=-1.6)
            dd.ellipse(disc(0, .0050), fill=170)
            for k in range(7):                                                 # the driver has slipped here now and then
                a, e, l = r.uniform(0, math.tau), r.uniform(.005, .0105), r.uniform(.001, .0035)
                db.line([((x + e * math.cos(a)) * m, (y + e * math.sin(a)) * m), ((x + (e + l) * math.cos(a)) * m, (y + (e + l) * math.sin(a)) * m)], fill=200, width=3)
    wrap = [(i * n * S, j * n * S) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for _ in range(round(230 * size ** 2)):                                     # scuffs of boots, tethers and tools, in short bundles
        x, y = r.uniform(0, n * S, 2)
        a, l = r.normal(0, .7), r.exponential(.035) * m + .008 * m
        for _ in range(r.integers(1, 5)):
            u, v = x + r.normal(0, .0016) * m, y + r.normal(0, .0016) * m
            for p, q in wrap:
                ds.line([(u + p, v + q), (u + p + l * math.cos(a), v + q + l * math.sin(a))], fill=int(r.uniform(30, 150)), width=int(r.integers(1, 3)))
    for _ in range(round(70 * size ** 2)):                                      # dust of space: pits with a raised rim
        x, y, e = *r.uniform(.03, size - .03, 2), r.exponential(.0006) + .0006
        d.ellipse([(x - 1.7 * e) * m, (y - 1.7 * e) * m, (x + 1.7 * e) * m, (y + 1.7 * e) * m], fill=.05)
        d.ellipse([(x - e) * m, (y - e) * m, (x + e) * m, (y + e) * m], fill=-.22)
        db.ellipse([(x - .8 * e) * m, (y - .8 * e) * m, (x + .8 * e) * m, (y + .8 * e) * m], fill=170)
    small_ = lambda q, b=0: np.asarray(q.resize((n, n), Image.BOX).filter(ImageFilter.GaussianBlur(b)) if b else q.resize((n, n), Image.BOX)).astype(float)   # noqa: E731
    h, bare, dirt, scuff = small_(h), small_(bare) / 255, small_(dirt) / 255, small_(scuff) / 255

    def waves(mm, seed):
        f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij"))
        c = size * 1000 / mm
        q = np.fft.ifft2(np.exp(-((f - c) / (c * .45)) ** 2) * np.exp(1j * np.random.default_rng(seed).uniform(0, math.tau, (n, n)))).real
        return q / q.std()
    peel = .0055 * waves(6.5, 1) + .002 * waves(2.6, 2) + .018 * waves(90, 3)     # the coat: how paint flows before it dries
    h = h + peel - .030 * scuff - .05 * bare
    mm = 1000 * size / n
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 / mm, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 / mm
    v = np.stack([-gx * 1.6, gy * 1.6, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    grain = r.uniform(0, 1, v.shape)                                            # no steps in gentle slopes
    Image.fromarray(np.uint8(np.clip((v * .5 + .5) * 255 + grain, 0, 255))).save(f"{HERE}/{name}_fine_normal.jpg", quality=93, subsampling=0)
    rough = .47 + .035 * waves(55, 4) + .018 * waves(9, 5) + .22 * scuff + .16 * dirt - .14 * bare
    Image.fromarray(np.uint8(np.clip(np.stack([1 - .55 * dirt, np.clip(rough, .05, 1), .9 * (bare > .3) * bare], -1), 0, 1) * 255)).save(f"{HERE}/{name}_fine_orm.jpg", quality=90, subsampling=0)


W, H = 1024, 576                                 # one back wall: 5.1 by 2.9 m
M = W / 5.1
TONES = [(.74, .74, .72), (.42, .40, .38), (.34, .27, .21), (.20, .19, .19), (.13, .20, .33), (.30, .37, .44), (.17, .27, .16), (.28, .38, .22),
         (.40, .17, .13), (.48, .35, .20), (.88, .88, .86), (.52, .53, .54), (.24, .22, .28), (.16, .26, .28), (.08, .08, .09), (.50, .47, .36)]


if __name__ == "__main__":
    hull_color()
    fine("hull", CELL, 2048, True)
    fine("coat", .6, 1024, False)
