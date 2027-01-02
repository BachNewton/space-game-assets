"""The pictures of Open Door's arrivals hall: its signs, and the name of every people in its own script. Ordinary Python, and the build of the room runs it by itself.

    python common-resolve/arrivals_pictures.py <folder>      writes arrivals_sheet.jpg, arrivals_floor.jpg and arrivals_floor_orm.jpg

No picture tells a story, names a ship or shows an hour.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS, ENTRIES = os.path.join(HERE, "..", "ui", "fonts"), os.path.join(HERE, "..", "catalog", "entries", "culture")
SIZE = 4096, 2048
FLOOR = 25.0, (-12.5, -24.6)                     # the floor's picture: how many meters it covers, and where it begins
PEOPLES = ("amarit", "brannoc", "hallin", "human", "idrin", "joined", "kesh", "likewise", "lorune", "marowen", "ombrey", "oshene", "pellin", "selvane", "stelk", "tender")
SIGNS = {"Ask here": "ask here", "Interpreters": "interpreters", "Take what you need": "take what you need", "Drinking water": "drinking water", "First aid": "first aid", "Register of the Missing": "register of the missing",
         "Lift": "lift", "Berth 1": "berth one"}
WAYS = {"on_lift": ("Promenade, by the lift", "^"), "on_clinic": ("Clinic, by the lift", "^"), "on_berth": ("Berth 1", "^"), "right_missing": ("Register of the Missing", ">"), "left_missing": ("Register of the Missing", "<")}
RECTS = {"HEAD": (0, 0, 2048, 448), "BACK_": (2048, 0, 2048, 448), "ARMS": (0, 448, 1536, 448), "BOARD": (1536, 448, 1208, 448), "MAP": (2744, 448, 712, 448)}
RECTS.update({n: (k % 4 * 1024, 896 + k // 4 * 224, 1024, 224) for k, n in enumerate(SIGNS)})
RECTS.update({n: (k % 4 * 1024, 1344 + k // 4 * 192, 1024, 192) for k, n in enumerate(WAYS)})
RECTS.update({f"name_{p}": (k % 8 * 512, 1728 + k // 8 * 160, 512, 160) for k, p in enumerate(PEOPLES)})
RECTS.update({f"child_{k}": (3456 + k % 4 * 160, 448 + k // 4 * 224, 160, 224) for k in range(8)})
RECTS.update({n: (1040 + 190 * k, 1540, 176, 184) for k, n in enumerate(("NOTE_0", "NOTE_1", "FORM", "LABEL"))})
NAVY, WHITE, ICE, MID, GOLD = (10, 24, 52), (236, 238, 240), (196, 220, 250), (70, 118, 190), (226, 166, 74)


def font(h, script=None, bold=True):
    from PIL import ImageFont
    own = os.path.join(FONTS, "scripts", f"{script}.ttf")
    return ImageFont.truetype(own if script and os.path.exists(own) else os.path.join(FONTS, f"WatchkeeperSans-{'Bold' if bold else 'Regular'}.ttf"), round(h))


def fit(d, s, h, wide, script=None, bold=True):
    """The largest font, up to h high, in which s is no wider than that."""
    while d.textlength(s, font=font(h, script, bold)) > wide:
        h *= .95
    return font(h, script, bold)


def arrow(d, cx, cy, r, way, c):
    k = {">": 0, "^": -90, "<": 180}[way] * math.pi / 180
    at = lambda a, b: (cx + r * (a * math.cos(k) - b * math.sin(k)), cy + r * (a * math.sin(k) + b * math.cos(k)))     # noqa: E731
    d.line([at(-.85, 0), at(.6, 0)], c, round(r * .26))
    d.polygon([at(.95, 0), at(.15, -.72), at(.15, .72)], c)


def own_name(people):
    """What a people calls itself, as its entry in the catalog says, and the name that everybody uses."""
    e = json.load(open(os.path.join(ENTRIES, people + ".json"), encoding="utf8"))
    return (e.get("values", {}).get("language") or {}).get("own_name", {}).get("name") or dict(joined="Assent").get(people, people.title()), people.title()


def draw(folder):
    from PIL import Image, ImageDraw
    sheet = Image.new("RGB", SIZE, NAVY)

    def put(name, paint, back=NAVY):
        x, y, w, h = RECTS[name]
        im = Image.new("RGB", (w * 2, h * 2), back)
        paint(ImageDraw.Draw(im), w * 2, h * 2)
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))

    def head(big, small):
        def paint(d, w, h):
            d.text((w / 2, h * .36), big, font=fit(d, big, h * .50, w * .94), fill=WHITE, anchor="mm")
            d.line([(w * .36, h * .66), (w * .64, h * .66)], GOLD, 8)
            d.text((w / 2, h * .83), small, font=fit(d, small, h * .17, w * .9, "human"), fill=ICE, anchor="mm")
        return paint
    put("HEAD", head("You are safe here", "you are safe here"))
    put("BACK_", head("Come home", "come home"))

    def arms(d, w, h):
        d.text((w * .05, h * .28), "Weapons stay here", font=fit(d, "Weapons stay here", h * .30, w * .9), fill=WHITE, anchor="lm")
        s = "You get them back when you leave"
        d.text((w * .05, h * .58), s, font=fit(d, s, h * .17, w * .9, bold=False), fill=ICE, anchor="lm")
        d.text((w * .05, h * .83), "weapons stay here", font=font(h * .11, "human"), fill=MID, anchor="lm")
    put("ARMS", arms)
    for name, small in SIGNS.items():
        def paint(d, w, h):
            d.text((w / 2, h * .37), name, font=fit(d, name, h * .47, w * .90), fill=WHITE, anchor="mm")
            d.line([(w * .32, h * .65), (w * .68, h * .65)], MID, 5)
            d.text((w / 2, h * .81), small, font=fit(d, small, h * .17, w * .6, "human"), fill=ICE, anchor="mm")
        put(name, paint)
    for name, (words, way) in WAYS.items():
        def paint(d, w, h):
            left = way != ">"
            arrow(d, h * .5 if left else w - h * .5, h * .5, h * .30, way, GOLD)
            d.text((h if left else w - h, h * .40), words, font=fit(d, words, h * .46, w * .74), fill=WHITE, anchor="lm" if left else "rm")
            d.text((h if left else w - h, h * .78), words.lower().replace(",", ""), font=font(h * .15, "human"), fill=ICE, anchor="lm" if left else "rm")
        put(name, paint)
    for p in PEOPLES:                            # its own name, as large as all the others, and what the station's crew calls it
        own, common = own_name(p)

        def paint(d, w, h):
            d.text((w / 2, h * .38), own.lower() if p != "idrin" else own, font=fit(d, own.lower(), h * .50, w * .90, p), fill=WHITE, anchor="mm")
            d.text((w / 2, h * .82), common, font=fit(d, common, h * .20, w * .8, bold=False), fill=ICE, anchor="mm")
        put(f"name_{p}", paint)
    for name, of in (("BOARD", "station_board"), ("MAP", "ship_map")):          # the panes show what a game draws there as long as nothing has happened
        x, y, w, h = RECTS[name]
        sheet.paste(Image.open(os.path.join(HERE, "..", "ui", "instruments", of + ".png")).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
    import random
    for k in range(8):                           # drawn by children who sat here: a house, a sun, people who hold hands, a ship, a tree. Each by another hand
        r = random.Random(40 + k)

        def paint(d, w, h):
            pen = lambda: r.choice([(190, 62, 48), (52, 92, 170), (60, 130, 72), (212, 150, 40), (92, 62, 130), (70, 60, 54)])        # noqa: E731
            shaky = lambda ps, c, t=9: d.line([(x * w + r.gauss(0, 2.2), y * h + r.gauss(0, 2.2)) for a, b in zip(ps, ps[1:]) for x, y in [(a[0] + (b[0] - a[0]) * i / 6, a[1] + (b[1] - a[1]) * i / 6) for i in range(7)]], c, t, joint="curve")     # noqa: E731
            ring = lambda x, y, q, c: shaky([(x + q * math.cos(t * .7), y + q * w / h * math.sin(t * .7)) for t in range(10)], c)      # noqa: E731
            c = pen()
            if k in (0, 5):
                shaky([(.2, .8), (.2, .5), (.5, .3), (.8, .5), (.8, .8), (.2, .8)], c)
                shaky([(.43, .8), (.43, .62), (.57, .62), (.57, .8)], pen())
            if k in (1, 4, 6):
                for i in range(2 + k % 4):
                    x, q, c = .18 + .22 * i, r.uniform(.45, 1), pen()
                    ring(x, .74 - .28 * q, .055, c)
                    shaky([(x, .78 - .24 * q), (x, .84 - .1 * q)], c)
                    shaky([(x - .1, .80 - .2 * q), (x + .11, .80 - .2 * q)], c)
                    shaky([(x - .05, .92), (x, .84 - .1 * q), (x + .05, .92)], c)
            if k in (2, 7):
                shaky([(.12, .55), (.55, .38), (.9, .5), (.55, .64), (.12, .55)], c)
                for i in range(3):
                    ring(.38 + .15 * i, .51, .035, pen())
            if k == 3:
                shaky([(.5, .88), (.5, .5)], (110, 74, 44), 16)
                for i in range(5):
                    ring(.5 + .17 * math.cos(i * 1.3), .36 + .1 * math.sin(i * 1.3), .11, (60, 130, 72))
            if k in (0, 3, 6):
                ring(.8, .14, .07, (212, 150, 40))
            if k not in (2, 7):
                shaky([(.05, .9), (.95, .9)], (60, 130, 72))
        put(f"child_{k}", paint, (r.randint(212, 226), r.randint(206, 216), r.randint(190, 204)))
    papers(put)
    sheet.save(os.path.join(folder, "arrivals_sheet.jpg"), quality=93)


def floor(folder):
    """The hall's floor: blue before the gates, gray where they ask, and stone on the way through. Where people rest lie real boards."""
    import worn_floor
    box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]           # noqa: E731
    gray = dict(color=(.120, .126, .134), worn=(.172, .171, .167), rough=.82, worn_rough=.36, tiles=(.60, .60))
    worn_floor.draw(os.path.join(folder, "arrivals_floor.jpg"), *FLOOR, [
        dict(outline=box(-12.1, -24.2, 12.1, -19.06), color=(.026, .052, .094), worn=(.060, .088, .124), rough=.82, worn_rough=.38, tiles=(.60, .60)), dict(outline=box(1.5, -19.06, 12.1, -4.9), **gray),
        dict(outline=box(-1.5, -24.2, 1.5, -4.9), color=(.128, .121, .110), worn=(.160, .150, .134), rough=.72, worn_rough=.34, tiles=(1.0, 1.0))],
        [([(0, -24), (0, -5)], 1.7, .85), ([(0, -23), (4.2, -20), (4.2, -18), (3.4, -15.4)], .9, .9), ([(0, -23), (-4.2, -20), (-4.2, -18), (-9.9, -14)], .8, .8), ([(1, -17.5), (7.5, -16.2), (11.8, -15)], .9, .9),
         ([(3.2, -11), (1, -7), (0, -5)], .9, .7), ([(0, -23), (8.6, -21.5)], .8, .8)],
        [(3.5, -15.3, 1.1, 1), (8.7, -21.5, .9, .9), (0, -5.6, 1.3, .9), (10.9, -15, .9, .9), (8.6, -8.4, 1.0, .6)], 7)


def scribble(d, w, h, seed, lines, ink, margin=.08):
    """A page in somebody's hand, in the script of the humans. What it says is not meant to be read."""
    import random
    r = random.Random(seed)
    words = "door harbor river small quiet orange letter stone winter north still seven garden window paper after before under moving".split()
    for i in range(lines):
        y, s = h * (margin + (1 - 2 * margin) * (i + .5) / lines), ""
        f, wide = font(h * (1 - 2 * margin) / lines * .56, "human"), w * (1 - 2 * margin) * (r.uniform(.35, .8) if i % 5 == 4 else r.uniform(.86, 1))
        while d.textlength(s + " " + r.choice(words), font=f) < wide and len(s) < 90:
            s += " " + r.choice(words)
        d.text((w * margin, y + r.gauss(0, h * .002)), s.strip(), font=f, fill=ink, anchor="lm")


def papers(put):
    """What lies on the tables and under the clips: two written pages, a form that is half filled in, and the label of a file."""
    put("NOTE_0", lambda d, w, h: scribble(d, w, h, 1, 9, (34, 44, 92)), (214, 208, 190))
    put("NOTE_1", lambda d, w, h: scribble(d, w, h, 2, 7, (52, 44, 40)), (198, 190, 166))

    def form(d, w, h):
        d.rectangle([w * .07, h * .06, w * .93, h * .15], fill=(150, 160, 176))
        for i in range(9):
            y = h * (.24 + .08 * i)
            d.line([(w * .07, y), (w * .93, y)], (150, 156, 166), 2)
            if i < 6:
                d.text((w * .09, y - h * .008), ("river", "stone harbor", "north", "seven small", "quiet window", "after")[i], font=font(h * .045, "human"), fill=(34, 44, 92), anchor="ls")
    put("FORM", form, (222, 220, 212))

    def label(d, w, h):
        d.rectangle([w * .04, h * .08, w * .96, h * .92], outline=(96, 90, 78), width=4)
        d.line([(w * .04, h * .40), (w * .96, h * .40)], (96, 90, 78), 3)
        d.text((w * .5, h * .26), "harbor", font=font(h * .20, "human"), fill=(40, 40, 48), anchor="mm")
        d.text((w * .5, h * .66), "still north", font=font(h * .11, "human"), fill=(34, 44, 92), anchor="mm")
    put("LABEL", label, (206, 198, 176))


if __name__ == "__main__":
    draw(sys.argv[1])
    floor(sys.argv[1])
