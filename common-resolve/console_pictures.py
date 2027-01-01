"""python console_pictures.py [file] : what the glass on the bridge shows before a game draws on it, on one sheet, console_pictures.jpg (4096 px, about 1.7 px per mm on a console).

Ordinary Python with Pillow; build_bridge.py runs it when the sheet is missing or older than what it is made of. The pictures are the instruments and
touch panels in ui/instruments (python ui/build/instruments.py makes them).
SHOWS gives the id of each, RECTS the place on the sheet, SHAPE its real width when its height is 1; on the sheet all are squeezed to fill their place.
Sheet holds the strokes, and the pictures that engine_pictures.py draws for the engine room.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE, CW, CH, W = 4096, 1024, 816, 2.1
CELLS = [(c, r) for r in range(5) for c in range(4) if not (c < 2 and r < 2)]
RECTS = {0: (0, 0, 2 * CW, 2 * CH), **{k + 1: (c * CW, r * CH, CW, CH) for k, (c, r) in enumerate(CELLS)}}      # x, y, width, height in px
_x, _y, _w, _h = RECTS[14]                       # the last two cells hold the touch panels: eight times four keys, the panel beside a door, and the sliders
KEYS = {k: "keys_" + v for k, v in zip((14, 15, 18, 19, 20, 21, 22, 23), ("helm", "operations", "sciences", "communications", "tactical", "engineering", "ship", "contact"))}
RECTS.update({k: (_x + 400 * (i % 4), _y + CH // 2 * (i // 4), 400, CH // 2) for i, k in enumerate(KEYS)})
RECTS[17], RECTS[24] = (_x + 1600, _y, 248, CH), (_x + 1848, _y, 200, CH)
SHOWS = {0: "chart", 1: "ship", 2: "signal", 3: "power", 4: "around", 5: "drive", 6: "bearing", 7: "world", 8: "find", 9: "flight", 10: "course", 11: "doors", 12: "target", 13: "docking",
         16: "shields", 17: "door", 24: "sliders", **KEYS}
SHAPE = {**{k: W for k in RECTS}, 0: 1, 17: .70, 24: .525, **{k: 1.2 for k in KEYS}}
INSTRUMENTS = os.path.join(HERE, "..", "ui", "instruments")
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


def bridge(path):
    """The sheet of the bridge."""
    from PIL import Image
    sheet = Image.new("RGB", (SIZE, SIZE), BACK)
    for k, (x, y, w, h) in RECTS.items():
        sheet.paste(Image.open(os.path.join(INSTRUMENTS, SHOWS[k] + ".png")).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
    sheet.save(path, quality=92, subsampling=0)


if __name__ == "__main__":
    bridge(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "console_pictures.jpg"))
