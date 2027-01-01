"""python engine_pictures.py : draws what the engine room shows. build_engine_room.py runs it when a picture is missing or older than this file.

engine_pictures.jpg   the screens (RECTS, drawn 2.1 wide and 1 high) and the printed labels (LABELS), on one 4096 px sheet
engine_plasma.jpg     the light inside the core: threads that run along U. It tiles both ways
Strokes, script and colors come from console_pictures.py, so this room and the bridge speak the same language.
"""
import math
import os

import numpy as np

import console_pictures as cp
from console_pictures import BACK, DEEP, GOLD, ICE, MID, PANEL, SKY, W

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE, CW, CH = 4096, 1024, 816
CELLS = [(c, r) for r in range(5) for c in range(4) if not (c < 2 and r < 2) and not (r == 4 and c > 1)]
RECTS = {0: (0, 0, 2 * CW, 2 * CH), **{k + 1: (c * CW, r * CH, CW, CH) for k, (c, r) in enumerate(CELLS)}}      # x, y, width, height in px
NAVY, PAPER, INK, RED = (14, 34, 70), (226, 230, 232), (24, 34, 52), (172, 44, 30)
X0, Y0 = 2 * CW, 4 * CH
LABELS = {"hazard": (0, 0, 1024, 96), "flow": (0, 100, 768, 128), "heat": (0, 232, 768, 128), "power": (0, 364, 768, 128), "notice": (0, 496, 256, 320),
          "crate": (260, 496, 508, 254), "scale": (772, 100, 96, 640), "hot": (872, 100, 220, 220), "bolt": (872, 324, 220, 220), "hand": (872, 548, 220, 220),
          **{f"frame{k}": (1096 + (k % 2) * 240, 100 + k // 2 * 100, 236, 96) for k in range(8)}, **{f"tag{k}": (1096 + (k % 2) * 240, 504 + k // 2 * 76, 236, 72) for k in range(8)},
          "mask": (1580, 100, 220, 220), "wheel": (1580, 324, 460, 460), "ring": (1804, 100, 220, 220)}
LABELS = {k: (X0 + x, Y0 + y, w, h) for k, (x, y, w, h) in LABELS.items()}


class Engine(cp.Sheet):
    TITLES = {0: "the whole core", 1: "core flow", 2: "coil load", 3: "shield plates", 4: "coolant", 5: "drive cells", 6: "power supply", 7: "core heat", 8: "sensor traces", 9: "power by section",
              11: "range to contact", 14: "core level"}

    def __init__(self):
        from PIL import Image, ImageDraw, ImageFilter
        cp.np_ = np
        self.Image = Image
        self.rng = np.random.default_rng(17)
        sheet = Image.new("RGB", (SIZE, SIZE))
        for k, (x, y, w, h) in RECTS.items():
            self.page, self.w, self.s = k, W, 2000 if k == 0 else 1300
            self.im = Image.new("RGB", (round(self.w * self.s), self.s), BACK)
            self.d = ImageDraw.Draw(self.im)
            getattr(self, f"e{k}")()
            glow = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(self.s / 420)).resize(self.im.size, Image.BICUBIC)
            a = np.asarray(self.im, float) + .30 * np.clip(np.asarray(glow, float) - BACK, 0, None)
            sheet.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), (x, y))
        for name, (x, y, w, h) in LABELS.items():        # printed, so no glow; 1 is the height of the label
            self.w, self.s = w / h, 3 * h
            ground = NAVY if name.startswith(("frame", "flow", "scale")) else (96, 26, 18) if name == "heat" else (150, 108, 60) if name == "power" else PAPER
            self.im = Image.new("RGB", (3 * w, 3 * h), ground)
            self.d = ImageDraw.Draw(self.im)
            getattr(self, "l_" + name.rstrip("0123456789"))(int(name[-1]) if name[-1].isdigit() else 0)
            sheet.paste(self.im.resize((w, h), Image.LANCZOS), (x, y))
        sheet.save(os.path.join(HERE, "engine_pictures.jpg"), quality=72, subsampling=0)

    # ---------------------------------------------------------------- the core from the side, as every picture of it is drawn
    def core(self, x, y, s, w=.0035, live=True):
        """s: height of a coil's radius. The nose points left, as the desk sees it from starboard. Returns the x of the two coils."""
        a, b = x, x + 2.09 * s
        end = x + 3.0 * s
        for p, q in ((a - .60 * s, a - .10 * s), (a + .10 * s, b - .10 * s), (b + .10 * s, end)):
            self.rect(p, y - .48 * s, q - p, .96 * s, (18, 52, 112), SKY, .01, w * .7)
            if live:
                r = np.random.default_rng(int(p * 999))
                for j in range(9):
                    t = np.linspace(p + .01, q - .01, 90)
                    v = y + (-.40 + .10 * j) * s + .035 * s * np.sin(t * r.uniform(12, 40) + r.uniform(0, 6)) * np.sin((t - p) / (q - p) * math.pi)
                    self.line(list(zip(t, v)), ICE if j % 4 == 0 else SKY, w * (.8 if j % 4 == 0 else .5))
            for t in (-1, 1):                    # strakes
                self.rect(p + .02 * s, y + t * .60 * s - .025 * s, q - p - .04 * s, .05 * s, PANEL, ICE, .004, w * .6)
        nose = [(a - 1.05 * s, y), (a - .99 * s, y - .06 * s), (a - .91 * s, y - .14 * s), (a - .83 * s, y - .27 * s), (a - .775 * s, y - .44 * s), (a - .74 * s, y - .59 * s), (a - .71 * s, y - .66 * s), (a - .64 * s, y - .66 * s)]
        self.poly(nose + [(p, 2 * y - q) for p, q in reversed(nose)], PANEL, ICE, w)
        for c in (a, b):
            for t in (-1, 1):
                self.rect(c - .115 * s, y + (.82 * t - .18) * s, .23 * s, .36 * s, (60, 42, 20), GOLD, .008, w)
                for j in range(6):
                    q = c + (-.085 + .034 * j) * s
                    self.line([(q, y + (.82 * t - .14) * s), (q, y + (.82 * t + .14) * s)], GOLD, w * .5)
        return a, b, end

    def e0(self):                                # wall: the whole core with every cell, coil and strake
        self.frame(False)
        x, y, s = .50, .425, .26
        a, b, end = self.core(x, y, s, .0028)
        for c, d in ((a - .85 * s, -.10), (a, -.34), ((a + b) / 2, -.21), (b, -.34), (b + .74 * s, -.21)):
            self.line([(c, y + d * .72), (c, y - .272)], MID, .0016)
            self.words(c - .07, y - .315, .14, c=ICE, h=.015)
            self.number(c - .07, y - .292, .018, GOLD if d == -.34 else ICE)
        self.line([(end, y - .22), (end, y + .22)], GOLD, .003)
        self.rect(1.60, .115, .47, .56, PANEL, MID, t=.0018)
        for j in range(9):
            f = self.rng.uniform(.45, .95)
            self.words(1.62, .135 + j * .059, .13, c=ICE, h=.015)
            self.rect(1.77, .138 + j * .059, .21, .013, DEEP, r=.006)
            self.rect(1.77, .138 + j * .059, .21 * f, .013, GOLD if j == 5 else SKY, r=.006)
            self.write(2.05, .135 + j * .059, self.figure(3), .017, GOLD if j == 5 else ICE, right=True)
        for k in range(4):
            x0 = .04 + k * .512
            self.rect(x0, .72, .49, .205, PANEL, MID, t=.0018)
            self.words(x0 + .014, .735, .30, c=ICE, h=.018)
            self.grid(x0 + .014, .775, x0 + .476, .905, .033)
            self.traces(.84, .050, (SKY, ICE, GOLD, SKY)[k], 40 + k, x0 + .014, x0 + .476, .0024, .4 + .25 * k)

    def e1(self):                                # control desk: the core, large, with its flow
        self.frame()
        a, b, _ = self.core(.55, .50, .335)
        for c, g in ((a, 0), (b, 1)):
            self.tag(c, .50 - .345, .10, -.0, GOLD if g else SKY, .13)
        for k in range(7):
            self.words(.05 + k * .225, .905, .16, h=.014)

    def e2(self):                                # a coil face on: load of its twelve segments, and the light within
        self.frame()
        x0, y0 = .66, .52
        for r, c in ((.17, (20, 60, 128)), (.12, (34, 92, 176)), (.07, (90, 160, 230)), (.03, ICE)):
            self.dot(x0, y0, r, c)
        for k in range(12):
            f = (.8, .9, .7, .85, .95, .6, .75, .9, .82, .68, .88, .78)[k]
            c = GOLD if f > .92 else SKY
            t0 = 30 * k - 90
            for j in range(7):
                self.arc(x0, y0, .24 + j * .018, t0 + 2, t0 + 28, c if j < f * 7 else DEEP, .012)
            q = math.radians(t0 + 15)
            self.write(x0 + .395 * math.cos(q) - .022, y0 + .395 * math.sin(q) - .010, self.figure(3), .020, GOLD if f > .92 else ICE)
        for r in (.19, .372):
            self.arc(x0, y0, r, c=ICE, w=.0022)
        for k in range(6):                       # the strakes
            self.arc(x0, y0, .205, 60 * k - 13, 60 * k + 13, ICE, .010)
        for k in range(5):
            self.rect(1.16, .135 + k * .158, .45, .138, PANEL, MID, t=.0018)
            self.words(1.175, .150 + k * .158, .28, c=ICE, h=.017)
            self.grid(1.175, .185 + k * .158, 1.595, .262 + k * .158, .026)
            self.traces(.223 + k * .158, .032, GOLD if k == 2 else SKY, 60 + k, 1.175, 1.595, .0028, .5)

    def e3(self):                                # shield and strakes: where the plates stand
        self.frame()
        for i, x0 in enumerate((.43, 1.19)):
            y0, r = .47, .25
            self.dot(x0, y0, .15, (24, 70, 150) if i == 0 else (14, 26, 50))
            self.dot(x0, y0, .10, (80, 150, 230) if i == 0 else (24, 48, 90))
            for k in range(6):
                self.arc(x0, y0, r + .055, 60 * k - 13, 60 * k + 13, ICE, .026)
                off = 0 if i == 0 else 30
                self.arc(x0, y0, r, 60 * k - 17 + off, 60 * k + 17 + off, SKY if i == 0 else GOLD, .018)
            self.arc(x0, y0, r + .10, c=MID, w=.0018)
            for a in range(0, 360, 10):
                q = math.radians(a)
                self.line([(x0 + (r + .10) * math.cos(q), y0 + (r + .10) * math.sin(q)), (x0 + (r + (.112 if a % 30 else .122)) * math.cos(q), y0 + (r + (.112 if a % 30 else .122)) * math.sin(q))], ICE, .0018)
            self.words(x0 - .16, .855, .32, 2, ICE if i == 0 else GOLD, .018)
        self.line([(.745, .47), (.875, .47)], GOLD, .005)
        self.poly([(.875, .45), (.905, .47), (.875, .49)], GOLD)

    def e4(self):                                # coolant: tanks, pump, header and the two coils
        self.frame()
        self.line([(.12, .24), (1.52, .24)], SKY, .012)
        self.line([(.12, .30), (1.52, .30)], MID, .006)
        for k in range(3):
            x = .22 + k * .26
            f = (.82, .74, .55)[k]
            self.line([(x + .07, .24), (x + .07, .44)], SKY, .008)
            self.poly([(x + .045, .33), (x + .095, .37), (x + .095, .33), (x + .045, .37)], ICE)
            self.rect(x, .44, .14, .34, PANEL, ICE, .05, .003)
            self.rect(x + .010, .45 + .32 * (1 - f), .12, .32 * f, (24, 70, 150), r=.04)
            self.words(x, .80, .15, c=ICE, h=.017)
            self.number(x, .83, .022)
        self.arc(1.08, .60, .065, c=ICE, w=.004)
        self.poly([(1.045, .56), (1.142, .60), (1.045, .64)], SKY)
        self.line([(1.08, .24), (1.08, .535)], SKY, .008)
        self.line([(1.08, .665), (1.08, .74), (.92, .74)], SKY, .008)
        for k, x in enumerate((1.33, 1.52)):
            self.line([(x, .24), (x, .44)], SKY, .008)
            for j in range(5):
                self.arc(x, .56, .025 + j * .015, c=GOLD if j % 2 else MID, w=.005)
            self.words(x - .07, .70, .15, c=GOLD if k else ICE, h=.017)
            self.number(x - .07, .73, .022, GOLD if k else ICE)
        for x in np.arange(.16, 1.5, .11):
            self.poly([(x, .232), (x + .016, .24), (x, .248)], BACK)

    def e5(self):                                # nine cells and their flow, as the bridge shows them
        self.p5()

    def e6(self):                                # power: from two coils to everything that lives on them
        self.frame()
        for i, y in enumerate((.30, .72)):
            for j in range(4):
                self.arc(.14, y, .030 + j * .020, c=GOLD if j % 2 else SKY, w=.006)
            self.words(.06, y + .115, .17, c=ICE, h=.016)
            for q in (-1, 0, 1):
                self.line([(.23, y + q * .022), (.50, y + q * .022), (.50 + .05, .51 + (i - .5) * .10 + q * .022), (.66, .51 + (i - .5) * .10 + q * .022)], GOLD, .0035)
        self.rect(.66, .20, .10, .62, (36, 30, 22), GOLD, .01, .003)
        for k in range(9):
            y = .165 + k * .0885
            f = self.rng.uniform(.3, .95)
            self.line([(.76, .235 + k * .069), (.86, y + .02), (.95, y + .02)], SKY if k != 4 else GOLD, .0028)
            self.rect(.95, y - .012, .66, .066, PANEL, MID if k != 4 else GOLD, t=.0018)
            self.words(.965, y, .20, c=ICE, h=.016)
            for j in range(20):
                self.rect(1.19 + j * .0155, y + .004, .011, .034, (GOLD if k == 4 else SKY) if j < f * 20 else DEEP, r=.002)
            self.write(1.595, y + .010, self.figure(3), .020, ICE, right=True)

    def e7(self):                                # heat along the core
        self.frame()
        n = 700
        x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, n // 3))
        v = .30 + .50 * np.exp(-((x - .22) / .07) ** 2) + .62 * np.exp(-((x - .78) / .08) ** 2)
        v = v * np.exp(-(y / (.55 + .25 * v)) ** 2) + .02 * np.sin(x * 90) * np.sin(y * 14)
        stops = np.array([(5, 10, 21), (18, 44, 100), (40, 100, 200), (190, 170, 170), (255, 186, 96), (255, 236, 200)], float)
        t = np.clip(v * 1.15, 0, 1) * 5
        i = np.clip(t.astype(int), 0, 4)
        px = stops[i] + (stops[i + 1] - stops[i]) * (t - i)[..., None]
        band = (np.abs((t * 1.6) % 1 - .5) > .47)[..., None]
        px = np.where(band, px * .6, px)
        px = self.Image.fromarray(px.astype(np.uint8)).resize((round(1.55 * self.s), round(.42 * self.s)), self.Image.BICUBIC)
        self.im.paste(px, tuple(round(q * self.s) for q in (.06, .13)))
        self.rect(.06, .13, 1.55, .42, None, SKY, .004, .002)
        for p in (.22, .78):
            self.line([(.06 + 1.55 * p, .11), (.06 + 1.55 * p, .57)], GOLD, .002)
            self.words(.07 + 1.55 * p, .565, .15, c=GOLD, h=.016)
        self.grid(.06, .62, 1.61, .92, .05)
        self.traces(.74, .09, ICE, 71, .06, 1.61, .003, .6)
        self.traces(.82, .07, GOLD, 72, .06, 1.61, .003, .35)

    def e8(self):
        self.p2()

    def e9(self):
        self.p3()

    def e10(self):
        self.p11()

    def e11(self):
        self.p12()

    def e12(self):
        self.p14()

    def e13(self):
        self.p15()

    def e14(self):                               # hand meters and small panels: one reading and its trace
        self.frame(False)
        self.words(.06, .14, .9, c=ICE, h=.05)
        self.write(.06, .25, self.figure(5), .22, ICE)
        self.write(1.02, .36, "mw", .10, SKY)
        self.grid(.06, .54, 2.04, .90, .06)
        self.traces(.72, .14, SKY, 81, .06, 2.04, .009, .4)
        self.traces(.74, .08, GOLD, 82, .06, 2.04, .006, .3)
        self.arc(1.76, .31, .15, 135, 405, DEEP, .035)
        self.arc(1.76, .31, .15, 135, 330, SKY, .035)

    # ---------------------------------------------------------------- printed labels
    def l_hazard(self, _):
        for k in range(-1, 14):
            x = k * .82
            self.poly([(x, 1), (x + .41, 1), (x + 1.41, 0), (x + 1.0, 0)], (226, 164, 60))
        px = np.asarray(self.im).copy()
        px[(px == np.array(PAPER)).all(-1)] = (26, 28, 34)
        self.im = self.Image.fromarray(px)

    def arrows(self, c):
        for k in range(3):
            x = .35 + k * .42
            self.poly([(x, .24), (x + .20, .24), (x + .44, .5), (x + .20, .76), (x, .76), (x + .24, .5)], c)
        self.words(1.95, .20, 3.7, c=c, h=.34)
        self.words(1.95, .66, 2.4, c=c, h=.18)

    def l_flow(self, _):
        self.arrows(ICE)

    def l_heat(self, _):
        self.arrows((250, 214, 180))

    def l_power(self, _):
        self.arrows((30, 24, 18))

    def l_notice(self, _):                       # how to shut the core off by hand, in three pictures
        self.rect(.02, .02, .76, .96, None, INK, .03, .008)
        self.rect(.05, .05, .70, .11, RED, r=.02)
        self.words(.08, .08, .62, c=PAPER, h=.05)
        for k in range(3):
            y = .20 + k * .255
            self.rect(.06, y, .24, .22, (206, 214, 220), INK, .02, .005)
            c = (.18, y + .11)
            if k == 0:
                self.arc(*c, .070, c=RED, w=.014)
                for a in (90, 210, 330):
                    q = math.radians(a)
                    self.line([c, (c[0] + .07 * math.cos(q), c[1] - .07 * math.sin(q))], INK, .010)
            elif k == 1:
                self.arc(*c, .060, 200, 520, RED, .014)
                self.poly([(c[0] + .035, c[1] + .015), (c[0] + .085, c[1] + .02), (c[0] + .055, c[1] + .065)], RED)
            else:
                for a in range(6):
                    self.arc(*c, .075, 60 * a - 13, 60 * a + 13, INK, .016)
                    self.arc(*c, .050, 60 * a + 13, 60 * a + 47, RED, .014)
            self.words(.33, y + .03, .40, 4, INK, .028, .048)

    def l_crate(self, _):
        self.rect(.03, .05, 1.94, .90, None, INK, .05, .016)
        self.arc(.24, .36, .13, 180, 360, INK, .04)
        self.line([(.08, .42), (.40, .42)], INK, .04)
        self.write(.52, .17, "coolant", .24, INK)
        self.words(.52, .52, 1.36, 2, INK, .075, .13)
        for k in range(46):
            if self.rng.uniform() > .4:
                self.rect(.09 + k * .0385, .78, self.rng.uniform(.010, .028), .12, INK, r=0)

    def l_scale(self, _):
        for k in range(41):
            y = .04 + k * .023
            self.line([(.0, y), (.075 if k % 10 == 0 else .05 if k % 5 == 0 else .03, y)], ICE, .003)
            if k % 10 == 0:
                self.write(.085, y - .014, str(90 - k * 2), .030, ICE)

    def sign(self, c):
        self.rect(.04, .04, .92, .92, c, None, .12)
        self.rect(.08, .08, .84, .84, None, PAPER, .10, .02)

    def l_hot(self, _):                          # heat rising from a surface
        self.sign((206, 132, 40))
        self.line([(.22, .74), (.78, .74)], INK, .06)
        for x in (.32, .5, .68):
            self.line([(x + .045 * math.sin(t * 7), .64 - .40 * t) for t in np.linspace(0, 1, 30)], INK, .05)

    def l_bolt(self, _):
        self.sign((206, 132, 40))
        self.poly([(.58, .18), (.30, .54), (.47, .54), (.40, .82), (.70, .43), (.53, .43)], INK)

    def l_hand(self, _):                         # keep hands clear of what turns
        self.sign((206, 132, 40))
        for a in range(6):
            q = math.radians(60 * a)
            self.poly([(.5 + r * math.cos(q + o), .5 + r * math.sin(q + o)) for r, o in ((.10, -.4), (.32, -.05), (.32, .32), (.10, .4))], INK)
        self.arc(.5, .5, .36, 200, 320, INK, .035)

    def l_mask(self, _):
        self.sign((30, 92, 150))
        self.dot(.5, .42, .20, PAPER)
        self.dot(.5, .60, .13, PAPER)
        self.rect(.36, .33, .28, .14, (30, 92, 150), r=.06)
        for x in (.30, .70):
            self.dot(x, .68, .085, PAPER)

    def l_ring(self, _):                         # the emblem's arc over a line
        self.sign((14, 34, 70))
        self.arc(.5, .56, .24, 180, 360, GOLD, .06)
        self.line([(.24, .66), (.76, .66)], GOLD, .06)

    def l_wheel(self, _):                        # dial round the shut-off wheel: from open to closed
        self.dot(.5, .5, .49, INK)
        self.arc(.5, .5, .43, 150, 270, (74, 156, 255), .045)
        self.arc(.5, .5, .43, 270, 390, (214, 60, 36), .045)
        for a in range(150, 391, 8):
            q = math.radians(a)
            self.line([(.5 + .33 * math.cos(q), .5 + .33 * math.sin(q)), (.5 + .38 * math.cos(q), .5 + .38 * math.sin(q))], PAPER, .008)
        self.write(.17, .68, "open", .05, ICE)
        self.write(.68, .68, "shut", .05, (240, 150, 130))

    def l_frame(self, k):
        self.rect(.04, .08, 2.38, .84, None, ICE, .10, .03)
        self.arc(.34, .56, .20, 180, 360, GOLD, .06)
        self.line([(.10, .66), (.58, .66)], GOLD, .06)
        self.write(.80, .26, "core", .48, ICE)

    def l_tag(self, k):
        c = (INK, (20, 66, 130), RED, INK)[k % 4]
        self.rect(.06, .12, .10, .76, c, r=.03)
        self.words(.30, .18, 2.8, c=c, h=.30)
        self.words(.30, .62, 2.1, c=c, h=.17)


def plasma(n=1024):
    from PIL import Image
    rng = np.random.default_rng(29)
    f = np.fft.fftfreq(n, 1 / n)
    fx, fy = np.meshgrid(f, f)

    def grain(lx, ly):
        w = np.fft.fft2(rng.normal(size=(n, n))) * np.exp(-2 * math.pi ** 2 * ((fx * lx / 2.5) ** 2 + (fy * ly / 2.5) ** 2))
        h = np.fft.ifft2(w).real
        return h / h.std()
    y, x = np.mgrid[0:n, 0:n]
    v = 0
    warp = grain(.30, .16) * 30 + grain(.10, .05) * 8
    for lx, ly, k, sharp in ((.55, .060, 1.0, 9), (.40, .030, .75, 8), (.25, .016, .45, 6)):       # bright threads where noise crosses zero
        g, low = grain(lx, ly), np.floor(warp).astype(int)
        g = g[(y + low) % n, x] * (1 - warp + low) + g[(y + low + 1) % n, x] * (warp - low)
        v = v + k * np.exp(-np.abs(g) * sharp) * np.clip(.6 + .5 * grain(.35, .2), .1, 1.6)
    haze = np.clip(.5 + .25 * grain(.4, .22) + .12 * grain(.14, .07), 0, 1.2)
    c = haze[..., None] * np.array((.012, .085, .50)) + np.clip(v, 0, 1.5)[..., None] * np.array((.07, .30, .80)) + np.clip(v - .75, 0, 1)[..., None] * np.array((.55, .60, .35))
    px = np.clip(c, 0, 1) ** (1 / 2.2) * 255
    Image.fromarray(px.astype(np.uint8)).save(os.path.join(HERE, "engine_plasma.jpg"), quality=86, subsampling=0)


if __name__ == "__main__":
    Engine()
    plasma()
