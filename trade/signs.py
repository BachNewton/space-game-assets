"""Draws the pictures for the three fields of a tag.  python signs.py [folder]     (trade/tags/pictures)

    owner/<people>.png        the mark of a people, on its own color
    contents/<thing>.png      what is inside: one for every good and every raw material, and one for each group of goods
    handling/<sign>.png       how to treat it. Care is a plain card, danger a card with a shape of its own; both read without color

They use the icons of ui/icons where these exist, and the same language for the rest (ui/build/icons.py: a grid of 24, lines 2 wide).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "ui", "build")]
import art as art_  # noqa: E402
from browser import browser  # noqa: E402
from cultures import CULTURES  # noqa: E402
from icons import draw  # noqa: E402

PX = 512
INK, CARD, DANGER = "#17191c", "#dcd8cc", "#e0a51c"
GOODS = {                                                              # in the language of ui/build/icons.py: the thing itself, as it lies in the crate
    "air_scrubber": "c 12 11 8|M6 21.5H18|M12 3V19M4 11H20|d 12 11 3",
    "antique": "M9 6.5C4.5 9.5 5 14 9 21H15C19 14 19.5 9.5 15 6.5z|M5.5 10C2 9 2.5 14.5 6.5 14M18.5 10C22 9 21.5 14.5 17.5 14|b 8 3.5 8 2.6|d 12 2.2 1.5",
    "bottled_fuel": "M7 9C7 6.5 9 6 9 4.5H15C15 6 17 6.5 17 9V21.5H7z|M8.5 2.5H15.5|f M12 11C14 13.5 15 14.7 15 16.4A3 3 0 0 1 9 16.4C9 14.7 10 13.5 12 11z",
    "cipher_key": "c 7.5 12 4.5|M12 12H21.5V16.5|M17 12V15.5|d 7.5 12 1.6",
    "contract_seal": "M17 9.5V2.5H4V19H9|M7 7H14M7 11H11|f M12.5 17L11.5 22.5L15 20.7L18.5 22.5L17.5 17z|d 15 14.5 4",
    "engine_part": "ui:goods/ship_parts",
    "fever_medicine": "M7 8.5V18.5A3 3 0 0 0 10 21.5H14A3 3 0 0 0 17 18.5V8.5z|f M5.5 2.5H18.5V7H5.5z|f M10.8 11H13.2V13.8H16V16.2H13.2V19H10.8V16.2H8V13.8H10.8z",
    "field_coil": "c 12 11 8.5|c 12 11 4|M12 2.5V7M12 15V19.5M3.5 11H8M16 11H20.5M6 5L9.2 8.2M18 5L14.8 8.2M6 17L9.2 13.8M18 17L14.8 13.8|M6.5 22H17.5",
    "fireproof_cloth": "M3 4H21V20H3z|M3 8H7M17 20V16H21|f M12.3 6C15.5 9 16.5 11 16.5 13A4.5 4.5 0 0 1 7.5 13C7.5 11.5 8.3 10.3 9.5 9.5C9.7 10.7 10.3 11.3 11 11.5C10.8 9.5 11.2 7.5 12.3 6z",
    "forged_papers": "r 2.5 5 19 14|M14 10H19M14 14H19|d 8 10 2.2|f M4.5 17C4.5 14.3 6 13.2 8 13.2C10 13.2 11.5 14.3 11.5 17z",
    "glassware": "M12 20V12.5L6 7.5V3M12 15L18 9V3M8.8 9.8L3.5 10M15 12H20.5|f M6 19H18V22H6z",
    "grain": "M12 22V7|f M12 2L14.2 5L12 8L9.8 5z|f M11 12C7.5 12 6 10 6 7C9 7 11 8.8 11 12z|f M13 12C16.5 12 18 10 18 7C15 7 13 8.8 13 12z|f M11 17.5C7.5 17.5 6 15.5 6 12.5C9 12.5 11 14.3 11 17.5z|f M13 17.5C16.5 17.5 18 15.5 18 12.5C15 12.5 13 14.3 13 17.5z",
    "heat_pack": "r 3 12 18 9.5|M7.5 9.5C5.5 7.5 9.5 5 7.5 2.5M12 9.5C10 7.5 14 5 12 2.5M16.5 9.5C14.5 7.5 18.5 5 16.5 2.5|M6.5 18L9.5 15.5L12 18L14.5 15.5L17.5 18",
    "hull_plate": "M3 5L9 3L13 5.5L21 4V19.5L15 21L10 18.5L3 20z|d 6.5 8 1.2|d 17.5 8 1.2|d 6.5 15.8 1.2|d 17.5 16 1.2|d 12 9.5 1.2",
    "listening_device": "M7 10A5.5 5.5 0 0 1 18 10C18 14 14 14.5 14 18A3.5 3.5 0 0 1 7.5 19.5|M10.3 10.5A2.2 2.2 0 0 1 14.7 10.5|d 11.5 14.6 1.6",
    "manuscript": "M6 4H18V20H6z|M9 9H15M9 13H15|b 3 2 18 3.6|b 3 18.4 18 3.6",
    "medical_kit": "r 2.5 7.5 19 13|M8.5 7.5V3.5H15.5V7.5|f M10.6 10H13.4V12.6H16V15.4H13.4V18H10.6V15.4H8V12.6H10.6z",
    "mended_cloth": "M3 4H21V20H3z|M3.5 17L20.5 7|M7.3 11.5L9.8 15.8M11.8 9L14.2 13.2M16.2 6.4L18.6 10.6",
    "music": "M9 18V4.5L19 2.5V16|M9 8.5L19 6.5|d 6.5 18 3.2|d 16.5 16 3.2",
    "oath_iron": "M2.5 17.5L7 7.5H17L21.5 17.5z|M8.5 14H15.5|b 2.5 17 19 3",
    "permit_stamp": "M9 13V11C9 9.5 7.5 8.5 7.5 6.2A4.5 4.5 0 0 1 16.5 6.2C16.5 8.5 15 9.5 15 11V13|f M4 13H20V18H4z|M4 21.5H20",
    "precision_lens": "M12 2C17.5 8 17.5 16 12 22C6.5 16 6.5 8 12 2z|M1.5 7.5H8M1.5 16.5H8M15.8 7.5L22.5 12L15.8 16.5",
    "ram_plate": "M7.5 3.5H16.5L21.5 8.5V15.5L16.5 20.5H7.5L2.5 15.5V8.5z|M7.5 7.5L11.5 12L7.5 16.5M13 7.5L17 12L13 16.5",
    "ration": "r 2.5 6 19 12|M8.8 6V18M15.2 6V18M2.5 12H21.5",
    "reference_clock": "c 12 12 9|M12 6.5V12L16 14.5|M12 1.5V4M12 20V22.5M1.5 12H4M20 12H22.5|d 12 12 1.6",
    "seed_stock": "r 3 2.5 18 19|M3 12H21M12 2.5V21.5|f M7.5 4.8C9.3 7 9.3 8.5 7.5 9.7C5.7 8.5 5.7 7 7.5 4.8z|f M16.5 4.8C18.3 7 18.3 8.5 16.5 9.7C14.7 8.5 14.7 7 16.5 4.8z|f M7.5 14.3C9.3 16.5 9.3 18 7.5 19.2C5.7 18 5.7 16.5 7.5 14.3z|f M16.5 14.3C18.3 16.5 18.3 18 16.5 19.2C14.7 18 14.7 16.5 16.5 14.3z",
    "ship_lamp": "M8 7V18.5M16 7V18.5|M9 4.5A3 2.8 0 0 1 15 4.5|b 5.5 4.5 13 3|b 5.5 18 13 3.5|f M12 9.5C14 12 14.3 13 14.3 14.2A2.3 2.3 0 0 1 9.7 14.2C9.7 13 10 12 12 9.5z",
    "ship_log": "M5 21.5V2.5H19.5V21.5z|M9 2.5V21.5|f M14.3 6L16 10.3L20 12L16 13.7L14.3 18L12.6 13.7L10 12L12.6 10.3z",
    "side_arms": "M3 8H20V12H12|f M2.5 6H21.5V11.5H2.5z|f M4 11H9.5L8 20H3z|M9 14.5H12.5V11",
    "spirits": "M9.5 5V8.5C7 10 6 11 6 13V21.5H18V13C18 11 17 10 14.5 8.5V5|b 8.5 1.5 7 4|b 6 13.5 12 4.5",
    "star_chart": "M2.5 4H21.5V20H2.5z|M6.5 15.5L10.5 9L14.5 13L18 7.5|d 6.5 15.5 1.9|d 10.5 9 1.9|d 14.5 13 1.9|d 18 7.5 1.9",
    "still_band": "M3 8.5V15.5C3 18 7 20 12 20C17 20 21 18 21 15.5V8.5|M12 4C17 4 21 6 21 8.5C21 11 17 13 12 13C7 13 3 11 3 8.5C3 6 7 4 12 4z",
    "stun_cells": "r 5 5 14 16.5|b 9 1.8 6 3|f M13.5 7.5L8 14H11.5L10.5 19L16 12.5H12.5z",
    "tea": "M3.5 9H17V14C17 18 14.5 20 10.2 20C6 20 3.5 18 3.5 14z|M17 11H21V16H16.5|f M10 7C7.5 5.5 7.8 3 10.5 1.5C12.8 3.2 12.5 5.8 10 7z",
    "tinned_food": "r 5 4.5 14 15.5|b 3.8 2.2 16.4 3.3|b 3.8 18.8 16.4 3.3|f M7.8 11H16.2C16.2 14.5 14.5 16 12 16C9.5 16 7.8 14.5 7.8 11z",
    "torpedo_body": "M5 8.5H16C19.5 8.5 21 10.5 22 12C21 13.5 19.5 15.5 16 15.5H5z|f M1.5 5H5.5V19H1.5z|M15 8.5V15.5|M7 21H17M9 15.5V21M14 15.5V21",
    "toy": "M3 15V10H8V6H14V10H21V15z|M11 6V2.5|d 7 18.5 3|d 17 18.5 3",
    "translator": "M2.5 3.5H14V12H8L4.5 15V12H2.5z|f M10.5 13.5H15.5V8H21.5V17H19.5V20.5L15.5 17H10.5z",
    "water_filter": "M12 2C15.5 6 17 8 17 10.3A5 5 0 0 1 7 10.3C7 8 8.5 6 12 2z|M3 18H21|M6 21.5V18M10 21.5V18M14 21.5V18M18 21.5V18",
}
CARE = {
    "cold": "ui:dangers/cold_chain", "fragile": "ui:dangers/fragile", "alive": "ui:dangers/alive",
    "dry": "f M2.5 11.5A9.5 9 0 0 1 21.5 11.5z|M12 2V19A2.3 2.3 0 0 0 16.6 19",
    "upright": "M7.5 18V6M3.6 9.6L7.5 4.8L11.4 9.6M16.5 18V6M12.6 9.6L16.5 4.8L20.4 9.6M3 21.3H21",
}
DANGERS = {"poison": ("dangers/toxic", "poison"), "blast": ("dangers/explosive", "blast"), "radiation": ("dangers/radioactive", "rays")}     # icon, and its outline in art.py


def icon(path):
    return re.sub(r"<title>.*?</title>|</?svg[^>]*>", "", open(os.path.join(ROOT, "ui", "icons", path + ".svg"), encoding="utf-8").read())


def art(what):
    return icon(what[3:]) if what.startswith("ui:") else draw(what)


def hexa(c):
    f = lambda v: round(255 * (v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))     # noqa: E731
    return "#" + "".join(f"{f(v):02x}" for v in c)


def card(ground, ink, inner):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="{PX}" height="{PX}" style="display:block;color:{ink}"><rect width="48" height="48" fill="{ground}"/>{inner}</svg>'


def put(inner, x, y, size, grid=24):
    k = size / grid
    return f'<g transform="translate({x - size / 2:.3f} {y - size / 2:.3f}) scale({k:.4f})">{inner}</g>'


def owner(people):
    c = CULTURES[people]
    ground = max((c["hull"], c["second"]), key=lambda v: (max(v) - min(v)) / max(v))       # its stronger color
    light = .2126 * ground[0] + .7152 * ground[1] + .0722 * ground[2]
    return card(hexa(ground), INK if light > .20 else "#efe9da", put(icon("emblems/" + people), 24, 24, 35, 48))


def contents(what):
    return card(CARD, INK, put(art(what), 24, 24, 37))


def handling(sign):
    if sign in CARE:
        return card(CARD, INK, put(art(CARE[sign]), 24, 24, 37))
    path, shape = DANGERS[sign]
    o, x, y, size = art_.DANGERS[shape]
    o = " ".join(f"{u},{v}" for u, v in o)
    return card(DANGER, INK, f'<polygon points="{o}" fill="{INK}"/><g transform="translate({x} {y}) scale(.86) translate({-x} {-y})"><polygon points="{o}" fill="{DANGER}"/></g>' + put(icon(path), x, y, size * .9))


def all_():
    out = {f"owner/{p}": owner(p) for p in CULTURES if p not in ("none", "selvane", "joined")}
    out.update({f"contents/{g}": contents(a) for g, a in GOODS.items()})
    for d, key in (("materials", "material_"), ("goods", "")):
        for f in sorted(f for f in os.listdir(os.path.join(ROOT, "ui", "icons", d)) if f.endswith(".svg")):
            out[f"contents/{('' if key else 'group_') + f[:-4].replace('material_', '').replace('_goods', '')}"] = contents(f"ui:{d}/{f[:-4]}")
    out.update({f"handling/{s}": handling(s) for s in [*CARE, *DANGERS]})
    return out


def main(folder):
    pics = all_()
    with browser() as b:
        page = b.new_page(viewport=dict(width=PX, height=PX))
        for name, svg in pics.items():
            path = os.path.join(folder, name + ".png")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            page.set_content(f'<body style="margin:0">{svg}</body>')
            page.screenshot(path=path)
    print(len(pics), "pictures")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "tags", "pictures"))
