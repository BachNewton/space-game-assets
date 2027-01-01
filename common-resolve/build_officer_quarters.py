"""The officer's quarters of the Common Resolve: a room to live in, a room to sleep in, and one window wall to the port bow.

    python tools/run_blender.py --shape common-resolve/build_officer_quarters.py      writes common_resolve_officer_quarters.glb
    python common-resolve/build_officer_quarters.py <file.jpg>                        draws the pictures of both quarters (ordinary Python)

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor inside the room; Ship_Origin says where the ship's own origin lies.
Door_30 of common_resolve_hallways.glb closes the opening in the +Y wall. Hide the ship's View_Room_Officer_Quarters where this room is shown.
Bedroom_Door_Open slides the door between the two rooms, Shutters_Close lowers the blinds of all windows. Lamp_Reading_nn are the lamps to read by.
Each screen is a part of its own, Screen_<place>_<nn>, and shows a picture of ui/instruments until a game draws on it.
build_crew_quarters.py takes its furniture, its windows and its pictures from this file.
"""
import ast
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
SHEET = (2048, 2048)
COAST, DRAWING, LETTER, FAMILY = (0, 0, 1024, 640), (1024, 0, 720, 512), (1024, 512, 480, 640), (1504, 512, 480, 640)
ROSTER, NAMES = (480, 640, 540, 680), (0, 1590, 720, 452)
PICS = dict(watches=(1024, 1160, 1024, 488), duties=(1024, 1650, 930, 398), room=(0, 644, 480, 384), rest=(0, 1032, 480, 408), door=(724, 1594, 298, 426), sliders=(484, 1322, 141, 268))          # the glass: each an id of ui/instruments


def draw(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import console_pictures as cp
    cp.np_ = np
    sheet = Image.new("RGB", SHEET, (40, 40, 42))
    font = lambda n, s: ImageFont.truetype(n, round(s))     # noqa: E731

    for id_, box in PICS.items():
        sheet.paste(Image.open(os.path.join(HERE, "..", "ui", "instruments", id_ + ".png")).convert("RGB").resize(box[2:], Image.LANCZOS), box[:2])

    def start(box, c):
        im = Image.new("RGB", (box[2] * 2, box[3] * 2), c)
        return im, ImageDraw.Draw(im)

    def put(im, box, grain=0.0, seed=0):
        if grain:
            g = np.random.default_rng(seed).normal(size=(im.height // 3, im.width // 3)).astype(np.float32)
            g = np.asarray(Image.fromarray(g).resize(im.size, Image.BICUBIC))[..., None]
            im = Image.fromarray(np.clip(np.asarray(im, float) * (1 + grain * g), 0, 255).astype(np.uint8))
        sheet.paste(im.resize(box[2:], Image.LANCZOS), box[:2])

    def sky(im, colors, y0, y1):
        a = np.asarray(im).copy().astype(float)
        t = np.linspace(0, len(colors) - 1, y1 - y0)
        for c in range(3):
            a[y0:y1, :, c] = np.interp(t, range(len(colors)), [q[c] for q in colors])[:, None]
        return Image.fromarray(a.astype(np.uint8))

    # a painting: a coast at home, with the lights of a town and the first ship of the evening going up
    im, d = start(COAST, (0, 0, 0))
    W, H = im.size
    im = sky(im, [(28, 44, 84), (70, 88, 128), (176, 132, 120), (232, 178, 120)], 0, int(H * .58))
    im = sky(im, [(150, 128, 122), (52, 78, 104), (24, 44, 66)], int(H * .58), H)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(3)
    d.ellipse((W * .64, H * .46, W * .71, H * .46 + W * .07), fill=(250, 214, 150))
    for k in range(260):
        y = H * (.585 + .40 * rng.random() ** 1.5)
        x = W * (.675 + (rng.random() - .5) * (.10 + .5 * (y / H - .58)))
        w = 14 + 60 * rng.random()
        d.line((x - w, y, x + w, y), fill=(226, 176, 130) if rng.random() < .6 else (120, 130, 140), width=3)
    for (base, amp, c, s) in ((.56, .11, (74, 80, 108), 1), (.60, .13, (48, 58, 82), 2), (.70, .15, (26, 36, 50), 3)):
        x = np.linspace(0, 1, 240)
        y = base - amp * np.clip(1 - x * (2.6 - .55 * s), 0, 1) ** .8 - .012 * np.sin(x * 37 + s) - .008 * np.sin(x * 83 + 2 * s)
        pts = [(a * W, b * H) for a, b in zip(x, y) if a < 1 / (2.6 - .55 * s)]
        d.polygon([(0, H * (base + .03 * s))] + pts + [(pts[-1][0], H * base + 4)], fill=c)
    for k in range(46):
        x, y = W * .03 + W * .30 * rng.random(), H * (.60 + .055 * rng.random())
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 220, 150))
    d.line([(W * (.20 + .36 * t), H * (.55 - .42 * t ** 1.6)) for t in np.linspace(0, 1, 40)], fill=(238, 220, 196), width=4)
    d.ellipse((W * .56 - 9, H * .13 - 9, W * .56 + 9, H * .13 + 9), fill=(255, 250, 240))
    put(im.filter(ImageFilter.GaussianBlur(2)), COAST, .045, 1)

    # what a child drew: the ship, and who is on it
    im, d = start(DRAWING, (226, 224, 214))
    W, H = im.size
    r2 = random.Random(4)

    def crayon(pts, c, w=9):
        for k in range(3):
            d.line([(x + r2.uniform(-4, 4), y + r2.uniform(-4, 4)) for x, y in pts], fill=c, width=w - 2 * k, joint="curve")

    ell = lambda x, y, a, b, t0=0, t1=math.tau, n=60: [(x + a * math.cos(t), y + b * math.sin(t)) for t in np.linspace(t0, t1, n)]     # noqa: E731
    blue, gold, red, green = (38, 84, 176), (226, 158, 38), (200, 58, 44), (52, 138, 78)
    crayon(ell(W * .42, H * .36, H * .22, H * .21), blue, 13)
    for k in range(15):
        y = H * (.18 + .025 * k)
        q = H * .215 * math.sqrt(max(0, 1 - ((y - H * .36) / (H * .21)) ** 2))
        crayon([(W * .42 - q + 14, y), (W * .42 + q - 14, y + 16)], (118, 152, 214), 7)
    crayon([(W * .57, H * .33), (W * .86, H * .28), (W * .86, H * .44), (W * .57, H * .40)], blue, 12)
    for k in range(5):
        crayon([(W * .87, H * (.30 + .03 * k)), (W * (.95 - .02 * (k % 2)), H * (.29 + .035 * k))], gold, 11)
    for x, y in ((.33, .30), (.42, .25), (.50, .33), (.36, .42), (.47, .45)):
        crayon(ell(W * x, H * y, 20, 20), gold, 10)
    for k, (x, s, c) in enumerate(((.20, 1.0, red), (.32, .96, blue), (.42, .62, green))):
        y = H * .93
        crayon(ell(W * x, y - 250 * s, 34 * s, 36 * s), (70, 56, 48), 8)
        crayon([(W * x, y - 214 * s), (W * x, y - 90 * s), (W * x - 34 * s, y)], c, 11), crayon([(W * x, y - 90 * s), (W * x + 36 * s, y)], c, 11)
        crayon([(W * x - 62 * s, y - 130 * s), (W * x, y - 190 * s), (W * x + 62 * s, y - 130 * s)], c, 10)
    for x, y in ((.08, .12), (.68, .10), (.80, .62), (.62, .72), (.94, .70), (.14, .48)):
        for a in (0, 1.05, 2.1):
            crayon([(W * x - 20 * math.cos(a), H * y - 20 * math.sin(a)), (W * x + 20 * math.cos(a), H * y + 20 * math.sin(a))], gold, 7)
    d.text((W * .54, H * .80), "come home soon", font=font("segoepr.ttf" if os.path.exists("C:/Windows/Fonts/segoepr.ttf") else "bahnschrift.ttf", 74), fill=red)
    put(im, DRAWING, .02, 2)

    # a letter that is not finished
    im, d = start(LETTER, (222, 218, 206))
    W, H = im.size
    r2 = random.Random(9)
    for k in range(15):
        y, x, end = H * (.13 + .052 * k), W * .11, W * (.89 if k % 5 != 4 else .55) if k < 14 else W * .36
        while x < end:
            w = r2.uniform(26, 92)
            n = max(5, int(w / 5))
            d.line([(x + w * j / n, y + 9 * math.sin(j * 1.9 + k) * (1.9 if r2.random() < .14 else 1)) for j in range(n + 1)], fill=(34, 44, 84), width=4, joint="curve")
            x += w + 20
    put(im, LETTER, .015, 3)

    # three people on a hill, against the evening
    im, d = start(FAMILY, (0, 0, 0))
    W, H = im.size
    im = sky(im, [(58, 82, 122), (150, 142, 150), (240, 190, 130), (246, 212, 160)], 0, H)
    d = ImageDraw.Draw(im)
    d.ellipse((W * .60, H * .44, W * .80, H * .44 + W * .20), fill=(255, 236, 196))
    dark = (44, 42, 52)
    d.polygon([(0, H * .80)] + [(W * t, H * (.80 - .10 * math.sin(math.pi * t))) for t in np.linspace(0, 1, 40)] + [(W, H), (0, H)], fill=dark)
    for x, s, lean in ((.34, 1.0, 1), (.53, .93, -1), (.44, .58, 0)):
        f = H * (.80 - .10 * math.sin(math.pi * x)) + 10
        t = 380 * s
        d.ellipse((W * x - 34 * s, f - t, W * x + 34 * s, f - t + 76 * s), fill=dark)
        d.polygon([(W * x - 30 * s, f - t + 78 * s), (W * x + 30 * s, f - t + 78 * s), (W * x + 62 * s, f - t + 110 * s), (W * x + 48 * s, f - 150 * s), (W * x + 44 * s, f), (W * x + 6 * s, f), (W * x, f - 130 * s), (W * x - 6 * s, f), (W * x - 44 * s, f), (W * x - 48 * s, f - 150 * s), (W * x - 62 * s, f - t + 110 * s)], fill=dark)
        if lean:
            d.line([(W * x + lean * 54 * s, f - t + 120 * s), (W * x + lean * 70 * s, f - 200 * s), (W * .44, f - 190)], fill=dark, width=round(24 * s), joint="curve")
    put(im.filter(ImageFilter.GaussianBlur(2)), FAMILY, .02, 4)

    # who has which watch, on paper, with what people wrote on it
    im, d = start(ROSTER, (216, 216, 210))
    W, H = im.size
    d.text((W * .07, H * .07), "Watches", font=font("bahnschrift.ttf", 92), fill=(26, 34, 48), anchor="lm")
    hues = ((62, 104, 176), (200, 142, 62), (70, 140, 128), (150, 84, 84))
    names = ("Anwar", "Birgit", "Chidi", "Dao", "Elin", "Farid", "Goran", "Hana", "Ines", "Jun", "Kofi", "Lena")
    for i, n in enumerate(names):
        y = H * (.17 + .062 * i)
        d.text((W * .07, y), n, font=font("bahnschrift.ttf", 46), fill=(40, 48, 62), anchor="lm")
        for j in range(7):
            x = W * (.30 + .092 * j)
            k = (i + j) % 4
            d.rounded_rectangle((x, y - 28, x + W * .080, y + 28), 8, fill=hues[k] if k != 3 else (198, 198, 192))
    d.line([(W * (.616 + .049 * math.cos(t)), H * (.418 + .030 * math.sin(t))) for t in np.linspace(0, 6.6, 40)], fill=(190, 40, 34), width=9)
    d.text((W * .30, H * .945), "swapped with Dao, thank you!", font=font("segoepr.ttf" if os.path.exists("C:/Windows/Fonts/segoepr.ttf") else "bahnschrift.ttf", 46), fill=(190, 40, 34), anchor="lm")
    put(im, ROSTER, .012, 6)

    # a list of names, kept where its owner sees it from the desk
    im, d = start(NAMES, (30, 38, 52))
    W, H = im.size
    rng = np.random.default_rng(31)
    d.text((W / 2, H * .13), "Not forgotten", font=font("bahnschrift.ttf", H * .105), fill=(222, 228, 234), anchor="mm")
    d.line((W * .30, H * .215, W * .70, H * .215), fill=(150, 112, 70), width=5)
    names = "adan mira tolan sefa ruiz okoye hale lindqvist amara petrov ines kato jonas wren ilse morrow dara nwosu emil sato".split()
    for k in range(22):
        name = " ".join(names[q] for q in rng.choice(len(names), 2, replace=False))
        d.text((W * (.28 + .44 * (k % 2)), H * (.285 + .0635 * (k // 2))), name, font=font(cp.FONT, H * .040), fill=(178, 190, 204), anchor="mm")
    put(im, NAMES, .01, 8)

    sheet.save(path, quality=90, subsampling=0)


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
import glass  # noqa: E402
import interior_kit as kit  # noqa: E402
import materials  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from mathutils import Quaternion  # noqa: E402
from interior_kit import T3, Matrix, Shell, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402

text = open(os.path.join(HERE, "build_briefing.py"), encoding="utf8").read()
for node in ast.parse(text).body:                # the chairs are the briefing room's
    if getattr(node, "name", None) in ("pad", "chair"):
        exec(ast.get_source_segment(text, node))
OUT = os.environ.get("ROOMS_OUT", HERE)
battery = dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
WARM, HOME = (1, .90, .78), (1, .80, .58)       # where people work, and where they sit together
NIGHT = dict(Mirror="same", Ceiling="off", Canopy="same", Work="dim", Cove="dim", Niche="same", Bunk="same", Violin="same", Emergency="off", Bench="dim")


# ================================================================ what both quarters share
def begin(name):
    """An empty scene with the ship's materials, and the few that only homes have."""
    global root, lamps, SCREENS, PAPER, WOOD, LEATHER, MIRROR, LINEN, WOOL, BROWN, DRY, PEBBLES, CLAY, WET
    kit.start()
    root = kit.new_root(name)
    lamps = room_lamps.Lamps(root)
    path = os.path.join(tempfile.gettempdir(), "common_resolve_quarters_pictures.jpg")
    subprocess.run(["python", os.path.join(HERE, "build_officer_quarters.py"), path], check=True)
    SCREENS = kit.screen("Quarters", path, 1.1)
    PAPER = kit.add(kit.material("Display paper", (.5, .5, .5), 0, .75))
    kit.picture(PAPER, bpy.data.images.load(path, check_existing=True), "Base Color")
    m = kit.material("Dark wood", (.020, .0115, .0078), 0, .42)
    materials.dress(m, "brushed", (.020, .0115, .0078), .42, 0, .5)
    WOOD = kit.add(m)
    LEATHER = kit.add(kit.material("Worn leather", (.034, .021, .015), 0, .55))
    woven = []
    for name_, set_, color in (("Linen", "cloth", (.47, .49, .50)), ("Gray wool", "cloth", (.125, .145, .175)), ("Brown wool", "cloth", (.110, .068, .046)), ("Dry leaves", "leaf", (.19, .115, .040))):
        m = kit.material(name_, color, 0, .9)
        materials.dress(m, set_, color, .9, 0, 1)
        woven.append(kit.add(m))
    LINEN, WOOL, BROWN, DRY = woven
    for name_, set_, color, rough in (("Bed of pebbles", "pebbles", (.215, .108, .064), .93), ("Fired clay", "cast", (.235, .118, .070), .93), ("Wet clay", "cast", (.072, .034, .021), .34)):
        m = kit.material(name_, color, 0, rough)
        materials.dress(m, set_, color, rough, 0, 1)
        woven.append(kit.add(m))
    PEBBLES, CLAY, WET = woven[4:]
    PLANTS.clear()
    MIRROR = kit.add(kit.material("Mirror", (.80, .83, .86), 1, .04))


PLANTS = {}


def grow(kind, foot, broad, rng, k, lean=None, more=None, dry=False, shape=None, turn=0):
    """A plant as a part of its own, Plant_<kind>_<nn>, its origin where it leaves the soil, so that it can be exchanged for one of plants/<kind>. more(bmesh) adds to it; dry: nobody has watered it.
    shape: the one of plants/<kind> that belongs here, for tools/plant_in.py. turn: degrees; without it the plant looks toward -Y."""
    PLANTS[kind] = PLANTS.get(kind, 0) + 1
    b = bmesh.new()
    if more:
        more(b)

    def hang(c, by=1.0):
        d = Vector((c.x - foot.x, c.y - foot.y))
        return Vector((foot.x + d.x * 1.15, foot.y + d.y * 1.15, foot.z + max((c.z - foot.z) * (1 - .25 * by) - by * 3.4 * d.length ** 2 / k, -.03 if d.length > .16 * k else .022)))
    kit.plant(b, foot, broad, rng, k, hang if dry else lean)
    if dry:                                      # and the oldest leaves have given up
        green, kit.LEAF = kit.LEAF, DRY
        kit.plant(b, foot, broad, rng, k * .9, lambda c: hang(c, 1.8))
        kit.LEAF = green
    ob = finish(b, f"Plant_{kind}_{PLANTS[kind]:02d}")
    ob.data.transform((T3(*foot) @ kit.RZ(turn)).inverted())
    ob.location, ob.rotation_euler = foot, (0, 0, math.radians(turn))
    if shape:
        ob["plant"] = shape
    return ob


def potted(kind, b, m, r, h, broad, rng, k, pot=None, dry=False, shape=None, turn=0):
    """A clay pot in a collar that is screwed down, with a net over the soil. m: its foot. r, h: how wide and high the pot is."""
    revolve(b, [(0, .002), (.70 * r, .002), (.74 * r, .008), (.97 * r, h - .030), (1.05 * r, h - .028), (1.05 * r, h - .004), (1.02 * r, h), (.94 * r, h), (.92 * r, h - .016), (0, h - .016)], [kit.UMBER if pot is None else pot] * 8 + [PEBBLES], m, 44, closed=False)
    z, q = .30 * h, .70 + .27 * .30 + .02
    revolve(b, [(q * r, z), (q * r + .007, z), (q * r + .007, z + .012), (q * r, z + .012)], kit.BRONZE, m, 44)
    for i in range(3):                           # three feet hold the collar
        a = math.tau * i / 3 + .5
        out = Vector((math.cos(a), math.sin(a), 0))
        sweep(b, [m @ (out * (q * r + .006) + Z * (z + .006)), m @ (out * (q * r + .016) + Z * .010), m @ (out * (q * r + .030) + Z * .003)], .0038, kit.BRONZE, 8)
    for i in range(4):
        for turn in (0, 90):
            c, w = (i - 1.5) * .42 * r, None
            w = math.sqrt(max((.93 * r) ** 2 - c * c, 0))
            sweep(b, [m @ kit.RZ(turn) @ Vector((c, s * w, h - .0115 + (.0016 if turn else 0))) for s in (-1, 1)], .0008, kit.DARK, 4)
    return grow(kind, m @ Vector((0, 0, h - .0150)), broad, rng, k, None, None, dry, shape, turn)


class Bent(Shell):
    """A room of the kit whose walls may meet at any angle. parts: rectangles (x0, x1, y0, y1) for the even light of the ceiling."""

    def __init__(self, *args, parts=(), **how):
        super().__init__(*args, **how)
        self.parts = parts

    def rail(self, d, convex=None):
        out = []
        for i, kind, a, g in self.cols:
            n0, n1 = self.inw[i - 1], self.inw[i]
            n2 = self.inw[(i + 1) % self.n]
            turn, after = (math.acos(max(-1, min(1, u.dot(v)))) for u, v in ((n0, n1), (n1, n2)))
            r0, r1 = self.r[i], self.r[(i + 1) % self.n]
            if kind == "arc":
                c = self.P[i] + (n0 + n1) * (max(r0, d) / (1 + math.cos(turn)))
                t = turn * a / (math.pi / 2)
                n = Vector((n0.x * math.cos(t) - n0.y * math.sin(t), n0.x * math.sin(t) + n0.y * math.cos(t)))
                q = c - n * max(r0 - d, 0)
            else:
                lo, hi = max(r0, d) * math.tan(turn / 2), self.len[i] - max(r1, d) * math.tan(after / 2)
                q = self.P[i] + self.dir[i] * min(max(a, lo), max(hi, lo)) + n1 * d
            out.append((q.x, q.y))
        return np.array(out)

    def tiles(self):
        return [list(p) for p in self.parts]

    def collide(self, name, parent=None, floor=True):
        keep, self.parts = self.parts, ()
        super().collide(name, parent, floor)
        self.parts = keep
        for what, z0, z1 in (("Floor", -.2, 0), ("Ceiling", self.H, self.H + .1)):
            convex(f"Collision_{name}_{what}", [(p.x, p.y, self.floor + z) for p in self.P for z in (z0, z1)], parent)


def shown(what, *args, **how):
    """Something of the kit that has a screen, with a picture of PICS on it."""
    old = kit.DISPLAY, kit.SHEET, kit.RECTS
    kit.DISPLAY, kit.SHEET, kit.RECTS = SCREENS, SHEET, PICS
    what(*args, **how)
    kit.DISPLAY, kit.SHEET, kit.RECTS = old


def panes(stations):
    """Each screen becomes a part of its own, which a game can draw on: tools/glass.py. stations: object -> name, or a table from what it shows to a name."""
    name = lambda to: to if isinstance(to, str) else to.__getitem__     # noqa: E731
    return glass.part(root, {k: name(to) for k, to in stations.items()}, glass.on_sheet(PICS, SHEET[0], {k: k for k in PICS}), "Display Quarters")


def framed(bm, at, w, h, k, **how):
    """A screen of the kit with a picture of PICS."""
    shown(kit.framed, bm, at, w, h, k, **how)


def page(bm, at, w, h, rect, lift, cut=(0, 0, 1, 1)):
    """A printed sheet. cut: which part of the picture."""
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(at(u * w, v * h, lift)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index = PAPER
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        u, v = cut[0] + (cut[2] - cut[0]) * u, cut[1] + (cut[3] - cut[1]) * v
        l[lay].uv = (rect[0] + 2 + (rect[2] - 4) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 2 - (rect[3] - 4) * v) / SHEET[1]


def picture(bm, m, rect, w, mat=None, mount=.0):
    """A picture on the wall, in a frame with its four corner clips: nothing falls off a wall of a ship. m: its middle."""
    h = w * rect[3] / rect[2]
    W, V, mat = w + 2 * mount, h + 2 * mount, WOOD if mat is None else mat
    at = flat_at(m @ T3(-W / 2, -V / 2))
    loft(bm, [kit.ring_of(at, 0, W, 0, V, g, l, .003, m=1) for g, l in ((.024, -.004), (.024, .020), (.021, .024), (.006, .024), (.001, .020), (0, .014), (0, .006))], mat, cap=False)
    if mount:
        rounded(bm, m @ T3(0, 0, .005), (W, V, .006), kit.PEARL, .001, 1)
    page(bm, flat_at(m @ T3(-w / 2, -h / 2)), w, h, rect, .0098 if mount else .0100)
    for x in (-1, 1):
        for y in (-1, 1):
            rounded(bm, m @ T3(x * (W / 2 + .010), y * (V / 2 + .010), .024) @ kit.RZ(45 * x * y), (.040, .010, .005), kit.BRONZE, .002, 2)


def pinned(bm, m, rect, w, cut=(0, 0, 1, 1), turn=0.0, mat=None):
    """Paper held by two small magnets. m: its middle on the surface."""
    h = w * rect[3] * (cut[3] - cut[1]) / (rect[2] * (cut[2] - cut[0]))
    q = m @ kit.RZ(turn)
    rounded(bm, q @ T3(0, 0, .0012), (w, h, .0014), kit.PEARL, .0004, 1)
    page(bm, flat_at(q @ T3(-w / 2 + .002, -h / 2 + .002)), w - .004, h - .004, rect, .0030, cut)
    for s in (1, -1):
        revolve(bm, [(.0085, .002), (.0085, .0065), (.0070, .0082), (0, .0082)], kit.BRONZE if mat is None else mat, q @ T3(s * (w / 2 - .018), h / 2 - .014), 20, closed=False)


W_IN, H_IN, SILL = 1.16, 1.26, .97               # a window on the side of the room
W_OUT, H_OUT, LOW_OUT = 1.055, 1.155, 1.022      # and at the hull, whose opening it overlaps by 2 cm


def hull(ship_at, side, P, Q):
    """The ship's four windows that look into a quarters, as (place on the room's wall from P to Q, frame on the floor where the hull's opening begins).
    side: 1 to port, -1 to starboard. Angles from the bow as in build_ship_heart.py; each opening there is 1.10 m wide, 1.00 to 2.20 m over the floor."""
    out, P, Q = [], Vector(P), Vector(Q)
    C = Vector((0, -73.8)) - ship_at.xy
    n = Vector((Q.y - P.y, P.x - Q.x))
    for a in (47.5, 51.0, 54.5, 58.0):
        d = Vector((side * math.sin(math.radians(a)), -math.cos(math.radians(a))))
        p, q = C + d * ((P - C).dot(n) / d.dot(n)), C + d * 32.46
        out.append(((p.x, p.y), T3(q.x, q.y) @ kit.RZ(math.degrees(math.atan2(-d.x, d.y)))))
    return out


def ports(S, spots):
    """The deep windows with their blinds, from the room's wall to the hull. Shutters_Close lowers Shutter_nn between the two panes of each."""
    b = bmesh.new()
    for k, ((x, y), G) in enumerate(spots, 1):
        F = S.at(x, y)
        near, far = flat_at(F @ facing((0, 0, 0), -Y) @ T3(-W_IN / 2, SILL)), flat_at(G @ facing((0, 0, 0), -Y) @ T3(-W_OUT / 2, LOW_OUT))
        inner = lambda g, l: kit.ring_of(near, 0, W_IN, 0, H_IN, g, l, .18, 10, 1)     # noqa: E731
        outer = lambda g, l: kit.ring_of(far, 0, W_OUT, 0, H_OUT, g, l, .18, 10, 1)     # noqa: E731
        loft(b, [inner(g, l) for g, l in ((.115, -.012), (.115, .038), (.111, .045), (.104, .048), (.030, .048), (.026, .058), (.020, .062), (.006, .062), (0, .056), (0, -.030))] + [outer(g, l) for g, l in ((0, .335), (0, .325), (0, 0), (.10, 0))],
             lambda i, _: kit.BRONZE if 3 < i < 8 else kit.PALE if i == 9 else kit.DARK if i == 10 else kit.SHADE, cap=False)
        for l in (.290, .045):                   # two panes, so that either can fail
            loft(b, [outer(g, l + q) for g, q in ((.002, .022), (-.026, .022), (-.030, .018), (-.030, -.018), (-.026, -.022), (.002, -.022))], kit.DARK, cap=False)
            b.faces.new([b.verts.new(p) for p in outer(-.024, l)]).material_index = kit.GLASS
        rounded(b, F @ T3(0, -.075, SILL - .135), (W_IN + .20, .15, .026), WOOD, .010, 3)         # a sill for an elbow or a cup
        for s in (1, -1):
            sweep(b, smooth([F @ Vector(q) for q in ((s * .44, -.006, SILL - .215), (s * .44, -.05, SILL - .205), (s * .44, -.115, SILL - .150))], 4), .008, kit.BRONZE, 12)
        top, h, n = LOW_OUT + H_OUT - .030, H_OUT - .060, 13
        p = pivot(f"Shutter_{k:02d}", (G @ T3(0, -.168, top)).translation, rot=G.to_euler())
        d = bmesh.new()
        for j in range(n):
            rounded(d, T3(0, 0, -(j + .5) * h / n) @ Matrix.Rotation(.42, 4, "X"), (W_OUT - .035, .010, h / n * 1.06), kit.PEARL, .003, 1)
        finish(d, p.name + "_Slats", p)
        rounded(b, G @ T3(0, -.168, top), (W_OUT - .020, .060, .034), kit.SHADE, .006, 2)
        p.scale = (1, 1, .02)
        clip("Shutters_Close", p, "scale", [(1, (1, 1, .02)), (36, (1, 1, 1))])
    finish(b, "Windows")


def openings(spots):
    return [dict(at=p, w=W_IN + .04, z0=.938, z1=SILL + H_IN + .02) for p, _ in spots]


def rail(bm, S, x0, y0, x1, y1, z=.99, d=.085):
    """A grip rail along a wall, from one place to another, whose ends turn back into the wall."""
    F, G = S.at(x0, y0), S.at(x1, y1)
    p, q = F.translation + Z * z, G.translation + Z * z
    n, t = -(F.to_3x3() @ Y), (q - p).normalized()
    sweep(bm, smooth([p + n * .004, p + n * d * .6 + t * .004, p + n * d + t * .045, *(p.lerp(q, k) + n * d for k in (.25, .5, .75)), q + n * d - t * .045, q + n * d * .6 - t * .004, q + n * .004], 5), .017, WOOD, 20)
    for e in (p, q):
        revolve(bm, [(.034, .001), (.034, .005), (.028, .010), (.018, .010)], kit.BRONZE, facing(e + n * .001, n), 28, closed=False)
    for k in range(1, max(2, round((q - p).length / .9))):
        m = p.lerp(q, k / max(2, round((q - p).length / .9)))
        sweep(bm, smooth([m + n * u + Z * v for u, v in ((.002, -.075), (.035, -.073), (.068, -.056), (d, -.012))], 4), .0070, kit.BRONZE, 12)


def books(bm, m, width, seed, deep=.16, high=(.17, .235)):
    """A row of books that stand on m (X along the shelf, Y up, Z out), some of them leaning, with a strap across."""
    r, u, hues = random.Random(seed), -width / 2, (kit.BLUE, kit.UMBER, kit.DARK, kit.GREY, kit.PALE, LEATHER, kit.SHADE, kit.BLUE)
    while u < width / 2 - .05:
        w, h, d = r.uniform(.016, .046), r.uniform(*high), deep * r.uniform(.78, 1)
        q = m @ T3(u + w / 2, h / 2 + .001, d / 2)
        if r.random() < .10:
            q = m @ T3(u + w / 2 + h * .10, h / 2 + .003, d / 2) @ Matrix.Rotation(-.20, 4, "Z")
            u += h * .20
        k = hues[r.randrange(len(hues))]
        for s in (1, -1):
            rounded(bm, q @ T3(s * (w / 2 - .0012), 0, 0), (.0024, h, d), k, .0008, 1)
        rounded(bm, q @ T3(0, 0, d / 2 - .0015), (w, h, .0040), k, .0016, 2)
        rounded(bm, q @ T3(0, 0, -.004), (w - .004, h - .007, d - .008), kit.PEARL, .0006, 1)
        if w > .024:
            for v in (.30, .34, -.34):
                rounded(bm, q @ T3(0, v * h, d / 2 + .0005), (w - .003, .0028, .0020), kit.BRONZE, .0005, 1)
        u += w + .0012
    sweep(bm, smooth([m @ Vector(p) for p in ((-width / 2 - .012, .075, .004), (-width / 2 - .004, .075, deep + .010), (width / 2 + .004, .075, deep + .010), (width / 2 + .012, .075, .004))], 3), .0032, kit.DARK, 8)


def cup(bm, m, mat, full=True):
    revolve(bm, [(0, .001), (.027, .001), (.031, .004), (.037, .030), (.039, .082), (.0375, .084), (.0350, .080), (.033, .030), (.028, .012), (0, .010)], mat, m, 40, closed=False)
    sweep(bm, smooth([m @ Vector(q) for q in ((.037, 0, .070), (.056, 0, .070), (.063, 0, .050), (.055, 0, .030), (.0355, 0, .026))], 5), .0042, mat, 12)
    if full:
        revolve(bm, [(.0352, .060), (0, .0601)], kit.BLUE, m, 40, closed=False)


def wash(bm, m, mirror=True):
    """A basin with a mirror over it. m: wall frame on the floor."""
    rounded(bm, m @ T3(0, -.24, .60), (.66, .44, .42), kit.BLUE, .016, 3)
    for s in (1, -1):
        kit.plate(bm, flat_at(m @ facing((s * .160, -.460, .60), -Y) @ T3(-.148, -.18)), .296, .36, kit.BLUE, .010, .014)
    hole = [(.20 * math.cos(a), -.23 + .135 * math.sin(a)) for a in np.linspace(0, math.tau, 48, endpoint=False)]
    kit.slab(bm, m @ T3(0, -.245, .845), .72, .49, .030, kit.PEARL, .04, [[(x, y + .245) for x, y in hole]], step=.12)
    revolve(bm, [(.205, .846), (.200, .849), (.192, .843), (.150, .765), (.08, .735), (.022, .728), (.020, .722), (0, .722)], [kit.PEARL] * 5 + [kit.BRONZE] * 2, m @ T3(0, -.23) @ Matrix.Diagonal((1, .675, 1, 1)), 48, closed=False)
    sweep(bm, smooth([m @ Vector(q) for q in ((0, -.045, .845), (0, -.045, .97), (0, -.085, 1.015), (0, -.150, 1.005), (0, -.165, .975))], 6), .011, kit.BRONZE, 18)
    for s in (1, -1):
        revolve(bm, [(.017, .845), (.017, .870), (.022, .874), (.022, .890), (.018, .895), (0, .895)], kit.BRONZE, m @ T3(s * .095, -.055), 28, closed=False)
    for k, (x, c) in enumerate(((-.27, kit.TEAL), (-.215, kit.PEARL))):
        revolve(bm, [(0, .846), (.022, .846), (.024, .850), (.024, .945), (.018, .955), (.009, .957), (.009, .975), (0, .975)], [c] * 4 + [kit.DARK] * 3, m @ T3(x, -.10), 28, closed=False)
    q = m @ T3(.27, -.10, .846)                  # a mug with two toothbrushes
    revolve(bm, [(0, .001), (.030, .001), (.033, .005), (.033, .085), (.031, .086), (.030, .010), (0, .009)], kit.BLANKET, q, 32, closed=False)
    for a, c in ((.5, kit.RED), (2.4, kit.BLUE)):
        d = Vector((math.cos(a) * .25, math.sin(a) * .25, 1)).normalized()
        p = q @ Vector((-.014 * math.cos(a), -.014 * math.sin(a), .012))
        d = q.to_3x3() @ d
        sweep(bm, [p, p + d * .155], .0034, c, 10)
        rounded(bm, facing(p + d * .150, d, X) @ T3(.005, 0, 0), (.012, .010, .024), kit.PEARL, .002, 2)
    if mirror:
        g = m @ facing((0, 0, 1.52), -Y)
        at = flat_at(g @ T3(-.29, -.38))
        loft(bm, [kit.ring_of(at, 0, .58, 0, .76, r_, l, .05) for r_, l in ((.018, -.004), (.018, .022), (.014, .027), (.004, .027), (0, .022), (0, .012))], WOOD, cap=False)
        kit.field(bm, at, kit.ring_of(lambda u, v, l: (u, v), 0, .58, 0, .76, 0, 0, .05), MIRROR, .0125, (), .4)
        rounded(bm, g @ T3(0, .455, .050), (.50, .030, .034), kit.BRONZE, .010, 3)
        rounded(bm, g @ T3(0, .440, .050), (.46, .008, .022), kit.LIT, .003)


def privy(bm, m):
    """A toilet against a low wall. m: wall frame on the floor."""
    rounded(bm, m @ T3(0, -.09, .55), (.60, .18, 1.10), kit.PALE, .014, 3)
    rounded(bm, m @ T3(0, -.095, 1.112), (.62, .21, .028), WOOD, .010, 3)
    c = m @ T3(0, -.42)
    revolve(bm, [(0, .02), (.105, .02), (.115, .05), (.120, .16), (.165, .30), (.190, .385), (.192, .402), (.180, .410), (.150, .408), (.135, .395), (.110, .29), (.06, .24), (0, .235)], kit.PEARL, c, 56, closed=False)
    revolve(bm, [(0, .414), (.180, .414), (.190, .420), (.190, .430), (.180, .438), (0, .440)], kit.PEARL, c, 56, closed=False)
    kit.button(bm, m @ facing((.20, -.180, .92), -Y), .016, kit.FIELD)
    sweep(bm, smooth([m @ Vector(q) for q in ((-.24, -.178, .80), (-.24, -.235, .80), (-.17, -.235, .80), (-.10, -.235, .80))], 5), .0062, kit.BRONZE, 12)
    revolve(bm, [(.020, -.055), (.050, -.055), (.050, .055), (.020, .055)], kit.PEARL, m @ T3(-.16, -.235, .785) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 36)


def shower(bm, m, w=.92, d=.92):
    """A shower in a corner behind curved glass. m: wall frame on the floor, its middle at the back."""
    kit.slab(bm, m @ T3(0, -d / 2, .060), w, d, .060, kit.PEARL, .05, edge=.012, back=False)
    for k in range(7):
        rounded(bm, m @ T3(0, -d / 2 + (k - 3) * .05, .0610), (.34 - .03 * abs(k - 3), .012, .004), kit.DARK, .001, 1)
    rounded(bm, m @ T3(0, -.012, 1.10), (w, .024, 2.08), kit.TEAL, .004)
    for z in np.arange(.30, 2.1, .30):
        rounded(bm, m @ T3(0, -.0245, z), (w - .02, .003, .005), kit.PEARL, .001, 1)
    sweep(bm, smooth([m @ Vector(q) for q in ((.22, -.03, 1.00), (.22, -.06, 1.05), (.22, -.06, 1.90), (.22, -.10, 2.02), (.22, -.24, 2.03))], 5), .011, kit.BRONZE, 16)
    revolve(bm, [(0, .030), (.016, .028), (.085, .010), (.090, .004), (.088, 0), (0, 0)], kit.BRONZE, m @ T3(.22, -.26, 2.000), 48, closed=False)
    revolve(bm, [(.034, .0), (.034, .012), (.026, .016), (.024, .045), (0, .047)], kit.BRONZE, m @ facing((.22, -.024, 1.16), -Y), 36, closed=False)
    for s in (1, -1):
        rounded(bm, m @ T3(s * (w / 4 + .02), -d + .03 - .03 * (s > 0), 1.08), (w / 2 + .02, .012, 2.00), kit.GLASS, .003, 1)
        for z in (.085, 2.075):
            rounded(bm, m @ T3(s * (w / 4 + .02), -d + .03 - .03 * (s > 0), z), (w / 2 + .03, .026, .030), kit.BRONZE, .007, 3)
    sweep(bm, [m @ Vector((-.01, -d - .012, z)) for z in (.90, 1.02, 1.14, 1.26)], .009, kit.BRONZE, 14)


def violin(bm, m):
    """A violin in its bracket on the wall. m: the middle of its body on the wall, Z out, Y up."""
    keys = [(0, .180), (.040, .178), (.072, .160), (.083, .128), (.076, .098), (.066, .080), (.055, .062), (.053, .035), (.056, .008), (.072, -.010), (.076, -.020), (.092, -.045), (.102, -.085), (.098, -.125), (.078, -.158), (.045, -.174), (0, -.177)]
    half = [Vector(q) for q in smooth([Vector((*q, 0)) for q in keys], 5)]
    ring = [(q.x, q.y) for q in half] + [(-q.x, q.y) for q in half[-2:0:-1]]
    c = lambda x, y, k: m @ Vector((x * k, y * k, 0))     # noqa: E731
    up = m.to_3x3() @ Z
    rows = [(.0, .030), (.97, .030), (1.0, .034), (1.0, .037), (.965, .040), (.965, .066), (1.0, .069), (1.0, .072), (.96, .076), (.80, .080), (.50, .084), (.20, .0855), (.0, .086)]
    loft(bm, [[c(x, y, max(k, .002)) + up * z for x, y in ring] for k, z in rows], lambda i, k: kit.BLUE if i == 4 else WOOD, cap=False)
    for s in (1, -1):                            # the two openings of its voice
        sweep(bm, smooth([m @ Vector((s * u, v, .0835)) for u, v in ((.030, .030), (.040, .026), (.039, .004), (.047, -.022), (.058, -.028))], 6), .0026, kit.DARK, 8)
    loft(bm, [[m @ Vector((x * w, y, z0 + z)) for x, z in ((-1, 0), (1, 0), (1, .008), (.5, .011), (-.5, .011), (-1, .008))] for y, w, z0 in ((.005, .0205, .098), (.10, .017, .096), (.275, .0125, .088))], kit.DARK)
    loft(bm, [[m @ Vector((.0125 * k_ * math.cos(a), y, z + .012 * math.sin(a))) for a in np.linspace(math.pi, math.tau, 14)] + [m @ Vector((.0125 * k_, y, z + .006)), m @ Vector((-.0125 * k_, y, z + .006))] for y, k_, z in ((.170, 1.5, .078), (.190, 1.15, .082), (.275, 1, .083), (.300, .95, .080), (.345, .8, .070))], WOOD)
    sweep(bm, smooth([m @ Vector((0, .345 + .014 * math.sin(a) * (1 - a / 9), .060 + .014 * math.cos(a) * (1 - a / 9))) for a in np.linspace(0, 7.5, 16)], 3), .0070, WOOD, 12)
    for k in range(4):
        s = 1 if k % 2 else -1
        sweep(bm, [m @ Vector((s * .004, .302 + .011 * k, .074)), m @ Vector((s * .036, .302 + .011 * k, .074))], .0028, kit.DARK, 10)
        rounded(bm, m @ T3(s * .041, .302 + .011 * k, .074), (.014, .009, .005), kit.DARK, .002, 2)
        u = (k - 1.5) * .0052
        sweep(bm, [m @ Vector((u * .8, .290, .1005)), m @ Vector((u * 2.0, -.030, .1155)), m @ Vector((u * 1.3, -.085, .104))], .0005, kit.BRONZE, 5)
    rounded(bm, m @ T3(0, -.030, .100), (.042, .004, .030), WOOD, .0015, 2)
    loft(bm, [[m @ Vector((x * w, y, z)) for x, z in ((-1, .098), (1, .098), (1, .104), (-1, .104))] for y, w in ((-.080, .018), (-.172, .010))], kit.DARK)
    revolve(bm, [(0, .0), (.030, .0), (.034, .004), (.030, .010), (0, .012)], kit.DARK, m @ T3(-.055, -.150, .078), 32, closed=False)
    for s in (1, -1):                            # the bracket, and its bow beside it
        sweep(bm, smooth([m @ Vector(q) for q in ((s * .030, .225, -.002), (s * .030, .225, .060), (s * .024, .225, .104))], 4), .006, kit.BRONZE, 12)
        sweep(bm, smooth([m @ Vector(q) for q in ((s * .050, -.205, -.002), (s * .050, -.190, .040), (s * .050, -.180, .088))], 4), .006, kit.BRONZE, 12)
    bow = [m @ Vector((.165 + .010 * math.sin(math.pi * t), -.30 + .72 * t, .040)) for t in np.linspace(0, 1, 24)]
    sweep(bm, bow, .0036, WOOD, 10)
    sweep(bm, [bow[1] + up * .014, bow[-1] + up * .012], .0012, kit.PEARL, 6)
    rounded(bm, m @ T3(.166, -.275, .047), (.008, .040, .018), kit.DARK, .002, 2)
    rounded(bm, m @ T3(.165, .417, .046), (.006, .010, .016), kit.PEARL, .002, 2)
    for t in (.15, .85):
        rounded(bm, m @ T3(.165 + .010 * math.sin(math.pi * t), -.30 + .72 * t, .020), (.020, .016, .044), kit.BRONZE, .004, 2)


def lights(S, spots, ceiling=1.75, strip=100):
    """The lamps that both quarters have: as in the hallways, a little warmer and softer."""
    kit.ceiling(lamps, "Room_Walls", "Ceiling", S, ceiling)
    for o in root.children_recursive:
        if o.name.startswith("Lamp_Ceiling"):
            o.data.color = (1, .96, .90)
    kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", strip, 10.5, shell=S, color=WARM, alert="dim")
    kit.strips(lamps, "Room_Walls", "Cove", "Signal light", 12, 10, color=(.45, .65, 1), alert="red")
    for p, to, w, *low in spots:
        d = (to - p).normalized()
        lamps.add("Work", room_lamps.Patch(*(np.array(v) for v in ([p], [d], [.011])), "Downlights/Cabin light"), w, color=HOME if low else WARM, shape="disc", toward=d, sizes=(.12, .12), cone=76)


# ================================================================ what is built into the ship
def latch(b, q):
    """A sunk latch, which holds when the ship has no weight, on a plate that hands have polished."""
    with kit.layers.on(b):
        rounded(b, q @ T3(0, 0, .0012), (.082, .250, .0030), kit.SHADE, .0014, 2)
    with kit.layers.on(b):
        kit.framed(b, flat_at(q @ T3(-.022, -.085, .0030)), .044, .17, r=.018, rim=.006, high=.005, fill=kit.DARK, bend=1, mat=kit.BRONZE)
    sweep(b, [q @ Vector(v) for v in ((0, -.055, .004), (0, -.050, .017), (0, .050, .017), (0, .055, .004))], .005, kit.BRONZE, 10)


def front(b, m, W, V, kind, side=1, number=None):
    """The front of a cabinet: a plate with rounded corners, a raised panel, an air outlet, a latch and a label. m: its middle, Z out.
    Kinds: door, drawer, blue (a drawer), bronze and wood (either, by their shape), flat (neither: a cover)."""
    mat = {"blue": kit.BLUE, "bronze": kit.BRONZE, "wood": WOOD}.get(kind, kit.PALE)
    pulled = kind in ("drawer", "blue") or (kind in ("bronze", "wood") and V < W)
    kit.plate(b, flat_at(m @ T3(-W / 2 + .004, -V / 2 + .004)), W - .008, V - .008, mat, .014, min(.045, V * .18), pull=False)
    inset = {"blue": kit.BLUE, "wood": WOOD, "bronze": kit.BRONZE}.get(kind, kit.PEARL)
    if pulled:                                   # a hand goes under the lip along its top
        q = m @ T3(0, V / 2 - .070, .014)
        long_ = min(W * .55, .46)
        with kit.layers.on(b):
            rounded(b, q @ T3(0, 0, .0005), (long_ + .050, .070, .0030), kit.SHADE, .0014, 2)
        with kit.layers.on(b):
            kit.framed(b, flat_at(q @ T3(-long_ / 2, -.021, .0020)), long_, .042, r=.019, rim=.006, high=.004, fill=kit.DARK, bend=1, mat=kit.BRONZE)
        rounded(b, q @ T3(0, .012, .012), (long_ - .030, .012, .016), kit.BRONZE, .005, 3)
        if V > .30:
            rounded(b, m @ T3(0, -.040, .0155), (W - .11, V - .215, .010), inset, .0045, 3)
    elif kind != "flat":
        latch(b, m @ T3(side * (W / 2 - .062), 0 if V < 1.1 else -V * .06, .0140))
        x, w = -side * .050, W - .205            # the panel leaves a strip for the hand
        if V > 1.1:
            rounded(b, m @ T3(x, V * .155, .0155), (w, V * .56, .010), inset, .0045, 3)
            kit.vent(b, flat_at(m @ T3(x - w / 2 + .01, -V * .405, .0142)), w - .02, V * .115, 6)
            rounded(b, m @ T3(x, -V * .205, .0155), (w, V * .100, .010), inset, .0045, 3)
        else:
            rounded(b, m @ T3(x, 0, .0155), (w, V - .11, .010), inset, .0045, 3)
    else:
        rounded(b, m @ T3(0, 0, .0155), (W - .11, V - .11, .010), inset, .0045, 3)
    if number:
        kit.stencil(b, m @ T3(-side * .050 if not pulled else -W / 2 + .11, V / 2 - (.120 if not pulled else .070), .0215 if not pulled else .0165), number, .034)


def unit(b, F, w, h, deep, cells, foot=.09, name=None, back=None, number=None):
    """A wall of cabinets that grows out of the hull. F: wall frame on the floor, at its middle; the front looks along -Y.
    cells: (left, right, bottom, top, kind), from the middle of the unit and over the floor. foot=0: it hangs on the wall. Kinds as in front(), and open (a lit niche, lined with back)."""
    if foot:
        rounded(b, F @ T3(0, -(deep - .06) / 2, foot / 2), (w - .01, deep - .06, foot), kit.DARK, .004)
    rounded(b, F @ T3(0, -(deep + .010) / 2, h + .022), (w + .012, deep + .050, .044), kit.SHADE, .019, 5)
    for s in (1, -1):                            # its ends are panels too
        rounded(b, F @ T3(s * (w / 2 - .016), -(deep + .018) / 2, (foot + h) / 2), (.036, deep + .018, h - foot), kit.SHADE, .016, 4)
        if h > .8 and deep > .3:
            rounded(b, F @ T3(s * (w / 2 + .003), -deep / 2, h * .30), (.012, deep - .11, h * .36), kit.BLUE, .005, 3)
            rounded(b, F @ T3(s * (w / 2 + .003), -deep / 2, h * .73), (.012, deep - .11, h * .40), kit.PALE, .005, 3)
    count = 0
    for i, (u0, u1, z0, z1, kind) in enumerate(cells):
        c, z, W, V = (u0 + u1) / 2, (z0 + z1) / 2, u1 - u0, z1 - z0
        if kind == "open":
            t = .024
            for s in (1, -1):
                rounded(b, F @ T3(c + s * (W - t) / 2, -deep / 2, z), (t, deep - .004, V), kit.SHADE, .006, 2)
                rounded(b, F @ T3(c, -deep / 2, z + s * (V - t) / 2), (W - .01, deep - .006, t), kit.SHADE, .006, 2)
            rounded(b, F @ T3(c, -.012, z), (W - .02, .020, V - .02), kit.EDGE if back is None else back, .003)
            rounded(b, F @ T3(c, -deep + .060, z1 - t - .008), (W - .10, .022, .014), kit.LIT, .004)
            ring = lambda g, l: kit.ring_of(flat_at(F @ facing((c, -deep, z), -Y) @ T3(-W / 2, -V / 2)), 0, W, 0, V, g, l, .05)     # noqa: B023, E731
            loft(b, [ring(g, l) for g, l in ((-.006, -.010), (-.006, .010), (-.012, .016), (-.026, .016), (-.032, .010), (-.032, -.016))], kit.SHADE, cap=False)
            continue
        out = (0, .012, .005, .017)[(i * 7 + round(abs(c) * 10)) % 4]
        rounded(b, F @ T3(c, -(deep - .020 + out) / 2, z), (W - .004, deep - .020 + out, V - .004), kit.SHADE, .004)
        code = None
        if number and V > .5:
            count += 1
            code = number(count) if callable(number) else f"{number}-{count:02d}"
        front(b, F @ facing((c, -deep - out + .016, z), -Y), W, V, kind, 1 if (round(c * 10) % 2) else -1, code)
    if name:
        block("Collision_" + name, F @ T3(0, -deep / 2, h / 2), (w, deep, h))


def inside(F, u, z):
    """Where things stand in an open cell whose bottom is at z: X along the shelf, Y up, Z to the room."""
    return F @ facing((u, -.030, z + .024), -Y)


def bar(b, F, u0, u1, z, deep):
    """The bar that keeps things in a niche when the ship rolls."""
    sweep(b, [F @ Vector((u0 + .012, -deep + .030, z)), F @ Vector((u1 - .012, -deep + .030, z))], .0055, kit.BRONZE, 12)


def canopy(name, M, w, d, z=2.32, H=2.60, r=.16):
    """A lowered piece of ceiling over a place where people sit or sleep, with a line of light round its edge. M: its middle, on the floor."""
    b = bmesh.new()
    ring = lambda g, up: [M @ Vector((x, y, up)) for x, y in kit.flat_ring(w, d, r, g)]     # noqa: E731
    rows = [(0, H - .025, "PEARL"), (0, z + .030, "PEARL"), (-.012, z + .016, "PEARL"), (-.050, z + .016, "LIT"), (-.085, z + .016, "BRONZE"), (-.085, z + .004, "BRONZE"), (-.092, z, "BRONZE"), (-.104, z, "CEIL")]
    loft(b, [ring(g, up) for g, up, _ in rows], lambda i, k: getattr(kit, rows[i][2]), cap=False)
    kit.sheet(b, [tuple(p.xy) for p in ring(-.104, 0)], z, kit.CEIL, False)
    finish(b, name, recalc=False)
    block("Collision_" + name, M @ T3(0, 0, (z + H) / 2), (w, d, H - z))


def partition(b, name, p, q, H=2.60, window=None, high=None, thick=.10):
    """A wall inside a room, from p to q, with the ship's blue below and posts at both ends. window: bottom and top of a pane; high: how tall it is."""
    p, q = Vector((*p, 0)), Vector((*q, 0))
    d, top = q - p, (high or H - .006)
    w = d.length
    M = Matrix.Translation((p + q) / 2) @ kit.RZ(math.degrees(math.atan2(d.y, d.x)))
    bands = [(0, top)] if not window else [(0, window[0]), (window[1], top)]
    for z0, z1 in bands:
        rounded(b, M @ T3(0, 0, (z0 + z1) / 2), (w - .06, thick, z1 - z0), kit.PALE, .006)
    if window:
        z0, z1 = window
        rounded(b, M @ T3(0, 0, (z0 + z1) / 2), (w - .08, .020, z1 - z0 + .02), kit.GLASS, .002, 1)
        for s in (1, -1):
            for z in (z0 + .012, z1 - .012):
                rounded(b, M @ T3(0, s * .030, z), (w - .07, .030, .036), kit.BRONZE, .008, 3)
    for s in (1, -1):
        rounded(b, M @ T3(0, s * (thick / 2), .50), (w - .09, .014, .80), kit.BLUE, .004)
        rounded(b, M @ T3(0, s * (thick / 2 + .002), .918), (w - .08, .022, .030), kit.BRONZE, .007, 3)
        rounded(b, M @ T3(0, s * (thick / 2 + .001), .050), (w - .08, .022, .10), kit.DARK, .004)
        rounded(b, M @ T3(s * (w / 2 - .035), 0, top / 2), (.085, thick + .060, top), kit.SHADE, .014, 4)
    if high:
        rounded(b, M @ T3(0, 0, top), (w + .02, thick + .075, .040), kit.SHADE, .012, 3)
    block(f"Collision_{name}", M @ T3(0, 0, top / 2), (w, thick + .05, top))
    return M


def carpet(b, outline):
    """Carpet over a whole place, with a flat bronze strip where it ends."""
    p = [Vector((*q, 0)) for q in outline]
    if sum(a.x * c.y - c.x * a.y for a, c in zip(p, p[1:] + p[:1])) < 0:
        p.reverse()

    def ring(g, z):
        out = []
        for i, q in enumerate(p):
            d0, d1 = (q - p[i - 1]).normalized(), (p[(i + 1) % len(p)] - q).normalized()
            n0, n1 = Vector((d0.y, -d0.x, 0)), Vector((d1.y, -d1.x, 0))
            out.append(q + (n0 + n1) * (g / (1 + n0.dot(n1))) + Z * z)
        return out
    loft(b, [ring(g, z) for g, z in ((.020, -.002), (.018, .0040), (.002, .0058), (0, .0040))], kit.BRONZE, cap=False)
    kit.sheet(b, [tuple(q.xy) for q in ring(0, 0)], .0048, kit.INLAY)


# ================================================================ what people brought with them, held so that it stays where it is
def ship_model(b, m, k=1 / 1200):
    """The Common Resolve with half open petals, carved, cast and painted by hand, 20 cm long. Its bow lies along +X of m. Measures in meters of the real ship, y from bow to stern."""
    P = m @ Matrix.Scale(k, 4) @ Matrix(((0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))           # the ship's own axes: bow -Y, up +Z
    box = lambda at, x, y, z, c: loft(b, [[at @ Vector((u * x / 2, v * y / 2, w * z / 2)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w in (-1, 1)], c)     # noqa: E731
    axis = P @ Matrix.Rotation(math.radians(90), 4, "X")            # what is round runs along the ship: z of a profile is toward the bow
    pearl, dark, blue, bronze, had = kit.PEARL, kit.SHADE, kit.BLUE, kit.BRONZE, set(b.faces)
    hull, paint = [(0, 36), (9, 38)], [dark]                        # a sphere with its rows of windows, and the bridge before it
    for j, a in enumerate(np.radians(np.linspace(17, 154.9, 46))):
        hull.append((33 * math.sin(a), 74 - 33 * math.cos(a)))
        paint.append(dark if j % 4 == 2 and 8 < j < 42 else blue if 2 < j < 7 else pearl)
    hull += [(15, 105), (15, 107), (14, 108), (14, 111), (13.6, 112), (13.3, 114.4), (12.6, 116), (9, 119), (4, 120.8), (0, 121)]
    paint += [blue, blue, pearl, pearl, pearl, kit.DARK, pearl, pearl, pearl, pearl]
    revolve(b, hull, paint, axis, 44, closed=False)
    revolve(b, [(0, -10), (5.5, -10), (5.5, 42), (0, 42)], dark, axis, 20, closed=False)
    hinge = Vector((38.5, -55.8, 0))            # the petals stand 20 degrees open
    outer = [hinge + Vector(p) for p in smooth([kit.RZ(-32).to_3x3() @ (Vector((x / .866, y, 0)) - hinge) for x, y in ((40, -59), (50, -66), (57.5, -75), (61.8, -83), (63.6, -91), (63.4, -99), (61, -108))], 3)]
    for q in range(6):
        R = P @ Matrix.Rotation(math.radians(60 * q + 90), 4, "Y")
        rows, n = [], len(outer)
        for i, p in enumerate(outer):
            along = (outer[min(i + 1, n - 1)] - outer[max(i - 1, 0)]).normalized()
            out, half = Vector((-along.y, along.x, 0)), 17.6 * math.sin(math.radians(40 + 108 * i / (n - 1)))
            out = out if out.x > 0 else -out
            at = lambda v, t: R @ (p - out * (37 - math.sqrt(37 ** 2 - (half * v) ** 2) + t) + Z * half * v)     # noqa: E731
            rows.append([at(v, 0) for v in np.linspace(-1, 1, 11)] + [at(v, 2.2) for v in np.linspace(1, -1, 11)])
        loft(b, rows, lambda i, c, n=n: (blue if i > n - 5 or c in (4, 5) and i > n - 9 else pearl) if c < 10 else dark)
        for s in (1, -1):                        # the two arms that hold it
            sweep(b, [R @ Vector((20, -49, 5 * s)), R @ Vector((37, -51, 5 * s)), R @ (outer[1] + Vector((-2, 0, 5 * s)))], 1.3 * k, dark, 8)
        T = P @ Matrix.Rotation(math.radians(60 * q), 4, "Y") @ T3(19, 0, 0) @ Matrix.Rotation(math.radians(90), 4, "X")           # a tank
        revolve(b, [(0, -6), (4, -5.4), (7.3, -3.4), (9, 0), (9.3, 3), (9.3, 7), (9.3, 8.4), (9.3, 13.6), (9.3, 15), (9.3, 19), (9, 22), (7.3, 25.4), (4, 27.4), (0, 28)],
                [pearl] * 5 + [dark] + [pearl] + [dark] + [pearl] * 5, T, 18, closed=False)
    ring8 = lambda y, r: [P @ Vector((r / math.cos(math.pi / 8) * math.cos(a), y, r / math.cos(math.pi / 8) * math.sin(a))) for a in np.radians(np.arange(22.5, 360, 45))]     # noqa: E731
    loft(b, [ring8(y, r) for y, r in ((8, 12), (14, 15), (21, 22), (23, 22.5), (64, 22.5), (66, 22), (76, 14))], lambda i, c: blue if i in (1, 5) or c % 2 == 0 and 1 < i < 5 else pearl)
    for a in range(0, 360, 90):                  # its four flat sides: a radiator, and hatches
        F = P @ Matrix.Rotation(math.radians(a), 4, "Y") @ T3(22.4, 43.5, 0)
        for y, w, c in ((-11, 12, bronze if a % 180 else dark), (6, 14, dark)):
            box(F @ T3(0, y, 0), 1.8, w, 12, c)
    revolve(b, [(0, -116), (4.5, -116), (4.5, -74), (0, -74)], blue, axis, 20, closed=False)           # the coil
    for j in range(7):
        revolve(b, [(7.5, -80 - 5.6 * j), (11.2, -80 - 5.6 * j), (11.2, -82.6 - 5.6 * j), (7.5, -82.6 - 5.6 * j)], bronze, axis, 32)
    revolve(b, [(0, -117), (12.5, -117), (12.5, -120), (0, -120)], pearl, axis, 32, closed=False)
    for a in range(45, 360, 90):
        box(P @ Matrix.Rotation(math.radians(a), 4, "Y") @ T3(12.2, 96, 0), 2.2, 46, 2.6, pearl)
    lay = b.loops.layers.uv.verify()             # the grain of the paint is the model's, not the ship's
    for f in b.faces:
        if f not in had:
            for lo in f.loops:
                lo[lay].uv *= k


def hem(b, line, up=Z, ring=True, r=.0052):
    """The edge of a cloth, folded over and sewn: a soft roll along a line of (point, material). up: never along the line."""
    pts = [line[0]]
    for q in line[1:]:                           # a roll needs no point closer than its own width
        if (q[0] - pts[-1][0]).length > r * 1.6:
            pts.append(q)
    rows, n = [], len(pts)
    for i, (p, _) in enumerate(pts):
        t = (pts[(i + 1) % n if ring else min(i + 1, n - 1)][0] - pts[i - 1 if ring else max(i - 1, 0)][0]).normalized()
        o = t.cross(up).normalized()
        rows.append([p + (o * math.cos(a) + o.cross(t) * math.sin(a)) * r for a in np.linspace(0, math.tau, 6, endpoint=False)])
    loft(b, rows, lambda i, k: pts[i][1], ring=ring, cap=not ring)


def blanket(b, rows, mat):
    """A blanket over rows of points: woven wool with its edge folded over, one centimeter thick there. mat as in kit.cloth()."""
    rows = [[Vector(p) for p in r] for r in rows]
    kit.cloth(b, rows, .007, mat, .2)
    pick = mat if callable(mat) else lambda i, j: mat
    n, m = len(rows), len(rows[0])
    edge = [(0, j) for j in range(m)] + [(i, m - 1) for i in range(1, n - 1)] + [(n - 1, j) for j in range(m - 1, -1, -1)] + [(i, 0) for i in range(n - 2, 0, -1)]
    hem(b, [(rows[i][j], pick(min(i, n - 2), min(j, m - 2))) for i, j in edge])


def folded(b, m, w, d, layers, mat, pitch=.0115):
    """A folded blanket: one cloth that runs to and fro. m: the middle of its underside; w: along X, d: along Y."""
    line = []
    for k in range(layers):
        s, z, in_ = 1 if k % 2 else -1, (k + .5) * pitch, .004 * math.sin(k * 2.3)
        line += [(s * u * (w / 2 - .006 + in_), z + .0008 * math.sin(u * 9 + k)) for u in np.linspace(-1, 1, 10)]
        if k < layers - 1:
            line += [(s * (w / 2 - .006 + in_ + .006 * math.sin(a)), z + pitch / 2 * (1 - math.cos(a))) for a in np.linspace(0, math.pi, 7)[1:-1]]
    rows = [[m @ Vector((x, (v + .004 * math.sin(i * .21)) * d / 2, z + .0015 * math.sin(v * 5 + i * .1))) for v in np.linspace(-1, 1, 12)] for i, (x, z) in enumerate(line)]
    kit.cloth(b, rows, .008, mat, .2)
    side = m.to_3x3() @ Y
    for j in (0, -1):
        hem(b, [(r[j], mat) for r in rows], side, False)
    for r in (rows[0], rows[-1]):
        hem(b, [(p, mat) for p in r], m.to_3x3() @ Z, False)


def keepsake(b, m, kind):
    """One thing on a shelf. m: where it stands, X along the shelf, Y up, Z to the room."""
    up = m @ facing((0, 0, 0), Y, Z)             # a frame that stands on the shelf: Z up, Y into the wall is -Z of m
    rng = random.Random(kind)
    if kind in ("stone", "ore"):                 # picked up on a moon, held by three claws
        geo = bmesh.ops.create_icosphere(b, subdivisions=4, radius=1, matrix=up @ T3(0, 0, .058) @ Matrix.Diagonal((.060, .046, .044, 1)))
        for v in geo["verts"]:
            q = up.inverted() @ v.co
            v.co += (v.co - (up @ Vector((0, 0, .058)))) * (.13 * math.sin(q.x * 61 + 2) * math.sin(q.y * 73) + .10 * math.sin(q.z * 97 + q.x * 40) + .03 * math.sin(q.x * 310) * math.sin(q.z * 270))
        kit.paint(geo, kit.UMBER if kind == "stone" else kit.GREY)
        revolve(b, [(0, .001), (.044, .001), (.046, .004), (.044, .012), (0, .012)], kit.DARK, up, 40, closed=False)
        for k in range(3):
            a = math.tau * k / 3 + .5
            c = Vector((math.cos(a), math.sin(a), 0))
            sweep(b, smooth([up @ (c * r_ + Z * z) for r_, z in ((.036, .010), (.062, .030), (.064, .060), (.052, .084))], 4), .0026, kit.BRONZE, 8)
    elif kind == "sand":                         # sand from five shores
        rounded(b, up @ T3(0, 0, .012), (.235, .050, .024), WOOD, .005, 3)
        for k, c in enumerate((kit.UMBER, kit.PALE, kit.GREY, LEATHER, kit.SOFT)):
            q = up @ T3((k - 2) * .043, 0, .020)
            high = rng.uniform(.035, .062)
            revolve(b, [(0, .002), (.0125, .002), (.0125, high), (0, high + .002)], c, q, 24, closed=False)
            revolve(b, [(.0140, 0), (.0150, .004), (.0150, .078), (.0135, .080), (.0135, .004)], kit.GLASS, q, 24, closed=False)
            revolve(b, [(.0155, .076), (.0155, .090), (0, .091)], kit.BRONZE, q, 24, closed=False)
    elif kind == "compass":                      # an old instrument that found its way at sea
        rounded(b, up @ T3(0, 0, .018), (.130, .130, .036), WOOD, .007, 3)
        revolve(b, [(.056, .036), (.056, .048), (.050, .052), (.046, .050), (.046, .041), (0, .041)], [kit.BRONZE] * 4 + [kit.PALE], up, 48, closed=False)
        for a, c in ((.4, kit.RED), (.4 + math.pi, kit.DARK)):
            loft(b, [[up @ Vector((r_ * math.cos(a) + s * w * math.sin(a), r_ * math.sin(a) - s * w * math.cos(a), z)) for s, z in ((-1, .0425), (1, .0425), (1, .0435), (-1, .0435))] for r_, w in ((0, .006), (.038, .0006))], c)
    elif kind == "ship":                         # their own ship, built at this table in the evenings
        rounded(b, up @ T3(0, 0, .008), (.15, .060, .016), WOOD, .004, 3)
        sweep(b, [up @ Vector((-.036, 0, .012)), up @ Vector((-.036, 0, .100))], .0024, kit.BRONZE, 10)
        ship_model(b, up @ T3(0, 0, .108) @ kit.RZ(12) @ Matrix.Rotation(math.radians(-5), 4, "Y"))
    elif kind == "flute":                        # lies in two clips
        sweep(b, [m @ Vector((-.17, .022, .060)), m @ Vector((.17, .022, .060))], .0105, WOOD, 20)
        for u in (-.168, -.095, .060, .168):
            sweep(b, [m @ Vector((u - .005, .022, .060)), m @ Vector((u + .005, .022, .060))], .0120, kit.BRONZE, 20)
        for k in range(6):
            revolve(b, [(.0036, .0098), (.0030, .0108), (0, .0104)], kit.DARK, m @ facing((-.055 + .027 * k, .022, .060), Y, Z), 12, closed=False)
        for u in (-.12, .11):
            rounded(b, m @ T3(u, .010, .060), (.014, .020, .032), kit.DARK, .004, 2)
    elif kind == "tin":
        rounded(b, up @ T3(0, 0, .032), (.120, .078, .062), kit.GREY, .010, 4)
        rounded(b, up @ T3(0, 0, .060), (.124, .082, .012), kit.BRONZE, .005, 3)
    elif kind == "cup":                          # a closed cup in a ring
        revolve(b, [(0, .001), (.032, .001), (.036, .006), (.038, .090), (.040, .094), (.040, .106), (.034, .112), (.012, .113), (.010, .124), (0, .125)], [kit.DARK] * 4 + [kit.SHADE] * 5, up, 36, closed=False)
        revolve(b, [(.039, .040), (.045, .040), (.045, .054), (.039, .054)], kit.BRONZE, up, 36)
    elif kind == "ears":                         # for somebody who shares a room with eleven others
        sweep(b, smooth([m @ Vector(q) for q in ((-.070, .060, .050), (-.072, .120, .045), (-.040, .168, .040), (0, .178, .038), (.040, .168, .040), (.072, .120, .045), (.070, .060, .050))], 6), .0055, kit.DARK, 14)
        for s in (1, -1):
            revolve(b, [(0, -.014), (.030, -.014), (.036, -.008), (.036, .008), (.028, .014), (0, .014)], [kit.DARK] * 2 + [kit.BLUE] * 3, m @ facing((s * .066, .048, .050), X), 32, closed=False)
    elif kind == "photo":
        q = m @ facing((0, .078, .040), (0, .20, 1), Y)
        rounded(b, q @ T3(0, 0, -.004), (.118, .152, .010), WOOD, .003, 2)
        page(b, flat_at(q @ T3(-.049, -.0655)), .098, .131, FAMILY, .0022)
    elif kind == "box":                          # a board game that two people have been playing for a year
        rounded(b, up @ T3(0, 0, .014), (.150, .130, .028), WOOD, .004, 3)
        for k in range(36):
            x, y = (k % 6 - 2.5) * .021, (k // 6 - 2.5) * .019
            if (k % 6 + k // 6) % 2:
                rounded(b, up @ T3(x, y, .0288), (.0200, .0180, .0030), kit.PALE, .0006, 1)
        for k in rng.sample(range(36), 9):
            x, y = (k % 6 - 2.5) * .021, (k // 6 - 2.5) * .019
            revolve(b, [(.0070, .029), (.0070, .034), (.0035, .040), (.0050, .046), (.0025, .051), (0, .051)], kit.BRONZE if k % 2 else kit.DARK, up @ T3(x, y), 16, closed=False)


def medal(b, m):
    """A medal in its open case, where its owner put it: in a drawer. m: the middle of the case, Z up, Y away from the reader."""
    rounded(b, m @ T3(0, 0, .010), (.110, .150, .020), kit.DARK, .004, 3)
    rounded(b, m @ T3(0, 0, .0205), (.096, .136, .004), kit.BLUE, .0015, 2)
    rounded(b, m @ T3(0, .040, .0240), (.030, .056, .003), kit.PALE, .001, 1)
    for s in (1, -1):
        rounded(b, m @ T3(s * .009, .040, .0258), (.005, .054, .0016), kit.BLUE, .0005, 1)
    revolve(b, [(.0235, .0225), (.0250, .0245), (.0235, .0275), (.0205, .0285), (.0190, .0268), (0, .0268)], kit.BRONZE, m @ T3(0, -.018), 48, closed=False)
    for k in range(5):
        a = math.tau * k / 5 + math.pi / 2
        loft(b, [[m @ T3(0, -.018) @ Vector((r_ * math.cos(a) + s * w * math.sin(a), r_ * math.sin(a) - s * w * math.cos(a), z)) for s, z in ((-1, .0266), (0, .0290), (1, .0266))] for r_, w in ((.002, .0045), (.0165, .0004))], kit.BRONZE)


def settee(name, F, w, seats, deep=.74, back=.90, arms=(1, 1), marks=True):
    """A seat that is part of the wall: a cast foot, drawers, cushions held by straps, and a rail along its back. F: wall frame on the floor."""
    b = bmesh.new()
    rounded(b, F @ T3(0, -(deep - .09) / 2, .05), (w - .02, deep - .09, .10), kit.DARK, .004)
    rounded(b, F @ T3(0, -(deep - .02) / 2, .215), (w - .01, deep - .02, .240), kit.SHADE, .010, 3)
    rounded(b, F @ T3(0, -deep / 2, .348), (w, deep, .032), kit.PEARL, .012, 4)
    rounded(b, F @ T3(0, -.055, (.36 + back) / 2), (w - .004, .11, back - .36), kit.PALE, .012, 3)
    rounded(b, F @ T3(0, -.070, back), (w, .15, .030), kit.SHADE, .011, 4)
    for s, on in zip((-1, 1), arms):
        if on:
            rounded(b, F @ T3(s * (w / 2 - .04), -deep / 2 + .01, .46), (.08, deep - .03, .24), kit.PEARL, .020, 5)
            rounded(b, F @ T3(s * (w / 2 - .04), -deep / 2 + .01, .592), (.074, deep - .08, .020), kit.EDGE, .009, 3)
    in0, in1 = -w / 2 + (.085 if arms[0] else .01), w / 2 - (.085 if arms[1] else .01)
    step = (in1 - in0) / seats
    for k in range(seats):
        u = in0 + step * (k + .5)
        kit.plate(b, flat_at(F @ facing((u, -deep + .012, .215), -Y) @ T3(-step / 2 + .006, -.098)), step - .012, .196, kit.BLUE, .010, .016)
        with kit.layers.on(b):
            kit.cushion(b, F @ T3(u, -.12 - (deep - .13) / 2, .354), step - .008, deep - .14, .120, kit.CLOTH, .010, k + 11, 24, 22, .15, kit.BLUE)
        kit.cushion(b, F @ facing((u, -.155, .680), (0, -1, .14)) @ T3(0, 0, -.045), step - .010, .40, .115, kit.CLOTH, .012, k + 21, 24, 20, .18, kit.BLUE)
        for s in (1, -1):                        # a strap over every cushion
            rows = [[F @ Vector((u + s * step * .30 + .018 * v, y, z)) for v in (-1, 0, 1)] for y, z in ((-deep + .012, .372), (-deep + .006, .44), (-deep + .035, .490), (-deep * .55, .4945), (-.24, .492))]
            kit.cloth(b, rows, .003, kit.DARK, .3)
        if marks:
            kit.SEATS.append(((F @ T3(u, -deep * .55, 0)).translation, -(F.to_3x3() @ Y), None))
    sweep(b, smooth([F @ Vector(q) for q in ((in0 + .06, -.060, back + .012), (in0 + .07, -.075, back + .055), (in0 + .13, -.080, back + .070), (in1 - .13, -.080, back + .070), (in1 - .07, -.075, back + .055), (in1 - .06, -.060, back + .012))], 4), .011, kit.BRONZE, 14)
    finish(b, name)
    block("Collision_" + name, F @ T3(0, -deep / 2, .25), (w, deep, .50))
    block("Collision_" + name + "_Back", F @ T3(0, -.09, back / 2), (w, .18, back))


def plank(b, M, w, d=.40, name=None, marks=0):
    """A bench bolted to the deck in front of a table: two cast feet, cushions, and a bar to hook one's feet under."""
    for s in (1, -1):
        c = M @ T3(s * (w / 2 - .30))
        rounded(b, c @ T3(0, 0, .010), (.16, .32, .020), kit.DARK, .006)
        rounded(b, c @ T3(0, 0, .19), (.060, .22, .36), kit.SHADE, .018, 4)
        rounded(b, c @ T3(0, 0, .375), (.12, .34, .030), kit.SHADE, .010, 3)
        for x in (-.055, .055):
            for y in (-.13, .13):
                kit.fastener(b, c @ T3(x, y, .0198), .010)
    rounded(b, M @ T3(0, 0, .400), (w, d, .034), kit.PEARL, .014, 4)
    n = max(1, round(w / .62))
    for k in range(n):
        kit.cushion(b, M @ T3((k - (n - 1) / 2) * (w - .03) / n, 0, .404), (w - .05) / n, d - .03, .062, kit.CLOTH, .010, k + 31, 18, 14, .14, kit.BLUE)
    sweep(b, [M @ Vector((x, 0, .16)) for x in (-w / 2 + .30, w / 2 - .30)], .012, kit.BRONZE, 14)
    if name:
        block("Collision_" + name, M @ T3(0, 0, .24), (w, d, .48))
    for k in range(marks):
        kit.SEATS.append(((M @ T3((k - (marks - 1) / 2) * (w - .1) / marks, 0, 0)).translation, -(M.to_3x3() @ Y), None))


def board_(b, M, w, d, h=.74, feet=2, name=None, r=.10, top=None):
    """A table on cast feet, with a raised edge so that nothing slides off. M: its middle on the floor."""
    for k in range(feet):
        c = M @ T3((k - (feet - 1) / 2) * w * (.58 if feet < 3 else .36))
        rounded(b, c @ T3(0, 0, .011), (.34, .46 * min(1, d / .8), .022), kit.DARK, .010, 3)
        rounded(b, c @ T3(0, 0, h / 2), (.085, .24 * min(1, d / .8), h - .03), kit.SHADE, .030, 5)
        rounded(b, c @ T3(0, 0, h - .050), (.30, .44 * min(1, d / .8), .030), kit.SHADE, .012, 3)
        for x in (-.13, .13):
            for y in (-.17, .17):
                kit.fastener(b, c @ T3(x, y * min(1, d / .8), .0218), .011)
    ring = lambda g, z: [M @ Vector((x, y, z)) for x, y in kit.flat_ring(w, d, r, g)]     # noqa: E731
    loft(b, [ring(g, z) for g, z in ((-.05, h - .036), (-.006, h - .034), (0, h - .026), (0, h + .006), (-.004, h + .010), (-.014, h + .010), (-.018, h + .006), (-.019, h))], lambda i, k: kit.BRONZE if 2 < i < 7 else kit.SHADE, cap=False)
    kit.field(b, flat_at(M @ T3(0, 0, h)), kit.flat_ring(w, d, r, -.019), kit.EDGE if top is None else top, .0, (), .35)
    kit.field(b, flat_at(M @ T3(0, 0, h - .036)), kit.flat_ring(w, d, r, -.05), kit.SHADE, .0, (), .5)
    if name:
        block("Collision_" + name, M @ T3(0, 0, h / 2), (w, d, h + .01))


def worn(b):
    """The chair that somebody has sat in for years: its covers are leather now."""
    old, kit.CLOTH = kit.CLOTH, LEATHER
    chair(b)     # noqa: F821
    kit.CLOTH = old


def seat_turn(k, x, y, a, way, own=False):
    """One of the ship's own chairs, fixed to the deck. a: where its sitter looks, in degrees from +X; way: how far it turns to let somebody in."""
    hold = pivot(f"Chair_{k:02d}", (x, y, 0), rot=(0, 0, math.radians(a + 90)))
    kit.place(f"Chair_{k:02d}_Mesh", kit.again("Chair_Worn", worn) if own else kit.again("Chair", chair), Matrix(), hold)     # noqa: F821
    block(f"Collision_Chair_{k:02d}", T3(0, .03, .52), (.60, .58, 1.04), hold)
    a0 = math.radians(a + 90)
    clip(f"Seat_{k:02d}_Turn", hold, "rotation_euler", [(1, (0, 0, a0)), (30, (0, 0, a0 + math.radians(way)))])
    kit.SEATS.append(((x, y, 0), Vector((math.cos(a0 - math.pi / 2), math.sin(a0 - math.pi / 2), 0)), None))


def mask(b, m):
    """A breathing mask behind a clear cover, within reach of whoever sleeps here. m: its middle on the wall."""
    rounded(b, m @ T3(0, 0, .030), (.19, .17, .060), kit.PEARL, .014, 4)
    rounded(b, m @ T3(0, .060, .0615), (.15, .026, .005), kit.RED, .002, 2)
    kit.framed(b, flat_at(m @ T3(-.070, -.068, .0605)), .14, .108, r=.030, rim=.008, high=.006, fill=kit.TINT, bend=1, mat=kit.BRONZE)
    duty_kit.grab(b, [m @ Vector(q) for q in ((-.035, -.050, .066), (-.033, -.050, .084), (.033, -.050, .084), (.035, -.050, .066))], .005, kit.RED)


def intercom(b, m):
    """A speaker with a call button and a small screen. m: its middle on the wall."""
    rounded(b, m @ T3(0, 0, .010), (.16, .30, .022), kit.PEARL, .008, 3)
    shown(kit.middle, b, m @ T3(0, .070, .0205), .1225, .098, "room", r=.008, rim=.005, high=.004, mat=kit.BRONZE)
    kit.vent(b, flat_at(m @ T3(-.055, -.055, .0205)), .11, .055, 4)
    for k, c in enumerate((kit.FIELD, kit.PALE, kit.RED)):
        kit.button(b, m @ T3((k - 1) * .042, -.105, .0205), .012, c)


def suit():
    """The crew's pressure suit as it hangs ready, its arms down, without a head in it. Shared by every place that keeps one."""
    if "Suit" in kit.SHARED:
        return kit.SHARED["Suit"]
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "human_eva.glb"))
    new = [o for o in bpy.data.objects if o not in old]
    rig = next(o for o in new if o.type == "ARMATURE")
    rig.animation_data_clear()
    for tag, s in (("L", 1), ("R", -1)):
        bone = rig.pose.bones[f"upper_arm_{tag}"]
        rest = bone.bone.matrix_local.to_quaternion()
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = rest.inverted() @ Quaternion((0, 1, 0), math.radians(24 * s)) @ rest
    bpy.context.view_layer.update()
    graph, b, slots = bpy.context.evaluated_depsgraph_get(), bmesh.new(), []
    for o in new:
        if o.type == "MESH" and o.name.startswith("EvaSuit") and o.find_armature():
            ev = o.evaluated_get(graph)
            me = ev.to_mesh()
            me.transform(o.matrix_world)
            keep, n = [f.material_index for f in me.polygons], len(b.faces)
            b.from_mesh(me)
            b.faces.ensure_lookup_table()
            for k, f in enumerate(b.faces[n:]):
                m = o.data.materials[keep[k]]
                if m not in slots:
                    slots.append(m)
                f.material_index = slots.index(m)
            ev.to_mesh_clear()
    gone = [f for f in b.faces if slots[f.material_index].name.startswith(("Skin", "Hair", "human")) or (f.calc_center_median() - Vector((0, 0, 1.672))).length < .148]
    bmesh.ops.delete(b, geom=gone, context="FACES")
    b.normal_update()
    for word, by in (("light", .031), ("blue", .008)):
        for v, n in [(v, v.normal.copy()) for v in {v for f in b.faces if word in slots[f.material_index].name for v in f.verts}]:
            v.co += n * by
    me = bpy.data.meshes.new("SuitOnRack")
    b.to_mesh(me)
    b.free()
    for m in slots:
        if not m.name.startswith(("Suit", "Joint")):
            m.name = "Suit " + m.name.split(".")[0].split()[0].lower()
        me.materials.append(m)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    kit.SHARED["Suit"] = me
    return me


def suit_bay(b, name, F, w=.86, deep=.62, h=2.22):
    """Where a pressure suit hangs ready: a lit bay with a yoke, a clamp at the hips and a step. F: wall frame on the floor."""
    for s in (1, -1):
        rounded(b, F @ T3(s * (w / 2 - .020), -deep / 2, h / 2), (.040, deep, h), kit.SHADE, .010, 3)
    rounded(b, F @ T3(0, -deep / 2, h - .03), (w - .02, deep - .004, .060), kit.SHADE, .010, 3)
    rounded(b, F @ T3(0, -.012, h / 2), (w - .05, .020, h - .04), kit.EDGE, .003)
    rounded(b, F @ T3(0, -deep / 2, .045), (w - .05, deep - .02, .090), kit.DARK, .008)
    rounded(b, F @ T3(0, -deep + .080, h - .066), (w - .16, .030, .016), kit.LIT, .005)
    rounded(b, F @ T3(0, -.10, 1.30), (.30, .18, .060), kit.SHADE, .016, 3)
    sweep(b, smooth([F @ Vector(q) for q in ((-.23, -.05, 1.00), (-.25, -.30, 1.00), (-.20, -.47, 1.00), (.20, -.47, 1.00), (.25, -.30, 1.00), (.23, -.05, 1.00))], 5), .012, kit.BRONZE, 14)
    kit.place(name, suit(), F @ T3(0, -.30, .100))
    block("Collision_" + name, F @ T3(0, -deep / 2, h / 2), (w, deep, h))


def canopies():
    """The light of every lowered ceiling: one lamp for the line round its edge."""
    for o in [o for o in root.children_recursive if o.name.startswith("Canopy_")]:
        p = room_lamps.joined(room_lamps.glowing(o.name, "Cabin light"))
        lo, hi = p.mids.min(0), p.mids.max(0)
        p.middle = np.array([*(lo + hi)[:2] / 2, lo[2] - .03])
        lamps.add("Canopy", p, 11 * (hi - lo)[0] * (hi - lo)[1] + 10, color=HOME, shape="panel", toward=-Z, sizes=(float(min((hi - lo)[:2])) * .8, float(max((hi - lo)[:2])) * .8), alert="dim")


def night():
    """A fourth setting of both homes: the late watch. Ceilings are off, and what stays is low and warm."""
    for o in root.children_recursive:
        if o.type == "LIGHT":
            o["night"] = NIGHT[o.name.split("_")[1]]


def down(spots, H):
    """Round lamps in the ceiling: where (x, y), what they light, how strongly, and in which ceiling if it is a lowered one."""
    b, out = bmesh.new(), []
    for x, y, to, w, *low in spots:
        z = low[0] - .002 if low else H - .020
        kit.downlight(b, T3(x, y, z) @ Matrix.Rotation(math.pi, 4, "X"))
        out.append((Vector((x, y, z - .004)), Vector(to), w, *low))
    finish(b, "Downlights")
    return out


# ================================================================ the officer's rooms
def officer():
    ship_at = Vector((20.5, -91.0, -4.2))
    A, B, BOW, H = 4.50, 4.00, -5.60, 2.60
    P, Q = (2.10, BOW), (7.30, 1.15)             # the wall along the hull
    slant = lambda y: P[0] + (y - P[1]) * (Q[0] - P[0]) / (Q[1] - P[1])     # noqa: E731
    door, mid, gate = (-2.0, B), -2.15, 3.05     # the way in, the wall between the two rooms, and the door in it
    look_out = hull(ship_at, 1, P, Q)
    begin("CommonResolveOfficerQuarters")
    S = Bent([(-A, BOW), P, Q, (8.70, B), (-A, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=door, w=1.30, z0=0, z1=2.25)] + openings(look_out), convex=.20, runner=False, seams=1.15,
             parts=((-A, 5.9, mid, B), (-A, 3.5, BOW, mid)))
    S.build("Room")
    S.collide("Room")
    ports(S, look_out)
    wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731
    north = lambda x: T3(x, mid + .061) @ kit.RZ(180)     # noqa: E731  the two sides of the wall between the rooms
    south = lambda x: T3(x, mid - .061)     # noqa: E731

    # ---------------------------------------------------------------- the wall between the rooms, and its door
    b = bmesh.new()
    w_, h_ = .94, 2.10
    x1 = slant(mid) + .05
    for a, c in ((-A - .05, gate - w_ / 2), (gate + w_ / 2, x1)):
        rounded(b, T3((a + c) / 2, mid, H / 2 - .004), (c - a, .12, H - .030), kit.PALE, .006)
        for s in (1, -1):
            rounded(b, T3((a + c) / 2, mid + s * .0600, .50), (c - a - .01, .014, .80), kit.BLUE, .004)
            rounded(b, T3((a + c) / 2, mid + s * .0620, .918), (c - a - .01, .022, .030), kit.BRONZE, .007, 3)
            rounded(b, T3((a + c) / 2, mid + s * .0610, .050), (c - a - .01, .022, .10), kit.DARK, .004)
        block(f"Collision_Wall_Mid_{'S' if a < -1 else 'P'}", T3((a + c) / 2, mid, H / 2), (c - a, .12, H))
    rounded(b, T3(gate, mid, (h_ + H) / 2 - .004), (w_ + .02, .12, H - h_ - .03), kit.PALE, .006)
    block("Collision_Wall_Mid_Top", T3(gate, mid, (h_ + H) / 2), (w_, .12, H - h_))
    for s in (1, -1):
        loft(b, [[Vector((gate + x, mid + s * l, z)) for x, z in kit.arch(w_, h_, .12, g)] for g, l in ((.085, .058), (.085, .078), (.080, .083), (.012, .083), (.004, .078), (.002, .058))], kit.SHADE, closed=False, cap=False)
    loft(b, [[Vector((gate + x, mid + l, z)) for x, z in kit.arch(w_, h_, .12, .002)] for l in (-.06, .06)], kit.SHADE, closed=False, cap=False)
    kit.box(b, T3(gate, mid, -.004), (w_ + .02, .20, .016), kit.BRONZE, .003)
    sweep(b, [Vector((gate - u, mid - .112, h_ + .055)) for u in (-w_ / 2 - .05, w_ * 1.5 + .05)], .011, kit.BRONZE, 14)          # the rail that the door hangs from
    finish(b, "Wall_Mid")
    p = pivot("Bedroom_Door", (gate, mid - .112, 0))
    d = bmesh.new()
    rounded(d, T3(0, 0, h_ / 2 + .012), (w_ + .07, .036, h_ + .010), kit.PEARL, .008, 3)
    for s in (1, -1):
        m = facing((0, s * .018, 0), Y * s)
        kit.framed(d, flat_at(m @ T3(-.12, 1.15)), .24, .62, r=.05, rim=.014, high=.006, fill=kit.TINT, bend=1, mat=kit.BRONZE)
        for y in (.16, .22, 1.02):
            rounded(d, m @ T3(0, y), (w_ - .08, .012, .004), kit.BLUE if y < 1 else kit.BRONZE, .001, 1)
        kit.framed(d, flat_at(m @ T3(-s * .40 - .021, .90, .0003)), .042, .20, r=.020, rim=.006, high=.0045, fill=kit.DARK, bend=1, mat=kit.BRONZE)
    for s in (1, -1):
        rounded(d, T3(s * .32, 0, h_ + .034), (.060, .030, .060), kit.BRONZE, .008, 3)
    finish(d, "Bedroom_Door_Leaf", p)
    block("Collision_Bedroom_Door", T3(0, 0, h_ / 2), (w_ + .06, .05, h_), p)
    clip("Bedroom_Door_Open", p, "location", [(1, (gate, mid - .112, 0)), (24, (gate - w_ + .01, mid - .112, 0))])

    # ---------------------------------------------------------------- the way in: whoever lives here leaves it suited, armed and informed
    b = bmesh.new()
    partition(b, "Fin", (-.55, B - .01), (-.55, 2.45))
    partition(b, "Screen", (-A + .01, 2.22), (-3.05, 2.22), window=(1.02, 2.05))
    finish(b, "Partitions")
    b = bmesh.new()
    suit_bay(b, "Suit_01", S.at(-A, 3.10) @ T3(0, 0), .86, .60)
    finish(b, "SuitBay")
    b = bmesh.new()
    kit.stores(b, S.at(-3.22, B), "Collision_Locker_1", None, False)
    fin = facing((-.611, 3.05, 1.56), -X)
    shown(kit.board, b, fin, "room", .78)
    intercom(b, facing((-.611, 2.62 + .98, 1.35), -X))
    for x, k in ((-1.06, kit.FIELD),):           # the lock of the door, the alert lamp over it, and the room's number
        m = wall(x, B, 1.22)
        rounded(b, m @ T3(0, 0, .010), (.13, .24, .022), kit.PEARL, .008, 3)
        shown(kit.middle, b, m @ T3(0, .040, .0205), .070, .100, "door", r=.008, rim=.005, high=.004, mat=kit.BRONZE)
        for j, c in enumerate((k, kit.RED)):
            kit.button(b, m @ T3(-.025 + .05 * j, -.060, .0205), .013, c)
    m = wall(-2.0, B, 2.40)
    rounded(b, m @ T3(0, -.012, .012), (.70, .050, .026), kit.SHADE, .008, 3)
    rounded(b, m @ T3(0, -.012, .0255), (.64, .020, .006), kit.SIGNAL, .002, 1)
    kit.stencil(b, wall(-1.06, B, 1.56), "3-F07", .070)
    finish(b, "EntryFittings")

    # ---------------------------------------------------------------- where the work is done: a desk that grows out of the wall, and two places for whoever reports
    b = bmesh.new()
    N = north(-2.36)
    t = lambda *rows: [(a, c, d_, e, k) for a, c, d_, e, k in rows]     # noqa: E731
    unit(b, N, 4.16, 2.18, .40, t((-2.08, -1.30, .09, .92, "door"), (-2.08, -1.30, .94, 2.16, "door"), (-1.28, .10, .09, .48, "drawer"), (-1.28, .10, .50, .92, "drawer"), (-1.28, .10, .94, 1.54, "open"), (-1.28, .10, 1.56, 2.16, "open"),
                                     (.12, .78, .09, .92, "door"), (.12, .78, .94, 2.16, "open"), (.80, 2.08, .09, .48, "wood"), (.80, 2.08, .50, .92, "wood"), (.80, 2.08, .94, 1.54, "open"), (.80, 2.08, 1.56, 2.16, "door")), name="Cabinets", back=WOOD)
    for u, z, w, seed in ((-.90, .94, .66, 1), (-.26, .94, .50, 2), (-.95, 1.56, .50, 4), (1.80, .94, .40, 3)):
        books(b, inside(N, u, z), w, seed, .17, (.19, .27))
    for u0, u1, z in ((-1.28, .10, 1.10), (-1.28, .10, 1.72), (.80, 2.08, 1.10)):
        bar(b, N, u0, u1, z, .40)
    for k, (u, z, kind) in enumerate(((-.46, 1.56, "ship"), (-.18, 1.56, "stone"), (1.02, .94, "compass"), (1.30, .94, "sand"))):
        keepsake(b, inside(N, u, z) @ T3(0, 0, .20), kind)
    violin(b, N @ facing((.45, -.030, 1.50), -Y))
    finish(b, "Cabinets")
    b = bmesh.new()
    D = T3(-3.28, .28)
    rounded(b, D @ T3(-.02, 0, .735), (2.36, .84, .044), WOOD, .018, 5)
    sweep(b, smooth([D @ Vector(q) for q in ((-1.20, .421, .735), (1.06, .421, .735), (1.158, .33, .735), (1.158, -.33, .735), (1.06, -.421, .735), (-1.20, -.421, .735))], 5), .010, kit.BRONZE, 12)
    rounded(b, D @ T3(-.92, 0, .37), (.52, .70, .70), kit.PALE, .016, 3)
    rounded(b, D @ T3(.92, 0, .37), (.10, .60, .70), kit.SHADE, .030, 5)
    rounded(b, D @ T3(.02, .24, .42), (1.72, .030, .56), kit.BLUE, .008, 2)
    rounded(b, D @ T3(0, 0, .040), (2.20, .58, .08), kit.DARK, .010, 3)
    for k in range(3):                           # its top drawer stands open: the medal is in there, not on the wall
        q = D @ facing((-.92, -.350 - (.21 if k == 2 else 0), .17 + .215 * k), -Y)
        front(b, q, .50, .205, ("blue", "wood", "wood")[k])
        if k == 2:
            for s in (1, -1):
                rounded(b, q @ T3(s * .225, -.010, -.13), (.012, .15, .26), kit.SHADE, .003, 2)
            rounded(b, q @ T3(0, -.078, -.13), (.45, .012, .26), kit.EDGE, .003, 2)
            rounded(b, D @ T3(-.90, -.455, .552), (.22, .19, .050), kit.CLOTH, .018, 4)          # on a folded cloth
            medal(b, D @ T3(-.90, -.462, .5775) @ kit.RZ(6))
    m = D @ facing((.10, .18, .93), (0, -1, .30))          # its display rises out of the top, and the officer sees past it to the door
    rounded(b, m @ T3(0, 0, -.012), (.70, .32, .026), kit.SHADE, .010, 3)
    framed(b, flat_at(m @ T3(-.32, -.137)), .64, .274, "duties", r=.010, rim=.005, high=.004, bend=1, mat=kit.BRONZE)
    rounded(b, D @ T3(.10, .24, .80), (.16, .06, .12), kit.SHADE, .016, 4)
    at = flat_at(D @ T3(.17, -.30, .7575))       # let into the top: how bright the screen and the lamp are
    framed(b, at, .1155, .22, "sliders", r=.012, rim=.006, high=.004, bend=1, mat=kit.BRONZE)
    m = D @ T3(.56, -.20, .7575) @ kit.RZ(6)     # the letter that is not finished
    rounded(b, m @ T3(0, 0, .0010), (.162, .216, .0016), kit.PEARL, .0004, 1)
    page(b, flat_at(m @ T3(-.079, -.106)), .158, .212, LETTER, .0028)
    rounded(b, m @ T3(0, .105, .006), (.14, .020, .008), kit.BRONZE, .002, 2)
    finish(b, "Desk")
    block("Collision_Desk", D @ T3(0, 0, .38), (2.40, .84, .76))
    seat_turn(1, -3.18, -.52, 90, -70, own=True)
    seat_turn(2, -3.72, 1.42, -90, 50)
    seat_turn(3, -2.72, 1.42, -90, -50)
    b = bmesh.new()
    shown(kit.board, b, wall(-A, .28, 1.66), "watches", 1.20)
    picture(b, wall(-A, -.98, 1.52), NAMES, .42)           # the names of those who did not come back
    finish(b, "DeskWall")

    # ---------------------------------------------------------------- a booth where the crew and the officer sit at one table
    b = bmesh.new()
    for s, x in ((1, .10), (-1, 2.28)):
        rounded(b, T3(x, -1.36, .66), (.09, 1.46, 1.30), kit.PALE, .020, 4)
        rounded(b, T3(x, -1.36, 1.32), (.12, 1.48, .040), kit.SHADE, .014, 4)
        rounded(b, T3(x - s * .047, -1.36, .55), (.012, 1.36, .80), kit.BLUE, .004)
        block(f"Collision_Booth_{1 if s > 0 else 2}", T3(x, -1.36, .66), (.10, 1.46, 1.34))
    finish(b, "Booth")
    settee("Booth_Seat_01", T3(.145, -1.36) @ kit.RZ(90), 1.42, 2, .56, .98, (0, 0))
    settee("Booth_Seat_02", T3(2.235, -1.36) @ kit.RZ(-90), 1.42, 2, .56, .98, (0, 0))
    b = bmesh.new()
    board_(b, T3(1.19, -1.40) @ kit.RZ(90), 1.30, .74, feet=1, name="Booth_Table", top=WOOD)
    m = north(1.19) @ facing((0, 0, 1.58), -Y)
    rounded(b, m @ T3(0, 0, .012), (1.02, .47, .028), kit.SHADE, .010)
    framed(b, flat_at(m @ T3(-.475, -.2041, .0255)), .95, .4082, "duties", r=.014, rim=.009, high=.006, bend=1, mat=kit.BRONZE)
    finish(b, "Booth_Table")

    # ---------------------------------------------------------------- the corner under the windows
    c = Vector(((look_out[2][0][0] + look_out[3][0][0]) / 2, (look_out[2][0][1] + look_out[3][0][1]) / 2, 0))
    W = S.at(c.x, c.y)
    settee("Sofa", W, 2.90, 4, .80, .905)
    b = bmesh.new()
    board_(b, W @ T3(0, -1.42), 1.15, .58, .42, 1, "LowTable", top=WOOD)
    potted("lily", b, W @ T3(.30, -1.42, .420), .092, .130, True, random.Random(21), .80, kit.PALE, shape="lily_small_fresh", turn=70)
    finish(b, "LowTable")
    b = bmesh.new()
    E_ = S.at(6.10, B)
    unit(b, E_ @ T3(1.62), .66, 2.18, .72, t((-.33, .33, .09, .92, "blue"), (-.33, .33, .94, 2.16, "wood")), name="Tower_1")
    unit(b, E_ @ T3(-1.62), .66, 2.18, .72, t((-.33, .33, .09, .92, "door"), (-.33, .33, .94, 1.54, "open"), (-.33, .33, 1.56, 2.16, "wood")), name="Tower_2", back=WOOD)
    unit(b, E_ @ T3(0, 0, 1.66), 2.56, .52, .46, t((-1.28, -.43, .0, .52, "door"), (-.42, .42, .0, .52, "open"), (.43, 1.28, .0, .52, "door")), foot=.0, back=WOOD)
    for u, kind in ((-.24, "ore"), (.02, "box"), (.27, "photo")):
        keepsake(b, inside(E_ @ T3(0, 0, 1.66), u, .0) @ T3(0, 0, .22), kind)
    bar(b, E_ @ T3(0, 0, 1.66), -.42, .42, .075, .46)
    rounded(b, E_ @ T3(0, -.40, 1.650), (2.20, .030, .014), kit.LIT, .004)
    books(b, inside(E_ @ T3(-1.62), 0, .94), .52, 9, .18, (.19, .27))
    bar(b, E_ @ T3(-1.62), -.33, .33, 1.10, .72)
    finish(b, "Nook")
    settee("Nook_Seat", E_, 2.56, 4, .70, .86, (0, 0))
    b = bmesh.new()
    picture(b, E_ @ facing((0, -.002, 1.30), -Y), COAST, .56)
    finish(b, "Picture")

    # ---------------------------------------------------------------- the gear of a working officer, along the wall to the hallway
    b = bmesh.new()
    G = S.at(1.72, B)
    unit(b, G, 4.40, 2.18, .58, t((-2.20, -1.30, .09, .92, "door"), (-2.20, -1.30, .94, 2.16, "door"), (-1.28, -.30, .09, .48, "blue"), (-1.28, -.30, .50, .92, "drawer"), (-1.28, -.30, .94, 2.16, "bronze"), (-.28, .72, .09, .48, "blue"),
                                  (-.28, .72, .50, .92, "drawer"), (-.28, .72, .94, 1.54, "open"), (-.28, .72, 1.56, 2.16, "door"), (.74, 1.46, .09, 2.16, "door"), (1.48, 2.20, .09, 2.16, "door")), name="Gear", back=WOOD, number="07")
    keepsake(b, inside(G, .09, .94) @ T3(0, 0, .30), "cup")
    potted("violet", b, inside(G, -.13, .94) @ T3(0, .0, .32) @ facing((0, 0, 0), Y, Z), .0565, .085, False, random.Random(5), .42, shape="violet_a_fresh")
    books(b, inside(G, .42, .94) @ T3(0, 0, .16), .40, 22, .18, (.19, .27))
    finish(b, "Gear")
    b = bmesh.new()                              # a low wall of shelves keeps the working place and the living corner apart
    L_ = T3(3.02, 1.32) @ kit.RZ(90)
    unit(b, L_ @ T3(0, .19), 1.70, 1.02, .38, t((-.85, -.01, .09, 1.00, "open"), (.01, .85, .09, 1.00, "open")), name="Divider", back=WOOD)
    rounded(b, L_ @ T3(0, .195, .52), (1.66, .014, .92), WOOD, .005, 3)
    books(b, inside(L_ @ T3(0, .19), -.43, .09), .72, 12, .2, (.2, .28))
    books(b, inside(L_ @ T3(0, .19), .43, .09), .70, 14, .2, (.2, .28))
    bar(b, L_ @ T3(0, .19), -.85, .85, .27, .38)
    sweep(b, smooth([L_ @ Vector(q) for q in ((-.80, 0, 1.03), (-.79, 0, 1.085), (-.72, 0, 1.10), (.72, 0, 1.10), (.79, 0, 1.085), (.80, 0, 1.03))], 5), .016, kit.EDGE, 16)
    finish(b, "Divider")

    # ---------------------------------------------------------------- the room to sleep in
    b = bmesh.new()
    K = S.at(.34, BOW)                           # its X runs to starboard for whoever looks at the bow wall
    lay = K @ T3(0, -.64)
    rounded(b, lay @ T3(0, 0, .05), (2.10, 1.18, .10), kit.DARK, .004)
    rounded(b, lay @ T3(0, 0, .25), (2.16, 1.26, .31), kit.SHADE, .010, 3)
    for k in (-1, 1):
        kit.plate(b, flat_at(K @ facing((k * .54, -1.264, .25), -Y) @ T3(-.53, -.14)), 1.06, .28, kit.BLUE, .010, .016)
    rounded(b, lay @ T3(0, 0, .425), (2.18, 1.30, .050), kit.PEARL, .018, 4)
    rounded(b, lay @ T3(0, .02, .520), (2.10, 1.18, .150), LINEN, .050, 6)
    rounded(b, K @ T3(0, -1.262, .52), (1.20, .026, .17), kit.SHADE, .010, 4)          # the board that keeps a sleeper in
    kit.cushion(b, lay @ T3(.74, .03, .590) @ kit.RZ(90), .74, .44, .14, LINEN, .05, 3, 26, 22)
    rows = [[lay @ Vector((x, v * .600, .6075 + .006 * math.sin(6 * x + 4 * v) - (.055 * max(0, abs(v) - .93) / .07))) for v in np.linspace(-1, 1, 32)] for x in np.linspace(-1.02, .50, 50)]
    blanket(b, rows, lambda i, j: LINEN if i > 42 else kit.CLOTH)
    folded(b, lay @ T3(-.78, 0, .6215) @ kit.RZ(1.5), .40, .92, 5, kit.BLANKET)             # one more, from home, at the feet
    for u in (-.35, .20):                        # straps for a night without weight
        kit.cloth(b, [[lay @ Vector((u + .022 * v, y, .620)) for v in (-1, 0, 1)] for y in np.linspace(-.59, .59, 12)], .003, kit.DARK, .3)
    for s, w in ((-1, .46), (1, 1.58)):          # cabinets at its head and foot
        u = s * (1.10 + w / 2)
        unit(b, K @ T3(u), w, 2.18, 1.24 if s > 0 else .60, t((-w / 2, w / 2, .09, .92, "blue"), (-w / 2, w / 2, .94, 2.16, "door")) if s < 0 else t((-w / 2, 0, .09, 2.16, "door"), (.0, w / 2, .09, .92, "drawer"), (.0, w / 2, .94, 2.16, "wood")), name=f"BedCabinet_{1 if s > 0 else 2}")
    unit(b, K @ T3(0, 0, 1.74), 2.18, .44, .50, t((-1.09, -.37, 0, .44, "door"), (-.36, .36, 0, .44, "door"), (.37, 1.09, 0, .44, "door")), foot=0)
    rounded(b, K @ T3(0, -.44, 1.730), (1.90, .030, .014), kit.LIT, .004)
    finish(b, "Bed")
    block("Collision_Bed", lay @ T3(0, 0, .30), (2.18, 1.28, .60))
    empty("Bed_01", (K @ Vector((0, -.64, .60))), K.to_3x3() @ -X)
    b = bmesh.new()
    mask(b, K @ facing((1.00, -.002, 1.30), -Y))
    intercom(b, K @ facing((.62, -.002, 1.25), -Y))
    m = K @ facing((-.15, -.002, 1.25), -Y)       # whether anybody may wake the sleeper, and when
    rounded(b, m @ T3(0, 0, .010), (.34, .30, .022), kit.SHADE, .008, 3)
    framed(b, flat_at(m @ T3(-.15, -.1277, .0205)), .30, .2555, "rest", r=.012, rim=.006, high=.004, bend=1, mat=kit.BRONZE)
    R_ = south(-.45)
    unit(b, R_, 3.86, 2.18, .50, t((-1.93, -1.15, .09, 2.16, "door"), (-1.13, -.35, .09, 2.16, "door"), (-.33, .55, .09, .48, "blue"), (-.33, .55, .50, .92, "drawer"), (-.33, .55, .94, 1.54, "open"), (-.33, .55, 1.56, 2.16, "door"),
                                   (.57, 1.25, .09, 2.16, "door"), (1.27, 1.93, .09, .92, "blue"), (1.27, 1.93, .94, 2.16, "door")), name="Lockers", back=WOOD, number="08")
    keepsake(b, inside(R_, .30, .94) @ T3(0, 0, .30), "photo")
    keepsake(b, inside(R_, -.05, .94) @ T3(0, 0, .30), "tin")
    finish(b, "Lockers")

    b = bmesh.new()                              # the washroom behind a wall of its own
    wx = -2.52
    partition(b, "Wall_Wash", (wx, -5.585), (wx, -3.14))
    shower(b, S.at(-3.98, BOW) @ T3(0, -.030))
    wash(b, S.at(-A, -3.95))
    privy(b, T3(wx - .052, -4.90) @ kit.RZ(-90))
    finish(b, "Washroom")
    block("Collision_Basin", S.at(-A, -3.95) @ T3(0, -.25, .45), (.72, .50, .90))
    block("Collision_Shower", S.at(-3.98, BOW) @ T3(0, -.95, 1.05), (.96, .04, 2.1))
    block("Collision_Toilet", T3(wx - .30, -4.90, .45), (.60, .60, .90))

    b = bmesh.new()
    carpet(b, [(-4.43, 2.13), (-3.00, 2.13), (-.47, 2.13), (-.47, 3.92), (8.55, 3.92), (7.20, 1.20), (slant(mid + .11) - .08, mid + .11), (-4.43, mid + .11)])
    carpet(b, [(wx + .09, mid - .11), (slant(mid - .11) - .08, mid - .11), (2.05, BOW + .08), (wx + .09, BOW + .08)])
    finish(b, "Carpets", recalc=False)
    canopy("Canopy_Desk", T3(-3.16, .40), 2.20, 3.10)
    canopy("Canopy_Booth", T3(1.19, -1.18), 2.20, 1.66)
    canopy("Canopy_Living", W @ T3(0, -1.16), 3.00, 1.50)
    b = bmesh.new()
    for m, w in ((facing((-.611, 3.0, .30), -X), .40), (T3(2.345, -1.36) @ kit.RZ(90) @ facing((0, 0, .30), -Y), .40), (wall(-A, -1.2, .30), .36)):
        kit.battery(b, m @ T3(0, 0, .012), w, .050)
    finish(b, "Fittings")

    spots = down([(-2.0, 3.15, (-2.0, 3.2, 0), 26), (-3.8, .9, (-3.6, .4, .74), 30, 2.32), (-2.6, .9, (-2.9, .3, .74), 30, 2.32), (1.19, -1.2, (1.19, -1.4, .74), 34, 2.32), (1.0, 2.5, (1.0, 3.5, 1.2), 26), (2.9, 2.5, (2.9, 3.5, 1.2), 26), (1.0, .4, (1.0, .4, 0), 26),
                  (-2.9, -1.1, (-2.9, -2.0, 1.3), 22), (-1.2, -1.1, (-1.2, -2.0, 1.3), 22), (4.3, 2.0, (4.3, 2.0, 0), 24), (6.1, 2.6, (6.1, 3.4, .5), 24), (-3.45, -4.10, (-3.5, -4.1, .8), 34), (-.9, -3.6, (-.9, -2.7, 1.2), 20), (1.2, -3.6, (1.0, -4.6, .5), 20), (3.0, -3.2, (3.0, -3.2, 0), 20), (5.9, -.25, (6.0, -.45, .5), 24, 2.32)], H)
    empty("Entry_01", (door[0], B - .7, 0), (0, -1, 0))
    for k, (F, u, off) in enumerate(((N, .45, .95), (G, -.80, 1.15), (S.at(-A, -3.95), 0, 1.0)), 1):         # the shelves with the violin, the lockers, the basin
        empty(f"Interact_{k:02d}", F @ Vector((u, -off, 0)), F.to_3x3() @ Y)
    empty("Ship_Origin", -ship_at, (0, -1, 0))
    kit.tidy(root)
    solid_room.close(root, also=[(x, y, z) for x, y in ((-1.15, 3.55), (.9, 1.5), (1.2, -.1), (2.5, 1.9), (4.3, 2.0), (-3.0, -.35), (-.9, -1.1), (3.15, -3.05), (1.2, -3.5), (-.6, -3.5), (-2.95, -3.0), (-3.2, -4.2)) for z in (1.2, 1.7)])
    panes({"Desk": "Desk", "DeskWall": "Wall", "Booth_Table": "Wall", "EntryFittings": dict(room="Wall", door="Door"), "Lockers": dict(rest="Bed", room="Wall")})
    kit.seats()                                  # Seat_01 to _03 are the chairs that turn
    lights(S, spots)
    canopies()
    lamps.add("Niche", [p for n in ("Cabinets", "Nook", "Gear", "Divider", "Bed", "Lockers", "SuitBay") for p in room_lamps.glowing(n, "Cabin light")], 90, color=WARM, toward=(0, 0, -1), alert="same", power_loss="dim")
    lamps.add("Mirror", room_lamps.glowing("Washroom", "Cabin light"), 9, color=WARM, toward=(0, 0, -1), alert="same", power_loss="dim")
    lamps.add("Emergency", room_lamps.glowing("Fittings", "Emergency light"), 3 * 22, toward=lambda p: (p.normal[0], p.normal[1], -.15), **battery)
    p = room_lamps.Patch(*(np.array(v) for v in ([tuple(N @ Vector((.45, -.345, 2.118)))], [(0, 0, -1)], [.011])), "Cabinets/Cabin light")
    lamps.add("Violin", p, 9, color=HOME, toward=N.to_3x3() @ Vector((0, .42, -1)), sizes=(.10, .30), alert="same", power_loss="dim")
    night()
    lamps.report()
    kit.export(root, os.path.join(OUT, "common_resolve_officer_quarters.glb"))


if __name__ == "__main__":
    officer()
