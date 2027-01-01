"""The pictures of this folder and of ../mining for the showcase: one subject on each, 1600 x 900, names inside.

    python sheets.py <folder with the pictures of look.py>

It looks there for <model>.png, open/<crate>.png, lead_trade.png, lead_mining.png and tags.png (all tags on a wall, four in a row), and writes renders/*.png in both folders.
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WHO = "human marowen oshene selvane brannoc pellin ombrey hallin stelk amarit lorune kesh joined".split()
ORES = "carbon copper deuterium field_crystal gold ice iron platinum quartz rare_earths sulfur titanium uranium".split()
SIZE = dict(s="small crate", m="medium crate", l="large crate", xl="walk-in crate")
GROUND = (30, 32, 35)
nice = lambda s: s.replace("_", " ").capitalize()


def font(n):
    return ImageFont.truetype("bahnschrift.ttf", n)


def name_on(d, x, y, text, n=22):
    w = d.textlength(text, font=font(n))
    d.rounded_rectangle((x, y, x + w + 20, y + n + 14), 6, fill=(18, 19, 21))
    d.text((x + 10, y + (n + 14) / 2), text, font=font(n), fill=(236, 238, 240), anchor="lm")


def sheet(out, title, cells):
    """cells: [(picture, name)]. Where a place is left, the title stands in it."""
    cols, rows = (3, 2) if len(cells) <= 6 else (3, 3) if len(cells) <= 9 else (4, 3)
    w, h = 1600 / cols, 900 // rows
    im = Image.new("RGB", (1600, 900), GROUND)
    d = ImageDraw.Draw(im)
    for k in range(cols * rows):
        x, y, x1 = round(k % cols * w), k // cols * h, round((k % cols + 1) * w)
        if k < len(cells):
            p = Image.open(cells[k][0]).convert("RGB")
            f = min(max((x1 - x) / p.width, h / p.height), h / p.height * 1.06)       # all of it, and its backdrop drawn out to the sides
            p = np.asarray(p.resize((round(p.width * f), round(p.height * f)), Image.LANCZOS))
            miss, b = max(0, x1 - x - p.shape[1]), (p.shape[0] - h) // 2
            p = np.pad(p, ((0, 0), (miss // 2, miss - miss // 2), (0, 0)), "edge")
            a = (p.shape[1] - (x1 - x)) // 2
            im.paste(Image.fromarray(p[b:b + h, a:a + x1 - x]), (x, y))
            name_on(d, x + 12, y + 12, cells[k][1])
    for c in range(1, cols):
        d.line([(round(c * w), 0), (round(c * w), 900)], fill=GROUND, width=4)
    for r in range(1, rows):
        d.line([(0, r * h), (1600, r * h)], fill=GROUND, width=4)
    if left := -len(cells) % cols:                                     # the places that are left become one, with the title in its middle
        x, y = round((cols - left) * w) + 3, len(cells) // cols * h + 3
        d.rectangle((x, y, 1600, y + h - 6), fill=GROUND)
        d.text(((x + 1600) / 2, y + h / 2), title, font=font(40), fill=(236, 238, 240), anchor="mm")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.save(out, optimize=True)


def lead(src, out, names):
    """The picture that stands for the folder, with names under what it shows: [(text, x of its middle, y)]."""
    im = Image.open(src).convert("RGB")
    d = ImageDraw.Draw(im)
    for text, x, y in names:
        name_on(d, x - d.textlength(text, font=font(22)) / 2 - 10, y, text)
    im.save(out, optimize=True)


def main(src):
    at = lambda n: os.path.join(src, n + ".png")
    made = {w: [] for w in (*WHO, "none")}
    for f in sorted(glob.glob(os.path.join(ROOT, "catalog", "entries", "good", "*.json"))):
        e = json.load(open(f, encoding="utf-8"))
        made[e["culture"]].append(os.path.basename(e["model"])[:-4])
    goods = lambda w: [(at(g), nice(g)) for g in made[w]] + [(at("load_" + g), f"{nice(g)}, crate load") for g in made[w] if os.path.exists(at("load_" + g))]
    T, M = os.path.join(HERE, "renders"), os.path.join(ROOT, "mining", "renders")
    lead(at("lead_trade"), os.path.join(T, "1_crates_of_six_peoples.png"), [("Brannoc", 238, 690), ("Marowen", 360, 690), ("Amarit", 530, 690), ("Human", 845, 690), ("Ombrey", 1236, 690), ("Hallin", 1452, 690)])
    lead(at("lead_mining"), os.path.join(M, "1_field_crystals_in_the_ground.png"), [("Field crystals in the ground", 800, 830)])
    for k, w in enumerate(WHO, 2):
        sheet(os.path.join(T, f"{k}_{w}_trade.png"), f"{w.capitalize()} trade", [(at(f"open/{w}_crate_{s}"), SIZE[s].capitalize()) for s in SIZE] + [(at(w + "_money"), "Money")] + goods(w))
    sheet(os.path.join(T, "15_special_containers.png"), "", [(at(f), nice(" ".join(f.split("/")[-1].split("_")[::-1]))) for f in ("open/crate_cold", "open/crate_fragile", "open/crate_live", "open/crate_dangerous", "tank_liquid", "tank_gas")])
    sheet(os.path.join(T, "16_market_and_goods_of_every_port.png"), "Every port", [(at("counter"), "Trader's counter"), (at("price_board"), "Price board"), (at("exchange_money"), "Exchange money")] + goods("none"))
    hung = "human marowen oshene selvane brannoc pellin ombrey hallin stelk amarit lorune kesh joined plain".split()
    lead(at("tags"), os.path.join(T, "17_tags_that_say_what_is_inside.png"), [(nice(w), 204 + 398 * (k % 4), 225 + 207 * (k // 4)) for k, w in enumerate(hung)])
    for k, o in enumerate(ORES, 2):
        rocks = [(at(f"{o}_{p}_{s}"), f"{a}, {b}") for p, a in (("ground", "Ground"), ("asteroid", "Asteroid")) for s, b in (("whole", "whole"), ("half", "half mined"), ("empty", "used up")) if os.path.exists(at(f"{o}_{p}_{s}"))]
        sheet(os.path.join(M, f"{k}_{o}.png"), nice(o), rocks + [(at(o + "_pieces"), "Loose pieces"), (at(o), "Packed")])
    sheet(os.path.join(M, "15_tools.png"), "Mining tools", [(at(t), nice(t)) for t in ("hand_drill", "survey_stake", "mining_drone", "mining_beam", "ore_collector")])


if __name__ == "__main__":
    main(sys.argv[1])
