"""python ui/build/icons.py : draws every icon. Writes ui/icons/<group>/<id>.svg, pictures of them in ui/icons/png/, and ui/icons/icons.json.

One family: a grid of 24 units, lines 2 wide with square ends, and at most one solid part, which is the thing that the icon is about.
Each icon is a line of text here:  M... a drawn line   f M... a solid shape   c x y r a ring   d x y r a dot   r x y w h a frame   b x y w h a solid box
They have no color of their own: `currentColor` takes the color of the text around them.
"""
import json
import math
import os
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "icons")
BOLD = TTFont(os.path.join(HERE, "..", "fonts", "WatchkeeperSans-Bold.ttf"))
CATALOG = json.load(open(os.path.join(HERE, "..", "..", "catalog", "catalog.json"), encoding="utf-8"))["entries"]
n = lambda v: f"{round(v, 2):g}"


def text_path(text, x, y, size, middle=True):
    """Letters as outlines, so that no icon needs a font."""
    gs, cmap, k = BOLD.getGlyphSet(), BOLD.getBestCmap(), size / 1000
    w = sum(gs[cmap[ord(c)]].width for c in text) * k
    x = x - w / 2 if middle else x
    out = ""
    for c in text:
        pen = SVGPathPen(gs, ntos=n)
        gs[cmap[ord(c)]].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        out += pen.getCommands()
        x += gs[cmap[ord(c)]].width * k
    return out


def ring(x, y, r):
    return f"M{n(x - r)} {n(y)}a{n(r)} {n(r)} 0 1 0 {n(2 * r)} 0a{n(r)} {n(r)} 0 1 0 {n(-2 * r)} 0z"


def regular(x, y, r, k, turn=0):
    return "M" + "L".join(f"{n(x + r * math.sin(math.radians(turn + 360 * i / k)))} {n(y - r * math.cos(math.radians(turn + 360 * i / k)))}" for i in range(k)) + "z"


def draw(text):
    """The icon language above, as SVG."""
    lines, solid = "", ""
    for part in text.split("|"):
        part = part.strip()
        k, v = part[0], part[1:].split()
        if k == "M":
            lines += f'<path d="{part}"/>'
        elif k == "f":
            solid += f'<path d="{part[1:].strip()}"/>'
        elif k == "c":
            lines += f'<circle cx="{v[0]}" cy="{v[1]}" r="{v[2]}"/>'
        elif k == "d":
            solid += f'<circle cx="{v[0]}" cy="{v[1]}" r="{v[2]}"/>'
        elif k == "r":
            lines += f'<rect x="{v[0]}" y="{v[1]}" width="{v[2]}" height="{v[3]}"/>'
        elif k == "b":
            solid += f'<rect x="{v[0]}" y="{v[1]}" width="{v[2]}" height="{v[3]}"/>'
        else:
            raise ValueError(part)
    out = f'<g fill="none" stroke="currentColor" stroke-width="2" stroke-miterlimit="8">{lines}</g>' if lines else ""
    return out + (f'<g fill="currentColor">{solid}</g>' if solid else "")


HEX = "M12 2.8L20 7.4V16.6L12 21.2L4 16.6V7.4z"
CRATE = "M3 8L12 3.5L21 8V17L12 21.5L3 17z|M3 8L12 12.5L21 8|M12 12.5V21.5"
SHIELD = "M12 3L20 6V12C20 16.5 16.5 19.5 12 21.5C7.5 19.5 4 16.5 4 12V6z"
GLOBE = "c 12 12 9"
SHIP = "M12 2.5L17 9V17L14 21H10L7 17V9z"
TRI = "M12 3.5L21.5 20H2.5z"
PERSON = "d 12 6.5 3.5|M5 21V17C5 14 7 12.5 12 12.5C17 12.5 19 14 19 17V21"

ICONS = {
    # every kind of thing in the catalog
    "kinds": {
        "asteroid": ("Asteroid", "M8 4L15 3L20.5 8L19.5 15.5L14 20.5L6.5 19L3.5 12.5z|d 9.5 10 1.8|d 14.5 14 2.2"),
        "beacon": ("Beacon", "M12 10V21M7.5 21H16.5|d 12 7 2.5|M6.5 12A7.5 7.5 0 0 1 6.5 2.5M17.5 12A7.5 7.5 0 0 0 17.5 2.5"),
        "capital": ("Capital city", "M2 21H22|M4 21V12H8.5V21M15.5 21V9.5H20V21|f M9.5 21V7L12 2.5L14.5 7V21z"),
        "civilian_ship": ("Civilian ship", "M12 2.5L16.5 7V13M7.5 13V7L12 2.5|r 4.5 13 15 6|b 9 15 6 2|M9 19V22M15 19V22"),
        "clothing": ("Clothing", "M8.5 3.5L3 7L5 11L7.5 10V20.5H16.5V10L19 11L21 7L15.5 3.5C15 5.5 13.5 6.5 12 6.5C10.5 6.5 9 5.5 8.5 3.5z"),
        "culture": ("Culture", "M5 22V3|f M6 4H20L16.5 8.5L20 13H6z"),
        "currency": ("Money", "c 12 12 9|M12 6.5V17.5|M8.5 9H15.5M8.5 15H15.5"),
        "debris": ("Debris", "M3 9L10 3.5L12 8.5L6.5 12.5z|f M14 11L21 9L19.5 16.5L15 15z|M6 17L10.5 15.5L11.5 20.5L7 21z"),
        "derelict": ("Derelict", "M12 2.5L17 9V10.5L13.5 13L17 15V17L14 21H10L7 17V14.5L10 12L7 10V9z"),
        "effect": ("Blast", "f " + "M" + "L".join(f"{n(12 + (9.8 if i % 2 == 0 else 4.2) * math.sin(math.pi * i / 8))} {n(12 - (9.8 if i % 2 == 0 else 4.2) * math.cos(math.pi * i / 8))}" for i in range(16)) + "z"),
        "good": ("Goods", CRATE),
        "material": ("Raw material", "M6.5 10L11 4.5L17.5 6L20.5 12.5L17 20H7L3.5 15z|M6.5 10L12 12.5L17.5 6M12 12.5L14 20"),
        "melee_weapon": ("Hand to hand weapon", "M21 3L9.5 14.5|M5.5 12.5L11.5 18.5|f M7.2 15.2L8.8 16.8L4.5 21L3 19.5z"),
        "nebula": ("Nebula", "M3 15C2 11 6 8 9 10C9.5 5.5 16 4.5 17 9C21.5 9 22 15 18 15.5H6|M5 19.5H13M16 19.5H20"),
        "people_kit": ("People kit", "d 8 6.5 2.8|M3 20V16.5C3 13.5 5 12 8 12C11 12 13 13.5 13 16.5V20|M15 9.5H21M18 6.5V12.5"),
        "person": ("Person", PERSON),
        "point_of_interest": ("Point of interest", "M12 2.5L21.5 12L12 21.5L2.5 12z|d 12 12 3"),
        "ranged_weapon": ("Rifle", "M2 9H17M17 9V7M17 10H22|f M2 8H13V12H10L9 17H6L7 12H2z"),
        "room": ("Room", "M21 15V21H3V3H21V9|f M21 9L15 6.5V14L21 15z"),
        "satellite": ("Satellite", "b 9.5 9 5 6|r 2 9.5 5 5|r 17 9.5 5 5|M7 12H9.5M14.5 12H17|M12 9V6M8.5 5.5C10 3.5 14 3.5 15.5 5.5"),
        "scanner": ("Hand scanner", "r 7 9 10 12.5|b 9.5 11.5 5 4|M8 6A5.7 5.7 0 0 1 16 6M5.2 3.8A9.6 9.6 0 0 1 18.8 3.8"),
        "shuttlecraft": ("Shuttlecraft", "M12 4C15.5 6.5 16.5 10 16.5 13V18H7.5V13C7.5 10 8.5 6.5 12 4z|M7.5 13L3 18V20.5M16.5 13L21 18V20.5|b 10 9 4 3"),
        "spacesuit": ("Spacesuit", "r 5.5 3 13 11|b 8.5 6 7 5|M4 21V18.5L7 14M20 21V18.5L17 14M9 18H15"),
        "starship": ("Starship", SHIP + "|b 10.5 8.5 3 5|M9 21V22.5M15 21V22.5"),
        "station": ("Station", "d 12 12 3.2|c 12 12 7|M12 5V1.5M12 19V22.5M5 12H1.5M19 12H22.5"),
        "system": ("Star system", "d 12 12 3|c 12 12 6|M21.5 12A9.5 9.5 0 1 1 12 2.5|d 18.2 4.6 1.8"),
        "tool": ("Tool", "M13.5 10.5L5 19M4.4 18.4L7 21|M19.5 8.5L16.5 9L14.9 7.4L15.5 4.4A5 5 0 1 0 19.5 8.5z"),
        "world": ("World", GLOBE + "|M3.5 9C8 11.5 16 11.5 20.5 9M3.5 15C8 17.5 16 17.5 20.5 15"),
    },
    "systems": {
        "shield": ("Shield", SHIELD),
        "hull": ("Hull", "M4 4H20V20H4z|M4 12H20M12 4V12|M8 12V20M16 12V20"),
        "beam": ("Beams", "M5 19L21 3|M12.5 3H21V11.5|d 5.5 18.5 3.5"),
        "torpedo": ("Torpedoes", "f M21.5 2.5C17.5 3 15.5 4 13.5 6L7 12.5L11.5 17L18 10.5C20 8.5 21 6.5 21.5 2.5z|M8 16L3 21M5.5 13L2.5 14.5M11 18.5L9.5 21.5"),
        "tractor": ("Tractor beam", "b 8.5 2 7 3.5|M9.5 7L3.5 21M14.5 7L20.5 21|M8 13.5H16M6.5 18H17.5"),
        "drive": ("Engines", "M7 2.5H17V8L20 14H4L7 8z|f M8 16H16L12 22.5z"),
        "jump_drive": ("Jump drive", "M12 2.5V21.5|M7 6C4 9.5 4 14.5 7 18M17 6C20 9.5 20 14.5 17 18|d 12 12 2.8"),
        "thrusters": ("Thrusters", "r 8.5 8.5 7 7|f M9 6.5H15L12 1.5z|f M9 17.5H15L12 22.5z|f M6.5 9V15L1.5 12z|f M17.5 9V15L22.5 12z"),
        "sensors": ("Sensors", "M12 12L18.5 5.5|d 12 12 2.2|M18.4 12A6.4 6.4 0 1 1 12 5.6|M16.5 20.4A9.6 9.6 0 1 1 12 2.4"),
        "life_support": ("Life support", "M3 7H13.5A3 3 0 1 0 10.5 4|M3 12H18A3.2 3.2 0 1 1 14.8 15.2|M3 17H9.5A2.6 2.6 0 1 1 7 19.5"),
        "reactor": ("Reactor", "c 12 12 9|f M13.5 4.5L7 13H11.5L10 19.5L17 11H12.5z"),
        "transporter": ("Transporter", "M5 21H19|M7.5 17.5V13M12 17.5V9M16.5 17.5V13|d 12 5 2|d 7.5 9.5 1.4|d 16.5 9.5 1.4"),
        "cargo_hold": ("Cargo hold", "M3 21V3H21V21|b 6 13 5.5 8|b 13 13 5 8|r 8 6.5 8 5"),
        "comms": ("Communications", "M4 4C4 12.5 11.5 20 20 20L4 4z|M11.5 12.5L16 8|d 17.5 6.5 2.2"),
        "docking_collar": ("Docking collar", "c 12 12 9|c 12 12 4.5|" + "|".join(f"d {n(12 + 6.75 * math.cos(math.radians(a)))} {n(12 + 6.75 * math.sin(math.radians(a)))} .1" for a in (0,))),
        "lifeboat": ("Lifeboats", "M6 21V9.5C6 5.5 8.5 3 12 3C15.5 3 18 5.5 18 9.5V21z|d 12 9 2|M8.5 17C8.5 14 10 13 12 13C14 13 15.5 14 15.5 17"),
        "medical": ("Medical", "r 3 3 18 18|f M10 7H14V10H17V14H14V17H10V14H7V10H10z"),
        "helm": ("Helm", "M12 13.5V4|d 12 4.5 2.8|M4 20.5V16.5C7 13.5 17 13.5 20 16.5V20.5z"),
        "gravity": ("Gravity", "M3 20H21|M12 3V15M7 10.5L12 15.5L17 10.5"),
        "heat": ("Heat", "M10 14V5A2.5 2.5 0 0 1 15 5V14A4.5 4.5 0 1 1 10 14z|d 12.5 17.5 2.2|M18.5 5H21.5M18.5 9H21.5"),
    },
    "actions": {
        "scan": ("Scan", "M3 8V3H8M16 3H21V8M21 16V21H16M8 21H3V16|M3 12H21"),
        "study": ("Study", "c 10.5 10.5 7|M15.5 15.5L21.5 21.5|d 10.5 10.5 2.5"),
        "hail": ("Hail", "d 5.5 12 2.5|M10 7.5A6.4 6.4 0 0 1 10 16.5M13.5 4.5A10.6 10.6 0 0 1 13.5 19.5M17 1.8A15 15 0 0 1 17 22.2"),
        "dock": ("Dock", "M3 3V21M3 12H8|f M8 7.5L13 12L8 16.5z|M21 5H15V19H21"),
        "undock": ("Undock", "M21 3V21|M15 12H5M9 7L4 12L9 17"),
        "land": ("Land", "M2.5 20.5H21.5|M12 3V14M7 9.5L12 14.5L17 9.5"),
        "take_off": ("Take off", "M2.5 20.5H21.5|M12 16V4.5M7 9L12 4L17 9"),
        "mine": ("Mine", "M20 20L9 9|M3 11.5C5 6.5 7.5 4.5 13 3|f M3.5 21.5L5.5 17L10 16.5L12.5 21.5z"),
        "drill": ("Drill", "r 7.5 2.5 9 7|f M9 11.5H15L12 22z|M8 14.5L16 12"),
        "trade": ("Trade", "M3 8H20M15.5 3.5L20 8L15.5 12.5|M21 16H4M8.5 11.5L4 16L8.5 20.5"),
        "buy": ("Buy", "M3 13V21H21V13|M12 2.5V14M7.5 10L12 14.5L16.5 10"),
        "sell": ("Sell", "M3 13V21H21V13|M12 15V4M7.5 8L12 3.5L16.5 8"),
        "pick_up": ("Pick up", "M4 21V15H9L12 17.5H17L21 15V18L17 21z|b 8.5 3 7 7"),
        "drop": ("Drop", "b 8.5 2.5 7 7|M12 12V20M8 16.5L12 20.5L16 16.5"),
        "carry": ("Carry", "r 7 7 10 8|M3 12V18.5H21V12|M12 7V3"),
        "use": ("Use", "M9 21L5 14.5L7 13L9 14.5V4.5A1.7 1.7 0 0 1 12.5 4.5V10.5L18.5 12V17L17 21z"),
        "open": ("Open", "M9 3H3V21H9M15 3H21V21H15|M12 12H7.5M10 9L7 12L10 15|M12 12H16.5M14 9L17 12L14 15"),
        "close": ("Close", "M3 3V21M21 3V21|M4 12H10M7 8.5L10.5 12L7 15.5|M20 12H14M17 8.5L13.5 12L17 15.5"),
        "talk": ("Talk", "M3 4H21V16H12L7 21V16H3z|M7.5 8.5H16.5M7.5 12H13"),
        "attack": ("Attack", "c 12 12 6.5|M12 1.5V8M12 16V22.5M1.5 12H8M16 12H22.5"),
        "block": ("Block", SHIELD + "|M7.5 12H16.5"),
        "dodge": ("Dodge", "d 7 5.5 2.5|M7.5 9.5L12 13.5L8.5 21|M12 13.5H17|M15 4.5H21.5M18.5 1.5L21.5 4.5L18.5 7.5"),
        "cover": ("Take cover", "b 11 8 11 14|d 6.5 9 3|M3 22V18C3 15 5 14 9 14"),
        "aim": ("Aim", "c 12 12 9|d 12 12 1.8|M12 3V7M12 17V21M3 12H7M17 12H21"),
        "reload": ("Reload", "M19.5 8A8.7 8.7 0 1 0 20.7 12|M20.5 2.5V8.5H14.5|b 10 9 4 6.5"),
        "climb": ("Climb", "M7 2V22M17 2V22|M7 6H17M7 11H17M7 16H17"),
        "sit": ("Sit", "M6 3V14H17V21M6 21V14|d 12 5.5 2.5"),
        "beam_over": ("Transport", "M4 21H20|M12 17V6M7.5 10.5L12 6L16.5 10.5|M7 17V15M17 17V15|M7 3H17"),
        "tow": ("Tow", "r 2.5 8 7 8|M9.5 12H15|f M15 6.5L22 9V15L15 17.5z"),
        "repair": ("Repair", "M20.5 7L16.5 11L13 7.5L17 3.5A5.7 5.7 0 0 0 9.7 11L3 17.7L6.3 21L13 14.3A5.7 5.7 0 0 0 20.5 7z"),
        "heal": ("Heal", "f M9 3H15V9H21V15H15V21H9V15H3V9H9z"),
        "orbit": ("Orbit", "d 12 12 4.5|M5.5 16.5C1 20 2.5 22 8 19C15 15 22 8 21 4.5C20 2 16 3.5 12.5 6"),
        "jump": ("Jump", "M3 6H10M3 12H13M3 18H10|f M13 3.5L22 12L13 20.5L15.5 12z"),
        "match_speed": ("Match speed", "M4 7H15M4 17H15|f M14 3.5L20.5 7L14 10.5z|f M14 13.5L20.5 17L14 20.5z"),
        "lock_target": ("Lock on", "M12 2.5L21.5 12L12 21.5L2.5 12z|c 12 12 3.5"),
        "next_target": ("Next target", "c 7 12 4.5|f M14 6L22 12L14 18z"),
        "evade": ("Evade", "M4 21C4 13 19 15 19 5|M14.5 8.5L19 4L23 8.5"),
        "hold_fire": ("Hold fire", "c 12 12 9|M5.6 5.6L18.4 18.4"),
        "leave": ("Leave", "M13 3H3V21H13|M8.5 12H20M15.5 7L20.5 12L15.5 17"),
        "follow": ("Follow", "M4 12L12 4L20 12M4 20L12 12L20 20"),
        "group_up": ("Form up", "f M12 2L16 9H8z|f M5.5 13L9.5 20H1.5z|f M18.5 13L22.5 20H14.5z"),
        "mark": ("Mark for the crew", "f M12 21L6.5 12.5A6.5 6.5 0 1 1 17.5 12.5z"),
        "wait": ("Wait", "b 6 4 4 16|b 14 4 4 16"),
        "power": ("Move power", "f M13.5 2L4.5 13.5H11L9.5 22L19.5 10H13z"),
        "give_order": ("Give an order", "d 8 7 3|M2.5 21V17.5C2.5 14.5 4.5 13 8 13C9.5 13 11 13.5 12 14.5|M12 10H21M17.5 6.5L21 10L17.5 13.5"),
    },
    "status": {
        "friendly": ("Friend: a circle", "c 12 12 8.5"),
        "wary": ("Not decided: a square", "r 4 4 16 16"),
        "hostile": ("Hostile: a diamond", "M12 2L22 12L12 22L2 12z"),
        "unknown": ("Unknown contact", "r 4 4 16 16 |f " + text_path("?", 12, 16.4, 13)),
        "wounded": ("Wounded", "M12 21L4 13A5 5 0 0 1 12 6.5A5 5 0 0 1 20 13z|M12 6.5L10 11L14 13.5L12 17.5"),
        "stunned": ("Stunned", "M12 3A9 9 0 1 1 3 12A6.5 6.5 0 0 0 9.5 17.5A5 5 0 1 0 12 8"),
        "low_air": ("Air is low", "r 7.5 7 9 14.5|M10 7V3H14V7|b 9.5 17 5 2.5"),
        "burning": ("On fire", "M12 21.5A6.5 6.5 0 0 1 5.5 15C5.5 10 11 8.5 11 2.5C15 5 15.5 8.5 15 10.5L17 9C18 11 18.5 13 18.5 15A6.5 6.5 0 0 1 12 21.5z|f M12 21A3 3 0 0 1 9 18C9 15.5 12 15 12 12.5C14 14 15 16 15 18A3 3 0 0 1 12 21z"),
        "frozen": ("Freezing", "M12 2V22M3.3 7L20.7 17M3.3 17L20.7 7|M9 3.5L12 6.5L15 3.5M9 20.5L12 17.5L15 20.5"),
        "shield_down": ("Shield down", "M4 12V6L12 3L20 6V12C20 13.5 19.6 15 19 16M15 19.7C14 20.4 13 21 12 21.5C8 19.7 5.5 17.5 4.5 15|M2.5 2.5L21.5 21.5"),
        "breach": ("Hull breach", "M3 3H21V21H3z|f M12 6L13.5 10L18 9L15 12.5L18 16L13.5 15L11 18.5L10.5 14.5L6 14L9.5 11.5L7.5 8L11 9.5z"),
        "disabled": ("Disabled", "c 12 12 9|b 7 10 10 4"),
        "low_fuel": ("Fuel is low", "M4 21V3H14V21z|M14 10H17V17.5A2 2 0 0 0 21 17.5V8L17.5 4.5|b 6.5 16.5 5 2.5"),
        "overheated": ("Too hot", "M8 14V5A2.5 2.5 0 0 1 13 5V14A4.5 4.5 0 1 1 8 14z|b 9.5 7 2 9|d 10.5 17.5 2.5|f M17.5 3H20L19.5 11.5H18z|d 18.75 14.5 1.4"),
        "charging": ("Charging", "r 2.5 7 16 10|M21 10V14|f M12 7.5L6.5 12.7H10L9 16.5L14.5 11.3H11z"),
        "targeted": ("Somebody has locked on to you", "M12 2L22 12L12 22L2 12z|f M10.6 6.5H13.4L13 13H11z|d 12 16 1.5"),
        "signal_lost": ("No signal", "M3 21V17M8 21V13M13 21V9|M17 3L22 8M22 3L17 8"),
        "docked": ("Docked", "c 7.5 12 5|c 16.5 12 5"),
        "hidden": ("Not seen", "M2.5 12C7 5 17 5 21.5 12C17 19 7 19 2.5 12z|M4 20.5L20 3.5"),
        "seen": ("Seen", "M2.5 12C7 5 17 5 21.5 12C17 19 7 19 2.5 12z|d 12 12 3"),
        "banned": ("Banned here", "c 12 12 9|M5.6 18.4L18.4 5.6"),
        "wanted": ("Wanted here", "M12 20.5V4.5M5 11L12 4L19 11"),
        "connected": ("In the game", "d 8 7.5 3|M2.5 20V17C2.5 14 4.5 13 8 13C11.5 13 13.5 14 13.5 17V20|M15 11L18 14L22.5 8"),
        "speaking": ("Speaking", "M3 9V15H7L12 20V4L7 9z|M15.5 8.5A5 5 0 0 1 15.5 15.5M18.5 5A10 10 0 0 1 18.5 19"),
        "asleep": ("Off watch", "M14 3A9.3 9.3 0 1 0 21 15A8.5 8.5 0 0 1 14 3z"),
        "on_watch": ("On watch", "c 12 12 9|M12 6.5V12L16 14.5"),
    },
    "dangers": {
        "no_air": ("No air", "M3 8H12A3 3 0 1 0 9 5M3 13H16A3.2 3.2 0 1 1 12.8 16.2|M4 21L20 3"),
        "thin_air": ("Thin air", "M3 8H12A3 3 0 1 0 9 5|M3 13H6M9 13H12M15 13H18|M3 18H5M8 18H10M13 18H15"),
        "no_ground": ("No ground to land on", "M12 2.5V13M7.5 8.5L12 13L16.5 8.5|M3 18H6M10 18H14M18 18H21M3 21.5H4.5M8 21.5H9.5M14.5 21.5H16M19.5 21.5H21"),
        "deep_cold": ("Deep cold", "M6 14V5A2.5 2.5 0 0 1 11 5V14A4.5 4.5 0 1 1 6 14z|d 8.5 17.5 2.2|M18 3V13M14.5 9.5L18 13L21.5 9.5"),
        "heat": ("Heat", "M6 14V5A2.5 2.5 0 0 1 11 5V14A4.5 4.5 0 1 1 6 14z|b 7.5 6 2 10|d 8.5 17.5 2.2|M18 14V4M14.5 7.5L18 4L21.5 7.5"),
        "beyond_a_suit": ("No suit survives this", "r 5.5 3 13 11|M9 6.5L15 10.5M15 6.5L9 10.5|M4 21V18.5L7 14M20 21V18.5L17 14"),
        "heavy_gravity": ("Heavy gravity", "M3 21H21|f M8 9H16V14H8z|M12 2V9|M5 14.5L5 18M19 14.5V18M3 16L5 18.5L7 16M17 16L19 18.5L21 16"),
        "weak_gravity": ("Weak gravity", "M3 21H21|r 8 5 8 6|M12 18V14M5 18V12M19 18V12"),
        "lava": ("Lava", "M2.5 20.5L8.5 8H15.5L21.5 20.5z|M9 8C9 11 11 10.5 11 13.5M15 8C15 12 13.5 12 14 16|d 9 3.5 1.5|d 14.5 4 1.5"),
        "fragile": ("Fragile", "M6 2.5H18L17 10C16.5 13 14.5 14.5 12 14.5C9.5 14.5 7.5 13 7 10z|M12 14.5V21M7 21H17|M13 3L10.5 7L13.5 9"),
        "cold_chain": ("Keep cold", "M12 2V13M7.3 4.8L16.7 10.2M7.3 10.2L16.7 4.8|M3 16V21.5H21V16"),
        "explosive": ("Explosive", "d 10 14.5 7|M14.5 9.5L17 7C18.5 5.5 19.5 6 21.5 4"),
        "toxic": ("Poison", "M9 2.5H15M10 2.5V9L4.5 19A1.6 1.6 0 0 0 6 21.5H18A1.6 1.6 0 0 0 19.5 19L14 9V2.5|f M8 15H16L18.5 20H5.5z"),
        "alive": ("Alive: needs care", "M12 21.5V11|M12 14C5.5 14 4 10 4 5.5C9 5.5 12 8 12 14z|f M12 12C12 6.5 15 3.5 20.5 3.5C20.5 8.5 18 12 12 12z"),
        "radioactive": ("Radioactive", "d 12 12 2.3|" + "|".join(f"f M{n(12 + 4 * math.cos(math.radians(a - 28)))} {n(12 + 4 * math.sin(math.radians(a - 28)))}L{n(12 + 10 * math.cos(math.radians(a - 28)))} {n(12 + 10 * math.sin(math.radians(a - 28)))}A10 10 0 0 1 {n(12 + 10 * math.cos(math.radians(a + 28)))} {n(12 + 10 * math.sin(math.radians(a + 28)))}L{n(12 + 4 * math.cos(math.radians(a + 28)))} {n(12 + 4 * math.sin(math.radians(a + 28)))}A4 4 0 0 0 {n(12 + 4 * math.cos(math.radians(a - 28)))} {n(12 + 4 * math.sin(math.radians(a - 28)))}z" for a in (-90, 30, 150))),
    },
    "goods": {
        "medicine": ("Medicine", "r 6 8 12 13.5|M8.5 8V3H15.5V8|f M10.7 11H13.3V13.7H16V16.3H13.3V19H10.7V16.3H8V13.7H10.7z"),
        "ship_parts": ("Ship parts", "M9.8 2.5H14.2L15 5.5L18 7.2L21 6.4L23 10L20.8 12L23 14L21 17.6L18 16.8L15 18.5L14.2 21.5H9.8L9 18.5L6 16.8L3 17.6L1 14L3.2 12L1 10L3 6.4L6 7.2L9 5.5z|d 12 12 3"),
        "luxury": ("Luxuries", "M7 3.5H17L21.5 9.5L12 21L2.5 9.5z|M2.5 9.5H21.5M8.5 9.5L12 21L15.5 9.5"),
        "food": ("Food", "M3 11H21C21 16.5 17.5 20 12 20C6.5 20 3 16.5 3 11z|M8 21.5H16|M8 8V4M12 8V3M16 8V4"),
        "culture_goods": ("Art and books", "M12 6C9.5 4 6 3.5 2.5 4V18.5C6 18 9.5 18.5 12 20.5C14.5 18.5 18 18 21.5 18.5V4C18 3.5 14.5 4 12 6z|M12 6V20"),
        "fuel": ("Fuel", "M12 2.5C15.5 8 19 11 19 15A7 7 0 0 1 5 15C5 11 8.5 8 12 2.5z|f M8 15A4 4 0 0 0 12 19V16.5A1.5 1.5 0 0 1 10.5 15z"),
        "arms": ("Arms", "M4 7L7.5 3.5L17 13M20 7L16.5 3.5L7 13|f M5 14L10 19L6.5 22L2 17.5z|f M19 14L14 19L17.5 22L22 17.5z"),
        "living": ("Living things", "M12 21.5V11|M12 15C6 15 4 11 4 7C9 7 12 9.5 12 15z|f M12 12C12 7 14.5 3.5 20 3.5C20 8.5 17.5 12 12 12z"),
        "tools_goods": ("Tools", "r 2.5 9 19 11.5|M8 9V5H16V9|M2.5 14H21.5|b 10.5 12 3 4"),
        "documents": ("Documents", "M5 2.5H14.5L19 7V21.5H5z|M8.5 11H15.5M8.5 15H13|d 15 18 1.8"),
    },
    "quests": {
        "quest": ("Quest", "M5 2.5H19V21.5L12 16.5L5 21.5z"),
        "quest_ready": ("Quest: go back and report", "M5 2.5H19V21.5L12 16.5L5 21.5z|f M8.5 5.5H15.5V12H8.5z"),
        "quest_done": ("Quest done", "f M5 2.5H19V21.5L12 16.5L5 21.5zM8.2 9.2L6.9 10.6L10.9 14.4L17.2 7.4L15.8 6.1L10.8 11.6z"),
        "quest_failed": ("Quest failed", "M5 2.5H19V21.5L12 16.5L5 21.5z|M8.5 6L15.5 13M15.5 6L8.5 13"),
        "objective": ("To do", "r 4 4 16 16"),
        "objective_done": ("Done", "r 4 4 16 16|M7.5 12L11 15.5L17 8"),
        "objective_optional": ("To do, if you choose", "M4 9V4H9M15 4H20V9M20 15V20H15M9 20H4V15"),
        "clue": ("Clue", "c 10 10 6.5|M14.7 14.7L21 21|M7.5 10H12.5"),
        "time_limit": ("Time is running out", "M6 2.5H18M6 21.5H18|M7 2.5V7L12 12L17 7V2.5M7 21.5V17L12 12L17 17V21.5|f M9 20L12 15.5L15 20z"),
    },
    "dialogue": {
        "say": ("Say", "M3 4H21V16H12L7 21V16H3z"),
        "ask": ("Ask", "M3 3H21V17H12L7 22V17H3z|f " + text_path("?", 12, 14.8, 13)),
        "offer": ("Offer", "M3 4H21V16H12L7 21V16H3z|M12 6.5V13.5M8.5 10H15.5"),
        "promise": ("Give your word", "M4 12L9 7L12 9.5L15 7L20 12L12 20z|M9 12.5L12 15.5L15 12.5"),
        "threaten": ("Threaten", "M3 3H21V17H12L7 22V17H3z|f M10.8 5H13.2L12.9 11H11.1z|d 12 13.4 1.4"),
        "refuse": ("Refuse", "M3 4H21V16H12L7 21V16H3z|M9 7L15 13M15 7L9 13"),
        "agree": ("Agree", "M3 4H21V16H12L7 21V16H3z|M7.5 10L11 13.5L16.5 7"),
        "persuade": ("Persuade", "M12 4V20M6 20H18|M4 7L12 5L20 7|M4 7L1.8 13H6.2zM20 7L17.8 13H22.2z"),
        "science": ("Use what you know", "c 12 12 2.2|M12 7.5C18 7.5 22 9.5 22 12C22 14.5 18 16.5 12 16.5C6 16.5 2 14.5 2 12C2 9.5 6 7.5 12 7.5z|M12 2C14.5 2 16.5 6 16.5 12C16.5 18 14.5 22 12 22C9.5 22 7.5 18 7.5 12C7.5 6 9.5 2 12 2z"),
        "listen": ("Listen", "M6 9.5A6 6 0 0 1 18 9.5C18 13.5 14.5 14 14.5 17.5A3.5 3.5 0 0 1 8 19|M9.5 10A2.6 2.6 0 0 1 14.5 10C14.5 12 12 12 12 14.5"),
        "end_call": ("End the call", "M3 15V11C7.5 6.5 16.5 6.5 21 11V15H16V11.5H8V15z|M9 19H15"),
        "consult": ("Ask your crew", "d 7 7 3|d 17 7 3|M2 20V17C2 14.5 4 13 7 13C10 13 12 14.5 12 17V20M12 17C12 14.5 14 13 17 13C20 13 22 14.5 22 17V20"),
    },
    "map": {
        "you": ("You", "f M12 2L20.5 21L12 16.5L3.5 21z"),
        "star": ("Star", "d 12 12 4|M12 1.5V5M12 19V22.5M1.5 12H5M19 12H22.5M4.6 4.6L7 7M17 17L19.4 19.4M4.6 19.4L7 17M17 7L19.4 4.6"),
        "destination": ("Destination", "c 12 12 9|c 12 12 4.5|d 12 12 1.2"),
        "course": ("Course", "d 4.5 19.5 2.5|M7 17.5L10 14.5M12 12.5L15 9.5|f M14.5 3.5H20.5V9.5z"),
        "waypoint": ("Waypoint", "M12 21.5L6 13A7 7 0 1 1 18 13z|d 12 9 2.3"),
        "range": ("Jump range", "d 12 12 2|" + "|".join(f"M{n(12 + 9 * math.cos(math.radians(a)))} {n(12 + 9 * math.sin(math.radians(a)))}A9 9 0 0 1 {n(12 + 9 * math.cos(math.radians(a + 32)))} {n(12 + 9 * math.sin(math.radians(a + 32)))}" for a in range(0, 360, 60))),
        "border": ("Border", "M12 2V5.5M12 8.5V12M12 15V18.5M12 20.5V22|f M9 8L3 12L9 16z|f M15 8L21 12L15 16z"),
        "lane": ("Lane", "M8 2L4 22M16 2L20 22|M12 3V7M12 10V14M12 17V21"),
        "distress": ("Distress call", "M12 2L22 12L12 22L2 12z|f " + text_path("!", 12, 16.6, 14)),
        "player": ("Another player", "M12 2.5L20 21L12 16.5L4 21z"),
        "world_rock": ("Rock world", GLOBE + "|d 9 9 1.8|d 15 13.5 2.3|d 9 15.5 1.2"),
        "world_desert": ("Desert world", GLOBE + "|M4 10C7 7.5 9.5 12 12.5 10C15.5 8 17.5 11.5 20 10M4 15C7 12.5 9.5 17 12.5 15C15.5 13 17.5 16.5 20 15"),
        "world_living": ("Living world", GLOBE + "|f M12 18C7.5 16 7 11 11.5 6.5C16 9 17 14 12 18z"),
        "world_ocean": ("Ocean world", GLOBE + "|f M3.5 12C6 10 7.5 10 10 12C12.5 14 14 14 16.5 12C18 11 19 11 20.5 12A8.5 8.5 0 0 1 3.5 12z"),
        "world_ice": ("Ice world", GLOBE + "|M12 6V18M6.8 9L17.2 15M6.8 15L17.2 9"),
        "world_icegiant": ("Ice giant", "c 12 12 6.5|M2 15.5C5 19 20.5 11 22 8.5"),
        "world_gas": ("Gas giant", GLOBE + "|M4.2 8H19.8M3 12H21M4.2 16H19.8"),
        "world_lava": ("Lava world", GLOBE + "|M9 3.5L12 8.5L8.5 12L13 15L11 20.5M12 8.5L18 10.5"),
        "natural_wonder": ("Natural wonder", "M2 20.5L9 7L13 14L15.5 10L22 20.5z|d 18 5 2.2"),
        "fossil": ("Fossil", "M12 12A2 2 0 1 1 14 14A5 5 0 1 1 15.5 7.5A8.5 8.5 0 1 0 20.5 15"),
        "wreck": ("Wreck", "M3 20L9 5.5L13 9L10.5 13L14 15.5L12 20z|f M15 12L21 15L19.5 20H15.5z"),
        "signal": ("Signal", "M2 12H5L7.5 5L11.5 19L15 8L17.5 12H22"),
        "ruin": ("Ruin", "M2.5 21H21.5|M5 21V8L8 5.5V21M12 21V12L15 9.5V21|f M17.5 17L21 15.5V21H17.5z"),
        "hideout": ("Hideout", "M2.5 21C2.5 10 7 4 12 4C17 4 21.5 10 21.5 21z|f M8.5 21V17A3.5 3.5 0 0 1 15.5 17V21z"),
        "outpost": ("Outpost", "M2.5 21H21.5|M5 21V15A7 7 0 0 1 15 15V21|M18.5 21V4|f M18.5 3.5L23 6L18.5 8.5z"),
        "vault": ("Vault", "r 3 3 18 18|c 12 12 4.5|M12 7.5V5.5M12 18.5V16.5M7.5 12H5.5M18.5 12H16.5"),
        "machine": ("Machine", "M3 21V11L8.5 14.5V11L14 14.5V3H20.5V21z|b 6.5 16.5 3 2.5|b 12.5 16.5 3 2.5"),
        "living_thing": ("Living thing", "M12 22V13M12 13L5 8.5V3M12 13L19 8.5V3M12 17L7.5 14.5M12 17L16.5 14.5|d 5 3.5 2|d 19 3.5 2|d 12 7 2.6|d 6.5 14 1.7|d 17.5 14 1.7|M12 13V8"),
        "settlement": ("Settlement", "M2.5 21H21.5|M4 21V12L8.5 8L13 12V21|f M15 21V14.5L18 12L21 14.5V21z"),
        "monument": ("Monument", "M5 21.5H19|M8.5 21.5L10 6L12 2.5L14 6L15.5 21.5z"),
    },
    "menu": {
        "continue": ("Continue", "f M6 3L20 12L6 21z"),
        "new_game": ("New game", "c 12 12 9|M12 7.5V16.5M7.5 12H16.5"),
        "load": ("Load", "M3 14V21H21V14|M12 2.5V15M7.5 11L12 15.5L16.5 11"),
        "save": ("Save", "M3 3H17L21 7V21H3z|M7.5 3V8.5H15V3|b 7 13 10 8"),
        "settings": ("Settings", "M2.5 7H8M13 7H21.5M2.5 17H11M16 17H21.5|c 10.5 7 2.5|c 13.5 17 2.5"),
        "controls": ("Controls", "M7 7H17C20 7 21.5 12 22 17C22 19.5 19 19.5 17.5 17.5L15.5 15H8.5L6.5 17.5C5 19.5 2 19.5 2 17C2.5 12 4 7 7 7z|d 8 11 1.4|d 16 11 1.4"),
        "sound": ("Sound", "M3 9V15H7L12 20V4L7 9z|M15.5 8.5A5 5 0 0 1 15.5 15.5M18.5 5A10 10 0 0 1 18.5 19"),
        "display": ("Display", "r 2.5 4 19 13|M8 21H16M12 17V21"),
        "language": ("Language", "M2.5 4H13M7.7 2V4M11 4C10 9 6.5 12 3 13.5M5 7.5C6.5 10.5 9 12.5 12 13.5|M12 21.5L16.5 10.5L21 21.5M13.5 18H19.5"),
        "accessibility": ("Reading and comfort", "d 12 4 2.3|M3.5 8.5L9.5 10V14L7.5 21.5M20.5 8.5L14.5 10V14L16.5 21.5M9.5 10H14.5M9.5 14H14.5"),
        "co_op": ("Play together", "d 7 7 3|M2 20V17C2 14.5 4 13 7 13C10 13 12 14.5 12 17V20|f M17 10A3 3 0 1 0 17 4A3 3 0 0 0 17 10zM14 20H22V17C22 14.5 20 13 17 13C15.8 13 14.8 13.2 14 13.7z"),
        "cargo": ("Cargo", CRATE),
        "map": ("Star map", "M3 5L9 3V19L3 21zM9 3L15 5V21L9 19zM15 5L21 3V19L15 21z"),
        "log": ("Quest log", "M5 2.5H19V21.5H5z|M9 7.5H15M9 12H15M9 16.5H12"),
        "ship": ("Ship", SHIP + "|M7 12H17"),
        "crew": ("Crew", "d 12 6.5 3|M7 20V16.5C7 14 9 12.5 12 12.5C15 12.5 17 14 17 16.5V20|M4.5 9.5A2.5 2.5 0 0 1 6 5M19.5 9.5A2.5 2.5 0 0 0 18 5M2 18V15.5C2 14 2.7 13 4 12.5M22 18V15.5C22 14 21.3 13 20 12.5"),
        "quit": ("Quit", "M17 5.5A9 9 0 1 1 7 5.5|M12 2V12"),
        "search": ("Search", "c 10 10 7|M15 15L21.5 21.5"),
        "filter": ("Filter", "M2.5 4H21.5L14.5 12.5V20L9.5 17.5V12.5z"),
        "sort": ("Sort", "M7 20V4M3 8L7 4L11 8|M13 6H21.5M13 12H19M13 18H16.5"),
        "back": ("Back", "M21 12H4M10.5 5.5L4 12L10.5 18.5"),
        "check": ("Yes", "M3.5 12.5L9.5 18.5L20.5 6"),
        "cross": ("No", "M5 5L19 19M19 5L5 19"),
        "plus": ("More", "M12 3V21M3 12H21"),
        "minus": ("Less", "M3 12H21"),
        "up": ("Up", "M4 16L12 8L20 16"),
        "down": ("Down", "M4 8L12 16L20 8"),
        "left": ("Left", "M16 4L8 12L16 20"),
        "right": ("Right", "M8 4L16 12L8 20"),
        "info": ("Information", "c 12 12 9|b 11 10.5 2 6.5|d 12 7.5 1.4"),
        "warning": ("Warning: a triangle", TRI + "|b 11 9.5 2 5|d 12 17 1.2"),
        "alert": ("Alert: a solid diamond", "f M12 1L23 12L12 23L1 12zM10.6 6L11.1 13.5H12.9L13.4 6zM12 15.2A1.4 1.4 0 1 0 12 18A1.4 1.4 0 0 0 12 15.2z"),
        "lock": ("Locked", "r 4.5 10.5 15 11|M8 10.5V7A4 4 0 0 1 16 7V10.5|b 11 14 2 4"),
        "unlock": ("Not locked", "r 4.5 10.5 15 11|M8 10.5V7A4 4 0 0 1 15.5 5.5|b 11 14 2 4"),
        "pin": ("Follow this", "f M8 2.5H16V4.5L14.5 5.5V11L18 14V16H6V14L9.5 11V5.5L8 4.5z|M12 16V22"),
        "delete": ("Delete", "M4 6H20M9 6V3H15V6M6 6L7 21H17L18 6|M10 10V17M14 10V17"),
        "time": ("Time", "c 12 12 9|M12 6.5V12L16 14.5"),
        "mass": ("Mass", "M7.5 8H16.5L20.5 21H3.5z|c 12 5.5 2.5"),
        "volume": ("Room it takes", "M3 7.5L12 3L21 7.5V16.5L12 21L3 16.5z|M12 12L21 7.5M12 12V21M12 12L3 7.5"),
        "price": ("Price", "M3 3H12L21.5 12.5L12.5 21.5L3 12z|d 7.5 7.5 1.7"),
        "distance": ("Distance", "M3 5V19M21 5V19|M4 12H20M7.5 8.5L4 12L7.5 15.5M16.5 8.5L20 12L16.5 15.5"),
        "speed": ("Speed", "M4 19A10 10 0 1 1 20 19|M12 14L17 7.5|d 12 14 2.2"),
        "damage": ("Damage", "f M13 2L14.5 8.5L21 5.5L17 11.5L22.5 15L15.5 15.5L16 22L11.5 17L6.5 21L8 14.5L1.5 13L7.5 10.5L5 4.5L11 8z"),
        "photo": ("Picture", "M2.5 6.5H7.5L9.5 3.5H14.5L16.5 6.5H21.5V20H2.5z|c 12 13 4"),
        "help": ("Help", "c 12 12 9|f " + text_path("?", 12, 16.6, 13.5)),
    },
}
MATERIAL = dict(material_carbon="C", material_copper="Cu", material_deuterium="D", material_field_crystal="Fx", material_gold="Au", material_ice="H2O", material_iron="Fe", material_platinum="Pt", material_quartz="Si",
                material_rare_earths="Re", material_sulfur="S", material_titanium="Ti", material_uranium="U")
SERVICES = dict(archive="goods/culture_goods", fuel="goods/fuel", contracts="goods/documents", medical="systems/medical", talks="actions/talk", repair="actions/repair", trade="actions/trade", shipyard="kinds/starship", mining_sales="kinds/material",
                refuge="systems/lifeboat")
GOOD_GROUPS = dict(medicine="medicine", ship_parts="ship_parts", luxury="luxury", food="food", culture="culture_goods", fuel="fuel", arms="arms", living="living", tools="tools_goods", documents="documents")

# ---------------------------------------------------------------- emblems, on a grid of 48, solid, so that they can be painted, cut or sewn
arc = lambda cx, cy, r0, r1, a0, a1: (lambda p: f"M{p(r1, a0)}A{r1} {r1} 0 {int(abs(a1 - a0) > 180)} 1 {p(r1, a1)}L{p(r0, a1)}A{r0} {r0} 0 {int(abs(a1 - a0) > 180)} 0 {p(r0, a0)}z")(
    lambda r, a: f"{n(cx + r * math.cos(math.radians(a)))} {n(cy + r * math.sin(math.radians(a)))}")
rect = lambda x, y, w, h: f"M{n(x)} {n(y)}h{n(w)}v{n(h)}h{n(-w)}z"


def hexagon_sides():
    out = ""
    for i in range(6):
        if i == 3:
            continue                                              # the foot stays open
        a0, a1 = math.radians(60 * i - 30), math.radians(60 * i + 30)
        p = lambda r, a: f"{n(24 + r * math.sin(a))} {n(24 - r * math.cos(a))}"
        q = .035
        out += f"M{p(21.5, a0 + q)}L{p(21.5, a1 - q)}L{p(14.5, a1 - q * 1.5)}L{p(14.5, a0 + q * 1.5)}z"
    return out


def strands():
    """Two ribbons that run the same way, side by side."""
    out = ""
    for x0 in (14.5, 33.5):
        pts = [(x0 - 7.5 * math.sin(2 * math.pi * i / 40), 2 + 44 * i / 40) for i in range(41)]
        w = lambda i: 3.1 + 2.6 * (math.cos(2 * math.pi * i / 40) * .5 + .5)
        side = lambda s: [(x + s * w(i), y) for i, (x, y) in enumerate(pts)]
        out += "M" + "L".join(f"{n(x)} {n(y)}" for x, y in side(-1) + side(1)[::-1]) + "z"
    return out


def mended():
    """Two half rings, slipped along the break."""
    turn = lambda x, y: f"{n(24 + (x * .8192 - y * .5736))} {n(24 + (x * .5736 + y * .8192))}"      # the break runs at a slant
    out = ""
    for s in (1, -1):
        p = lambda r, a: turn(s * (r * math.cos(a) + 2.6), s * -(r * math.sin(a) + 1.5))
        out += "M" + "L".join([p(20, math.pi * i / 24) for i in range(25)] + [p(11.5, math.pi * (24 - i) / 24) for i in range(25)]) + "z"
    return out


blade = lambda s: f"M{24 + s * 2} 2L{24 + s * 11} 15V33L{24 + s * 2} 46z"
EMBLEMS = {
    "human": ("An arc over a line: a sky over a horizon", arc(24, 31, 14.5, 21, 180, 360) + rect(2, 36, 44, 6.5)),
    "marowen": ("Three hulls moored on one horizon", "M2 40C10 26 38 26 46 40C36 34.5 12 34.5 2 40z" + "M8 27C15 15 33 15 40 27C32 22 16 22 8 27z" + "M15 14.5C19 6 29 6 33 14.5C28.5 11 19.5 11 15 14.5z"),
    "oshene": ("Two readings of one light", blade(-1) + blade(1)),
    "selvane": ("A seed of plates with every seam closed", "M22.6 1L9 16V30L22.6 20z" + "M25.4 1L39 16V26L25.4 16.2z" + "M9 33.6L39 29.6V33L27 47H21L9 36z" + "M25.4 19.6L36 27.2L25.4 28.6z" + "M22.6 23.6V29L14.6 30z"),
    "brannoc": ("An open hearth with one flame", "M3 13H11.5V37H36.5V13H45V45.5H3z" + "M24 2L29.5 10V31H18.5V10z"),
    "pellin": ("Two halves of different ships, made to fit", "M22.5 2.5L9 8L2.5 21V27L9 40L22.5 45.5z" + "M26 10.5A15.5 15.5 0 0 1 26 41.5V33.5A7.5 7.5 0 0 0 26 18.5z"),
    "ombrey": ("An eight-sided hall with a sealed account inside", regular(24, 24, 23, 8, 22.5) + regular(24, 24, 16.5, 8, 22.5) + rect(15.5, 15, 4, 18) + rect(22, 15, 4, 18) + rect(28.5, 15, 4, 18)),
    "hallin": ("A hexagon that is never closed", hexagon_sides()),
    "stelk": ("A gate inside a gate inside a gate", rect(2, 2, 44, 44) + rect(8, 8, 32, 32) + rect(12.5, 12.5, 23, 23) + rect(17.5, 17.5, 13, 13) + rect(21, 21, 6, 6)),
    "amarit": ("A ring, broken and mended", mended()),
    "lorune": ("Two strands read together", strands()),
    "kesh": ("A closed order, and the line nobody has read", "M3 3H11.5V36.5H36.5V3H45V45H3z" + rect(16.5, 16, 15, 7)),
    "joined": ("One ring, without a beginning", ring(24, 24, 22) + ring(25.6, 21.4, 15.8)),
    "likewise": ("Nearly equal", "M3 19.5C9 6.5 18 9 24 13.5C30 18 37 19 42 8.5L45.5 13C39 26.5 30.5 24.5 24 20C18 15.5 11.5 14.5 6.5 24z" + "M3 37.5C9 24.5 18 27 24 31.5C30 36 37 37 42 26.5L45.5 31C39 44.5 30.5 42.5 24 38C18 33.5 11.5 32.5 6.5 42z"),
    "tender": ("A plate with one bolt replaced", "M10 2H38L46 10V38L38 46H10L2 38V10z" + ring(13, 12.5, 4.3) + ring(35, 12.5, 4.3) + ring(13, 35.5, 4.3) + regular(35, 35.5, 6.6, 6, 0) + ring(35, 35.5, 2.6) + "M46 24V27H27V46H24V24z"),
}

# ---------------------------------------------------------------- buttons, our own drawing: a light plate with the sign cut out of it
PLATE = lambda w, h=22, r=3, y=1: f"M{1 + r} {y}H{n(1 + w - r)}a{r} {r} 0 0 1 {r} {r}V{y + h - r}a{r} {r} 0 0 1 {-r} {r}H{1 + r}a{r} {r} 0 0 1 {-r} {-r}V{y + r}a{r} {r} 0 0 1 {r} {-r}z"


def pad():
    """id: (name, width, path). Everything is one solid path, so it can be tinted."""
    P = {}
    for c in "ABXY":
        P[c.lower()] = (c, 24, ring(12, 12, 11) + text_path(c, 12, 17.2, 15))
    for c, w in (("LB", 32), ("RB", 32)):
        cut = f"M1 23V9A8 8 0 0 1 9 1H{w - 4}a3 3 0 0 1 3 3V23z" if c[0] == "L" else f"M{w - 1} 23V9A8 8 0 0 0 {w - 9} 1H4a3 3 0 0 0 -3 3V23z"
        P[c.lower()] = (c, w, cut + text_path(c, w / 2, 17.3, 14.5))
    for c, w in (("LT", 32), ("RT", 32)):
        P[c.lower()] = (c, w, (f"M5 23C2 15 5 1 15 1H{w - 4}a3 3 0 0 1 3 3V23z" if c[0] == "L" else f"M{w - 5} 23C{w - 2} 15 {w - 5} 1 {w - 15} 1H4a3 3 0 0 0 -3 3V23z") + text_path(c, w / 2 + (1 if c[0] == "L" else -1), 17.3, 14.5))
    P["view"] = ("View", 24, ring(12, 12, 11) + "M6 7H14V13H6zM8 9V11H12V9z" + "M15.5 10.5H18V17H10V14.5H12V15H16V12.5H15.5z")
    P["menu"] = ("Menu", 24, ring(12, 12, 11) + rect(6.5, 7.4, 11, 2) + rect(6.5, 11, 11, 2) + rect(6.5, 14.6, 11, 2))
    tri = {"up": "M12 3L15.6 7.6H8.4z", "down": "M12 21L15.6 16.4H8.4z", "left": "M3 12L7.6 8.4V15.6z", "right": "M21 12L16.4 8.4V15.6z"}
    cross = "M8.5 1H15.5V8.5H23V15.5H15.5V23H8.5V15.5H1V8.5H8.5z"
    P["dpad"] = ("Direction pad", 24, cross)
    hollow = "M8.5 1H15.5V8.5H23V15.5H15.5V23H8.5V15.5H1V8.5H8.5zM10.5 3V10.5H3V13.5H10.5V21H13.5V13.5H21V10.5H13.5V3z"
    arm = {"up": rect(10.5, 3, 3, 9), "down": rect(10.5, 12, 3, 9), "left": rect(3, 10.5, 9, 3), "right": rect(12, 10.5, 9, 3)}
    big = {"up": "M9 2H15V10L12 13L9 10z", "down": "M9 22H15V14L12 11L9 14z", "left": "M2 9V15H10L13 12L10 9z", "right": "M22 9V15H14L11 12L14 9z"}
    thin = "M8 1H16V8H23V16H16V23H8V16H1V8H8zM9.6 2.6V9.6H2.6V14.4H9.6V21.4H14.4V14.4H21.4V9.6H14.4V2.6z"
    fill = {"up": rect(9.6, 2.6, 4.8, 7), "down": rect(9.6, 14.4, 4.8, 7), "left": rect(2.6, 9.6, 7, 4.8), "right": rect(14.4, 9.6, 7, 4.8)}
    for d in tri:
        P["dpad_" + d] = (f"Direction pad, {d}", 24, thin + fill[d])
    P["dpad_updown"] = ("Direction pad, up and down", 24, thin + fill["up"] + fill["down"])
    P["dpad_leftright"] = ("Direction pad, left and right", 24, thin + fill["left"] + fill["right"])
    for s, word in (("l", "Left"), ("r", "Right")):
        L = text_path(s.upper(), 12, 15.9, 11)
        P[s + "s"] = (f"{word} stick", 24, ring(12, 12, 8.2) + L)
        P[s + "s_move"] = (f"{word} stick, any way", 24, ring(12, 12, 6.6) + text_path(s.upper(), 12, 15.2, 9) + "M12 .6L14.6 4H9.4zM12 23.4L14.6 20H9.4zM.6 12L4 9.4V14.6zM23.4 12L20 9.4V14.6z")
        P[s + "s_updown"] = (f"{word} stick, up and down", 24, ring(12, 12, 6.6) + text_path(s.upper(), 12, 15.2, 9) + "M12 .6L14.6 4H9.4zM12 23.4L14.6 20H9.4z")
        P[s + "s_leftright"] = (f"{word} stick, left and right", 24, ring(12, 12, 6.6) + text_path(s.upper(), 12, 15.2, 9) + "M.6 12L4 9.4V14.6zM23.4 12L20 9.4V14.6z")
        P[s + "s_click"] = (f"Press the {word.lower()} stick", 24, ring(12, 14.5, 8) + text_path(s.upper(), 12, 18.3, 10.5) + "M12 5.6L8 .8H16z")
    for where, (x, y) in dict(south=(12, 18.6), east=(18.6, 12), west=(5.4, 12), north=(12, 5.4)).items():
        out = ""
        for q in ((12, 18.6), (18.6, 12), (5.4, 12), (12, 5.4)):
            out += ring(*q, 4.6) + ("" if q == (x, y) else ring(*q, 2.9))
        P["pos_" + where] = (f"The {dict(south='lowest', east='right', west='left', north='highest')[where]} of the four buttons, for a controller with other letters", 24, out)
    return P


def keys():
    K = {}
    W = BOLD.getGlyphSet()
    cmap = BOLD.getBestCmap()
    wide = lambda t, s: sum(W[cmap[ord(c)]].width for c in t) * s / 1000
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        K["key_" + c.lower()] = (c, 24, PLATE(22) + text_path(c, 12, 17, 14.5))
    names = dict(esc="Esc", tab="Tab", shift="Shift", ctrl="Ctrl", alt="Alt", space="Space", enter="Enter", back="Back", del_="Del", home="Home", end="End", pgup="PgUp", pgdn="PgDn", comma=",", period=".", minus="-", equals="=", slash="/")
    names |= {f"f{i}": f"F{i}" for i in range(1, 13)}
    for k, t in names.items():
        w = max(22, math.ceil(wide(t, 12.5) + 9))
        K["key_" + k.strip("_")] = (t, w + 2, PLATE(w) + text_path(t, 1 + w / 2, 16.4, 12.5 if len(t) > 1 else 14.5))
    tri = {"up": "M12 6L18 15.5H6z", "down": "M12 18L18 8.5H6z", "left": "M6 12L15.5 6V18z", "right": "M18 12L8.5 6V18z"}
    for d, t in tri.items():
        K["key_" + d] = (d.capitalize() + " arrow", 24, PLATE(22) + t)
    w = math.ceil(wide("WASD", 12.5) + 9)
    K["key_wasd"] = ("W, A, S and D", w + 2, PLATE(w) + text_path("WASD", 1 + w / 2, 16.4, 12.5))
    K["key_leftright"] = ("Left and right arrows", 38, PLATE(36) + "M6 12L14.5 6.5V17.5zM32 12L23.5 6.5V17.5z")
    K["key_updown"] = ("Up and down arrows", 38, PLATE(36) + "M11.5 7L17 15.5H6zM26.5 17L32 8.5H21z")
    body = "M12 1A8 8 0 0 1 20 9V15A8 8 0 0 1 4 15V9A8 8 0 0 1 12 1z"
    inner = "M12 2.8A6.2 6.2 0 0 0 5.8 9V15A6.2 6.2 0 0 0 18.2 15V9A6.2 6.2 0 0 0 12 2.8z"
    for k, name, x in (("left", "Left mouse button", "M11 4.6V10H7.4V9A4.6 4.6 0 0 1 11 4.6z"), ("right", "Right mouse button", "M13 4.6V10H16.6V9A4.6 4.6 0 0 0 13 4.6z"), ("middle", "Press the wheel", rect(10.6, 5, 2.8, 6)),
                       ("wheel", "Mouse wheel", "M12 4.4L14.6 7.6H9.4zM12 13L14.6 9.8H9.4z"), ("move", "Move the mouse", "")):
        K["mouse_" + k] = (name, 24, body + inner + x + ("" if k != "move" else "M12 7L14 9.5H10zM12 17L14 14.5H10zM7.3 12L9.5 10V14zM16.7 12L14.5 10V14z"))
    return K


def svg(body, w=24, h=24, title=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><title>{title}</title>{body}</svg>\n'


def everything():
    """id -> dict(group, name, body, w, h). screens.py takes the drawings from here."""
    out = {}
    for group, rows in ICONS.items():
        for k, (name, text) in rows.items():
            out[f"{group}/{k}"] = dict(group=group, name=name, body=draw(text), w=24, h=24)
    rock = "M6 3.2H18L21.6 8.5V15.5L18 20.8H6L2.4 15.5V8.5z"
    for k, t in MATERIAL.items():
        out[f"materials/{k}"] = dict(group="materials", name=CATALOG[k]["name"], body=draw(f"{rock}|f " + text_path(t, 12, 15.9 if len(t) < 3 else 14.9, {1: 12, 2: 10.5, 3: 7.6}[len(t)])), w=24, h=24)
    for k, (about, d) in EMBLEMS.items():
        out[f"emblems/{k}"] = dict(group="emblems", name=CATALOG[k]["name"], about=about, body=f'<path fill="currentColor" fill-rule="evenodd" d="{d}"/>', w=48, h=48, color=CATALOG[k]["values"]["signature_color"])
    for group, rows in (("controller", pad()), ("keyboard", keys())):
        for k, (name, w, d) in rows.items():
            out[f"{group}/{k}"] = dict(group=group, name=name, body=f'<path fill="currentColor" fill-rule="evenodd" d="{d}"/>', w=w, h=24)
    return out


def main():
    every = everything()
    index = {}
    for k, e in every.items():
        file = os.path.join(OUT, k + ".svg")
        os.makedirs(os.path.dirname(file), exist_ok=True)
        open(file, "w", encoding="utf-8", newline="\n").write(svg(e["body"], e["w"], e["h"], e["name"]))
        index[k] = {x: e[x] for x in ("name", "about", "color", "w", "h") if x in e}
    have = {v["kind"] for v in CATALOG.values()}
    missing = have - set(ICONS["kinds"])
    if missing:
        sys.exit(f"PROBLEM no icon for the kinds {missing}")
    use = dict(kind={k: f"kinds/{k}" for k in sorted(have)}, culture={k: f"emblems/{k}" for k in EMBLEMS}, good_group={k: "goods/" + v for k, v in GOOD_GROUPS.items()}, material={k: "materials/" + k for k in MATERIAL},
               hazard={k: "dangers/" + k for k in ("no_air", "no_ground", "thin_air", "deep_cold", "beyond_a_suit", "heavy_gravity", "heat", "lava", "weak_gravity")},
               danger={k: "dangers/" + k for k in ("fragile", "cold_chain", "explosive", "toxic", "alive", "radioactive")}, service=SERVICES,
               world_kind={k: "map/world_" + k for k in ("rock", "desert", "living", "ocean", "ice", "icegiant", "gas", "lava")},
               place_type={k: "map/" + k for k in ("natural_wonder", "fossil", "wreck", "signal", "ruin", "hideout", "outpost", "vault", "machine", "living_thing", "settlement", "monument")},
               stance=dict(ally="status/friendly", trade="status/friendly", rival="status/wary", conflict="status/hostile"))
    # every value that the catalog uses must lead to an icon
    V = [v["values"] for v in CATALOG.values() if v["kind"] in ("good", "world", "point_of_interest", "station")]
    for field, table in (("group", "good_group"), ("world_kind", "world_kind"), ("type", "place_type"), ("danger", "danger")):
        for v in V:
            if v.get(field) and v[field] != "none" and v[field] not in use[table]:
                print("NOTE no icon for", field, v[field])
    for table in use.values():
        for k in table.values():
            assert k in index, k
    json.dump(dict(about="Built by ui/build/icons.py. `use` says which icon belongs to a value in catalog/catalog.json.", use=use, icons=index), open(os.path.join(OUT, "icons.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    from collections import Counter
    print("ICONS", len(index), dict(Counter(e["group"] for e in every.values())))
    if "--svg" not in sys.argv:
        pictures(every)


def pictures(every):
    """White on clear, at the sizes that engines ask for. Emblems also large, for hulls and banners."""
    import io

    from PIL import Image
    from browser import browser
    with browser() as b:
        for size in (48, 96, 512):
            some = {k: e for k, e in every.items() if size < 512 or e["group"] == "emblems"}
            x = y = 0
            spots, html, row = {}, "", size + 8
            for k, e in some.items():
                w = math.ceil(e["w"] / e["h"] * size)
                if x + w > 4000:
                    x, y = 0, y + row
                spots[k] = (x, y, w)
                html += f'<svg style="position:absolute;left:{x}px;top:{y}px" viewBox="0 0 {e["w"]} {e["h"]}" width="{w}" height="{size}">{e["body"]}</svg>'
                x += w + 8
            page = b.new_page(viewport=dict(width=4096, height=y + row))
            page.set_content(f'<body style="margin:0;color:#fff;background:transparent">{html}')
            sheet = Image.open(io.BytesIO(page.screenshot(omit_background=True, timeout=300000)))
            page.close()
            for k, (x, y, w) in spots.items():
                file = os.path.join(OUT, "png", str(size), k + ".png")
                os.makedirs(os.path.dirname(file), exist_ok=True)
                sheet.crop((x, y, x + w, y + size)).save(file)
    print("PICTURES 48 and 96 px, emblems also 512 px")


if __name__ == "__main__":
    main()
