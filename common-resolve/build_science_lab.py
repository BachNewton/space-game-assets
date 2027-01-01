"""The science lab of the Common Resolve: people stand round a find, and see each other through the glass.

    python tools/run_blender.py --shape common-resolve/build_science_lab.py      writes common_resolve_science_lab.glb
    python common-resolve/build_science_lab.py <file.jpg>                        draws its notes and labels (ordinary Python)

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor inside the room; Ship_Origin says where the ship's own origin lies.
Door_14 of common_resolve_hallways.glb closes the opening in the +Y wall. Hide the ship's View_Room_Science_Lab where this room is shown.
Find_Unlit holds everything that belongs to what is being studied: the core of frozen air in the chamber, a slice of it, its picture over the sample table, its notes on
the wall, its labels in the cold store and the case that it came in. Hide that one node, and the chamber is empty and the room makes sense. Another find goes to Find_Place_01 (held by the
stand), _02 (on the sample table) and _03 (over the table's glass).
Chamber_Lock_Open opens the hatch that a find goes in by, Chamber_Tray_Turn brings what lies on the tray to the next pair of gloves, Furnace_Open and Drawer_Open open what they say.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
SHEET = (2048, 2048)
NOTES = [("What would\nprove us wrong?", 0, 78), ("Same rock,\ntwo ages.\nWhich clock is off?", 1, 50), ("Who measured this first,\nand what did they\nhope to find?", 2, 42), ("If it is alive,\nwhat does it want?", 1, 54),
         ("We find what we look for.\nWhat are we NOT\nlooking for?", 0, 44), ("Ask somebody\nwho grew up there.", 2, 54), ("Do we need a sample?\nOr do we want one?", 1, 50), ("It was noise.\nIt was noise\non three ships.", 0, 56),
         ("One honest no\nis worth ten maybes.", 2, 52), ("Silence is not an answer.\nListen longer.", 1, 46)]
OURS = [("DARK LAYER, 14 mm\n41,000 years old.\nMeasured twice.   R.", 1, 50), ("Dark layer: 300 years.\nNOT MORE.\nMeasured 3 times!   T.", 2, 48), ("You are both right.\nSo what did we\nnot ask?", 0, 56), None,
        ("Ice above it, ice below it:\none snowfall. One day.", 1, 42), None]
CELL = (512, 320)
R_NOTE = [(k % 4 * 512, k // 4 * 320, *CELL) for k in range(16)]
CORE = (0, 1290, 400, 750)
LABELS = ["Meridian: river mud", "Comet: dust from the tail", "Iron, cut face", "Ring ice", "Seeds. Do not wake", "Salt, deep mine", "Air, from a storm", "Glass made by lightning", "Moss, asleep", "Return to owner", "Nobody knows",
          "Sand, night side", "Shell, empty", "Rust, 900 years", "Water, never thawed", "Bone. Ask first", "Soot", "Clay with a thumbprint", "Metal that hums", "Pollen", "The Unlit: 0 to 1 m", "The Unlit: 1 to 2 m", "The Unlit: loose frost", ""]
R_LABEL = [(420 + k % 6 * 268, 1290 + k // 6 * 84, 260, 76) for k in range(24)]


def draw(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    rng = np.random.default_rng(5)
    sheet = Image.new("RGB", SHEET, (60, 62, 66))
    font = lambda n, s: ImageFont.truetype("C:/Windows/Fonts/" + n, s)     # noqa: E731
    hands = ("segoepr.ttf", "Inkfree.ttf", "segoesc.ttf")
    inks = ((28, 34, 74), (30, 30, 32), (96, 24, 20))
    papers = ((226, 222, 206), (232, 232, 228), (214, 224, 232), (232, 220, 176))

    def paper(k):
        g = np.asarray(Image.fromarray(rng.normal(size=(40, 64)).astype(np.float32)).resize(CELL, Image.BICUBIC))[..., None]
        return Image.fromarray(np.clip(np.array(papers[k % 4]) * (1 + .008 * g), 0, 255).astype(np.uint8))
    for k, n in enumerate(NOTES + OURS):
        im = paper(k * 3 + k // 4)
        d = ImageDraw.Draw(im)
        if n:
            text, hand, size = n
            while True:                          # as large as fits on the paper
                l, o, r, u = d.multiline_textbbox((0, 0), text, font=font(hands[hand], size), spacing=6)
                if r - l <= 430 and u - o <= 250:
                    break
                size -= 2
            d.multiline_text((256, 160), text, font=font(hands[hand], size), fill=inks[(k + hand) % 3], anchor="mm", align="center" if hand else "left", spacing=6, stroke_width=1, stroke_fill=inks[(k + hand) % 3])
            if k == 0:
                d.line([(70, 244), (210, 238), (440, 248)], fill=inks[0], width=5)
        elif k == 13:                            # the core, drawn by hand, with an arrow to the layer
            for y in range(40, 290, 14):
                d.line([(170, y + rng.integers(-2, 3)), (270, y + rng.integers(-2, 3))], fill=(120, 140, 170), width=2)
            d.rectangle((168, 30, 272, 292), outline=(30, 30, 32), width=4)
            d.rectangle((170, 150, 270, 166), fill=(24, 22, 26))
            d.line([(400, 110), (284, 156)], fill=(150, 30, 24), width=5)
            d.polygon([(284, 158), (306, 138), (312, 160)], fill=(150, 30, 24))
            d.text((408, 86), "?", font=font(hands[1], 110), fill=(150, 30, 24), anchor="mm")
            d.text((84, 158), "14 mm", font=font(hands[1], 36), fill=(30, 30, 32), anchor="mm")
        else:                                    # a photograph of the place: a dark ground, a red crack, stars missing
            a = np.zeros((320, 512, 3))
            for x, y in zip(rng.integers(0, 512, 130), rng.integers(0, 190, 130)):
                if (x - 300) ** 2 + (y - 200) ** 2 > 150 ** 2:
                    a[y, x] = rng.integers(90, 255)
            hill = 190 + 18 * np.sin(np.arange(512) / 60) + 6 * np.sin(np.arange(512) / 13)
            for x in range(512):
                a[int(hill[x]):, x] = (26, 30, 38)
                c = int(236 + 20 * math.sin(x / 70) + 8 * math.sin(x / 17))
                a[c - 3:c + 4, x] = (230, 76, 30)
            a = np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))) + .8 * np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(12)), float)
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
            ImageDraw.Draw(im).rectangle((0, 0, 511, 319), outline=(230, 230, 226), width=16)
        sheet.paste(im, R_NOTE[k][:2])
    w, h = CORE[2:]                              # the core: snow that fell in thin layers, bubbles, and one layer that is something else
    y = np.arange(h)[:, None]
    x = np.arange(w)[None]
    fine = np.interp(y[:, 0] + 0., np.linspace(0, h, 130), rng.normal(size=130))[:, None] + .5 * np.interp(y[:, 0] + 0., np.linspace(0, h, 420), rng.normal(size=420))[:, None]
    blot = np.asarray(Image.fromarray(rng.normal(size=(60, 32)).astype(np.float32)).resize((w, h), Image.BICUBIC))
    blot = (blot + blot[:, ::-1]) / 2
    v = .78 + .055 * fine + .05 * blot
    a = np.clip(np.stack([v * .74, v * .89, v * 1.02], -1), 0, 1)
    wave = h * .44 + 3 * np.sin(x / w * math.tau * 2) + 2 * np.sin(x / w * math.tau * 5)
    dark = 1 / (1 + np.exp((np.abs(y - wave) - 8) / .9))
    halo = np.exp(-np.abs(y - wave) / 16) * .18
    a = a * (1 - halo[..., None]) * (1 - dark[..., None]) + dark[..., None] * np.array((.020, .016, .024))
    for px, py in zip(rng.integers(3, w - 3, 26), (h * .44 + rng.normal(size=26) * 4).astype(int)):        # grains that catch the light
        a[py:py + 2, px:px + 2] = (.75, .50, .26)
    sheet.paste(Image.fromarray((a * 255).astype(np.uint8)), CORE[:2])
    for k, t in enumerate(LABELS):
        x0, y0, w, h = R_LABEL[k]
        d = ImageDraw.Draw(sheet)
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=(232, 233, 228))
        if t:
            d.rectangle((x0, y0, x0 + 12, y0 + h), fill=((36, 84, 150), (150, 110, 40), (60, 120, 90))[k % 3] if k < 20 else (150, 34, 24))
            size = 34
            while font("bahnschrift.ttf", size).getlength(t) > w - 34:
                size -= 1
            d.text((x0 + 24, y0 + 28), t, font=font("bahnschrift.ttf", size), fill=(28, 32, 40), anchor="lm")
            u = x0 + 24
            while u < x0 + 170:
                q = int(rng.integers(2, 6))
                d.rectangle((u, y0 + 50, u + q - 1, y0 + 66), fill=(28, 32, 40))
                u += q + int(rng.integers(2, 6))
    sheet.save(path, quality=93)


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

import build_officer_quarters as home  # noqa: E402
import glass  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
SHIP_AT = Vector((-22.0, -73.85, -1.0))
H = 3.2
ROOM = [(8, 8.15), (8, -8.15), (-8.9, -8.15), (-9.9, -.15), (-8.9, 8.15)]
DOOR = (2.0, 8.15)
C = Vector((2.0, -1.35, 0))                      # the chamber stands on the line from the door
TABLE = Vector((-4.3, -2.3, 0))
ANGLES = (-88.057, -85.278, -82.5, -79.722, -76.943)   # the hull's windows: degrees from the bow round the middle of the sphere
home.W_OUT, home.W_IN = 1.055, 1.16

home.begin("CommonResolveScienceLab")
root, lamps, WOOD = home.root, home.lamps, home.WOOD
pic = os.path.join(tempfile.gettempdir(), "common_resolve_science_lab.jpg")
subprocess.run(["python", os.path.abspath(__file__), pic], check=True)
IMG = bpy.data.images.load(pic)
SHEETS = kit.add(kit.material("Display lab papers", (.5, .5, .5), 0, .72))     # its UVs are drawn, and it doesn't glow
kit.picture(SHEETS, IMG, "Base Color")
ICE = kit.add(kit.material("Display frozen air", (.6, .8, .9), 0, .16, .10))
kit.picture(ICE, IMG, "Base Color")
kit.picture(ICE, IMG)
GHOST = kit.add(kit.material("Picture light", (.10, .42, .95), 0, .4, 1.6, .22))
EDGE_ = kit.add(kit.material("Picture edge", (.45, .75, 1), 0, .4, 2.2, .85))
HOT = kit.add(kit.material("Furnace glow", (1, .30, .05), 0, .6, 3.0))
COFFEE = kit.add(kit.material("Coffee", (.022, .010, .005), 0, .10))
TEA = kit.add(kit.material("Tea", (.15, .045, .010), 0, .08))
TRACE = kit.add(kit.material("Floor traces", (.10, .10, .105), 0, .85, 0, .16))
RUBBER = kit.add(kit.material("Glove rubber", (.030, .034, .040), 0, .46))
SCREEN = {}


def sheet_face(bm, at, w, h, rect, mat=None):
    """A flat piece of the sheet of papers. at(u, v, lift)."""
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(at(u * w, v * h, 0)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index = SHEETS if mat is None else mat
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (rect[0] + 2 + (rect[2] - 4) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 2 - (rect[3] - 4) * v) / SHEET[1]


def pane(bm, m, w, what, obj):
    """A screen that shows a picture of ui/instruments until a game draws on it. m: its middle."""
    if what not in SCREEN:
        im = bpy.data.images.load(os.path.join(HERE, "..", "ui", "instruments", what + ".png"))
        SCREEN[what] = [kit.screen(what, im.filepath), tuple(im.size), []]
    k, size, used = SCREEN[what]
    used.append(obj)
    old = kit.DISPLAY, kit.SHEET, kit.RECTS
    kit.DISPLAY, kit.SHEET, kit.RECTS = k, size, {what: (0, 0, *size)}
    h = w * size[1] / size[0]
    kit.framed(bm, flat_at(m @ T3(-w / 2, -h / 2)), w, h, what, r=.014, rim=.010, high=.007, bend=1, mat=kit.BRONZE)
    kit.DISPLAY, kit.SHEET, kit.RECTS = old
    return h


def hull_windows():
    out, mid = [], Vector((0, -73.8)) - SHIP_AT.xy
    for a in ANGLES:
        d = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a))))
        for P, Q in zip(ROOM[2:4], ROOM[3:5]):
            P, Q = Vector(P), Vector(Q)
            n = Vector((Q.y - P.y, P.x - Q.x))
            p = mid + d * ((P - mid).dot(n) / d.dot(n))
            if min(P.y, Q.y) <= p.y <= max(P.y, Q.y):
                q = mid + d * 32.46
                out.append(((p.x, p.y), T3(q.x, q.y) @ kit.RZ(math.degrees(math.atan2(-d.x, d.y)))))
    return out


PORTS = hull_windows()
print("WINDOWS at", [tuple(round(v, 2) for v in p) for p, _ in PORTS])
S = home.Bent(ROOM, 0, H, kit.profile(H, "BLUE"), [dict(at=DOOR, w=1.30, z0=0, z1=2.25)] + home.openings(PORTS), convex=.20, runner=False, seams=1.2, parts=((-9.3, 8, -8.15, 8.15),))
S.build("Room")
S.collide("Room")
home.ports(S, PORTS)
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731
ring = lambda r, z, c=C: [c + Vector((r * math.cos(math.radians(45 * k + 22.5)), r * math.sin(math.radians(45 * k + 22.5)), z)) for k in range(8)]     # noqa: E731

# ================================================================ the ceiling: frames of the hull run in from every wall and meet in a ring of light over the chamber
b = bmesh.new()
RING = 2.62


def reach(a):
    """From the chamber to the wall in the direction a."""
    d, best = Vector((math.cos(a), math.sin(a))), 99
    for P, Q in zip(S.P, S.P[1:] + S.P[:1]):
        e = Q - P
        det = d.x * -e.y + e.x * d.y
        if abs(det) > 1e-6:
            w = P - C.xy
            t, u = (w.x * -e.y + e.x * w.y) / det, (d.x * w.y - d.y * w.x) / det
            if t > 0 and -.001 <= u <= 1.001:
                best = min(best, t)
    return best


for k in range(14):
    a = math.tau * (k + .5) / 14 + math.pi / 2
    far, d, n = reach(a) + .02, Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    rows = []
    for t in np.linspace(0, 1, 15):
        q = C + d * (RING - .05 + (far - RING + .05) * t)
        low = H - .16 - .30 * t ** 2.2 - (.16 * max(0, (t - .90) / .10) ** 2)
        w = .075 + .020 * t
        rows.append([q + n * s * w_ + Z * z for s, w_, z in ((1, w, H + .01), (1, w, low + .040), (1, w - .012, low + .010), (1, w - .030, low), (-1, w - .030, low), (-1, w - .012, low + .010), (-1, w, low + .040), (-1, w, H + .01))])
    loft(b, rows, kit.SHADE)
    line = [C + d * (RING + .15 + (far - RING - .55) * t) + Z * (H - .16 - .30 * t ** 2.2 - .002) for t in np.linspace(0, .9, 12)]
    loft(b, [[p + n * s * .016 + Z * z for s, z in ((1, .006), (1, -.006), (-1, -.006), (-1, .006))] for p in line], kit.BRONZE)
revolve(b, [(RING + .20, H + .01), (RING + .20, H - .15), (RING + .17, H - .20), (RING + .10, H - .215), (RING + .09, H - .205), (RING - .05, H - .205), (RING - .06, H - .215), (RING - .13, H - .20), (RING - .16, H - .15), (RING - .16, H + .01)],
        [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.LIT, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE], Matrix.Translation(C), 112, closed=False)
finish(b, "CeilingFrames")

# ================================================================ the sealed chamber
b = bmesh.new()
R = 1.55
AP = R * math.cos(math.pi / 8)                   # from the middle to a face
loft(b, [ring(r, z) for r, z in ((R - .16, 0), (R - .16, .10), (R - .03, .13), (R - .03, .80), (R + .05, .845), (R + .065, .86), (R + .065, .895), (R + .050, .91), (R - .06, .915), (R - .06, .885))],
     lambda i, k: [kit.DARK, kit.SHADE, kit.PEARL, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE][i], cap=False)
TOP = 2.24
loft(b, [ring(r, z) for r, z in ((R - .06, TOP), (R + .03, TOP), (R + .045, TOP + .012), (R + .045, TOP + .070), (R + .03, TOP + .085), (R - .10, TOP + .12), (1.02, TOP + .44), (.94, TOP + .62), (.94, H + .01))],
     lambda i, k: [kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.PEARL, kit.SHADE, kit.PEARL][i], cap=False)
revolve(b, [(R - .05, TOP + .004), (1.20, TOP + .004), (1.19, TOP + .020), (.86, TOP + .020), (.85, TOP + .004), (.02, TOP + .004)], [kit.PEARL, kit.SHADE, kit.LIT, kit.SHADE, kit.PEARL], Matrix.Translation(C), 64, closed=False)
for p, q in zip(ring(R - .012, 0), ring(R - .012, 1)):                         # eight slim posts carry the hood
    a = math.atan2(p.y - C.y, p.x - C.x)
    rounded(b, T3(p.x, p.y, (.90 + TOP) / 2) @ kit.RZ(math.degrees(a)), (.052, .052, TOP - .90), kit.SHADE, .012, 3)
    rounded(b, T3(p.x, p.y, (.90 + TOP) / 2) @ kit.RZ(math.degrees(a)) @ T3(.027), (.008, .020, TOP - .96), kit.BRONZE, .003)
revolve(b, [(R - .10, .885), (.40, .885), (.38, .90), (.02, .90)], [kit.DARK, kit.SHADE, kit.SHADE], Matrix.Translation(C), 64, closed=False)
GLOVES = (0, 135, 180, 270)
face = lambda a, r=AP, z=0: C + Vector((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z))     # noqa: E731
away = lambda a: Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))     # noqa: E731
side = 2 * R * math.sin(math.pi / 8)
for k in range(8):
    a = 45 * k
    f = facing(face(a, (R - .03) * math.cos(math.pi / 8), .465), away(a))
    if a == 90:
        pass
    elif a in GLOVES:                            # room for knees, a bar for the feet, and a drawer for what one needs
        kit.plate(b, flat_at(f @ T3(-.40, -.25)), .80, .32, kit.BLUE, .010, .04, pull=False)
        home.front(b, f @ T3(0, .21, .004), .84, .17, "drawer")
        for s in (1, -1):
            sweep(b, [f @ Vector((s * .36, -.30, -.01)), f @ Vector((s * .36, -.30, .075))], .010, kit.SHADE, 12)
        sweep(b, [f @ Vector((-.42, -.30, .075)), f @ Vector((.42, -.30, .075))], .014, kit.BRONZE, 14)
    else:                                        # what keeps its air apart from ours
        kit.plate(b, flat_at(f @ T3(-.42, -.28)), .84, .56, kit.PEARL, .010, .04, pull=False)
        kit.vent(b, flat_at(f @ T3(-.30, -.20, .012)), .60, .24, 8)
        for s in (-1, 0, 1):
            revolve(b, [(.050, .010), (.050, .018), (.044, .022), (.040, .022), (.038, .016), (0, .016)], [kit.BRONZE] * 3 + [kit.DARK, kit.FIELD if s else kit.PEARL], f @ T3(s * .19, .17), 32, closed=False)
for a in (45, 225):                              # its breath goes up into the ceiling
    p = face(a, .99)
    sweep(b, smooth([p + Z * (TOP + .36), p + Z * (TOP + .55) + away(a) * .12, p + away(a) * .15 + Z * (H + .01)], 8), .060, kit.SHADE, 24)
finish(b, "Chamber")
b = bmesh.new()
lo, hi = ring(R - .012, .905), ring(R - .012, TOP + .006)
for k in range(8):
    j = (k + 1) % 8
    b.faces.new([b.verts.new(p) for p in (lo[k], lo[j], hi[j], hi[k])]).material_index = kit.GLASS
finish(b, "Chamber_Glass", recalc=False)
convex("Collision_Chamber", [p for z in (0, H) for p in ring(R + .05, z)])


def glove(bm, s):
    """A long glove that hangs into the chamber from its ring: -Y points in. s: the side of its thumb."""
    prof = [(0, .112), (.05, .116), (.10, .104), (.17, .098), (.24, .088), (.31, .078), (.37, .066), (.42, .054), (.46, .050)]
    rows = []
    for d, r in prof:
        c = Vector((0, -d, -.55 * d * d))
        rows.append([c + Vector((r * (1 + .035 * math.sin(3 * t + d * 40)) * math.cos(t), 0, r * (1 - .25 * max(0, (d - .3) / .16)) * math.sin(t))) for t in np.linspace(0, math.tau, 28, endpoint=False)])
    loft(bm, rows, RUBBER, cap=False)
    w = Vector((0, -.46, -.116))
    kit.ball(bm, Matrix.Translation(w + Vector((0, -.050, -.012))), (.098, .125, .060), RUBBER, 18)
    for k in range(4):
        x = (k - 1.5) * .0215
        sweep(bm, smooth([w + Vector(p) for p in ((x, -.085, -.012), (x * 1.15, -.130, -.020), (x * 1.2, -.160 + .010 * abs(k - 1.4), -.045), (x * 1.15, -.165 + .012 * abs(k - 1.4), -.075))], 4), .0118, RUBBER, 12)
    sweep(bm, smooth([w + Vector(p) for p in ((s * .038, -.030, -.012), (s * .068, -.066, -.022), (s * .066, -.100, -.040))], 4), .0135, RUBBER, 12)


b = bmesh.new()
for a in GLOVES:
    for s in (1, -1):
        f = facing(face(a, AP - .010, 1.215), away(a)) @ T3(s * .27)
        revolve(b, [(.150, .002), (.150, .016), (.143, .024), (.122, .024), (.116, .016), (.116, -.020), (.150, -.020), (.150, .002)], [kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.DARK, kit.SHADE, kit.SHADE], f, 48, closed=False)
        for j in range(6):
            kit.fastener(b, f @ kit.RZ(60 * j + 30) @ T3(.136, 0, .0235), .006)
        kit.place(kit.count("Glove"), kit.again(f"Glove_{s}", lambda m, s=s: glove(m, s)), Matrix.Translation(f.translation - away(a) * .02) @ kit.RZ(a - 90))
finish(b, "GloveRings")

# the hatch: a find comes in on a cart, goes through here, and no air goes with it
b = bmesh.new()
L = facing(face(90, AP, 1.235), Y)
rounded(b, L @ T3(0, -.005, .21), (.70, .64, .54), kit.PEARL, .060, 5)
rounded(b, L @ T3(0, -.005, -.10), (.74, .66, .14), kit.SHADE, .030, 4)
rounded(b, L @ T3(0, -.335, .22), (.46, .05, .40), kit.SHADE, .012, 3)
revolve(b, [(.285, .478), (.285, .500), (.275, .510), (.245, .510), (.235, .500), (.235, .10), (0, .10)], [kit.BRONZE] * 4 + [kit.SHADE, kit.DARK], L, 56, closed=False)
for s in (1, -1):
    rounded(b, L @ T3(s * .29, .24, .482), (.060, .060, .012), kit.DARK, .004)
    rounded(b, L @ T3(s * .29, .24, .489), (.036, .036, .010), kit.FIELD if s > 0 else kit.SHADE, .004)
rounded(b, L @ T3(0, -.355, .36), (.62, .030, .34), kit.BRONZE, .006, 3)
finish(b, "Chamber_Hatch")
block("Collision_Chamber_Hatch", L @ T3(0, -.2, .22), (.74, 1.1, .60))
p = L @ T3(.262, 0, .512)
lid = pivot("Chamber_Lock", p.translation, rot=p.to_euler())
b = bmesh.new()
q = T3(-.262)
revolve(b, [(0, .004), (.252, .004), (.262, .012), (.262, .034), (.250, .046), (.190, .052), (.180, .046), (.118, .046), (.112, .040), (0, .040)], [kit.DARK, kit.SHADE, kit.SHADE, kit.SHADE, kit.PEARL, kit.PEARL, kit.PEARL, kit.BRONZE, kit.TINT], q, 56, closed=False)
for k in range(3):
    sweep(b, smooth([q @ kit.RZ(120 * k + 30) @ Vector(v) for v in ((.135, 0, .046), (.150, 0, .088), (.150, .11, .092), (.110, .19, .092))], 5), .010, kit.BRONZE, 12)
rounded(b, T3(.005, 0, .020), (.06, .14, .030), kit.BRONZE, .008, 3)
finish(b, "Chamber_Lock_Lid", lid)
e0 = lid.rotation_euler.copy()
e1 = (p.to_3x3() @ Matrix.Rotation(math.radians(105), 3, "Y")).to_euler("XYZ", e0)
clip("Chamber_Lock_Open", lid, "rotation_euler", [(1, tuple(e0)), (30, tuple(e1))])

# inside: a stand whose arms close on whatever it is given, and a tray that turns to the gloves
b = bmesh.new()
revolve(b, [(.30, .90), (.30, .925), (.28, .935), (.18, .945), (.15, .97), (.15, 1.035), (.14, 1.045), (.095, 1.045), (.090, 1.040), (0, 1.040)], [kit.SHADE, kit.BRONZE, kit.PEARL, kit.PEARL, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.DARK, kit.DARK], Matrix.Translation(C), 56, closed=False)
for k in range(3):
    M = Matrix.Translation(C) @ kit.RZ(120 * k + 75)
    sweep(b, smooth([M @ Vector(v) for v in ((.20, 0, .935), (.215, 0, 1.10), (.19, 0, 1.40), (.17, 0, 1.66))], 6), .0095, kit.SHADE, 14)
    for z, r in ((1.24, .206), (1.62, .172)):
        sweep(b, [M @ Vector((r, 0, z)), M @ Vector((.088, 0, z))], .006, kit.BRONZE, 12)
        rounded(b, M @ T3(.083, 0, z), (.012, .040, .045), RUBBER, .005, 2)
        revolve(b, [(0, -.014), (.015, -.014), (.015, .014), (0, .014)], kit.BRONZE, M @ T3(r, 0, z) @ Matrix.Rotation(math.pi / 2, 4, "X"), 18, closed=False)
finish(b, "Chamber_Stand")
tray = pivot("Chamber_Tray", C + Z * .905)
b = bmesh.new()
revolve(b, [(.50, .002), (.50, .020), (.506, .026), (.52, .026), (.526, .016), (1.10, .016), (1.106, .026), (1.122, .026), (1.128, .020), (1.128, .002)], [kit.BRONZE] * 4 + [kit.PEARL] + [kit.BRONZE] * 4, Matrix(), 96, closed=False)
for k, r in ((.4, .075), (2.2, .060), (3.6, .075), (5.0, .050)):                # dishes, most of them empty
    q = T3(.84 * math.cos(k), .84 * math.sin(k), .016)
    revolve(b, [(0, .002), (r * .8, .002), (r, .012), (r, .024), (r - .004, .025), (r - .006, .014), (r * .78, .006), (0, .006)], kit.SHADE, q, 36, closed=False)
for j, (l, r, m) in enumerate(((.20, .0045, kit.BRONZE), (.24, .0040, kit.SHADE), (.17, .0055, kit.BLUE))):        # a brush, a needle, a knife
    q = T3(.80, 0, .022) @ T3(0, 0)
    M = kit.RZ(74 + 6 * j) @ T3(.84, 0, .022) @ kit.RZ(8 * j - 6)
    sweep(b, [M @ Vector((-l / 2, 0, 0)), M @ Vector((l / 2, 0, 0))], r, m, 12)
    sweep(b, [M @ Vector((l / 2, 0, 0)), M @ Vector((l / 2 + .05, 0, 0))], r * (.5 if j else 1.5), kit.SHADE if j else WOOD, 10)
M = kit.RZ(250) @ T3(.82, 0, .016)               # a saw with a wire for cutting ice
sweep(b, smooth([M @ Vector(v) for v in ((-.11, -.04, .012), (-.11, .07, .012), (.11, .07, .012), (.11, -.04, .012))], 6), .007, kit.SHADE, 12)
sweep(b, [M @ Vector((-.11, -.036, .012)), M @ Vector((.11, -.036, .012))], .0009, kit.BRONZE, 6)
finish(b, "Chamber_Tray_Mesh", tray)
clip("Chamber_Tray_Turn", tray, "rotation_euler", [(1, (0, 0, 0)), (60, (0, 0, math.pi / 2))])
for k, a in enumerate(GLOVES, 1):
    empty(f"Stand_{k:02d}", face(a, AP + .42), -away(a))
empty("Interact_Chamber_Lock", face(90, AP + 1.15), -Y)
empty("Find_Place_01", C + Z * 1.045, (0, 1, 0))

# ================================================================ the sample table: a round one, so that nobody sits at its head
b = bmesh.new()
M = Matrix.Translation(TABLE)
revolve(b, [(.52, 0), (.52, .05), (.44, .09), (.24, .16), (.20, .40), (.24, .70), (.50, .84), (.94, .865), (.985, .878), (1.0, .895), (1.0, .915), (.988, .928), (.970, .930), (.960, .920), (.02, .920)],
        [kit.DARK, kit.SHADE, kit.PEARL, kit.PEARL, kit.PEARL, kit.PEARL, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.EDGE, kit.EDGE], M, 96, closed=False)
AIM = kit.RZ(0)                                  # whoever stands at its aft side reads the glass upright
pane(b, M @ AIM @ T3(0, 0, .9205) @ kit.RZ(180), 1.18, "world", "SampleTable")
for a in (35, 145, 215, 325):
    f = M @ kit.RZ(a) @ T3(.80, 0, .9205) @ kit.RZ(90)
    for j in range(3):
        kit.button(b, f @ T3((j - 1) * .045, 0), .011, (kit.FIELD, kit.PALE, kit.PALE)[j])
q = M @ kit.RZ(262) @ T3(.72, 0, .920)
revolve(b, [(0, .002), (.090, .002), (.104, .010), (.104, .018), (.098, .018), (.088, .008), (0, .008)], kit.SHADE, q, 40, closed=False)
finish(b, "SampleTable")
convex("Collision_SampleTable", [TABLE + Vector((.98 * math.cos(t), .98 * math.sin(t), z)) for t in np.linspace(0, math.tau, 16, endpoint=False) for z in (0, .93)])
for k, a in enumerate((90, 215, 325), 5):
    d = away(a)
    empty(f"Stand_{k:02d}", TABLE + d * 1.34, -d)
empty("Find_Place_02", q.translation + Z * .010, (0, 1, 0))
empty("Find_Place_03", TABLE + Z * 1.10, (0, 1, 0))

# ================================================================ three instruments, each for one question

def bench_at(y, name):
    F = S.at(8, y)
    b = bmesh.new()
    home.unit(b, F, 2.46, .88, .76, [(-1.19, -.40, .10, .86, "door"), (-.40, .40, .10, .48, "drawer"), (-.40, .40, .48, .86, "blue"), (.40, 1.19, .10, .86, "door")], name=name)
    return F, b, (lambda x, d, z=.924: F @ T3(x, -d, z))


F, b, on = bench_at(1.85, "Bench_Look")          # LOOK: a column of lenses, and two eyepieces that fit everybody's eyes
m = on(-.25, .36)
revolve(b, [(0, .002), (.24, .002), (.25, .012), (.25, .045), (.235, .060), (.15, .070), (.14, .085), (.14, .30), (.165, .315), (.165, .345), (.13, .360), (.118, .375), (.118, .62), (.145, .635), (.145, .675), (.105, .69), (.095, .71), (.095, 1.02), (.125, 1.035), (.125, 1.075), (.082, 1.09), (.075, 1.10), (.075, 1.36), (.095, 1.375), (.095, 1.41), (.05, 1.44), (.03, 1.45), (.03, 1.54), (0, 1.54)],
        [kit.DARK, kit.SHADE, kit.SHADE, kit.SHADE, kit.SHADE, kit.PEARL, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.PEARL, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.PEARL, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.PEARL, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE, kit.DARK, kit.DARK], m, 48, closed=False)
q = m @ facing((0, -.135, .19), -Y)              # the sample goes in by a small drawer
rounded(b, q, (.15, .12, .05), kit.SHADE, .014, 3)
kit.pull(b, q @ T3(0, 0, .024), .08)
rounded(b, m @ T3(0, -.155, .46), (.20, .13, .13), kit.SHADE, .026, 4)
for s in (1, -1):
    d = Vector((0, -.82, .57)).normalized()
    p0 = m @ Vector((s * .032, -.19, .48))
    sweep(b, [p0, p0 + d * .13], .020, kit.DARK, 24)
    sweep(b, [p0 + d * .115, p0 + d * .155], .025, RUBBER, 24)
    for z, r in ((.17, .040), (.42, .030)):
        revolve(b, [(0, -.03), (r - .004, -.03), (r, -.024), (r, .024), (r - .004, .03), (0, .03)], kit.BRONZE, m @ T3(s * .185, 0, z) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 32, closed=False)
    sweep(b, smooth([m @ Vector(v) for v in ((s * .10, .06, .80), (s * .20, .12, .78), (s * .24, .20, .50), (s * .24, .30, .10))], 6), .010, kit.DARK, 12)
arm = on(.62, .50)
sweep(b, smooth([arm @ Vector(v) for v in ((0, .30, 0), (0, .30, .26), (0, .24, .36), (0, .12, .38))], 6), .014, kit.SHADE, 16)
q = arm @ facing((0, .08, .40), (-.18, -1, .18))
rounded(b, q @ T3(0, 0, -.012), (.62, .33, .026), kit.SHADE, .010, 3)
pane(b, q @ T3(0, 0, .0012), .56, "find", "Bench_Look_Fittings")
for k in range(5):                               # slides in a rack
    rounded(b, on(.25 + .03 * k, .34, .965) @ Matrix.Rotation(.12, 4, "Y"), (.004, .10, .075), kit.TINT, .001, 1)
rounded(b, on(.31, .34, .934), (.20, .12, .020), WOOD, .004)
finish(b, "Bench_Look_Fittings")
empty("Stand_08", F @ Vector((-.25, -1.05, 0)), F.to_3x3() @ Y)

F, b, on = bench_at(-1.35, "Bench_Listen")       # WEIGH AND LISTEN: a balance under glass, and two horns that listen to one small thing
m = on(-.62, .38)
w, d, h = .74, .44, .62
rounded(b, m @ T3(0, 0, .020), (w, d, .040), WOOD, .008, 3)
for x in (-1, 1):
    for y in (-1, 1):
        rounded(b, m @ T3(x * (w / 2 - .010), y * (d / 2 - .010), h / 2 + .02), (.016, .016, h - .03), kit.BRONZE, .003)
    rounded(b, m @ T3(x * (w / 2 - .010), 0, h), (.018, d, .018), kit.BRONZE, .004)
    rounded(b, m @ T3(0, x * (d / 2 - .010), h), (w, .018, .018), kit.BRONZE, .004)
for (x, y, sx, sy) in ((0, -1, w - .03, 0), (0, 1, w - .03, 0), (-1, 0, 0, d - .03), (1, 0, 0, d - .03)):
    c = m @ T3(x * (w / 2 - .010), y * (d / 2 - .010), h / 2 + .02)
    vs = [(-sx / 2, -sy / 2, -h / 2 + .03), (sx / 2, sy / 2, -h / 2 + .03), (sx / 2, sy / 2, h / 2 - .03), (-sx / 2, -sy / 2, h / 2 - .03)]
    b.faces.new([b.verts.new(c @ Vector(v)) for v in vs]).material_index = kit.GLASS
revolve(b, [(.060, .040), (.055, .052), (.016, .070), (.012, .10), (.011, .46), (.018, .47), (.018, .49), (0, .50)], kit.BRONZE, m, 28, closed=False)
tilt = .05
beam = m @ T3(0, 0, .470) @ Matrix.Rotation(tilt, 4, "Y")
loft(b, [[beam @ Vector((x, y * .005, z * (.020 - .05 * abs(x)))) for y, z in ((1, 1), (1, -1), (-1, -1), (-1, 1))] for x in np.linspace(-.27, .27, 9)], kit.BRONZE)
for s in (1, -1):
    top = beam @ Vector((s * .265, 0, 0))
    for k in range(3):
        a = math.tau * k / 3 + .5
        sweep(b, [top, top + Vector((.075 * math.cos(a), .075 * math.sin(a), -.27))], .0012, kit.BRONZE, 5)
    revolve(b, [(0, .002), (.060, .002), (.080, .012), (.080, .016), (.058, .007), (0, .007)], kit.BRONZE, Matrix.Translation(top - Z * .280), 36, closed=False)
for k, (r, hh) in enumerate(((.020, .045), (.016, .036), (.013, .030), (.010, .024), (.008, .018))):        # its weights, in a row
    revolve(b, [(0, .001), (r, .001), (r, hh * .7), (r * .5, hh * .78), (r * .35, hh * .9), (r * .5, hh), (0, hh)], kit.BRONZE, m @ T3(-.22 + .055 * k, -.14, .040), 24, closed=False)
m = on(.48, .40)
rounded(b, m @ T3(0, 0, .015), (1.06, .44, .030), kit.SHADE, .010, 3)
revolve(b, [(0, .03), (.045, .03), (.045, .036), (.014, .045), (.012, .15), (.050, .165), (.050, .172), (0, .172)], [kit.BRONZE] * 7, m, 32, closed=False)
kit.ball(b, m @ T3(0, 0, .198), (.052, .040, .046), kit.DARK, 12)               # the thing they listen to: a stone that somebody swears has a beat
for s in (1, -1):                                # the horns: as long as an arm, so that a whisper fills them
    q = m @ T3(s * .09, 0, .20) @ Matrix.Rotation(s * math.pi / 2, 4, "Y")
    revolve(b, [(0, .0), (.012, .0), (.016, .05), (.026, .14), (.046, .24), (.084, .33), (.142, .395), (.205, .425), (.210, .425), (.206, .418), (.142, .380), (.080, .310), (.040, .22), (.020, .12), (0, .10)], [kit.SHADE] * 2 + [kit.BRONZE] * 7 + [kit.UMBER] * 5, q, 56, closed=False)
    sweep(b, [m @ Vector((s * .27, .0, .03)), m @ Vector((s * .27, 0, .172))], .012, kit.SHADE, 16)
    revolve(b, [(.036, -.012), (.044, -.008), (.044, .008), (.036, .012)], kit.SHADE, q @ T3(0, 0, .18), 32, closed=False)
    sweep(b, smooth([m @ Vector(v) for v in ((s * .11, 0, .188), (s * .12, .10, .17), (s * .14, .18, .08), (s * .16, .20, .03))], 6), .006, kit.DARK, 10)
q = m @ facing((0, .225, .66), (0, -1, .06))
sweep(b, [m @ Vector((0, .255, 0)), m @ Vector((0, .255, .60))], .014, kit.SHADE, 14)
rounded(b, q @ T3(0, 0, -.012), (.58, .31, .026), kit.SHADE, .010, 3)
pane(b, q @ T3(0, 0, .0012), .52, "signal", "Bench_Listen_Fittings")
finish(b, "Bench_Listen_Fittings")
empty("Stand_09", F @ Vector((.48, -1.05, 0)), F.to_3x3() @ Y)

F, b, on = bench_at(-4.55, "Bench_Heat")         # HEAT: a furnace with a window, and a column that shows how hot without a number
m = F @ facing((-.30, -.66, 1.30), -Y)
rounded(b, m @ T3(0, -.355, -.27), (.72, .060, .56), kit.DARK, .012, 3)
revolve(b, [(0, -.60), (.36, -.60), (.385, -.58), (.385, -.06), (.40, -.05), (.40, .0), (.385, .012), (.285, .012), (.275, .0), (.255, -.02), (.255, -.46), (0, -.46)],
        [kit.SHADE, kit.SHADE, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.DARK, kit.UMBER, HOT, HOT], m, 56, closed=False)
for z in (-.45, -.25):
    revolve(b, [(.386, -.02), (.396, -.016), (.396, .016), (.386, .02)], kit.SHADE, m @ T3(0, 0, z), 56, closed=False)
sweep(b, smooth([m @ Vector(v) for v in ((0, .36, -.36), (0, .80, -.36), (0, 1.20, -.42), (0, 1.92, -.44))], 8), .075, kit.SHADE, 28)
m2 = F @ facing((.42, -.30, 0), -Y)              # the column
rounded(b, m2 @ T3(0, 1.34, -.06), (.16, .84, .10), kit.SHADE, .016, 4)
rounded(b, m2 @ T3(0, 1.34, -.008), (.060, .74, .008), kit.DARK, .003)
rounded(b, m2 @ T3(0, 1.17, -.003), (.034, .40, .006), HOT, .002)
for k in range(9):
    rounded(b, m2 @ T3(.052, .99 + .088 * k, -.0085), (.026 if k % 4 else .038, .006, .006), kit.BRONZE, .001, 1)
for x, l in ((.72, .46), (.84, .40)):            # tongs, and what keeps the hands
    q = F @ facing((x, -.030, 1.62), -Y)
    revolve(b, [(0, -.03), (.010, -.03), (.010, .03), (.016, .034), (0, .036)], kit.BRONZE, q, 16, closed=False)
    for s in (1, -1):
        sweep(b, smooth([q @ Vector(v) for v in ((s * .004, -.012, .018), (s * .030, -.10, .018), (s * .012, -l * .62, .018), (s * .030, -l, .018))], 6), .0055, kit.SHADE, 10)
for s in (0, 1):
    q = F @ facing((1.0 + .11 * s, -.040, 1.62), -Y)
    loft(b, [[q @ Vector((w_ * math.cos(t), y, .010 + d_ * math.sin(t))) for t in np.linspace(0, math.tau, 20, endpoint=False)] for y, w_, d_ in ((0, .050, .018), (-.02, .060, .024), (-.18, .046, .024), (-.24, .052, .026), (-.34, .050, .022), (-.38, .034, .014), (-.39, .012, .006))], home.LEATHER)
for k in range(4):                               # what came out of it, in the order in which it cooled
    revolve(b, [(0, .002), (.030, .002), (.042, .060), (.046, .064), (.042, .064), (.030, .012), (0, .012)], (kit.PALE, kit.PALE, kit.UMBER, kit.UMBER)[k], on(.30 + .12 * k, .62), 28, closed=False)
finish(b, "Bench_Heat_Fittings")
q = m @ T3(-.35, 0, .022)
fd = pivot("Furnace_Door", q.translation, rot=q.to_euler())
b = bmesh.new()
q0 = T3(.35)
revolve(b, [(0, -.004), (.30, -.004), (.325, .004), (.325, .050), (.31, .064), (.155, .070), (.145, .062), (.110, .062), (.104, .054), (0, .054)], [kit.UMBER, kit.SHADE, kit.SHADE, kit.SHADE, kit.PEARL, kit.BRONZE, kit.BRONZE, kit.BRONZE, HOT], q0, 56, closed=False)
rounded(b, T3(.0, 0, .020), (.08, .18, .050), kit.BRONZE, .012, 3)
kit.sweep(b, smooth([q0 @ Vector(v) for v in ((.245, -.10, .060), (.245, -.10, .120), (.245, .10, .120), (.245, .10, .060))], 5), .013, RUBBER, 16)
finish(b, "Furnace_Door_Mesh", fd)
e0 = fd.rotation_euler.copy()
clip("Furnace_Open", fd, "rotation_euler", [(1, tuple(e0)), (34, tuple((q.to_3x3() @ Matrix.Rotation(-math.radians(112), 3, "Y")).to_euler("XYZ", e0)))])
block("Collision_Furnace", F @ T3(-.30, -.38, 1.35), (.80, .74, .84))
empty("Stand_10", F @ Vector((-.20, -1.15, 0)), F.to_3x3() @ Y)

# ================================================================ the cold store: everything that was ever brought here, each with the place it came from
b, labels = bmesh.new(), []
rnd = random.Random(12)
WID, DEP, OPEN = 1.94, .74, (1, 3, 1)            # one drawer can be opened: cabinet, row, column
for c in range(5):
    F = S.at(5.95 - 2.0 * c, -8.15)
    rounded(b, F @ T3(0, -DEP / 2 + .03, .05), (WID - .03, DEP - .08, .10), kit.DARK, .005)
    for s in (1, -1):
        rounded(b, F @ T3(s * (WID / 2 - .020), -DEP / 2, 1.18), (.040, DEP, 2.16), kit.PEARL, .012, 3)
    rounded(b, F @ T3(0, -DEP / 2, 2.12), (WID - .02, DEP + .012, .28), kit.SHADE, .020, 4)
    rounded(b, F @ T3(0, -DEP + .002, 2.005), (WID - .10, .020, .020), kit.COOL, .005)
    kit.vent(b, flat_at(F @ facing((-.55, -DEP - .006, 2.06), -Y)), 1.10, .13, 4)
    rounded(b, F @ T3(0, -.10, 1.05), (WID - .07, .04, 1.90), kit.DARK, .004)
    for r in range(8):
        for k in range(4):
            W, V = (WID - .09) / 4, .2325
            x, z = (k - 1.5) * W, .135 + V * (r + .5)
            f = F @ facing((x, -DEP + .012, z), -Y)
            n = (c * 32 + r * 4 + k)
            ours = (c, r, k) in ((1, 4, 1), (1, 4, 2), (1, 3, 1))
            if (c, r, k) == OPEN:
                box_ = F @ T3(x, -DEP + .012, z)
                continue
            rounded(b, f @ T3(0, 0, -.016), (W - .010, V - .010, .042), kit.PALE if (n * 7) % 11 else kit.PEARL, .008, 3)
            kit.framed(b, flat_at(f @ T3(-.10, -.075, .005)), .20, .036, r=.016, rim=.005, high=.004, fill=kit.DARK, bend=1, mat=kit.BRONZE)
            if not ours and rnd.random() < .86:
                labels.append((f @ T3(0, .040, .0068), rnd.randrange(20)))
    block(f"Collision_ColdStore_{c + 1}", F @ T3(0, -DEP / 2, 1.13), (WID, DEP, 2.26))
    if c < 4:
        rounded(b, F @ T3(-1.0, -DEP / 2 - .02, 1.13), (.055, DEP - .10, 2.20), kit.BLUE, .010, 3)
for m, k in labels:
    sheet_face(b, flat_at(m @ T3(-.095, -.0278)), .19, .0555, R_LABEL[k])
finish(b, "ColdStore")
drawer = pivot("Drawer", box_.translation, rot=box_.to_euler())
b = bmesh.new()
W, V = (WID - .09) / 4, .2325
f = facing((0, 0, 0), -Y)
rounded(b, f @ T3(0, 0, -.016), (W - .010, V - .010, .042), kit.PALE, .008, 3)
kit.framed(b, flat_at(f @ T3(-.10, -.075, .005)), .20, .036, r=.016, rim=.005, high=.004, fill=kit.DARK, bend=1, mat=kit.BRONZE)
for s in (1, -1):
    rounded(b, T3(s * (W / 2 - .016), .32, -.020), (.010, .60, .15), kit.SHADE, .003)
rounded(b, T3(0, .32, -.095), (W - .03, .60, .010), kit.SHADE, .003)
rounded(b, T3(0, .615, -.020), (W - .03, .010, .15), kit.SHADE, .003)
for k in range(3):
    for y in (.12, .48):
        rounded(b, T3((k - 1) * .135, y, -.074), (.110, .030, .034), RUBBER, .008, 3)
finish(b, "Drawer_Mesh", drawer)
p0 = drawer.location.copy()
clip("Drawer_Open", drawer, "location", [(1, tuple(p0)), (24, tuple(p0 + Y * .46))])
empty("Stand_11", box_ @ Vector((0, -.95, -box_.translation.z)), (0, -1, 0))

# ================================================================ where the arguing is done: the wall of open questions, and a desk for three
W0, V0, MID = 5.10, 1.30, Vector((-3.75, 8.15))
b = bmesh.new()
m = wall(*MID, 1.56)
rounded(b, m @ T3(0, 0, .010), (W0, V0, .020), home.WOOL, .004)
for s in (1, -1):
    rounded(b, m @ T3(0, s * (V0 / 2 + .010), .016), (W0 + .060, .030, .036), WOOD, .007, 3)
    rounded(b, m @ T3(s * (W0 / 2 + .010), 0, .016), (.030, V0 + .05, .036), WOOD, .007, 3)
spots = [(-2.19, .42, .52, 3), (-1.62, .38, .50, -3), (-2.17, .02, .50, 2), (-1.61, -.02, .52, 2), (-1.66, -.42, .50, -2), (2.17, .42, .52, -3), (1.62, .36, .50, 2), (2.19, -.01, .50, 3), (1.63, -.06, .50, -3), (2.10, -.43, .50, 2)]


def pin(bm, k, x, y, w, turn, lift=.020, mat=None):
    h = w * CELL[1] / CELL[0]
    q = m @ T3(x, y, lift) @ kit.RZ(turn)
    at = flat_at(q @ T3(-w / 2, -h / 2))
    bend = lambda u, v, l: at(u, v, .0035 + .016 * (1 - v / h) ** 3 * (1 + .5 * (u / w)) + l)     # noqa: E731  paper stands off at its lower edge
    lay = bm.loops.layers.uv.verify()
    rect = R_NOTE[k]
    vs = [[[bm.verts.new(bend(w * i / 4, h * j / 6, l)) for j in range(7)] for i in range(5)] for l in (0, -.0012)]
    for side_, grid in enumerate(vs):
        for i in range(4):
            for j in range(6):
                c = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                f = bm.faces.new([grid[a][b_] for a, b_ in (c if not side_ else c[::-1])])
                f.material_index = SHEETS
                for l, (a, b_) in zip(f.loops, c if not side_ else c[::-1]):
                    l[lay].uv = (rect[0] + 3 + (rect[2] - 6) * a / 4) / SHEET[0], 1 - (rect[1] + rect[3] - 3 - (rect[3] - 6) * b_ / 6) / SHEET[1]
    top = q @ T3(0, h / 2 - .018, .0035)
    revolve(bm, [(.010, .0), (.010, .005), (.0085, .007), (0, .007)], kit.BRONZE if mat is None else mat, top, 20, closed=False)
    return top.translation


for k, (x, y, w, t) in enumerate(spots):
    pin(b, k, x, y, w, t)
for x in (-.9, .9):                              # two small lights that lean over it
    sweep(b, smooth([m @ Vector(v) for v in ((x, V0 / 2 + .03, .01), (x, V0 / 2 + .16, .10), (x, V0 / 2 + .17, .26))], 6), .009, kit.BRONZE, 12)
    rounded(b, m @ T3(x, V0 / 2 + .165, .27), (.60, .036, .050), kit.SHADE, .012, 3)
    rounded(b, m @ T3(x, V0 / 2 + .144, .27), (.56, .006, .030), kit.LIT, .002)
finish(b, "QuestionWall")

D = Vector((-3.75, 4.55, 0))
b = bmesh.new()
home.board_(b, Matrix.Translation(D), 2.60, 1.00, .74, 2, "Desk", .16, WOOD)
on = lambda x, y, t=0, z=.7405: Matrix.Translation(D) @ T3(x, y, z) @ kit.RZ(t)     # noqa: E731
for x, y, t, n in ((-.72, -.10, 6, 5), (.02, .06, -4, 11), (.30, -.16, 12, 8)):       # papers, some of them turned over
    q = on(x, y, t)
    rounded(b, q @ T3(0, 0, .0012 * n / 2), (.21, .297, .0012 * n), kit.PEARL, .0005, 1)
for x, y, t, w_, d_, h_, c in ((-1.02, .22, 8, .17, .24, .032, kit.BLUE), (-1.01, .22, -3, .16, .23, .026, kit.UMBER), (-1.03, .21, 12, .14, .20, .020, home.LEATHER)):
    z = .7405 + {.032: 0, .026: .0325, .020: .059}[h_]
    rounded(b, on(x, y, t, z) @ T3(0, 0, h_ / 2), (w_, d_, h_), c, .004)
    rounded(b, on(x, y, t, z) @ T3(.004, 0, h_ / 2), (w_ - .004, d_ - .008, h_ - .007), kit.PEARL, .001, 1)
for x, y, a, c, drink in ((-.36, .24, 40, kit.BLUE, COFFEE), (.66, .20, 200, kit.PEARL, TEA)):
    home.cup(b, on(x, y, a), c, False)
    revolve(b, [(.0349, .061), (0, .0611)], drink, on(x, y, a), 40, closed=False)
home.cup(b, on(1.02, -.26, 120), kit.TEAL, False)
for k, l in enumerate((.176, .160, .147, .131, .116, .098, .083, .064, .046, .034)):        # somebody uses a pencil to its end, and then can't throw it away
    q = on(.74 + .026 * k, .02 - .088 + l / 2, 0)
    rows = [[q @ Vector((.0038 * r * math.cos(t), y, .0040 + .0038 * r * math.sin(t))) for t in np.linspace(0, math.tau, 6, endpoint=False)] for y, r in ((-l / 2, 1), (l / 2 - .018, 1), (l / 2, .08))]
    loft(b, rows, lambda i, j, k=k: (kit.BLUE, kit.UMBER, kit.BLUE, kit.RED, kit.BLUE)[k % 5] if i == 0 else home.DRY)
q = on(.855, .145, 0)
rounded(b, q @ T3(0, 0, .004), (.30, .014, .008), WOOD, .002)          # and a strip that they are lined up on
finish(b, "DeskThings")
for k, (x, y, a, way) in enumerate(((-.70, -.86, 90, 55), (.55, -.86, 90, -50), (1.72, .05, 180, 60)), 1):
    home.seat_turn(k, D.x + x, D.y + y, a, way)

# ================================================================ by the door: wash, dress, and only then go in
b = bmesh.new()
F = S.at(5.35, 8.15)
home.unit(b, F, 2.70, .90, .56, [(-1.31, -.45, .10, .88, "door"), (-.45, .45, .10, .36, "drawer"), (-.45, .45, .36, .62, "drawer"), (-.45, .45, .62, .88, "blue"), (.45, 1.31, .10, .88, "door")], name="CleanBench")
hang = F @ facing((0, 0, 1.52), -Y)              # boxes that hand out gloves, one size each
for k in range(4):
    q = hang @ T3(-.80 + .36 * k, 0, .075)
    rounded(b, q, (.31, .24, .15), (kit.PEARL, kit.PALE, kit.PEARL, kit.PALE)[k], .012, 3)
    revolve(b, [(.060, .074), (.060, .082), (.052, .086), (.046, .080), (0, .076)], [kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.DARK], q @ T3(0, -.02), 32, closed=False)
    for j in range(k + 1):                       # how many dots, how large the hand
        rounded(b, q @ T3((j - k / 2) * .030, .085, .076), (.018, .018, .005), kit.BLUE, .004, 2)
    kit.cloth(b, [[q @ Vector((.03 * (u - .5) * (1 + v), -.02 - .035 * v, .082 + .028 * math.sin(v * 2.4))) for v in np.linspace(0, 1, 5)] for u in np.linspace(0, 1, 4)], .002, home.LINEN)
revolve(b, [(0, .002), (.19, .002), (.21, .012), (.21, .10), (.204, .104), (.198, .098), (.17, .038), (0, .032)], kit.PEARL, F @ T3(.85, -.30, .924), 44, closed=False)
sweep(b, smooth([F @ Vector(v) for v in ((.85, -.05, .92), (.85, -.05, 1.18), (.85, -.11, 1.24), (.85, -.22, 1.23), (.85, -.25, 1.16))], 6), .011, kit.BRONZE, 16)
for k in range(5):                               # smocks on their hooks: five hooks, and one of them is empty
    q = S.at(8, 6.85 - .50 * k) @ facing((0, 0, 1.74), -Y)
    sweep(b, smooth([q @ Vector(v) for v in ((0, .03, 0), (0, .03, .05), (0, -.01, .075), (0, .025, .095))], 5), .008, kit.BRONZE, 12)
    revolve(b, [(0, .004), (.030, .004), (.034, 0)], kit.BRONZE, q @ T3(0, .03), 24, closed=False)
    if k == 3:
        continue
    rr = random.Random(k)
    w1, l1 = rr.uniform(.20, .23), rr.uniform(.98, 1.10)
    grid = []
    for v in np.linspace(0, 1, 15):
        half = .045 + (w1 - .045) * min(1, v / .14) ** .6 * (1 + .12 * v)
        grid.append([q @ Vector((half * u, -.008 - l1 * v - .03 * abs(u) * (1 - v) * min(1, v / .1), .060 + .030 * math.sin(u * 9 + k) * min(1, .2 + v) * (.5 + .5 * v) + .022 * math.cos(u * 2))) for u in np.linspace(-1, 1, 23)])
    kit.cloth(b, grid, .004, home.LINEN if k != 1 else kit.BLANKET)
finish(b, "CleanSide")
b = bmesh.new()                                  # the line that nobody crosses with dirty hands, and the way a find is carried
for x0, y0, x1, y1 in ((-.9, 4.10, 4.9, 4.10), (-.9, 4.16, 4.9, 4.16), (1.35, 4.22, 1.35, 7.95), (2.65, 4.22, 2.65, 7.95), (1.35, 1.55, 1.35, 4.04), (2.65, 1.55, 2.65, 4.04)):
    kit.box(b, ((x0 + x1) / 2, (y0 + y1) / 2, .0015), (abs(x1 - x0) + .030, abs(y1 - y0) + .030, .009), kit.BRONZE, .002)
finish(b, "FloorLines", recalc=False)

b = bmesh.new()                                  # the deck where people stand for hours is soft and dark: one ring round the chamber, one round the table
for at, r0, r1 in ((C, 1.34, 2.50), (TABLE, .50, 1.85)):
    revolve(b, [(r0, .0065), (r1, .0065)], RUBBER, Matrix.Translation(at), 112, closed=False)
    revolve(b, [(r1 - .002, .004), (r1, .0105), (r1 + .030, .0105), (r1 + .036, .001)], kit.BRONZE, Matrix.Translation(at), 112, closed=False)
for y in (1.85, -1.35, -4.55):
    rounded(b, T3(6.72, y, .002), (.86, 2.30, .010), RUBBER, .003, 2)
finish(b, "StandingMats")
F = S.at(-9.42, -4.05)
home.settee("WindowSeat", F @ T3(0, -.20, 0), 4.50, 6, .70, .80)
b = bmesh.new()                                  # a ledge behind it, for an elbow, a cup, a book
rounded(b, F @ T3(0, -.105, .38), (4.48, .17, .74), kit.PALE, .006)
rounded(b, F @ T3(0, -.100, .765), (4.56, .186, .030), WOOD, .010, 3)
home.cup(b, F @ T3(1.3, -.10, .781) @ kit.RZ(70), kit.TEAL, False)
for k, (w_, d_, h_, c) in enumerate(((.15, .21, .026, kit.UMBER), (.13, .19, .018, kit.BLUE))):
    rounded(b, F @ T3(-.9, -.10, .781 + .0265 * k + h_ / 2) @ kit.RZ(84 - 9 * k), (w_, d_, h_), c, .003)
finish(b, "WindowLedge")


def stool(bm):
    revolve(bm, [(0, .0), (.20, .0), (.205, .008), (.20, .020), (.06, .045), (.030, .070), (.026, .30), (.032, .31), (.032, .56), (.05, .575), (.15, .585), (.165, .592)], [kit.DARK, kit.SHADE, kit.SHADE, kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, kit.PEARL, kit.SHADE, kit.SHADE, kit.SHADE], Matrix(), 44, closed=False)
    revolve(bm, [(.165, .592), (.184, .600), (.190, .622), (.180, .646), (.14, .656), (0, .650)], home.LEATHER, Matrix(), 44, closed=False)
    sweep(bm, [Vector((.135 * math.cos(t), .135 * math.sin(t), .22)) for t in np.linspace(0, math.tau, 33)], .009, kit.BRONZE, 12)
    for k in range(3):
        sweep(bm, [Vector((.028 * math.cos(2.1 * k), .028 * math.sin(2.1 * k), .22)), Vector((.135 * math.cos(2.1 * k), .135 * math.sin(2.1 * k), .22))], .006, kit.BRONZE, 8)


for k, (x, y, way) in enumerate(((6.68, 2.10, X), (6.66, -1.85, X), (6.72, -5.35, X), (TABLE.x + 1.10, TABLE.y + .80, None), (TABLE.x - .95, TABLE.y + 1.02, None)), 1):
    kit.place(f"Stool_{k:02d}", kit.again("Stool", stool), T3(x, y, .012))
    block(f"Collision_Stool_{k:02d}", T3(x, y, .33), (.38, .38, .66))
    d = (TABLE - Vector((x, y, 0))).normalized() if way is None else way
    kit.SEATS.append(((x, y, 0), d, None))

# a cart for what is too heavy to carry, parked where it is out of the way
b = bmesh.new()
M = T3(-7.35, -7.35) @ kit.RZ(86)
rounded(b, M @ T3(0, 0, .34), (.74, 1.16, .050), kit.SHADE, .016, 3)
rounded(b, M @ T3(0, 0, .395), (.66, 1.06, .050), RUBBER, .018, 3)
for x in (-1, 1):
    for y in (-1, 1):
        q = M @ T3(x * .31, y * .50, .085) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        revolve(b, [(0, -.022), (.050, -.022), (.060, -.022), (.080, -.020), (.084, -.012), (.084, .012), (.080, .020), (.060, .022), (.050, .022), (0, .022)], [kit.SHADE, kit.SHADE, RUBBER, RUBBER, RUBBER, RUBBER, RUBBER, kit.SHADE, kit.SHADE], q, 32, closed=False)
        rounded(b, M @ T3(x * .31, y * .50, .245), (.060, .075, .15), kit.SHADE, .012, 3)
        sweep(b, [M @ Vector((x * .335, y * .55, .35)), M @ Vector((x * .335, y * .55, .62))], .014, kit.BRONZE, 14)
    sweep(b, [M @ Vector((x * .335, -.55, .62)), M @ Vector((x * .335, .55, .62))], .014, kit.BRONZE, 14)
    for y in (-.28, .28):                        # straps, rolled up
        revolve(b, [(0, -.022), (.040, -.022), (.040, .022), (0, .022)], kit.BLUE, M @ T3(x * .345, y, .44) @ Matrix.Rotation(math.pi / 2, 4, "X"), 24, closed=False)
sweep(b, smooth([M @ Vector(v) for v in ((-.30, .55, .36), (-.30, .66, .90), (-.24, .70, 1.0), (.24, .70, 1.0), (.30, .66, .90), (.30, .55, .36))], 6), .016, RUBBER, 18)
finish(b, "Cart")
block("Collision_Cart", M @ T3(0, .03, .35), (.78, 1.25, .70))

# an instrument on wheels, left where somebody was called away: it looks into the chamber from wherever it is pushed
b = bmesh.new()
M = T3(-.95, .95) @ kit.RZ(-38)                  # its lens looks along -Y
rounded(b, M @ T3(0, 0, .20), (.56, .74, .050), kit.SHADE, .016, 3)
rounded(b, M @ T3(0, .04, .52), (.50, .60, .58), kit.PEARL, .030, 5)
rounded(b, M @ T3(0, 0, .835), (.58, .76, .035), kit.SHADE, .012, 3)
kit.vent(b, flat_at(M @ T3(.252, .04, .55) @ kit.RZ(90) @ facing((0, 0, 0), -Y) @ T3(-.20, -.10)), .40, .20, 6)
home.front(b, M @ facing((0, .342, .52), Y), .44, .46, "door")
for x in (-1, 1):
    for y in (-1, 1):
        q = M @ T3(x * .23, y * .31, .075) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        revolve(b, [(0, -.020), (.045, -.020), (.055, -.020), (.070, -.018), (.074, -.011), (.074, .011), (.070, .018), (.055, .020), (.045, .020), (0, .020)], [kit.SHADE, kit.SHADE, RUBBER, RUBBER, RUBBER, RUBBER, RUBBER, kit.SHADE, kit.SHADE], q, 28, closed=False)
        rounded(b, M @ T3(x * .23, y * .31, .165), (.050, .065, .060), kit.SHADE, .010, 3)
sweep(b, smooth([M @ Vector(v) for v in ((-.24, .36, .80), (-.24, .47, .98), (-.18, .49, 1.0), (.18, .49, 1.0), (.24, .47, .98), (.24, .36, .80))], 6), .015, RUBBER, 16)
revolve(b, [(0, .0), (.075, .0), (.075, .02), (.030, .035), (.028, .30), (.045, .31), (.045, .36), (0, .36)], [kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, kit.SHADE, kit.SHADE, kit.SHADE], M @ T3(0, -.06, .852), 32, closed=False)
q = M @ facing((0, -.10, 1.285), -Y)
revolve(b, [(0, -.26), (.060, -.26), (.072, -.25), (.072, .06), (.086, .07), (.086, .20), (.110, .24), (.110, .27), (.100, .275), (.094, .262), (.050, .235), (0, .228)], [kit.SHADE, kit.SHADE, kit.PEARL, kit.BRONZE, kit.PEARL, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.DARK, kit.TINT, kit.TINT], q, 44, closed=False)
rounded(b, M @ T3(.17, .17, .858), (.15, .21, .012), kit.BLUE, .003)
rounded(b, M @ T3(.17, .17, .8655), (.14, .20, .004), kit.PEARL, .001, 1)
home.cup(b, M @ T3(-.19, .22, .8525) @ kit.RZ(150), kit.BLUE, False)
end = face(135, AP + .01, .30)
sweep(b, smooth([M @ Vector((.1, -.33, .30)), M @ Vector((.1, -.46, .06)), M @ Vector((.0, -.62, .022)), Vector((.02, .36, .022)), Vector((.50, .32, .022)), end + away(135) * .16 + Z * -.262, end + away(135) * .05 + Z * -.14, end], 8), .011, kit.DARK, 12)
finish(b, "InstrumentCart")
block("Collision_InstrumentCart", M @ T3(0, .03, .70), (.60, .96, 1.40))
b = bmesh.new()                                  # traces: where wheels roll every day, and where stools turn
for pts in (((2.0, 7.9), (2.05, 5.6), (1.95, 3.2), (2.0, 1.5)), ((2.05, 5.4), (1.2, 3.2), (-.5, 1.7), (-.95, .95)), ((1.9, 4.4), (-.6, 2.6), (-2.1, .8), (-2.35, -2.6), (-3.6, -6.3), (-6.6, -7.3))):
    line = [Vector(q) for q in smooth([(*p, .0034) for p in pts], 24)]
    for s in (1, -1):
        rows = []
        for i, q in enumerate(line):
            d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
            n = Vector((-d.y, d.x, 0))
            rows.append([b.verts.new(q + n * (s * .23 + e)) for e in (-.017, .017)])
        for u, v in zip(rows, rows[1:]):
            b.faces.new((u[0], v[0], v[1], u[1])).material_index = TRACE
bmesh.ops.recalc_face_normals(b, faces=b.faces)
for f in b.faces:
    if f.normal.z < 0:
        f.normal_flip()
finish(b, "FloorTraces", recalc=False)

# ================================================================ what is being studied, under one node that a game hides as a whole
find = pivot("Find_Unlit", (0, 0, 0))


def icy(bm, M, r, z0, z1, v0, v1, n=72, mat=None, ends=True):
    """A piece of the core: z0 to z1 in meters, v0 to v1 of its picture, from the bottom."""
    lay, mat = bm.loops.layers.uv.verify(), ICE if mat is None else mat
    uv = lambda u, v: ((CORE[0] + 3 + (CORE[2] - 6) * u) / SHEET[0], 1 - (CORE[1] + CORE[3] * (1 - v)) / SHEET[1])     # noqa: E731
    zs, cols = [z0, z0 + .004, *np.linspace(z0 + .02, z1 - .02, 7), z1 - .004, z1], []
    for i in range(n + 1):
        a = math.tau * (i % n) / n
        cols.append([(M @ Vector(((r - (.004 if j in (0, len(zs) - 1) else 0) + .0008 * math.sin(7 * a + j)) * math.cos(a), (r - (.004 if j in (0, len(zs) - 1) else 0)) * math.sin(a), z)), v0 + (v1 - v0) * (z - z0) / (z1 - z0)) for j, z in enumerate(zs)])
    vs = [[bm.verts.new(p) for p, _ in c] for c in cols[:-1]]
    for i in range(n):
        for j in range(len(zs) - 1):
            f = bm.faces.new((vs[i][j], vs[(i + 1) % n][j], vs[(i + 1) % n][j + 1], vs[i][j + 1]))
            f.material_index, f.smooth = mat, True
            for l, (a, c) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[lay].uv = uv(a / n, cols[a][c][1])
    if ends:
        for j, v in ((0, v0), (-1, v1)):
            f = bm.faces.new([c[j] for c in (vs if j else vs[::-1])])
            f.material_index = mat
            for l in f.loops:
                p = M.inverted() @ l.vert.co
                l[lay].uv = uv(.5 + .4 * p.x / r, min(max(v + .03 * p.y / r, .01), .99))


b = bmesh.new()
icy(b, Matrix.Translation(C), .076, 1.046, 1.985, 0, 1)
finish(b, "Find_Unlit_Core", find, recalc=False)
b = bmesh.new()                                  # a slice through the dark layer
icy(b, Matrix.Translation(q_ := (TABLE + (kit.RZ(262) @ Vector((.72, 0, 0))) + Z * .928)), .070, 0, .020, .545, .575)
finish(b, "Find_Unlit_Slice", find, recalc=False)
b = bmesh.new()                                  # the layer, forty times as large, over the table: its grains lie in rows, and nobody has said so aloud
M = Matrix.Translation(TABLE + Z * 1.10)
for z0, z1, mat in ((.0, .20, GHOST), (.32, .52, GHOST)):
    revolve(b, [(.24, z0), (.24, z1)], mat, M, 64, closed=False)
for z in (0, .20, .32, .52):
    revolve(b, [(.2425 + .0022 * math.cos(t), z + .0022 * math.sin(t)) for t in np.linspace(0, math.tau, 6, endpoint=False)], EDGE_, M, 64)
rr = random.Random(4)
for j in range(5):
    for i in range(34):
        if rr.random() < .80:
            a, r = math.tau * (i + .5 * (j % 2)) / 34, .215
            kit.box(b, M @ T3(r * math.cos(a), r * math.sin(a), .222 + .019 * j) @ kit.RZ(math.degrees(a)), (.007, .012, .005), EDGE_)
finish(b, "Find_Unlit_Picture", find)
b = bmesh.new()
for k, x, y, w, t in ((0, -.84, .36, .62, -2), (1, .86, .34, .62, 3), (2, .03, -.36, .64, -1), (3, .01, .34, .54, 1), (4, -.84, -.28, .58, 2), (5, .88, -.30, .54, -3)):
    pin(b, 10 + k, x, y, w, t, mat=kit.RED)
finish(b, "Find_Unlit_Notes", find, recalc=False)
b = bmesh.new()
F = S.at(5.95 - 2.0, -8.15)
for (r, k), n in zip(((4, 1), (4, 2)), (20, 21)):
    W, V = (WID - .09) / 4, .2325
    sheet_face(b, flat_at(F @ facing(((k - 1.5) * W, -DEP + .012, .135 + V * (r + .5)), -Y) @ T3(-.095, .040 - .0278, .0068)), .19, .0555, R_LABEL[n])
finish(b, "Find_Unlit_Labels", find, recalc=False)
b = bmesh.new()                                  # the case that it came in, open, with the hollows that the pieces lay in
M = T3(-.55, 3.05) @ kit.RZ(24)
W, L, Hc = 1.46, .62, .34
for s in (1, -1):
    rounded(b, M @ T3(0, s * (L / 2 - .025), .02 + Hc / 2), (W, .05, Hc), kit.BLUE, .016, 4)
    rounded(b, M @ T3(s * (W / 2 - .025), 0, .02 + Hc / 2), (.05, L - .04, Hc), kit.BLUE, .016, 4)
    for k in (-.45, 0, .45):
        rounded(b, M @ T3(k, s * (L / 2 + .004), .02 + Hc / 2), (.055, .016, Hc + .008), kit.BRONZE, .005, 2)
    sweep(b, smooth([M @ Vector(v) for v in ((s * (W / 2 - .004), -.11, .26), (s * (W / 2 + .05), -.10, .25), (s * (W / 2 + .05), .10, .25), (s * (W / 2 - .004), .11, .26))], 5), .012, RUBBER, 14)
rounded(b, M @ T3(0, 0, .035), (W - .06, L - .06, .03), kit.DARK, .004)
bed = []                                         # soft gray, cut for five cores: three hollows are empty, two still hold a dummy of steel
for x in np.linspace(-W / 2 + .05, W / 2 - .05, 41):
    bed.append([M @ Vector((x, y, .285 - (max(0, 1 - ((y - c) / .088) ** 2) ** .5 * .085 if abs(x) < .60 else 0))) for y, c in [(y, min((-.17, 0, .17), key=lambda q: abs(q - y))) for y in np.linspace(-L / 2 + .05, L / 2 - .05, 61)]])
for u, v in zip(bed, bed[1:]):
    for i in range(len(u) - 1):
        f = b.faces.new([b.verts.new(p) for p in (u[i], v[i], v[i + 1], u[i + 1])])
        f.material_index = RUBBER
sweep(b, [M @ Vector((-.58, -.17, .278)), M @ Vector((.58, -.17, .278))], .070, kit.SHADE, 40)
lid_ = M @ T3(0, L / 2 + .012, .02 + Hc) @ Matrix.Rotation(math.radians(-108), 4, "X")        # the lid stands open behind it
rounded(b, lid_ @ T3(0, -L / 2, .035), (W, L, .070), kit.BLUE, .016, 4)
rounded(b, lid_ @ T3(0, -L / 2, -.006), (W - .12, L - .12, .022), RUBBER, .008, 3)
sheet_face(b, flat_at(lid_ @ T3(-.24, -L / 2 - .07, .0712)), .48, .14, R_LABEL[20])
finish(b, "Find_Unlit_Case", find)
block("Collision_Find_Unlit_Case", M @ T3(0, .05, .45), (W + .1, L + .30, .90), find)
inner = pivot("Find_Unlit_Drawer", (0, 0, 0), drawer)        # what lies in the drawer moves with it, so it hangs there and is hidden with the rest
b = bmesh.new()
sheet_face(b, flat_at(facing((0, 0, 0), -Y) @ T3(-.095, .040 - .0278, .0068)), .19, .0555, R_LABEL[22])
for k in (0, 2):
    icy(b, T3((k - 1) * .135, .06, -.018) @ Matrix.Rotation(-math.pi / 2, 4, "X"), .042, 0, .50, .62 if k else .02, .95 if k else .36, 40)
finish(b, "Find_Unlit_Drawer_Cores", inner, recalc=False)
find["hide_with"] = "Find_Unlit_Drawer"

# ================================================================ rails, signs, light
b = bmesh.new()
S.handrail(b, [(8, 1.85, 2.7), (8, -1.35, 2.7), (8, -4.55, 2.7), (1.95, -8.15, 10.2), (MID.x, 8.15, 5.5), (5.35, 8.15, 3.0), (8, 5.85, 2.7)] + [(p[0], p[1], 1.35) for p, _ in PORTS])
kit.stores(b, S.at(-.55, 8.15), "Collision_Locker_1", None, False)
kit.print_(b, wall(-9.30, 4.6, 1.60), "DRILL", .60, .478, "SHADE")
for x, y, up in ((.20, 8.15, 2.30), (8, .25, 2.05), (8, -2.95, 2.05), (-9.45, 3.2, .56), (-6.5, -8.15, .56)):
    kit.battery(b, wall(x, y, up))
finish(b, "Fittings")
for y in (1.75, 3.35):
    kit.bench(S.at(-9.6, y), 1.50)
empty("Interact_Board", (MID.x, 8.15 - 1.0, 0), (0, 1, 0))
empty("Entry_01", (DOOR[0], 7.5, 0), (0, -1, 0))
spot = home.down([(MID.x - 1.7, 6.9, (MID.x - 1.7, 8.1, 1.5), 22), (MID.x + 1.7, 6.9, (MID.x + 1.7, 8.1, 1.5), 22), (D.x, D.y, (D.x, D.y, .74), 30), (TABLE.x, TABLE.y - .9, (TABLE.x, TABLE.y, .9), 24), (TABLE.x, TABLE.y + .9, (TABLE.x, TABLE.y, .9), 24),
                   (7.0, 1.85, (7.7, 1.9, .95), 26), (7.0, -1.35, (7.7, -1.35, .95), 26), (7.0, -4.55, (7.7, -4.5, .95), 26), (5.35, 7.1, (5.35, 7.9, .95), 22), (2.0, 5.9, (2.0, 5.9, 0), 26), (-7.4, -4.0, (-8.6, -4.0, .5), 26), (-1.5, 2.4, (-1.5, 2.4, 0), 24)], H)
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-8, -5.6, -2, -.3, 4.6, 6.4) for y in (-6, -3.6, .6, 3.2, 6.2) for z in (1.0, 1.7)])
for what, (k, size, used) in SCREEN.items():
    glass.part(root, {o: {"world": "Table!", "find": "Look!", "signal": "Listen!"}[what] for o in used}, lambda u, v, w=what: w, "Display " + what)
kit.seats()
home.lights(S, spot, 1.5, 130)
glow = lambda n, m="Cabin light": room_lamps.joined(room_lamps.glowing(n, m))     # noqa: E731
lamps.add("Ring", room_lamps.round_(glow("CeilingFrames"), 6, C.xy), 260, color=(1, .96, .90), alert="dim", toward=-Z, cone=150)
lamps.add("Chamber", room_lamps.round_(glow("Chamber"), 3, C.xy), 62, color=(.90, .96, 1), alert="same", power_loss="dim", toward=-Z, lift=.03)
lamps.add("Board", [p for p in room_lamps.glowing("QuestionWall", "Cabin light") if p.area > .01], 26, color=home.WARM, toward=lambda p: (0, .55, -1), cone=130, alert="dim")
lamps.add("Cold", [p for p in room_lamps.glowing("ColdStore", "Work light") if p.area > .02], 26, color=(.62, .80, 1), toward=(0, .8, -.6), alert="same", power_loss="dim")
hot = [p for p in room_lamps.glowing("Furnace_Door_Mesh", "Furnace glow")]
lamps.add("Furnace", hot[:1], 7, color=(1, .42, .12), toward=-X, alert="same", power_loss="same", parent=fd)
lamps.add("Picture", room_lamps.Patch(*(np.array(v) for v in ([tuple(TABLE + Z * 1.0)], [(0, 0, 1)], [.2])), "Find_Unlit_Picture/Picture light"), 5, color=(.35, .62, 1), shape="point", alert="same", power_loss="off", parent=find)
ready = [p for p in room_lamps.glowing("Fittings", "Emergency light") if p.area > .004]
lamps.add("Emergency", ready, 24 * len(ready), toward=lambda p: (p.normal[0], p.normal[1], -.2), **home.battery)
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_science_lab.glb"))
