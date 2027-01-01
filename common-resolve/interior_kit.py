"""The kit of connecting pieces for the inside of the Common Resolve: hallways, doors, lifts, ladders, maps, bulkheads, signs, status boards, rails and emergency gear.

    import interior_kit as kit                    in a Blender script: build_hallways.py and build_transporter.py show how
    python common-resolve/interior_kit.py <file.jpg>     draws the sheet of signs, screens and prints (ordinary Python; the kit does it by itself)

Every piece is solid, has rounded edges and real-scale surfaces, and comes with its collision.

    Shell(outline, floor, H, ...)      walls, floor and ceiling of any right-angled outline: a length, corner, junction, bay or end is only an outline
    door(...)                          Door_nn with its frame on both sides, two leaves and the clip Door_nn_Open; seal=True adds Door_nn_Seal
    front(...)                         the frame round the door of a finished room, which brings its own leaves
    lift(...), ladder(...)             a shaft, its car or rungs, and everything at each stop
    wall_map(...)                      Map_nn with Map_nn_Screen and the mark Map_nn_Here
    bulkhead(...)                      a frame across a hallway that stands open and closes in an emergency: clip Bulkhead_nn_Close
    sign, flag, board, locker, stencil, bench ...     what a working ship has along its walls

A wall frame, as Shell.at(x, y) gives it: X along the wall to the right of whoever looks at it, -Y out into the hallway, Z up, origin at the foot.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..", "tools")
sys.path[:0] = [HERE, TOOLS]

# ================================================================ the sheet of pictures: where each one lies, x, y, width, height in px
SHEET = (4096, 4096)
SIGNS = ["Bridge", "Briefing", "Medical bay", "Science lab", "Airlock", "Lift", "Ladder", "Commons", "Engine room", "Hangar", "Crew quarters", "Officer quarters", "Transporter", "Security",
         "Docking port", "Supply port", "Main street", "Arrivals deck", "Commons deck", "Home deck", "Supply port deck", "Engine floor", "Spine", "Forward", "Aft", "Breathing masks",
         "Drinking water", "Arrivals", "IN USE", "Cargo", "Cargo 2", "Airlock 2"]
RECTS = {name: (k % 4 * 1024, k // 4 * 192, 1024, 192) for k, name in enumerate(SIGNS)}
RECTS["IN USE"] = (*RECTS["IN USE"][:2], 307, 192)
RECTS["WHITE"] = (RECTS["IN USE"][0] + 500, RECTS["IN USE"][1] + 60, 60, 60)
RECTS.update(WATCH=(0, 1536, 2048, 816), STATUS=(2048, 1536, 1024, 816), Lift_01=(3072, 1536, 512, 816), Lift_02=(3584, 1536, 512, 816), MEMORIAL=(0, 2352, 2048, 1024), PLAQUE=(2048, 2352, 1024, 816),
             DRILL=(3072, 2352, 1024, 816), GLYPHS=(2048, 3168, 2048, 128), PADS=(0, 3376, 1024, 720), TARGET=(1024, 3376, 1024, 720), GUESTS=(2048, 3376, 1024, 720), KEYS=(3072, 3376, 1024, 720))
GLYPHS = "0123456789DF-BP "
ROOMS_BY_LIFT = {"Deck_01": "Supply port", "Deck_02": "Commons", "Deck_03": "Bridge, Medical bay, Science lab", "Deck_04": "Officer and crew quarters", "Deck_05": "Transporter, Security, Docking port", "Deck_06": "Engine room, lower floor"}
DECK_HUE = {"Deck_01": (150, 164, 184), "Deck_02": (72, 168, 152), "Deck_03": (74, 146, 236), "Deck_04": (204, 142, 88), "Deck_05": (92, 190, 236), "Deck_06": (226, 122, 58)}


def draw_sheet(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import console_pictures as cp
    import medical_pictures as mp
    cp.np_ = np
    mp.Image, mp.ImageFilter = Image, ImageFilter
    plan = json.load(open(os.path.join(HERE, "..", "floor-plans", "common-resolve.json"), encoding="utf8"))
    sheet = Image.new("RGB", SHEET, cp.BACK)
    font = lambda s: ImageFont.truetype("bahnschrift.ttf", round(s))     # noqa: E731

    class Pen(cp.Sheet):
        """The bridge's own strokes, colors and script, on a picture of any shape 1 high."""

        def __init__(self, w, h, seed=3, back=cp.BACK):
            self.w, self.s, self.rng = w / h, 2 * h, np.random.default_rng(seed)
            self.im = Image.new("RGB", (2 * w, 2 * h), back)
            self.d = ImageDraw.Draw(self.im)

        def text(self, x, y, s, h, c=cp.ICE, anchor="lm"):
            self.d.text((x * self.s, y * self.s), s, font=font(h * self.s), fill=c, anchor=anchor)

        def put(self, name, glow=.3):
            x, y, w, h = RECTS[name]
            if glow:
                soft = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(3)).resize(self.im.size, Image.BICUBIC)
                self.im = Image.fromarray(np.clip(np.asarray(self.im, float) + glow * np.clip(np.asarray(soft, float) - cp.BACK, 0, None), 0, 255).astype(np.uint8))
            sheet.paste(self.im.resize((w, h), Image.LANCZOS), (x, y))

    def icon(p, n, x, y, r):
        """A small drawing that anybody can read, in a circle of radius r."""
        c, t = (8, 18, 36), .16 * r
        L = lambda pts, w=1.0: p.line([(x + a * r, y + b * r) for a, b in pts], c, t * w)     # noqa: E731
        if n.startswith("Lift"):
            for s in (-1, 1):
                p.poly([(x - .42 * r, y + s * .16 * r), (x + .42 * r, y + s * .16 * r), (x, y + s * .70 * r)], c)
        elif n == "Ladder":
            L([(-.30, -.7), (-.30, .7)]), L([(.30, -.7), (.30, .7)])
            for q in (-.45, -.15, .15, .45):
                L([(-.3, q), (.3, q)], .8)
        elif n == "Medical bay":
            p.rect(x - .18 * r, y - .62 * r, .36 * r, 1.24 * r, c, r=.05 * r)
            p.rect(x - .62 * r, y - .18 * r, 1.24 * r, .36 * r, c, r=.05 * r)
        elif n.startswith(("Airlock", "Docking", "Supply port")):
            p.arc(x, y, .62 * r, c=c, w=t)
            p.arc(x, y, .26 * r, c=c, w=t * .8)
            for a in range(0, 360, 60):
                p.dot(x + .44 * r * math.cos(math.radians(a)), y + .44 * r * math.sin(math.radians(a)), .07 * r, c)
        elif n in ("Commons", "Commons deck", "Drinking water"):
            if n[0] == "D":
                p.poly([(x + .46 * r * math.sin(a) * (1 - .75 * max(0, math.cos(a))), y + .1 * r - .62 * r * math.cos(a) * (1.1 if math.cos(a) > 0 else .7)) for a in np.linspace(0, math.tau, 40)], c)
            else:
                for a in (-1, 0, 1):
                    p.poly([(x + (.34 * a + .17 * math.sin(q)) * r, y + (-.15 + .05 * abs(a) - .46 * math.cos(q)) * r) for q in np.linspace(0, math.tau, 30)], c)
                L([(-.34, .2), (0, .66), (.34, .2)], .8), L([(0, .2), (0, .7)], .8)
        elif n in ("Engine room", "Engine floor"):
            p.arc(x, y, .60 * r, c=c, w=t)
            for a in range(0, 360, 60):
                L([(.16 * math.cos(math.radians(a)), .16 * math.sin(math.radians(a))), (.56 * math.cos(math.radians(a + 22)), .56 * math.sin(math.radians(a + 22)))], .9)
        elif n in ("Crew quarters", "Officer quarters", "Home deck"):
            L([(-.64, -.42), (-.64, .46)]), L([(.64, .02), (.64, .46)]), L([(-.64, .24), (.64, .24)], 1.3)
            p.dot(x - .36 * r, y - .06 * r, .15 * r, c)
            p.rect(x - .14 * r, y - .12 * r, .76 * r, .24 * r, c, r=.07 * r)
        elif n in ("Transporter", "Arrivals", "Arrivals deck"):
            for q in (-.42, 0, .42):
                p.dot(x + q * r, y - .30 * r, .13 * r, c)
                p.rect(x + (q - .11) * r, y - .12 * r, .22 * r, .50 * r, c, r=.1 * r)
            L([(-.66, .56), (.66, .56)])
        elif n == "Science lab":
            L([(-.16, -.6), (-.16, -.1), (-.5, .55), (.5, .55), (.16, -.1), (.16, -.6)]), L([(-.30, .2), (.30, .2)], .7)
        elif n == "Security":
            p.poly([(x + a * r, y + b * r) for a, b in ((0, -.66), (.5, -.46), (.46, .12), (0, .66), (-.46, .12), (-.5, -.46))], c)
        elif n in ("Hangar", "Cargo", "Cargo 2"):
            p.poly([(x + a * r, y + b * r) for a, b in ((-.7, .1), (-.2, -.25), (.35, -.25), (.7, .1), (.5, .28), (-.5, .28))], c)
            L([(-.5, .55), (.5, .55)], .8)
        elif n == "Breathing masks":
            p.poly([(x + .5 * r * math.cos(a), y - .05 * r + .5 * r * math.sin(a) * (1 if math.sin(a) < 0 else 1.1)) for a in np.linspace(0, math.tau, 40)], c)
            L([(-.6, -.3), (.6, -.3)], .8)
            p.dot(x, y + .22 * r, .17 * r, cp.GOLD)
        elif n in ("Forward", "Aft"):
            p.poly([(x + q * r * (1 if n == "Forward" else -1), y + w * r) for q, w in ((-.62, 0), (0, -.56), (0, -.22), (.62, -.22), (.62, .22), (0, .22), (0, .56))], c)
        else:                                    # bridge, briefing, streets: the emblem, an arc over a line
            p.arc(x, y + .12 * r, .46 * r, 180, 360, c, t * 1.3)
            L([(-.64, .34), (.64, .34)], 1.3)

    for k, n in enumerate(SIGNS):
        if n == "IN USE":                        # a plate of its own, below
            continue
        p = Pen(1024, 192, 40 + k, (10, 24, 48))
        warm = n in ("Breathing masks", "Lift", "Ladder")
        p.dot(.52, .5, .36, cp.GOLD if warm else cp.SKY)
        icon(p, n, .52, .5, .36)
        size = .60                               # as large as it goes: people read these while they walk
        while font(size * p.s).getlength(n) / p.s > p.w - 1.22:
            size -= .01
        p.text(1.04, .43, n, size)
        p.words(1.06, .80, min(p.w - 1.4, 2.2), c=(84, 128, 190), h=.085)
        p.put(n, .2)

    decks = sorted(plan["decks"], key=lambda d: -d["floor"])
    for name in ("Lift_01", "Lift_02"):
        p = Pen(512, 816, 9)
        p.text(.05, .055, "Lift", .050)
        p.words(.26, .035, .30, h=.028)
        p.line([(.04, .098), (p.w - .04, .098)], cp.MID, .004)
        for i, d in enumerate(d for d in decks if d["id"] in next(c for c in plan["connectors"] if c["id"] == name)["stops"]):
            yy = .125 + i * .142
            p.rect(.04, yy, p.w - .08, .122, cp.PANEL, cp.MID)
            p.rect(.052, yy + .014, .016, .094, DECK_HUE[d["id"]], r=.006)
            p.text(.09, yy + .045, d["name"], .040)
            p.text(.091, yy + .089, ROOMS_BY_LIFT[d["id"]], .0245, (150, 190, 236))
        p.put(name)

    p = Pen(307, 192, 10)                        # outside a room where somebody may be talking: only whether it is free
    for i, n in enumerate(("Free", "In use")):
        p.rect(.06, .07 + i * .45, p.w - .12, .41, cp.PANEL, cp.MID)
        p.text(p.w / 2, .275 + i * .45, n, .24, anchor="mm")
    p.put("IN USE")
    x, y, w, h = RECTS["WHITE"]
    sheet.paste(cp.ICE, (x - 30, y - 30, x + w + 30, y + h + 30))      # for the arrows, which shine like the names beside them

    p = Pen(2048, 816, 31)                       # the watch board: who has the duty, and what the ship is doing
    p.text(.05, .07, "Watch", .070)
    p.words(.36, .045, .9, h=.030)
    p.text(p.w - .05, .07, "Condition green", .050, (96, 214, 150), "rm")
    p.line([(.04, .13), (p.w - .04, .13)], cp.MID, .004)
    for k, n in enumerate(("Bridge", "Engine room", "Medical bay", "Security", "Damage control", "Transporter")):
        y = .17 + k * .135
        p.rect(.04, y, 1.30, .116, cp.PANEL, cp.GOLD if k == 4 else cp.MID)
        p.rect(.052, y + .014, .014, .088, cp.GOLD if k == 4 else cp.SKY, r=.006)
        p.text(.09, y + .040, n, .042)
        p.words(.092, y + .078, .40, h=.022)
        for j in range(3):                       # three watches, the one on duty is lit
            p.rect(.66 + j * .22, y + .020, .20, .076, (22, 66, 128) if j == 1 else cp.BACK, cp.ICE if j == 1 else cp.MID, r=.008)
            p.words(.675 + j * .22, y + .046, .15, c=cp.ICE if j == 1 else cp.MID, h=.022)
    p.arc(1.90, .46, .27, 135, 405, cp.DEEP, .020)
    p.arc(1.90, .46, .27, 135, 316, cp.SKY, .020)
    for k in range(25):
        a = math.radians(135 + k * 11.25)
        p.line([(1.90 + .225 * math.cos(a), .46 + .225 * math.sin(a)), (1.90 + (.20 if k % 6 else .18) * math.cos(a), .46 + (.20 if k % 6 else .18) * math.sin(a))], cp.MID, .004)
    p.number(1.83, .43, .070, cp.ICE)
    p.words(1.80, .56, .20, h=.022)
    for k in range(4):
        p.rect(1.44, .80 + k * .045, .96 * (.55 + .4 * math.sin(k * 2.1) ** 2), .020, cp.SKY if k else cp.GOLD, r=.008)
    p.put("WATCH")

    p = Pen(1024, 816, 32)                       # the section's own state: air, pressure, power, hull, and its bulkheads
    p.text(.05, .06, "Section status", .056)
    p.line([(.04, .115), (p.w - .04, .115)], cp.MID, .004)
    for k, n in enumerate(("Air", "Pressure", "Power", "Gravity", "Hull")):
        y = .15 + k * .118
        p.text(.05, y + .045, n, .044)
        p.rect(.34, y + .020, .58, .050, cp.DEEP, r=.010)
        p.rect(.34, y + .020, .58 * (.96, .92, .78, 1, .88)[k], .050, cp.SKY, r=.010)
        p.number(.96, y + .022, .044)
        p.dot(1.19, y + .045, .016, (96, 214, 150))
    p.text(.05, .795, "Bulkheads", .040)
    for k in range(7):
        p.rect(.05 + k * .166, .84, .150, .100, cp.PANEL, (96, 214, 150) if k != 4 else cp.GOLD, r=.010)
        p.words(.066 + k * .166, .878, .10, h=.026, c=cp.ICE)
    p.put("STATUS")

    def metal(w, h, base, seed):                 # brushed plate to engrave
        g = np.random.default_rng(seed).normal(size=(2 * h, w // 24 + 2)).astype(np.float32)
        g = np.asarray(Image.fromarray(g).resize((2 * w, 2 * h), Image.BICUBIC))[..., None]
        q = Pen(w, h, seed)
        q.im = Image.fromarray(np.clip(np.array(base) * (1 + .05 * g), 0, 255).astype(np.uint8))
        q.d = ImageDraw.Draw(q.im)
        return q
    p = metal(2048, 1024, (54, 60, 70), 33)      # those who did not come home: one line each, and room for more
    cut_, W = (206, 196, 176), p.w
    p.text(W / 2, .095, "They held the line so that others could go on", .060, cut_, "mm")
    p.line([(.30, .155), (W - .30, .155)], cut_, .003)
    for c in range(4):
        for k in range(17 if c < 2 else 16 if c == 2 else 7):
            p.words(.14 + c * .46, .205 + k * .043, .30 if (k * 7 + c) % 3 else .24, c=cut_, h=.021)
    p.put("MEMORIAL", 0)
    p = metal(1024, 816, (150, 112, 74), 34)     # the builder's plate
    ink = (36, 24, 14)
    for g, w_ in ((.035, .006), (.055, .003)):
        p.line([(g, g), (p.w - g, g), (p.w - g, 1 - g), (g, 1 - g), (g, g)], ink, w_)
    p.arc(p.w / 2, .27, .13, 180, 360, ink, .020)
    p.line([(p.w / 2 - .19, .30), (p.w / 2 + .19, .30)], ink, .020)
    p.text(p.w / 2, .45, "Common Resolve", .115, ink, "mm")
    p.words(p.w / 2 - .26, .545, .54, c=ink, h=.030)
    p.text(p.w / 2, .70, "What one cannot carry, all can", .054, ink, "mm")
    p.words(p.w / 2 - .34, .80, .70, rows=2, c=ink, h=.022)
    p.put("PLAQUE", 0)
    p = Pen(1024, 816, 35, (226, 229, 232))      # what to do when the section loses air, in four pictures
    p.d.rectangle([0, 0, p.im.width, round(.15 * p.s)], fill=(150, 34, 22))
    p.text(.05, .078, "Loss of pressure", .078, (240, 240, 236))
    ink = (30, 38, 52)

    def man(x, y, arm=0, mask=False):
        p.dot(x, y - .125, .026, ink)
        p.rect(x - .026, y - .092, .052, .100, ink, r=.016)
        p.rect(x - .024, y, .020, .095, ink, r=.008)
        p.rect(x + .004, y, .020, .095, ink, r=.008)
        p.line([(x + .018, y - .078), (x + .070, y - .078 - arm)], ink, .016)
        if mask:
            p.rect(x - .008, y - .128, .042, .026, (214, 150, 40), r=.008)
    for k, n in enumerate(("Mask on", "Hold the rail", "Follow the blue line", "Seal the bulkhead")):
        x, y = .05 + k % 2 * .60, .19 + k // 2 * .395
        p.rect(x, y, .56, .365, (244, 245, 246), (120, 128, 140), r=.014)
        p.text(x + .03, y + .040, f"{k + 1}", .050, (150, 34, 22))
        p.text(x + .075, y + .040, n, .036, ink)
        man(x + .22, y + .245, .05 if k == 0 else 0, True)
        if k == 0:
            p.rect(x + .33, y + .11, .11, .13, (150, 34, 22), r=.010)
        elif k == 1:
            p.line([(x + .10, y + .167), (x + .48, y + .167)], ink, .014)
        elif k == 2:
            p.line([(x + .06, y + .346), (x + .50, y + .346)], (40, 110, 220), .014)
            p.poly([(x + .36, y + .20), (x + .44, y + .25), (x + .36, y + .30)], (40, 110, 220))
        else:
            p.rect(x + .315, y + .085, .060, .260, (120, 128, 140))
            p.rect(x + .385, y + .085, .060, .260, (120, 128, 140))
    p.put("DRILL", 0)
    p = Pen(2048, 128, 36, (24, 30, 40))         # letters for the deck and frame numbers
    for k, c in enumerate("0123456789DF-BP "):
        p.text(k + .5, .52, c, .86, (226, 230, 234), "mm")
    p.put("GLYPHS", 0)

    p = Pen(1024, 720, 21)                       # the transporter: the pads and who stands on them
    p.text(.05, .07, "Pads", .060)
    p.words(.28, .045, .5, h=.030)
    p.line([(.04, .12), (p.w - .04, .12)], cp.MID, .004)
    cx, cy = .50, .55
    p.arc(cx, cy, .36, c=cp.MID, w=.006)
    for k in range(7):
        a = math.radians(60 * k - 90)
        x, y = (cx, cy) if k == 6 else (cx + .235 * math.cos(a), cy + .235 * math.sin(a))
        on = k in (0, 1, 5)
        p.dot(x, y, .088, (22, 66, 128) if on else cp.PANEL)
        p.arc(x, y, .088, c=cp.ICE if on else cp.MID, w=.006)
        if on:
            p.dot(x, y - .035, .018)
            p.rect(x - .022, y - .012, .044, .062, cp.ICE, r=.018)
    for k in range(5):
        p.rect(.94, .17 + k * .155, p.w - .99, .130, cp.PANEL, cp.GOLD if k == 1 else cp.MID)
        p.words(.96, .19 + k * .155, .26, h=.022)
        p.number(.96, .235 + k * .155, .034, cp.GOLD if k == 1 else cp.ICE)
    p.put("PADS")
    p = Pen(1024, 720, 22)                       # where they are going: a world below, the ship above, the beam between
    p.text(.05, .07, "Target", .060)
    p.words(.36, .045, .5, h=.030)
    p.line([(.04, .12), (p.w - .04, .12)], cp.MID, .004)
    for k in range(7):
        p.arc(.60, 1.62, .78 + .05 * k, 200, 340, cp.SKY if k == 2 else cp.DEEP, .007 if k == 2 else .004)
    p.line([(.72, .24), (.60, .74)], cp.GOLD, .006)
    p.dot(.72, .24, .022)
    for q in (.03, .055, .085):
        p.arc(.60, .74, q, c=cp.GOLD, w=.004)
    p.words(.78, .22, .28, rows=2, c=cp.ICE, h=.022)
    p.words(.70, .68, .26, rows=2, c=cp.ICE, h=.022)
    for k in range(4):
        p.rect(1.16, .17 + k * .195, p.w - 1.20, .170, cp.PANEL, cp.MID)
        p.arc(1.245, .255 + k * .195, .055, 135, 405, cp.DEEP, .012)
        p.arc(1.245, .255 + k * .195, .055, 135, 135 + (250, 180, 220, 90)[k], cp.SKY, .012)
    p.put("TARGET")
    p = Pen(1024, 720, 23)
    p.text(.05, .07, "Guests", .060)
    p.words(.40, .045, .5, h=.030)
    p.line([(.04, .12), (p.w - .04, .12)], cp.MID, .004)
    for k in range(5):
        y = .16 + k * .158
        p.rect(.04, y, p.w - .08, .138, cp.PANEL, cp.GOLD if k == 0 else cp.MID)
        p.dot(.12, y + .045, .022, cp.GOLD if k == 0 else cp.SKY)
        p.poly([(.075, y + .118), (.085, y + .082), (.155, y + .082), (.165, y + .118)], cp.GOLD if k == 0 else cp.SKY)
        p.words(.21, y + .025, .5, c=cp.ICE, h=.030)
        p.words(.21, y + .080, .62, h=.024)
        for j in range(6):
            p.rect(1.0 + j * .062, y + .045, .046, .046, cp.SKY if j < 5 - k % 3 else cp.DEEP, r=.006)
    p.put("GUESTS")
    p = Pen(1024, 720, 24)
    for k in range(24):
        x, y = .04 + k % 6 * .225, .05 + k // 6 * .232
        c = cp.GOLD if k in (5, 16) else cp.SKY if k % 5 == 0 else None
        p.rect(x, y, .205, .208, tuple(round(v * .45) for v in c) if c else cp.PANEL, c or cp.MID, t=.005)
        p.words(x + .02, y + .03, .15, c=cp.ICE, h=.026)
        p.rect(x + .02, y + .150, .165, .022, cp.DEEP, r=.01)
        p.rect(x + .02, y + .150, .165 * (.3 + .6 * ((k * 7) % 10) / 10), .022, c or cp.SKY, r=.01)
    p.put("KEYS")
    sheet.save(path, quality=90, subsampling=0)


if __name__ == "__main__" and "bpy" not in sys.modules:
    draw_sheet(sys.argv[1])
    sys.exit()

import subprocess  # noqa: E402
import tempfile  # noqa: E402

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt  # noqa: E402

import duty_kit  # noqa: E402
import lamp_priority  # noqa: E402
import layers  # noqa: E402
import materials  # noqa: E402

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
MATS, CLIPS = [], {}
root = None
T3 = lambda x=0, y=0, z=0: Matrix.Translation((x, y, z))     # noqa: E731
RZ = lambda a: Matrix.Rotation(math.radians(a), 4, "Z")     # noqa: E731
ripple = lambda x, y, k=0: math.sin(7.1 * x + 2.3 * y + k) * .5 + math.sin(-4.3 * x + 9.7 * y + 1.7 * k) * .3 + math.sin(17 * x + 11 * y + 2.9 * k) * .2     # noqa: E731


# ================================================================ materials: the same as in the bridge, the medical bay and the engine room
def start():
    """An empty scene with the ship's materials and the sheet of pictures. Call it once, first. Whatever is made afterwards is checked for flicker (layers.py), as in a room of 25 m:
    layers.begin(size) after this sets another size, and stops the build at the first mistake."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    layers.begin(25, stop=False)
    bpy.context.scene.render.fps = 30
    plain = (("PEARL", "Armor pearl", "painted", (.45, .48, .52), .44, 0, 1), ("PALE", "Armor pale", "painted", (.37, .40, .44), .46, 0, 1), ("SHADE", "Armor shade", "cast", (.33, .37, .42), .42, .75, 1),
             ("BLUE", "Deep blue", "painted", (.022, .070, .17), .36, 0, 1), ("DARK", "Dark machinery", "composite", (.028, .032, .040), .55, 0, 1), ("BRONZE", "Bronze fittings", "brushed", (.60, .42, .26), .32, 1, 0),
             ("CLOTH", "Seat cloth", "cloth", (.040, .070, .135), .85, 0, 1), ("EDGE", "Warm composite", "composite", (.013, .022, .040), .40, 0, 1), ("LEAF", "Leaves", "leaf", (.050, .17, .040), .46, 0, 1),
             ("DECK", "Deck covering", "deck", (.27, .28, .29), .84, 0, 1), ("INLAY", "Blue deck", "deck", (.030, .064, .120), .84, 0, 1), ("BLANKET", "Blanket", "cloth", (.105, .235, .275), .90, 0, 1),
             ("SOFT", "Soft cover", "composite", (.17, .27, .33), .50, 0, .8), ("TEAL", "Commons teal", "painted", (.022, .080, .082), .38, 0, 1), ("SOIL", "Clay pebbles", "cast", (.21, .100, .058), .95, 0, 2),
             ("CEIL", "Ceiling panels", "ceiling", (.36, .385, .41), .62, 0, 1), ("RED", "Warning red", "painted", (.32, .024, .016), .40, 0, 1), ("WORKDECK", "Work deck covering", "deck", (.050, .054, .060), .86, 0, 1),
             ("UMBER", "Home dado", "painted", (.085, .058, .046), .42, 0, 1), ("GREY", "Engine dado", "painted", (.115, .135, .165), .40, 0, 1), ("PLATE", "Engine panels", "wall_panel", (.33, .36, .40), .46, 0, 1))
    for key, name, set_, color, rough, metal, relief in plain:
        m = material(name, color, metal, rough)
        materials.dress(m, set_, color, rough, metal, relief)
        globals()[key] = add(m)
    MATS[globals()["SOIL"]]["tile_m"] = .15
    b = MATS[globals()["CEIL"]].node_tree.nodes["Principled BSDF"]           # the ceiling panels themselves give a faint, even light
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (.88, .94, 1, 1), .06
    for key, name, color, metal, rough, glow, alpha in (("LIT", "Cabin light", (1, .86, .70), 0, .5, 2.2, 1), ("COOL", "Work light", (.62, .80, 1), 0, .5, 2.2, 1), ("FIELD", "Field light", (.015, .085, 1), 0, .5, 2.4, 1),
                                                        ("SIGNAL", "Signal light", (.30, .52, 1), 0, .5, 1.6, 1), ("EMERGENCY", "Emergency light", (.70, .84, 1), 0, .5, 2.2 * .05, 1), ("GUIDE", "Guide line", (.03, .22, 1), 0, .5, 1.1, 1), ("ALARM", "Alarm light", (1, .05, .02), 0, .5, 3, 1), ("GLASS", "Window glass", (.02, .04, .06), .1, .05, 0, .10), ("TINT", "Tinted glass", (.012, .018, .026), 0, .07, 0, 1),
                                                        ("DISPLAY", "Displays", (.006, .008, .012), 0, .16, 1.5, 1), ("PRINT", "Display prints", (.5, .5, .5), 0, .7, 0, 1)):
        globals()[key] = add(material(name, color, metal, rough, glow, alpha))
    path = os.path.join(tempfile.gettempdir(), "common_resolve_interior_pictures.jpg")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(os.path.abspath(__file__)):
        subprocess.run(["python", os.path.abspath(__file__), path], check=True)
    img = bpy.data.images.load(path)
    for k, socket in ((DISPLAY, "Emission Color"), (PRINT, "Base Color")):     # noqa: F821
        picture(k, img, socket)
    duty_kit.use({"turned": None, **globals()})  # the handles, lockers and battery lamps of the duty rooms


def add(m):
    MATS.append(m)
    return len(MATS) - 1


def picture(k, img, socket="Emission Color"):
    nt = MATS[k].node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs[socket])


def screen(name, path, glow=1.2):
    """A material of its own for a picture of its own, such as a map."""
    k = add(material("Display " + name, (.006, .008, .012), 0, .14, glow))
    picture(k, bpy.data.images.load(path))
    return k


def new_root(name):
    global root
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    return root


# ================================================================ mesh helpers, as in the three finished rooms
def material(name, color, metallic=0.0, rough=0.5, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def finish(bm, name, parent=None, loc=(0, 0, 0), sharp=35, recalc=True, rot=None):
    flat = [f for f in bm.faces if f.calc_area() < 1e-9]
    if flat:
        bmesh.ops.delete(bm, geom=flat, context="FACES")
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in MATS:
        mesh.materials.append(m)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.set_sharp_from_angle(angle=math.radians(sharp))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.location = parent or root, loc
    if rot:
        ob.rotation_euler = rot
    if not name.startswith(("Collision", "Trigger")):          # broad faces stay flat, their bevels take the bend
        m = ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        bpy.context.view_layer.update()
        ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        bpy.data.meshes.remove(mesh)
        ob.data.name = name
    return layers.placed(ob)


def soften(bm, width=.003, segments=2, angle=40):
    """Rounds every sharp edge added since the last call, so that edges catch the light."""
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if not f.tag])
    bm.normal_update()
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and not any(f.tag for f in e.link_faces) and e.calc_face_angle(0) > math.radians(angle)]
    if edges and width:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=.5, affect="EDGES", clamp_overlap=True, material=-1, loop_slide=True)
    for f in bm.faces:
        f.tag = True


def instance(src, name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """Another object on the same mesh."""
    ob = bpy.data.objects.new(name, src.data)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    bpy.context.collection.objects.link(ob)
    return layers.placed(ob)


def pivot(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.location, ob.rotation_euler, ob.parent = loc, rot, parent or root
    ob.empty_display_size = .3
    bpy.context.collection.objects.link(ob)
    return ob


def empty(name, loc, forward=(0, -1, 0), parent=None):
    """The empty's -Y axis points along `forward`."""
    ob = pivot(name, loc, parent)
    ob.rotation_euler = Vector(forward).to_track_quat("-Y", "Z").to_euler()
    return ob


def paint(geo, mat):
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index = mat


def box(bm, m, size, mat, bevel=0.0):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    geo = bmesh.ops.create_cube(bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    if bevel:
        edges = list({e for v in geo["verts"] for e in v.link_edges})
        out = bmesh.ops.bevel(bm, geom=edges, offset=min(bevel, min(size) * .48), segments=2 if max(size) > 2 or bevel > .002 else 1, profile=.6, affect="EDGES")
        for f in out["faces"]:
            f.material_index = mat


def tube(bm, a, b, r0, r1, mat, seg=32, cap=True):
    a, b = Vector(a), Vector(b)
    m = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m.translation = (a + b) / 2
    paint(bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=(b - a).length, matrix=m), mat)


def ball(bm, m, size, mat, seg=16):
    if not isinstance(m, Matrix):
        m = Matrix.Translation(m)
    paint(bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(seg // 2, 4), radius=1, matrix=m @ Matrix.Diagonal((*size, 1))), mat)


def loft(bm, loops, mat, closed=True, cap=True, ring=False, uv=True):
    """Skin a list of equal-length point loops. `mat` is an index or a function of (row, column).
    UVs are drawn in meters, U along the list of loops and V around each, so grain and weave follow the part."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    P = np.array([[tuple(p) for p in loop] for loop in loops], float)
    n = P.shape[1]
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([P, P[:1]]) if ring else P, axis=0), axis=2).mean(1))])
    around = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).mean(0))])
    vs = [[bm.verts.new(p) for p in loop] for loop in loops]
    pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if ring else [])
    for i, (a, b) in enumerate(pairs):
        for k in range(n if closed else n - 1):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index = mat(i, k) if callable(mat) else mat
            if uv:
                f[drawn] = 1
                for l, (g, h) in zip(f.loops, ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))):
                    l[lay].uv = along[g], around[h]
    if cap and not ring:
        for i, end in ((0, vs[0]), (len(vs) - 2, vs[-1])):
            bm.faces.new(end).material_index = mat(i, 0) if callable(mat) else mat


def sweep(bm, path, r, mat, seg=14, cap=True):
    """Round pipe along a list of points. A thin one gets fewer sides."""
    seg = min(seg, round(6 + 300 * (r(.5) if callable(r) else r)))
    path = [Vector(p) for p in path]
    loops, up = [], None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        up = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
        w = t.cross(up)
        q = r(i / (len(path) - 1)) if callable(r) else r
        loops.append([p + up * (q * math.cos(2 * math.pi * k / seg)) + w * (q * math.sin(2 * math.pi * k / seg)) for k in range(seg)])
    loft(bm, loops, mat, cap=cap)


def revolve(bm, profile, mats, m=Matrix(), seg=64, closed=True, arc=(0, 2 * math.pi), exact=False):
    """profile: (radius, height along Z of m). UVs run round the part in meters, except on deck covering. A small one gets fewer sides."""
    seg = seg if exact else min(seg, round(9 + 170 * max(q[0] for q in profile)))
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    up = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(profile, profile[1:] + profile[:1])])])
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
    count = seg if full else seg + 1
    rings = []
    for s in range(count):
        a = arc[0] + (arc[1] - arc[0]) * s / seg
        rings.append([bm.verts.new(m @ Vector((r * math.cos(a), r * math.sin(a), z))) for r, z in profile])
    n = len(profile)
    for s in range(seg):
        for k in range(n if closed else n - 1):
            q = [rings[s][k], rings[s][(k + 1) % n], rings[(s + 1) % count][(k + 1) % n], rings[(s + 1) % count][k]]
            f = bm.faces.new(q)
            f.material_index = mats if isinstance(mats, int) else mats[k]
            if MATS[f.material_index].name != "Deck covering":
                f[drawn] = 1
                r = (profile[k][0] + profile[(k + 1) % n][0]) / 2 * (arc[1] - arc[0]) / seg
                for l, (g, h) in zip(f.loops, ((s, k), (s, k + 1), (s + 1, k + 1), (s + 1, k))):
                    l[lay].uv = g * r, up[h]
    if not full and closed:
        for r in (rings[0], rings[-1]):
            bm.faces.new(r).material_index = mats if isinstance(mats, int) else mats[0]


def smooth(points, per=6, closed=False):
    """Catmull-Rom through points of any dimension."""
    pts = [np.array(p, float) for p in points]
    n, out = len(pts), []
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    for i in range(n if closed else n - 1):
        a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
        for j in range(per):
            u = j / per
            out.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out + ([] if closed else [pts[-1]])


def curve(keys, y):
    """Smooth interpolation that never overshoots its keys."""
    if y <= keys[0][0]:
        return keys[0][1]
    if y >= keys[-1][0]:
        return keys[-1][1]
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    m = [d[0]] + [0 if p * q <= 0 else 2 * p * q / (p + q) for p, q in zip(d, d[1:])] + [d[-1]]
    i = next(k for k in range(len(d)) if y <= keys[k + 1][0])
    h = keys[i + 1][0] - keys[i][0]
    t = (y - keys[i][0]) / h
    return ((1 + 2 * t) * (1 - t) ** 2 * keys[i][1] + t * (1 - t) ** 2 * h * m[i]
            + t * t * (3 - 2 * t) * keys[i + 1][1] + t * t * (t - 1) * h * m[i + 1])


def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def inside(poly, pts):
    """Which 2D points lie in the polygon."""
    poly, pts = np.asarray(poly), np.asarray(pts)
    hit = np.zeros(len(pts), bool)
    for (x0, y0), (x1, y1) in zip(poly, np.roll(poly, -1, 0)):
        cross = (y0 > pts[:, 1]) != (y1 > pts[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= cross & (pts[:, 0] < (x1 - x0) * (pts[:, 1] - y0) / (y1 - y0) + x0)
    return hit


def even(outline, n):
    """The same closed outline with n points spaced evenly along it."""
    p = np.array(outline + outline[:1], float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p / np.ptp(p, 0), axis=0).T))])
    t = np.linspace(0, d[-1], n, endpoint=False)
    return [tuple(q) for q in np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], 1)]


def solid(name, center, size, parent=None, rot=None):
    b = bmesh.new()
    m = Matrix.Translation(center) @ (rot.to_matrix().to_4x4() if rot else Matrix())
    box(b, m, size, DARK)
    return hidden(finish(b, name, parent))


def convex(name, points, parent=None):
    b = bmesh.new()
    for q in points:
        b.verts.new(q)
    out = bmesh.ops.convex_hull(b, input=b.verts[:])
    bmesh.ops.delete(b, geom=list({g for g in out["geom_interior"] + out["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    return hidden(finish(b, name, parent))


def hidden(ob):
    ob.display_type, ob.hide_render = "WIRE", True
    return ob


def unwrap(ob):
    """UVs at true scale: one repeat covers tile_m of the face's material. Faces with drawn UVs (in meters) keep their direction, screens
    keep their picture, and everything else is projected along its main axis."""
    me = ob.data
    nl, np_ = len(me.loops), len(me.polygons)
    lay = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap")
    old, co, idx, nrm, tot, mi = np.empty(nl * 2), np.empty(len(me.vertices) * 3), np.empty(nl, int), np.empty(np_ * 3), np.empty(np_, int), np.empty(np_, int)
    lay.data.foreach_get("uv", old)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", idx)
    me.polygons.foreach_get("normal", nrm)
    me.polygons.foreach_get("loop_total", tot)
    me.polygons.foreach_get("material_index", mi)
    own = np.zeros(np_, int)
    if "drawn" in me.attributes:
        me.attributes["drawn"].data.foreach_get("value", own)
        me.attributes.remove(me.attributes["drawn"])
    lay = me.uv_layers[0]
    each = lambda per_face: np.repeat(per_face, tot)     # noqa: E731
    size = np.array([m.get("tile_m", 1.0) if m else 1.0 for m in me.materials] or [1.0])
    axis = np.abs(nrm.reshape(-1, 3)).argmax(1)
    out = np.take_along_axis(co.reshape(-1, 3)[idx], np.array([[1, 2], [0, 2], [0, 1]])[each(axis)], 1)
    keep = each(own) == 1
    old = old.reshape(-1, 2)
    out[keep] = old[keep]
    out /= size[each(mi)][:, None]
    show = np.array([bool(m) and m.name.startswith(("Display", "Daylight")) for m in me.materials] or [False])[each(mi)]
    out[show] = old[show]
    lay.data.foreach_set("uv", out.ravel())


def tidy(top):
    """UVs on everything and no unused material slots."""
    for ob in {o.data.name: o for o in top.children_recursive if o.type == "MESH"}.values():
        me = ob.data
        unwrap(ob)
        used = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("material_index", used)
        keep = np.unique(used)
        remap = np.zeros(max(len(me.materials), 1), int)
        remap[keep] = np.arange(len(keep))
        mats = [me.materials[k] for k in keep]
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", remap[used])


def clip(name, ob, prop, keys, linear=False):
    """keys: [(frame, value)]. The object is left in its first pose; pose() can set any clip to its end."""
    if ob.animation_data is None:
        ob.animation_data_create()
    act = bpy.data.actions.new(f"{name}_{ob.name}_{prop}")
    ob.animation_data.action = act
    for f, v in keys:
        setattr(ob, prop, v)
        ob.keyframe_insert(prop, frame=f)
    slot = ob.animation_data.action_slot
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if linear else "BEZIER"
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    track.mute = True
    ob.animation_data.action = None
    setattr(ob, prop, keys[0][1])
    CLIPS.setdefault(name, []).append((ob, prop, keys))


def pose(name, t=1.0):
    """Set a mechanism to its start (0), end (1) or in between, for checks and pictures."""
    for ob, prop, keys in CLIPS[name]:
        f = keys[0][0] + (keys[-1][0] - keys[0][0]) * t
        for (f0, a), (f1, b) in zip(keys, keys[1:]):
            if f0 <= f <= f1:
                k = (f - f0) / (f1 - f0)
                setattr(ob, prop, tuple(p + (q - p) * k for p, q in zip(a, b)))
    bpy.context.view_layer.update()


def triangles(top):
    return sum(len(p.vertices) - 2 for d in {o.data for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger"))} for p in d.polygons)


def export(top, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            setattr(ob, prop, keys[0][1])
            for tr in ob.animation_data.nla_tracks:
                tr.mute = False
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (top, *top.children_recursive):
        ob.hide_set(False)
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_animations=bool(CLIPS), export_animation_mode="NLA_TRACKS", export_lights=True, export_extras=True)
    lamp_priority.rank(path)
    layers.summary()
    for name in CLIPS:
        for ob, prop, keys in CLIPS[name]:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
    print("EXPORTED", os.path.basename(path), "triangles, each mesh once:", triangles(top),
          "in scene:", sum(len(p.vertices) - 2 for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision", "Trigger")) for p in o.data.polygons),
          "clips:", sorted(CLIPS))


def picture_uv(k, u, v):
    x, y, w, h = RECTS[k] if isinstance(k, str) else k
    return (x + 3 + (w - 6) * u) / SHEET[0], 1 - (y + h - 3 - (h - 6) * v) / SHEET[1]


def ring_of(at, u0, u1, v0, v1, grow, lift, r, n=None, m=10):
    """A rounded rectangle on a surface at(u, v, lift), all in meters, grown outward by `grow`."""
    pts, n = [], n or max(3, min(10, round(2 + r * 130)))
    for cu, cv, a0 in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        pts += [(cu + (r + grow) * math.cos(math.radians(a0 + 90 * k / n)), cv + (r + grow) * math.sin(math.radians(a0 + 90 * k / n))) for k in range(n + 1)]
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):     # long sides follow the bend of the surface
        k = m if math.hypot(b[0] - a[0], b[1] - a[1]) > 3 * r else 1
        out += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    return [at(u, v, lift) for u, v in out]


def framed(bm, at, w, h, k=None, r=.008, rim=.009, high=.007, mat=None, bend=11, crop=(0, 0, 1, 1), fill=None):
    """A screen set in its frame: a rounded metal rim stands around glass that lies a little lower, 3 mm over what is behind it, so that nothing flickers far down a hallway. at(u, v, lift) gives points, u 0 to w to
    the viewer's right, v 0 to h upward. crop shows part of picture k; without k it is a plate of material `fill`."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=bend) for g, l in ((-.0005, .0005), (.001, high - .0005), (rim - .0015, high), (rim, high - .002), (rim + .0005, -.006))]
    loft(bm, rows, SHADE if mat is None else mat, cap=False)
    lay = bm.loops.layers.uv.verify()
    us, vs = np.linspace(0, w, bend + 1), np.linspace(0, h, 3 if bend < 20 else 9)
    grid = [[bm.verts.new(at(u, v, .0032)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = DISPLAY if k is not None else fill
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                if k is not None:
                    l[lay].uv = picture_uv(k, crop[0] + (crop[2] - crop[0]) * us[a] / w, crop[1] + (crop[3] - crop[1]) * vs[b] / h)


def fastener(bm, m, r=.008):
    """A quarter-turn fastener: collar, sunk head and slot. m: Z out of the surface."""
    revolve(bm, [(r * 1.35, -.001), (r * 1.28, .0014), (r * 1.0, .0015), (0, .0006)], SHADE, m, 9, closed=False)
    box(bm, m @ Matrix.Rotation(.6, 4, "Z") @ Matrix.Translation((0, 0, .0017)), (r * 1.3, r * .22, .0008), DARK)


def button(bm, m, r=.0075, cap=None):
    """A push button in a metal collar."""
    cap = PALE if cap is None else cap
    revolve(bm, [(r * 1.4, -.001), (r * 1.4, .002), (r * 1.25, .003), (r * 1.08, .003), (r * 1.05, .001)], SHADE, m, 16 if r < .01 else 28, closed=False)
    revolve(bm, [(r, .0), (r, .0045), (r * .86, .0058), (0, .0062)], cap, m, 16 if r < .01 else 28, closed=False)


def vent(bm, at, w, h, slats=5):
    """An air outlet: a rounded metal frame with angled slats over a dark opening. at(u, v, lift) as in framed()."""
    framed(bm, at, w, h, r=.012, rim=.012, high=.010, fill=DARK, bend=4)
    c, s, half = math.cos(.7), math.sin(.7), h / slats * .36
    for k in range(slats):
        y = h * (k + .5) / slats
        loft(bm, [[at(x, y + c * a - s * b, .006 + -s * a - c * b) for a, b in ((-half, -.0011), (half - .0008, -.0011), (half, 0), (half - .0008, .0011), (-half, .0011))] for x in np.linspace(.001, w - .001, 5)], SHADE)


def plate(bm, at, w, h, mat, thick=.006, r=.018, pull=True):
    """A cover that comes off: a rounded plate on four fasteners, with a small pull. at(u, v, lift) as in framed()."""
    rows = [ring_of(at, 0, w, 0, h, g, l, r, m=8) for g, l in ((0, -.02), (0, thick - .002), (-.0006, thick - .0006), (-.002, thick))]
    loft(bm, rows, mat, uv=False, cap=False)
    us, inner = np.linspace(r, w - r, 9), [bm.verts.new(p) for p in rows[-1]]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=[bm.edges.new((a, b)) for a, b in zip(inner, inner[1:] + inner[:1])])
    for f in {f for v in inner for f in v.link_faces}:
        f.material_index = mat
    for x in (.028, w - .028):
        for y in (.028, h - .028):
            fastener(bm, spot(at, x, y, thick), .007)
    if pull:
        m = spot(at, w / 2, h - .072, thick)
        framed(bm, flat_at(m @ Matrix.Translation((-.05, -.013, .0016))), .10, .026, r=.010, rim=.004, high=.003, fill=DARK, bend=1)
        sweep(bm, [m @ Vector(p) for p in ((-.040, 0, 0), (-.034, 0, .008), (.034, 0, .008), (.040, 0, 0))], .0035, BRONZE, 10)


def flat_at(m):
    """at() for a flat screen: m is the frame of its lower left corner."""
    return lambda u, v, lift: m @ Vector((u, v, lift))


def facing(p, n, up=Z):
    """A frame at p: Z out along n, Y up, X to the viewer's right."""
    n = Vector(n).normalized()
    y = (Vector(up) - n * n.dot(Vector(up))).normalized()
    return Matrix.Translation(p) @ Matrix((y.cross(n), y, n)).transposed().to_4x4()


def middle(bm, m, w, h, k=None, **kw):
    """framed() with its middle on the frame m."""
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2)), w, h, k, **{"bend": 1, **kw})


def squircle(n, e):
    """A rounded rectangle from -1 to 1 whose n points lie evenly."""
    pts = [(math.copysign(abs(math.cos(t)) ** (2 / e), math.cos(t)), math.copysign(abs(math.sin(t)) ** (2 / e), math.sin(t))) for t in np.linspace(0, math.tau, 720, endpoint=False)]
    return even(pts, n)


def field(bm, at, outline, mat, lift=0.0, holes=(), step=.15, pic=None):
    """Fills an outline on a surface with even triangles that follow its bend. pic: a picture and the box (u0, v0, u1, v1) it is stretched over."""
    coords, edges = [], []
    for chain in (outline, *holes):
        k = len(coords)
        coords += [tuple(p) for p in chain]
        edges += [(k + i, k + (i + 1) % len(chain)) for i in range(len(chain))]
    P = np.array(outline)
    (x0, y0), (x1, y1) = P.min(0), P.max(0)
    grid = np.array([(x, y) for x in np.arange(x0 + step / 2, x1, step) for y in np.arange(y0 + step / 2, y1, step)]).reshape(-1, 2)
    if len(grid):
        rim = np.array(coords)
        ok = inside(P, grid) & (np.min(np.hypot(*(grid[:, None] - rim[None]).transpose(2, 0, 1)), axis=1) > step * .35)
        for h in holes:
            ok &= ~inside(np.array(h), grid)
        coords += [tuple(p) for p in grid[ok]]
    res = delaunay_2d_cdt([Vector(c) for c in coords], edges, [], 0, 1e-7, False)
    pts = [tuple(p) for p in res[0]]
    c = np.array([np.mean([pts[i] for i in f], 0) for f in res[2]])
    keep = inside(P, c)
    for h in holes:
        keep &= ~inside(np.array(h), c)
    vs, lay = {}, bm.loops.layers.uv.verify()
    for f, ok in zip(res[2], keep):
        if ok:
            for i in f:
                if i not in vs:
                    vs[i] = bm.verts.new(at(*pts[i], lift))
            face = bm.faces.new([vs[i] for i in f])
            face.material_index = mat
            if pic is not None:
                u0, v0, u1, v1 = pic[1]
                for l, i in zip(face.loops, f):
                    l[lay].uv = picture_uv(pic[0], (pts[i][0] - u0) / (u1 - u0), (pts[i][1] - v0) / (v1 - v0))


def flat_ring(w, h, r, grow=0.0, x=0.0, y=0.0, n=None):
    """The 2D outline of a rounded rectangle, w by h, with its middle at (x, y)."""
    return [tuple(p) for p in ring_of(lambda u, v, l: (u, v), x - w / 2, x + w / 2, y - h / 2, y + h / 2, grow, 0, r, n=n, m=1)]


def slab(bm, m, w, h, thick, mat, r=.02, holes=(), edge=.008, back=True, step=.4):
    """A board with round corners and rounded edges. m: the middle of its top, Z out. holes: 2D outlines, lined with the same material."""
    at = flat_at(m)
    turn = [(edge * (math.cos(q) - 1), edge * (math.sin(q) - 1)) for q in np.linspace(0, math.pi / 2, 3)]
    rows = [(-edge if back else 0, -thick), (0, -thick + (edge if back else 0))] + turn
    loft(bm, [[at(*p, z) for p in flat_ring(w, h, r, g)] for g, z in rows], mat, cap=False, uv=False)
    field(bm, at, flat_ring(w, h, r, -edge), mat, 0, holes, step)
    if back:
        field(bm, at, flat_ring(w, h, r, -edge), mat, -thick, holes, step)
    for hole in holes:
        loft(bm, [[at(*p, z) for p in hole] for z in (0, -thick)], mat, cap=False, uv=False)


def rounded(bm, m, size, mat, bevel=.01, seg=2):
    """A box with well rounded edges, its middle on m."""
    geo = bmesh.ops.create_cube(bm, size=1, matrix=(m if isinstance(m, Matrix) else T3(*m)) @ Matrix.Diagonal((*size, 1)))
    paint(geo, mat)
    out = bmesh.ops.bevel(bm, geom=list({e for v in geo["verts"] for e in v.link_edges}), offset=min(bevel, min(size) * .49), segments=seg, profile=.5, affect="EDGES")
    for f in out["faces"]:
        f.material_index = mat


def pull(bm, m, w=.16, r=.0055, out=.028):
    """A drawer or door handle: a bronze bar that turns back into the front at both ends."""
    sweep(bm, smooth([m @ Vector(p) for p in ((-w / 2, 0, -.002), (-w / 2, 0, out * .55), (-w / 2 + .012, 0, out), (w / 2 - .012, 0, out), (w / 2, 0, out * .55), (w / 2, 0, -.002))], 2), r, BRONZE, 8)
    for s in (1, -1):
        revolve(bm, [(r * 1.9, -.001), (r * 1.8, .0025), (0, .0035)], BRONZE, m @ T3(s * w / 2), 12, closed=False)


def cloth(bm, P, thick, mat, hem=.6):
    """A piece of cloth with thickness and a soft hem. P: rows of points; mat: an index or a function of (row, column)."""
    P = np.asarray([[tuple(q) for q in row] for row in P], float)
    n = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    a, b = P.shape[:2]
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
    V = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))])
    layers = [[[bm.verts.new(P[i, j] + n[i, j] * d) for j in range(b)] for i in range(a)] for d in (thick / 2, -thick / 2)]

    def quad(vs, uvs, k):
        f = bm.faces.new(vs)
        f.material_index, f[drawn] = k, 1
        for l, q in zip(f.loops, uvs):
            l[lay].uv = q

    pick = (lambda i, j: mat(i, j)) if callable(mat) else (lambda i, j: mat)
    for i in range(a - 1):
        for j in range(b - 1):
            uv = ((U[i], V[j]), (U[i + 1], V[j]), (U[i + 1], V[j + 1]), (U[i], V[j + 1]))
            t, u = layers
            quad((t[i][j], t[i + 1][j], t[i + 1][j + 1], t[i][j + 1]), uv, pick(i, j))
            quad((u[i][j], u[i][j + 1], u[i + 1][j + 1], u[i + 1][j]), (uv[0], uv[3], uv[2], uv[1]), pick(i, j))
    rim = [(i, 0) for i in range(a)] + [(a - 1, j) for j in range(1, b)] + [(i, b - 1) for i in range(a - 2, -1, -1)] + [(0, j) for j in range(b - 2, 0, -1)]
    out = {}
    for i, j in rim:
        d = (P[i, j] - P[1 if i == 0 else a - 2 if i == a - 1 else i, 1 if j == 0 else b - 2 if j == b - 1 else j])
        out[i, j] = bm.verts.new(P[i, j] + d / max(np.linalg.norm(d), 1e-9) * thick * hem)
    for p, q in zip(rim, rim[1:] + rim[:1]):
        k = pick(min(p[0], q[0], a - 2), min(p[1], q[1], b - 2))
        for lay_ in layers:
            e = (lay_[p[0]][p[1]], lay_[q[0]][q[1]], out[q], out[p])
            quad(e, ((U[p[0]], V[p[1]]), (U[q[0]], V[q[1]]), (U[q[0]] + thick, V[q[1]] + thick), (U[p[0]] + thick, V[p[1]] + thick)), k)


def cushion(bm, m, w, l, h, mat, pinch=.05, seed=0, nx=18, ny=15, soft=.42, pipe=None):
    """A stuffed cushion lying on m: two faces that meet in a seam, fuller in the middle, with a few creases from use."""
    grids = []
    for side in (1, -1):
        rows = []
        for u in np.sin(np.linspace(-1, 1, nx) * math.pi / 2):
            row = []
            for v in np.sin(np.linspace(-1, 1, ny) * math.pi / 2):
                full = (max(0, 1 - abs(u) ** 2.6) * max(0, 1 - abs(v) ** 2.6)) ** soft
                z = side * h / 2 * full * (1 + .10 * ripple(u * 1.3, v * 1.3, seed + side)) + (.0 if side > 0 else 0)
                row.append(m @ Vector((w / 2 * u * (1 - pinch * (1 - v * v)), l / 2 * v * (1 - pinch * (1 - u * u)), h / 2 + z)))
            rows.append(row)
        grids.append(rows)
        loft(bm, rows, mat, closed=False, cap=False)
    g = grids[0]
    seam = [r[0] for r in g] + g[-1][1:] + [r[-1] for r in g[-2::-1]] + g[0][-2:0:-1]
    r = .0035
    rows = []
    for i, p in enumerate(seam):
        t = (seam[(i + 1) % len(seam)] - seam[i - 1]).normalized()
        o = t.cross(m.to_3x3() @ Z).normalized()
        q = o.cross(t)
        rows.append([p + o * (r * math.cos(a)) + q * (r * math.sin(a)) for a in np.linspace(0, math.tau, 6, endpoint=False)])
    loft(bm, rows, mat if pipe is None else pipe, ring=True)


def plant(bm, heart, broad, rng, k=1.0, lean=None):
    """One plant grown from its own heart: 30 long leaves or 20 broad ones; the outer leaves are older, longer and hang lower."""
    count = 20 if broad else 30
    for i in range(count):
        a, age = i * 2.399963 + rng.uniform(-.25, .25), (i + 1) / count
        out = Vector((math.cos(a), math.sin(a), 0))
        reach_, tall = (.10 + .17 * age, .40 - .14 * age) if broad else (.05 + .23 * age, .60 - .24 * age)
        reach_, tall = k * reach_ * rng.uniform(.85, 1.15), k * tall * rng.uniform(.85, 1.15)
        wide = k * (.036 if broad else .0165) * rng.uniform(.85, 1.15)
        side_, rows = Vector((-out.y, out.x, 0)), []
        for t in 1 - (1 - np.linspace(0, 1, 20 if broad else 15)) ** 1.25:
            c = heart + out * (.010 + reach_ * t ** 1.6) + Z * (tall * (math.sin(t * 1.9) / math.sin(1.571)) * (1 - .25 * age * t ** 3))
            if lean:
                c = lean(c)
            shape = (max(0, (t - .42) / .58) ** .55 * max(0, 1 - ((t - .42) / .58) ** 3.2) ** .8 * 1.3 + .07 if t > .42 else .07) if broad else (.55 + .45 * math.sin(min(t * 1.6, 1.57))) * (1 - t ** 5) + .02
            w = wide * shape
            twist = side_ * math.cos(.5 * t * (1 if i % 2 else -1)) + Z * math.sin(.5 * t * (1 if i % 2 else -1)) * .5
            rows.append([c + twist * w * u_ + Z * (.32 * w * abs(u_)) for u_ in (-1, 0, 1)])
        loft(bm, rows, LEAF, closed=False, cap=False)


def pebbles(bm, spots, rng, size=.012):
    """Fired clay pebbles, as plants on a ship are grown in."""
    for x, y, z in spots:
        r = size * rng.uniform(.7, 1.25)
        m = T3(x, y, z) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(rng.uniform(-.5, .5), 4, "X") @ Matrix.Diagonal((r * rng.uniform(.85, 1.3), r, r * rng.uniform(.65, .95), 1))
        paint(bmesh.ops.create_uvsphere(bm, u_segments=7, v_segments=4, radius=1, matrix=m), SOIL)


def downlight(bm, m):
    revolve(bm, [(.088, -.01), (.088, .006), (.082, .011), (.068, .011), (.060, .004), (.052, -.001)], SHADE, m, 32, closed=False)
    revolve(bm, [(.060, .001), (.030, .003), (0, .003)], LIT, m, 32, closed=False)


def spot(at, u, v, lift=0.0):
    """A frame on such a surface: X to the right, Y away from the seat, Z out."""
    p, x, y = at(u, v, lift), at(u + .002, v, lift) - at(u - .002, v, lift), at(u, v + .002, lift) - at(u, v - .002, lift)
    x.normalize()
    n = x.cross(y).normalized()
    return Matrix.Translation(p) @ Matrix((x, n.cross(x), n)).transposed().to_4x4()


# ================================================================ walls, floors and ceilings of any right-angled outline
def profile(H, dado="BLUE", wall="PALE", light="LIT", top="CEIL"):
    """A hallway's section from the foot of the wall to the ceiling: (inset, height, material from here to the next point)."""
    return [(.034, 0, "DARK"), (.034, .046, "GUIDE"), (.034, .056, "DARK"), (.034, .084, "DARK"), (.030, .092, "DARK"), (.014, .096, "DARK"), (.014, .100, dado), (.014, .902, "BRONZE"), (.030, .905, "BRONZE"), (.034, .909, "BRONZE"), (.034, .931, "BRONZE"),
            (.030, .935, "BRONZE"), (0, .938, wall), (0, H - .425, "SHADE"), (.007, H - .420, "SHADE"), (.007, H - .414, "SIGNAL"), (.007, H - .400, "SHADE"), (.007, H - .394, wall), (.010, H - .31, wall), (.040, H - .235, wall), (.095, H - .180, wall), (.170, H - .152, wall), (.250, H - .145, "BRONZE"), (.252, H - .157, "BRONZE"),
            (.256, H - .160, "BRONZE"), (.268, H - .160, "BRONZE"), (.272, H - .156, "SHADE"), (.272, H - .090, light), (.392, H - .090, "SHADE"), (.392, H - .156, "BRONZE"), (.396, H - .160, "BRONZE"), (.408, H - .160, "BRONZE"),
            (.412, H - .156, wall), (.414, H - .140, wall), (.50, H - .105, wall), (.600, H - .070, "SHADE"), (.606, H - .020, top), (.64, H - .020, top)]


class Shell:
    """Outline: corner points [x, y], all corners square, in order. openings: dicts with at (x, y), w, z0, z1 (above the floor): a hole there."""

    def __init__(self, outline, floor, H, prof=None, openings=(), convex=.12, reflex=.26, seams=1.22, runner=True, look=None, deck="DECK", inlay="INLAY", marks=()):
        P = [Vector(p[:2]) for p in outline]
        if sum(a.x * b.y - b.x * a.y for a, b in zip(P, P[1:] + P[:1])) < 0:
            P.reverse()
        self.P, self.floor, self.H, self.look, self.deck, self.inlay, self.runner = P, floor, H, look or (lambda key, x, y: key), deck, inlay, runner
        n = self.n = len(P)
        self.marks = marks                       # (0 or 1, value): a place on the x or y axis
        self.prof = list(prof or profile(H))
        self.dir = [(P[(i + 1) % n] - P[i]).normalized() for i in range(n)]
        self.len = [(P[(i + 1) % n] - P[i]).length for i in range(n)]
        self.inw = [Vector((-d.y, d.x)) for d in self.dir]
        self.bend = [self.dir[i - 1].x * self.dir[i].y - self.dir[i - 1].y * self.dir[i].x > 0 for i in range(n)]      # True: a corner of the room, False: a corner that juts in
        self.r = [convex if b else reflex for b in self.bend]
        self.holes = [dict(o, edge=self.near(*o["at"])[0], t=self.near(*o["at"])[1]) for o in openings]
        zs = sorted({z for o in self.holes for z in (o["z0"], o["z1"]) if z > .001})
        for z in zs:                             # a row of points exactly where an opening begins and ends
            for k in range(len(self.prof) - 1):
                (d0, z0, m), (d1, z1, _) = self.prof[k], self.prof[k + 1]
                if z0 + 1e-4 < z < z1 - 1e-4:
                    self.prof.insert(k + 1, (d0 + (d1 - d0) * (z - z0) / (z1 - z0), z, m))
                    break
        self.cols = []                           # (edge, kind, place along it or angle, groove)
        for i in range(n):
            r0, r1, L = self.r[i], self.r[(i + 1) % n], self.len[i]
            self.cols += [(i, "arc", a, 0) for a in np.linspace(0, math.pi / 2, 9)[:-1]]
            cuts = sorted([q for o in self.holes if o["edge"] == i for q in (o["t"] - o["w"] / 2, o["t"] + o["w"] / 2)])
            ends = [r0] + cuts + [L - r1]
            marks = {(round(t, 4), 0) for t in ends}
            for a, b in zip(ends[::2], ends[1::2]):      # the panels between two openings are all equally wide
                k = max(1, round((b - a) / seams)) if seams and b - a > .5 else 1
                for j in range(1, k):
                    t = a + (b - a) * j / k
                    marks |= {(round(t + d, 4), g) for d, g in ((-.006, 0), (-.0035, 1), (.0035, 1), (.006, 0))}
            ax = 0 if abs(self.dir[i].x) > .5 else 1
            for a, v in self.marks:              # where a light begins or ends
                t = round((v - self.P[i][ax]) * self.dir[i][ax], 4)
                if a == ax and r0 + .03 < t < L - r1 - .03 and all(abs(t - q) > .015 for q, _ in marks):
                    marks.add((t, 0))
            self.cols += [(i, "line", t, g) for t, g in sorted(marks)]

    def near(self, x, y):
        """The wall nearest to a place: its number and how far along it."""
        q, best = Vector((x, y)), None
        for i in range(self.n):
            t = min(max((q - self.P[i]).dot(self.dir[i]), 0), self.len[i])
            d = (self.P[i] + self.dir[i] * t - q).length
            if best is None or d < best[0] - 1e-6:
                best = d, i, t
        return best[1], best[2]

    def at(self, x, y, z=0.0):
        """The wall frame at the wall nearest to (x, y): X to the right of whoever looks at the wall, -Y out of it, Z up."""
        i, t = self.near(x, y)
        p, n = self.P[i] + self.dir[i] * t, self.inw[i]
        return T3(p.x, p.y, self.floor + z) @ Matrix((Vector((n.y * -1, n.x, 0)), Vector((-n.x, -n.y, 0)), Z)).transposed().to_4x4()

    def rail(self, d, convex=None):
        """Every column's place at inset d."""
        out = []
        for i, kind, a, g in self.cols:
            p, n0, n1 = self.P[i], self.inw[i - 1], self.inw[i]
            r0, r1 = self.r[i], self.r[(i + 1) % self.n]
            if kind == "arc":
                u, v = math.cos(a), math.sin(a)
                if self.bend[i]:
                    c, rad = p + (n0 + n1) * max(r0, d), max(r0 - d, 0)
                    q = c - (n0 * u + n1 * v) * rad
                else:
                    c = p - (n0 + n1) * r0
                    q = c + (n0 * u + n1 * v) * (r0 + d)
            else:
                lo = max(r0, d) if self.bend[i] else r0
                hi = self.len[i] - (max(r1, d) if self.bend[(i + 1) % self.n] else r1)
                q = p + self.dir[i] * min(max(a, lo), max(hi, lo)) + n1 * d
            out.append((q.x, q.y))
        return np.array(out)

    def open_(self, c, z):
        """Is there an opening between column c and the next at this height?"""
        a, b = self.cols[c], self.cols[(c + 1) % len(self.cols)]
        if a[1] == "arc" or b[1] == "arc" or a[0] != b[0]:
            return False
        t = (a[2] + b[2]) / 2
        return any(o["edge"] == a[0] and abs(t - o["t"]) < o["w"] / 2 and o["z0"] - 1e-3 < z < o["z1"] + 1e-3 for o in self.holes)

    def skin(self, bm, rows, up=True, skip=None):
        """Strips between rows (inset, height, material). up: a wall or ceiling; otherwise a floor."""
        lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
        R = [self.rail(d) for d, _, _ in rows]
        base = self.rail(0)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(base, -1, 0) - base, axis=1))])
        high = np.concatenate([[0], np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(rows, rows[1:])])])
        N, made = len(base), {}

        def vert(c, k):
            c %= N
            d, z, _ = rows[k]
            g = self.cols[c][3] and up and (.10 < z < .90 or .94 < z < self.H - .16) and d < .1
            x, y = R[k][c]
            if g:
                n = self.inw[self.cols[c][0]]
                x, y = x - n.x * .007, y - n.y * .007
            key = round(x, 4), round(y, 4), round(z, 4)
            if key not in made:
                made[key] = bm.verts.new((x, y, self.floor + z))
            return made[key]
        for k in range(len(rows) - 1):
            zm = (rows[k][1] + rows[k + 1][1]) / 2
            for c in range(N):
                if up and self.open_(c, zm):
                    continue
                q = [(c, k), (c, k + 1), (c + 1, k + 1), (c + 1, k)] if up else [(c, k), (c + 1, k), (c + 1, k + 1), (c, k + 1)]
                vs = [vert(*p) for p in q]
                if len(set(vs)) < 3 or len(set(vs)) < 4 and len({id(v) for v in vs}) < 3:
                    continue
                keep = [i for i, v in enumerate(vs) if v is not vs[i - 1]]
                if len(keep) < 3:
                    continue
                try:
                    f = bm.faces.new([vs[i] for i in keep])
                except ValueError:
                    continue
                m = (base[c] + base[(c + 1) % N]) / 2
                key = self.look(rows[k][2], m[0], m[1])
                if self.cols[c][3] and self.cols[(c + 1) % N][3] and up and zm < self.H - .16 and rows[k][0] < .1 and rows[k][2] not in ("DARK", "BRONZE"):
                    key = "DARK"
                f.material_index = globals()[key]
                if up:
                    f[drawn] = 1
                    for l, i in zip(f.loops, keep):
                        cc, kk = q[i]
                        l[lay].uv = along[cc], high[kk]

    def fill(self, bm, d, z, key, up, holes=(), keep=None):
        """The middle of a floor (up) or ceiling inside inset d. keep: a function of (x, y) that says where."""
        R = [tuple(p) for p in self.rail(d)]
        ring = [p for i, p in enumerate(R) if math.dist(p, R[i - 1]) > 1e-4]
        sheet(bm, ring, self.floor + z, lambda x, y: globals()[self.look(key, x, y)], up, holes, keep)

    def build(self, name, parent=None, holes=(), ceiling_holes=(), keep=None, recess=None):
        """Walls, floor and ceiling as three meshes."""
        H = self.H
        b = bmesh.new()
        self.skin(b, self.prof)
        walls = finish(b, name + "_Walls", parent, recalc=False, sharp=38)
        b = bmesh.new()
        last = self.prof[-1]
        self.fill(b, last[0], last[1], last[2], False, ceiling_holes, keep)
        if recess:
            recess(b, self)
        ceiling = finish(b, name + "_Ceiling", parent, recalc=False)
        b = bmesh.new()
        if self.runner:
            e = self.runner if self.runner is not True else .60
            self.skin(b, [(.030, 0, self.deck), (e, 0, "BRONZE"), (e + .014, 0, self.inlay), (e + .02, 0, self.inlay)], up=False)
            self.fill(b, e + .02, 0, self.inlay, True, holes)
        else:
            self.fill(b, .030, 0, self.deck, True, holes)
        return walls, ceiling, finish(b, name + "_Floor", parent, recalc=False)

    def collide(self, name, parent=None, floor=True):
        """Boxes behind every wall, over the ceiling and under the floor. Openings stay open."""
        f, H, k = self.floor, self.H, 0
        for i in range(self.n):
            M = Matrix.Translation((*self.P[i], f)) @ Matrix((Vector((*self.dir[i], 0)), Vector((*self.inw[i], 0)), Z)).transposed().to_4x4()
            cuts = sorted([o for o in self.holes if o["edge"] == i], key=lambda o: o["t"])
            a = -.02 if self.bend[i] else .02
            parts = []
            for l, r in sorted({(round(o["t"] - o["w"] / 2, 4), round(o["t"] + o["w"] / 2, 4)) for o in cuts}):
                parts.append((a, l, 0, H))
                up = 0                           # openings above each other, as in a shaft
                for o in sorted((o for o in cuts if abs(o["t"] - (l + r) / 2) < .01), key=lambda o: o["z0"]):
                    parts.append((l, r, up, o["z0"]))
                    up = o["z1"]
                parts.append((l, r, up, H))
                a = r
            parts.append((a, self.len[i] + (.02 if self.bend[(i + 1) % self.n] else -.02), 0, H))
            for l, r, z0, z1 in parts:
                if r - l > .03 and z1 - z0 > .03:
                    k += 1
                    block(f"Collision_{name}_Wall_{k:02d}", M @ T3((l + r) / 2, -.04, (z0 + z1) / 2), (r - l, .10, z1 - z0), parent)
        for j, (x0, x1, y0, y1) in enumerate(self.tiles(), 1):
            if floor:
                block(f"Collision_{name}_Floor_{j:02d}", T3((x0 + x1) / 2, (y0 + y1) / 2, f - .1), (x1 - x0, y1 - y0, .2), parent)
            block(f"Collision_{name}_Ceiling_{j:02d}", T3((x0 + x1) / 2, (y0 + y1) / 2, f + H + .05), (x1 - x0, y1 - y0, .1), parent)

    def tiles(self):
        """The outline as few rectangles: x0, x1, y0, y1."""
        ys, out = sorted({round(p.y, 4) for p in self.P}), []
        for y0, y1 in zip(ys, ys[1:]):
            m = (y0 + y1) / 2
            xs = sorted(a.x for a, b in zip(self.P, self.P[1:] + self.P[:1]) if (a.y > m) != (b.y > m))
            for x0, x1 in zip(xs[::2], xs[1::2]):
                old = next((t for t in out if abs(t[0] - x0) < 1e-4 and abs(t[1] - x1) < 1e-4 and abs(t[3] - y0) < 1e-4), None)
                if old:
                    old[3] = y1
                else:
                    out.append([x0, x1, y0, y1])
        return out

    def handrail(self, bm, skip=(), z=.99, d=.085, r=.019):
        """A dark grip rail on bronze brackets along every wall, with breaks at openings and at `skip`: (x, y, width). It is also what people
        pull themselves along by when the ship is weightless."""
        gaps = [(o["edge"], o["t"], o["w"] / 2 + .17) for o in self.holes if o["z0"] < z < o["z1"] + .1]
        gaps += [(*self.near(x, y), w / 2 + .05) for x, y, w in skip]
        line, R = [], self.rail(d)
        for c, (i, kind, a, g) in enumerate(self.cols):
            if g:
                continue
            line.append((R[c], i, a if kind == "line" else 0 if a < .8 else 0))
        pts = []                                 # the whole way round, with points exactly at the ends of every gap
        for i in range(self.n):
            lo = max(self.r[i], d) + (.10 if self.bend[i] else 0)
            hi = self.len[i] - max(self.r[(i + 1) % self.n], d) - (.10 if self.bend[(i + 1) % self.n] else 0)
            arc = [R[c] for c, q in enumerate(self.cols) if q[0] == i and q[1] == "arc"]
            if self.bend[i]:                     # a wide, easy bend in a room's corner
                c0, rad = self.P[i] + (self.inw[i - 1] + self.inw[i]) * (d + .14), .14
                arc = [tuple(c0 - (self.inw[i - 1] * math.cos(a) + self.inw[i] * math.sin(a)) * rad) for a in np.linspace(0, math.pi / 2, 7)]
            pts += [(Vector((*p, 0)), None) for p in arc]
            cuts = sorted([(max(t - w, lo), min(t + w, hi)) for e, t, w in gaps if e == i])
            a = lo
            for l, h in cuts + [(hi, hi)]:
                P = self.P[i] + self.inw[i] * d
                if l - a > .25:
                    steps = np.linspace(a, l, max(2, int((l - a) / 1.2) + 1))
                    pts += [(Vector((*(P + self.dir[i] * t), 0)), (i, t)) for t in steps]
                if (l, h) != (hi, hi):
                    pts.append(None)
                a = max(a, h)
        k = next((j for j, p in enumerate(pts) if p is None), None)
        runs, now = [], []
        for p in (pts[k + 1:] + pts[:k + 1] if k is not None else pts):
            if p is None:
                runs.append(now)
                now = []
            else:
                now.append(p)
        if now:
            runs.append(now + ([now[0]] if k is None else []))
        for run in runs:
            if len(run) < 2 or sum((a[0] - b[0]).length for a, b in zip(run, run[1:])) < .30:
                continue
            q = [p for p, _ in run]
            z_ = Z * (self.floor + z)
            if k is not None:                    # both ends turn back into the wall
                ends = []
                for p, nxt in ((q[0], q[1]), (q[-1], q[-2])):
                    i = self.near(p.x, p.y)[0]
                    n, t = Vector((*self.inw[i], 0)), (nxt - p).normalized()
                    ends.append([p - n * (d + .005), p - n * .045, p - n * .012 + t * .012, p + t * .045])
                q = ends[0] + q[1:-1] + ends[1][::-1]
            sweep(bm, [p + z_ for p in q], r, EDGE, 16)
            if k is not None:
                for p in (q[0], q[-1]):
                    i = self.near(p.x, p.y)[0]
                    n = Vector((*self.inw[i], 0))
                    revolve(bm, [(r * 1.9, .001), (r * 1.9, .004), (r * 1.6, .008), (r, .008)], BRONZE, facing(p + n * .005 + z_, n), 24, closed=False)
            far = 0
            for (a, ia), (b, ib) in zip(run, run[1:]):
                far += (b - a).length
                if ia and ib and ia[0] == ib[0] and far > 1.1:
                    far, n = 0, Vector((*self.inw[ia[0]], 0))
                    m = (a + b) / 2 - n * d + z_
                    sweep(bm, smooth([m + n * u + Z * v for u, v in ((0, -.085), (.035, -.083), (.072, -.062), (d, -.014))], 4), .0075, BRONZE, 10)
                    revolve(bm, [(.022, 0), (.022, .004), (.018, .007), (0, .007)], BRONZE, facing(m - Z * .085, n), 20, closed=False)

    def rib(self, bm, x, y, half, key="SHADE", wide=.10, proud=.045):
        """A frame of the hull that shows: up one wall, over the ceiling and down the other. (x, y): its foot on one wall; half: half the hallway's width."""
        i, _ = self.near(x, y)
        d = Vector((*self.dir[i], 0))
        n = Vector((*self.inw[i], 0))
        foot = Vector((x, y, self.floor))
        H = self.H
        path = [(-.01, .945), (0, H - .39), (.010, H - .31), (.040, H - .235), (.095, H - .180), (.170, H - .152), (.30, H - .142), (.45, H - .125), (.60, H - .070), (.70, H - .045), (half, H - .034)]
        path += [(2 * half - a, z) for a, z in reversed(path[:-1])]
        loops = []
        for k, (a, z) in enumerate(path):
            p, q = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
            v = Vector((q[1] - p[1], -(q[0] - p[0]))).normalized()               # into the hallway
            o = n * v.x + Z * v.y
            c = foot + n * a + Z * z
            e = proud * (.35 if k in (0, len(path) - 1) else 1)
            s = wide / 2
            loops.append([c + d * s - o * .02, c + d * s + o * (e - .010), c + d * (s - .010) + o * e, c - d * (s - .010) + o * e, c - d * s + o * (e - .010), c - d * s - o * .02])
        loft(bm, loops, globals()[key])
        return foot, d, n


def sheet(bm, ring, z, mat, up=True, holes=(), keep=None, step=1.2):
    """A flat sheet with holes. mat: a material or a function of (x, y)."""
    coords, edges = [], []
    for chain in (ring, *holes):
        k = len(coords)
        coords += [tuple(p) for p in chain]
        edges += [(k + i, k + (i + 1) % len(chain)) for i in range(len(chain))]
    P = np.array(ring)
    lo, hi = P.min(0), P.max(0)
    G = np.array([(x, y) for x in np.arange(lo[0] + step / 2, hi[0], step) for y in np.arange(lo[1] + step / 2, hi[1], step)]).reshape(-1, 2)
    if len(G):
        rim = np.array(coords)
        ok = inside(P, G) & (np.min(np.hypot(*(G[:, None] - rim[None]).transpose(2, 0, 1)), axis=1) > step * .3)
        for h in holes:
            ok &= ~inside(np.array(h), G)
        coords += [tuple(p) for p in G[ok]]
    res = delaunay_2d_cdt([Vector(c) for c in coords], edges, [], 0, 1e-6, False)
    c = np.array([np.mean([res[0][i] for i in f], 0) for f in res[2]])
    ok = inside(P, c)
    for h in holes:
        ok &= ~inside(np.array(h), c)
    vs = {}
    for f, m, good in zip(res[2], c, ok):
        if good and (keep is None or keep(*m)):
            for i in f:
                if i not in vs:
                    vs[i] = bm.verts.new((*res[0][i], z))
            bm.faces.new([vs[i] for i in (f if up else f[::-1])]).material_index = mat(*m) if callable(mat) else mat


def block(name, m, size, parent=None):
    """A collision box."""
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))
    ob = finish(b, name, parent)
    return hidden(ob)


# ================================================================ doors
def arch(w, h, r, g, n=9):
    """A doorway's outline from the left foot over the top to the right foot, grown by g. The inner corners are round, the outer ones tighter."""
    R = r + g if g < .05 else .045
    cx, cz = w / 2 + g - R, h + g - R
    left = [(-cx - R * math.cos(a), cz + R * math.sin(a)) for a in np.linspace(0, math.pi / 2, n)]
    return [(-w / 2 - g, -.004)] + left + [(-x, z) for x, z in reversed(left)] + [(w / 2 + g, -.004)]


def frame(bm, F, w, h, near_, far_, case="SHADE", lining="SHADE", slot=.032, both=True):
    """A door's frame in the wall frame F (origin in the middle of the wall's thickness): casings that stand proud of both walls and a lining
    between them, with the slot that the leaves run in. near_, far_: how far the two wall faces lie from the middle."""
    C, B, L, D = (globals()[k] for k in (case, "BRONZE", lining, "DARK"))
    side = [(.120, -.012, C), (.120, .038, C), (.117, .045, C), (.110, .048, C), (.034, .048, B), (.030, .056, B), (.022, .060, B), (.010, .060, B), (.003, .057, B), (0, .050, L)]
    rows = [(g, -near_ - l, m) for g, l, m in side] + ([(0, -slot, D), (.018, -slot, D), (.018, slot, D)] if slot else [])
    rows += [(0, slot or 0, L)] + ([(g, far_ + l, m) for (g, l, _), m in zip(side[::-1], [B, B, B, B, B, C, C, C, C, C])] if both else [(0, far_, L)])
    loft(bm, [[F @ Vector((x, y, z)) for x, z in arch(w, h, .17, g)] for g, y, _ in rows], lambda i, k: rows[i][2], closed=False, cap=False)
    box(bm, F @ T3(0, (far_ - near_) / 2 - (0 if both else .03), -.004), (w + .03, near_ + far_ + (.11 if both else .05), .016), BRONZE, .003)      # threshold, flush with both floors


LEAVES = {}


def leaf(w, h, s, kind):
    """The mesh of one leaf, hung at the middle of the doorway, s: the side it slides to. Both faces are finished."""
    key = round(w, 3), round(h, 3), s, kind
    if key in LEAVES:
        return LEAVES[key]
    b, k = bmesh.new(), w / 2 + .010
    body = PALE if kind == "street" else PEARL    # "private" is a home's door without a window
    t = .040
    box(b, (s * (k / 2 + .004), 0, h / 2 + .006), (k - .008, t, h + .010), body)
    soften(b, .005, 3)
    box(b, (s * .004, 0, h / 2), (.008, t - .012, h), DARK)
    for f in (-1, 1):                            # the two faces
        m = facing((s * (k / 2 + .002), f * t / 2, 0), Y * f)
        u = s * f * -1                           # where the other leaf is, seen on this face
        if kind == "pressure":
            for y in (.34, 1.02, 1.78):
                rounded(b, m @ T3(0, y, .0015), (k - .10, .050, .006), SHADE, .002, 1)
            framed(b, flat_at(m @ T3(-.13, 1.22)), .26, .40, r=.05, rim=.020, high=.0062, fill=TINT, bend=1)
            for y in (.10, .145, .19):
                rounded(b, m @ T3(0, y, .0015), (k - .10, .022, .003), BLUE, .001, 1)
            for x in (-k / 2 + .05, k / 2 - .05):
                for y in (.34, 1.02, 1.78):
                    fastener(b, m @ T3(x * .86, y, .0046), .007)
        else:
            if kind != "private":
                framed(b, flat_at(m @ T3(-.10 if w < 1.5 else -.16, 1.06)), .20 if w < 1.5 else .32, .62, r=.05, rim=.016, high=.0062, fill=TINT, bend=1)
            if kind == "street":
                for y in (.38, .42, .46):
                    rounded(b, m @ T3(0, y, .0015), (k - .09, .020, .003), BLUE, .001, 1)
                for y in (.20, .72, 1.92):
                    rounded(b, m @ T3(0, y, .0015), (k - .07, .010, .003), SHADE, .001, 1)
            else:
                for y in (.16, .86, h - .14):
                    rounded(b, m @ T3(0, y, .0015), (k - .06, .012, .003), BRONZE, .001, 1)
        g = m @ T3(u * (k / 2 - .060), 1.0, 0)   # a sunk pull, so that the leaf can slide into the wall
        framed(b, flat_at(g @ T3(-.021, -.11, .0005)), .042, .22, r=.020, rim=.006, high=.0055, fill=DARK, bend=1, mat=BRONZE)
    ob = finish(b, f"DoorLeaf_{kind}_{len(LEAVES):02d}")
    LEAVES[key] = ob.data
    bpy.data.objects.remove(ob)
    return LEAVES[key]


def door(name, F, w, h, gap, kind="street", seal=False, parent=None, near_=None, both=True):
    """A sliding door in the wall frame F, whose origin lies on the floor in the middle of the wall. gap: from one wall face to the other.
    Makes Door_nn (-Y points into the hallway), its leaves Door_nn_P and _S, Trigger_nn, collision and the clip Door_nn_Open."""
    a = gap / 2 if near_ is None else near_
    top = pivot(name, F.translation, parent, F.to_euler())
    b = bmesh.new()
    frame(b, Matrix(), w, h, a, gap - a, both=both)
    finish(b, name + "_Frame", top)
    for s, t in ((1, "P"), (-1, "S")):
        p = pivot(f"{name}_{t}", (0, 0, 0), top)
        ob = bpy.data.objects.new(f"{name}_{t}_Leaf", leaf(w, h, s, kind))
        bpy.context.collection.objects.link(ob)
        ob.parent = p
        block(f"Collision_{name}_{t}", T3(s * w / 4, 0, h / 2), (w / 2, .06, h), p)
        clip(f"{name}_Open", p, "location", [(1, (0, 0, 0)), (24, (s * (w / 2 - .02), 0, 0))])
    for s in (1, -1):
        block(f"Collision_{name}_Jamb_{'P' if s > 0 else 'S'}", T3(s * (w / 2 + .06), (gap - 2 * a) / 2, h / 2), (.11, gap + .05, h), top)
    block(f"Collision_{name}_Top", T3(0, (gap - 2 * a) / 2, h + .06), (w + .22, gap + .05, .11), top)
    block(f"Collision_{name}_Sill", T3(0, (gap - 2 * a) / 2, -.1), (w + .02, gap + .02, .2), top)
    block("Trigger_" + name.removeprefix("Door_"), T3(0, 0, h / 2), (w, 2.2, h), top)
    if seal:                                     # a door at a joint: dogs slide out of the frame over the leaves and hold them against the pressure
        b = bmesh.new()
        for s in (1, -1):
            for z in (.45, 1.15, 1.85):
                for g in (-1, 1):
                    rounded(b, T3(s * (w / 2 + .002), g * -.058, z) @ T3(-s * .003), (.008, .050, .085), DARK, .002, 1)
        for g in (-1, 1):
            y = (-a if g < 0 else gap - a) + g * .032
            rounded(b, T3(0, y, h + .077), (.66, .016, .030), DARK, .006)
        finish(b, name + "_Seal", top)
        for s, t in ((1, "P"), (-1, "S")):
            p, b = pivot(f"{name}_Dogs_{t}", (0, 0, 0), top), bmesh.new()
            for z in (.45, 1.15, 1.85):
                for g in (-1, 1):
                    rounded(b, T3(s * (w / 2 + .050), g * -.058, z), (.090, .034, .066), BRONZE, .007)
            finish(b, f"{p.name}_Mesh", p)
            clip(f"{name}_Seal", p, "location", [(1, (0, 0, 0)), (18, (-s * .075, 0, 0))])
        b = bmesh.new()
        for g in (-1, 1):
            y = (-a if g < 0 else gap - a) + g * .039
            rounded(b, T3(0, y, 0), (.62, .010, .016), ALARM, .004)
        glow = finish(b, f"{name}_SealLight", top, (0, 0, h + .077))
        clip(f"{name}_Seal", glow, "scale", [(1, (.02, 1, .02)), (10, (.02, 1, .02)), (18, (1, 1, 1))])
    return top


def bulkhead(name, F, H, half=1.35, w=1.8, h=2.2, parent=None):
    """A frame of the hull that can close off a hallway. F: on the floor in the middle of the hallway, -Y along it.
    Its two leaves rest in the walls; Bulkhead_nn_Close brings them together."""
    top = pivot(name, F.translation, parent, F.to_euler())
    b, t = bmesh.new(), .15
    frame(b, Matrix(), w, h, t, t, case="SHADE")
    n = len(arch(w, h, .17, 0))
    e = [(-half - .02, -.004)] + [(-half - .02 + .08 * (1 - math.cos(a)), H - .03 - .08 * (1 - math.sin(a))) for a in np.linspace(0, math.pi / 2, (n - 2) // 2)]
    outer = e + [(-x, z) for x, z in reversed(e)]
    for s in (-1, 1):
        rows = [(outer, s * (t - .06)), (outer, s * (t - .012)), ([(x * .992, z * .996) for x, z in outer], s * t), (arch(w, h, .17, .115), s * t)]
        loft(b, [[Vector((x, y, z)) for x, z in ring] for ring, y in rows], PEARL, closed=False, cap=False)
        loft(b, [[Vector((x, s * (t + l), z)) for x, z in arch(w, h, .17, g)] for g, l in ((.166, -.004), (.166, .005), (.162, .008), (.138, .008), (.134, .005), (.134, -.004))], RED, closed=False, cap=False)
        if H > 2.65:
            stencil(b, facing((0, s * t, h + .245), Y * s), "B-" + name[-2:], .085)
        x = s * (w / 2 + .285)                   # the hand pump that closes it without power
        g = facing((x, s * t, 1.25), Y * s)
        plate(b, flat_at(g @ T3(-.09, -.16)), .18, .32, RED, .008, .02, pull=False)
        pull(b, g @ T3(0, 0, .008), .15)
    finish(b, name + "_Frame", top)
    for s, k in ((1, "P"), (-1, "S")):
        p = pivot(f"{name}_{k}", (s * (w / 2 - .02), 0, 0), top)
        ob = bpy.data.objects.new(f"{name}_{k}_Leaf", leaf(w, h, s, "pressure"))
        bpy.context.collection.objects.link(ob)
        ob.parent = p
        block(f"Collision_{name}_{k}", T3(s * (w / 4 + .01), 0, h / 2), (w / 2 - .02, .06, h), p)
        clip(f"{name}_Close", p, "location", [(1, (s * (w / 2 - .02), 0, 0)), (20, (0, 0, 0))])
        block(f"Collision_{name}_Jamb_{k}", T3(s * (w / 2 + half + .04) / 2, 0, H / 2), (half - w / 2 + .02, 2 * t + .06, H), top)
    block(f"Collision_{name}_Top", T3(0, 0, (h + H) / 2 + .02), (w + .1, 2 * t + .06, H - h - .04), top)
    b = bmesh.new()
    for s in (-1, 1):
        rounded(b, T3(0, s * (t + .054), 0), (.50, .012, .018), ALARM, .004)
    glow = finish(b, f"{name}_Light", top, (0, 0, h + .077))
    clip(f"{name}_Close", glow, "scale", [(1, (.02, 1, .02)), (6, (1, 1, 1)), (20, (1, 1, 1))])
    return top


def front(name, F, w, h, proud, wide, high=None, parent=None, band=None, lip=.03, reach=.16):
    """Round the door of a finished room, which brings its own leaves and lining: a deep casing in front of the hallway wall that the leaves
    slide behind. F: wall frame on the floor at the hallway's wall face."""
    top = pivot(name, F.translation, parent, F.to_euler())
    b = bmesh.new()
    high = high or h + .34
    hw, r, y1 = w / 2 + lip, .17 + lip, -proud
    inner = arch(w, h, .17, lip)
    n = len(inner)
    e = .020
    outer = lambda g: [(-wide / 2 - g, -.004)] + [(-wide / 2 - g + .06 * (1 - math.cos(a)), high + g - .06 * (1 - math.sin(a))) for a in np.linspace(0, math.pi / 2, (n - 2) // 2)]     # noqa: E731
    whole = lambda g: (lambda q: q + [(-x, z) for x, z in reversed(q)])(outer(g))     # noqa: E731
    at = lambda ring, y: [Vector((x, y, z)) for x, z in ring]     # noqa: E731
    M = globals()[band] if band else PALE
    loft(b, [at(whole(0), .01), at(whole(0), y1 + e), at(whole(-e * .3), y1 + e * .3), at(whole(-e), y1)], M, closed=False, cap=False)
    loft(b, [at(whole(-e), y1), at(arch(w, h, .17, lip + .045), y1)], M, closed=False, cap=False)
    loft(b, [at(arch(w, h, .17, g), y) for g, y in ((lip + .045, y1), (lip + .042, y1 - .010), (lip + .034, y1 - .015), (lip + .010, y1 - .015), (lip + .002, y1 - .010), (lip, y1), (lip, .02))], BRONZE, closed=False, cap=False)
    box(b, T3(0, (reach - proud - .005) / 2, -.004), (w + .05, reach + proud + .005, .016), BRONZE, .003)
    if wide > w + 1.2:                           # a wide front carries the emergency gear
        x = (w / 2 + wide / 2 + .07) / 2         # wide enough for the gear on one side and the state of the section on the other
        locker(b, T3(-x, y1, 0))
        board(b, facing((x, y1, 1.60), -Y), "STATUS", .62)
    finish(b, name + "_Casing", top)
    for s in (1, -1):
        k = (wide - w) / 2 - lip
        block(f"Collision_{name}_{'P' if s > 0 else 'S'}", T3(s * (wide - k) / 2, -proud / 2, high / 2), (k, proud, high), top)
    block(f"Collision_{name}_Top", T3(0, -proud / 2, (high + h + lip) / 2), (wide, proud, high - h - lip), top)
    block(f"Collision_{name}_Sill", T3(0, .03, -.1), (w + .05, .36, .2), top)
    return top


# ================================================================ what hangs on the walls
def sign(bm, m, name, w=.56):
    """A lit sign: m is the middle of its back on the wall, Z out of the wall, Y up."""
    h = w * 192 / 1024
    rounded(bm, m @ T3(0, 0, .008), (w + .030, h + .030, .016), SHADE, .007)
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2, .016)), w, h, name, r=.010, rim=.007, high=.005, bend=1, mat=BRONZE)


def in_use(bm, name, m, parent, w=.24):
    """Says only whether a room is free. The lit frame `name` stands around "Free", and a game moves it down by row_m when the room is in use."""
    h = w * 192 / 307
    rounded(bm, m @ T3(0, 0, .008), (w + .030, h + .030, .016), SHADE, .007)
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2, .016)), w, h, "IN USE", r=.010, rim=.007, high=.005, bend=1, mat=BRONZE)
    u, v = w - .12 * h, .41 * h
    b = bmesh.new()
    loft(b, [ring_of(flat_at(T3(0, 0, 0)), -u / 2, u / 2, -v / 2, v / 2, g, l, .008, m=1) for g, l in ((.004, .0), (.004, .003), (.000, .003), (.000, .0))], LIT, cap=False)
    ob = finish(b, name, parent)
    ob.matrix_basis = m @ T3(0, h / 2 - .275 * h, .0192)
    ob["row_m"], ob["states"] = round(.45 * h, 5), ["free", "in use"]


def overhead(bm, F, ahead, back=(), w=.84, up=2.33):
    """Direction signs across a hallway, where the way divides. F: on the floor in the middle of the hallway. Whoever walks along its +Y reads
    `ahead`, whoever comes the other way `back`: up to two (name, way), with way "left", "ahead" or "right". hang() gives it its rods."""
    h, box_ = w * 192 / 1024, .185
    n = max(len(ahead), len(back))
    wide = n * (w + box_) + .05
    m = F @ facing((0, 0, up), -Y)
    rounded(bm, m, (wide, h + .05, .044), SHADE, .012)
    for turn, names in ((0, ahead), (math.pi, back)):
        q = m @ Matrix.Rotation(turn, 4, "Y")
        for i, (name, way) in enumerate(names):
            x = (i - (len(names) - 1) / 2) * (w + box_)
            s = 1 if way == "right" else -1          # the arrow stands on the side that it points to
            framed(bm, flat_at(q @ T3(x - s * box_ / 2 - w / 2, -h / 2, .022)), w, h, name, r=.010, rim=.007, high=.006, bend=1, mat=BRONZE)
            a = q @ T3(x + s * w / 2, 0, .022) @ Matrix.Rotation({"ahead": 0, "right": -math.pi / 2, "left": math.pi / 2}[way], 4, "Z")
            shape = [(0, .052), (-.050, -.002), (-.017, -.002), (-.017, -.050), (.017, -.050), (.017, -.002), (.050, -.002)]
            loft(bm, [[a @ Vector((u, v, d)) for u, v in shape] for d in (-.004, .0034)], SHADE, cap=False)
            f = bm.faces.new([bm.verts.new(a @ Vector((u, v, .0034))) for u, v in shape])
            f.material_index = DISPLAY
            for l, (u, v) in zip(f.loops, shape):
                l[bm.loops.layers.uv.verify()].uv = picture_uv("WHITE", u * 8 + .5, v * 8 + .5)
    return m, wide, h


def hang(bm, F, wide, h, top, up=2.33):
    """The two rods that hold an overhead sign, from its upper edge to the ceiling at `top`."""
    for s in (1, -1):
        x = s * (wide / 2 - .22)
        sweep(bm, [F @ Vector((x, 0, up + h / 2 + .015)), F @ Vector((x, 0, top + .01))], .009, BRONZE, 12)
        revolve(bm, [(.030, 0), (.030, -.005), (.024, -.010), (0, -.010)], BRONZE, F @ T3(x, 0, top), 20, closed=False)


def flag(bm, m, name, w=.56):
    """The same sign on a bracket across the hallway, lit on both sides, for whoever walks along. m: its foot on the wall, Z out of the wall."""
    h = w * 192 / 1024
    for y in (-h * .3, h * .3):
        sweep(bm, [m @ Vector((0, y, -.005)), m @ Vector((0, y, .07))], .008, BRONZE, 12)
        revolve(bm, [(.022, 0), (.022, .004), (.018, .008), (0, .008)], BRONZE, m @ T3(0, y), 20, closed=False)
    c = m @ T3(0, 0, .065 + w / 2)
    rounded(bm, c, (.026, h + .034, w + .034), SHADE, .009)
    for s in (1, -1):
        q = c @ T3(s * .013) @ Matrix.Rotation(s * math.pi / 2, 4, "Y")
        framed(bm, flat_at(q @ T3(-w / 2, -h / 2)), w, h, name, r=.010, rim=.007, high=.005, bend=1, mat=BRONZE)


def wall_map(name, F, mat, here, place, parent=None, w=1.20, z=1.52, title=None):
    """Map_nn: a cast frame with the flat screen Map_nn_Screen (its UVs run 0 to 1 over the picture, and so does the TEXCOORD_1 that a game draws with) and the mark Map_nn_Here.
    F: wall frame on the floor. here: from maps.json, where the ship's places lie on the picture. place: (x, y) of this map."""
    h = w * 1500 / 2400
    top = pivot(name, F @ Vector((0, 0, z)), parent, F.to_euler())
    b, m = bmesh.new(), facing((0, 0, 0), -Y)
    at = flat_at(m @ T3(-w / 2, -h / 2))
    loft(b, [ring_of(at, 0, w, 0, h, g, l, .02, m=1) for g, l in ((.050, -.01), (.050, .024), (.046, .032), (.038, .036), (.012, .036), (.004, .032), (.001, .024), (0, .016))], SHADE, cap=False)
    for s in (1, -1):
        for y in (-h / 2 - .027, h / 2 + .027):
            fastener(b, m @ T3(s * (w / 2 - .03), y, .0355), .007)
    lamp = m @ T3(0, h / 2 + .075, .055)         # a reading lamp above it
    for s in (1, -1):
        sweep(b, smooth([m @ Vector(p) for p in ((s * .30, h / 2 + .030, .030), (s * .30, h / 2 + .060, .036), (s * .30, h / 2 + .074, .050))], 4), .006, BRONZE, 10)
    rounded(b, lamp, (.84, .026, .030), BRONZE, .010)
    rounded(b, lamp @ T3(0, -.0125, 0), (.80, .006, .016), LIT, .002, 1)
    finish(b, name + "_Frame", top)
    b = bmesh.new()
    lay = b.loops.layers.uv.verify()
    f = b.faces.new([b.verts.new(at(u * w, v * h, .018)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index = mat
    for l, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = uv
    scr = finish(b, name + "_Screen", top, recalc=False)
    scr["width_m"], scr["height_m"] = w, round(h, 4)
    for k in ("u0", "v0"):
        scr[k] = here[k]
    scr["u_per_m"], scr["v_per_m"] = here["per_m"]
    b = bmesh.new()                              # you are here
    d = facing((0, 0, 0), -Y)
    revolve(b, [(.0125, 0), (.0125, .0022), (.0108, .0034), (.0092, .0034), (.0084, .0026), (.0084, .0006), (0, .0006)], [BRONZE, BRONZE, BRONZE, BRONZE, BRONZE, ALARM], d, 28, closed=False)
    revolve(b, [(.0058, .0004), (.0054, .0032), (0, .0040)], LIT, d, 20, closed=False)
    u, v = here["u0"] + place[1] * here["per_m"][0], here["v0"] + place[0] * here["per_m"][1]
    return finish(b, name + "_Here", top, ((u - .5) * w, -.0186, (v - .5) * h), recalc=False)


def print_(bm, m, k, w, h, rim="SHADE"):
    """A framed picture on paper: m is its middle on the wall."""
    at = flat_at(m @ T3(-w / 2, -h / 2))
    loft(bm, [ring_of(at, 0, w, 0, h, g, l, .008, m=1) for g, l in ((.030, -.006), (.030, .022), (.027, .027), (.021, .029), (.006, .029), (.001, .026), (0, .020), (0, .010))], globals()[rim], cap=False)
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(at(u * w, v * h, .012)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index = PRINT
    for l, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = picture_uv(k, *uv)


def stencil(bm, m, text, h=.075):
    """A deck or frame number, such as "3-F21", on a dark plate. m: its middle on the surface, Z out."""
    w = h * .68
    W = w * len(text)
    rounded(bm, m @ T3(0, 0, .002), (W + .024, h + .024, .008), DARK, .003)
    at = flat_at(m @ T3(-W / 2, -h / 2, .0088))
    lay = bm.loops.layers.uv.verify()
    for k, c in enumerate(text):
        f = bm.faces.new([bm.verts.new(at(u, v, 0)) for u, v in ((k * w, 0), (k * w + w, 0), (k * w + w, h), (k * w, h))])
        f.material_index = PRINT
        g = GLYPHS.index(c) / 16 + (1 - .68) / 32
        for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l[lay].uv = picture_uv("GLYPHS", g + u * .68 / 16, v)


def board(bm, m, k, w, rim="SHADE"):
    """A lit board with one picture of the sheet, in a cast frame: m is its middle on the wall."""
    h = w * RECTS[k][3] / RECTS[k][2]
    rounded(bm, m @ T3(0, 0, .012), (w + .07, h + .07, .028), globals()[rim], .010)
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2, .0255)), w, h, k, r=.014, rim=.009, high=.006, bend=1, mat=BRONZE)
    for x in (-1, 1):
        for y in (-1, 1):
            fastener(bm, m @ T3(x * (w / 2 + .020), y * (h / 2 + .020), .0255), .006)


def locker(bm, F):
    """Breathing masks behind a door that anybody can open: sunk flush into the wall, where a passage has no room for more. F: wall frame on the floor."""
    m = F @ facing((0, 0, 1.38), -Y)
    at = flat_at(m @ T3(-.26, -.34))
    plate(bm, at, .52, .68, PEARL, .010, .030, pull=False)
    rounded(bm, m @ T3(0, .270, .0125), (.46, .090, .007), RED, .003)
    rounded(bm, m @ T3(0, .270, .0165), (.34, .030, .005), PEARL, .002)
    h = .30 * 192 / 1024
    framed(bm, flat_at(m @ T3(-.15, .135, .010)), .30, h, "Breathing masks", r=.006, rim=.005, high=.004, bend=1, mat=BRONZE)
    framed(bm, flat_at(m @ T3(-.18, -.22, .010)), .26, .30, r=.04, rim=.014, high=.008, fill=TINT, bend=1)
    rounded(bm, m @ T3(.175, -.07, .011), (.066, .26, .008), DARK, .003)
    g = m @ T3(.175, -.07, .013)                 # one pull opens it, also with a glove
    duty_kit.grab(bm, [g @ Vector(q) for q in ((0, -.09, 0), (0, -.088, .042), (0, .088, .042), (0, .09, 0))], .0105, RED)
    battery(bm, F @ facing((0, 0, .40), -Y))


def stores(bm, F, name, parent, open_=False):
    """The same emergency locker as in the duty rooms, standing against the wall. open_: fire gear. F: wall frame on the floor."""
    duty_kit.locker(bm, F @ facing((0, -.036, 0), -Y), open_)
    block(name, F @ T3(0, -.036 - duty_kit.DEEP / 2, .80), (duty_kit.BAY, duty_kit.DEEP, 1.6), parent)


def battery(bm, m, w=.40, h=.050):
    """A lamp that waits for a power loss. m: its middle on the wall."""
    duty_kit.battery_lamp(bm, flat_at(m @ T3(-w / 2, -h / 2, .001)), w, h, .006)


def water(bm, F):
    """A place to drink: a round basin with a spout and a button, where a child can reach it too. F: wall frame on the floor."""
    m = F @ T3(0, -.13, .80)
    rounded(bm, F @ facing((0, 0, 1.06), -Y) @ T3(0, 0, .003), (.46, .74, .014), PEARL, .006)
    revolve(bm, [(0, -.085), (.075, -.082), (.135, -.055), (.162, -.005), (.166, .006), (.162, .012), (.154, .010), (.146, -.004), (.118, -.042), (.06, -.062), (0, -.064)], PALE, m, 40, closed=False)
    revolve(bm, [(.022, -.0635), (.020, -.060), (0, -.060)], BRONZE, m, 20, closed=False)
    rounded(bm, F @ T3(0, -.035, .745), (.16, .08, .10), SHADE, .02)
    sweep(bm, smooth([F @ Vector(p) for p in ((0, -.005, 1.02), (0, -.05, 1.03), (0, -.10, 1.015), (0, -.122, .975))], 6), .011, BRONZE, 16)
    revolve(bm, [(.028, 0), (.028, .005), (.022, .009), (0, .009)], BRONZE, F @ facing((0, -.010, 1.02), -Y), 28, closed=False)
    button(bm, F @ facing((.13, -.010, 1.02), -Y), .020, FIELD)
    h = .36 * 192 / 1024
    framed(bm, flat_at(F @ facing((0, -.010, 1.31), -Y) @ T3(-.18, -h / 2)), .36, h, "Drinking water", r=.008, rim=.006, high=.005, bend=1, mat=BRONZE)


def window(bm, F, w=1.04, h=1.25, sill=.80, deep=.62):
    """A port with a thick frame: its opening in the wall is w + .04 by h + .04, so that the round corners of the frame cover it. F: wall frame on the floor."""
    at = flat_at(F @ facing((0, 0, 0), -Y) @ T3(-w / 2, sill))
    ring = lambda g, l: ring_of(at, 0, w, 0, h, g, l, .18, 10, 1)     # noqa: E731
    loft(bm, [ring(g, l) for g, l in ((.115, -.012), (.115, .038), (.111, .045), (.104, .048), (.030, .048), (.026, .058), (.020, .062), (.006, .062), (0, .056), (0, -.10), (0, -.11), (0, -deep))],
         lambda i, k: BRONZE if 3 < i < 8 else DARK if i == 9 else SHADE, cap=False)
    for l in (-.14, -deep + .10):                # two panes, so that either can fail
        loft(bm, [ring(g, l + q) for g, q in ((.002, .022), (-.026, .022), (-.030, .018), (-.030, -.018), (-.026, -.022), (.002, -.022))], DARK, cap=False)
        bm.faces.new([bm.verts.new(p) for p in ring(-.024, l)]).material_index = GLASS


# ================================================================ what stands along the walls. Each mesh is made once and used again
SHARED = {}


def again(name, make):
    """The mesh that make(bmesh) builds, made only once."""
    if name not in SHARED:
        b = bmesh.new()
        make(b)
        with layers.apart():
            ob = finish(b, name)
        SHARED[name] = ob.data
        bpy.data.objects.remove(ob)
    return SHARED[name]


def place(name, mesh, m, parent=None):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.matrix_basis = parent or root, m
    return layers.placed(ob)


COUNT = {}


def count(what):
    COUNT[what] = COUNT.get(what, 0) + 1
    return f"{what}_{COUNT[what]:02d}"


def bench(F, w=1.50, parent=None, cushion_=True):
    """A bench with its back to the wall, under the rail. Seat_nn markers say where people sit and which way they face (-Y)."""
    def make(b):
        for s in (1, -1):                        # a cast foot at each end, bolted to the floor
            rows = []
            for z, y0, y1, t in ((0, -.40, -.06, .060), (.012, -.40, -.06, .060), (.022, -.385, -.075, .034), (.12, -.345, -.115, .030), (.28, -.345, -.110, .030), (.385, -.395, -.065, .034), (.400, -.405, -.055, .060), (.408, -.405, -.055, .060)):
                rows.append([Vector((s * (w / 2 - .17) + x * t / 2, y, z)) for x, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))])
            loft(b, rows, SHADE)
        soften(b, .006, 2, 50)
        for k in range(4):
            rounded(b, T3(0, -.076 - k * .103, .423), (w, .090, .030), SHADE, .008, 3)
        if cushion_:
            for s in (1, -1):
                cushion(b, T3(s * w / 4, -.232, .434), w / 2 - .03, .395, .060, CLOTH, .02, 3 + s, 14, 12, .24)
    name = count("Bench")
    ob = place(name, again(f"Bench_{w:.2f}_{cushion_}", make), F, parent)
    block("Collision_" + name, F @ T3(0, -.232, .235), (w, .42, .47), parent)
    for x in (-w / 4, w / 4):
        SEATS.append(((F @ T3(x, -.25, 0)).translation, -(F.to_3x3() @ Y), parent))
    return ob


SEATS = []


def seats():
    """Makes the markers Seat_nn. Call it after solid_room.close(), which would look round from each of them."""
    for at, forward, parent in SEATS:
        empty(count("Seat"), at, forward, parent)


def planter(F, w=1.20, parent=None, kind=0, d=.36, h=.46):
    """A planter with a bronze rim, clay pebbles and growing plants. Its foot is hollow for shoes."""
    def make(b):
        rows = [(-.012, .0, 0), (-.012, .05, 0), (.0, .07, 0), (.0, h - .03, 0)]
        ring = lambda g, z: [Vector((x, y - d / 2 - .022, z)) for x, y in flat_ring(w, d, .05, g)]     # noqa: E731
        loft(b, [ring(g, z) for g, z in ((-.03, 0), (-.03, .060), (-.008, .066), (0, .074), (0, h - .030))], lambda i, k: DARK if i < 1 else BLUE if kind != 2 else PALE, cap=False)
        loft(b, [ring(g, z) for g, z in ((0, h - .030), (.010, h - .029), (.012, h - .024), (.012, h - .006), (.007, h), (-.016, h), (-.021, h - .006), (-.021, h - .06))], BRONZE, cap=False)
        sheet(b, [(x, y - d / 2 - .022) for x, y in flat_ring(w, d, .05, -.021)], h - .052, SOIL)
        rng = random.Random(7 + kind)
        pebbles(b, [(rng.uniform(-w / 2 + .05, w / 2 - .05), rng.uniform(-d + .03, -.072), h - .048) for _ in range(round(260 * w))], rng)
        n = round(w / .30)
        for k in range(n):
            x = -w / 2 + w * (k + .5) / n
            lean = lambda c: Vector((c.x, min(c.y, -.03 - .04 * abs(math.sin(c.z * 9))), c.z))     # noqa: E731  leaves don't grow into the wall
            plant(b, Vector((x + rng.uniform(-.03, .03), -d / 2 - .02 + rng.uniform(-.04, .03), h - .05)), (k + kind) % 2 == 0, rng, rng.uniform(.80, 1.10) * (1.15 if kind == 1 else 1), lean)
    name = count("Planter")
    ob = place(name, again(f"Planter_{w:.2f}_{kind}_{d:.2f}", make), F, parent)
    block("Collision_" + name, F @ T3(0, -d / 2 - .02, h / 2 + .1), (w + .02, d + .03, h + .2), parent)
    return ob


# ================================================================ where the ship greets
def letters(bm, m, word, high, mat=None, thick=.012):
    """Raised letters cut from metal, standing on m: X along the line, Z out of the wall. Centered."""
    path = os.path.join(HERE, "..", "ui", "fonts", "WatchkeeperSans-Bold.ttf")
    c = bpy.data.curves.new("Letters", "FONT")
    c.font = bpy.data.fonts.load(path, check_existing=True)
    c.body, c.size, c.align_x, c.align_y = word, high * 1.4, "CENTER", "CENTER"
    c.extrude, c.bevel_depth, c.bevel_resolution, c.resolution_u = thick / 2, .0016, 1, 5
    c.space_character = 1.12
    ob = bpy.data.objects.new("Letters", c)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.transform(m @ T3(0, 0, thick / 2))
    me.materials.clear()
    n = len(bm.faces)
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n:]:
        f.material_index = BRONZE if mat is None else mat
    bpy.data.objects.remove(ob)


def petals(bm, F, words, small, top=2.12, far=2.84):
    """The wall round a docking port: the ship as she looks from ahead, six armor petals that stand open round the way in, with her name and
    her home port on the two widest. F: wall frame on the floor in the middle of the door. A lit slot on each side sets the door apart."""
    m = F @ facing((0, 0, 0), -Y)
    mid, x0 = 1.12, .850
    for s in (1, -1):
        rounded(bm, m @ T3(s * .810, (top + .115) / 2, .024), (.030, top - .135, .056), LIT, .003, 1)
        rounded(bm, m @ T3(s * (x0 + far) / 2, (top + .115) / 2, .0225), (far - x0, top - .115, .065), BLUE, .012, 3)
        for t0, t1 in ((-17.5, 17.5), (21, 45.5), (-45.5, -21)):
            edge_in, edge_out = [], []
            for t in np.radians(np.linspace(t0, t1, 25)):
                lo = max(1.0, .925 / math.cos(t))
                hi = min(2.72, (far - .06) / math.cos(t), .945 / max(abs(math.sin(t)), 1e-6))
                edge_in.append((lo * math.cos(t), lo * math.sin(t)))
                edge_out.append((max(hi, lo + .004) * math.cos(t), max(hi, lo + .004) * math.sin(t)))
            P = np.array(edge_in + edge_out[::-1])
            c = P.mean(0)
            grow = lambda g: [(s * q[0], q[1]) for q in P + (P - c) / np.maximum(np.linalg.norm(P - c, axis=1), .05)[:, None] * g]     # noqa: E731
            up = lambda g, l: [m @ Vector((x, mid + y, l)) for x, y in grow(g)]                                                        # noqa: E731
            loft(bm, [up(.008, .050), up(.008, .064), up(.006, .066)], BRONZE)
            loft(bm, [up(0, .060), up(0, .084), up(-.002, .088), up(-.006, .090)], PALE)
    for s, w, q in ((-1, words[0], small[0]), (1, words[1], small[1])):
        letters(bm, m @ T3(s * 1.90, mid + .075, .089), w, .235)
        letters(bm, m @ T3(s * 1.90, mid - .170, .089), q, .100, thick=.008)


# ================================================================ lifts and ladders
def list_size(n, w):
    """Width of a deck list with n stops, its height, and from one stop to the next: the picture is cut off below the last one."""
    k = w * 816 / 512
    return w, k * (.130 + .142 * n), k * .142


def deck_list(bm, name, m, pic, decks, rest, w, parent):
    """The stops of a lift from top to bottom, with a button for each. The lit frame `name` stands around the deck that the car is at: it goes down
    by row_m for each deck in its list `decks`. m: the middle on the wall, Z out of it."""
    order = sorted(decks, key=lambda d: -decks[d])
    w, h, row = list_size(len(order), w)
    k = w * 816 / 512
    wide = w + .115
    rounded(bm, m @ T3(.040, .030, .012), (wide + .05, h + .11, .030), SHADE, .012)
    framed(bm, flat_at(m @ T3(-w / 2, -h / 2, .0265)), w, h, pic, r=.012, rim=.008, high=.006, bend=1, mat=BRONZE, crop=(0, 1 - h / k, 1, 1))
    y = lambda i: h / 2 - k * (.125 + .061) - i * row     # noqa: E731
    for i in range(len(order)):
        button(bm, m @ T3(w / 2 + .050, y(i), .027), .022, LIT if order[i] == rest else FIELD)
    b = bmesh.new()
    at = flat_at(T3(0, 0, 0))
    u, v = w - .07 * k, k * .122
    loft(b, [ring_of(at, -u / 2, u / 2, -v / 2, v / 2, g, l, .010, m=1) for g, l in ((.006, .0), (.006, .004), (.001, .004), (.001, .0))], LIT, cap=False)
    ob = finish(b, name, parent)
    ob.matrix_basis = m @ T3(0, y(order.index(rest)), .0305)
    ob["decks"], ob["row_m"], ob["at"] = order, round(row, 5), rest


def lift(name, outline, decks, rest, H=2.6, parent=None, hall_x=None):
    """A shaft and its closed car. decks: {deck id: floor height}. The node `name` is the car, standing at deck `rest`: a ride moves it in
    height to one of the markers <name>_Stop_<deck>. The car's own door has the clip <name>_Door_Open."""
    top = parent or root
    P = np.array(outline)
    (x0, y0), (x1, y1) = P.min(0), P.max(0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = 1 if hall_x < cx else -1                 # which side the car lies on, seen from the hallway
    low, high = min(decks.values()) - .45, max(decks.values()) + H + .3
    d_h = 2.2
    wall = [(0, 0, "GREY"), (0, high - low, "GREY"), (.05, high - low, "GREY")]
    shaft = Shell(outline, low, high - low, wall, [dict(at=(x0 if s > 0 else x1, cy), w=1.30, z0=z - low - .004, z1=z - low + d_h + .05) for z in decks.values()], convex=.05, seams=0, runner=False, deck="GREY")
    b = bmesh.new()
    shaft.skin(b, shaft.prof)
    shaft.fill(b, .05, high - low, "GREY", False)
    shaft.fill(b, 0, 0, "GREY", True)
    for t in (-1, 1):                            # guide rails the whole way, on clamps
        y = cy + t * (y1 - cy - .025)
        box(b, (cx, y, (low + high) / 2), (.07, .03, high - low - .02), SHADE)
        for z in np.arange(low + .6, high - .3, 1.6):
            box(b, (cx, y + t * .008, z), (.16, .030, .06), DARK, .004)
    finish(b, name + "_Shaft", top, recalc=False)
    shaft.collide(name + "_Shaft", top)
    for deck, z in decks.items():
        empty(f"{name}_Stop_{deck}", (cx, cy, z), (-s, 0, 0), top)

    z = decks[rest]
    car = pivot(name, (cx, cy, z), top)
    a, c = (x1 - x0) / 2 - .075, (y1 - y0) / 2 - .075
    room = [(-a + .05, -c + .05), (a - .05, -c + .05), (a - .05, c - .05), (-a + .05, c - .05)]
    prof = profile(H)
    k = Shell(room, 0, H, prof, [dict(at=(-s * (a - .05), 0), w=1.30, z0=0, z1=d_h + .05)], convex=.45, seams=0, runner=.42)
    k.build(name + "_Car", car)
    b = bmesh.new()                              # the car's outside, which only the shaft sees
    box(b, (0, 0, -.075), (2 * a, 2 * c, .10), DARK, .01)
    box(b, (0, 0, H + .055), (2 * a, 2 * c, .09), DARK, .01)
    for x, y, u, v in ((s * (a - .012), 0, .012, 2 * c - .012), (0, c - .012, 2 * a - .012, .012), (0, -c + .012, 2 * a - .012, .012)):
        box(b, (x, y, H / 2), (u, v, H + .1), SHADE)
    for t in (-1, 1):
        box(b, (-s * (a - .012), t * (c + .69) / 2, H / 2), (.012, c - .71, H + .1), SHADE)
        rounded(b, T3(0, t * (c + .018), .4), (.14, .04, .22), BRONZE, .01)
        rounded(b, T3(0, t * (c + .018), H - .4), (.14, .04, .22), BRONZE, .01)
    finish(b, name + "_Car_Outside", car)
    b = bmesh.new()
    back = T3(s * (a - .05), 0, 0) @ RZ(-90 if s > 0 else 90)                # wall frame of the wall opposite the door
    k.handrail(b, [(-s * (a - .05), 0, 1.5)])
    m = back @ facing((0, 0, 1.50), -Y)
    deck_list(b, name + "_Here_01", m, name, decks, rest, .50, car)          # where it is and where it can go: across from the door
    finish(b, name + "_Car_Fittings", car)
    side = T3(-s * .20, s * (c - .05), 0) @ RZ(0 if s > 0 else 180)          # and to the right of whoever steps in and turns round
    b = bmesh.new()
    deck_list(b, name + "_Here_02", side @ facing((0, 0, 1.45), -Y), name, decks, rest, .34, car)
    battery(b, T3(0, -s * (c - .05), 0) @ RZ(180 if s > 0 else 0) @ facing((0, 0, .56), -Y))
    finish(b, name + "_Car_Panel", car)
    for t, n in ((1, "Up"), (-1, "Down")):       # which way it is about to push
        b = bmesh.new()
        q = [(-.045, -.028), (.045, -.028), (.045, -.022), (.004, .034), (-.004, .034), (-.045, -.022)]
        loft(b, [[Vector((x * g, -l, z_ * g)) for x, z_ in q] for g, l in ((1, 0), (1, .003), (.92, .005))], LIT)
        ob = finish(b, f"{name}_Arrow_{n}", car)
        ob.matrix_basis = back @ T3(t * .09, -.030, 1.50 + list_size(len(decks), .50)[1] / 2 + .050) @ (Matrix() if t > 0 else Matrix.Rotation(math.pi, 4, "Y"))
    b = bmesh.new()
    F = T3(-s * (a - .0), 0, 0) @ RZ(90 if s > 0 else -90)
    frame(b, F @ T3(0, -.0, 0), 1.2, d_h, .05, .012, slot=0, both=False)
    box(b, F @ T3(0, .030, -.010), (1.28, .070, .028), BRONZE, .003)          # its sill reaches to a centimeter from the hallway's
    finish(b, name + "_Car_DoorFrame", car)
    for q, t in ((1, "P"), (-1, "S")):
        p = pivot(f"{name}_Door_{t}", F @ Vector((0, -.005, 0)), car, F.to_euler())
        ob = bpy.data.objects.new(f"{name}_Door_{t}_Leaf", leaf(1.2, d_h, q, "street"))
        bpy.context.collection.objects.link(ob)
        ob.parent = p
        block(f"Collision_{name}_Door_{t}", T3(q * .3, 0, d_h / 2), (.6, .05, d_h), p)
        o = p.location.copy()
        clip(f"{name}_Door_Open", p, "location", [(1, tuple(o)), (24, tuple(o + F.to_3x3() @ X * q * .58))])
    k.collide(name + "_Car", car)
    block(f"Collision_{name}_Sill", F @ T3(0, .03, -.1), (1.2, .20, .2), car)
    empty(f"{name}_Stand", (0, 0, 0), (-s, 0, 0), car)
    empty(count("Interact"), side @ Vector((0, -.6, 0)), side.to_3x3() @ Y, car)
    return car, shaft


def ladder(name, outline, decks, H=2.4, parent=None, hall_x=None, hues=None):
    """A ladder well: one climb past a landing with a railing at every deck. <name>_Stop_<deck> stands on the landing and looks at the
    rungs, <name>_Climb_Foot and _Head are the ends of the climb."""
    top = parent or root
    P = np.array(outline)
    (x0, y0), (x1, y1) = P.min(0), P.max(0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = 1 if hall_x < cx else -1                 # the rungs are on the far wall
    low, high = min(decks.values()), max(decks.values()) + H
    rows, T = [], high - low
    for deck, z in sorted(decks.items(), key=lambda q: q[1]):        # the deck's own color at each landing, pale between
        q = z - low
        rows += ([(.014, q - .19, "DARK")] if q else []) + [(.030, q, "DARK"), (.030, q + .088, "DARK"), (.014, q + .092, hues[deck]), (.014, q + .902, "BRONZE"), (.030, q + .906, "BRONZE"), (.030, q + .932, "BRONZE"), (0, q + .936, "PALE")]
    rows = [r if r[2] != "DARK" or i or True else r for i, r in enumerate(rows)] + [(0, T - .03, "PALE"), (.03, T, "PALE")]
    well = Shell(outline, low, T, rows, [dict(at=(x0 if s > 0 else x1, cy), w=1.30, z0=z - low - (.004 if z > low else 0), z1=z - low + 2.25) for z in decks.values()], convex=.16, seams=0, runner=False)
    b = bmesh.new()
    well.skin(b, well.prof)
    well.fill(b, .03, T, "PALE", False)
    finish(b, name + "_Walls", top, recalc=False, sharp=38)
    hx0, hx1 = (x1 - .98, x1 - .005) if s > 0 else (x0 + .005, x0 + .98)
    wide = .46
    hole = lambda g: [(x, y) for x, y in flat_ring(hx1 - hx0 + 2 * g, 2 * (wide + g), .10, 0, (hx0 + hx1) / 2, cy)]     # noqa: E731
    b = bmesh.new()
    G = bmesh.new()
    for deck, z in decks.items():
        q = z - low
        if q < .01:
            well.fill(b, .01, 0, "DECK", True)
            block(f"Collision_{name}_Floor_{deck}", T3(cx, cy, z - .1), (x1 - x0, y1 - y0, .2), top)
        else:                                    # a landing: 18 cm thick, with a round-edged well
            well.fill(b, .005, q, "DECK", True, [hole(.022)])
            well.fill(b, .005, q - .18, "PALE", False, [hole(.022)])
            loft(b, [[Vector((x, y, z + l)) for x, y in hole(g)] for g, l in ((.060, .0005), (.060, .006), (.054, .010), (.006, .010), (0, .004), (0, -.186), (.006, -.192), (.054, -.192), (.060, -.188), (.060, -.179))], BRONZE, cap=False)
            f = -s * 1
            edge = hx0 if s > 0 else hx1         # the hole's side towards the door
            xm = (x0 + edge) / 2 if s > 0 else (x1 + edge) / 2
            block(f"Collision_{name}_Floor_{deck}", T3(xm, cy, z - .09), (abs(edge - (x0 if s > 0 else x1)), y1 - y0, .18), top)
            for t, n in ((1, "P"), (-1, "S")):
                block(f"Collision_{name}_Floor_{deck}_{n}", T3((hx0 + hx1) / 2, cy + t * ((y1 - y0) / 2 + wide) / 2, z - .09), (hx1 - hx0, (y1 - y0) / 2 - wide, .18), top)
                y = cy + t * (wide + .075)       # railings on both sides, a gate bar on a spring across the front
                a_, b_ = edge + s * .02, (hx1 if s > 0 else hx0) - s * .05
                sweep(G, smooth([(a_, y, z), (a_, y, z + .55), (a_, y, z + .95), (a_ + s * .05, y, z + 1.05), (a_ + s * .15, y, z + 1.08), ((a_ + b_) / 2, y, z + 1.08), (b_, y, z + 1.08)], 5), .018, BRONZE, 16)
                sweep(G, [(a_, y, z + .56), (b_, y, z + .56)], .010, BRONZE, 12)
                sweep(G, [((a_ + b_) / 2, y, z), ((a_ + b_) / 2, y, z + 1.08)], .012, BRONZE, 12)
                for x in (a_, (a_ + b_) / 2):
                    revolve(G, [(.045, -.001), (.045, .006), (.038, .010), (.018, .010)], BRONZE, T3(x, y, z), 24, closed=False)
                for h_ in (.56, 1.08):
                    revolve(G, [(.036, -.001), (.036, .006), (.030, .010), (.010, .010)], BRONZE, facing((x1 - .001 if s > 0 else x0 + .001, y, z + h_), (-s, 0, 0)), 20, closed=False)
                    sweep(G, [(b_, y, z + h_), ((x1 if s > 0 else x0), y, z + h_)], .018 if h_ > 1 else .010, BRONZE, 14)
                block(f"Collision_{name}_Rail_{deck}_{n}", T3((a_ + b_) / 2, y, z + .55), (abs(b_ - a_), .05, 1.1), top)
    finish(b, name + "_Landings", top, recalc=False)
    lx = (x1 if s > 0 else x0) - s * .175        # the climb: two wooden-gripped stiles and a rung every 30 cm
    for t in (1, -1):
        sweep(G, [(lx, cy + t * .235, low), (lx, cy + t * .235, high - .35)], .024, BRONZE, 18)
        revolve(G, [(.055, -.001), (.055, .008), (.045, .014), (.024, .014)], BRONZE, T3(lx, cy + t * .235, low), 24, closed=False)
        revolve(G, [(.026, 0), (.026, .010), (.016, .022), (0, .026)], BRONZE, T3(lx, cy + t * .235, high - .352), 20, closed=False)
        for z in np.arange(low + 1.2, high - .4, 1.5):
            sweep(G, [(lx, cy + t * .235, z), ((x1 if s > 0 else x0), cy + t * .235, z)], .013, BRONZE, 12)
            revolve(G, [(.036, -.002), (.036, .006), (.030, .010), (.013, .010)], BRONZE, facing(((x1 if s > 0 else x0), cy + t * .235, z), (-s, 0, 0)), 20, closed=False)
    for z in np.arange(low + .30, high - .5, .30):
        sweep(G, [(lx, cy - .235, z), (lx, cy + .235, z)], .015, SHADE, 12)
    finish(G, name + "_Rungs", top)
    b = bmesh.new()                              # light: a tall strip in each corner behind the climber, level by level
    zs = sorted(decks.values()) + [high + .18]
    for z0, z1 in zip(zs, zs[1:]):
        for t in (1, -1):
            x, y = (x0 if s > 0 else x1) + s * .012, cy + t * (y1 - cy - .30)
            h = min(z1 - z0 - .55, 5.8)
            rounded(b, T3(x, y, z0 + .25 + h / 2), (.030, .085, h + .03), BRONZE, .010)
            rounded(b, T3(x + s * .012, y, z0 + .25 + h / 2), (.016, .056, h), LIT, .005)
    finish(b, name + "_Lights", top)
    well.collide(name, top, floor=False)
    for deck, z in decks.items():
        empty(f"{name}_Stop_{deck}", ((x0 if s > 0 else x1) + s * .48, cy, z), (s, 0, 0), top)
    empty(f"{name}_Climb_Foot", (lx - s * .36, cy, low), (s, 0, 0), top)
    empty(f"{name}_Climb_Head", (lx - s * .36, cy, max(decks.values())), (s, 0, 0), top)
    return well


# ================================================================ lamps
def ceiling(lamps, name, area, shell, watts_m2=2.3, most=7.0, parent=None):
    """The even light of the ceiling panels: one wide lamp for each stretch of at most `most` meters, and two or more in all, because the panels lie
    in two objects (the ceiling, and its edge in the walls) and each needs a lamp that it follows. It goes out with the power."""
    import room_lamps
    k = 0
    one = len([t for t in shell.tiles() if min(t[1] - t[0], t[3] - t[2]) >= 1.2]) == 1
    for x0, x1, y0, y1 in shell.tiles():
        u, v = x1 - x0 - 1.2, y1 - y0 - 1.2
        if min(x1 - x0, y1 - y0) < 1.2:
            continue
        nx, ny = max(1, math.ceil((x1 - x0) / most)), max(1, math.ceil((y1 - y0) / most))
        if one and nx * ny == 1:
            ny = 2
        for i in range(nx):
            for j in range(ny):
                at = np.array([x0 + (x1 - x0) * (i + .5) / nx, y0 + (y1 - y0) * (j + .5) / ny, shell.floor + shell.H - .03])
                p = room_lamps.Patch(at[None], np.array([[0, 0, -1.0]]), np.array([max(u, .5) * max(v, .5) / nx / ny]), (name if k % 2 else name.replace("_Walls", "_Ceiling")) + "/Ceiling panels")
                k += 1
                a, b = max(u / nx, .4), max(v / ny, .4)
                along = a > b
                lamps.add(area, p, watts_m2 * (x1 - x0) * (y1 - y0) / nx / ny, color=(.92, .96, 1), shape="panel", alert="dim", parent=parent, toward=-Z, sizes=(min(a, b), max(a, b)), lift=.03)


def strips(lamps, name, area, key="Cabin light", watts_m2=60, most=6.0, color=(1, .93, .84), parent=None, shell=None, **how):
    """Lamps for the light channels of a Shell: each stretch of at most `most` meters is one lamp for the channel on each side.
    The light is cut along the walls it belongs to."""
    import room_lamps
    if not any(m and m.name == key for m in bpy.data.objects[name].data.materials):
        return 0
    out, patches = [], room_lamps.glowing(name, key)
    if shell and most > 10:                      # a long line, which panel seams cut into many pieces
        patches = [room_lamps.joined(patches)]
    for p in patches:
        if p.area < .02 and not shell:
            continue
        if shell:                                # one lamp for each wall it runs along, or for each stretch of a long one
            wall = np.array([shell.near(x, y)[0] for x, y in p.mids[:, :2]])
            for i in np.unique(wall):
                q = room_lamps.Patch(p.mids[wall == i], p.normals[wall == i], p.areas[wall == i], p.surface)
                if np.ptp(q.mids[:, :2], 0).max() > .45:
                    out += room_lamps.row(q, max(1, math.ceil(np.ptp(q.mids[:, :2], 0).max() / most)))
            continue
        todo = [p]
        while todo:
            q = todo.pop()
            span = np.ptp(q.mids[:, :2], 0)
            a = int(span.argmax())
            bent = span[1 - a] > .45             # a stretch that turns a corner is cut until every piece is straight
            if (span[a] > most or bent) and q.area > .05:
                ax = a if not bent else (0 if span[0] >= span[1] else 1)
                v = q.mids[:, ax]
                left = v < (v.min() + v.max()) / 2
                for k in (left, ~left):
                    if k.any():
                        todo.append(room_lamps.Patch(q.mids[k], q.normals[k], q.areas[k], q.surface))
            elif q.area > .03:
                out.append(q)
    lamps.add(area, out, watts_m2 * sum(q.area for q in out), color=color, parent=parent, **how)
    return len(out)
