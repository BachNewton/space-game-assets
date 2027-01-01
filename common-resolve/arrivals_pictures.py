"""The pictures of Open Door's arrivals hall: its signs, and the name of every people in its own script. Ordinary Python, and the build of the room runs it by itself.

    python common-resolve/arrivals_pictures.py <folder>      writes arrivals_sheet.jpg

No picture tells a story, names a ship or shows an hour.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS, ENTRIES = os.path.join(HERE, "..", "ui", "fonts"), os.path.join(HERE, "..", "catalog", "entries", "culture")
SIZE = 4096, 2048
PEOPLES = ("amarit", "brannoc", "hallin", "human", "idrin", "joined", "kesh", "likewise", "lorune", "marowen", "ombrey", "oshene", "pellin", "selvane", "stelk", "tender")
SIGNS = {"Ask here": "ask here", "Interpreters": "interpreters", "Take what you need": "take what you need", "Drinking water": "drinking water", "First aid": "first aid", "Register of the Missing": "register of the missing",
         "Lift": "lift", "Berth 1": "berth one"}
WAYS = {"on_lift": ("Promenade, by the lift", "^"), "on_clinic": ("Clinic, by the lift", "^"), "on_berth": ("Berth 1", "^"), "right_missing": ("Register of the Missing", ">"), "left_missing": ("Register of the Missing", "<")}
RECTS = {"HEAD": (0, 0, 2048, 448), "BACK_": (2048, 0, 2048, 448), "ARMS": (0, 448, 1536, 448), "BOARD": (1536, 448, 1208, 448), "MAP": (2744, 448, 712, 448)}
RECTS.update({n: (k % 4 * 1024, 896 + k // 4 * 224, 1024, 224) for k, n in enumerate(SIGNS)})
RECTS.update({n: (k % 4 * 1024, 1344 + k // 4 * 192, 1024, 192) for k, n in enumerate(WAYS)})
RECTS.update({f"name_{p}": (k % 8 * 512, 1728 + k // 8 * 160, 512, 160) for k, p in enumerate(PEOPLES)})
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
    sheet.save(os.path.join(folder, "arrivals_sheet.jpg"), quality=93)


if __name__ == "__main__":
    draw(sys.argv[1])
