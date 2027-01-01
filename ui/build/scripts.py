"""python ui/build/scripts.py : one font for each culture's own writing. Writes ui/fonts/scripts/*.ttf.

Each letter of the Latin alphabet, upper or lower case, accented or not, has one sign, so a game sets ordinary text in the font and gets that
culture's writing. Each script has its own rule for building signs, and the rule comes from what the culture already shows on its consoles and uniforms.
"""
import math
import os
import sys
import unicodedata

import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outline as ol
from font import ACCENTED, LICENSE, LICENSE_URL, Pen, draw, sub

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "scripts")
ABC, NUM = "abcdefghijklmnopqrstuvwxyz", "0123456789"


class P(Pen):
    """A pen with the few shapes that the scripts share."""
    cap = "butt"

    def line(self, *pts, w=None):
        self.shapes.append(ol.stroke(np.array(pts, float), False, w or self.w, w or self.h, None, self.cap))
        return self

    def curve(self, text, w=None):
        for pts, closed in ol.path(text):
            self.shapes.append(ol.stroke(pts, closed, w or self.w, w or self.h, None, self.cap))
        return self

    def disc(self, x, y, r):
        self.shapes.append([ol.ellipse(x, y, r)])
        return self

    def ring(self, x, y, r):
        return self.curve(f"R .5523 M {x - r} {y} V {x} {y + r} H {x + r} {y} V {x} {y - r} H {x - r} {y} Z")

    def rect(self, x, y, w, h):
        return self.poly((x, y), (x + w, y), (x + w, y + h), (x, y + h))


def pick(options, n, apart, seed):
    """n of the options that differ from each other as much as possible."""
    rng = np.random.default_rng(seed)
    options = [options[i] for i in rng.permutation(len(options))]
    for need in range(apart, 0, -1):
        out = []
        for o in options:
            if all(sum(a != b for a, b in zip(o, q)) >= need for q in out):
                out.append(o)
            if len(out) == n:
                return out
    raise ValueError("too few signs")


def human(g):
    """The signs of common-resolve/console_pictures.py, strokes on a grid 2 wide and 4 high, with five more to fill the alphabet. Plain numerals."""
    old = ["04 00 20", "00 20 24 04", "00 04 24 M12 22", "10 14 M02 22", "00 24 M20 11", "04 02 11 22 24", "00 20 22 02 04", "00 04 M20 24 M02 22", "20 00 04 24", "00 22 04", "04 00 22 20 24",
           "10 12 04 M12 24", "00 20 M10 14", "20 02 24", "00 02 22 M20 24", "04 24 M02 11 22", "00 04 24 20", "20 24 M00 02 22", "00 20 24 M12 04", "10 14 24", "00 02 20 M02 24"]
    new = ["04 24 M10 13", "00 04 M02 20 M12 24", "24 20 11 00 04", "00 20 M02 22 M10 14", "04 13 24 M10 12"]
    num = ["00 20 24 04 00", "01 10 14 M04 24", "00 20 22 02 04 24", "00 20 24 04 M02 22", "00 02 22 M20 24", "20 00 02 22 24 04", "20 00 04 24 22 02", "00 20 14", "00 20 24 04 00 M02 22", "22 02 00 20 24 04"]
    at = lambda q: (int(q[0]) * 165 + 30, 700 - 30 - int(q[1]) * 160)
    for c, s in zip(ABC + NUM, old + new + num):
        p = g(c, 390, 62)
        for part in s.split("M"):
            p.line(*[at(q) for q in part.split()])


def marowen(g):
    """Hulls on one horizon: up to three curved decks over the line that every sign shares. Numerals are lamps over the line."""
    rows = pick([(a, b, c) for a in range(4) for b in range(4) for c in range(4) if a + b + c > 1], 26, 1, 4)
    for c, r in zip(ABC, rows):
        p = g(c, 520, 58, "round")
        p.line((40, 60), (480, 60))
        for k, (kind, half) in enumerate(zip(r, (200, 160, 110))):
            y, up = 190 + k * 180, 70
            full = f"C {260 - half * .5} {y + up * 1.3} {260 + half * .5} {y + up * 1.3} {260 + half} {y}"
            if kind == 1:
                p.curve(f"M {260 - half} {y} {full}")
            elif kind == 2:
                p.curve(f"M {260 - half} {y} C {260 - half * .6} {y + up} {260 - half * .3} {y + up} 260 {y + up}")
            elif kind == 3:
                p.curve(f"M 260 {y + up} C {260 + half * .3} {y + up} {260 + half * .6} {y + up} {260 + half} {y}")
    for k, c in enumerate(NUM):
        p = g(c, 520, 58, "round").line((40, 60), (480, 60))
        if not k:
            p.ring(260, 330, 120)
        for i in range(k):
            p.disc(130 + 130 * (i % 3), 210 + 180 * (i // 3), 48)


def oshene(g):
    """Two upright readings, taken apart. The marks between them say where they agree. Numerals count marks on one upright."""
    marks = [tuple((m >> i) & 1 for i in range(8)) for m in range(256) if 2 <= bin(m).count("1") <= 4]
    for c, t in zip(ABC, pick(marks, 26, 3, 3)):
        a, b = t[:4], t[4:]
        p = g(c, 430, 40)
        p.line((50, 0), (50, 740)).line((380, 0), (380, 740))
        for i in range(4):
            y = 110 + i * 173
            if a[i]:
                p.line((50, y), (190, y))
            if b[i]:
                p.line((380, y), (240, y))
    for k, c in enumerate(NUM):
        p = g(c, 300, 40).line((150, 0), (150, 740))
        for i in range(k % 5):
            p.line((150, 110 + i * 173), (290, 110 + i * 173))
        if k >= 5:
            p.line((150, 110), (10, 110)).line((150, 629), (10, 629))
        if not k:
            p.line((60, 0), (240, 0)).line((60, 740), (240, 740))


def selvane(g):
    """A voice seen as sound: upright lines about one middle, as on their listening consoles. Numerals rest on a dot."""
    sizes = {0: 70, 1: 170, 2: 275, 3: 370}
    for c, t in zip(ABC, pick([(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4) if 2 in (a, b, c, d) or 3 in (a, b, c, d)], 26, 3, 5)):
        p = g(c, 470, 56, "round")
        for i, v in enumerate(t):
            p.line((55 + i * 120, 370 - sizes[v]), (55 + i * 120, 370 + sizes[v]))
    for k, c in enumerate(NUM):
        p = g(c, 350, 56, "round")
        p.disc(175, 60, 50)
        for i, v in enumerate(((1, 1, 1), (0, 3, 0), (3, 0, 3), (3, 3, 3), (2, 0, 0), (0, 0, 2), (2, 3, 0), (0, 3, 2), (3, 2, 0), (0, 2, 3))[k]):
            if v:
                p.line((55 + i * 120, 200), (55 + i * 120, 200 + v * 165))


def brannoc(g):
    """A hearth with a fire in it, cut with a chisel: a three-sided frame, open on one side, and what stands inside. Numerals are bars over an anvil."""
    marks = ["v", "/", "\\", "h", "vv", "^", ""]
    k = 0
    for c in ABC:
        side, m = k % 4, marks[k // 4]
        k += 1
        p = g(c, 560, 92)
        box = [(46, 46), (514, 46), (514, 654), (46, 654)]
        way = {0: (3, 0, 1, 2), 1: (2, 3, 0, 1), 2: (0, 1, 2, 3), 3: (1, 2, 3, 0)}[side]      # open at the top, the right, the left, the foot
        p.line(*[box[i] for i in way])
        x, y = 280, 350
        if m == "v":
            p.line((x, y - 160), (x, y + 200))
        if m == "h":
            p.line((x - 120, y), (x + 120, y))
        if m == "/":
            p.line((x - 110, y - 130), (x + 110, y + 130))
        if m == "\\":
            p.line((x - 110, y + 130), (x + 110, y - 130))
        if m == "vv":
            p.line((x - 85, y - 130), (x - 85, y + 150)).line((x + 85, y - 130), (x + 85, y + 150))
        if m == "^":
            p.line((x - 125, y - 90), (x, y + 90), (x + 125, y - 90))
    for k, c in enumerate(NUM):
        p = g(c, 560, 92).line((30, 46), (530, 46))
        for i in range(k % 5):
            x = 280 + (i - (k % 5 - 1) / 2) * 140
            p.line((x, 46), (x, 430))
        if k >= 5:
            p.line((60, 620), (500, 620))
        if not k:
            p.line((120, 540), (440, 220)).line((120, 220), (440, 540))


def pellin(g):
    """Signs off other people's ships: one shape on top of another, and no two from the same yard. Numerals are pips."""
    def part(p, kind, y):
        if kind == 0:
            p.ring(230, y, 125)
        if kind == 1:
            p.rect(85, y - 145, 290, 290)
        if kind == 2:
            p.poly((70, y - 140), (390, y - 140), (230, y + 150))
        if kind == 3:
            p.line((80, y + 110), (380, y + 110)).line((230, y + 110), (230, y - 150))
        if kind == 4:
            p.disc(230, y, 75)
        if kind == 5:
            p.line((90, y - 130), (370, y + 130)).line((90, y + 130), (370, y - 130))
    pairs = [(a, b) for a in range(6) for b in range(6) if a != b]
    for c, (a, b) in zip(ABC, pick(pairs, 26, 1, 9)):
        p = g(c, 460, 64)
        part(p, a, 545)
        part(p, b, 160)
    pips = {0: "", 1: "4", 2: "28", 3: "048", 4: "0268", 5: "02468", 6: "023568", 7: "0234568", 8: "01235678", 9: "012345678"}
    for k, c in enumerate(NUM):
        p = g(c, 460, 64)
        for q in pips[k]:
            p.disc(80 + 150 * (int(q) % 3), 120 + 230 * (int(q) // 3), 62)
        if not k:
            p.ring(230, 350, 150)


def ombrey(g):
    """A ledger: strokes of counted length that hang from one ruled line. Numerals are tallies, closed below with a second line."""
    for c, t in zip(ABC, pick([(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4) if sum(v > 0 for v in (a, b, c, d)) >= 2], 26, 3, 2)):
        p = g(c, 500, 56)
        p.line((0, 690), (500, 690))
        for i, v in enumerate(t):
            x = 70 + i * 120
            if v:
                y = {1: 480, 2: 260, 3: 30}[v]
                p.line((x, 690), (x, y))
                if v == 2:
                    p.line((x - 42, y), (x + 42, y))
    for k, c in enumerate(NUM):
        p = g(c, 500, 56).line((0, 690), (500, 690)).line((0, 28), (500, 28))
        for i in range(k % 5):
            p.line((70 + i * 120, 690), (70 + i * 120, 230))
        if k >= 5:
            p.line((20, 130), (480, 130))
        if not k:
            p.ring(250, 360, 110)


def hallin(g):
    """A hexagon with a gap, as on their coats: a door that is never shut. Which sides are there makes the sign. Numerals count the sides."""
    at = [(330 + 330 * math.sin(math.radians(60 * i)), 360 + 330 * math.cos(math.radians(60 * i))) for i in range(6)]
    codes = pick([tuple((m >> i) & 1 for i in range(6)) + (d,) for m in range(64) for d in (0, 1, 2) if 3 <= bin(m).count("1") <= 4], 26, 2, 7)

    def sides(p, on):
        i = 0
        start = next(i for i in range(6) if not on[i - 1]) if not all(on) else 0
        run = []
        for j in range(start, start + 7):
            if j < start + 6 and on[j % 6]:
                run = run or [at[j % 6]]
                run.append(at[(j + 1) % 6])
            elif run:
                p.line(*run)
                run = []
    for c, t in zip(ABC, codes):
        p = g(c, 660, 84)
        sides(p, t[:6])
        if t[6] == 1:
            p.line((330, 250), (330, 470))
        if t[6] == 2:
            p.disc(330, 360, 62)
    for k, c in enumerate(NUM):
        p = g(c, 660, 84)
        if k % 5:
            sides(p, [i < k % 5 for i in range(6)])
        p.disc(330, 360, 62) if k < 5 else p.line((210, 360), (450, 360))


def stelk(g):
    """Permit cells, lit or not, three across and four down, as on their consoles. Numerals fill cells in reading order inside a ruled margin."""
    cell = lambda p, i: p.rect(20 + (i % 3) * 180, 530 - (i // 3) * 180, 140, 140)
    codes = pick([tuple((m >> i) & 1 for i in range(12)) for m in range(4096) if 5 <= bin(m).count("1") <= 8 and all(m >> (3 * r) & 7 for r in range(4))], 26, 5, 1)
    for c, t in zip(ABC, codes):
        p = g(c, 560, 60)
        [cell(p, i) for i in range(12) if t[i]]
    for k, c in enumerate(NUM):
        p = g(c, 560, 60)
        p.rect(20, -10, 500, 50) if k else p.rect(20, -10, 500, 50).rect(20, 620, 500, 50)
        for i in range(k):
            p.rect(20 + (i % 3) * 180, 530 - (i // 3) * 190, 140, 140)


def amarit(g):
    """A break and its mends: one curved band, and the stitches that hold it. Numerals are stitches on a straight seam."""
    bands = ["M 330 700 C 60 560 60 140 330 0", "M 130 700 C 400 560 400 140 130 0", "M 350 700 C 30 560 430 140 110 0", "M 110 700 C 430 560 30 140 350 0", "M 60 60 C 60 620 400 620 400 60", "M 60 640 C 60 80 400 80 400 640"]
    where = [(.5,), (.3, .7), (.22, .5, .78), (.25,), (.62, .8)]
    for n, c in enumerate(ABC):
        p = g(c, 470, 74, "round")
        text = bands[n % 6]
        p.curve(text)
        pts = ol.path(text)[0][0]
        d = np.hypot(*np.diff(pts, axis=0).T)
        s = np.concatenate([[0], np.cumsum(d)]) / d.sum()
        for u in where[(n // 6) % 5]:
            i = min(int(np.searchsorted(s, u)), len(pts) - 2)
            t = pts[i + 1] - pts[i - 1]
            t = t / np.hypot(*t)
            a = np.array([-t[1], t[0]])
            p.line(tuple(pts[i] + a * 120), tuple(pts[i] - a * 120), w=52)
    for k, c in enumerate(NUM):
        p = g(c, 470, 74, "round").line((235, 0), (235, 700))
        for i in range(k % 5):
            p.line((115, 130 + i * 145), (355, 130 + i * 145), w=52)
        if k >= 5:
            p.disc(70, 640, 52).disc(400, 640, 52)
        if not k:
            p.ring(235, 350, 120)


def lorune(g):
    """Two strands read together: a ribbon that runs through the lines of a page, and the short line written over it. Numerals are lines of a page."""
    codes = pick([(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4) if a != b and c != d and (b != c)], 26, 2, 6)
    y = lambda r: 110 + r * 150
    for n, (c, t) in enumerate(zip(ABC, codes)):
        p = g(c, 560, 62, "round")
        x = [30, 197, 364, 530]
        text = f"M {x[0]} {y(t[0])}"
        for i in range(3):
            text += f" C {x[i] + 95} {y(t[i])} {x[i + 1] - 95} {y(t[i + 1])} {x[i + 1]} {y(t[i + 1])}"
        p.curve(text)
        k = n % 3
        p.line(*(((60, 690), (270, 690)), ((300, 690), (510, 690)), ((280, 10), (510, 10)))[k], w=46)
    for k, c in enumerate(NUM):
        p = g(c, 440, 62, "round")
        for i in range(k % 5):
            p.line((40, 120 + i * 150), (400, 120 + i * 150))
        if k >= 5:
            p.curve("M 40 700 C 140 800 300 600 400 700")
        if not k:
            p.ring(220, 350, 130)


def kesh(g):
    """The Mandate's mark, a closed order: a square bracket, and the line inside it that nobody has read. Numerals count bars to twelve."""
    seg = [((130, 560), (265, 560)), ((295, 560), (430, 560)), ((130, 380), (265, 380)), ((295, 380), (430, 380)), ((130, 200), (265, 200)), ((295, 200), (430, 200))]
    for c, t in zip(ABC, pick([tuple((m >> i) & 1 for i in range(6)) for m in range(1, 64) if 1 <= bin(m).count("1") <= 4], 26, 2, 8)):
        p = g(c, 560, 68).line((34, 700), (34, 34), (526, 34), (526, 700))
        for s, on in zip(seg, t):
            if on:
                p.line(*s)
    for k, c in enumerate(NUM):
        p = g(c, 560, 68).line((34, 34), (526, 34))
        for i in range(k):
            x = 90 + (i % 3) * 190
            p.line((x - 62, 190 + (i // 3) * 190), (x + 62, 190 + (i // 3) * 190))
        if not k:
            p.line((34, 660), (526, 660))


def joined(g):
    """One line that is never lifted. Each sign is how it bends before it comes back to the middle, and the line runs on through the spaces."""
    for c, t in zip(ABC, pick([(a, b, c) for a in (-2, -1, 1, 2) for b in (-2, -1, 1, 2) for c in (-2, -1, 1, 2)], 26, 1, 12)):
        p = g(c, 540, 44)
        x, y = 0, 350
        text = f"M -6 {y} L 0 {y}"
        for v in t:
            h = y + v * 165
            text += f" C {x + 50} {y} {x + 30} {h} {x + 90} {h} C {x + 150} {h} {x + 130} {y} {x + 180} {y}"
            x += 180
        p.curve(text + f" L {x + 6} {y}")
    for k, c in enumerate(NUM):
        p = g(c, 420, 44).line((-6, 350), (426, 350))
        for i in range(k % 5):
            p.disc(75 + i * 90, 470, 40)
        if k >= 5:
            p.curve("M 60 230 C 140 130 280 130 360 230")
        if not k:
            p.ring(210, 350, 130)
    for c in " .,-?!:'":
        p = g(c, 300, 44).line((-6, 350), (306, 350))
        if c != " ":
            p.disc(150, 200, 40)


def likewise(g):
    """Two lines that are nearly equal, one above the other. The difference between them is the sign. Numerals are the same two lines, kept straight."""
    def wave(p, kind, y):
        a = 105
        text = {0: f"M 40 {y} C 140 {y + 2 * a} 200 {y + a} 260 {y} C 320 {y - a} 380 {y - 2 * a} 480 {y}", 1: f"M 40 {y} C 140 {y - 2 * a} 200 {y - a} 260 {y} C 320 {y + a} 380 {y + 2 * a} 480 {y}",
                2: f"M 40 {y - 50} C 160 {y + 130} 360 {y + 130} 480 {y - 50}", 3: f"M 40 {y + 50} C 160 {y - 130} 360 {y - 130} 480 {y + 50}", 4: f"M 40 {y} L 480 {y}", 5: f"M 150 {y} L 370 {y}"}[kind]
        p.curve(text)
    for c, (a, b) in zip(ABC, pick([(a, b) for a in range(6) for b in range(6) if a != b], 26, 1, 14)):
        p = g(c, 520, 66, "round")
        wave(p, a, 540)
        wave(p, b, 190)
    for k, c in enumerate(NUM):
        p = g(c, 520, 66, "round").line((40, 60), (480, 60))
        p.line((40, 660), (480, 660)) if k >= 5 else None
        for i in range(k % 5):
            p.line((260 + (i - (k % 5 - 1) / 2) * 120, 220), (260 + (i - (k % 5 - 1) / 2) * 120, 500))
        if not k:
            p.ring(260, 360, 130)


def tender(g):
    """Status lights: dots and bars in three rows, the way that a panel reports without words. Numerals light the lamps one by one."""
    rows = [((0, 0), (1, 1), (2, 2)), ((0, 2),), ((0, 1), (2, 2)), ((0, 0), (1, 2)), ((1, 1),), ((0, 0), (2, 2)), ((0, 1),), ((1, 2),)]
    x = lambda i: 75 + i * 170

    def row(p, r, y):
        for a, b in r:
            p.disc(x(a), y, 66) if a == b else p.line((x(a), y), (x(b), y), w=132)
    for c, t in zip(ABC, pick([(a, b, c) for a in range(8) for b in range(8) for c in range(8) if len({a, b, c}) == 3], 26, 2, 11)):
        p = g(c, 490, 60, "round")
        for i, r in enumerate(t):
            row(p, rows[r], 600 - i * 230)
    for k, c in enumerate(NUM):
        p = g(c, 490, 60, "round")
        for i in range(k):
            p.disc(x(i % 3), 600 - (i // 3) * 230, 66)
        if not k:
            p.ring(245, 370, 150)


SCRIPTS = dict(human=human, marowen=marowen, oshene=oshene, selvane=selvane, brannoc=brannoc, pellin=pellin, ombrey=ombrey, hallin=hallin, stelk=stelk, amarit=amarit, lorune=lorune, kesh=kesh, joined=joined, likewise=likewise, tender=tender)


def build(culture, make):
    pens = {}

    def g(c, W, w, cap="butt"):
        p = P(w, w)
        p.cap = cap
        pens[c] = (p, W)
        return p
    make(g)
    w = pens["a"][0].w
    runs_on = culture == "joined"
    for c, pts in ((".", 1), (",", 1), ("-", 2), ("?", 3), ("!", 3), (":", 2), ("'", 1)):
        if c not in pens:
            p = g(c, 150, w, pens["a"][0].cap)
            for k in range(pts):
                p.disc(75, {".": 60, ",": 60, "-": 260, "?": 60, "!": 160, ":": 160, "'": 640}[c] + k * 200, w * .75)
    order, glyphs, metric, cmap = [".notdef", "space"], {".notdef": TTGlyphPen(None).glyph(), "space": TTGlyphPen(None).glyph()}, {".notdef": (400, 0), "space": (340, 0)}, {32: "space", 160: "space"}
    gap = 0 if runs_on else 64 if culture != "ombrey" else 0
    for c, (p, W) in pens.items():
        name = {" ": "space", ".": "period", ",": "comma", "-": "hyphen", "?": "question", "!": "exclam", ":": "colon", "'": "quotesingle"}.get(c, c if c.isalpha() else "n" + c)
        out = sub(ol.union(p.shapes), 1, gap, 0)
        if name not in order:
            order.append(name)
        glyphs[name], metric[name] = draw(out), (W + 2 * gap, int(round(min(q[0] for s in out for k in s for q in k))))
        cmap[ord(c)] = name
        if c.isalpha():
            cmap[ord(c.upper())] = name
    for c in ACCENTED:
        cmap[ord(c)] = cmap[ord(unicodedata.normalize("NFD", c)[0])]
    for a, b in zip("’–—;øØłŁđĐßæÆœŒıðÐþÞ", "'--:oollddsaaooiddtt"):
        cmap[ord(a)] = cmap[ord(b)]
    full = f"Script {culture.capitalize()}"
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metric)
    fb.setupHorizontalHeader(ascent=900, descent=-200)
    fb.setupNameTable(dict(copyright="Copyright (c) 2026 BachNewton", familyName=full, styleName="Regular", uniqueFontIdentifier=f"1.0;{full}", fullName=full, psName=full.replace(" ", "") + "-Regular",
                           version="Version 1.000", licenseDescription=LICENSE, licenseInfoURL=LICENSE_URL, description=make.__doc__))
    fb.setupOS2(sTypoAscender=900, sTypoDescender=-200, sTypoLineGap=0, usWinAscent=900, usWinDescent=200, sxHeight=700, sCapHeight=700, achVendID="WTCH", fsType=0)
    fb.setupPost()
    fb.font["head"].created = fb.font["head"].modified = 3881779200
    fb.font.recalcTimestamp = False
    os.makedirs(OUT, exist_ok=True)
    fb.save(os.path.join(OUT, f"{culture}.ttf"))


if __name__ == "__main__":
    for culture, make in SCRIPTS.items():
        build(culture, make)
    print("SCRIPTS", len(SCRIPTS))
