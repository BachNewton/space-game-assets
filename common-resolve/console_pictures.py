"""python console_pictures.py : draws the bridge's screens on one sheet, console_pictures.jpg (4096 px, about 1.7 px per mm on a console).

Ordinary Python with Pillow; build_bridge.py runs it when the sheet is missing or older than this file. Pictures are drawn 2.1 wide
and 1 high, the shape of a console screen; number 0, the plot table's chart, is square. RECTS says where each one lies.
Writing is real words and figures in the human alphabet, ui/fonts/scripts/human.ttf, as on goods, crates and the game's own screens. Sapphire and ice, with gold for what needs a look.
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE, CW, CH, W = 4096, 1024, 816, 2.1
CELLS = [(c, r) for r in range(5) for c in range(4) if not (c < 2 and r < 2)]
RECTS = {0: (0, 0, 2 * CW, 2 * CH), **{k + 1: (c * CW, r * CH, CW, CH) for k, (c, r) in enumerate(CELLS)}}      # x, y, width, height in px
ICE, SKY, MID, DEEP, GOLD, BACK = (206, 232, 255), (74, 156, 255), (38, 92, 176), (16, 40, 84), (255, 184, 92), (5, 10, 21)
PANEL = (9, 20, 42)
FONT, CAP = os.path.join(HERE, "..", "ui", "fonts", "scripts", "human.ttf"), .70      # CAP: how high its signs are, as a part of the font's size
STEP = .78                                       # from one sign to the next, as a part of their height: their foot lines just don't touch
FONTS = {}


class Sheet:
    WORDS = ("to of on in at no up by", "air ion arc run low set bay fed aft sum", "hull deck flow heat coil mass rate load fore port feed lock", "power level field range drift phase ready spare cargo course",
             "shield stable sensor supply normal signal steady", "reserve primary channel section station current cooling heading")
    TITLES = {1: "ship systems", 2: "sensor traces", 3: "power by section", 4: "space around us", 5: "drive cells", 6: "carrier wave", 7: "world survey", 8: "spectrum", 9: "attitude and speed", 10: "system course",
              12: "range to contact", 13: "docking guide", 16: "shields"}
    UNITS = ("km", "kg", "kn", "mw", "kv", "pa", "hz")
    page = None

    def __init__(self):
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        global np_
        np_ = np
        self.Image = Image
        self.rng = np.random.default_rng(3)
        sheet = Image.new("RGB", (SIZE, SIZE))
        for k, (x, y, w, h) in RECTS.items():
            self.page, self.w = k, 1.0 if k == 0 else W
            self.s = 3200 if k == 0 else 1300
            self.im = Image.new("RGB", (round(self.w * self.s), self.s), BACK)
            self.d = ImageDraw.Draw(self.im)
            getattr(self, f"p{k}")()
            glow = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(self.s / 420)).resize(self.im.size, Image.BICUBIC)
            a = np.asarray(self.im, float) + .30 * np.clip(np.asarray(glow, float) - BACK, 0, None)
            sheet.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), (x, y))
        sheet.save(os.path.join(HERE, "console_pictures.jpg"), quality=83, subsampling=0)

    # ---------------------------------------------------------------- strokes; x runs 0 to w, y 0 (top) to 1
    def q(self, *p):
        return [tuple(v * self.s for v in a) for a in p]

    def line(self, pts, c=SKY, w=.0035):
        self.d.line(self.q(*pts), fill=c, width=max(1, round(w * self.s)), joint="curve")

    def arc(self, x, y, r, a0=0, a1=360, c=SKY, w=.0035):
        self.d.arc(self.q((x - r, y - r))[0] + self.q((x + r, y + r))[0], a0, a1, fill=c, width=max(1, round(w * self.s)))

    def dot(self, x, y, r, c=ICE):
        self.d.ellipse(self.q((x - r, y - r))[0] + self.q((x + r, y + r))[0], fill=c)

    def rect(self, x, y, w, h, c=None, edge=None, r=.012, t=.0025):
        self.d.rounded_rectangle(self.q((x, y))[0] + self.q((x + w, y + h))[0], radius=min(r, w / 2, h / 2) * self.s, fill=c, outline=edge, width=max(1, round(t * self.s)))

    def poly(self, pts, c=None, edge=None, w=.0035):
        self.d.polygon(self.q(*pts), fill=c)
        if edge:
            self.line(list(pts) + [pts[0]], edge, w)

    def write(self, x, y, text, h=.022, c=MID, right=False):
        """One word, h high: a text, or the number of signs for any word of that length."""
        if not isinstance(text, str):
            known = [w for row in self.WORDS for w in row.split() if len(w) == text]
            text = known[int(self.rng.integers(len(known)))] if known else self.figure(text)
        step, font = h * STEP, self.font(h)
        if right:
            x -= len(text) * step
        for sign in text:
            self.d.text(((x + step / 2) * self.s, (y + h) * self.s), sign, font=font, fill=c, anchor="ms")
            x += step
        return x

    def font(self, h):
        from PIL import ImageFont
        size = max(4, round(h * self.s / CAP))
        if size not in FONTS:
            FONTS[size] = ImageFont.truetype(FONT, size)
        return FONTS[size]

    def figure(self, n):
        """A number of n digits."""
        return "".join(str(int(self.rng.integers(1 if k == 0 else 0, 10))) for k in range(n))

    def words(self, x, y, w, rows=1, c=MID, h=.018, gap=None):
        """Lines of writing, w wide. rows: how many, or a text for one line."""
        if isinstance(rows, str):
            for word in rows.split():
                x = self.write(x, y, word, h, c) + h * .5
            return
        for k in range(rows):
            at, end = x, x + w * (1 if k < rows - 1 or rows == 1 else self.rng.uniform(.4, .9))
            while end - at > h * 1.6:
                n = min(int(self.rng.integers(2, 8)), int((end - at) / (h * STEP)))
                at = self.write(at, y + k * (gap or h * 1.75), n, h, c) + h * .5

    def number(self, x, y, h=.03, c=ICE):
        """A reading: large figures with a small unit behind them."""
        self.write(self.write(x, y, self.figure(3), h, c) + h * .2, y + h * .45, self.UNITS[int(self.rng.integers(len(self.UNITS)))], h * .55, MID)

    def frame(self, side=True):
        """Title, a scale along the foot and the column of readings that every working screen shares."""
        self.arc(.055, .060, .020, 180, 360, GOLD, .006)
        self.line([(.030, .070), (.080, .070)], GOLD, .006)
        self.words(.105, .035, .46, self.TITLES.get(self.page, 1), ICE, .032)
        self.words(self.w - .42, .043, .39, h=.020)
        self.line([(.03, .092), (self.w - .03, .092)], MID, .0025)
        for k in range(61):
            x = .03 + k * (self.w - .06) / 60
            self.line([(x, .972), (x, .957 if k % 5 else .943)], MID, .0018)
        if side:
            x = self.w - .42
            for k in range(5):
                y = .125 + k * .16
                self.rect(x, y, .39, .140, PANEL, MID if k != 3 else GOLD, t=.0018)
                self.words(x + .018, y + .016, .22, h=.017)
                f = self.rng.uniform(.3, .95)
                self.number(x + .018, y + .050, c=ICE if k != 3 else GOLD)
                self.rect(x + .018, y + .106, .354, .014, DEEP, r=.007)
                self.rect(x + .018, y + .106, .354 * f, .014, GOLD if k == 3 else SKY, r=.007)
                self.arc(x + .335, y + .055, .030, 135, 405, DEEP, .006)
                self.arc(x + .335, y + .055, .030, 135, 135 + 270 * f, ICE if k != 3 else GOLD, .006)

    def grid(self, x0, y0, x1, y1, step=.08):
        for x in np_.arange(x0, x1 + .001, step):
            self.line([(x, y0), (x, y1)], DEEP, .0015)
        for y in np_.arange(y0, y1 + .001, step):
            self.line([(x0, y), (x1, y)], DEEP, .0015)

    def ship(self, x, y, s, c=DEEP, edge=ICE, w=.0035):
        top = [(.075, -1), (.19, -.75), (.29, -.5), (.375, -.2), (.42, .1), (.42, .25), (.40, .6), (.33, 1), (.19, 1), (.16, .75), (.12, .3), (.05, .08), (0, .03)]
        self.poly([(x + s * a, y + s * b) for a, b in top] + [(x - s * a, y + s * b) for a, b in reversed(top)], c, edge, w)

    def tag(self, x, y, dx, dy, c=SKY, w=.10):
        """A thin line from a point to its label."""
        s = 1 if dx > 0 else -1
        self.line([(x, y), (x + dx, y + dy), (x + dx + s * w, y + dy)], c, .002)
        self.words(min(x + dx, x + dx + s * w) + .006, y + dy - .026, w - .01, c=ICE, h=.015)
        self.words(min(x + dx, x + dx + s * w) + .006, y + dy + .009, w - .01, c=MID, h=.013)

    # ---------------------------------------------------------------- the pictures
    def p0(self):                                # plot table: star chart with the ship's course
        c, rng = .5, self.rng
        for r in (.10, .19, .28, .37, .455):
            self.arc(c, c, r, c=MID if r < .45 else SKY, w=.0012)
            self.words(c + .006, c - r + .004, .05, h=.007)
        for a in range(0, 360, 2):
            t = math.radians(a)
            r0 = .455 - (.004 if a % 10 else .010 if a % 30 else .018)
            self.line([(c + r0 * math.cos(t), c + r0 * math.sin(t)), (c + .455 * math.cos(t), c + .455 * math.sin(t))], SKY, .0009)
        for a in range(0, 180, 30):
            t = math.radians(a)
            self.line([(c - .455 * math.cos(t), c - .455 * math.sin(t)), (c + .455 * math.cos(t), c + .455 * math.sin(t))], DEEP, .0008)
        size = self.im.width                     # two nebulae: soft clouds of light
        yy, xx = np_.mgrid[0:size, 0:size] / size
        cloud = sum(np_.asarray(self.Image.fromarray(rng.normal(size=(n, n)).astype(np_.float32)).resize((size, size), self.Image.BICUBIC)) * .6 ** k for k, n in enumerate((7, 14, 28, 56, 112)))
        a = np_.asarray(self.im, float)
        for (x, y), (rx, ry), turn, tone in (((.30, .36), (.13, .075), .5, (26, 84, 190)), ((.67, .70), (.11, .07), -.6, (120, 74, 150))):
            u, v = (xx - x) * math.cos(turn) + (yy - y) * math.sin(turn), (yy - y) * math.cos(turn) - (xx - x) * math.sin(turn)
            fall = np_.exp(-(u / rx) ** 2 - (v / ry) ** 2) * np_.clip(.55 + .38 * cloud, 0, 1.6)
            a = a + fall[..., None] ** 1.3 * np_.array(tone)
        self.im.paste(self.Image.fromarray(np_.clip(a, 0, 255).astype(np_.uint8)))
        for _ in range(900):
            a, r = rng.uniform(0, math.tau), .45 * rng.uniform() ** .5
            m = rng.uniform() ** 6
            self.dot(c + r * math.cos(a), c + r * math.sin(a), .0006 + .0032 * m, tuple(int(v * (.35 + .65 * m)) for v in ((ICE, ICE, (150, 190, 255), GOLD)[rng.integers(4)])))
        for a, r in ((.6, .22), (2.2, .33), (3.7, .17), (5.1, .36), (4.4, .30), (1.4, .40), (2.9, .24), (5.8, .31), (3.3, .38)):
            x, y = c + r * math.cos(a), c + r * math.sin(a)
            self.dot(x, y, .0042)
            self.arc(x, y, .010, c=SKY, w=.0010)
            self.arc(x, y, .015, 200, 290, SKY, .0010)
            self.words(x + .020, y - .010, .055, c=ICE, h=.0085)
            self.words(x + .020, y + .003, .045, c=MID, h=.0065)
        course = [(.5 + .30 * t, .5 - .27 * t ** 2 + .05 * math.sin(3 * t)) for t in np_.linspace(0, 1, 60)]
        self.line(course, GOLD, .0022)
        for k, p in enumerate(course[::10]):
            self.dot(*p, .0038, GOLD)
            self.words(p[0] + .008, p[1] + .008, .03, c=GOLD, h=.0065)
        self.arc(*course[-1], .018, c=GOLD, w=.0018)
        self.arc(*course[-1], .025, 20, 160, GOLD, .0012)
        self.ship(c, c, .016, ICE, ICE, .0008)
        for r in (.1, .28):                      # how far a day and a week carry the ship
            self.arc(c, c, r, 300, 345, GOLD, .0022)

    def p1(self):                                # operations, engineering: plan of the ship with its systems
        self.frame()
        self.grid(.05, .12, 1.63, .92)
        self.ship(.84, .52, .38, w=.0045)
        for y in np_.linspace(-.7, .85, 7):      # compartments
            h = .38 * (.10 + .30 * min(1, (y + 1) * .8))
            self.line([(.84 - h * .9, .52 + .38 * y), (.84 + h * .9, .52 + .38 * y)], MID, .0016)
        for k, y in enumerate(np_.linspace(.24, .84, 9)):
            for s in (-1, 1):
                self.dot(.84 + s * .07, y, .0065, GOLD if (k, s) == (5, 1) else SKY)
        for s in (-1, 1):
            for k, y in enumerate((.20, .38, .56, .74)):
                x = .84 + s * .56
                g = (s, k) == (1, 2)
                self.line([(.84 + s * .07, y + .06), (.84 + s * .32, y), (x - s * .17, y)], GOLD if g else MID, .002)
                self.rect(x - .17, y - .062, .34, .124, PANEL, GOLD if g else SKY, t=.002)
                self.words(x - .155, y - .046, .22, c=ICE, h=.018)
                self.number(x - .155, y + .006, .028, GOLD if g else ICE)
                for j in range(8):
                    self.rect(x + .035 + j * .015, y + .010, .010, .030, SKY if j < 5 + k % 3 else DEEP, r=.002)

    def traces(self, y, h, c, seed, x0=.16, x1=1.62, w=.003, wild=1.0):
        r = np_.random.default_rng(seed)
        x = np_.linspace(x0, x1, 700)
        v = sum(r.uniform(.2, 1) / (k + 1) ** .6 * np_.sin(x * (3 + 6.5 * k) + r.uniform(0, 6)) for k in range(int(9 * wild) + 1))
        self.line(list(zip(x, y - h * v / np_.abs(v).max())), c, w)

    def p2(self):                                # layered traces: what the sensors or the drive record over time
        self.frame()
        for k, c in enumerate((SKY, ICE, GOLD, SKY)):
            y = .215 + k * .200
            self.grid(.16, y - .08, 1.62, y + .08, .04)
            self.traces(y, .070, c, 10 + k, wild=.5 + .5 * k)
            self.words(.035, y - .07, .10, c=ICE, h=.017)
            self.number(.035, y - .015, .024, c)
            for j in range(5):
                self.words(.035, y + .04, .10, h=.013)

    def p3(self):                                # operations: power given to each section
        self.frame()
        for j in range(8):
            y = .86 - j * .088
            self.line([(.10, y), (1.63, y)], DEEP, .0015)
            self.write(.035, y - .01, 2, .017)
        for k in range(20):
            h = .14 + .60 * abs(math.sin(k * 1.7 + .6)) * (.6 + .4 * math.cos(k * .4))
            x = .115 + k * .076
            for j in range(28):
                on = j < h / .0245
                self.rect(x, .845 - j * .0245, .054, .0175, (GOLD if j > 22 else SKY if j % 5 else ICE) if on else (9, 22, 46), r=.003)
            self.write(x, .885, 3, .018, ICE if k % 5 == 0 else MID)
        self.line([(.10, .306), (1.63, .306)], GOLD, .002)

    def p4(self):                                # tactical, command: space around the ship
        self.frame()
        x0, y0 = .84, .52
        for a in range(75):                      # a sweep that fades
            self.d.pieslice(self.q((x0 - .38, y0 - .38))[0] + self.q((x0 + .38, y0 + .38))[0], -105 + a, -103.6 + a, fill=tuple(int(b + (m - b) * (a / 75) ** 1.5 * .7) for b, m in zip(BACK, MID)))
        for r in (.095, .19, .285, .38):
            self.arc(x0, y0, r, c=SKY, w=.0018)
            self.words(x0 + .008, y0 - r + .006, .05, h=.012)
        for a in range(0, 360, 5):
            t = math.radians(a)
            r1 = .388 if a % 10 else .396 if a % 30 else .408
            self.line([(x0 + .38 * math.cos(t), y0 + .38 * math.sin(t)), (x0 + r1 * math.cos(t), y0 + r1 * math.sin(t))], ICE, .0016)
        for x, y, c, d in ((1.00, .30, GOLD, .12), (.62, .44, ICE, -.12), (.93, .76, ICE, .12), (1.09, .60, GOLD, .10), (.70, .70, SKY, -.12)):
            tail = [(x - .012 * k, y + .010 * k) for k in range(1, 7)]
            for k, p in enumerate(tail):
                self.dot(*p, .003 - .0003 * k, c)
            self.poly([(x, y - .015), (x + .012, y + .010), (x, y + .004), (x - .012, y + .010)], c)
            self.arc(x, y, .024, c=c, w=.0016)
            self.tag(x + (.017 if d > 0 else -.017), y - .017, d * .5, -.045, c, .13)
        self.ship(x0, y0, .042, ICE, ICE, .001)
        for s in (0, 1):
            self.words(.04, .14 + s * .60, .30, 6)

    def p5(self):                                # engineering: nine drive cells and their flow
        self.frame()
        for k in range(9):
            x = .09 + k * .172
            f = .45 + .4 * abs(math.sin(k * 1.3))
            g = k == 6
            self.words(x, .125, .12, c=GOLD if g else ICE, h=.018)
            self.rect(x, .16, .125, .44, PANEL, GOLD if g else SKY, .03, .0025)
            self.rect(x + .016, .176 + .408 * (1 - f), .093, .408 * f, (58, 44, 26) if g else (22, 58, 118), r=.018)
            for j in range(15):
                y = .19 + j * .027
                self.line([(x + .026, y), (x + .026 + (.073 if j % 5 == 0 else .03), y)], (GOLD if g else ICE) if j / 15 > 1 - f else DEEP, .0022)
            self.number(x, .618, .024, GOLD if g else ICE)
            c = GOLD if g else MID
            self.line([(x + .0625, .655), (x + .0625, .69 + .013 * k), (.70 + .035 * k, .69 + .013 * k), (.70 + .035 * k, .845)], c, .0025)
        self.rect(.64, .845, .40, .075, (22, 58, 118), ICE)
        self.words(.665, .868, .34, c=ICE, h=.024)
        for s in (0, 1):
            self.words(.09 + s * 1.05, .84, .42, 3)

    def p6(self):                                # communications: a carrier wave and its source
        self.frame()
        for k in range(10):
            self.arc(.12, .52, .06 + k * .042, -46, 46, SKY if k % 2 else MID, .0045 - .0003 * k)
        self.dot(.12, .52, .018)
        self.words(.04, .14, .40, 5)
        self.words(.04, .80, .40, 5)
        x = np_.linspace(.60, 1.62, 2400)
        env = np_.exp(-((x - 1.12) / .26) ** 2) * (1 + .18 * np_.sin(x * 31)) + .10
        self.grid(.60, .14, 1.62, .90, .04)
        self.line(list(zip(x, .52 + .29 * env * np_.sin(x * 160))), GOLD, .0024)
        for s in (1, -1):
            self.line(list(zip(x, .52 + s * .305 * env)), ICE, .002)
        for a in (.86, 1.38):
            self.line([(a, .14), (a, .90)], ICE, .0016)
            self.words(a + .01, .15, .10, c=ICE, h=.014)

    def p7(self):                                # sciences: a world under survey
        self.frame()
        x0, y0, r, n = .84, .52, .385, 1000
        gy, gx = np_.mgrid[-1:1:n * 1j, -1:1:n * 1j]
        rr = np_.hypot(gx, gy)
        z = np_.sqrt(np_.clip(1 - rr ** 2, 0, 1))
        p = np_.stack([gx, gy, z], -1)
        rng = np_.random.default_rng(12)
        land = 0
        for o in range(6):                       # rounded noise on the ball
            for _ in range(9):
                d = rng.normal(size=3)
                land = land + .55 ** o * np_.sin((p @ (d / np_.linalg.norm(d))) * 3.1 * 1.9 ** o + rng.uniform(0, 6))
        land = land / land[rr < 1].std()
        lit = np_.clip(.18 + .95 * (.62 * z - .50 * gx - .42 * gy), .05, 1)[..., None]
        shade = np_.clip((land - .25) / 1.6, 0, 1)[..., None]
        c = np_.where((land > .25)[..., None], np_.array((70, 132, 196)) * (1 - shade) + np_.array((196, 220, 240)) * shade, np_.array((14, 50, 116)))
        line_ = (np_.abs((land * 2.5) % 1 - .5) > .455) & (land > .25)
        c = np_.where(line_[..., None], np_.array((24, 70, 130)), c) * lit
        px = self.Image.fromarray(np_.clip(c, 0, 255).astype(np_.uint8)).resize((round(2 * r * self.s),) * 2, self.Image.LANCZOS)
        mask = self.Image.fromarray(((rr < .998) * 255).astype(np_.uint8)).resize(px.size, self.Image.LANCZOS)
        self.im.paste(px, tuple(round(v * self.s) for v in (x0 - r, y0 - r)), mask)
        self.arc(x0, y0, r, c=ICE, w=.0025)
        self.arc(x0, y0, r + .018, 200, 330, GOLD, .004)
        for x, y, d in ((.70, .40, -.16), (.98, .60, .20), (.88, .28, .28)):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    self.line([(x + sx * .035, y + sy * .020), (x + sx * .035, y + sy * .035), (x + sx * .020, y + sy * .035)], GOLD, .003)
            self.tag(x + (.035 if d > 0 else -.035), y, d, -.10, GOLD, .16)
        self.words(.04, .56, .30, 9, h=.016)

    def p8(self):                                # sciences: spectrum with the lines it found
        self.frame()
        r, n = np_.random.default_rng(9), 1000
        x = np_.linspace(0, 1, n)
        v = .58 + .2 * np_.sin(x * 9)
        for c0, wd, dp in zip(r.uniform(0, 1, 34), r.uniform(.0015, .010, 34), r.uniform(.2, .8, 34)):
            v -= dp * v * np_.exp(-((x - c0) / wd) ** 2)
        for k in range(n):
            t = x[k]
            c = np_.array((60 + 195 * t ** 1.3, 110 + 80 * math.sin(math.pi * t), 255 - 190 * t)) * (.2 + 1.2 * v[k])
            self.line([(.06 + 1.56 * t, .13), (.06 + 1.56 * t, .36)], tuple(int(min(q, 255)) for q in c), .003)
        self.grid(.06, .44, 1.62, .90, .046)
        self.line(list(zip(.06 + 1.56 * x, .90 - .54 * v)), ICE, .0028)
        for c0 in (.22, .47, .71, .86):
            self.line([(.06 + 1.56 * c0, .12), (.06 + 1.56 * c0, .90)], GOLD, .0016)
            self.words(.068 + 1.56 * c0, .378, .13, c=GOLD, h=.017)
            self.words(.068 + 1.56 * c0, .408, .10, c=MID, h=.013)

    def p9(self):                                # helm: attitude, speed and range
        self.frame()
        x0, y0, r = .84, .52, .37
        t = math.radians(-9)
        self.poly([(x0 + r * math.cos(a), y0 + r * math.sin(a)) for a in np_.linspace(t, t + math.pi, 90)], (12, 40, 92))
        rot = lambda x, y: (x0 + x * math.cos(t) - y * math.sin(t), y0 + x * math.sin(t) + y * math.cos(t))     # noqa: E731
        self.line([rot(-r, 0), rot(r, 0)], ICE, .0035)
        for k in range(-10, 11):
            if k:
                l = .10 if k % 4 == 0 else .055 if k % 2 == 0 else .025
                self.line([rot(-l, k * .028), rot(l, k * .028)], SKY, .002)
                if k % 4 == 0:
                    self.write(*rot(l + .015, k * .028 - .010), 2, .020, ICE)
                    self.write(*rot(-l - .045, k * .028 - .010), 2, .020, ICE)
        self.arc(x0, y0, r, c=SKY, w=.004)
        for a in range(0, 360, 5):
            q = math.radians(a)
            l = .012 if a % 10 else .022 if a % 30 else .040
            self.line([(x0 + r * math.cos(q), y0 + r * math.sin(q)), (x0 + (r - l) * math.cos(q), y0 + (r - l) * math.sin(q))], ICE, .002)
        self.line([(x0 - .14, y0), (x0 - .05, y0), (x0, y0 + .04), (x0 + .05, y0), (x0 + .14, y0)], GOLD, .0065)
        self.dot(x0, y0, .007, GOLD)
        for s, x in ((1, .16), (-1, 1.50)):      # two moving scales
            self.rect(x - .09, .14, .18, .77, PANEL, MID, t=.002)
            for k in range(49):
                l = .055 if k % 8 == 0 else .030 if k % 4 == 0 else .016
                y = .165 + k * .015
                self.line([(x + s * .085, y), (x + s * (.085 - l), y)], SKY, .0018)
                if k % 8 == 0:
                    self.write(x + (s * -.075 if s > 0 else .012), y - .011, 3, .022, ICE)
            self.rect(x - .105, .495, .21, .05, (40, 30, 16), GOLD, .008, .003)
            self.number(x - .085, .506, .028, GOLD)

    def p10(self):                               # helm, sciences: the system, its worlds and our course
        self.frame()
        x0, y0 = .84, .52
        for k, (a, tone) in enumerate(((.12, MID), (.21, SKY), (.32, MID), (.47, SKY), (.62, MID), (.77, SKY))):
            self.line([(x0 + a * math.cos(t), y0 + a * .48 * math.sin(t)) for t in np_.linspace(0, math.tau, 200)], tone, .0018)
            q = a * 9 + 1
            x, y = x0 + a * math.cos(q), y0 + a * .48 * math.sin(q)
            self.line([(x0 + a * math.cos(t), y0 + a * .48 * math.sin(t)) for t in np_.linspace(q - .7, q, 40)], ICE, .003)
            self.dot(x, y, .009 + .004 * (k % 3), ICE if k != 3 else GOLD)
            if k > 1:
                self.words(x + .025, y - .020, .11, c=ICE, h=.016)
                self.words(x + .025, y + .006, .08, h=.012)
        for r, c in ((.050, (70, 48, 26)), (.036, (170, 118, 58)), (.024, (255, 214, 150))):
            self.dot(x0, y0, r, c)
        way = [(x0 - .70 + 1.15 * t, y0 + .30 - .52 * t + .16 * math.sin(3.1 * t)) for t in np_.linspace(0, 1, 60)]
        for a, b in zip(way[::2], way[1::2]):
            self.line([a, b], GOLD, .003)
        self.poly([(way[0][0], way[0][1] - .018), (way[0][0] + .013, way[0][1] + .012), (way[0][0] - .013, way[0][1] + .012)], GOLD)
        self.arc(*way[-1], .024, c=GOLD, w=.002)
        self.words(.04, .115, .26, 3)
        self.words(1.36, .87, .26, 3)

    def tiles(self, cols, rows, tones, x0=.03, y0=.04, x1=None, y1=.96, gap=.016, dial=True):
        x1 = x1 or self.w - .03
        w, h = (x1 - x0 + gap) / cols - gap, (y1 - y0 + gap) / rows - gap
        for i in range(cols):
            for j in range(rows):
                c = tones[int(self.rng.integers(len(tones)))]
                x, y = x0 + i * (w + gap), y0 + j * (h + gap)
                on = c in (SKY, GOLD)
                self.rect(x, y, w, h, tuple(int(v * .30) for v in c) if on else (9, 21, 44), c, .014, .0022)
                self.rect(x + .010, y + .014, .008, h - .028, c, r=.004)
                self.words(x + .030, y + .018, w - .045, c=ICE if on else MID, h=min(.024, h * .18))
                self.words(x + .030, y + .018 + h * .30, w * .5, c=MID, h=min(.017, h * .13))
                if dial and h > .13:
                    f = self.rng.uniform(.2, .95)
                    self.arc(x + w - .048, y + h - .048, .028, 150, 390, DEEP, .006)
                    self.arc(x + w - .048, y + h - .048, .028, 150, 150 + 240 * f, c, .006)
                    for k in range(6):
                        self.rect(x + .030 + k * .016, y + h - .036, .010, .016, c if k < 6 * f else DEEP, r=.002)

    def p11(self):                               # operations, communications: state of every department and channel
        self.frame(False)
        self.tiles(7, 5, [DEEP, MID, SKY, MID, MID, SKY, GOLD], y0=.115, y1=.925)

    def p12(self):                               # tactical: how the range to a contact changes inside its safe band
        self.frame()
        self.grid(.10, .14, 1.62, .90, .04)
        self.rect(.10, .30, 1.52, .26, (12, 34, 74), r=0)
        for y in (.30, .56):
            self.line([(.10, y), (1.62, y)], SKY, .0018)
            self.write(.035, y - .010, 3, .018, ICE)
        self.traces(.43, .10, ICE, 31, .10, w=.0035, wild=.8)
        self.traces(.74, .09, GOLD, 32, .10, w=.003, wild=.4)
        self.line([(1.20, .14), (1.20, .90)], GOLD, .0018)
        self.rect(1.215, .16, .25, .10, PANEL, GOLD, t=.002)
        self.words(1.23, .175, .21, c=GOLD, h=.018)
        self.number(1.23, .21, .030, GOLD)

    def p13(self):                               # helm: approach and docking guide
        self.frame()
        x0, y0 = .84, .52
        for k in range(8):
            w = 1.00 * .80 ** k
            self.rect(x0 - w / 2 + .02 * k * .5, y0 - w * .27, w, w * .54, None, MID if k else SKY, .03, .0018)
        for r, c in ((.10, ICE), (.21, SKY), (.32, MID)):
            self.arc(x0, y0, r, c=c, w=.0028)
        for a in range(0, 360, 90):
            q = math.radians(a)
            self.line([(x0 + .13 * math.cos(q), y0 + .13 * math.sin(q)), (x0 + .35 * math.cos(q), y0 + .35 * math.sin(q))], ICE, .002)
        self.arc(x0 + .035, y0 - .02, .10, c=GOLD, w=.005)
        for s in (-1, 1):
            self.line([(x0 + .035 + s * .02, y0 - .02), (x0 + .035 + s * .05, y0 - .02)], GOLD, .003)
            self.line([(x0 + .035, y0 - .02 + s * .02), (x0 + .035, y0 - .02 + s * .05)], GOLD, .003)
        self.tag(x0 + .11, y0 - .09, .26, -.17, GOLD, .20)
        self.words(.04, .14, .24, 6)
        self.words(.04, .74, .24, 6)

    def p14(self):                               # touch controls on the flat of every desk
        self.tiles(6, 4, [MID, SKY, MID, DEEP, MID, GOLD, SKY])

    def p15(self):                               # sliders and dials
        for k in range(9):
            x = .09 + k * .112
            c = GOLD if k == 6 else SKY
            self.write(x - .034, .035, 4, .022, ICE)
            self.rect(x - .010, .10, .020, .80, PANEL, MID, t=.0018)
            y = .18 + .58 * abs(math.sin(k * 2.1 + .4))
            self.rect(x - .007, y, .014, .89 - y, c, r=.006)
            self.rect(x - .034, y - .020, .068, .040, ICE, r=.010)
            self.line([(x - .022, y), (x + .022, y)], BACK, .003)
            for j in range(25):
                self.line([(x + .018, .11 + j * .0325), (x + (.036 if j % 4 == 0 else .027), .11 + j * .0325)], MID, .0015)
            self.write(x - .022, .925, 3, .020)
        for k in range(6):
            x, y = 1.22 + k % 3 * .325, .25 + k // 3 * .49
            a, c = 270 * abs(math.sin(k * 1.9 + .5)), GOLD if k == 4 else SKY
            self.arc(x, y, .135, 135, 405, DEEP, .018)
            self.arc(x, y, .135, 135, 135 + a, c, .018)
            for j in range(28):
                q = math.radians(135 + j * 10)
                self.line([(x + .108 * math.cos(q), y + .108 * math.sin(q)), (x + (.090 if j % 9 == 0 else .100) * math.cos(q), y + (.090 if j % 9 == 0 else .100) * math.sin(q))], MID, .0018)
            q = math.radians(135 + a)
            self.line([(x + .03 * math.cos(q), y + .03 * math.sin(q)), (x + .10 * math.cos(q), y + .10 * math.sin(q))], ICE, .006)
            self.dot(x, y, .014, ICE)
            self.words(x - .07, y + .145, .15, c=ICE, h=.022)

    def p16(self):                               # tactical: shields around the ship and what is ready behind them
        self.frame()
        x0, y0 = .84, .52
        self.ship(x0, y0, .24, w=.003)
        for k in range(8):
            f = (.9, .8, .95, .55, .7, .85, .92, .88)[k]
            c = GOLD if f < .6 else SKY
            pt = lambda t, r: (x0 + r * .78 * math.sin(t), y0 - r * math.cos(t))     # noqa: E731
            ts = np_.linspace(math.radians(k * 45 - 20), math.radians(k * 45 + 20), 30)
            for j in range(5):
                self.line([pt(t, .30 + j * .016) for t in ts], c if j < f * 5 else DEEP, .0095)
            m = pt(ts[15], .405)
            self.write(m[0] - .022, m[1] - .012, 3, .022, GOLD if f < .6 else ICE)
        for s in (0, 1):
            for k in range(4):
                x, y = .04 + s * 1.27, .13 + k * .20
                self.rect(x, y, .32, .165, PANEL, MID, t=.0018)
                self.words(x + .018, y + .018, .26, c=ICE, h=.018)
                self.number(x + .018, y + .056, .028)
                for j in range(12):
                    self.rect(x + .018 + j * .0235, y + .112, .017, .028, SKY if j < 7 + (k * 3 + s) % 5 else DEEP, r=.003)


if __name__ == "__main__":
    Sheet()
