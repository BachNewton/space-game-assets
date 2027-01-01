"""python medical_pictures.py : draws the medical bay's screens on one sheet, medical_pictures.jpg (4096 by 3264 px).

Ordinary Python with Pillow; build_medical_bay.py runs it when the sheet is missing or older than this file. The strokes, the colors, the
script and the frame of every screen come from console_pictures.py, so the bay speaks the same language as the bridge.
Pictures are drawn 2.1 wide and 1 high. RECTS says where each one lies; DAYLIGHT is the view in the big light panel, 2.5 wide.
"""
import math
import os

import numpy as np

import console_pictures as cp
from console_pictures import BACK, CH, CW, DEEP, GOLD, ICE, MID, PANEL, SKY, W

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = (4096, 4 * CH)
RECTS = {k: (k % 4 * CW, k // 4 * CH, CW, CH) for k in range(14)}              # x, y, width, height in px
DAYLIGHT = (2 * CW, 3 * CH, 2 * CW, CH)

# half of a person seen from the front, 1 high: across, down from the crown
TRUNK = [(0, .112), (.024, .115), (.026, .143), (.058, .163), (.104, .177), (.121, .196), (.104, .235), (.093, .262), (.087, .33), (.077, .385), (.083, .445), (.096, .50), (.098, .56),
         (.087, .66), (.068, .735), (.069, .80), (.060, .855), (.041, .93), (.046, .965), (.053, .988), (.024, .994), (.021, .93), (.024, .85), (.029, .80), (.022, .735), (.020, .66), (.011, .535), (0, .52)]
ARM = [(.108, .186), (.131, .205), (.140, .235), (.146, .30), (.153, .36), (.163, .43), (.167, .468), (.176, .505), (.172, .548), (.162, .560), (.154, .535), (.151, .50), (.146, .468), (.131, .41), (.121, .36), (.114, .30), (.106, .24)]


def smooth(pts, per=6, closed=True):
    p, n, out = [np.array(q, float) for q in pts], len(pts), []
    at = (lambda i: p[i % n]) if closed else (lambda i: p[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for u in np.arange(per) / per:
            out.append(tuple(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)))
    return out + ([] if closed else [tuple(p[-1])])


class Sheet(cp.Sheet):
    WORDS = ("to of on in at no up by", "air day low rib arm leg eye one two", "calm rest dose food skin bone care pain last next", "blood heart pulse sleep water brain lungs fever clear",
             "breath normal stable saline muscle health steady", "patient warning healing samples comfort routine")
    UNITS = ("ml", "mg", "kg", "hz", "pa")
    TITLES = {0: "heart and breath", 1: "look in on", 2: "whole patient", 3: "the bay", 4: "body layers", 5: "samples", 6: "care today", 9: "guest comfort", 11: "heart and breath", 12: "helping arms", 13: "brain activity"}

    def __init__(self):
        cp.np_, self.Image, self.rng = np, Image, np.random.default_rng(21)
        sheet = Image.new("RGB", SHEET)
        self.w, self.s = W, 1300
        for k, (x, y, w, h) in RECTS.items():
            self.page = k
            self.im = Image.new("RGB", (round(self.w * self.s), self.s), BACK)
            self.d = ImageDraw.Draw(self.im)
            getattr(self, f"p{k}")()
            glow = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(self.s / 420)).resize(self.im.size, Image.BICUBIC)
            a = np.asarray(self.im, float) + .30 * np.clip(np.asarray(glow, float) - BACK, 0, None)
            sheet.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), (x, y))
        x, y, w, h = DAYLIGHT
        sheet.paste(daylight(w, h), (x, y))
        sheet.save(os.path.join(HERE, "medical_pictures.jpg"), quality=74, subsampling=0)

    # ---------------------------------------------------------------- what several pictures share
    def person(self, at, tone=(20, 58, 118), edge=ICE, inside=True, heart=GOLD):
        """A person seen from the front. at(across, down) places a point of the figure; both in shares of its height."""
        shape = lambda pts, c, e, w=.0026: self.poly([at(*p) for p in smooth(pts)], c, e, w)     # noqa: E731
        head = [(.040 * math.sin(t), .063 - .060 * math.cos(t) + .004 * math.cos(2 * t)) for t in np.linspace(0, math.tau, 24, endpoint=False)]
        for s in (-1, 1):
            shape([(s * x, y) for x, y in ARM], tone, edge)
        shape(TRUNK + [(-x, y) for x, y in reversed(TRUNK[1:-1])], tone, edge)
        shape(head, tone, edge)
        if not inside:
            return
        go = lambda pts, c, w=.002: self.line([at(*p) for p in smooth(pts, 5, False)], c, w)     # noqa: E731
        for k in range(19):                      # spine
            y = .150 + k * .0178
            go([(-.0085, y), (.0085, y)], ICE, .0032)
        for k in range(8):                       # ribs
            y, r = .185 + k * .0155, .058 + .018 * math.sin(math.pi * (k + 1.2) / 9)
            for s in (-1, 1):
                go([(s * .008, y), (s * r * .7, y - .004), (s * r, y + .012), (s * r * .72, y + .026), (s * .012, y + .022)], SKY, .0016)
        for s in (-1, 1):
            go([(s * .010, .478), (s * .045, .452), (s * .070, .470), (s * .062, .500), (s * .030, .512), (s * .008, .520)], SKY, .002)          # pelvis
            for bone in ([(s * .072, .505), (s * .064, .60), (s * .047, .722)], [(s * .045, .742), (s * .046, .84), (s * .034, .940)], [(s * .114, .200), (s * .127, .28), (s * .134, .350)], [(s * .139, .365), (s * .150, .42), (s * .157, .465)]):
                go(bone, ICE, .0030)
                self.dot(*at(*bone[-1]), .0045, SKY)
            go([(0, .170), (s * .05, .172), (s * .104, .188)], ICE, .0024)                                                                       # collar bone
            for path in ([(0, .232), (s * .04, .205), (s * .100, .205), (s * .122, .30), (s * .144, .42), (s * .158, .50)], [(0, .38), (s * .012, .470), (s * .058, .54), (s * .056, .70), (s * .052, .82), (s * .036, .95)]):
                go(path, (130, 86, 48), .0018)
        go([(0, .232), (.004, .30), (0, .38)], (130, 86, 48), .0026)
        x, y = at(.012, .232)
        self.dot(x, y, .0105, heart)
        self.arc(x, y, .021, c=heart, w=.0022)

    def beat(self, y, h, c, x0, x1, n=7, kind="heart", w=.0034):
        """One line of a watch over a patient: heart, breath or pressure."""
        x = np.linspace(0, n, 900)
        t = x % 1
        g = lambda m, s, a: a * np.exp(-((t - m) / s) ** 2)     # noqa: E731
        v = {"heart": g(.22, .030, .14) + g(.355, .010, -.12) + g(.385, .012, 1.0) + g(.418, .012, -.26) + g(.62, .050, .24),
             "pressure": g(.30, .085, .8) + g(.47, .06, .32) + g(.62, .11, .20) - .35, "breath": .55 * np.sin(x * math.tau * .36) + .06 * np.sin(x * 5)}[kind]
        self.line(list(zip(x0 + (x1 - x0) * x / n, y - h * v)), c, w)

    # ---------------------------------------------------------------- the pictures
    def vitals(self, seed, mild):
        self.frame()
        self.rng = np.random.default_rng(seed)
        for k, (kind, c, y, h) in enumerate((("heart", ICE, .250, .105), ("pressure", GOLD if mild else SKY, .455, .075), ("breath", SKY, .640, .055))):
            self.grid(.20, y - .085, 1.62, y + .085, .0425)
            self.beat(y + (.02 if k == 0 else 0), h, c, .20, 1.62, 6 + seed % 3, kind)
            self.words(.035, y - .075, .13, c=ICE, h=.018)
            self.number(.035, y - .025, .036, c)
            self.words(.035, y + .045, .12, h=.013)
        for k in range(6):                       # a day in small bars
            x = .04 + k * .268
            self.rect(x, .755, .250, .170, PANEL, MID, t=.0018)
            self.words(x + .014, .770, .17, c=ICE, h=.016)
            for j in range(16):
                f = .025 + .055 * abs(math.sin(j * .7 + k * 1.9 + seed))
                self.rect(x + .016 + j * .0138, .905 - f, .009, f, GOLD if (k, j) == (3, 12) else SKY if j < 13 else ICE, r=.002)

    def p0(self):                                # ward bed: heart, pressure and breath
        self.vitals(4, False)

    def p1(self):                                # ward bed, someone to look in on
        self.vitals(8, True)

    def p2(self):                                # treatment bed: the whole patient, as the scanner goes over them
        self.frame()
        self.grid(.05, .13, 1.63, .92, .0395)
        at = lambda a, b: (.10 + 1.42 * b, .50 + 1.42 * a)     # noqa: E731
        for k in range(46):                      # the light of the arch and what it has just passed
            t = (k / 46) ** 2
            self.rect(.38 + k * .0062, .135, .0063, .78, tuple(int(b + (m - b) * t * .55) for b, m in zip(BACK, MID)), r=0)
        self.person(at)
        self.line([(.668, .125), (.668, .925)], ICE, .004)
        self.poly([(.655, .115), (.681, .115), (.668, .135)], ICE)
        self.tag(*at(.012, .232), .16, -.27, GOLD, .20)
        self.tag(*at(-.040, .485), .10, -.27, SKY, .18)
        self.tag(*at(.050, .720), .06, .24, SKY, .18)
        self.words(.06, .845, .26, 3)

    def p3(self):                                # desk: the whole bay, bed by bed
        self.frame()
        x0, y0, u = .84, .52, .046
        at = lambda x, y: (x0 - y * u, y0 - x * u)     # noqa: E731
        outline = [at(8 * math.copysign(abs(math.cos(t)) ** .4, math.cos(t)), 6.5 * math.copysign(abs(math.sin(t)) ** .4, math.sin(t))) for t in np.linspace(0, math.tau, 160, endpoint=False)]
        self.poly(outline, (9, 22, 46), ICE, .0045)
        care = [at(-3.15, -6.5), at(-3.15, -1.9), at(-3.65, -1.35), at(-7.98, -1.35)]
        self.line(care, SKY, .004)
        self.arc(*at(0, .8), .054, 90, 270, GOLD, .008)
        beds = [(6.6, y) for y in (-4.05, -1.62, .78, 3.25)] + [(-6.6, 1.05), (-6.6, 3.35), (-5.75, -4.15), (-.55, -3.35), (3.35, -4.75)]
        for k, (x, y) in enumerate(beds):
            a, b = at(x, y)
            c = GOLD if k == 1 else SKY if k in (0, 4, 7) else MID
            w, h = (.050, .098) if k < 6 else (.100, .044) if k < 8 else (.088, .110)
            self.rect(a - w / 2, b - h / 2, w, h, tuple(int(v * .35) for v in c), c, .012, .0028)
            (self.dot if c != MID else self.arc)(a, b, .010, c=ICE if c == SKY else c)
        for k, (x, y, c) in enumerate(((.05, .13, GOLD), (.05, .60, SKY), (1.30, .13, SKY), (1.30, .60, MID))):
            self.rect(x, y, .30, .20, PANEL, c, t=.002)
            self.words(x + .016, y + .020, .20, c=ICE, h=.019)
            self.number(x + .016, y + .060, .034, c if c != MID else ICE)
            self.beat(y + .160, .050, c if c != MID else SKY, x + .016, x + .284, 3, w=.0024)
        self.words(.05, .36, .28, 6)
        self.words(1.30, .36, .28, 6)

    def p4(self):                                # layers of the body, one behind the other, and the one being read
        self.frame()
        n = 640
        gy, gx = np.mgrid[-1.15:1.15:n * 1j, -1.15:1.15:n * 1j]
        r = np.random.default_rng(5)
        fine = sum(np.asarray(Image.fromarray(r.normal(size=(q, q)).astype(np.float32)).resize((n, n), Image.BICUBIC)) * .6 ** k for k, q in enumerate((9, 18, 36, 72)))

        def layer(level):
            e = np.hypot(gx, gy * 1.42)                                          # the outline of the chest
            v = np.where(e < 1, .22, 0) + np.exp(-((e - .97) / .030) ** 2) * .55
            for s in (-1, 1):                    # lungs, dark
                q = np.hypot((gx - s * .42) / (.33 - .03 * level), (gy + .04) / (.46 - .05 * level))
                v = np.where(q < 1, .07 + .05 * np.clip(fine, 0, 2), v) + np.exp(-((q - 1) / .04) ** 2) * .22
            q = np.hypot((gx - .10) / .22, (gy + .20) / .20)
            v = np.where(q < 1, .58 + .10 * fine, v)                             # heart
            q = np.hypot(gx / .115, (gy - .44) / .105)
            v = np.where(q < 1, .95, v)                                          # spine
            v = np.where(np.hypot(gx / .05, (gy - .44) / .045) < 1, .25, v)
            for a in np.linspace(.35, math.pi - .35, 7):
                for s in (-1, 1):
                    q = np.hypot(gx - .88 * math.cos(a), gy - s * .60 * math.sin(a))
                    v = np.where(q < .036, .92, v)
            return np.clip(v + .03 * fine * (e < 1), 0, 1)

        def show(level, x, y, size, edge):
            v = layer(level)[..., None]
            c = np.array(BACK) * (1 - v) + v * (np.array((62, 140, 236)) * (1 - v) + np.array((236, 246, 255)) * v)
            im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).resize((round(size * self.s),) * 2, Image.LANCZOS)
            self.im.paste(im, tuple(round(q * self.s) for q in (x, y)))
            self.rect(x, y, size, size, None, edge, .010, .0022)

        show(1, .05, .125, .79, SKY)
        for k in range(9):
            show(k * .7 - 1, .875 + k % 3 * .255, .125 + k // 3 * .270, .240, GOLD if k == 4 else MID)
        self.line([(.05 + .395, .125), (.05 + .395, .915)], (60, 96, 150), .0016)
        self.line([(.05, .125 + .395), (.05 + .79, .125 + .395)], (60, 96, 150), .0016)
        self.tag(.50, .44, .16, -.16, GOLD, .15)

    def p5(self):                                # supplies: what a sample is made of
        self.frame()
        r = np.random.default_rng(14)
        pts = [np.array((.0, .0, .0))]
        while len(pts) < 34:                     # a folded chain
            q = pts[int(r.integers(max(0, len(pts) - 3), len(pts)))] + (lambda v: v / np.linalg.norm(v))(r.normal(size=3)) * .115
            if all(np.linalg.norm(q - p) > .09 for p in pts):
                pts.append(q)
        p3 = np.array(pts) - np.mean(pts, 0)
        big = .33 / np.abs(p3[:, :2]).max()
        p3 *= big
        seen = [(.47 + 1.15 * a[0], .53 + a[1], a[2]) for a in p3]
        for i, a in enumerate(p3):
            for j in range(i):
                if np.linalg.norm(a - p3[j]) < .117 * big:
                    self.line([seen[i][:2], seen[j][:2]], MID, .005)
        for k in np.argsort(p3[:, 2]):
            x, y, z = seen[k]
            t, rad = np.clip((z + .3) / .6, .15, 1), (.019, .019, .024, .014)[k % 4]
            c = (SKY, ICE, SKY, GOLD)[k % 4]
            for q in range(7):
                f = 1 - q / 7
                self.dot(x - rad * .30 * (1 - f), y - rad * .30 * (1 - f), rad * f, tuple(int(v * t * (.42 + .58 * (1 - f))) for v in c))
        self.tag(*seen[3][:2], .14, -.12, GOLD, .16)
        self.grid(1.02, .14, 1.62, .50, .04)
        for c, s in ((SKY, 3), (GOLD, 6)):
            x = np.linspace(0, 1, 500)
            v = sum(np.exp(-((x - m) / d) ** 2) * a for m, d, a in zip(np.random.default_rng(s).uniform(.05, .95, 9), np.random.default_rng(s + 1).uniform(.006, .02, 9), np.random.default_rng(s + 2).uniform(.2, 1, 9)))
            self.line(list(zip(1.02 + .60 * x, .49 - .30 * v / v.max())), c, .003)
        for j in range(8):
            y = .555 + j * .045
            self.words(1.02, y, .18, c=ICE, h=.017)
            self.rect(1.24, y + .002, .38, .016, DEEP, r=.006)
            self.rect(1.24, y + .002, .38 * abs(math.sin(j * 1.8 + .6)), .016, GOLD if j == 5 else SKY, r=.006)

    def p6(self):                                # desk: who has which care, and when
        self.frame(False)
        for j in range(8):
            y = .125 + j * .100
            c = GOLD if j == 1 else SKY if j in (0, 4, 7) else MID
            self.rect(.03, y, 2.04, .086, PANEL, c if c != MID else None, t=.002)
            self.arc(.075, y + .043, .024, c=c, w=.004)
            self.dot(.075, y + .034, .008, c)
            self.arc(.075, y + .060, .014, 180, 360, c, .005)
            self.words(.12, y + .018, .28, c=ICE, h=.020)
            self.words(.12, y + .052, .20, h=.014)
            for k in range(24):                  # the hours of the day
                x = .46 + k * .054
                self.rect(x, y + .022, .044, .042, DEEP if (k * 7 + j * 3) % 5 else tuple(int(v * .55) for v in c), r=.006)
                if (k * 7 + j * 3) % 5 == 0:
                    self.dot(x + .022, y + .043, .007, ICE if k < 14 else SKY)
            self.beat(y + .055, .040, c if c != MID else SKY, 1.78, 2.05, 3, w=.0024)
        self.line([(.46 + 14 * .054 - .005, .115), (.46 + 14 * .054 - .005, .925)], ICE, .003)

    def p7(self):                                # touch controls beside a bed: height, back, knees, light, warmth, call
        x0, y0 = .03, .04
        for i in range(4):
            for j in range(3):
                k = j * 4 + i
                x, y, w, h = x0 + i * .515, y0 + j * .31, .495, .29
                c = GOLD if k == 11 else SKY if k in (0, 5) else MID
                self.rect(x, y, w, h, tuple(int(v * .28) for v in c), c, .022, .004)
                self.words(x + .03, y + h - .055, w - .12, c=ICE, h=.026)
                cx, cy, t = x + w / 2, y + .115, ICE
                if k < 8:                        # a small bed, and what moves
                    tilt, knee, up = ((0, 0, 1), (0, 0, -1), (.55, 0, 1), (.55, 0, -1), (0, .5, 1), (0, .5, -1), (.55, .4, 0), (0, 0, 0))[k]
                    a = (cx - .13 * math.cos(tilt), cy + .03 - .13 * math.sin(tilt))
                    self.line([a, (cx, cy + .03), (cx + .06 * math.cos(knee), cy + .03 - .06 * math.sin(knee)), (cx + .06 * math.cos(knee) + .07, cy + .03)], t, .013)
                    self.line([(cx - .02, cy + .04), (cx - .02, cy + .075)], SKY, .012)
                    self.line([(cx - .09, cy + .080), (cx + .09, cy + .080)], SKY, .008)
                    if up:
                        self.poly([(cx + .17, cy - .035 * up), (cx + .195, cy + .010 * up), (cx + .145, cy + .010 * up)], GOLD)
                elif k == 8:                     # light
                    self.dot(cx, cy, .034, GOLD)
                    for a in range(8):
                        q = a * math.tau / 8
                        self.line([(cx + .050 * math.cos(q), cy + .050 * math.sin(q)), (cx + .072 * math.cos(q), cy + .072 * math.sin(q))], GOLD, .008)
                elif k in (9, 10):               # warmer, cooler
                    for s in (-1, 0, 1):
                        self.line([(cx + s * .045 + .012 * math.sin(q * 6), cy + .06 - q * .12) for q in np.linspace(0, 1, 20)], GOLD if k == 9 else SKY, .009)
                else:                            # call
                    self.arc(cx, cy + .012, .048, 180, 360, ICE, .012)
                    self.line([(cx - .066, cy + .024), (cx + .066, cy + .024)], ICE, .012)
                    self.dot(cx, cy + .050, .013, ICE)

    def p8(self):                                # touch controls on the flat of the desk
        self.tiles(6, 4, [MID, SKY, MID, DEEP, MID, GOLD, SKY])

    def p9(self):                                # visitors' bed: air, warmth, weight and light for any kind of guest
        self.frame(False)
        for k in range(4):
            x, y, c = .28 + k * .515, .40, GOLD if k == 1 else SKY
            a = (210, 150, 95, 180)[k]
            self.arc(x, y, .205, 135, 405, DEEP, .026)
            self.arc(x, y, .205, 135, 135 + a, c, .026)
            for j in range(28):
                q = math.radians(135 + j * 10)
                self.line([(x + .168 * math.cos(q), y + .168 * math.sin(q)), (x + (.138 if j % 9 == 0 else .154) * math.cos(q), y + (.138 if j % 9 == 0 else .154) * math.sin(q))], MID, .0025)
            q = math.radians(135 + a)
            self.dot(x + .192 * math.cos(q), y + .192 * math.sin(q), .022, ICE)
            self.number(x - .080, y - .035, .060, ICE)
            self.words(x - .11, y + .150, .22, c=ICE, h=.024)
        shapes = ([(0, 0, .030, .05), (0, .075, .042, .06)], [(-.05, .05, .028, .028), (0, .045, .034, .034), (.05, .05, .028, .028), (.095, .035, .020, .02)], [(0, .055, .062, .040)],
                  [(0, .01, .024, .04), (0, .085, .024, .05), (-.05, .06, .012, .05), (.05, .06, .012, .05)], [(-.035, .06, .03, .045), (.035, .06, .03, .045)], [(0, .055, .035, .065)])
        for k, bodies in enumerate(shapes):      # which kind of body lies here
            x, c = .04 + k * .342, GOLD if k == 2 else MID
            self.rect(x, .70, .315, .22, tuple(int(v * .25) for v in c), c, .018, .003)
            for dx, dy, rx, ry in bodies:
                p = self.q((x + .085 + dx - rx, .760 + dy - ry), (x + .085 + dx + rx, .760 + dy + ry))
                self.d.ellipse(p[0] + p[1], fill=tuple(int(v * .8) for v in (GOLD if k == 2 else SKY)))
            self.words(x + .185, .73, .12, 3, c=ICE, h=.018)

    def p10(self):                               # labels for drawers, boxes and bottles, four across and eight down; see label()
        for i in range(4):
            for j in range(8):
                x, y, c = i * W / 4, j / 8, (SKY, GOLD, ICE, SKY)[(i + j * 3) % 4]
                self.d.rectangle(self.q((x, y))[0] + self.q((x + W / 4, y + 1 / 8))[0], fill=(10, 24, 48))
                self.rect(x + .012, y + .016, .070, .093, tuple(int(v * .45) for v in c), c, .012, .003)
                self.write(x + .030, y + .040, 1, .050, ICE)
                self.words(x + .105, y + .024, .37, c=ICE, h=.034)
                self.words(x + .105, y + .078, .30, h=.022)

    def p11(self):                               # care room: heart and breath, large, to read from across the bed
        self.frame()
        self.grid(.05, .13, 1.63, .60, .0393)
        self.beat(.400, .190, ICE, .05, 1.63, 5, w=.0055)
        self.beat(.545, .060, SKY, .05, 1.63, 5, "breath", .004)
        for k in range(4):
            x, c = .05 + k * .400, GOLD if k == 2 else SKY
            self.rect(x, .64, .380, .28, PANEL, c, .016, .0025)
            self.words(x + .022, .660, .24, c=ICE, h=.024)
            self.number(x + .022, .710, .085, c if k == 2 else ICE)
            self.rect(x + .022, .865, .336, .022, DEEP, r=.010)
            self.rect(x + .022, .865, .336 * (.72, .55, .84, .63)[k], .022, c, r=.010)

    def p12(self):                               # care room: the patient upright, front, with what the helping arms will do
        self.frame()
        for x, inner in ((.36, True), (.86, False)):
            self.person(lambda a, b, x=x: (x + .80 * a, .125 + .80 * b), inside=inner)
        for k, (a, b) in enumerate(((.05, .24), (-.02, .33), (.07, .62))):
            x, y = .86 + .80 * a, .125 + .80 * b
            self.arc(x, y, .024, c=GOLD, w=.0035)
            self.dot(x, y, .006, GOLD)
            self.tag(x + .024, y, .14, -.03, GOLD, .20)
        for s in (0, 1):
            self.words(1.22, .70 + s * .13, .38, 3)
        self.words(.05, .13, .16, 7)

    def p13(self):                               # desk and stand: brain activity over a head seen from above
        self.frame()
        x0, y0, r = .42, .525, .36
        self.poly([(x0 + r * .82 * math.sin(t), y0 - r * math.cos(t)) for t in np.linspace(0, math.tau, 90, endpoint=False)], (10, 28, 62), ICE, .004)
        self.line([(x0 - .035, y0 - r + .003), (x0, y0 - r - .035), (x0 + .035, y0 - r + .003)], ICE, .004)
        for s in (-1, 1):                        # folds
            for k in range(11):
                a0 = .25 + k * .25
                path = [(x0 + s * (.018 + .82 * (r - .030) * q * math.sin(a0) * .96), y0 - (r - .035) * (q * math.cos(a0)) * .97 + .012 * math.sin(q * 17 + k * 2)) for q in np.linspace(.12, .97, 26)]
                self.line(smooth(path, 3, False), MID if k % 3 else SKY, .0045)
            self.line([(x0 + s * (.012 + .78 * r * .93 * math.sin(t)), y0 - r * .93 * math.cos(t)) for t in np.linspace(.03, math.pi - .03, 60)], SKY, .0035)
        for k in range(17):
            a, q = k * 2.4, r * .84 * ((k + .5) / 17) ** .5
            x, y, c = x0 + q * .82 * math.cos(a), y0 + q * math.sin(a), GOLD if k in (5, 9) else ICE
            self.dot(x, y, .008, c)
            self.arc(x, y, .017, c=c, w=.002)
        for k in range(11):
            y = .165 + k * .072
            self.write(.86, y - .012, self.figure(3), .018, ICE)
            self.traces(y, .026, GOLD if k in (3, 7) else SKY if k % 2 else ICE, 50 + k, .94, 1.62, .0022, 1.8)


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


if __name__ == "__main__":                       # Blender reads RECTS from here, and has no Pillow
    from PIL import Image, ImageDraw, ImageFilter
    Sheet()
