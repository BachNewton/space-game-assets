"""The pictures of Open Door's promenade: signs, notices, screens and the worn floor. Ordinary Python, and the build of the room runs it by itself.

    python common-resolve/promenade_pictures.py <folder>      writes promenade_sheet.jpg and promenade_floor.jpg

No picture tells a story, names a ship or shows an hour. What a game writes on the panes is in the notes of the instruments.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "ui", "fonts")
SIZE = 4096
PEOPLES = ("human", "marowen", "oshene", "selvane", "brannoc", "pellin", "ombrey", "hallin", "stelk", "amarit", "lorune", "tender")
OFFICES = {"human": "Station office", "marowen": "Concord of Harbors", "oshene": "Quiet Order", "selvane": "Veiled Assembly", "brannoc": "Hearth-Oath Clans", "pellin": "Loose Tide", "ombrey": "Ledger Houses", "hallin": "Rimewatch",
           "stelk": "Directorate", "amarit": "The Kindled", "lorune": "Palimpsest College", "tender": "Care for travelers"}
SIGNS = {"Clinic": "amarit", "Security": "human", "Transporter": "human", "Meals": "human", "Lift": "human", "Notices": "human", "Parts and repair": "pellin", "Provisions": "marowen", "Letters and parcels": "oshene",
         "Warm clothing": "hallin", "Interpreters": "lorune", "Muster court": "human", "Have you seen them?": "human", "Drinking water": "human", "Emergency suits": "human", "Ask here": "human"}
WAYS = {"left_clinic": ("Clinic", "<"), "left_security": ("Security", "<"), "left_trade": ("Trade", "<"), "right_transporter": ("Transporter", ">"), "right_meals": ("Meals", ">"), "right_provisions": ("Provisions", ">"),
        "on_clinic": ("Clinic", "^"), "on_security": ("Security", "^"), "on_trade": ("Trade", "^"), "on_meals": ("Meals", "^"), "on_court": ("Muster court", "^"), "on_lift": ("Berths, by the lift", "^")}
RECTS = {n: (k % 4 * 1024, k // 4 * 224, 1024, 224) for k, n in enumerate(SIGNS)}
RECTS.update({n: (k % 4 * 1024, 896 + k // 4 * 192, 1024, 192) for k, n in enumerate(WAYS)})
RECTS.update({f"office_{n}": (k % 4 * 1024, 1472 + k // 4 * 192, 1024, 192) for k, n in enumerate(PEOPLES)})
RECTS.update(BOARD=(0, 2048, 2048, 760), CLINIC=(2048, 2048, 1024, 560), WATCH=(3072, 2048, 1024, 560), POST=(2048, 2608, 1024, 560), COUNTER=(3072, 2608, 1024, 560), MAP=(0, 2808, 2048, 1288))
RECTS.update({f"notice_{k:02d}": (2048 + k % 12 * 170, 3168 + k // 12 * 232, 170, 232) for k in range(48)})
NAVY, WHITE, ICE, MID, DEEP, BACK, GOLD = (10, 24, 52), (236, 238, 240), (196, 220, 250), (70, 118, 190), (24, 54, 104), (5, 9, 18), (226, 166, 74)


def draw(folder):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    rng = np.random.default_rng(7)
    sheet = Image.new("RGB", (SIZE, SIZE), BACK)
    font = lambda h, script=None, bold=True: ImageFont.truetype(os.path.join(FONTS, "scripts", f"{script}.ttf") if script else os.path.join(FONTS, f"WatchkeeperSans-{'Bold' if bold else 'Regular'}.ttf"), round(h))     # noqa: E731

    def fit(d, s, h, wide, script=None, bold=True):
        while d.textlength(s, font=font(h, script, bold)) > wide:
            h *= .95
        return font(h, script, bold)

    def panel(name, back=NAVY):
        x, y, w, h = RECTS[name]
        im = Image.new("RGB", (w * 2, h * 2), back)
        return im, ImageDraw.Draw(im), w * 2, h * 2

    def put(name, im):
        x, y, w, h = RECTS[name]
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))

    def arrow(d, cx, cy, r, way, c):
        k = {">": 0, "^": -90, "<": 180}[way] * math.pi / 180
        at = lambda a, b: (cx + r * (a * math.cos(k) - b * math.sin(k)), cy + r * (a * math.sin(k) + b * math.cos(k)))     # noqa: E731
        d.line([at(-.85, 0), at(.6, 0)], c, round(r * .26))
        d.polygon([at(.95, 0), at(.15, -.72), at(.15, .72)], c)

    for name, people in SIGNS.items():           # what a place is, in plain words, and below it the name its keepers use
        im, d, w, h = panel(name)
        d.text((w / 2, h * .37), name, font=fit(d, name, h * .47, w * .90), fill=WHITE, anchor="mm")
        d.line([(w * .32, h * .65), (w * .68, h * .65)], MID, 5)
        d.text((w / 2, h * .81), name.lower().replace("?", ""), font=fit(d, name.lower(), h * .17, w * .6, people), fill=ICE, anchor="mm")
        put(name, im)
    for name, (words, way) in WAYS.items():
        im, d, w, h = panel(name)
        left = way != ">"
        arrow(d, h * .5 if left else w - h * .5, h * .5, h * .30, way, GOLD)
        d.text((h * 1.0 if left else w - h * 1.0, h * .40), words, font=fit(d, words, h * .46, w * .74), fill=WHITE, anchor="lm" if left else "rm")
        d.text((h * 1.0 if left else w - h * 1.0, h * .78), words.lower().replace(",", ""), font=font(h * .15, "human"), fill=ICE, anchor="lm" if left else "rm")
        put(name, im)
    for k, p in enumerate(PEOPLES):              # the offices on the gallery: whoever reads the other script looks for that first
        im, d, w, h = panel(f"office_{p}", (28, 32, 40))
        d.text((w * .05, h * .33), OFFICES[p], font=fit(d, OFFICES[p], h * .36, w * .9), fill=WHITE, anchor="lm")
        d.text((w * .05, h * .74), OFFICES[p].lower(), font=fit(d, OFFICES[p].lower(), h * .26, w * .9, p), fill=GOLD if p == "ombrey" else ICE, anchor="lm")
        put(f"office_{p}", im)

    def head(d, w, title, h=84):
        d.text((56, 84), title, font=font(h), fill=WHITE, anchor="lm")
        d.line([(50, 156), (w - 50, 156)], MID, 5)

    im, d, w, h = panel("BOARD", BACK)           # berths and ships. Nothing is on its way until a game says so
    d.text((70, 110), "Ships", font=font(124), fill=WHITE, anchor="lm")
    d.text((w - 70, 110), "ships", font=font(70, "human"), fill=MID, anchor="rm")
    for x, s in ((.02, "Ship"), (.40, "Place"), (.57, "From or to"), (.82, "State")):
        d.text((w * x, 232), s, font=font(64, bold=False), fill=ICE, anchor="lm")
    d.line([(60, 284), (w - 60, 284)], MID, 6)
    for i, s in enumerate(("Berth 1", "Berth 1, above", "Berth 2", "Berth 2, above", "Outer collar", "Cargo bay", "", "")):
        y = 284 + (i + .5) * 150
        if i % 2:
            d.rectangle([60, y - 74, w - 60, y + 74], fill=(9, 17, 34))
        d.text((w * .40, y), s, font=font(80), fill=ICE, anchor="lm")
        for x, l in ((.022, .20), (.572, .12), (.822, .09)) if s else ():
            d.line([(w * x, y), (w * (x + l), y)], DEEP, 8)
    put("BOARD", im)
    im, d, w, h = panel("CLINIC", BACK)
    head(d, w, "Clinic")
    d.text((w / 2, h * .40), "Please wait here.", font=font(150), fill=WHITE, anchor="mm")
    d.text((w / 2, h * .58), "You will be called by name.", font=font(104, bold=False), fill=ICE, anchor="mm")
    d.rounded_rectangle([w * .12, h * .72, w * .88, h * .90], 30, fill=(96, 30, 22))
    d.text((w / 2, h * .81), "Cannot wait? Walk straight in.", font=font(96), fill=WHITE, anchor="mm")
    put("CLINIC", im)
    im, d, w, h = panel("WATCH", BACK)           # the security post: the ring from above, and which parts can be closed
    head(d, w, "Promenade")
    cx, cy, r = w * .30, h * .60, h * .33
    for k in range(6):
        a = -37.5 + 60 * k - 90
        d.arc([cx - r, cy - r, cx + r, cy + r], a + 3, a + 57, MID, 46)
        x, y = cx + r * 1.0 * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
        d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=ICE)
    d.ellipse([cx - r * .55, cy - r * .55, cx + r * .55, cy + r * .55], outline=DEEP, width=8)
    for k, s in enumerate(("Air", "Doors", "Bulkheads", "Shutters")):
        y = h * (.27 + .165 * k)
        d.rounded_rectangle([w * .58, y, w * .95, y + h * .135], 20, fill=(10, 20, 42), outline=MID, width=4)
        d.text((w * .61, y + h * .0675), s, font=font(76), fill=WHITE, anchor="lm")
        d.ellipse([w * .90, y + h * .045, w * .90 + h * .045, y + h * .09], fill=(96, 200, 150))
    put("WATCH", im)
    im, d, w, h = panel("POST", BACK)
    head(d, w, "Calls")
    for k in range(5):
        y = h * (.19 + .158 * k)
        d.rounded_rectangle([56, y, w - 56, y + h * .135], 20, fill=(9, 17, 34), outline=DEEP, width=4)
        d.line([(110, y + h * .067), (w * (.5 - .06 * (k % 3)), y + h * .067)], DEEP, 9)
    put("POST", im)
    im, d, w, h = panel("COUNTER", BACK)         # what a trader's pane shows: whether the place is open
    d.text((w / 2, h * .42), "Open", font=font(300), fill=WHITE, anchor="mm")
    d.text((w / 2, h * .74), "open", font=font(120, "human"), fill=ICE, anchor="mm")
    put("COUNTER", im)

    plan = json.load(open(os.path.join(HERE, "..", "floor-plans", "open_door.json"), encoding="utf8"))       # where somebody stands: this deck, as its plan has it
    im, d, w, h = panel("MAP", BACK)
    d.text((70, 110), "Open Door, promenade deck", font=font(112), fill=WHITE, anchor="lm")
    k, cx, cy = h * .80 / 66, w * .40, h * .55
    at = lambda p: (cx - p[0] * k, cy + p[1] * k)     # noqa: E731      port is on the left of somebody who faces the bow
    names = dict(Room_Medical="Clinic", Room_Transporter="Transporter", Room_Security="Security", Lift_01="Lift")
    for q in plan["rooms"] + plan["connectors"]:
        if q.get("deck") == "Deck_03" or q["id"] == "Lift_01":
            ring = q["id"] == "Room_Promenade"
            d.polygon([at(p) for p in q["outline"]], (16, 38, 74) if ring else (36, 66, 112) if q["id"] in names else (22, 30, 46), ICE if ring else MID)
    for q in plan["rooms"] + plan["connectors"]:
        if q["id"] in names and (q.get("deck") == "Deck_03" or q["id"] == "Lift_01"):
            P = np.array(q["outline"]).mean(0)
            d.text(at(P), names[q["id"]], font=font(50), fill=WHITE, anchor="mm")
    for s, a, r in (("Meals", -60, 25), ("Trade", 58, 27), ("Muster court", 180, 11), ("Provisions", -14, 27), ("Letters", 80, 27), ("Berth 1, below", 0, 30.5), ("Berth 2, below", 180, 30.5)):
        p = (r * math.sin(math.radians(a)), -r * math.cos(math.radians(a)))
        d.text(at(p), s, font=font(54), fill=GOLD if "Berth" in s else WHITE, anchor="mm")
    for i, (c, s) in enumerate(((GOLD, "Where ships dock, two decks down"), (ICE, "The promenade runs all the way round"), (MID, "Rooms with doors of their own"))):
        y = h * (.24 + .07 * i)
        d.rectangle([w * .735, y - 18, w * .752, y + 18], c)
        d.text((w * .76, y), s, font=fit(d, s, 50, w * .225), fill=ICE, anchor="lm")
    put("MAP", im)

    tones = ((232, 230, 222), (224, 228, 232), (236, 226, 200), (214, 224, 214), (238, 236, 232))
    asks = ("Work wanted", "Room to share", "Lost and found", "Passage sought", "Lessons", "For hire", "Berth wanted", "Thank you")
    for k in range(48):                          # the last twenty-four are empty sheets for faces and names, which a game fills in
        x, y, w, h = RECTS[f"notice_{k:02d}"]
        c = tones[int(rng.integers(5))]
        im = Image.new("RGB", (w * 3, h * 3), c)
        d = ImageDraw.Draw(im)
        W, H_ = im.size
        ink = (34, 38, 46) if k % 5 else (30, 52, 104)
        p = PEOPLES[k % 11]
        if k < 24:
            s = asks[k % 8]
            if k % 3:
                d.text((W * .08, H_ * .10), s.lower(), font=fit(d, s.lower(), 62, W * .84, p), fill=ink, anchor="lm")
                d.text((W * .08, H_ * .20), s, font=fit(d, s, 40, W * .84), fill=ink, anchor="lm")
            else:
                d.text((W * .08, H_ * .12), s, font=fit(d, s, 64, W * .84), fill=ink, anchor="lm")
            words = ("the door is open to all who come in peace", "ask at the office on the gallery", "fair work and a warm place to sleep", "leave word with the keeper of letters")
            for j in range(9):
                t = words[(k + j) % 4][(j * 5) % 11:][:26 + int(rng.integers(-5, 4))].strip()
                d.text((W * .08, H_ * (.32 + .055 * j)), t, font=font(23, p if k % 3 else "human"), fill=ink, anchor="lm")
            if k % 4 == 1:                       # slips to tear off, some gone
                for j in range(6):
                    if rng.random() < .7:
                        d.rectangle([W * j / 6, H_ * .86, W * (j + 1) / 6 - 3, H_], outline=ink)
                    else:
                        d.rectangle([W * j / 6, H_ * .86, W * (j + 1) / 6, H_], fill=(20, 22, 26))
        else:
            d.rectangle([W * .10, H_ * .08, W * .90, H_ * .60], fill=tuple(round(v * .80) for v in c), outline=ink, width=4)
            for y_ in (.70, .78, .86):
                d.line([(W * .10, H_ * y_), (W * (.90 if y_ < .8 else .62), H_ * y_)], tuple(round(v * .6) for v in c), 4)
        d.ellipse([W / 2 - 13, 10, W / 2 + 13, 36], fill=(120, 96, 60))
        sheet.paste(im.resize((w - 2, h - 2), Image.LANCZOS), (x + 1, y + 1))
    sheet.save(os.path.join(folder, "promenade_sheet.jpg"), quality=92, subsampling=0)

    # the floor: 8 by 8 meters at 2 mm. Half of it, 4 m wide, is the walk, the other half what lies beside it. It repeats along the walk only
    N = SIZE

    def noise(n, seed, tx=1, ty=1):
        g = np.random.default_rng(seed).normal(size=(max(2, n // ty), max(2, n // tx))).astype(np.float32)
        g = np.concatenate([g, g[:, :2]], 1)
        out = np.asarray(Image.fromarray(g).resize((round(N * g.shape[1] / (g.shape[1] - 2)), N), Image.BICUBIC))[:, :N]
        return out / (out.std() + 1e-6)

    base = np.ones((N, N), np.float32)
    px = N / 8
    for k in range(6):                           # plates of 1.33 m, each a little different, as they were laid and replaced one by one
        for j in range(6):
            x0, x1, y0, y1 = (round(v * N / 6) for v in (k, k + 1, j, j + 1))
            base[y0:y1, x0:x1] *= 1 + float(rng.normal(0, .045)) + (.10 if (k, j) in ((1, 1), (4, 2), (3, 4)) else 0)
    v = np.linspace(0, 8, N, endpoint=False)[:, None]
    lane = np.exp(-((v - 1.1) / .55) ** 2) + np.exp(-((v - 2.9) / .6) ** 2) + .5 * np.exp(-((v - 2.0) / .9) ** 2) + .55 * np.exp(-((v - 6.6) / .8) ** 2)
    wear = np.clip(lane * (.75 + .25 * noise(40, 3, 3)), 0, 1.3)
    base *= 1 + wear * .42                       # feet take the dark off
    base *= 1 + .035 * noise(600, 4) * (.4 + wear) + .05 * noise(26, 5)
    img = Image.fromarray(np.clip(base * 128, 0, 255).astype(np.uint8))
    marks = Image.new("L", (N, N), 128)
    d = ImageDraw.Draw(marks)
    for _ in range(950):                         # heels, and the wheels of trolleys and stretchers
        y = float(rng.choice((1.1, 2.9, 2.0, 6.6, 4.9), p=(.32, .32, .14, .15, .07)) + rng.normal(0, .55)) * px
        x, l, a = float(rng.uniform(0, N)), float(rng.gamma(2, 30)), float(rng.normal(0, .35))
        c = int(128 + rng.choice((-1, 1), p=(.6, .4)) * rng.uniform(10, 46))
        for o in (-N, 0, N):
            d.arc([x + o, y, x + o + l * 2, y + abs(l * math.tan(a)) + 8], 190, 190 + 120 * rng.random(), c, int(rng.integers(1, 5)))
    for _ in range(16):
        y = float(rng.uniform(.4, 3.6)) * px
        for w_ in (0, .52 * px):
            pts = [(x, y + w_ + 26 * math.sin(2 * math.pi * x / N + y)) for x in range(0, N + 1, 64)]
            d.line(pts, int(rng.uniform(98, 118)), 5)
    out = np.asarray(img, np.float32) * (np.asarray(marks.filter(ImageFilter.GaussianBlur(1.1)), np.float32) / 128)
    for k in range(7):                           # the joints between the plates, and dirt that gathers there
        at_ = min(round(k * N / 6), N - 1)
        for axis in (0, 1):
            dist = np.abs(np.arange(N) - at_)
            dist = np.minimum(dist, N - dist) if axis else dist
            f = 1 - .62 * np.exp(-(dist / 2.6) ** 2) - .13 * np.exp(-(dist / 26) ** 2)
            out *= f[None, :] if axis else f[:, None]
    for k in range(6):                           # a fastener in each corner
        for j in range(6):
            for sx in (.07, .93):
                for sy in (.07, .93):
                    x, y = (k + sx) * N / 6, (j + sy) * N / 6
                    yy, xx = np.ogrid[int(y) - 12:int(y) + 13, int(x) - 12:int(x) + 13]
                    r = np.hypot(xx - x, yy - y)
                    out[int(y) - 12:int(y) + 13, int(x) - 12:int(x) + 13] *= np.where(r < 8, 1.18, np.where(r < 11, .55, 1))
    out = out / out.mean() * 128
    rgb = np.stack([out * 1.0, out * 1.0, out * 1.01], -1)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(folder, "promenade_floor.jpg"), quality=88)
    print("floor", out.mean(), out.std())


if __name__ == "__main__":
    draw(sys.argv[1])
