"""The briefing room of the Common Resolve: where a mission is planned, and where everybody in it hears the same truth.

    python tools/run_blender.py common-resolve/build_briefing.py      writes common_resolve_briefing.glb
    python common-resolve/build_briefing.py <file.jpg>                draws its screens and service plates (ordinary Python; the build does it by itself)

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor in the middle of the room; Ship_Origin says where the ship's own origin lies.
Door_12 of common_resolve_hallways.glb closes the opening in the -X wall. Hologram_Off lowers the star map into the table; without power a game hides
the node Hologram. Seat_nn_Turn swivels a chair of the table. Interact_01 is the presenter's console, Interact_02 the map.
"""
import ast
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
STARS = json.load(open(os.path.join(HERE, "..", "star-map.json"), encoding="utf8"))["systems"]
HOME, CALL, FRONT = ([s["xyz"] for s in STARS if s["folder"] == f][0] for f in ("common-resolve", "lamp-unbroken", "foregone-conclusion"))
SHEET = (4096, 2048)
MAIN, GRID, PLATES, TITLE = (0, 0, 2048, 860), (0, 1000, 1024, 1024), (1024, 1000, 1024, 912), (1024, 1920, 1024, 104)
PICS = [(2048, 0, 1024, 640), (3072, 0, 1024, 640), (2048, 640, 1024, 640), (3072, 640, 1024, 640), (2048, 1280, 1024, 540), (3072, 1280, 1024, 540)]


# ================================================================ pictures: one evacuation, as the whole room sees it
def draw(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import console_pictures as cp
    cp.np_ = np
    sheet = Image.new("RGB", SHEET, cp.BACK)
    RED, GREEN = (232, 62, 44), (96, 214, 150)

    class Pen(cp.Sheet):
        def __init__(self, box, seed, back=cp.BACK):
            self.box, (w, h) = box, box[2:]
            self.w, self.s, self.rng = w / h, 2 * h, np.random.default_rng(seed)
            self.im = Image.new("RGB", (2 * w, 2 * h), back)
            self.d = ImageDraw.Draw(self.im)

        def text(self, x, y, s, h, c=cp.ICE, anchor="lm"):
            self.d.text((x * self.s, y * self.s), s, font=ImageFont.truetype("bahnschrift.ttf", round(h * self.s)), fill=c, anchor=anchor)

        def head(self, title, h=.075):
            self.text(.05, .085, title, h)
            self.words(.08 + .62 * h * len(title), .060, .45, h=.030)
            self.line([(.04, .15), (self.w - .04, .15)], cp.MID, .004)

        def dashes(self, pts, c, w, on=3, off=2):
            for k in range(0, len(pts) - 1, on + off):
                self.line(pts[k:k + on + 1], c, w)

        def put(self, glow=.3):
            if glow:
                soft = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(3)).resize(self.im.size, Image.BICUBIC)
                self.im = Image.fromarray(np.clip(np.asarray(self.im, float) + glow * np.clip(np.asarray(soft, float) - cp.BACK, 0, None), 0, 255).astype(np.uint8))
            sheet.paste(self.im.resize(self.box[2:], Image.LANCZOS), self.box[:2])

    # the wall: where they are going, what comes from the other side, and the four things to do
    p = Pen(MAIN, 11)
    p.text(.05, .075, "Evacuation", .080)
    p.words(.50, .045, .80, rows=2, h=.022)
    p.text(p.w - .40, .075, "Departure", .040, cp.MID, "rm")
    p.number(p.w - .36, .050, .060, cp.GOLD)
    p.line([(.04, .145), (p.w - .04, .145)], cp.MID, .004)
    cx, cy, k = .92, .60, .0125
    at = lambda q: (cx + (q[0] + 26) * k, cy - (q[1] - 4) * k)     # noqa: E731
    p.rect(.04, .175, 1.52, .785, (4, 9, 20), cp.DEEP)
    for x in np.arange(.12, 1.56, .12):
        p.line([(x, .177), (x, .957)], (10, 24, 52), .0015)
    for y in np.arange(.24, .96, .12):
        p.line([(.042, y), (1.558, y)], (10, 24, 52), .0015)
    hx, hy = at(HOME)
    for r in (.14, .28, .42, .56):
        a = [(hx + r * math.cos(t), hy + r * math.sin(t)) for t in np.linspace(0, math.tau, 240)]
        for u, v in zip(a, a[1:]):
            if .045 < u[0] < 1.555 and .18 < u[1] < .955 and .045 < v[0] < 1.555 and .18 < v[1] < .955:
                p.line([u, v], cp.DEEP, .002)
    sx, sy = at(CALL)
    for j, o in enumerate((0, .035, .070)):      # the front that moves towards the people who called
        a = [(.10 + o + .16 * math.sin(t) * 1.1, .22 + o * .4 + (.60 - o) * (t / 1.5)) for t in np.linspace(.0, 1.5, 24)]
        p.line(a, (232, 62, 44) if j == 2 else (110, 32, 30), .006 if j == 2 else .003)
    for t in (.35, .62, .88):
        x, y = .17 + .17 * math.sin(1.5 * t), .235 + .57 * t
        p.poly([(x + .060, y + .010), (x + .012, y - .022), (x + .012, y + .036)], RED)
    for s in STARS:
        x, y = at(s["xyz"])
        if .07 < x < 1.42 and .20 < y < .93 and s["xyz"] not in (HOME, CALL):
            p.dot(x, y, .008, cp.ICE)
            p.words(x + .020, y - .006, .11, h=.014)
    way = [(hx + (sx - hx) * t, hy + (sy - hy) * t - .16 * math.sin(math.pi * t)) for t in np.linspace(.06, .84, 61)]
    p.dashes(way, cp.GOLD, .008)
    x, y = way[-1]
    p.poly([(x - .036, y + .016), (x + .004, y - .026), (x + .014, y + .024)], cp.GOLD)
    for x, y, c, r in ((hx, hy, cp.SKY, .030), (sx, sy, cp.GOLD, .042)):
        p.arc(x, y, r, c=c, w=.006)
        p.dot(x, y, .012, c)
    p.words(hx + .045, hy + .022, .22, rows=2, c=cp.ICE, h=.020)
    p.words(sx - .05, sy + .062, .24, rows=2, c=cp.GOLD, h=.020)
    p.ship(way[15][0], way[15][1] - .055, .026, edge=cp.ICE)
    for k_, (n, c) in enumerate((("Approach", cp.SKY), ("Shield the boats", cp.SKY), ("Take aboard", cp.GOLD), ("Withdraw", cp.SKY))):
        y = .175 + k_ * .152
        p.rect(1.60, y, p.w - 1.64, .136, cp.PANEL, c if c == cp.GOLD else cp.MID)
        p.text(1.645, y + .070, str(k_ + 1), .075, c, "mm")
        p.text(1.695, y + .048, n, .044)
        p.words(1.697, y + .088, .40, h=.022)
        p.number(2.20, y + .040, .034, cp.GOLD if c == cp.GOLD else cp.ICE)
    p.text(1.62, .822, "People to bring home", .034)
    p.number(2.20, .800, .034, cp.GOLD)
    for k_ in range(40):
        p.dot(1.630 + k_ % 20 * .0365, .875 + k_ // 20 * .050, .012, cp.GOLD if k_ < 29 else cp.DEEP)
    p.put()

    p = Pen(PICS[0], 12)                         # boats: who flies, how many each carries
    p.head("Boats")
    for k in range(6):
        x, y = .05 + k % 2 * .77, .20 + k // 2 * .255
        c = cp.GOLD if k == 3 else cp.MID
        p.rect(x, y, .73, .225, cp.PANEL, c)
        p.poly([(x + .05, y + .125), (x + .10, y + .070), (x + .17, y + .070), (x + .21, y + .125), (x + .18, y + .150), (x + .08, y + .150)], cp.DEEP, cp.ICE if k != 3 else cp.GOLD, .005)
        p.words(x + .26, y + .035, .40, c=cp.ICE, h=.034)
        for j in range(8):
            p.dot(x + .275 + j * .052, y + .135, .016, cp.SKY if j < 7 - k % 3 else cp.DEEP)
        p.words(x + .26, y + .178, .30, h=.022)
    p.put()
    p = Pen(PICS[1], 13)                         # the wounded: beds that are ready
    p.head("Wounded")
    for k in range(10):
        x, y = .05 + k % 5 * .30, .20 + k // 5 * .30
        c = GREEN if k < 7 else cp.GOLD
        p.rect(x, y, .28, .27, cp.PANEL, cp.MID)
        p.dot(x + .07, y + .085, .026, c)
        p.rect(x + .105, y + .062, .135, .048, c, r=.02)
        p.line([(x + .04, y + .135), (x + .25, y + .135)], c, .007)
        p.words(x + .04, y + .175, .19, rows=2, h=.022)
    p.line([(.05 + .0125 * j, .895 - .05 * math.exp(-((j % 24 - 12) / 1.6) ** 2) + .02 * math.exp(-((j % 24 - 15) / 1.2) ** 2)) for j in range(121)], GREEN, .006)
    p.put()
    p = Pen(PICS[2], 14)                         # shields: what covers whom
    p.head("Shields")
    for r, a0, a1, c in ((.36, 200, 340, cp.SKY), (.36, 20, 160, cp.SKY), (.36, 165, 195, cp.GOLD), (.36, -15, 15, cp.GOLD), (.30, 0, 360, cp.DEEP), (.24, 0, 360, cp.DEEP)):
        p.arc(.52, .57, r, a0, a1, c, .018 if r > .3 else .004)
    p.ship(.52, .57, .17, edge=cp.ICE)
    for k in range(4):
        y = .20 + k * .19
        p.rect(1.00, y, .56, .165, cp.PANEL, cp.GOLD if k == 2 else cp.MID)
        p.words(1.03, y + .030, .30, c=cp.ICE, h=.028)
        p.rect(1.03, y + .105, .50, .026, cp.DEEP, r=.012)
        p.rect(1.03, y + .105, .50 * (.95, .82, .55, .90)[k], .026, cp.GOLD if k == 2 else cp.SKY, r=.012)
    p.put()
    p = Pen(PICS[3], 15)                         # a slate with a report
    p.head("Report")
    p.words(.06, .21, .88, rows=11, c=cp.ICE, h=.030, gap=.062)
    p.rect(1.02, .21, .54, .38, cp.PANEL, cp.MID)
    for k in range(7):
        h = .05 + .24 * abs(math.sin(k * 1.9 + .6))
        p.rect(1.06 + k * .068, .56 - h, .046, h, cp.SKY if k != 4 else cp.GOLD, r=.006)
    p.words(1.02, .65, .52, rows=4, h=.026, gap=.055)
    p.put()
    p = Pen(PICS[4], 16)                         # the presenter: which picture goes to the wall
    p.head("Display")
    for k in range(6):
        x, y = .05 + k % 3 * .615, .21 + k // 3 * .37
        p.rect(x, y, .585, .34, cp.PANEL, cp.GOLD if k == 0 else cp.MID, t=.006 if k == 0 else .003)
        if k % 3 == 0:
            p.arc(x + .29, y + .15, .09, c=cp.SKY, w=.006), p.line([(x + .12, y + .22), (x + .46, y + .09)], cp.GOLD, .006)
        elif k % 3 == 1:
            [p.rect(x + .08 + j * .075, y + .24 - .03 * (j * 5 % 7), .05, .03 * (j * 5 % 7) + .01, cp.SKY, r=.005) for j in range(6)]
        else:
            p.words(x + .07, y + .06, .44, rows=4, c=cp.ICE, h=.026, gap=.048)
        p.words(x + .07, y + .285, .30, h=.022)
    p.put()
    p = Pen(PICS[5], 17)                         # and the light, the sound and the door of the room
    for k in range(24):
        x, y = .04 + k % 8 * .228, .06 + k // 8 * .30
        c = cp.GOLD if k in (5, 18) else cp.SKY if k % 5 == 0 else None
        p.rect(x, y, .208, .27, tuple(round(v * .45) for v in c) if c else cp.PANEL, c or cp.MID, t=.006)
        p.words(x + .02, y + .05, .16, c=cp.ICE, h=.034)
        p.rect(x + .02, y + .19, .165 * (.3 + .6 * ((k * 7) % 10) / 10), .028, c or cp.SKY, r=.01)
    p.put()
    p = Pen(GRID, 18, (3, 8, 20))                # the floor of the map, under the table's glass
    for r in (.12, .24, .36, .47):
        p.arc(.5, .5, r, c=cp.SKY if r > .4 else cp.MID, w=.005)
    for a in range(0, 360, 15):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.line([(.5 + .12 * c, .5 + .12 * s), (.5 + .47 * c, .5 + .47 * s)], cp.MID, .0025)
        p.line([(.5 + .45 * c, .5 + .45 * s), (.5 + .47 * c, .5 + .47 * s)], cp.ICE, .005)
    p.put(.2)

    def brass(box, seed, base):
        q = Pen(box, seed)
        w, h = q.im.size
        g = np.random.default_rng(seed).normal(size=(h, w // 48 + 2)).astype(np.float32)
        g = np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC))[..., None]
        q.im = Image.fromarray(np.clip(np.array(base) * (1 + .05 * g), 0, 255).astype(np.uint8))
        q.d = ImageDraw.Draw(q.im)
        return q
    ink = (34, 24, 15)
    for k in range(24):                          # one plate for each mission that brought everybody back
        x, y = PLATES[0] + k % 4 * 256, PLATES[1] + k // 4 * 152
        p = brass((x, y, 256, 152), 100 + k, (158 + k * 7 % 12, 118 + k * 5 % 9, 78))
        p.line([(.05, .05), (p.w - .05, .05), (p.w - .05, .95), (.05, .95), (.05, .05)], ink, .014)
        x, y, kind = .40, .46, (k * 5 + k // 4) % 6
        if kind == 0:                            # a world and its moon
            p.arc(x, y, .22, c=ink, w=.035), p.dot(x + .24, y - .22, .05, ink)
        elif kind == 1:                          # a ship between two stars
            p.ship(x, y, .24, None, ink, .025), p.dot(x - .25, y - .2, .025, ink), p.dot(x + .25, y + .2, .025, ink)
        elif kind == 2:                          # the emblem
            p.arc(x, y + .10, .22, 180, 360, ink, .045), p.line([(x - .30, y + .17), (x + .30, y + .17)], ink, .045)
        elif kind == 3:                          # hands that help: two lines that meet
            p.line([(x - .26, y + .2), (x, y - .05), (x + .26, y + .2)], ink, .045), p.dot(x, y - .18, .06, ink)
        elif kind == 4:                          # a ring world or station
            p.arc(x, y, .24, c=ink, w=.03), p.arc(x, y, .09, c=ink, w=.03), p.line([(x - .24, y), (x - .09, y)], ink, .03), p.line([(x + .09, y), (x + .24, y)], ink, .03)
        else:                                    # three hills under a sun
            p.line([(x - .30, y + .2), (x - .12, y - .02), (x, y + .12), (x + .12, y - .06), (x + .30, y + .2)], ink, .035), p.dot(x - .02, y - .20, .055, ink)
        p.words(.80, .22, .72, rows=3, c=ink, h=.085, gap=.16)
        p.words(.14, .80, 1.2, c=ink, h=.055)
        p.put(0)
    p = brass(TITLE, 99, (158, 120, 80))
    p.text(p.w / 2, .52, "Missions from which everyone came home", .46, ink, "mm")
    p.put(0)
    sheet.save(path, quality=88, subsampling=0)


if __name__ == "__main__" and "bpy" not in sys.modules:
    try:
        import bpy  # noqa: F401
    except ImportError:
        draw(sys.argv[1])
        sys.exit()

import subprocess  # noqa: E402
import tempfile  # noqa: E402

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import duty_kit  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Shell, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, spot, sweep  # noqa: E402

OUT = os.environ.get("ROOMS_OUT", HERE)
SHIP_AT = Vector((5.7, -96.2, -1.0))             # the middle of this room in the ship
A, B, H = 4.10, 4.20, 2.80                       # half the room in x and y, and its height
DOOR = (-A, -.30)

kit.start()
root = kit.new_root("CommonResolveBriefing")
lamps = room_lamps.Lamps(root)
path = os.path.join(tempfile.gettempdir(), "common_resolve_briefing_pictures.jpg")
subprocess.run(["python", os.path.abspath(__file__), path], check=True)
SCREENS = kit.screen("Briefing", path, 1.3)
SERVICE = kit.add(kit.material("Display plates", (.5, .36, .22), .55, .42))
kit.picture(SERVICE, bpy.data.images.load(path, check_existing=True), "Base Color")
HOLO = [kit.add(kit.material("Hologram " + n, c, 0, .5, g)) for n, c, g in (("blue", (.05, .24, 1), 2.6), ("gold", (1, .46, .08), 2.4), ("white", (.75, .88, 1), 2.4), ("red", (1, .04, .02), 2.8))]


def framed(bm, at, w, h, k=None, **how):
    """A screen of the kit with a picture of this room: a number of PICS or a rectangle on the sheet."""
    if k is None:
        return kit.framed(bm, at, w, h, **how)
    old = kit.DISPLAY, kit.SHEET
    kit.DISPLAY, kit.SHEET = SCREENS, SHEET
    kit.framed(bm, at, w, h, PICS[k] if isinstance(k, int) else k, **how)
    kit.DISPLAY, kit.SHEET = old


def engraved(bm, at, w, h, rect, lift):
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(at(u * w, v * h, lift)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index = SERVICE
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (rect[0] + 2 + (rect[2] - 4) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 2 - (rect[3] - 4) * v) / SHEET[1]


def from_bridge(*names):
    """The bridge's own parts, so that every console of the ship is built and used the same way."""
    text = open(os.path.join(HERE, "build_bridge.py"), encoding="utf8").read()
    room = {**vars(kit), "framed": framed, "duty_kit": duty_kit}
    for node in ast.parse(text).body:
        name = getattr(node, "name", None) or (node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None)
        if name in names:
            exec(ast.get_source_segment(text, node), room)
    return room


bridge = from_bridge("NOSE", "TOP_RAIL", "SEATED_PROFILE", "DESK_MATS", "turned", "top_at", "knob", "rocker", "desk", "dress")
duty_kit.use(bridge)

# ================================================================ the room: dark at its ends, light along the two long walls
RIB = 2.05
S = Shell([(-A, -B), (A, -B), (A, B), (-A, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=DOOR, w=1.30, z0=0, z1=2.25)], convex=.20, runner=.75,
          look=lambda key, x, y: "TINT" if key == "LIT" and not (abs(y) > B - .5 and abs(x) < RIB - .15) else key, marks=[(0, -RIB + .15), (0, RIB - .15)], seams=1.15)
S.build("Room")
S.collide("Room")
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731
b = bmesh.new()
for x in (-RIB, RIB):                            # two frames of the hull carry the ceiling
    S.rib(b, x, -B, B, wide=.14, proud=.060)
finish(b, "Ribs")

# ================================================================ the table: it narrows towards the wall display, so that nobody sits in anybody's view
X0, X1, W0, W1, TOP, MAP = -1.85, 2.05, 1.20, .84, .745, Vector((.12, 0, 0))


def half(x):
    """Half the table's width at x."""
    t = (x - X0) / (X1 - X0)
    return W0 + (W1 - W0) * t + .07 * math.sin(math.pi * t)


side = [(x, half(x)) for x in np.linspace(X0 + .30, X1 - .30, 30)]
turn = lambda x, y, r, a0, a1: [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, 12)]     # noqa: E731
up = side + turn(X1 - .30, half(X1 - .30) - .30, .30, 88, 8)[1:] + [(X1 + .012, 0)]
low_ = [(x, -y) for x, y in reversed(up[:-1])]
end = turn(X0 + .30, -half(X0 + .30) + .30, .30, 272, 188)[1:] + [(X0 - .030, 0)]
EDGE_ = np.array(kit.even(up + low_ + end + [(x, -y) for x, y in reversed(end[:-1])], 220))[::-1]       # counterclockwise
t_ = np.roll(EDGE_, -1, 0) - np.roll(EDGE_, 1, 0)
OUTWARD = np.stack([t_[:, 1], -t_[:, 0]], 1) / np.linalg.norm(t_, axis=1)[:, None]
OUTWARD = (np.roll(OUTWARD, 1, 0) + 2 * OUTWARD + np.roll(OUTWARD, -1, 0)) / 4


def outline(g, k=1.0):
    """The table's outline grown by g, or drawn in to a share k of its width."""
    return [(float(x), float(y * k)) for x, y in EDGE_ + OUTWARD * g]


def skirt(bm, rows, m=Matrix(), outline=outline):
    """A body all the way round: rows of (grown by, height, material from here on)."""
    loft(bm, [[m @ Vector((x, y, z)) for x, y in outline(g)] for g, z, _ in rows], lambda i, k: getattr(kit, rows[i][2]), cap=False)


b = bmesh.new()
WELL = .50
ring = lambda r, n=96: [(MAP.x + r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, math.tau, n, endpoint=False)]     # noqa: E731
kit.field(b, lambda u, v, l: Vector((u, v, TOP + l)), outline(-.030), kit.EDGE, 0, [ring(WELL + .030)], .20)
skirt(b, [(-.030, TOP, "EDGE"), (-.012, TOP - .002, "EDGE"), (-.003, TOP - .008, "EDGE"), (0, TOP - .018, "BRONZE"), (.003, TOP - .021, "BRONZE"), (.003, TOP - .031, "BRONZE"), (0, TOP - .034, "EDGE"), (-.006, TOP - .060, "SHADE"), (-.030, TOP - .078, "SHADE"), (-.26, TOP - .112, "DARK"), (-.50, TOP - .125, "DARK")])
skirt(b, [(-.085, TOP + .0005, "BRONZE"), (-.085, TOP + .0022, "BRONZE"), (-.092, TOP + .0022, "BRONZE"), (-.092, TOP + .0005, "BRONZE")])
c = T3(MAP.x, 0, TOP)                            # the well of the star map: a bronze collar, a ring of projectors, and the map's floor under glass
revolve(b, [(WELL + .030, 0), (WELL + .026, .006), (WELL + .020, .009), (WELL + .004, .009), (WELL, .005), (WELL - .002, -.006), (WELL - .030, -.008), (WELL - .032, -.010), (WELL - .050, -.010), (WELL - .052, -.008)],
        [kit.BRONZE] * 5 + [kit.DARK, kit.DARK, kit.FIELD, kit.DARK], c, 128, closed=False)
for k in range(12):
    q = c @ Matrix.Rotation(math.tau * k / 12, 4, "Z") @ T3(WELL - .016, 0, -.0065)
    rounded(b, q, (.014, .070, .008), kit.SHADE, .002, 1)
for k in range(72):                              # bearings round the map, a longer one every thirty degrees
    long_ = k % 6 == 0
    rounded(b, c @ Matrix.Rotation(math.tau * k / 72, 4, "Z") @ T3(WELL + (.052 if long_ else .047), 0, .0010), (.030 if long_ else .018, .0030 if long_ else .0018, .0024), kit.BRONZE, .0006, 1)
for k in range(0, len(EDGE_), 8):                # what holds the rim of the table on, sunk into its bronze band
    (x, y), o = EDGE_[k], OUTWARD[k]
    kit.fastener(b, facing((float(x + o[0] * .0026), float(y + o[1] * .0026), TOP - .026), (*o, 0)), .0042)
lay = b.loops.layers.uv.verify()
f = b.faces.new([b.verts.new((x, y, TOP - .0085)) for x, y in ring(WELL - .051, 128)])
f.material_index = SCREENS
for l in f.loops:                                # bow away from the door, as the wall display shows it
    l[lay].uv = ((GRID[0] + 512 + (l.vert.co.x - MAP.x) * 1060) / SHEET[0], 1 - (GRID[1] + 512 - l.vert.co.y * 1060) / SHEET[1])

foot = lambda g: [(float(x), float(y)) for x, y in zip(.10 + (EDGE_[:, 0] - .10) * .60 + OUTWARD[:, 0] * g, EDGE_[:, 1] * .36 + OUTWARD[:, 1] * g)]     # noqa: E731  one long foot, with room for everybody's knees
skirt(b, [(.28, TOP - .121, "SHADE"), (.20, TOP - .130, "SHADE"), (.06, TOP - .165, "SHADE"), (.0, TOP - .205, "SHADE"), (-.02, TOP - .25, "PEARL"), (.01, .17, "BRONZE"), (.016, .165, "BRONZE"), (.016, .150, "BRONZE"), (.010, .145, "DARK"), (-.03, .135, "SIGNAL"), (-.03, .105, "DARK"), (-.02, .100, "DARK"), (.05, .030, "DARK"), (.055, .020, "DARK"), (.055, 0, "DARK")], outline=foot)


def on_foot(x, s, z):
    """A frame on the side of the foot: Z out of it, Y up."""
    line = sorted(q for q in foot(-.02 + .03 * (TOP - .25 - z) / (TOP - .42)) if q[1] > 0)
    at_ = lambda q: float(np.interp(q, *zip(*line)))     # noqa: E731
    return facing((x, s * (at_(x) + .002), z), (-(at_(x + .1) - at_(x - .1)) / .2, s, .09))


for s in (1, -1):                                # covers over what the table runs on, and air for it
    for x in (-.62, .10, .82):
        at = flat_at(on_foot(x, s, .345) @ T3(-.22, -.105))
        kit.vent(b, at, .44, .21, 6) if x == .10 else kit.plate(b, at, .44, .21, kit.BLUE)
for s in (1, -1):                                # feet hook under this bar when nothing else holds them
    line = [Vector((x, s * (half(x) - .36), .125)) for x in np.linspace(-1.20, 1.45, 12)]
    sweep(b, line, .016, kit.BRONZE, 18)
    for x in (-1.05, -.15, .75, 1.35):
        sweep(b, smooth([Vector((x, s * (half(x) - .36), .125)), Vector((x, s * (half(x) - .46), .085)), Vector((x, s * .40, .060))], 5), .011, kit.SHADE, 12)
    line = [Vector((x, s * (half(x) - .075), TOP - .125)) for x in np.linspace(X0 + .42, X1 - .42, 16)]       # and hands under the rim
    duty_kit.grab(b, [line[0] + Z * .050, line[0] + Z * .012, *line[1:-1], line[-1] + Z * .012, line[-1] + Z * .050], .012, kit.BRONZE)
convex("Collision_Table", [(x, y, z) for x, y in outline(0)[::11] for z in (0, TOP)])

# nine places: the captain or whoever leads at the wide end, four along each side, all turned a little towards the display
PLACES = [(X0 - .38, 0, 0.0)] + [(x, s * (half(x) + .36), -s * 74.0) for x in (-1.12, -.26, .60, 1.46) for s in (-1, 1)]
for k, (x, y, a) in enumerate(PLACES):
    d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
    out = Vector((1, 0, 0)) if k == 0 else Vector((0, -1 if y > 0 else 1, 0))
    at = Vector((x, y, TOP)) + out * (.38 + .230 if k == 0 else .36 + .220)
    m = facing(at, Z, (out * 2 + d).normalized())
    framed(b, flat_at(m @ T3(-.165, -.103, .0005)), .33, .206, (0, 2, 1, 1, 0, 2, 2, 0, 1)[k], r=.014, rim=.007, high=.005, bend=1, mat=kit.BRONZE)
    for s in (1, -1):
        kit.button(b, m @ T3(s * .195, -.060, .0005), .0085, kit.FIELD if s > 0 else kit.PALE)
    rounded(b, m @ T3(.195, .010, .0006), (.026, .085, .0045), kit.DARK, .0018, 2)          # a place to plug in a slate, and a microphone
    for j in range(3):
        rounded(b, m @ T3(.195, -.018 + j * .028, .0030), (.014, .007, .0016), kit.BRONZE, .0006, 1)
    revolve(b, [(.016, .0005), (.016, .004), (.012, .007), (.006, .008)], kit.SHADE, m @ T3(-.195, .030), 32, closed=False)
    stalk = [Vector(q) for q in smooth([m @ Vector(q) for q in ((-.195, .030, .006), (-.195, .030, .050), (-.190, .020, .095), (-.178, -.004, .125))], 6)]
    sweep(b, stalk, .0032, kit.DARK, 12)
    sweep(b, [stalk[-1], stalk[-1] + (stalk[-1] - stalk[-2]).normalized() * .030], .0062, kit.SHADE, 16)
finish(b, "Table")

b = bmesh.new()                                  # what people brought: slates, and drinks in lidded cups that stand in rings
rng = random.Random(5)
for x, y, a in ((-1.48, -.62, 12), (1.03, .62, 200), (1.60, -.28, 100)):
    m = T3(x, y, TOP + .0065) @ kit.RZ(a)
    rounded(b, m, (.235, .165, .010), kit.SHADE, .0045, 2)
    framed(b, flat_at(m @ T3(-.105, -.070, .0050)), .21, .140, 3, r=.008, rim=.004, high=.0022, bend=1, mat=kit.EDGE)
for x, y in ((-1.38, .48), (-.70, -.80), (1.02, -.72)):
    m = T3(x, y, TOP)
    revolve(b, [(.047, .0005), (.047, .004), (.044, .006), (.040, .006), (.0395, .0012)], kit.BRONZE, m, 40, closed=False)
    revolve(b, [(0, .002), (.034, .002), (.0365, .006), (.039, .050), (.040, .088), (.040, .091)], kit.BLUE, m, 40, closed=False)
    revolve(b, [(.040, .091), (.0415, .093), (.0415, .102), (.038, .107), (.014, .109), (.013, .113), (0, .113)], kit.DARK, m, 40, closed=False)
    sweep(b, smooth([m @ kit.RZ(rng.uniform(0, 360)) @ Vector(q) for q in ((.037, 0, .078), (.060, 0, .076), (.066, 0, .052), (.058, 0, .030), (.036, 0, .026))], 5), .0048, kit.BLUE, 12)
for x, y, a in ((-1.33, -.63, 20), (1.13, .47, 196)):       # a pen beside a slate
    q = T3(x, y, TOP + .0052) @ kit.RZ(a)
    revolve(b, [(0, -.070), (.0016, -.069), (.0042, -.058), (.0045, .050), (.0038, .066), (0, .067)], [kit.BRONZE, kit.BRONZE, kit.EDGE, kit.BRONZE, kit.BRONZE], q @ Matrix.Rotation(math.pi / 2, 4, "X"), 20, closed=False)
q = T3(.30, .80, TOP) @ kit.RZ(172)              # somebody still writes on paper: an open notebook, and the glasses they took off
rounded(b, q @ T3(0, 0, .0022), (.262, .182, .0034), kit.UMBER, .0012, 2)
for s in (1, -1):
    page = [[q @ Vector((s * (.003 + .124 * u), v, .0042 + .0085 * math.sin(math.pi * min(1, u * 1.25)) ** .8 * (1 - .35 * u))) for v in np.linspace(-.086, .086, 5)] for u in np.linspace(0, 1, 14)]
    kit.cloth(b, page, .0022, kit.PEARL, .2)
    for k in range(9):
        v, w = .066 - k * .0155, rng.uniform(.055, .100)
        high = lambda u: .0042 + .0085 * math.sin(math.pi * min(1, u * 1.25)) ** .8 * (1 - .35 * u) + .0019     # noqa: E731
        u0 = .10 if s > 0 else .95 - w / .124
        sweep(b, [q @ Vector((s * (.003 + .124 * u), v + .0012 * math.sin(u * 90 + k), high(u))) for u in np.linspace(u0, u0 + w / .124, 24)], .0007, kit.BLUE, 5)
q = T3(.055, .86, TOP + .019) @ kit.RZ(-24)
for s in (1, -1):
    sweep(b, [q @ Vector((s * (.035 + .024 * math.cos(a)), 0, .019 * math.sin(a))) for a in np.linspace(0, math.tau, 33)], .0016, kit.BRONZE, 10, cap=False)
    sweep(b, smooth([q @ Vector(v) for v in ((s * .059, 0, .006), (s * .064, .004, .006), (s * .060, .012, .003), (s * -.030, .016, -.008), (s * -.048, .017, -.016))], 5), .0015, kit.DARK, 10)
sweep(b, smooth([q @ Vector(v) for v in ((-.012, 0, .003), (0, -.002, .008), (.012, 0, .003))], 5), .0015, kit.BRONZE, 10)
for k, (x, y) in enumerate(((-.62, .42), (-.55, .50), (-.48, .41))):           # counters that stood for three ships while somebody explained
    q = T3(x, y, TOP) @ kit.RZ(25 + 9 * k)
    revolve(b, [(.017, .0005), (.017, .006), (.014, .008), (.005, .009), (.004, .022), (0, .022)], kit.BRONZE, q, 32, closed=False)
    loft(b, [[q @ Vector((dx * w, y_, .026 + dz * h)) for dx, dz in ((-1, 0), (-.6, .8), (.6, .8), (1, 0), (.6, -.6), (-.6, -.6))] for y_, w, h in ((-.030, .003, .002), (-.018, .009, .004), (.010, .011, .005), (.026, .007, .004))], (kit.PALE, kit.PALE, kit.RED)[k])
finish(b, "TableThings")


# ================================================================ chairs
def pad(bm, points, wide, thick, off, mat, rows=()):
    """A cushion or a shell that follows a line (y, z) from the knees to the shoulders, rounded at both ends. off: how far towards the sitter."""
    p = np.array(smooth(points, 24))
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    L = far[-1]
    at = sorted({*np.linspace(.035, L - .035, max(8, int(L / .022))), *(q for e in (0, .0015, .005, .011, .020) for q in (e, L - e)), *(c + d for c in rows for d in (-.012, -.005, 0, .005, .012))})
    loops = []
    for s in at:
        y, z = np.interp(s, far, p[:, 0]), np.interp(s, far, p[:, 1])
        y1, z1, y0, z0 = (np.interp(s + d, far, p[:, j]) for d in (.006, -.006) for j in (0, 1))
        t = Vector((0, y1 - y0, z1 - z0)).normalized()
        n = Vector((0, -t.z, t.y))               # towards the sitter
        e = max(.10, math.sqrt(1 - (1 - min(1, min(s, L - s) / .028)) ** 2))
        dip = 1 - .30 * max([0] + [1 - abs(s - c) / .013 for c in rows])
        w = float(np.interp(s / L, np.linspace(0, 1, len(wide)), wide)) / 2
        loop = []
        for a in np.linspace(0, math.tau, 36, endpoint=False):
            u, v = math.copysign(abs(math.cos(a)) ** .34, math.cos(a)), math.copysign(abs(math.sin(a)) ** .62, math.sin(a))
            loop.append(Vector((u * (w - .020 * (1 - e)), y, z)) + n * (off + v * thick / 2 * e * (dip if v > 0 else 1)))
        loops.append(loop)
    loft(bm, loops, mat)


def chair(bm):
    """A chair that holds somebody through a hit: fixed to the deck, with a lap belt, arms, and a handle on its back. The sitter looks along -Y."""
    line = [(-.262, .398), (-.250, .426), (-.10, .432), (.08, .424), (.150, .446), (.186, .540), (.212, .72), (.238, .90), (.256, 1.03)]
    pad(bm, line, (.46, .48, .49, .48, .47, .45, .41), .026, -.020, kit.EDGE)
    pad(bm, [(-.245, .426), (-.10, .432), (.08, .424), (.125, .434)], (.43, .45, .45, .44), .060, .014, kit.CLOTH, (.12, .245))
    pad(bm, [(.178, .520), (.212, .72), (.238, .90), (.252, 1.00)], (.43, .43, .41, .38), .052, .016, kit.CLOTH, (.10, .20, .30, .40))
    pad(bm, [(.236, 1.085), (.248, 1.15), (.256, 1.215)], (.27, .29, .26), .046, .020, kit.CLOTH, (.065,))       # a rest for the head, on two posts
    for s in (1, -1):
        sweep(bm, smooth([Vector((s * .075, .262, .96)), Vector((s * .075, .276, 1.04)), Vector((s * .075, .268, 1.15))], 5), .0075, kit.BRONZE, 16)
        revolve(bm, [(.016, 0), (.016, .006), (.012, .010), (.0075, .011)], kit.SHADE, T3(s * .075, .2745, 1.026), 24, closed=False)
    for points, wide, lift in (([(-.235, .427), (-.10, .432), (.08, .424), (.115, .432)], .402, .038), ([(.182, .540), (.212, .72), (.238, .90), (.250, .985)], .372, .037)):
        p = np.array(smooth(points, 24))         # piping along both edges of a cushion, and two rows of stitches inside it
        t = np.gradient(p, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1)[:, None]
        for s in (1, -1):
            sweep(bm, [Vector((s * wide / 2, *(q + o * (lift - .003)))) for q, o in zip(p, n)], .0042, kit.DARK, 12)
        far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        for d in np.arange(.02, far[-1] - .02, .0135):
            y, z = (float(np.interp(d, far, p[:, j])) for j in (0, 1))
            i = int(np.argmin(abs(far - d)))
            o, along = Vector((0, *n[i])), Vector((0, *t[i])).normalized()
            for s in (1, -1):
                rounded(bm, facing(Vector((s * (wide / 2 - .020), y, z)) + o * (lift + .0038), o, along), (.0016, .0085, .0016), kit.PALE, .0006, 1)
    back = facing((0, .236, .745), (0, 1, -.14))
    kit.plate(bm, flat_at(back @ T3(-.12, -.15, .012)), .24, .25, kit.SHADE, pull=False)
    duty_kit.grab(bm, [back @ Vector(q) for q in ((-.09, .190, .012), (-.088, .192, .050), (.088, .192, .050), (.09, .190, .012))], .010, kit.BRONZE)
    revolve(bm, [(.250, 0), (.250, .018), (.243, .027), (.228, .031), (.150, .038), (.118, .055), (.102, .090)], kit.DARK, T3(0, .02), 64, closed=False)
    revolve(bm, [(.086, .07), (.086, .17), (.092, .175), (.100, .18), (.100, .275), (.110, .295), (.170, .320), (.182, .334), (.182, .396), (0, .396)], [kit.BRONZE, kit.BRONZE] + [kit.SHADE] * 4 + [kit.DARK] * 3, T3(0, .02), 56, closed=False)
    for a in range(6):
        kit.fastener(bm, T3(.205 * math.cos(math.tau * a / 6), .02 + .205 * math.sin(math.tau * a / 6), .0325), .011)
    for a in range(24):                          # the collar that lets the seat turn, with a stop at every step
        rounded(bm, T3(0, .02) @ kit.RZ(a * 15) @ T3(.1005, 0, .228), (.006, .010, .070), kit.DARK, .002, 1)
    lever = [Vector(q) for q in ((.13, -.06, .372), (.20, -.07, .368), (.248, -.075, .362), (.282, -.078, .352))]
    sweep(bm, smooth(lever, 4), .0062, kit.BRONZE, 14)
    rounded(bm, T3(.290, -.079, .349) @ Matrix.Rotation(.3, 4, "Y"), (.050, .026, .013), kit.DARK, .005, 3)
    for s in (1, -1):
        sweep(bm, smooth([Vector(p) for p in ((s * .19, .165, .425), (s * .262, .160, .432), (s * .292, .145, .475), (s * .296, .125, .570), (s * .296, .085, .628), (s * .296, .0, .640))], 7), .0125, kit.SHADE, 16)
        rounded(bm, T3(s * .296, .010, .654), (.054, .285, .030), kit.EDGE, .013, 4)
        rounded(bm, T3(s * .296, .045, .6685), (.040, .180, .008), kit.CLOTH, .0035, 3)
        for k in range(3):                       # answers by hand, when nobody may speak: yes, no, a question
            kit.button(bm, T3(s * .296, -.068 - .020 * k, .6690), .0062, (kit.FIELD, kit.RED, kit.PALE)[k])
        reel = T3(s * .247, .145, .470)          # the belt waits on its reel beside the hip
        rounded(bm, reel, (.030, .075, .066), kit.DARK, .008)
        loft(bm, [[reel @ Vector((-s * (.004 + .024 * t) + dx, -.050 * t + dy, .026 + .066 * t)) for dx, dy in ((-.0015, -.020), (.0015, -.020), (.0015, .020), (-.0015, .020))] for t in np.linspace(0, 1, 6)], kit.DARK)
        rounded(bm, reel @ T3(-s * .029, -.052, .106) @ Matrix.Rotation(s * .3, 4, "Y"), (.009, .048, .034), kit.BRONZE, .003)
        rounded(bm, reel @ T3(-s * .0345, -.052, .106) @ Matrix.Rotation(s * .3, 4, "Y"), (.004, .022, .016), kit.RED, .0015)
        revolve(bm, [(.020, 0), (.020, .003), (.016, .005), (0, .005)], kit.SHADE, reel @ facing((s * .015, 0, 0), (s, 0, 0)), 24, closed=False)


mesh = kit.again("Chair", chair)
for n, (x, y, a) in enumerate(PLACES, 1):
    hold = pivot(f"Chair_{n:02d}", (x, y, 0), rot=(0, 0, math.radians(a + 90)))
    ob = bpy.data.objects.new(f"Chair_{n:02d}_Mesh", mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = hold
    block(f"Collision_Chair_{n:02d}", T3(0, .03, .52), (.60, .58, 1.04), hold)
    a0 = math.radians(a + 90)
    way = math.radians(65 if y > 0 else -65)     # out towards the door
    clip(f"Seat_{n:02d}_Turn", hold, "rotation_euler", [(1, (0, 0, a0)), (30, (0, 0, a0 + way))])
    kit.SEATS.append(((x, y, 0), Vector((math.cos(a0 - math.pi / 2), math.sin(a0 - math.pi / 2), 0)), None))

b = bmesh.new()                                  # a duty jacket over the back of a chair: whoever it belongs to will be back
x, y, a = PLACES[7]
m = T3(x, y) @ kit.RZ(a + 90)
over_ = np.array(smooth([(.128, .66), (.152, .80), (.176, .92), (.186, 1.00), (.204, 1.052), (.250, 1.072), (.296, 1.050), (.312, .98), (.318, .86), (.326, .70), (.330, .56), (.334, .50)], 7))
rows = []
for i, (v, w) in enumerate(over_):
    t = i / (len(over_) - 1)
    wide, loose = np.interp(t, (0, .35, .45, .6, 1), (.17, .205, .215, .225, .245)), .004 + .010 * max(0, t - .45)
    rows.append([m @ Vector((u * wide, v + loose * math.sin(u * 7 + t * 5) + .006 * math.sin(u * 15 + 2) * t + (.022 * u * u if t < .4 else -.030 * u * u), w - (.030 * u ** 4 if .3 < t < .62 else 0) - (.006 * math.sin(u * 9) if t in (0, 1) else 0))) for u in np.linspace(-1, 1, 41)])
kit.cloth(b, rows, .0042, lambda i, j: kit.BRONZE if i == 15 or i == 16 else kit.BLUE)
for s in (1, -1):                                # its sleeves hang down behind
    path_ = np.array(smooth([(s * .195, .305, 1.000), (s * .232, .334, .93), (s * .238, .352, .80), (s * .226, .358, .66), (s * .216, .352, .55)], 8))
    loops = []
    for i, q in enumerate(path_):
        t = i / (len(path_) - 1)
        loops.append([m @ Vector((q[0] + (.046 - .012 * t) * math.cos(a_) * (1 + .05 * math.sin(3 * a_ + 9 * t)), q[1] + (.017 + .004 * math.sin(17 * t)) * math.sin(a_), q[2])) for a_ in np.linspace(0, math.tau, 28, endpoint=False)])
    loft(b, loops, lambda i, k: kit.BRONZE if i in (len(loops) - 5, len(loops) - 4) else kit.BLUE)
finish(b, "Jacket")

# ================================================================ the star map: the systems where they are, ours in blue, those who called in gold
holo = pivot("Hologram", MAP + Z * TOP)
holo["power_loss"] = "hide"
b = bmesh.new()
UP, K = .35, .0104
place = lambda q: Vector(((q[1] - 2) * K, -(q[0] + 20) * K, UP + q[2] * K * 1.3))     # noqa: E731  light-years to meters, turned as the wall display shows them


def ring_at(p, r, mat, t=.0016, n=72, tilt=Matrix()):
    sweep(b, [p + tilt @ Vector((r * math.cos(a), r * math.sin(a), 0)) for a in np.linspace(0, math.tau, n)], t, HOLO[mat], 6, cap=False)


for r in (.15, .30, .45):
    ring_at(Z * UP, r, 0, .0013, 96)
for a in range(0, 360, 30):
    d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
    sweep(b, [d * .435 + Z * UP, d * .465 + Z * UP], .0011, HOLO[0], 6)
ball = lambda p, r, mat: kit.paint(bmesh.ops.create_icosphere(b, subdivisions=2, radius=r, matrix=Matrix.Translation(p)), HOLO[mat])     # noqa: E731
for s in STARS:
    p = place(s["xyz"])
    if Vector((p.x, p.y)).length > .50:
        continue
    mat = 0 if s["xyz"] == HOME else 1 if s["xyz"] == CALL else 2
    ball(p, .0150 if mat < 2 else .0105, mat)
    sweep(b, [p, Vector((p.x, p.y, UP))], .0010, HOLO[mat if mat < 2 else 0], 6)
    ring_at(Vector((p.x, p.y, UP)), .012, mat if mat < 2 else 0, .0008, 24)
    if mat < 2:                                  # how far their ships reach
        ring_at(p, s["reach_ly"] * K, mat, .0010, 72)
        ring_at(p, .026, mat, .0014, 36)
p, q = place(HOME), place(CALL)                  # the way there
arc = [p.lerp(q, t) + Z * .085 * math.sin(math.pi * t) for t in np.linspace(.08, .90, 41)]
for k in range(0, 40, 4):
    sweep(b, arc[k:k + 3], .0030, HOLO[1], 6)
d = (place(FRONT) - q).to_2d().normalized().to_3d()           # what comes from the other side
for k, o in enumerate((.10, .145, .19)):
    c, w = q + d * o, Vector((-d.y, d.x, 0))
    sweep(b, smooth([c + w * .09 + d * .035, c + w * .045 + d * .006, c, c - w * .045 + d * .006, c - w * .09 + d * .035], 5), .0036 - .0009 * k, HOLO[3], 6)
finish(b, "Hologram_Map", holo)
clip("Hologram_Off", holo, "scale", [(1, (1, 1, 1)), (24, (1, 1, .002))])

# ================================================================ over the table: a crown of the same outline, whose light falls on the work and leaves the walls in peace
b = bmesh.new()
over = lambda g: [(float(x), float(y)) for x, y in zip(MAP.x + (EDGE_[:, 0] - MAP.x) * .80 + OUTWARD[:, 0] * g, EDGE_[:, 1] * .74 + OUTWARD[:, 1] * g)]     # noqa: E731
skirt(b, [(.0, H - .010, "SHADE"), (.0, H - .050, "BRONZE"), (-.010, H - .060, "SHADE"), (-.085, H - .170, "BRONZE"), (-.095, H - .178, "SHADE"), (-.150, H - .178, "SHADE"), (-.155, H - .172, "LIT"), (-.205, H - .172, "SHADE"), (-.210, H - .178, "SHADE"), (-.250, H - .178, "SHADE"), (-.256, H - .172, "DARK"), (-.256, H - .110, "DARK")], outline=over)
kit.field(b, lambda u, v, l: Vector((u, v, H - .110 + l)), over(-.256), kit.DARK, 0, (), .20)
c = T3(MAP.x, 0, H - .110) @ Matrix.Rotation(math.pi, 4, "X")               # the map's projector
revolve(b, [(.300, -.004), (.300, .040), (.290, .052), (.262, .054), (.255, .046), (.232, .024), (.150, .020), (.146, .026), (.060, .026), (.056, .020), (0, .016)], [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.TINT, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.FIELD], c, 72, closed=False)
for k in range(6):
    q = c @ Matrix.Rotation(math.tau * k / 6, 4, "Z")
    rounded(b, q @ T3(.50, 0, .012), (.42, .060, .030), kit.SHADE, .008)
    rounded(b, q @ T3(.50, 0, .028), (.30, .012, .006), kit.BRONZE, .002)
finish(b, "Crown")

# ================================================================ the wall everybody looks at
b = bmesh.new()
W, V = 3.60, 3.60 * 860 / 2048
m = wall(A, 0, 1.60)
at = flat_at(m @ T3(-W / 2, -V / 2))
skirt_ = ((.085, -.01, "SHADE"), (.085, .050, "SHADE"), (.078, .062, "SHADE"), (.066, .066, "SHADE"), (.026, .066, "BRONZE"), (.020, .070, "BRONZE"), (.010, .070, "BRONZE"), (.004, .064, "DARK"), (.001, .044, "DARK"), (-.004, .040, "DARK"))
loft(b, [kit.ring_of(at, 0, W, 0, V, g, l, .035) for g, l, _ in skirt_], lambda i, k: getattr(kit, skirt_[i][2]), cap=False)
framed(b, lambda u, v, l: at(u, v, .0375 + l), W, V, MAIN, r=.030, rim=.0005, high=.002, mat=kit.DARK, bend=24)
for x in np.linspace(-1.5, 1.5, 6):
    for y in (-V / 2 - .046, V / 2 + .046):
        kit.fastener(b, m @ T3(x, y, .0662), .0085)
for s in (1, -1):                                # on either side: sound, and the light that tells the state of the ship
    q = m @ T3(s * (W / 2 + .235), -.02, 0)
    rounded(b, q @ T3(0, 0, .030), (.235, 1.76, .080), kit.PEARL, .022, 3)
    kit.vent(b, flat_at(q @ T3(-.070, .16, .070)), .14, .56, 16)
    kit.vent(b, flat_at(q @ T3(-.070, -.76, .070)), .14, .56, 16)
    rounded(b, q @ T3(0, -.02, .072), (.030, .24, .010), kit.SIGNAL, .004, 1)
    for y in (-.84, .84):
        for x in (-.085, .085):
            kit.fastener(b, q @ T3(x, y, .0702), .007)
finish(b, "WallDisplay")
block("Collision_WallDisplay", T3(A - .05, 0, 1.6), (.12, 4.3, 1.8))

# the presenter's console: one of the bridge's, raised for somebody who stands
AT, FACE = Vector((3.28, -2.78, 0)), 143
f = Vector((math.cos(math.radians(FACE)), math.sin(math.radians(FACE)), 0))
K = AT - f * (.66 - .27)
b = bmesh.new()
bridge["desk"](b, K[:2], .66, FACE, -42, 42, .30)
bridge["dress"](b, K[:2], .66, FACE, [(-22, 15.5, 4, 5), (22, 15.5, 0, 5)], .30)
duty_kit.armour(b, K[:2], .66, FACE, -42, 42, .30)
q = Matrix.Translation(K + Vector((math.cos(math.radians(FACE - 46)), math.sin(math.radians(FACE - 46)), 0)) * .98 + Z * .98)      # a headset on a hook at the end of the desk
q = q @ Matrix.Rotation(math.radians(FACE - 46 - 90), 4, "Z")
sweep(b, smooth([q @ Vector(v) for v in ((0, .060, -.010), (0, -.020, -.012), (0, -.050, -.010), (0, -.060, .010))], 5), .0065, kit.BRONZE, 14)
sweep(b, smooth([q @ Vector((.082 * math.sin(a), -.022 - .010 * abs(math.sin(a)), -.100 + .096 * math.cos(a))) for a in np.linspace(-1.75, 1.75, 13)], 4), .0062, kit.DARK, 14)
for s in (1, -1):
    revolve(b, [(0, .004), (.020, .004), (.034, .010), (.036, .002), (.034, -.012), (.022, -.018), (0, -.019)], [kit.CLOTH, kit.CLOTH, kit.CLOTH, kit.SHADE, kit.SHADE, kit.BRONZE], q @ facing((s * .084, -.032, -.118), (-s, 0, 0)), 40, closed=False)
sweep(b, smooth([q @ Vector(v) for v in ((.090, -.040, -.130), (.088, -.072, -.160), (.050, -.100, -.176), (.022, -.108, -.176))], 6), .0026, kit.DARK, 10)
rounded(b, q @ T3(.016, -.109, -.176), (.022, .012, .012), kit.SHADE, .004, 2)
finish(b, "Console_Presenter")
for k, a in enumerate((-28, 0, 28), 1):
    t = math.radians(FACE + a)
    block(f"Collision_Console_{k}", Matrix.Translation(K + Vector((math.cos(t), math.sin(t), 0)) * 1.04) @ Matrix.Rotation(t, 4, "Z") @ T3(0, 0, .67), (.74, .66, 1.34))
empty("Stand_01", AT, f)
empty("Interact_01", AT, f)
empty("Interact_02", (X1 + .45, 0, 0), (-1, 0, 0))
empty("Stand_02", (2.95, 1.75, 0), (-.9, -.45, 0))                          # whoever reports from the other side of the display
empty("Stand_03", (-1.35, -2.75, 0), (.6, .8, 0))
empty("Stand_04", (2.05, 3.05, 0), (-.3, -1, 0))
empty("Entry_01", (-A + .6, DOOR[1], 0), (1, 0, 0))

# ================================================================ along the walls
b = bmesh.new()
kit.board(b, wall(0, -B, 1.66), "WATCH", 2.30)
kit.board(b, wall(-3.05, -B, 1.66), "STATUS", .86)
m = wall(0, B, 1.66)                             # the plates: a few places are still empty, on purpose
kit.slab(b, m @ T3(0, 0, .030), 2.66, 1.02, .032, kit.EDGE, .03, edge=.008, back=False)
frame_ = flat_at(m @ T3(-1.33, -.51, 0))
loft(b, [kit.ring_of(frame_, 0, 2.66, 0, 1.02, g, l, .03) for g, l in ((.020, -.01), (.020, .034), (.016, .040), (.004, .040), (.0005, .036), (.0005, .020))], kit.BRONZE, cap=False)
q = m @ T3(0, .418, .0295)
rounded(b, q @ T3(0, 0, .003), (1.23, .135, .010), kit.BRONZE, .003)
engraved(b, flat_at(q @ T3(-.60, -.0609)), 1.20, .1218, TITLE, .0088)
n = 0
for r in range(4):
    for c_ in range(9):
        q = m @ T3((c_ - 4) * .283, .255 - r * .196, .0295)
        if r == 3 and c_ > 3:                    # two sunk screws that wait for a plate
            for s in (1, -1):
                kit.fastener(b, q @ T3(s * .105, 0, .0006), .006)
            continue
        rounded(b, q @ T3(0, 0, .0025), (.252, .152, .009), kit.BRONZE, .0025)
        k = (n * 7 + r) % 24
        engraved(b, flat_at(q @ T3(-.121, -.0718)), .242, .1437, (PLATES[0] + k % 4 * 256, PLATES[1] + k // 4 * 152, 256, 152), .0078)
        n += 1
kit.print_(b, wall(-A, -1.62, 1.62), "DRILL", .60, .478)
m = wall(-A, .66, 1.22)                          # beside the door: who may come in, and a crank that opens it without power
rounded(b, m @ T3(0, 0, .007), (.19, .44, .018), kit.PEARL, .006, 3)
kit.middle(b, m @ T3(0, .125, .016), .135, .105, "STATUS", r=.008, rim=.005, high=.004, mat=kit.BRONZE)
for k in range(2):
    kit.button(b, m @ T3(-.035 + .07 * k, .030, .016), .013, (kit.FIELD, kit.RED)[k])
revolve(b, [(.050, .015), (.050, .020), (.045, .024), (.030, .024), (.028, .019), (.014, .019), (.013, .034), (.010, .037), (0, .037)], [kit.BRONZE] * 3 + [kit.DARK] * 2 + [kit.BRONZE] * 3, m @ T3(0, -.100), 48, closed=False)
sweep(b, smooth([m @ Vector(q) for q in ((0, -.100, .034), (.020, -.092, .036), (.038, -.084, .036))], 4), .0055, kit.RED, 12)
revolve(b, [(.009, .030), (.010, .034), (.010, .056), (.007, .060), (0, .060)], kit.RED, m @ T3(.038, -.084), 24, closed=False)
for s in (1, -1):
    for y in (-.195, .195):
        kit.fastener(b, m @ T3(s * .078, y, .0162), .0055)
for k, y in enumerate((-2.50, -3.105), 1):       # air and rescue, then fire
    kit.stores(b, S.at(-A, y), f"Collision_Locker_{k}", None, k == 2)
kit.print_(b, wall(-A, 1.72, 1.64), "PLAQUE", .84, .67, "BRONZE")
kit.water(b, S.at(-A, 3.30))
block("Collision_Water", T3(-A + .16, 3.30, .80), (.36, .40, .5))
empty("Interact_03", (-A + .75, 3.30, 0), (-1, 0, 0))
S.handrail(b, [(A, 0, 4.50), (-A, -2.80, 1.25), (-A, 3.30, .70)])
for x, y, w in ((-A, .95, .40), (-A, 2.35, .40), (1.45, -B, .40), (-1.80, B, .28), (2.95, B, .40), (A, 2.95, .40)):          # battery lamps low on the walls
    kit.battery(b, wall(x, y, .30) @ T3(0, 0, .012), w, .055)
for x, s in ((-.26, 1), (.46, -1)):              # and two in the foot of the table
    kit.battery(b, on_foot(x, s, .42) @ T3(0, 0, -.004), .22, .050)
finish(b, "Fittings")
for x in (-.85, .85):                            # those who listen, and go too
    kit.bench(S.at(x, B), 1.50)
kit.bench(S.at(-.55, -B), 1.50)

b = bmesh.new()                                  # light that is aimed: at the way in, the presenter, the plates and the lockers
spots = []
for x, y, to, w in ((-3.10, -.30, (-3.35, -.30, 0), 14), (2.60, -3.10, (AT.x - .15, AT.y + .15, 1.25), 17), (-.85, 3.10, (-.70, B, 1.55), 11), (.85, 3.10, (.70, B, 1.55), 11), (-2.75, -2.80, (-A, -2.80, 1.1), 9), (-2.75, 1.75, (-A, 1.75, 1.5), 9), (2.75, 2.10, (2.95, 1.75, 1.3), 9)):
    kit.downlight(b, T3(x, y, H - .02) @ Matrix.Rotation(math.pi, 4, "X"))
    spots.append((Vector((x, y, H - .024)), Vector(to), w))
finish(b, "Downlights")

empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-3.4, -1.4, .5, 2.9) for y in (-3.4, -2.3, 2.3, 3.4) for z in (1.0, 1.7)] + [(-2.9, 0, 1.6), (3.0, 0, 1.6)])

# ================================================================ lamps
battery = dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
WHITE = (1, .95, .89)
CEILING, STRIP = 2.3, 130                         # watts for a square meter of ceiling and of light strip, as in the hallways
kit.ceiling(lamps, "Room_Walls", "Ceiling", S, CEILING)
kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", STRIP, 8, color=WHITE, alert="dim")
kit.strips(lamps, "Room_Walls", "Cove", "Signal light", 24, 10, color=(.45, .65, 1), alert="red")
crown = max(room_lamps.glowing("Crown", "Cabin light"), key=lambda p: p.area)
lamps.add("Table", room_lamps.round_(crown, 10, (MAP.x, 0)), 460, color=WHITE, toward=lambda p: (-.10 * (p.middle[0] - MAP.x), -.25 * p.middle[1], -1), cone=130, alert="same")
for p, to, w in spots:
    d = (to - p).normalized()
    lamps.add("Work", room_lamps.Patch(*(np.array(v) for v in ([p], [d], [.011])), "Downlights/Cabin light"), w * 3, color=WHITE, shape="disc", toward=d, sizes=(.12, .12), cone=72)
lamps.add("Map", room_lamps.joined([p for p in room_lamps.glowing("Table", "Field light") if p.area > .02]), 5, color=(.30, .52, 1), shape="disc", toward=Z, sizes=(.9, .9))
lamps.add("Foot", room_lamps.round_(max(room_lamps.glowing("Table", "Signal light"), key=lambda p: p.area), 4, (.1, 0)), 9, color=(.45, .65, 1), alert="red")
big = max(room_lamps.glowing("WallDisplay", "Display Briefing"), key=lambda p: p.area)
lamps.add("Display", big, 16, color=(.42, .62, 1), shape="panel", sizes=(1.5, 3.6))
lamps.add("Screens", room_lamps.joined(room_lamps.glowing("Table", "Display Briefing")), 4, color=(.42, .62, 1), shape="panel", toward=Z, sizes=(1.8, 3.0), power_loss="dim")
lamps.add("Console", room_lamps.joined(room_lamps.glowing("Console_Presenter", "Display Briefing")), 3, color=(.42, .62, 1), shape="panel", toward=-f + Z, sizes=(.35, 1.1), power_loss="dim")
lamps.add("State", [p for p in room_lamps.glowing("WallDisplay", "Signal light") if p.area > .004], 5, color=(.45, .65, 1), alert="red")
lamps.add("Boards", [p for p in room_lamps.glowing("Fittings", "Displays") if p.area > .3], 7, color=(.42, .62, 1), shape="panel")
lamps.add("Emergency", room_lamps.glowing("Fittings", "Emergency light"), 10 * 22, toward=lambda p: (p.normal[0], p.normal[1], -.15), **battery)
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_briefing.glb"))
