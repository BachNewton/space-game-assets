"""python ui/build/alike.py [culture...] [--near] : no sign of a culture's script looks like a Latin letter, plain or mirrored, and no two letters of a script look the same.

Every sign becomes a picture of its middle lines, 40 px high. Two pictures are as far apart as the tenth of their lines that has the longest way to the other one, in hundredths of their height. Two signs of one script must
differ in a ninth of their ink.
--near also lists the closest pairs that pass.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, maximum_filter, minimum_filter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "fonts")
ABC = "abcdefghijklmnopqrstuvwxyz"
N = 40
LATIN, SAME = 12.5, 11          # less than this is too alike


def ink(font, c):
    im = Image.new("L", (400, 400))
    ImageDraw.Draw(im).text((100, 60), c, 255, font)
    return im.point(lambda v: 255 * (v > 110))


def thin(a):
    """The middle line of a shape (Zhang and Suen)."""
    a = np.pad(a, 1).astype(np.uint8)
    while True:
        before = a.sum()
        for step in (0, 1):
            p = [np.roll(a, s, (0, 1)) for s in ((1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1))]
            n = sum(p)
            turns = sum((p[i] == 0) & (p[(i + 1) % 8] == 1) for i in range(8))
            up, right, down, left = p[0], p[2], p[4], p[6]
            ends = (up * right * down == 0) & (right * down * left == 0) if step == 0 else (up * right * left == 0) & (up * down * left == 0)
            a = a & ~((a == 1) & (n >= 2) & (n <= 6) & (turns == 1) & ends)
        if a.sum() == before:
            return a[1:-1, 1:-1]


def frame(im):
    """Its lines in a box 40 px high. A sign is brought to one width, unless it is much wider or slimmer than a letter."""
    im = Image.fromarray(minimum_filter(maximum_filter(np.pad(np.array(im.crop(im.getbbox())), 9), 9), 9))          # cells that nearly touch are read as one line
    im = im.crop(im.getbbox())
    w, h = im.size
    k = N / max(h, w / 1.3)
    wide = .8 * N if w * k > .45 * N else w * k
    im = im.resize((max(2, round(wide)), max(2, round(h * k))), 4)
    out = Image.new("L", (64, 64))
    out.paste(im, ((64 - im.width) // 2, (64 - im.height) // 2))
    return thin(np.array(out) > 110).astype(bool)


def apart(a, b):
    """a and b are lists of pictures. How far each a is from each b."""
    far = np.array([distance_transform_edt(~x) for x in b])
    some = lambda x: np.argwhere(x)[np.linspace(0, x.sum() - 1, 90).round().astype(int)].T          # as many points from each picture
    points = np.array([some(x) for x in b])
    tail = lambda v: np.partition(v, -9, -1)[:, -9:].mean(-1)
    out = []
    for x in a:
        y = some(x)
        out.append(np.maximum(tail(far[:, y[0], y[1]]), tail(distance_transform_edt(~x)[points[:, 0], points[:, 1]])))
    return np.array(out) * 100 / N


# square and bent forms of the letters, strokes on a grid 2 wide and 4 high
BENT = """A 04 01 10 21 24 M02 22|A 04 00 20 24 M02 22|A 04 10 24 M02 22|B 00 04 24 20 00 M02 22|C 20 00 04 24|C 21 10 01 03 14 23|C 20 01 03 24|C 21 10 01 03 14|C 10 01 03 14 23|C 10 01 03 14|D 00 20 24 04 00|D 00 10 21 23 14 04 00|E 20 00 04 24 M02 22|F 20 00 04 M02 22
G 20 00 04 24 22 12|H 00 04 M20 24 M02 22|I 10 14|I 00 20 M10 14 M04 24|J 20 24 04 03|J 20 23 14 03|K 00 04 M20 02 24|L 00 04 24|M 04 00 12 20 24|M 04 00 11 20 24|N 04 00 24 20|P 04 00 20 22 02|O 10 21 23 14 03 01 10
Q 00 20 24 04 00 M13 24|R 04 00 20 22 02 M12 24|S 20 00 02 22 24 04|T 00 20 M10 14|U 00 04 24 20|U 00 03 14 23 20|V 00 14 20|W 00 04 12 24 20|W 00 04 13 24 20|X 00 24 M20 04|Y 00 12 20 M12 14|Y 00 02 22 M20 24|Z 00 20 04 24
a 00 20 24 04 02 22|b 00 04 24 22 02|e 24 04 00 20 22 02|f 20 10 14 M02 22|g 22 02 00 20 24 04|h 00 04 M02 22 24|m 04 00 20 24 M10 14|n 04 01 10 21 24|r 04 00 20|t 10 14 24 M02 22|t 10 14 M01 21|w 00 04 24 20 M10 14|y 00 12 M20 04"""


def bent(strokes):
    im = Image.new("L", (400, 400))
    g = ImageDraw.Draw(im)
    for part in strokes.split("M"):
        g.line([(140 + 30 * int(q[0]), 140 + 30 * int(q[1])) for q in part.split()], 255, 8, "curve")
    return im


def latin():
    out = {}
    fonts = {w: ImageFont.truetype(os.path.join(FONTS, f"WatchkeeperSans-{w}.ttf"), 180) for w in ("Regular", "Bold")}
    pics = [(c, f"{c} {w}", ink(f, c)) for w, f in fonts.items() for c in ABC.upper() + ABC] + [(t[0], f"{t[0]} {i}", bent(t[2:])) for i, t in enumerate(BENT.replace("\n", "|").split("|"))]
    for c, key, im in pics:
        out[key] = frame(im)
        if c not in "AHIMOTUVWXYilovwx":
            out[key.replace(" ", " mirrored ")] = frame(im.transpose(0))
    return out


def check(path, letters, near=False):
    f = ImageFont.truetype(path, 150)
    pics = [ink(f, c) for c in ABC]
    name, bad = os.path.basename(path)[:-4], []
    d = apart([frame(p) for p in pics], list(letters.values()))
    keys = list(letters)
    for i, c in enumerate(ABC):
        j = d[i].argmin()
        if d[i, j] < LATIN or near:
            bad.append((d[i, j], f"{name} {c.upper()} looks like {keys[j].rsplit(' ', 1)[0]}"))
    shape = [np.array(p) > 110 for p in pics]
    for i in range(26):
        for j in range(i):
            part = 100 * (shape[i] ^ shape[j]).sum() / min(shape[i].sum(), shape[j].sum())
            if part < SAME * (1.5 if near else 1):
                bad.append((part, f"{name} {ABC[i].upper()} looks like its {ABC[j].upper()}"))
    return sorted(bad)


if __name__ == "__main__":
    folder = os.path.join(FONTS, "scripts")
    only = [a for a in sys.argv[1:] if a[0] != "-"]
    near, letters, wrong = "--near" in sys.argv, latin(), 0
    for file in sorted(os.listdir(folder)):
        if not only or file[:-4] in only:
            for far, text in check(os.path.join(folder, file), letters, near):
                wrong += (far < LATIN) if "its" not in text else far < SAME
                print(f"{far:5.1f}", text)
    print("ALIKE", "passed" if not wrong else f"{wrong} signs to redraw")
    sys.exit(bool(wrong))
